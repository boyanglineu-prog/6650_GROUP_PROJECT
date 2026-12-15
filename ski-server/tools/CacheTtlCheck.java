import util.StatsDao;

/*
 * Check of StatsDao.parseTtlMs (how a cache TTL is read from the environment).
 *   cd ski-server && mvn -q compile
 *   CP="target/classes:<dependency dir>/*"
 *   javac -cp "$CP" -d <out> tools/CacheTtlCheck.java && java -cp "<out>:$CP" CacheTtlCheck
 */
public class CacheTtlCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    public static void main(String[] args) {
        check(StatsDao.parseTtlMs(null, 1000) == 1000, "not set: the default");
        check(StatsDao.parseTtlMs("", 1000) == 1000, "empty: the default");
        check(StatsDao.parseTtlMs("   ", 5000) == 5000, "blanks: the default");
        check(StatsDao.parseTtlMs("30000", 1000) == 30000, "30000: 30 seconds");
        check(StatsDao.parseTtlMs(" 2500 ", 1000) == 2500, "spaces around the number are ignored");
        check(StatsDao.parseTtlMs("0", 1000) == 0, "0: the cache is off");
        check(StatsDao.parseTtlMs("-5", 1000) == 0, "a negative value counts as off");
        check(StatsDao.parseTtlMs("abc", 1000) == 1000, "not a number: the default");
        check(StatsDao.parseTtlMs("1.5", 1000) == 1000, "a decimal is not accepted: the default");
        System.exit(failures);
    }
}
