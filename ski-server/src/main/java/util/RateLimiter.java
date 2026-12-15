package util;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Token bucket per client: each client may burst up to `burst` requests, then `ratePerSec` on average.
 * Per Tomcat node (each node has its own buckets), so with 4 nodes behind the load balancer a client can
 * get up to 4 times the rate in total.
 */
public class RateLimiter {
    private static class Bucket {
        double tokens;
        long lastMs;
    }

    private final double ratePerSec;
    private final double burst;
    private final ConcurrentHashMap<String, Bucket> buckets = new ConcurrentHashMap<>();
    private final AtomicLong lastSweepMs = new AtomicLong();
    private final AtomicLong allowed = new AtomicLong();
    private final AtomicLong rejected = new AtomicLong();

    public RateLimiter(double ratePerSec, int burst) {
        this.ratePerSec = ratePerSec;
        this.burst = burst;
    }

    /** True if the client may proceed; false means answer 429. */
    public boolean tryAcquire(String client) {
        long now = System.currentTimeMillis();
        if (buckets.size() > 10_000) { // forget idle clients, and scan at most every 10 s, not on every request
            long last = lastSweepMs.get();
            if (now - last > 10_000 && lastSweepMs.compareAndSet(last, now)) {
                buckets.entrySet().removeIf(e -> now - e.getValue().lastMs > 60_000);
            }
        }
        Bucket bucket = buckets.computeIfAbsent(client, k -> {
            Bucket b = new Bucket();
            b.tokens = burst;
            b.lastMs = now;
            return b;
        });
        boolean ok;
        synchronized (bucket) {
            bucket.tokens = Math.min(burst, bucket.tokens + (now - bucket.lastMs) * ratePerSec / 1000.0);
            bucket.lastMs = now;
            ok = bucket.tokens >= 1;
            if (ok) {
                bucket.tokens -= 1;
            }
        }
        (ok ? allowed : rejected).incrementAndGet();
        return ok;
    }

    public long getAllowed() {
        return allowed.get();
    }

    public long getRejected() {
        return rejected.get();
    }
}
