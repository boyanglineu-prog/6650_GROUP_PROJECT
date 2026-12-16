"""Facts-only fallback answer, for when the model is unavailable (the assignment's "stats only, no narrative").

Written only from this job's SUCCESSFUL tool results, in the shapes ski-server returns
(ski_agent/tools/ski_api_client.py, ski-server StatsDao / ResortServlet) and search_resort_info returns:

    get_skier_stats          {skierID, totalRuns, totalVertical, favoriteLift, favoriteLiftRuns,
                              perResortDay: [{resortID, dayID, runs, vertical}]}   or not_found (no rides yet)
    get_resort_leaderboard   {resortID, dayID, top: [{rank, skierID, vertical, runs}]}
    search_resort_info       {documents: [{title, content, ...}]}

A field that is missing or not a number is left out, never guessed. No fact at all -> None (the caller keeps
the failure).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.models.schemas import ConciergeJob
from app.tools.resort_info_tool import SEARCH_RESORT_INFO

# the shared registry's built-in tool names (ski_agent/tools/tool_specs.py; checked by a test)
STATS_TOOL = "get_skier_stats"
LEADERBOARD_TOOL = "get_resort_leaderboard"
SEARCH_TOOL = SEARCH_RESORT_INFO

HEADER = ("The assistant cannot write a full answer right now. "
          "These are the facts found for your question (no model text):")
MAX_LEADERS = 3
MAX_DOCUMENTS = 2
MAX_SNIPPET_CHARS = 200


@dataclass(frozen=True)
class ToolOutcome:
    """One successful tool call of this job (``ToolResult.ok``)."""

    name: str
    args: dict[str, Any]
    data: dict[str, Any] | None
    not_found: bool = False


def fallback_answer(job: ConciergeJob, outcomes: list[ToolOutcome]) -> str | None:
    me, friend = int(job.skier_id), job.friend_id
    lines: list[str] = []
    seen_skiers: set[int] = set()
    for o in outcomes:
        if o.name == STATS_TOOL:
            skier = _stats_skier(o, me, friend)
            if skier is not None and skier not in seen_skiers:
                line = _stats_line(o, skier, me, friend, job.day_id)
                if line:
                    seen_skiers.add(skier)
                    lines.append(line)
        elif o.name == LEADERBOARD_TOOL and o.data:
            line = _leaderboard_line(o.data, me, friend)
            if line and line not in lines:
                lines.append(line)
        elif o.name == SEARCH_TOOL and o.data:
            lines.extend(x for x in _document_lines(o.data) if x not in lines)
    if not lines:
        return None
    return HEADER + "\n" + "\n".join(f"- {line}" for line in lines)


# ---- stats ---------------------------------------------------------------------------------------

def _stats_skier(o: ToolOutcome, me: int, friend: int | None) -> int | None:
    """The skier the result belongs to: its skierID, else (404) the one asked for. The registry reads only the
    asking skier or the job's friend and answers for the asking skier otherwise, so the same rule applies here."""
    if o.data is not None:
        return _int(o.data.get("skierID"))
    asked = _int(o.args.get("skierID"))
    return asked if asked in (me, friend) else me


def _who(skier: int, me: int, friend: int | None) -> str:
    if skier == me:
        return "You"
    if friend is not None and skier == friend:
        return f"Your friend (skier {skier})"
    return f"Skier {skier}"


def _stats_line(o: ToolOutcome, skier: int, me: int, friend: int | None, day: int | None) -> str | None:
    who = _who(skier, me, friend)
    if o.not_found:
        return f"{who}: no rides recorded yet."
    data = o.data or {}
    parts = []
    runs, vertical = _num(data.get("totalRuns")), _num(data.get("totalVertical"))
    if runs is not None:
        parts.append(f"{runs} runs")
    if vertical is not None:
        parts.append(f"{vertical} ft vertical")
    text = f"{who}: {' and '.join(parts)} in total" if parts else ""
    lift = _int(data.get("favoriteLift"))
    if lift is not None:
        lift_runs = _num(data.get("favoriteLiftRuns"))
        fav = f"favorite lift {lift}" + (f" ({lift_runs} runs)" if lift_runs is not None else "")
        text = f"{text}; {fav}" if text else f"{who}: {fav}"
    if day is not None and isinstance(data.get("perResortDay"), list):
        rows = [r for r in data["perResortDay"] if isinstance(r, dict) and _int(r.get("dayID")) == day]
        day_parts = []
        for r in rows:
            r_runs, r_vert, resort = _num(r.get("runs")), _num(r.get("vertical")), _int(r.get("resortID"))
            if r_runs is None or r_vert is None:
                continue
            day_parts.append(f"{r_runs} runs and {r_vert} ft" + (f" at resort {resort}" if resort is not None else ""))
        day_text = (f"on day {day}: " + "; ".join(day_parts)) if day_parts else (
            f"no rides recorded on day {day}" if not rows else "")
        if day_text:
            text = f"{text}; {day_text}" if text else f"{who}: {day_text}"
    return f"{text}." if text else None


# ---- leaderboard ---------------------------------------------------------------------------------

def _leaderboard_line(data: dict[str, Any], me: int, friend: int | None) -> str | None:
    top = data.get("top")
    if not isinstance(top, list):
        return None
    resort, day = _int(data.get("resortID")), _int(data.get("dayID"))
    title = "Leaderboard" + (f" at resort {resort}" if resort is not None else "") + (
        f" on day {day}" if day is not None else "")
    entries = [e for e in top if isinstance(e, dict) and _int(e.get("rank")) is not None
               and _int(e.get("skierID")) is not None]
    if not entries:
        return f"{title}: no skiers recorded." if not top else None

    def entry(e: dict[str, Any]) -> str:
        skier, vertical = _int(e["skierID"]), _num(e.get("vertical"))
        name = "you" if skier == me else (f"your friend (skier {skier})" if skier == friend else f"skier {skier}")
        return f"#{_int(e['rank'])} {name}" + (f" ({vertical} ft)" if vertical is not None else "")

    shown = entries[:MAX_LEADERS]
    shown += [e for e in entries[MAX_LEADERS:] if _int(e["skierID"]) in (me, friend)]
    return f"{title}: " + ", ".join(entry(e) for e in shown) + "."


# ---- resort documents ----------------------------------------------------------------------------

def _document_lines(data: dict[str, Any]) -> list[str]:
    docs = data.get("documents")
    if not isinstance(docs, list):
        return []
    lines = []
    for d in docs[:MAX_DOCUMENTS]:
        if not isinstance(d, dict) or not isinstance(d.get("title"), str) or not d["title"].strip():
            continue
        content = d.get("content") if isinstance(d.get("content"), str) else ""
        snippet = " ".join(content.split())
        if len(snippet) > MAX_SNIPPET_CHARS:
            snippet = snippet[:MAX_SNIPPET_CHARS].rstrip() + "..."
        lines.append(f"Resort information, {d['title'].strip()}" + (f": {snippet}" if snippet else "."))
    return lines


# ---- values --------------------------------------------------------------------------------------

def _int(v: Any) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return None


def _num(v: Any) -> str | None:
    """A whole number with thousands separators, or None if it is not one."""
    i = _int(v)
    return None if i is None else f"{i:,}"
