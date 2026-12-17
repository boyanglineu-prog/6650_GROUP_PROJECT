"""MqJobConsumer against a real RabbitMQ. Skipped unless AGENT_TEST_AMQP_URL is set:

    AGENT_TEST_AMQP_URL="amqp://guest:guest@127.0.0.1:5672/" \
        .venv/bin/python -m pytest tests/worker/test_mq_job_consumer.py
"""
import asyncio
import json
import os
import time
import uuid

import pytest

from ski_agent.shared.job import JobResult
from ski_agent.worker.job_processor import JobProcessor
from ski_agent.worker.job_store import JobRow

AMQP = os.environ.get("AGENT_TEST_AMQP_URL")
pytestmark = pytest.mark.skipif(not AMQP, reason="AGENT_TEST_AMQP_URL not set")

if AMQP:
    import aio_pika
    from ski_agent.worker.mq_job_consumer import RESULTS_EXCHANGE, MqJobConsumer


class Store:
    """Every job id has a queued row. begin_failures: how many begin() calls fail first (database down)."""

    def __init__(self, begin_failures=0):
        self.status = {}
        self.begin_failures = begin_failures
        self.begins = 0

    async def begin(self, job_id):
        self.begins += 1
        if self.begin_failures > 0:
            self.begin_failures -= 1
            raise RuntimeError("db down")
        found = self.status.get(job_id, "queued")
        self.status[job_id] = "running" if found == "queued" else found
        return JobRow(found, 0)

    async def finish(self, job_id, result):
        if self.status.get(job_id) not in ("queued", "running"):
            return False
        self.status[job_id] = result.status
        return True


class SlowHandler:
    """Takes delay_s per job and records the most jobs that ran at the same time."""

    def __init__(self, delay_s):
        self.delay_s, self.running, self.max_running = delay_s, 0, 0

    async def handle(self, job, deadline):
        self.running += 1
        self.max_running = max(self.max_running, self.running)
        try:
            await asyncio.sleep(self.delay_s)
        finally:
            self.running -= 1
        return JobResult(status="done", answer=f"recap of skier {job.skier_id}")


async def scenario(store, handler, n_jobs, prefetch, stop_after, retry_delay_s=1.0):
    """Publish n_jobs and consume until stop_after(answers, elapsed_s). Returns answers, wall time, messages left."""
    queue_name = f"test.jobs.{uuid.uuid4().hex[:8]}"
    server_id = f"server-{uuid.uuid4().hex[:8]}"
    conn = await aio_pika.connect_robust(AMQP)
    async with conn:
        ch = await conn.channel()
        jobs_q = await ch.declare_queue(queue_name, durable=True)
        results = await ch.declare_exchange(RESULTS_EXCHANGE, aio_pika.ExchangeType.DIRECT, durable=False)
        answers_q = await ch.declare_queue("", exclusive=True)
        await answers_q.bind(results, routing_key=server_id)
        for i in range(n_jobs):
            body = {"jobId": f"job-{i}", "kind": "recap", "skierID": i + 1, "serverId": server_id}
            await ch.default_exchange.publish(aio_pika.Message(json.dumps(body).encode()), routing_key=queue_name)

        answers = []

        async def on_answer(m):
            async with m.process():
                answers.append(json.loads(m.body))
        await answers_q.consume(on_answer)

        consumer = MqJobConsumer(JobProcessor(store, {"recap": handler}), AMQP, queue=queue_name,
                                 prefetch=prefetch, retry_delay_s=retry_delay_s)
        stop = asyncio.Event()
        t0 = time.monotonic()
        run = asyncio.ensure_future(consumer.run(stop))
        while not stop_after(answers, time.monotonic() - t0):
            await asyncio.sleep(0.02)
        stop.set()
        await asyncio.wait_for(run, 10)
        wall = time.monotonic() - t0
        await asyncio.sleep(0.2)                         # let the last answers arrive
        left = (await ch.declare_queue(queue_name, durable=True, passive=True)).declaration_result.message_count
        await jobs_q.delete(if_unused=False, if_empty=False)
        return answers, wall, left


def test_prefetch_bounds_concurrency_and_every_job_is_answered_once():
    store, handler = Store(), SlowHandler(0.4)
    answers, wall, left = asyncio.run(scenario(store, handler, n_jobs=9, prefetch=3,
                                               stop_after=lambda a, t: len(a) >= 9 or t > 10))
    assert handler.max_running == 3                       # never more than prefetch at once
    assert sorted(a["jobId"] for a in answers) == sorted(f"job-{i}" for i in range(9))
    assert all(a["status"] == "done" for a in answers)
    assert 1.1 < wall < 3.0                               # 9 jobs x 0.4 s / 3 at once = 1.2 s, not 3.6 s
    assert left == 0                                      # all acked


def test_database_failure_requeues_then_the_job_completes():
    store = Store(begin_failures=1)
    answers, _, left = asyncio.run(scenario(store, SlowHandler(0.0), n_jobs=1, prefetch=1, retry_delay_s=0.1,
                                            stop_after=lambda a, t: len(a) >= 1 or t > 10))
    assert store.begins == 2 and [a["jobId"] for a in answers] == ["job-0"] and left == 0


def test_stop_lets_running_jobs_finish():
    store, handler = Store(), SlowHandler(0.5)
    answers, _, left = asyncio.run(scenario(store, handler, n_jobs=2, prefetch=2,
                                            stop_after=lambda a, t: handler.max_running == 2))
    assert len(answers) == 2 and left == 0                # stopped mid-job: both still finished and acked
