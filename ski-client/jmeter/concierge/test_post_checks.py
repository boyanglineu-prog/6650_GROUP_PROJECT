#!/usr/bin/env python3
"""
Regression test of check_post_run.py, the checks after a measured run (a second; no JMeter, server or database needed):

  python3 test_post_checks.py

Builds post/ folders by hand, as run_concierge.sh leaves them, and checks the verdict. The recap texts are written by the
agent's own code (ski-agent/src/ski_agent/recap), so this also fails when the agent's wording changes and the checker can
no longer read it. Exit status 0 if every case passes.
"""
import copy
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "ski-agent", "src"))
from ski_agent.recap.recap_facts import compute_facts          # noqa: E402
from ski_agent.recap.recap_template import facts_sentence, no_rides_text   # noqa: E402

CONV = "0b6f0000-1111-4222-8333-444455556666"
OTHER = "99990000-1111-4222-8333-444455556666"
STATS = {"skierID": 7, "totalRuns": 12, "totalVertical": 15400, "favoriteLift": 12, "favoriteLiftRuns": 4,
         "perResortDay": [{"resortID": 3, "dayID": 222, "runs": 7, "vertical": 9000},
                          {"resortID": 5, "dayID": 222, "runs": 3, "vertical": 4400},
                          {"resortID": 5, "dayID": 221, "runs": 2, "vertical": 2000}]}
ONE_RUN = {"skierID": 7, "totalRuns": 1, "totalVertical": 900, "favoriteLift": 3, "favoriteLiftRuns": 1,
           "perResortDay": [{"resortID": 3, "dayID": 222, "runs": 1, "vertical": 900}]}


def recap_text(stats):
    return facts_sentence(compute_facts(stats, max(r["dayID"] for r in stats["perResortDay"])))


def reply(rid, job, kind="ask", **more):
    r = {"requestId": rid, "event": "answer", "code": 200, "jobId": job, "kind": kind, "skierID": 7, "status": "done",
         "answer": "ANSWER " + job, "degraded": False, "fallbackReason": None, "llmCalls": 1}
    if kind == "ask":
        r["conversationId"] = CONV
    r.update(more)
    return r


def good():
    """What the files hold when everything works."""
    return {
        "first": {"request": {"requestId": "post-first", "kind": "ask", "skierID": 7, "question": "Q1"},
                  "reply": reply("post-first", "job-1"), "elapsed_ms": 1200},
        "followup": {"request": {"requestId": "post-followup", "kind": "ask", "skierID": 7, "conversationId": CONV, "question": "Q2"},
                     "reply": reply("post-followup", "job-2"), "elapsed_ms": 1300},
        "recap": {"request": {"requestId": "post-recap", "kind": "recap", "skierID": 7},
                  "reply": reply("post-recap", "job-3", "recap", answer=recap_text(STATS) + "\n\nWhat a day!"), "elapsed_ms": 1400},
        "stats": STATS, "stats_code": "200",
        # what JMeter recorded in results.jtl: label -> success, message
        "jtl": {"post_first_question": ("true", "answer"), "post_followup": ("true", "answer"), "post_recap": ("true", "answer")},
        # message id, job, role, content, saved (its transaction began), the job was picked up
        "history": [["1", "job-1", "user", "Q1", "5000", "1000"], ["2", "job-1", "assistant", "ANSWER job-1", "5000", "1000"],
                    ["3", "job-2", "user", "Q2", "9900", "9000"], ["4", "job-2", "assistant", "ANSWER job-2", "9900", "9000"]]}


