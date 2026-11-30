"""Item: one normalized event from any source (docs/schemas.md section 1)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

USER_AGENT = "AttentionGalaxy/0.1 (personal non-commercial research project)"


@dataclass
class Item:
    id: str
    source: str  # "bluesky" | "wikipedia"
    kind: str  # post | delete | edit | new
    ts_event: float
    ts_ingest: float
    text: str = ""
    lang: Optional[str] = None
    url: Optional[str] = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"))

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Item":
        return cls(
            id=d["id"],
            source=d["source"],
            kind=d["kind"],
            ts_event=float(d["ts_event"]),
            ts_ingest=float(d["ts_ingest"]),
            text=d.get("text", ""),
            lang=d.get("lang"),
            url=d.get("url"),
            meta=d.get("meta") or {},
        )

    @classmethod
    def from_json(cls, s: str | bytes) -> "Item":
        return cls.from_dict(json.loads(s))
