import javax.websocket.CloseReason;
import javax.websocket.OnClose;
import javax.websocket.OnError;
import javax.websocket.OnOpen;
import javax.websocket.Session;
import javax.websocket.server.PathParam;
import javax.websocket.server.ServerEndpoint;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * The subscribers of this server. The real standings are computed by the separate consumer application and
 * arrive through LeaderboardBackplane (a RabbitMQ fanout), which calls broadcast() for this server's sessions.
 *
 * The server also keeps the LATEST board it received for each (resort, day), as the finished JSON text: it does no
 * calculation. A new subscriber is sent those boards when it connects, so it does not have to wait for the next change.
 * (After a server restart the map is empty until the next boards arrive.)
 */
@ServerEndpoint("/leaderboard/{resortID}")
public class LeaderboardEndpoint {

    // resortID -> sessions subscribed to that resort, on THIS server only
    private static final Map<String, Set<Session>> subscribers = new ConcurrentHashMap<>();

    // the latest board of every (resort, day) this server has received: resortID -> dayID -> board. One entry per day, replaced
    // by each update, so it holds at most (resorts x days) boards of a top-N each.
    private static final Map<String, Map<String, Latest>> latest = new ConcurrentHashMap<>();
    // a resort can have many days: a new subscriber gets at most this many boards (the most recently updated ones)
    static final int SNAPSHOT_MAX = 30;

    private static final class Latest {
        final String json;
        final long receivedAtMs;

        Latest(String json, long receivedAtMs) {
            this.json = json;
            this.receivedAtMs = receivedAtMs;
        }
    }

    // the resorts are 1..10 (as in the REST servlets); every other path value would add a permanent map entry
    static final int MAX_RESORT = 10;

    /** True for "1" to "10" written exactly like that: the board keys are the consumer's plain numbers, so "07" could never match. */
    static boolean validResort(String resortID) {
        if (resortID == null || resortID.isEmpty() || resortID.length() > 2) {
            return false;
        }
        try {
            int id = Integer.parseInt(resortID);
            return id >= 1 && id <= MAX_RESORT && Integer.toString(id).equals(resortID);
        } catch (NumberFormatException e) {
            return false;
        }
    }

    @OnOpen
    public void onOpen(Session session, @PathParam("resortID") String resortID) {
        if (!validResort(resortID)) {
            try {
                session.close(new CloseReason(CloseReason.CloseCodes.VIOLATED_POLICY, "resortID must be 1 to " + MAX_RESORT));
            } catch (IOException | IllegalStateException e) {
                // the client is already gone
            }
            return;
        }
        // the stored boards go out BEFORE the session is registered: a board that arrives meanwhile cannot be overtaken by an
        // older stored one, and one that arrives in this short window is simply replaced by the next update
        for (String json : snapshot(resortID)) {
            try {
                session.getBasicRemote().sendText(json); // blocking, in order; a few small messages
            } catch (IOException | IllegalStateException e) {
                return; // the client is already gone: nothing to register
            }
        }
        subscribers.computeIfAbsent(resortID, k -> ConcurrentHashMap.newKeySet()).add(session);
    }

    /** Remember the latest board of a (resort, day). Called for every board that arrives from the consumer. */
    public static void remember(String resortID, String dayID, String json) {
        if (resortID == null || dayID == null) {
            return;
        }
        latest.computeIfAbsent(resortID, k -> new ConcurrentHashMap<>()).put(dayID, new Latest(json, System.currentTimeMillis()));
    }

    /** The stored boards of a resort, oldest update first (so the newest arrives last), at most SNAPSHOT_MAX of them. */
    static List<String> snapshot(String resortID) {
        Map<String, Latest> days = latest.get(resortID);
        if (days == null) {
            return new ArrayList<>();
        }
        List<Latest> boards = new ArrayList<>(days.values());
        boards.sort(Comparator.comparingLong((Latest l) -> l.receivedAtMs).reversed()); // newest first
        if (boards.size() > SNAPSHOT_MAX) {
            boards = new ArrayList<>(boards.subList(0, SNAPSHOT_MAX));
        }
        boards.sort(Comparator.comparingLong((Latest l) -> l.receivedAtMs)); // oldest first
        List<String> out = new ArrayList<>(boards.size());
        for (Latest l : boards) {
            out.add(l.json);
        }
        return out;
    }

    /** For tests: forget everything. */
    static void clearLatest() {
        latest.clear();
    }

    @OnClose
    public void onClose(Session session, @PathParam("resortID") String resortID) {
        Optional.ofNullable(subscribers.get(resortID)).ifPresent(s -> s.remove(session));
    }

    @OnError
    public void onError(Session session, Throwable t) {
        // onClose follows for a broken connection and removes the session
    }

    /** Push one leaderboard to every local subscriber of that resort. */
    public static void broadcast(String resortID, String json) {
        Set<Session> sessions = subscribers.get(resortID);
        if (sessions == null) {
            return; // nobody on this server follows that resort
        }
        for (Session session : sessions) {
            if (!session.isOpen()) {
                continue;
            }
            try {
                session.getAsyncRemote().sendText(json);
            } catch (IllegalStateException e) {
                // the previous message to this slow client is still being written: skip, the next update is fresher
            }
        }
    }
}
