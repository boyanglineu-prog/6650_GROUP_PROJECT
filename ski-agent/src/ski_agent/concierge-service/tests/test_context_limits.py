"""Context limits on what the model sends back and on the whole request (ContextLimits, ContextBuilder, the loop).

Every request the model receives is checked here against the same ContextBuilder.size the budget uses.
"""

import json

import pytest

from app.agent.context_builder import (
    ARGS_OMITTED,
    TRUNCATED_MARKER,
    ContextBuilder,
    ContextLimits,
)
from app.agent.llm import LLMReply, ToolCall
from app.agent.orchestrator import AgentLimits
from tests.conftest import LEADERBOARD, SEARCH, STATS, TRUSTED_SKIER, make_job
from tests.fakes import ScriptedLLM, calls, final, tool_call

ME = int(TRUSTED_SKIER)


def pairing_ok(messages):
    """Every assistant tool call has exactly one tool message with its id, right after it; no orphans."""
    expected, seen = [], []
    for m in messages:
        if m.role == "assistant" and m.tool_calls:
            expected.extend(c.id for c in m.tool_calls)
        if m.role == "tool":
            seen.append(m.tool_call_id)
    return expected == seen


def assistant_messages(messages):
    return [m for m in messages if m.role == "assistant" and m.tool_calls]


# ---- the current question ---------------------------------------------------------------------------

def test_question_over_the_limit_is_cut_with_the_marker():
    state = ContextBuilder().initial([], "q" * 5000)
    question = state.turn[0].content
    assert len(question) == ContextLimits().max_question_chars == 2000
    assert question.endswith(TRUNCATED_MARKER) and question.startswith("q" * 1900)


def test_question_within_the_limit_is_unchanged():
    text = "How did I do today compared to my friend? " * 11          # 462 characters, under ski-server's 500
    assert ContextBuilder().initial([], text).turn[0].content == text
    assert ContextBuilder(ContextLimits(max_question_chars=None)).initial([], "q" * 5000).turn[0].content == "q" * 5000


@pytest.mark.parametrize("name", ["max_question_chars", "max_assistant_message_chars"])
def test_text_limits_must_leave_room_for_text(name):
    with pytest.raises(ValueError, match=name):
        ContextLimits(**{name: len(TRUNCATED_MARKER)})


def test_args_limit_must_fit_the_placeholder():
    with pytest.raises(ValueError, match="max_tool_call_args_chars"):
        ContextLimits(max_tool_call_args_chars=len(ARGS_OMITTED) - 1)


# ---- the model's own messages -----------------------------------------------------------------------

def test_assistant_message_keeps_normal_calls_exactly():
    call = ToolCall(id="c1", name=STATS, arguments='{"skierID": 42}')
    msg, oversized = ContextBuilder().assistant_message("Looking that up.", [call])
    assert oversized == [False] and msg.content == "Looking that up." and msg.tool_calls[0] is call


async def test_oversized_assistant_text_is_cut(make_orchestrator):
    llm = ScriptedLLM(LLMReply(content="t" * 5000, tool_calls=[ToolCall(id="s", name=STATS,
                                                                        arguments=json.dumps({"skierID": ME}))]),
                      final("done"))
    result = await make_orchestrator(llm).run(make_job())

    sent = assistant_messages(llm.received[1])[0]
    assert len(sent.content) == 1000 and sent.content.endswith(TRUNCATED_MARKER)
    assert result.status == "completed" and result.trace.tool_calls[0].status == "ok"


