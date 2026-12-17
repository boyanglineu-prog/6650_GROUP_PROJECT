# EXAMPLE: the three model conditions side by side, from local sample data

> **Not a measurement of the concierge.** The test ran for real on the laptop stack (JMeter, the WebSocket, the server,
> the queue, the job rows, the summary and the comparison), but no agent and no model ran: the job results came from
> `sample_jobs.py`, which takes jobs off the queue and finishes them after **made-up** delays. What this shows is the
> layout of the comparison and what each row means. Its numbers follow from the made-up rules below, not from the agent
> or the mock model.

> **Older than the agent.** These runs are from 2026-12-13, before the agent worker was in the repository, and used the
> older questions (`ask` and `recap`). The load is now `ask` questions only, and the table has one more row (the reasons
> of degraded and failed jobs). The real agent also behaves differently from the made-up rules below: it gives up a model
> call after 3 s, tries up to 3 times, and has a circuit breaker.

`comparison.md` is the side-by-side table (made with `../compare_concierge.py --example`). `runs/<condition>/` holds each
run's summary, checks, settings and run record. The raw results stay on the laptop.

## How the sample job results were made (`sample_jobs.py`)

8 workers take jobs off `concierge.jobs` and write the job rows as `HANDSHAKE_AGENT.md` asks: `running`, then `done` or
`failed`. A job already older than 12 s when picked up is closed as `failed` (`sla_expired_in_queue`). Per condition:

| condition | made-up rule | imitates (the assignment's mock knobs) |
|---|---|---|
| healthy | one model call of about 1.2 s | the mock's defaults |
| slow | 40% of the calls stall; the call is given up after 10 s and the answer is the degraded "facts only" fallback | `MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000` |
| rate-limited | 30% of the call attempts get 429; retry after 0.5-1 s, at most 3 attempts, then the degraded fallback | `MOCK_LLM_RATE_LIMIT_RATE=0.3` |

Made-up prices: $0.50 per million tokens in and $1.50 per million out, counted only for calls that returned.

The runs: laptop stack with PostgreSQL 16 in Docker, 2 questions/s for 90 s, the first 20 s not measured, 50
connections. The settings and the questions file were the same in all three runs.

## Reading the table (in this sample data)

- **healthy:** every question answered, p50 1.5 s and p99 3.1 s from sending to the final reply; the queue never held more than 1 job.
- **slow:** the 10 s stalls are more than 8 workers can serve at 2 questions/s. A queue formed (up to 32 jobs; queue
  wait p50 11.2 s), 31% of the users got a timeout (504) and 19% a failure (jobs too old to start). Users saw no
  degraded answers, but the job rows have 31% degraded: those answers came after the user's 15 s timeout. Cost per
  1,000 questions is about half of healthy's, because the stalled calls and the expired jobs returned no tokens.
- **rate-limited:** every question answered, 6.4% degraded (3 refusals in a row), 0.5 retries per question, about 0.26 s
  more at p50 than healthy.

These differences come from the made-up rules, so they say nothing about how the agent will behave. With the real
agent and mock model, the same table shows that.

## A provisional cost (`runs/no-agent-provisional/`)

When expected job rows are missing (a reply without a job id, or an id not among the rows read), or found jobs are
still `queued` or `running` when a run reads its rows, the summary counts them and marks the cost **PROVISIONAL**
(their cost is not in it yet: the final cost is at least that). The three runs above had all 140 expected rows each,
all finished when the rows were read (5-6 s after the last reply). The check run with no agent shows the case: its
54 jobs were all still `queued`:

> 54 of 54 expected job rows found: queued 54; ... cost so far $0: **$0.0 per 1,000 questions, PROVISIONAL**: 54 of 54
> found jobs not finished when the rows were read (queued 54, running 0). Their cost is not in it yet, so the final cost
> is at least this.

Its settings differ from the three runs above (40 s of sending, 10 s warm-up), so it is not a column of the table.

## Making it again

On the laptop stack (`LOCAL_PG=docker bash ../../local/local_stack.sh start`), from `ski-client/jmeter/concierge`, for
each condition in turn (an empty queue first, the sample jobs in the background, then the test; `--no-post`, because
the sample answers are placeholders, not recaps):

```bash
docker exec skitrak-rabbit rabbitmqctl -q purge_queue concierge.jobs
python3 example/sample_jobs.py --condition slow --seconds 300 --psql "psql -h localhost -p 55434 -U ski -d ski" --rabbit-env ~/skitrak-local/local.env &
bash run_concierge.sh example_slow --no-post --condition slow --model "EXAMPLE: sample data from example/sample_jobs.py --condition slow (no agent, no model)" -Jrate=2 -Jsend_s=90 -Jwarmup=20 -Jrampup=5
kill %1
```

Then, after the healthy, slow and rate-limited runs:

```bash
python3 compare_concierge.py ../results/concierge_example_healthy_* ../results/concierge_example_slow_* ../results/concierge_example_rate-limited_* --example --out-md ../results/concierge_example_comparison.md
```
