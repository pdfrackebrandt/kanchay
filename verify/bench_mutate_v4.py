"""Score the frozen v4 mutation catalog. Refuses to run if the hash does not match.

Usage:
  VERIFY_PYTHON=/work/repro/pyenv/bin/python python3 verify/bench_mutate_v4.py [out.json]

Resumable: case ids already in out.json are skipped.
"""
from __future__ import annotations

import json, os, sys, tempfile, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_mutate as M
import mutate_gen as G

DEFAULT_OUT = HERE / "fixtures" / "mutations" / "RESULTS_V4.json"


def wilson(k, n, z=1.96):
    if n <= 0:
        return {"hits": k, "n": n, "rate": None, "ci95": None}
    p = k / n
    z2 = z * z
    den = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / den
    half = z * ((p * (1.0 - p) + z2 / (4.0 * n)) / n) ** 0.5 / den
    return {"hits": int(k), "n": int(n), "rate": p,
            "ci95": [max(0.0, center - half), min(1.0, center + half)]}


def _rate(rows, pred_hit):
    return wilson(sum(1 for r in rows if pred_hit(r)), len(rows))


def summarise(rows, catalog_sha256):
    def sel(*ps):
        return [r for r in rows if all(p(r) for p in ps)]

    typ = lambda t: (lambda r: r.get("type") == t)
    req = lambda r: r.get("should_detect") and not r.get("may_miss") and not r.get("limitation")
    may = lambda r: r.get("should_detect") and r.get("may_miss") and not r.get("limitation")
    clean = lambda r: r.get("type") == "C" and not r.get("limitation")
    lim = lambda r: r.get("limitation")
    hit = lambda r: r.get("kind") == "hit"
    fa = lambda r: r.get("kind") == "false_alarm"
    detected = lambda r: bool(r.get("detected"))

    A = sel(typ("A"), req)
    B_req = sel(typ("B"), req)
    B_may = sel(typ("B"), may)
    C = sel(clean)
    mutants = sel(lambda r: r.get("type") in ("A", "B") and not r.get("limitation") and r.get("should_detect"))

    by_group, by_mut = {}, {}
    for r in rows:
        if r.get("limitation") or r.get("type") == "C":
            continue
        if not r.get("should_detect"):
            continue
        by_group.setdefault(r.get("group") or "other", []).append(r)
        by_mut.setdefault(r.get("mutator") or r.get("id"), []).append(r)

    return {
        "catalog_sha256": catalog_sha256,
        "n_done": len(rows),
        "n_error": sum(1 for r in rows if r.get("kind") == "error"),
        "type_A_recall": _rate(A, hit),
        "type_B_required_recall": _rate(B_req, hit),
        "type_B_may_miss_recall": _rate(B_may, hit),
        "type_C_false_alarms": _rate(C, fa),
        "overall_mutant_recall": _rate(mutants, lambda r: r.get("kind") == "hit"),
        "by_group": {g: _rate(v, hit) for g, v in sorted(by_group.items())},
        "by_mutator": {g: _rate(v, hit) for g, v in sorted(by_mut.items())},
        "limitations_flagged": _rate(sel(lim, lambda r: r.get("type") != "C"), detected),
        "errors": [r["id"] for r in rows if r.get("kind") == "error"][:20],
    }


def main(out=None, only_ids=None, verbose=True):
    M.prepare_env()
    frozen = G.load_frozen_v4()
    cases = frozen["cases"]
    digest = frozen["sha256"]
    if only_ids:
        want = set(only_ids)
        cases = [c for c in cases if c["id"] in want]
    out = Path(out or os.environ.get("MUTATE_V4_OUT") or DEFAULT_OUT)
    out.parent.mkdir(parents=True, exist_ok=True)
    code_check = M.load_code_check()
    state = M.load_done(out)
    if state.get("catalog_sha256") and state["catalog_sha256"] != digest:
        raise RuntimeError("results file was scored against a different catalog hash")
    done = {r["id"]: r for r in state.get("cases") or [] if "id" in r and "kind" in r}
    rows = list(done.values())
    for case in cases:
        if case["id"] in done:
            if verbose:
                print("skip", case["id"], done[case["id"]].get("kind"), flush=True)
            continue
        t0 = time.time()
        rec = {k: case.get(k) for k in (
            "id", "type", "wave", "held_out", "should_detect", "may_miss",
            "limitation", "expected", "group", "mutator", "base", "seed", "note")}
        work = tempfile.mkdtemp(prefix="mutv2_")
        try:
            pkg = Path(work) / "pkg"
            G.stage_case(case, pkg)
            code = M.run_one(code_check, pkg)
            rec.update(M.classify(case, code))
            rec["seconds"] = round(time.time() - t0, 2)
            rec["error"] = None
        except Exception as e:
            rec["kind"] = "error"
            rec["caught"] = False
            rec["detected"] = False
            rec["error"] = "%s: %s" % (type(e).__name__, e)
            rec["seconds"] = round(time.time() - t0, 2)
            if verbose:
                traceback.print_exc()
        finally:
            import shutil
            shutil.rmtree(work, ignore_errors=True)
        rows.append(rec)
        done[case["id"]] = rec
        payload = {"catalog_sha256": digest, "summary": summarise(rows, digest), "cases": rows}
        M.save(out, payload)
        if verbose:
            print(rec["id"], rec.get("kind"), rec.get("verdict"), rec.get("tier"),
                  rec.get("known_truth"), rec.get("metamorphic_violations"),
                  rec["seconds"], rec.get("error") or "", flush=True)
    payload = {"catalog_sha256": digest, "summary": summarise(rows, digest), "cases": rows}
    M.save(out, payload)
    if verbose:
        print(json.dumps(payload["summary"], indent=2))
    return payload


if __name__ == "__main__":
    dest = sys.argv[1] if len(sys.argv) > 1 else None
    main(dest)
