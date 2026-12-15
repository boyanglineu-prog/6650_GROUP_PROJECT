package util;

import com.google.gson.Gson;

import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Holds the questions of clients that wait for their answer: a question asked over the WebSocket /concierge-ws (the only
 * front door). Each is a "Sink" that is answered at most once.
 *
 * A held question costs one open connection and one entry here, NOT a thread.
 * One background thread of this server looks, every pollMs, at the job table with ONE query for all the jobs that this
 * server is waiting for, and completes the requests whose job is done. The result never goes through RabbitMQ and is
 * never broadcast to the other servers: the server that holds the connection finds the finished row itself.
 *
 * If the job is not finished after waitMs (the agent node is down, or far behind) the client gets 504 with the job id.
 *
 * With CONCIERGE_NOTIFY=on the agent also sends the finished job to this server (ResultListener calls complete()), so the
 * request is answered at once and the poll is only a slower fallback. A result that arrives before its request is
 * registered (a fast fallback answer can) is kept for a few seconds and used by register().
 */
public class JobWaiter {
    /** Whoever asked (a WebSocket question): gets the answer, or an error body with the status that fits it, at most once. */
    public interface Sink {
        void deliver(int status, String json);

        /** where the client can read the job later, for the "still running" answer */
        String pollUrl(String jobId);
    }

    private static class Waiting {
        final String jobId;
        final Sink sink;
        final long deadlineMs;

        Waiting(String jobId, Sink sink, long deadlineMs) {
            this.jobId = jobId;
            this.sink = sink;
            this.deadlineMs = deadlineMs;
        }
    }

    private final JobStore store;
    private final long waitMs;
    private final long pollMs;
    private final int maxWaiting;
    private final boolean dbPoll; // false: the answer only comes in the agent's message, the job table is never read here
    private final Gson gson = new Gson();
    private final ConcurrentHashMap<String, Waiting> waiting = new ConcurrentHashMap<>();

    private static class Early {
        final int status;
        final String json;
        final long atMs = System.currentTimeMillis();

        Early(int status, String json) {
            this.status = status;
            this.json = json;
        }
    }

    private static final long EARLY_KEEP_MS = 10_000;
    private final ConcurrentHashMap<String, Early> early = new ConcurrentHashMap<>();
    private volatile boolean running = true;
    private final Thread poller;

    // counters for /health-style output
    private volatile long completed;
    private volatile long notified;
    private volatile long earlyUsed;
    private volatile long timedOut;
    private volatile long deadlineRescued; // answered by the one read of the job row at the deadline (no-poll mode)
    private volatile long pollErrors;

    public JobWaiter(JobStore store, long waitMs, long pollMs, int maxWaiting) {
        this(store, waitMs, pollMs, maxWaiting, true);
    }

    public JobWaiter(JobStore store, long waitMs, long pollMs, int maxWaiting, boolean dbPoll) {
        this.dbPoll = dbPoll;
        this.store = store;
        this.waitMs = waitMs;
        this.pollMs = pollMs;
        this.maxWaiting = maxWaiting;
        this.poller = new Thread(this::pollLoop, "concierge-waiter");
        this.poller.setDaemon(true);
        this.poller.start();
    }

    public int size() {
        return waiting.size();
    }

    public boolean isFull() {
        return waiting.size() >= maxWaiting;
    }

