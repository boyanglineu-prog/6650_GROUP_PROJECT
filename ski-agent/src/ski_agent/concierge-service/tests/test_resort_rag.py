"""Resort RAG unit tests: corpus, hashing, hybrid ranking, in-memory retriever,
embedder, configuration and search_resort_info integration. No database needed."""

import asyncio
import json
import math
import time
from pathlib import Path

import pytest

from app.agent.factory import build_orchestrator
from app.memory.history import InMemoryConversationHistory
from app.models.schemas import RetrievedDoc
from app.retrieval.config import DEFAULT_CORPUS_DIR, RagConfig, RagConfigError, create_resort_retriever
from app.retrieval.corpus import CorpusError, ResortDocument, load_corpus, load_corpus_file
from app.retrieval.embeddings import (
    DEFAULT_MODEL,
    EmbeddingConfig,
    EmbeddingError,
    FastEmbedEmbedder,
    embed_query_async,
)
from app.retrieval.hybrid import NAME_MATCH_BOOST, Candidate, name_matches, rank
from app.retrieval.pg_resort_rag import PgVectorResortRetriever
from app.retrieval.resort_rag import (
    InMemoryResortRetriever,
    InvalidResortIdError,
    RetrievalUnavailableError,
    parse_resort_id,
)
from tests.conftest import SEARCH, make_job, make_tool_context
from tests.fakes import HashingEmbedder, ScriptedLLM, calls, final, tool_call

CORPUS = load_corpus(DEFAULT_CORPUS_DIR)


def doc(**kw) -> ResortDocument:
    base = dict(document_id="r1-test-doc", resort_id=1, document_type="general", lift_id=None,
                title="Title", content="Content", source="test")
    return ResortDocument(**{**base, **kw})


@pytest.fixture
def memory():
    return InMemoryResortRetriever(CORPUS, HashingEmbedder())


# sample corpus ------------------------------------------------------------------
ALL_RESORTS = range(1, 11)   # the Java backend's resortID 1..10
ALL_LIFTS = list(range(1, 41))   # the Java backend's liftID 1..40, at every resort
# ski-server/src/main/resources/lift_vertical.json (feet per ride), keyed by lift ID only
LIFT_VERTICAL_FT = {1: 167, 2: 74, 3: 344, 4: 273, 5: 383, 6: 397, 7: 104, 8: 88, 9: 288, 10: 183,
                    11: 204, 12: 214, 13: 222, 14: 104, 15: 364, 16: 357, 17: 213, 18: 336, 19: 173, 20: 223,
                    21: 267, 22: 315, 23: 250, 24: 200, 25: 368, 26: 181, 27: 223, 28: 88, 29: 138, 30: 99,
                    31: 262, 32: 213, 33: 70, 34: 125, 35: 340, 36: 63, 37: 296, 38: 103, 39: 374, 40: 269}


def test_sample_corpus_shape_and_provenance():
    assert len(CORPUS) == 508
    for resort in (1, 2):
        types = [d.document_type for d in CORPUS if d.resort_id == resort]
        assert {t: types.count(t) for t in set(types)} == {"lift": 40, "trail": 8, "hours": 2, "general": 2}
    assert [d.document_id for d in CORPUS if d.resort_id is None] == ["global-sample-corpus-notice"]
    assert all(d.source.startswith("synthetic-sample:") for d in CORPUS)   # every doc is labelled
    for path in DEFAULT_CORPUS_DIR.glob("*.json"):
        raw = json.loads(path.read_text())
        assert raw["synthetic"] is True and "SYNTHETIC" in raw["provenance"]
        for item in raw["documents"]:            # trails: lift_ids only; other types keep lift_id
            if item["document_type"] == "trail":
                assert "lift_id" not in item and item["lift_ids"], item["document_id"]
            else:
                assert "lift_id" in item and "lift_ids" not in item, item["document_id"]
    assert all(d.lift_id for d in CORPUS if d.document_type == "lift")


