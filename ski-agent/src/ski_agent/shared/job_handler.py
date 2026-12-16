"""The interfaces between the worker (jobs/), the two agents (concierge/, recap/) and the single LLM request.

Everything on the job path is async (one event loop per worker): the shared ToolRegistry, the concierge
orchestrator, the recap handler and ResilientLlmClient. Blocking I/O (requests, psycopg2) runs in a worker thread
(asyncio.to_thread).
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict, List, Optional

from typing_extensions import Protocol

from ski_agent.shared.job import Job, JobResult
from ski_agent.shared.deadline import Deadline


class JobHandler(Protocol):
    async def handle(self, job: Job, deadline: Deadline) -> JobResult:
        """Run the job to the end and return its result.

        - Never raise for an expected failure: return a degraded "done" or a "failed" JobResult.
        - Do not save Conversation History here: return the result. The worker saves it only after
          JobStore.finish() has stored a "done" result, through the handler's optional
          `async after_finish(job, result)` (the Concierge "ask" handler has one). A handler without
          after_finish, such as Recap, is unaffected and keeps its own saves (e.g. the recap upsert) in handle().
        - Do not ack, write concierge_job or publish the answer: the worker does that.
        """
        ...


# The shape of ONE model attempt (gateway/llm_api.py LlmApi.send_chat, or a test fake): no retry, no fallback.
#   async send_chat(messages, tools, timeout_s) -> the parsed OpenAI-style response dict
#   raises RateLimited / ServerError / CallTimeout
SendChat = Callable[[List[Dict[str, Any]], Optional[List[Dict[str, Any]]], float], Awaitable[Dict[str, Any]]]
