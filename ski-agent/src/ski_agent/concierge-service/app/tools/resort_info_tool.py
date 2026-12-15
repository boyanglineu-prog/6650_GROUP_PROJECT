"""``search_resort_info``: the Concierge's RAG tool, registered in the shared ToolRegistry.

    register_resort_info_tool(registry, retriever)

The shared registry (``ski_agent.tools.tool_registry``, owned by a teammate) does the
JSON parsing, the per-job cache, error mapping and metrics. This module only adds the
tool definition and its async handler, which awaits ``retriever.search()`` directly on
the event loop (the retriever is async; no thread bridge).

Trust: the resort comes ONLY from the job (``ctx.job.resort_id``). The definition has no
resort parameter; if the model still sends ``resort_id``/``resortID`` (or a skier id),
those keys are dropped, logged by NAME only, and mentioned in the result's note.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.models.schemas import RetrievedDoc
from app.retrieval.resort_rag import ResortRetriever, RetrievalError, parse_resort_id
from ski_agent.tools.tool_registry import ToolContext, ToolFn, ToolResult

log = logging.getLogger(__name__)

SEARCH_RESORT_INFO = "search_resort_info"
# identity / scope keys the model must not set, in both naming styles used by the tools
UNTRUSTED_ARGS = frozenset({"resort_id", "resortID", "skier_id", "skierID"})
_DOC_FIELDS = {"doc_id", "title", "content", "source", "score", "resort_id", "document_type"}


def _document(doc: RetrievedDoc) -> dict[str, Any]:
    """A document for the model. Trails carry ``lift_ids`` (the lifts serving them) and no
    ``lift_id``; every other type keeps ``lift_id`` (null except for lifts), as before."""
    lift_field = "lift_ids" if doc.document_type == "trail" else "lift_id"
    return doc.model_dump(include=_DOC_FIELDS | {lift_field})


class SearchArgs(BaseModel):
    """The model's arguments for ``search_resort_info``; unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=300, description="What to look up.")
    top_k: int = Field(3, ge=1, le=10, description="Maximum documents to return.")


def resort_info_spec() -> Dict[str, Any]:
    """OpenAI function-tool definition, generated from ``SearchArgs`` so the two cannot drift."""
    schema = SearchArgs.model_json_schema()
    schema.pop("title", None)
    for prop in schema.get("properties", {}).values():
        prop.pop("title", None)
    return {
        "type": "function",
        "function": {
            "name": SEARCH_RESORT_INFO,
            "description": ("Search this resort's information: trails, difficulty, lifts, "
                            "operating hours. The resort is fixed by the job."),
            "parameters": schema,
        },
    }


def make_search_resort_info(retriever: ResortRetriever, *, max_documents: int = 3) -> ToolFn:
    async def search_resort_info(args: Dict[str, Any], ctx: ToolContext) -> ToolResult:
        ignored = sorted(k for k in args if k in UNTRUSTED_ARGS)
        if ignored:  # names only, never values
            log.warning("ignored untrusted tool arguments: tool=%s job=%s args=%s",
                        SEARCH_RESORT_INFO, ctx.job.job_id, ",".join(ignored),
                        extra={"event": "tool_untrusted_args_ignored", "tool": SEARCH_RESORT_INFO,
                               "job_id": ctx.job.job_id, "ignored_args": ignored})
        note = f"ignored {', '.join(ignored)}: the resort is fixed by the job" if ignored else None
        try:
            parsed = SearchArgs.model_validate({k: v for k, v in args.items() if k not in UNTRUSTED_ARGS})
        except ValidationError as exc:
            # same outcome as ToolError(..., "bad_args"), plus which field is wrong (no input values)
            problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}"
                                 for e in exc.errors())
            return ToolResult(ok=False, error="bad_args", note=problems)

        # trusted: from the job, never from the model. An invalid job resort raises
        # InvalidResortIdError here, which the registry reports as tool_bug.
        resort_id = parse_resort_id(ctx.job.resort_id)
        try:
            docs = await retriever.search(parsed.query, min(parsed.top_k, max_documents),
                                          resort_id=resort_id)
        except RetrievalError as exc:  # database / pgvector / model unavailable
            log.warning("search_resort_info failed for job %s: %s", ctx.job.job_id, exc)
            return ToolResult(ok=False, error="server_error", attempts=1, note=note)
        if not docs:
            return ToolResult(ok=True, not_found=True, attempts=1, note=note)
        return ToolResult(ok=True, data={"documents": [_document(d) for d in docs]},
                          attempts=1, note=note)

    return search_resort_info


def register_resort_info_tool(registry: Any, retriever: ResortRetriever, *,
                              max_documents: int = 3) -> None:
    """Add ``search_resort_info`` to the shared ToolRegistry (after its built-in tools)."""
    registry.register(resort_info_spec(), make_search_resort_info(retriever, max_documents=max_documents))
