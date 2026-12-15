"""PostgreSQL + pgvector integration tests for Resort RAG (ingestion and retrieval).

Skipped unless CONCIERGE_TEST_PGVECTOR_URL points at a LOCAL pgvector/pgvector:pg16
database (see README "Resort RAG: local pgvector"); any other host is refused, so the
shared EC2 database is never used. The fixture performs the documented bootstrap
(CREATE EXTENSION vector) and starts every test from an empty resort_documents table.
CONCIERGE_TEST_DB_URL (a plain postgres:16 without pgvector), if set, is used to check
the "pgvector missing" behaviour.
"""

from __future__ import annotations

import asyncio
import os
from urllib.parse import urlparse

import psycopg
import pytest

from app.memory.postgres_history import PostgresConversationHistory, PostgresHistoryConfig
from app.retrieval.config import DEFAULT_CORPUS_DIR, RagConfig, create_resort_retriever
from app.retrieval.corpus import load_corpus
from app.retrieval.embeddings import EmbeddingConfig, EmbeddingError, FastEmbedEmbedder
from app.retrieval.ingestion import IngestError, ingest
from app.retrieval.pg_resort_rag import PgVectorResortRetriever
from app.retrieval.resort_rag import InMemoryResortRetriever, RetrievalUnavailableError
from tests.conftest import SEARCH, make_job
from tests.fakes import HashingEmbedder, ScriptedLLM, calls, final, tool_call

URL = os.environ.get("CONCIERGE_TEST_PGVECTOR_URL", "")
PLAIN_URL = os.environ.get("CONCIERGE_TEST_DB_URL", "")
LOCAL = ("localhost", "127.0.0.1", "::1")

pytestmark = [
    pytest.mark.pgvector,
    pytest.mark.skipif(not URL, reason="CONCIERGE_TEST_PGVECTOR_URL not set (local pgvector)"),
]
for _url in (URL, PLAIN_URL):
    if _url and urlparse(_url).hostname not in LOCAL:
        raise RuntimeError("integration test databases must be local")

CORPUS = load_corpus(DEFAULT_CORPUS_DIR)
N = len(CORPUS)                     # 508: resorts 1..10 (40 lifts, 5-8 trails each) + the global notice


def run_ingest(docs=CORPUS, embedder=None, **kw):
    embedder = embedder or HashingEmbedder()
    with psycopg.connect(URL) as conn:
        return ingest(conn, docs, embedder, **kw), embedder


def sql(query, params=None, url=None):
    with psycopg.connect(url or URL, autocommit=True) as conn:
        cur = conn.execute(query, params)
        return cur.fetchall() if cur.description else None


@pytest.fixture(autouse=True)
def fresh_table():
    sql("CREATE EXTENSION IF NOT EXISTS vector")          # the documented bootstrap step
    sql("DROP TABLE IF EXISTS concierge.resort_documents")
    yield


@pytest.fixture
async def history():
    """The Concierge's shared pool, opened the way the service opens it."""
    h = PostgresConversationHistory(PostgresHistoryConfig(url=URL, pool_size=3))
    await h.open()
    yield h
    await h.close()


@pytest.fixture
async def retriever(history):
    run_ingest()
    return PgVectorResortRetriever(history.pool, HashingEmbedder())


def ids(docs):
    return [d.doc_id for d in docs]


# ingestion ---------------------------------------------------------------------------
def test_ingest_inserts_then_skips_unchanged():
    report, emb = run_ingest()
    assert (len(report.inserted), len(report.updated), len(report.skipped)) == (N, 0, 0)
    assert emb.calls == N
    report, emb = run_ingest()
    assert (len(report.inserted), len(report.updated), len(report.skipped)) == (0, 0, N)
    assert emb.calls == 0                                       # nothing re-embedded
    assert sql("SELECT count(*), count(DISTINCT embedding_model) FROM concierge.resort_documents") == [(N, 1)]



def test_all_ten_resorts_are_ingested_once():
    run_ingest()
    rows = dict(sql("SELECT resort_id, count(*) FROM concierge.resort_documents GROUP BY resort_id"))
    expected = {}
    for d in CORPUS:
        expected[d.resort_id] = expected.get(d.resort_id, 0) + 1
    assert rows == expected and sorted(r for r in rows if r is not None) == list(range(1, 11))
    assert sql("SELECT count(*), count(DISTINCT document_id) FROM concierge.resort_documents") == [(N, N)]
    run_ingest()                                                # re-run: still one row per document
    assert sql("SELECT count(*) FROM concierge.resort_documents") == [(N,)]


