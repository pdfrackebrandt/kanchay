#!/usr/bin/env python3
"""Score labeled, already-fetched external packages with the official code check.

Refuses to score an unlabeled case. Records the labels file hash in the
output so a later label change cannot be silently mixed with old scores.
Resumable JSONL.

Usage:
  python3 verify/external_bench/bench_external.py [results.jsonl]
"""
from __future__ import annotations

import fcntl, json, os, sys, time, tempfile, shutil, traceback
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFY = HERE.parent
sys.path.insert(0, str(VERIFY))

DEFAULT_OUT = Path(os.environ.get(
    "EXTERNAL_RESULTS",
    "/workspace/ecc-jobs/rivendell_external/RESULTS_V1_2.jsonl"))
DEFAULT_SUM = Path(os.environ.get(
    "EXTERNAL_SUMMARY",
    "/workspace/ecc-jobs/rivendell_external/SUMMARY_V1_2.json"))
CACHE = Path(os.environ.get(
    "EXTERNAL_CACHE", "/workspace/ecc-jobs/rivendell_external/packages"))
WORKDIR = Path(os.environ.get(
    "EXTERNAL_WORK", "/workspace/ecc-jobs/rivendell_external/work"))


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
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("id") and "flagged" in r:
            done[r["id"]] = r
    return done



def native_done_ids(done: dict):
    """Label ids (or package ids) already scored on the native path."""
    out = set()
    for r in done.values():
        if r.get("run_kind") == "translated":
            continue
        if r.get("id"):
            out.add(r["id"])
        if r.get("package_id"):
            out.add(r["package_id"])
    return out


def translation_done_pids(done: dict):
    return {r.get("package_id") for r in done.values() if r.get("run_kind") == "translated" and r.get("package_id")}


