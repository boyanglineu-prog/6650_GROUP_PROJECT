"""Deterministic agent-loop tests driven by ScriptedLLM, through the shared async ToolRegistry."""

import asyncio
import json
import logging

import pytest

from app.agent.orchestrator import AgentLimits
from tests.conftest import (
    LEADERBOARD,
    SEARCH,
    STATS,
    TRUSTED_RESORT_ID,
    TRUSTED_SKIER,
    make_job,
)
from tests.fakes import ScriptedLLM, calls, final, slow, tool_call

ME = {"skierID": int(TRUSTED_SKIER)}


def tool_messages(messages):
    return [m for m in messages if m.role == "tool"]


def body(message):
    return json.loads(message.content)


async def saved(stubs, conversation_id="conv-1"):
    return await stubs["history"].get_recent(conversation_id, int(TRUSTED_SKIER), 50)


# 1 ------------------------------------------------------------------------
async def test_direct_final_answer_without_tool_calls(make_orchestrator, stubs):
    llm = ScriptedLLM(final("Ridgeline is a good next step."))
    result = await make_orchestrator(llm).run(make_job())

    assert result.status == "completed"
    assert result.answer == "Ridgeline is a good next step."
    assert result.trace.llm_rounds == 1 and result.trace.tool_calls == []
    assert (result.trace.prompt_tokens, result.trace.completion_tokens) == (10, 5)
    assert stubs["api"].calls == [] and stubs["retriever"].queries == []
    # LLM got system + question and the registry's tools: built-ins first, then the RAG tool
    assert [m.role for m in llm.received[0]] == ["system", "user"]
    assert [t["function"]["name"] for t in llm.tools_received[0]] == [STATS, LEADERBOARD, SEARCH]
    # User-facing history: only question + final answer.
    assert [(m.role, m.content) for m in await saved(stubs)] == [
        ("user", "Which trail should I try next?"),
        ("assistant", "Ridgeline is a good next step."),
    ]
    assert result.trace.history_saved


# 2 ------------------------------------------------------------------------
async def test_one_tool_call_then_final_answer(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "c1")), final("You did 12 runs."))
    result = await make_orchestrator(llm).run(make_job("How did I do today?"))

    assert result.status == "completed" and result.answer == "You did 12 runs."
    assert stubs["api"].calls == [("stats", int(TRUSTED_SKIER))]
    second = llm.received[1]
    assert [m.role for m in second] == ["system", "user", "assistant", "tool"]
    assert second[2].tool_calls[0].id == "c1"
    assert second[3].tool_call_id == "c1"
    assert body(second[3]) == {"ok": True, "data": {"skierID": 42, "runs": 12, "vertical": 14400,
                                                    "note": "TEST DATA"}}
    assert [(r.round, r.name, r.status) for r in result.trace.tool_calls] == [(1, STATS, "ok")]
    # Tool traffic stays in the trace, not in conversation history.
    assert [m.role for m in await saved(stubs)] == ["user", "assistant"]


# 3 ------------------------------------------------------------------------
async def test_multiple_tool_calls_across_multiple_rounds(make_orchestrator, stubs):
    llm = ScriptedLLM(
        calls(tool_call(STATS, ME, "c1")),
        calls(tool_call(LEADERBOARD, {}, "c2")),
        calls(tool_call(SEARCH, {"query": "lift to beat my friend"}, "c3")),
        final("Take Summit Express."),
    )
    result = await make_orchestrator(llm).run(make_job("Which lift should I take to beat Sam?"))

    assert result.status == "completed" and result.trace.llm_rounds == 4
    assert [(r.round, r.name) for r in result.trace.tool_calls] == [
        (1, STATS), (2, LEADERBOARD), (3, SEARCH)]
    last = llm.received[3]
    assert [m.tool_call_id for m in tool_messages(last)] == ["c1", "c2", "c3"]
    # no resortID from the model -> the registry uses the job's resort
    assert stubs["api"].calls[1] == ("leaderboard", TRUSTED_RESORT_ID, None, 10)
    assert (result.trace.prompt_tokens, result.trace.completion_tokens) == (40, 11)


# 4 ------------------------------------------------------------------------
async def test_multiple_tool_calls_in_one_round(make_orchestrator, stubs):
    llm = ScriptedLLM(
        calls(tool_call(STATS, ME, "a"), tool_call(LEADERBOARD, {}, "b"),
              tool_call(SEARCH, {"query": "beginner trails"}, "c")),
        final("Compared with Sam..."),
    )
    result = await make_orchestrator(llm).run(make_job())

    assert result.status == "completed" and result.trace.llm_rounds == 2
    msgs = llm.received[1]
    assert len(msgs[2].tool_calls) == 3                      # one assistant message
    assert [m.tool_call_id for m in tool_messages(msgs)] == ["a", "b", "c"]  # call order
    assert all(r.round == 1 and r.status == "ok" for r in result.trace.tool_calls)
    assert stubs["retriever"].queries == [("beginner trails", 2)]  # top_k capped by limits


