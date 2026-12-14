"""Unit tests for Conversation History semantics, config, failure handling and the
orchestrator integration. None of them needs a running PostgreSQL."""

import time

import pytest

from app.main import build_orchestrator
from app.memory.history import (
    ConversationOwnershipError,
    HistoryConflictError,
    HistoryError,
    HistoryUnavailableError,
    InMemoryConversationHistory,
    InvalidSkierIdError,
    parse_skier_id,
)
from app.memory.postgres_history import (
    HistoryConfigError,
    PostgresConversationHistory,
    PostgresHistoryConfig,
)
from app.models.schemas import Message
from tests.conftest import make_job
from tests.fakes import ScriptedLLM, final


# skier id boundary ---------------------------------------------------------
@pytest.mark.parametrize("value, expected", [("42", 42), (42, 42), ("2147483647", 2147483647)])
def test_parse_skier_id_accepts_positive_int32(value, expected):
    assert parse_skier_id(value) == expected


@pytest.mark.parametrize("value", ["skier-42", "", " 42", "+42", "-1", "0", 0, "2147483648",
                                   True, 4.0, None, "４２"])
def test_parse_skier_id_rejects_everything_else(value):
    with pytest.raises(InvalidSkierIdError):
        parse_skier_id(value)


# in-memory semantics (the Postgres integration tests check the same rules) --
async def test_memory_owner_validation_on_read_and_write():
    h = InMemoryConversationHistory()
    await h.append_turn("c1", 1, "j1", "q", "a")
    with pytest.raises(ConversationOwnershipError):
        await h.get_recent("c1", 2, 10)
    with pytest.raises(ConversationOwnershipError):
        await h.append_turn("c1", 2, "j2", "q", "a")
    assert len(await h.get_recent("c1", 1, 10)) == 2


async def test_memory_retry_is_idempotent_and_partial_turn_conflicts():
    h = InMemoryConversationHistory()
    await h.append_turn("c1", 1, "j1", "q", "a")
    await h.append_turn("c1", 1, "j1", "q", "a different retry answer")
    assert [m.content for m in await h.get_recent("c1", 1, 10)] == ["q", "a"]
    h._turns["c1"].append(("j2", Message(role="user", content="orphan")))
    with pytest.raises(HistoryConflictError):
        await h.append_turn("c1", 1, "j2", "orphan", "answer")
    assert [m.content for m in await h.get_recent("c1", 1, 10)] == ["q", "a", "orphan"]


# configuration ------------------------------------------------------------
def test_config_from_env_uses_group_names_and_defaults():
    cfg = PostgresHistoryConfig.from_env({
        "DB_URL": "postgresql://db.internal:5432/ski", "DB_USER": "ski", "DB_PASSWORD": "pw-x"})
    assert (cfg.pool_size, cfg.timeout_s, cfg.max_messages) == (3, 2.0, 100)
    assert (cfg.statement_timeout_ms, cfg.lock_timeout_ms) == (2000, 1000)
    assert "pw-x" not in repr(cfg)                      # never logged via repr
    info = cfg.conninfo()
    assert "user=ski" in info and "dbname=ski" in info and "host=db.internal" in info
    assert "statement_timeout=2000" in info and "lock_timeout=1000" in info


def test_config_overrides():
    cfg = PostgresHistoryConfig.from_env({
        "DB_URL": "postgresql://h/ski", "HISTORY_DB_POOL_SIZE": "2",
        "HISTORY_DB_TIMEOUT_S": "0.5", "HISTORY_MAX_MESSAGES": "20",
        "HISTORY_DB_STATEMENT_TIMEOUT_MS": "0", "HISTORY_DB_LOCK_TIMEOUT_MS": "250"})
    assert (cfg.pool_size, cfg.timeout_s, cfg.max_messages) == (2, 0.5, 20)
    assert (cfg.statement_timeout_ms, cfg.lock_timeout_ms) == (0, 250)
    assert "statement_timeout=0" in cfg.conninfo() and "lock_timeout=250" in cfg.conninfo()


@pytest.mark.parametrize("env, message", [
    ({}, "not set"),
    ({"DB_URL": "jdbc:postgresql://h:5432/ski"}, "JDBC"),
    ({"DB_URL": "mysql://h/ski"}, "postgresql://"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_POOL_SIZE": "0"}, ">= 1"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_POOL_SIZE": "three"}, "invalid"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_LOCK_TIMEOUT_MS": "-1"}, ">= 0"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_STATEMENT_TIMEOUT_MS": "2s"}, "invalid"),
])
def test_config_rejects_bad_settings(env, message):
    with pytest.raises(HistoryConfigError, match=message):
        PostgresHistoryConfig.from_env(env)


