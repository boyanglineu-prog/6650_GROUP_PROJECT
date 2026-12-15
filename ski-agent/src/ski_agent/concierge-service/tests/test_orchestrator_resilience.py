"""Orchestrator timeouts and robustness: history timeouts (B), per-tool timeout (C),
_run_tool never raising (D), context accounting (E). No database needed."""

import asyncio
import json

import pytest

from app.agent.context_builder import ContextLimits
from app.agent.orchestrator import AgentLimits
from tests.conftest import LEADERBOARD, SEARCH, STATS, make_job
from tests.fakes import ScriptedLLM, calls, final, tool_call


ME = {"skierID": 42}


def tool_messages(messages):
    return [m for m in messages if m.role == "tool"]


async def elapsed(coro):
    loop = asyncio.get_running_loop()
    start = loop.time()
    result = await coro
    return result, loop.time() - start


# B: history timeouts --------------------------------------------------------
async def test_slow_history_read_degrades_instead_of_failing(make_orchestrator, stubs):
    async def slow_read(conversation_id, skier_id, limit):
        await asyncio.sleep(5)
    stubs["history"].get_recent = slow_read
    llm = ScriptedLLM(final("answer without history"))
    orch = make_orchestrator(llm, agent_limits=AgentLimits(history_timeout_s=0.1))
    result, took = await elapsed(orch.run(make_job()))
    assert took < 1.0
    assert result.status == "completed" and result.error is None   # not deadline_exceeded
    assert result.trace.history_degraded
    assert [m.role for m in llm.received[0]] == ["system", "user"]
    assert result.trace.history_saved


async def test_job_deadline_still_wins_over_a_longer_history_timeout(make_orchestrator, stubs):
    async def slow_read(conversation_id, skier_id, limit):
        await asyncio.sleep(5)
    stubs["history"].get_recent = slow_read
    orch = make_orchestrator(ScriptedLLM(final()),
                             agent_limits=AgentLimits(job_deadline_s=0.1, history_timeout_s=3))
    result, took = await elapsed(orch.run(make_job()))
    assert took < 1.0
    assert result.status == "deadline_exceeded" and not result.trace.history_degraded


async def test_slow_history_save_keeps_the_answer(make_orchestrator, stubs):
    async def slow_save(*args):
        await asyncio.sleep(5)
    stubs["history"].append_turn = slow_save
    orch = make_orchestrator(ScriptedLLM(final("A")), agent_limits=AgentLimits(history_timeout_s=0.1))
    result, took = await elapsed(orch.run(make_job()))
    assert took < 1.0
    assert result.status == "completed" and result.answer == "A"
    assert not result.trace.history_saved
    assert result.error.startswith("history save failed: TimeoutError")


async def test_history_timeout_can_be_disabled(make_orchestrator, stubs):
    orch = make_orchestrator(ScriptedLLM(final("A")), agent_limits=AgentLimits(history_timeout_s=None))
    result = await orch.run(make_job())
    assert result.status == "completed" and result.trace.history_saved


# C: per-tool timeout ----------------------------------------------------------
async def test_tool_timeout_is_returned_to_the_llm_and_the_loop_continues(make_orchestrator, stubs):
    stubs["api"].hang = {"get_skier_stats"}
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "s"), tool_call(LEADERBOARD, {}, "l")),
                      final("Stats are slow right now."))
    orch = make_orchestrator(llm, agent_limits=AgentLimits(tool_timeout_s=0.1))
    result, took = await elapsed(orch.run(make_job()))
    stubs["api"].release.set()

    assert took < 1.0 and result.status == "completed"
    records = result.trace.tool_calls
    assert [(r.name, r.status) for r in records] == [(STATS, "error"), (LEADERBOARD, "ok")]
    assert records[0].error == "timeout after 0.1s"
    msgs = tool_messages(llm.received[1])
    assert [m.tool_call_id for m in msgs] == ["s", "l"]             # order and ids kept
    assert json.loads(msgs[0].content) == {"ok": False, "error": "timeout",
                                           "note": "no response within 0.1s"}
    assert "entries" in json.loads(msgs[1].content)["data"]        # the other result survived


async def test_timed_out_call_is_not_cached(make_orchestrator, stubs):
    api = stubs["api"]
    api.hang = {"get_skier_stats"}

    async def second_round():
        api.hang.clear()        # the API is fast again
        api.release.set()       # let the first, abandoned request finish
        return calls(tool_call(STATS, ME, "b"))
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "a")), second_round, final("ok"))
    result = await make_orchestrator(llm, agent_limits=AgentLimits(tool_timeout_s=0.1)).run(make_job())
    assert [r.status for r in result.trace.tool_calls] == ["error", "ok"]
    assert len(api.calls) == 2                                     # retried, not served from cache


async def test_tool_raising_timeout_error_itself_is_a_plain_tool_failure(make_orchestrator, stubs):
    stubs["api"].fail["get_skier_stats"] = TimeoutError("upstream read timeout")
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "s")), final("x"))
    result = await make_orchestrator(llm).run(make_job())
    # caught by the registry (not the orchestrator's timeout): a tool bug, not "timeout"
    assert json.loads(tool_messages(llm.received[1])[0].content) == {"ok": False, "error": "tool_bug"}
    assert (result.trace.tool_calls[0].status, result.trace.tool_calls[0].error) == ("error", "tool_bug")


async def test_job_deadline_stays_the_upper_bound_for_tools(make_orchestrator, stubs):
    stubs["api"].hang = {"get_skier_stats"}
    orch = make_orchestrator(ScriptedLLM(calls(tool_call(STATS, ME))),
                             agent_limits=AgentLimits(job_deadline_s=0.1, tool_timeout_s=10))
    result, took = await elapsed(orch.run(make_job()))
    stubs["api"].release.set()
    assert took < 1.0 and result.status == "deadline_exceeded"


