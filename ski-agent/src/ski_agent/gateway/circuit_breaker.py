"""Circuit breaker around the LLM call, based on the failure RATE in a sliding window.

Why a rate and not "N failures in a row": under the graded slow-model setting (MOCK_LLM_TAIL_RATE=0.4) a call fails
about 40% of the time; 5 failures in a row happen with probability 0.4**5 = 1%, so a consecutive-count breaker would
almost never open.

    CLOSED    -- failure rate >= threshold over the last `window` outcomes (at least min_calls) --> OPEN
    OPEN      -- open_s passed --> HALF_OPEN, which lets exactly ONE probe call through
    HALF_OPEN -- probe ok --> CLOSED (window cleared);  probe fails --> OPEN again

One breaker per process, shared by all worker threads and by concierge and recap (same model, same verdict).
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Deque, Dict

log = logging.getLogger(__name__)

CLOSED, OPEN, HALF_OPEN = "closed", "open", "half_open"


@dataclass(frozen=True)
class BreakerConfig:
    window: int = 20
    min_calls: int = 10
    failure_rate: float = 0.5
    open_s: float = 5.0
    count_rate_limit: bool = False   # does a 429 count as a failure? An experiment knob (see README).


class CircuitBreaker:
    def __init__(self, cfg: BreakerConfig = BreakerConfig(), clock: Callable[[], float] = time.monotonic):
        self.cfg = cfg
        self._clock = clock
        self._lock = threading.Lock()
        self._outcomes: Deque[bool] = deque(maxlen=cfg.window)   # True = failure
        self._state = CLOSED
        self._opened_at = 0.0
        self._probe_in_flight = False
        self._transitions = 0
        self._rejected = 0

    @property
    def state(self) -> str:
        with self._lock:
            self._maybe_half_open()
            return self._state

    def allow(self) -> bool:
        """May a call go out now? Every allowed call must end with record_success, record_failure or release."""
        with self._lock:
            self._maybe_half_open()
            if self._state == CLOSED:
                return True
            if self._state == HALF_OPEN and not self._probe_in_flight:
                self._probe_in_flight = True
                return True
            self._rejected += 1
            return False

    def record_success(self) -> None:
        with self._lock:
            if self._state == HALF_OPEN:
                self._outcomes.clear()
                self._move(CLOSED)
                return
            if self._state == CLOSED:
                self._outcomes.append(False)
            # OPEN: a late answer of a call started before the breaker opened; ignore

    def record_failure(self) -> None:
        with self._lock:
            if self._state == HALF_OPEN:
                self._open()
                return
            if self._state == OPEN:
                return
            self._outcomes.append(True)
            n = len(self._outcomes)
            if n >= self.cfg.min_calls and sum(self._outcomes) / n >= self.cfg.failure_rate:
                self._open()

    def release(self) -> None:
        """The call ended with an outcome that does not count (e.g. a 429 when count_rate_limit is False).
        Frees the half-open probe slot so another call can probe."""
        with self._lock:
            if self._state == HALF_OPEN:
                self._probe_in_flight = False

    def snapshot(self) -> Dict[str, object]:
        """For metrics: sampled over time to draw the breaker-state graph."""
        with self._lock:
            self._maybe_half_open()
            n = len(self._outcomes)
            return {
                "state": self._state,
                "failure_rate": round(sum(self._outcomes) / n, 3) if n else 0.0,
                "calls_in_window": n,
                "transitions": self._transitions,
                "rejected": self._rejected,
            }

    # ---- internals, called with the lock held ----
    def _maybe_half_open(self) -> None:
        if self._state == OPEN and self._clock() - self._opened_at >= self.cfg.open_s:
            self._move(HALF_OPEN)

    def _open(self) -> None:
        self._opened_at = self._clock()
        self._move(OPEN)

    def _move(self, new: str) -> None:
        if new != self._state:
            log.info("circuit breaker %s -> %s", self._state, new)
            self._state = new
            self._transitions += 1
        self._probe_in_flight = False
