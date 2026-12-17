"""scripts/analyze.py on a small made-up run."""
import importlib.util
import json
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("analyze", Path(__file__).parents[2] / "scripts" / "analyze.py")
analyze = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(analyze)

T0 = 1_765_900_000.0
JTL_HEADER = "timeStamp,elapsed,label,responseCode,responseMessage,threadName,dataType,success,failureMessage\n"


def jtl_row(t, elapsed_ms, label="ask", code="200", success=True):
    return f"{int(t * 1000)},{elapsed_ms},{label},{code},OK,t1,text,{'true' if success else 'false'},\n"


def job(created, run_ms, kind="ask", outcome="done", degraded=False, reason=None, wait_ms=100, cost=0.001, calls=1):
    return {"ts": created + (wait_ms + run_ms) / 1000.0, "worker": "w1", "job": f"j{created}", "kind": kind,
            "outcome": outcome, "degraded": degraded, "reason": reason, "queue_wait_ms": wait_ms, "run_ms": run_ms,
            "llm_calls": calls, "retries": 0, "tokens_in": 100, "tokens_out": 20, "cost_usd": cost}


def make_run(tmp_path, post=True, post_ok=True):
    jtl = JTL_HEADER
    for i in range(100):                              # 100 s of load, one request per second
        jtl += jtl_row(T0 + i, 1000 + i * 10, success=i != 50, code="200" if i != 50 else "504")
    if post:
        jtl += jtl_row(T0 + 101, 2000, label="post_recap", success=post_ok)
    (tmp_path / "results.jtl").write_text(jtl)
    jobs = [job(T0 + i, 900) for i in range(80)]
    jobs += [job(T0 + 80 + i, 50, degraded=True, reason="circuit_open", cost=0.0, calls=0) for i in range(20)]
    jobs += [job(T0 + 101, 1500, kind="recap")]       # the post_recap job: after the load
    jobs += [job(T0 - 500, 900)]                      # an earlier run
    (tmp_path / "jobs-w1.jsonl").write_text("\n".join(json.dumps(j) for j in jobs) + "\n")
    samples = [{"ts": T0 + i, "worker": "w1", "queue_depth": i % 10, "in_flight": 4, "prefetch": 8,
                "breaker": "open" if i >= 80 else "closed"} for i in range(0, 100, 2)]
    (tmp_path / "samples-w1.jsonl").write_text("\n".join(json.dumps(s) for s in samples) + "\n")
    (tmp_path / "sample_recap.json").write_text('{"answer": "On day 12 you skied 14,000 vertical feet."}')
    return tmp_path


def test_percentile_is_nearest_rank():
    assert analyze.percentile(list(range(1, 101)), 95) == 95
    assert analyze.percentile([5.0], 99) == 5.0 and analyze.percentile([], 50) is None


def test_post_rows_are_left_out_and_jobs_of_other_runs_too(tmp_path):
    summary, series, recap = analyze.analyze(str(make_run(tmp_path)))
    assert list(summary["jmeter"]) == ["ask"]
    ask = summary["jmeter"]["ask"]
    assert ask["requests"] == 100 and ask["errors"] == 1 and ask["codes"] == {"200": 99, "504": 1}
    assert ask["latency_ms"]["p50"] == 1490 and ask["latency_ms"]["p99"] == 1980
    assert list(summary["agent"]) == ["ask"]                       # the post_recap job and the earlier run: not counted
    a = summary["agent"]["ask"]
    assert (a["jobs"], a["done"], a["degraded"], a["degraded_share"]) == (100, 100, 20, 0.2)
    assert a["reasons"] == {"circuit_open": 20} and a["llm_calls"] == 80
    assert a["cost_per_1k_usd"] == 0.8                             # 80 x $0.001 over 100 jobs
    assert summary["samples"]["breaker_time_share"] == {"closed": 0.8, "open": 0.2}
    assert summary["post"]["label"] == "post_recap" and "14,000" in recap
    assert len(series) == 21 and series[0]["queue_depth"] is not None


def test_missing_or_failed_post_recap_is_an_error(tmp_path):
    with pytest.raises(analyze.RunError, match="post_recap"):
        analyze.analyze(str(make_run(tmp_path, post=False)))
    with pytest.raises(analyze.RunError, match="post_recap"):
        analyze.analyze(str(make_run(tmp_path, post_ok=False)))
    summary, _, _ = analyze.analyze(str(tmp_path), post_check=False)
    assert summary["post"] is None


def test_agent_only_run_without_jmeter(tmp_path):
    jobs = [job(T0 + i, 500, kind="recap") for i in range(10)]
    (tmp_path / "jobs-w1.jsonl").write_text("\n".join(json.dumps(j) for j in jobs) + "\n")
    summary, _, _ = analyze.analyze(str(tmp_path))
    assert summary["window"]["source"] == "all job lines" and summary["agent"]["recap"]["done"] == 10


def test_report_files(tmp_path):
    run = make_run(tmp_path)
    assert analyze.main([str(run)]) == 0
    report = run / "report"
    assert (report / "summary.md").exists() and (report / "summary.json").exists()
    assert (report / "timeseries.csv").read_text().startswith("t_s,")
    assert "post_recap" in (report / "summary.md").read_text()


def test_main_reports_an_error_without_post_recap(tmp_path, capsys):
    assert analyze.main([str(make_run(tmp_path, post=False))]) == 1
    assert "post_recap" in capsys.readouterr().err
