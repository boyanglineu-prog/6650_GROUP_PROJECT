package util;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * A small in-process result cache: an answer is reused for ttlMs, then loaded again.
 * Each Tomcat node has its own copy, so two nodes may differ by up to ttlMs.
 * Two requests that miss at the same moment both run the query (no locking): the answers are equal anyway.
 */
public class TtlCache<K, V> {
    public interface Loader<V> {
        V load() throws Exception;
    }

    private static class Entry<V> {
        final V value;
        final long expiresAtMs;

        Entry(V value, long expiresAtMs) {
            this.value = value;
            this.expiresAtMs = expiresAtMs;
        }
    }

    private final ConcurrentHashMap<K, Entry<V>> entries = new ConcurrentHashMap<>();
    private final int maxEntries;
    private final AtomicLong hits = new AtomicLong();
    private final AtomicLong misses = new AtomicLong();

    public TtlCache(int maxEntries) {
        this.maxEntries = maxEntries;
    }

    public V get(K key, long ttlMs, Loader<V> loader) throws Exception {
        long now = System.currentTimeMillis();
        Entry<V> entry = entries.get(key);
        if (entry != null && entry.expiresAtMs > now) {
            hits.incrementAndGet();
            return entry.value;
        }
        misses.incrementAndGet();
        V value = loader.load(); // an exception is not cached
        if (value == null) {
            return null; // "not found" is not cached: the next request asks the database again
        }
        if (entries.size() >= maxEntries) {
            entries.clear(); // simplest bound on memory: start over (keys are few in practice)
        }
        entries.put(key, new Entry<>(value, now + ttlMs));
        return value;
    }

    public long getHits() {
        return hits.get();
    }

    public long getMisses() {
        return misses.get();
    }
}
