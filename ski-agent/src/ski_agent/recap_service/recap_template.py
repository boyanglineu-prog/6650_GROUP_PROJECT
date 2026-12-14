"""Text built from facts only, no model. It opens every recap, and it is the whole recap when degraded
(the assignment's fallback option "stats only, no narrative").
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

from ski_agent.recap_service.recap_facts import RecapFacts

SYSTEM_PROMPT = ("You write a skier's end-of-day recap in 2-3 upbeat sentences. "
                 "Use only the numbers given; do not invent or change any number.")


def facts_sentence(f: RecapFacts) -> str:
    """e.g. "On day 12 you skied 14,000 vertical feet across 22 runs at resort 3; your favorite lift is
    Summit Express (15 runs). Season so far: 51,000 vertical feet and 80 runs over 4 days; your best day was day 9
    with 18,000 feet." """
    parts: List[str] = []
    if f.rode_that_day:
        where = ""
        if len(f.day_resorts) == 1:
            where = f" at resort {f.day_resorts[0]}"
        elif f.day_resorts:
            where = " at resorts " + ", ".join(str(r) for r in f.day_resorts)
        first = f"On day {f.day_id} you skied {f.day_vertical:,} vertical feet across {_n(f.day_runs, 'run')}{where}"
    else:
        first = f"You did not ride on day {f.day_id}"
    if f.favorite_lift_name:
        first += f"; your favorite lift is {f.favorite_lift_name} ({_n(f.favorite_lift_runs, 'run')})"
    parts.append(first + ".")
    parts.append(f"Season so far: {f.season_vertical:,} vertical feet and {_n(f.season_runs, 'run')} over "
                 f"{_n(f.season_days, 'day')}; your best day was day {f.best_day_id} with "
                 f"{f.best_day_vertical:,} feet.")
    return " ".join(parts)


def no_rides_text(skier_id: int) -> str:
    """404 or empty stats: still status "done" (handshake 2b), not "failed"."""
    return f"Skier {skier_id} has no rides yet, so there is nothing to recap."


def llm_messages(f: RecapFacts) -> List[Dict[str, Any]]:
    """The narrative prompt. No tools are sent, so the mock never answers with a tool_call: a recap is at most one
    model call, which keeps its latency and cost predictable."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(f.as_prompt_dict(), separators=(",", ":"))},
    ]


def _n(k: int, word: str) -> str:
    return f"{k:,} {word}" + ("" if k == 1 else "s")
