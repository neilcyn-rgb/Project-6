"""Posture / OOB queries — current state by theater + actor."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Iterable

from phase_zero.core.schema import PostureFact, Theater
from phase_zero.storage.base import Repository


def current(
    repo: Repository,
    *,
    theaters: Iterable[Theater] | None = None,
    as_of: datetime | None = None,
) -> list[PostureFact]:
    return repo.current_posture_facts(theaters=theaters, as_of=as_of)


def by_actor_and_theater(facts: list[PostureFact]) -> dict[tuple[str, str], list[PostureFact]]:
    out: dict[tuple[str, str], list[PostureFact]] = defaultdict(list)
    for f in facts:
        key = (f.actor.canonical_id, f.theater.value)
        out[key].append(f)
    return dict(out)
