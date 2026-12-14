"""Concierge HTTP API: submit a question as a job, then stream its events (SSE).

  POST /concierge/jobs               -> 202 {job_id, conversation_id}
  GET  /concierge/jobs/{id}/events   -> text/event-stream: queued, running,
                                        progress*, then result | error (closes)
  GET  /concierge/jobs/{id}          -> optional status/result lookup

The API never calls the orchestrator or the LLM. Jobs go through the shared
queue (JobQueue); their events come from the shared per-job event log
(JobEventBus). Both are integration points: 503 until they are wired.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterable

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.api.job_events import JobEventBus
from app.api.job_queue import JobQueue
from app.models.schemas import ConciergeJob, ConciergeRequest, JobAccepted, JobStatus

router = APIRouter()

QUEUE_PENDING = "queue integration pending"
EVENTS_PENDING = "event stream integration pending"


def get_job_queue(request: Request) -> JobQueue:
    queue = request.app.state.job_queue
    if queue is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=QUEUE_PENDING)
    return queue


def get_job_events(request: Request) -> JobEventBus:
    events = request.app.state.job_events
    if events is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=EVENTS_PENDING)
    return events


async def get_existing_job(job_id: str, queue: JobQueue = Depends(get_job_queue)) -> JobStatus:
    """404 for unknown ids. Runs before any streaming starts."""
    job_status = await queue.get_status(job_id)
    if job_status is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="unknown job id")
    return job_status


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/concierge/jobs", status_code=status.HTTP_202_ACCEPTED, response_model=JobAccepted)
async def submit_question(
    body: ConciergeRequest,
    queue: JobQueue = Depends(get_job_queue),
    events: JobEventBus = Depends(get_job_events),
) -> JobAccepted:
    job = ConciergeJob(
        job_id=body.request_id,
        conversation_id=body.conversation_id or uuid.uuid4().hex,
        question=body.question,
        skier_id=body.skier_id,
        resort_id=body.resort_id,
    )
    # Publish "queued" BEFORE enqueueing, so it always precedes the worker's
    # "running" in the job's event log.
    await events.publish(job.job_id, "queued", {
        "job_id": job.job_id, "conversation_id": job.conversation_id})
    await queue.enqueue(job)
    return JobAccepted(job_id=job.job_id, conversation_id=job.conversation_id)


@router.get("/concierge/jobs/{job_id}/events", response_class=EventSourceResponse)
async def stream_job_events(
    job_id: str,
    _job: JobStatus = Depends(get_existing_job),
    events: JobEventBus = Depends(get_job_events),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> AsyncIterable[ServerSentEvent]:
    """Replay the job's events after Last-Event-ID (all, on first connect), then
    stream live ones. Closes after the terminal event.

    Idle heartbeats (": ping" comments) and stopping on client disconnect come
    from FastAPI's EventSourceResponse. A disconnect only ends this subscription;
    the job keeps running on its worker.
    """
    async for event in events.subscribe(job_id, after_id=last_event_id):
        yield ServerSentEvent(id=event.id, event=event.type, data=event.data)
        if event.terminal:
            return


@router.get("/concierge/jobs/{job_id}", response_model=JobStatus)
async def get_job(job_status: JobStatus = Depends(get_existing_job)) -> JobStatus:
    """Optional lookup. Normal result delivery is the SSE stream above."""
    return job_status
