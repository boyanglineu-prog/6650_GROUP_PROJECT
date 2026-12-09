package consumer;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.LinkedHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.Map;

/**
 * The database writer pool: several DbWriter threads, each with its own buffer and flush loop, sharing one
 * connection pool. A swipe goes to the writer of its resort (resort % writers), so one writer sees all swipes
 * of a resort and the writers work in parallel on separate transactions.
 *
 * Every writer locks rows in sorted order, so two writers that touch the same row (a skier who rode in two
 * resorts, the same second) wait for each other but never deadlock.
 */
public class DbWriters {
    private final DbWriter[] writers;
    private final HikariDataSource pool;
    private final DeadLetterQueue dlq;
    private final LagStats flushTime = new LagStats();
    private final LagStats staleness = new LagStats();

    // Materialized views for the analytics endpoints: the answers of the full-table aggregations, precomputed.
    // Refreshed CONCURRENTLY (readers are never blocked), which needs a unique index on every view.
    private static final String[] VIEWS = {
            "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_skier_totals AS "
                    + "SELECT skier_id, SUM(vertical)::bigint AS vertical, SUM(runs)::bigint AS runs FROM skier_day GROUP BY skier_id",
            "CREATE UNIQUE INDEX IF NOT EXISTS mv_skier_totals_pk ON mv_skier_totals (skier_id)",
            "CREATE INDEX IF NOT EXISTS mv_skier_totals_top ON mv_skier_totals (vertical DESC, skier_id)",
            "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_resort_totals AS "
                    + "SELECT resort_id, SUM(runs)::bigint AS runs, SUM(vertical)::bigint AS vertical, "
                    + "COUNT(DISTINCT skier_id)::bigint AS distinct_skiers FROM skier_day GROUP BY resort_id",
            "CREATE UNIQUE INDEX IF NOT EXISTS mv_resort_totals_pk ON mv_resort_totals (resort_id)",
            "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_participation_runs AS "
                    + "SELECT CASE WHEN runs = 1 THEN '1' WHEN runs = 2 THEN '2' WHEN runs = 3 THEN '3' WHEN runs <= 5 THEN '4-5' "
                    + "WHEN runs <= 10 THEN '6-10' ELSE '11+' END AS bucket, COUNT(*)::bigint AS skiers "
                    + "FROM mv_skier_totals GROUP BY 1",
            "CREATE UNIQUE INDEX IF NOT EXISTS mv_participation_runs_pk ON mv_participation_runs (bucket)",
            "CREATE MATERIALIZED VIEW IF NOT EXISTS mv_participation_resorts AS "
                    + "SELECT n, COUNT(*)::bigint AS skiers FROM (SELECT skier_id, COUNT(*) AS n FROM skier_resort GROUP BY skier_id) t GROUP BY n",
            "CREATE UNIQUE INDEX IF NOT EXISTS mv_participation_resorts_pk ON mv_participation_resorts (n)"
    };
    // refresh order matters: mv_participation_runs is built from mv_skier_totals
    private static final String[] VIEW_NAMES = {"mv_skier_totals", "mv_resort_totals", "mv_participation_runs", "mv_participation_resorts"};

    private final ScheduledExecutorService viewRefresher = Executors.newSingleThreadScheduledExecutor(r -> {
        Thread t = new Thread(r, "mv-refresher");
        t.setDaemon(true);
        return t;
    });
    private volatile boolean viewsReady;
    private final AtomicLong viewRefreshes = new AtomicLong();
    private volatile long lastViewRefreshMs;
    private volatile String viewError = "";

    public DbWriters(Config config) {
        HikariConfig hikari = new HikariConfig();
        hikari.setJdbcUrl(config.dbUrl);
        hikari.setUsername(config.dbUser);
        hikari.setPassword(config.dbPassword);
        hikari.setMaximumPoolSize(Math.max(config.dbPoolSize, config.dbWriterThreads + 1)); // +1: reset and schema
        hikari.setConnectionTimeout(5_000);
        hikari.setInitializationFailTimeout(-1); // start even if the database is not reachable yet
        hikari.addDataSourceProperty("reWriteBatchedInserts", "true"); // turns a batch into multi-row INSERTs
        pool = new HikariDataSource(hikari);

        dlq = new DeadLetterQueue(config);
        writers = new DbWriter[config.dbWriterThreads];
        for (int i = 0; i < writers.length; i++) {
            writers[i] = new DbWriter(config, pool, dlq, flushTime, staleness, i);
        }
        if (config.mvRefreshSec > 0) {
            viewRefresher.scheduleWithFixedDelay(this::refreshViews, 1, config.mvRefreshSec, TimeUnit.SECONDS);
        }
    }

    // creates the views on the first run, then refreshes them one after the other; a failure is only recorded (retried next tick)
    private void refreshViews() {
        long started = System.currentTimeMillis();
        try (Connection c = pool.getConnection(); Statement s = c.createStatement()) {
            s.execute("SET work_mem = '64MB'"); // the DISTINCT count in mv_resort_totals sorts 400k rows: keep it in memory
            if (!viewsReady) {
                synchronized (DbWriters.class) {
                    for (String ddl : VIEWS) {
                        s.execute(ddl);
                    }
                }
                viewsReady = true;
            }
            for (String view : VIEW_NAMES) {
                s.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY " + view);
            }
            s.execute("RESET work_mem"); // this connection goes back to the pool: the writers keep the default
            lastViewRefreshMs = System.currentTimeMillis() - started;
            viewRefreshes.incrementAndGet();
            viewError = "";
        } catch (SQLException | RuntimeException e) {
            viewError = String.valueOf(e.getMessage());
        }
    }