def test_every_resort_has_a_complete_internally_consistent_corpus():
    import re
    assert sorted({d.resort_id for d in CORPUS if d.resort_id is not None}) == list(ALL_RESORTS)
    for resort in ALL_RESORTS:
        docs = [d for d in CORPUS if d.resort_id == resort]
        types = [d.document_type for d in docs]
        assert types.count("lift") == 40 and 5 <= types.count("trail") <= 8, resort   # named trails only
        assert types.count("hours") == 2 and types.count("general") == 2, resort
        assert all(d.document_id.startswith(f"r{resort}-") for d in docs)
        assert all(d.source == f"synthetic-sample:resort_{resort}.json" for d in docs)
        lifts = {d.lift_id: d for d in docs if d.document_type == "lift"}
        assert sorted(lifts) == ALL_LIFTS, resort        # every resort has lift IDs 1..40, once each
        assert len({d.title for d in lifts.values()}) == 40, resort
        for lift_id, d in lifts.items():
            assert d.document_id == f"r{resort}-lift-{lift_id:02d}"
            assert f"(SkiTrak lift ID {lift_id})" in d.content
            # the backend's vertical is per lift ID, so it is the same at every resort
            assert f"Vertical per ride: {LIFT_VERTICAL_FT[lift_id]} ft " in d.content, d.document_id
        hours = next(d for d in docs if d.document_id == f"r{resort}-hours-lifts")
        assert hours.content.startswith("All 40 lifts open ")
        for d in lifts.values():                          # the hours list names every lift with its hours
            span = re.search(r"Operating hours: (.+?) to (.+?)\.", d.content).groups()
            group = re.search(rf"{re.escape(span[0])} to {re.escape(span[1])}: ([^.]+)\.", hours.content)
            assert group and d.title in group.group(1), (d.document_id, span)
        trails = [d for d in docs if d.document_type == "trail"]
        for t in trails:                     # every trail is served by 1-3 lifts of the same resort
            assert t.lift_id is None and 1 <= len(t.lift_ids) <= 3, t.document_id
            assert t.lift_ids == sorted(set(t.lift_ids)) and set(t.lift_ids) <= set(lifts), t.document_id
            assert " trail served by " in t.content
            for i in t.lift_ids:
                assert f"{lifts[i].title} (lift ID {i})" in t.content, (t.document_id, i)
            if any("magic carpet" in lifts[i].content for i in t.lift_ids):   # learning slopes
                assert len(t.lift_ids) == 1 and "(beginner)" in t.content, t.document_id
        assert any(len(t.lift_ids) > 1 for t in trails), resort   # trails can share lifts
        overview = next(d for d in docs if d.document_id == f"r{resort}-general-overview")
        assert f"(SkiTrak resort ID {resort}) has {len(lifts)} lifts" in overview.content
        assert f" {len(trails)} trails: " in overview.content
        levels = re.search(r"(\d+) beginner, (\d+) intermediate, (\d+) advanced and (\d+) expert",
                           overview.content).groups()
        for count, label in zip(levels, ("(beginner)", "(intermediate)", "(advanced)", "(expert)")):
            assert int(count) == sum(label in t.content for t in trails), (resort, label)


def test_new_resorts_are_distinct_not_copies():
    names = [json.loads(p.read_text())["corpus"] for p in sorted(DEFAULT_CORPUS_DIR.glob("resort_*.json"))]
    assert len(names) == 10 and len(set(names)) == 10
    contents = [d.content for d in CORPUS]
    assert len(contents) == len(set(contents))                         # no copied document text
    for resort in range(3, 11):                                       # new lift/trail names are unique
        for d in CORPUS:
            if d.resort_id == resort and d.document_type in ("lift", "trail"):
                assert [o.resort_id for o in CORPUS if o.title == d.title] == [resort], d.title


