"""Metrics files of one worker process, one JSON object per line:

  jobs-<worker>.jsonl      one line per processed message (JobLog)
  samples-<worker>.jsonl   one line every few seconds: queue depth, jobs in flight, breaker state (Sampler)

Lines are written by a background thread, so a slow disk never blocks the event loop.
"""
from __future__ import annotations

import asyncio
import json
import logging
import logging.handlers
import os
import queue
import socket
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from ski_agent.worker.job_processor import Processed

log = logging.getLogger(__name__)


def worker_id() -> str:
    return f"{socket.gethostname()}-{os.getpid()}"


class MetricsFiles:
    """The two files of this process. close() writes out every queued line."""

    def __init__(self, directory: str, worker: Optional[str] = None):
        self.worker = worker or worker_id()
        Path(directory).mkdir(parents=True, exist_ok=True)
        self.jobs_path = Path(directory) / f"jobs-{self.worker}.jsonl"
        self.samples_path = Path(directory) / f"samples-{self.worker}.jsonl"
        self._queue: "queue.Queue[logging.LogRecord]" = queue.Queue()
        self._handlers: List[logging.Handler] = []
        self.jobs = self._logger("jobs", self.jobs_path)
        self.samples = self._logger("samples", self.samples_path)
        self._listener = logging.handlers.QueueListener(self._queue, _ByLogger(self._handlers),
                                                        respect_handler_level=False)
        self._listener.start()

    def _logger(self, name: str, path: Path) -> logging.Logger:
        logger = logging.getLogger(f"ski_agent.metrics.{name}.{id(self)}")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logger.handlers = [logging.handlers.QueueHandler(self._queue)]
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(message)s"))
        handler.set_name(logger.name)
        self._handlers.append(handler)
        return logger

    def close(self) -> None:
        self._listener.stop()
        for h in self._handlers:
            h.close()


class _ByLogger(logging.Handler):
    """Sends each record to the file of the logger that made it."""

    def __init__(self, handlers: List[logging.Handler]):
        super().__init__()
        self._handlers = handlers

    def handle(self, record: logging.LogRecord) -> bool:
        for h in self._handlers:
            if h.get_name() == record.name:
                h.handle(record)
        return True


def _line(logger: logging.Logger, row: Dict[str, Any]) -> None:
    logger.info(json.dumps(row, separators=(",", ":")))


class JobLog:
    """One line per processed message."""

    def __init__(self, files: MetricsFiles, clock: Callable[[], float] = time.time):
        self._files = files
        self._clock = clock

    def record(self, p: Processed) -> None:
        r, job = p.result, p.job
        _line(self._files.jobs, {
            "ts": round(self._clock(), 3),                 # when the job finished here
            "worker": self._files.worker,
            "job": job.job_id if job else None,
            "kind": job.kind if job else None,
            "outcome": p.outcome,                          # done | failed | duplicate | no_row | bad_message | ...
            "degraded": bool(r and r.degraded),
            "reason": (r.fallback_reason or r.error) if r else None,
            "queue_wait_ms": p.queue_wait_ms,
            "run_ms": round(p.latency_s * 1000, 1),
            "llm_calls": r.usage.llm_calls if r else 0,
            "retries": r.usage.retries if r else 0,
            "tokens_in": r.usage.tokens_in if r else 0,
            "tokens_out": r.usage.tokens_out if r else 0,
            "cost_usd": round(r.usage.cost_usd, 8) if r else 0.0,
        })


class Sampler:
    """Every interval_s: queue depth, jobs in flight, and the model gateway's breaker and counters."""

    def __init__(self, files: MetricsFiles, queue_depth: Callable[[], Awaitable[Optional[int]]],
                 in_flight: Callable[[], int], llm_stats: Callable[[], Dict[str, Any]], prefetch: int,
                 interval_s: float = 2.0, clock: Callable[[], float] = time.time):
        self._files = files
        self._queue_depth = queue_depth
        self._in_flight = in_flight
        self._llm_stats = llm_stats
        self._prefetch = prefetch
        self._interval_s = interval_s
        self._clock = clock

    async def sample(self) -> None:
        try:
            depth = await self._queue_depth()
        except Exception as e:
            log.warning("queue depth unavailable: %s", type(e).__name__)
            depth = None
        stats = self._llm_stats()
        breaker = stats.get("breaker", {})
        _line(self._files.samples, {
            "ts": round(self._clock(), 3),
            "worker": self._files.worker,
            "queue_depth": depth,                          # messages waiting, not yet delivered to any worker
            "in_flight": self._in_flight(),
            "prefetch": self._prefetch,
            "breaker": breaker.get("state"),
            "breaker_failure_rate": breaker.get("failure_rate"),
            "breaker_rejected": breaker.get("rejected"),   # calls refused while open, since start
            "llm_attempts": stats.get("attempts", {}),     # attempt outcomes since start
            "llm_give_ups": stats.get("give_ups", {}),     # give-up reasons since start
        })

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            await self.sample()
            try:
                await asyncio.wait_for(stop.wait(), self._interval_s)
            except asyncio.TimeoutError:
                pass
        await self.sample()
