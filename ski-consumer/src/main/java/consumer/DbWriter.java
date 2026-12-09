package consumer;

import com.zaxxer.hikari.HikariDataSource;

import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Write-behind buffer in front of PostgreSQL (one writer thread; DbWriters runs several).
 *
 * add() only appends the swipe to an in-memory list (cheap, called from the aggregator threads). The writer thread
 * flushes every flushMs, or sooner when batchSize swipes are waiting, as batched upserts in ONE transaction.
 *
 * Data integrity:
 *  - Idempotent: a flush first inserts the eventIds into processed_event (ON CONFLICT DO NOTHING RETURNING) and adds
 *    to the totals only the events that were new, in the same transaction. A redelivered swipe is never counted twice.
 *  - Retry with exponential backoff: a failed flush goes back into the buffer and is retried after 100 ms, 200 ms,
 *    400 ms ... up to 5 s.
 *  - Circuit breaker: after breakerThreshold failures in a row the writer stops calling the database (OPEN), waits
 *    the cooldown, and lets one trial flush through (HALF_OPEN). Success closes it, failure opens it again.
 *    While it is open the swipes keep buffering and the in-memory leaderboard stays live.
 *  - Dead-letter queue: if the buffer outgrows its limit (database down for long), or a batch fails for a reason
 *    that retrying cannot fix (a data or constraint error), the events go to the RabbitMQ queue skitrak.dlq.
 *    They can be put back with replay().
 */
public class DbWriter {
    private static final long MAX_BACKOFF_MS = 5_000;
    private static final long BASE_BACKOFF_MS = 100;

    /** One accepted swipe, already parsed. */
    private static class Ev {
        final SwipeEvent src;
        final String id;
        final int resort, day, skier, vertical;
        final Integer lift;
        final Instant at;

        Ev(SwipeEvent src, int resort, int day, int skier, Integer lift, Instant at) {
            this.src = src;
            this.id = src.eventId;
            this.resort = resort;
            this.day = day;
            this.skier = skier;
            this.vertical = src.vertical;
            this.lift = lift;
            this.at = at;
        }
    }

    /** The swipes waiting for a flush. */
    private static class Batch {
        final List<Ev> events = new ArrayList<>();
        long oldestMs = Long.MAX_VALUE; // creation time of the oldest swipe in this batch
        long sumMs;                     // sum of creation times

        void add(Ev ev) {
            events.add(ev);
            long createdMs = ev.at.toEpochMilli();
            oldestMs = Math.min(oldestMs, createdMs);
            sumMs += createdMs;
        }

        void merge(Batch other) {
            events.addAll(other.events);
            oldestMs = Math.min(oldestMs, other.oldestMs);
            sumMs += other.sumMs;
        }
    }

    /** The sums of the NEW swipes of a batch, ready to upsert. */
    private static class Agg {
        final Map<String, long[]> skierDay = new HashMap<>();      // "resort|day|skier" -> {vertical, runs}
        final Map<String, Long> skierLift = new HashMap<>();       // "skier|lift" -> runs
        final Map<String, Instant> skierResort = new HashMap<>();  // "skier|resort" -> last activity
        final Map<Long, Long> swipeSecond = new HashMap<>();       // epoch second -> swipes
        final Set<String> skierMinute = new HashSet<>();           // "epochMinute|skier"

        void add(Ev ev) {
            long[] sums = skierDay.computeIfAbsent(ev.resort + "|" + ev.day + "|" + ev.skier, k -> new long[2]);
            sums[0] += ev.vertical;
            sums[1] += 1;
            if (ev.lift != null) {
                skierLift.merge(ev.skier + "|" + ev.lift, 1L, Long::sum);
            }
            skierResort.merge(ev.skier + "|" + ev.resort, ev.at, (a, b) -> a.isAfter(b) ? a : b);
            long second = ev.at.getEpochSecond();
            swipeSecond.merge(second, 1L, Long::sum);
            skierMinute.add((second / 60) + "|" + ev.skier);
        }
    }

    public enum BreakerState { CLOSED, OPEN, HALF_OPEN }

