"""INTEGRATION POINT: per-job event stream between workers and API instances.

This is NOT an event broker. The shared Queue/Worker teammate owns the backing
infrastructure (e.g. a per-job Redis Stream). This module states the minimum
contract the Concierge needs from it, plus the event model.

Contract required from the shared implementation:

1. Shared, not process-local. An event published by a worker on any host is
   visible to ``subscribe`` on every API instance, so no sticky sessions are
   needed.
2. Ordered per job. Each event gets an opaque string ``id`` from the store,
   increasing within a job (a Redis Stream entry id fits).
3. Replay. ``subscribe(job_id, after_id)`` first yields every retained event
   after ``after_id`` (all events if ``None`` or unrecognised), then continues
   with live events, with no gap between replay and live. Events are retained
   for some time after the job's terminal event.
   This one rule covers both SSE reconnects (``Last-Event-ID``) and a client
   that subscribes after the job already started or finished.
4. Subscriptions are cheap and independent. Closing one (the SSE client went
   away) affects nothing else, and in particular never the job itself.

Event flow:
  API    -> "queued" (before enqueue)
  worker -> "running" -> "progress"* -> exactly one "result" | "error"
             (see app/agent/job_runner.py)
"""

from __future__ import annotations

from typing import Any, AsyncIterator, Literal, Protocol

from pydantic import BaseModel, Field

EventType = Literal["queued", "running", "progress", "result", "error"]
TERMINAL_EVENTS: frozenset[str] = frozenset({"result", "error"})


class JobEvent(BaseModel):
    id: str                     # assigned by the shared store; used as SSE id
    job_id: str
    type: EventType
    data: dict[str, Any] = Field(default_factory=dict)

    @property
    def terminal(self) -> bool:
        return self.type in TERMINAL_EVENTS


class JobEventBus(Protocol):
    async def publish(self, job_id: str, type: EventType, data: dict[str, Any]) -> None:
        """Append one event to the job's log (worker side; API for "queued")."""
        ...

    def subscribe(self, job_id: str, after_id: str | None = None) -> AsyncIterator[JobEvent]:
        """Replay events after ``after_id``, then stream live ones (API side).

        The iterator does not end by itself; the caller stops after a terminal
        event or when the client disconnects.
        """
        ...
