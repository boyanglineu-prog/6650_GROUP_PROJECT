import asyncio
import random
import time

import pytest

from ski_agent.shared.errors import CallTimeout, LlmUnavailable, RateLimited, ServerError
from ski_agent.shared.job import UsageMeter
from ski_agent.gateway.circuit_breaker import CLOSED, HALF_OPEN, OPEN, BreakerConfig, CircuitBreaker
from ski_agent.shared.deadline import Deadline
from ski_agent.gateway.resilient_llm_client import ResilientLlmClient
from ski_agent.shared.retry_policy import RetryPolicy

NO_JITTER = RetryPolicy(jitter=0.0)


# ---------------- Deadline ----------------
def test_deadline_counts_queue_time():
    created = int(time.time() * 1000) - 10_000          # accepted 10 s ago
    d = Deadline.from_created_ms(created, sla_s=12.0)
    assert 1.5 < d.remaining() <= 2.0
    assert d.cap(3.0) <= 2.0


def test_deadline_already_expired_and_missing_created():
    assert Deadline.from_created_ms(int(time.time() * 1000) - 20_000).expired()
    assert 11.5 < Deadline.from_created_ms(None).remaining() <= 12.0


# ---------------- RetryPolicy ----------------
def test_backoff_doubles_and_caps():
    p = RetryPolicy(base_delay_s=0.2, max_delay_s=0.5, jitter=0.0, max_attempts=10)
    assert [p.delay_for(a, ServerError(500)) for a in (1, 2, 3, 4)] == [0.2, 0.4, 0.5, 0.5]


def test_retry_after_wins_over_backoff():
    assert NO_JITTER.delay_for(1, RateLimited(1.0)) == 1.0
    assert NO_JITTER.delay_for(1, ServerError(503, retry_after_s=5.0)) == 5.0


def test_gives_up_on_attempts_and_on_deadline():
    p = RetryPolicy(max_attempts=3, jitter=0.0)
    assert p.should_retry(3, ServerError(500), remaining_s=10) is None
    assert p.should_retry(1, RateLimited(1.0), remaining_s=0.8) is None   # waiting 1 s would pass the deadline
    assert p.should_retry(1, RateLimited(1.0), remaining_s=5) == 1.0


def test_jitter_stays_in_bounds():
    p = RetryPolicy(base_delay_s=1.0, max_delay_s=10, jitter=0.5, rng=random.Random(1))
    for _ in range(200):
        assert 0.5 <= p.delay_for(1, ServerError(500)) <= 1.5


# ---------------- CircuitBreaker ----------------
class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_breaker_opens_on_failure_rate_not_streak():
    b = CircuitBreaker(BreakerConfig(window=10, min_calls=10, failure_rate=0.5), clock=Clock())
    for i in range(10):                    # alternate: never 2 failures in a row, but 50% fail
        b.record_failure() if i % 2 == 1 else b.record_success()   # the rate is checked when a failure arrives
    assert b.state == OPEN
    assert not b.allow()


def test_breaker_needs_min_calls():
    b = CircuitBreaker(BreakerConfig(window=20, min_calls=10, failure_rate=0.5), clock=Clock())
    for _ in range(9):
        b.record_failure()
    assert b.state == CLOSED


def test_breaker_half_open_single_probe_then_close():
    clock = Clock()
    b = CircuitBreaker(BreakerConfig(window=4, min_calls=4, failure_rate=0.5, open_s=5), clock=clock)
    for _ in range(4):
        b.record_failure()
    assert b.state == OPEN
    clock.t = 5.0
    assert b.state == HALF_OPEN
    assert b.allow() is True               # the probe
    assert b.allow() is False              # only one probe at a time
    b.record_success()
    assert b.state == CLOSED and b.snapshot()["calls_in_window"] == 0


def test_breaker_failed_probe_reopens():
    clock = Clock()
    b = CircuitBreaker(BreakerConfig(window=4, min_calls=4, failure_rate=0.5, open_s=5), clock=clock)
    for _ in range(4):
        b.record_failure()
    clock.t = 5.0
    assert b.allow()
    b.record_failure()
    assert b.state == OPEN
    clock.t = 9.0
    assert b.state == OPEN                 # the open period restarted at t=5


def test_release_frees_probe_slot():
    clock = Clock()
    b = CircuitBreaker(BreakerConfig(window=2, min_calls=2, failure_rate=0.5, open_s=1), clock=clock)
    b.record_failure(); b.record_failure()
    clock.t = 1.0
    assert b.allow()
    b.release()                            # e.g. a 429 that does not count
    assert b.allow()


# ---------------- ResilientLlmClient ----------------
def ok_response(content="narrative", pt=100, ct=29, cost=0.000735):
    return {"choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": pt, "completion_tokens": ct, "estimated_cost_usd": cost}}


