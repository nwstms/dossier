import json

import pytest

from dossier.context import Session
from dossier.modules.email_format import permutations
from dossier.modules.mail_security import grade, parse_dmarc
from dossier.registry import load_modules
from dossier.report import build_edges, collect


def test_modules_load():
    mods = load_modules()
    assert "people/email_format" in mods
    assert "infra/subdomains" in mods
    # every module declares name + description
    for name, cls in mods.items():
        assert cls.name == name
        assert cls.description


def test_email_permutations():
    out = permutations("John", "Smith", "example.com")
    assert "john.smith@example.com" in out
    assert "jsmith@example.com" in out
    assert all(e.endswith("@example.com") for e in out)


def test_dmarc_parse():
    tags = parse_dmarc("v=DMARC1; p=reject; rua=mailto:x@y.com")
    assert tags["p"] == "reject"


@pytest.mark.parametrize("spf,dmarc,expect_strong", [
    ("v=spf1 -all", {"p": "reject"}, True),
    (None, None, False),
    ("v=spf1 +all", {"p": "none"}, False),
])
def test_mail_grade(spf, dmarc, expect_strong):
    level, notes = grade(spf, dmarc)
    assert (level == "strong") is expect_strong
    if spf is None:
        assert any("SPF" in n for n in notes)


def test_session_entities_and_dedup(tmp_path):
    s = Session("t", tmp_path)
    s.add("email", "A@Example.com", source="x")
    s.add("email", "a@example.com", source="y", candidate=True)  # same key
    assert len(s.of_type("email")) == 1
    assert s.counts()["email"] == 1


def test_session_roundtrip(tmp_path):
    s = Session("t", tmp_path)
    s.target = "example.com"
    s.add("subdomain", "api.example.com", source="crt")
    s.save()
    s2 = Session("t", tmp_path)
    assert s2.target == "example.com"
    assert s2.counts()["subdomain"] == 1


def test_graph_edges():
    ents = [
        {"id": "domain:example.com", "type": "domain", "value": "example.com", "attrs": {}},
        {"id": "subdomain:api.example.com", "type": "subdomain", "value": "api.example.com", "attrs": {"root": "example.com"}},
        {"id": "person:john smith", "type": "person", "value": "John Smith", "attrs": {}},
        {"id": "email:john@example.com", "type": "email", "value": "john@example.com", "attrs": {"person": "John Smith"}},
        {"id": "leak:john@example.com @ acme", "type": "leak", "value": "john@example.com @ Acme", "attrs": {"email": "john@example.com"}},
    ]
    edges = build_edges(ents)
    pairs = {(e["source"], e["target"]) for e in edges}
    assert ("subdomain:api.example.com", "domain:example.com") in pairs
    assert ("email:john@example.com", "person:john smith") in pairs
    assert ("leak:john@example.com @ acme", "email:john@example.com") in pairs


def test_collect_serialises(tmp_path):
    s = Session("t", tmp_path)
    s.add("domain", "example.com", source="t")
    data = collect(s)
    json.dumps(data)  # must be serialisable
    assert data["entities"][0]["type"] == "domain"
