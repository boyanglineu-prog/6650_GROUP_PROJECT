"""Job and JobResult: the shapes shared by the worker, the concierge and the recap.

Field names follow HANDSHAKE_AGENT.md. The queue message uses camelCase (skierID, jobId); Python uses snake_case and
from_message() / to_message() map between them, so the wire format never changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class Job:
    job_id: str
    kind: str                          # "ask" | "recap"
    skier_id: int
    friend_id: Optional[int] = None
    resort_id: Optional[int] = None
    day_id: Optional[int] = None
    question: Optional[str] = None
    server_id: Optional[str] = None    # routing key for concierge.results; None = do not notify
    conversation_id: Optional[str] = None  # sent by ski-server with every "ask" job (a UUID); absent for "recap"
    created_ms: Optional[int] = None   # not sent by ski-server yet (the worker can read it from concierge_job)

    @staticmethod
    def from_message(body: Dict[str, Any]) -> "Job":
        """Build a Job from the queue JSON. Raises ValueError for a message that cannot be a job."""
        try:
            return Job(
                job_id=str(body["jobId"]),
                kind=str(body["kind"]),
                skier_id=int(body["skierID"]),
                friend_id=_opt_int(body.get("friendID")),
                resort_id=_opt_int(body.get("resortID")),
                day_id=_opt_int(body.get("dayID")),
                question=body.get("question"),
                server_id=body.get("serverId"),
                conversation_id=body.get("conversationId"),
                created_ms=_opt_int(body.get("createdMs")),
            )
        except (KeyError, TypeError, ValueError) as e:
            raise ValueError(f"bad job message: {e!r}") from e


@dataclass
class UsageMeter:
    """Counters of one job, filled by ResilientLlmClient. One meter per job, never shared between jobs."""
    llm_calls: int = 0        # model calls that returned a completion (billed)
    retries: int = 0          # extra attempts after a failed one
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


@dataclass
class JobResult:
    status: str                              # "done" (any readable answer, also degraded) | "failed" (no answer)
    answer: Optional[str] = None
    degraded: bool = False
    fallback_reason: Optional[str] = None    # "circuit_open" | "llm_timeout" | "rate_limited" | "llm_error" | "deadline"
    error: Optional[str] = None              # only when failed
    usage: UsageMeter = field(default_factory=UsageMeter)

    def to_message(self, job: Job) -> Dict[str, Any]:
        """The body sent to concierge.results (handshake section 5)."""
        return {
            "jobId": job.job_id, "kind": job.kind, "skierID": job.skier_id,
            "status": self.status, "answer": self.answer, "degraded": self.degraded,
            "fallbackReason": self.fallback_reason, "error": self.error,
            "llmCalls": self.usage.llm_calls, "retries": self.usage.retries,
            "tokensIn": self.usage.tokens_in, "tokensOut": self.usage.tokens_out,
            "costUsd": round(self.usage.cost_usd, 6),
        }


def _opt_int(v: Any) -> Optional[int]:
    return None if v is None else int(v)
