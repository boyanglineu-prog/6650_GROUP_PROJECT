import java.util.concurrent.atomic.AtomicInteger;

/*
 * Check of ResortServlet.resolveDay: the busiest-day query runs only when ?day= is missing, and a bad day is a 400.
 *   cd ski-server && mvn -q compile
 *   CP="target/classes:<dependency dir>/*"
 *   javac -cp "$CP" -d <out> tools/ResolveDayCheck.java && java -cp "<out>:$CP" ResolveDayCheck
 */
public class ResolveDayCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static boolean rejects(String value) throws Exception {
        try {
            ResortServlet.resolveDay(value, () -> 1);
            return false;
        } catch (IllegalArgumentException e) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger calls = new AtomicInteger();
        java.util.concurrent.Callable<Integer> busiest = () -> {
            calls.incrementAndGet();
            return 222;
        };
        check(ResortServlet.resolveDay("12", busiest) == 12 && calls.get() == 0, "?day=12: used as given, the busiest-day query is NOT run");
        check(ResortServlet.resolveDay("366", busiest) == 366 && calls.get() == 0, "?day=366 is valid, no query");
        check(ResortServlet.resolveDay(null, busiest) == 222 && calls.get() == 1, "no day: the busiest day is looked up (once)");
        check(ResortServlet.resolveDay("", busiest) == 222 && calls.get() == 2, "an empty day counts as no day");
        check(rejects("abc"), "a day that is not a number is rejected (400)");
        check(rejects("0"), "day 0 is rejected");
        check(rejects("367"), "day 367 is rejected");
        check(rejects("-3"), "a negative day is rejected");
        check(calls.get() == 2, "a rejected day never runs the query");
        System.exit(failures);
    }
}
