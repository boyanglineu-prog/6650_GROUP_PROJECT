package util;

/**
 * A cache of query results: an answer is reused for ttlMs, then loaded again. Two implementations:
 * TtlCache (in this server's memory) and RedisTtlCache (one shared copy in Redis, used by all the ingest nodes).
 */
public interface ResultCache<K, V> {
    interface Loader<V> {
        V load() throws Exception;
    }

    /**
     * The cached value for the key, or the loader's result (which is then cached for ttlMs).
     * A null result ("not found") and an exception are never cached.
     */
    V get(K key, long ttlMs, Loader<V> loader) throws Exception;

    long getHits();

    long getMisses();

    /** Requests that waited for another request's query instead of running their own (stampede protection). */
    long getCoalesced();
}
