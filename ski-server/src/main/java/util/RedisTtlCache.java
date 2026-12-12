package util;

import java.lang.reflect.Type;
import java.util.concurrent.atomic.AtomicLong;

/**
 * A ResultCache whose copy lives in Redis, so all the ingest nodes share it: a key is loaded from the database once per TTL
 * for the whole cluster, and a Tomcat restart does not empty it. The entry expires in Redis itself (PX).
 * If Redis does not answer, the call is a miss and the loader (the database) runs: the cache can only make a request faster.
 */
public class RedisTtlCache<K, V> implements ResultCache<K, V> {
    private final RedisCacheClient redis;
    private final String prefix;
    private final Type type;
    private final AtomicLong hits = new AtomicLong();
    private final AtomicLong misses = new AtomicLong();
    private final SingleFlight<K, V> flight = new SingleFlight<>();

    /** prefix: the start of every key of this cache, e.g. "ski:stats:"; type: what the JSON text is turned back into. */
    public RedisTtlCache(RedisCacheClient redis, String prefix, Type type) {
        this.redis = redis;
        this.prefix = prefix;
        this.type = type;
    }

    @Override
    public V get(K key, long ttlMs, Loader<V> loader) throws Exception {
        String redisKey = prefix + key;
        String json = redis.get(redisKey);
        if (json != null) {
            try {
                V value = redis.gson().fromJson(json, type);
                if (value != null) {
                    hits.incrementAndGet();
                    return value;
                }
            } catch (RuntimeException e) {
                // an entry that cannot be read (another version wrote it): treat it as a miss and replace it below
            }
        }
        misses.incrementAndGet();
        // one request per server loads the key, the others wait for its result (no stampede on the database)
        return flight.run(key, () -> {
            V value = loader.load(); // an exception is not cached
            if (value == null) {
                return null; // "not found" is not cached
            }
            redis.set(redisKey, redis.gson().toJson(value), ttlMs);
            return value;
        });
    }

    @Override
    public long getHits() {
        return hits.get();
    }

    @Override
    public long getMisses() {
        return misses.get();
    }

    @Override
    public long getCoalesced() {
        return flight.getCoalesced();
    }
}
