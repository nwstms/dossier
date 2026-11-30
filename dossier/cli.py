"""Entry point: parse a couple of flags, then drop into the console."""

from __future__ import annotations

import argparse

from . import __version__
from .console import DossierConsole


def main(argv=None):
    p = argparse.ArgumentParser(prog="dossier",
                                description="Interactive OSINT console (authorized recon only).")
    p.add_argument("-w", "--workspace", default="default", help="workspace name")
    p.add_argument("--version", action="version", version=f"dossier {__version__}")
    p.add_argument("-c", "--command", action="append", default=[],
                   help="run a command then stay in the console (repeatable)")
    a = p.parse_args(argv)

    con = DossierConsole(a.workspace)
    for cmd in a.command:
        con.dispatch(cmd)
    con.run()
    return 0
