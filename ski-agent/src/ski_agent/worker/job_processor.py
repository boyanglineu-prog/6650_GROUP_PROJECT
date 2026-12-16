"""Processes one job message:

  1. parse          not a job                -> failed "bad_message" (if it has a jobId)
  2. begin          no row, or already done  -> skip
  3. SLA check      older than sla_s         -> failed "sla_expired_in_queue"
  4. run handler    by kind, within the time left; overrun or crash -> failed
  5. finish         write the row once; skip the rest if it was already finished
  6. after finish   a "done" row just written: the handler's optional after_finish (ask: conversation history)
  7. publish        the answer, if the job has a serverId

Returns RETRY when the database failed, ACK otherwise.
"""
from __future__ import annotations

import asyncio
import enum
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Mapping, Optional

from ski_agent.shared.deadline import AGENT_SLA_S, Deadline
from ski_agent.shared.job import Job, JobResult
from ski_agent.shared.job_handler import JobHandler
from ski_agent.worker.job_store import JobStore

log = logging.getLogger(__name__)

# (routing key, body) -> publish one answer message
Publish = Callable[[str, Dict[str, Any]], Awaitable[None]]

OVERRUN_GRACE_S = 1.0    # a handler is cut off at deadline + grace


class Verdict(enum.Enum):
    ACK = "ack"          # remove the message
    RETRY = "retry"      # requeue the message


@dataclass(frozen=True)
class Processed:
    """What happened to one message."""
    verdict: Verdict
    outcome: str                        # done | failed | duplicate | no_row | bad_message | db_error | not_json
    job: Optional[Job] = None
    result: Optional[JobResult] = None
    latency_s: float = 0.0              # time spent in this worker
    queue_wait_ms: Optional[int] = None  # job age when picked up


class JobProcessor:
    def __init__(self, store: JobStore, handlers: Mapping[str, JobHandler], sla_s: float = AGENT_SLA_S,
                 overrun_grace_s: float = OVERRUN_GRACE_S):
        self._store = store
        self._handlers = dict(handlers)
        self._sla_s = sla_s
        self._grace_s = overrun_grace_s

    async def process(self, body: bytes, publish: Publish) -> Processed:
        start = time.monotonic()
        try:
            raw = json.loads(body)
            if not isinstance(raw, dict):
                raise ValueError("not a JSON object")
        except ValueError:
            log.warning("dropping a message that is not a JSON object: %.200r", body)
            return Processed(Verdict.ACK, "not_json")

        try:
            job = Job.from_message(raw)
        except ValueError as e:
            return await self._bad_message(raw, e, publish)

        try:
            row = await self._store.begin(job.job_id)
        except Exception:
            log.exception("job %s: begin failed; requeueing", job.job_id)
            return Processed(Verdict.RETRY, "db_error", job)
        if row is None:
            log.warning("job %s: no concierge_job row; dropping the message", job.job_id)
            return Processed(Verdict.ACK, "no_row", job)
        if row.finished:
            log.info("job %s: already %s (redelivered); acking", job.job_id, row.status)
            return Processed(Verdict.ACK, "duplicate", job, queue_wait_ms=row.age_ms)

        left_s = self._sla_s - row.age_ms / 1000.0
        if left_s <= 0:
            result = JobResult(status="failed", error="sla_expired_in_queue")
        else:
            result = await self._run(job, Deadline.after(left_s))

        try:
            finished_now = await self._store.finish(job.job_id, result)
        except Exception:
            log.exception("job %s: finish failed; requeueing", job.job_id)
            return Processed(Verdict.RETRY, "db_error", job, result, time.monotonic() - start, row.age_ms)
        if not finished_now:
            log.info("job %s: finished by an earlier delivery; not publishing", job.job_id)
            return Processed(Verdict.ACK, "duplicate", job, result, time.monotonic() - start, row.age_ms)

        if result.status == "done":
            await self._after_finish(job, result)
        await self._publish(job, result, publish)
        return Processed(Verdict.ACK, result.status, job, result, time.monotonic() - start, row.age_ms)

    async def _after_finish(self, job: Job, result: JobResult) -> None:
        """Only after this delivery stored a "done" row; an error is logged, the row stays the result."""
        hook = getattr(self._handlers.get(job.kind), "after_finish", None)
        if hook is None:
            return
        try:
            await hook(job, result)
        except Exception:
            log.exception("job %s: after_finish failed (the row is written)", job.job_id)

    async def _run(self, job: Job, deadline: Deadline) -> JobResult:
        handler = self._handlers.get(job.kind)
        if handler is None:
            return JobResult(status="failed", error=f"unsupported_kind:{job.kind}")
        try:
            return await asyncio.wait_for(handler.handle(job, deadline), deadline.remaining() + self._grace_s)
        except asyncio.TimeoutError:
            log.error("job %s: %s handler overran its deadline", job.job_id, job.kind)
            return JobResult(status="failed", error="agent_timeout")
        except Exception:
            log.exception("job %s: %s handler crashed", job.job_id, job.kind)
            return JobResult(status="failed", error="internal_error")

    async def _bad_message(self, raw: Dict[str, Any], why: Exception, publish: Publish) -> Processed:
        """A message with a jobId but bad fields: close its row as failed."""
        job_id = raw.get("jobId")
        log.warning("bad job message (%s): %.200r", why, raw)
        if job_id is None:
            return Processed(Verdict.ACK, "bad_message")
        job = Job(job_id=str(job_id), kind=str(raw.get("kind") or "unknown"), skier_id=_int_or_zero(raw.get("skierID")),
                  server_id=raw.get("serverId"))
        result = JobResult(status="failed", error="bad_message")
        try:
            if await self._store.finish(job.job_id, result):
                await self._publish(job, result, publish)
        except Exception:
            log.exception("job %s: could not close the bad message's row; requeueing", job.job_id)
            return Processed(Verdict.RETRY, "db_error", job, result)
        return Processed(Verdict.ACK, "bad_message", job, result)

    @staticmethod
    async def _publish(job: Job, result: JobResult, publish: Publish) -> None:
        if not job.server_id:
            return
        try:
            await publish(job.server_id, result.to_message(job))
        except Exception:
            log.exception("job %s: publishing the answer failed (the row is written)", job.job_id)


def _int_or_zero(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0
