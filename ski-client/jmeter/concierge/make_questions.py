#!/usr/bin/env python3
"""
The questions for the concierge test: the same file for every run (fixed seed), so runs are comparable.

  python3 make_questions.py --profile local          # writes ../data/local/concierge_questions.csv
  python3 make_questions.py --profile aws

The skiers are the ones the JMeter test data loads on day 222 (profile local: skiers 1..1,000; aws: 1..50,000), so the
agent's tools (GET /skiers/{id}/stats, GET /resorts/{id}/leaderboard) find data. Each row is one message for the
WebSocket /concierge-ws, without its requestId (JMeter adds a unique one):
  kind|body       kind is ask or recap (the sample label); body is the rest of the JSON message
About 80% "ask" questions (half of them about a friend), 20% "recap" requests (see HANDSHAKE_AGENT.md, section 2b).
"""
import argparse
import hashlib
import json
import os
import random

PROFILES = {"local": 1_000, "aws": 50_000}   # read skiers of make_test_data.py, day 222
DAY = 222
ASK = [
    "How did I do today?",
    "How many runs and how much vertical did I ski today?",
    "Where do I rank on the leaderboard today?",
    "Which lift should I ride next to climb the leaderboard?",
    "What was my favorite lift?",
]
ASK_FRIEND = [
    "How did I do compared to my friend today?",
    "Did I ski more vertical than my friend today?",
    "Which lift should I hit next to beat my friend?",
    "Who had more runs today, me or my friend?",
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=sorted(PROFILES), required=True)
    ap.add_argument("--rows", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=6650)
    ap.add_argument("--recap-share", type=float, default=0.2)
    ap.add_argument("--friend-share", type=float, default=0.5, help="share of the ask questions that name a friend")
    a = ap.parse_args()
    skiers = PROFILES[a.profile]
    rnd = random.Random(a.seed)
    lines = []
    for _ in range(a.rows):
        skier = rnd.randint(1, skiers)
        if rnd.random() < a.recap_share:
            kind, msg = "recap", {"kind": "recap", "skierID": skier}
        else:
            kind, msg = "ask", {"kind": "ask", "skierID": skier, "resortID": rnd.randint(1, 10), "dayID": DAY}
            if rnd.random() < a.friend_share:
                friend = rnd.randint(1, skiers - 1)
                msg["friendID"] = friend if friend < skier else friend + 1   # never the same skier
                msg["question"] = rnd.choice(ASK_FRIEND)
            else:
                msg["question"] = rnd.choice(ASK)
        body = json.dumps(msg, separators=(",", ":"))[1:-1]   # without the braces: JMeter puts the requestId in front
        assert "|" not in body
        lines.append("%s|%s" % (kind, body))
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", a.profile)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "concierge_questions.csv")
    text = "\n".join(lines) + "\n"
    with open(path, "w") as f:
        f.write(text)
    kinds = [l.split("|", 1)[0] for l in lines]
    print("%s: %d questions (%d ask, %d recap), skiers 1..%d, sha256 %s" % (
        os.path.normpath(path), len(lines), kinds.count("ask"), kinds.count("recap"), skiers,
        hashlib.sha256(text.encode()).hexdigest()))


if __name__ == "__main__":
    main()
