"""Installable facade for the in-tree verify/ checker. Does not mutate sys.path."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

_STEM = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def product_root() -> Path:
    return Path(__file__).resolve().parent.parent


def verify_dir() -> Path:
    return product_root() / "verify"


def load(module_stem: str) -> ModuleType:
    if not isinstance(module_stem, str) or not _STEM.fullmatch(module_stem):
        raise ValueError(f"rejected module stem: {module_stem!r}")
    path = verify_dir() / f"{module_stem}.py"
    if not path.is_file():
        raise FileNotFoundError(str(path))
    name = f"rivendell_verify.{module_stem}"
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod
