#!/usr/bin/env python3
"""
Database facts for the backup and the restore check. Talks to PostgreSQL through a psql command given as one string
(for example "docker exec -i pg psql -U ski -d ski"), so it needs no Python driver.

  dbcheck.py snapshot --psql CMD
      JSON: server version, exact row count of every table, and the names of the tables' indexes and the materialized
      views. pg_backup.sh records it just before and just after the dump.

  dbcheck.py verify --manifest M --restored-psql CMD [--expected requests.csv] [--source-psql CMD] [--out-json F] [--out-md F]
      Checks a restored database:
        - the same tables, indexes and materialized views as the backup (and every view populated);
        - every table's row count between the counts before and after the dump (equal when nothing was written meanwhile);
        - with --expected: the read day's total runs and vertical equal the test data's preload (manifest.json next to
          requests.csv), which covers every preloaded skier, not only the ones the test asks about;
        - skier stats and leaderboards, computed with the server's own queries (StatsDao), equal to
            the JMeter test's expected answers (--expected, the requests.csv of ski-client/jmeter), and/or
            the live source database (--source-psql; exact only for data not written after the backup).
      Exit status 0 if everything matched, 1 if not.
"""
import argparse
import csv
import json
import os
import shlex
import subprocess
import sys

SNAPSHOT_SQL = r"""
WITH app_objects AS (
  SELECT c.relkind, c.relispopulated, n.nspname, c.relname,
         format('%I.%I', n.nspname, c.relname) AS qualified
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
)
SELECT json_build_object(
  'scope_version', 2,
  'server_version', current_setting('server_version'),
  'extensions', (SELECT json_agg(extname ORDER BY extname) FROM pg_extension),
  'tables', COALESCE((SELECT json_object_agg(qualified,
                    (xpath('/row/n/text()', query_to_xml(format('SELECT count(*) AS n FROM %s', qualified), false, true, '')))[1]::text::bigint
                    ORDER BY qualified) FROM app_objects WHERE relkind IN ('r','p')), '{}'::json),
  'indexes', (SELECT json_agg(qualified ORDER BY qualified) FROM app_objects WHERE relkind IN ('i','I')),
  'matviews', (SELECT json_agg(qualified ORDER BY qualified) FROM app_objects WHERE relkind = 'm'),
  'matviews_unpopulated', (SELECT json_agg(qualified ORDER BY qualified) FROM app_objects WHERE relkind = 'm' AND NOT relispopulated))
"""


