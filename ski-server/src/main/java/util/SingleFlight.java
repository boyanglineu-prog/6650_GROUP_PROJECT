package util;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Stops a cache stampede on one server: when a key is missing and many requests ask for it at the same moment, the first one
 * runs the query and the others wait for that one result instead of running the same query themselves.
 * Per key, per server (four servers still means at most four queries). Different keys never wait for each other.
 * If the first request fails, the waiting ones get the same error; nothing is remembered, so the next request tries again.
 */
public class SingleFlight<K, V> {
    // a waiter gives up and runs the query itself after this long; the database read already has a 2 s connection timeout
    private static final long WAIT_MS = 5_000;

    private final ConcurrentHashMap<K, CompletableFuture<V>> running = new ConcurrentHashMap<>();
    private final AtomicLong coalesced = new AtomicLong();

    public V run(K key, ResultCache.Loader<V> work) throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> leader = running.putIfAbsent(key, mine);
        if (leader != null) {
            try {
                V value = leader.get(WAIT_MS, TimeUnit.MILLISECONDS);
                coalesced.incrementAndGet(); // answered without a query of its own
                return value;
            } catch (ExecutionException e) {
                coalesced.incrementAndGet();
                Throwable cause = e.getCause();
                if (cause instanceof Exception) {
                    throw (Exception) cause;
                }
                throw e;
            } catch (TimeoutException e) {
                return work.load(); // the first request is taking too long: do not wait any longer
            }
        }
        try {
            V value = work.load();
            mine.complete(value);
            return value;
        } catch (Throwable t) {
            mine.completeExceptionally(t);
            throw t;
        } finally {
            running.remove(key, mine);
        }
    }

    /** How many requests were answered by another request's query. */
    public long getCoalesced() {
        return coalesced.get();
    }
}
