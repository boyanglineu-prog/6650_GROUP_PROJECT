"""The orchestrator keeps to the worker's Deadline (ToolContext.deadline), so a completed answer is never cancelled.

The worker gives a job 12 s from its creation (queue time included) and cuts the handler off 1 s after that
(worker/job_processor.py). These tests run the REAL JobProcessor and ConciergeAdapter with an in-memory job store,
plus orchestrator-level cases. No database, no model. The history save is the worker's, after JobStore.finish
(tests/test_history_after_finish.py).
"""

import asyncio
import json

import pytest
from ski_agent.shared.deadline import Deadline
from ski_agent.shared.job import Job, JobResult
from ski_agent.tools.tool_registry import ToolContext
from ski_agent.worker import concierge_adapter
from ski_agent.worker.concierge_adapter import ConciergeAdapter
from ski_agent.worker.job_processor import JobProcessor
from ski_agent.worker.job_store import JobRow

from app.agent.orchestrator import AgentLimits
from tests.conftest import TRUSTED_SKIER, make_job
from tests.fakes import ScriptedLLM, final, slow

SLA_S = 12.0          # as build_concierge_adapter and JobProcessor use it (AGENT_SLA_S)


class MemoryJobStore:
    """concierge_job in memory: begin() reports the job's queue age, finish() keeps the result."""

    def __init__(self, age_ms: int):
        self.age_ms = age_ms
        self.results: dict[str, JobResult] = {}

    async def begin(self, job_id):
        return JobRow("queued", self.age_ms)

    async def finish(self, job_id, result):
        self.results[job_id] = result
        return True


async def no_publish(routing_key, body):
    pass


def worker_orchestrator(make_orchestrator, llm, **limits):
    """The orchestrator as the worker wires it: job deadline = the SLA, tools get the worker's Deadline."""
    orch = make_orchestrator(llm, agent_limits=AgentLimits(job_deadline_s=SLA_S, **limits))
    orch.tool_context = concierge_adapter._tool_context
    return orch


async def run_through_worker(orch, age_ms):
    store = MemoryJobStore(age_ms)
    body = json.dumps({"jobId": "j-1", "kind": "ask", "skierID": int(TRUSTED_SKIER), "conversationId": "6f1c2b9e-4a7d-4e2b-9c3f-8d5e6a7b1c20", "resortID": 1,
                       "question": "How did I do?"}).encode()
    loop = asyncio.get_running_loop()
    start = loop.time()
    processed = await JobProcessor(store, {"ask": ConciergeAdapter(orch)}).process(body, no_publish)
    return processed, store.results["j-1"], loop.time() - start


# ---- queue delay, through the real worker ---------------------------------------------------------

async def test_queue_delay_keeps_the_completed_answer(make_orchestrator, stubs):
    # 11.5 s in the queue: 0.5 s left, cut off at 1.5 s
    orch = worker_orchestrator(make_orchestrator, ScriptedLLM(final("You did 12 runs.")))
    processed, result, took = await run_through_worker(orch, age_ms=11_500)

    assert (result.status, result.error, result.answer) == ("done", None, "You did 12 runs.")  # not agent_timeout
    assert processed.outcome == "done"
    assert took < 1.0


async def test_queue_delay_shortens_the_loop_to_the_worker_deadline(make_orchestrator, stubs):
    # 11.6 s in the queue, the model needs 5 s: the loop stops at the worker deadline, before the worker cuts it off
    orch = worker_orchestrator(make_orchestrator, ScriptedLLM(slow(final("late"), 5)))
    _, result, took = await run_through_worker(orch, age_ms=11_600)

    assert (result.status, result.error) == ("failed", "deadline_exceeded")   # not agent_timeout
    assert took < 1.0


# ---- orchestrator: the loop is bounded by the worker's remaining time -------------------------------

def with_worker_deadline(orch, seconds_or_deadline):
    deadline = (Deadline.after(seconds_or_deadline) if isinstance(seconds_or_deadline, (int, float))
                else seconds_or_deadline)

    def tool_context(job, job_deadline_s):
        return ToolContext(job=Job(job_id=job.job_id, kind="ask", skier_id=int(job.skier_id), resort_id=1),
                           deadline=deadline)
    orch.tool_context = tool_context
    return orch


async def test_loop_is_capped_by_the_worker_deadline(make_orchestrator, stubs):
    orch = with_worker_deadline(make_orchestrator(ScriptedLLM(slow(final("late"), 5)),
                                                  agent_limits=AgentLimits(job_deadline_s=SLA_S)), 0.3)
    loop = asyncio.get_running_loop()
    start = loop.time()
    result = await orch.run(make_job())

    assert loop.time() - start < 1.0                     # 0.3 s worker time, not the 12 s job deadline
    assert result.status == "deadline_exceeded" and result.error == "job deadline of 0.3s exceeded"


async def test_worker_deadline_longer_than_the_job_deadline_changes_nothing(make_orchestrator, stubs):
    orch = with_worker_deadline(make_orchestrator(ScriptedLLM(slow(final("late"), 5)),
                                                  agent_limits=AgentLimits(job_deadline_s=0.2)), 60)
    result = await orch.run(make_job())
    assert result.status == "deadline_exceeded" and result.error == "job deadline of 0.2s exceeded"


@pytest.mark.parametrize("ctx", [None, object()])
async def test_context_without_a_deadline_keeps_the_configured_limits(make_orchestrator, stubs, ctx):
    orch = make_orchestrator(ScriptedLLM(slow(final("late"), 5)), agent_limits=AgentLimits(job_deadline_s=0.2))
    orch.tool_context = lambda job, job_deadline_s: ctx
    result = await orch.run(make_job())
    assert result.status == "deadline_exceeded" and result.error == "job deadline of 0.2s exceeded"
