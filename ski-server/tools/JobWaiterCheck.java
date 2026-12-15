import util.JobStore;
import util.JobWaiter;

import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

/*
 * Check of util.JobWaiter (the "job done" notification path and the deadline fallback), without a container or a database:
 * the sinks and the job store are stubs.
 *   cd ski-server && mvn -q compile
 *   mvn -q dependency:copy-dependencies -DoutputDirectory=<dir>
 *   CP="target/classes:<dir>/*"
 *   javac -cp "$CP" -d <out> tools/JobWaiterCheck.java && java -cp "<out>:$CP" JobWaiterCheck
 * Prints PASS/FAIL lines; the exit code is the number of failures.
 */
public class JobWaiterCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    /** A sink that records what it was given. */
    static class Rec implements JobWaiter.Sink {
        final List<String> got = new ArrayList<>();

        public synchronized void deliver(int status, String json) {
            got.add(status + " " + json);
        }

        public String pollUrl(String jobId) {
            return "GET /ski-servlet/concierge/" + jobId;
        }

        synchronized int count() {
            return got.size();
        }

        synchronized String first() {
            return got.isEmpty() ? "" : got.get(0);
        }
    }

    /** A job store without a database: get() returns what the test set; findFinished() finds nothing. */
    static class StubStore extends JobStore {
        volatile Map<String, Object> row;
        volatile boolean fail;
        final AtomicInteger gets = new AtomicInteger();

        StubStore() {
            super("jdbc:postgresql://127.0.0.1:1/none", "u", "p", 1); // the pool opens no connection until used
        }

        @Override
        public Map<String, Object> get(String jobId) throws SQLException {
            gets.incrementAndGet();
            if (fail) {
                throw new SQLException("database down");
            }
            return row;
        }

        volatile boolean blow; // findFinished() throws an unchecked exception

        @Override
        public Map<String, Map<String, Object>> findFinished(Collection<String> jobIds) {
            if (blow) {
                throw new IllegalStateException("driver trouble");
            }
            return Collections.emptyMap();
        }
    }

    static Map<String, Object> row(String id, String status) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("jobId", id);
        m.put("status", status);
        return m;
    }

    static void waitFor(Rec r, long ms) throws InterruptedException {
        long end = System.currentTimeMillis() + ms;
        while (r.count() == 0 && System.currentTimeMillis() < end) {
            Thread.sleep(20);
        }
    }

    static long stat(JobWaiter w, String key) {
        return ((Number) w.stats().get(key)).longValue();
    }

    public static void main(String[] args) throws Exception {
        // ---- notification path (the poll never runs: huge interval, no store needed)
        JobWaiter w = new JobWaiter(null, 15_000, 1_000_000, 100);

        Rec a = new Rec();
        w.register("s1", a);
        check(a.count() == 0, "registered first: nothing delivered yet");
        w.complete("s1", 200, "{\"jobId\":\"s1\"}");
        check(a.count() == 1 && a.first().startsWith("200 "), "registered first: delivered once by complete()");
        check(stat(w, "completedByNotification") == 1, "registered first: counted as completedByNotification");

        w.complete("s2", 200, "{\"jobId\":\"s2\"}"); // the result comes first
        Rec b = new Rec();
        w.register("s2", b);
        check(b.count() == 1 && b.first().contains("s2"), "result before register: delivered at once");
        check(stat(w, "notificationBeforeRegister") == 1, "result before register: counted as notificationBeforeRegister");
        check(stat(w, "waiting") == 0, "result before register: nothing left waiting");

        Rec c = new Rec();
        w.register("s3", c);
        w.complete("s3", 502, "{\"jobId\":\"s3\",\"status\":\"failed\"}");
        w.complete("s3", 502, "{\"jobId\":\"s3\",\"status\":\"failed\"}");
        check(c.count() == 1 && c.first().startsWith("502 "), "failed job answered 502, and a duplicate result answers only once");

        Rec d = new Rec();
        w.register("s4", d);
        w.cancel("s4"); // the socket closed
        w.complete("s4", 200, "{\"jobId\":\"s4\"}");
        check(d.count() == 0, "a cancelled question is not delivered after the socket closed");
        w.close();

        // ---- deadline fallback in the no-poll mode (CONCIERGE_NOTIFY=only): one read of that job row
        StubStore store = new StubStore();
        JobWaiter only = new JobWaiter(store, 300, 50, 100, false);

        store.row = row("o1", "done");
        Rec o1 = new Rec();
        only.register("o1", o1);
        waitFor(o1, 3000);
        check(o1.count() == 1 && o1.first().startsWith("200 ") && o1.first().contains("\"done\""), "only: lost message, row finished -> 200 from the row at the deadline");
        check(stat(only, "rescuedAtDeadline") == 1 && stat(only, "timedOut") == 0, "only: counted as rescuedAtDeadline, not as a timeout");

        store.row = row("o2", "failed");
        Rec o2 = new Rec();
        only.register("o2", o2);
        waitFor(o2, 3000);
        check(o2.count() == 1 && o2.first().startsWith("502 "), "only: row failed -> 502 at the deadline");

        store.row = row("o3", "running");
        Rec o3 = new Rec();
        only.register("o3", o3);
        waitFor(o3, 3000);
        check(o3.count() == 1 && o3.first().startsWith("504 ") && o3.first().contains("o3"), "only: row still running -> 504 with the job id");
        check(stat(only, "timedOut") == 1, "only: counted as timedOut");

        store.row = null;
        Rec o4 = new Rec();
        only.register("o4", o4);
        waitFor(o4, 3000);
        check(o4.count() == 1 && o4.first().startsWith("504 "), "only: no row at all -> 504");

        store.fail = true;
        Rec o5 = new Rec();
        only.register("o5", o5);
        waitFor(o5, 3000);
        check(o5.count() == 1 && o5.first().startsWith("504 ") && stat(only, "pollErrors") >= 1, "only: database down at the deadline -> 504, counted as pollErrors");
        store.fail = false;

        // a notification before the deadline: the row is never read
        int getsBefore = store.gets.get();
        Rec o6 = new Rec();
        only.register("o6", o6);
        only.complete("o6", 200, "{\"jobId\":\"o6\"}");
        Thread.sleep(500); // past the deadline
        check(o6.count() == 1 && store.gets.get() == getsBefore, "only: answered by the message -> the row is not read, no second answer at the deadline");
        check(stat(only, "pollMs") == 0 && Boolean.FALSE.equals(only.stats().get("dbPoll")), "only: stats show no polling");
        only.close();

        // ---- on (polling on): the deadline does NOT make the extra single-row read (the poll already looks)
        StubStore store2 = new StubStore();
        store2.row = row("p1", "done");
        JobWaiter on = new JobWaiter(store2, 300, 50, 100, true);
        Rec p1 = new Rec();
        on.register("p1", p1);
        waitFor(p1, 3000);
        check(p1.count() == 1 && p1.first().startsWith("504 ") && store2.gets.get() == 0, "on: deadline -> 504 without the single-row read (the poll is the safety net)");
        on.close();

        // ---- the poller must survive an unchecked exception from the store (it is the only thread that answers or expires)
        StubStore store3 = new StubStore();
        store3.blow = true;
        JobWaiter boom = new JobWaiter(store3, 400, 50, 100, true);
        Rec b1 = new Rec();
        boom.register("b1", b1);
        waitFor(b1, 3000);
        check(b1.count() == 1 && b1.first().startsWith("504 "), "poller survives a RuntimeException from the store: the question still gets its 504 at the deadline");
        check(stat(boom, "pollErrors") >= 1, "poller: the unchecked exception is counted as pollErrors");
        store3.blow = false;
        Rec b2 = new Rec();
        boom.register("b2", b2);
        boom.complete("b2", 200, "{\"jobId\":\"b2\"}");
        check(b2.count() == 1 && b2.first().startsWith("200 "), "poller: still serving after the exception");
        boom.close();
        store3.close();

        store.close();
        store2.close();
        System.exit(failures);
    }
}
