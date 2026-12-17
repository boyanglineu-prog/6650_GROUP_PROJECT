"""Consumes job messages from a RabbitMQ queue and runs up to `prefetch` of them at once.

Each message goes through JobProcessor, then is acked, or requeued when the processor asks for a retry.
On stop: no new messages, running jobs finish, then the connection closes (unacked messages return to the queue).
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable, Dict, Optional, Set

import aio_pika
from aio_pika.abc import AbstractIncomingMessage

from ski_agent.worker.job_processor import JobProcessor, Processed, Verdict

log = logging.getLogger(__name__)

JOBS_QUEUE = "concierge.jobs"
RESULTS_EXCHANGE = "concierge.results"


class MqJobConsumer:
    def __init__(self, processor: JobProcessor, amqp_url: str, queue: str = JOBS_QUEUE,
                 results_exchange: str = RESULTS_EXCHANGE, prefetch: int = 8, retry_delay_s: float = 1.0,
                 drain_timeout_s: float = 20.0, on_processed: Optional[Callable[[Processed], None]] = None):
        self._processor = processor
        self._on_processed = on_processed        # called once per message, e.g. JobLog.record
        self._url = amqp_url
        self._queue_name = queue
        self._exchange_name = results_exchange
        self._prefetch = prefetch
        self._retry_delay_s = retry_delay_s      # pause before a requeue
        self._drain_timeout_s = drain_timeout_s
        self._exchange: Optional[aio_pika.abc.AbstractExchange] = None
        self._queue: Optional[aio_pika.abc.AbstractQueue] = None
        self._in_flight: Set[asyncio.Task] = set()

    @property
    def in_flight(self) -> int:
        """Jobs running now."""
        return len(self._in_flight)

    @property
    def prefetch(self) -> int:
        return self._prefetch

    async def queue_depth(self) -> Optional[int]:
        """Messages waiting in the queue (not counting the ones delivered and not yet acked); None before connecting."""
        if self._queue is None:
            return None
        return (await self._queue.declare()).message_count

    async def run(self, stop: asyncio.Event) -> None:
        connection = await aio_pika.connect_robust(self._url)     # reconnects after a broker restart
        try:
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=self._prefetch)
            queue = self._queue = await channel.declare_queue(self._queue_name, durable=True)
            self._exchange = await channel.declare_exchange(self._exchange_name, aio_pika.ExchangeType.DIRECT,
                                                            durable=False)
            tag = await queue.consume(self._on_message)
            log.info("consuming %s with prefetch %d", self._queue_name, self._prefetch)

            await stop.wait()
            log.info("stopping: no new jobs, waiting for %d running", len(self._in_flight))
            await queue.cancel(tag)
            if self._in_flight:
                await asyncio.wait(set(self._in_flight), timeout=self._drain_timeout_s)
            for task in list(self._in_flight):   # past the drain timeout
                task.cancel()
        finally:
            await connection.close()

    async def _on_message(self, message: AbstractIncomingMessage) -> None:
        task = asyncio.ensure_future(self._handle(message))     # one task per message
        self._in_flight.add(task)
        task.add_done_callback(self._in_flight.discard)

    async def _handle(self, message: AbstractIncomingMessage) -> None:
        try:
            p = await self._processor.process(message.body, self._publish)
        except Exception:
            log.exception("processing a message failed")
            p = Processed(Verdict.RETRY, "worker_error")
        _log(p)
        if self._on_processed is not None:
            try:
                self._on_processed(p)
            except Exception:
                log.exception("recording the job's metrics failed")
        if p.verdict is Verdict.ACK:
            await message.ack()
        else:
            await asyncio.sleep(self._retry_delay_s)
            await message.nack(requeue=True)

    async def _publish(self, routing_key: str, body: Dict[str, Any]) -> None:
        assert self._exchange is not None
        await self._exchange.publish(
            aio_pika.Message(json.dumps(body).encode(), content_type="application/json"), routing_key=routing_key)


def _log(p: Processed) -> None:
    r = p.result
    log.info("job %s kind=%s outcome=%s degraded=%s reason=%s wait_ms=%s run_s=%.2f",
             p.job.job_id if p.job else "-", p.job.kind if p.job else "-", p.outcome,
             r.degraded if r else None, (r.fallback_reason or r.error) if r else None, p.queue_wait_ms, p.latency_s)
