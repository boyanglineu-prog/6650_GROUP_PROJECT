"""INTEGRATION POINT: what the Concierge API needs from the shared Queue/Worker.

This is NOT a queue implementation. The queue, workers, job storage, retries
and de-duplication belong to another teammate. When that infrastructure exists,
a thin adapter implements this Protocol on top of it, and the shared worker
calls ``ConciergeOrchestrator.run(job)`` once per job.
"""

from __future__ import annotations

from typing import Protocol

from app.models.schemas import ConciergeJob, JobStatus


class JobQueue(Protocol):
    async def enqueue(self, job: ConciergeJob) -> None:
        ...

    async def get_status(self, job_id: str) -> JobStatus | None:
        """None if the job id is unknown."""
        ...
