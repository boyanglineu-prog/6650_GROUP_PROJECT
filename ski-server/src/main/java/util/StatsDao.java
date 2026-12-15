package util;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

import com.google.gson.reflect.TypeToken;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;

/**
 * Read-only queries over the tables the consumer writes (skier_day, skier_lift, skier_resort, swipe_second, skier_minute).
 * Every method opens a connection from the pool and returns plain maps/lists that Gson turns into JSON.
 */
public class StatsDao {
    private final HikariDataSource pool;
    // after 5 failed connection attempts in a row the reads fail at once for 5 s, instead of each request waiting for the timeout
    private final CircuitBreaker breaker = new CircuitBreaker(5, 5_000);

    // result caches: the leaderboard changes with every flush, so it is cached for 1 s by default; "active skiers" scans many rows, 5 s.
    // Both can be set in the environment (LEADERBOARD_CACHE_TTL_MS, ACTIVE_CACHE_TTL_MS); 0 = that cache is off
    private final long leaderboardTtlMs;
    private final long activeSkiersTtlMs;
    private final ResultCache<String, List<Map<String, Object>>> leaderboardCache;
    private final ResultCache<String, Long> activeSkiersCache;

    // Assignment 4 switch: cache of GET /skiers/{id}/stats, per node, keyed by skier id. TTL 0 = off (every request reads the database)
    private final long skierStatsTtlMs;
    private final ResultCache<Integer, Map<String, Object>> skierStatsCache;
    // the Redis cache node, or null: then the three caches above live in this server's memory (one copy per node)
    private final RedisCacheClient redis;

    public StatsDao(String url, String user, String password, int poolSize, long skierStatsTtlMs, int skierStatsCacheMax) {
        this(url, user, password, poolSize, skierStatsTtlMs, skierStatsCacheMax, null);
    }

    public StatsDao(String url, String user, String password, int poolSize, long skierStatsTtlMs, int skierStatsCacheMax,
                    RedisCacheClient redis) {
        this.skierStatsTtlMs = Math.max(0, skierStatsTtlMs);
        this.leaderboardTtlMs = parseTtlMs(System.getenv("LEADERBOARD_CACHE_TTL_MS"), TimeUnit.SECONDS.toMillis(1));
        this.activeSkiersTtlMs = parseTtlMs(System.getenv("ACTIVE_CACHE_TTL_MS"), TimeUnit.SECONDS.toMillis(5));
        this.redis = redis;
        if (redis == null) {
            this.skierStatsCache = new TtlCache<>(Math.max(1, skierStatsCacheMax));
            this.leaderboardCache = new TtlCache<>(1_000);
            this.activeSkiersCache = new TtlCache<>(1_000);
        } else {
            // one shared copy in Redis; the key starts with the cache's name
            this.skierStatsCache = new RedisTtlCache<>(redis, "ski:stats:", new TypeToken<Map<String, Object>>() { }.getType());
            this.leaderboardCache = new RedisTtlCache<>(redis, "ski:lb:", new TypeToken<List<Map<String, Object>>>() { }.getType());
            this.activeSkiersCache = new RedisTtlCache<>(redis, "ski:active:", Long.class);
        }
        HikariConfig config = new HikariConfig();
        config.setDriverClassName("org.postgresql.Driver"); // named explicitly: inside Tomcat the driver is not found by DriverManager scanning
        config.setJdbcUrl(url);
        config.setUsername(user);
        config.setPassword(password);
        config.setMaximumPoolSize(poolSize);
        config.setConnectionTimeout(2_000);
        config.setReadOnly(true);
        config.setInitializationFailTimeout(-1); // the servlet starts even if the database is down; requests then get 503
        this.pool = new HikariDataSource(config);
    }

