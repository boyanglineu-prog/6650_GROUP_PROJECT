"""Facts-only fallback when the Gateway gives up on the model (LlmUnavailable): orchestrator, history, adapter.

The model is a ScriptedLLM that raises the REAL shared LlmUnavailable(reason), as ResilientLlmClient does after a
timeout, exhausted retries or an open breaker. Tools run through the real shared ToolRegistry over FakeSkiApi.
"""

import asyncio

import pytest
from ski_agent.shared.deadline import Deadline
from ski_agent.shared.errors import LlmUnavailable, ToolError
from ski_agent.shared.job import Job, UsageMeter
from ski_agent.tools import tool_specs
from ski_agent.tools.tool_registry import ToolContext
from ski_agent.worker import concierge_adapter
from ski_agent.worker.concierge_adapter import ConciergeAdapter, _JobScope, to_job_result

from app.agent import fallback
from app.agent.fallback import HEADER, ToolOutcome, fallback_answer
from app.models.schemas import ConciergeJobResult, ExecutionTrace
from tests.conftest import LEADERBOARD, SEARCH, STATS, TRUSTED_RESORT_ID, TRUSTED_SKIER, make_job
from tests.fakes import ScriptedLLM, calls, final, tool_call

ME = int(TRUSTED_SKIER)
FRIEND = 7
DAY = 45

# ski-server's shapes (StatsDao.skierStats / ResortServlet leaderboard); TEST DATA
STATS_DATA = {"skierID": ME, "totalRuns": 120, "totalVertical": 54000, "favoriteLift": 7, "favoriteLiftRuns": 15,
              "perResortDay": [{"resortID": 1, "dayID": DAY, "runs": 12, "vertical": 4000},
                               {"resortID": 1, "dayID": 46, "runs": 3, "vertical": 900}]}
LEADERBOARD_DATA = {"resortID": 1, "dayID": DAY, "top": [
    {"rank": 1, "skierID": 9, "vertical": 18000, "runs": 30},
    {"rank": 2, "skierID": ME, "vertical": 4000, "runs": 12}]}


def stats_for(skier_id, deadline):
    """FakeSkiApi.get_skier_stats replacement: each skier's own data, so the skierID in the answer is checked."""
    return {**STATS_DATA, "skierID": skier_id}


async def saved(stubs):
    return await stubs["history"].get_recent("conv-1", ME, 50)


@pytest.fixture
def real_stats(stubs):
    stubs["api"].stats_data = STATS_DATA
    stubs["api"].leaderboard_data = LEADERBOARD_DATA
    return stubs


def with_worker_deadline(orch, seconds):
    """The ToolContext the worker builds: the job's shared Job and the worker's Deadline."""
    def tool_context(job, job_deadline_s):
        return ToolContext(job=Job(job_id=job.job_id, kind="ask", skier_id=ME, resort_id=1,
                                   friend_id=job.friend_id, day_id=job.day_id),
                           deadline=Deadline.after(seconds))
    orch.tool_context = tool_context
    return orch


# ---- round 1: no facts yet -> one stats fetch -------------------------------------------------------

@pytest.mark.parametrize("reason", ["circuit_open", "llm_timeout", "rate_limited", "llm_error"])
async def test_round_one_failure_fetches_stats_once_and_degrades(make_orchestrator, real_stats, reason):
    result = await make_orchestrator(ScriptedLLM(LlmUnavailable(reason))).run(make_job())

    assert (result.status, result.error) == ("degraded", None)
    assert result.trace.fallback_used and result.trace.fallback_reason == reason
    assert real_stats["api"].calls == [("stats", ME)]
    assert result.answer.startswith(HEADER)
    assert "You: 120 runs and 54,000 ft vertical in total; favorite lift 7 (15 runs)." in result.answer
    assert [r.call_id for r in result.trace.tool_calls] == [f"fallback-stats-{ME}"]


