"""Breach exposure for an email, via Have I Been Pwned.

Tells you WHICH public breaches an address appears in, when they happened and
what kind of data each exposed. It does not retrieve passwords: HIBP doesn't
serve them and this tool doesn't want them. The point is exposure (advise the
owner to rotate and turn on 2FA), not account access.

Needs a HIBP API key: set the HIBP_API_KEY option or the env var of the same
name. Get one at https://haveibeenpwned.com/API/Key.
"""

from __future__ import annotations

import os
import time
from urllib.parse import quote

from ..module import Module, ModuleError, Option
from ..net import client


class BreachCheck(Module):
    name = "people/breach_check"
    description = "Which breaches an email appears in (HIBP, no passwords)"

    options = [
        Option("email", required=True, desc="email to check, or 'all' for every known email"),
        Option("api_key", desc="HIBP API key (or set HIBP_API_KEY env var)"),
    ]

    def check_one(self, ctx, email: str, key: str) -> int:
        url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{quote(email)}"
        r = client().get(url, params={"truncateResponse": "false"},
                         headers={"hibp-api-key": key})
        if r.status_code == 404:
            ctx.line(f"[ok]clean[/ok]   {email}")
            return 0
        if r.status_code == 401:
            raise ModuleError("HIBP rejected the API key")
        if r.status_code == 429:
            time.sleep(2)
            return self.check_one(ctx, email, key)
        r.raise_for_status()
        breaches = r.json()
        for b in breaches:
            classes = ", ".join(b.get("DataClasses", []))
            ctx.session.add(
                "leak", f"{email} @ {b.get('Name')}", source=self.name,
                email=email, breach=b.get("Name"), date=b.get("BreachDate"),
                data_classes=b.get("DataClasses", []),
            )
            # flag the exposed account so a report can recommend rotation
            ctx.session.add("email", email, source=self.name, breached=True)
            pw = "password" in classes.lower()
            tag = "[high]passwords[/high]" if pw else "[muted]no passwords[/muted]"
            ctx.line(f"[high]exposed[/high] {email}  [accent]{b.get('Name')}[/accent] "
                     f"({b.get('BreachDate')})  {tag}")
            ctx.line(f"        [muted]{classes}[/muted]")
        return len(breaches)

    def run(self, ctx):
        key = self.get("api_key") or os.environ.get("HIBP_API_KEY", "")
        if not key:
            raise ModuleError("set api_key or the HIBP_API_KEY env var "
                              "(https://haveibeenpwned.com/API/Key)")
        target = self.get("email").strip().lower()
        if target == "all":
            emails = [e.value for e in ctx.session.of_type("email")]
            if not emails:
                raise ModuleError("no emails collected yet, run people/email_format first")
        else:
            emails = [target]

        total = 0
        for i, email in enumerate(emails):
            if i:
                time.sleep(1.6)  # HIBP free tier: ~1 request / 1.5s
            try:
                total += self.check_one(ctx, email, key)
            except ModuleError:
                raise
            except Exception as e:
                ctx.warn(f"{email}: {type(e).__name__}")
        ctx.ok(f"checked {len(emails)} address(es), {total} breach hits")
        if total:
            ctx.hint("exposure only. advise the owners to rotate passwords and enable 2FA.")
