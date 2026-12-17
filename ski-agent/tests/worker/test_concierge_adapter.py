"""ConciergeAdapter with the real concierge orchestrator."""
import asyncio
import hashlib
import json
import re

# concierge_adapter puts concierge-service on sys.path, so it is imported before the app.* modules
from ski_agent.worker.concierge_adapter import build_concierge_adapter, to_openai_message, to_tool_call
from app.agent.llm import ChatMessage, ToolCall
from app.memory.history import InMemoryConversationHistory
from app.retrieval.config import DEFAULT_CORPUS_DIR
from app.retrieval.corpus import load_corpus
from app.retrieval.resort_rag import InMemoryResortRetriever

from ski_agent.gateway.circuit_breaker import BreakerConfig, CircuitBreaker
from ski_agent.gateway.resilient_llm_client import ResilientLlmClient
from ski_agent.shared.deadline import Deadline
from ski_agent.shared.job import Job
from ski_agent.shared.retry_policy import RetryPolicy
from ski_agent.tools.ski_api_client import ApiResponse
from ski_agent.tools.tool_registry import ToolRegistry

STATS = {"skierID": 7, "totalRuns": 22, "totalVertical": 14000, "favoriteLift": 1, "favoriteLiftRuns": 9,
         "perResortDay": [{"resortID": 1, "dayID": 12, "runs": 22, "vertical": 14000}]}


class WordEmbedder:
    model_name, dimensions = "test/words", 64

    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text):
        v = [0.0] * self.dimensions
        for w in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.sha256(w.encode()).hexdigest(), 16) % self.dimensions] += 1.0
        n = sum(x * x for x in v) ** 0.5
        return [x / n for x in v] if n else v


class FakeApi:
    def __init__(self):
        self.calls = []

    def get_skier_stats(self, skier_id, deadline):
        self.calls.append(skier_id)
        return ApiResponse(dict(STATS, skierID=skier_id), 1, 2.0)


