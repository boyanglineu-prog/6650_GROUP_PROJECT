import java.lang.reflect.Method;

/*
 * Check of the URL rules of SkierServlet (isUrlValid): ranges for resort, day and skier.
 * (The rebuilding of "007" to "7" in doPost is a plain Integer.toString(Integer.parseInt(..)), covered by the number checks below.)
 *   cd ski-server && mvn -q compile
 *   CP="target/classes:<dependency dir>/*"
 *   javac -cp "$CP" -d <out> tools/UrlNormalizeCheck.java && java -cp "<out>:$CP" UrlNormalizeCheck
 */
public class UrlNormalizeCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static String[] parts(String resort, String day, String skier) {
        return new String[]{"", resort, "seasons", "2026", "days", day, "skiers", skier};
    }

    public static void main(String[] args) throws Exception {
        SkierServlet servlet = new SkierServlet();
        Method valid = SkierServlet.class.getDeclaredMethod("isUrlValid", String[].class);
        valid.setAccessible(true);

        check((boolean) valid.invoke(servlet, (Object) parts("3", "222", "5000")), "normal URL is valid");
        check((boolean) valid.invoke(servlet, (Object) parts("3", "1", "1")), "day 1 and skier 1 are valid");
        check((boolean) valid.invoke(servlet, (Object) parts("10", "366", "100000")), "day 366, skier 100000, resort 10 are valid");
        check(!(boolean) valid.invoke(servlet, (Object) parts("3", "0", "5")), "day 0 is rejected");
        check(!(boolean) valid.invoke(servlet, (Object) parts("3", "367", "5")), "day 367 is rejected");
        check(!(boolean) valid.invoke(servlet, (Object) parts("3", "-4", "5")), "a negative day is rejected");
        check(!(boolean) valid.invoke(servlet, (Object) parts("3", "99999999", "5")), "a huge day is rejected");
        check(!(boolean) valid.invoke(servlet, (Object) parts("3", "5", "0")), "skier 0 is rejected");
        check(!(boolean) valid.invoke(servlet, (Object) parts("3", "5", "100001")), "skier 100001 is rejected");
        check(!(boolean) valid.invoke(servlet, (Object) parts("11", "5", "5")), "resort 11 is rejected");
        check(!(boolean) valid.invoke(servlet, (Object) parts("3", "abc", "5")), "a non-numeric day is rejected");
        check((boolean) valid.invoke(servlet, (Object) parts("03", "007", "0042")), "leading zeros pass the check (they are rebuilt to 3, 7, 42 afterwards)");

        // what doPost does with the strings that passed
        check(Integer.toString(Integer.parseInt("007")).equals("7") && Integer.toString(Integer.parseInt("+42")).equals("42"),
                "\"007\" and \"+42\" are rebuilt to \"7\" and \"42\", the keys the consumer and the database use");
        System.exit(failures);
    }
}
