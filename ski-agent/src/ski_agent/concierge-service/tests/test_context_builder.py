import json

import pytest

from app.agent.context_builder import (
    HISTORY_TRUNCATED_MARKER,
    MIN_TOOL_RESULT_CHARS,
    TRIMMED_MARKER,
    ContextBuilder,
    ContextLimits,
)
from app.agent.llm import ChatMessage, ToolCall
from app.models.schemas import Message

HISTORY = [Message(role="user" if i % 2 == 0 else "assistant", content=f"msg{i}") for i in range(10)]


def with_two_rounds(builder):
    """State after two tool rounds: [user, asst(c1), tool c1, asst(c2), tool c2]."""
    state = builder.initial(HISTORY, "Q?")
    for cid in ("c1", "c2"):
        state.turn.append(ChatMessage(role="assistant",
                                      tool_calls=[ToolCall(id=cid, name="get_skier_stats")]))
        state.turn.append(builder.tool_message(cid, f"result-{cid}-" + "x" * 200))
    return state


def test_initial_messages_bound_history():
    state = ContextBuilder(ContextLimits(max_history_messages=4)).initial(HISTORY, "Q?")
    msgs = state.all()
    assert msgs[0].role == "system"
    assert [m.content for m in msgs[1:5]] == ["msg6", "msg7", "msg8", "msg9"]
    assert (msgs[-1].role, msgs[-1].content) == ("user", "Q?")


def test_initial_history_never_starts_with_an_orphan_answer():
    # an odd limit would cut a turn in half: the answer msg7 is dropped with its question
    state = ContextBuilder(ContextLimits(max_history_messages=3)).initial(HISTORY, "Q?")
    assert [(m.role, m.content) for m in state.history] == [("user", "msg8"), ("assistant", "msg9")]


def test_zero_history_limit():
    state = ContextBuilder(ContextLimits(max_history_messages=0)).initial(HISTORY, "Q?")
    assert [m.role for m in state.all()] == ["system", "user"]


def test_tool_message_keeps_given_content():
    msg = ContextBuilder().tool_message("c", '{"a": 1}')
    assert msg.content == '{"a": 1}' and msg.tool_call_id == "c"


def test_tool_content_small_result_is_plain_json():
    assert json.loads(ContextBuilder().tool_content({"runs": 12})) == {"runs": 12}


@pytest.mark.parametrize("limit", [60, 200, 2000])
@pytest.mark.parametrize("result", [
    {"documents": [{"title": f"t{i}", "content": "snow " * 200} for i in range(30)]},
    {"entries": list(range(5000))},
    {"note": "x" * 10_000},
    {f"k{i}": "v" * 50 for i in range(500)},
    ["\"quoted\" \\ é " * 500],
])
def test_tool_content_truncation_is_bounded_and_valid_json(limit, result):
    text = ContextBuilder(ContextLimits(max_tool_result_chars=limit)).tool_content(result)
    assert len(text) <= limit
    parsed = json.loads(text)                       # never malformed
    assert parsed["truncated"] is True


def test_tool_content_keeps_structure_when_possible():
    result = {"source": "java", "data": {"runs": 12, "lifts": [f"lift{i}" for i in range(100)]}}
    parsed = json.loads(ContextBuilder(ContextLimits(max_tool_result_chars=400)).tool_content(result))
    assert parsed["result"]["source"] == "java" and parsed["result"]["data"]["runs"] == 12
    assert parsed["result"]["data"]["lifts"][-1].endswith("more items]")


def test_tool_content_raises_on_unserializable_result():
    circular = {}
    circular["self"] = circular
    with pytest.raises(ValueError):
        ContextBuilder().tool_content(circular)


def test_fit_without_budget_keeps_everything():
    builder = ContextBuilder(ContextLimits(max_history_messages=10))
    state = with_two_rounds(builder)
    assert len(builder.fit(state)) == 1 + 10 + 5


