"""PostgreSQL integration tests for PostgresConversationHistory.

Skipped unless CONCIERGE_TEST_DB_URL points at a LOCAL throwaway PostgreSQL 16
(see README "Conversation History: local PostgreSQL"). Refuses any non-local
host so it can never touch the shared EC2 database. Each test empties the
``concierge`` tables first.
"""

from __future__ import annotations

import asyncio
import os
from urllib.parse import urlparse

import psycopg
import pytest

from app.memory.history import (
    ConversationOwnershipError,
    HistoryConflictError,
    HistoryError,
)
from app.memory.postgres_history import PostgresConversationHistory, PostgresHistoryConfig
from tests.conftest import make_job
from tests.fakes import ScriptedLLM, final

TEST_URL = os.environ.get("CONCIERGE_TEST_DB_URL", "")

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not TEST_URL, reason="CONCIERGE_TEST_DB_URL not set (local PostgreSQL)"),
]

if TEST_URL and urlparse(TEST_URL).hostname not in ("localhost", "127.0.0.1", "::1"):
    raise RuntimeError("CONCIERGE_TEST_DB_URL must point at a local database")


def config(**kw) -> PostgresHistoryConfig:
    return PostgresHistoryConfig(url=TEST_URL, **kw)


async def sql(query: str, params=None):
    async with await psycopg.AsyncConnection.connect(TEST_URL, autocommit=True) as conn:
        cur = await conn.execute(query, params)
        return await cur.fetchall() if cur.description else None


@pytest.fixture
async def history():
    h = PostgresConversationHistory(config(pool_size=3))
    await h.open()
    await sql("TRUNCATE concierge.conversation_messages, concierge.conversations RESTART IDENTITY")
    yield h
    await h.close()


async def rows(conversation_id="c1"):
    return await sql("SELECT job_id, role, content FROM concierge.conversation_messages "
                     "WHERE conversation_id = %s ORDER BY id", (conversation_id,))


# schema --------------------------------------------------------------------
async def test_schema_is_idempotent_and_has_the_constraints(history):
    await history.ensure_schema()            # second run: no error
    cons = {name: kind for name, kind in await sql(
        "SELECT conname, contype::text FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace "
        "WHERE n.nspname = 'concierge'")}
    assert cons["conversations_pkey"] == "p"
    assert cons["conversation_messages_pkey"] == "p"
    assert cons["conversation_messages_conversation_fk"] == "f"
    assert cons["conversation_messages_role_check"] == "c"
    assert cons["conversation_messages_turn_unique"] == "u"
    idx = await sql("SELECT indexdef FROM pg_indexes WHERE schemaname = 'concierge' "
                    "AND indexname = 'conversation_messages_recent'")
    assert "(conversation_id, id DESC)" in idx[0][0]
    await history.append_turn("c1", 1, "j0", "q", "a")
    with pytest.raises(psycopg.errors.CheckViolation):
        await sql("INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
                  "VALUES ('c1', 'jx', 'system', 'x')")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        await sql("INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
                  "VALUES ('nope', 'jx', 'user', 'x')")


# 1, 6: persistence across instances, new conversation ---------------------
async def test_persists_across_separate_instances_and_creates_conversation(history):
    await history.append_turn("c1", 42, "j1", "How much vertical?", "12,000 ft.")
    (skier, created, updated), = await sql(
        "SELECT skier_id, created_at, updated_at FROM concierge.conversations WHERE id = 'c1'")
    assert skier == 42 and updated >= created

    async with PostgresConversationHistory(config(pool_size=1)) as other:
        msgs = await other.get_recent("c1", 42, 10)
    assert [(m.role, m.content) for m in msgs] == [
        ("user", "How much vertical?"), ("assistant", "12,000 ft.")]
    assert msgs[0].created_at.tzinfo is not None


async def test_unknown_conversation_returns_empty(history):
    assert await history.get_recent("never-seen", 42, 10) == []


async def test_updated_at_moves_on_each_new_turn(history):
    await history.append_turn("c1", 42, "j1", "q1", "a1")
    (first,), = await sql("SELECT updated_at FROM concierge.conversations WHERE id = 'c1'")
    await asyncio.sleep(0.01)
    await history.append_turn("c1", 42, "j2", "q2", "a2")
    (second,), = await sql("SELECT updated_at FROM concierge.conversations WHERE id = 'c1'")
    assert second > first


# 2, 3: ordering and limit --------------------------------------------------
async def test_chronological_order_and_limit(history):
    for i in range(5):
        await history.append_turn("c1", 42, f"j{i}", f"q{i}", f"a{i}")
    assert [m.content for m in await history.get_recent("c1", 42, 3)] == ["a3", "q4", "a4"]
    assert len(await history.get_recent("c1", 42, 100)) == 10
    assert await history.get_recent("c1", 42, 0) == []


async def test_limit_is_capped_by_max_messages(history):
    async with PostgresConversationHistory(config(pool_size=1, max_messages=4)) as capped:
        for i in range(5):
            await capped.append_turn("c1", 42, f"j{i}", f"q{i}", f"a{i}")
        assert [m.content for m in await capped.get_recent("c1", 42, 1000)] == [
            "q3", "a3", "q4", "a4"]


