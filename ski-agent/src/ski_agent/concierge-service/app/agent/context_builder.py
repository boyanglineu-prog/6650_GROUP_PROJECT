"""Concierge Context Builder: initial messages + per-round budget enforcement.

Limits are configuration (``ContextLimits``). Size is measured by an injectable
``size_fn`` (character count by default); a token counter from the shared LLM
infrastructure can be substituted later without changing callers. The overall
budget (``max_total_size``) is 32,000 characters by default (None = off); the other
limits always apply. Before anything enters the context: each loaded history message is
cut to ``max_history_message_chars`` (1,000; the stored history is not changed), the
question to ``max_question_chars`` (2,000), the model's text in a tool-call round to
``max_assistant_message_chars`` (1,000), and a tool call whose arguments exceed
``max_tool_call_args_chars`` (1,000) keeps its id but gets ``ARGS_OMITTED`` as arguments
(the orchestrator does not run it). When ``fit`` cannot reach the budget,
``over_budget`` is set and the orchestrator does not send the request.

History is handled in whole turns (a user question with its answer): an answer
is never kept without its question.

``fit`` runs before EVERY LLM round, because tool results accumulate. The size
it measures includes the tool definitions sent with the request. When
``max_total_size`` is exceeded it trims, in order:
  1. the oldest conversation-history turns;
  2. tool results from earlier rounds (content replaced by a short marker, so
     every tool_call keeps its matching tool message).
The system prompt, the current question, assistant tool-call messages and the
latest round's tool results are never trimmed. If the context is still over
budget after that, ``AgentMessages.over_budget`` is set (the orchestrator
records it in the trace) and the messages are sent anyway.

Tool results are bounded structurally (``tool_content``): long strings and
lists are shortened BEFORE serialization, so the LLM always gets valid JSON.

The job's trusted ids (skier, optional friend, resort and day) are added to the
system prompt by ``job_context`` so the model can pass them to the tools; the
tools still check them against the job, whatever the model sends.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from app.agent.llm import ChatMessage, ToolCall
from app.models.schemas import ConciergeJob, Message

DEFAULT_SYSTEM_INSTRUCTIONS = (
    "You are the SkiTrak Concierge. Answer the skier's question about their skiing "
    "activity and the resort. Use the provided tools when you need the skier's stats, "
    "the leaderboard, or resort information. Base answers only on conversation history "
    "and tool results; if information is missing, say so instead of guessing."
)
TRIMMED_MARKER = '{"omitted": "tool result trimmed to fit context budget"}'
_MINIMAL_TRUNCATED = '{"truncated": true}'
MIN_TOOL_RESULT_CHARS = len(_MINIMAL_TRUNCATED)  # 19: below this no valid JSON result fits
HISTORY_TRUNCATED_MARKER = " ...[truncated]"     # ends a shortened history message (counted in the limit)
TRUNCATED_MARKER = HISTORY_TRUNCATED_MARKER        # the same marker for every shortened text
ARGS_OMITTED = '{"omitted": "arguments too long"}'  # valid JSON put in place of oversized tool-call arguments



def job_context(job: ConciergeJob) -> str:
    """The job's ids as a system-prompt line; fields the request did not send are left out."""
    parts = [f"skierID={job.skier_id} (the asking skier)"]
    if job.friend_id is not None:
        parts.append(f"friendID={job.friend_id} (the other skier to compare with)")
    if job.resort_id is not None:
        parts.append(f"resortID={job.resort_id}")
    if job.day_id is not None:
        parts.append(f"dayID={job.day_id} (the day the question is about)")
    return "Request context (from the request, not from the user's text): " + "; ".join(parts) + "."


# (max items per list/dict, max chars per string), tried in order until the result fits
_SHRINK_STEPS = ((20, 500), (10, 200), (5, 80), (2, 30))


