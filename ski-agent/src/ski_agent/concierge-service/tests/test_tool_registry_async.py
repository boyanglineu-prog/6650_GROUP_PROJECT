"""The shared ToolRegistry (async) and the search_resort_info RAG tool registered in it.

Runs the REAL shared tool_registry.py / tool_specs.py; only the ski-server HTTP client is
a fake (tests/shared_tool_layer.py). No database.
"""

import asyncio
import dataclasses
import inspect
import json
import logging
import threading

import pytest
from ski_agent.shared.errors import ToolError
from ski_agent.tools.tool_registry import ToolContext, ToolRegistry, ToolResult

from app.retrieval.resort_rag import RetrievalUnavailableError
from app.tools.resort_info_tool import (
    SEARCH_RESORT_INFO,
    SearchArgs,
    make_search_resort_info,
    register_resort_info_tool,
    resort_info_spec,
)
from tests.conftest import LEADERBOARD, STATS, SpyRetriever, make_job, make_tool_context
from tests.shared_tool_layer import FakeSkiApi


@pytest.fixture
def api():
    fake = FakeSkiApi()
    yield fake
    fake.release.set()


@pytest.fixture
def registry(api):
    return ToolRegistry(api)


@pytest.fixture
def ctx():
    return make_tool_context(make_job(resort_id="2"), 30.0)


# registry: async execution path --------------------------------------------------------
def test_execute_and_builtin_tools_are_coroutines(registry):
    assert inspect.iscoroutinefunction(registry.execute)
    assert inspect.iscoroutinefunction(registry._get_skier_stats)
    assert inspect.iscoroutinefunction(registry._get_resort_leaderboard)


def test_register_requires_an_async_fn_and_a_new_name(registry):
    def sync_tool(args, ctx):
        return ToolResult(ok=True)
    spec = {"type": "function", "function": {"name": "sync_tool", "parameters": {}}}
    with pytest.raises(TypeError, match="async"):
        registry.register(spec, sync_tool)
    assert [s["function"]["name"] for s in registry.specs()] == [STATS, LEADERBOARD]

    async def tool(args, ctx):
        return ToolResult(ok=True)
    with pytest.raises(ValueError, match="already registered"):
        registry.register({"type": "function", "function": {"name": STATS}}, tool)


async def test_builtins_run_the_sync_api_in_a_worker_thread(registry, api, ctx):
    api.hang = {"get_skier_stats"}
    ticks = 0

    async def ticker():
        nonlocal ticks
        while not api.release.is_set():
            ticks += 1
            await asyncio.sleep(0.01)
    asyncio.get_running_loop().call_later(0.2, api.release.set)
    result, _ = await asyncio.gather(registry.execute(STATS, {"skierID": 42}, ctx), ticker())
    assert result.ok and result.data["skierID"] == 42
    assert ticks >= 5                                       # the loop kept running meanwhile
    assert api.threads[0] != threading.current_thread().name


async def test_builtins_keep_their_validation_and_trust_rules(registry, api, ctx):
    stats = await registry.execute(STATS, '{"skierID": 999}', ctx)       # JSON string, as from the model
    assert stats.ok and "not allowed" in stats.note and api.calls[0] == ("stats", 42)
    board = await registry.execute(LEADERBOARD, {"dayID": 3, "top": 5}, ctx)
    assert board.ok and api.calls[1] == ("leaderboard", 2, 3, 5)         # job resort as default
    bad = await registry.execute(LEADERBOARD, {"resortID": 11}, ctx)
    assert (bad.ok, bad.error) == (False, "bad_args") and len(api.calls) == 2


@pytest.mark.parametrize("name, args, error", [
    ("nope", {}, "unknown_tool"),
    (STATS, "{not json", "bad_args"),
    (STATS, "[1]", "bad_args"),
])
async def test_execute_reports_bad_calls_without_raising(registry, ctx, name, args, error):
    result = await registry.execute(name, args, ctx)
    assert (result.ok, result.error) == (False, error)


async def test_cache_errors_and_metrics_are_preserved(registry, api, ctx):
    first = await registry.execute(STATS, {"skierID": 42}, ctx)
    again = await registry.execute(STATS, {"skierID": 42}, ctx)
    assert first.ok and not first.cached and again.cached and len(api.calls) == 1

    api.fail["get_resort_leaderboard"] = ToolError(LEADERBOARD, "rate_limited")
    for _ in range(2):                                      # errors are not cached
        assert (await registry.execute(LEADERBOARD, {}, ctx)).error == "rate_limited"
    api.fail["get_resort_leaderboard"] = RuntimeError("client bug")
    assert (await registry.execute(LEADERBOARD, {}, ctx)).error == "tool_bug"
    assert len(api.calls) == 4

    m = registry.metrics()
    assert (m[STATS]["calls"], m[STATS]["cache_hits"], m[STATS]["errors"]) == (2, 1, 0)
    assert (m[LEADERBOARD]["calls"], m[LEADERBOARD]["errors"]) == (3, 3)
    assert m[STATS]["p50_ms"] is not None


async def test_cancellation_propagates_and_is_not_cached(registry, ctx):
    started = asyncio.Event()

    async def stuck(args, ctx):
        started.set()
        await asyncio.sleep(5)
        return ToolResult(ok=True)
    registry.register({"type": "function", "function": {"name": "stuck"}}, stuck)
    task = asyncio.create_task(registry.execute("stuck", {}, ctx))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert ctx.cache == {}


# search_resort_info: registration --------------------------------------------------------
def test_rag_tool_is_registered_after_the_builtins(registry, corpus_retriever):
    register_resort_info_tool(registry, SpyRetriever(corpus_retriever))
    assert [s["function"]["name"] for s in registry.specs()] == [STATS, LEADERBOARD, SEARCH_RESORT_INFO]
    with pytest.raises(ValueError, match="already registered"):
        register_resort_info_tool(registry, SpyRetriever(corpus_retriever))