    /** Buffer one accepted swipe in the writer that owns its resort. */
    public void add(SwipeEvent event) {
        writers[Math.floorMod(event.resortID.hashCode(), writers.length)].add(event);
    }

    /** Change the batch size / flush interval of every writer (null = keep). */
    public void configure(Integer batchSize, Integer flushMs) {
        for (DbWriter writer : writers) {
            writer.configure(batchSize, flushMs);
        }
    }

    /** Forget the buffers and empty the tables. Call it between test runs only. */
    public void reset() {
        for (DbWriter writer : writers) {
            writer.reset(); // waits for a flush in progress, then drops the buffer
        }
        flushTime.reset();
        staleness.reset();
        try (Connection c = pool.getConnection(); Statement s = c.createStatement()) {
            s.execute("TRUNCATE " + String.join(", ", DbWriter.TABLES));
        } catch (SQLException e) {
            writers[0].setError("reset failed: " + e.getMessage());
        }
        if (viewsReady) {
            refreshViews(); // the views must not keep the numbers of the previous test
        }
    }

    /** Move up to max swipes from the DLQ back into the database buffers. The standings in memory already include them. */
    public int replayDlq(int max) {
        return dlq.replay(max, event -> writers[Math.floorMod(event.resortID.hashCode(), writers.length)].replay(event));
    }

    /** Counters of all writers added together. */
    public Map<String, Object> status() {
        long bpWaits = 0, bpWaitMs = 0, dlqEvents = 0, breakerOpens = 0, duplicates = 0, buffered = 0, flushed = 0, flushes = 0, failures = 0, skipped = 0, peak = 0, lastFlush = 0;
        String error = "";
        DbWriter.BreakerState worst = DbWriter.BreakerState.CLOSED;
        long backoff = 0;
        int failuresInARow = 0;
        for (DbWriter writer : writers) {
            Map<String, Object> s = writer.status();
            buffered += (long) s.get("dbBufferedEvents");
            flushed += (long) s.get("dbFlushedEvents");
            flushes += (long) s.get("dbFlushes");
            failures += (long) s.get("dbFlushFailures");
            skipped += (long) s.get("dbSkippedEvents");
            peak += (long) s.get("dbPeakBuffered");
            lastFlush = Math.max(lastFlush, (long) s.get("dbLastFlushMs"));
            bpWaits += (long) s.get("dbBackpressureWaits");
            bpWaitMs += (long) s.get("dbBackpressureWaitMs");
            dlqEvents += (long) s.get("dlqEvents");
            breakerOpens += (long) s.get("dbBreakerOpens");
            duplicates += (long) s.get("dbDuplicateEventsSkipped");
            backoff = Math.max(backoff, (long) s.get("dbLastBackoffMs"));
            failuresInARow = Math.max(failuresInARow, (int) s.get("dbConsecutiveFailures"));
            if (writer.breakerState().compareTo(worst) > 0) {
                worst = writer.breakerState(); // OPEN beats HALF_OPEN beats CLOSED
            }
            if (error.isEmpty()) {
                error = (String) s.get("dbLastError");
            }
        }
        Map<String, Object> status = new LinkedHashMap<>();
        status.put("dbWriterThreads", writers.length);
        status.put("dbBufferedEvents", buffered);
        status.put("dbFlushedEvents", flushed);
        status.put("dbFlushes", flushes);
        status.put("dbFlushFailures", failures);
        status.put("dbSkippedEvents", skipped);
        status.put("dbLastFlushMs", lastFlush);
        Map<String, Object> first = writers[0].status();
        status.put("dbBatchSize", first.get("dbBatchSize"));
        status.put("dbFlushIntervalMs", first.get("dbFlushIntervalMs"));
        status.put("dbAvgEventsPerFlush", flushes == 0 ? 0 : flushed / flushes);
        status.put("dbPeakBuffered", peak);
        status.put("dbFlushTime", flushTime.snapshot());
        status.put("dbStaleness", staleness.snapshot()); // swipe created -> committed, worst swipe of each flush
        status.put("dbBreaker", worst.name());           // the worst state of any writer
        status.put("dbBreakerOpens", breakerOpens);
        status.put("dbConsecutiveFailures", failuresInARow);
        status.put("dbLastBackoffMs", backoff);
        status.put("dbDuplicateEventsSkipped", duplicates); // swipes the database already had
        status.put("dbBackpressureWaits", bpWaits);       // times a swipe had to wait because the database was behind
        status.put("dbBackpressureWaitMs", bpWaitMs);
        status.put("dlqEvents", dlqEvents);              // swipes sent to skitrak.dlq
        status.put("dlqPublished", dlq.getPublished());
        status.put("dlqReplayed", dlq.getReplayed());
        status.put("dlqDepth", dlq.depth());
        status.put("viewRefreshes", viewRefreshes.get());
        status.put("viewLastRefreshMs", lastViewRefreshMs);
        status.put("viewLastError", viewError);
        status.put("dbLastError", error);
        return status;
    }

    /** Write what is left in every buffer, then close the connections. */
    public void close() {
        viewRefresher.shutdownNow();
        for (DbWriter writer : writers) {
            writer.close();
        }
        dlq.close();
        pool.close();
    }
}
