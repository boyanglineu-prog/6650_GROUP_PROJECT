// JSR223 Assertion on "GET stats" (mixed.jmx). The answer must equal what the preload put in the database:
// the request row carries the expected values (make_test_data.py computes them from preload.csv).
// Failure messages start with "HTTP" (wrong status) or "WRONG DATA" (a 200 with the wrong content), so the
// summary can tell a slow or failed server apart from a wrong answer.
import groovy.json.JsonSlurper

def fail = { String msg -> AssertionResult.setFailure(true); AssertionResult.setFailureMessage(msg) }

String code = SampleResult.getResponseCode()
if (code != '200') {
    fail("HTTP " + code + " for skier " + vars.get('skier'))
    return
}
def j
try {
    j = new JsonSlurper().parseText(SampleResult.getResponseDataAsString())
} catch (Exception e) {
    fail("WRONG DATA: not JSON for skier " + vars.get('skier'))
    return
}
def want = [
    skierID         : vars.get('skier'),
    totalRuns       : vars.get('exp_runs'),
    totalVertical   : vars.get('exp_vertical'),
    favoriteLift    : vars.get('exp_fav_lift'),
    favoriteLiftRuns: vars.get('exp_fav_runs'),
    resortDays      : vars.get('exp_resorts'),
]
def got = [
    skierID         : String.valueOf(j.skierID),
    totalRuns       : String.valueOf(j.totalRuns),
    totalVertical   : String.valueOf(j.totalVertical),
    favoriteLift    : String.valueOf(j.favoriteLift),
    favoriteLiftRuns: String.valueOf(j.favoriteLiftRuns),
    resortDays      : String.valueOf(j.perResortDay instanceof List ? j.perResortDay.size() : null),
]
def wrong = want.findAll { k, v -> got[k] != v }.collect { k, v -> k + " " + got[k] + " (expected " + v + ")" }
if (wrong) {
    fail("WRONG DATA: skier " + want.skierID + ": " + wrong.join(", "))
}
