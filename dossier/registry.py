"""Finds every Module subclass under dossier.modules."""

from __future__ import annotations

import importlib
import pkgutil

from . import modules
from .module import Module


def load_modules() -> dict[str, type[Module]]:
    found: dict[str, type[Module]] = {}
    for mod in pkgutil.walk_packages(modules.__path__, modules.__name__ + "."):
        module = importlib.import_module(mod.name)
        for obj in vars(module).values():
            if isinstance(obj, type) and issubclass(obj, Module) and obj is not Module:
                if obj.name:
                    found[obj.name] = obj
    return dict(sorted(found.items()))