def test_fit_drops_oldest_history_first():
    unbounded = ContextBuilder(ContextLimits(max_history_messages=10))
    full = unbounded.size(with_two_rounds(unbounded).all())
    builder = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=full - 15))
    state = with_two_rounds(builder)
    msgs = builder.fit(state)
    assert builder.size(msgs) <= full - 15
    assert state.history and state.history[-1].content == "msg9"   # newest kept
    assert len(state.history) < 10
    assert all(m.content != TRIMMED_MARKER for m in state.turn)    # tool results untouched


def test_fit_then_trims_older_tool_results_but_keeps_latest_round_and_pairing():
    builder = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=1))
    state = with_two_rounds(builder)
    msgs = builder.fit(state)
    assert state.history == []
    tools = [m for m in msgs if m.role == "tool"]
    assert tools[0].content == TRIMMED_MARKER                 # earlier round trimmed
    assert tools[1].content.startswith("result-c2")           # latest round kept
    assert [t.tool_call_id for t in tools] == ["c1", "c2"]    # every call still answered
    assert msgs[0].role == "system" and msgs[len(msgs) - 5].content == "Q?"


def test_fit_trims_history_in_whole_turns():
    unbounded = ContextBuilder(ContextLimits(max_history_messages=10))
    full = unbounded.size(with_two_rounds(unbounded).all())
    for cut in (1, 15, 40, 80):
        builder = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=full - cut))
        state = with_two_rounds(builder)
        builder.fit(state)
        roles = [m.role for m in state.history]
        assert roles == ["user", "assistant"] * (len(roles) // 2)   # pairs, starting with a question


def test_fit_counts_tool_definitions():
    tools = [{"type": "function", "function": {"name": "t", "description": "d" * 300}}]
    builder = ContextBuilder(ContextLimits(max_history_messages=10))
    state = with_two_rounds(builder)
    assert builder.size(state.all(), tools) > builder.size(state.all()) + 300
    budget = builder.size(state.all()) + 10       # fits without the definitions, not with them
    builder = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=budget))
    state = with_two_rounds(builder)
    builder.fit(state, tools)
    assert len(state.history) < 10


def test_fit_reports_when_still_over_budget():
    builder = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=1))
    state = with_two_rounds(builder)
    builder.fit(state)
    assert state.over_budget
    roomy = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=10**6))
    state = with_two_rounds(roomy)
    roomy.fit(state)
    assert not state.over_budget


def test_size_fn_is_pluggable_for_future_token_budgeting():
    word_count = lambda s: len(s.split())
    builder = ContextBuilder(size_fn=word_count)
    msgs = builder.initial(HISTORY, "how many runs").all()
    assert builder.size(msgs) < ContextBuilder().size(msgs)


# ---------------------------------------------------------------- edge cases


def assert_valid_pairing(msgs):
    """Every assistant tool call is answered, in order, by tool messages with the same ids."""
    for i, m in enumerate(msgs):
        if m.role == "assistant" and m.tool_calls:
            answers = msgs[i + 1:i + 1 + len(m.tool_calls)]
            assert [a.role for a in answers] == ["tool"] * len(m.tool_calls)
            assert [a.tool_call_id for a in answers] == [c.id for c in m.tool_calls]
    assert sum(m.role == "tool" for m in msgs) == sum(len(m.tool_calls) for m in msgs)


def rounds(builder, n, history=HISTORY, size=200):
    state = builder.initial(history, "Q?")
    for k in range(1, n + 1):
        state.turn.append(ChatMessage(role="assistant",
                                      tool_calls=[ToolCall(id=f"c{k}a", name="get_skier_stats"),
                                                  ToolCall(id=f"c{k}b", name="search_resort_info")]))
        for suffix in "ab":
            state.turn.append(builder.tool_message(f"c{k}{suffix}", f"result-c{k}{suffix}-" + "x" * size))
    return state