def test_trail_rows_keep_the_lift_id_column_null():
    run_ingest()
    by_type = dict(sql("SELECT document_type, count(*) FILTER (WHERE lift_id IS NOT NULL) "
                       "FROM concierge.resort_documents GROUP BY document_type"))
    assert by_type == {"lift": 400, "trail": 0, "hours": 0, "general": 0}   # the column stays, for lifts
    assert sql("SELECT count(*) FROM concierge.resort_documents WHERE document_type = 'trail' "
               "AND cardinality(lift_ids) BETWEEN 1 AND 3") == [(sum(d.document_type == "trail" for d in CORPUS),)]
    assert sql("SELECT count(*) FROM concierge.resort_documents WHERE document_type <> 'trail' "
               "AND cardinality(lift_ids) > 0") == [(0,)]

def test_changed_document_is_updated_and_reembedded():
    run_ingest()
    (before,), = sql("SELECT updated_at FROM concierge.resort_documents WHERE document_id = 'r1-lift-03'")
    changed = [d.model_copy(update={"content": d.content + " Closed on Tuesdays."})
               if d.document_id == "r1-lift-03" else d for d in CORPUS]
    report, emb = run_ingest(changed)
    assert report.updated == ["r1-lift-03"] and len(report.skipped) == N - 1 and emb.calls == 1
    (content, after), = sql("SELECT content, updated_at FROM concierge.resort_documents "
                            "WHERE document_id = 'r1-lift-03'")
    assert content.endswith("Closed on Tuesdays.") and after > before


def test_embedding_model_change_reembeds_everything():
    run_ingest()

    class OtherModel(HashingEmbedder):
        model_name = "test/other-model"
    report, emb = run_ingest(embedder=OtherModel())
    assert len(report.updated) == N and emb.calls == N
    assert sql("SELECT DISTINCT embedding_model FROM concierge.resort_documents") == [("test/other-model",)]


def test_removed_documents_are_kept_unless_full_sync():
    run_ingest()
    fewer = [d for d in CORPUS if d.document_id != "r2-trail-the-couloir"]
    report, _ = run_ingest(fewer)
    assert report.stale == ["r2-trail-the-couloir"] and report.deleted == []
    assert sql("SELECT count(*) FROM concierge.resort_documents") == [(N,)]
    report, _ = run_ingest(fewer, full_sync=True)
    assert report.deleted == ["r2-trail-the-couloir"]
    assert sql("SELECT count(*) FROM concierge.resort_documents") == [(N - 1,)]


def test_dry_run_writes_nothing():
    report, _ = run_ingest(dry_run=True)
    assert len(report.inserted) == N and report.dry_run
    assert sql("SELECT to_regclass('concierge.resort_documents')") == [(None,)]


def test_schema_constraints():
    run_ingest()
    vec = "[" + ",".join(["0"] * 383 + ["1"]) + "]"
    insert = ("INSERT INTO concierge.resort_documents (document_id, resort_id, document_type, lift_id, "
              "title, content, source, content_hash, embedding_model, embedding) "
              "VALUES (%s, %s, %s, %s, 't', 'c', 's', repeat('0', 64), 'm', %s::vector)")
    for row, error in [
        (("x1", None, "trail", None, vec), psycopg.errors.CheckViolation),   # global must be general
        (("x2", 1, "lift", None, vec), psycopg.errors.CheckViolation),       # lift needs lift_id
        (("x3", 11, "general", None, vec), psycopg.errors.CheckViolation),   # resort 1..10
        (("x4", 1, "general", 41, vec), psycopg.errors.CheckViolation),      # lift 1..40
        (("x5", 1, "faq", None, vec), psycopg.errors.CheckViolation),
        (("x6", 1, "general", None, "[1,2,3]"), psycopg.errors.DataException),  # wrong dimensions
    ]:
        with pytest.raises(error):
            sql(insert, row)
    with_lifts = ("INSERT INTO concierge.resort_documents (document_id, resort_id, document_type, lift_ids, "
                  "title, content, source, content_hash, embedding_model, embedding) "
                  "VALUES (%s, 1, 'trail', %s, 't', 'c', 's', repeat('0', 64), 'm', %s::vector)")
    for doc_id, lift_ids in [("y1", [0]), ("y2", [3, 41]), ("y3", [3, None])]:
        with pytest.raises(psycopg.errors.CheckViolation):          # lift_ids: lift IDs 1..40
            sql(with_lifts, (doc_id, lift_ids, vec))


