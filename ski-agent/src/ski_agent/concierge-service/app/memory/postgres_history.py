"""PostgreSQL Conversation History (schema ``concierge`` in the group's ``ski`` database).

Configuration (environment, the group's names; never hardcoded):

    DB_URL                     postgresql://<host>:5432/ski, or keyword form "host=<host> dbname=ski"
                               (anything libpq accepts; a jdbc: URL or another scheme is rejected)
    DB_USER, DB_PASSWORD       optional if already in DB_URL
    HISTORY_DB_POOL_SIZE       max connections, default 3
    HISTORY_DB_TIMEOUT_S       wait for a connection / connect timeout, default 2.0
    HISTORY_MAX_MESSAGES       hard cap on messages returned by one read, default 100
    HISTORY_DB_STATEMENT_TIMEOUT_MS   server-side statement_timeout, default 2000 (0 = off)
    HISTORY_DB_LOCK_TIMEOUT_MS        server-side lock_timeout, default 1000 (0 = off)

Usage (worker side):

    history = PostgresConversationHistory.from_env()
    await history.open()          # opens the pool and creates the schema (IF NOT EXISTS)
    orchestrator = build_orchestrator(llm, history=history, retriever=retriever,
                                      registry=registry, tool_context=make_tool_context)
    ...
    await history.close()

Errors: an unreachable or too slow database (connection refused, pool timeout,
connection lost mid-query, statement_timeout / lock_timeout hit) raises
``HistoryUnavailableError``; other database errors raise
``HistoryError``. Ownership and partial-turn errors are as in ``history.py``.
Nothing here deletes old rows; see README "Retention".
"""

from __future__ import annotations

import logging
import math
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator, Mapping

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from app.memory.history import (
    ConversationOwnershipError,
    HistoryConflictError,
    HistoryError,
    HistoryUnavailableError,
    parse_skier_id,
)
from app.models.schemas import Message

log = logging.getLogger(__name__)

SCHEMA_FILE = Path(__file__).with_name("concierge_schema.sql")


class HistoryConfigError(ValueError):
    """Missing or invalid PostgreSQL history configuration."""


@dataclass(frozen=True)
class PostgresHistoryConfig:
    url: str
    user: str | None = None
    password: str | None = field(default=None, repr=False)
    pool_size: int = 3
    timeout_s: float = 2.0
    max_messages: int = 100
    statement_timeout_ms: int = 2000
    lock_timeout_ms: int = 1000

    def __post_init__(self) -> None:
        _check_conninfo(self.url)
        if self.pool_size < 1 or self.timeout_s <= 0 or self.max_messages < 1:
            raise HistoryConfigError(
                "pool_size and max_messages must be >= 1 and timeout_s > 0")
        if self.statement_timeout_ms < 0 or self.lock_timeout_ms < 0:
            raise HistoryConfigError("statement/lock timeouts must be >= 0 (0 = off)")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "PostgresHistoryConfig":
        env = os.environ if env is None else env
        url = env.get("DB_URL", "").strip()
        if not url:
            raise HistoryConfigError("DB_URL is not set (postgresql://<host>:5432/ski)")
        try:
            return cls(
                url=url,
                user=env.get("DB_USER") or None,
                password=env.get("DB_PASSWORD") or None,
                pool_size=int(env.get("HISTORY_DB_POOL_SIZE", "3")),
                timeout_s=float(env.get("HISTORY_DB_TIMEOUT_S", "2.0")),
                max_messages=int(env.get("HISTORY_MAX_MESSAGES", "100")),
                statement_timeout_ms=int(env.get("HISTORY_DB_STATEMENT_TIMEOUT_MS", "2000")),
                lock_timeout_ms=int(env.get("HISTORY_DB_LOCK_TIMEOUT_MS", "1000")),
            )
        except ValueError as exc:
            if isinstance(exc, HistoryConfigError):
                raise
            raise HistoryConfigError(f"invalid history setting: {exc}") from None

    def conninfo(self) -> str:
        extra = {k: v for k, v in (("user", self.user), ("password", self.password)) if v}
        # Server-side limits for every statement of these sessions: a stuck lock or a slow server
        # ends as QueryCanceled / LockNotAvailable (both OperationalError -> HistoryUnavailableError).
        options = (f"-c statement_timeout={self.statement_timeout_ms} "
                   f"-c lock_timeout={self.lock_timeout_ms}")
        # libpq takes whole seconds and treats 1 as 2
        return make_conninfo(self.url, connect_timeout=max(2, math.ceil(self.timeout_s)),
                             options=options, **extra)


_CONNINFO_FORMS = 'postgresql://<host>:5432/ski or "host=<host> dbname=ski"'


def _check_conninfo(url: str) -> None:
    """Accept what libpq accepts: a postgresql:// (or postgres://) URL or a keyword string.

    The messages never echo the value: it may contain a password.
    """
    text = url.strip()
    if not text:
        raise HistoryConfigError(f"database connection string is empty (use {_CONNINFO_FORMS})")
    if text.lower().startswith("jdbc:"):
        raise HistoryConfigError("database connection string is a JDBC URL; "
                                 f"the Python service needs {_CONNINFO_FORMS}")
    if "://" in text.split("=", 1)[0] and not text.startswith(("postgresql://", "postgres://")):
        raise HistoryConfigError(f"unsupported database URL scheme (use {_CONNINFO_FORMS})")
    try:
        conninfo_to_dict(text)
    except psycopg.ProgrammingError:     # the driver's message quotes the string: not passed on
        raise HistoryConfigError(f"invalid database connection string (use {_CONNINFO_FORMS})") from None


