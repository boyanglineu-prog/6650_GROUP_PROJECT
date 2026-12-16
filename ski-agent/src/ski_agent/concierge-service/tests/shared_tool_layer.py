"""TEST-ONLY: a fake for the shared Tool Layer's synchronous SkiApiClient.

The tests run the REAL shared ToolRegistry (``ski_agent.tools.tool_registry``); only the
HTTP client behind it is replaced, so no ski-server is needed.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Optional

from ski_agent.tools.ski_api_client import ApiResponse


# ---- test double for the synchronous SkiApiClient -------------------------------------
@dataclass
class FakeSkiApi:
    """Synchronous, like the calls tool_registry.py makes. Records calls and their threads.

    ``hang`` names methods that block until ``release`` is set (or 5 s): tests set it
    in teardown so no worker thread outlives the test.
    """

    calls: list = field(default_factory=list)
    threads: list = field(default_factory=list)
    hang: set = field(default_factory=set)
    release: threading.Event = field(default_factory=threading.Event)
    fail: dict = field(default_factory=dict)       # method -> exception to raise
    stats_data: Optional[dict] = None
    leaderboard_data: Optional[dict] = None

    def _enter(self, method: str, call: tuple) -> None:
        self.calls.append(call)
        self.threads.append(threading.current_thread().name)
        if method in self.hang:
            self.release.wait(5)
        if method in self.fail:
            raise self.fail[method]

    def get_skier_stats(self, skier_id, deadline):
        self._enter("get_skier_stats", ("stats", skier_id))
        data = self.stats_data if self.stats_data is not None else {
            "skierID": skier_id, "runs": 12, "vertical": 14400, "note": "TEST DATA"}
        return ApiResponse(data, attempts=1, latency_ms=1.0)

    def get_resort_leaderboard(self, resort_id, deadline, day_id=None, top=10):
        self._enter("get_resort_leaderboard", ("leaderboard", resort_id, day_id, top))
        data = self.leaderboard_data if self.leaderboard_data is not None else {
            "resortID": resort_id, "entries": [{"skierID": 7, "vertical": 18000}], "note": "TEST DATA"}
        return ApiResponse(data, attempts=1, latency_ms=1.0)