# validation --------------------------------------------------------------------
@pytest.mark.parametrize("bad, message", [
    (dict(document_id="R1 bad id"), "document_id"),
    (dict(document_id="ab"), "document_id"),
    (dict(resort_id=11), "less than or equal"),
    (dict(resort_id=0), "greater than or equal"),
    (dict(document_type="faq"), "document_type"),
    (dict(document_type="lift", lift_id=None), "lift_id"),
    (dict(document_type="lift", lift_id=41), "lift_id"),
    (dict(document_type="trail"), "trail documents need lift_ids"),
    (dict(document_type="trail", lift_ids=[3], lift_id=3), "only lift documents have a lift_id"),
    (dict(document_type="trail", lift_ids=[3, 3]), "must not repeat"),
    (dict(document_type="trail", lift_ids=[0]), "lift IDs 1..40"),
    (dict(document_type="trail", lift_ids=[41]), "lift IDs 1..40"),
    (dict(document_type="trail", lift_ids=[True]), "valid integer"),       # strict: no bool / "3"
    (dict(document_type="trail", lift_ids=["3"]), "valid integer"),
    (dict(document_type="lift", lift_id=3, lift_ids=[3]), "only trail documents have lift_ids"),
    (dict(lift_ids=[1]), "only trail documents have lift_ids"),
    (dict(lift_id=2), "only lift documents have a lift_id"),
    (dict(resort_id=None, document_type="trail"), "global"),
    (dict(title="   "), "blank"),
    (dict(content=""), "content"),
    (dict(extra_field=1), "extra"),
])
def test_document_validation_rejects(bad, message):
    with pytest.raises(ValueError, match=message):
        doc(**bad)


def test_trail_lift_ids_are_stored_sorted_and_hashed():
    trail = doc(document_type="trail", lift_ids=[12, 3])
    assert trail.lift_ids == [3, 12] and trail.lift_id is None
    assert trail.content_hash() != doc(document_type="trail", lift_ids=[3]).content_hash()  # re-embed on change


def test_global_general_document_is_allowed():
    assert doc(resort_id=None, document_type="general").resort_id is None


def write(path: Path, payload) -> Path:
    path.write_text(json.dumps(payload))
    return path


def test_corpus_file_requires_synthetic_flag_and_derives_source(tmp_path):
    item = {"document_id": "r1-a", "resort_id": 1, "document_type": "general",
            "title": "T", "content": "C", "source": "verified-official"}   # cannot relabel itself
    with pytest.raises(CorpusError, match="synthetic"):
        load_corpus_file(write(tmp_path / "x.json", {"documents": [item]}))
    docs = load_corpus_file(write(tmp_path / "x.json", {"synthetic": True, "documents": [item]}))
    assert docs[0].source == "synthetic-sample:x.json"


def test_trail_documents_must_not_carry_lift_id(tmp_path):
    trail = {"document_id": "r1-t", "resort_id": 1, "document_type": "trail", "lift_ids": [4, 1],
             "title": "T", "content": "C"}
    for lift_id in (None, 1):                          # even an explicit null is redundant
        with pytest.raises(CorpusError, match="trail documents use lift_ids only"):
            load_corpus_file(write(tmp_path / "x.json", {"synthetic": True,
                                                         "documents": [{**trail, "lift_id": lift_id}]}))
    (loaded,) = load_corpus_file(write(tmp_path / "x.json", {"synthetic": True, "documents": [trail]}))
    assert loaded.lift_ids == [1, 4] and loaded.lift_id is None
    # the hash is the same as for a trail stored with lift_id null, so stored rows are not re-embedded
    assert loaded.content_hash() == ResortDocument(**{**trail, "lift_id": None, "source": loaded.source}
                                                   ).content_hash()
    general = {"document_id": "r1-g", "resort_id": 1, "document_type": "general", "lift_id": None,
               "title": "T", "content": "C"}            # other types keep their lift_id key
    assert load_corpus_file(write(tmp_path / "x.json", {"synthetic": True, "documents": [general]}))