OLD_TABLE = """CREATE SCHEMA IF NOT EXISTS concierge;
CREATE TABLE concierge.resort_documents (
    document_id TEXT PRIMARY KEY, resort_id INT, document_type VARCHAR(20) NOT NULL, lift_id INT,
    title TEXT NOT NULL, content TEXT NOT NULL, source TEXT NOT NULL, content_hash CHAR(64) NOT NULL,
    embedding_model TEXT NOT NULL, embedding VECTOR(384) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"""


async def test_table_without_lift_ids_is_upgraded_in_place(history):
    # a table created before lift_ids existed (like the shared database's), holding one old trail row
    sql(OLD_TABLE)
    vec = "[" + ",".join(["0"] * 383 + ["1"]) + "]"
    sql("INSERT INTO concierge.resort_documents (document_id, resort_id, document_type, lift_id, title, "
        "content, source, content_hash, embedding_model, embedding) VALUES ('r9-old-row', 9, 'trail', 35, "
        "'Old', 'old', 's', repeat('0', 64), %s, %s::vector)", (HashingEmbedder.model_name, vec))
    retriever = PgVectorResortRetriever(history.pool, HashingEmbedder())
    with pytest.raises(RetrievalUnavailableError, match="lift_ids"):  # clear message, not a query error
        await retriever.verify()
    with pytest.raises(RetrievalUnavailableError):
        await retriever.search("Summit Express", 3, resort_id=1)

    report, _ = run_ingest()                                         # adds the column, then upserts
    assert len(report.inserted) == N and report.stale == ["r9-old-row"]   # the old row is kept
    assert sql("SELECT lift_id, lift_ids FROM concierge.resort_documents WHERE document_id = 'r9-old-row'") \
        == [(35, [])]
    trail = (await retriever.search("Tell me about Granite Face", 1, resort_id=2))[0]
    assert trail.doc_id == "r2-trail-granite-face" and trail.lift_id is None and 15 in trail.lift_ids


@pytest.mark.skipif(not PLAIN_URL, reason="CONCIERGE_TEST_DB_URL (postgres:16 without pgvector) not set")
async def test_missing_pgvector_is_reported_clearly():
    with psycopg.connect(PLAIN_URL) as conn, pytest.raises(IngestError, match="pgvector"):
        ingest(conn, CORPUS, HashingEmbedder())
    async with PostgresConversationHistory(PostgresHistoryConfig(url=PLAIN_URL, pool_size=1)) as h:
        with pytest.raises(RetrievalUnavailableError, match="pgvector"):
            await create_resort_retriever(RagConfig(backend="postgres"), pool=h.pool,
                                          embedder=HashingEmbedder())


# retrieval ---------------------------------------------------------------------------
async def test_verify_reports_the_loaded_corpus(retriever):
    info = await retriever.verify()
    assert info["documents"] == N and info["model"] == HashingEmbedder.model_name
    assert info["pgvector"]


async def test_exact_name_questions(retriever):
    r1 = await retriever.search("What time does Summit Express close?", 3, resort_id=1)
    r2 = await retriever.search("What time does Summit Express close?", 3, resort_id=2)
    assert (r1[0].doc_id, r1[0].lift_id, r1[0].resort_id) == ("r1-lift-03", 3, 1)
    assert (r2[0].doc_id, r2[0].lift_id, r2[0].resort_id) == ("r2-lift-15", 15, 2)
    top = (await retriever.search("Tell me about Green Valley Trail.", 3, resort_id=1))[0]
    assert top.doc_id == "r1-trail-green-valley" and top.document_type == "trail"
    assert top.source == "synthetic-sample:resort_1.json"


async def test_name_match_is_kept_even_outside_the_vector_candidates(retriever):
    retriever.vector_candidates = 1        # vector part returns a single document
    docs = await retriever.search("beginner group lessons ski school tickets rentals Fox Run", 3,
                                  resort_id=1)
    assert docs[0].doc_id == "r1-trail-fox-run"
    assert len(ids(docs)) == len(set(ids(docs)))


async def test_results_match_the_in_memory_reference(retriever):
    reference = InMemoryResortRetriever(CORPUS, HashingEmbedder())
    for resort in (*range(1, 11), None):
        for q in ("What time does Summit Express close?", "Which trails are good for beginners?",
                  "Tell me about Eagle Bowl", "Green Valley", "night skiing", "Widow's Peak moguls",
                  "is this data real"):
            pg = await retriever.search(q, 10, resort_id=resort)
            mem = await reference.search(q, 10, resort_id=resort)
            assert ids(pg) == ids(mem), (q, resort)
            assert [d.score for d in pg] == pytest.approx([d.score for d in mem], abs=1e-5)


