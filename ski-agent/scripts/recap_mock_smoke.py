#!/usr/bin/env python3
"""Run N recaps against a running mock LLM and print outcomes, fallback reasons, cost and the breaker state.

    python3 mock_llm.py                                                 # in the course tools/mock-llm folder
    .venv/bin/python scripts/recap_mock_smoke.py --n 40 --concurrency 8 [--llm http://localhost:9000]

Stats come from a stub (no ski-server needed); the model calls are real and go through the same gateway as
production: ResilientLlmClient over LlmApi.
"""
import argparse
import asyncio
import os
import statistics
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from ski_agent.shared.job import Job  # noqa: E402
from ski_agent.recap_service.recap_handler import RecapHandler  # noqa: E402
from ski_agent.recap_service.recap_store import InMemoryRecapStore  # noqa: E402
from ski_agent.gateway.circuit_breaker import CircuitBreaker  # noqa: E402
from ski_agent.shared.deadline import Deadline  # noqa: E402
from ski_agent.gateway.llm_api import LlmApi  # noqa: E402
from ski_agent.gateway.resilient_llm_client import ResilientLlmClient  # noqa: E402
from ski_agent.tools.ski_api_client import ApiResponse  # noqa: E402
from ski_agent.tools.tool_registry import ToolRegistry  # noqa: E402


class StubApi:
    def get_skier_stats(self, skier_id, deadline):
        return ApiResponse({"skierID": skier_id, "totalRuns": 40, "totalVertical": 28000, "favoriteLift": 12,
                            "favoriteLiftRuns": 9,
                            "perResortDay": [{"resortID": 3, "dayID": 12, "runs": 22, "vertical": 14000},
                                             {"resortID": 3, "dayID": 9, "runs": 18, "vertical": 14000}]}, 1, 1.0)


async def run_all(a):
    api = LlmApi(a.llm)                          # the async HTTP client must live on this event loop
    llm = ResilientLlmClient(api, CircuitBreaker())
    handler = RecapHandler(ToolRegistry(StubApi()), llm, InMemoryRecapStore())
    gate = asyncio.Semaphore(a.concurrency)      # at most this many recaps in flight

    async def one(i):
        async with gate:
            t = time.monotonic()
            job = Job(job_id=f"smoke-{i}", kind="recap", skier_id=i + 1, day_id=12)
            r = await handler.handle(job, Deadline.after(12))
            return r, time.monotonic() - t

    try:
        return await asyncio.gather(*(one(i) for i in range(a.n))), llm
    finally:
        await api.aclose()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="http://localhost:9000")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--concurrency", "--threads", type=int, default=8)
    a = ap.parse_args()

    t0 = time.monotonic()
    results, llm = asyncio.run(run_all(a))
    wall = time.monotonic() - t0

    lat = sorted(s for _, s in results)
    reasons = Counter(r.fallback_reason or "full" for r, _ in results)
    cost = sum(r.usage.cost_usd for r, _ in results)
    print(f"{a.n} recaps in {wall:.1f}s ({a.n / wall:.1f}/s), status {dict(Counter(r.status for r, _ in results))}")
    print(f"latency p50 {statistics.median(lat):.2f}s  p95 {lat[int(0.95 * (len(lat) - 1))]:.2f}s  max {lat[-1]:.2f}s")
    print(f"outcome {dict(reasons)}  (fallback share {1 - reasons['full'] / a.n:.0%})")
    print(f"cost ${cost:.5f} total, ${cost / a.n * 1000:.3f} per 1K recaps;"
          f" retries {sum(r.usage.retries for r, _ in results)}")
    print(f"llm {llm.stats()}")
    print("sample:", results[0][0].answer.replace("\n", " | "))


if __name__ == "__main__":
    main()
