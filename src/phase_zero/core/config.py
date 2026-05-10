"""Locate config and data directories for Phase Zero.

Resolution order:
  1. PHASE_ZERO_CONFIG_DIR / PHASE_ZERO_DATA_DIR env vars (absolute or relative).
  2. Walk up from this source file looking for `config/` or `data/`.
  3. Fall back to relative `config` / `data`.

Walking up rather than relying on cwd makes the resolver work whether the
app is invoked from the repo root, from inside Docker (/app), or from an
arbitrary working directory.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def config_dir() -> Path:
    p = os.environ.get("PHASE_ZERO_CONFIG_DIR")
    if p:
        return Path(p)
    here = Path(__file__).resolve()
    for parent in (here.parent, *here.parents):
        candidate = parent / "config"
        if candidate.is_dir():
            return candidate
    return Path("config")


@lru_cache(maxsize=1)
def data_dir() -> Path:
    p = os.environ.get("PHASE_ZERO_DATA_DIR")
    if p:
        return Path(p)
    here = Path(__file__).resolve()
    for parent in (here.parent, *here.parents):
        candidate = parent / "data"
        if candidate.is_dir():
            return candidate
    return Path("data")


def config_path(name: str) -> Path:
    return config_dir() / name


def geo_path(name: str) -> Path:
    return data_dir() / "geo" / name


def translation_path(name: str) -> Path:
    return data_dir() / "translation" / name