@dataclass(frozen=True)
class ContextLimits:
    max_history_messages: int = 6       # most recent user/assistant messages loaded (whole turns)
    max_documents: int = 3              # cap on RAG top_k per search
    max_tool_result_chars: int = 2000   # per tool result, as serialized JSON
    max_history_message_chars: int | None = 1000  # per loaded history message, marker included; None = off
    max_question_chars: int | None = 2000          # the current question (ski-server already allows <= 500)
    max_assistant_message_chars: int | None = 1000  # the model's text in a tool-call round
    max_tool_call_args_chars: int | None = 1000    # one tool call's arguments; longer -> rejected, not run
    max_total_size: int | None = 32_000  # whole request (messages + tool definitions) in size_fn units; None = off

    def __post_init__(self) -> None:
        if self.max_tool_result_chars < MIN_TOOL_RESULT_CHARS:
            raise ValueError(f"max_tool_result_chars must be >= {MIN_TOOL_RESULT_CHARS} "
                             f"(the shortest valid truncated result)")
        for name in ("max_history_message_chars", "max_question_chars", "max_assistant_message_chars"):
            value = getattr(self, name)
            if value is not None and value <= len(TRUNCATED_MARKER):
                raise ValueError(f"{name} must be > {len(TRUNCATED_MARKER)} (the truncation marker) or None")
        if self.max_tool_call_args_chars is not None and self.max_tool_call_args_chars < len(ARGS_OMITTED):
            raise ValueError(f"max_tool_call_args_chars must be >= {len(ARGS_OMITTED)} (the placeholder) or None")


@dataclass
class AgentMessages:
    """The loop's message state, split so trimming knows what each part is."""

    system: ChatMessage
    history: list[ChatMessage]
    turn: list[ChatMessage] = field(default_factory=list)  # question + this job's tool traffic
    over_budget: bool = False  # set by fit() when trimming could not reach the budget

    def all(self) -> list[ChatMessage]:
        return [self.system, *self.history, *self.turn]


def _clip(text: str, limit: int | None) -> str:
    """At most ``limit`` characters, ending with ``TRUNCATED_MARKER`` when shortened; None = unchanged."""
    if limit is None or len(text) <= limit:
        return text
    return text[:limit - len(TRUNCATED_MARKER)].rstrip() + TRUNCATED_MARKER


def _drop_leading_answers(history: list[ChatMessage]) -> None:
    while history and history[0].role != "user":
        history.pop(0)


def _drop_oldest_turn(history: list[ChatMessage]) -> None:
    history.pop(0)                  # the oldest question ...
    _drop_leading_answers(history)  # ... and its answer


def _shrink(value: Any, max_items: int, max_chars: int) -> Any:
    if isinstance(value, str):
        return value if len(value) <= max_chars else value[:max_chars] + "...[truncated]"
    if isinstance(value, dict):
        items = list(value.items())
        out = {str(k): _shrink(v, max_items, max_chars) for k, v in items[:max_items]}
        if len(items) > max_items:
            out["_truncated_keys"] = len(items) - max_items
        return out
    if isinstance(value, (list, tuple)):
        out = [_shrink(v, max_items, max_chars) for v in value[:max_items]]
        if len(value) > max_items:
            out.append(f"...[{len(value) - max_items} more items]")
        return out
    return value