async def test_round_one_failure_with_friend_and_day(make_orchestrator, real_stats):
    real_stats["api"].stats_data = None
    api = real_stats["api"]
    real_get = api.get_skier_stats

    def get(skier_id, deadline):
        response = real_get(skier_id, deadline)
        response.data = stats_for(skier_id, deadline)
        return response
    api.get_skier_stats = get
    result = await make_orchestrator(ScriptedLLM(LlmUnavailable("circuit_open"))).run(
        make_job(friend_id=FRIEND, day_id=DAY))

    assert result.status == "degraded"
    assert sorted(api.calls) == [("stats", FRIEND), ("stats", ME)]
    assert f"Your friend (skier {FRIEND}): 120 runs" in result.answer
    assert "on day 45: 12 runs and 4,000 ft at resort 1" in result.answer
    assert "900" not in result.answer                              # another day is not reported


# ---- later round: answer from what was collected, nothing repeated ---------------------------------

async def test_later_round_failure_uses_collected_results_without_repeating_calls(make_orchestrator, real_stats):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s"), tool_call(LEADERBOARD, {}, "l"),
                            tool_call(SEARCH, {"query": "lift hours"}, "q")),
                      LlmUnavailable("llm_timeout"))
    result = await make_orchestrator(llm).run(make_job(day_id=DAY))

    assert (result.status, result.error, result.trace.fallback_reason) == ("degraded", None, "llm_timeout")
    assert real_stats["api"].calls == [("stats", ME), ("leaderboard", TRUSTED_RESORT_ID, DAY, 10)]   # no re-fetch
    assert len(real_stats["retriever"].queries) == 1
    assert len(result.trace.tool_calls) == 3 and result.trace.llm_rounds == 1
    assert "You: 120 runs" in result.answer
    assert "Leaderboard at resort 1 on day 45: #1 skier 9 (18,000 ft), #2 you (4,000 ft)." in result.answer
    assert "Resort information, " in result.answer


async def test_later_round_failure_with_only_failed_tools_keeps_the_failure(make_orchestrator, real_stats):
    real_stats["api"].fail["get_skier_stats"] = ToolError(STATS, "server_error")
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s")), LlmUnavailable("circuit_open"))
    result = await make_orchestrator(llm).run(make_job())

    assert result.status == "llm_error" and result.answer is None and "circuit_open" in result.error
    assert not result.trace.fallback_used and result.trace.fallback_reason is None
    assert real_stats["api"].calls == [("stats", ME)]       # round 2: no fallback fetch


# ---- missing data: never invented ------------------------------------------------------------------

async def test_round_one_stats_fetch_failing_keeps_the_failure(make_orchestrator, real_stats):
    real_stats["api"].fail["get_skier_stats"] = ToolError(STATS, "timeout")
    result = await make_orchestrator(ScriptedLLM(LlmUnavailable("circuit_open"))).run(make_job())

    assert result.status == "llm_error" and result.answer is None and not result.trace.fallback_used
    assert real_stats["api"].calls == [("stats", ME)]


async def test_stats_without_known_fields_is_not_a_fact(make_orchestrator, stubs):
    # FakeSkiApi's default data has none of ski-server's fields
    result = await make_orchestrator(ScriptedLLM(LlmUnavailable("circuit_open"))).run(make_job())
    assert result.status == "llm_error" and not result.trace.fallback_used


async def test_other_llm_errors_are_not_a_fallback(make_orchestrator, real_stats):
    result = await make_orchestrator(ScriptedLLM(RuntimeError("bug in the adapter"))).run(make_job())
    assert result.status == "llm_error" and real_stats["api"].calls == []


def test_fallback_leaves_out_missing_and_non_numeric_fields():
    job = make_job(day_id=DAY)
    text = fallback_answer(job, [ToolOutcome(STATS, {"skierID": ME},
                                             {"skierID": ME, "totalRuns": "lots", "totalVertical": None,
                                              "favoriteLift": 3, "perResortDay": []})])
    assert text == f"{HEADER}\n- You: favorite lift 3; no rides recorded on day {DAY}."
    assert fallback_answer(job, [ToolOutcome(STATS, {"skierID": ME}, {"skierID": ME})]) is None
    assert fallback_answer(job, [ToolOutcome(SEARCH, {"query": "x"}, {"documents": []})]) is None
    assert fallback_answer(job, []) is None


