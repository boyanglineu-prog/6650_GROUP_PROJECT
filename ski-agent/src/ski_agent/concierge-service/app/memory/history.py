"""Concierge Conversation History.

Separate from Resort RAG: this stores what was said in a conversation, not
facts about the resort. Only user-facing turns are stored: the question and the
final answer of a completed job (never system prompts, tool calls or results).

Semantics shared by every implementation:

* A conversation has one owner (``skier_id``), fixed when its first turn is saved.
* ``get_recent`` on an unknown conversation returns ``[]`` (a new conversation).
  On a conversation owned by another skier it raises
  ``ConversationOwnershipError``; it never returns another skier's messages.
* ``append_turn`` saves the question and the answer together, or neither.
  ``job_id`` is the idempotency key: saving the same job's turn again is a
  no-op (first write wins). If only one of the two messages of a job exists, it
  raises ``HistoryConflictError`` and writes nothing.

The PostgreSQL implementation is in ``app/memory/postgres_history.py``.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Protocol

from app.models.schemas import Message

_INT32_MAX = 2_147_483_647
_DIGITS = re.compile(r"[0-9]+")


class HistoryError(Exception):
    """Base class for Conversation History failures."""


class HistoryUnavailableError(HistoryError):
    """The store cannot be reached (connection refused, pool timeout, lost connection)."""


class ConversationOwnershipError(HistoryError):
    """The conversation belongs to a different skier."""


class HistoryConflictError(HistoryError):
    """The stored turn of this job is partial (only the question or only the answer)."""


class InvalidSkierIdError(HistoryError, ValueError):
    """A skier id that is not a positive 32-bit integer (the Java backend's INT)."""


def parse_skier_id(value: object) -> int:
    """Convert a trusted skier id (int, or a string of digits) to the database INT.

    Strict on purpose: no signs, spaces or prefixes, and 1..2^31-1, so the value
    always matches the Java tables' ``skier_id INT``.
    """
    if isinstance(value, bool):
        raise InvalidSkierIdError("skier_id must be an integer, not a bool")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and _DIGITS.fullmatch(value):
        number = int(value)
    else:
        raise InvalidSkierIdError(f"skier_id must be a positive integer, got {value!r}")
    if not 1 <= number <= _INT32_MAX:
        raise InvalidSkierIdError(f"skier_id out of range 1..{_INT32_MAX}: {number}")
    return number


class ConversationHistory(Protocol):
    async def get_recent(self, conversation_id: str, skier_id: int, limit: int) -> list[Message]:
        """Up to ``limit`` most recent messages, oldest first ([] if the conversation is unknown)."""
        ...

    async def append_turn(
        self, conversation_id: str, skier_id: int, job_id: str, question: str, answer: str
    ) -> None:
        """Save one job's question and answer atomically; idempotent per ``job_id``."""
        ...


class InMemoryConversationHistory:
    """TEST-ONLY: process-local, non-persistent history with the same semantics.

    Production uses ``PostgresConversationHistory``; ``build_orchestrator``
    requires a history to be passed, so this is never picked silently.
    """

    def __init__(self) -> None:
        self._owners: dict[str, int] = {}
        self._turns: dict[str, list[tuple[str, Message]]] = defaultdict(list)  # (job_id, message)

    def _check_owner(self, conversation_id: str, skier_id: int) -> None:
        if self._owners[conversation_id] != skier_id:
            raise ConversationOwnershipError(
                "conversation does not belong to the requesting skier")

    async def get_recent(self, conversation_id: str, skier_id: int, limit: int) -> list[Message]:
        skier_id = parse_skier_id(skier_id)
        if limit <= 0 or conversation_id not in self._owners:
            return []
        self._check_owner(conversation_id, skier_id)
        return [m for _, m in self._turns[conversation_id][-limit:]]

    async def append_turn(
        self, conversation_id: str, skier_id: int, job_id: str, question: str, answer: str
    ) -> None:
        skier_id = parse_skier_id(skier_id)
        if conversation_id in self._owners:
            self._check_owner(conversation_id, skier_id)
        roles = {m.role for j, m in self._turns[conversation_id] if j == job_id}
        if roles == {"user", "assistant"}:
            return  # retry of a saved job: no-op
        if roles:
            raise HistoryConflictError(f"job {job_id} has a partial turn: {sorted(roles)}")
        self._owners.setdefault(conversation_id, skier_id)
        self._turns[conversation_id] += [
            (job_id, Message(role="user", content=question)),
            (job_id, Message(role="assistant", content=answer)),
        ]
