"""Reported-statistics checks: GRIM on integer-data means, coef/SE vs t, star check.

Vendored (no network, no sister-tree import): grim_test, the coef/SE-vs-t and
df-vs-N checks, CheckResult, status constants, and the regexes they need.
GRIM runs only on integer-data cues; a new star check flags impossible stars.
"""
from __future__ import annotations

import json, math, os, re, sys
from dataclasses import dataclass, field
from typing import Any

STATUS_PASS = "pass"
STATUS_FAIL = "fail"
STATUS_NOT = "not_checkable"

_N_PATTERN = re.compile(
    r"\b(?:N|n|sample\s+size)\s*(?:=|of|:)?\s*([\d,]{2,})",
    re.IGNORECASE,
)
_DF_PATTERN = re.compile(r"\b(?:d\.?\s*f\.?|degrees?\s+of\s+freedom)\s*(?:=|:)?\s*([\d,]+)", re.IGNORECASE)
_MEAN_PATTERN = re.compile(
    r"\b(?:mean|average|avg\.?)\b[^.\n]{0,40}?(?:=|:|\bis\b)?\s*([-+]?\d+\.\d+)",
    re.IGNORECASE,
)
_COEF_SE_T = re.compile(
    r"([-+]?\d+\.\d+)\s*\(\s*([-+]?\d+\.\d+)\s*\)"  # coef (se)
    r"(?:\s*(\*{1,3}))?"  # optional stars
    r"(?:[^.\n]{0,40}?\b(?:t|T)\s*=\s*([-+]?\d+\.\d+))?"  # optional t=
    r"(?:[^.\n]{0,40}?\bp\s*[<≈=]\s*([0-9.]+))?",  # optional p
)
_INTEGER_CUE = re.compile(
    r"\b(?:likert|yes\s*/\s*no|yes-?no|count|counts|number\s+of|dummy|indicator|"
    r"binary|share\s+of|proportion\s+who|percent(?:age)?\s+who|items?)\b",
    re.IGNORECASE,
)
_ITEMS = re.compile(r"(\d+)\s*[-\s]items?\b", re.IGNORECASE)

# Economics two-sided normal stars: * p<0.10, ** p<0.05, *** p<0.01
STAR_Z = {1: 1.644854, 2: 1.959964, 3: 2.575829}
STAR_FALSE_ALARMS = (
    "Known false alarms: one sided tests, non standard star thresholds, "
    "t values printed in brackets, clustered errors where the degrees of "
    "freedom are clusters minus 1."
)


@dataclass
class CheckResult:
    name: str
    status: str
    evidence: str
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = {"name": self.name, "status": self.status, "evidence": self.evidence}
        if self.detail:
            d["detail"] = self.detail
        return d


def grim_test(mean: float, n: int, decimals: int | None = None) -> dict[str, Any]:
    """GRIM: is ``mean`` a possible mean of ``n`` integers at the reported precision?"""
    if n <= 0:
        return {"applicable": False, "reason": "n<=0"}
    if decimals is None:
        s = f"{mean}"
        decimals = len(s.split(".")[1]) if "." in s else 0
    if decimals <= 0:
        return {"applicable": False, "reason": "no decimal places"}
    nearest = round(mean * n)
    ok = False
    target = round(mean, decimals)
    lo = math.floor(mean * n) - 2
    hi = math.ceil(mean * n) + 2
    for s in range(lo, hi + 1):
        if round(s / n, decimals) == target:
            ok = True
            nearest = s
            break
    return {
        "applicable": True,
        "mean": mean,
        "n": n,
        "decimals": decimals,
        "possible": ok,
        "nearest_sum": nearest,
    }


def _sentence_at(text: str, start: int, end: int) -> str:
    lo = text.rfind("\n", 0, start)
    lo2 = text.rfind(".", 0, start)
    lo = max(lo, lo2)
    hi = text.find("\n", end)
    hi2 = text.find(".", end)
    if hi < 0:
        hi = len(text)
    if hi2 >= 0:
        hi = min(hi, hi2 + 1)
    return text[lo + 1:hi]


def _n_items(snippet: str) -> int:
    m = _ITEMS.search(snippet or "")
    return int(m.group(1)) if m else 1


def _grim_applicable(snippet: str, n: int, decimals: int) -> str | None:
    """Return a skip reason, or None if GRIM should run."""
    if not _INTEGER_CUE.search(snippet or ""):
        return "not integer data"
    items = _n_items(snippet)
    if decimals <= 0:
        return "no decimal places"
    if n * items >= 10 ** decimals:
        return "N times items is not below 10^decimals"
    return None


def _half_unit(tok: str) -> float:
    d = len(tok.split(".")[1]) if "." in tok else 0
    return 0.5 * (10 ** (-d))


def _star_bounds(coef: float, se: float, coef_s: str, se_s: str) -> tuple[float, float]:
    hb, hs = _half_unit(coef_s), _half_unit(se_s)
    b_lo = max(abs(coef) - hb, 0.0)
    b_hi = abs(coef) + hb
    se_lo = max(se - hs, 1e-15)
    se_hi = se + hs
    return b_lo / se_hi, b_hi / se_lo


