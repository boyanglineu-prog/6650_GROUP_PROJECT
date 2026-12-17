import asyncio
import json

import pytest

from ski_agent.shared.job import JobResult, UsageMeter
from ski_agent.worker.job_processor import JobProcessor, Verdict
from ski_agent.worker.job_store import JobRow


class FakeStore:
    """In memory, with JobStore's rules: begin() reports the status it found, finish() succeeds once."""

    def __init__(self, status="queued", age_ms=500, fail_begin=False, fail_finish=False):
        self.rows = {} if status is None else {"j1": [status, age_ms]}
        self.fail_begin, self.fail_finish = fail_begin, fail_finish
        self.finished = []

    async def begin(self, job_id):
        if self.fail_begin:
            raise RuntimeError("db down")
        row = self.rows.get(job_id)
        if row is None:
            return None
        found = row[0]
        if found == "queued":
            row[0] = "running"
        return JobRow(found, row[1])

    async def finish(self, job_id, result):
        if self.fail_finish:
            raise RuntimeError("db down")
        row = self.rows.setdefault(job_id, ["queued", 0])
        if row[0] not in ("queued", "running"):
            return False
        row[0] = result.status
        self.finished.append((job_id, result))
        return True


class FakeHandler:
    def __init__(self, result=None, delay_s=0.0, error=None):
        self.result = result or JobResult(status="done", answer="You skied 14,000 ft.",
                                          usage=UsageMeter(llm_calls=1, cost_usd=0.0008))
        self.delay_s, self.error = delay_s, error
        self.calls = []

    async def handle(self, job, deadline):
        self.calls.append((job, deadline.remaining()))
        await asyncio.sleep(self.delay_s)
        if self.error:
            raise self.error
        return self.result


class Published(list):
    async def __call__(self, routing_key, body):
        self.append((routing_key, body))


def message(**over):
    body = {"jobId": "j1", "kind": "recap", "skierID": 7, "resortID": None, "dayID": 12,
            "question": None, "serverId": "server-a"}
    body.update(over)
    return json.dumps(body).encode()


def run(store, handlers, body, sla_s=12.0, grace_s=1.0, publish=None):
    publish = Published() if publish is None else publish
    p = asyncio.run(JobProcessor(store, handlers, sla_s=sla_s, overrun_grace_s=grace_s).process(body, publish))
    return p, publish


def test_normal_job_runs_finishes_and_publishes():
    store, h = FakeStore(age_ms=2000), FakeHandler()
    p, pub = run(store, {"recap": h}, message())
    assert p.verdict is Verdict.ACK and p.outcome == "done" and p.queue_wait_ms == 2000
    job, left_s = h.calls[0]
    assert job.skier_id == 7 and job.day_id == 12 and 9.5 < left_s <= 10.0      # 12 s budget minus 2 s in the queue
    assert store.rows["j1"][0] == "done"
    key, body = pub[0]
    assert key == "server-a"
    assert (body["jobId"], body["status"], body["llmCalls"]) == ("j1", "done", 1)
    assert body["answer"] == "You skied 14,000 ft."


def test_no_server_id_writes_the_row_but_publishes_nothing():
    store = FakeStore()
    p, pub = run(store, {"recap": FakeHandler()}, message(serverId=None))
    assert p.outcome == "done" and store.rows["j1"][0] == "done" and pub == []


def test_redelivered_running_job_runs_again():
    h = FakeHandler()
    p, _ = run(FakeStore(status="running"), {"recap": h}, message())
    assert p.outcome == "done" and len(h.calls) == 1


@pytest.mark.parametrize("status", ["done", "failed"])
def test_already_finished_job_is_acked_without_running(status):
    h = FakeHandler()
    p, pub = run(FakeStore(status=status), {"recap": h}, message())
    assert (p.verdict, p.outcome) == (Verdict.ACK, "duplicate") and h.calls == [] and pub == []


def test_finished_by_another_delivery_meanwhile_publishes_nothing():
    class RaceStore(FakeStore):
        async def finish(self, job_id, result):
            return False                       # another delivery won the WHERE status IN ('queued','running')

    p, pub = run(RaceStore(), {"recap": FakeHandler()}, message())
    assert (p.verdict, p.outcome) == (Verdict.ACK, "duplicate") and pub == []


