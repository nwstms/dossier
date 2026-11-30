"""Shared HTTP client for modules that query public APIs.

All of these talk to third-party OSINT sources (crt.sh, RDAP, GitHub, HIBP),
never to the target's own infrastructure, so there's nothing to rate-limit
against the target here. Each module stays polite to its own source.
"""

from __future__ import annotations

import httpx

from . import __version__

USER_AGENT = f"nwstms.dossier/{__version__} (OSINT; +authorized use only)"

_client: httpx.Client | None = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=httpx.Timeout(20.0),
            follow_redirects=True,
        )
    return _client


def close():
    global _client
    if _client is not None:
        _client.close()
        _client = None
