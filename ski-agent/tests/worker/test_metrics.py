"""JobLog and Sampler write one JSON object per line."""
import asyncio
import json

from ski_agent.shared.job import Job, JobResult, UsageMeter
from ski_agent.worker.job_processor import Processed, Verdict
from ski_agent.worker.metrics import JobLog, MetricsFiles, Sampler


def lines(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def test_job_line(tmp_path):
    files = MetricsFiles(str(tmp_path), worker="w1")
    job = Job(job_id="j1", kind="ask", skier_id=7)
    result = JobResult(status="done", answer="a", degraded=True, fallback_reason="circuit_open",
                       usage=UsageMeter(llm_calls=1, retries=2, tokens_in=100, tokens_out=20, cost_usd=0.0006))
    JobLog(files, clock=lambda: 1000.0).record(Processed(Verdict.ACK, "done", job, result, 1.25, 300))
    JobLog(files, clock=lambda: 1001.0).record(Processed(Verdict.ACK, "not_json"))
    files.close()
    first, second = lines(tmp_path / "jobs-w1.jsonl")
    assert first == {"ts": 1000.0, "worker": "w1", "job": "j1", "kind": "ask", "outcome": "done", "degraded": True,
                     "reason": "circuit_open", "queue_wait_ms": 300, "run_ms": 1250.0, "llm_calls": 1, "retries": 2,
                     "tokens_in": 100, "tokens_out": 20, "cost_usd": 0.0006}
    assert second["outcome"] == "not_json" and second["job"] is None and second["cost_usd"] == 0.0


def test_failed_job_reason_is_the_error(tmp_path):
    files = MetricsFiles(str(tmp_path), worker="w1")
    job = Job(job_id="j2", kind="recap", skier_id=7)
    result = JobResult(status="failed", error="sla_expired_in_queue")
    JobLog(files).record(Processed(Verdict.ACK, "failed", job, result))
    files.close()
    assert lines(tmp_path / "jobs-w1.jsonl")[0]["reason"] == "sla_expired_in_queue"


def stats():
    return {"attempts": {"ok": 5, "llm_timeout": 2}, "give_ups": {"circuit_open": 3},
            "breaker": {"state": "open", "failure_rate": 0.6, "rejected": 3}}


def test_sample_line(tmp_path):
    files = MetricsFiles(str(tmp_path), worker="w1")

    async def depth():
        return 42

    asyncio.run(Sampler(files, depth, lambda: 3, stats, prefetch=8, clock=lambda: 5.0).sample())
    files.close()
    assert lines(tmp_path / "samples-w1.jsonl") == [{
        "ts": 5.0, "worker": "w1", "queue_depth": 42, "in_flight": 3, "prefetch": 8, "breaker": "open",
        "breaker_failure_rate": 0.6, "breaker_rejected": 3, "llm_attempts": {"ok": 5, "llm_timeout": 2},
        "llm_give_ups": {"circuit_open": 3}}]


def test_sampler_keeps_going_when_the_queue_cannot_be_read(tmp_path):
    files = MetricsFiles(str(tmp_path), worker="w1")

    async def broken():
        raise ConnectionError("broker restarting")

    async def go():
        stop = asyncio.Event()
        task = asyncio.ensure_future(Sampler(files, broken, lambda: 0, stats, 8, interval_s=0.01).run(stop))
        await asyncio.sleep(0.05)
        stop.set()
        await task

    asyncio.run(go())
    files.close()
    rows = lines(tmp_path / "samples-w1.jsonl")
    assert len(rows) >= 3 and all(r["queue_depth"] is None for r in rows)


def test_two_processes_write_separate_files(tmp_path):
    a, b = MetricsFiles(str(tmp_path), worker="w1"), MetricsFiles(str(tmp_path), worker="w2")
    JobLog(a).record(Processed(Verdict.ACK, "not_json"))
    JobLog(b).record(Processed(Verdict.ACK, "not_json"))
    a.close(); b.close()
    assert len(lines(tmp_path / "jobs-w1.jsonl")) == 1 and len(lines(tmp_path / "jobs-w2.jsonl")) == 1
