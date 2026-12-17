#!/usr/bin/env python3
"""
Checks after a measured concierge run: a two-turn conversation and one sample recap (run_concierge.sh calls it):

  python3 check_post_run.py RUN_DIR

Reads RUN_DIR/results.jtl (what JMeter recorded for each post_* message) and RUN_DIR/post/, written by post_checks.jmx
and run_concierge.sh:
  post_first_question.json, post_followup.json, post_recap.json    {"request", "reply", "elapsed_ms"} of each message
  stats.json, stats_code    GET /skiers/{id}/stats of the same skier, read just before the recap
  history.csv               the conversation's saved messages (concierge.conversation_messages), if they could be read
and writes post_checks.md/.json, and sample_recap.txt (the recap exactly as the user got it).

A reply counts as an answer only if it carries the request id of its own message and JMeter marked it as successful.
Two turns: the first question gets an answer and a conversationId; the follow-up, sent with that id, is answered in the
same conversation; the agent saved both turns, the first one before it picked up the follow-up (so it could load it).
Whether the model used the history is not visible here: that is in the agent's own logs.
Recap: every number in its facts (the first paragraph) must equal the skier's stats. A number in the model's paragraph
after it that conflicts with the stats is a WARN: feet, runs, days, "day N", "resort N" and "lift N" are each compared
with the stats of that kind, any other number with all of them. Not caught: a right number used for the wrong thing (the
season's feet as today's), and numbers written as words.
None of this is part of the load-test numbers. Exit status: 0 the checks passed (or only warned), 1 one failed.
"""
import csv
import json
import os
import re
import sys

UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
N = r"(\d[\d,]*)"
# the agent's facts (ski-agent/src/ski_agent/recap/recap_template.py)
DAY = re.compile(r"On day (\d+) you skied %s vertical feet across %s runs? at resorts? (\d+(?:, \d+)*)" % (N, N))
LIFT = re.compile(r"favorite lift is (.+?) \(%s runs?\)" % N)
SEASON = re.compile(r"Season so far: %s vertical feet and %s runs? over %s days?" % (N, N, N))
BEST = re.compile(r"best day was day (\d+) with %s feet" % N)
# a number in the model's paragraph (13,400 or 13.4k; not 1st), and the word that says what it counts
NUMBER = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(k?)(?=\W|$|ft\b|feet\b)", re.I)
BEFORE = re.compile(r"\b(day|resort|lift|skier)\s*#?$", re.I)
AFTER = re.compile(r"[\s-]*(?:[a-z]+[\s-]+)?(vertical feet|feet|foot|ft|vertical|runs?|rides?|days?|resorts?)\b", re.I)


def load(run, name):
    p = os.path.join(run, "post", name)
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except ValueError:
        return None


def load_message(run, label):
    """{"request", "reply", "elapsed_ms"} of one message, with JMeter's verdict on it; None if it was not sent."""
    x = load(run, label + ".json")
    if x is None:
        return None
    x["jmeter"] = None
    p = os.path.join(run, "results.jtl")
    if os.path.exists(p):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("label") == label:
                    x["jmeter"] = {"success": r.get("success") == "true",
                                   "message": r.get("failureMessage") or r.get("responseMessage") or "no reason recorded"}
    return x


def num(text):
    return int(text.replace(",", ""))


def problem(x):
    """Why this message has no valid answer, or None if it has one."""
    if x is None:
        return "not sent"
    r = x.get("reply")
    if not r:
        return "no final reply"
    asked = x["request"]["requestId"]
    if r.get("requestId") != asked:
        return "the reply is for another request: its requestId is %s, the message's is %s" % (r.get("requestId"), asked)
    if r.get("event") != "answer" or r.get("code") != 200:
        return "%s %s: %s" % (r.get("event"), r.get("code"), r.get("error") or r.get("message") or "")
    if not str(r.get("answer") or "").strip():
        return "an answer without text"
    if x["jmeter"] is None:
        return "no row in results.jtl for it"
    if not x["jmeter"]["success"]:
        return "JMeter marked it as failed: %s" % x["jmeter"]["message"]
    return None


def answered(x):
    return problem(x) is None


def got(x):
    """What came back, in a few words."""
    if not answered(x):
        return problem(x)
    r, how = x["reply"], "answer"
    if r.get("degraded"):
        how = "degraded answer (%s)" % r.get("fallbackReason")
    elif r.get("kind") == "recap" and r.get("llmCalls") == 0:
        how = ("answer (no rides yet, no model call)" if "no rides yet" in r["answer"] else
               "answer stored earlier for this skier and day (no model call)")
    return "%s in %d ms" % (how, x.get("elapsed_ms") or 0)


