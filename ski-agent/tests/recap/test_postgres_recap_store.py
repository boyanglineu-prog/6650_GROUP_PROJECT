"""PostgresRecapStore against a real PostgreSQL. Skipped unless AGENT_TEST_DB_DSN is set; drops daily_recap."""
import os
import threading

import pytest

from ski_agent.recap.recap_store import StoredRecap
from ski_agent.shared.job import UsageMeter

DSN = os.environ.get("AGENT_TEST_DB_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="AGENT_TEST_DB_DSN not set")

if DSN:
    psycopg2 = pytest.importorskip("psycopg2")
    from ski_agent.recap.recap_store import PostgresRecapStore


@pytest.fixture
def store():
    conn = psycopg2.connect(DSN)
    conn.autocommit = True
    conn.cursor().execute("DROP TABLE IF EXISTS daily_recap")
    s = PostgresRecapStore(DSN, max_conn=4)
    yield s
    s.close()
    conn.close()


def test_create_table_is_idempotent(store):
    store.create_table()
    store.create_table()
    assert store.get(7, 12) is None


def test_workers_creating_the_table_at_once(store):
    errors = []

    def create():
        try:
            store.create_table()
        except Exception as e:                 # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=create) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == [] and store.get(7, 12) is None


def test_save_once_and_only_upgrade(store):
    store.create_table()
    m = UsageMeter(llm_calls=1, tokens_in=120, tokens_out=29, cost_usd=0.0008)
    assert store.save(StoredRecap(7, 12, "facts only", True, "circuit_open"), UsageMeter())
    assert not store.save(StoredRecap(7, 12, "facts only again", True, "circuit_open"), UsageMeter())
    assert store.save(StoredRecap(7, 12, "full", False), m)              # degraded -> full
    assert not store.save(StoredRecap(7, 12, "facts only", True), UsageMeter())   # full -> degraded: never
    r = store.get(7, 12)
    assert (r.answer, r.degraded, r.fallback_reason) == ("full", False, None)
