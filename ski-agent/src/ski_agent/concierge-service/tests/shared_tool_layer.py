"""TEST-ONLY: make the shared Tool Layer importable as ``ski_agent.tools.*``.

The workspace holds only two files of the teammate's ``ski_agent`` package:
``ski-agent/tools/tool_registry.py`` and ``tool_specs.py``. Those REAL files are loaded
under their package names. The modules they import that are NOT in the workspace get
minimal stand-ins with only what ``tool_registry.py`` itself uses:

    ski_agent.contracts.errors.ToolError(tool, reason)  -> .reason
    ski_agent.contracts.job.Job                          -> .job_id .skier_id .friend_id .resort_id .day_id
    ski_agent.resilience.deadline.Deadline               -> passed through to the API client only
    ski_agent.tools.ski_api_client.SkiApiClient          -> a type annotation only

They are not implementations of the shared package. If the real ``ski_agent`` is
importable, nothing is replaced.
"""

from __future__ import annotations

import importlib.util
import sys
import threading
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

SHARED_TOOLS_DIR = Path(__file__).resolve().parents[2] / "tools"   # ski-agent/tools


def _package(name: str) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__path__ = []  # mark as a package
    sys.modules[name] = module
    return module


def _module(name: str, **attrs: Any) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module
    return module


def _load_real(name: str, filename: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, SHARED_TOOLS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# ---- stand-ins (shapes taken from how tool_registry.py uses them) ----
class ToolError(Exception):
    def __init__(self, tool: str, reason: str) -> None:
        super().__init__(f"{tool}: {reason}")
        self.tool = tool
        self.reason = reason


@dataclass
class Job:
    job_id: str
    skier_id: int
    friend_id: Optional[int] = None
    resort_id: Optional[int] = None
    day_id: Optional[int] = None


@dataclass
class Deadline:
    seconds: float


class SkiApiClient:
    """Type placeholder; tests pass FakeSkiApi instead."""


def install() -> bool:
    """Returns True if stand-ins were installed, False if the real package is used."""
    try:
        import ski_agent.tools.tool_registry  # noqa: F401
        return False
    except ModuleNotFoundError:
        pass
    for name in ("ski_agent", "ski_agent.contracts", "ski_agent.resilience", "ski_agent.tools"):
        _package(name)
    _module("ski_agent.contracts.errors", ToolError=ToolError)
    _module("ski_agent.contracts.job", Job=Job)
    _module("ski_agent.resilience.deadline", Deadline=Deadline)
    _module("ski_agent.tools.ski_api_client", SkiApiClient=SkiApiClient)
    _load_real("ski_agent.tools.tool_specs", "tool_specs.py")
    _load_real("ski_agent.tools.tool_registry", "tool_registry.py")
    return True


# ---- test double for the synchronous SkiApiClient -------------------------------------
@dataclass
class ApiResponse:
    data: Optional[dict]
    latency_ms: float = 1.0
    attempts: int = 1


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
        return ApiResponse(data)

    def get_resort_leaderboard(self, resort_id, deadline, day_id=None, top=10):
        self._enter("get_resort_leaderboard", ("leaderboard", resort_id, day_id, top))
        data = self.leaderboard_data if self.leaderboard_data is not None else {
            "resortID": resort_id, "entries": [{"skierID": 7, "vertical": 18000}], "note": "TEST DATA"}
        return ApiResponse(data)
