package util;

import com.google.gson.Gson;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.MessageProperties;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeoutException;

/**
 * The concierge of THIS server, shared by its two front doors: the HTTP endpoint (ConciergeServlet) and the WebSocket
 * (ConciergeSocket). Whichever door a question comes in by, it is validated, limited, turned into a job row and a job
 * message the same way; the answer comes back through the one JobWaiter. The servers only accept jobs and deliver answers;
 * the protection of the model call is on the agent node.
 */
public class ConciergeService {
    public static final String QUEUE = "concierge.jobs";

    /** A question, as JSON from either front door. requestId is the WebSocket client's own label for it (echoed back). */
    public static class Req {
        public String requestId;
        public String kind;
        public Integer skierID;
        public String conversationId;   // optional: continue a conversation (an id the server returned earlier); absent = start a new one
        public Integer resortID;
        public Integer dayID;
        public String question;
    }

    /** The result of submit(): a job id, or an HTTP-style error code with a message. */
    public static class Outcome {
        public final int code;          // 0 = accepted
        public final String message;
        public final String jobId;
        public final String conversationId; // the conversation this question belongs to (null for a recap)
        public final int retryAfterSec; // for 429 and 503

        private Outcome(int code, String message, String jobId, String conversationId, int retryAfterSec) {
            this.code = code;
            this.message = message;
            this.jobId = jobId;
            this.conversationId = conversationId;
            this.retryAfterSec = retryAfterSec;
        }

        public boolean ok() {
            return code == 0;
        }

        static Outcome accepted(String jobId, String conversationId) {
            return new Outcome(0, null, jobId, conversationId, 0);
        }

        static Outcome error(int code, String message, int retryAfterSec) {
            return new Outcome(code, message, null, null, retryAfterSec);
        }
    }

    private static volatile ConciergeService instance;

    /** null until a servlet has started it (load-on-startup) */
    public static ConciergeService get() {
        return instance;
    }

    public static synchronized ConciergeService start() {
        if (instance == null) {
            instance = new ConciergeService();
        }
        return instance;
    }

    public static synchronized void stop() {
        if (instance != null) {
            instance.close();
            instance = null;
        }
    }

    private final Gson gson = new Gson();
    private ChannelPool channelPool;
    private JobStore store;
    private JobWaiter waiter;
    private RateLimiter limiter;
    private int queueMax;
    private boolean notifyOn;
    private String serverId;
    private ResultListener resultListener;
    private int wsMaxInFlight;
    private int wsPingSec;

    // the queue length is read at most every 250 ms, not for every request
    private volatile long depthReadAtMs;
    private volatile int depthCached;

    private ConciergeService() {
        String dbUrl = env("DB_URL", "");
        if (dbUrl.isEmpty()) {
            return; // no database: every question answers 503
        }
        queueMax = Integer.parseInt(env("CONCIERGE_QUEUE_MAX", "2000"));
        wsMaxInFlight = Integer.parseInt(env("CONCIERGE_WS_MAX_INFLIGHT", "5"));
        wsPingSec = Integer.parseInt(env("CONCIERGE_WS_PING_SEC", "55"));
        limiter = new RateLimiter(Double.parseDouble(env("CONCIERGE_RATE_PER_SEC", "50")),
                Integer.parseInt(env("CONCIERGE_RATE_BURST", "100")));
        store = new JobStore(dbUrl, env("DB_USER", "ski"), env("DB_PASSWORD", ""),
                Integer.parseInt(env("CONCIERGE_DB_POOL", "3")));
        try {
            store.ensureSchema();
        } catch (SQLException e) {
            // the database may come up later; the first question creates the table again
        }
        // an own channel pool: a flood of concierge jobs cannot take the channels of the swipe ingest
        channelPool = new ChannelPool(env("RABBITMQ_HOST", "localhost"), Integer.parseInt(env("RABBITMQ_PORT", "5672")),
                env("RABBITMQ_USER", "guest"), env("RABBITMQ_PASSWORD", "guest"),
                Integer.parseInt(env("CONCIERGE_CHANNELS", "10")));
        channelPool.setSetup(ch -> ch.queueDeclare(QUEUE, true, false, false, null)); // durable, plain queue
        try {
            channelPool.init();
        } catch (IOException | TimeoutException e) {
            // borrowChannel() reconnects on a later question
        }
        String notifyMode = env("CONCIERGE_NOTIFY", "off");
        boolean only = "only".equalsIgnoreCase(notifyMode); // the answer comes in the agent's message; the job table is never read
        notifyOn = only || "on".equalsIgnoreCase(notifyMode);
        // with notifications the poll is only a fallback, so it can be slow (fewer database queries)
        long pollMs = only ? 200 : notifyOn ? Long.parseLong(env("CONCIERGE_FALLBACK_POLL_MS", "1000"))
                : Long.parseLong(env("CONCIERGE_POLL_MS", "150"));
        waiter = new JobWaiter(store, Long.parseLong(env("CONCIERGE_WAIT_MS", "15000")), pollMs,
                Integer.parseInt(env("CONCIERGE_MAX_WAITING", "200")), !only);
        if (notifyOn) {
            serverId = hostName() + "-" + Integer.toHexString(new java.util.Random().nextInt(0xFFFFFF));
            resultListener = new ResultListener(env("RABBITMQ_HOST", "localhost"), Integer.parseInt(env("RABBITMQ_PORT", "5672")),
                    env("RABBITMQ_USER", "guest"), env("RABBITMQ_PASSWORD", "guest"), serverId, waiter::complete);
            resultListener.start();
        }
    }

