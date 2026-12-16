import util.ConciergeService;

/*
 * Check of the conversation id format (ConciergeService.normalizeConversationId).
 *   cd ski-server && mvn -q compile
 *   CP="target/classes:<dependency dir>/*"
 *   javac -cp "$CP" -d <out> tools/ConversationIdCheck.java && java -cp "<out>:$CP" ConversationIdCheck
 */
public class ConversationIdCheck {
    static int failures = 0;

    static void check(boolean ok, String what) {
        System.out.println((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static String n(String s) {
        return ConciergeService.normalizeConversationId(s);
    }

    public static void main(String[] args) {
        String id = java.util.UUID.randomUUID().toString();
        check(id.equals(n(id)), "a generated UUID is accepted as it is");
        check(id.equals(n(id.toUpperCase())), "upper case is normalized to lower case");
        check(id.equals(n("  " + id + " ")), "spaces around it are ignored");
        check(n(null) == null, "null is not an id");
        check(n("") == null, "empty is not an id");
        check(n("skier-7") == null, "the old fallback name is not an id");
        check(n("12345") == null, "a number is not an id");
        check(n(id.substring(1)) == null, "a UUID that is one character short is refused");
        check(n(id.replace("-", "")) == null, "a UUID without dashes is refused (UUID.fromString would take odd forms)");
        check(n("1-1-1-1-1") == null, "short groups are refused (UUID.fromString accepts them, the id would not round-trip)");
        check(n(id + "x") == null, "trailing characters are refused");
        check(n("' OR 1=1 --") == null, "an injection attempt is refused");
        check(n(id.substring(0, 35) + "g") == null, "a non-hex character is refused");
        if (failures > 0) {
            System.out.println(failures + " check(s) FAILED");
            System.exit(1);
        }
        System.out.println("all checks passed");
    }
}
