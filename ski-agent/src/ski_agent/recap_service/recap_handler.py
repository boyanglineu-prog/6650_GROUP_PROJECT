"""The end-of-day recap agent (kind = "recap"). Implements JobHandler.

The inputs are fixed (one skier, one day), so the model does not choose tools: the flow is fixed and makes at most
one model call. That keeps a recap's latency and cost predictable (a tradeoff to state against the concierge's free
agent loop). handle() is async, like the shared ToolRegistry and ResilientLlmClient; the store is blocking (psycopg2),
so its calls run in a worker thread.

  1. tool get_skier_stats(job.skier_id)
       not found        -> done, "no rides yet" text, cost 0
       tool error       -> failed, error="stats_unavailable:<reason>" (no facts = no answer)
  2. day = job.day_id, or the latest day with rides
     a full recap of (skier, day) is already stored -> return it (cost 0: the recap's cache)
  3. base = facts_sentence(compute_facts(...))
  4. one model call (no tools)
       ok             -> answer = base + narrative
       LlmUnavailable -> answer = base, degraded, fallback_reason = why
  5. save (idempotent upsert); a failed save is logged and does not fail the job

The worker (jobs/, later) does the SLA check, the concierge_job write, the answer message and the ack.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional

from ski_agent.contracts.errors import LlmUnavailable
from ski_agent.contracts.job import Job, JobResult, UsageMeter
from ski_agent.recap_service.recap_facts import LiftNamer, compute_facts, pick_day
from ski_agent.recap_service.recap_store import RecapStore, StoredRecap
from ski_agent.recap_service.recap_template import facts_sentence, llm_messages, no_rides_text
from ski_agent.resilience.deadline import Deadline
from ski_agent.resilience.resilient_llm_client import ResilientLlmClient
from ski_agent.tools.tool_registry import ToolContext, ToolRegistry
from ski_agent.tools.tool_specs import GET_SKIER_STATS

log = logging.getLogger(__name__)


class RecapHandler:
    def __init__(self, tools: ToolRegistry, llm: ResilientLlmClient, store: RecapStore,
                 lift_namer: Optional[LiftNamer] = None):
        self._tools = tools
        self._llm = llm
        self._store = store
        self._lift_namer = lift_namer

    async def handle(self, job: Job, deadline: Deadline) -> JobResult:
        meter = UsageMeter()
        ctx = ToolContext(job=job, deadline=deadline)

        # 1. facts
        stats = await self._tools.execute(GET_SKIER_STATS, {"skierID": job.skier_id}, ctx)
        if not stats.ok:
            return JobResult(status="failed", error=f"stats_unavailable:{stats.error}", usage=meter)
        day = None if stats.not_found else pick_day(stats.data or {}, job.day_id)
        if day is None:
            return JobResult(status="done", answer=no_rides_text(job.skier_id), usage=meter)

        # 2. already done?
        stored = await self._safe_get(job.skier_id, day)
        if stored is not None and not stored.degraded:
            return JobResult(status="done", answer=stored.answer, usage=meter)

        # 3 + 4. facts sentence, then the narrative
        facts = compute_facts(stats.data or {}, day, self._lift_namer)
        base = facts_sentence(facts)
        degraded, reason = False, None
        try:
            reply = await self._llm.chat(llm_messages(facts), deadline, meter)
            narrative = (reply.content or "").strip()
            if not narrative:
                degraded, reason = True, "empty_llm_reply"
        except LlmUnavailable as e:
            narrative, degraded, reason = "", True, e.reason
        answer = base if degraded else f"{base}\n\n{narrative}"

        # 5. save once
        try:
            await asyncio.to_thread(self._store.save, StoredRecap(job.skier_id, day, answer, degraded, reason), meter)
        except Exception:
            log.exception("job %s: saving the recap of skier %s day %s failed", job.job_id, job.skier_id, day)

        return JobResult(status="done", answer=answer, degraded=degraded, fallback_reason=reason, usage=meter)

    async def _safe_get(self, skier_id: int, day: int) -> Optional[StoredRecap]:
        try:
            return await asyncio.to_thread(self._store.get, skier_id, day)
        except Exception:
            log.exception("reading the stored recap of skier %s day %s failed; recomputing", skier_id, day)
            return None
