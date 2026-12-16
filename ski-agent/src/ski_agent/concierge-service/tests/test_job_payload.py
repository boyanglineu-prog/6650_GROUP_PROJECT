"""The job message ski-server publishes (ConciergeService.publish, commit 88c8412), through the worker adapter.

    {"jobId", "kind", "skierID", "conversationId", "resortID"?, "dayID"?, "question", "serverId"?}

ski-server owns conversationId (a UUID it creates or validates for the skier) and sends it with every "ask" job;
the Concierge uses it as is and never substitutes one. There is no friendID any more. Gson leaves null fields out.
"""

import json

import pytest
from ski_agent.shared.deadline import Deadline
from ski_agent.shared.job import Job, JobResult
from ski_agent.worker import concierge_adapter
from ski_agent.worker.concierge_adapter import ConciergeAdapter, to_concierge_job
from ski_agent.worker.job_processor import JobProcessor
from ski_agent.worker.job_store import JobRow

from app.agent.context_builder import job_context
from app.agent.orchestrator import AgentLimits
from app.models.schemas import ConciergeJob, ConciergeJobResult
from tests.conftest import LEADERBOARD, STATS, TRUSTED_RESORT_ID, TRUSTED_SKIER, make_job
from tests.fakes import ScriptedLLM, calls, final, tool_call

DAY = 45
ME = int(TRUSTED_SKIER)
CONVERSATION = "6f1c2b9e-4a7d-4e2b-9c3f-8d5e6a7b1c20"


def message(**extra):
    """A queue body as ConciergeService.publish() builds it (null fields left out, as Gson does)."""
    return {"jobId": "j-1", "kind": "ask", "skierID": ME, "conversationId": CONVERSATION, "resortID": 3,
            "question": "How did I do?", **extra}


class _CapturingOrchestrator:
    """Records what the adapter passes in, and the ToolContext the worker would build for the tools."""

    def __init__(self):
        self.job = None
        self.ctx = None

    async def run(self, job):
        self.job = job
        self.ctx = concierge_adapter._tool_context(job, 12.0)
        return ConciergeJobResult(job_id=job.job_id, conversation_id=job.conversation_id, status="completed",
                                  answer="ok")


# ---- model and mapping ------------------------------------------------------------------------------

def test_concierge_job_has_no_friend_field():
    assert "friend_id" not in ConciergeJob.model_fields
    assert make_job().day_id is None and make_job(day_id=DAY).day_id == DAY


def test_message_is_mapped_with_its_conversation_id_and_day():
    cjob = to_concierge_job(Job.from_message(message(dayID=DAY)))
    assert (cjob.conversation_id, cjob.day_id) == (CONVERSATION, DAY)
    assert (cjob.skier_id, cjob.resort_id) == (str(ME), "3")


def test_message_without_optional_fields_still_maps():
    cjob = to_concierge_job(Job.from_message(message()))
    assert cjob.day_id is None and cjob.conversation_id == CONVERSATION


# ---- conversationId: always the incoming one, never a substitute --------------------------------------

async def test_adapter_passes_the_incoming_conversation_id_to_the_orchestrator():
    orch = _CapturingOrchestrator()
    result = await ConciergeAdapter(orch).handle(Job.from_message(message(dayID=DAY)), Deadline.after(5))
    assert result.status == "done"
    assert (orch.job.conversation_id, orch.job.day_id) == (CONVERSATION, DAY)
    assert orch.ctx.allowed_skiers() == {ME}


@pytest.mark.parametrize("body", [
    {k: v for k, v in message().items() if k != "conversationId"},    # left out, as Gson does for null
    message(conversationId=""),
])
async def test_job_without_conversation_id_fails_without_running(body):
    orch = _CapturingOrchestrator()
    result = await ConciergeAdapter(orch).handle(Job.from_message(body), Deadline.after(5))
    assert (result.status, result.error) == ("failed", "no_conversation_id")
    assert orch.job is None                                      # no skier-based substitute, nothing run


async def test_after_finish_saves_under_the_incoming_conversation_id(make_orchestrator, stubs):
    adapter = ConciergeAdapter(make_orchestrator(ScriptedLLM()), stubs["history"], 1.0)
    job = Job.from_message(message())
    await adapter.after_finish(job, JobResult(status="done", answer="A"))
    assert [m.content for m in await stubs["history"].get_recent(CONVERSATION, ME, 10)] == ["How did I do?", "A"]
    assert set(stubs["history"]._turns) == {CONVERSATION}         # no skier-<id> conversation


async def test_after_finish_without_conversation_id_saves_nothing(make_orchestrator, stubs):
    adapter = ConciergeAdapter(make_orchestrator(ScriptedLLM()), stubs["history"], 1.0)
    body = {k: v for k, v in message().items() if k != "conversationId"}
    await adapter.after_finish(Job.from_message(body), JobResult(status="done", answer="A"))
    assert stubs["history"]._turns == {}


class _Store:
    def __init__(self):
        self.results = {}

    async def begin(self, job_id):
        return JobRow("queued", 0)

    async def finish(self, job_id, result):
        self.results[job_id] = result
        return True


async def test_conversation_id_reaches_history_through_the_worker(make_orchestrator, stubs):
    # first job: history is read and written under the incoming id; the second job of that conversation sees it
    async def no_publish(routing_key, body):
        pass

    def adapter(llm):
        orch = make_orchestrator(llm, agent_limits=AgentLimits(job_deadline_s=12.0))
        orch.tool_context = concierge_adapter._tool_context
        return ConciergeAdapter(orch, stubs["history"], 1.0)

    store = _Store()
    await JobProcessor(store, {"ask": adapter(ScriptedLLM(final("First answer.")))}).process(
        json.dumps(message(jobId="j-1", question="First?")).encode(), no_publish)
    llm = ScriptedLLM(final("Second answer."))
    await JobProcessor(store, {"ask": adapter(llm)}).process(
        json.dumps(message(jobId="j-2", question="Second?")).encode(), no_publish)

    assert store.results["j-2"].status == "done"
    assert [(m.role, m.content) for m in llm.received[0][1:]] == [
        ("user", "First?"), ("assistant", "First answer."), ("user", "Second?")]
    assert stubs["history"].reads[-1] == (CONVERSATION, ME, 4)


# ---- what the model sees ----------------------------------------------------------------------------

def test_job_context_names_skier_resort_and_day_only():
    text = job_context(make_job(day_id=DAY))
    assert f"skierID={TRUSTED_SKIER}" in text and f"dayID={DAY}" in text and "friend" not in text


def test_job_context_leaves_out_fields_the_request_did_not_send():
    text = job_context(make_job())
    assert f"skierID={TRUSTED_SKIER}" in text and "dayID" not in text


# ---- through the agent loop to the tools ------------------------------------------------------------

async def test_day_reaches_the_tools(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "a"),
                            tool_call(LEADERBOARD, {"resortID": TRUSTED_RESORT_ID}, "b")), final("x"))
    result = await make_orchestrator(llm).run(make_job(day_id=DAY))

    assert result.status == "completed"
    assert f"dayID={DAY}" in llm.received[0][0].content
    assert sorted(stubs["api"].calls, key=str) == sorted(
        [("stats", ME), ("leaderboard", TRUSTED_RESORT_ID, DAY, 10)], key=str)


async def test_the_model_cannot_read_another_skier(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": 7}, "a")), final("x"))
    await make_orchestrator(llm).run(make_job(day_id=DAY))
    assert stubs["api"].calls == [("stats", ME)]                 # the registry reads the asking skier
