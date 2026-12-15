import util.ClientAddress;
import util.RateLimiter;

import java.util.Arrays;
import java.util.Collections;

/*
 * Check of util.ClientAddress (which address a rate limit is charged to) and of the limiter with spoofed headers.
 *   cd ski-server && mvn -q compile
 *   CP="target/classes:<dependency dir>/*"
 *   javac -cp "$CP" -d <out> tools/ClientAddressCheck.java && java -cp "<out>:$CP" ClientAddressCheck
 */
public class ClientAddressCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    public static void main(String[] args) {
        // the load balancer appends the address it saw as the LAST entry
        check("203.0.113.9".equals(ClientAddress.of("1.2.3.4, 203.0.113.9", "10.0.0.5")), "the last entry is used, not the first (the caller's)");
        check("203.0.113.9".equals(ClientAddress.of("203.0.113.9", "10.0.0.5")), "a single entry is used");
        check("203.0.113.9".equals(ClientAddress.of("1.1.1.1,2.2.2.2 ,  203.0.113.9  ", "10.0.0.5")), "spaces around the entries are ignored");
        check("10.0.0.5".equals(ClientAddress.of((String) null, "10.0.0.5")), "no header: the connection's address");
        check("10.0.0.5".equals(ClientAddress.of("", "10.0.0.5")), "an empty header: the connection's address");
        check("10.0.0.5".equals(ClientAddress.of(" , ", "10.0.0.5")), "only separators: the connection's address");
        check("203.0.113.9".equals(ClientAddress.of(Arrays.asList("9.9.9.9", "5.5.5.5, 203.0.113.9"), "10.0.0.5")), "several header lines: the last line's last entry");
        check("10.0.0.5".equals(ClientAddress.of(Collections.<String>emptyList(), "10.0.0.5")), "no header lines: the connection's address");
        check("unknown".equals(ClientAddress.of((String) null, null)), "nothing at all: \"unknown\" (never null)");

        // a caller that sends a different fake first entry on every call is charged to ONE address, and gets limited
        RateLimiter limiter = new RateLimiter(1, 5); // 5 requests in a burst, then 1 per second
        int allowed = 0;
        for (int i = 0; i < 50; i++) {
            String client = ClientAddress.of("fake-" + i + ", 203.0.113.9", "10.0.0.5");
            if (limiter.tryAcquire(client)) allowed++;
        }
        check(allowed == 5, "50 calls with 50 different fake first entries: only the burst of 5 is allowed (got " + allowed + ")");

        // a real second client has its own bucket
        check(limiter.tryAcquire(ClientAddress.of("198.51.100.7", "10.0.0.5")), "another real client is not charged to the first one");

        // many distinct clients: the map is swept at most every 10 s, and requests stay fast
        RateLimiter many = new RateLimiter(1000, 1000);
        long start = System.nanoTime();
        for (int i = 0; i < 50_000; i++) {
            many.tryAcquire("client-" + i);
        }
        long ms = (System.nanoTime() - start) / 1_000_000;
        check(ms < 2000, "50,000 distinct clients take " + ms + " ms (no full scan on every request)");
        System.exit(failures);
    }
}