def test_fallback_for_a_skier_without_rides():
    text = fallback_answer(make_job(friend_id=FRIEND), [
        ToolOutcome(STATS, {"skierID": FRIEND}, None, not_found=True),
        ToolOutcome(STATS, {"skierID": 999}, None, not_found=True)])   # substituted by the registry: the asker
    assert text == (f"{HEADER}\n- Your friend (skier {FRIEND}): no rides recorded yet.\n"
                    "- You: no rides recorded yet.")


def test_tool_names_match_the_shared_registry():
    assert (fallback.STATS_TOOL, fallback.LEADERBOARD_TOOL) == (tool_specs.GET_SKIER_STATS,
                                                                tool_specs.GET_RESORT_LEADERBOARD)


# ---- deadline exhaustion ---------------------------------------------------------------------------

async def test_round_one_without_worker_time_does_not_fetch_and_keeps_the_failure(make_orchestrator, real_stats):
    orch = with_worker_deadline(make_orchestrator(ScriptedLLM(LlmUnavailable("deadline"))), 0.3)
    result = await orch.run(make_job())

    assert result.status == "llm_error" and "deadline" in result.error
    assert real_stats["api"].calls == [] and not result.trace.fallback_used


async def test_deadline_after_collecting_facts_still_degrades(make_orchestrator, real_stats):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s")), LlmUnavailable("deadline"))
    orch = with_worker_deadline(make_orchestrator(llm), 0.4)    # under FALLBACK_MIN_S: no fetch is needed
    result = await orch.run(make_job())

    assert (result.status, result.trace.fallback_reason) == ("degraded", "deadline")
    assert real_stats["api"].calls == [("stats", ME)]


async def test_round_one_fetch_is_bounded_by_the_worker_deadline(make_orchestrator, real_stats):
    real_stats["api"].hang = {"get_skier_stats"}
    orch = with_worker_deadline(make_orchestrator(ScriptedLLM(LlmUnavailable("llm_timeout"))), 0.8)
    loop = asyncio.get_running_loop()
    start = loop.time()
    result = await orch.run(make_job())
    took = loop.time() - start
    real_stats["api"].release.set()

    assert took < 0.8                                      # ends before the worker deadline (0.2 s margin)
    assert result.status == "llm_error" and not result.trace.fallback_used


# ---- history ---------------------------------------------------------------------------------------

async def test_the_loop_saves_no_history_for_a_degraded_answer(make_orchestrator, real_stats):
    # the worker saves a "done" result (degraded included) after JobStore.finish: tests/test_history_after_finish.py
    result = await make_orchestrator(ScriptedLLM(LlmUnavailable("circuit_open"))).run(make_job())
    assert result.status == "degraded"
    assert await saved(real_stats) == []


# ---- adapter mapping -------------------------------------------------------------------------------

def scope():
    return _JobScope(Job(job_id="j", kind="ask", skier_id=ME), Deadline.after(5), UsageMeter(llm_calls=0, retries=2))


def test_adapter_maps_degraded_to_done_with_reason():
    trace = ExecutionTrace(fallback_used=True, fallback_reason="circuit_open")
    s = scope()
    r = to_job_result(ConciergeJobResult(job_id="j", conversation_id="c", status="degraded", answer="facts",
                                         trace=trace), s)
    assert (r.status, r.answer, r.degraded, r.fallback_reason, r.error) == ("done", "facts", True, "circuit_open",
                                                                            None)
    assert r.usage is s.meter
    body = r.to_message(s.job)
    assert (body["status"], body["degraded"], body["fallbackReason"]) == ("done", True, "circuit_open")


