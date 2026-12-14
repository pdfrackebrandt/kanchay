"""Deterministic official-set selection (docs/EXTERNAL_V3.md §E).

Lexicographic id order, balance cap, optional maximum size. Pure and
side-effect free so the rule can be unit-tested without fetching.
"""
from __future__ import annotations

from typing import Iterable


def arm_counts(rows: Iterable[dict]) -> tuple[int, int]:
    rows = list(rows)
    err = sum(1 for x in rows if x.get("verdict") == "error_present")
    clean = sum(1 for x in rows if x.get("verdict") == "clean_reproduced")
    return err, clean


def select_official(cands, max_official: int = 80):
    """Take labeled candidates in id order under the v2/v3 balance cap.

    A candidate is skipped when taking it would make its arm more than 10
    larger than the other arm and at least one later candidate of the
    trailing arm remains. Once ``max_official`` packages are taken (v3:
    80), stop. The minimum target of 60 is a freeze rule, not applied
    here.
    """
    if max_official is not None and max_official < 0:
        raise ValueError("max_official must be >= 0")
    cands = sorted(cands, key=lambda x: x["id"])
    taken = []
    for i, c in enumerate(cands):
        if max_official is not None and len(taken) >= max_official:
            break
        err, clean = arm_counts(taken)
        arm = c["verdict"]
        leading = err if arm == "error_present" else clean
        trailing = clean if arm == "error_present" else err
        if (leading + 1) - trailing > 10:
            later_trail = [x for x in cands[i + 1:] if x.get("verdict") != arm]
            if later_trail:
                continue
        row = dict(c)
        row["selected"] = True
        taken.append(row)
    return taken