    private final HikariDataSource pool;
    private final DeadLetterQueue dlq;
    private final int bufferLimit;
    private final int breakerThreshold;
    private final long breakerCooldownMs;
    private final int maxPoisonAttempts;
    private final int backpressure;
    // both can be changed while running (POST /dbconfig), so the batch-size experiments need no restart
    private volatile int batchSize;
    private volatile int flushMs;

    private final Object lock = new Object();
    private Batch current = new Batch();
    private final Object wakeup = new Object(); // the flusher sleeps on it; a full batch wakes it early
    private boolean batchFull;                  // guarded by wakeup
    private volatile boolean running = true;
    private final Thread flusher;
    private volatile boolean schemaReady;

    // failure handling (changed only inside flush(), which is synchronized)
    private volatile BreakerState breaker = BreakerState.CLOSED;
    private volatile long nextAttemptMs;        // no database call before this time (backoff or open breaker)
    private int consecutiveFailures;
    private volatile long lastBackoffMs;
    private final AtomicLong breakerOpens = new AtomicLong();
    private final AtomicLong dlqEvents = new AtomicLong();
    private final AtomicLong backpressureWaits = new AtomicLong();   // add() calls that had to wait for the database
    private final AtomicLong backpressureWaitMs = new AtomicLong();
    private final AtomicLong duplicateEvents = new AtomicLong(); // swipes the database already had (skipped, not counted twice)

    // how long flushes take, and how old the oldest swipe of a batch is when its commit succeeds
    // (that is the longest a skier can see stale numbers)
    private final LagStats flushTime;   // shared by all writer threads (see DbWriters)
    private final LagStats staleness;
    private final AtomicLong peakBuffered = new AtomicLong();
    private final AtomicLong sumBatchEvents = new AtomicLong();

    private final AtomicLong buffered = new AtomicLong();   // events waiting for a flush
    private final AtomicLong flushedEvents = new AtomicLong();
    private final AtomicLong flushes = new AtomicLong();
    private final AtomicLong flushFailures = new AtomicLong();
    private final AtomicLong skippedEvents = new AtomicLong(); // events with fields that are not numbers
    private volatile long lastFlushMs;
    private volatile String lastError = "";

    /** One writer thread (shard) of a group; the connection pool, the DLQ and the histograms are shared by the group. */
    DbWriter(Config config, HikariDataSource pool, DeadLetterQueue dlq, LagStats flushTime, LagStats staleness, int shard) {
        this.batchSize = config.dbBatchSize;
        this.flushMs = config.dbFlushMs;
        this.bufferLimit = config.dbBufferLimit;
        this.breakerThreshold = config.dbBreakerThreshold;
        this.breakerCooldownMs = config.dbBreakerCooldownMs;
        this.maxPoisonAttempts = config.dbMaxAttempts;
        this.backpressure = config.dbBackpressure;
        this.skierDayIndexes = config.skierDayIndexes;
        this.pool = pool;
        this.dlq = dlq;
        this.flushTime = flushTime;
        this.staleness = staleness;

        tryCreateSchema();
        flusher = new Thread(this::flushLoop, "db-writer-" + shard);
        flusher.setDaemon(true);
        flusher.start();
    }

    // flush every flushMs, or as soon as batchSize swipes are waiting; during a backoff or an open breaker, sleep until it ends
    private void flushLoop() {
        while (running) {
            synchronized (wakeup) {
                long pause = nextAttemptMs - System.currentTimeMillis();
                try {
                    if (pause > 0) {
                        wakeup.wait(Math.min(pause, flushMs)); // a full batch must not wake us: we may not write yet
                    } else if (!batchFull) {
                        wakeup.wait(flushMs); // a full batch (or a new setting) wakes us early
                    }
                } catch (InterruptedException e) {
                    return;
                }
                batchFull = false;
            }
            if (running) {
                spillIfTooFull();
                flush();
            }
        }
    }

    /** Change the batch size and/or the flush interval while running (null = keep). */
    public void configure(Integer newBatchSize, Integer newFlushMs) {
        if (newBatchSize != null) {
            batchSize = Math.max(1, newBatchSize);
        }
        if (newFlushMs != null) {
            flushMs = Math.max(10, newFlushMs);
        }
        synchronized (wakeup) {
            wakeup.notifyAll(); // the loop picks up the new interval at once
        }
    }

    // ---------------------------------------------------------------- schema

