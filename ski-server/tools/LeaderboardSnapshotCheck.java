import javax.websocket.RemoteEndpoint;
import javax.websocket.Session;
import java.io.IOException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

/*
 * Check of the latest-board memory of LeaderboardEndpoint (a new subscriber gets the stored boards on connect), with stub
 * WebSocket sessions: no container, no broker.
 *   cd ski-server && mvn -q compile && mvn -q dependency:copy-dependencies -DoutputDirectory=<dir>
 *   CP="target/classes:<dir>/*"
 *   javac -cp "$CP" -d <out> tools/LeaderboardSnapshotCheck.java && java -cp "<out>:$CP" LeaderboardSnapshotCheck
 * Prints PASS/FAIL lines; the exit code is the number of failures.
 */
public class LeaderboardSnapshotCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    /** A stub session: records what is sent (blocking or async) and can be made to fail. */
    static class Stub {
        final List<String> got = new ArrayList<>();
        volatile boolean failOnSend;
        volatile Object closedWith;
        final Session session;

        Stub() {
            RemoteEndpoint.Basic basic = (RemoteEndpoint.Basic) Proxy.newProxyInstance(Stub.class.getClassLoader(),
                    new Class<?>[]{RemoteEndpoint.Basic.class}, (p, m, a) -> {
                        if (m.getName().equals("sendText")) {
                            if (failOnSend) throw new IOException("closed");
                            synchronized (got) { got.add((String) a[0]); }
                        }
                        return null;
                    });
            RemoteEndpoint.Async async = (RemoteEndpoint.Async) Proxy.newProxyInstance(Stub.class.getClassLoader(),
                    new Class<?>[]{RemoteEndpoint.Async.class}, (p, m, a) -> {
                        if (m.getName().equals("sendText") && a.length == 1) {
                            synchronized (got) { got.add((String) a[0]); }
                        }
                        return null;
                    });
            session = (Session) Proxy.newProxyInstance(Stub.class.getClassLoader(), new Class<?>[]{Session.class}, (p, m, a) -> {
                switch (m.getName()) {
                    case "getBasicRemote": return basic;
                    case "getAsyncRemote": return async;
                    case "isOpen": return true;
                    case "close": closedWith = a.length > 0 ? a[0] : "closed"; return null;
                    case "hashCode": return System.identityHashCode(p);
                    case "equals": return p == a[0];
                    default: return null;
                }
            });
        }

        List<String> got() {
            synchronized (got) { return new ArrayList<>(got); }
        }
    }

    static String board(int resort, int day, String stamp) {
        return "{\"resortID\":\"" + resort + "\",\"dayID\":\"" + day + "\",\"serverTimestamp\":\"" + stamp + "\",\"top\":[]}";
    }

    static void remember(int resort, int day, String stamp) throws InterruptedException {
        LeaderboardEndpoint.remember(String.valueOf(resort), String.valueOf(day), board(resort, day, stamp));
        Thread.sleep(3); // the snapshot is ordered by arrival time in milliseconds
    }

    public static void main(String[] args) throws Exception {
        LeaderboardEndpoint endpoint = new LeaderboardEndpoint();

        // nothing stored: connect, receive nothing, but be registered for later pushes
        Stub first = new Stub();
        endpoint.onOpen(first.session, "3");
        check(first.got().isEmpty(), "no stored board: a new subscriber receives nothing on connect");
        LeaderboardEndpoint.broadcast("3", "pushed-1");
        check(first.got().size() == 1 && first.got().get(0).equals("pushed-1"), "...and is registered: a later push reaches it");

        // two days stored for resort 3, one for resort 4
        remember(3, 11, "t1");
        remember(3, 12, "t2");
        remember(4, 11, "other");
        Stub second = new Stub();
        endpoint.onOpen(second.session, "3");
        List<String> got = second.got();
        check(got.size() == 2 && got.get(0).contains("\"dayID\":\"11\"") && got.get(1).contains("\"dayID\":\"12\""),
                "connect: the stored boards of that resort arrive, oldest update first");
        check(got.stream().noneMatch(j -> j.contains("\"resortID\":\"4\"")), "connect: no board of another resort");
        LeaderboardEndpoint.broadcast("3", "pushed-2");
        check(second.got().size() == 3 && second.got().get(2).equals("pushed-2"), "connect: after the snapshot the session gets the live pushes");

        // a newer board for the same day replaces the older one (the server keeps only the latest)
        remember(3, 11, "t3");
        Stub third = new Stub();
        endpoint.onOpen(third.session, "3");
        got = third.got();
        check(got.size() == 2 && got.get(1).contains("\"serverTimestamp\":\"t3\"") && got.stream().noneMatch(j -> j.contains("\"t1\"")),
                "a newer board of the same day replaces the older one; the most recent update comes last");

        // many days: only the most recently updated SNAPSHOT_MAX boards are sent, oldest first
        LeaderboardEndpoint.clearLatest();
        for (int day = 1; day <= 40; day++) {
            remember(5, day, "d" + day);
        }
        Stub many = new Stub();
        endpoint.onOpen(many.session, "5");
        got = many.got();
        check(got.size() == LeaderboardEndpoint.SNAPSHOT_MAX, "40 days stored: " + got.size() + " boards sent (the cap)");
        check(got.get(0).contains("\"dayID\":\"11\"") && got.get(got.size() - 1).contains("\"dayID\":\"40\""),
                "...the newest ones (days 11 to 40), the latest last");

        // a client that is already gone during the snapshot is not registered
        Stub gone = new Stub();
        gone.failOnSend = true;
        endpoint.onOpen(gone.session, "5");
        LeaderboardEndpoint.broadcast("5", "pushed-3");
        check(gone.got().isEmpty(), "a client that fails during the snapshot is not registered (it gets no later push)");

        // the path from the broker: LeaderboardBackplane remembers each board it receives, a bad message is skipped
        LeaderboardEndpoint.clearLatest();
        LeaderboardBackplane backplane = new LeaderboardBackplane();
        Method onLeaderboard = LeaderboardBackplane.class.getDeclaredMethod("onLeaderboard", String.class);
        onLeaderboard.setAccessible(true);
        onLeaderboard.invoke(backplane, board(7, 2, "b1"));
        onLeaderboard.invoke(backplane, "this is not json");
        onLeaderboard.invoke(backplane, "{\"resortID\":\"7\"}"); // no dayID: pushed, but not stored
        Stub viaBroker = new Stub();
        endpoint.onOpen(viaBroker.session, "7");
        check(viaBroker.got().size() == 1 && viaBroker.got().get(0).contains("\"serverTimestamp\":\"b1\""),
                "a board from the broker is stored; a malformed one is skipped; one without a day is not stored");

        // the resort in the path must be 1 to 10, written plainly; anything else is closed and never registered
        for (String bad : new String[]{"0", "11", "07", "-1", "abc", "1000", " 3", ""}) {
            Stub s = new Stub();
            endpoint.onOpen(s.session, bad);
            LeaderboardEndpoint.broadcast(bad, "to-" + bad);
            check(s.closedWith != null && s.got().isEmpty(), "invalid resort \"" + bad + "\": the connection is closed, not registered");
        }
        for (String ok : new String[]{"1", "9", "10"}) {
            Stub s = new Stub();
            endpoint.onOpen(s.session, ok);
            LeaderboardEndpoint.broadcast(ok, "to-" + ok);
            check(s.closedWith == null && s.got().contains("to-" + ok), "valid resort \"" + ok + "\": registered and receives pushes");
        }

        System.exit(failures);
    }
}