class ContextBuilder:
    def __init__(
        self,
        limits: ContextLimits | None = None,
        system_instructions: str = DEFAULT_SYSTEM_INSTRUCTIONS,
        size_fn: Callable[[str], int] = len,
    ) -> None:
        self.limits = limits or ContextLimits()
        self.system_instructions = system_instructions
        self.size_fn = size_fn

    def initial(self, history: list[Message], question: str, context: str | None = None) -> AgentMessages:
        """``context`` (e.g. ``job_context(job)``) is appended to the system prompt, which is never trimmed."""
        n = self.limits.max_history_messages
        recent = [ChatMessage(role=m.role, content=self._history_text(m.content))
                  for m in (history[-n:] if n > 0 else [])]
        _drop_leading_answers(recent)  # a cut that starts mid-turn drops the orphan answer
        return AgentMessages(
            system=ChatMessage(role="system", content=self.system_instructions if context is None
                               else f"{self.system_instructions}\n\n{context}"),
            history=recent,
            turn=[ChatMessage(role="user", content=_clip(question, self.limits.max_question_chars))],
        )

    def _history_text(self, text: str) -> str:
        """A past message as sent to the LLM: at most ``max_history_message_chars`` (stored text unchanged)."""
        return _clip(text, self.limits.max_history_message_chars)

    def assistant_message(self, content: str | None, tool_calls: list[ToolCall]) -> tuple[ChatMessage, list[bool]]:
        """The model's tool-call message as kept in the context, and per call whether it was too long to run.

        Text over ``max_assistant_message_chars`` is cut. Arguments over ``max_tool_call_args_chars`` are replaced
        by ``ARGS_OMITTED`` (valid JSON); the call keeps its id and name, so it still gets its one tool result.
        Calls within the limits are kept exactly as the model sent them.
        """
        limit = self.limits.max_tool_call_args_chars
        oversized = [limit is not None and len(c.arguments) > limit for c in tool_calls]
        calls = [c.model_copy(update={"arguments": ARGS_OMITTED}) if big else c
                 for c, big in zip(tool_calls, oversized)]
        text = None if content is None else _clip(content, self.limits.max_assistant_message_chars)
        return ChatMessage(role="assistant", content=text, tool_calls=calls), oversized

    def tool_content(self, result: Any) -> str:
        """Serialize a tool result (or error) to JSON of at most ``max_tool_result_chars``.

        Shortens strings and lists before serializing, so the output always parses.
        Raises if ``result`` cannot be serialized at all (the orchestrator reports it).
        """
        limit = self.limits.max_tool_result_chars
        text = json.dumps(result, default=str, ensure_ascii=False)
        if len(text) <= limit:
            return text
        for max_items, max_chars in _SHRINK_STEPS:
            short = json.dumps({"truncated": True, "result": _shrink(result, max_items, max_chars)},
                               default=str, ensure_ascii=False)
            if len(short) <= limit:
                return short
        keep = limit
        while keep > 0:  # last resort: a prefix of the JSON text, as a JSON string
            short = json.dumps({"truncated": True, "preview": text[:keep]}, ensure_ascii=False)
            if len(short) <= limit:
                return short
            keep //= 2
        return _MINIMAL_TRUNCATED

    def tool_message(self, call_id: str, content: str) -> ChatMessage:
        """``content`` comes from ``tool_content`` (already bounded, valid JSON)."""
        return ChatMessage(role="tool", tool_call_id=call_id, content=content)

    def size(self, messages: list[ChatMessage], tools: list[dict[str, Any]] | None = None) -> int:
        parts = []
        for m in messages:
            parts.append(f"{m.role}: {m.content or ''}")
            parts.extend(f"call {c.name} {c.arguments}" for c in m.tool_calls)
        if tools:
            parts.append(json.dumps(tools, separators=(",", ":")))
        return self.size_fn("\n".join(parts))

    def fit(self, state: AgentMessages, tools: list[dict[str, Any]] | None = None) -> list[ChatMessage]:
        """Trim ``state`` in place to the budget; return the messages to send.

        ``tools`` (the definitions sent with the request) count toward the budget.
        """
        budget = self.limits.max_total_size
        if budget is None:
            return state.all()

        def over() -> bool:
            return self.size(state.all(), tools) > budget

        while over() and state.history:
            _drop_oldest_turn(state.history)
        if over():
            last_call = max((i for i, m in enumerate(state.turn) if m.tool_calls), default=-1)
            for i, m in enumerate(state.turn[:last_call]):
                if m.role == "tool" and m.content != TRIMMED_MARKER:
                    state.turn[i] = m.model_copy(update={"content": TRIMMED_MARKER})
                    if not over():
                        break
        state.over_budget = over()
        return state.all()