    private static final String[] SCHEMA = {
            "CREATE TABLE IF NOT EXISTS skier_day ("
                    + "resort_id INT NOT NULL, day_id INT NOT NULL, skier_id INT NOT NULL,"
                    + "vertical BIGINT NOT NULL, runs BIGINT NOT NULL,"
                    + "PRIMARY KEY (resort_id, day_id, skier_id))",
            "CREATE TABLE IF NOT EXISTS skier_lift ("
                    + "skier_id INT NOT NULL, lift_id INT NOT NULL, runs BIGINT NOT NULL,"
                    + "PRIMARY KEY (skier_id, lift_id))",
            "CREATE TABLE IF NOT EXISTS skier_resort ("
                    + "skier_id INT NOT NULL, resort_id INT NOT NULL, last_activity TIMESTAMPTZ NOT NULL,"
                    + "PRIMARY KEY (skier_id, resort_id))",
            "CREATE TABLE IF NOT EXISTS swipe_second (epoch_sec BIGINT PRIMARY KEY, swipes BIGINT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS processed_event (event_id TEXT PRIMARY KEY)",
            "CREATE TABLE IF NOT EXISTS skier_minute ("
                    + "epoch_minute BIGINT NOT NULL, skier_id INT NOT NULL,"
                    + "PRIMARY KEY (epoch_minute, skier_id))"
    };

    // the two secondary indexes on skier_day; created or dropped at startup by SKIER_DAY_INDEXES=on|off
    private static final String[] SKIER_DAY_INDEXES_ON = {
            "CREATE INDEX IF NOT EXISTS skier_day_leaderboard ON skier_day (resort_id, day_id, vertical DESC)",
            "CREATE INDEX IF NOT EXISTS skier_day_skier ON skier_day (skier_id)"
    };
    private static final String[] SKIER_DAY_INDEXES_OFF = {
            "DROP INDEX IF EXISTS skier_day_leaderboard",
            "DROP INDEX IF EXISTS skier_day_skier"
    };
    private final boolean skierDayIndexes;

    static final String[] TABLES = {"skier_day", "skier_lift", "skier_resort", "swipe_second", "skier_minute", "processed_event"};

    // several writers start at once: one at a time, so the CREATE ... IF NOT EXISTS statements never race
    private void tryCreateSchema() {
        synchronized (SCHEMA) {
            createSchema();
        }
    }

    private void createSchema() {
        try (Connection c = pool.getConnection(); Statement s = c.createStatement()) {
            for (String ddl : SCHEMA) {
                s.execute(ddl);
            }
            for (String ddl : skierDayIndexes ? SKIER_DAY_INDEXES_ON : SKIER_DAY_INDEXES_OFF) {
                s.execute(ddl);
            }
            schemaReady = true;
        } catch (SQLException e) {
            lastError = e.getMessage(); // retried by the next flush
        }
    }

    // ---------------------------------------------------------------- buffering

