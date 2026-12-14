"""INTEGRATION POINT: what the Concierge agent loop needs from the shared LLM Gateway.

This is NOT an LLM client and NOT the shared Gateway interface. The Gateway, the
Mock LLM integration, provider selection (Mock / Claude / OpenAI), timeouts,
retries, Retry-After, the circuit breaker and fallback all belong to another
teammate. Nothing here does I/O.

It only states the Concierge's minimum need: "messages + tool definitions in;
final text OR structured tool calls (+ token usage) out". When the shared
Gateway's real interface is available, a thin adapter maps it onto ``AgentLLM``
(or this Protocol is replaced by the shared types).

ASSUMPTION: field names follow the OpenAI chat-completions shape, because the
graded Mock LLM speaks ``POST /v1/chat/completions`` (messages, tools,
tool_calls, usage). ``ToolCall`` is flattened (OpenAI nests name/arguments under
``function``); ``arguments`` stays the raw JSON string the model produced, so
malformed JSON can be detected and rejected by the Concierge.
"""

from __future__ import annotations

from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: str = "{}"  # raw JSON text, untrusted


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)  # role == "assistant"
    tool_call_id: str | None = None                            # role == "tool"


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMReply(BaseModel):
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: TokenUsage | None = None
    finish_reason: str | None = None


class AgentLLM(Protocol):
    async def complete(self, messages: list[ChatMessage], tools: list[dict[str, Any]]) -> LLMReply:
        """One LLM round. Errors raised here end the job as ``llm_error``.

        TODO(integration): map the shared Gateway's error types (timeout,
        rate-limited after retries, circuit open) and any degraded/fallback
        signal once that interface is agreed.
        """
        ...
