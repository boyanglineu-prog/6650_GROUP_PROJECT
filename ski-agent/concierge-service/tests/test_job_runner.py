"""Concierge job handler (worker side) and the orchestrator's progress hook."""

import pytest

from app.agent.job_runner import run_concierge_job
from tests.conftest import LEADERBOARD, STATS, make_job
from tests.fakes import InMemoryEventBus, ScriptedLLM, calls, final, tool_call


async def test_progress_hook_reports_each_tool_round(make_orchestrator):
    llm = ScriptedLLM(calls(tool_call(STATS, {}, "a"), tool_call("nope", {}, "b")),
                      calls(tool_call(LEADERBOARD, {}, "c")), final())
    seen = []

    async def progress(data):
        seen.append(data)

    result = await make_orchestrator(llm).run(make_job(), progress=progress)
    assert result.status == "completed"
    assert seen == [
        {"round": 1, "tool_calls": [{"name": STATS, "status": "ok"},
                                    {"name": "nope", "status": "rejected"}]},
        {"round": 2, "tool_calls": [{"name": LEADERBOARD, "status": "ok"}]},
    ]


async def test_failing_progress_hook_does_not_affect_the_job(make_orchestrator):
    async def broken(_data):
        raise RuntimeError("publisher down")

    llm = ScriptedLLM(calls(tool_call(STATS, {})), final("ok"))
    result = await make_orchestrator(llm).run(make_job(), progress=broken)
    assert result.status == "completed" and result.answer == "ok"


async def test_runner_publishes_lifecycle_and_returns_result(make_orchestrator):
    bus = InMemoryEventBus()
    llm = ScriptedLLM(calls(tool_call(STATS, {})), final("done"))
    result = await run_concierge_job(make_job(), make_orchestrator(llm), bus)
    assert result.status == "completed"
    assert bus.types("job-1") == ["running", "progress", "result"]
    assert bus.events["job-1"][-1].data["answer"] == "done"


async def test_runner_publish_failures_never_fail_the_job(make_orchestrator):
    class DownBus:
        async def publish(self, *args):
            raise ConnectionError("broker down")

    result = await run_concierge_job(make_job(), make_orchestrator(ScriptedLLM(final("x"))),
                                     DownBus())
    assert result.status == "completed"


async def test_runner_publishes_error_if_orchestrator_raises(make_orchestrator):
    bus = InMemoryEventBus()
    orch = make_orchestrator(ScriptedLLM(final()))

    async def explode(job, progress=None):
        raise RuntimeError("boom")
    orch.run = explode

    with pytest.raises(RuntimeError):
        await run_concierge_job(make_job(), orch, bus)
    assert bus.types("job-1") == ["running", "error"]
    assert bus.events["job-1"][-1].data["status"] == "internal_error"