def test_adapter_keeps_completed_and_failed_as_before():
    done = to_job_result(ConciergeJobResult(job_id="j", conversation_id="c", status="completed", answer="A"), scope())
    assert (done.status, done.degraded, done.fallback_reason) == ("done", False, None)
    s = scope()
    s.llm_unavailable = "circuit_open"
    failed = to_job_result(ConciergeJobResult(job_id="j", conversation_id="c", status="llm_error",
                                              error="LlmUnavailable: circuit_open"), s)
    assert (failed.status, failed.error, failed.degraded) == ("failed", "llm_unavailable:circuit_open", False)


async def test_worker_adapter_returns_a_degraded_done_end_to_end(make_orchestrator, real_stats):
    orch = make_orchestrator(ScriptedLLM(LlmUnavailable("rate_limited")))
    orch.tool_context = concierge_adapter._tool_context          # the worker's ToolContext (its Job + Deadline)
    job = Job.from_message({"jobId": "j-9", "kind": "ask", "skierID": ME, "resortID": 1, "question": "How did I do?"})
    result = await ConciergeAdapter(orch).handle(job, Deadline.after(5))

    assert (result.status, result.degraded, result.fallback_reason, result.error) == ("done", True, "rate_limited",
                                                                                      None)
    assert "You: 120 runs" in result.answer


# ---- empty model reply (as recap: "empty_llm_reply") -----------------------------------------------

def empty_reply(content=None):
    from app.agent.llm import LLMReply
    return LLMReply(content=content)


@pytest.mark.parametrize("content", [None, "", "   \n"])
async def test_empty_reply_after_tools_degrades_without_repeating_calls(make_orchestrator, real_stats, content):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s"), tool_call(LEADERBOARD, {}, "l")),
                      empty_reply(content))
    result = await make_orchestrator(llm).run(make_job(day_id=DAY))

    assert (result.status, result.error) == ("degraded", None)
    assert result.trace.fallback_used and result.trace.fallback_reason == "empty_llm_reply"
    assert real_stats["api"].calls == [("stats", ME), ("leaderboard", TRUSTED_RESORT_ID, DAY, 10)]
    assert "You: 120 runs" in result.answer and "#2 you (4,000 ft)" in result.answer
    assert result.trace.llm_rounds == 2                     # the empty reply was a real (billed) round
    assert await saved(real_stats) == []


async def test_empty_reply_in_round_one_uses_the_same_stats_fetch(make_orchestrator, real_stats):
    result = await make_orchestrator(ScriptedLLM(empty_reply())).run(make_job())
    assert (result.status, result.trace.fallback_reason) == ("degraded", "empty_llm_reply")
    assert real_stats["api"].calls == [("stats", ME)]


async def test_empty_reply_without_facts_keeps_the_failure(make_orchestrator, real_stats):
    real_stats["api"].fail["get_skier_stats"] = ToolError(STATS, "server_error")
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s")), empty_reply())
    result = await make_orchestrator(llm).run(make_job())

    assert result.status == "llm_error" and result.answer is None
    assert result.error == "LLM returned neither text nor tool calls"
    assert not result.trace.fallback_used and result.trace.fallback_reason is None
    assert real_stats["api"].calls == [("stats", ME)]


async def test_non_empty_text_is_still_a_completed_answer(make_orchestrator, real_stats):
    result = await make_orchestrator(ScriptedLLM(final(" Ridgeline. "))).run(make_job())
    assert (result.status, result.answer) == ("completed", " Ridgeline. ")
    assert not result.trace.fallback_used and real_stats["api"].calls == []


async def test_worker_adapter_sends_empty_reply_as_degraded_done(make_orchestrator, real_stats):
    orch = make_orchestrator(ScriptedLLM(empty_reply()))
    orch.tool_context = concierge_adapter._tool_context
    job = Job.from_message({"jobId": "j-10", "kind": "ask", "skierID": ME, "resortID": 1, "question": "Hi?"})
    result = await ConciergeAdapter(orch).handle(job, Deadline.after(5))
    assert (result.status, result.degraded, result.fallback_reason) == ("done", True, "empty_llm_reply")


