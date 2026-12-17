#!/usr/bin/env python3
"""
The questions of the concierge load test. The seed is fixed, so every run and every laptop gets the same file, and the
healthy, slow and rate-limited runs ask the same questions in the same order:

  python3 make_questions.py --profile local          # writes ../data/local/concierge_questions.csv
  python3 make_questions.py --profile aws

run_concierge.sh calls it before every run: an older file is replaced (do not edit the file, change the questions here).
run.json records its SHA-256, and compare_concierge.py warns when two runs asked different questions.

Each row is one message for the WebSocket /concierge-ws, without its requestId (JMeter adds a unique one):
  kind|body       kind is always ask (the sample label); body is the rest of the JSON message
with the fields the server reads: skierID, resortID, dayID and question. There is no conversationId, so each question
starts a conversation of its own. The skiers are the ones the JMeter test data loads on day 222 (profile local: skiers
1..1,000; aws: 1..50,000), and the questions are about what the agent has tools for: the skier's own stats, the resort's
leaderboard, and resort information.

Only random.Random.random() is used (its sequence for a seed is stable across Python versions, as in make_test_data.py).
"""
import argparse
import hashlib
import json
import os
import random

PROFILES = {"local": 1_000, "aws": 50_000}   # read skiers of make_test_data.py, day 222
DAY = 222
QUESTIONS = [
    "How did I do today?",                                          # get_skier_stats
    "How many runs and how much vertical did I ski today?",
    "What is my favorite lift?",
    "Where do I rank on the leaderboard today?",                    # get_resort_leaderboard
    "Which lift should I ride next to climb the leaderboard?",
    "When do the lifts open and close at this resort?",             # search_resort_info
    "Which trails at this resort are good for an intermediate skier?",
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=sorted(PROFILES), required=True)
    ap.add_argument("--rows", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=6650)
    ap.add_argument("--out", help="the file to write (default ../data/<profile>/concierge_questions.csv)")
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    below = lambda n: int(rnd.random() * n)      # 0 .. n-1
    lines = []
    for _ in range(a.rows):
        msg = {"kind": "ask", "skierID": 1 + below(PROFILES[a.profile]), "resortID": 1 + below(10), "dayID": DAY,
               "question": QUESTIONS[below(len(QUESTIONS))]}
        body = json.dumps(msg, separators=(",", ":"))[1:-1]   # without the braces: JMeter puts the requestId in front
        assert "|" not in body
        lines.append("ask|" + body)
    text = "\n".join(lines) + "\n"
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", a.profile, "concierge_questions.csv")
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if text != old:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    print("%s: %d ask questions, skiers 1..%d, sha256 %s (%s)" % (
        os.path.normpath(path), len(lines), PROFILES[a.profile], hashlib.sha256(text.encode()).hexdigest(),
        "new" if old is None else "unchanged" if text == old else "replaced an older file with other questions"))


if __name__ == "__main__":
    main()
