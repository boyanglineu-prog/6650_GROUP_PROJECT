"""Concierge service entry point and wiring.

Run from ``concierge-service/``:  uvicorn app.main:app --reload

Until the shared Queue/Worker and its per-job event log exist, ``app`` has no
JobQueue / JobEventBus and the job endpoints return 503. Until the shared LLM
Gateway exists, there is no ``AgentLLM`` to pass to ``build_orchestrator``.

Worker side (shared worker, once integrated), per job:
    await run_concierge_job(job, orchestrator, job_event_bus)   # app/agent/job_runner.py
"""

from __future__ import annotations

from fastapi import FastAPI

from app.agent.context_builder import ContextBuilder, ContextLimits
from app.agent.llm import AgentLLM
from app.agent.orchestrator import (
    AgentLimits,
    ConciergeOrchestrator,
    ToolContextFactory,
    ToolExecutor,
)
from app.api.job_events import JobEventBus
from app.api.job_queue import JobQueue
from app.api.routes import router
from app.memory.history import ConversationHistory
from app.retrieval.resort_rag import ResortRetriever


def build_orchestrator(
    llm: AgentLLM,
    *,
    history: ConversationHistory,
    retriever: ResortRetriever,
    registry: ToolExecutor,
    tool_context: ToolContextFactory,
    context_limits: ContextLimits | None = None,
    agent_limits: AgentLimits | None = None,
) -> ConciergeOrchestrator:
    """Factory for the worker side.

    INTEGRATION POINT: the shared worker calls this with an ``AgentLLM`` adapted
    from the shared LLM Gateway, then ``run_concierge_job(job, orchestrator,
    events)`` per job.

    Everything is required (no in-memory fallback in production):

        history = PostgresConversationHistory.from_env(); await history.open()
        retriever = await create_resort_retriever(RagConfig.from_env(), pool=history.pool)
        registry = ToolRegistry(ski_api_client)        # shared Tool Layer (ski_agent)
        orchestrator = build_orchestrator(llm, history=history, retriever=retriever,
                                          registry=registry, tool_context=make_tool_context)

    ``registry`` is the shared async ``ski_agent.tools.tool_registry.ToolRegistry``;
    this registers the Concierge's ``search_resort_info`` RAG tool in it (once:
    registering twice raises). ``tool_context(job, job_deadline_s)`` builds the
    shared ``ToolContext`` (its ``Job`` and ``Deadline``) for each job.
    """
    # imported here so the API process (create_app) does not need the shared package
    from app.tools.resort_info_tool import register_resort_info_tool

    context_builder = ContextBuilder(context_limits)
    register_resort_info_tool(registry, retriever,
                              max_documents=context_builder.limits.max_documents)
    return ConciergeOrchestrator(
        llm=llm,
        registry=registry,
        tool_context=tool_context,
        history=history,
        context_builder=context_builder,
        limits=agent_limits,
    )


def create_app(
    job_queue: JobQueue | None = None, job_events: JobEventBus | None = None
) -> FastAPI:
    app = FastAPI(title="SkiTrak Concierge Service", version="0.3.0")
    # None -> 503 until the shared queue / event log are integrated.
    app.state.job_queue = job_queue
    app.state.job_events = job_events
    app.include_router(router)
    return app


app = create_app()
