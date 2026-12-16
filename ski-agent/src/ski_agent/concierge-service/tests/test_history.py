"""Unit tests for Conversation History semantics, config, failure handling and the
orchestrator integration. None of them needs a running PostgreSQL."""

import time

import pytest

from app.agent.factory import build_orchestrator
from app.memory.history import (
    ConversationOwnershipError,
    HistoryConflictError,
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
    ({"DB_URL": "mysql://h/ski"}, "unsupported"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_POOL_SIZE": "0"}, ">= 1"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_POOL_SIZE": "three"}, "invalid"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_LOCK_TIMEOUT_MS": "-1"}, ">= 0"),
    ({"DB_URL": "postgresql://h/ski", "HISTORY_DB_STATEMENT_TIMEOUT_MS": "2s"}, "invalid"),
])
def test_config_rejects_bad_settings(env, message):
    with pytest.raises(HistoryConfigError, match=message):
        PostgresHistoryConfig.from_env(env)


@pytest.mark.parametrize("url", [
    "postgresql://db.internal:5432/ski",
    "postgres://ski:pw-x@db.internal:5432/ski?sslmode=disable",
    "host=db.internal port=5432 dbname=ski user=ski password=pw-x",   # keyword form (JobStore, recap)
    "host=db.internal dbname=ski",
])
def test_config_accepts_url_and_keyword_conninfo(url):
    cfg = PostgresHistoryConfig(url=url, user="ski")
    info = cfg.conninfo()
    assert "host=db.internal" in info and "dbname=ski" in info
    assert "statement_timeout=2000" in info and "connect_timeout=2" in info


def test_keyword_conninfo_from_env_keeps_db_user_and_password():
    cfg = PostgresHistoryConfig.from_env({"DB_URL": "host=db.internal dbname=ski",
                                          "DB_USER": "ski", "DB_PASSWORD": "pw-x"})
    info = cfg.conninfo()
    assert "user=ski" in info and "password=pw-x" in info and "host=db.internal" in info


@pytest.mark.parametrize("url, message", [
    ("jdbc:postgresql://h:5432/ski", "JDBC"),
    ("JDBC:postgresql://h:5432/ski", "JDBC"),
    ("mysql://ski:pw-x@h/ski", "unsupported"),
    ("http://h/ski", "unsupported"),
    ("host=h dbname=ski password=pw-x bogus", "invalid"),   # not key=value
    ("host=h nosuchkey=pw-x", "invalid"),                   # unknown libpq keyword
    ("   ", "empty"),
])
def test_config_rejects_unsupported_conninfo(url, message):
    with pytest.raises(HistoryConfigError, match=message) as err:
        PostgresHistoryConfig(url=url)
    text = str(err.value)
    assert "DB_URL" not in text            # the value may come from AGENT_DB_DSN as well
    assert "pw-x" not in text              # never echoes the connection string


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
async def test_orchestrator_does_not_save_the_turn_itself(make_orchestrator, stubs):
    # the worker saves it after JobStore.finish (tests/test_history_after_finish.py)
    result = await make_orchestrator(ScriptedLLM(final("A1"))).run(make_job("Q1", job_id="j-9"))
    assert result.status == "completed" and result.answer == "A1"
    assert "conv-1" not in stubs["history"]._turns


async def test_orchestrator_continues_without_history_when_store_unavailable(make_orchestrator, stubs):
    async def down(conversation_id, skier_id, limit):
        raise HistoryUnavailableError("connection refused")
    stubs["history"].get_recent = down
    llm = ScriptedLLM(final("Still answering."))
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "completed" and result.answer == "Still answering."
    assert result.trace.history_degraded and result.error is None
    assert [m.role for m in llm.received[0]] == ["system", "user"]   # no past turns


async def test_orchestrator_rejects_another_skiers_conversation(make_orchestrator, stubs):
    await stubs["history"].append_turn("conv-1", 7, "job-0", "secret q", "secret a")
    llm = ScriptedLLM(final())
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "internal_error" and "ConversationOwnershipError" in result.error
    assert llm.received == []                      # no LLM call, nothing leaked
    assert len(stubs["history"]._turns["conv-1"]) == 2


async def test_orchestrator_rejects_non_numeric_skier_id(make_orchestrator):
    llm = ScriptedLLM(final())
    result = await make_orchestrator(llm).run(make_job(skier_id="skier-42"))
    assert result.status == "internal_error" and "InvalidSkierIdError" in result.error
    assert llm.received == []


async def test_orchestrator_does_not_save_failed_jobs(make_orchestrator, stubs):
    result = await make_orchestrator(ScriptedLLM(RuntimeError("gateway down"))).run(make_job())
    assert result.status == "llm_error"
    assert await stubs["history"].get_recent("conv-1", 42, 10) == []
