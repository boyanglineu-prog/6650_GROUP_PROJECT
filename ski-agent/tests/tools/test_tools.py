"""Tool layer: the HTTP client against a real local HTTP server, and the registry rules."""
import asyncio
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from ski_agent.shared.errors import ToolError
from ski_agent.shared.job import Job
from ski_agent.shared.deadline import Deadline
from ski_agent.shared.retry_policy import RetryPolicy
from ski_agent.tools.ski_api_client import ApiResponse, SkiApiClient
from ski_agent.tools.tool_registry import ToolContext, ToolRegistry

STATS = {"skierID": 7, "totalRuns": 3, "totalVertical": 900, "favoriteLift": 12, "favoriteLiftRuns": 2,
         "perResortDay": [{"resortID": 3, "dayID": 12, "runs": 3, "vertical": 900}]}


class FakeServer:
    """Answers GETs from a per-path script: a list of (status, body, headers, delay_s); the last entry repeats."""

    def __init__(self):
        self.script = {}
        self.hits = {}
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                path = self.path.split("?")[0]
                outer.hits[path] = outer.hits.get(path, 0) + 1
                steps = outer.script.get(path, [(404, {}, {}, 0)])
                status, body, headers, delay = steps.pop(0) if len(steps) > 1 else steps[0]
                time.sleep(delay)
                raw = json.dumps(body).encode()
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
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}/ski-servlet"

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def server():
    s = FakeServer()
    yield s
    s.close()


def api(server, **kw):
    return SkiApiClient(server.base, retry=RetryPolicy(jitter=0.0, base_delay_s=0.01), **kw)


# ---------------- SkiApiClient ----------------
def test_200(server):
    server.script["/ski-servlet/skiers/7/stats"] = [(200, STATS, {}, 0)]
    r = api(server).get_skier_stats(7, Deadline.after(5))
    assert r.data["totalVertical"] == 900 and r.attempts == 1


def test_404_is_a_normal_answer(server):
    r = api(server).get_skier_stats(8, Deadline.after(5))
    assert r.data is None and r.attempts == 1


def test_429_then_200_honours_retry_after(server):
    server.script["/ski-servlet/skiers/7/stats"] = [(429, {}, {"Retry-After": "0.2"}, 0), (200, STATS, {}, 0)]
    t = time.monotonic()
    r = api(server).get_skier_stats(7, Deadline.after(5))
    assert r.attempts == 2 and time.monotonic() - t >= 0.2


def test_500s_give_up_as_server_error(server):
    server.script["/ski-servlet/skiers/7/stats"] = [(500, {}, {}, 0)]
    with pytest.raises(ToolError) as e:
        api(server).get_skier_stats(7, Deadline.after(5))
    assert e.value.reason == "server_error"
    assert server.hits["/ski-servlet/skiers/7/stats"] == 3


def test_400_is_not_retried(server):
    server.script["/ski-servlet/resorts/3/leaderboard"] = [(400, {}, {}, 0)]
    with pytest.raises(ToolError) as e:
        api(server).get_resort_leaderboard(3, Deadline.after(5), day_id=12)
    assert e.value.reason == "bad_args" and server.hits["/ski-servlet/resorts/3/leaderboard"] == 1


def test_slow_server_times_out(server):
    server.script["/ski-servlet/skiers/7/stats"] = [(200, STATS, {}, 1.0)]
    t = time.monotonic()
    with pytest.raises(ToolError) as e:
        api(server, per_call_timeout_s=0.2).get_skier_stats(7, Deadline.after(5))
    assert e.value.reason == "timeout"
    assert time.monotonic() - t < 1.5        # 3 attempts x 0.2 s + small waits, not 3 x 1 s


def test_deadline_bounds_the_whole_call(server):
    server.script["/ski-servlet/skiers/7/stats"] = [(200, STATS, {}, 2.0)]
    t = time.monotonic()
    with pytest.raises(ToolError):
        api(server, per_call_timeout_s=5).get_skier_stats(7, Deadline.after(0.5))
    assert time.monotonic() - t < 1.0


