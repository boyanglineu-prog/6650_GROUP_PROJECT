import com.google.gson.Gson;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.google.gson.JsonSyntaxException;
import util.ConciergeService;
import util.ConciergeService.Outcome;
import util.ConciergeService.Req;
import util.JobWaiter;

import javax.websocket.EndpointConfig;
import javax.websocket.HandshakeResponse;
import javax.websocket.OnClose;
import javax.websocket.OnError;
import javax.websocket.OnMessage;
import javax.websocket.OnOpen;
import javax.websocket.Session;
import javax.websocket.server.HandshakeRequest;
import javax.websocket.server.ServerEndpoint;
import javax.websocket.server.ServerEndpointConfig;
import java.nio.ByteBuffer;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

/**
 * The WebSocket front door of the SkiTrak Concierge: ws://host/ski-servlet/concierge-ws
 *
 * The user talks to the server over one WebSocket; from the server on, everything is the same asynchronous path as for the
 * HTTP endpoint (ConciergeService.submit: job row, queue concierge.jobs, the agent, the model; the answer comes back
 * through the JobWaiter, by notification or by polling the job table). Nothing here blocks a thread while the agent works.
 *
 * Messages are JSON text. The client sends one per question:
 *   {"requestId":"q1","skierID":7,"question":"How did I do today?"}      or  {"requestId":"q2","kind":"recap","skierID":7}
 * The first question of a conversation has no conversationId: the server starts one and returns it (in "queued" and in the
 * answer). The client sends it back with its next question ({"conversationId":"...","skierID":7,"question":"And yesterday?"}) so the
 * agent sees the earlier turns. An id the skier does not own is refused (400). A recap has no conversation.
 * The server answers on the same connection, each message carrying that requestId, so questions can overlap
 * (at most CONCIERGE_WS_MAX_INFLIGHT per connection):
 *   {"event":"connected","maxInFlight":5}                                   once, when the connection opens
 *   {"requestId":"q1","event":"queued","jobId":"...","conversationId":"..."}                       the question was accepted
 *   {"requestId":"q1","event":"answer","code":200,"answer":"...","degraded":false,...}   the answer (the job row)
 *   {"requestId":"q1","event":"timeout","code":504,"jobId":"...","error":"..."}          not finished in time; the job goes on,
 *                                                                           read it later with GET /concierge/{jobId}
 *   {"requestId":"q1","event":"error","code":400|429|503,"message":"...","retryAfterSec":2}   refused
 * If the connection closes while a question is open, its answer is not lost: the job row has it (GET /concierge/{jobId}).
 */
@ServerEndpoint(value = "/concierge-ws", configurator = ConciergeSocket.Config.class)
public class ConciergeSocket {
    private static final Gson gson = new Gson();
    private static final Map<String, State> states = new ConcurrentHashMap<>();
    private static final AtomicLong generated = new AtomicLong();
    private static final int MAX_MESSAGE_BYTES = 8_192;
    private static final int MAX_OUTBOX = 200;
    private static volatile ScheduledExecutorService pinger;

    /** Remembers the client address (the load balancer's X-Forwarded-For) for the rate limiter.
     *  Safe with concurrent handshakes: Tomcat passes every handshake its own copy of the endpoint config
     *  (WsPerSessionServerEndpointConfig), so the user properties written here belong to that one connection. */
    public static class Config extends ServerEndpointConfig.Configurator {
        @Override
        public void modifyHandshake(ServerEndpointConfig sec, HandshakeRequest request, HandshakeResponse response) {
            String client = null;
            for (Map.Entry<String, List<String>> h : request.getHeaders().entrySet()) {
                if ("x-forwarded-for".equalsIgnoreCase(h.getKey()) && !h.getValue().isEmpty()) {
                    // the LAST entry is the one the load balancer appended; the first can be anything the caller sent
                    client = util.ClientAddress.of(h.getValue(), null);
                }
            }
            sec.getUserProperties().put("client", client == null || "unknown".equals(client) ? "ws-direct" : client);
        }
    }

    /** One connection: its open questions, and an outbox so that answers are sent one at a time without blocking. */
    private static class State {
        final Session session;
        final String client;
        final String base; // the application's context path, for the "read it later" hint
        final Map<String, String> inflight = new ConcurrentHashMap<>(); // requestId -> jobId
        private final Deque<String> outbox = new ArrayDeque<>();
        private boolean sending;

        State(Session session, String client) {
            this.session = session;
            this.client = client;
            String path = session.getRequestURI().getPath(); // /ski-servlet/concierge-ws
            this.base = path.substring(0, Math.max(0, path.lastIndexOf('/')));
        }

        void send(JsonObject message) {
            synchronized (this) {
                if (!session.isOpen()) {
                    return;
                }
                if (outbox.size() >= MAX_OUTBOX) { // a client that does not read: do not keep growing
                    try {
                        session.close();
                    } catch (Exception ignored) {
                        // closing anyway
                    }
                    return;
                }
                outbox.add(gson.toJson(message));
            }
            pump();
        }

        private void pump() {
            String next;
            synchronized (this) {
                if (sending || outbox.isEmpty() || !session.isOpen()) {
                    return;
                }
                next = outbox.poll();
                sending = true;
            }
            try {
                session.getAsyncRemote().sendText(next, result -> {
                    synchronized (State.this) {
                        sending = false;
                    }
                    pump();
                });
            } catch (RuntimeException e) {
                synchronized (this) {
                    sending = false;
                }
            }
        }
    }

