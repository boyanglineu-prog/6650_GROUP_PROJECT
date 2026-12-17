// JSR223 Assertion on "GET leaderboard" (mixed.jmx). The top 10 of the resort on the preload's day must equal the
// row's exp_top: "skier:vertical:runs|..." in the server's order (vertical descending, then skier id), computed by
// make_test_data.py from preload.csv. Failure messages start with "HTTP" or "WRONG DATA" (see assert_stats.groovy).
import groovy.json.JsonSlurper

def fail = { String msg -> AssertionResult.setFailure(true); AssertionResult.setFailureMessage(msg) }

String where = "resort " + vars.get('resort') + " day " + vars.get('day')
String code = SampleResult.getResponseCode()
if (code != '200') {
    fail("HTTP " + code + " for " + where)
    return
}
def j
try {
    j = new JsonSlurper().parseText(SampleResult.getResponseDataAsString())
} catch (Exception e) {
    fail("WRONG DATA: not JSON for " + where)
    return
}
def problems = []
if (String.valueOf(j.resortID) != vars.get('resort')) problems << ("resortID " + j.resortID)
if (String.valueOf(j.dayID) != vars.get('day')) problems << ("dayID " + j.dayID)
if (!(j.top instanceof List)) {
    problems << "no top list"
} else {
    String got = j.top.collect { it.skierID + ":" + it.vertical + ":" + it.runs }.join("|")
    if (got != vars.get('exp_top')) problems << ("top " + got + " (expected " + vars.get('exp_top') + ")")
    def ranks = j.top.collect { it.rank as int }
    if (ranks != (0..<j.top.size()).collect { it + 1 }) problems << ("ranks " + ranks)   // 1, 2, ... n
}
if (problems) {
    fail("WRONG DATA: " + where + ": " + problems.join("; "))
}