# 4, 5: isolation and ownership --------------------------------------------
async def test_conversations_are_isolated(history):
    await history.append_turn("c1", 42, "j1", "q-c1", "a-c1")
    await history.append_turn("c2", 42, "j1", "q-c2", "a-c2")   # same job id, other conversation
    assert [m.content for m in await history.get_recent("c1", 42, 10)] == ["q-c1", "a-c1"]
    assert [m.content for m in await history.get_recent("c2", 42, 10)] == ["q-c2", "a-c2"]


async def test_owner_validation_on_read_and_write(history):
    await history.append_turn("c1", 42, "j1", "mine", "mine too")
    with pytest.raises(ConversationOwnershipError):
        await history.get_recent("c1", 7, 10)
    with pytest.raises(ConversationOwnershipError):
        await history.append_turn("c1", 7, "j2", "hijack", "attempt")
    assert [c for _, _, c in await rows()] == ["mine", "mine too"]
    (skier,), = await sql("SELECT skier_id FROM concierge.conversations WHERE id = 'c1'")
    assert skier == 42


# 7: atomicity ---------------------------------------------------------------
async def test_failed_assistant_insert_rolls_back_the_whole_turn(history):
    # NUL bytes are rejected by PostgreSQL text: the 2nd insert fails after the 1st ran
    with pytest.raises(HistoryError):
        await history.append_turn("c1", 42, "j1", "question", "bad\x00answer")
    assert await rows() == []
    assert await sql("SELECT id FROM concierge.conversations") == []   # new conversation rolled back too
    await history.append_turn("c1", 42, "j1", "question", "good answer")  # the retry then works
    assert len(await rows()) == 2


# 8, 9: idempotency and concurrency ------------------------------------------
async def test_retry_with_same_job_id_does_not_duplicate(history):
    await history.append_turn("c1", 42, "j1", "q", "a")
    (before,), = await sql("SELECT updated_at FROM concierge.conversations WHERE id = 'c1'")
    await history.append_turn("c1", 42, "j1", "q", "a")
    await history.append_turn("c1", 42, "j1", "q", "a regenerated answer")   # first write wins
    assert await rows() == [("j1", "user", "q"), ("j1", "assistant", "a")]
    (after,), = await sql("SELECT updated_at FROM concierge.conversations WHERE id = 'c1'")
    assert after == before


async def test_concurrent_duplicate_writes_store_one_turn(history):
    async with PostgresConversationHistory(config(pool_size=3)) as second:
        writers = [h.append_turn("new-conv", 42, "j1", "q", "a")
                   for _ in range(4) for h in (history, second)]
        results = await asyncio.gather(*writers, return_exceptions=True)
    assert [r for r in results if r is not None] == []
    assert await rows("new-conv") == [("j1", "user", "q"), ("j1", "assistant", "a")]
    assert await sql("SELECT count(*) FROM concierge.conversations") == [(1,)]


async def test_concurrent_different_jobs_in_new_conversation_all_saved(history):
    await asyncio.gather(*(history.append_turn("c1", 42, f"j{i}", f"q{i}", f"a{i}")
                           for i in range(6)))
    stored = await rows()
    assert len(stored) == 12
    for i in range(0, 12, 2):            # each job's question directly precedes its answer
        assert stored[i][0] == stored[i + 1][0] and stored[i][1:2] == ("user",)


# 10: partial turns ------------------------------------------------------------
@pytest.mark.parametrize("existing_role", ["user", "assistant"])
async def test_partial_existing_turn_is_rejected_and_left_unchanged(history, existing_role):
    await history.append_turn("c1", 42, "j0", "q0", "a0")
    await sql("INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
              "VALUES ('c1', 'j1', %s, 'orphan')", (existing_role,))
    (before,), = await sql("SELECT updated_at FROM concierge.conversations WHERE id = 'c1'")
    with pytest.raises(HistoryConflictError):
        await history.append_turn("c1", 42, "j1", "q1", "a1")
    assert await rows() == [("j0", "user", "q0"), ("j0", "assistant", "a0"),
                            ("j1", existing_role, "orphan")]
    (after,), = await sql("SELECT updated_at FROM concierge.conversations WHERE id = 'c1'")
    assert after == before


# 12: orchestrator end to end --------------------------------------------------
async def run_and_save(orch, history, job):
    """The orchestrator's run, then the save the worker makes after JobStore.finish stored a "done" result."""
    from ski_agent.shared.job import Job, JobResult
    from ski_agent.worker.concierge_adapter import ConciergeAdapter
    result = await orch.run(job)
    if result.status in ("completed", "degraded"):
        await ConciergeAdapter(orch, history, 3.0).after_finish(
            Job(job_id=job.job_id, kind="ask", skier_id=int(job.skier_id), question=job.question,
                conversation_id=job.conversation_id), JobResult(status="done", answer=result.answer))
    return result


