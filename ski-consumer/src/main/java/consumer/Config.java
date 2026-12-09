package consumer;

/**
 * All settings come from environment variables, so the same jar runs anywhere.
 * Defaults are fine for a quick local test.
 */
public class Config {
    // broker
    public final String host = env("RABBITMQ_HOST", "localhost");
    public final int port = envInt("RABBITMQ_PORT", 5672);
    public final String user = env("RABBITMQ_USER", "guest");
    public final String password = env("RABBITMQ_PASSWORD", "guest");

    // consumer threads: the pool starts at minThreads and scales between min and max.
    // For a fixed number of workers (tuning runs), set MIN and MAX to the same value.
    public final int numResorts = envInt("NUM_RESORTS", 10);
    // never more than one thread per resort queue: a queue has exactly one consumer so its order is kept
    public final int maxThreads = Math.max(1, Math.min(envInt("CONSUMER_MAX_THREADS", 10), numResorts));
    public final int minThreads = Math.max(1, Math.min(envInt("CONSUMER_MIN_THREADS", 2), maxThreads));

    // how many unacknowledged messages the broker may send to one worker at once
    public final int prefetch = Math.max(1, envInt("CONSUMER_PREFETCH", 100));
    // acknowledge every N messages with one multiple-ack (1 = one ack per message).
    // Never above prefetch, or the broker would stop sending before a batch could complete.
    public final int ackBatchSize = Math.max(1, Math.min(envInt("ACK_BATCH_SIZE", 1), prefetch));
    // a partly filled batch is acknowledged after this long, so messages never stay unacknowledged
    public final int ackFlushMs = Math.max(1, envInt("ACK_FLUSH_MS", 50));

    // scaling: total messages waiting across all queues
    public final int scaleUpDepth = envInt("SCALE_UP_DEPTH", 2_000);
    public final int scaleDownDepth = envInt("SCALE_DOWN_DEPTH", 100);
    // also how often queue depth and the processing rate are sampled (use 1 for tuning runs)
    public final int monitorIntervalSec = Math.max(1, envInt("MONITOR_INTERVAL_SEC", 5));

    // aggregation: this many threads apply swipes to the in-memory standings; a resort always goes to the same thread
    public final int aggregatorThreads = Math.max(1, envInt("AGGREGATOR_THREADS", 10));
    public final int topN = envInt("TOP_N", 10);
    public final int dedupeCapacity = envInt("DEDUPE_CAPACITY", 50_000); // eventIds remembered per resort

    // PostgreSQL (write-behind): leave DB_URL empty to run without a database
    // example: jdbc:postgresql://<host>:5432/ski
    public final String dbUrl = env("DB_URL", "");
    public final String dbUser = env("DB_USER", "ski");
    public final String dbPassword = env("DB_PASSWORD", "");
    public final int dbFlushMs = Math.max(50, envInt("DB_FLUSH_MS", 100));   // how often the buffer is written
    public final int dbBatchSize = Math.max(1, envInt("DB_BATCH_SIZE", 500)); // events that trigger an early flush
    public final int dbWriterThreads = Math.max(1, envInt("DB_WRITER_THREADS", 2)); // parallel writers, one transaction each
    // failure handling: swipes kept in memory while the database is down (more go to the DLQ), failures in a row that
    // open the circuit breaker, how long it stays open, and tries before a rejected batch goes to the DLQ
    public final int dbBufferLimit = Math.max(1, envInt("DB_BUFFER_LIMIT", 200_000));
    public final int dbBreakerThreshold = Math.max(1, envInt("DB_BREAKER_THRESHOLD", 3));
    public final int dbBreakerCooldownMs = Math.max(100, envInt("DB_BREAKER_COOLDOWN_MS", 5_000));
    // backpressure: while the database is reachable but slow, a writer holding this many unwritten swipes makes add() wait,
    // so the aggregators stop acknowledging and the backlog stays in RabbitMQ instead of filling the JVM heap (0 = off)
    public final int dbBackpressure = Math.max(0, envInt("DB_BACKPRESSURE", 50_000));
    public final int dbMaxAttempts = Math.max(1, envInt("DB_MAX_ATTEMPTS", 5));
    // the analytics (top skiers, top resorts, participation) are read from materialized views, refreshed this often (0 = never)
    public final int mvRefreshSec = Math.max(0, envInt("MV_REFRESH_SEC", 10));
    public final int dbPoolSize = Math.max(1, envInt("DB_POOL_SIZE", 2));
    // Assignment 4 switch: the two secondary indexes on skier_day (skier_day_leaderboard, skier_day_skier).
    // true (default): created at startup if missing. false: dropped at startup, so a run can measure the reads without them.
    public final boolean skierDayIndexes = !"off".equalsIgnoreCase(env("SKIER_DAY_INDEXES", "on"));

    // failed deliveries: tries per message before it is dropped
    public final int maxAttempts = envInt("MAX_ATTEMPTS", 3);

    // health endpoint
    public final int healthPort = envInt("HEALTH_PORT", 8081);

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isEmpty() ? fallback : value;
    }

    private static int envInt(String name, int fallback) {
        return Integer.parseInt(env(name, Integer.toString(fallback)));
    }

    @Override
    public String toString() {
        return "broker=" + host + ":" + port + " user=" + user
                + " consumers=" + minThreads + ".." + maxThreads + " aggregators=" + aggregatorThreads + " dbWriters=" + dbWriterThreads
                + " prefetch=" + prefetch + " ackBatch=" + ackBatchSize + " topN=" + topN
                + " scaleUp>" + scaleUpDepth + " scaleDown<" + scaleDownDepth
                + " maxAttempts=" + maxAttempts + " healthPort=" + healthPort
                + " db=" + (dbUrl.isEmpty() ? "off" : dbUrl + " flush=" + dbFlushMs + "ms");
    }
}
