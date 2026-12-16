"""Concierge data contracts (jobs, module I/O, execution trace).

These are Concierge-internal models. They deliberately do NOT mirror the Java
Stats / Leaderboard response schemas, which have not been provided yet: tool
payloads are carried as an opaque ``data`` dict until those contracts exist.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------------ jobs


class ConciergeJob(BaseModel):
    """One user question = one job. The worker runs the whole agent loop for it."""

    job_id: str
    conversation_id: str
    question: str
    skier_id: str               # trusted context, never taken from the LLM
    resort_id: str | None = None
    # optional comparison scope, as the Java request sends it (Integer friendID 1..100000, Integer dayID
    # 1..366, both validated by ski-server); trusted context like skier_id, never taken from the LLM
    friend_id: int | None = None  # the other skier the question may compare with
    day_id: int | None = None     # the day the question is about
    submitted_at: datetime = Field(default_factory=_now)


class ToolCallRecord(BaseModel):
    """Trace entry for one LLM-requested tool call (not user-facing history)."""

    round: int
    call_id: str
    name: str
    status: Literal["ok", "cached", "rejected", "error"]
    latency_ms: float = 0.0
    error: str | None = None
    ignored_args: list[str] = Field(default_factory=list)  # untrusted args dropped


class ExecutionTrace(BaseModel):
    llm_rounds: int = 0
    llm_latency_ms: list[float] = Field(default_factory=list)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    prompt_tokens: int = 0      # summed from LLM usage, when reported
    completion_tokens: int = 0
    total_latency_ms: float = 0.0
    history_degraded: bool = False  # history store unreachable: job ran without past turns
    context_over_budget: bool = False  # context still above max_total_size after all trimming
    # set with status "degraded": the answer is the facts-only fallback (the model was unavailable, its reply
    # was empty, or an agent or context limit was reached)
    fallback_used: bool = False
    # the Gateway's reason (circuit_open, llm_timeout, ...), empty_llm_reply, or the limit reached:
    # max_rounds_exceeded, max_tool_calls_exceeded or context_over_budget
    fallback_reason: str | None = None


JobOutcome = Literal[
    "completed",
    "degraded",         # no model answer (model unavailable, empty reply, an agent or context limit);
                        # answer = facts-only fallback
    "max_rounds_exceeded",
    "max_tool_calls_exceeded",
    "context_over_budget",   # still above ContextLimits.max_total_size after trimming (the protected content or
                             # the latest round's tool traffic); nothing sent, no facts for a fallback
    "deadline_exceeded",
    "llm_error",
    "internal_error",   # unexpected Concierge-side failure; trace is still returned
]


class ConciergeJobResult(BaseModel):
    job_id: str
    conversation_id: str
    status: JobOutcome
    answer: str | None = None   # only set when status is "completed" or "degraded"
    error: str | None = None
    trace: ExecutionTrace = Field(default_factory=ExecutionTrace)


# ------------------------------------------------------------------ module I/O


class Message(BaseModel):
    """One user-facing conversation turn stored by Conversation History."""

    role: Literal["user", "assistant"]
    content: str
    created_at: datetime = Field(default_factory=_now)


class RetrievedDoc(BaseModel):
    """A resort-information snippet returned by Resort RAG."""

    doc_id: str
    title: str
    content: str
    score: float = 0.0
    source: str = "unknown"  # provenance, e.g. "synthetic-sample:resort_1.json"
    resort_id: int | None = None        # None: a global document
    document_type: str | None = None    # lift | trail | hours | general
    lift_id: int | None = None          # lift documents (always None for trails)
    lift_ids: list[int] = Field(default_factory=list)  # trail documents only: the lifts serving it
