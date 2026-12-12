package util;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.ToNumberPolicy;
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.JedisPoolConfig;
import redis.clients.jedis.params.SetParams;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

/**
 * The connection of this Tomcat node to the Redis cache node: a small pool, short timeouts and a circuit breaker.
 * Redis is only a cache, so it must never make a request slower or fail: every problem (node down, timeout, breaker open)
 * is counted and reported as a miss, and the caller then reads the database as if there were no cache.
 */
public class RedisCacheClient {
    // short timeouts: a dead cache node must cost a request about as little as a miss
    private static final int CONNECT_TIMEOUT_MS = 200;
    private static final int SOCKET_TIMEOUT_MS = 200;
    private static final long BORROW_WAIT_MS = 100;

    private final JedisPool pool;
    private final String where;
    // after 3 failures in a row, skip Redis for 5 s (requests go straight to the database), then one trial
    private final CircuitBreaker breaker = new CircuitBreaker(3, 5_000);
    private final AtomicLong errors = new AtomicLong();
    private final AtomicLong skipped = new AtomicLong();
    // JSON for the cached values; whole numbers stay whole numbers (a Map<String,Object> would otherwise turn 51000 into 51000.0)
    private final Gson gson = new GsonBuilder().setObjectToNumberStrategy(ToNumberPolicy.LONG_OR_DOUBLE).create();

    public RedisCacheClient(String host, int port, String password, int poolSize) {
        JedisPoolConfig config = new JedisPoolConfig();
        config.setMaxTotal(poolSize);
        config.setMaxIdle(poolSize);
        config.setMinIdle(0);
        config.setMaxWait(Duration.ofMillis(BORROW_WAIT_MS));
        DefaultJedisClientConfig.Builder client = DefaultJedisClientConfig.builder()
                .connectionTimeoutMillis(CONNECT_TIMEOUT_MS)
                .socketTimeoutMillis(SOCKET_TIMEOUT_MS);
        if (password != null && !password.isEmpty()) {
            client.password(password);
        }
        this.where = host + ":" + port;
        this.pool = new JedisPool(config, new HostAndPort(host, port), client.build()); // connects on first use: the servlet starts without Redis
    }

    /** The client for this node's settings, or null when REDIS_HOST is not set (then every cache stays in this server's memory). */
    public static RedisCacheClient fromEnv() {
        String host = System.getenv("REDIS_HOST");
        if (host == null || host.trim().isEmpty()) {
            return null;
        }
        String port = System.getenv("REDIS_PORT");
        String pool = System.getenv("REDIS_POOL_SIZE");
        String password = System.getenv("REDIS_PASSWORD");
        return new RedisCacheClient(host.trim(),
                port == null || port.isEmpty() ? 6379 : Integer.parseInt(port),
                password,
                pool == null || pool.isEmpty() ? 16 : Integer.parseInt(pool));
    }

    public Gson gson() {
        return gson;
    }

    /** The cached JSON text, or null on a miss or on any Redis problem. */
    public String get(String key) {
        if (!allowed()) {
            return null;
        }
        try (Jedis jedis = pool.getResource()) {
            String value = jedis.get(key);
            breaker.onSuccess();
            return value;
        } catch (RuntimeException e) {
            failed();
            return null;
        }
    }

    /** Store the JSON text for ttlMs. A failure is only counted. */
    public void set(String key, String json, long ttlMs) {
        if (!allowed() || ttlMs <= 0) {
            return;
        }
        try (Jedis jedis = pool.getResource()) {
            jedis.set(key, json, SetParams.setParams().px(ttlMs));
            breaker.onSuccess();
        } catch (RuntimeException e) {
            failed();
        }
    }

    private boolean allowed() {
        try {
            breaker.beforeCall();
            return true;
        } catch (CircuitBreaker.OpenException e) {
            skipped.incrementAndGet();
            return false;
        }
    }

    private void failed() {
        errors.incrementAndGet();
        breaker.onFailure();
    }

    public Map<String, Object> stats() {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("redis", where);
        out.put("redisBreaker", breaker.getState().name());
        out.put("redisErrors", errors.get());
        out.put("redisSkipped", skipped.get());
        return out;
    }

    public void close() {
        pool.close();
    }
}