    public boolean ready() {
        return store != null && channelPool != null && waiter != null;
    }

    public JobStore store() {
        return store;
    }

    public JobWaiter waiter() {
        return waiter;
    }

    public int wsMaxInFlight() {
        return wsMaxInFlight;
    }

    public int wsPingSec() {
        return wsPingSec;
    }

    private void close() {
        if (resultListener != null) {
            resultListener.close();
        }
        if (waiter != null) {
            waiter.close();
        }
        if (channelPool != null) {
            channelPool.close();
        }
        if (store != null) {
            store.close();
        }
    }

    /**
     * Accept a question: rate limit, validate, shed load, insert the job row (queued), publish the job message.
     * holdsConnection: the caller will wait for the answer on an open connection (counts against the waiting cap).
     */
    public Outcome submit(String client, Req r, boolean holdsConnection) {
        if (!ready()) {
            return Outcome.error(503, "concierge not configured", 0);
        }
        if (!limiter.tryAcquire(client)) {
            return Outcome.error(429, "rate limit exceeded", 1);
        }
        String invalid = validate(r);
        if (invalid != null) {
            return Outcome.error(400, invalid, 0);
        }
        // admission control: shed load before creating work
        if (holdsConnection && waiter.isFull()) {
            return Outcome.error(503, "too many requests are waiting", 2);
        }
        int depth = queueDepth();
        if (depth >= queueMax) {
            return Outcome.error(503, "the job queue is full (" + depth + ")", 2);
        }
        String jobId = UUID.randomUUID().toString();
        String kind = r.kind == null ? "ask" : r.kind;
        // a question belongs to a conversation: a recap does not. The id is a capability (an unguessable UUID that only the
        // skier's own client received), and it is accepted only for the skier that owns it.
        String conversationId = null;
        if (!"recap".equals(kind)) {
            if (r.conversationId == null) {
                conversationId = UUID.randomUUID().toString();
            } else {
                String id = normalizeConversationId(r.conversationId);
                try {
                    if (!store.conversationExists(id, r.skierID)) {
                        return Outcome.error(400, "unknown conversationId for this skier (leave it out to start a new conversation)", 0);
                    }
                } catch (SQLException e) {
                    return Outcome.error(503, "database unavailable", 2);
                }
                conversationId = id;
            }
        }
        try {
            store.insert(jobId, kind, conversationId, r.skierID, r.resortID, r.dayID, r.question);
        } catch (SQLException e) {
            try {
                store.ensureSchema(); // the table may not exist yet if the database was down at startup
            } catch (SQLException ignored) {
                // fall through to 503
            }
            return Outcome.error(503, "database unavailable", 2);
        }
        if (!publish(jobId, kind, conversationId, r)) {
            try {
                store.failIfOpen(jobId, "could not publish the job");
            } catch (SQLException ignored) {
                // the row stays queued and is never picked up; it is old data
            }
            return Outcome.error(503, "queue unavailable", 2);
        }
        return Outcome.accepted(jobId, conversationId);
    }

