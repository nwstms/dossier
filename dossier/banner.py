"""Startup banner."""

from __future__ import annotations

import random

from . import __version__
from .ui import console

ART = r"""
     _                 _
  __| | ___  ___ ___(_) ___ _ __
 / _` |/ _ \/ __/ __| |/ _ \ '__|
| (_| | (_) \__ \__ \ |  __/ |
 \__,_|\___/|___/___/_|\___|_|
"""

TAGLINES = [
    "open-source intelligence, mapped",
    "what the internet already knows about a target",
    "recon from public sources only",
]


def show(module_count: int):
    console.print(f"[brand]{ART}[/brand]")
    sub = random.choice(TAGLINES)
    console.print(f"   [muted]nwstms.dossier[/muted] [accent]v{__version__}[/accent]  "
                  f"[muted]-[/muted]  [muted]{sub}[/muted]")
    console.print(f"   [muted]{module_count} modules loaded[/muted]   "
                  "[muted]type[/muted] [accent]help[/accent] [muted]to start, "
                  "authorized targets only[/muted]\n")
