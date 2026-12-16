package util;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * The concierge job table in PostgreSQL: the servlet inserts a job, the agent node completes it, any servlet node reads it.
 * The pool is small and separate from the read-only stats pool (StatsDao), so a flood of concierge requests cannot take
 * the connections of the stats endpoints.
 *
 * created_ms is taken from the DATABASE clock, so the agent (another node) measures the age of a job on the same clock.
 */
public class JobStore {
    private static final String COLUMNS = "job_id, kind, conversation_id, status, skier_id, answer, degraded, fallback_reason, error, "
            + "llm_calls, retries, tokens_in, tokens_out, cost_usd, created_ms, started_ms, finished_ms";

    private final HikariDataSource pool;

    public JobStore(String url, String user, String password, int poolSize) {
        HikariConfig config = new HikariConfig();
        config.setDriverClassName("org.postgresql.Driver");
        config.setJdbcUrl(url);
        config.setUsername(user);
        config.setPassword(password);
        config.setMaximumPoolSize(poolSize);
        config.setConnectionTimeout(2_000);
        config.setInitializationFailTimeout(-1); // the servlet starts even if the database is down
        this.pool = new HikariDataSource(config);
    }

    public void ensureSchema() throws SQLException {
        try (Connection c = pool.getConnection(); Statement s = c.createStatement()) {
            s.execute("CREATE TABLE IF NOT EXISTS concierge_job ("
                    + "job_id TEXT PRIMARY KEY, kind TEXT NOT NULL, skier_id INT NOT NULL, resort_id INT, day_id INT,"
                    + "question TEXT, status TEXT NOT NULL, answer TEXT, degraded BOOLEAN NOT NULL DEFAULT FALSE,"
                    + "fallback_reason TEXT, error TEXT, llm_calls INT NOT NULL DEFAULT 0, retries INT NOT NULL DEFAULT 0,"
                    + "tokens_in INT NOT NULL DEFAULT 0, tokens_out INT NOT NULL DEFAULT 0, cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,"
                    + "created_ms BIGINT NOT NULL, started_ms BIGINT, finished_ms BIGINT)");
            // tables made by an earlier version have no conversation_id (and still have an unused friend_id column: harmless)
            s.execute("ALTER TABLE concierge_job ADD COLUMN IF NOT EXISTS conversation_id TEXT");
            s.execute("CREATE INDEX IF NOT EXISTS concierge_job_conversation ON concierge_job (conversation_id, skier_id)");
            s.execute("CREATE INDEX IF NOT EXISTS concierge_job_created ON concierge_job (created_ms)");
        }
    }

    /** A new job, status queued. Run BEFORE the message is published, so the agent always finds the row. */
    public void insert(String jobId, String kind, String conversationId, int skierId, Integer resortId, Integer dayId, String question)
            throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "INSERT INTO concierge_job (job_id, kind, conversation_id, skier_id, resort_id, day_id, question, status, created_ms) "
                             + "VALUES (?,?,?,?,?,?,?,'queued',(EXTRACT(EPOCH FROM clock_timestamp())*1000)::bigint)")) {
            ps.setString(1, jobId);
            ps.setString(2, kind);
            ps.setString(3, conversationId);
            ps.setInt(4, skierId);
            setNullableInt(ps, 5, resortId);
            setNullableInt(ps, 6, dayId);
            ps.setString(7, question);
            ps.executeUpdate();
        }
    }

    /** Is there a conversation with this id that belongs to this skier? (it exists once its first job does) */
    public boolean conversationExists(String conversationId, int skierId) throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT 1 FROM concierge_job WHERE conversation_id = ? AND skier_id = ? LIMIT 1")) {
            ps.setString(1, conversationId);
            ps.setInt(2, skierId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    /** One job, or null if there is none with that id. */
    public Map<String, Object> get(String jobId) throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement("SELECT " + COLUMNS + " FROM concierge_job WHERE job_id = ?")) {
            ps.setString(1, jobId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? row(rs) : null;
            }
        }
    }

    /** Of these jobs, the ones that are finished (done or failed), by job id: ONE query for all the waiting requests. */
    public Map<String, Map<String, Object>> findFinished(Collection<String> jobIds) throws SQLException {
        Map<String, Map<String, Object>> out = new HashMap<>();
        if (jobIds.isEmpty()) {
            return out;
        }
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement("SELECT " + COLUMNS
                     + " FROM concierge_job WHERE job_id = ANY (?) AND status IN ('done','failed')")) {
            Array ids = c.createArrayOf("text", jobIds.toArray());
            ps.setArray(1, ids);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Map<String, Object> row = row(rs);
                    out.put((String) row.get("jobId"), row);
                }
            }
        }
        return out;
    }

    /** Mark a job failed unless the agent already finished it (used when the message could not be published). */
    public void failIfOpen(String jobId, String error) throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "UPDATE concierge_job SET status='failed', error=?, finished_ms=(EXTRACT(EPOCH FROM clock_timestamp())*1000)::bigint "
                             + "WHERE job_id=? AND status IN ('queued','running')")) {
            ps.setString(1, error);
            ps.setString(2, jobId);
            ps.executeUpdate();
        }
    }

    public void close() {
        pool.close();
    }

    private static void setNullableInt(PreparedStatement ps, int index, Integer value) throws SQLException {
        if (value == null) {
            ps.setNull(index, Types.INTEGER);
        } else {
            ps.setInt(index, value);
        }
    }

    private static Map<String, Object> row(ResultSet rs) throws SQLException {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("jobId", rs.getString("job_id"));
        m.put("kind", rs.getString("kind"));
        m.put("conversationId", rs.getString("conversation_id"));
        m.put("status", rs.getString("status"));
        m.put("skierID", rs.getInt("skier_id"));
        m.put("answer", rs.getString("answer"));
        m.put("degraded", rs.getBoolean("degraded"));
        m.put("fallbackReason", rs.getString("fallback_reason"));
        m.put("error", rs.getString("error"));
        m.put("llmCalls", rs.getInt("llm_calls"));
        m.put("retries", rs.getInt("retries"));
        m.put("tokensIn", rs.getInt("tokens_in"));
        m.put("tokensOut", rs.getInt("tokens_out"));
        m.put("costUsd", rs.getDouble("cost_usd"));
        long created = rs.getLong("created_ms");
        long finished = rs.getLong("finished_ms");
        m.put("latencyMs", rs.wasNull() ? null : finished - created); // time from creation to the answer, on the database clock
        return m;
    }
}
