"""Public DNS records for a domain: A, AAAA, MX, NS, TXT.

Read-only lookups against public DNS. TXT often holds SPF/DMARC, which tells
you how the domain handles mail spoofing, useful context for a report.
"""

from __future__ import annotations

from ..module import Module, ModuleError, Option

try:
    import dns.resolver
    HAVE_DNS = True
except ImportError:
    HAVE_DNS = False

RECORD_TYPES = ["A", "AAAA", "MX", "NS", "TXT"]


class DnsRecords(Module):
    name = "infra/dns_records"
    description = "A / AAAA / MX / NS / TXT records for a domain"

    options = [
        Option("domain", required=True, desc="domain to look up"),
    ]

    def run(self, ctx):
        if not HAVE_DNS:
            raise ModuleError("needs dnspython: pip install dnspython")
        domain = self.get("domain").strip().strip(".")
        resolver = dns.resolver.Resolver()
        resolver.lifetime = 5

        found = 0
        for rtype in RECORD_TYPES:
            try:
                answers = resolver.resolve(domain, rtype)
            except Exception:
                continue
            for a in answers:
                value = a.to_text().strip('"')
                found += 1
                if rtype in ("A", "AAAA"):
                    ctx.session.add("ip", value, source=self.name, record=rtype)
                elif rtype == "MX":
                    ctx.session.add("host", value.split()[-1].rstrip("."),
                                    source=self.name, role="mail", domain=domain)
                else:
                    ctx.session.add("note", f"{rtype} {domain}", source=self.name, value=value)
                ctx.line(f"[muted]{rtype:4}[/muted] {value}")
        if not found:
            ctx.warn(f"no records resolved for {domain}")
        else:
            ctx.ok(f"{found} records for {domain}")