async def test_oversized_arguments_are_rejected_never_run_and_stay_paired(make_orchestrator, stubs):
    big = json.dumps({"skierID": ME, "padding": "p" * 2000})
    normal = json.dumps({"skierID": ME})
    llm = ScriptedLLM(calls(tool_call(STATS, big, "big"), tool_call(LEADERBOARD, {}, "lb"),
                            ToolCall(id="ok", name=STATS, arguments=normal)), final("done"))
    result = await make_orchestrator(llm).run(make_job())

    assert result.status == "completed"
    # the oversized call was not executed; the other two were (the API saw stats once, from "ok")
    assert sorted(map(str, stubs["api"].calls)) == sorted(map(str, [("stats", ME), ("leaderboard", 1, None, 10)]))
    records = {r.call_id: r for r in result.trace.tool_calls}
    assert records["big"].status == "rejected" and "arguments longer than 1000" in records["big"].error
    assert (records["lb"].status, records["ok"].status) == ("ok", "ok")

    second = llm.received[1]
    sent_calls = {c.id: c for c in assistant_messages(second)[0].tool_calls}
    assert sent_calls["big"].arguments == ARGS_OMITTED                      # valid JSON stub, same id and name
    assert json.loads(sent_calls["big"].arguments) and sent_calls["big"].name == STATS
    assert sent_calls["ok"].arguments == normal                             # normal arguments unchanged
    assert pairing_ok(second)
    rejected = json.loads(next(m.content for m in second if m.role == "tool" and m.tool_call_id == "big"))
    assert rejected == {"ok": False, "error": "bad_args", "note": "arguments longer than 1000 characters; not run"}


# ---- the total budget -------------------------------------------------------------------------------

async def test_worst_case_requests_stay_within_32000(make_orchestrator, stubs):
    """The largest inputs every limit allows, through the real loop, registry and tool definitions."""
    for i in range(10):                                   # long stored history, owned by the asking skier
        await stubs["history"].append_turn("conv-1", ME, f"old-{i}", "h" * 5000, "a" * 5000)
    stubs["api"].stats_data = {"skierID": ME, "perResortDay": [{"resortID": 1, "dayID": d, "runs": 1, "vertical": 9}
                                                               for d in range(1, 367)], "note": "n" * 9000}
    stubs["api"].leaderboard_data = {"resortID": 1, "dayID": 1, "top": [{"rank": r, "skierID": r, "vertical": r}
                                                                        for r in range(1, 101)]}
    near_limit = json.dumps({"query": "x" * 975})          # 990 characters: under the args limit, kept in context
    rounds = [LLMReply(content="t" * 5000, tool_calls=[
        ToolCall(id=f"s{r}", name=STATS, arguments=json.dumps({"skierID": ME})),
        ToolCall(id=f"q{r}", name=SEARCH if r else LEADERBOARD, arguments=near_limit if r else "{}")])
        for r in range(3)]                                 # 3 tool rounds x 2 calls = max_tool_calls (6)
    llm = ScriptedLLM(*rounds, final("done"))
    orch = make_orchestrator(llm, context_limits=ContextLimits())            # all defaults, budget 32,000
    result = await orch.run(make_job("w" * 5000))

    assert result.status == "completed" and not result.trace.context_over_budget
    assert len(llm.received) == 4
    builder = orch.context_builder
    sizes = [builder.size(msgs, tools) for msgs, tools in zip(llm.received, llm.tools_received)]
    assert max(sizes) <= 32_000
    assert all(pairing_ok(msgs) for msgs in llm.received)


async def test_protected_content_over_the_budget_is_never_sent(make_orchestrator):
    llm = ScriptedLLM(final("never"))
    orch = make_orchestrator(llm, context_limits=ContextLimits(max_total_size=500))   # tool definitions alone ~1,250
    result = await orch.run(make_job())

    assert llm.received == []                             # the model is never called
    assert (result.status, result.answer) == ("context_over_budget", None)
    assert result.error.startswith("context of ") and "exceeds max_total_size 500" in result.error


async def test_over_budget_with_collected_facts_is_a_facts_only_answer(make_orchestrator, stubs):
    from app.agent.context_builder import job_context
    stubs["api"].stats_data = {"skierID": ME, "totalRuns": 120, "totalVertical": 54000}
    builder = ContextBuilder()
    first = builder.size(builder.initial([], "Which trail should I try next?", job_context(make_job())).all(),
                         make_orchestrator(ScriptedLLM()).registry.specs())
    llm = ScriptedLLM(calls(tool_call(STATS, {"skierID": ME}, "s")), final("never"))
    orch = make_orchestrator(llm, context_limits=ContextLimits(max_total_size=first + 40))
    result = await orch.run(make_job())

    assert len(llm.received) == 1                         # round 2 (call + its result) would not fit: not sent
    assert (result.status, result.error) == ("degraded", None)
    assert result.trace.fallback_reason == "context_over_budget" and result.trace.context_over_budget
    assert "You: 120 runs and 54,000 ft vertical in total." in result.answer
    assert stubs["api"].calls == [("stats", ME)]          # no extra tool call for the fallback