# D: _run_tool never raises ---------------------------------------------------
async def test_unexpected_registry_failure_affects_only_that_call(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "s"), tool_call(SEARCH, {"query": "lifts"}, "q")),
                      final("x"))
    orch = make_orchestrator(llm)
    real_execute = orch.registry.execute

    async def buggy_execute(name, args, ctx):
        if name == STATS:
            raise RuntimeError("registry bug")
        return await real_execute(name, args, ctx)
    orch.registry.execute = buggy_execute
    result = await orch.run(make_job())

    assert result.status == "completed"
    assert [(r.call_id, r.status) for r in result.trace.tool_calls] == [("s", "error"), ("q", "ok")]
    assert "registry bug" in result.trace.tool_calls[0].error
    msgs = tool_messages(llm.received[1])
    assert [m.tool_call_id for m in msgs] == ["s", "q"]
    assert json.loads(msgs[0].content) == {"ok": False, "error": "tool_bug"}
    assert json.loads(msgs[1].content)["data"]["documents"]


async def test_unserializable_result_is_a_tool_error(make_orchestrator, stubs):
    circular = {}
    circular["self"] = circular
    stubs["api"].stats_data = circular
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "s"), tool_call(LEADERBOARD, {}, "l")),
                      calls(tool_call(STATS, ME, "s2")), final("x"))
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "completed"
    assert [(r.call_id, r.status) for r in result.trace.tool_calls] == [
        ("s", "error"), ("l", "ok"), ("s2", "error")]
    assert "ValueError" in result.trace.tool_calls[0].error
    assert json.loads(tool_messages(llm.received[1])[0].content) == {"ok": False, "error": "tool_bug"}
    # the registry cached its (ok) ToolResult, so the repeat did not call the API again
    assert [c for c in stubs["api"].calls if c[0] == "stats"] == [("stats", 42)]


async def test_external_cancellation_propagates_through_tools(make_orchestrator, stubs):
    api = stubs["api"]
    api.hang = {"get_skier_stats"}
    orch = make_orchestrator(ScriptedLLM(calls(tool_call(STATS, ME))))
    task = asyncio.create_task(orch.run(make_job()))
    async with asyncio.timeout(2):
        while not api.calls:                 # the tool is running in its worker thread
            await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    api.release.set()
    assert await stubs["history"].get_recent("conv-1", 42, 10) == []


# E: context accounting in the loop ------------------------------------------
async def test_large_tool_result_reaches_the_llm_as_bounded_valid_json(make_orchestrator, stubs):
    stubs["api"].leaderboard_data = {"entries": [{"skier": i, "vertical": i * 100} for i in range(2000)]}
    llm = ScriptedLLM(calls(tool_call(LEADERBOARD, {}, "l")), final("x"))
    orch = make_orchestrator(llm, context_limits=ContextLimits(max_tool_result_chars=300))
    await orch.run(make_job())
    content = tool_messages(llm.received[1])[0].content
    assert len(content) <= 300
    parsed = json.loads(content)
    assert parsed["truncated"] is True and parsed["result"]["ok"] is True


async def test_over_budget_context_is_recorded_in_trace(make_orchestrator):
    tight = make_orchestrator(ScriptedLLM(final()), context_limits=ContextLimits(max_total_size=10))
    result = await tight.run(make_job())
    assert result.status == "completed" and result.trace.context_over_budget

    default = await make_orchestrator(ScriptedLLM(final())).run(make_job(job_id="j2"))
    assert not default.trace.context_over_budget


async def test_tool_definitions_count_toward_the_budget(make_orchestrator, stubs):
    from app.agent.context_builder import ContextBuilder
    builder = ContextBuilder()
    question_only = builder.size(builder.initial([], "Which trail should I try next?").all())
    # enough for system + question, not for the tool definitions as well
    llm = ScriptedLLM(final())
    orch = make_orchestrator(llm, context_limits=ContextLimits(max_total_size=question_only + 5))
    result = await orch.run(make_job())
    assert result.trace.context_over_budget
    assert builder.size([], orch.registry.specs()) > 5


async def test_fit_runs_before_every_round_with_the_tool_definitions_sent(make_orchestrator):
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "a")), calls(tool_call(LEADERBOARD, {}, "b")),
                      final("x"))
    orch = make_orchestrator(llm)
    seen = []
    real_fit = orch.context_builder.fit

    def spy_fit(state, tools=None):
        seen.append(tools)
        return real_fit(state, tools)
    orch.context_builder.fit = spy_fit
    result = await orch.run(make_job())
    assert result.trace.llm_rounds == 3 and len(seen) == 3
    assert all(f is sent for f, sent in zip(seen, llm.tools_received))   # the very same object


async def test_over_budget_in_a_later_round_is_recorded(make_orchestrator):
    from app.agent.context_builder import ContextBuilder
    builder = ContextBuilder()
    first_round = builder.size(builder.initial([], "Which trail should I try next?").all(),
                               make_orchestrator(ScriptedLLM()).registry.specs())
    llm = ScriptedLLM(calls(tool_call(LEADERBOARD, {}, "l")), final("x"))
    orch = make_orchestrator(llm, context_limits=ContextLimits(max_total_size=first_round + 60))
    result = await orch.run(make_job())
    assert result.status == "completed" and result.trace.context_over_budget
    assert len(llm.received) == 2
    assert json.loads(tool_messages(llm.received[1])[0].content)["data"]   # latest result intact
