"""Guess a company's email format from known names.

Offline. Given a domain and a couple of real names (found elsewhere), it
builds the usual permutations so you can tell which pattern the company
likely uses. Nothing is sent anywhere, these are candidates to verify.
"""

from __future__ import annotations

from ..module import Module, ModuleError, Option

PATTERNS = [
    "{first}.{last}", "{first}{last}", "{f}{last}", "{first}{l}",
    "{first}_{last}", "{last}{f}", "{first}", "{f}.{last}",
]


def permutations(first: str, last: str, domain: str) -> list[str]:
    first, last = first.lower(), last.lower()
    fields = {"first": first, "last": last, "f": first[:1], "l": last[:1]}
    out = []
    for p in PATTERNS:
        local = p.format(**fields)
        out.append(f"{local}@{domain}")
    return out


class EmailFormat(Module):
    name = "people/email_format"
    description = "Build likely email addresses from names and a domain"

    options = [
        Option("domain", required=True, desc="company mail domain, e.g. example.com"),
        Option("names", required=True, desc="comma list of 'First Last' names"),
    ]

    def run(self, ctx):
        domain = self.get("domain").strip().lstrip("@")
        raw = [n.strip() for n in self.get("names").split(",") if n.strip()]
        if not raw:
            raise ModuleError("give at least one 'First Last' in names")

        added = 0
        for full in raw:
            parts = full.split()
            if len(parts) < 2:
                continue
            first, last = parts[0], parts[-1]
            ctx.session.add("person", full, source=self.name, domain=domain)
            for email in permutations(first, last, domain):
                if ctx.session.add("email", email, source=self.name, candidate=True, person=full):
                    added += 1
        ctx.ok(f"generated {added} candidate addresses for {domain}")
        ctx.hint("verify which pattern is real before trusting it "
                 "(check one known address, or SMTP/API that only confirms existence)")
