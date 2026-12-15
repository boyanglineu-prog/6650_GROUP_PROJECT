"""Unit tests for the in-memory Conversation History."""

from app.memory.history import InMemoryConversationHistory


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
