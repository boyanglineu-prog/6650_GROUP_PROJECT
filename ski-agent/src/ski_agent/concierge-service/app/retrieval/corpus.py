"""Resort corpus: document schema, validation, normalization and content hashing.

A corpus file is JSON:

    {"corpus": "...", "synthetic": true, "provenance": "...", "documents": [ {...}, ... ]}

Each document has ``document_id``, ``resort_id`` (1..10, or null for an explicitly
global ``general`` document), ``document_type`` (lift | trail | hours | general),
``lift_id`` (1..40; required for lift documents, null for hours and general documents),
``lift_ids`` (the lifts that serve a trail: 1..40, no duplicates, stored sorted; only, and
required, for trail documents), ``title`` and ``content``. Trail documents have no
``lift_id`` key at all: ``lift_ids`` is their only lift relationship.
``source`` is derived from the file: ``synthetic-sample:<file>`` for files marked
``"synthetic": true``, else ``corpus:<file>``, so the provenance travels with
every retrieved document.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import (BaseModel, ConfigDict, Field, StrictInt, ValidationError, field_validator,
                      model_validator)

DocumentType = Literal["lift", "trail", "hours", "general"]
MAX_RESORT_ID = 10   # Java backend: resortID 1..10
MAX_LIFT_ID = 40     # Java backend: liftID 1..40

_ID = re.compile(r"[a-z0-9][a-z0-9._-]{2,99}")
_SPACE = re.compile(r"\s+")


class CorpusError(ValueError):
    """Invalid corpus file or document."""


def normalize_text(text: str) -> str:
    """Collapse all whitespace runs to one space and strip the ends."""
    return _SPACE.sub(" ", text).strip()


class ResortDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str
    resort_id: int | None = Field(None, ge=1, le=MAX_RESORT_ID)
    document_type: DocumentType
    lift_id: int | None = Field(None, ge=1, le=MAX_LIFT_ID)
    lift_ids: list[StrictInt] = Field(default_factory=list)   # trails: the lifts that serve them
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=20_000)
    source: str = Field(min_length=1, max_length=300)

    @field_validator("document_id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not _ID.fullmatch(v):
            raise ValueError("document_id must be 3-100 chars of a-z, 0-9, '.', '_' or '-'")
        return v

    @field_validator("lift_ids")
    @classmethod
    def _lift_ids(cls, v: list[int]) -> list[int]:
        if any(not 1 <= i <= MAX_LIFT_ID for i in v):
            raise ValueError(f"lift_ids must be lift IDs 1..{MAX_LIFT_ID}")
        if len(set(v)) != len(v):
            raise ValueError("lift_ids must not repeat a lift")
        return sorted(v)

    @field_validator("title", "content")
    @classmethod
    def _normalize(cls, v: str) -> str:
        v = normalize_text(v)
        if not v:
            raise ValueError("must not be blank")
        return v

    @model_validator(mode="after")
    def _rules(self) -> "ResortDocument":
        if self.resort_id is None and self.document_type != "general":
            raise ValueError("only 'general' documents may be global (resort_id null)")
        if self.document_type == "lift" and self.lift_id is None:
            raise ValueError("lift documents need a lift_id")
        if self.document_type != "lift" and self.lift_id is not None:
            raise ValueError("only lift documents have a lift_id (trails use lift_ids)")
        if self.document_type == "trail" and not self.lift_ids:
            raise ValueError("trail documents need lift_ids (the lifts that serve the trail)")
        if self.document_type != "trail" and self.lift_ids:
            raise ValueError("only trail documents have lift_ids")
        return self

    def embedding_text(self) -> str:
        return f"{self.title}\n{self.content}"

    def content_hash(self) -> str:
        """SHA-256 over every stored field except the embedding: any change means re-embed."""
        canonical = json.dumps(self.model_dump(), sort_keys=True, ensure_ascii=False,
                               separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_corpus_file(path: Path) -> list[ResortDocument]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CorpusError(f"{path.name}: cannot read JSON: {exc}") from None
    if not isinstance(raw, dict) or not isinstance(raw.get("documents"), list):
        raise CorpusError(f"{path.name}: expected an object with a 'documents' list")
    if not isinstance(raw.get("synthetic"), bool):
        raise CorpusError(f"{path.name}: 'synthetic' (true/false) is required to record provenance")
    source = f"{'synthetic-sample' if raw['synthetic'] else 'corpus'}:{path.name}"
    docs = []
    for i, item in enumerate(raw["documents"]):
        if not isinstance(item, dict):
            raise CorpusError(f"{path.name}: document #{i} is not an object")
        if item.get("document_type") == "trail" and "lift_id" in item:
            raise CorpusError(f"{path.name}: document #{i} ({item.get('document_id')}): "
                              "trail documents use lift_ids only; remove lift_id")
        try:
            # the file decides provenance: a document cannot relabel itself as non-synthetic
            docs.append(ResortDocument(**{**item, "source": source}))
        except (ValidationError, TypeError) as exc:
            raise CorpusError(f"{path.name}: document #{i} ({item.get('document_id')}): {exc}") from None
    return docs


def load_corpus(directory: Path) -> list[ResortDocument]:
    """All ``*.json`` files of a directory, validated; document ids must be unique."""
    files = sorted(Path(directory).glob("*.json"))
    if not files:
        raise CorpusError(f"no *.json corpus files in {directory}")
    docs: list[ResortDocument] = []
    seen: dict[str, str] = {}
    for path in files:
        for doc in load_corpus_file(path):
            if doc.document_id in seen:
                raise CorpusError(f"duplicate document_id {doc.document_id!r} "
                                  f"in {path.name} and {seen[doc.document_id]}")
            seen[doc.document_id] = path.name
            docs.append(doc)
    return docs