    /** Called once per accepted swipe. Cheap: parses the ids and appends to the in-memory list. */
    public void add(SwipeEvent event) {
        int resort;
        int day;
        int skier;
        try {
            resort = Integer.parseInt(event.resortID);
            day = Integer.parseInt(event.dayID);
            skier = Integer.parseInt(event.skierID);
        } catch (NumberFormatException e) {
            skippedEvents.incrementAndGet();
            return;
        }
        Integer lift = null;
        try {
            lift = event.liftID == null ? null : Integer.valueOf(event.liftID);
        } catch (NumberFormatException ignored) {
            // the lift is optional for the stats
        }
        Instant at;
        try {
            at = event.timestamp == null ? Instant.now() : Instant.parse(event.timestamp);
        } catch (RuntimeException e) {
            at = Instant.now();
        }
        Ev ev = new Ev(event, resort, day, skier, lift, at);

        // Backpressure: if the database is up but cannot keep pace, wait here (the aggregator thread then does not
        // acknowledge, the broker stops delivering, the backlog stays in the queue). If the breaker is open the
        // database is down: keep buffering (up to bufferLimit, then the DLQ) so the leaderboard stays live.
        if (backpressure > 0 && buffered.get() >= backpressure && breaker == BreakerState.CLOSED) {
            long waitStart = System.currentTimeMillis();
            while (running && buffered.get() >= backpressure && breaker == BreakerState.CLOSED) {
                try {
                    Thread.sleep(20);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
            backpressureWaits.incrementAndGet();
            backpressureWaitMs.addAndGet(System.currentTimeMillis() - waitStart);
        }

        boolean full;
        synchronized (lock) {
            current.add(ev);
            full = current.events.size() >= batchSize;
        }
        long waiting = buffered.incrementAndGet();
        long peak;
        while (waiting > (peak = peakBuffered.get()) && !peakBuffered.compareAndSet(peak, waiting)) {
            // another thread raised the peak first: try again
        }

        if (full) {
            synchronized (wakeup) {
                batchFull = true;
                wakeup.notifyAll();
            }
        }
    }

    // ---------------------------------------------------------------- flushing

    /**
     * Write everything buffered so far. Safe to call at any time; flushes never overlap.
     * Does nothing while a backoff or an open breaker says "not yet".
     */
    public synchronized void flush() {
        if (System.currentTimeMillis() < nextAttemptMs) {
            return;
        }
        Batch batch;
        synchronized (lock) {
            if (current.events.isEmpty()) {
                return;
            }
            batch = current;
            current = new Batch();
        }
        if (breaker == BreakerState.OPEN) {
            breaker = BreakerState.HALF_OPEN; // the cooldown is over: this flush is the trial
        }
        long started = System.currentTimeMillis();
        try {
            if (!schemaReady) {
                tryCreateSchema();
                if (!schemaReady) {
                    throw new SQLException("schema not ready: " + lastError);
                }
            }
            int fresh = write(batch);
            long done = System.currentTimeMillis();
            int n = batch.events.size();
            duplicateEvents.addAndGet(n - fresh);
            flushedEvents.addAndGet(n);
            buffered.addAndGet(-n);
            flushes.incrementAndGet();
            sumBatchEvents.addAndGet(n);
            lastFlushMs = done - started;
            flushTime.record(lastFlushMs);
            staleness.record(done - batch.oldestMs);
            consecutiveFailures = 0;
            breaker = BreakerState.CLOSED;
            nextAttemptMs = 0;
        } catch (SQLException | RuntimeException e) {
            flushFailures.incrementAndGet();
            lastError = String.valueOf(e.getMessage());
            consecutiveFailures++;

            // a batch the database rejects for a data reason will never succeed: after a few tries it goes to the DLQ
            if (e instanceof SQLException && isPoison((SQLException) e) && consecutiveFailures >= maxPoisonAttempts
                    && sendToDlq(batch)) {
                consecutiveFailures = 0;
                nextAttemptMs = 0;
                return;
            }
            synchronized (lock) {
                current.merge(batch); // try again with the next flush, after the backoff
            }
            lastBackoffMs = Math.min(MAX_BACKOFF_MS, BASE_BACKOFF_MS << Math.min(consecutiveFailures - 1, 10));
            long wait = lastBackoffMs;
            if (breaker == BreakerState.HALF_OPEN || consecutiveFailures >= breakerThreshold) {
                if (breaker != BreakerState.OPEN) {
                    breakerOpens.incrementAndGet();
                }
                breaker = BreakerState.OPEN;
                wait = Math.max(wait, breakerCooldownMs);
            }
            nextAttemptMs = System.currentTimeMillis() + wait;
        }
    }

    // SQLState class 22 (data), 23 (constraint), 42 (syntax / unknown column): retrying the same data cannot help
    private static boolean isPoison(SQLException e) {
        String state = e.getSQLState();
        return state != null && (state.startsWith("22") || state.startsWith("23") || state.startsWith("42"));
    }

    // the database has been unavailable so long that the buffer passed its limit: park the swipes in the DLQ
    private void spillIfTooFull() {
        if (buffered.get() <= bufferLimit) {
            return;
        }
        Batch batch;
        synchronized (lock) {
            if (current.events.size() <= bufferLimit) {
                return;
            }
            batch = current;
            current = new Batch();
        }
        if (!sendToDlq(batch)) {
            synchronized (lock) {
                current.merge(batch); // the broker is unreachable as well: keep them in memory
            }
        }
    }

    private boolean sendToDlq(Batch batch) {
        List<SwipeEvent> events = new ArrayList<>(batch.events.size());
        for (Ev ev : batch.events) {
            events.add(ev.src);
        }
        if (!dlq.publish(events)) {
            return false;
        }
        buffered.addAndGet(-events.size());
        dlqEvents.addAndGet(events.size());
        return true;
    }

    /** Put swipes back into the buffer (used to replay the DLQ). The standings in memory already include them. */
    public void replay(SwipeEvent event) {
        add(event);
    }

    // returns how many of the batch's swipes were new
    private int write(Batch batch) throws SQLException {
        try (Connection c = pool.getConnection()) {
            c.setAutoCommit(false);
            try {
                Set<String> fresh = insertProcessed(c, batch.events);
                int freshCount = fresh.size();
                Agg agg = new Agg();
                for (Ev ev : batch.events) {
                    if (fresh.remove(ev.id)) { // removed, so a repeated id inside the batch counts once
                        agg.add(ev);
                    }
                }
                upsertSkierDay(c, agg);
                upsertSkierLift(c, agg);
                upsertSkierResort(c, agg);
                upsertSwipeSecond(c, agg);
                insertSkierMinute(c, agg);
                c.commit();
                return freshCount;
            } catch (SQLException | RuntimeException e) {
                c.rollback();
                throw e;
            }
        }
    }

    // one statement: the ids the table did not have yet are inserted and returned
    private static Set<String> insertProcessed(Connection c, List<Ev> events) throws SQLException {
        String[] ids = new String[events.size()];
        for (int i = 0; i < ids.length; i++) {
            ids[i] = events.get(i).id;
        }
        Array array = c.createArrayOf("text", ids);
        Set<String> fresh = new HashSet<>();
        try (PreparedStatement ps = c.prepareStatement(
                "INSERT INTO processed_event (event_id) SELECT unnest(?::text[]) ON CONFLICT DO NOTHING RETURNING event_id")) {
            ps.setArray(1, array);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    fresh.add(rs.getString(1));
                }
            }
        } finally {
            array.free();
        }
        return fresh;
    }

