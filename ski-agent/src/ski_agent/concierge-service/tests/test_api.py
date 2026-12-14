"""API + SSE tests.

The queue and event bus are TEST-ONLY doubles (tests/fakes.py). Note that
httpx's ASGITransport buffers a whole response, so streamed bodies are read
after the stream closes. The disconnect test drives the ASGI app directly.
"""

import asyncio
import json

import httpx
import pytest

from app.main import create_app
from tests.conftest import SEARCH, STATS
from tests.fakes import InMemoryEventBus, InMemoryJobQueue, ScriptedLLM, calls, final, tool_call

QUESTION = {"question": "Which trail should I try next?", "skier_id": "42",
            "resort_id": "1", "request_id": "job-1"}


def happy_llm():
    return ScriptedLLM(
        calls(tool_call(STATS, {}, "c1"), tool_call(SEARCH, {"query": "next trail"}, "c2")),
        final("Try Ridgeline."),
    )


@pytest.fixture
def env(make_orchestrator):
    """One shared event bus + queue (= shared infra), any number of API apps."""
    def _env(llm):
        bus = InMemoryEventBus()
        queue = InMemoryJobQueue(make_orchestrator(llm), bus)
        return bus, queue, create_app(queue, bus)
    return _env


def client_for(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def sse(client, job_id="job-1", **kwargs):
    """GET the job's event stream; fail (not hang) if it never closes."""
    return asyncio.wait_for(client.get(f"/concierge/jobs/{job_id}/events", **kwargs), timeout=3)


def parse_sse(body: str) -> tuple[list[dict], list[str]]:
    """Return (events, comments) from a text/event-stream body."""
    events, comments = [], []
    for block in body.replace("\r\n", "\n").split("\n\n"):
        fields = {}
        for line in filter(None, block.split("\n")):
            if line.startswith(":"):
                comments.append(line[1:].strip())
                continue
            key, _, value = line.partition(":")
            fields[key] = value.lstrip(" ")
        if "event" in fields or "data" in fields:
            events.append({"id": fields.get("id"), "event": fields.get("event"),
                           "data": json.loads(fields["data"]) if "data" in fields else None})
    return events, comments


async def wait_for(predicate, timeout=2.0):
    async with asyncio.timeout(timeout):
        while not predicate():
            await asyncio.sleep(0.005)


# --------------------------------------------------------------- submission
async def test_default_app_returns_503_until_shared_infra_exists():
    async with client_for(create_app()) as c:
        r = await c.post("/concierge/jobs", json=QUESTION)
        assert r.status_code == 503
        assert (await c.get("/concierge/jobs/x/events")).status_code == 503
        assert (await c.get("/health")).json() == {"status": "ok"}


async def test_submit_returns_job_id_and_publishes_queued(env):
    llm = happy_llm()
    bus, queue, app = env(llm)
    async with client_for(app) as c:
        r = await c.post("/concierge/jobs", json=QUESTION)
    assert r.status_code == 202
    assert r.json()["job_id"] == "job-1" and r.json()["conversation_id"]
    assert bus.types("job-1") == ["queued"]
    assert [j.job_id for j in queue.pending] == ["job-1"]
    assert llm.received == []  # API did no agent work


@pytest.mark.parametrize("payload", [{"question": "", "skier_id": "s"}, {"question": "hi"}])
async def test_invalid_request_is_422(env, payload):
    _, _, app = env(ScriptedLLM())
    async with client_for(app) as c:
        assert (await c.post("/concierge/jobs", json=payload)).status_code == 422


# ---------------------------------------------------------------------- SSE
async def test_sse_streams_live_queued_running_progress_and_result(env):
    bus, queue, app = env(happy_llm())
    async with client_for(app) as c:
        await c.post("/concierge/jobs", json=QUESTION)
        stream = asyncio.create_task(sse(c))
        await wait_for(lambda: bus.active_subscriptions == 1)   # subscribed before work
        await queue.run_pending()
        r = await stream

    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    events, _ = parse_sse(r.text)
    assert [(e["id"], e["event"]) for e in events] == [
        ("1", "queued"), ("2", "running"), ("3", "progress"), ("4", "result")]
    assert events[2]["data"] == {"round": 1, "tool_calls": [
        {"name": STATS, "status": "ok"}, {"name": SEARCH, "status": "ok"}]}
    result = events[3]["data"]
    assert result["status"] == "completed" and result["answer"] == "Try Ridgeline."
    assert result["trace"]["llm_rounds"] == 2
    assert bus.active_subscriptions == 0   # stream closed after the terminal event


async def test_sse_after_job_already_finished_replays_full_history(env):
    """Submit-to-subscribe race: the job completes before the client connects."""
    bus, queue, app = env(happy_llm())
    async with client_for(app) as c:
        await c.post("/concierge/jobs", json=QUESTION)
        await queue.run_pending()                       # finished, nobody listening
        r = await sse(c)
    events, _ = parse_sse(r.text)
    assert [e["event"] for e in events] == ["queued", "running", "progress", "result"]


@pytest.mark.parametrize("llm, status", [
    (ScriptedLLM(RuntimeError("circuit open")), "llm_error"),
    (ScriptedLLM(calls(tool_call(STATS, {})), repeat_last=True), "max_rounds_exceeded"),
])
async def test_sse_delivers_error_event_and_closes(env, llm, status):
    bus, queue, app = env(llm)
    async with client_for(app) as c:
        await c.post("/concierge/jobs", json=QUESTION)
        stream = asyncio.create_task(sse(c))
        await wait_for(lambda: bus.active_subscriptions == 1)
        await queue.run_pending()
        r = await stream
    events, _ = parse_sse(r.text)
    assert events[-1]["event"] == "error"
    assert events[-1]["data"]["status"] == status and events[-1]["data"]["answer"] is None
    assert "trace" in events[-1]["data"]           # failure trace delivered too
    assert bus.active_subscriptions == 0


async def test_unknown_job_id_is_404_without_opening_a_stream(env):
    bus, _, app = env(ScriptedLLM())
    async with client_for(app) as c:
        assert (await c.get("/concierge/jobs/nope/events")).status_code == 404
        assert (await c.get("/concierge/jobs/nope")).status_code == 404
    assert bus.active_subscriptions == 0


async def test_reconnect_with_last_event_id_replays_only_missed_events(env):
    bus, queue, app = env(happy_llm())
    async with client_for(app) as c:
        await c.post("/concierge/jobs", json=QUESTION)
        await queue.run_pending()
        r = await sse(c, headers={"Last-Event-ID": "2"})
    events, _ = parse_sse(r.text)
    assert [(e["id"], e["event"]) for e in events] == [("3", "progress"), ("4", "result")]


async def test_heartbeat_comments_while_waiting(env, monkeypatch):
    # FastAPI's EventSourceResponse emits ": ping" when the stream is idle.
    # Its interval is a private constant (15 s); shortened here for the test.
    import fastapi.routing
    monkeypatch.setattr(fastapi.routing, "_PING_INTERVAL", 0.05)
    bus, queue, app = env(happy_llm())
    async with client_for(app) as c:
        await c.post("/concierge/jobs", json=QUESTION)
        stream = asyncio.create_task(sse(c))
        await asyncio.sleep(0.3)                        # idle: worker hasn't started
        await queue.run_pending()
        r = await stream
    events, comments = parse_sse(r.text)
    assert "ping" in comments
    assert r.text.index(": ping") < r.text.index("event: running")
    assert events[-1]["event"] == "result"


async def test_events_reach_a_different_api_instance(env, make_orchestrator):
    """No sticky sessions: submit on instance A, stream from instance B."""
    bus, queue, app_a = env(happy_llm())
    app_b = create_app(queue, bus)        # second API instance, same shared infra
    async with client_for(app_a) as a, client_for(app_b) as b:
        await a.post("/concierge/jobs", json=QUESTION)
        stream = asyncio.create_task(sse(b))
        await wait_for(lambda: bus.active_subscriptions == 1)
        await queue.run_pending()
        r = await stream
    assert [e["event"] for e in parse_sse(r.text)[0]][-1] == "result"


async def test_client_disconnect_does_not_cancel_the_job(env, stubs):
    bus, queue, app = env(happy_llm())
    async with client_for(app) as c:
        await c.post("/concierge/jobs", json=QUESTION)

    # Drive the SSE endpoint at ASGI level: read the first event, then disconnect.
    received: list[bytes] = []
    disconnect = asyncio.Event()
    first_receive = True

    async def receive():
        nonlocal first_receive
        if first_receive:
            first_receive = False
            return {"type": "http.request", "body": b"", "more_body": False}
        await disconnect.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.body" and message.get("body"):
            received.append(message["body"])
            if b"event: queued" in b"".join(received):
                disconnect.set()

    path = "/concierge/jobs/job-1/events"
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
             "method": "GET", "scheme": "http", "path": path, "raw_path": path.encode(),
             "query_string": b"", "root_path": "", "headers": [(b"host", b"test")],
             "client": ("client", 1234), "server": ("test", 80)}
    await asyncio.wait_for(app(scope, receive, send), timeout=2)

    assert bus.active_subscriptions == 0            # subscription released
    assert queue.statuses["job-1"].state == "queued"  # job untouched by disconnect

    await queue.run_pending()                        # worker runs it anyway
    assert queue.statuses["job-1"].result.status == "completed"
    assert bus.types("job-1")[-1] == "result"
    conv = queue.statuses["job-1"].result.conversation_id
    assert [m.role for m in await stubs["history"].get_recent(conv, 42, 5)] == ["user", "assistant"]

    # Reconnecting with the last seen id picks up exactly where it left off.
    async with client_for(app) as c:
        r = await sse(c, headers={"Last-Event-ID": "1"})
    assert [e["event"] for e in parse_sse(r.text)[0]] == ["running", "progress", "result"]


# ------------------------------------------------------- optional GET lookup
async def test_status_lookup_remains_available(env):
    bus, queue, app = env(happy_llm())
    async with client_for(app) as c:
        await c.post("/concierge/jobs", json=QUESTION)
        assert (await c.get("/concierge/jobs/job-1")).json()["state"] == "queued"
        await queue.run_pending()
        body = (await c.get("/concierge/jobs/job-1")).json()
    assert body["state"] == "finished" and body["result"]["answer"] == "Try Ridgeline."
