"""Run the worker:  PYTHONPATH=src python -m ski_agent.worker

Settings (environment):
    RABBITMQ_URL               amqp://user:password@host:5672/            required
    AGENT_DB_DSN               postgresql://user:password@host:5432/ski   required
    SKI_API_BASE_URL           http://<ALB_DNS>/ski-servlet               required (the stats and leaderboard tools)
    LLM_BASE_URL, LLM_MODEL, LLM_API_KEY                                   the model (gateway/llm_api.py)
    WORKER_PREFETCH            jobs run at once by this process           default 8
    JOBS_QUEUE                 the queue consumed                         default concierge.jobs
    BREAKER_COUNT_RATE_LIMIT   1 = a 429 counts as a breaker failure      default 0
    WORKER_KINDS               job kinds handled                          default recap,ask
    RAG_BACKEND, RAG_*         resort search for "ask" (concierge-service/app/retrieval/config.py)
    METRICS_DIR                where jobs-*.jsonl and samples-*.jsonl go; empty = off   default logs
    METRICS_SAMPLE_S           seconds between samples                    default 2
"""
from __future__ import annotations

import asyncio
import logging
import os
import signal
from contextlib import AsyncExitStack

from ski_agent.gateway.circuit_breaker import BreakerConfig, CircuitBreaker
from ski_agent.gateway.llm_api import LlmApi
from ski_agent.gateway.resilient_llm_client import ResilientLlmClient
from ski_agent.recap_service.recap_handler import RecapHandler
from ski_agent.recap_service.recap_store import PostgresRecapStore
from ski_agent.tools.ski_api_client import SkiApiClient
from ski_agent.tools.tool_registry import ToolRegistry
from ski_agent.worker.job_processor import JobProcessor
from ski_agent.worker.job_store import JobStore
from ski_agent.worker.metrics import JobLog, MetricsFiles, Sampler
from ski_agent.worker.mq_job_consumer import JOBS_QUEUE, MqJobConsumer

log = logging.getLogger("ski_agent.worker")


async def add_concierge(handlers, env, llm, tools, exits: AsyncExitStack) -> None:
    from ski_agent.worker.concierge_adapter import build_concierge_adapter   # puts concierge-service on sys.path
    from app.memory.postgres_history import PostgresConversationHistory, PostgresHistoryConfig
    from app.retrieval.config import RagConfig, create_resort_retriever

    history = PostgresConversationHistory(PostgresHistoryConfig(url=env["AGENT_DB_DSN"]))
    await history.open()
    exits.push_async_callback(history.close)
    retriever = await create_resort_retriever(RagConfig.from_env(env), pool=history.pool)
    handlers["ask"] = build_concierge_adapter(llm, tools, history, retriever)


async def main() -> None:
    env = os.environ
    kinds = {k.strip() for k in env.get("WORKER_KINDS", "recap,ask").split(",") if k.strip()}
    async with AsyncExitStack() as exits:
        store = await JobStore.from_env()
        exits.push_async_callback(store.close)
        await store.check_table()
        llm_api = LlmApi.from_env()
        exits.push_async_callback(llm_api.aclose)
        breaker = CircuitBreaker(BreakerConfig(count_rate_limit=env.get("BREAKER_COUNT_RATE_LIMIT", "0") == "1"))
        llm = ResilientLlmClient(llm_api, breaker)
        tools = ToolRegistry(SkiApiClient(env["SKI_API_BASE_URL"]))
        handlers = {}
        if "recap" in kinds:
            recap_store = PostgresRecapStore(env["AGENT_DB_DSN"])
            exits.callback(recap_store.close)
            await asyncio.to_thread(recap_store.create_table)
            handlers["recap"] = RecapHandler(tools, llm, recap_store)
        if "ask" in kinds:
            await add_concierge(handlers, env, llm, tools, exits)
        log.info("handling %s", ", ".join(sorted(handlers)))
        files = None
        if env.get("METRICS_DIR", "logs"):
            files = MetricsFiles(env.get("METRICS_DIR", "logs"))
            exits.callback(files.close)
            log.info("metrics: %s, %s", files.jobs_path, files.samples_path)
        consumer = MqJobConsumer(JobProcessor(store, handlers), env["RABBITMQ_URL"],
                                 queue=env.get("JOBS_QUEUE", JOBS_QUEUE),
                                 prefetch=int(env.get("WORKER_PREFETCH", "8")),
                                 on_processed=JobLog(files).record if files else None)

        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, stop.set)
        async def consume() -> None:
            try:
                await consumer.run(stop)
            finally:
                stop.set()                       # the sampler stops with the consumer

        tasks = [consume()]
        if files:
            tasks.append(Sampler(files, consumer.queue_depth, lambda: consumer.in_flight, llm.stats,
                                 consumer.prefetch, float(env.get("METRICS_SAMPLE_S", "2"))).run(stop))
        await asyncio.gather(*tasks)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main())