def test_build_orchestrator_requires_an_explicit_history():
    with pytest.raises(TypeError):
        build_orchestrator(ScriptedLLM(final()))   # no silent in-memory fallback


# unreachable database (nothing listens on port 1) --------------------------
def unreachable() -> PostgresConversationHistory:
    return PostgresConversationHistory(PostgresHistoryConfig(
        url="postgresql://127.0.0.1:1/ski", user="nobody", timeout_s=0.3))


async def test_open_fails_fast_when_database_is_down():
    h = unreachable()
    t0 = time.perf_counter()
    with pytest.raises(HistoryUnavailableError):
        await h.open()
    assert time.perf_counter() - t0 < 5


async def test_read_and_write_raise_unavailable_when_database_is_down():
    h = unreachable()
    await h.open(ensure_schema=False)
    try:
        with pytest.raises(HistoryUnavailableError):
            await h.get_recent("c1", 1, 10)
        with pytest.raises(HistoryUnavailableError):
            await h.append_turn("c1", 1, "j1", "q", "a")
    finally:
        await h.close()


# orchestrator integration -------------------------------------------------
async def test_orchestrator_saves_turn_with_trusted_int_skier_and_job_id(make_orchestrator, stubs):
    result = await make_orchestrator(ScriptedLLM(final("A1"))).run(make_job("Q1", job_id="j-9"))
    assert result.status == "completed" and result.trace.history_saved
    turns = stubs["history"]._turns["conv-1"]
    assert [(j, m.role, m.content) for j, m in turns] == [
        ("j-9", "user", "Q1"), ("j-9", "assistant", "A1")]
    assert stubs["history"]._owners["conv-1"] == 42


async def test_orchestrator_continues_without_history_when_store_unavailable(make_orchestrator, stubs):
    async def down(conversation_id, skier_id, limit):
        raise HistoryUnavailableError("connection refused")
    stubs["history"].get_recent = down
    llm = ScriptedLLM(final("Still answering."))
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "completed" and result.answer == "Still answering."
    assert result.trace.history_degraded and result.error is None
    assert [m.role for m in llm.received[0]] == ["system", "user"]   # no past turns
    assert result.trace.history_saved                                # write path still worked


async def test_orchestrator_rejects_another_skiers_conversation(make_orchestrator, stubs):
    await stubs["history"].append_turn("conv-1", 7, "job-0", "secret q", "secret a")
    llm = ScriptedLLM(final())
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "internal_error" and "ConversationOwnershipError" in result.error
    assert llm.received == []                      # no LLM call, nothing leaked
    assert not result.trace.history_saved
    assert len(stubs["history"]._turns["conv-1"]) == 2


async def test_orchestrator_rejects_non_numeric_skier_id(make_orchestrator):
    llm = ScriptedLLM(final())
    result = await make_orchestrator(llm).run(make_job(skier_id="skier-42"))
    assert result.status == "internal_error" and "InvalidSkierIdError" in result.error
    assert llm.received == []


@pytest.mark.parametrize("exc", [HistoryUnavailableError("down"), HistoryError("db error"),
                                 HistoryConflictError("partial")])
async def test_orchestrator_save_failure_keeps_answer_but_not_history_saved(
        make_orchestrator, stubs, exc):
    async def broken(*args):
        raise exc
    stubs["history"].append_turn = broken
    result = await make_orchestrator(ScriptedLLM(final("A"))).run(make_job())
    assert result.status == "completed" and result.answer == "A"
    assert not result.trace.history_saved and "history save failed" in result.error


async def test_orchestrator_retry_of_same_job_does_not_duplicate(make_orchestrator, stubs):
    for _ in range(2):
        result = await make_orchestrator(ScriptedLLM(final("A"))).run(make_job("Q"))
        assert result.trace.history_saved
    assert [m.content for m in await stubs["history"].get_recent("conv-1", 42, 10)] == ["Q", "A"]


async def test_orchestrator_does_not_save_failed_jobs(make_orchestrator, stubs):
    result = await make_orchestrator(ScriptedLLM(RuntimeError("gateway down"))).run(make_job())
    assert result.status == "llm_error" and not result.trace.history_saved
    assert await stubs["history"].get_recent("conv-1", 42, 10) == []
