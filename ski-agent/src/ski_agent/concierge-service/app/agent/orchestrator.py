"""Concierge Orchestrator: runs the whole LLM-driven agent loop for ONE job.

    load history (skier-owned; degraded to none if the store is down)
        -> initial messages + tool definitions
    repeat (<= max_llm_rounds):
        fit context -> LLM round
        final text?  -> done
        tool calls?  -> await registry.execute(...) for each (concurrently, each
                        under tool_timeout_s) -> append assistant tool-call message
                        and tool-result messages -> next round
    save question + final answer to history (only on success, under history_timeout_s)

The LLM decides which tools to call. Tools are the shared async ToolRegistry
(``ski_agent.tools.tool_registry``): it parses and validates arguments, caches
repeated calls per job (in the job's ToolContext), maps errors and records
metrics. Individual tool calls run inside this job; they are never separate
queue jobs. Provider-level timeouts, retries, circuit
breaking and fallback are the shared LLM Gateway's responsibility; this loop
only enforces its own limits (rounds, tool calls, overall job deadline) plus two
backstop timeouts: per tool call and per history operation. Once the shared Tool
Layer enforces its own timeout, set ``tool_timeout_s`` slightly above it (or None).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Protocol

from app.agent.context_builder import AgentMessages, ContextBuilder
from app.agent.llm import AgentLLM, ChatMessage, ToolCall
from app.memory.history import ConversationHistory, HistoryUnavailableError, parse_skier_id
from app.retrieval.resort_rag import parse_resort_id
from app.models.schemas import (
    ConciergeJob,
    ConciergeJobResult,
    ExecutionTrace,
    JobOutcome,
    Message,
    ToolCallRecord,
)

log = logging.getLogger(__name__)

# Optional observer for live progress (e.g. SSE "progress" events). It is
# called after each tool round. It must not affect the loop: errors are logged
# and ignored. Note that it is awaited inside the job deadline.
ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]


class ToolExecutor(Protocol):
    """What the loop needs from the shared ToolRegistry (not imported here, so this
    module does not depend on the shared package being installed)."""

    def specs(self) -> list[dict[str, Any]]: ...

    async def execute(self, name: str, args: Any, ctx: Any) -> Any:
        """Returns a ToolResult (``ok``, ``error``, ``cached``, ``to_model_content()``); never raises."""
        ...


# Builds the shared ToolContext (its Job + Deadline) for ONE job: (job, job_deadline_s) -> ToolContext.
# It must return a fresh context per job: the registry's per-job cache lives in it.
# INTEGRATION POINT: supplied by the wiring that owns the shared Job / Deadline types.
ToolContextFactory = Callable[[ConciergeJob, float], Any]

# registry error codes caused by the model's call (rejected) rather than by the tool failing
_REJECTED = frozenset({"bad_args", "unknown_tool"})


@dataclass(frozen=True)
class AgentLimits:
    max_llm_rounds: int = 4
    max_tool_calls: int = 6         # per job, across all rounds
    job_deadline_s: float = 30.0    # whole loop, measured from when the worker starts it
    # per tool execution; None = only the job deadline. On expiry the call is cancelled; a
    # built-in tool's blocking SkiApiClient request finishes in its worker thread, unused.
    tool_timeout_s: float | None = 5.0
    history_timeout_s: float | None = 3.0   # per history read / save; None = no client-side limit


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 3)


class ConciergeOrchestrator:
    def __init__(
        self,
        *,
        llm: AgentLLM,
        registry: ToolExecutor,
        tool_context: ToolContextFactory,
        history: ConversationHistory,
        context_builder: ContextBuilder,
        limits: AgentLimits | None = None,
    ) -> None:
        self.llm = llm
        self.registry = registry
        self.tool_context = tool_context
        self.history = history
        self.context_builder = context_builder
        self.limits = limits or AgentLimits()

    async def run(
        self, job: ConciergeJob, progress: ProgressCallback | None = None
    ) -> ConciergeJobResult:
        """Entry point for the (shared) worker: one call per job."""
        start = time.perf_counter()
        trace = ExecutionTrace()
        try:
            # history is keyed by the database INT; job.skier_id is the trusted id from the job
            skier_id = parse_skier_id(job.skier_id)
            async with asyncio.timeout(self.limits.job_deadline_s) as deadline:
                status, answer, error = await self._loop(job, skier_id, trace, progress)
        except TimeoutError as exc:
            if deadline.expired():
                status, answer, error = (
                    "deadline_exceeded", None,
                    f"job deadline of {self.limits.job_deadline_s}s exceeded",
                )
            else:
                status, answer, error = "internal_error", None, f"TimeoutError: {exc}"
        except Exception as exc:  # keep the trace for debugging failed jobs
            status, answer, error = "internal_error", None, f"{type(exc).__name__}: {exc}"

        # User-facing history gets only the question + final answer, and only on
        # success. The execution trace is returned for every outcome. job_id makes
        # the save idempotent, so a retried job does not duplicate the turn.
        if status == "completed":
            # Outside the job deadline (an answer from second 29.9 is still saved), but bounded.
            try:
                async with asyncio.timeout(self.limits.history_timeout_s):
                    await self.history.append_turn(
                        job.conversation_id, skier_id, job.job_id, job.question, answer)
                trace.history_saved = True
            except TimeoutError:
                log.warning("history save timed out for job %s", job.job_id)
                error = (f"history save failed: TimeoutError: no response within "
                         f"{self.limits.history_timeout_s}s")
            except Exception as exc:  # answer is still valid; report, don't fail
                log.warning("history save failed for job %s: %s", job.job_id, exc)
                error = f"history save failed: {type(exc).__name__}: {exc}"
        trace.total_latency_ms = _ms(start)
        return ConciergeJobResult(
            job_id=job.job_id, conversation_id=job.conversation_id,
            status=status, answer=answer, error=error, trace=trace,
        )

    async def _loop(
        self, job: ConciergeJob, skier_id: int, trace: ExecutionTrace,
        progress: ProgressCallback | None,
    ) -> tuple[JobOutcome, str | None, str | None]:
        limits = self.limits
        # the job's resort id (str in the API) must be an int 1..10; invalid fails the job here,
        # before history, LLM or tools, like an invalid skier id
        parse_resort_id(job.resort_id)
        ctx = self.tool_context(job, limits.job_deadline_s)  # one per job: holds the tool cache
        past = await self._load_history(job, skier_id, trace)
        state: AgentMessages = self.context_builder.initial(past, job.question)
        tool_defs = self.registry.specs()

        for round_no in range(1, limits.max_llm_rounds + 1):
            messages = self.context_builder.fit(state, tool_defs)
            if state.over_budget and not trace.context_over_budget:
                log.warning("context still over budget after trimming (job %s)", job.job_id)
                trace.context_over_budget = True
            t0 = time.perf_counter()
            try:
                reply = await self.llm.complete(messages, tool_defs)
            except Exception as exc:  # error semantics: TODO(integration) shared Gateway
                return "llm_error", None, f"{type(exc).__name__}: {exc}"
            trace.llm_rounds += 1
            trace.llm_latency_ms.append(_ms(t0))
            if reply.usage:
                trace.prompt_tokens += reply.usage.prompt_tokens
                trace.completion_tokens += reply.usage.completion_tokens

            if not reply.tool_calls:
                if not reply.content:
                    return "llm_error", None, "LLM returned neither text nor tool calls"
                return "completed", reply.content, None

            if len(trace.tool_calls) + len(reply.tool_calls) > limits.max_tool_calls:
                return ("max_tool_calls_exceeded", None,
                        f"tool-call limit of {limits.max_tool_calls} per job reached")

            state.turn.append(ChatMessage(
                role="assistant", content=reply.content, tool_calls=reply.tool_calls))
            outcomes = await asyncio.gather(
                *(self._run_tool(call, ctx, round_no) for call in reply.tool_calls))
            for call, (content, record) in zip(reply.tool_calls, outcomes):
                trace.tool_calls.append(record)
                state.turn.append(self.context_builder.tool_message(call.id, content))
            await self._notify(progress, {
                "round": round_no,
                "tool_calls": [{"name": r.name, "status": r.status}
                               for r in trace.tool_calls if r.round == round_no],
            })

        return ("max_rounds_exceeded", None,
                f"no final answer within {limits.max_llm_rounds} LLM rounds")

    async def _load_history(
        self, job: ConciergeJob, skier_id: int, trace: ExecutionTrace
    ) -> list[Message]:
        """Recent turns of this skier's conversation.

        Store unreachable or slower than ``history_timeout_s`` -> answer without
        history (``trace.history_degraded``). Ownership violations and other errors
        propagate and fail the job. The job deadline still applies on top: when it
        expires first, the cancellation propagates and the job is deadline_exceeded.
        """
        try:
            async with asyncio.timeout(self.limits.history_timeout_s):
                return await self.history.get_recent(
                    job.conversation_id, skier_id,
                    self.context_builder.limits.max_history_messages)
        except (HistoryUnavailableError, TimeoutError) as exc:
            log.warning("history unavailable for job %s; continuing without it: %s",
                        job.job_id, exc or type(exc).__name__)
            trace.history_degraded = True
            return []

    @staticmethod
    async def _notify(progress: ProgressCallback | None, data: dict[str, Any]) -> None:
        if progress is None:
            return
        try:
            await progress(data)
        except Exception:
            log.exception("progress callback failed; continuing")

    async def _run_tool(self, call: ToolCall, ctx: Any, round_no: int) -> tuple[str, ToolCallRecord]:
        """One tool call through the shared registry, under ``tool_timeout_s``.

        Never raises except CancelledError (BaseException, deliberately not caught), so one
        bad call cannot abort gather() and discard the other calls' results. The registry
        itself validates, caches (ok results only) and maps tool errors to a ToolResult.
        """
        t0 = time.perf_counter()

        def failure(error: str, detail: str, note: str | None = None):
            body = {"ok": False, "error": error, **({"note": note} if note else {})}
            return self.context_builder.tool_content(body), ToolCallRecord(
                round=round_no, call_id=call.id, name=call.name, status="error",
                latency_ms=_ms(t0), error=detail)

        timeout = asyncio.timeout(self.limits.tool_timeout_s)
        try:
            async with timeout:
                result = await self.registry.execute(call.name, call.arguments, ctx)
            # the registry's own wire format, then bounded by the context builder (valid JSON)
            content = self.context_builder.tool_content(json.loads(result.to_model_content()))
        except TimeoutError as exc:
            if not timeout.expired():  # raised from inside, not our backstop
                return failure("tool_bug", f"TimeoutError: {exc}")
            # never reaches the registry's cache, so a later identical call runs again
            return failure("timeout", f"timeout after {self.limits.tool_timeout_s}s",
                           f"no response within {self.limits.tool_timeout_s}s")
        except Exception as exc:  # e.g. an unserializable result
            return failure("tool_bug", f"{type(exc).__name__}: {exc}")

        if result.cached:
            status = "cached"
        elif result.ok:
            status = "ok"
        else:
            status = "rejected" if result.error in _REJECTED else "error"
        error = None if result.ok else (
            f"{result.error}: {result.note}" if result.note else result.error)
        return content, ToolCallRecord(round=round_no, call_id=call.id, name=call.name,
                                       status=status, latency_ms=_ms(t0), error=error)
