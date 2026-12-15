from __future__ import annotations

import pytest

from tests import shared_tool_layer

shared_tool_layer.install()  # before anything imports ski_agent.* (see the module docstring)

from ski_agent.contracts.job import Job  # noqa: E402
from ski_agent.resilience.deadline import Deadline  # noqa: E402
from ski_agent.tools.tool_registry import ToolContext, ToolRegistry  # noqa: E402
from ski_agent.tools.tool_specs import GET_RESORT_LEADERBOARD, GET_SKIER_STATS  # noqa: E402

from app.agent.context_builder import ContextBuilder, ContextLimits  # noqa: E402
from app.agent.orchestrator import AgentLimits, ConciergeOrchestrator  # noqa: E402
from app.memory.history import InMemoryConversationHistory, parse_skier_id  # noqa: E402
from app.models.schemas import ConciergeJob  # noqa: E402
from app.retrieval.config import DEFAULT_CORPUS_DIR  # noqa: E402
from app.retrieval.corpus import load_corpus  # noqa: E402
from app.retrieval.resort_rag import InMemoryResortRetriever, ResortRetriever, parse_resort_id  # noqa: E402
from app.tools.resort_info_tool import SEARCH_RESORT_INFO, register_resort_info_tool  # noqa: E402
from tests.fakes import HashingEmbedder  # noqa: E402
from tests.shared_tool_layer import FakeSkiApi  # noqa: E402

# tool names as the shared registry defines them
STATS = GET_SKIER_STATS
LEADERBOARD = GET_RESORT_LEADERBOARD
SEARCH = SEARCH_RESORT_INFO

TRUSTED_SKIER = "42"  # numeric: history stores skier_id as INT like the Java tables
TRUSTED_RESORT = "1"   # as the job/API carries it (string of digits)
TRUSTED_RESORT_ID = 1  # what tools receive: the shared Job.resort_id, an int 1..10


class SpyRetriever:
    """Records what the tool asked for, then delegates to a real retriever."""

    def __init__(self, inner: ResortRetriever) -> None:
        self.inner = inner
        self.queries: list[tuple[str, int]] = []
        self.resort_ids: list[int | None] = []

    async def search(self, query, top_k, *, resort_id=None):
        self.queries.append((query, top_k))
        self.resort_ids.append(resort_id)
        return await self.inner.search(query, top_k, resort_id=resort_id)


@pytest.fixture(scope="session")
def corpus_retriever() -> InMemoryResortRetriever:
    """The real corpus files, embedded once per session with the test embedder (no model)."""
    return InMemoryResortRetriever(load_corpus(DEFAULT_CORPUS_DIR), HashingEmbedder())


class SpyHistory(InMemoryConversationHistory):
    def __init__(self) -> None:
        super().__init__()
        self.reads: list[tuple[str, int, int]] = []

    async def get_recent(self, conversation_id, skier_id, limit):
        self.reads.append((conversation_id, skier_id, limit))
        return await super().get_recent(conversation_id, skier_id, limit)


def make_job(question: str = "Which trail should I try next?", **kw) -> ConciergeJob:
    defaults = dict(job_id="job-1", conversation_id="conv-1", question=question,
                    skier_id=TRUSTED_SKIER, resort_id=TRUSTED_RESORT)
    return ConciergeJob(**{**defaults, **kw})


def make_tool_context(job: ConciergeJob, deadline_s: float) -> ToolContext:
    """TEST wiring of ConciergeJob -> shared ToolContext (the real factory belongs to the
    integration that owns the shared Job / Deadline types)."""
    return ToolContext(job=Job(job_id=job.job_id, skier_id=parse_skier_id(job.skier_id),
                               resort_id=parse_resort_id(job.resort_id)),
                       deadline=Deadline(deadline_s))


@pytest.fixture
def stubs(corpus_retriever):
    s = {
        "api": FakeSkiApi(),            # behind the shared registry's built-in tools
        "retriever": SpyRetriever(corpus_retriever),   # a new spy per test: no leaked records
        "history": SpyHistory(),
        "registry": None,               # the last registry make_orchestrator built
    }
    yield s
    s["api"].release.set()              # unblock any hanging worker thread


@pytest.fixture
def make_orchestrator(stubs):
    def _make(llm, *, agent_limits: AgentLimits | None = None,
              context_limits: ContextLimits | None = None) -> ConciergeOrchestrator:
        builder = ContextBuilder(context_limits or ContextLimits(max_history_messages=4,
                                                                 max_documents=2))
        registry = ToolRegistry(stubs["api"])
        register_resort_info_tool(registry, stubs["retriever"],
                                  max_documents=builder.limits.max_documents)
        stubs["registry"] = registry
        return ConciergeOrchestrator(
            llm=llm,
            registry=registry,
            tool_context=make_tool_context,
            history=stubs["history"],
            context_builder=builder,
            limits=agent_limits,
        )
    return _make