    public Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("waiting", waiting.size());
        m.put("completed", completed);
        m.put("completedByNotification", notified);
        m.put("notificationBeforeRegister", earlyUsed);
        m.put("pollMs", dbPoll ? pollMs : 0);
        m.put("dbPoll", dbPoll);
        m.put("timedOut", timedOut);
        m.put("rescuedAtDeadline", deadlineRescued);
        m.put("pollErrors", pollErrors);
        return m;
    }

    /** Hold this question (a WebSocket message) until the job is done. */
    public void register(String jobId, Sink sink) {
        add(jobId, sink);
    }

    /** The client gave up (its WebSocket closed): forget the question. The job itself keeps running; its row stays. */
    public void cancel(String jobId) {
        waiting.remove(jobId);
    }

    private void add(String jobId, Sink sink) {
        Waiting w = new Waiting(jobId, sink, System.currentTimeMillis() + waitMs);
        waiting.put(jobId, w);
        // a result that came before this request was registered
        Early e = early.remove(jobId);
        if (e != null && waiting.remove(jobId, w)) {
            earlyUsed++;
            completed++;
            respond(w, e.status, e.json);
        }
    }

    /**
     * The agent sent the finished job to this server. Answer the waiting request now, or keep the result for a moment
     * if the request is not registered yet (the poll would also find it, later).
     */
    public void complete(String jobId, int status, String json) {
        Waiting w = waiting.remove(jobId);
        if (w != null) {
            notified++;
            completed++;
            respond(w, status, json);
        } else {
            early.put(jobId, new Early(status, json));
        }
    }

    public void close() {
        running = false;
        poller.interrupt();
    }

    private void pollLoop() {
        while (running) {
            try {
                Thread.sleep(pollMs);
            } catch (InterruptedException e) {
                return;
            }
            try {
                pollOnce();
            } catch (RuntimeException e) {
                // this thread is the only one that answers or expires the waiting questions: one bad iteration
                // (a driver or cast error, for example) must not end it, or every held question would hang
                pollErrors++;
            }
        }
    }

    private void pollOnce() {
        long keepAfter = System.currentTimeMillis() - EARLY_KEEP_MS;
        early.values().removeIf(e -> e.atMs < keepAfter);
        if (waiting.isEmpty()) {
            return;
        }
        if (dbPoll) try {
            List<String> ids = new ArrayList<>(waiting.keySet());
            for (Map.Entry<String, Map<String, Object>> e : store.findFinished(ids).entrySet()) {
                Waiting w = waiting.remove(e.getKey());
                if (w != null) {
                    completed++;
                    respond(w, "done".equals(e.getValue().get("status")) ? 200 : 502, gson.toJson(e.getValue()));
                }
            }
        } catch (SQLException | RuntimeException e) {
            // database or driver trouble: the waiting requests run into their deadline and get 504.
            // Caught here, not only in pollLoop(), so that the expiry below still runs when every poll fails.
            pollErrors++;
        }
        long now = System.currentTimeMillis();
        for (Waiting w : new ArrayList<>(waiting.values())) {
            if (now >= w.deadlineMs && waiting.remove(w.jobId) != null) {
                expire(w);
            }
        }
    }

    /**
     * The deadline passed without the agent's message. In no-poll mode the job table has not been read so far, so read this
     * one row now (the agent writes the row before it sends the message): if the answer is there, give it; else 504.
     */
    private void expire(Waiting w) {
        if (!dbPoll) {
            try {
                Map<String, Object> row = store.get(w.jobId);
                Object st = row == null ? null : row.get("status");
                if ("done".equals(st) || "failed".equals(st)) {
                    deadlineRescued++;
                    completed++;
                    respond(w, "done".equals(st) ? 200 : 502, gson.toJson(row));
                    return;
                }
            } catch (SQLException e) {
                pollErrors++; // database trouble: fall through to the 504
            }
        }
        timeoutResponse(w);
    }

    private void timeoutResponse(Waiting w) {
        timedOut++;
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("jobId", w.jobId);
        body.put("status", "running");
        body.put("error", "not finished within " + waitMs + " ms; the job continues, read it with " + w.sink.pollUrl(w.jobId));
        respond(w, 504, gson.toJson(body));
    }

    private void respond(Waiting w, int status, String json) {
        try {
            w.sink.deliver(status, json);
        } catch (RuntimeException e) {
            // one client's trouble must not stop the thread that answers the others
        }
    }
}
