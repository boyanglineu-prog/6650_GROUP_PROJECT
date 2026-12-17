"""JobStore against a real PostgreSQL: the idempotency is in the SQL, so it is tested on the SQL.

    AGENT_TEST_DB_DSN="host=127.0.0.1 port=5432 dbname=ski_test user=postgres" \
        .venv/bin/python -m pytest tests/worker/test_job_store.py

Skipped when AGENT_TEST_DB_DSN is not set. The tests drop and recreate concierge_job: never point them at a real database.
"""
import asyncio
import os

import pytest

from ski_agent.shared.job import JobResult, UsageMeter

DSN = os.environ.get("AGENT_TEST_DB_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="AGENT_TEST_DB_DSN not set")

if DSN:
    import psycopg
    from ski_agent.worker.job_store import JobStore

# the table as ski-server creates it (ski-server/src/main/java/util/JobStore.java)
SCHEMA = """
DROP TABLE IF EXISTS concierge_job;
CREATE TABLE concierge_job (
    job_id TEXT PRIMARY KEY, kind TEXT NOT NULL, conversation_id TEXT, skier_id INT NOT NULL, resort_id INT, day_id INT,
    question TEXT, status TEXT NOT NULL, answer TEXT, degraded BOOLEAN NOT NULL DEFAULT FALSE,
    fallback_reason TEXT, error TEXT, llm_calls INT NOT NULL DEFAULT 0, retries INT NOT NULL DEFAULT 0,
    tokens_in INT NOT NULL DEFAULT 0, tokens_out INT NOT NULL DEFAULT 0, cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_ms BIGINT NOT NULL, started_ms BIGINT, finished_ms BIGINT);
"""


@pytest.fixture
def db():
    """A fresh concierge_job table. insert(job_id, age_ms=0) adds a queued row the way the server does."""
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(SCHEMA)

        def insert(job_id, age_ms=0, kind="ask"):
            conn.execute("INSERT INTO concierge_job (job_id, kind, skier_id, question, status, created_ms) "
                         "VALUES (%s, %s, 7, 'how did I do?', 'queued', "
                         "(EXTRACT(EPOCH FROM clock_timestamp()) * 1000)::bigint - %s)", (job_id, kind, age_ms))

        def row(job_id):
            cur = conn.execute("SELECT status, answer, degraded, fallback_reason, error, llm_calls, retries, "
                               "tokens_in, tokens_out, cost_usd, started_ms, finished_ms FROM concierge_job "
                               "WHERE job_id = %s", (job_id,))
            names = [d.name for d in cur.description]
            r = cur.fetchone()
            return None if r is None else dict(zip(names, r))

        yield insert, row


def with_store(fn):
    """Run fn(store) on a fresh event loop with a freshly opened store."""
    async def go():
        store = await JobStore.open(DSN, max_size=4)
        try:
            return await fn(store)
        finally:
            await store.close()
    return asyncio.run(go())


def done(answer="You skied 14,000 ft.", degraded=False, reason=None):
    return JobResult(status="done", answer=answer, degraded=degraded, fallback_reason=reason,
                     usage=UsageMeter(llm_calls=1, retries=2, tokens_in=120, tokens_out=29, cost_usd=0.0007951))


def test_begin_marks_a_queued_job_running(db):
    insert, row = db
    insert("j1", age_ms=2500)
    r = with_store(lambda s: s.begin("j1"))
    assert r.status == "queued" and not r.finished
    assert 2500 <= r.age_ms < 4500                      # the age is measured on the database clock
    assert row("j1")["status"] == "running" and row("j1")["started_ms"] is not None


def test_begin_on_a_redelivered_running_job_keeps_it_running(db):
    insert, row = db
    insert("j1")
    with_store(lambda s: s.begin("j1"))
    started = row("j1")["started_ms"]
    r = with_store(lambda s: s.begin("j1"))             # the worker crashed before the ack: same job again
    assert r.status == "running" and not r.finished
    assert row("j1")["started_ms"] == started


def test_begin_on_unknown_job_is_none(db):
    assert with_store(lambda s: s.begin("nope")) is None


def test_finish_writes_every_field(db):
    insert, row = db
    insert("j1")
    with_store(lambda s: s.begin("j1"))
    assert with_store(lambda s: s.finish("j1", done(degraded=True, reason="circuit_open"))) is True
    r = row("j1")
    assert (r["status"], r["answer"], r["degraded"], r["fallback_reason"], r["error"]) == \
           ("done", "You skied 14,000 ft.", True, "circuit_open", None)
    assert (r["llm_calls"], r["retries"], r["tokens_in"], r["tokens_out"]) == (1, 2, 120, 29)
    assert r["cost_usd"] == pytest.approx(0.000795) and r["finished_ms"] >= r["started_ms"]


def test_failed_job(db):
    insert, row = db
    insert("j1")
    failed = JobResult(status="failed", error="sla_expired_in_queue")
    assert with_store(lambda s: s.finish("j1", failed)) is True       # finish without begin: queued -> failed
    r = row("j1")
    assert (r["status"], r["answer"], r["error"], r["cost_usd"]) == ("failed", None, "sla_expired_in_queue", 0)


def test_second_finish_changes_nothing(db):
    insert, row = db
    insert("j1")
    assert with_store(lambda s: s.finish("j1", done("first"))) is True
    assert with_store(lambda s: s.finish("j1", done("second"))) is False
    assert row("j1")["answer"] == "first"
    r = with_store(lambda s: s.begin("j1"))
    assert r.status == "done" and r.finished and row("j1")["status"] == "done"


def test_concurrent_finishes_only_one_wins(db):
    """Two deliveries of the same job finishing at the same moment: exactly one may publish and count the cost."""
    insert, row = db
    insert("j1")

    async def race(s):
        return await asyncio.gather(*(s.finish("j1", done(f"answer {i}")) for i in range(4)))

    wins = with_store(race)
    assert sorted(wins) == [False, False, False, True]
    assert row("j1")["answer"] == f"answer {wins.index(True)}"


def test_check_table(db):
    with_store(lambda s: s.check_table())                 # exists: no error
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DROP TABLE concierge_job")
    with pytest.raises(RuntimeError, match="concierge_job not found"):
        with_store(lambda s: s.check_table())