async def test_tool_calls_of_one_round_run_concurrently(make_orchestrator, stubs):
    async def slow_search(query, top_k, *, resort_id=None):
        await asyncio.sleep(0.3)
        return []
    stubs["retriever"].search = slow_search
    llm = ScriptedLLM(calls(*(tool_call(SEARCH, {"query": f"q{i}"}, f"s{i}") for i in range(3))),
                      final("x"))
    loop = asyncio.get_running_loop()
    start = loop.time()
    result = await make_orchestrator(llm).run(make_job())
    assert loop.time() - start < 0.6                          # 3 x 0.3 s sequentially
    assert [r.status for r in result.trace.tool_calls] == ["ok"] * 3


async def test_blocking_builtin_tool_does_not_block_the_event_loop(make_orchestrator, stubs):
    api = stubs["api"]
    api.hang = {"get_skier_stats"}                          # blocks until release is set
    asyncio.get_running_loop().call_later(0.1, api.release.set)   # needs a free event loop
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "s")), final("x"))
    loop = asyncio.get_running_loop()
    start = loop.time()
    result = await make_orchestrator(llm).run(make_job())
    assert loop.time() - start < 1.0 and result.trace.tool_calls[0].status == "ok"
    assert api.threads and api.threads[0] != "MainThread"   # ran in a worker thread


# 5 ------------------------------------------------------------------------
async def test_unknown_tool_name_is_rejected_and_reported_to_llm(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call("delete_all_skiers", {}, "x")), final("Sorry."))
    result = await make_orchestrator(llm).run(make_job())

    assert result.status == "completed"
    record = result.trace.tool_calls[0]
    assert record.status == "rejected" and record.error == "unknown_tool"
    reply_to_llm = tool_messages(llm.received[1])[0]
    assert reply_to_llm.tool_call_id == "x"
    assert body(reply_to_llm) == {"ok": False, "error": "unknown_tool"}
    assert stubs["api"].calls == []


# 6 ------------------------------------------------------------------------
@pytest.mark.parametrize("name, raw, fragment", [
    (STATS, "{not json", "bad_args"),
    (STATS, "[1, 2]", "bad_args"),
    (LEADERBOARD, '{"resortID": 99}', "bad_args"),
    (SEARCH, "{}", "query"),
    (SEARCH, '{"query": "trails", "top_k": 500}', "top_k"),
    (SEARCH, '{"query": "trails", "unexpected": 1}', "unexpected"),
])
async def test_invalid_tool_arguments_are_rejected(make_orchestrator, stubs, name, raw, fragment):
    llm = ScriptedLLM(calls(tool_call(name, raw, "bad")), final("ok"))
    result = await make_orchestrator(llm).run(make_job())

    record = result.trace.tool_calls[0]
    assert record.status == "rejected" and record.error.startswith("bad_args")
    assert fragment in record.error
    reply = body(tool_messages(llm.received[1])[0])
    assert reply["ok"] is False and reply["error"] == "bad_args"
    assert fragment in json.dumps(reply)
    assert stubs["api"].calls == [] and stubs["retriever"].queries == []


# 7 ------------------------------------------------------------------------
async def test_max_round_limit(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME)), repeat_last=True)
    orch = make_orchestrator(llm, agent_limits=AgentLimits(max_llm_rounds=3, max_tool_calls=10))
    result = await orch.run(make_job())

    assert result.status == "max_rounds_exceeded" and result.answer is None
    assert result.trace.llm_rounds == 3 and len(llm.received) == 3
    # Repeated identical calls are served from the registry's per-job cache after the first.
    assert [r.status for r in result.trace.tool_calls] == ["ok", "cached", "cached"]
    assert len(stubs["api"].calls) == 1
    assert await saved(stubs) == [] and not result.trace.history_saved


async def test_tool_cache_is_per_job(make_orchestrator, stubs):
    orch = make_orchestrator(ScriptedLLM(calls(tool_call(STATS, ME)), final("x"),
                                         calls(tool_call(STATS, ME)), final("y")))
    first = await orch.run(make_job(job_id="j1"))
    second = await orch.run(make_job(job_id="j2"))
    assert [r.status for r in first.trace.tool_calls + second.trace.tool_calls] == ["ok", "ok"]
    assert len(stubs["api"].calls) == 2                      # a new ToolContext per job