    /** A TTL from the environment: a number of milliseconds; empty or not a number gives the default; negative counts as 0 (off). */
    public static long parseTtlMs(String value, long fallback) {
        if (value == null || value.trim().isEmpty()) {
            return fallback;
        }
        try {
            return Math.max(0, Long.parseLong(value.trim()));
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    /** Cache counters, shown in /metrics. */
    public Map<String, Object> cacheStats() {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("backend", redis == null ? "local" : "redis");
        if (redis != null) {
            out.putAll(redis.stats());
        }
        out.put("skierStatsTtlMs", skierStatsTtlMs);
        out.put("leaderboardTtlMs", leaderboardTtlMs);
        out.put("activeSkiersTtlMs", activeSkiersTtlMs);
        out.put("skierStatsHits", skierStatsCache.getHits());
        out.put("skierStatsMisses", skierStatsCache.getMisses());
        out.put("leaderboardHits", leaderboardCache.getHits());
        out.put("leaderboardMisses", leaderboardCache.getMisses());
        out.put("activeSkiersHits", activeSkiersCache.getHits());
        out.put("activeSkiersMisses", activeSkiersCache.getMisses());
        // requests that shared another request's query instead of running their own (stampede protection)
        out.put("coalesced", skierStatsCache.getCoalesced() + leaderboardCache.getCoalesced() + activeSkiersCache.getCoalesced());
        return out;
    }

    // every query takes its connection here: the breaker decides first, and learns from the outcome
    private Connection connection() throws SQLException {
        breaker.beforeCall();
        try {
            Connection c = pool.getConnection();
            breaker.onSuccess();
            return c;
        } catch (SQLException e) {
            breaker.onFailure();
            throw e;
        }
    }

    /** Breaker counters, shown in /metrics. */
    public Map<String, Object> breakerStats() {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("state", breaker.getState().name());
        out.put("opens", breaker.getOpens());
        out.put("rejectedCalls", breaker.getRejected());
        return out;
    }

    public void close() {
        pool.close();
        if (redis != null) {
            redis.close();
        }
    }

    // ---------------------------------------------------------------- core queries

    /**
     * Query 1 as the API serves it: from the cache when the TTL is above 0 (an answer may be up to the TTL old),
     * otherwise straight from the database. Returns null if the skier has no rides (not cached).
     */
    public Map<String, Object> skierStats(int skierId) throws SQLException {
        if (skierStatsTtlMs <= 0) {
            return skierStatsFresh(skierId);
        }
        try {
            return skierStatsCache.get(skierId, skierStatsTtlMs, () -> skierStatsFresh(skierId));
        } catch (SQLException | RuntimeException e) {
            throw e;
        } catch (Exception e) {
            throw new SQLException(e);
        }
    }

    /** Query 1 straight from the database, never cached (GET /metrics uses it, so its timing is the real query time). */
    public Map<String, Object> skierStatsFresh(int skierId) throws SQLException {
        long totalRuns = 0;
        long totalVertical = 0;
        List<Map<String, Object>> perResortDay = new ArrayList<>();
        try (Connection c = connection()) {
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT resort_id, day_id, runs, vertical FROM skier_day WHERE skier_id = ? ORDER BY resort_id, day_id")) {
                ps.setInt(1, skierId);
                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        Map<String, Object> row = new LinkedHashMap<>();
                        row.put("resortID", rs.getInt(1));
                        row.put("dayID", rs.getInt(2));
                        row.put("runs", rs.getLong(3));
                        row.put("vertical", rs.getLong(4));
                        totalRuns += rs.getLong(3);
                        totalVertical += rs.getLong(4);
                        perResortDay.add(row);
                    }
                }
            }
            if (perResortDay.isEmpty()) {
                return null;
            }
            Integer favoriteLift = null;
            long favoriteLiftRuns = 0;
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT lift_id, runs FROM skier_lift WHERE skier_id = ? ORDER BY runs DESC, lift_id LIMIT 1")) {
                ps.setInt(1, skierId);
                try (ResultSet rs = ps.executeQuery()) {
                    if (rs.next()) {
                        favoriteLift = rs.getInt(1);
                        favoriteLiftRuns = rs.getLong(2);
                    }
                }
            }
            Map<String, Object> stats = new LinkedHashMap<>();
            stats.put("skierID", skierId);
            stats.put("totalRuns", totalRuns);
            stats.put("totalVertical", totalVertical);
            stats.put("favoriteLift", favoriteLift);
            stats.put("favoriteLiftRuns", favoriteLiftRuns);
            stats.put("perResortDay", perResortDay);
            return stats;
        }
    }

    /** Query 2: top-N skiers of a resort on a day, ordered by vertical. */
    public List<Map<String, Object>> leaderboard(int resortId, int dayId, int n) throws Exception {
        if (leaderboardTtlMs <= 0) {
            return queryLeaderboard(resortId, dayId, n); // cache off: every request reads the database
        }
        return leaderboardCache.get(resortId + ":" + dayId + ":" + n, leaderboardTtlMs, () -> queryLeaderboard(resortId, dayId, n));
    }

    private List<Map<String, Object>> queryLeaderboard(int resortId, int dayId, int n) throws SQLException {
        List<Map<String, Object>> rows = new ArrayList<>();
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT skier_id, vertical, runs FROM skier_day WHERE resort_id = ? AND day_id = ? "
                             + "ORDER BY vertical DESC, skier_id LIMIT ?")) {
            ps.setInt(1, resortId);
            ps.setInt(2, dayId);
            ps.setInt(3, n);
            try (ResultSet rs = ps.executeQuery()) {
                int rank = 1;
                while (rs.next()) {
                    Map<String, Object> row = new LinkedHashMap<>();
                    row.put("rank", rank++);
                    row.put("skierID", rs.getInt(1));
                    row.put("vertical", rs.getLong(2));
                    row.put("runs", rs.getLong(3));
                    rows.add(row);
                }
            }
        }
        return rows;
    }

    /** Query 3: the resorts a skier visited, with the time of the last activity. */
    public List<Map<String, Object>> resortsVisited(int skierId) throws SQLException {
        List<Map<String, Object>> rows = new ArrayList<>();
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT resort_id, last_activity FROM skier_resort WHERE skier_id = ? ORDER BY last_activity DESC")) {
            ps.setInt(1, skierId);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Map<String, Object> row = new LinkedHashMap<>();
                    row.put("resortID", rs.getInt(1));
                    row.put("lastActivity", rs.getTimestamp(2).toInstant().toString());
                    rows.add(row);
                }
            }
        }
        return rows;
    }

    /** Query 4: how many different skiers were active between two instants (inclusive, minute resolution). */
    public long activeSkiers(Instant start, Instant end) throws Exception {
        long fromMinute = start.getEpochSecond() / 60;
        long toMinute = end.getEpochSecond() / 60;
        if (activeSkiersTtlMs <= 0) {
            return queryActiveSkiers(fromMinute, toMinute); // cache off
        }
        return activeSkiersCache.get(fromMinute + ":" + toMinute, activeSkiersTtlMs, () -> queryActiveSkiers(fromMinute, toMinute));
    }

    private long queryActiveSkiers(long fromMinute, long toMinute) throws SQLException {
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT COUNT(DISTINCT skier_id) FROM skier_minute WHERE epoch_minute BETWEEN ? AND ?")) {
            ps.setLong(1, fromMinute);
            ps.setLong(2, toMinute);
            try (ResultSet rs = ps.executeQuery()) {
                rs.next();
                return rs.getLong(1);
            }
        }
    }

    // ---------------------------------------------------------------- defaults for the metrics endpoint

    /** The first and last minute that has any activity, as instants; null if the table is empty. */
    public Instant[] activityRange() throws SQLException {
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement("SELECT MIN(epoch_minute), MAX(epoch_minute) FROM skier_minute");
             ResultSet rs = ps.executeQuery()) {
            rs.next();
            long min = rs.getLong(1);
            if (rs.wasNull()) {
                return null;
            }
            long max = rs.getLong(2);
            return new Instant[]{Instant.ofEpochSecond(min * 60), Instant.ofEpochSecond(max * 60 + 59)};
        }
    }

    /** The day with the most rows for a resort (so the default leaderboard is not empty); 1 if there is no data. */
    public int busiestDay(int resortId) throws SQLException {
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT day_id FROM skier_day WHERE resort_id = ? GROUP BY day_id ORDER BY COUNT(*) DESC LIMIT 1")) {
            ps.setInt(1, resortId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getInt(1) : 1;
            }
        }
    }

    /** The skier with the most vertical overall; -1 if there is no data. */
    public int topSkierId() throws SQLException {
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT skier_id FROM mv_skier_totals ORDER BY vertical DESC, skier_id LIMIT 1");
             ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getInt(1) : -1;
        }
    }

    // ---------------------------------------------------------------- analytics

    /** Swipes per second (last 'limit' seconds with activity) and per minute. */
    public Map<String, Object> swipeRates(int limit) throws SQLException {
        Map<String, Object> out = new LinkedHashMap<>();
        try (Connection c = connection()) {
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT COUNT(*), COALESCE(SUM(swipes),0), COALESCE(MAX(swipes),0) FROM swipe_second");
                 ResultSet rs = ps.executeQuery()) {
                rs.next();
                long seconds = rs.getLong(1);
                long swipes = rs.getLong(2);
                out.put("totalSwipes", swipes);
                out.put("secondsWithActivity", seconds);
                out.put("averagePerSecond", seconds == 0 ? 0 : Math.round(swipes * 10.0 / seconds) / 10.0);
                out.put("peakPerSecond", rs.getLong(3));
            }
            List<Map<String, Object>> perMinute = new ArrayList<>();
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT epoch_sec / 60 AS minute, SUM(swipes) FROM swipe_second GROUP BY minute ORDER BY minute");
                 ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Map<String, Object> row = new LinkedHashMap<>();
                    row.put("minute", Instant.ofEpochSecond(rs.getLong(1) * 60).toString());
                    row.put("swipes", rs.getLong(2));
                    perMinute.add(row);
                }
            }
            out.put("perMinute", perMinute);
            List<Map<String, Object>> perSecond = new ArrayList<>();
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT epoch_sec, swipes FROM (SELECT epoch_sec, swipes FROM swipe_second ORDER BY epoch_sec DESC LIMIT ?) t "
                            + "ORDER BY epoch_sec")) {
                ps.setInt(1, limit);
                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        Map<String, Object> row = new LinkedHashMap<>();
                        row.put("second", Instant.ofEpochSecond(rs.getLong(1)).toString());
                        row.put("swipes", rs.getLong(2));
                        perSecond.add(row);
                    }
                }
            }
            out.put("perSecondLast" + limit, perSecond);
        }
        return out;
    }

    /** Most active skiers: top N by total vertical. */
    public List<Map<String, Object>> topSkiers(int n) throws SQLException {
        List<Map<String, Object>> rows = new ArrayList<>();
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT skier_id, vertical, runs FROM mv_skier_totals ORDER BY vertical DESC, skier_id LIMIT ?")) {
            ps.setInt(1, n);
            try (ResultSet rs = ps.executeQuery()) {
                int rank = 1;
                while (rs.next()) {
                    Map<String, Object> row = new LinkedHashMap<>();
                    row.put("rank", rank++);
                    row.put("skierID", rs.getInt(1));
                    row.put("vertical", rs.getLong(2));
                    row.put("runs", rs.getLong(3));
                    rows.add(row);
                }
            }
        }
        return rows;
    }

    /** Most active resorts: top N by number of runs. */
    public List<Map<String, Object>> topResorts(int n) throws SQLException {
        List<Map<String, Object>> rows = new ArrayList<>();
        try (Connection c = connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT resort_id, runs, vertical, distinct_skiers FROM mv_resort_totals ORDER BY runs DESC, resort_id LIMIT ?")) {
            ps.setInt(1, n);
            try (ResultSet rs = ps.executeQuery()) {
                int rank = 1;
                while (rs.next()) {
                    Map<String, Object> row = new LinkedHashMap<>();
                    row.put("rank", rank++);
                    row.put("resortID", rs.getInt(1));
                    row.put("runs", rs.getLong(2));
                    row.put("vertical", rs.getLong(3));
                    row.put("distinctSkiers", rs.getLong(4));
                    rows.add(row);
                }
            }
        }
        return rows;
    }

    /** Participation patterns: how many skiers took 1, 2, 3, 4-5, 6-10, 11+ runs, and how many resorts skiers visited. */
    public Map<String, Object> participation() throws SQLException {
        Map<String, Object> out = new LinkedHashMap<>();
        try (Connection c = connection()) {
            Map<String, Long> byRuns = new LinkedHashMap<>();
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT bucket, skiers FROM mv_participation_runs");
                 ResultSet rs = ps.executeQuery()) {
                Map<String, Long> found = new LinkedHashMap<>();
                while (rs.next()) {
                    found.put(rs.getString(1), rs.getLong(2));
                }
                for (String bucket : new String[]{"1", "2", "3", "4-5", "6-10", "11+"}) {
                    byRuns.put(bucket, found.getOrDefault(bucket, 0L));
                }
            }
            out.put("skiersByRunCount", byRuns);

            Map<String, Long> byResorts = new LinkedHashMap<>();
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT n, skiers FROM mv_participation_resorts ORDER BY n");
                 ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    byResorts.put(rs.getInt(1) + (rs.getInt(1) == 1 ? " resort" : " resorts"), rs.getLong(2));
                }
            }
            out.put("skiersByResortsVisited", byResorts);
        }
        return out;
    }

    // ---------------------------------------------------------------- timing helper

    /** Runs a query and wraps its result as {"ms": time, "result": ...}, so the metrics show how long each query took. */
    public static <T> Map<String, Object> timed(Callable<T> query) throws Exception {
        long start = System.nanoTime();
        T result = query.call();
        double ms = (System.nanoTime() - start) / 1_000_000.0;
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("ms", Math.round(ms * 10) / 10.0);
        out.put("result", result);
        return out;
    }

    /** Parses ISO-8601 ("2026-11-15T10:00:00Z") or epoch seconds; throws IllegalArgumentException otherwise. */
    public static Instant parseInstant(String text) {
        try {
            return text.matches("\\d+") ? Instant.ofEpochSecond(Long.parseLong(text)) : Instant.parse(text);
        } catch (RuntimeException e) {
            throw new IllegalArgumentException("not a time: " + text);
        }
    }
}
