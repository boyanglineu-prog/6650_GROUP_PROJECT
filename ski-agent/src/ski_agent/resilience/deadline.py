"""The time budget of one job, passed down to every LLM and tool call.

Time chain (DESIGN_AND_OPTIMIZATIONS.md 5.4): one model call ~3 s < agent 12 s < server wait 15 s.
Every call uses timeout = min(its own cap, what is left), so no call can outlive the job.
"""
from __future__ import annotations

import time
from typing import Optional

AGENT_SLA_S = 12.0


class Deadline:
    def __init__(self, expires_at_monotonic: float):
        self._expires_at = expires_at_monotonic

    @staticmethod
    def after(seconds: float) -> "Deadline":
        return Deadline(time.monotonic() + seconds)

    @staticmethod
    def from_created_ms(created_ms: Optional[int], sla_s: float = AGENT_SLA_S) -> "Deadline":
        """Budget counted from when the server accepted the job, so the time it waited in the queue counts too.
        created_ms is wall-clock epoch ms (from another machine); it is converted once to a monotonic expiry."""
        if created_ms is None:
            return Deadline.after(sla_s)
        left = created_ms / 1000.0 + sla_s - time.time()
        return Deadline(time.monotonic() + left)

    def remaining(self) -> float:
        return max(0.0, self._expires_at - time.monotonic())

    def expired(self) -> bool:
        return self.remaining() <= 0.0

    def cap(self, per_call_timeout_s: float) -> float:
        """Timeout for the next call: never longer than what is left."""
        return min(per_call_timeout_s, self.remaining())
