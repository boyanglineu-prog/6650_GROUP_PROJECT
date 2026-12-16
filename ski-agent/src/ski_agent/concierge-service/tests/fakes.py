"""TEST-ONLY doubles.

None of these is a production LLM client or Mock LLM integration.
They exist so the Concierge agent loop can be tested deterministically
without the teammates' shared infrastructure.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Awaitable, Callable, Union

from app.agent.llm import ChatMessage, LLMReply, TokenUsage, ToolCall

ScriptStep = Union[LLMReply, Exception, Callable[[], Awaitable[LLMReply]]]


def tool_call(name: str, args: dict[str, Any] | str = "{}", call_id: str | None = None) -> ToolCall:
    raw = args if isinstance(args, str) else json.dumps(args)
    return ToolCall(id=call_id or f"call_{name}", name=name, arguments=raw)


def final(text: str = "[TEST ANSWER]", prompt_tokens: int = 10, completion_tokens: int = 5) -> LLMReply:
    return LLMReply(content=text, finish_reason="stop",
                    usage=TokenUsage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens))


def calls(*tool_calls: ToolCall) -> LLMReply:
    return LLMReply(tool_calls=list(tool_calls), finish_reason="tool_calls",
                    usage=TokenUsage(prompt_tokens=10, completion_tokens=2))


class ScriptedLLM:
    """Plays back a fixed sequence of replies; records what each round received.

    Stands in for a real tool-calling LLM behind the shared Gateway, so tests
    can drive exact multi-round / multi-tool behaviour.
    """

    def __init__(self, *steps: ScriptStep, repeat_last: bool = False) -> None:
        self.steps = list(steps)
        self.repeat_last = repeat_last
        self.received: list[list[ChatMessage]] = []
        self.tools_received: list[list[dict[str, Any]]] = []

    async def complete(self, messages, tools) -> LLMReply:
        self.received.append([m.model_copy(deep=True) for m in messages])
        self.tools_received.append(tools)
        index = len(self.received) - 1
        if index >= len(self.steps):
            if not self.repeat_last:
                raise AssertionError("ScriptedLLM called more times than scripted")
            index = len(self.steps) - 1
        step = self.steps[index]
        if isinstance(step, Exception):
            raise step
        if callable(step):
            return await step()
        return step


def slow(reply: LLMReply, seconds: float) -> Callable[[], Awaitable[LLMReply]]:
    async def _step() -> LLMReply:
        await asyncio.sleep(seconds)
        return reply
    return _step


class HashingEmbedder:
    """TEST-ONLY deterministic Embedder: hashed bag of words, 384 dimensions, unit length.

    Texts sharing words get similar vectors, so ranking is predictable without the
    real model. ``calls`` counts embedded texts (to check what was re-embedded).
    """

    model_name = "test/hashing-bow-384"
    dimensions = 384

    def __init__(self) -> None:
        self.calls = 0

    def _vector(self, text: str) -> list[float]:
        import hashlib
        import re
        vec = [0.0] * self.dimensions
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            h = int.from_bytes(hashlib.sha256(word.encode()).digest()[:4], "big")
            vec[h % self.dimensions] += 1.0
        norm = sum(x * x for x in vec) ** 0.5
        return [x / norm for x in vec] if norm else vec

    def embed_documents(self, texts):
        self.calls += len(texts)
        return [self._vector(t) for t in texts]

    def embed_query(self, text):
        return self.embed_documents([text])[0]
