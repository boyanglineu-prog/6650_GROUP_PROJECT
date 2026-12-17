import asyncio
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from ski_agent.shared.errors import CallTimeout, RateLimited, ServerError
from ski_agent.shared.job import UsageMeter
from ski_agent.gateway.circuit_breaker import CircuitBreaker
from ski_agent.shared.deadline import Deadline
from ski_agent.gateway.llm_api import LlmApi
from ski_agent.gateway.resilient_llm_client import ResilientLlmClient
from ski_agent.shared.retry_policy import RetryPolicy

# what the course mock LLM returns for a plain chat call
MOCK_REPLY = {
    "id": "chatcmpl-1", "object": "chat.completion", "model": "mock-llm-1",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "narrative"}, "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 100, "completion_tokens": 29, "total_tokens": 129, "estimated_cost_usd": 0.000735},
}


class FakeLlmServer:
    """Answers POST /v1/chat/completions from a script of (status, body, headers, delay_s); the last entry repeats.
    body may be raw bytes (to send something that is not JSON). Records each request's JSON body and headers."""

    def __init__(self, *script):
        self.script = list(script) or [(200, MOCK_REPLY, {}, 0)]
        self.requests = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                raw_in = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                outer.requests.append((self.path, json.loads(raw_in), dict(self.headers)))
                steps = outer.script
                status, body, headers, delay = steps.pop(0) if len(steps) > 1 else steps[0]
                time.sleep(delay)
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                try:
                    self.wfile.write(raw)
                except OSError:
                    pass

            def log_message(self, *a):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def llm_server():
    servers = []

    def start(*script):
        s = FakeLlmServer(*script)
        servers.append(s)
        return s

    yield start
    for s in servers:
        s.close()


def send(base, messages=None, tools=None, timeout_s=2.0, **kw):
    """One send_chat on a fresh event loop; the client is closed afterwards."""
    async def go():
        api = LlmApi(base, **kw)
        try:
            return await api.send_chat(messages or [{"role": "user", "content": "hi"}], tools, timeout_s)
        finally:
            await api.aclose()
    return asyncio.run(go())


def test_200_returns_the_body_and_sends_an_openai_request(llm_server):
    s = llm_server()
    assert send(s.base) == MOCK_REPLY
    path, body, headers = s.requests[0]
    assert path == "/v1/chat/completions"
    assert body == {"model": "mock-llm-1", "messages": [{"role": "user", "content": "hi"}]}   # no "tools" key
    assert "Authorization" not in headers


def test_tools_and_api_key_are_sent_when_given(llm_server):
    s = llm_server()
    tools = [{"type": "function", "function": {"name": "get_skier_stats", "parameters": {}}}]
    send(s.base, tools=tools, api_key="k-123", model="other-model")
    _, body, headers = s.requests[0]
    assert body["tools"] == tools and body["model"] == "other-model"
    assert headers["Authorization"] == "Bearer k-123"


def test_429_is_rate_limited_with_retry_after(llm_server):
    s = llm_server((429, {"error": {}}, {"Retry-After": "1"}, 0))
    with pytest.raises(RateLimited) as e:
        send(s.base)
    assert e.value.retry_after_s == 1.0


def test_429_without_or_with_unreadable_retry_after(llm_server):
    s = llm_server((429, {}, {}, 0), (429, {}, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}, 0))
    for _ in range(2):
        with pytest.raises(RateLimited) as e:
            send(s.base)
        assert e.value.retry_after_s is None


@pytest.mark.parametrize("status", [500, 503, 400, 401])
def test_other_errors_are_server_errors(llm_server, status):
    s = llm_server((status, {"error": {}}, {}, 0))
    with pytest.raises(ServerError) as e:
        send(s.base)
    assert e.value.status == status


def test_slow_model_times_out_at_timeout_s(llm_server):
    s = llm_server((200, MOCK_REPLY, {}, 1.5))
    t = time.monotonic()
    with pytest.raises(CallTimeout):
        send(s.base, timeout_s=0.2)
    assert time.monotonic() - t < 0.8


def test_unreachable_model_is_a_server_error():
    with socket.socket() as sock:              # a port nobody listens on
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with pytest.raises(ServerError) as e:
        send(f"http://127.0.0.1:{port}")
    assert e.value.status == 0


def test_body_that_is_not_json_raises_value_error(llm_server):
    s = llm_server((200, b"<html>oops</html>", {}, 0))
    with pytest.raises(ValueError):            # ResilientLlmClient counts this as llm_error and retries
        send(s.base)


def test_from_env(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.internal:9000/")
    monkeypatch.setenv("LLM_MODEL", "m2")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    api = LlmApi.from_env()
    assert api._url == "http://llm.internal:9000/v1/chat/completions" and api._model == "m2"
    asyncio.run(api.aclose())


def test_through_the_resilient_client(llm_server):
    """The full gateway: a 429 (Retry-After 0) is retried, then the reply is metered."""
    s = llm_server((429, {}, {"Retry-After": "0"}, 0), (200, MOCK_REPLY, {}, 0))

    async def go():
        api = LlmApi(s.base)
        try:
            client = ResilientLlmClient(api, CircuitBreaker(), retry=RetryPolicy(jitter=0.0))
            m = UsageMeter()
            reply = await client.chat([{"role": "user", "content": "hi"}], Deadline.after(10), m)
            return reply, m, client.stats()
        finally:
            await api.aclose()

    reply, m, stats = asyncio.run(go())
    assert reply.content == "narrative" and reply.finish_reason == "stop"
    assert (m.llm_calls, m.retries, m.tokens_in, m.tokens_out) == (1, 1, 100, 29)
    assert m.cost_usd == pytest.approx(0.000735)
    assert stats["attempts"] == {"rate_limited": 1, "ok": 1}
