import asyncio

import pytest

from ski_agent.shared.errors import LlmUnavailable
from ski_agent.shared.job import Job, UsageMeter
from ski_agent.recap.recap_facts import compute_facts, pick_day
from ski_agent.recap.recap_handler import RecapHandler
from ski_agent.recap.recap_store import InMemoryRecapStore, StoredRecap
from ski_agent.recap.recap_template import facts_sentence, llm_messages
from ski_agent.shared.deadline import Deadline
from ski_agent.gateway.resilient_llm_client import LlmReply
from ski_agent.tools.ski_api_client import ApiResponse
from ski_agent.tools.tool_registry import ToolRegistry

STATS = {
    "skierID": 7, "totalRuns": 42, "totalVertical": 30000, "favoriteLift": 12, "favoriteLiftRuns": 15,
    "perResortDay": [
        {"resortID": 3, "dayID": 9, "runs": 20, "vertical": 16000},
        {"resortID": 3, "dayID": 12, "runs": 12, "vertical": 8000},
        {"resortID": 5, "dayID": 12, "runs": 10, "vertical": 6000},   # second resort on the same day
    ],
}


# ---------------- facts ----------------
def test_pick_day():
    assert pick_day(STATS, None) == 12
    assert pick_day(STATS, 9) == 9
    assert pick_day({"perResortDay": []}, None) is None


def test_facts_sum_resorts_on_one_day():
    f = compute_facts(STATS, 12, lift_namer=lambda i: "Summit Express" if i == 12 else None)
    assert (f.day_runs, f.day_vertical, f.day_resorts) == (22, 14000, [3, 5])
    assert (f.season_runs, f.season_vertical, f.season_days) == (42, 30000, 2)
    assert (f.best_day_id, f.best_day_vertical) == (9, 16000)
    assert f.favorite_lift_name == "Summit Express"


def test_facts_unknown_lift_name_and_day_without_rides():
    f = compute_facts(STATS, 100)
    assert f.favorite_lift_name == "Lift 12"
    assert not f.rode_that_day


def test_sentence_matches_assignment_example():
    s = facts_sentence(compute_facts(STATS, 12, lambda i: "Summit Express"))
    assert s.startswith("On day 12 you skied 14,000 vertical feet across 22 runs at resorts 3, 5; "
                        "your favorite lift is Summit Express (15 runs).")
    assert "best day was day 9 with 16,000 feet" in s


def test_prompt_is_small_and_has_no_tools():
    msgs = llm_messages(compute_facts(STATS, 12))
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert sum(len(m["content"]) for m in msgs) < 600       # ~150 input tokens on the mock


# ---------------- store ----------------
def test_store_saves_once_and_only_upgrades():
    store, m = InMemoryRecapStore(), UsageMeter()
    assert store.save(StoredRecap(7, 12, "facts only", True, "circuit_open"), m)
    assert not store.save(StoredRecap(7, 12, "facts only again", True, "circuit_open"), m)
    assert store.save(StoredRecap(7, 12, "full", False), m)              # degraded -> full: upgrade
    assert not store.save(StoredRecap(7, 12, "facts only", True), m)     # full -> degraded: never
    assert store.get(7, 12).answer == "full"


# ---------------- handler ----------------
class FakeApi:
    def __init__(self, data=STATS, error=None):
        self.data, self.error, self.calls = data, error, 0

    def get_skier_stats(self, skier_id, deadline):
        self.calls += 1
        if self.error:
            raise self.error
        return ApiResponse(self.data, 1, 3.0)


class FakeLlm:
    def __init__(self, fail=None, content="Great day on the mountain!"):
        self.fail, self.content, self.calls = fail, content, 0

    async def chat(self, messages, deadline, meter, tools=None):
        self.calls += 1
        assert tools is None
        if self.fail:
            raise LlmUnavailable(self.fail)
        meter.llm_calls += 1
        meter.tokens_in += 120
        meter.tokens_out += 29
        meter.cost_usd += 0.000795
        return LlmReply(self.content, None, "stop")


def run(coro):
    """RecapHandler.handle is a coroutine: drive it to the end on a fresh event loop."""
    return asyncio.run(coro)


def recap_job(day=None):
    return Job(job_id="r1", kind="recap", skier_id=7, day_id=day)


def make(api=None, llm=None, store=None):
    api, llm, store = api or FakeApi(), llm or FakeLlm(), store or InMemoryRecapStore()
    return RecapHandler(ToolRegistry(api), llm, store), api, llm, store


def test_full_recap():
    h, _, llm, store = make()
    r = run(h.handle(recap_job(), Deadline.after(10)))
    assert r.status == "done" and not r.degraded
    assert r.answer.startswith("On day 12") and r.answer.endswith("Great day on the mountain!")
    assert r.usage.llm_calls == 1 and r.usage.cost_usd > 0
    assert store.get(7, 12).answer == r.answer


def test_model_down_gives_facts_only():
    h, _, _, store = make(llm=FakeLlm(fail="circuit_open"))
    r = run(h.handle(recap_job(), Deadline.after(10)))
    assert r.status == "done" and r.degraded and r.fallback_reason == "circuit_open"
    assert "Great day" not in r.answer and r.usage.cost_usd == 0
    assert store.get(7, 12).degraded


def test_stored_full_recap_costs_nothing():
    h, _, llm, _ = make()
    run(h.handle(recap_job(12), Deadline.after(10)))
    r = run(h.handle(recap_job(12), Deadline.after(10)))      # the same recap delivered again
    assert llm.calls == 1 and r.usage.llm_calls == 0 and r.status == "done"


def test_degraded_recap_is_upgraded_on_next_run():
    store = InMemoryRecapStore()
    run(make(llm=FakeLlm(fail="llm_timeout"), store=store)[0].handle(recap_job(12), Deadline.after(10)))
    r = run(make(store=store)[0].handle(recap_job(12), Deadline.after(10)))
    assert not r.degraded and not store.get(7, 12).degraded


def test_no_rides_is_done_not_failed():
    h, _, llm, _ = make(api=FakeApi(data=None))
    r = run(h.handle(recap_job(), Deadline.after(10)))
    assert r.status == "done" and "no rides yet" in r.answer and llm.calls == 0


def test_stats_down_is_failed():
    from ski_agent.shared.errors import ToolError
    h, _, llm, _ = make(api=FakeApi(error=ToolError("get_skier_stats", "timeout")))
    r = run(h.handle(recap_job(), Deadline.after(10)))
    assert r.status == "failed" and r.error == "stats_unavailable:timeout" and llm.calls == 0


def test_empty_model_text_is_degraded():
    h, *_ = make(llm=FakeLlm(content="  "))
    r = run(h.handle(recap_job(), Deadline.after(10)))
    assert r.degraded and r.fallback_reason == "empty_llm_reply"


def test_store_failure_does_not_fail_the_job():
    class BrokenStore(InMemoryRecapStore):
        def get(self, s, d):
            raise RuntimeError("db down")

        def save(self, recap, usage):
            raise RuntimeError("db down")

    h, *_ = make(store=BrokenStore())
    assert run(h.handle(recap_job(), Deadline.after(10))).status == "done"