def run_case(root, name, case):
    d = os.path.join(root, name)
    os.makedirs(os.path.join(d, "post"))
    for label in ("first", "followup", "recap"):
        if case.get(label) is not None:
            file = {"first": "post_first_question", "followup": "post_followup", "recap": "post_recap"}[label]
            json.dump(case[label], open(os.path.join(d, "post", file + ".json"), "w"))
    with open(os.path.join(d, "results.jtl"), "w", newline="") as f:
        csv.writer(f).writerows([["timeStamp", "elapsed", "label", "responseCode", "responseMessage", "success"],
                                 ["1", "900", "ask", "502", "FAILED: a load question", "false"]]
                                + [["2", "900", label, "200", message, ok] for label, (ok, message) in case["jtl"].items()])
    json.dump(case["stats"], open(os.path.join(d, "post", "stats.json"), "w"))
    open(os.path.join(d, "post", "stats_code"), "w").write(case["stats_code"])
    if case["history"] is not None:
        with open(os.path.join(d, "post", "history.csv"), "w", newline="") as f:
            csv.writer(f).writerows([["id", "job_id", "role", "content", "saved_ms", "started_ms"]] + case["history"])
    p = subprocess.run([sys.executable, os.path.join(HERE, "check_post_run.py"), d], capture_output=True, text=True)
    out = os.path.join(d, "post_checks.json")
    sample = os.path.join(d, "sample_recap.txt")
    return (p.returncode, json.load(open(out)) if os.path.exists(out) else {"verdict": None, "checks": []},
            open(os.path.join(d, "post_checks.md")).read() if os.path.exists(out) else p.stderr,
            open(sample).read() if os.path.exists(sample) else None)