class PostgresConversationHistory:
    def __init__(self, config: PostgresHistoryConfig) -> None:
        self.config = config
        self._pool = AsyncConnectionPool(
            config.conninfo(),
            min_size=1,
            max_size=config.pool_size,
            timeout=config.timeout_s,
            check=AsyncConnectionPool.check_connection,  # drop connections broken by a DB restart
            open=False,
            name="concierge-history",
        )

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "PostgresConversationHistory":
        return cls(PostgresHistoryConfig.from_env(env))

    async def open(self, *, ensure_schema: bool = True) -> None:
        """Open the pool (without waiting for it) and create the schema if asked.

        Raises ``HistoryUnavailableError`` if the schema cannot be created; the
        pool is closed again in that case.
        """
        await self._pool.open(wait=False)
        if ensure_schema:
            try:
                await self.ensure_schema()
            except BaseException:
                await self._pool.close()
                raise

    async def close(self) -> None:
        await self._pool.close()

    @property
    def pool(self) -> AsyncConnectionPool:
        """The Concierge's PostgreSQL pool, shared with Resort RAG (``PgVectorResortRetriever``).

        This object opens and closes it; borrowers only take connections. One pool of
        ``HISTORY_DB_POOL_SIZE`` connections serves both, so the agent node's connection
        count to the shared database does not grow with RAG.
        """
        return self._pool

    async def __aenter__(self) -> "PostgresConversationHistory":
        await self.open()
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.close()

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[psycopg.AsyncConnection]:
        try:
            async with self._pool.connection() as conn, conn.transaction():
                yield conn
        # OperationalError includes QueryCanceled (statement_timeout) and LockNotAvailable (lock_timeout)
        except (PoolTimeout, psycopg.OperationalError) as exc:
            raise HistoryUnavailableError(f"conversation history store unavailable: {exc}") from exc
        except psycopg.Error as exc:
            raise HistoryError(f"conversation history database error: {exc}") from exc

    async def ensure_schema(self) -> None:
        sql = SCHEMA_FILE.read_text(encoding="utf-8")
        async with self._transaction() as conn:
            # replicas starting together must not race on CREATE ... IF NOT EXISTS
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('concierge.schema'))")
            await conn.execute(sql)

    async def get_recent(self, conversation_id: str, skier_id: int, limit: int) -> list[Message]:
        skier_id = parse_skier_id(skier_id)
        if limit <= 0:
            return []
        limit = min(limit, self.config.max_messages)
        async with self._transaction() as conn:
            cur = await conn.execute(
                "SELECT skier_id FROM concierge.conversations WHERE id = %s", (conversation_id,))
            row = await cur.fetchone()
            if row is None:
                return []
            if row[0] != skier_id:
                raise ConversationOwnershipError(
                    "conversation does not belong to the requesting skier")
            cur = await conn.execute(
                "SELECT role, content, created_at FROM concierge.conversation_messages "
                "WHERE conversation_id = %s ORDER BY id DESC LIMIT %s",
                (conversation_id, limit))
            rows = await cur.fetchall()
        return [Message(role=r, content=c, created_at=t) for r, c, t in reversed(rows)]

    async def append_turn(
        self, conversation_id: str, skier_id: int, job_id: str, question: str, answer: str
    ) -> None:
        """One transaction: create/verify the conversation, insert both messages, touch updated_at.

        Concurrent writes to one conversation wait on its row lock; a concurrent retry
        of the same job then finds both rows (UNIQUE constraint) and does nothing.
        """
        skier_id = parse_skier_id(skier_id)
        async with self._transaction() as conn:
            await conn.execute(
                "INSERT INTO concierge.conversations (id, skier_id) VALUES (%s, %s) "
                "ON CONFLICT (id) DO NOTHING", (conversation_id, skier_id))
            # FOR UPDATE: the row lock (held until commit) keeps one turn's two message ids adjacent
            # when two jobs of one conversation write at once. Not job ordering: that is the queue's.
            cur = await conn.execute(
                "SELECT skier_id FROM concierge.conversations WHERE id = %s FOR UPDATE",
                (conversation_id,))
            (owner,) = await cur.fetchone()
            if owner != skier_id:
                raise ConversationOwnershipError(
                    "conversation does not belong to the requesting skier")

            inserted = []
            for role, content in (("user", question), ("assistant", answer)):
                cur = await conn.execute(
                    "INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
                    "VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (conversation_id, job_id, role) DO NOTHING RETURNING id",
                    (conversation_id, job_id, role, content))
                if await cur.fetchone() is not None:
                    inserted.append(role)

            if not inserted:
                log.info("history turn of job %s already saved; retry is a no-op", job_id)
                return
            if len(inserted) == 1:  # raising rolls back the row inserted above
                raise HistoryConflictError(
                    f"job {job_id} has a partial turn in conversation {conversation_id}")
            await conn.execute(
                "UPDATE concierge.conversations SET updated_at = NOW() WHERE id = %s",
                (conversation_id,))
