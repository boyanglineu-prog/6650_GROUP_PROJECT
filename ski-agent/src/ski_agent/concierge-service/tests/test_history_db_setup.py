"""Conversation History deployment: ``ski-agent/setup_history_db.sh``.

1. Creates exactly what PostgresConversationHistory needs, is idempotent and keeps existing rows.
2. Never alters an existing table: a differing one is reported (exit 4) and left as it is.
3. Works with the agent's own startup (same schema file, same lock) in either order.
4. Independent of ``setup_rag_db.sh``: no pgvector needed, neither touches the other's tables, and
   both can run at the same time on a fresh database.

Local databases only (as in the other integration tests): CONCIERGE_TEST_DB_URL (postgres:16, no
pgvector) for 1-3, CONCIERGE_TEST_PGVECTOR_URL for 4. Needs the ``psql`` client.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import psycopg
import pytest

from app.memory.postgres_history import PostgresConversationHistory, PostgresHistoryConfig
from app.retrieval.config import DEFAULT_CORPUS_DIR
from app.retrieval.corpus import load_corpus
from app.retrieval.ingestion import ingest
from tests.fakes import HashingEmbedder

URL = os.environ.get("CONCIERGE_TEST_DB_URL", "")
PGV_URL = os.environ.get("CONCIERGE_TEST_PGVECTOR_URL", "")
AGENT_DIR = Path(__file__).resolve().parents[4]                 # ski-agent/
HISTORY_SCRIPT = AGENT_DIR / "setup_history_db.sh"
RAG_SCRIPT = AGENT_DIR / "setup_rag_db.sh"
TABLES = "concierge.conversation_messages, concierge.conversations"

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL, reason="CONCIERGE_TEST_DB_URL not set (local PostgreSQL)"),
    pytest.mark.skipif(shutil.which("psql") is None, reason="psql client not installed"),
]
for _url in (URL, PGV_URL):
    if _url and urlparse(_url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("integration test databases must be local")
needs_pgvector = pytest.mark.skipif(not PGV_URL, reason="CONCIERGE_TEST_PGVECTOR_URL not set")


def sql(query, params=None, url=None):
    with psycopg.connect(url or URL, autocommit=True) as conn:
        cur = conn.execute(query, params)
        return cur.fetchall() if cur.description else None


def _env(url):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DB_", "PG"))}
    env["DB_URL"] = url                  # credentials are in the local test URL
    return env


def run(script, *args, url=None):
    return subprocess.run(["bash", str(script), *args], env=_env(url or URL),
                          capture_output=True, text=True, timeout=60)


def history_rows(url=None):
    return sql("SELECT c.id, c.skier_id, c.updated_at, m.id, m.job_id, m.role, m.content, m.created_at "
               "FROM concierge.conversations c JOIN concierge.conversation_messages m "
               "ON m.conversation_id = c.id ORDER BY m.id", url=url)


def exists(name, url=None):
    return sql("SELECT to_regclass(%s) IS NOT NULL", (name,), url=url)[0][0]


@pytest.fixture(autouse=True)
def no_history_tables():
    """Start before the setup: no history tables (other test files recreate them on open())."""
    sql(f"DROP TABLE IF EXISTS {TABLES}")
    yield


# 1. creates what the code needs; idempotent; keeps rows ----------------------------------
def test_check_reports_not_set_up_and_changes_nothing():
    r = run(HISTORY_SCRIPT, "--check")
    assert r.returncode == 4, r.stdout + r.stderr
    assert "MISSING table concierge.conversations" in r.stdout
    assert not exists("concierge.conversations") and not exists("concierge.conversation_messages")


def test_setup_creates_the_schema_and_is_idempotent():
    first = run(HISTORY_SCRIPT)
    assert first.returncode == 0, first.stdout + first.stderr
    assert first.stdout.rstrip().endswith("ready") and "MISSING" not in first.stdout
    cons = dict(sql("SELECT conname, contype::text FROM pg_constraint WHERE conrelid IN "
                    "('concierge.conversations'::regclass, 'concierge.conversation_messages'::regclass)"))
    assert cons == {"conversations_pkey": "p", "conversation_messages_pkey": "p",
                    "conversation_messages_conversation_fk": "f",
                    "conversation_messages_role_check": "c", "conversation_messages_turn_unique": "u"}
    again = run(HISTORY_SCRIPT)
    assert again.returncode == 0 and again.stderr == ""          # no notices, no errors
    assert run(HISTORY_SCRIPT, "--check").returncode == 0


async def test_setup_then_agent_startup_then_setup_keeps_every_row():
    assert run(HISTORY_SCRIPT).returncode == 0
    async with PostgresConversationHistory(PostgresHistoryConfig(url=URL, pool_size=1)) as h:
        await h.append_turn("c1", 7, "j1", "Where is the terrain park?", "Next to lift 4.")
        await h.append_turn("c1", 7, "j2", "And the lodge?", "At the base.")
    before = history_rows()
    r = run(HISTORY_SCRIPT)
    assert r.returncode == 0 and "conversations: 1, messages: 4" in r.stdout
    assert history_rows() == before                                # not one row changed
    async with PostgresConversationHistory(PostgresHistoryConfig(url=URL, pool_size=1)) as h:
        assert [m.content for m in await h.get_recent("c1", 7, 10)][-1] == "At the base."


async def test_agent_startup_first_then_setup_is_ready():
    async with PostgresConversationHistory(PostgresHistoryConfig(url=URL, pool_size=1)) as h:
        await h.append_turn("c9", 3, "j1", "q", "a")               # open() created the schema
    r = run(HISTORY_SCRIPT, "--check")
    assert r.returncode == 0 and "conversations: 1, messages: 2" in r.stdout


# 2. an existing, different table is reported, never altered ------------------------------
def test_existing_table_without_a_constraint_is_reported_not_changed():
    sql("CREATE SCHEMA IF NOT EXISTS concierge")
    sql("CREATE TABLE concierge.conversations (id TEXT PRIMARY KEY, skier_id INT NOT NULL, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
    sql("CREATE TABLE concierge.conversation_messages (id BIGSERIAL PRIMARY KEY, "     # no unique, no FK, no check
        "conversation_id TEXT NOT NULL, job_id TEXT NOT NULL, role VARCHAR(20) NOT NULL, content TEXT NOT NULL, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
    sql("INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
        "VALUES ('c1', 'j1', 'user', 'kept'), ('c1', 'j1', 'user', 'kept')")    # would violate the unique
    r = run(HISTORY_SCRIPT)
    assert r.returncode == 4
    assert "MISSING constraint conversation_messages_turn_unique" in r.stdout
    assert "ok      table concierge.conversation_messages" in r.stdout
    assert sql("SELECT count(*) FROM concierge.conversation_messages") == [(2,)]
    assert sql("SELECT count(*) FROM pg_constraint "
               "WHERE conrelid = 'concierge.conversation_messages'::regclass") == [(1,)]   # only the pkey


def test_password_is_never_printed():
    r = run(HISTORY_SCRIPT, "--check")
    password = urlparse(URL).password
    assert password and password not in r.stdout + r.stderr


# 4. independent of the Resort RAG setup ---------------------------------------------------
def test_works_without_pgvector_and_creates_no_rag_objects():
    assert sql("SELECT count(*) FROM pg_extension WHERE extname = 'vector'") == [(0,)]   # plain postgres:16
    assert run(HISTORY_SCRIPT).returncode == 0
    assert not exists("concierge.resort_documents")
    assert sql("SELECT count(*) FROM pg_extension WHERE extname = 'vector'") == [(0,)]


@needs_pgvector
def test_neither_setup_touches_the_other_ones_data():
    pg = dict(url=PGV_URL)
    sql(f"DROP TABLE IF EXISTS {TABLES}, concierge.resort_documents", **pg)
    assert run(RAG_SCRIPT, **pg).returncode == 0
    assert not exists("concierge.conversations", **pg)               # RAG setup creates no history table
    with psycopg.connect(PGV_URL) as conn:
        ingest(conn, load_corpus(DEFAULT_CORPUS_DIR), HashingEmbedder())
    rag_before = sql("SELECT document_id, content_hash, updated_at FROM concierge.resort_documents "
                     "ORDER BY document_id", **pg)

    assert run(HISTORY_SCRIPT, **pg).returncode == 0
    sql("INSERT INTO concierge.conversations (id, skier_id) VALUES ('c1', 1)", **pg)
    sql("INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
        "VALUES ('c1', 'j1', 'user', 'q')", **pg)
    history_before = history_rows(url=PGV_URL)

    assert run(RAG_SCRIPT, **pg).returncode == 0
    assert run(HISTORY_SCRIPT, **pg).returncode == 0
    assert sql("SELECT document_id, content_hash, updated_at FROM concierge.resort_documents "
               "ORDER BY document_id", **pg) == rag_before
    assert history_rows(url=PGV_URL) == history_before


@needs_pgvector
def test_both_setups_at_the_same_time_on_a_fresh_database():
    for _ in range(5):                       # CREATE SCHEMA concierge from both at once: serialised by the lock
        sql("DROP SCHEMA IF EXISTS concierge CASCADE", url=PGV_URL)
        procs = [subprocess.Popen(["bash", str(s)], env=_env(PGV_URL), stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True)
                 for s in (RAG_SCRIPT, HISTORY_SCRIPT)]
        results = [(p.wait(timeout=60), *p.communicate()) for p in procs]
        assert [code for code, _, _ in results] == [0, 0], results
    assert exists("concierge.resort_documents", url=PGV_URL)
    assert exists("concierge.conversation_messages", url=PGV_URL)
