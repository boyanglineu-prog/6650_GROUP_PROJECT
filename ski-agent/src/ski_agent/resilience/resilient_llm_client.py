"""The only way the agents call the model: breaker + per-call timeout + retry + cost metering around ONE send_chat.

    agent (concierge agent loop, recap_handler)
        -> await ResilientLlmClient.chat(messages, deadline, meter, tools=None)
            -> await send_chat(messages, tools, timeout_s)     # llm_api: one attempt, no retry, no fallback

Async, like the rest of the job path: retry waits use asyncio.sleep, so a waiting job never blocks the event loop.
The breaker keeps its threading.Lock (nothing awaits while holding it), so it can still be shared across threads.

Mock LLM facts this relies on (course tools/mock-llm/mock_llm.py):
- response: choices[0].message {content, tool_calls}, usage {prompt_tokens, completion_tokens, estimated_cost_usd}
- 429 (Retry-After: 1) and 500 are returned at once, before any "generation", and cost nothing
- latency 0.8-1.2 s, 5% tail at 6 s by default: a 3 s timeout cuts about 5% of healthy calls (a stated tradeoff)
"""
from __future__ import annotations

import asyncio
import logging
import threading
from collections import Counter
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List, Optional

from ski_agent.contracts.errors import (CallTimeout, LlmUnavailable, RateLimited, ServerError, TransientError)
from ski_agent.contracts.job import UsageMeter
from ski_agent.contracts.job_handler import SendChat
from ski_agent.resilience.circuit_breaker import CircuitBreaker
from ski_agent.resilience.deadline import Deadline
from ski_agent.resilience.retry_policy import RetryPolicy

log = logging.getLogger(__name__)

MIN_USEFUL_TIMEOUT_S = 0.3   # below this, a model call cannot finish: do not start it


@dataclass
class LlmReply:
    content: Optional[str]
    tool_calls: Optional[List[Dict[str, Any]]]
    finish_reason: Optional[str]


class ResilientLlmClient:
    def __init__(self, send_chat: SendChat, breaker: CircuitBreaker, retry: RetryPolicy = RetryPolicy(),
                 per_call_timeout_s: float = 3.0, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep):
        self._send = send_chat
        self._breaker = breaker
        self._retry = retry
        self._timeout = per_call_timeout_s
        self._sleep = sleep
        self._lock = threading.Lock()
        self._outcomes: Counter = Counter()   # process-wide: ok, llm_timeout, rate_limited, ... (per attempt)
        self._give_ups: Counter = Counter()   # process-wide: why chat() raised LlmUnavailable

    @property
    def breaker(self) -> CircuitBreaker:
        return self._breaker

    async def chat(self, messages: List[Dict[str, Any]], deadline: Deadline, meter: UsageMeter,
             tools: Optional[List[Dict[str, Any]]] = None) -> LlmReply:
        """One logical model call: a reply, or LlmUnavailable(reason). Never raises a transport error."""
        attempt = 0
        while True:
            attempt += 1
            if not self._breaker.allow():
                raise self._give_up("circuit_open")
            timeout = deadline.cap(self._timeout)
            if timeout < MIN_USEFUL_TIMEOUT_S:
                self._breaker.release()
                raise self._give_up("deadline")

            outcome = await self._attempt(messages, tools, timeout)
            if isinstance(outcome, _Success):
                meter.llm_calls += 1
                meter.tokens_in += int(outcome.usage.get("prompt_tokens") or 0)
                meter.tokens_out += int(outcome.usage.get("completion_tokens") or 0)
                meter.cost_usd += float(outcome.usage.get("estimated_cost_usd") or 0.0)
                return outcome.reply

            delay = self._retry.should_retry(attempt, outcome.error, deadline.remaining())
            if delay is None:
                raise self._give_up(outcome.reason)
            meter.retries += 1
            await self._sleep(delay)

    def stats(self) -> Dict[str, Any]:
        """For metrics: attempt outcomes, give-up reasons and the breaker state."""
        with self._lock:
            return {"attempts": dict(self._outcomes), "give_ups": dict(self._give_ups),
                    "breaker": self._breaker.snapshot()}

    # ---- internals ----
    async def _attempt(self, messages, tools, timeout) -> "_Success | _Failure":
        """One send. The breaker is always told the outcome (success, failure, or release for a 429 that does not count)."""
        try:
            resp = await self._send(messages, tools, timeout)
            reply, usage = _parse(resp)
        except CallTimeout as e:
            self._breaker.record_failure()
            return _Failure(self._count("llm_timeout"), e)
        except RateLimited as e:
            if self._breaker.cfg.count_rate_limit:
                self._breaker.record_failure()
            else:
                self._breaker.release()
            return _Failure(self._count("rate_limited"), e)
        except ServerError as e:
            self._breaker.record_failure()
            return _Failure(self._count("llm_error"), e)
        except (KeyError, IndexError, TypeError, ValueError) as e:   # a 200 we cannot read: a server fault
            self._breaker.record_failure()
            log.warning("unreadable model response: %r", e)
            return _Failure(self._count("llm_error"), ServerError(200))
        except BaseException:
            # A bug in send_chat, or the job was cancelled (CancelledError is not an Exception): either way, do not
            # leave a half-open probe slot taken, or the breaker would stay open for good.
            self._breaker.release()
            raise
        self._breaker.record_success()
        self._count("ok")
        return _Success(reply, usage)

    def _count(self, outcome: str) -> str:
        with self._lock:
            self._outcomes[outcome] += 1
        return outcome

    def _give_up(self, reason: str) -> LlmUnavailable:
        with self._lock:
            self._give_ups[reason] += 1
        return LlmUnavailable(reason)


@dataclass
class _Success:
    reply: LlmReply
    usage: Dict[str, Any]


@dataclass
class _Failure:
    reason: str
    error: TransientError


def _parse(resp: Dict[str, Any]):
    msg = resp["choices"][0]["message"]
    reply = LlmReply(content=msg.get("content"), tool_calls=msg.get("tool_calls"),
                     finish_reason=resp["choices"][0].get("finish_reason"))
    usage = resp.get("usage") or {}
    return reply, usage
