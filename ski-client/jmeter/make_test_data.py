#!/usr/bin/env python3
"""
Makes the data for the mixed JMeter test. The seed is fixed, so every run and every laptop gets the same files
(run.json records their SHA-256, so two runs can be checked to have used the same data).

  python3 make_test_data.py --profile local     # small, for a laptop stack: 1,000 read skiers, 10,000 preload swipes
  python3 make_test_data.py --profile aws       # 50,000 read skiers, 500,000 preload swipes

Writes data/<profile>/:
  preload.csv     the starting swipes: skiers 1..N on day 222. Sent once after a database reset (run_mixed.sh --reset).
  requests.csv    the mixed requests: 50% GET stats, 20% GET leaderboard, 30% POST swipe. Every read row carries the
                  answer it must get, computed from preload.csv.
  manifest.json   the settings, the totals the database must hold after the preload, and the SHA-256 of both files.

The reads only ask about skiers 1..N on day 222; the writes only go to skiers 50,001..100,000 on day 223. So the writes
never change what is read, and the expected answers stay exact for the whole run, with or without a cache.

Only random.Random.random() is used (its sequence for a seed is stable across Python versions); the shuffles and picks
are done here, not with random.shuffle/sample/choices, whose algorithms have changed between versions.
"""
import argparse
import csv
import hashlib
import json
import os
import random
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SEASON = 2026          # recorded only; the URL carries it, the server does not store it
READ_DAY = 222         # the preload's day: what the reads ask about
WRITE_DAY = 223        # the mixed test's swipes go here, so they never change a read's answer
WRITE_SKIERS = (50_001, 100_000)
TOP = 10               # leaderboard size asked for (?top=10)

PROFILES = {
    "local": dict(read_skiers=1_000, preload=10_000, hot=50, requests=20_000),
    "aws": dict(read_skiers=50_000, preload=500_000, hot=500, requests=300_000),
}
COLUMNS = ["op", "resort", "day", "skier", "lift", "time",
           "exp_runs", "exp_vertical", "exp_fav_lift", "exp_fav_runs", "exp_resorts", "exp_top"]


