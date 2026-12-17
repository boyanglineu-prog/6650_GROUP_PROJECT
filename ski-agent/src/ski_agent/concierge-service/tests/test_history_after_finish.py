"""Conversation history is written by the worker only AFTER JobStore.finish stored a "done" result,
and after the answer was published (a slow save never delays the answer).

The REAL JobProcessor and ConciergeAdapter with an in-memory job store and the stub history; no database, no model.
"""

import asyncio
import json

import pytest
from ski_agent.shared.job import Job, JobResult
from ski_agent.worker import concierge_adapter
from ski_agent.worker.concierge_adapter import ConciergeAdapter
from ski_agent.worker.job_processor import JobProcessor, Verdict
from ski_agent.worker.job_store import JobRow

from app.agent.orchestrator import AgentLimits
from app.memory.history import HistoryConflictError, HistoryError, HistoryUnavailableError
from tests.conftest import TRUSTED_SKIER
from tests.fakes import ScriptedLLM, calls, final, tool_call

ME = int(TRUSTED_SKIER)
QUESTION = "How did I do?"
CONVERSATION = "6f1c2b9e-4a7d-4e2b-9c3f-8d5e6a7b1c20"   # the conversationId ski-server sends with the job


class EventStore:
    """concierge_job in memory; logs every finish() into the shared event list."""

    def __init__(self, events, finish_returns=True, finish_raises=None):
        self.events, self.finish_returns, self.finish_raises = events, finish_returns, finish_raises
        self.results: dict[str, JobResult] = {}

    async def begin(self, job_id):
        return JobRow("queued", 0)

    async def finish(self, job_id, result):
        self.events.append(("finish", result.status))
        if self.finish_raises:
            raise self.finish_raises
        self.results[job_id] = result
        return self.finish_returns


def log_saves(history, events, delay_s=0.0, error=None):
    inner = history.append_turn

    async def append_turn(*args):
        events.append(("append_turn", args))
        await asyncio.sleep(delay_s)
        if error:
            raise error
        await inner(*args)
    history.append_turn = append_turn


def adapter(make_orchestrator, stubs, llm, history_timeout_s=1.0):
    orch = make_orchestrator(llm, agent_limits=AgentLimits(job_deadline_s=12.0))
    orch.tool_context = concierge_adapter._tool_context      # as the worker wires it
    return ConciergeAdapter(orch, stubs["history"], history_timeout_s)


async def process(handler, store, events, job_id="j-1"):
    async def publish(routing_key, body):
        events.append(("publish", body["status"]))
    body = json.dumps({"jobId": job_id, "kind": "ask", "skierID": ME, "conversationId": CONVERSATION, "resortID": 1,
                       "question": QUESTION,
                       "serverId": "server-1"}).encode()
    return await JobProcessor(store, {"ask": handler}).process(body, publish)


async def history(stubs):
    return [(m.role, m.content) for m in await stubs["history"].get_recent(CONVERSATION, ME, 50)]


# ---- written only after a successful finish() of a "done" result -----------------------------------------------

async def test_done_result_is_saved_after_finish_and_publish(make_orchestrator, stubs):
    events = []
    log_saves(stubs["history"], events)
    processed = await process(adapter(make_orchestrator, stubs, ScriptedLLM(final("You did 12 runs."))),
                              EventStore(events), events)

    assert processed.verdict is Verdict.ACK and processed.outcome == "done"
    assert events == [("finish", "done"),
                      ("publish", "done"),
                      ("append_turn", (CONVERSATION, ME, "j-1", QUESTION, "You did 12 runs."))]
    assert await history(stubs) == [("user", QUESTION), ("assistant", "You did 12 runs.")]


async def test_history_gets_exactly_the_stored_answer_and_no_tool_traffic(make_orchestrator, stubs):
    events = []
    store = EventStore(events)
    await process(adapter(make_orchestrator, stubs, ScriptedLLM(calls(tool_call("get_skier_stats", ME)),
                                                                final("A"))), store, events)
    assert await history(stubs) == [("user", QUESTION), ("assistant", store.results["j-1"].answer)]


async def test_degraded_done_result_is_saved_too(make_orchestrator, stubs):
    from ski_agent.shared.errors import LlmUnavailable
    from tests.test_llm_fallback import STATS_DATA
    stubs["api"].stats_data = STATS_DATA          # stats with real fields, so the fallback has facts
    events = []
    store = EventStore(events)
    await process(adapter(make_orchestrator, stubs, ScriptedLLM(LlmUnavailable("circuit_open"))), store, events)

    stored = store.results["j-1"]
    assert (stored.status, stored.degraded) == ("done", True)
    assert await history(stubs) == [("user", QUESTION), ("assistant", stored.answer)]


