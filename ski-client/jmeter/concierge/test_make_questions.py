#!/usr/bin/env python3
"""
Regression test of make_questions.py, the load test's questions (a second; nothing else needed):

  python3 test_make_questions.py

The questions must be ask questions only, use only fields the server reads (checked against ski-server's ConciergeService),
say nothing about a friend, come out the same every time, and replace an older questions file. Exit status 0 if all pass.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SERVICE = os.path.join(HERE, "..", "..", "..", "ski-server", "src", "main", "java", "util", "ConciergeService.java")
OLD_ROW = 'ask|"kind":"ask","skierID":5,"resortID":1,"dayID":222,"friendID":9,"question":"Did I ski more vertical than my friend today?"\n'


def make(path, *more):
    p = subprocess.run([sys.executable, os.path.join(HERE, "make_questions.py"), "--profile", "local", "--out", path, *more],
                       capture_output=True, text=True)
    return open(path).read() if os.path.exists(path) else "", p.stdout + p.stderr


def main():
    with tempfile.TemporaryDirectory(prefix="concierge_questions_test_") as d:
        path = os.path.join(d, "concierge_questions.csv")
        open(path, "w").write(OLD_ROW)
        text, said = make(path)
        again, said_again = make(path)
        other, _ = make(os.path.join(d, "second.csv"))
    rows = [line.split("|", 1) for line in text.splitlines()]
    try:
        messages = [json.loads("{%s}" % body) for _, body in rows]
    except ValueError:
        messages = []
    request = re.search(r"class Req \{(.*?)\n    \}", open(SERVICE).read(), re.S)
    fields = set(re.findall(r"public \w+ (\w+);", request[1])) if request else set()
    cases = [
        ("an older file (with friendID) is replaced, and the script says so", text != OLD_ROW and "replaced" in said),
        ("the second time nothing changes", text == again and "unchanged" in said_again),
        ("the same questions in every copy", text == other and len(rows) == 2000),
        ("ask questions only", bool(rows) and {k for k, _ in rows} == {"ask"} and {m.get("kind") for m in messages} == {"ask"}),
        ("no friend, in the fields or the text", bool(rows) and "friend" not in text.lower()),
        ("only fields the server reads", bool(messages) and "question" in fields and all(set(m) <= fields for m in messages)),
        ("each starts its own conversation (no conversationId)", bool(messages) and not any("conversationId" in m for m in messages)),
        ("valid for the server", bool(messages) and all(1 <= m["skierID"] <= 1000 and 1 <= m["resortID"] <= 10 and m["dayID"] == 222
                                                      and 0 < len(m["question"]) <= 500 for m in messages)),
    ]
    for name, ok in cases:
        print("%s  %s" % ("PASS" if ok else "FAIL", name))
    passed = sum(1 for _, ok in cases if ok)
    print("%d of %d cases passed" % (passed, len(cases)))
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
