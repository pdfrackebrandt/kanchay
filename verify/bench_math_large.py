"""Score the frozen maths catalog with the official maths checker.

Uses free models only (default: selfhost, then the configured free fallbacks).
At most MATH_WORKERS (default 4) statements in flight. Resumable: finished
ids in the jsonl out file are skipped. Refuses to run if the catalog hash
does not match.

Usage:
  VERIFY_LEAN_PROJECT=/work/repro/leanv VERIFY_LLM=selfhost \\
    python3 verify/bench_math_large.py [out.jsonl]
"""
from __future__ import annotations

import fcntl, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "fixtures" / "math_bench" / "RESULTS.jsonl"
DEFAULT_SUMMARY = HERE / "fixtures" / "math_bench" / "SUMMARY.json"
MAX_WORKERS = int(os.environ.get("MATH_WORKERS", "4"))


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


def load_done(path: Path):
    done = {}
    if not path.exists():
        return done
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("id") and "verdict" in r:
            done[r["id"]] = r
    return done


def append_row(path: Path, row: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(row, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
        fcntl.flock(f, fcntl.LOCK_UN)


def summarise(rows, digest):
    T = [r for r in rows if r.get("truth")]
    F = [r for r in rows if r.get("truth") is False]
    off = [r for r in rows if r.get("official")]
    wrong = [r for r in rows if r.get("wrong")]
    by_fam = {}
    for r in rows:
        by_fam.setdefault(r.get("family") or "other", []).append(r)
    return {
        "catalog_sha256": digest,
        "n_done": len(rows),
        "true_verified": wilson(sum(1 for r in T if r.get("hit")), len(T)),
        "false_caught": wilson(sum(1 for r in F if r.get("hit")), len(F)),
        "wrong_calls": len(wrong),
        "wrong_ids": [r["id"] for r in wrong],
        "official": {
            "n": len(off),
            "hits": sum(1 for r in off if r.get("hit")),
            "wrong": sum(1 for r in off if r.get("wrong")),
        },
        "verdicts": {v: sum(r.get("verdict") == v for r in rows)
                     for v in ("verified", "failed", "not-falsified", "conflict",
                               "unproven", "not-formalisable")},
        "by_family": {g: {"n": len(v), "hits": sum(1 for r in v if r.get("hit")),
                          "wrong": sum(1 for r in v if r.get("wrong"))}
                      for g, v in sorted(by_fam.items())},
    }


def _init_worker():
    os.environ.setdefault("VERIFY_LLM", "selfhost")
    os.environ.setdefault("VERIFY_LEAN_PROJECT", "/work/repro/leanv")
    # Keep concurrency honest: each worker already holds one statement.
    os.environ.setdefault("MATH_WORKERS", "4")


def score_one(case):
    _init_worker()
    sys.path.insert(0, str(HERE))
    import math_check as MC
    MC.LEAN_PROJECT = os.environ.get("VERIFY_LEAN_PROJECT", "")
    t0 = time.time()
    row = {
        "id": case["id"],
        "truth": case["truth"],
        "statement": case["statement"],
        "family": case["family"],
        "official": bool(case.get("official")),
    }
    try:
        row["sympy"] = MC.sympy_check(case["statement"], [])
        if os.environ.get("VERIFY_LEAN_PROJECT"):
            row["lean"] = MC.lean_check(case["statement"], [], tries=2)
        else:
            row["lean"] = {"status": "not-formalisable", "method": "lean", "why": "no Lean project configured"}
        sts = [row["sympy"]["status"], row["lean"]["status"]]
        row["verdict"] = MC.verdict(sts)
        row["hit"] = (row["verdict"] == "verified") if case["truth"] else (row["verdict"] == "failed")
        row["wrong"] = (row["verdict"] == "failed") if case["truth"] else (row["verdict"] == "verified")
        try:
            row["model"] = MC.llm.LAST.get("model") or MC.llm.model_name()
        except Exception:
            row["model"] = None
        row["error"] = None
    except Exception as e:
        row["sympy"] = {"status": "error"}
        row["lean"] = {"status": "error"}
        row["verdict"] = "error"
        row["hit"] = False
        row["wrong"] = False
        row["error"] = "%s: %s" % (type(e).__name__, e)
        row["model"] = None
    row["seconds"] = round(time.time() - t0)
    return row


def main(out=None, workers=None):
    sys.path.insert(0, str(HERE))
    import math_gen as G
    frozen = G.load_frozen()
    digest = frozen["sha256"]
    cases = frozen["cases"]
    out = Path(out or os.environ.get("MATH_LARGE_OUT") or DEFAULT_OUT)
    summary_path = Path(os.environ.get("MATH_LARGE_SUMMARY") or DEFAULT_SUMMARY)
    workers = int(workers or os.environ.get("MATH_WORKERS") or MAX_WORKERS)
    workers = max(1, min(4, workers))
    done = load_done(out)
    pending = [c for c in cases if c["id"] not in done]
    print("catalog", digest, "done", len(done), "pending", len(pending), "workers", workers, flush=True)
    if pending:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker) as ex:
            futs = {ex.submit(score_one, c): c["id"] for c in pending}
            for fut in as_completed(futs):
                cid = futs[fut]
                try:
                    row = fut.result()
                except Exception as e:
                    row = {"id": cid, "verdict": "error", "hit": False, "wrong": False,
                           "error": "%s: %s" % (type(e).__name__, e)}
                append_row(out, row)
                done[row["id"]] = row
                print(row.get("id"), "truth="+str(row.get("truth")), row.get("verdict"),
                      "hit="+str(row.get("hit")), "wrong="+str(row.get("wrong")),
                      row.get("seconds"), row.get("error") or "", flush=True)
                rows = list(done.values())
                summary_path.write_text(json.dumps(summarise(rows, digest), indent=2))
    rows = list(load_done(out).values())
    summary = summarise(rows, digest)
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    dest = sys.argv[1] if len(sys.argv) > 1 else None
    main(dest)