def test_corpus_rejects_duplicate_ids_across_files_and_bad_json(tmp_path):
    item = {"document_id": "r1-a", "resort_id": 1, "document_type": "general", "title": "T",
            "content": "C"}
    write(tmp_path / "a.json", {"synthetic": True, "documents": [item]})
    write(tmp_path / "b.json", {"synthetic": True, "documents": [item]})
    with pytest.raises(CorpusError, match="duplicate"):
        load_corpus(tmp_path)
    (tmp_path / "b.json").write_text("{not json")
    with pytest.raises(CorpusError, match="JSON"):
        load_corpus(tmp_path)
    with pytest.raises(CorpusError, match="no"):
        load_corpus(tmp_path / "empty-dir")


# normalization and hashing ------------------------------------------------------
def test_normalization_and_deterministic_hash():
    a = doc(title="  Summit   Express ", content="Line one.\n\n  Line   two. ")
    assert (a.title, a.content) == ("Summit Express", "Line one. Line two.")
    assert a.content_hash() == doc(title="Summit Express", content="Line one. Line two.").content_hash()
    assert len(a.content_hash()) == 64
    assert a.content_hash() != doc(title="Summit Express", content="Line one. Line 2.").content_hash()
    assert a.content_hash() != doc(title="Summit Express", content="Line one. Line two.",
                                   resort_id=2).content_hash()   # metadata changes count too


# hybrid ranking ------------------------------------------------------------------
@pytest.mark.parametrize("title, question, expected", [
    ("Summit Express", "What time does Summit Express close?", True),
    ("Summit Express", "what time does SUMMIT-EXPRESS close", True),
    ("Green Valley Trail", "Tell me about Green Valley Trail.", True),
    ("Green Valley Trail", "Is Green Valley groomed?", True),            # trailing "Trail" optional
    ("Summit Express", "Is the summit open?", False),                     # whole name only
    ("Fox Run", "Is Foxrun open?", False),                                # whole words only
    ("Widow's Peak", "how steep is widow s peak", True),
])
def test_name_matching(title, question, expected):
    assert name_matches(title, question) is expected


def test_rank_boosts_name_matches_and_dedupes():
    a = RetrievedDoc(doc_id="a", title="A", content="")
    b = RetrievedDoc(doc_id="b", title="B", content="")
    ranked = rank([Candidate(a, 0.9, False), Candidate(b, 0.1, True), Candidate(b, 0.1, False),
                   Candidate(a, 0.9, False)], top_k=5)
    assert [d.doc_id for d in ranked] == ["b", "a"]                       # exact name beats similarity
    assert ranked[0].score == pytest.approx(0.1 + NAME_MATCH_BOOST) and ranked[1].score == 0.9
    assert rank([Candidate(a, 0.5, False)], top_k=0) == []


# trusted resort id ----------------------------------------------------------------
@pytest.mark.parametrize("value, expected", [("1", 1), (10, 10), (None, None)])
def test_parse_resort_id_accepts(value, expected):
    assert parse_resort_id(value) == expected


@pytest.mark.parametrize("value", ["resort-1", "0", "11", "", " 1", True, 1.0, -1])
def test_parse_resort_id_rejects(value):
    with pytest.raises(InvalidResortIdError):
        parse_resort_id(value)


# in-memory retriever ----------------------------------------------------------------
async def test_exact_lift_name_question_finds_the_lift_of_the_trusted_resort(memory):
    r1 = await memory.search("What time does Summit Express close?", 3, resort_id=1)
    r2 = await memory.search("What time does Summit Express close?", 3, resort_id=2)
    assert (r1[0].doc_id, r1[0].lift_id, r1[0].document_type) == ("r1-lift-03", 3, "lift")
    assert "4:00 PM" in r1[0].content and r1[0].score > 1
    assert (r2[0].doc_id, r2[0].lift_id) == ("r2-lift-15", 15) and "3:30 PM" in r2[0].content