def expected_facts(stats):
    """The recap's facts, computed here from the stats endpoint's answer."""
    days = {}
    for r in stats["perResortDay"]:
        d = days.setdefault(r["dayID"], [0, 0, set()])
        d[0] += r["runs"]
        d[1] += r["vertical"]
        d[2].add(r["resortID"])
    last = max(days)
    best = min(days, key=lambda d: (-days[d][1], d))
    return [("day", last), ("day runs", days[last][0]), ("day vertical (ft)", days[last][1]), ("day resorts", sorted(days[last][2])),
            ("favorite lift", stats["favoriteLift"]), ("favorite lift runs", stats["favoriteLiftRuns"]),
            ("season runs", stats["totalRuns"]), ("season vertical (ft)", stats["totalVertical"]), ("season days", len(days)),
            ("best day", best), ("best day vertical (ft)", days[best][1])]


def stated_facts(text):
    out = {}
    m = DAY.search(text)
    if m:
        out.update({"day": int(m[1]), "day vertical (ft)": num(m[2]), "day runs": num(m[3]),
                    "day resorts": sorted(int(x) for x in m[4].split(", "))})
    m = LIFT.search(text)
    if m:
        lift = re.fullmatch(r"Lift (\d+)", m[1])
        out.update({"favorite lift": int(lift[1]) if lift else m[1], "favorite lift runs": num(m[2])})
    m = SEASON.search(text)
    if m:
        out.update({"season vertical (ft)": num(m[1]), "season runs": num(m[2]), "season days": num(m[3])})
    m = BEST.search(text)
    if m:
        out.update({"best day": int(m[1]), "best day vertical (ft)": num(m[2])})
    return out


def check_paragraph(text, stats):
    """The numbers of the model's paragraph against the stats, each with those of its own kind."""
    name = "model's paragraph agrees with the stats"
    if not text.strip():
        return name, "PASS", "no model's paragraph: the facts alone"
    f = dict(expected_facts(stats))
    feet = {f["day vertical (ft)"], f["season vertical (ft)"], f["best day vertical (ft)"]}
    runs = {f["day runs"], f["season runs"], f["favorite lift runs"]}
    resorts = {r["resortID"] for r in stats["perResortDay"]}
    of = {"day": {f["day"], f["best day"]}, "resort": resorts, "lift": {f["favorite lift"]}, "skier": {stats.get("skierID")},
          "days": {f["season days"]}, "resorts": {len(f["day resorts"]), len(resorts)}, "runs": runs, "feet": feet}
    every = set().union(*of.values())
    found, wrong = 0, []
    for m in NUMBER.finditer(text):
        found += 1
        value = round(float(m[1].replace(",", "") + (m[2] or "")) * (1000 if m[3] else 1), 2)
        before, after = BEFORE.search(text[:m.start()]), AFTER.match(text[m.end():])
        if before:
            kind, said = before[1].lower(), "%s %s" % (before[1].lower(), m[0])
        elif after:
            unit = after[1].lower()
            kind = "runs" if unit[:3] in ("run", "rid") else "days" if unit[:3] == "day" else "resorts" if unit[:3] == "res" else "feet"
            said = "%s %s" % (m[0], unit)
        else:
            kind, said = None, m[0]
        if value not in (of[kind] if kind else every):
            wrong.append("%s (%s)" % (said, "stats: " + " or ".join("{:,}".format(v) for v in sorted(of[kind])) if kind else "nowhere in the stats"))
    if wrong:
        return name, "WARN", "conflicts with the stats: " + "; ".join(dict.fromkeys(wrong))
    return name, "PASS", "%d numbers, all in the stats" % found if found else "no numbers in it"


def check_turns(first, follow, history):
    conv = ((first or {}).get("reply") or {}).get("conversationId")
    good_id = isinstance(conv, str) and UUID.fullmatch(conv) is not None
    yield ("first question answered, with a conversationId", "PASS" if answered(first) and good_id else "FAIL",
           got(first) + ("" if good_id else "; no conversationId in the reply (is the deployed server older than commit 88c8412?)"))
    if follow is None:
        yield "follow-up stays in the conversation", "FAIL", "not sent: it needs the first reply's conversationId"
    else:
        r = follow.get("reply") or {}
        wrong = []
        if not answered(follow):
            wrong.append("no answer")
        elif r.get("conversationId") != conv:
            wrong.append("its reply names another conversation")
        elif r.get("jobId") == first["reply"].get("jobId"):
            wrong.append("it repeats the first question's job")
        yield ("follow-up stays in the conversation", "FAIL" if wrong else "PASS",
               got(follow) + ("; " + ", ".join(wrong) if wrong else "; same skier, same conversationId, a job of its own"))
    name = "both turns saved, the first before the follow-up was picked up"
    if history is None:
        yield name, "WARN", "not checked: the agent's table concierge.conversation_messages could not be read"
        return
    if not answered(first) or not answered(follow):
        yield name, "FAIL", "%d messages saved; a turn without an answer is not saved" % len(history)
        return
    wrong = []
    for label, x in (("first", first), ("follow-up", follow)):
        rows = [(h["role"], h["content"]) for h in history if h["job_id"] == x["reply"].get("jobId")]
        want = [("user", x["request"]["question"]), ("assistant", x["reply"]["answer"])]
        if rows != want:
            wrong.append("the %s turn is %s" % (label, "not saved" if not rows else "saved with other text than was sent and answered"))
    if not wrong:
        saved = max(int(h["saved_ms"]) for h in history if h["job_id"] == first["reply"]["jobId"])
        started = next((int(h["started_ms"]) for h in history if h["job_id"] == follow["reply"]["jobId"] and h["started_ms"]), None)
        if started is None:
            wrong.append("the follow-up's job row has no start time")
        elif saved >= started:
            wrong.append("the first turn was saved %d ms after the follow-up was picked up: it was answered without it" % (saved - started))
    yield (name, "FAIL" if wrong else "PASS", "; ".join(wrong) if wrong else
           "4 messages; the first turn was saved %d ms before the follow-up was picked up" % (started - saved))


