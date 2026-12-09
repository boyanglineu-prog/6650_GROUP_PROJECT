package consumer;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicLongArray;

/**
 * Latency histogram with fixed buckets. Cheap to update from many threads (a few atomic adds),
 * and good enough for percentiles: a percentile is reported as the upper bound of its bucket.
 *
 * Used for consumer lag: the time from the moment the ingest server created the event
 * until the consumer finished applying it.
 */
public class LagStats {
    private static final long[] BOUNDS_MS = {1, 2, 5, 10, 20, 50, 100, 200, 500, 1_000, 2_000, 5_000, 10_000, 30_000};

    private final AtomicLongArray buckets = new AtomicLongArray(BOUNDS_MS.length + 1); // last one = above all bounds
    private final AtomicLong count = new AtomicLong();
    private final AtomicLong sum = new AtomicLong();
    private final AtomicLong max = new AtomicLong();
    private final AtomicLong clockSkewed = new AtomicLong(); // events that looked like they came from the future

    public void record(long lagMs) {
        if (lagMs < 0) {
            clockSkewed.incrementAndGet(); // the two machines' clocks differ a little: count it as 0
            lagMs = 0;
        }
        int bucket = BOUNDS_MS.length;
        for (int i = 0; i < BOUNDS_MS.length; i++) {
            if (lagMs <= BOUNDS_MS[i]) {
                bucket = i;
                break;
            }
        }
        buckets.incrementAndGet(bucket);
        count.incrementAndGet();
        sum.addAndGet(lagMs);
        long current;
        while (lagMs > (current = max.get()) && !max.compareAndSet(current, lagMs)) {
            // another thread raised the max first: try again
        }
    }

    public void reset() {
        for (int i = 0; i < buckets.length(); i++) {
            buckets.set(i, 0);
        }
        count.set(0);
        sum.set(0);
        max.set(0);
        clockSkewed.set(0);
    }

    // the smallest bucket bound that covers the given share of all samples
    private long percentile(double share, long total) {
        if (total == 0) {
            return 0;
        }
        long target = (long) Math.ceil(share * total);
        long seen = 0;
        for (int i = 0; i < BOUNDS_MS.length; i++) {
            seen += buckets.get(i);
            if (seen >= target) {
                return Math.min(BOUNDS_MS[i], max.get()); // a bucket bound can be above the largest value actually seen
            }
        }
        return max.get(); // in the overflow bucket: the real maximum is the best answer
    }

    public Map<String, Object> snapshot() {
        long total = count.get();
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("samples", total);
        out.put("meanMs", total == 0 ? 0 : Math.round(sum.get() / (double) total));
        out.put("p50Ms", percentile(0.50, total));
        out.put("p95Ms", percentile(0.95, total));
        out.put("p99Ms", percentile(0.99, total));
        out.put("maxMs", max.get());
        out.put("clockSkewedSamples", clockSkewed.get());
        return out;
    }
}