def reply(content=None, tool_calls=None):
    msg = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return {"choices": [{"message": msg, "finish_reason": "tool_calls" if tool_calls else "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "estimated_cost_usd": 0.0006}}


def call(name, args, call_id="call_1"):
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


class ScriptedSend:
    """Model replies in order; records the messages of each request."""

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    async def __call__(self, messages, tools, timeout):
        self.requests.append((messages, tools))
        return self.replies.pop(0)


def handler(send, breaker=None):
    api = FakeApi()
    llm = ResilientLlmClient(send, breaker or CircuitBreaker(), retry=RetryPolicy(jitter=0.0))
    retriever = InMemoryResortRetriever(load_corpus(DEFAULT_CORPUS_DIR), WordEmbedder())
    h = build_concierge_adapter(llm, ToolRegistry(api), InMemoryConversationHistory(), retriever)
    return h, api


def ask(question="How did I do today?", skier=7, resort=1, job_id="ask-1", conversation="conv-1"):
    return Job(job_id=job_id, kind="ask", skier_id=skier, resort_id=resort, question=question,
               conversation_id=conversation)


def answer_and_save(h, job):
    """What the worker does for a "done" job: handle(), then after_finish() once the row is written."""
    async def go():
        r = await h.handle(job, Deadline.after(10))
        await h.after_finish(job, r)
        return r
    return asyncio.run(go())


def test_message_conversion():
    tc = ToolCall(id="c1", name="get_skier_stats", arguments='{"skierID": 7}')
    assert to_openai_message(ChatMessage(role="user", content="hi")) == {"role": "user", "content": "hi"}
    assert to_openai_message(ChatMessage(role="assistant", tool_calls=[tc])) == {
        "role": "assistant", "content": None,
        "tool_calls": [{"id": "c1", "type": "function",
                        "function": {"name": "get_skier_stats", "arguments": '{"skierID": 7}'}}]}
    assert to_openai_message(ChatMessage(role="tool", content="{}", tool_call_id="c1")) == {
        "role": "tool", "content": "{}", "tool_call_id": "c1"}
    assert to_tool_call(call("x", {"a": 1})) == ToolCall(id="call_1", name="x", arguments='{"a": 1}')


def test_tool_round_then_answer():
    send = ScriptedSend(reply(tool_calls=[call("get_skier_stats", {"skierID": 12345})]),
                        reply("You skied 14,000 ft today."))
    h, api = handler(send)
    r = asyncio.run(h.handle(ask(), Deadline.after(10)))
    assert r.status == "done" and r.answer == "You skied 14,000 ft today."
    assert api.calls == [7]                                   # 12345 is not allowed: the job's skier is used
    assert (r.usage.llm_calls, r.usage.tokens_in, r.usage.tokens_out) == (2, 200, 40)
    second_request = send.requests[1][0]
    tool_msg = [m for m in second_request if m["role"] == "tool"][0]
    assert tool_msg["tool_call_id"] == "call_1" and '"ok":true' in tool_msg["content"].replace(" ", "")
    tool_names = [t["function"]["name"] for t in send.requests[0][1]]
    assert tool_names[:2] == ["get_skier_stats", "get_resort_leaderboard"] and "search_resort_info" in tool_names


def test_resort_search_uses_the_job_resort():
    send = ScriptedSend(reply(tool_calls=[call("search_resort_info", {"query": "lift hours"})]),
                        reply("Meadow Lift runs 9:00 to 3:30."))
    h, _ = handler(send)
    r = asyncio.run(h.handle(ask(resort=1), Deadline.after(10)))
    assert r.status == "done"
    tool_msg = [m for m in send.requests[1][0] if m["role"] == "tool"][0]
    docs = json.loads(tool_msg["content"])["data"]["documents"]
    assert docs and all(d["resort_id"] in (1, None) for d in docs)


def test_history_is_kept_per_conversation():
    send = ScriptedSend(reply("First answer."), reply("Second answer."), reply("Third answer."))
    h, _ = handler(send)
    answer_and_save(h, ask("Which lift is fastest?", job_id="a1"))
    answer_and_save(h, ask("And the slowest?", job_id="a2"))
    answer_and_save(h, ask("Any events today?", job_id="a3", conversation="conv-2"))
    second = [m["content"] for m in send.requests[1][0]]
    third = [m["content"] for m in send.requests[2][0]]
    assert "Which lift is fastest?" in second and "First answer." in second
    assert "Which lift is fastest?" not in third and "First answer." not in third


def test_history_is_not_saved_by_handle_alone():
    send = ScriptedSend(reply("First answer."), reply("Second answer."))
    h, _ = handler(send)
    asyncio.run(h.handle(ask("Which lift is fastest?", job_id="a1"), Deadline.after(10)))
    asyncio.run(h.handle(ask("And the slowest?", job_id="a2"), Deadline.after(10)))
    assert "First answer." not in [m["content"] for m in send.requests[1][0]]


def test_model_unavailable_gives_a_facts_only_answer():
    breaker = CircuitBreaker(BreakerConfig(window=2, min_calls=2))
    breaker.record_failure(); breaker.record_failure()        # open
    h, api = handler(ScriptedSend(), breaker)
    r = asyncio.run(h.handle(ask(), Deadline.after(10)))
    assert r.status == "done" and r.degraded and r.fallback_reason == "circuit_open"
    assert r.answer and "14,000" in r.answer and api.calls == [7] and r.usage.llm_calls == 0


def test_no_time_left_fails():
    h, _ = handler(ScriptedSend())
    r = asyncio.run(h.handle(ask(), Deadline.after(0.1)))
    assert r.status == "failed" and r.error == "llm_unavailable:deadline"


def test_no_conversation_id_fails():
    h, _ = handler(ScriptedSend())
    r = asyncio.run(h.handle(ask(conversation=None), Deadline.after(10)))
    assert r.status == "failed" and r.error == "no_conversation_id"


def test_no_question_fails():
    h, _ = handler(ScriptedSend())
    r = asyncio.run(h.handle(ask(question=None), Deadline.after(10)))
    assert r.status == "failed" and r.error == "no_question"
