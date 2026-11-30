"""Domain and IP registration data via RDAP.

RDAP is the modern, structured replacement for WHOIS. Public registry data:
who registered a domain (when not redacted), when, and which organisation
and network an IP belongs to (ASN). Read-only, nothing hits the target.
"""

from __future__ import annotations

from ..module import Module, ModuleError, Option
from ..net import client


def rdap_domain(domain: str) -> dict:
    r = client().get(f"https://rdap.org/domain/{domain}")
    r.raise_for_status()
    return r.json()


def rdap_ip(ip: str) -> dict:
    r = client().get(f"https://rdap.org/ip/{ip}")
    r.raise_for_status()
    return r.json()


def events(obj: dict) -> dict:
    return {e.get("eventAction"): e.get("eventDate") for e in obj.get("events", [])}


def org_name(obj: dict) -> str:
    for ent in obj.get("entities", []):
        vcard = ent.get("vcardArray")
        if vcard and len(vcard) > 1:
            for field in vcard[1]:
                if field[0] == "fn":
                    return field[3]
    return ""


class RdapDomain(Module):
    name = "infra/rdap"
    description = "Domain registration data (RDAP / WHOIS)"

    options = [Option("domain", required=True, desc="domain to look up")]

    def run(self, ctx):
        domain = self.get("domain").strip().strip(".").lower()
        try:
            data = rdap_domain(domain)
        except Exception as e:
            raise ModuleError(f"RDAP lookup failed: {type(e).__name__}: {e}")
        ev = events(data)
        registrar = org_name(data)
        ns = sorted({n.get("ldhName", "").lower() for n in data.get("nameservers", []) if n.get("ldhName")})

        ctx.session.add("domain", domain, source=self.name,
                        registrar=registrar, registered=ev.get("registration"),
                        expires=ev.get("expiration"))
        for n in ns:
            ctx.session.add("host", n, source=self.name, role="nameserver", domain=domain)

        ctx.ok(f"registration for {domain}")
        if registrar:
            ctx.line(f"[muted]registrar [/muted] {registrar}")
        if ev.get("registration"):
            ctx.line(f"[muted]created   [/muted] {ev['registration'][:10]}")
        if ev.get("expiration"):
            ctx.line(f"[muted]expires   [/muted] {ev['expiration'][:10]}")
        for n in ns:
            ctx.line(f"[muted]ns        [/muted] {n}")


class RdapIp(Module):
    name = "infra/ip_asn"
    description = "Owner and ASN of an IP address (RDAP)"

    options = [Option("ip", required=True, desc="IP address to look up")]

    def run(self, ctx):
        ip = self.get("ip").strip()
        try:
            data = rdap_ip(ip)
        except Exception as e:
            raise ModuleError(f"RDAP lookup failed: {type(e).__name__}: {e}")
        name = data.get("name", "")
        org = org_name(data)
        cidr = ""
        for c in data.get("cidr0_cidrs", []):
            prefix = c.get("v4prefix") or c.get("v6prefix")
            if prefix:
                cidr = f"{prefix}/{c.get('length')}"
                break
        rng = f"{data.get('startAddress', '')} - {data.get('endAddress', '')}"

        ctx.session.add("ip", ip, source=self.name, owner=org or name, cidr=cidr)
        if cidr:
            ctx.session.add("note", f"netblock {cidr}", source=self.name, owner=org or name)
        ctx.ok(f"{ip}")
        ctx.line(f"[muted]owner [/muted] {org or name or '-'}")
        ctx.line(f"[muted]range [/muted] {cidr or rng}")