def test_initial_drops_an_orphan_answer_at_the_start_of_stored_history():
    stored = [Message(role="assistant", content="orphan")] + HISTORY[:4]
    state = ContextBuilder(ContextLimits(max_history_messages=10)).initial(stored, "Q?")
    assert [m.content for m in state.history] == ["msg0", "msg1", "msg2", "msg3"]


def test_initial_with_only_answers_keeps_no_history():
    stored = [Message(role="assistant", content=f"a{i}") for i in range(3)]
    assert ContextBuilder().initial(stored, "Q?").history == []


def test_fit_removes_only_as_many_oldest_turns_as_needed():
    builder = ContextBuilder(ContextLimits(max_history_messages=10))
    keep_three = rounds(builder, 1)
    del keep_three.history[:4]                                  # what 3 newest turns look like
    budget = builder.size(keep_three.all())
    tight = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=budget))
    state = rounds(tight, 1)
    tight.fit(state)
    assert [m.content for m in state.history] == ["msg4", "msg5", "msg6", "msg7", "msg8", "msg9"]
    assert not state.over_budget
    assert all(m.content != TRIMMED_MARKER for m in state.turn)   # history goes before tool results


def test_fit_trims_earlier_tool_results_oldest_first_and_only_as_needed():
    builder = ContextBuilder(ContextLimits(max_history_messages=0))
    full = rounds(builder, 3)
    one_trimmed = rounds(builder, 3)
    one_trimmed.turn[2] = one_trimmed.turn[2].model_copy(update={"content": TRIMMED_MARKER})  # c1a
    budget = builder.size(one_trimmed.all())
    assert builder.size(full.all()) > budget
    tight = ContextBuilder(ContextLimits(max_history_messages=0, max_total_size=budget))
    state = rounds(tight, 3)
    msgs = tight.fit(state)
    trimmed = {m.tool_call_id for m in msgs if m.content == TRIMMED_MARKER}
    assert trimmed == {"c1a"}                                   # oldest result only
    assert not state.over_budget
    assert_valid_pairing(msgs)


def test_fit_under_impossible_budget_keeps_the_protected_messages():
    builder = ContextBuilder(ContextLimits(max_history_messages=10, max_total_size=1))
    state = rounds(builder, 3)
    msgs = builder.fit(state, [{"type": "function", "function": {"name": "t"}}])
    assert state.over_budget and state.history == []
    assert msgs[0].role == "system" and msgs[0].content == builder.system_instructions
    assert (msgs[1].role, msgs[1].content) == ("user", "Q?")
    assert [len(m.tool_calls) for m in msgs if m.role == "assistant"] == [2, 2, 2]
    tools = {m.tool_call_id: m.content for m in msgs if m.role == "tool"}
    assert all(tools[c] == TRIMMED_MARKER for c in ("c1a", "c1b", "c2a", "c2b"))
    assert all(tools[c].startswith(f"result-{c}") for c in ("c3a", "c3b"))   # latest round intact
    assert_valid_pairing(msgs)


def test_fit_budget_is_recomputed_each_round():
    builder = ContextBuilder(ContextLimits(max_history_messages=0))
    budget = builder.size(rounds(builder, 1, size=10).all()) + 5
    tight = ContextBuilder(ContextLimits(max_history_messages=0, max_total_size=budget))
    state = rounds(tight, 1, size=10)
    tight.fit(state)
    assert not state.over_budget
    state.turn.append(ChatMessage(role="assistant", tool_calls=[ToolCall(id="c2a", name="x")]))
    state.turn.append(tight.tool_message("c2a", "y" * 500))
    tight.fit(state)
    assert state.over_budget                     # the latest result alone is too big
    assert state.turn[-1].content == "y" * 500   # and it is still not trimmed


def test_default_overall_budget_is_32000_characters():
    assert ContextLimits().max_total_size == 32_000
    assert ContextLimits(max_total_size=None).max_total_size is None     # can still be turned off


