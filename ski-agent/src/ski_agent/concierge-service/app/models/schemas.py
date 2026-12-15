"""Concierge data contracts (API, jobs, module I/O, execution trace).

These are Concierge-internal models. They deliberately do NOT mirror the Java
Stats / Leaderboard response schemas, which have not been provided yet: tool
payloads are carried as an opaque ``data`` dict until those contracts exist.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


def _new_id() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------- API in


class ConciergeRequest(BaseModel):
    """A skier's question to the Concierge."""

    question: str = Field(min_length=1, max_length=2000)
    # ASSUMPTION: authentication happens upstream; the skier_id in the request is
    # treated as trusted and is the ONLY source of skier identity for tools.
    skier_id: str = Field(min_length=1)
    resort_id: str | None = None
    # Omit to start a new conversation; reuse to continue one (multi-turn).
    conversation_id: str | None = None
    # Becomes the job id. Lets the queue de-duplicate resubmissions (queue-side).
    request_id: str = Field(default_factory=_new_id)


# ------------------------------------------------------------------------ jobs


class ConciergeJob(BaseModel):
    """One user question = one job. The worker runs the whole agent loop for it."""

    job_id: str
    conversation_id: str
    question: str
    skier_id: str               # trusted context, never taken from the LLM
    resort_id: str | None = None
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
    history_saved: bool = False  # user-facing history is written only on "completed"
    history_degraded: bool = False  # history store unreachable: job ran without past turns
    context_over_budget: bool = False  # context still above max_total_size after all trimming


JobOutcome = Literal[
    "completed",
    "max_rounds_exceeded",
    "max_tool_calls_exceeded",
    "deadline_exceeded",
    "llm_error",
    "internal_error",   # unexpected Concierge-side failure; trace is still returned
]


class ConciergeJobResult(BaseModel):
    job_id: str
    conversation_id: str
    status: JobOutcome
    answer: str | None = None   # only set when status == "completed"
    error: str | None = None
    trace: ExecutionTrace = Field(default_factory=ExecutionTrace)


# -------------------------------------------------------------------- API out


class JobAccepted(BaseModel):
    job_id: str
    conversation_id: str
    state: Literal["queued"] = "queued"


class JobStatus(BaseModel):
    job_id: str
    state: Literal["queued", "running", "finished"]
    result: ConciergeJobResult | None = None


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