# 8 ------------------------------------------------------------------------
async def test_max_tool_call_limit_in_one_round(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "1"), tool_call(LEADERBOARD, {}, "2"),
                            tool_call(SEARCH, {"query": "x"}, "3")))
    orch = make_orchestrator(llm, agent_limits=AgentLimits(max_tool_calls=2))
    result = await orch.run(make_job())

    assert result.status == "max_tool_calls_exceeded"
    assert result.trace.tool_calls == [] and stubs["api"].calls == []  # nothing executed
    assert await saved(stubs) == []


async def test_max_tool_call_limit_across_rounds(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "1"), tool_call(LEADERBOARD, {}, "2")),
                      calls(tool_call(SEARCH, {"query": "x"}, "3")))
    orch = make_orchestrator(llm, agent_limits=AgentLimits(max_tool_calls=2))
    result = await orch.run(make_job())

    assert result.status == "max_tool_calls_exceeded"
    assert [r.name for r in result.trace.tool_calls] == [STATS, LEADERBOARD]
    assert stubs["retriever"].queries == []


# 9 ------------------------------------------------------------------------
async def test_overall_deadline_while_waiting_for_llm(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME)), slow(final("too late"), 5))
    orch = make_orchestrator(llm, agent_limits=AgentLimits(job_deadline_s=0.1))
    start = asyncio.get_running_loop().time()
    result = await orch.run(make_job())

    assert asyncio.get_running_loop().time() - start < 1.0
    assert result.status == "deadline_exceeded" and result.answer is None
    # Trace from before the deadline is preserved for debugging.
    assert result.trace.llm_rounds == 1 and result.trace.tool_calls[0].name == STATS
    assert await saved(stubs) == []


async def test_overall_deadline_while_running_tools(make_orchestrator, stubs):
    stubs["api"].hang = {"get_skier_stats"}
    llm = ScriptedLLM(calls(tool_call(STATS, ME)))
    result = await make_orchestrator(
        llm, agent_limits=AgentLimits(job_deadline_s=0.1)).run(make_job())
    stubs["api"].release.set()
    assert result.status == "deadline_exceeded"


async def test_llm_raised_timeout_is_an_llm_error_not_the_job_deadline(make_orchestrator):
    llm = ScriptedLLM(TimeoutError("gateway timed out"))
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "llm_error" and "gateway timed out" in result.error


# 10: identity and scope -------------------------------------------------------
async def test_stats_for_a_skier_the_job_does_not_allow_uses_the_asking_skier(make_orchestrator, stubs):
    # the shared registry's rule: only the asking skier (or the job's friend) may be read
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": 12345}, "s")), final("done"))
    result = await make_orchestrator(llm).run(make_job())

    assert stubs["api"].calls == [("stats", int(TRUSTED_SKIER))]
    reply = body(tool_messages(llm.received[1])[0])
    assert reply["ok"] is True and "not allowed" in reply["note"]
    assert result.trace.tool_calls[0].status == "ok"


async def test_search_ignores_model_supplied_resort_and_skier(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(SEARCH, {"query": "lifts", "resort_id": 9, "resortID": 9,
                                               "skierID": 12345}, "q")), final("done"))
    result = await make_orchestrator(llm).run(make_job())

    assert stubs["retriever"].resort_ids == [TRUSTED_RESORT_ID]
    assert result.trace.tool_calls[0].status == "ok"
    note = body(tool_messages(llm.received[1])[0])["note"]
    assert "resortID" in note and "resort_id" in note and "skierID" in note


def test_search_definition_does_not_expose_identity_arguments(make_orchestrator):
    orch = make_orchestrator(ScriptedLLM())
    search = next(t for t in orch.registry.specs() if t["function"]["name"] == SEARCH)
    params = search["function"]["parameters"]
    assert set(params["properties"]) == {"query", "top_k"} and params["required"] == ["query"]
    assert params.get("additionalProperties") is False


# failures keep traces / history only on success --------------------------
async def test_llm_error_keeps_trace_and_skips_history(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME)), RuntimeError("circuit open"))
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "llm_error" and "circuit open" in result.error
    assert result.trace.llm_rounds == 1 and len(result.trace.tool_calls) == 1
    assert await saved(stubs) == []


async def test_empty_llm_reply_is_an_error(make_orchestrator):
    from app.agent.llm import LLMReply
    result = await make_orchestrator(ScriptedLLM(LLMReply())).run(make_job())
    assert result.status == "llm_error"