async def test_exact_trail_name(memory):
    for q in ("Tell me about Green Valley Trail.", "Is Green Valley good for kids?"):
        top = (await memory.search(q, 3, resort_id=1))[0]
        assert top.doc_id == "r1-trail-green-valley" and top.lift_id is None and 1 in top.lift_ids


QUESTIONS = ["What time does Summit Express close?", "Which trails are good for beginners?",
             "night skiing hours", "Tell me about Eagle Bowl", "Green Valley Trail", "lessons",
             "expert terrain", "gondola"]


@pytest.mark.parametrize("resort", list(range(1, 11)))
async def test_resort_isolation(memory, resort):
    for q in QUESTIONS:
        for d in await memory.search(q, 10, resort_id=resort):
            assert d.resort_id in (resort, None), (q, d.doc_id)


async def test_other_resorts_name_is_not_a_backdoor(memory):
    # Eagle Bowl exists only at resort 2; resort 1 must not see it even when named
    assert all(d.resort_id != 2 for d in await memory.search("Tell me about Eagle Bowl", 10, resort_id=1))



@pytest.mark.parametrize("resort", list(range(1, 11)))
async def test_each_resort_finds_its_own_facts(memory, resort):
    docs = [d for d in CORPUS if d.resort_id == resort]
    name = next(d for d in docs if d.document_id == f"r{resort}-general-overview").title
    assert (await memory.search(name, 1, resort_id=resort))[0].doc_id == f"r{resort}-general-overview"
    for d in docs:
        if d.document_type in ("lift", "trail"):      # an exact lift/trail name finds that document
            top = (await memory.search(f"Tell me about {d.title}", 1, resort_id=resort))[0]
            assert top.doc_id == d.document_id and top.lift_id == d.lift_id
            assert top.lift_ids == d.lift_ids


async def test_naming_another_resorts_lift_or_trail_returns_nothing_of_that_resort(memory):
    for d in CORPUS:
        if d.resort_id is None or d.document_type not in ("lift", "trail") or d.resort_id < 3:
            continue
        other = d.resort_id % 10 + 1                   # the next resort (10 -> 1)
        found = await memory.search(f"Tell me about {d.title}", 10, resort_id=other)
        assert all(x.resort_id in (other, None) for x in found), (d.document_id, other)

async def test_global_documents_and_unknown_or_missing_resort(memory):
    # a resort-scoped search also sees global documents (the bag-of-words test embedder cannot judge
    # "real or synthetic?" against 400 lift texts that say "synthetic"; the FastEmbed test checks that)
    assert "global-sample-corpus-notice" in {
        d.doc_id for d in await memory.search("About the SkiTrak sample resort corpus", 3, resort_id=1)}
    assert [d.doc_id for d in await memory.search("Summit Express", 5, resort_id=None)] == [
        "global-sample-corpus-notice"]
    # resort 3 has no Summit Express: naming it never returns resort 1's or 2's lift
    assert all(d.resort_id in (3, None) for d in await memory.search("Summit Express", 10, resort_id=3))


async def test_top_k_scores_and_empty_results(memory):
    docs = await memory.search("beginner trails", 4, resort_id=1)
    assert len(docs) == 4 and [d.score for d in docs] == sorted((d.score for d in docs), reverse=True)
    assert await memory.search("beginner trails", 0, resort_id=1) == []
    assert await InMemoryResortRetriever([], HashingEmbedder()).search("x", 3, resort_id=1) == []


# embedder ---------------------------------------------------------------------------
def test_embedding_config_from_env(tmp_path):
    cfg = EmbeddingConfig.from_env({})
    assert cfg.model_name == DEFAULT_MODEL and cfg.cache_dir.endswith("fastembed")
    cfg = EmbeddingConfig.from_env({"RAG_EMBEDDING_MODEL": "m", "RAG_EMBEDDING_CACHE_DIR": str(tmp_path),
                                    "RAG_EMBEDDING_THREADS": "2"})
    assert (cfg.model_name, cfg.cache_dir, cfg.threads) == ("m", str(tmp_path), 2)


