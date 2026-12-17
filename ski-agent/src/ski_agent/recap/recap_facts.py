"""Turn the stats JSON into the facts of a recap. Pure functions, no I/O.

Numbers are computed here, never by the model: the mock returns canned text, and a real model can get arithmetic wrong.

Data limits (ski-server StatsDao.skierStatsFresh):
- perResortDay has runs and vertical per (resort, day); a skier can ride two resorts on one day, so sum per day
- favoriteLift is over ALL days (the API has no per-day lift), so the text says "favorite lift", not "today's"
- lift names are not in lift_vertical.json: a LiftNamer (e.g. from the concierge's resort corpus) gives them, else "Lift 12"
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

LiftNamer = Callable[[int], Optional[str]]   # lift id -> "Summit Express", or None if unknown


@dataclass(frozen=True)
class RecapFacts:
    skier_id: int
    day_id: int                   # the day being recapped
    day_runs: int
    day_vertical: int
    day_resorts: List[int]
    season_runs: int
    season_vertical: int
    season_days: int              # distinct days with rides
    best_day_id: int
    best_day_vertical: int
    favorite_lift_id: Optional[int]
    favorite_lift_name: Optional[str]
    favorite_lift_runs: int

    @property
    def rode_that_day(self) -> bool:
        return self.day_runs > 0

    def as_prompt_dict(self) -> Dict[str, Any]:
        """Compact form for the model prompt (short on purpose: the mock bills input as len(prompt)//4 tokens)."""
        d: Dict[str, Any] = {"day": self.day_id, "dayRuns": self.day_runs, "dayVerticalFt": self.day_vertical,
                             "seasonRuns": self.season_runs, "seasonVerticalFt": self.season_vertical,
                             "seasonDays": self.season_days, "bestDay": self.best_day_id,
                             "bestDayVerticalFt": self.best_day_vertical}
        if self.favorite_lift_name:
            d["favoriteLift"] = self.favorite_lift_name
            d["favoriteLiftRuns"] = self.favorite_lift_runs
        return d


def _rows(stats: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [r for r in (stats.get("perResortDay") or []) if r.get("dayID") is not None]


def pick_day(stats: Dict[str, Any], requested_day: Optional[int]) -> Optional[int]:
    """The day to recap: the requested day (batch recap of day D), else the latest day with rides (on-demand).
    None when the skier has no rides at all."""
    rows = _rows(stats)
    if not rows:
        return None
    if requested_day is not None:
        return int(requested_day)
    return max(int(r["dayID"]) for r in rows)


def compute_facts(stats: Dict[str, Any], day_id: int, lift_namer: Optional[LiftNamer] = None) -> RecapFacts:
    rows = _rows(stats)
    runs_by_day: Dict[int, int] = {}
    vert_by_day: Dict[int, int] = {}
    resorts_by_day: Dict[int, set] = {}
    for r in rows:
        d = int(r["dayID"])
        runs_by_day[d] = runs_by_day.get(d, 0) + int(r.get("runs") or 0)
        vert_by_day[d] = vert_by_day.get(d, 0) + int(r.get("vertical") or 0)
        resorts_by_day.setdefault(d, set()).add(int(r["resortID"]))

    if vert_by_day:
        best_day = min(vert_by_day, key=lambda d: (-vert_by_day[d], d))   # most vertical; tie -> earliest day
        best_vert = vert_by_day[best_day]
    else:
        best_day, best_vert = day_id, 0

    lift_id = stats.get("favoriteLift")
    lift_name = None
    if lift_id is not None:
        lift_id = int(lift_id)
        lift_name = (lift_namer(lift_id) if lift_namer else None) or f"Lift {lift_id}"

    return RecapFacts(
        skier_id=int(stats.get("skierID") or 0),
        day_id=int(day_id),
        day_runs=runs_by_day.get(day_id, 0),
        day_vertical=vert_by_day.get(day_id, 0),
        day_resorts=sorted(resorts_by_day.get(day_id, set())),
        season_runs=int(stats.get("totalRuns") if stats.get("totalRuns") is not None else sum(runs_by_day.values())),
        season_vertical=int(stats.get("totalVertical") if stats.get("totalVertical") is not None
                            else sum(vert_by_day.values())),
        season_days=len(runs_by_day),
        best_day_id=best_day,
        best_day_vertical=best_vert,
        favorite_lift_id=lift_id,
        favorite_lift_name=lift_name,
        favorite_lift_runs=int(stats.get("favoriteLiftRuns") or 0),
    )
