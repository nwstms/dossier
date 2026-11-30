"""Shared rich console and theming.

Everything that prints goes through here, so the look stays consistent and
we can restyle in one place.
"""

from __future__ import annotations

from rich.console import Console
from rich.theme import Theme

THEME = Theme({
    "brand": "bold cyan",
    "accent": "cyan",
    "ok": "bold green",
    "warn": "yellow",
    "err": "bold red",
    "muted": "grey58",
    "prompt": "bold cyan",
    "target": "bold magenta",
    "count": "bold white",
    "low": "blue",
    "medium": "yellow",
    "high": "red",
})

console = Console(theme=THEME, highlight=False)


def ok(msg: str):
    console.print(f"[ok][+][/ok] {msg}")


def info(msg: str):
    console.print(f"[accent][*][/accent] {msg}")


def warn(msg: str):
    console.print(f"[warn][!][/warn] {msg}")


def err(msg: str):
    console.print(f"[err][-][/err] {msg}")


def muted(msg: str):
    console.print(f"[muted]{msg}[/muted]")