# ---- agent limits: facts only, never another tool call ---------------------------------------------

from app.agent.orchestrator import AgentLimits  # noqa: E402


async def test_mock_pattern_tools0_12345_until_the_round_limit_degrades(make_orchestrator, real_stats):
    # the course mock at a high tool-call rate: every call asks tools[0] (get_skier_stats) for skierID 12345
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": 12345}, "m")), repeat_last=True)
    result = await make_orchestrator(llm).run(make_job())            # default limits: 4 rounds, 6 tool calls

    assert (result.status, result.error) == ("degraded", None)
    assert result.trace.fallback_used and result.trace.fallback_reason == "max_rounds_exceeded"
    assert result.trace.llm_rounds == 4
    # 12345 is not allowed: the registry reads the asking skier; repeats come from the per-job cache
    assert real_stats["api"].calls == [("stats", ME)]
    assert [r.status for r in result.trace.tool_calls] == ["ok", "cached", "cached", "cached"]
    assert result.answer.startswith(HEADER) and result.answer.count("You: 120 runs") == 1
    assert "12345" not in result.answer
    assert await saved(real_stats) == []


async def test_tool_call_limit_across_rounds_degrades_without_running_the_extra_calls(make_orchestrator,
                                                                                    real_stats):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s"), tool_call(LEADERBOARD, {}, "l")),
                      repeat_last=True)
    result = await make_orchestrator(llm).run(make_job(day_id=DAY))   # 2 + 2 + 2 calls, round 4 would be 8 > 6

    assert (result.status, result.trace.fallback_reason) == ("degraded", "max_tool_calls_exceeded")
    assert len(result.trace.tool_calls) == 6 and result.trace.llm_rounds == 4
    assert real_stats["api"].calls == [("stats", ME), ("leaderboard", TRUSTED_RESORT_ID, DAY, 10)]
    assert "You: 120 runs" in result.answer and "#2 you (4,000 ft)" in result.answer


async def test_tool_call_limit_in_round_one_does_not_fetch(make_orchestrator, real_stats):
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "1"), tool_call(LEADERBOARD, {}, "2"),
                            tool_call(SEARCH, {"query": "x"}, "3")))
    result = await make_orchestrator(llm, agent_limits=AgentLimits(max_tool_calls=2)).run(make_job())

    assert result.status == "max_tool_calls_exceeded" and result.answer is None
    assert result.error == "tool-call limit of 2 per job reached"
    assert not result.trace.fallback_used and real_stats["api"].calls == []   # no fallback fetch


async def test_round_limit_without_facts_keeps_the_failure(make_orchestrator, real_stats):
    real_stats["api"].fail["get_skier_stats"] = ToolError(STATS, "server_error")
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s")), repeat_last=True)
    result = await make_orchestrator(llm, agent_limits=AgentLimits(max_llm_rounds=2)).run(make_job())

    assert result.status == "max_rounds_exceeded" and result.answer is None
    assert result.error == "no final answer within 2 LLM rounds"
    assert not result.trace.fallback_used
    assert real_stats["api"].calls == [("stats", ME), ("stats", ME)]   # errors are not cached; nothing extra


async def test_worker_adapter_sends_a_limit_fallback_as_degraded_done(make_orchestrator, real_stats):
    orch = make_orchestrator(ScriptedLLM(calls(tool_call(STATS, {"skierID": 12345}, "m")), repeat_last=True))
    orch.tool_context = concierge_adapter._tool_context
    job = Job.from_message({"jobId": "j-11", "kind": "ask", "skierID": ME, "resortID": 1, "question": "Hi?"})
    result = await ConciergeAdapter(orch).handle(job, Deadline.after(5))
    assert (result.status, result.degraded, result.fallback_reason) == ("done", True, "max_rounds_exceeded")
