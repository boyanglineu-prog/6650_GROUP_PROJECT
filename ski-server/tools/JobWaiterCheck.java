import util.JobWaiter;
import javax.servlet.AsyncContext;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.lang.reflect.Proxy;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

/** Throwaway check of JobWaiter.complete() / register() in both orders, with stub servlet objects (no container). */
/*
 * Check of util.JobWaiter (the "job done" notification path), without a container: stub servlet objects.
 *   cd ski-server && mvn -q compile
 *   CP=target/classes:<javax.servlet-api-4.0.1.jar>:<gson-2.10.1.jar>      (both jars are in ~/.m2 after the build)
 *   javac -cp $CP -d /tmp/jwc tools/JobWaiterCheck.java && java -cp /tmp/jwc:$CP JobWaiterCheck
 * Prints PASS/FAIL lines; the exit code is the number of failures.
 */
public class JobWaiterCheck {
    static class Ctx {
        final StringWriter body = new StringWriter();
        volatile int status = -1;
        final AtomicInteger completes = new AtomicInteger();
        final AsyncContext ctx;

        Ctx() {
            HttpServletResponse res = (HttpServletResponse) Proxy.newProxyInstance(JobWaiterCheck.class.getClassLoader(),
                    new Class<?>[]{HttpServletResponse.class}, (p, m, a) -> {
                        switch (m.getName()) {
                            case "setStatus": status = (Integer) a[0]; return null;
                            case "getWriter": return new PrintWriter(body, true);
                            default: return null;
                        }
                    });
            HttpServletRequest req = (HttpServletRequest) Proxy.newProxyInstance(JobWaiterCheck.class.getClassLoader(),
                    new Class<?>[]{HttpServletRequest.class}, (p, m, a) -> m.getName().equals("getContextPath") ? "/ski-servlet" : null);
            ctx = (AsyncContext) Proxy.newProxyInstance(JobWaiterCheck.class.getClassLoader(), new Class<?>[]{AsyncContext.class},
                    (p, m, a) -> {
                        switch (m.getName()) {
                            case "getResponse": return res;
                            case "getRequest": return req;
                            case "complete": completes.incrementAndGet(); return null;
                            default: return null;
                        }
                    });
        }
    }

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static int failures = 0;

    public static void main(String[] args) throws Exception {
        JobWaiter w = new JobWaiter(null, 15_000, 1_000_000, 100); // the poll never runs (no store needed)
        String json1 = "{\"jobId\":\"j1\",\"status\":\"done\",\"answer\":\"early\"}";

        // 1. the result arrives BEFORE the request is registered
        w.complete("j1", 200, json1);
        Ctx c1 = new Ctx();
        w.register("j1", c1.ctx);
        check(c1.status == 200 && c1.body.toString().equals(json1) && c1.completes.get() == 1, "result before register: the request is answered at once with that result");
        check(((Number) w.stats().get("notificationBeforeRegister")).intValue() == 1, "result before register: counted as notificationBeforeRegister");
        check(((Number) w.stats().get("waiting")).intValue() == 0, "result before register: nothing left waiting");

        // 2. the result arrives AFTER the request is registered
        Ctx c2 = new Ctx();
        w.register("j2", c2.ctx);
        check(c2.status == -1, "register first: the request is held (not answered yet)");
        w.complete("j2", 200, "{\"jobId\":\"j2\",\"status\":\"done\"}");
        check(c2.status == 200 && c2.completes.get() == 1, "register first: complete() answers it");
        check(((Number) w.stats().get("completedByNotification")).intValue() == 1, "register first: counted as completedByNotification");

        // 3. a failed job is answered 502; a duplicate result for an answered job does not answer twice
        Ctx c3 = new Ctx();
        w.register("j3", c3.ctx);
        w.complete("j3", 502, "{\"jobId\":\"j3\",\"status\":\"failed\"}");
        w.complete("j3", 502, "{\"jobId\":\"j3\",\"status\":\"failed\"}");
        check(c3.status == 502 && c3.completes.get() == 1, "failed job answered 502, and a duplicate result answers only once");
        // 4. the WebSocket path: a Sink instead of an AsyncContext
        final java.util.List<String> got = new java.util.ArrayList<>();
        JobWaiter.Sink sink = new JobWaiter.Sink() {
            public void deliver(int status, String json) { got.add(status + " " + json); }
            public String pollUrl(String jobId) { return "GET /ski-servlet/concierge/" + jobId; }
        };
        w.register("s1", sink);
        check(got.isEmpty(), "sink registered first: nothing delivered yet");
        w.complete("s1", 200, "{\"jobId\":\"s1\"}");
        check(got.size() == 1 && got.get(0).startsWith("200 "), "sink registered first: delivered once by complete()");
        w.complete("s2", 200, "{\"jobId\":\"s2\"}");   // the result comes first
        w.register("s2", sink);
        check(got.size() == 2 && got.get(1).contains("s2"), "sink registered after the result: delivered at once");
        w.register("s3", sink);
        w.cancel("s3");                                    // the socket closed
        w.complete("s3", 200, "{\"jobId\":\"s3\"}");
        check(got.size() == 2, "a cancelled question is not delivered after the socket closed");
        w.close();
        System.exit(failures);
    }
}
