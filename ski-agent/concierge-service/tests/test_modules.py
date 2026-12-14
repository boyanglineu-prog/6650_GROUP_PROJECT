"""Unit tests for the Stub modules: history, retrieval."""

from app.memory.history import InMemoryConversationHistory
from app.retrieval.resort_rag import StubResortRetriever


async def test_history_returns_recent_messages_oldest_first():
    h = InMemoryConversationHistory()
    for i in range(3):
        await h.append_turn("c1", 7, f"job-{i}", f"q{i}", f"a{i}")
    recent = await h.get_recent("c1", 7, limit=3)
    assert [m.content for m in recent] == ["a1", "q2", "a2"]


async def test_history_isolates_conversations_and_handles_unknown():
    h = InMemoryConversationHistory()
    await h.append_turn("c1", 7, "job-1", "hi", "hello")
    assert await h.get_recent("c2", 7, limit=5) == []
    assert await h.get_recent("c1", 7, limit=0) == []


async def test_retriever_respects_top_k_and_ranks():
    docs = await StubResortRetriever().search("Which trails are good for beginners?", top_k=2)
    assert len(docs) == 2
    assert docs[0].doc_id == "stub-trail-001"  # matches trails + beginners
    assert all(d.source == "stub" for d in docs)
    assert docs[0].score >= docs[1].score


async def test_retriever_returns_nothing_for_unrelated_query():
    assert await StubResortRetriever().search("hello there", top_k=3) == []
