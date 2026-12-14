"""Tool definitions the model sees (OpenAI "tools" format). Layer 1 of the tool layer.

Order matters with the mock: when MOCK_LLM_TOOL_CALL_RATE > 0 it always calls tools[0] with {"skierID": 12345}, so
get_skier_stats goes first and its argument is named skierID (the same name as in ski-server's JSON).
A registers search_resort_info (RAG) with ToolRegistry.register(); it is not defined here.
"""
from __future__ import annotations

from typing import Any, Dict, List

GET_SKIER_STATS = "get_skier_stats"
GET_RESORT_LEADERBOARD = "get_resort_leaderboard"

SKIER_STATS_SPEC: Dict[str, Any] = {
    "type": "function",
    "function": {
        "name": GET_SKIER_STATS,
        "description": "Totals, runs and vertical per resort and day, and the favorite lift of one skier.",
        "parameters": {
            "type": "object",
            "properties": {"skierID": {"type": "integer", "minimum": 1, "maximum": 100000}},
            "required": ["skierID"],
        },
    },
}

RESORT_LEADERBOARD_SPEC: Dict[str, Any] = {
    "type": "function",
    "function": {
        "name": GET_RESORT_LEADERBOARD,
        "description": "Top skiers by vertical at a resort on a day (default: the resort's busiest day).",
        "parameters": {
            "type": "object",
            "properties": {
                "resortID": {"type": "integer", "minimum": 1, "maximum": 10},
                "dayID": {"type": "integer", "minimum": 1, "maximum": 366},
                "top": {"type": "integer", "minimum": 1, "maximum": 100},
            },
            "required": ["resortID"],
        },
    },
}

BUILTIN_SPECS: List[Dict[str, Any]] = [SKIER_STATS_SPEC, RESORT_LEADERBOARD_SPEC]   # keep get_skier_stats first
