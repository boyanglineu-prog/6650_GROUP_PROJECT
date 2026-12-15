"""Concierge job handler: what the SHARED worker calls for one Concierge job.

This is not a worker (no polling, no queue, no retries, no job storage). It
wraps ``ConciergeOrchestrator.run`` with the job's lifecycle events, so every
API instance can stream them over SSE:

    "running" -> "progress"* (one per tool round) -> "result" | "error"

The job runs independently of any SSE connection, so a client disconnecting
cannot cancel it. Event-publish failures are logged and never fail the job.
The final result is still returned to the worker for its job store, where
GET /concierge/jobs/{id} can read it.
"""

from __future__ import annotations

import logging
from typing import Any

from app.agent.orchestrator import ConciergeOrchestrator
from app.api.job_events import EventType, JobEventBus
from app.models.schemas import ConciergeJob, ConciergeJobResult

log = logging.getLogger(__name__)


async def _publish(events: JobEventBus, job_id: str, type: EventType, data: dict[str, Any]) -> None:
    try:
        await events.publish(job_id, type, data)
    except Exception:  # streaming is best-effort; the job and its result are not
        log.exception("failed to publish %s event for job %s", type, job_id)


async def run_concierge_job(
    job: ConciergeJob, orchestrator: ConciergeOrchestrator, events: JobEventBus
) -> ConciergeJobResult:
    await _publish(events, job.job_id, "running", {"job_id": job.job_id})

    async def on_progress(data: dict[str, Any]) -> None:
        await _publish(events, job.job_id, "progress", data)

    try:
        result = await orchestrator.run(job, progress=on_progress)
    except Exception as exc:  # run() is designed not to raise; never leave a stream hanging
        await _publish(events, job.job_id, "error", {
            "job_id": job.job_id, "status": "internal_error",
            "error": f"{type(exc).__name__}: {exc}"})
        raise

    terminal: EventType = "result" if result.status == "completed" else "error"
    await _publish(events, job.job_id, terminal, result.model_dump(mode="json"))
    return result