def check_internal_consistency(text: str) -> CheckResult:
    """Sample sizes, df, gated GRIM on means, coef/SE vs t, star check."""
    text = text or ""
    issues: list[str] = []
    notes: list[str] = []
    items: list[dict[str, Any]] = []
    ns = [int(x.replace(",", "")) for x in _N_PATTERN.findall(text)]
    dfs = [int(x.replace(",", "")) for x in _DF_PATTERN.findall(text)]
    means: list[tuple[float, int, str, int, int]] = []
    for m in _MEAN_PATTERN.finditer(text):
        val = float(m.group(1))
        decimals = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
        means.append((val, decimals, m.group(1), m.start(), m.end()))

    grim_results = []
    primary_n = ns[0] if ns else None
    for mean, dec, tok, a, b in means[:10]:
        snippet = _sentence_at(text, a, b)
        if primary_n is None:
            rec = {"mean": mean, "applicable": False, "reason": "no n found"}
            grim_results.append(rec)
            items.append({"kind": "grim", "status": "skipped", "why": rec["reason"], "mean": mean})
            continue
        skip = _grim_applicable(snippet, primary_n, dec)
        if skip:
            rec = {"mean": mean, "n": primary_n, "decimals": dec, "applicable": False, "reason": skip}
            grim_results.append(rec)
            items.append({"kind": "grim", "status": "skipped", "why": skip, "mean": mean})
            continue
        g = grim_test(mean, primary_n, dec)
        grim_results.append(g)
        if g.get("applicable") and not g.get("possible"):
            msg = f"GRIM fail: mean={mean} n={primary_n}"
            issues.append(msg)
            items.append({"kind": "grim", "status": "fail", "why": msg, "mean": mean, "n": primary_n})
        else:
            items.append({"kind": "grim", "status": "pass", "mean": mean, "n": primary_n})

    coef_checks = []
    for m in _COEF_SE_T.finditer(text):
        coef_s, se_s = m.group(1), m.group(2)
        coef, se = float(coef_s), float(se_s)
        stars = m.group(3) or ""
        t_rep = float(m.group(4)) if m.group(4) else None
        if se == 0:
            continue
        t_hat = coef / se
        item: dict[str, Any] = {
            "coef": coef, "se": se, "t_implied": round(t_hat, 4),
            "t_reported": t_rep, "stars": stars,
        }
        if t_rep is not None:
            if abs(t_hat - t_rep) > 0.15:
                item["ok"] = False
                msg = f"coef/SE vs t: {coef}/({se})⇒{t_hat:.3f} but t={t_rep}"
                issues.append(msg)
                items.append({"kind": "coef_se_t", "status": "fail", "why": msg, **item})
            else:
                item["ok"] = True
                notes.append(f"coef/SE vs t ok ({t_rep})")
                items.append({"kind": "coef_se_t", "status": "pass", **item})
        else:
            item["ok"] = None

        if stars:
            lo, hi = _star_bounds(coef, se, coef_s, se_s)
            z = STAR_Z[len(stars)]
            item["ratio_lo"], item["ratio_hi"], item["star_z"] = round(lo, 4), round(hi, 4), z
            if hi < z:
                item["star_ok"] = False
                msg = f"stars {stars} on {coef_s} ({se_s}) cannot meet |b|/SE in [{lo:.3f}, {hi:.3f}]"
                issues.append(msg)
                items.append({"kind": "stars", "status": "fail", "why": msg, **item})
            else:
                item["star_ok"] = True
                items.append({"kind": "stars", "status": "pass", **item})
        coef_checks.append(item)

    if ns and dfs:
        n0, df0 = max(ns), min(dfs)
        if df0 >= n0:
            msg = f"df={df0} >= n={n0}"
            issues.append(msg)
            items.append({"kind": "df", "status": "fail", "why": msg})
        else:
            notes.append(f"df={df0} < n={n0}")
            items.append({"kind": "df", "status": "pass", "df": df0, "n": n0})

    detail = {
        "sample_sizes": ns[:20],
        "degrees_of_freedom": dfs[:20],
        "grim": grim_results,
        "coef_se_t": coef_checks[:20],
        "issues": issues,
        "notes": notes[:20],
        "items": items,
    }
    if not ns and not means and not coef_checks and not dfs:
        ev = "no sample sizes, means, or coef/SE patterns found"
        return CheckResult("internal_consistency", STATUS_NOT, ev, detail)
    if issues:
        ev = f"{len(issues)} inconsistency(ies): " + "; ".join(issues[:3])
        ev += "; needs a human look. " + STAR_FALSE_ALARMS
        return CheckResult("internal_consistency", STATUS_FAIL, ev, detail)
    ev = f"checked n={ns[:3]}, means={len(means)}, coef/SE={len(coef_checks)}; no disagreements"
    if any(it.get("kind") == "stars" for it in items):
        ev += ". " + STAR_FALSE_ALARMS
    return CheckResult("internal_consistency", STATUS_PASS, ev, detail)


def run(text: str) -> dict[str, Any]:
    """Verifier entry point. Returns {status, evidence, items} plus guard flags."""
    import guard as guard_mod
    rec = check_internal_consistency(text)
    g = guard_mod.guard_text(text or "")
    return {
        "status": rec.status,
        "evidence": rec.evidence,
        "items": rec.detail.get("items") or [],
        "detail": {k: v for k, v in rec.detail.items() if k != "items"},
        "guard": {
            "integrity_flag": g.integrity_flag,
            "counts": g.counts(),
            "flags": [f.__dict__ for f in g.flags],
            "removed_chars": g.removed_chars,
        },
    }


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print("usage: stats.py paper.txt out.json", file=sys.stderr)
        return 2
    text = open(argv[0], errors="ignore").read()
    rec = run(text)
    json.dump(rec, open(argv[1], "w"), indent=1)
    print(argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