def main():
    cases = []   # name, the files, wanted verdict, the checks that must not be PASS ({name start: result}), text in post_checks.md, sample saved?

    def case(name, verdict, change=None, bad=None, text=None, sample=True):
        c = copy.deepcopy(good())
        if change:
            change(c)
        cases.append((name, c, verdict, bad or {}, text, sample))

    case("everything right", "PASS")
    case("one run: singular wording", "PASS", lambda c: c.update(
        stats=ONE_RUN, recap=dict(c["recap"], reply=reply("post-recap", "job-3", "recap", answer=recap_text(ONE_RUN)))))

    def wrong(field, value):
        def change(c):
            stats = dict(STATS, **{field: value})
            c["recap"]["reply"]["answer"] = recap_text(stats) + "\n\nWhat a day!"
        return change
    case("recap with a wrong season total", "FAIL", wrong("totalRuns", 13), {"recap matches": "FAIL"}, "season runs")
    case("recap with a wrong favorite lift", "FAIL", wrong("favoriteLift", 13), {"recap matches": "FAIL"}, "favorite lift")
    case("recap that leaves the facts out", "FAIL", lambda c: c["recap"]["reply"].update(answer="You had a great day!"),
         {"recap matches": "FAIL"}, "not stated")

    # the model's paragraph: a number that conflicts with the stats is a WARN, never a FAIL
    def says(paragraph):
        return lambda c: c["recap"]["reply"].update(answer=recap_text(STATS) + "\n\n" + paragraph)
    model = {"model's paragraph": "WARN"}
    case("model: another vertical", "PASS", says("You skied 14,250 feet today!"), model, "14,250 feet")
    case("model: another number of runs", "PASS", says("11 runs, wow."), model, "11 runs")
    case("model: a number of the stats, but of something else", "PASS", says("You skied 10 days!"), model, "10 days")
    case("model: a wrong day", "PASS", says("Day 221 was your best."), model, "day 221")
    case("model: a number without a unit that is nowhere in the stats", "PASS", says("You racked up 14,250!"), model, "14,250")
    case("model: rounded, not equal", "PASS", says("About 13.5k feet."), model, "13.5k feet")
    case("model: every number right", "PASS", says("On day 222 you did 10 runs and 13,400 vertical feet (13.4k feet) at 2 resorts, "
                                                   "4 runs on Lift 12; 12 runs and 15,400 ft in 2 days. Your 1st season!"))
    case("model: no numbers", "PASS", says("What a day!"))
    case("degraded recap: the facts alone", "PASS", lambda c: c["recap"]["reply"].update(
        answer=recap_text(STATS), degraded=True, fallbackReason="llm_timeout", llmCalls=0), None, "llm_timeout")
    case("stored recap: no model call", "PASS", lambda c: c["recap"]["reply"].update(llmCalls=0), None, "stored")
    case("recap timed out", "FAIL", lambda c: c["recap"].update(
        reply={"requestId": "post-recap", "event": "timeout", "code": 504, "jobId": "job-3"}), {"recap answered": "FAIL", "recap matches": "FAIL"}, "timeout", False)
    case("recap of a skier without rides", "FAIL", lambda c: (c.update(stats={"message": "no rides"}, stats_code="404"),
         c["recap"]["reply"].update(answer=no_rides_text(7), llmCalls=0)), {"recap matches": "FAIL"}, "no rides yet, no model call")

    # a reply to another request, or one JMeter marked as failed, is not an answer, whatever it says
    case("recap: the reply is for another request", "FAIL", lambda c: c["recap"]["reply"].update(requestId="post-old"),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "another request", False)
    case("recap: the reply names no request", "FAIL", lambda c: c["recap"]["reply"].pop("requestId"),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "another request", False)
    case("recap: JMeter marked it as failed", "FAIL", lambda c: c["jtl"].update(post_recap=("false", "Sampler error: read failed")),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "Sampler error: read failed", False)
    case("recap: no row in results.jtl", "FAIL", lambda c: c["jtl"].pop("post_recap"),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "no row in results.jtl", False)
    case("first question: the reply is for another request", "FAIL", lambda c: c["first"]["reply"].update(requestId="u1-9"),
         {"first question answered": "FAIL", "both turns": "FAIL"}, "another request")
    case("follow-up: the reply is for the first question", "FAIL", lambda c: c["followup"]["reply"].update(requestId="post-first"),
         {"follow-up stays": "FAIL", "both turns": "FAIL"}, "another request")
    case("follow-up: JMeter marked it as failed", "FAIL", lambda c: c["jtl"].update(post_followup=("false", "UNEXPECTED REPLY")),
         {"follow-up stays": "FAIL", "both turns": "FAIL"}, "UNEXPECTED REPLY")

    case("follow-up in another conversation", "FAIL", lambda c: c["followup"]["reply"].update(conversationId=OTHER),
         {"follow-up stays": "FAIL"})
    case("first reply without a conversationId", "FAIL", lambda c: (c["first"]["reply"].pop("conversationId"), c.update(followup=None, history=None)),
         {"first question answered": "FAIL", "follow-up stays": "FAIL", "both turns": "WARN"})
    case("first question timed out: no follow-up", "FAIL", lambda c: (c["first"].update(
        reply={"requestId": "post-first", "event": "timeout", "code": 504, "jobId": "job-1", "conversationId": CONV}), c.update(followup=None, history=[])),
         {"first question answered": "FAIL", "follow-up stays": "FAIL", "both turns": "FAIL"})
    case("first turn saved too late for the follow-up", "FAIL", lambda c: [h.__setitem__(4, "9500") for h in c["history"][:2]],
         {"both turns": "FAIL"}, "after the follow-up")
    case("first turn not saved", "FAIL", lambda c: c.update(history=c["history"][2:]), {"both turns": "FAIL"})
    case("saved answer is not the one sent", "FAIL", lambda c: c["history"][1].__setitem__(3, "SOMETHING ELSE"), {"both turns": "FAIL"})
    case("history tables not readable", "PASS", lambda c: c.update(history=None), {"both turns": "WARN"})

    root = tempfile.mkdtemp(prefix="concierge_post_test_")
    passed = 0
    for i, (name, c, verdict, bad, text, want_sample) in enumerate(cases):
        rc, out, md, sample = run_case(root, "case%02d" % i, c)
        got_bad = {k["name"]: k["result"] for k in out["checks"] if k["result"] != "PASS"}
        problems = []
        if out["verdict"] != verdict or rc != (0 if verdict == "PASS" else 1):
            problems.append("verdict %s, exit %s" % (out["verdict"], rc))
        if len(got_bad) != len(bad) or any(not any(g.startswith(b) and r == res for g, res in got_bad.items()) for b, r in bad.items()):
            problems.append("not-PASS checks %s, want %s" % (got_bad, bad))
        if text and text not in md:
            problems.append("no '%s' in post_checks.md" % text)
        if want_sample and sample != c["recap"]["reply"]["answer"] + "\n" or not want_sample and sample is not None:
            problems.append("sample_recap.txt is %r" % (sample and sample[:60]))
        passed += not problems
        print("%s  %s%s" % ("FAIL" if problems else "PASS", name, ": " + "; ".join(problems) if problems else ""))
    print("%d of %d cases passed%s" % (passed, len(cases), "" if passed == len(cases) else " (folders in %s)" % root))
    if passed == len(cases):
        shutil.rmtree(root)
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