def test_rag_definition_matches_the_validation_model():
    spec = resort_info_spec()
    assert spec["type"] == "function" and spec["function"]["name"] == SEARCH_RESORT_INFO
    params = spec["function"]["parameters"]
    assert params["properties"] == {
        "query": {"type": "string", "minLength": 1, "maxLength": 300,
                  "description": SearchArgs.model_fields["query"].description},
        "top_k": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3,
                  "description": SearchArgs.model_fields["top_k"].description},
    }
    assert params["required"] == ["query"] and params["additionalProperties"] is False
    json.dumps(spec)


# search_resort_info: execution through the registry ----------------------------------
@pytest.fixture
def rag(registry, corpus_retriever):
    retriever = SpyRetriever(corpus_retriever)
    register_resort_info_tool(registry, retriever, max_documents=2)
    return registry, retriever


async def test_rag_awaits_the_retriever_on_the_event_loop(rag, ctx):
    registry, retriever = rag
    loop_threads = []
    real_search = retriever.search

    async def spy(query, top_k, *, resort_id=None):
        asyncio.get_running_loop()                          # raises outside an event loop
        loop_threads.append(threading.current_thread().name)
        return await real_search(query, top_k, resort_id=resort_id)
    retriever.search = spy
    result = await registry.execute(SEARCH_RESORT_INFO, {"query": "beginner trails", "top_k": 5}, ctx)
    assert result.ok and result.attempts == 1 and result.data["documents"]
    assert loop_threads == [threading.current_thread().name]   # no thread bridge
    assert retriever.queries == [("beginner trails", 2)] and retriever.resort_ids == [2]


async def test_rag_resort_comes_only_from_the_job(rag, caplog):
    registry, retriever = rag
    args = {"query": "lifts", "resort_id": 7, "resortID": 7, "skier_id": "x-99", "skierID": 99}
    with caplog.at_level(logging.WARNING, logger="app.tools.resort_info_tool"):
        result = await registry.execute(SEARCH_RESORT_INFO, args, make_tool_context(make_job(resort_id="3"), 30.0))
        none = await registry.execute(SEARCH_RESORT_INFO, {"query": "lifts"},
                                      make_tool_context(make_job(resort_id=None), 30.0))
    assert retriever.resort_ids == [3, None]
    assert result.ok and result.note == "ignored resortID, resort_id, skierID, skier_id: the resort is fixed by the job"
    assert none.ok and none.note is None
    [record] = [r for r in caplog.records if getattr(r, "event", None) == "tool_untrusted_args_ignored"]
    assert record.ignored_args == ["resortID", "resort_id", "skierID", "skier_id"]
    assert "x-99" not in record.getMessage() + repr(vars(record))


@pytest.mark.parametrize("args, field", [
    ({}, "query"), ({"query": ""}, "query"), ({"query": "x" * 301}, "query"),
    ({"query": "x", "top_k": 0}, "top_k"), ({"query": "x", "top_k": "many"}, "top_k"),
    ({"query": "x", "extra": "secret-value"}, "extra"),
])
async def test_rag_bad_args(rag, ctx, args, field):
    registry, retriever = rag
    result = await registry.execute(SEARCH_RESORT_INFO, args, ctx)
    assert (result.ok, result.error) == (False, "bad_args") and field in result.note
    assert "secret-value" not in result.note and retriever.queries == []
    assert ctx.cache == {}                                  # errors are not cached


async def test_rag_empty_result_is_not_found(rag, ctx):
    registry, retriever = rag

    async def nothing(query, top_k, *, resort_id=None):    # a retriever that finds no documents
        return []
    retriever.search = nothing
    result = await registry.execute(SEARCH_RESORT_INFO, {"query": "zzzz qqqq"}, ctx)
    assert result.ok and result.not_found and result.data is None
    assert json.loads(result.to_model_content()) == {"ok": True, "not_found": True}


async def test_rag_backend_unavailable_is_a_server_error(registry, ctx):
    class Down:
        async def search(self, query, top_k, *, resort_id=None):
            raise RetrievalUnavailableError("connection refused")
    register_resort_info_tool(registry, Down())
    result = await registry.execute(SEARCH_RESORT_INFO, {"query": "hours"}, ctx)
    assert (result.ok, result.error) == (False, "server_error")
    assert registry.metrics()[SEARCH_RESORT_INFO]["errors"] == 1


async def test_rag_invalid_job_resort_is_a_tool_bug(rag):
    registry, retriever = rag
    good = make_tool_context(make_job(), 30.0)
    # a broken Job from the wiring, not from the model (Job is frozen: build a copy)
    ctx = ToolContext(job=dataclasses.replace(good.job, resort_id="resort-1"), deadline=good.deadline)
    result = await registry.execute(SEARCH_RESORT_INFO, {"query": "hours"}, ctx)
    assert (result.ok, result.error) == (False, "tool_bug") and retriever.queries == []


async def test_rag_calls_run_concurrently(registry, ctx):
    async def slow(query, top_k, *, resort_id=None):
        await asyncio.sleep(0.3)
        return []

    class Slow:
        search = staticmethod(slow)
    registry.register(resort_info_spec(), make_search_resort_info(Slow()))
    loop = asyncio.get_running_loop()
    start = loop.time()
    results = await asyncio.gather(*(registry.execute(SEARCH_RESORT_INFO, {"query": f"q{i}"}, ctx)
                                     for i in range(4)))
    assert loop.time() - start < 0.6 and all(r.ok for r in results)