    /** GET /concierge/status */
    public Map<String, Object> status() {
        Map<String, Object> out = new LinkedHashMap<>();
        if (ready()) {
            out.put("queueDepth", queueDepth());
            out.put("waiter", waiter.stats());
        }
        out.put("notify", notifyOn ? (waiter.stats().get("dbPoll").equals(Boolean.FALSE) ? "only" : "on") : "off");
        if (resultListener != null) {
            Map<String, Object> l = new LinkedHashMap<>();
            l.put("serverId", serverId);
            l.put("received", resultListener.getReceived());
            l.put("reconnects", resultListener.getReconnects());
            out.put("resultListener", l);
        }
        return out;
    }

    private static String validate(Req r) {
        if (r == null) {
            return "missing body";
        }
        if (r.kind != null && !r.kind.equals("ask") && !r.kind.equals("recap")) {
            return "kind must be ask or recap";
        }
        if (r.skierID == null || r.skierID < 1 || r.skierID > 100_000) {
            return "skierID must be 1 to 100000";
        }
        if (r.conversationId != null && normalizeConversationId(r.conversationId) == null) {
            return "conversationId must be a UUID";
        }
        if (r.resortID != null && (r.resortID < 1 || r.resortID > 10)) {
            return "resortID must be 1 to 10";
        }
        if (r.dayID != null && (r.dayID < 1 || r.dayID > 366)) {
            return "dayID must be 1 to 366";
        }
        boolean recap = "recap".equals(r.kind);
        if (!recap && (r.question == null || r.question.trim().isEmpty() || r.question.length() > 500)) {
            return "question is required (at most 500 characters)";
        }
        if (r.question != null && r.question.length() > 500) {
            return "question is at most 500 characters";
        }
        return null;
    }

    /** The id in its canonical form (lower case UUID), or null if it is not a UUID. */
    public static String normalizeConversationId(String id) {
        if (id == null) {
            return null;
        }
        String t = id.trim();
        if (t.length() != 36) {
            return null;
        }
        try {
            return UUID.fromString(t).toString().equals(t.toLowerCase()) ? t.toLowerCase() : null;
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    private boolean publish(String jobId, String kind, String conversationId, Req r) {
        Map<String, Object> msg = new LinkedHashMap<>();
        msg.put("jobId", jobId);
        msg.put("kind", kind);
        msg.put("skierID", r.skierID);
        msg.put("conversationId", conversationId);
        msg.put("resortID", r.resortID);
        msg.put("dayID", r.dayID);
        msg.put("question", r.question);
        if (notifyOn) {
            msg.put("serverId", serverId); // the agent sends the answer to this server's result queue
        }
        Channel channel = null;
        try {
            channel = channelPool.borrowChannel();
            channel.basicPublish("", QUEUE, MessageProperties.PERSISTENT_TEXT_PLAIN,
                    gson.toJson(msg).getBytes(StandardCharsets.UTF_8));
            return true;
        } catch (IOException | TimeoutException | RuntimeException e) {
            return false;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        } finally {
            channelPool.returnChannel(channel);
        }
    }

    // messages waiting in concierge.jobs (cached for 250 ms); 0 if the broker cannot be asked
    private int queueDepth() {
        long now = System.currentTimeMillis();
        if (now - depthReadAtMs < 250) {
            return depthCached;
        }
        Channel channel = null;
        try {
            channel = channelPool.borrowChannel();
            AMQP.Queue.DeclareOk ok = channel.queueDeclarePassive(QUEUE);
            depthCached = ok.getMessageCount();
        } catch (IOException | TimeoutException | RuntimeException e) {
            depthCached = 0; // unknown: the publish decides
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            channelPool.returnChannel(channel);
        }
        depthReadAtMs = now;
        return depthCached;
    }

    private static String hostName() {
        try {
            return java.net.InetAddress.getLocalHost().getHostName();
        } catch (java.io.IOException e) {
            return "server";
        }
    }

    private static String env(String name, String fallback) {
        String v = System.getenv(name);
        return v == null || v.isEmpty() ? fallback : v;
    }
}