    // keys are written in sorted order so concurrent writers could never deadlock on each other
    private static void upsertSkierDay(Connection c, Agg b) throws SQLException {
        String sql = "INSERT INTO skier_day (resort_id, day_id, skier_id, vertical, runs) VALUES (?,?,?,?,?) "
                + "ON CONFLICT (resort_id, day_id, skier_id) DO UPDATE SET "
                + "vertical = skier_day.vertical + EXCLUDED.vertical, runs = skier_day.runs + EXCLUDED.runs";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            for (Map.Entry<String, long[]> e : new TreeMap<>(b.skierDay).entrySet()) {
                String[] k = e.getKey().split("\\|");
                ps.setInt(1, Integer.parseInt(k[0]));
                ps.setInt(2, Integer.parseInt(k[1]));
                ps.setInt(3, Integer.parseInt(k[2]));
                ps.setLong(4, e.getValue()[0]);
                ps.setLong(5, e.getValue()[1]);
                ps.addBatch();
            }
            ps.executeBatch();
        }
    }

    private static void upsertSkierLift(Connection c, Agg b) throws SQLException {
        String sql = "INSERT INTO skier_lift (skier_id, lift_id, runs) VALUES (?,?,?) "
                + "ON CONFLICT (skier_id, lift_id) DO UPDATE SET runs = skier_lift.runs + EXCLUDED.runs";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            for (Map.Entry<String, Long> e : new TreeMap<>(b.skierLift).entrySet()) {
                String[] k = e.getKey().split("\\|");
                ps.setInt(1, Integer.parseInt(k[0]));
                ps.setInt(2, Integer.parseInt(k[1]));
                ps.setLong(3, e.getValue());
                ps.addBatch();
            }
            ps.executeBatch();
        }
    }

    private static void upsertSkierResort(Connection c, Agg b) throws SQLException {
        String sql = "INSERT INTO skier_resort (skier_id, resort_id, last_activity) VALUES (?,?,?) "
                + "ON CONFLICT (skier_id, resort_id) DO UPDATE SET "
                + "last_activity = GREATEST(skier_resort.last_activity, EXCLUDED.last_activity)";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            for (Map.Entry<String, Instant> e : new TreeMap<>(b.skierResort).entrySet()) {
                String[] k = e.getKey().split("\\|");
                ps.setInt(1, Integer.parseInt(k[0]));
                ps.setInt(2, Integer.parseInt(k[1]));
                ps.setTimestamp(3, Timestamp.from(e.getValue()));
                ps.addBatch();
            }
            ps.executeBatch();
        }
    }

    private static void upsertSwipeSecond(Connection c, Agg b) throws SQLException {
        String sql = "INSERT INTO swipe_second (epoch_sec, swipes) VALUES (?,?) "
                + "ON CONFLICT (epoch_sec) DO UPDATE SET swipes = swipe_second.swipes + EXCLUDED.swipes";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            for (Map.Entry<Long, Long> e : new TreeMap<>(b.swipeSecond).entrySet()) {
                ps.setLong(1, e.getKey());
                ps.setLong(2, e.getValue());
                ps.addBatch();
            }
            ps.executeBatch();
        }
    }

    private static void insertSkierMinute(Connection c, Agg b) throws SQLException {
        String sql = "INSERT INTO skier_minute (epoch_minute, skier_id) VALUES (?,?) ON CONFLICT DO NOTHING";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            for (String key : new TreeSet<>(b.skierMinute)) {
                String[] k = key.split("\\|");
                ps.setLong(1, Long.parseLong(k[0]));
                ps.setInt(2, Integer.parseInt(k[1]));
                ps.addBatch();
            }
            ps.executeBatch();
        }
    }

    // ---------------------------------------------------------------- lifecycle and status

    /** Forget the buffer, the failure state and the counters (not the histograms, not the tables: DbWriters does those). */
    public synchronized void reset() {
        synchronized (lock) {
            current = new Batch();
        }
        buffered.set(0);
        flushedEvents.set(0);
        flushes.set(0);
        flushFailures.set(0);
        skippedEvents.set(0);
        sumBatchEvents.set(0);
        peakBuffered.set(0);
        breakerOpens.set(0);
        dlqEvents.set(0);
        duplicateEvents.set(0);
        backpressureWaits.set(0);
        backpressureWaitMs.set(0);
        consecutiveFailures = 0;
        lastBackoffMs = 0;
        nextAttemptMs = 0;
        breaker = BreakerState.CLOSED;
        lastError = "";
        // the tables are emptied once by DbWriters.reset()
    }

    void setError(String message) {
        lastError = message;
    }

    public Map<String, Object> status() {
        Map<String, Object> status = new LinkedHashMap<>();
        status.put("dbBufferedEvents", buffered.get());
        status.put("dbFlushedEvents", flushedEvents.get());
        status.put("dbFlushes", flushes.get());
        status.put("dbFlushFailures", flushFailures.get());
        status.put("dbSkippedEvents", skippedEvents.get());
        status.put("dbLastFlushMs", lastFlushMs);
        status.put("dbBatchSize", batchSize);
        status.put("dbFlushIntervalMs", flushMs);
        long n = flushes.get();
        status.put("dbAvgEventsPerFlush", n == 0 ? 0 : sumBatchEvents.get() / n);
        status.put("dbPeakBuffered", peakBuffered.get());
        status.put("dbFlushTime", flushTime.snapshot());
        status.put("dbStaleness", staleness.snapshot()); // swipe created -> committed, worst swipe of each flush
        status.put("dbBreaker", breaker.name());
        status.put("dbBreakerOpens", breakerOpens.get());
        status.put("dbConsecutiveFailures", consecutiveFailures);
        status.put("dbLastBackoffMs", lastBackoffMs);
        status.put("dbDuplicateEventsSkipped", duplicateEvents.get());
        status.put("dbBackpressureWaits", backpressureWaits.get());
        status.put("dbBackpressureWaitMs", backpressureWaitMs.get());
        status.put("dlqEvents", dlqEvents.get());
        status.put("dbLastError", lastError);
        return status;
    }

    BreakerState breakerState() {
        return breaker;
    }

    /** Stop the timer and write what is left (the group closes the shared connection pool afterwards). */
    public void close() {
        running = false;
        flusher.interrupt();
        nextAttemptMs = 0;
        flush();
    }
}