def append_row(path: Path, row: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(row, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
        fcntl.flock(f, fcntl.LOCK_UN)


def is_flagged(code: dict) -> tuple[bool, str]:
    """Pre-registered flag rule. Information-only notes do not count.

    Matches the official mutation-bench product signal: flagged iff the code
    check withholds the top tier for a non-information reason, or known_truth
    is not-recovered. A not-runnable verdict is not a flag (callers branch
    first).
    """
    if not code:
        return False, "no_code_output"
    if (code.get("verdict") or "") == "not-runnable":
        return False, "not-runnable"
    import bench_mutate as M
    flagged = M.product_detected(code)
    reasons = []
    verdict = code.get("verdict")
    if verdict and verdict != "reproduced":
        reasons.append("verdict:%s" % verdict)
    tier = code.get("tier")
    if tier and tier != "reproduced+invariant":
        reasons.append("tier:%s" % tier)
    kt = (code.get("known_truth") or {}).get("status")
    if kt == "not-recovered":
        reasons.append("known_truth:not-recovered")
    viol = M.meta_violations(code) if hasattr(M, "meta_violations") else []
    if viol:
        reasons.append("metamorphic:%s" % ",".join(viol))
    if code.get("run_errors"):
        reasons.append("run_errors")
    return bool(flagged), ",".join(reasons) or ("clean" if not flagged else "flagged")




def classify_not_runnable(reason: str) -> str:
    s = reason or "unspecified"
    low = s.lower()
    if "login_wall" in low or "login_required" in low:
        return "login_wall"
    if s in {"no_url", "login_wall", "too_large", "landing_page", "missing_payload", "not_fetched"}:
        return s
    if "stata-only" in low:
        return "stata_only"
    if "main script is stata" in low:
        return "stata_primary"
    if "no recognised entry point" in low:
        return "no_entry"
    if s.startswith("rejected:"):
        return "too_large" if "size limit" in low else "rejected"
    if "translation_skipped" in low or "translation_" in low and "skip" in low:
        return "translation_skipped"
    if s.startswith("translation_"):
        return "translation_failed"
    return s[:80]


def _native(rows):
    return [r for r in rows if r.get("run_kind", "native") != "translated"]


def _translated(rows):
    return [r for r in rows if r.get("run_kind") == "translated"]


def _arm_summary(rows):
    runnable = [r for r in rows if not r.get("not_runnable")]
    err = [r for r in runnable if r.get("verdict") == "error_present"]
    clean = [r for r in runnable if r.get("verdict") == "clean_reproduced"]
    reasons = Counter(classify_not_runnable(r.get("not_runnable_reason") or "unspecified")
                      for r in rows if r.get("not_runnable"))
    out = {
        "n_scored": len(rows),
        "n_runnable": len(runnable),
        "n_not_runnable": sum(1 for r in rows if r.get("not_runnable")),
        "detection": wilson(sum(1 for r in err if r.get("flagged")), len(err)),
        "false_alarms": wilson(sum(1 for r in clean if r.get("flagged")), len(clean)),
        "not_runnable_reasons": dict(reasons),
        "n_error_present_runnable": len(err),
        "n_clean_reproduced_runnable": len(clean),
        "n_stata_only": sum(1 for r in rows if classify_not_runnable(r.get("not_runnable_reason") or "") == "stata_only"),
        "n_stata_primary": sum(1 for r in rows if classify_not_runnable(r.get("not_runnable_reason") or "") == "stata_primary"),
    }
    # translation-path primary pass/fail, among translated-runnable
    if any(r.get("run_kind") == "translated" for r in rows):
        attempted = [r for r in rows if r.get("translation_status")]
        out["n_translation_attempted"] = len(attempted)
        out["n_translation_skipped"] = sum(1 for r in rows if r.get("translation_status") == "skipped")
        out["n_translation_failed"] = sum(1 for r in rows if r.get("translation_status") == "failed")
        out["reproduction"] = wilson(sum(1 for r in runnable if r.get("translated_reproduced")), len(runnable))
    return out


def summarise(rows, labels_sha, man_sha):
    native = _native(rows)
    translated = _translated(rows)
    return {
        "manifest_sha256": man_sha,
        "labels_sha256": labels_sha,
        "runner": "external_v1.2",
        "n_rows": len(rows),
        "n_transcription_only": sum(1 for r in native if r.get("verdict") == "transcription_only"),
        "native": _arm_summary(native),
        "translated": _arm_summary(translated),
        "by_error_type": {},
    }


def paper_text_for(package_id: str) -> str:
    """Best public text we already have. Missing paper is not treated as a flag."""
    ext = Path("/workspace/ecc-jobs/rivendell_external/src/reports")
    candidates = []
    if package_id.startswith("i4r_dp_"):
        n = package_id.split("_")[-1]
        candidates.append(ext / "i4r_dp" / "txt" / f"dp_{n}.txt")
    if package_id.startswith("bn2026_"):
        n = package_id.split("_")[-1]
        for folder in ("si", "txt", "i4r_si"):
            candidates.append(ext / folder / f"si_{n}.txt")
            candidates.append(ext / folder / f"bn_{n}.txt")
            candidates.append(ext / folder / f"{package_id}.txt")
    if package_id.startswith("ps326_"):
        n = package_id.split("_")[-1]
        for folder in ("ps", "txt", "psychsci"):
            candidates.append(ext / folder / f"ps_{n}.txt")
            candidates.append(ext / folder / f"{package_id}.txt")
    for c in candidates:
        if c.exists() and c.stat().st_size > 200:
            return c.read_text(errors="replace")
    return "x"


def fetch_row(pid: str) -> dict:
    idx_path = Path(os.environ.get(
        "EXTERNAL_FETCH_INDEX",
        "/workspace/ecc-jobs/rivendell_external/FETCH_INDEX.json"))
    if not idx_path.exists():
        return {}
    idx = json.loads(idx_path.read_text())
    pkgs = idx.get("packages") or {}
    return pkgs.get(pid) or {}


def run_code_check(pkg_path: Path, paper: str) -> dict:
    import code_check
    os.environ.setdefault("VERIFY_PYTHON", "/workspace/repro/pyenv/bin/python")
    os.environ.setdefault("VERIFY_R_PREFIX", "/workspace/repro/renv")
    code_check.PY = os.environ.get("VERIFY_PYTHON") or "/workspace/repro/pyenv/bin/python"
    code_check._refresh_toolchain()
    WORKDIR.mkdir(parents=True, exist_ok=True)
    work = tempfile.mkdtemp(prefix="ext_run_", dir=str(WORKDIR))
    paper_path = os.path.join(work, "paper.txt")
    out = os.path.join(work, "code.json")
    Path(paper_path).write_text(paper)
    try:
        code_check.run(str(pkg_path), paper_path, os.path.join(work, "stage"), out)
        if Path(out).exists():
            return json.loads(Path(out).read_text())
        return {"verdict": "error", "why": "no code.json written"}
    except Exception as e:
        return {"verdict": "error", "why": "%s: %s" % (type(e).__name__, e),
                "traceback": traceback.format_exc()[-2000:]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def score_one(lab_row, packages, man_sha, labels_sha) -> dict:
    pid = lab_row["package_id"]
    rec = packages.get(pid) or {}
    fetched = fetch_row(pid)
    status = fetched.get("status") or "not_fetched"
    row = {
        "id": lab_row["id"],
        "package_id": pid,
        "verdict": lab_row["verdict"],
        "error_type": lab_row.get("error_type"),
        "labels_sha256": labels_sha,
        "manifest_sha256": man_sha,
        "fetch_status": status,
        "package_host": rec.get("package_host"),
        "flagged": False,
        "flag_reason": None,
        "not_runnable": False,
        "not_runnable_reason": None,
        "code_verdict": None,
        "tier": None,
        "known_truth": None,
        "wall_seconds": 0,
        "run_kind": "native",
    }
    if status in {"login_required"}:
        row.update(not_runnable=True, not_runnable_reason="login_wall")
        return row
    if status in {"no_url"}:
        row.update(not_runnable=True, not_runnable_reason="no_url")
        return row
    if status in {"landing_page", "too_large"}:
        row.update(not_runnable=True, not_runnable_reason=status)
        return row
    if status != "downloaded":
        row.update(not_runnable=True, not_runnable_reason="not_fetched" if status == "not_fetched" else "fetch_%s" % status)
        return row
    path = fetched.get("path")
    if not path or not Path(path).exists():
        row.update(not_runnable=True, not_runnable_reason="missing_payload")
        return row
    # Skip unzip-bomb-sized payloads before handing them to the official check.
    try:
        nbytes = Path(path).stat().st_size
    except OSError:
        nbytes = 0
    row["payload_bytes"] = nbytes
    if nbytes > 3 * 2 ** 30:
        row.update(not_runnable=True, not_runnable_reason="too_large")
        return row
    paper = paper_text_for(pid)
    t0 = time.time()
    code = run_code_check(Path(path), paper)
    row["wall_seconds"] = round(time.time() - t0)
    row["code_verdict"] = code.get("verdict")
    row["tier"] = code.get("tier")
    row["known_truth"] = (code.get("known_truth") or {}).get("status")
    row["why"] = code.get("why") or ""
    row["languages"] = code.get("languages") or {}
    row["entry"] = code.get("entry")
    row["entry_rule"] = code.get("entry_rule")
    row["entry_cwd"] = code.get("entry_cwd")
    if code.get("runs"):
        row["run_rc"] = [r.get("rc") for r in code["runs"]]
        tails = [((r.get("cmd") or "") + " | " + (r.get("tail") or ""))[-400:] for r in code["runs"][:4]]
        if tails:
            row["run_tail"] = tails
    if code.get("verdict") == "not-runnable" or code.get("entry") == "not-runnable":
        row.update(not_runnable=True,
                   not_runnable_reason=str(code.get("why") or "code_check_not_runnable")[:400])
        return row
    if code.get("verdict") == "rejected":
        row.update(not_runnable=True,
                   not_runnable_reason="rejected:%s" % (code.get("why") or "")[:300])
        return row
    flagged, reason = is_flagged(code)
    row["flagged"] = bool(flagged)
    row["flag_reason"] = reason
    return row



def _fill_code_fields(row, code):
    row["code_verdict"] = code.get("verdict")
    row["tier"] = code.get("tier")
    row["known_truth"] = (code.get("known_truth") or {}).get("status")
    row["why"] = code.get("why") or row.get("why") or ""
    row["languages"] = code.get("languages") or row.get("languages") or {}
    row["entry"] = code.get("entry")
    row["entry_rule"] = code.get("entry_rule")
    return row


def attempt_translation(lab_row, pkg_path, paper, man_sha, labels_sha) -> dict:
    """Translate a Stata-primary package and run the official check on the copy."""
    import code_check
    import stata_translate
    pid = lab_row["package_id"]
    row = {
        "id": "%s::translated" % lab_row["id"],
        "package_id": pid,
        "verdict": lab_row["verdict"],
        "error_type": lab_row.get("error_type"),
        "labels_sha256": labels_sha,
        "manifest_sha256": man_sha,
        "run_kind": "translated",
        "flagged": False,
        "flag_reason": None,
        "not_runnable": False,
        "not_runnable_reason": None,
        "translated_reproduced": False,
        "translation_status": "skipped",
    }
    work = tempfile.mkdtemp(prefix="ext_tr_", dir=str(WORKDIR))
    t0 = time.time()
    try:
        root = code_check.stage(str(pkg_path), os.path.join(work, "orig"))
        dest = os.path.join(work, "translated")
        shutil.copytree(root, dest, symlinks=True)
        info = stata_translate.translate_into(root, dest)
        row["translation_status"] = info.get("status")
        row["translation"] = {k: info[k] for k in info if k != "script_body"}
        if info.get("status") != "ok":
            why = "translation_%s" % (info.get("why") or info.get("status") or "failed")
            row.update(not_runnable=True, not_runnable_reason=why[:400],
                       wall_seconds=round(time.time() - t0))
            return row
        code = run_code_check(Path(dest), paper)
        row["wall_seconds"] = round(time.time() - t0)
        _fill_code_fields(row, code)
        if code.get("verdict") in {"not-runnable", "rejected", "error"}:
            row.update(not_runnable=True,
                       not_runnable_reason=("translation_run:" + str(code.get("why") or code.get("verdict")))[:400],
                       translated_reproduced=False)
            return row
        ok = bool(stata_translate.reproduced(code))
        row["translated_reproduced"] = ok
        flagged, reason = is_flagged(code)
        row["flagged"] = bool(flagged)
        row["flag_reason"] = reason
        if not ok and not flagged:
            # Primary translation criterion failed even if the product flag is clean
            # (for example partial / no shipped outputs and paper_match missed).
            row["flag_reason"] = (reason + "," if reason else "") + "translated_not_reproduced"
        return row
    except Exception as e:
        row.update(not_runnable=True,
                   translation_status="skipped",
                   not_runnable_reason="translation_skipped:%s:%s" % (type(e).__name__, str(e)[:200]),
                   wall_seconds=round(time.time() - t0))
        return row
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    man_sha = (HERE / "manifest_v1.sha256").read_text().split()[0]
    labels_sha = (HERE / "labels_v1.sha256").read_text().split()[0]
    man = json.loads((HERE / "manifest_v1.json").read_text())
    labels = json.loads((HERE / "labels_v1.json").read_text())
    packages = {p["id"]: p for p in man["packages"]}
    os.environ.setdefault("VERIFY_PYTHON", "/workspace/repro/pyenv/bin/python")
    os.environ.setdefault("VERIFY_R_PREFIX", "/workspace/repro/renv")
    done = load_done(out)
    nat_done = native_done_ids(done)
    tr_done = translation_done_pids(done)
    print(f"labels {labels_sha} native_done {len(nat_done)} translated_done {len(tr_done)}",
          flush=True)
    n_err = sum(1 for x in labels["labels"] if x["verdict"] == "error_present")
    n_clean = sum(1 for x in labels["labels"] if x["verdict"] == "clean_reproduced")
    if (n_err < 30 or n_clean < 30) and not os.environ.get("EXTERNAL_SCORE_ANYWAY"):
        print(f"refusing to score: labeled set is {n_err} error_present and "
              f"{n_clean} clean_reproduced; target is ≥30 + ≥30. "
              f"Grow labels from the frozen universe first.", flush=True)
        DEFAULT_SUM.parent.mkdir(parents=True, exist_ok=True)
        DEFAULT_SUM.write_text(json.dumps({
            "status": "waiting_for_labels",
            "manifest_sha256": man_sha,
            "labels_sha256": labels_sha,
            "n_error_present": n_err,
            "n_clean_reproduced": n_clean,
        }, indent=2) + "\n")
        return 0
    WORKDIR.mkdir(parents=True, exist_ok=True)
    import stata_translate
    TRANSLATION_CAP = int(os.environ.get("EXTERNAL_TRANSLATION_CAP", str(stata_translate.CAP)))
    # Count already-attempted translations toward the cap (ok, failed, or skipped-after-attempt).
    n_translated = sum(1 for r in done.values() if r.get("run_kind") == "translated"
                       and r.get("translation_status") in {"ok", "failed", "skipped"})
    todo = [x for x in labels["labels"]
            if x["id"] not in nat_done and x["package_id"] not in nat_done]
    for i, lab_row in enumerate(todo, 1):
        if Path("/workspace/ecc-jobs/rivendell_external/STOP").exists():
            print("STOP", flush=True)
            break
        print(f"[{i}/{len(todo)}] {lab_row['package_id']} {lab_row['verdict']}", flush=True)
        try:
            row = score_one(lab_row, packages, man_sha, labels_sha)
        except Exception as e:
            row = {
                "id": lab_row["id"],
                "package_id": lab_row["package_id"],
                "verdict": lab_row["verdict"],
                "labels_sha256": labels_sha,
                "manifest_sha256": man_sha,
                "run_kind": "native",
                "flagged": False,
                "not_runnable": True,
                "not_runnable_reason": "scorer_error:%s:%s" % (type(e).__name__, e),
            }
            print("  ERROR", type(e).__name__, e, flush=True)
        append_row(out, row)
        print("  native flagged={flagged} not_runnable={not_runnable} reason={r} code={c}".format(
            flagged=row.get("flagged"), not_runnable=row.get("not_runnable"),
            r=row.get("not_runnable_reason") or row.get("flag_reason"),
            c=row.get("code_verdict")), flush=True)
    # Translations run after every native score, so a long Pantera call cannot
    # stall the rest of the 72. The cap, pass criterion, and labelling are unchanged.
    print("native pass done; starting translations", flush=True)
    # Resume translations for native Stata misses already in the jsonl.
    done = load_done(out)
    nat_done = native_done_ids(done)
    tr_done = translation_done_pids(done)
    n_translated = sum(1 for r in done.values() if r.get("run_kind") == "translated")
    for lab_row in labels["labels"]:
        if Path("/workspace/ecc-jobs/rivendell_external/STOP").exists():
            break
        if n_translated >= TRANSLATION_CAP:
            break
        pid = lab_row["package_id"]
        if pid in tr_done:
            continue
        native = done.get(lab_row["id"]) or done.get(pid)
        if not native or native.get("run_kind") == "translated":
            continue
        cls = classify_not_runnable(native.get("not_runnable_reason") or "")
        fetched = fetch_row(pid)
        payload = fetched.get("path")
        if not (native.get("not_runnable") and cls in {"stata_only", "stata_primary"}
                and fetched.get("status") == "downloaded" and payload and Path(payload).exists()):
            continue
        print("  translating (resume) %s (%d/%d)" % (pid, n_translated + 1, TRANSLATION_CAP), flush=True)
        trow = attempt_translation(lab_row, Path(payload), paper_text_for(pid), man_sha, labels_sha)
        append_row(out, trow)
        n_translated += 1
        tr_done.add(pid)
        print("  translated status={s} reproduced={ok}".format(
            s=trow.get("translation_status"), ok=trow.get("translated_reproduced")), flush=True)
    rows = list(load_done(out).values())
    summary = summarise(rows, labels_sha, man_sha)
    summary["status"] = "complete" if len(rows) >= len(labels["labels"]) else "partial"
    summary["n_labels"] = len(labels["labels"])
    DEFAULT_SUM.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_SUM.write_text(json.dumps(summary, indent=2) + "\n")
    print("SUMMARY", json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