def psql(cmd, sql):
    """Runs SQL (on stdin) with the psql command; returns the output lines."""
    args = shlex.split(cmd) + ["-X", "-At", "-F", "|", "-v", "ON_ERROR_STOP=1", "-f", "-"]
    p = subprocess.run(args, input=sql, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("psql failed (%s): %s" % (cmd.split()[0], p.stderr.strip()[:500]))
    return [line for line in p.stdout.splitlines() if line != ""]


def snapshot(cmd):
    return json.loads(psql(cmd, SNAPSHOT_SQL)[0])


def legacy_public_snapshot(restored):
    """Old manifests used the bare names of ordinary public tables, indexes and matviews."""
    def public_name(name):
        bare = name[len("public."):]
        return bare[1:-1].replace('""', '"') if bare.startswith('"') else bare
    return {**restored,
            "tables": {public_name(k): v for k, v in restored["tables"].items() if k.startswith("public.")},
            **{key: [public_name(k) for k in restored[key] or [] if k.startswith("public.")]
               for key in ("indexes", "matviews", "matviews_unpopulated")}}


def restore_image(manifest):
    facts = manifest["after"]
    major = int(facts["server_version"].split(".")[0])
    # Older manifests do not say whether vector was installed. The vector image can also restore plain databases.
    if "extensions" not in facts or "vector" in (facts["extensions"] or []):
        return "pgvector/pgvector:pg%d" % major
    return "postgres:%d" % major


def stats(cmd, skiers):
    """skierID -> (totalRuns, totalVertical, favoriteLift, favoriteLiftRuns, resort-day rows), as GET /skiers/{id}/stats."""
    if not skiers:
        return {}
    sql = """
SELECT d.skier_id, d.runs, d.vertical, f.lift_id, f.runs, d.n
FROM (SELECT skier_id, SUM(runs) AS runs, SUM(vertical) AS vertical, COUNT(*) AS n
      FROM skier_day WHERE skier_id = ANY('{%s}'::int[]) GROUP BY skier_id) d
LEFT JOIN LATERAL (SELECT lift_id, runs FROM skier_lift WHERE skier_id = d.skier_id ORDER BY runs DESC, lift_id LIMIT 1) f ON true;
""" % ",".join(str(s) for s in sorted(skiers))
    out = {}
    for line in psql(cmd, sql):
        s, *rest = line.split("|")
        out[int(s)] = tuple(rest)
    return out


def leaderboards(cmd, boards):
    """(resort, day) -> "skier:vertical:runs|..." of the top 10, as GET /resorts/{r}/leaderboard?day=&top=10."""
    if not boards:
        return {}
    values = ",".join("(%d,%d)" % b for b in sorted(boards))
    sql = """
SELECT b.r, b.d, COALESCE((SELECT string_agg(t.skier_id || ':' || t.vertical || ':' || t.runs, '|' ORDER BY t.vertical DESC, t.skier_id)
                            FROM (SELECT skier_id, vertical, runs FROM skier_day WHERE resort_id = b.r AND day_id = b.d
                                  ORDER BY vertical DESC, skier_id LIMIT 10) t), '')
FROM (VALUES %s) AS b(r, d);
""" % values
    out = {}
    for line in psql(cmd, sql):
        r, d, top = line.split("|", 2)
        out[(int(r), int(d))] = top
    return out


def load_expected(path):
    st, lb = {}, {}
    for r in csv.DictReader(open(path)):
        if r["op"] == "stats":
            st[int(r["skier"])] = (r["exp_runs"], r["exp_vertical"], r["exp_fav_lift"], r["exp_fav_runs"], r["exp_resorts"])
        elif r["op"] == "lb":
            lb[(int(r["resort"]), int(r["day"]))] = r["exp_top"]
    return st, lb


def compare(name, want, got, what):
    wrong = [k for k in sorted(want) if got.get(k) != want[k]]
    detail = "%d %s, %d different" % (len(want), what, len(wrong))
    if wrong:
        k = wrong[0]
        detail += "; e.g. %s: restored %s, expected %s" % (k, got.get(k), want[k])
    return (name, "PASS" if not wrong and want else "FAIL", detail)


def verify(a):
    m = json.load(open(a.manifest))
    before, after = m["before"], m["after"]
    restored = snapshot(a.restored_psql)
    checks = []
    schema_fields = ["indexes", "matviews"]
    if after.get("scope_version", 1) == 1:
        restored = legacy_public_snapshot(restored)
        checks.append(("other schemas and extensions", "SKIP", "legacy manifest recorded only the public schema"))
    else:
        schema_fields.append("extensions")

    problems = []
    for key in schema_fields:
        if sorted(restored[key] or []) != sorted(after[key] or []):
            problems.append("%s differ: missing %s, extra %s" % (key, sorted(set(after[key] or []) - set(restored[key] or [])),
                                                                 sorted(set(restored[key] or []) - set(after[key] or []))))
    if sorted(restored["tables"]) != sorted(after["tables"] or {}):
        problems.append("tables differ: %s vs %s" % (sorted(restored["tables"]), sorted(after["tables"] or {})))
    if restored["matviews_unpopulated"]:
        problems.append("materialized views not populated: %s" % restored["matviews_unpopulated"])
    checks.append(("schema restored", "FAIL" if problems else "PASS",
                   "; ".join(problems) if problems else "%d tables, %d indexes, %d materialized views (all populated)" % (
                       len(restored["tables"]), len(restored["indexes"] or []), len(restored["matviews"] or []))))

    out_of_range, exact = [], 0
    for t, n in sorted(restored["tables"].items()):
        lo, hi = (before["tables"] or {}).get(t), (after["tables"] or {}).get(t)
        if lo is None or hi is None or not min(lo, hi) <= n <= max(lo, hi):
            out_of_range.append("%s %d (backup window %s..%s)" % (t, n, lo, hi))
        elif lo == hi:
            exact += 1
    checks.append(("row counts within the backup's window", "FAIL" if out_of_range else "PASS",
                   "; ".join(out_of_range) if out_of_range else
                   "%d tables, %d rows; %d exactly equal (nothing written to them during the dump)" % (
                       len(restored["tables"]), sum(restored["tables"].values()), exact)))

    if a.expected:
        # the stats check covers only the skiers the test asks about; the read day's totals cover every preloaded swipe
        # (the JMeter test writes to another day, so these totals do not change during a test)
        tm_path = os.path.join(os.path.dirname(os.path.abspath(a.expected)), "manifest.json")
        if os.path.exists(tm_path):
            tm = json.load(open(tm_path))
            day = tm["read_day"]
            want = (str(tm["preload"]["runs_day_%d" % day]), str(tm["preload"]["vertical_day_%d" % day]))
            got = tuple(psql(a.restored_psql, "SELECT COALESCE(SUM(runs),0), COALESCE(SUM(vertical),0) FROM skier_day WHERE day_id = %d;" % day)[0].split("|"))
            checks.append(("day %d totals equal the test data's preload" % day, "PASS" if got == want else "FAIL",
                           "runs %s, vertical %s (expected %s, %s)" % (got + want)))
        else:
            checks.append(("day totals equal the test data's preload", "FAIL", "no manifest.json next to %s" % a.expected))

    skiers, boards = set(), set()
    if a.expected:
        exp_st, exp_lb = load_expected(a.expected)
        skiers |= set(exp_st)
        boards |= set(exp_lb)
    if a.source_psql and (not skiers or not boards):
        # Fill any sample missing from the supplied workload using the busiest source day.
        line = psql(a.source_psql, "SELECT day_id FROM skier_day GROUP BY day_id ORDER BY COUNT(*) DESC LIMIT 1;")
        day = int(line[0]) if line else 0
        if not skiers:
            skiers |= {int(x) for x in psql(a.source_psql, "SELECT skier_id FROM skier_day WHERE day_id = %d GROUP BY skier_id ORDER BY skier_id LIMIT 2000;" % day)}
        if not boards:
            boards |= {(r, day) for r in range(1, 11)}
    got_st, got_lb = stats(a.restored_psql, skiers), leaderboards(a.restored_psql, boards)
    if a.expected:
        if exp_st:
            checks.append(compare("skier stats equal the test data's expected answers", exp_st, got_st, "skiers"))
        else:
            checks.append(("skier stats equal the test data's expected answers", "SKIP", "no stats requests in this workload"))
        if exp_lb:
            checks.append(compare("leaderboards equal the test data's expected answers", exp_lb, got_lb, "leaderboards"))
        else:
            checks.append(("leaderboards equal the test data's expected answers", "SKIP", "no leaderboard requests in this workload"))
    if a.source_psql:
        checks.append(compare("skier stats equal the source database", stats(a.source_psql, skiers), got_st, "skiers"))
        checks.append(compare("leaderboards equal the source database", leaderboards(a.source_psql, boards), got_lb, "leaderboards"))
    if not a.expected and not a.source_psql:
        checks.append(("skier stats and leaderboards compared", "SKIP", "no independent business-data reference supplied"))

    verdict = "FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"
    result = {"verdict": verdict, "restored": restored, "checks": [{"name": n, "result": r, "detail": d} for n, r, d in checks]}
    md = ["| check | result | detail |", "|---|---|---|"] + ["| %s | %s | %s |" % c for c in checks]
    if a.out_json:
        json.dump(result, open(a.out_json, "w"), indent=2)
    if a.out_md:
        open(a.out_md, "w").write("\n".join(md) + "\n")
    print("\n".join(md))
    return 0 if verdict == "PASS" else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--psql", required=True)
    image = sub.add_parser("restore-image")
    image.add_argument("--manifest", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--manifest", required=True)
    v.add_argument("--restored-psql", required=True)
    v.add_argument("--expected")
    v.add_argument("--source-psql")
    v.add_argument("--out-json")
    v.add_argument("--out-md")
    a = ap.parse_args()
    if a.cmd == "snapshot":
        print(json.dumps(snapshot(a.psql)))
        return 0
    if a.cmd == "restore-image":
        with open(a.manifest) as f:
            print(restore_image(json.load(f)))
        return 0
    return verify(a)


if __name__ == "__main__":
    sys.exit(main())
