"""Updates the concierge_job row that ski-server inserted.

    begin(job_id)           queued -> running; returns the status found and the job's age
    finish(job_id, result)  queued/running -> done/failed; True only for the call that changed the row

Timestamps come from the database clock. Database errors are raised.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from psycopg_pool import AsyncConnectionPool

from ski_agent.shared.job import JobResult

_NOW_MS = "(EXTRACT(EPOCH FROM clock_timestamp()) * 1000)::bigint"

_BEGIN = (f"UPDATE concierge_job SET status = 'running', started_ms = {_NOW_MS} "
          f"WHERE job_id = %s AND status = 'queued' RETURNING {_NOW_MS} - created_ms")

_PEEK = f"SELECT status, {_NOW_MS} - created_ms FROM concierge_job WHERE job_id = %s"

_FINISH = (f"UPDATE concierge_job SET status = %s, answer = %s, degraded = %s, fallback_reason = %s, error = %s, "
           f"llm_calls = %s, retries = %s, tokens_in = %s, tokens_out = %s, cost_usd = %s, finished_ms = {_NOW_MS} "
           f"WHERE job_id = %s AND status IN ('queued', 'running')")

FINISHED = ("done", "failed")


@dataclass(frozen=True)
class JobRow:
    status: str     # status before begin(): queued | running | done | failed
    age_ms: int     # now - created_ms, on the database clock

    @property
    def finished(self) -> bool:
        """Already done or failed."""
        return self.status in FINISHED


class JobStore:
    def __init__(self, pool: AsyncConnectionPool):
        self._pool = pool

    @staticmethod
    async def open(conninfo: str, max_size: int = 8, timeout_s: float = 5.0,
                   statement_timeout_ms: int = 3000) -> "JobStore":
        """conninfo like "host=10.0.1.9 dbname=ski user=... password=...". Statements and pool waits time out."""
        pool = AsyncConnectionPool(conninfo, min_size=1, max_size=max_size, timeout=timeout_s, open=False,
                                   kwargs={"autocommit": True,
                                           "options": f"-c statement_timeout={int(statement_timeout_ms)}"})
        await pool.open(wait=True, timeout=timeout_s)
        return JobStore(pool)

    @staticmethod
    async def from_env() -> "JobStore":
        return await JobStore.open(os.environ["AGENT_DB_DSN"],
                                   max_size=int(os.environ.get("AGENT_DB_POOL_SIZE", "8")))

    async def check_table(self) -> None:
        """Raise if concierge_job does not exist."""
        async with self._pool.connection() as conn:
            row = await (await conn.execute("SELECT to_regclass('concierge_job')")).fetchone()
        if row[0] is None:
            raise RuntimeError("table concierge_job not found: start ski-server first, it creates the table")

    async def begin(self, job_id: str) -> Optional[JobRow]:
        """Mark the job running. None when there is no row."""
        async with self._pool.connection() as conn:
            row = await (await conn.execute(_BEGIN, (job_id,))).fetchone()
            if row is not None:
                return JobRow("queued", int(row[0]))
            row = await (await conn.execute(_PEEK, (job_id,))).fetchone()   # not queued
        return None if row is None else JobRow(row[0], int(row[1]))

    async def finish(self, job_id: str, result: JobResult) -> bool:
        """Write the final row. False if the job was already finished."""
        u = result.usage
        async with self._pool.connection() as conn:
            cur = await conn.execute(_FINISH, (result.status, result.answer, result.degraded, result.fallback_reason,
                                               result.error, u.llm_calls, u.retries, u.tokens_in, u.tokens_out,
                                               round(u.cost_usd, 6), job_id))
            return cur.rowcount == 1

    async def close(self) -> None:
        await self._pool.close()
