"""Base class for OSINT modules.

A module declares some options, then its run() does the work and writes
results into the shared session store. Keeping the interface tiny is the
whole point: a new module is one small file.
"""

from __future__ import annotations

from dataclasses import dataclass



@dataclass
class Option:
    name: str
    required: bool = False
    default: str = ""
    desc: str = ""
    value: str = ""

    @property
    def current(self) -> str:
        return self.value or self.default


class ModuleError(Exception):
    """Raised by a module when it can't run (bad input, missing key...)."""


class Module:
    # filled in by subclasses
    name = ""              # e.g. "people/email_format"
    description = ""
    author = "nwstms"
    # public-source only. A module that needs the target's permission to run
    # (anything touching their infra directly) sets this True so the console
    # can warn before running.
    active = False
    options: list[Option] = []

    def __init__(self):
        # per-instance copy so setting an option doesn't leak across uses
        self.opts = {o.name: Option(o.name, o.required, o.default, o.desc) for o in self.options}

    # option helpers -------------------------------------------------------

    def set(self, key: str, value: str):
        for name, opt in self.opts.items():
            if name.lower() == key.lower():
                opt.value = value
                return name
        raise ModuleError(f"unknown option: {key}")

    def get(self, key: str) -> str:
        return self.opts[key].current

    def missing(self) -> list[str]:
        return [o.name for o in self.opts.values() if o.required and not o.current]

    # to override ----------------------------------------------------------

    def run(self, ctx) -> None:
        raise NotImplementedError
