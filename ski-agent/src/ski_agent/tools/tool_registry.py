"""Tool execution: what the agent loop calls when the model returns a tool_call. Layer 2 of the tool layer.

    concierge agent loop:  tools=registry.specs() -> model -> tool_call(name, arguments)
                           -> await registry.execute(name, arguments, ctx)
    recap:                 await registry.execute("get_skier_stats", {"skierID": job.skier_id}, ctx)   (no model in between)

Async only: execute() is a coroutine and every tool fn is an async def. The built-in tools run the (blocking)
SkiApiClient calls in a worker thread (asyncio.to_thread), so they never block the event loop.

execute() never raises: it returns a ToolResult, so the caller can show the error to the model or fall back.
(Cancellation, e.g. a caller's timeout, still propagates.)
"""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set, Tuple

from ski_agent.contracts.errors import ToolError
from ski_agent.contracts.job import Job
from ski_agent.resilience.deadline import Deadline
from ski_agent.tools.ski_api_client import SkiApiClient
from ski_agent.tools.tool_specs import (BUILTIN_SPECS, GET_RESORT_LEADERBOARD, GET_SKIER_STATS)

log = logging.getLogger(__name__)


@dataclass
class ToolResult:
    ok: bool
    data: Optional[Dict[str, Any]] = None
    not_found: bool = False          # 404: a normal answer ("no rides yet")
    error: Optional[str] = None      # timeout | rate_limited | server_error | bad_args | deadline | unknown_tool | tool_bug
    latency_ms: float = 0.0
    attempts: int = 0
    cached: bool = False             # a repeated call in the same job, answered from the job's cache
    note: Optional[str] = None       # e.g. "skierID 12345 not allowed, used 7"

    def to_model_content(self) -> str:
        """Text for the {"role": "tool", "tool_call_id": ..., "content": ...} message."""
        if self.ok and self.not_found:
            body: Dict[str, Any] = {"ok": True, "not_found": True}
        elif self.ok:
            body = {"ok": True, "data": self.data}
        else:
            body = {"ok": False, "error": self.error}
        if self.note:
            body["note"] = self.note
        return json.dumps(body, separators=(",", ":"))


@dataclass
class ToolContext:
    """One per job: created by the handler and passed to every execute() of that job."""
    job: Job
    deadline: Deadline
    cache: Dict[Tuple[str, str], ToolResult] = field(default_factory=dict)

    def allowed_skiers(self) -> Set[int]:
        """A tool may read only the asking skier and the friend named in the job, whatever the model asks for."""
        return {s for s in (self.job.skier_id, self.job.friend_id) if s is not None}


ToolFn = Callable[[Dict[str, Any], ToolContext], Awaitable[ToolResult]]   # an async def


