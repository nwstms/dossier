"""Session state shared by every module.

Results are "entities": a typed node (host, email, person, leak, ...) with
a value and some attributes. Modules read entities others produced and add
their own, which is what lets the whole thing build one picture of a target
and, later, a graph.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path


ENTITY_TYPES = [
    "domain", "subdomain", "host", "ip", "email", "person",
    "org", "leak", "repo", "document", "social", "tech", "note",
]


@dataclass
class Entity:
    type: str
    value: str
    attrs: dict = field(default_factory=dict)
    source: str = ""
    first_seen: float = field(default_factory=time.time)

    @property
    def key(self) -> str:
        return f"{self.type}:{self.value.lower()}"


class Session:
    def __init__(self, workspace: str = "default", data_dir: Path | None = None):
        self.workspace = workspace
        self.target = ""
        self.data_dir = Path(data_dir or "workspaces")
        self.entities: dict[str, Entity] = {}
        self.history: list[str] = []
        self._load()

    # entity store ---------------------------------------------------------

    def add(self, type: str, value: str, source: str = "", **attrs) -> Entity | None:
        value = str(value).strip()
        if not value:
            return None
        ent = Entity(type=type, value=value, attrs=attrs, source=source)
        existing = self.entities.get(ent.key)
        if existing:
            existing.attrs.update({k: v for k, v in attrs.items() if v not in (None, "", [])})
            return existing
        self.entities[ent.key] = ent
        return ent

    def of_type(self, type: str) -> list[Entity]:
        return [e for e in self.entities.values() if e.type == type]

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for e in self.entities.values():
            out[e.type] = out.get(e.type, 0) + 1
        return out

    # persistence ----------------------------------------------------------

    @property
    def path(self) -> Path:
        return self.data_dir / f"{self.workspace}.json"

    def save(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "workspace": self.workspace,
            "target": self.target,
            "saved": time.time(),
            "entities": [vars(e) for e in self.entities.values()],
        }
        self.path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    def _load(self):
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return
        self.target = data.get("target", "")
        for e in data.get("entities", []):
            ent = Entity(type=e["type"], value=e["value"], attrs=e.get("attrs", {}),
                         source=e.get("source", ""), first_seen=e.get("first_seen", time.time()))
            self.entities[ent.key] = ent