def test_unsupported_model_is_rejected():
    with pytest.raises(EmbeddingError, match="unsupported"):
        FastEmbedEmbedder(EmbeddingConfig(model_name="no/such-model"))


async def test_query_embedding_does_not_block_the_event_loop():
    class SlowEmbedder(HashingEmbedder):
        def embed_query(self, text):
            time.sleep(0.3)                     # CPU-bound stand-in
            return super().embed_query(text)
    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.01)
            ticks += 1
    task = asyncio.create_task(ticker())
    await embed_query_async(SlowEmbedder(), "hello")
    task.cancel()
    assert ticks >= 10                          # the loop kept running meanwhile


@pytest.fixture(scope="module")
def fastembed():
    try:
        return FastEmbedEmbedder(EmbeddingConfig.from_env())
    except EmbeddingError as exc:
        pytest.skip(f"FastEmbed model not available: {exc}")


@pytest.mark.embedding
def test_fastembed_dimensions_unit_length_and_determinism(fastembed):
    a, b = fastembed.embed_documents(["Green Valley Trail is a beginner run", "steep expert chute"])
    assert fastembed.dimensions == 384 and len(a) == 384
    assert math.isclose(sum(x * x for x in a), 1.0, rel_tol=1e-4)
    assert fastembed.embed_query("Green Valley Trail is a beginner run") == pytest.approx(a, abs=1e-6)
    q = fastembed.embed_query("Which trails are suitable for beginners?")
    assert sum(x * y for x, y in zip(q, a)) > sum(x * y for x, y in zip(q, b)) + 0.2


@pytest.mark.embedding
async def test_fastembed_semantic_retrieval_in_memory(fastembed):
    retriever = InMemoryResortRetriever(CORPUS, fastembed)
    top = await retriever.search("Which trails are suitable for beginners?", 3, resort_id=1)
    assert any(d.document_type == "trail" and "beginner" in d.content for d in top)
    hours = await retriever.search("When do the lifts stop running?", 3, resort_id=2)
    assert "r2-hours-lifts" in [d.doc_id for d in hours]
    notice = await retriever.search("Is this data real or synthetic?", 3, resort_id=1)
    assert notice[0].doc_id == "global-sample-corpus-notice"


# configuration: explicit backend, no silent fallback ---------------------------------
def test_rag_config_backend_selection():
    assert RagConfig.from_env({}).backend == "postgres"           # production default
    assert RagConfig.from_env({"RAG_BACKEND": "memory"}).backend == "memory"
    with pytest.raises(RagConfigError):
        RagConfig.from_env({"RAG_BACKEND": "sqlite"})


async def test_memory_backend_must_be_configured_explicitly():
    retriever = await create_resort_retriever(RagConfig(backend="memory"), embedder=HashingEmbedder())
    assert isinstance(retriever, InMemoryResortRetriever)


async def test_postgres_backend_needs_the_shared_pool():
    with pytest.raises(RagConfigError, match="pool"):
        await create_resort_retriever(RagConfig(backend="postgres"), embedder=HashingEmbedder())


async def test_postgres_backend_unavailable_fails_instead_of_falling_back():
    from app.memory.postgres_history import PostgresConversationHistory, PostgresHistoryConfig
    history = PostgresConversationHistory(PostgresHistoryConfig(
        url="postgresql://127.0.0.1:1/ski", user="nobody", timeout_s=0.3))
    await history.open(ensure_schema=False)
    try:
        with pytest.raises(RetrievalUnavailableError):
            await create_resort_retriever(RagConfig(backend="postgres"), pool=history.pool,
                                          embedder=HashingEmbedder())
        retriever = PgVectorResortRetriever(history.pool, HashingEmbedder())
        with pytest.raises(RetrievalUnavailableError):
            await retriever.search("Summit Express", 3, resort_id=1)
    finally:
        await history.close()