async def test_orchestrator_end_to_end_with_postgres(history, make_orchestrator, stubs):
    stubs["history"] = history
    first = await run_and_save(make_orchestrator(ScriptedLLM(final("Try Ridgeline."))), history,
                               make_job("Which trail next?", job_id="job-1"))
    assert first.status == "completed"

    llm = ScriptedLLM(final("Then Summit Bowl."))
    second = await run_and_save(make_orchestrator(llm), history, make_job("And after that?", job_id="job-2"))
    assert second.status == "completed" and not second.trace.history_degraded
    assert [(m.role, m.content) for m in llm.received[0][1:]] == [
        ("user", "Which trail next?"), ("assistant", "Try Ridgeline."),
        ("user", "And after that?")]

    retry = await run_and_save(make_orchestrator(ScriptedLLM(final("Then Summit Bowl."))), history,
                               make_job("And after that?", job_id="job-2"))
    assert retry.status == "completed"
    assert [j for j, _, _ in await rows("conv-1")] == ["job-1", "job-1", "job-2", "job-2"]

    stranger = await run_and_save(make_orchestrator(ScriptedLLM(final())), history, make_job(skier_id="7"))
    assert stranger.status == "internal_error"
    assert len(await rows("conv-1")) == 4


# A: server-side and client-side timeouts --------------------------------------
from contextlib import asynccontextmanager  # noqa: E402

from app.agent.orchestrator import AgentLimits  # noqa: E402
from app.memory.history import HistoryUnavailableError  # noqa: E402


@asynccontextmanager
async def holding(lock_sql: str):
    """Another session holds a lock until the block ends (then rolls back)."""
    conn = await psycopg.AsyncConnection.connect(TEST_URL)
    try:
        await conn.execute(lock_sql)
        yield
    finally:
        await conn.rollback()
        await conn.close()


ROW_LOCK = "SELECT 1 FROM concierge.conversations WHERE id = 'c1' FOR UPDATE"
TABLE_LOCK = "LOCK TABLE concierge.conversations IN ACCESS EXCLUSIVE MODE"


async def waiting_backends() -> int:
    (n,), = await sql("SELECT count(*) FROM pg_stat_activity "
                      "WHERE datname = current_database() AND wait_event_type = 'Lock'")
    return n


async def test_timeouts_are_set_on_the_session():
    async with PostgresConversationHistory(config(pool_size=1)) as h:
        async with h._pool.connection() as conn:
            cur = await conn.execute("SELECT current_setting('statement_timeout'), "
                                     "current_setting('lock_timeout')")
            assert await cur.fetchone() == ("2s", "1s")


async def test_lock_timeout_is_unavailable_and_pool_recovers(history):
    await history.append_turn("c1", 42, "j0", "q0", "a0")
    async with PostgresConversationHistory(config(pool_size=1, lock_timeout_ms=200)) as h:
        async with holding(ROW_LOCK):
            with pytest.raises(HistoryUnavailableError) as info:
                await h.append_turn("c1", 42, "j1", "q1", "a1")
            assert isinstance(info.value.__cause__, psycopg.errors.LockNotAvailable)
        await h.append_turn("c1", 42, "j1", "q1", "a1")      # same single connection works again
        assert len(await h.get_recent("c1", 42, 10)) == 4


async def test_statement_timeout_is_unavailable_on_read_and_pool_recovers(history):
    await history.append_turn("c1", 42, "j0", "q0", "a0")
    async with PostgresConversationHistory(
            config(pool_size=1, lock_timeout_ms=0, statement_timeout_ms=200)) as h:
        async with holding(TABLE_LOCK):
            with pytest.raises(HistoryUnavailableError) as info:
                await h.get_recent("c1", 42, 10)
            assert isinstance(info.value.__cause__, psycopg.errors.QueryCanceled)
        assert len(await h.get_recent("c1", 42, 10)) == 2


async def test_client_side_cancel_leaves_no_commit_and_pool_recovers(history):
    await history.append_turn("c1", 42, "j0", "q0", "a0")
    async with PostgresConversationHistory(
            config(pool_size=1, lock_timeout_ms=0, statement_timeout_ms=0)) as h:
        async with holding(ROW_LOCK):
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.3):
                    await h.append_turn("c1", 42, "j1", "q1", "a1")
            await asyncio.sleep(0.3)
            assert await waiting_backends() == 0             # the server-side query was cancelled
        await asyncio.sleep(0.3)
        assert [j for j, _, _ in await rows()] == ["j0", "j0"]   # nothing from the cancelled save
        await h.append_turn("c1", 42, "j1", "q1", "a1")          # pool (1 connection) usable again
        assert len(await h.get_recent("c1", 42, 10)) == 4


async def test_orchestrator_with_locked_database_degrades_and_keeps_answer(
        history, make_orchestrator, stubs):
    async with PostgresConversationHistory(config(pool_size=2, lock_timeout_ms=200)) as h:
        stubs["history"] = h
        async with holding(TABLE_LOCK):
            result = await run_and_save(make_orchestrator(
                ScriptedLLM(final("Still here.")),
                agent_limits=AgentLimits(history_timeout_s=3)), h, make_job())
        assert result.status == "completed" and result.answer == "Still here."
        assert result.trace.history_degraded and result.error is None
        assert await rows("conv-1") == []     # the worker's save failed (logged); the answer is kept
