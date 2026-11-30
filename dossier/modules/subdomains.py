"""Subdomains from Certificate Transparency logs (crt.sh).

Passive: CT logs are public records of every TLS certificate issued, so this
never touches the target. Good first pass before any active enumeration.
"""

from __future__ import annotations

import re

from ..module import Module, ModuleError, Option
from ..net import client

HOST_RE = re.compile(r"^(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$", re.I)


class Subdomains(Module):
    name = "infra/subdomains"
    description = "Subdomains from Certificate Transparency (crt.sh)"

    options = [
        Option("domain", required=True, desc="root domain, e.g. example.com"),
    ]

    def run(self, ctx):
        domain = self.get("domain").strip().lstrip(".").lower()
        try:
            r = client().get("https://crt.sh/", params={"q": f"%.{domain}", "output": "json"})
            r.raise_for_status()
            rows = r.json()
        except Exception as e:
            raise ModuleError(f"crt.sh request failed: {type(e).__name__}: {e}")

        names: set[str] = set()
        for row in rows:
            for n in str(row.get("name_value", "")).splitlines():
                n = n.strip().lstrip("*.").lower()
                if n == domain or n.endswith("." + domain):
                    if HOST_RE.match(n):
                        names.add(n)

        for n in sorted(names):
            ctx.session.add("subdomain", n, source=self.name, root=domain)
        ctx.ok(f"{len(names)} subdomains for {domain}")
        if names:
            for n in sorted(names)[:20]:
                ctx.line(f"[muted]-[/muted] {n}")
            if len(names) > 20:
                ctx.line(f"[muted]... and {len(names) - 20} more (show entities subdomain)[/muted]")