    /** Answers one question: sends the job (or the timeout) to the client with its requestId. */
    private static class SocketSink implements JobWaiter.Sink {
        private final State state;
        private final String requestId;
        private final String conversationId;

        SocketSink(State state, String requestId, String conversationId) {
            this.state = state;
            this.requestId = requestId;
            this.conversationId = conversationId;
        }

        @Override
        public void deliver(int status, String json) {
            state.inflight.remove(requestId);
            JsonObject o;
            try {
                o = JsonParser.parseString(json).getAsJsonObject();
            } catch (RuntimeException e) {
                o = new JsonObject();
                o.addProperty("message", json);
            }
            o.addProperty("requestId", requestId);
            if (conversationId != null && !o.has("conversationId")) { // the agent's message may not carry it: the client needs it
                o.addProperty("conversationId", conversationId);
            }
            o.addProperty("event", status == 200 ? "answer" : status == 504 ? "timeout" : "failed");
            o.addProperty("code", status);
            state.send(o);
        }

        @Override
        public String pollUrl(String jobId) {
            return "GET " + state.base + "/concierge/" + jobId;
        }
    }

    @OnOpen
    public void onOpen(Session session) {
        String client = (String) session.getUserProperties().getOrDefault("client", "ws-direct");
        State st = new State(session, client);
        states.put(session.getId(), st);
        ConciergeService svc = ConciergeService.get();
        JsonObject hello = new JsonObject();
        hello.addProperty("event", "connected");
        hello.addProperty("maxInFlight", svc == null ? 0 : svc.wsMaxInFlight());
        st.send(hello);
        startPinger(svc);
    }

    @OnMessage(maxMessageSize = MAX_MESSAGE_BYTES)
    public void onMessage(Session session, String text) {
        State st = states.get(session.getId());
        if (st == null) {
            return;
        }
        Req req;
        try {
            req = gson.fromJson(text, Req.class);
        } catch (JsonSyntaxException e) {
            st.send(error(null, 400, "invalid JSON", 0));
            return;
        }
        if (req == null) {
            st.send(error(null, 400, "missing message", 0));
            return;
        }
        String rid = req.requestId == null || req.requestId.trim().isEmpty() ? "r" + generated.incrementAndGet() : req.requestId.trim();
        if (rid.length() > 64) {
            st.send(error(null, 400, "requestId is at most 64 characters", 0));
            return;
        }
        ConciergeService svc = ConciergeService.get();
        if (svc == null || !svc.ready()) {
            st.send(error(rid, 503, "concierge not configured", 0));
            return;
        }
        if (st.inflight.containsKey(rid)) {
            st.send(error(rid, 400, "requestId is already in flight on this connection", 0));
            return;
        }
        if (st.inflight.size() >= svc.wsMaxInFlight()) {
            st.send(error(rid, 429, "too many questions in flight on this connection (at most " + svc.wsMaxInFlight() + ")", 1));
            return;
        }
        Outcome o = svc.submit(st.client, req, true);
        if (!o.ok()) {
            st.send(error(rid, o.code, o.message, o.retryAfterSec));
            return;
        }
        st.inflight.put(rid, o.jobId);
        JsonObject queued = new JsonObject();
        queued.addProperty("requestId", rid);
        queued.addProperty("event", "queued");
        queued.addProperty("jobId", o.jobId);
        if (o.conversationId != null) {
            queued.addProperty("conversationId", o.conversationId);
        }
        st.send(queued);
        // the answer may be ready already (the waiter then delivers it at once, after the "queued" message above)
        svc.waiter().register(o.jobId, new SocketSink(st, rid, o.conversationId));
    }

    @OnClose
    public void onClose(Session session) {
        State st = states.remove(session.getId());
        ConciergeService svc = ConciergeService.get();
        if (st != null && svc != null && svc.ready()) {
            for (String jobId : st.inflight.values()) {
                svc.waiter().cancel(jobId); // nobody to answer; the job and its row go on
            }
        }
    }

    @OnError
    public void onError(Session session, Throwable t) {
        // onClose follows for a broken connection and cleans up
    }

    private static JsonObject error(String requestId, int code, String message, int retryAfterSec) {
        JsonObject o = new JsonObject();
        if (requestId != null) {
            o.addProperty("requestId", requestId);
        }
        o.addProperty("event", "error");
        o.addProperty("code", code);
        o.addProperty("message", message);
        if (retryAfterSec > 0) {
            o.addProperty("retryAfterSec", retryAfterSec);
        }
        return o;
    }

    /** The load balancer closes a connection that is silent for its idle timeout: ping every connection now and then. */
    private static synchronized void startPinger(ConciergeService svc) {
        if (pinger != null || svc == null || svc.wsPingSec() <= 0) {
            return;
        }
        pinger = Executors.newSingleThreadScheduledExecutor(r -> {
            Thread t = new Thread(r, "concierge-ws-ping");
            t.setDaemon(true);
            return t;
        });
        pinger.scheduleAtFixedRate(() -> {
            for (State st : states.values()) {
                try {
                    st.session.getAsyncRemote().sendPing(ByteBuffer.allocate(0));
                } catch (Exception ignored) {
                    // a dead connection is cleaned up by onClose
                }
            }
        }, svc.wsPingSec(), svc.wsPingSec(), TimeUnit.SECONDS);
    }
}
