"""Retry with exponential backoff; honour Retry-After. Shared by the LLM client and the ski-server client.

Assignment: "Retry with exponential backoff on transient failures (500s); respect Retry-After on 429s."
The mock LLM sends Retry-After: 1 on every 429 and nothing on 500. ski-server sends Retry-After on 429 and 503.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from ski_agent.contracts.errors import TransientError


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3          # first try + 2 retries
    base_delay_s: float = 0.2
    max_delay_s: float = 2.0
    jitter: float = 0.5            # +-50%, so many workers do not retry in lockstep
    rng: random.Random = field(default_factory=random.Random, compare=False, repr=False)

    def delay_for(self, attempt: int, error: TransientError) -> float:
        """Seconds to wait after failed attempt number `attempt` (counted from 1)."""
        if error.retry_after_s is not None:
            return max(0.0, float(error.retry_after_s))      # the server told us: no jitter, no shortening
        d = min(self.max_delay_s, self.base_delay_s * (2 ** (attempt - 1)))
        if self.jitter:
            d *= 1.0 + self.rng.uniform(-self.jitter, self.jitter)
        return max(0.0, d)

    def should_retry(self, attempt: int, error: TransientError, remaining_s: float) -> Optional[float]:
        """The delay to sleep before the next attempt, or None to give up.
        Gives up when the attempts are used, or when the wait would reach the job deadline (that only wastes a worker)."""
        if attempt >= self.max_attempts:
            return None
        d = self.delay_for(attempt, error)
        if d >= remaining_s:
            return None
        return d