class ScriptedSend:
    """Plays a script of outcomes: a dict is returned, an exception is raised."""

    def __init__(self, *script):
        self.script = list(script)
        self.timeouts = []

    async def __call__(self, messages, tools, timeout):
        self.timeouts.append(timeout)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def run(coro):
    """ResilientLlmClient.chat is a coroutine: drive it to the end on a fresh event loop."""
    return asyncio.run(coro)


def client(send, breaker=None, **kw):
    sleeps = []

    async def sleep(s):          # record the wait instead of waiting
        sleeps.append(s)

    c = ResilientLlmClient(send, breaker or CircuitBreaker(clock=Clock()), retry=NO_JITTER, sleep=sleep, **kw)
    return c, sleeps


def test_success_fills_meter():
    c, _ = client(ScriptedSend(ok_response()))
    m = UsageMeter()
    reply = run(c.chat([{"role": "user", "content": "hi"}], Deadline.after(10), m))
    assert reply.content == "narrative"
    assert (m.llm_calls, m.retries, m.tokens_in, m.tokens_out) == (1, 0, 100, 29)
    assert m.cost_usd == pytest.approx(0.000735)


def test_timeout_then_success_retries_once():
    c, sleeps = client(ScriptedSend(CallTimeout(), ok_response()))
    m = UsageMeter()
    run(c.chat([], Deadline.after(10), m))
    assert (m.llm_calls, m.retries) == (1, 1)
    assert sleeps == [0.2]


def test_429_waits_retry_after():
    c, sleeps = client(ScriptedSend(RateLimited(1.0), ok_response()))
    run(c.chat([], Deadline.after(10), UsageMeter()))
    assert sleeps == [1.0]


def test_gives_up_with_reason_after_max_attempts():
    c, _ = client(ScriptedSend(ServerError(500), ServerError(500), ServerError(500)))
    m = UsageMeter()
    with pytest.raises(LlmUnavailable) as e:
        run(c.chat([], Deadline.after(10), m))
    assert e.value.reason == "llm_error"
    assert (m.llm_calls, m.retries, m.cost_usd) == (0, 2, 0.0)


def test_open_breaker_makes_no_call():
    b = CircuitBreaker(BreakerConfig(window=2, min_calls=2), clock=Clock())
    b.record_failure(); b.record_failure()
    send = ScriptedSend()
    c, _ = client(send, breaker=b)
    with pytest.raises(LlmUnavailable) as e:
        run(c.chat([], Deadline.after(10), UsageMeter()))
    assert e.value.reason == "circuit_open"
    assert send.timeouts == []


def test_timeout_is_capped_by_deadline_and_tiny_budget_gives_up():
    send = ScriptedSend(ok_response())
    c, _ = client(send, per_call_timeout_s=3.0)
    run(c.chat([], Deadline.after(1.0), UsageMeter()))
    assert send.timeouts[0] <= 1.0
    with pytest.raises(LlmUnavailable) as e:
        run(c.chat([], Deadline.after(0.1), UsageMeter()))
    assert e.value.reason == "deadline"


def test_429_does_not_trip_breaker_by_default():
    b = CircuitBreaker(BreakerConfig(window=4, min_calls=4, failure_rate=0.5), clock=Clock())
    c, _ = client(ScriptedSend(*[RateLimited(0.0)] * 6), breaker=b)
    for _ in range(2):
        with pytest.raises(LlmUnavailable):
            run(c.chat([], Deadline.after(10), UsageMeter()))
    assert b.state == CLOSED


def test_unreadable_200_is_an_error():
    c, _ = client(ScriptedSend({"nope": 1}, ok_response()))
    m = UsageMeter()
    run(c.chat([], Deadline.after(10), m))
    assert m.retries == 1
    assert c.stats()["attempts"] == {"llm_error": 1, "ok": 1}


def test_cancelled_probe_frees_the_slot():
    clock = Clock()
    b = CircuitBreaker(BreakerConfig(window=2, min_calls=2, failure_rate=0.5, open_s=1), clock=clock)
    b.record_failure(); b.record_failure()
    clock.t = 1.0                                   # half-open: one probe may go out

    async def hang(messages, tools, timeout):
        await asyncio.sleep(10)

    c, _ = client(hang, breaker=b)

    async def cancel_the_probe():
        task = asyncio.ensure_future(c.chat([], Deadline.after(10), UsageMeter()))
        await asyncio.sleep(0)                      # the probe is now in flight
        task.cancel()                               # e.g. the worker's job timeout
        with pytest.raises(asyncio.CancelledError):
            await task

    run(cancel_the_probe())
    assert b.state == HALF_OPEN and b.allow()       # the slot was released, another call can probe
