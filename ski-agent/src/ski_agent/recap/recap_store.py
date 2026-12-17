"""Save each (skier, day) recap once. Table: daily_recap_schema.sql.

Why: the batch can be triggered twice and a job can be delivered twice (crash before the ack). The primary key makes
the save idempotent, and a stored full recap is returned without calling the model again (cost 0).

Upgrade rule: a degraded recap (written while the model was down) may be replaced by a full one later, never the
other way round.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

from typing_extensions import Protocol

from ski_agent.shared.job import UsageMeter


@dataclass(frozen=True)
class StoredRecap:
    skier_id: int
    day_id: int
    answer: str
    degraded: bool
    fallback_reason: Optional[str] = None


class RecapStore(Protocol):
    def get(self, skier_id: int, day_id: int) -> Optional[StoredRecap]: ...

    def save(self, recap: StoredRecap, usage: UsageMeter) -> bool:
        """True if this call inserted or upgraded the row; False if a recap at least as good was there already."""
        ...


class InMemoryRecapStore:
    """For tests and local runs without PostgreSQL. Same rules as the SQL version."""

    def __init__(self) -> None:
        self._rows: Dict[Tuple[int, int], StoredRecap] = {}
        self._lock = threading.Lock()

    def get(self, skier_id: int, day_id: int) -> Optional[StoredRecap]:
        with self._lock:
            return self._rows.get((skier_id, day_id))

    def save(self, recap: StoredRecap, usage: UsageMeter) -> bool:
        key = (recap.skier_id, recap.day_id)
        with self._lock:
            old = self._rows.get(key)
            if old is None or (old.degraded and not recap.degraded):
                self._rows[key] = recap
                return True
            return False


_UPSERT = """
INSERT INTO daily_recap (skier_id, day_id, answer, degraded, fallback_reason,
                         llm_calls, tokens_in, tokens_out, cost_usd, created_ms)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (skier_id, day_id) DO UPDATE
   SET answer = EXCLUDED.answer, degraded = EXCLUDED.degraded, fallback_reason = EXCLUDED.fallback_reason,
       llm_calls = EXCLUDED.llm_calls, tokens_in = EXCLUDED.tokens_in, tokens_out = EXCLUDED.tokens_out,
       cost_usd = EXCLUDED.cost_usd, created_ms = EXCLUDED.created_ms
 WHERE daily_recap.degraded AND NOT EXCLUDED.degraded
"""

_SELECT = "SELECT answer, degraded, fallback_reason FROM daily_recap WHERE skier_id = %s AND day_id = %s"

DAILY_RECAP_SQL = Path(__file__).resolve().parent / "daily_recap_schema.sql"


class PostgresRecapStore:
    """psycopg2 with a small thread-safe pool. dsn like "host=10.0.1.9 dbname=ski user=... password=..."."""

    def __init__(self, dsn: str, max_conn: int = 4):
        from psycopg2.pool import ThreadedConnectionPool   # imported here so tests do not need psycopg2
        self._pool = ThreadedConnectionPool(1, max_conn, dsn)

    def create_table(self) -> None:
        """Create daily_recap if it does not exist (daily_recap_schema.sql)."""
        from psycopg2 import IntegrityError
        conn = self._pool.getconn()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(DAILY_RECAP_SQL.read_text())
        except IntegrityError:
            pass                               # created at the same moment by another worker
        finally:
            self._pool.putconn(conn)

    def get(self, skier_id: int, day_id: int) -> Optional[StoredRecap]:
        conn = self._pool.getconn()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(_SELECT, (skier_id, day_id))
                row = cur.fetchone()
        finally:
            self._pool.putconn(conn)
        return None if row is None else StoredRecap(skier_id, day_id, row[0], row[1], row[2])

    def save(self, recap: StoredRecap, usage: UsageMeter) -> bool:
        conn = self._pool.getconn()
        try:
            with conn, conn.cursor() as cur:   # `with conn` commits, or rolls back on an exception
                cur.execute(_UPSERT, (recap.skier_id, recap.day_id, recap.answer, recap.degraded,
                                      recap.fallback_reason, usage.llm_calls, usage.tokens_in, usage.tokens_out,
                                      usage.cost_usd, int(time.time() * 1000)))
                return cur.rowcount == 1
        finally:
            self._pool.putconn(conn)

    def close(self) -> None:
        self._pool.closeall()
