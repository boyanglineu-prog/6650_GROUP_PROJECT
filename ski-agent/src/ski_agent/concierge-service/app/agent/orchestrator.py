"""Concierge Orchestrator: runs the whole LLM-driven agent loop for ONE job.

    load history (skier-owned; degraded to none if the store is down)
        -> initial messages + tool definitions
    repeat (<= max_llm_rounds):
        fit context -> LLM round
        final text?  -> done
        tool calls?  -> await registry.execute(...) for each (concurrently, each
                        under tool_timeout_s) -> append assistant tool-call message
                        and tool-result messages -> next round
    return the result (the loop never writes history: the worker saves the turn
    only after it has stored the job result, see ``ConciergeAdapter.after_finish``)

Time: when the tool context carries the worker's Deadline (``ctx.deadline``, the SLA
counted from when the job was created, so queue time included), the loop runs for
min(job_deadline_s, the worker's remaining time), so ``run()`` returns before the worker
cuts the job off.

The LLM decides which tools to call. Tools are the shared async ToolRegistry
(``ski_agent.tools.tool_registry``): it parses and validates arguments, caches
repeated calls per job (in the job's ToolContext), maps errors and records
metrics. Individual tool calls run inside this job; they are never separate
queue jobs. Provider-level timeouts, retries and circuit breaking are the shared
LLM Gateway's responsibility; this loop only enforces its own limits (rounds, tool calls, overall job deadline) plus two
backstop timeouts: per tool call and per history operation. Once the shared Tool
Layer enforces its own timeout, set ``tool_timeout_s`` slightly above it (or None).

Fallback: when the Gateway gives up on a model call (it raises ``LlmUnavailable``,
recognised here by its ``reason``: circuit_open, llm_timeout, rate_limited,
llm_error, deadline), the loop writes a facts-only answer (``app.agent.fallback``)
from the tool results this job already has; successful calls are not repeated.
If the model failed in round 1 (no tool results yet), the skier's stats (and the
friend's, if the job names one) are fetched once through the registry, only when
the worker's deadline leaves time for it. A reply with neither usable text nor
tool calls is handled the same way, with reason ``empty_llm_reply`` (as recap does).
Hitting an agent limit (``max_rounds_exceeded``, ``max_tool_calls_exceeded``, and
``context_over_budget`` when trimming cannot fit ``max_total_size``) uses the collected
facts too, with that limit as the reason, but never makes another tool call. An
over-budget request is never sent to the model.
The result is status ``degraded`` with
that answer and no error, and ``trace.fallback_used`` / ``trace.fallback_reason``;
the worker adapter sends it as a degraded "done". No facts at all -> ``llm_error`` as before.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Protocol

from app.agent.context_builder import AgentMessages, ContextBuilder, job_context
from app.agent.fallback import STATS_TOOL, ToolOutcome, fallback_answer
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

# round-1 fallback stats fetch: started only with at least FALLBACK_MIN_S of worker time left, and
# bounded to end FALLBACK_MARGIN_S before the worker deadline
FALLBACK_MIN_S = 0.5
FALLBACK_MARGIN_S = 0.2


@dataclass(frozen=True)
class AgentLimits:
    max_llm_rounds: int = 4
    max_tool_calls: int = 6         # per job, across all rounds
    job_deadline_s: float = 30.0    # whole loop, measured from when the worker starts it
    # per tool execution; None = only the job deadline. On expiry the call is cancelled; a
    # built-in tool's blocking SkiApiClient request finishes in its worker thread, unused.
    tool_timeout_s: float | None = 5.0
    history_timeout_s: float | None = 3.0   # per history read (and the worker's save); None = no limit


def _remaining_fn(ctx: Any) -> Callable[[], float] | None:
    """``ctx.deadline.remaining`` (the worker's shared Deadline), or None if the context has none."""
    remaining = getattr(getattr(ctx, "deadline", None), "remaining", None)
    return remaining if callable(remaining) else None


def _unavailable_reason(exc: Exception) -> str | None:
    """The Gateway's give-up reason (``LlmUnavailable.reason``), or None for any other error."""
    reason = getattr(exc, "reason", None)
    return reason if isinstance(reason, str) and reason else None


def _args(arguments: str) -> dict[str, Any]:
    try:
        parsed = json.loads(arguments) if arguments and arguments.strip() else {}
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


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
        budget_s = self.limits.job_deadline_s
        deadline = None
        try:
            # history is keyed by the database INT; job.skier_id is the trusted id from the job
            skier_id = parse_skier_id(job.skier_id)
            # the job's resort id (str in the API) must be an int 1..10; invalid fails the job here,
            # before history, LLM or tools, like an invalid skier id
            parse_resort_id(job.resort_id)
            ctx = self.tool_context(job, self.limits.job_deadline_s)  # one per job: holds the tool cache
            worker_left = _remaining_fn(ctx)
            if worker_left is not None:
                budget_s = min(budget_s, worker_left())
            async with asyncio.timeout(budget_s) as deadline:
                status, answer, error = await self._loop(job, skier_id, ctx, trace, progress)
        except TimeoutError as exc:
            if deadline is not None and deadline.expired():
                status, answer, error = (
                    "deadline_exceeded", None,
                    f"job deadline of {round(budget_s, 3)}s exceeded",
                )
            else:
                status, answer, error = "internal_error", None, f"TimeoutError: {exc}"
        except Exception as exc:  # keep the trace for debugging failed jobs
            status, answer, error = "internal_error", None, f"{type(exc).__name__}: {exc}"

        trace.total_latency_ms = _ms(start)
        return ConciergeJobResult(
            job_id=job.job_id, conversation_id=job.conversation_id,
            status=status, answer=answer, error=error, trace=trace,
        )

    async def _loop(
        self, job: ConciergeJob, skier_id: int, ctx: Any, trace: ExecutionTrace,
        progress: ProgressCallback | None,
    ) -> tuple[JobOutcome, str | None, str | None]:
        limits = self.limits
        past = await self._load_history(job, skier_id, trace)
        state: AgentMessages = self.context_builder.initial(past, job.question, job_context(job))
        tool_defs = self.registry.specs()
        collected: list[ToolOutcome] = []   # this job's successful tool results, for a fallback answer

        for round_no in range(1, limits.max_llm_rounds + 1):
            messages = self.context_builder.fit(state, tool_defs)
            if state.over_budget:   # trimming could not reach max_total_size: never send it
                trace.context_over_budget = True
                size = self.context_builder.size(messages, tool_defs)
                log.warning("job %s: context of %d exceeds max_total_size %s after trimming; not sent",
                            job.job_id, size, self.context_builder.limits.max_total_size)
                answer = await self._fallback(job, ctx, collected, trace, "context_over_budget",
                                              round_no, tool_defs, fetch=False)
                if answer is not None:
                    return "degraded", answer, None
                return ("context_over_budget", None,
                        f"context of {size} exceeds max_total_size "
                        f"{self.context_builder.limits.max_total_size} after trimming")
            t0 = time.perf_counter()
            try:
                reply = await self.llm.complete(messages, tool_defs)
            except Exception as exc:
                reason = _unavailable_reason(exc)
                if reason is not None:   # the Gateway gave up: answer from the facts already collected
                    answer = await self._fallback(job, ctx, collected, trace, reason, round_no, tool_defs)
                    if answer is not None:
                        return "degraded", answer, None
                return "llm_error", None, f"{type(exc).__name__}: {exc}"
            trace.llm_rounds += 1
            trace.llm_latency_ms.append(_ms(t0))
            if reply.usage:
                trace.prompt_tokens += reply.usage.prompt_tokens
                trace.completion_tokens += reply.usage.completion_tokens

            if not reply.tool_calls:
                if not (reply.content or "").strip():   # like recap: no usable text -> "empty_llm_reply"
                    answer = await self._fallback(job, ctx, collected, trace, "empty_llm_reply",
                                                  round_no, tool_defs)
                    if answer is not None:
                        return "degraded", answer, None
                    return "llm_error", None, "LLM returned neither text nor tool calls"
                return "completed", reply.content, None

            if len(trace.tool_calls) + len(reply.tool_calls) > limits.max_tool_calls:
                answer = await self._fallback(job, ctx, collected, trace, "max_tool_calls_exceeded",
                                              round_no, tool_defs, fetch=False)
                if answer is not None:
                    return "degraded", answer, None
                return ("max_tool_calls_exceeded", None,
                        f"tool-call limit of {limits.max_tool_calls} per job reached")

            assistant, oversized = self.context_builder.assistant_message(reply.content, reply.tool_calls)
            state.turn.append(assistant)
            outcomes = await asyncio.gather(
                *(self._reject_oversized(call, round_no) if big else self._run_tool(call, ctx, round_no, collected)
                  for call, big in zip(reply.tool_calls, oversized)))
            for call, (content, record) in zip(reply.tool_calls, outcomes):
                trace.tool_calls.append(record)
                state.turn.append(self.context_builder.tool_message(call.id, content))
            await self._notify(progress, {
                "round": round_no,
                "tool_calls": [{"name": r.name, "status": r.status}
                               for r in trace.tool_calls if r.round == round_no],
            })

        answer = await self._fallback(job, ctx, collected, trace, "max_rounds_exceeded",
                                      limits.max_llm_rounds, tool_defs, fetch=False)
        if answer is not None:
            return "degraded", answer, None
        return ("max_rounds_exceeded", None,
                f"no final answer within {limits.max_llm_rounds} LLM rounds")

    async def _fallback(
        self, job: ConciergeJob, ctx: Any, collected: list[ToolOutcome], trace: ExecutionTrace,
        reason: str, round_no: int, tool_defs: list[dict[str, Any]], *, fetch: bool = True,
    ) -> str | None:
        """A facts-only answer (and trace.fallback_*), or None if this job has no facts.
        ``fetch=False``: only the facts already collected, no tool call."""
        if fetch and not collected and round_no == 1:
            await self._fetch_fallback_stats(job, ctx, collected, trace, round_no, tool_defs)
        answer = fallback_answer(job, collected)
        if answer is None:
            log.warning("job %s: no model answer (%s) and no facts for a fallback", job.job_id, reason)
            return None
        trace.fallback_used = True
        trace.fallback_reason = reason
        log.warning("job %s: no model answer (%s); facts-only answer", job.job_id, reason)
        return answer

    async def _fetch_fallback_stats(
        self, job: ConciergeJob, ctx: Any, collected: list[ToolOutcome], trace: ExecutionTrace,
        round_no: int, tool_defs: list[dict[str, Any]],
    ) -> None:
        """One get_skier_stats per skier of the job, if the registry has it and the worker deadline allows."""
        if not any(t.get("function", {}).get("name") == STATS_TOOL for t in tool_defs):
            return
        remaining = _remaining_fn(ctx)
        budget = self.limits.tool_timeout_s
        if remaining is not None:
            left = remaining()
            if left < FALLBACK_MIN_S:
                log.info("job %s: %.2fs left, no fallback stats fetch", job.job_id, left)
                return
            budget = left - FALLBACK_MARGIN_S if budget is None else min(budget, left - FALLBACK_MARGIN_S)
        skiers = [int(job.skier_id)]
        if job.friend_id is not None and job.friend_id not in skiers:
            skiers.append(job.friend_id)
        calls = [ToolCall(id=f"fallback-stats-{s}", name=STATS_TOOL, arguments=json.dumps({"skierID": s}))
                 for s in skiers]
        try:
            async with asyncio.timeout(budget):
                outcomes = await asyncio.gather(*(self._run_tool(c, ctx, round_no, collected) for c in calls))
        except TimeoutError:
            log.warning("job %s: fallback stats fetch timed out", job.job_id)
            return
        trace.tool_calls.extend(record for _, record in outcomes)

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

    async def _reject_oversized(self, call: ToolCall, round_no: int) -> tuple[str, ToolCallRecord]:
        """The result of a call whose arguments exceed max_tool_call_args_chars: rejected, never run."""
        limit = self.context_builder.limits.max_tool_call_args_chars
        note = f"arguments longer than {limit} characters; not run"
        content = self.context_builder.tool_content({"ok": False, "error": "bad_args", "note": note})
        return content, ToolCallRecord(round=round_no, call_id=call.id, name=call.name, status="rejected",
                                       error=f"bad_args: {note}")

    async def _run_tool(
        self, call: ToolCall, ctx: Any, round_no: int, collected: list[ToolOutcome] | None = None,
    ) -> tuple[str, ToolCallRecord]:
        """One tool call through the shared registry, under ``tool_timeout_s``.

        A successful result is also appended to ``collected`` (for a fallback answer).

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

        if result.ok and collected is not None:
            collected.append(ToolOutcome(call.name, _args(call.arguments), result.data, result.not_found))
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