async def test_tool_failure_is_reported_to_llm_and_loop_continues(make_orchestrator, stubs):
    from ski_agent.contracts.errors import ToolError
    stubs["api"].fail["get_resort_leaderboard"] = ToolError(LEADERBOARD, "server_error")
    llm = ScriptedLLM(calls(tool_call(LEADERBOARD, {}, "l")), final("Leaderboard unavailable."))
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "completed"
    record = result.trace.tool_calls[0]
    assert record.status == "error" and record.error == "server_error"
    assert body(tool_messages(llm.received[1])[0]) == {"ok": False, "error": "server_error"}


async def test_unexpected_internal_failure_keeps_trace(make_orchestrator, stubs):
    async def broken_history(conversation_id, skier_id, limit):
        raise OSError("history store unavailable")
    stubs["history"].get_recent = broken_history
    result = await make_orchestrator(ScriptedLLM(final())).run(make_job())
    assert result.status == "internal_error" and "history store" in result.error
    assert result.trace.total_latency_ms >= 0 and not result.trace.history_saved


async def test_previous_turns_are_loaded_into_first_round(make_orchestrator, stubs):
    await stubs["history"].append_turn("conv-1", 42, "job-0", "hi", "hello")
    llm = ScriptedLLM(final())
    await make_orchestrator(llm).run(make_job())
    assert stubs["history"].reads == [("conv-1", 42, 4)]
    assert [(m.role, m.content) for m in llm.received[0][1:3]] == [
        ("user", "hi"), ("assistant", "hello")]


# trusted resort id flow and ignored-argument logging ------------------------------
async def test_job_resort_reaches_the_tools_as_int(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(LEADERBOARD, {}, "l"), tool_call(SEARCH, {"query": "x"}, "s")),
                      final("x"))
    await make_orchestrator(llm).run(make_job(resort_id="7"))
    assert stubs["api"].calls == [("leaderboard", 7, None, 10)]
    assert stubs["retriever"].resort_ids == [7]


async def test_job_without_resort(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(SEARCH, {"query": "x"}, "s"), tool_call(LEADERBOARD, {}, "l")),
                      final("x"))
    result = await make_orchestrator(llm).run(make_job(resort_id=None))
    assert stubs["retriever"].resort_ids == [None]           # global documents only
    # the shared leaderboard needs a resort: none in the job and none from the model
    assert [(r.name, r.status, r.error) for r in result.trace.tool_calls] == [
        (SEARCH, "ok", None), (LEADERBOARD, "rejected", "bad_args")]


async def test_ignored_untrusted_args_are_logged_by_name_only(make_orchestrator, stubs, caplog):
    llm = ScriptedLLM(
        calls(tool_call(SEARCH, {"query": "lifts", "resort_id": 9, "skier_id": "victim-99"}, "q")),
        final("done"))
    with caplog.at_level(logging.WARNING, logger="app.tools.resort_info_tool"):
        result = await make_orchestrator(llm).run(make_job())

    warnings = [r for r in caplog.records if getattr(r, "event", None) == "tool_untrusted_args_ignored"]
    assert [(r.levelno, r.tool, r.job_id, r.ignored_args) for r in warnings] == [
        (logging.WARNING, SEARCH, "job-1", ["resort_id", "skier_id"])]
    text = warnings[0].getMessage() + repr(vars(warnings[0]))   # names only: no values
    assert "victim-99" not in text and "lifts" not in text
    # not rejected: the call ran with the trusted resort
    assert result.status == "completed" and result.trace.tool_calls[0].status == "ok"
    assert stubs["retriever"].resort_ids == [TRUSTED_RESORT_ID]
    assert "victim-99" not in tool_messages(llm.received[1])[0].content


async def test_no_warning_when_nothing_is_ignored(make_orchestrator, caplog):
    llm = ScriptedLLM(calls(tool_call(SEARCH, {"query": "lifts"}, "s")), final("done"))
    with caplog.at_level(logging.WARNING, logger="app.tools.resort_info_tool"):
        await make_orchestrator(llm).run(make_job())
    assert not [r for r in caplog.records if getattr(r, "event", None) == "tool_untrusted_args_ignored"]


async def test_registry_metrics_cover_the_jobs_tool_calls(make_orchestrator, stubs):
    llm = ScriptedLLM(calls(tool_call(STATS, ME, "a"), tool_call(SEARCH, {"query": "x"}, "b")),
                      calls(tool_call(STATS, ME, "c"), tool_call("nope", {}, "d")), final("x"))
    await make_orchestrator(llm).run(make_job())
    m = stubs["registry"].metrics()
    assert (m[STATS]["calls"], m[STATS]["cache_hits"], m[STATS]["errors"]) == (2, 1, 0)
    assert (m[SEARCH]["calls"], m[SEARCH]["errors"]) == (1, 0)
    assert m["nope"]["errors"] == 1