@pytest.mark.parametrize("resort", list(range(1, 11)))
async def test_resort_isolation(retriever, resort):
    for q in ("Summit Express", "Eagle Bowl", "Green Valley Trail", "beginner", "hours", "gondola"):
        assert all(d.resort_id in (resort, None) for d in await retriever.search(q, 10, resort_id=resort))


async def test_global_only_for_unknown_or_missing_resort(retriever):
    assert ids(await retriever.search("Summit Express hours", 10, resort_id=None)) == [
        "global-sample-corpus-notice"]
    # resort 3 has no Summit Express: naming it never returns resort 1's or 2's lift
    assert all(d.resort_id in (3, None) for d in await retriever.search("Summit Express hours", 10, resort_id=3))


async def test_top_k_scores_and_cap(retriever):
    docs = await retriever.search("beginner trails", 4, resort_id=1)
    assert len(docs) == 4 and [d.score for d in docs] == sorted((d.score for d in docs), reverse=True)
    assert len(await retriever.search("beginner trails", 50, resort_id=1)) == 10   # tool max
    assert await retriever.search("beginner trails", 0, resort_id=1) == []


async def test_empty_table_returns_nothing(retriever):
    sql("TRUNCATE concierge.resort_documents")
    assert await retriever.search("Summit Express", 3, resort_id=1) == []


async def test_rows_of_another_model_are_never_compared(history):
    run_ingest()

    class OtherModel(HashingEmbedder):
        model_name = "test/other-model"
    other = PgVectorResortRetriever(history.pool, OtherModel())
    assert await other.search("Summit Express", 3, resort_id=1) == []


async def test_persists_across_pools(retriever):
    first = ids(await retriever.search("Summit Express", 3, resort_id=1))
    async with PostgresConversationHistory(PostgresHistoryConfig(url=URL, pool_size=1)) as h:
        again = PgVectorResortRetriever(h.pool, HashingEmbedder())
        assert ids(await again.search("Summit Express", 3, resort_id=1)) == first


async def test_missing_table_is_unavailable_and_pool_recovers(retriever, history):
    sql("DROP TABLE concierge.resort_documents")
    with pytest.raises(RetrievalUnavailableError, match="not initialised"):
        await retriever.search("Summit Express", 3, resort_id=1)
    with pytest.raises(RetrievalUnavailableError, match="does not exist"):
        await retriever.verify()
    run_ingest()
    assert (await retriever.search("Summit Express", 1, resort_id=1))[0].doc_id == "r1-lift-03"


async def test_rag_shares_the_history_pool(retriever, history):
    assert history.pool.max_size == 3                          # one pool, no second one
    await asyncio.gather(
        *(retriever.search("Summit Express", 3, resort_id=1 + i % 2) for i in range(10)),
        *(history.append_turn(f"c{i}", 42, f"j{i}", "q", "a") for i in range(5)))
    assert len(await history.get_recent("c1", 42, 10)) == 2


# end to end ---------------------------------------------------------------------------
async def test_orchestrator_search_tool_end_to_end(retriever, make_orchestrator, stubs):
    import json
    stubs["retriever"] = retriever
    llm = ScriptedLLM(calls(tool_call(SEARCH, {"query": "When does Summit Express close?",
                                               "resort_id": 1}, "s")), final("At 3:30 PM."))
    result = await make_orchestrator(llm).run(make_job(resort_id="2"))
    assert result.status == "completed" and result.trace.tool_calls[0].status == "ok"
    reply = json.loads([m for m in llm.received[1] if m.role == "tool"][0].content)
    assert "resort_id" in reply["note"]                        # the model's resort was ignored
    docs = reply["data"]["documents"]
    assert len(docs) == 2                                      # conftest max_documents=2
    assert docs[0]["doc_id"] == "r2-lift-15" and all(d["resort_id"] in (2, None) for d in docs)


@pytest.mark.embedding
async def test_fastembed_ingestion_and_semantic_retrieval(history):
    try:
        embedder = FastEmbedEmbedder(EmbeddingConfig.from_env())
    except EmbeddingError as exc:
        pytest.skip(f"FastEmbed model not available: {exc}")
    report, _ = run_ingest(embedder=embedder)
    assert len(report.inserted) == N
    retriever = await create_resort_retriever(RagConfig(backend="postgres"), pool=history.pool,
                                              embedder=embedder)
    top = await retriever.search("Which trails are suitable for beginners?", 3, resort_id=1)
    assert any(d.document_type == "trail" and "beginner" in d.content for d in top)
    assert (await retriever.search("What time does Summit Express close?", 1, resort_id=2))[0].doc_id == "r2-lift-15"