def test_build_orchestrator_requires_an_explicit_retriever():
    with pytest.raises(TypeError, match="retriever"):
        build_orchestrator(ScriptedLLM(final()), history=InMemoryConversationHistory())


# search_resort_info integration --------------------------------------------------------
def tool_messages(messages):
    return [m for m in messages if m.role == "tool"]


async def test_search_tool_uses_trusted_resort_and_returns_metadata(memory):
    from ski_agent.tools.tool_registry import ToolRegistry
    from app.tools.resort_info_tool import register_resort_info_tool
    registry = ToolRegistry(api=None)
    register_resort_info_tool(registry, memory, max_documents=3)
    ctx = make_tool_context(make_job(resort_id="2"), 30.0)
    result = await registry.execute(SEARCH, json.dumps(
        {"query": "What time does Summit Express close?", "top_k": 10, "resort_id": 1}), ctx)
    assert result.ok and "resort_id" in result.note             # LLM-supplied id is dropped
    docs = result.data["documents"]
    assert len(docs) == 3                                           # capped by max_documents
    assert docs[0]["doc_id"] == "r2-lift-15" and docs[0]["lift_id"] == 15
    base = {"doc_id", "title", "content", "source", "score", "resort_id", "document_type"}
    assert set(docs[0]) == base | {"lift_id"}                      # a lift: lift_id, no lift_ids
    trail = (await registry.execute(SEARCH, {"query": "Tell me about Granite Face"}, ctx)).data["documents"][0]
    assert trail["doc_id"] == "r2-trail-granite-face"
    assert set(trail) == base | {"lift_ids"} and 15 in trail["lift_ids"]   # a trail: lift_ids only
    hours = (await registry.execute(SEARCH, {"query": "Lift operating hours"}, ctx)).data["documents"][0]
    assert hours["document_type"] == "hours" and set(hours) == base | {"lift_id"}   # unchanged
    assert all(d["resort_id"] in (2, None) for d in docs)
    json.loads(result.to_model_content())


async def test_question_text_cannot_change_the_resort(make_orchestrator, stubs, memory):
    stubs["retriever"] = memory
    llm = ScriptedLLM(calls(tool_call(SEARCH, {"query": "resort 2 Eagle Bowl"}, "s")), final("x"))
    await make_orchestrator(llm).run(make_job(resort_id="1"))
    docs = json.loads(tool_messages(llm.received[1])[0].content)["data"]["documents"]
    assert docs and all(d["resort_id"] in (1, None) for d in docs)


async def test_invalid_job_resort_fails_the_job_before_any_llm_call(make_orchestrator, stubs, memory):
    stubs["retriever"] = memory
    llm = ScriptedLLM(calls(tool_call(SEARCH, {"query": "hours"}, "s")), final("x"))
    result = await make_orchestrator(llm).run(make_job(resort_id="resort-1"))
    assert result.status == "internal_error" and "InvalidResortIdError" in result.error
    assert llm.received == []                       # no LLM round, so no tool ran


async def test_rag_unavailable_is_reported_to_the_llm(make_orchestrator, stubs):
    class Down:
        async def search(self, query, top_k, *, resort_id=None):
            raise RetrievalUnavailableError("resort knowledge base unavailable: connection refused")
    stubs["retriever"] = Down()
    llm = ScriptedLLM(calls(tool_call(SEARCH, {"query": "hours"}, "s")), final("Sorry."))
    result = await make_orchestrator(llm).run(make_job())
    assert result.status == "completed"
    record = result.trace.tool_calls[0]
    assert record.status == "error" and record.error == "server_error"
    assert json.loads(tool_messages(llm.received[1])[0].content) == {"ok": False, "error": "server_error"}
