"""One POST to an OpenAI-style /v1/chat/completions endpoint, no retry:

    200                         -> the parsed JSON body
    429                         -> RateLimited(Retry-After seconds, or None)
    other 4xx / 5xx             -> ServerError(status)
    no response in timeout_s    -> CallTimeout
    connection failed           -> ServerError(0)

LLM_API_KEY, if set, is sent as a Bearer token.
"""
from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List, Optional

import httpx

from ski_agent.shared.errors import CallTimeout, RateLimited, ServerError

DEFAULT_BASE_URL = "http://localhost:9000"
DEFAULT_MODEL = "mock-llm-1"


class LlmApi:
    """Holds one pooled async HTTP client."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, model: str = DEFAULT_MODEL, api_key: Optional[str] = None,
                 max_connections: int = 64, client: Optional[httpx.AsyncClient] = None):
        self._url = base_url.rstrip("/") + "/v1/chat/completions"
        self._model = model
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = client or httpx.AsyncClient(
            headers=headers, limits=httpx.Limits(max_connections=max_connections,
                                                 max_keepalive_connections=max_connections))

    @staticmethod
    def from_env() -> "LlmApi":
        return LlmApi(base_url=os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL),
                      model=os.environ.get("LLM_MODEL", DEFAULT_MODEL),
                      api_key=os.environ.get("LLM_API_KEY") or None,
                      max_connections=int(os.environ.get("LLM_MAX_CONNECTIONS", "64")))

    async def send_chat(self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]],
                        timeout_s: float) -> Dict[str, Any]:
        body: Dict[str, Any] = {"model": self._model, "messages": messages}
        if tools:
            body["tools"] = tools
        try:
            # wait_for caps the whole call; httpx timeouts are per phase
            r = await asyncio.wait_for(self._client.post(self._url, json=body, timeout=timeout_s), timeout_s)
        except (asyncio.TimeoutError, httpx.TimeoutException):
            raise CallTimeout(f"no reply in {timeout_s:.2f}s")
        except httpx.TransportError as e:            # refused, reset, DNS
            raise ServerError(0) from e

        if r.status_code == 429:
            raise RateLimited(_retry_after_s(r.headers.get("Retry-After")))
        if r.status_code >= 400:
            raise ServerError(r.status_code, _retry_after_s(r.headers.get("Retry-After")))
        return r.json()

    __call__ = send_chat

    async def aclose(self) -> None:
        await self._client.aclose()


def _retry_after_s(value: Optional[str]) -> Optional[float]:
    """Retry-After in seconds; the HTTP-date form is treated as absent."""
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None
