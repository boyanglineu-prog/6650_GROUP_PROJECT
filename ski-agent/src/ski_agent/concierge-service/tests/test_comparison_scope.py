"""friendID / dayID: from the queue message, through the worker adapter and the orchestrator, to the tools.

Types follow ski-server's ConciergeService.Req: Integer friendID (1..100000) and Integer dayID (1..366),
both optional. A request without them must behave as before.
"""

from ski_agent.shared.deadline import Deadline
from ski_agent.shared.job import Job
from ski_agent.worker import concierge_adapter
from ski_agent.worker.concierge_adapter import ConciergeAdapter, to_concierge_job

from app.agent.context_builder import job_context
from app.models.schemas import ConciergeJobResult
from tests.conftest import LEADERBOARD, STATS, TRUSTED_RESORT_ID, TRUSTED_SKIER, make_job
from tests.fakes import ScriptedLLM, calls, final, tool_call

FRIEND = 7
DAY = 45
ME = int(TRUSTED_SKIER)


def message(**extra):
    """A queue body as ConciergeService.publish() builds it (friendID / dayID may be null)."""
    return {"jobId": "j-1", "kind": "ask", "skierID": ME, "resortID": 3, "question": "Did I beat my friend?",
            **extra}


# ---- model and mapping ------------------------------------------------------------------------------

def test_concierge_job_comparison_fields_default_to_none():
    job = make_job()
    assert job.friend_id is None and job.day_id is None


def test_concierge_job_keeps_comparison_fields_as_ints():
    job = make_job(friend_id=FRIEND, day_id=DAY)
    assert (job.friend_id, job.day_id) == (FRIEND, DAY)


def test_message_with_friend_and_day_is_mapped_to_the_concierge_job():
    cjob = to_concierge_job(Job.from_message(message(friendID=FRIEND, dayID=DAY)))
    assert (cjob.friend_id, cjob.day_id) == (FRIEND, DAY)
    assert (cjob.skier_id, cjob.resort_id) == (str(ME), "3")


def test_message_without_friend_and_day_still_maps():
    for body in (message(), message(friendID=None, dayID=None)):   # absent, or null as Java's Gson sends it
        cjob = to_concierge_job(Job.from_message(body))
        assert cjob.friend_id is None and cjob.day_id is None
        assert cjob.conversation_id == f"skier-{ME}"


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


async def test_adapter_passes_friend_and_day_to_orchestrator_and_tool_context():
    orch = _CapturingOrchestrator()
    result = await ConciergeAdapter(orch).handle(Job.from_message(message(friendID=FRIEND, dayID=DAY)),
                                                 Deadline.after(5))
    assert result.status == "done"
    assert (orch.job.friend_id, orch.job.day_id) == (FRIEND, DAY)
    assert (orch.ctx.job.friend_id, orch.ctx.job.day_id) == (FRIEND, DAY)
    assert orch.ctx.allowed_skiers() == {ME, FRIEND}


async def test_adapter_without_friend_and_day():
    orch = _CapturingOrchestrator()
    result = await ConciergeAdapter(orch).handle(Job.from_message(message()), Deadline.after(5))
    assert result.status == "done"
    assert orch.job.friend_id is None and orch.ctx.job.day_id is None
    assert orch.ctx.allowed_skiers() == {ME}


# ---- what the model sees ----------------------------------------------------------------------------

def test_job_context_names_friend_and_day():
    text = job_context(make_job(friend_id=FRIEND, day_id=DAY))
    assert f"skierID={TRUSTED_SKIER}" in text and f"friendID={FRIEND}" in text and f"dayID={DAY}" in text


def test_job_context_leaves_out_fields_the_request_did_not_send():
    text = job_context(make_job())
    assert f"skierID={TRUSTED_SKIER}" in text and "friendID" not in text and "dayID" not in text


# ---- through the agent loop to the tools ------------------------------------------------------------

async def test_comparison_job_reaches_the_tools(make_orchestrator, stubs):
    llm = ScriptedLLM(
        calls(tool_call(STATS, {"skierID": ME}, "a"), tool_call(STATS, {"skierID": FRIEND}, "b"),
              tool_call(LEADERBOARD, {"resortID": TRUSTED_RESORT_ID}, "c")),
        final("You beat your friend."))
    result = await make_orchestrator(llm).run(make_job("Did I beat my friend that day?",
                                                       friend_id=FRIEND, day_id=DAY))

    assert result.status == "completed"
    system = llm.received[0][0]
    assert system.role == "system" and f"friendID={FRIEND}" in system.content and f"dayID={DAY}" in system.content
    assert sorted(stubs["api"].calls, key=str) == sorted(
        [("stats", ME), ("stats", FRIEND), ("leaderboard", TRUSTED_RESORT_ID, DAY, 10)], key=str)
    assert all(r.status == "ok" for r in result.trace.tool_calls)


async def test_without_friend_the_model_cannot_read_another_skier(make_orchestrator, stubs):
    llm = ScriptedLLM(
        calls(tool_call(STATS, {"skierID": FRIEND}, "a"), tool_call(LEADERBOARD, {"resortID": TRUSTED_RESORT_ID}, "b")),
        final("x"))
    result = await make_orchestrator(llm).run(make_job())

    assert result.status == "completed"
    assert "friendID" not in llm.received[0][0].content and "dayID" not in llm.received[0][0].content
    # the friend id is not in the job: the registry falls back to the asking skier; no day = the busiest day
    assert sorted(stubs["api"].calls, key=str) == sorted(
        [("stats", ME), ("leaderboard", TRUSTED_RESORT_ID, None, 10)], key=str)


async def test_friend_in_the_job_does_not_open_other_skiers(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": 999}, "a")), final("x"))
    await make_orchestrator(llm).run(make_job(friend_id=FRIEND, day_id=DAY))
    assert stubs["api"].calls == [("stats", ME)]