class Rng:
    """Deterministic picks built on random() only."""

    def __init__(self, seed):
        self.r = random.Random(seed)

    def random(self):
        return self.r.random()

    def below(self, n):                   # 0 .. n-1
        return int(self.r.random() * n)

    def between(self, lo, hi):            # lo .. hi, both included
        return lo + self.below(hi - lo + 1)

    def shuffle(self, items):             # Fisher-Yates
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def swipe_row(resort, day, skier, lift, time):
    return {"op": "swipe", "resort": resort, "day": day, "skier": skier, "lift": lift, "time": time}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=sorted(PROFILES), required=True)
    ap.add_argument("--seed", type=int, default=6650)
    ap.add_argument("--read-skiers", type=int, help="skiers 1..N get preload swipes and are read")
    ap.add_argument("--preload", type=int, help="number of preload swipes (at least --read-skiers)")
    ap.add_argument("--hot", type=int, help="80%% of the stats reads go to this many 'hot' skiers")
    ap.add_argument("--requests", type=int, help="rows in requests.csv (the file is reused from the top when a run needs more)")
    ap.add_argument("--mix", default="50,20,30", help="percent of stats, leaderboard, swipe (default 50,20,30)")
    ap.add_argument("--lifts", default=os.path.join(HERE, "..", "..", "ski-server", "src", "main", "resources", "lift_vertical.json"),
                    help="the server's liftID -> vertical table")
    ap.add_argument("--out", help="output folder (default data/<profile>)")
    a = ap.parse_args()

    p = dict(PROFILES[a.profile])
    for key in ("read_skiers", "preload", "hot", "requests"):
        if getattr(a, key) is not None:
            p[key] = getattr(a, key)
    n_read, n_preload, n_hot, n_requests = p["read_skiers"], p["preload"], p["hot"], p["requests"]
    mix = [int(x) for x in a.mix.split(",")]
    if len(mix) != 3 or sum(mix) != 100:
        raise SystemExit("--mix needs three percentages that add up to 100")
    if not 1 <= n_read < WRITE_SKIERS[0]:
        raise SystemExit("--read-skiers must be between 1 and %d (the writes use %d..%d)" % (WRITE_SKIERS[0] - 1, *WRITE_SKIERS))
    if n_preload < n_read:
        raise SystemExit("--preload must be at least --read-skiers (every read skier gets at least one ride)")
    if not 1 <= n_hot <= n_read:
        raise SystemExit("--hot must be between 1 and --read-skiers")

    with open(a.lifts) as f:
        vertical = {int(k): int(v) for k, v in json.load(f)["lifts"].items()}
    if sorted(vertical) != list(range(1, 41)):
        raise SystemExit("expected verticals for lifts 1..40 in " + a.lifts)

    out = a.out or os.path.join(HERE, "data", a.profile)
    os.makedirs(out, exist_ok=True)
    rng = Rng(a.seed)

    # --- preload: every read skier once, the rest at random; then shuffled so the order looks like real traffic
    skiers = list(range(1, n_read + 1)) + [rng.between(1, n_read) for _ in range(n_preload - n_read)]
    preload = [swipe_row(rng.between(1, 10), READ_DAY, s, rng.between(1, 40), rng.between(1, 360)) for s in skiers]
    rng.shuffle(preload)

    # --- the answers the server must give after the preload (same rules as the server's queries)
    runs, vert, resorts = Counter(), Counter(), defaultdict(set)
    lift_runs = defaultdict(Counter)                     # skier -> lift -> runs        (table skier_lift)
    board = defaultdict(lambda: defaultdict(lambda: [0, 0]))   # resort -> skier -> [vertical, runs] (skier_day, day 222)
    for r in preload:
        s, v = r["skier"], vertical[r["lift"]]
        runs[s] += 1
        vert[s] += v
        resorts[s].add(r["resort"])
        lift_runs[s][r["lift"]] += 1
        b = board[r["resort"]][s]
        b[0] += v
        b[1] += 1
    expected_stats = {}
    for s in range(1, n_read + 1):
        # favorite lift: most runs, ties to the lowest lift id (ORDER BY runs DESC, lift_id)
        fav_lift, fav_runs = min(lift_runs[s].items(), key=lambda kv: (-kv[1], kv[0]))
        expected_stats[s] = (runs[s], vert[s], fav_lift, fav_runs, len(resorts[s]))
    expected_top = {}
    for resort in range(1, 11):
        # leaderboard: ORDER BY vertical DESC, skier_id LIMIT 10
        rows = sorted(board[resort].items(), key=lambda kv: (-kv[1][0], kv[0]))[:TOP]
        expected_top[resort] = "|".join("%d:%d:%d" % (s, v, n) for s, (v, n) in rows)

    # --- the mixed requests
    hot = list(range(1, n_read + 1))
    for i in range(n_hot):                               # partial Fisher-Yates: the first n_hot are a random sample
        j = i + rng.below(n_read - i)
        hot[i], hot[j] = hot[j], hot[i]
    hot = hot[:n_hot]
    requests = []
    for _ in range(n_requests):
        x = rng.below(100)
        if x < mix[0]:
            s = hot[rng.below(n_hot)] if rng.random() < 0.8 else rng.between(1, n_read)
            e = expected_stats[s]
            requests.append({"op": "stats", "day": READ_DAY, "skier": s, "exp_runs": e[0], "exp_vertical": e[1],
                             "exp_fav_lift": e[2], "exp_fav_runs": e[3], "exp_resorts": e[4]})
        elif x < mix[0] + mix[1]:
            resort = rng.between(1, 10)
            requests.append({"op": "lb", "resort": resort, "day": READ_DAY, "exp_top": expected_top[resort]})
        else:
            requests.append(swipe_row(rng.between(1, 10), WRITE_DAY, rng.between(*WRITE_SKIERS),
                                      rng.between(1, 40), rng.between(1, 360)))

    files = {}
    for name, rows in (("preload.csv", preload), ("requests.csv", requests)):
        path = os.path.join(out, name)
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        files[name] = {"rows": len(rows), "sha256": sha256(path)}

    ops = Counter(r["op"] for r in requests)
    manifest = {
        "profile": a.profile, "seed": a.seed, "season": SEASON, "read_day": READ_DAY, "write_day": WRITE_DAY,
        "read_skiers": [1, n_read], "write_skiers": list(WRITE_SKIERS), "hot_skiers": n_hot, "mix_percent": mix,
        "preload": {"swipes": len(preload), "runs_day_%d" % READ_DAY: sum(runs.values()),
                    "vertical_day_%d" % READ_DAY: sum(vert.values())},
        "requests": {"rows": len(requests), "stats": ops["stats"], "leaderboard": ops["lb"], "swipe": ops["swipe"]},
        "files": files, "lift_table_sha256": sha256(a.lifts),
    }
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print("wrote %s: preload %d swipes (%d skiers), requests %d (stats %d, leaderboard %d, swipe %d)"
          % (out, len(preload), n_read, len(requests), ops["stats"], ops["lb"], ops["swipe"]))


if __name__ == "__main__":
    main()
