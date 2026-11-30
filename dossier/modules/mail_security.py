"""Mail anti-spoofing posture: SPF, DMARC, DKIM.

Reads the domain's public DNS TXT records and interprets them. Tells you how
well the domain is protected against someone spoofing its email, which is
standard recon and a common line item in a report. Read-only.
"""

from __future__ import annotations

from ..module import Module, ModuleError, Option

try:
    import dns.resolver
    HAVE_DNS = True
except ImportError:
    HAVE_DNS = False


def txt_records(name: str) -> list[str]:
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 5
    try:
        answers = resolver.resolve(name, "TXT")
    except Exception:
        return []
    return ["".join(s.decode() if isinstance(s, bytes) else s for s in r.strings)
            for r in answers]


def parse_dmarc(txt: str) -> dict:
    tags = {}
    for part in txt.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            tags[k.strip().lower()] = v.strip()
    return tags


def grade(spf: str | None, dmarc: dict | None) -> tuple[str, list[str]]:
    notes = []
    score = 0
    if not spf:
        notes.append("no SPF record, anyone can send as this domain")
    else:
        score += 1
        if spf.strip().endswith("-all"):
            score += 1
        elif "~all" in spf:
            notes.append("SPF ends in ~all (softfail), weaker than -all")
        elif "+all" in spf:
            notes.append("SPF uses +all, that allows anyone, effectively no protection")
    if not dmarc:
        notes.append("no DMARC record, spoofed mail is not reported or rejected")
    else:
        policy = dmarc.get("p", "none").lower()
        score += 1
        if policy == "reject":
            score += 2
        elif policy == "quarantine":
            score += 1
            notes.append("DMARC p=quarantine, spoofed mail goes to spam, not rejected")
        else:
            notes.append("DMARC p=none, monitoring only, nothing is blocked")
    level = ["weak", "weak", "partial", "partial", "decent", "strong"][min(score, 5)]
    return level, notes


class MailSecurity(Module):
    name = "infra/mail_security"
    description = "SPF / DMARC / DKIM posture for a domain"

    options = [
        Option("domain", required=True, desc="domain to check"),
        Option("selector", default="default", desc="DKIM selector to test"),
    ]

    def run(self, ctx):
        if not HAVE_DNS:
            raise ModuleError("needs dnspython: pip install dnspython")
        domain = self.get("domain").strip().strip(".").lower()

        spf = next((t for t in txt_records(domain) if t.lower().startswith("v=spf1")), None)
        dmarc_txt = next((t for t in txt_records(f"_dmarc.{domain}")
                          if t.lower().startswith("v=dmarc1")), None)
        dmarc = parse_dmarc(dmarc_txt) if dmarc_txt else None
        selector = self.get("selector")
        dkim = next((t for t in txt_records(f"{selector}._domainkey.{domain}")
                     if "k=" in t or "p=" in t), None)

        level, notes = grade(spf, dmarc)
        colour = {"weak": "high", "partial": "medium", "decent": "low", "strong": "ok"}.get(level, "muted")

        ctx.session.add("domain", domain, source=self.name, mail_posture=level,
                        spf=bool(spf), dmarc=dmarc.get("p") if dmarc else None)
        ctx.ok(f"mail posture for {domain}: [{colour}]{level}[/{colour}]")
        ctx.line(f"[muted]SPF   [/muted] {spf or '[high]missing[/high]'}")
        ctx.line(f"[muted]DMARC [/muted] {dmarc_txt or '[high]missing[/high]'}")
        ctx.line(f"[muted]DKIM  [/muted] {'found ('+selector+')' if dkim else 'not found at selector '+selector}")
        for n in notes:
            ctx.line(f"[medium]! {n}[/medium]")
