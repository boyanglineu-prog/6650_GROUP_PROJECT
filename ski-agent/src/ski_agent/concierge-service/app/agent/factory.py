"""Builds the Concierge orchestrator for the worker (ski_agent/worker/concierge_adapter.py).

The worker is the only runtime entry point; this module imports no web framework.
"""

from __future__ import annotations

from app.agent.context_builder import ContextBuilder, ContextLimits
from app.agent.llm import AgentLLM
from app.agent.orchestrator import (
    AgentLimits,
    ConciergeOrchestrator,
    ToolContextFactory,
    ToolExecutor,
)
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

    INTEGRATION POINT: the worker calls this with an ``AgentLLM`` adapted from the
    shared LLM Gateway (``ResilientAgentLlm``), then ``orchestrator.run(job)`` per job.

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
    # imported here so that importing this module does not need the shared package (ski_agent.tools)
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
