"""HTTP calls to ski-server's two read endpoints (HANDSHAKE_AGENT.md section 3). Layer 3 of the tool layer.

    GET {base}/skiers/{skierID}/stats
        200 {skierID, totalRuns, totalVertical, favoriteLift, favoriteLiftRuns,
             perResortDay: [{resortID, dayID, runs, vertical}, ...]}
        404 the skier has no rides yet -> a normal answer: data=None
    GET {base}/resorts/{resortID}/leaderboard?day=D&top=N
        200 {resortID, dayID, top: [{rank, skierID, vertical, runs}, ...]}
        404 unknown resort -> data=None;  400 bad parameter -> ToolError("bad_args"), no retry;
        429 / 503 carry Retry-After

Assignment rules met here: a timeout on every call; backoff on 5xx; Retry-After on 429; idempotent (plain GETs, so a
retried call can never double-count). base is http://<ALB_DNS>/ski-servlet.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

import requests

from ski_agent.contracts.errors import CallTimeout, RateLimited, ServerError, ToolError, TransientError
from ski_agent.resilience.deadline import Deadline
from ski_agent.resilience.retry_policy import RetryPolicy

MIN_USEFUL_TIMEOUT_S = 0.05


@dataclass
class ApiResponse:
    data: Optional[Dict[str, Any]]   # None = 404 (a normal answer)
    attempts: int
    latency_ms: float                # the whole logical call, retries and waits included


class SkiApiClient:
    def __init__(self, base_url: str, retry: RetryPolicy = RetryPolicy(), per_call_timeout_s: float = 2.0,
                 sleep: Callable[[float], None] = time.sleep):
        self._base = base_url.rstrip("/")
        self._retry = retry
        self._timeout = per_call_timeout_s
        self._sleep = sleep
        self._local = threading.local()   # one Session per thread: keep-alive, and Sessions are not thread-safe

    def get_skier_stats(self, skier_id: int, deadline: Deadline) -> ApiResponse:
        return self._get("get_skier_stats", f"/skiers/{int(skier_id)}/stats", None, deadline)

    def get_resort_leaderboard(self, resort_id: int, deadline: Deadline,
                               day_id: Optional[int] = None, top: int = 10) -> ApiResponse:
        params: Dict[str, Any] = {"top": int(top)}
        if day_id is not None:
            params["day"] = int(day_id)
        return self._get("get_resort_leaderboard", f"/resorts/{int(resort_id)}/leaderboard", params, deadline)

    def _session(self) -> requests.Session:
        s = getattr(self._local, "session", None)
        if s is None:
            s = requests.Session()
            self._local.session = s
        return s

    def _get(self, tool: str, path: str, params: Optional[Dict[str, Any]], deadline: Deadline) -> ApiResponse:
        start = time.monotonic()
        attempt = 0
        while True:
            attempt += 1
            timeout = deadline.cap(self._timeout)
            if timeout < MIN_USEFUL_TIMEOUT_S:
                raise ToolError(tool, "deadline")
            try:
                r = self._session().get(self._base + path, params=params, timeout=timeout)
            except (requests.Timeout, requests.ConnectionError):
                err: TransientError = CallTimeout()
                reason = "timeout"
            else:
                if r.status_code == 200:
                    try:
                        return ApiResponse(r.json(), attempt, _ms_since(start))
                    except ValueError:
                        err, reason = ServerError(200), "server_error"
                elif r.status_code == 404:
                    return ApiResponse(None, attempt, _ms_since(start))
                elif r.status_code == 429:
                    err, reason = RateLimited(_retry_after(r)), "rate_limited"
                elif r.status_code >= 500:
                    err, reason = ServerError(r.status_code, _retry_after(r)), "server_error"
                else:
                    raise ToolError(tool, "bad_args")   # 400 and other 4xx: retrying cannot help
            delay = self._retry.should_retry(attempt, err, deadline.remaining())
            if delay is None:
                raise ToolError(tool, reason)
            self._sleep(delay)


def _retry_after(r: requests.Response) -> Optional[float]:
    v = r.headers.get("Retry-After")
    try:
        return float(v) if v is not None else None
    except ValueError:
        return None   # an HTTP-date form; ski-server and the mock only send seconds


def _ms_since(start: float) -> float:
    return (time.monotonic() - start) * 1000.0