def test_existing_trimming_keeps_pairs_under_the_default_budget():
    builder = ContextBuilder(ContextLimits(max_total_size=3000))
    state = builder.initial([], "Q?")
    for r in range(3):
        msg, _ = builder.assistant_message(None, [ToolCall(id=f"c{r}", name="t", arguments="{}")])
        state.turn.append(msg)
        state.turn.append(builder.tool_message(f"c{r}", builder.tool_content({"rows": ["z" * 900] * 5})))
    msgs = builder.fit(state)
    assert builder.size(msgs) <= 3000 and not state.over_budget and pairing_ok(msgs)


def test_limits_are_the_documented_defaults():
    limits = ContextLimits()
    assert (limits.max_question_chars, limits.max_assistant_message_chars, limits.max_tool_call_args_chars,
            limits.max_history_message_chars, limits.max_tool_result_chars, limits.max_total_size) == (
        2000, 1000, 1000, 1000, 2000, 32_000)
    assert AgentLimits().max_tool_calls == 6 and AgentLimits().max_llm_rounds == 4


@pytest.mark.parametrize("calls_per_round", [[2, 2, 2], [1, 1, 4]])   # the two largest distributions of 6 calls
def test_largest_context_the_limits_allow_fits_the_default_budget(make_orchestrator, calls_per_round):
    """Every part exactly at its own default limit at once: max history, question, 3 assistant texts, 6 calls with
    the longest allowed arguments and the longest tool name, 6 results of exactly max_tool_result_chars, the real
    tool definitions. About 31,100 characters: it fits 32,000 without any trimming."""
    from app.agent.context_builder import TRIMMED_MARKER, job_context
    from app.models.schemas import Message
    limits = ContextLimits()
    builder = ContextBuilder(limits)
    tools = make_orchestrator(ScriptedLLM()).registry.specs()
    longest_name = max((t["function"]["name"] for t in tools), key=len)
    job = make_job(skier_id="100000", resort_id="10", friend_id=100000, day_id=366)
    stored = [Message(role="user" if i % 2 == 0 else "assistant", content="x" * 5000) for i in range(12)]
    state = builder.initial(stored, "y" * 5000, job_context(job))
    args = json.dumps({"query": "a" * (limits.max_tool_call_args_chars - len(json.dumps({"query": ""})))})
    assert len(args) == limits.max_tool_call_args_chars
    result = builder.tool_content({"rows": "z" * (limits.max_tool_result_chars - len(json.dumps({"rows": ""})))})
    assert len(result) == limits.max_tool_result_chars          # exactly at the limit, not shrunk
    for r, n in enumerate(calls_per_round):
        msg, oversized = builder.assistant_message("t" * 5000, [ToolCall(id=f"c{r}{k}", name=longest_name,
                                                                       arguments=args) for k in range(n)])
        assert oversized == [False] * n
        state.turn.append(msg)
        state.turn.extend(builder.tool_message(f"c{r}{k}", result) for k in range(n))
    before = [m.model_copy() for m in state.all()]

    size = builder.size(state.all(), tools)
    assert 30_600 <= size <= 31_600, size                        # about 31,100 with the current tool definitions
    assert size <= limits.max_total_size
    msgs = builder.fit(state, tools)

    assert not state.over_budget
    assert len(state.history) == limits.max_history_messages     # no history dropped
    assert msgs == before                                        # nothing trimmed or changed
    tool_results = [m.content for m in msgs if m.role == "tool"]
    assert len(tool_results) == 6 and all(c == result for c in tool_results)
    assert TRIMMED_MARKER not in tool_results
    assert builder.size(msgs, tools) == size and pairing_ok(msgs)