# ---- never written for failed results or an unsuccessful finish() ------------------------------------------------

async def test_failed_result_is_not_saved(make_orchestrator, stubs):
    events = []
    log_saves(stubs["history"], events)
    processed = await process(adapter(make_orchestrator, stubs, ScriptedLLM(RuntimeError("bug"))),
                              EventStore(events), events)

    assert processed.outcome == "failed"
    assert events == [("finish", "failed"), ("publish", "failed")]
    assert await history(stubs) == []


async def test_finish_returning_false_does_not_save(make_orchestrator, stubs):
    # an earlier delivery already finished the row: its answer is the result, not this one
    events = []
    log_saves(stubs["history"], events)
    processed = await process(adapter(make_orchestrator, stubs, ScriptedLLM(final("second answer"))),
                              EventStore(events, finish_returns=False), events)

    assert (processed.verdict, processed.outcome) == (Verdict.ACK, "duplicate")
    assert events == [("finish", "done")]
    assert await history(stubs) == []


async def test_finish_raising_does_not_save(make_orchestrator, stubs):
    events = []
    log_saves(stubs["history"], events)
    processed = await process(adapter(make_orchestrator, stubs, ScriptedLLM(final("A"))),
                              EventStore(events, finish_raises=OSError("db down")), events)

    assert (processed.verdict, processed.outcome) == (Verdict.RETRY, "db_error")
    assert events == [("finish", "done")]
    assert await history(stubs) == []


# ---- a failed or slow save does not change the stored result ------------------------------------------------------

@pytest.mark.parametrize("error", [HistoryUnavailableError("down"), HistoryError("db error"),
                                   HistoryConflictError("partial"), OSError("boom")])
async def test_save_failure_is_logged_and_the_result_still_published(make_orchestrator, stubs, error):
    events = []
    log_saves(stubs["history"], events, error=error)
    store = EventStore(events)
    processed = await process(adapter(make_orchestrator, stubs, ScriptedLLM(final("A"))), store, events)

    assert (processed.verdict, processed.outcome) == (Verdict.ACK, "done")
    assert [e[0] for e in events] == ["finish", "publish", "append_turn"]
    assert (store.results["j-1"].status, store.results["j-1"].answer) == ("done", "A")


async def test_slow_save_is_bounded_by_the_history_timeout(make_orchestrator, stubs):
    events = []
    log_saves(stubs["history"], events, delay_s=5.0)
    loop = asyncio.get_running_loop()
    start = loop.time()
    processed = await process(adapter(make_orchestrator, stubs, ScriptedLLM(final("A")), history_timeout_s=0.1),
                              EventStore(events), events)

    assert loop.time() - start < 1.0
    # the answer goes out before the save starts, so the slow save cannot delay it
    assert processed.outcome == "done" and [e[0] for e in events] == ["finish", "publish", "append_turn"]
    assert await history(stubs) == []


async def test_redelivered_job_does_not_duplicate_the_turn(make_orchestrator, stubs):
    handler = adapter(make_orchestrator, stubs, ScriptedLLM(final("A"), final("A")))
    job = Job(job_id="j-1", kind="ask", skier_id=ME, question=QUESTION, conversation_id=CONVERSATION)
    for _ in range(2):
        await handler.after_finish(job, JobResult(status="done", answer="A"))
    assert await history(stubs) == [("user", QUESTION), ("assistant", "A")]


# ---- the adapter's hook on its own ------------------------------------------------------------------------------

@pytest.mark.parametrize("result", [JobResult(status="failed", error="llm_error"), JobResult(status="done")])
async def test_after_finish_ignores_failed_or_empty_results(make_orchestrator, stubs, result):
    handler = adapter(make_orchestrator, stubs, ScriptedLLM(final("A")))
    await handler.after_finish(Job(job_id="j-1", kind="ask", skier_id=ME, question=QUESTION,
                                   conversation_id=CONVERSATION), result)
    assert await history(stubs) == []


async def test_handler_without_after_finish_is_unaffected(stubs):
    # e.g. the recap handler: the worker calls after_finish only when the handler has one
    events = []

    class Plain:
        async def handle(self, job, deadline):
            return JobResult(status="done", answer="recap")
    processed = await process(Plain(), EventStore(events), events)
    assert events == [("finish", "done"), ("publish", "done")] and processed.outcome == "done"
