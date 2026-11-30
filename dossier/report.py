"""Turn the session into a graph + report: one self-contained HTML file.

Nodes are entities, edges are the references between them (an email to the
person it belongs to, a leak to the email, a subdomain to its domain...).
The HTML embeds everything, loads nothing from the internet and runs offline.
"""

from __future__ import annotations

import html
import json
from importlib import resources
from pathlib import Path

from .context import Session

# attr on an entity -> it points at another entity with that value
REF_ATTRS = ["person", "email", "root", "domain", "org"]


def build_edges(entities: list[dict]) -> list[dict]:
    by_value: dict[str, str] = {}
    for e in entities:
        by_value.setdefault(e["value"].lower(), e["id"])
    edges = []
    seen = set()

    def link(a: str, b: str, kind: str):
        if a and b and a != b and (a, b) not in seen:
            seen.add((a, b))
            edges.append({"source": a, "target": b, "kind": kind})

    for e in entities:
        for attr in REF_ATTRS:
            ref = e["attrs"].get(attr)
            if isinstance(ref, str) and ref.lower() in by_value:
                link(e["id"], by_value[ref.lower()], attr)
        # fallback: a subdomain/host/email with no explicit parent attaches to
        # the domain it clearly belongs to
        if e["type"] in ("subdomain", "host", "email"):
            host = e["value"].split("@")[-1].lower()
            for dom_val, dom_id in by_value.items():
                if host != dom_val and host.endswith("." + dom_val) and dom_id != e["id"]:
                    link(e["id"], dom_id, "domain")
                    break
    return edges


def collect(session: Session) -> dict:
    entities = []
    for e in sorted(session.entities.values(), key=lambda e: (e.type, e.value)):
        entities.append({
            "id": e.key, "type": e.type, "value": e.value,
            "source": e.source, "attrs": e.attrs,
        })
    return {
        "workspace": session.workspace,
        "target": session.target,
        "counts": session.counts(),
        "entities": entities,
        "edges": build_edges(entities),
    }


def build_html(session: Session) -> str:
    template = resources.files("dossier").joinpath("report_template.html").read_text(encoding="utf-8")
    data = collect(session)
    blob = json.dumps(data, default=str).replace("</", "<\\/")
    title = html.escape(session.target or session.workspace)
    return template.replace("/*__DATA__*/null", blob).replace("__TITLE__", title)


def write_report(session: Session, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_html(session), encoding="utf-8")
    return path


def write_json(session: Session, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(collect(session), indent=2, default=str), encoding="utf-8")
    return path
