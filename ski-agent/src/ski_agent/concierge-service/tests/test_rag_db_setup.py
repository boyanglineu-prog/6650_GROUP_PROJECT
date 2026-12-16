"""Resort RAG deployment workflow: schema setup -> ingestion -> service startup.

1. ``ski-agent/setup_rag_db.sh`` (schema only) is idempotent and keeps existing rows.
2. Startup (``create_resort_retriever``) only connects and verifies: it never ingests, never
   creates the table and never writes a row.

Same rules as test_pg_resort_rag_integration.py: skipped unless CONCIERGE_TEST_PGVECTOR_URL
points at a LOCAL pgvector database; CONCIERGE_TEST_DB_URL (local postgres:16 without pgvector)
is used for the "pgvector missing" case. The script tests also need the ``psql`` client.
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
from app.retrieval.config import DEFAULT_CORPUS_DIR, RagConfig, create_resort_retriever
from app.retrieval.corpus import load_corpus
from app.retrieval.ingestion import ingest
from app.retrieval.resort_rag import RetrievalUnavailableError
from tests.fakes import HashingEmbedder

URL = os.environ.get("CONCIERGE_TEST_PGVECTOR_URL", "")
PLAIN_URL = os.environ.get("CONCIERGE_TEST_DB_URL", "")
SCRIPT = Path(__file__).resolve().parents[4] / "setup_rag_db.sh"     # ski-agent/setup_rag_db.sh
TABLE = "concierge.resort_documents"

pytestmark = [
    pytest.mark.pgvector,
    pytest.mark.skipif(not URL, reason="CONCIERGE_TEST_PGVECTOR_URL not set (local pgvector)"),
]
for _url in (URL, PLAIN_URL):
    if _url and urlparse(_url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("integration test databases must be local")

needs_psql = pytest.mark.skipif(shutil.which("psql") is None, reason="psql client not installed")
CORPUS = load_corpus(DEFAULT_CORPUS_DIR)


def sql(query, url=None):
    with psycopg.connect(url or URL, autocommit=True) as conn:
        cur = conn.execute(query)
        return cur.fetchall() if cur.description else None


def setup_db(*args, url=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DB_", "PG"))}
    env["DB_URL"] = url or URL           # credentials are in the local test URL
    return subprocess.run(["bash", str(SCRIPT), *args], env=env, capture_output=True,
                          text=True, timeout=60)


def snapshot():
    return sql(f"SELECT document_id, content_hash, embedding::text, updated_at FROM {TABLE} "
               "ORDER BY document_id")


@pytest.fixture(autouse=True)
def no_table():
    """Every test starts before the schema setup: no table (the extension may stay)."""
    sql(f"DROP TABLE IF EXISTS {TABLE}")
    yield


# 1. schema setup ---------------------------------------------------------------------------
@needs_psql
def test_check_reports_not_set_up_and_changes_nothing():
    r = setup_db("--check")
    assert r.returncode == 4, r.stdout + r.stderr
    assert "MISSING table concierge.resort_documents" in r.stdout
    assert sql(f"SELECT to_regclass('{TABLE}')") == [(None,)]


@needs_psql
def test_setup_creates_what_the_code_needs_and_is_idempotent():
    first = setup_db()
    assert first.returncode == 0, first.stdout + first.stderr
    assert first.stdout.rstrip().endswith("ready") and "MISSING" not in first.stdout
    assert sql("SELECT format_type(atttypid, atttypmod) FROM pg_attribute "
               f"WHERE attrelid = '{TABLE}'::regclass AND attname IN ('embedding', 'lift_ids') "
               "ORDER BY attname") == [("vector(384)",), ("integer[]",)]

    again = setup_db()
    assert again.returncode == 0 and again.stderr == ""       # no notices, no errors
    assert setup_db("--check").returncode == 0


@needs_psql
def test_setup_after_ingestion_keeps_every_row():
    assert setup_db().returncode == 0
    with psycopg.connect(URL) as conn:
        ingest(conn, CORPUS, HashingEmbedder())
    before = snapshot()
    r = setup_db()
    assert r.returncode == 0 and f"documents: {len(CORPUS)}" in r.stdout
    assert snapshot() == before                                # not one row changed


@needs_psql
@pytest.mark.skipif(not PLAIN_URL, reason="CONCIERGE_TEST_DB_URL (postgres:16 without pgvector) not set")
def test_server_without_pgvector_is_refused_without_changes():
    r = setup_db(url=PLAIN_URL)
    assert r.returncode == 3 and "pgvector is not available" in r.stderr
    assert sql(f"SELECT to_regclass('{TABLE}')", url=PLAIN_URL) == [(None,)]


@needs_psql
def test_password_is_never_printed():
    r = setup_db("--check")
    password = urlparse(URL).password
    assert password and password not in r.stdout + r.stderr


# 2. startup only connects and verifies -----------------------------------------------------
async def test_startup_does_not_ingest_into_an_empty_table():
    with psycopg.connect(URL) as conn:                         # schema without documents
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute(Path(__file__).resolve().parents[1].joinpath(
            "app", "retrieval", "resort_documents_schema.sql").read_text(encoding="utf-8"))
    embedder = HashingEmbedder()
    async with PostgresConversationHistory(PostgresHistoryConfig(url=URL, pool_size=1)) as h:
        retriever = await create_resort_retriever(RagConfig(backend="postgres"), pool=h.pool,
                                                  embedder=embedder)
        assert (await retriever.verify())["documents"] == 0
    assert embedder.calls == 0                                 # no document was embedded
    assert sql(f"SELECT count(*) FROM {TABLE}") == [(0,)]


async def test_startup_without_the_table_fails_and_does_not_create_it():
    async with PostgresConversationHistory(PostgresHistoryConfig(url=URL, pool_size=1)) as h:
        with pytest.raises(RetrievalUnavailableError, match="does not exist"):
            await create_resort_retriever(RagConfig(backend="postgres"), pool=h.pool,
                                          embedder=HashingEmbedder())
    assert sql(f"SELECT to_regclass('{TABLE}')") == [(None,)]