def test_limits_reject_an_infeasible_tool_result_size():
    with pytest.raises(ValueError, match="max_tool_result_chars"):
        ContextLimits(max_tool_result_chars=MIN_TOOL_RESULT_CHARS - 1)


@pytest.mark.parametrize("limit", [MIN_TOOL_RESULT_CHARS, MIN_TOOL_RESULT_CHARS + 1, 34, 35])
def test_tool_content_at_the_smallest_feasible_limits(limit):
    text = ContextBuilder(ContextLimits(max_tool_result_chars=limit)).tool_content(
        {"x": "y" * 500, "z": list(range(100))})
    assert len(text) <= limit and json.loads(text)["truncated"] is True


# per-message history limit ------------------------------------------------------------------------
def test_long_history_messages_are_cut_to_the_limit_with_a_marker():
    stored = [Message(role="user", content="q" * 30), Message(role="assistant", content="a" * 5000)]
    state = ContextBuilder(ContextLimits(max_history_message_chars=100)).initial(stored, "Q?")
    question, answer = (m.content for m in state.history)
    assert question == "q" * 30                                          # short: unchanged
    assert len(answer) == 100 and answer.endswith(HISTORY_TRUNCATED_MARKER)
    assert answer.startswith("a" * (100 - len(HISTORY_TRUNCATED_MARKER)))
    assert stored[1].content == "a" * 5000                               # the stored history is not changed


def test_history_message_limit_default_and_off():
    long = [Message(role="user", content="q"), Message(role="assistant", content="a" * 1500)]
    assert ContextLimits().max_history_message_chars == 1000
    assert len(ContextBuilder().initial(long, "Q?").history[1].content) == 1000
    off = ContextBuilder(ContextLimits(max_history_message_chars=None)).initial(long, "Q?")
    assert off.history[1].content == "a" * 1500


def test_history_message_limit_must_leave_room_for_text():
    with pytest.raises(ValueError, match="max_history_message_chars"):
        ContextLimits(max_history_message_chars=len(HISTORY_TRUNCATED_MARKER))


def test_worst_case_context_stays_within_the_documented_bound():
    """README "Context bound": system + 6 x 1,000 history + question (500, ski-server's limit) +
    6 x 2,000 tool results + tool definitions, plus the model's own tool-call messages."""
    limits = ContextLimits()
    builder = ContextBuilder(limits)
    stored = [Message(role="user" if i % 2 == 0 else "assistant", content="x" * 5000) for i in range(20)]
    context = ("Request context (from the request, not from the user's text): skierID=100000 (the asking skier); "
               "friendID=100000 (the other skier to compare with); resortID=10; dayID=366 (the day the question "
               "is about).")
    state = builder.initial(stored, "y" * 500, context)
    tools = [{"type": "function", "function": {"name": f"t{i}", "parameters": {}}} for i in range(3)]
    model_parts = 0
    for r in range(3):                                   # 3 tool rounds x 2 calls = max_tool_calls (6)
        call_msg = ChatMessage(role="assistant", content=None,
                               tool_calls=[ToolCall(id=f"c{r}{k}", name="t0", arguments="{}") for k in range(2)])
        state.turn.append(call_msg)
        model_parts += builder.size([call_msg]) + 1
        for k in range(2):
            content = builder.tool_content({"rows": ["z" * 900] * 50})      # far above 2,000 chars
            assert len(content) <= limits.max_tool_result_chars
            state.turn.append(builder.tool_message(f"c{r}{k}", content))

    system_part = builder.size([state.system]) + 1
    history_part = limits.max_history_messages * (len("assistant: ") + limits.max_history_message_chars + 1)
    question_part = len("user: ") + 500 + 1
    tool_part = 6 * (len("tool: ") + limits.max_tool_result_chars + 1)
    tools_part = builder.size([], tools)
    bound = system_part + history_part + question_part + tool_part + tools_part + model_parts
    assert builder.size(state.all(), tools) <= bound
    assert history_part <= 6_072 and sum(len(m.content) for m in state.history) <= 6 * 1000