def test_job_too_old_fails_without_running():
    store, h = FakeStore(age_ms=12_500), FakeHandler()
    p, pub = run(store, {"recap": h}, message())
    assert h.calls == [] and p.outcome == "failed"
    assert store.finished[0][1].error == "sla_expired_in_queue"
    assert pub[0][1]["status"] == "failed" and pub[0][1]["error"] == "sla_expired_in_queue"


def test_no_row_is_acked_and_dropped():
    h = FakeHandler()
    p, pub = run(FakeStore(status=None), {"recap": h}, message())
    assert (p.verdict, p.outcome) == (Verdict.ACK, "no_row") and h.calls == [] and pub == []


def test_unsupported_kind_fails():
    store = FakeStore()
    p, _ = run(store, {"recap": FakeHandler()}, message(kind="ask", question="how did I do?"))
    assert p.outcome == "failed" and store.finished[0][1].error == "unsupported_kind:ask"


def test_crashing_handler_fails_the_job():
    store = FakeStore()
    p, pub = run(store, {"recap": FakeHandler(error=RuntimeError("bug"))}, message())
    assert p.outcome == "failed" and store.finished[0][1].error == "internal_error" and pub[0][1]["status"] == "failed"


def test_handler_that_overruns_its_deadline_is_cut_off():
    store = FakeStore(age_ms=0)
    p, _ = run(store, {"recap": FakeHandler(delay_s=5)}, message(), sla_s=0.2, grace_s=0.1)
    assert p.outcome == "failed" and store.finished[0][1].error == "agent_timeout" and p.latency_s < 1.0


def test_not_json_is_dropped():
    store = FakeStore()
    for body in (b"\xff\xfe not json", b"[1, 2]"):
        p, _ = run(store, {"recap": FakeHandler()}, body)
        assert (p.verdict, p.outcome) == (Verdict.ACK, "not_json")
    assert store.finished == []


def test_bad_message_with_job_id_closes_the_row():
    store = FakeStore()
    p, pub = run(store, {"recap": FakeHandler()}, json.dumps({"jobId": "j1", "kind": "recap",
                                                               "serverId": "server-a"}).encode())   # no skierID
    assert (p.verdict, p.outcome) == (Verdict.ACK, "bad_message")
    assert store.finished[0][1].error == "bad_message" and pub[0][0] == "server-a"


def test_bad_message_without_job_id_is_dropped():
    store = FakeStore()
    p, _ = run(store, {"recap": FakeHandler()}, json.dumps({"kind": "recap"}).encode())
    assert (p.verdict, p.outcome) == (Verdict.ACK, "bad_message") and store.finished == []


def test_database_down_requeues():
    p, _ = run(FakeStore(fail_begin=True), {"recap": FakeHandler()}, message())
    assert (p.verdict, p.outcome) == (Verdict.RETRY, "db_error")
    p, pub = run(FakeStore(fail_finish=True), {"recap": FakeHandler()}, message())
    assert (p.verdict, p.outcome) == (Verdict.RETRY, "db_error") and pub == []


def test_failed_publish_does_not_fail_the_job():
    async def broken(routing_key, body):
        raise ConnectionError("exchange gone")

    store = FakeStore()
    p, _ = run(store, {"recap": FakeHandler()}, message(), publish=broken)
    assert (p.verdict, p.outcome) == (Verdict.ACK, "done") and store.rows["j1"][0] == "done"


class HandlerWithAfterFinish(FakeHandler):
    def __init__(self, events, **kw):
        super().__init__(**kw)
        self.events = events

    async def after_finish(self, job, result):
        self.events.append("after_finish")


def test_answer_is_published_before_after_finish():
    events = []

    async def publish(routing_key, body):
        events.append("publish")

    run(FakeStore(), {"recap": HandlerWithAfterFinish(events)}, message(), publish=publish)
    assert events == ["publish", "after_finish"]


def test_after_finish_runs_only_for_done():
    events = []
    h = HandlerWithAfterFinish(events, result=JobResult(status="failed", error="x"))
    run(FakeStore(), {"recap": h}, message(), publish=Published())
    assert events == []


def test_after_finish_error_does_not_change_the_result():
    class Broken(FakeHandler):
        async def after_finish(self, job, result):
            raise RuntimeError("history down")

    store = FakeStore()
    p, pub = run(store, {"recap": Broken()}, message())
    assert p.verdict is Verdict.ACK and p.outcome == "done" and len(pub) == 1 and store.rows["j1"][0] == "done"
