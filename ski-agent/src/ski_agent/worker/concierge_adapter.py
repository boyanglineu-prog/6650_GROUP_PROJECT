"""The "ask" job handler: runs the concierge orchestrator (concierge-service/app) for one job.

The conversation history turn is written by after_finish, which the worker calls only after it has stored the
job result (JobStore.finish returned True) with status "done", so history only holds answers the job row has.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

_CONCIERGE_DIR = str(Path(__file__).resolve().parents[1] / "concierge-service")
if _CONCIERGE_DIR not in sys.path:
    sys.path.insert(0, _CONCIERGE_DIR)

from app.agent.llm import ChatMessage, LLMReply, TokenUsage, ToolCall  # noqa: E402
from app.agent.orchestrator import AgentLimits, ConciergeOrchestrator  # noqa: E402
from app.agent.factory import build_orchestrator  # noqa: E402
from app.memory.history import ConversationHistory  # noqa: E402
from app.models.schemas import ConciergeJob, ConciergeJobResult  # noqa: E402
from app.retrieval.resort_rag import ResortRetriever  # noqa: E402

from ski_agent.gateway.resilient_llm_client import ResilientLlmClient  # noqa: E402
from ski_agent.shared.deadline import AGENT_SLA_S, Deadline  # noqa: E402
from ski_agent.shared.errors import LlmUnavailable  # noqa: E402
from ski_agent.shared.job import Job, JobResult, UsageMeter  # noqa: E402
from ski_agent.tools.tool_registry import ToolContext, ToolRegistry  # noqa: E402

log = logging.getLogger(__name__)


@dataclass
class _JobScope:
    job: Job
    deadline: Deadline
    meter: UsageMeter
    llm_unavailable: Optional[str] = None    # the last LlmUnavailable reason


_SCOPE: ContextVar[_JobScope] = ContextVar("concierge_job_scope")


class ResilientAgentLlm:
    """AgentLLM over ResilientLlmClient, using the current job's deadline and usage meter."""

    def __init__(self, client: ResilientLlmClient):
        self._client = client

    async def complete(self, messages: List[ChatMessage], tools: List[Dict[str, Any]]) -> LLMReply:
        scope = _SCOPE.get()
        tokens_in, tokens_out = scope.meter.tokens_in, scope.meter.tokens_out
        try:
            reply = await self._client.chat([to_openai_message(m) for m in messages], scope.deadline, scope.meter,
                                            tools=tools or None)
        except LlmUnavailable as e:
            scope.llm_unavailable = e.reason
            raise
        return LLMReply(content=reply.content,
                        tool_calls=[to_tool_call(c) for c in reply.tool_calls or []],
                        usage=TokenUsage(prompt_tokens=scope.meter.tokens_in - tokens_in,
                                         completion_tokens=scope.meter.tokens_out - tokens_out),
                        finish_reason=reply.finish_reason)


class ConciergeAdapter:
    def __init__(self, orchestrator: ConciergeOrchestrator, history: Optional[ConversationHistory] = None,
                 history_timeout_s: Optional[float] = None):
        self._orchestrator = orchestrator
        self._history = history
        self._history_timeout_s = history_timeout_s

    async def handle(self, job: Job, deadline: Deadline) -> JobResult:
        if not job.question:
            return JobResult(status="failed", error="no_question")
        if not job.conversation_id:    # ski-server owns the conversation id; never substitute one
            return JobResult(status="failed", error="no_conversation_id")
        scope = _JobScope(job, deadline, UsageMeter())
        token = _SCOPE.set(scope)
        try:
            result = await self._orchestrator.run(to_concierge_job(job))
        finally:
            _SCOPE.reset(token)
        return to_job_result(result, scope)

    async def after_finish(self, job: Job, result: JobResult) -> None:
        """Save the question and answer to the conversation history. Called by the worker after JobStore.finish
        stored this result; does nothing unless it is "done" with an answer. A failed or slow save is logged, not
        raised: the job result is already stored."""
        if (self._history is None or result.status != "done" or not result.answer or not job.question
                or not job.conversation_id):
            return
        try:
            async with asyncio.timeout(self._history_timeout_s):
                await self._history.append_turn(job.conversation_id, job.skier_id, job.job_id, job.question,
                                                result.answer)
        except TimeoutError:
            log.warning("job %s: history save timed out after %ss; the job result is stored", job.job_id,
                        self._history_timeout_s)
        except Exception as e:
            log.warning("job %s: history save failed (%s); the job result is stored", job.job_id, type(e).__name__)


def build_concierge_adapter(llm: ResilientLlmClient, tools: ToolRegistry, history: ConversationHistory,
                            retriever: ResortRetriever, sla_s: float = AGENT_SLA_S) -> ConciergeAdapter:
    """Also registers search_resort_info in `tools`."""
    orchestrator = build_orchestrator(ResilientAgentLlm(llm), history=history, retriever=retriever, registry=tools,
                                      tool_context=_tool_context, agent_limits=AgentLimits(job_deadline_s=sla_s))
    return ConciergeAdapter(orchestrator, history, orchestrator.limits.history_timeout_s)


def _tool_context(job: ConciergeJob, job_deadline_s: float) -> ToolContext:
    scope = _SCOPE.get()
    return ToolContext(job=scope.job, deadline=scope.deadline)


def to_concierge_job(job: Job) -> ConciergeJob:
    """The job's conversationId exactly as ski-server sent it (ski-server owns it); handle() rejects a job without one."""
    return ConciergeJob(job_id=job.job_id, conversation_id=job.conversation_id,
                        question=job.question or "", skier_id=str(job.skier_id),
                        resort_id=None if job.resort_id is None else str(job.resort_id), day_id=job.day_id)


def to_job_result(r: ConciergeJobResult, scope: _JobScope) -> JobResult:
    if r.status == "completed":
        if r.error:
            log.warning("job %s: %s", r.job_id, r.error)
        return JobResult(status="done", answer=r.answer, usage=scope.meter)
    if r.status == "degraded":   # facts-only answer: the model was unavailable
        log.warning("job %s: degraded answer (%s)", r.job_id, r.trace.fallback_reason)
        return JobResult(status="done", answer=r.answer, degraded=True,
                         fallback_reason=r.trace.fallback_reason, usage=scope.meter)
    log.warning("job %s: %s: %s", r.job_id, r.status, r.error)
    if r.status == "llm_error" and scope.llm_unavailable:
        return JobResult(status="failed", error=f"llm_unavailable:{scope.llm_unavailable}", usage=scope.meter)
    return JobResult(status="failed", error=r.status, usage=scope.meter)


def to_openai_message(m: ChatMessage) -> Dict[str, Any]:
    d: Dict[str, Any] = {"role": m.role, "content": m.content}
    if m.tool_calls:
        d["tool_calls"] = [{"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                           for c in m.tool_calls]
    if m.tool_call_id is not None:
        d["tool_call_id"] = m.tool_call_id
    return d


def to_tool_call(c: Dict[str, Any]) -> ToolCall:
    fn = c["function"]
    args = fn.get("arguments")
    return ToolCall(id=c.get("id") or f"call_{uuid.uuid4().hex[:8]}", name=fn["name"],
                    arguments=args if isinstance(args, str) else json.dumps(args or {}))