# ---------------- ToolRegistry ----------------
class FakeApi:
    def __init__(self):
        self.calls = []

    def get_skier_stats(self, skier_id, deadline):
        self.calls.append(("stats", skier_id))
        return ApiResponse(dict(STATS, skierID=skier_id) if skier_id != 404 else None, 1, 5.0)

    def get_resort_leaderboard(self, resort_id, deadline, day_id=None, top=10):
        self.calls.append(("board", resort_id, day_id, top))
        return ApiResponse({"resortID": resort_id, "top": []}, 1, 5.0)


def run(coro):
    """ToolRegistry.execute is a coroutine: drive it to the end on a fresh event loop."""
    return asyncio.run(coro)


def ctx(skier=7, resort=None, day=None):
    return ToolContext(job=Job(job_id="j1", kind="ask", skier_id=skier, resort_id=resort, day_id=day),
                       deadline=Deadline.after(10))


def test_specs_start_with_skier_stats():
    names = [s["function"]["name"] for s in ToolRegistry(FakeApi()).specs()]
    assert names == ["get_skier_stats", "get_resort_leaderboard"]


def test_model_cannot_read_other_skiers():
    fake = FakeApi()
    r = run(ToolRegistry(fake).execute("get_skier_stats", '{"skierID": 12345}', ctx(skier=7)))
    assert r.ok and fake.calls == [("stats", 7)] and "not allowed" in r.note


def test_repeated_call_in_a_job_is_served_from_cache():
    fake, c = FakeApi(), ctx()
    reg = ToolRegistry(fake)
    a = run(reg.execute("get_skier_stats", {"skierID": 7}, c))
    b = run(reg.execute("get_skier_stats", '{"skierID": 7}', c))
    assert len(fake.calls) == 1 and b.cached and b.data == a.data
    assert reg.metrics()["get_skier_stats"]["cache_hits"] == 1


def test_bad_json_unknown_tool_and_bad_range():
    reg = ToolRegistry(FakeApi())
    assert run(reg.execute("get_skier_stats", "{oops", ctx())).error == "bad_args"
    assert run(reg.execute("nope", {}, ctx())).error == "unknown_tool"
    assert run(reg.execute("get_resort_leaderboard", {"resortID": 11}, ctx())).error == "bad_args"
    assert run(reg.execute("get_resort_leaderboard", {"resortID": 3, "dayID": 0}, ctx())).error == "bad_args"


def test_leaderboard_defaults_from_job():
    fake = FakeApi()
    r = run(ToolRegistry(fake).execute("get_resort_leaderboard", {}, ctx(resort=3, day=12)))
    assert r.ok and fake.calls == [("board", 3, 12, 10)]


def test_not_found_and_model_content():
    r = run(ToolRegistry(FakeApi()).execute("get_skier_stats", {"skierID": 404}, ctx(skier=404)))
    assert r.ok and r.not_found
    assert json.loads(r.to_model_content()) == {"ok": True, "not_found": True}


def test_register_extra_tool_keeps_order():
    from ski_agent.tools.tool_registry import ToolResult
    reg = ToolRegistry(FakeApi())
    spec = {"type": "function", "function": {"name": "search_resort_info", "parameters": {}}}
    async def search(args, c) -> ToolResult:
        return ToolResult(ok=True, data={"hits": []})

    reg.register(spec, search)
    assert [s["function"]["name"] for s in reg.specs()][0] == "get_skier_stats"
    assert run(reg.execute("search_resort_info", {"q": "hours"}, ctx())).data == {"hits": []}


def test_tool_bug_does_not_raise():
    from ski_agent.tools.tool_registry import ToolResult
    reg = ToolRegistry(FakeApi())
    spec = {"type": "function", "function": {"name": "broken", "parameters": {}}}

    async def boom(args, c) -> ToolResult:
        raise RuntimeError("bug")

    reg.register(spec, boom)
    assert run(reg.execute("broken", {}, ctx())).error == "tool_bug"