def check_recap(recap, stats, code):
    """-> the checks, and the lines of the fact table"""
    checks = [("recap answered", "PASS" if answered(recap) else "FAIL", got(recap))]
    name = "recap matches the skier's stats"
    if not answered(recap):
        return checks + [(name, "FAIL", "no recap to check")], []
    if code != "200" or not (stats or {}).get("perResortDay"):
        return checks + [(name, "FAIL", "GET /skiers/{id}/stats answered %s: not a skier with known rides. Load the test data, or "
                                        "choose another skier with --check-skier" % code)], []
    facts, _, narrative = recap["reply"]["answer"].partition("\n\n")
    said, want = stated_facts(facts), expected_facts(stats)
    table, wrong = [], []
    show = lambda v: ", ".join(map(str, v)) if isinstance(v, list) else "{:,}".format(v) if isinstance(v, int) else str(v)
    for fact, value in want:
        if fact not in said:
            result = "not stated"
        elif fact == "favorite lift" and isinstance(said[fact], str):
            result = "a name: not checked"
        else:
            result = "ok" if said[fact] == value else "WRONG"
        if result in ("not stated", "WRONG"):
            wrong.append("%s %s" % (fact, "not stated" if result == "not stated" else "%s instead of %s" % (show(said[fact]), show(value))))
        table.append("| %s | %s | %s | %s |" % (fact, show(said[fact]) if fact in said else "-", show(value), result))
    detail = "; ".join(wrong) if wrong else "all %d facts equal GET /skiers/{id}/stats" % len(want)
    if wrong and recap["reply"].get("llmCalls") == 0 and not recap["reply"].get("degraded"):
        detail += " (a recap stored earlier: the skier's stats may have changed since; choose another skier with --check-skier)"
    return checks + [(name, "FAIL" if wrong else "PASS", detail), check_paragraph(narrative, stats)], table


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 check_post_run.py RUN_DIR")
    run = sys.argv[1]
    first, follow, recap = (load_message(run, label) for label in ("post_first_question", "post_followup", "post_recap"))
    stats = load(run, "stats.json")
    cp = os.path.join(run, "post", "stats_code")
    code = open(cp).read().strip() if os.path.exists(cp) else "nothing"
    hp = os.path.join(run, "post", "history.csv")
    history = list(csv.DictReader(open(hp, newline="", encoding="utf-8"))) if os.path.exists(hp) else None

    turns = list(check_turns(first, follow, history))
    recap_checks, table = check_recap(recap, stats, code)
    checks = turns + recap_checks
    verdict = "FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"
    warned = sum(1 for c in checks if c[1] == "WARN")
    sample = os.path.join(run, "sample_recap.txt")       # the agent team's analyze.py puts sample_recap* into its report
    if answered(recap):
        open(sample, "w", encoding="utf-8").write(recap["reply"]["answer"] + "\n")
    elif os.path.exists(sample):
        os.remove(sample)

    cell = lambda t: str(t).replace("|", "\\|").replace("\n", " ")
    quote = lambda t: ["> " + line for line in str(t).splitlines()]
    skier = ((recap or first or {}).get("request") or {}).get("skierID")
    md = ["# Checks after the measured run: %s%s" % (verdict, ", %d WARN" % warned if warned else ""), "",
          "Sent after the load test had ended (skier %s); not part of its numbers." % skier, "",
          "| check | result | detail |", "|---|---|---|"] + ["| %s | %s | %s |" % tuple(map(cell, c)) for c in checks]
    md += ["", "## Two turns", ""]
    for x in (first, follow):
        if x:
            md += ["**%s**" % x["request"].get("question"), ""] + quote((x.get("reply") or {}).get("answer") if answered(x) else got(x)) + [""]
    md += ["## Sample recap", ""] + quote(recap["reply"]["answer"] if answered(recap) else got(recap))
    if table:
        md += ["", "| fact | recap | stats | |", "|---|---|---|---|"] + table
    open(os.path.join(run, "post_checks.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump({"verdict": verdict, "checks": [{"name": a, "result": b, "detail": c} for a, b, c in checks]},
              open(os.path.join(run, "post_checks.json"), "w"), indent=2)
    print("\n".join(md))
    return 1 if verdict == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