class ToolRegistry:
    def __init__(self, api: SkiApiClient):
        self._api = api
        self._specs: List[Dict[str, Any]] = list(BUILTIN_SPECS)
        self._fns: Dict[str, ToolFn] = {GET_SKIER_STATS: self._get_skier_stats,
                                        GET_RESORT_LEADERBOARD: self._get_resort_leaderboard}
        self._lock = threading.Lock()
        self._metrics: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"calls": 0, "errors": 0, "cache_hits": 0,
                                                                         "latency_ms": []})

    def specs(self) -> List[Dict[str, Any]]:
        return list(self._specs)

    def register(self, spec: Dict[str, Any], fn: ToolFn) -> None:
        """Register an extra tool, e.g. the concierge's search_resort_info (RAG).
        Appended after the built-ins, so get_skier_stats stays first."""
        name = spec["function"]["name"]
        if name in self._fns:
            raise ValueError(f"tool {name} already registered")
        if not inspect.iscoroutinefunction(fn):      # a sync fn would only fail later, at its first call
            raise TypeError(f"tool {name}: fn must be an async def")
        self._specs.append(spec)
        self._fns[name] = fn

    async def execute(self, name: str, args: Any, ctx: ToolContext) -> ToolResult:
        if isinstance(args, str):                    # tool_call.function.arguments is a JSON string
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                return self._record(name, ToolResult(ok=False, error="bad_args"))
        if not isinstance(args, dict):
            return self._record(name, ToolResult(ok=False, error="bad_args"))
        fn = self._fns.get(name)
        if fn is None:
            return self._record(name, ToolResult(ok=False, error="unknown_tool"))

        key = (name, json.dumps(args, sort_keys=True))
        hit = ctx.cache.get(key)
        if hit is not None:                          # same call twice in one job: same answer, no second request
            return self._record(name, _copy_cached(hit))

        start = time.monotonic()
        try:
            result = await fn(args, ctx)
        except ToolError as e:
            result = ToolResult(ok=False, error=e.reason)
        except Exception:                            # a bug in a tool must not kill the job
            log.exception("tool %s failed", name)
            result = ToolResult(ok=False, error="tool_bug")
        if not result.latency_ms:
            result.latency_ms = (time.monotonic() - start) * 1000.0
        if result.ok:                                # cache answers only; an error may succeed on a later try
            ctx.cache[key] = result
        return self._record(name, result)

    def metrics(self) -> Dict[str, Dict[str, Any]]:
        """Per tool: calls, errors, cache hits, latency p50/p95/p99 (for the tool-latency experiment)."""
        with self._lock:
            out = {}
            for name, m in self._metrics.items():
                lat = sorted(m["latency_ms"])
                out[name] = {"calls": m["calls"], "errors": m["errors"], "cache_hits": m["cache_hits"],
                             "p50_ms": _pct(lat, 50), "p95_ms": _pct(lat, 95), "p99_ms": _pct(lat, 99)}
            return out

    # ---- built-in tools ----
    # SkiApiClient is synchronous: its calls run in a worker thread (interim, until an async client exists).
    async def _get_skier_stats(self, args: Dict[str, Any], ctx: ToolContext) -> ToolResult:
        skier, note = self._allowed_skier(args.get("skierID"), ctx)
        r = await asyncio.to_thread(self._api.get_skier_stats, skier, ctx.deadline)
        return ToolResult(ok=True, data=r.data, not_found=r.data is None, latency_ms=r.latency_ms,
                          attempts=r.attempts, note=note)

    async def _get_resort_leaderboard(self, args: Dict[str, Any], ctx: ToolContext) -> ToolResult:
        resort = _int_in(args.get("resortID", ctx.job.resort_id), 1, 10)
        top = _int_in(args.get("top", 10), 1, 100)
        raw_day = args.get("dayID", ctx.job.day_id)          # optional: None = the resort's busiest day
        day = None if raw_day is None else _int_in(raw_day, 1, 366)
        if resort is None or top is None or (raw_day is not None and day is None):
            raise ToolError(GET_RESORT_LEADERBOARD, "bad_args")
        r = await asyncio.to_thread(self._api.get_resort_leaderboard, resort, ctx.deadline, day_id=day, top=top)
        return ToolResult(ok=True, data=r.data, not_found=r.data is None, latency_ms=r.latency_ms,
                          attempts=r.attempts)

    @staticmethod
    def _allowed_skier(requested: Any, ctx: ToolContext) -> Tuple[int, Optional[str]]:
        """The model's skierID if the job allows it, else the asking skier. The mock always asks for 12345."""
        allowed = ctx.allowed_skiers()
        try:
            s = int(requested)
        except (TypeError, ValueError):
            s = None
        if s in allowed:
            return s, None
        log.info("job %s: skierID %r not allowed, using %s", ctx.job.job_id, requested, ctx.job.skier_id)
        return ctx.job.skier_id, f"skierID {requested} not allowed, used {ctx.job.skier_id}"

    def _record(self, name: str, result: ToolResult) -> ToolResult:
        with self._lock:
            m = self._metrics[name]
            m["calls"] += 1
            if result.cached:
                m["cache_hits"] += 1
            elif not result.ok:
                m["errors"] += 1
            else:
                m["latency_ms"].append(result.latency_ms)
                if len(m["latency_ms"]) > 50_000:      # bounded memory in long runs
                    del m["latency_ms"][:10_000]
        return result


def _copy_cached(r: ToolResult) -> ToolResult:
    return ToolResult(ok=r.ok, data=r.data, not_found=r.not_found, error=r.error, latency_ms=0.0,
                      attempts=0, cached=True, note=r.note)


def _int_in(v: Any, lo: int, hi: int) -> Optional[int]:
    try:
        i = int(v)
    except (TypeError, ValueError):
        return None
    return i if lo <= i <= hi else None


def _pct(sorted_vals: List[float], p: int) -> Optional[float]:
    if not sorted_vals:
        return None
    i = min(len(sorted_vals) - 1, max(0, int(round(p / 100.0 * len(sorted_vals))) - 1))
    return round(sorted_vals[i], 1)
