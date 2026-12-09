import javax.websocket.OnClose;
import javax.websocket.OnError;
import javax.websocket.OnOpen;
import javax.websocket.Session;
import javax.websocket.server.PathParam;
import javax.websocket.server.ServerEndpoint;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * The subscribers of this server. The real standings are computed by the separate consumer application and
 * arrive through LeaderboardBackplane (a RabbitMQ fanout), which calls broadcast() for this server's sessions.
 */
@ServerEndpoint("/leaderboard/{resortID}")
public class LeaderboardEndpoint {

    // resortID -> sessions subscribed to that resort, on THIS server only
    private static final Map<String, Set<Session>> subscribers = new ConcurrentHashMap<>();

    @OnOpen
    public void onOpen(Session session, @PathParam("resortID") String resortID) {
        subscribers.computeIfAbsent(resortID, k -> ConcurrentHashMap.newKeySet()).add(session);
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
