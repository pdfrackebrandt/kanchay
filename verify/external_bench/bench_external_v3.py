#!/usr/bin/env python3
"""Official v3 scorer. Does not start unless manifest_v3 and labels_v3 are hashed.

Reuses the v1.2 native runner and flag rule. Translation is not used.
"""
from __future__ import annotations

import json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import bench_external as B

os.environ.setdefault("EXTERNAL_RESULTS", "/workspace/ecc-jobs/rivendell_external_v3/RESULTS.jsonl")
os.environ.setdefault("EXTERNAL_SUMMARY", "/workspace/ecc-jobs/rivendell_external_v3/SUMMARY.json")
os.environ.setdefault("EXTERNAL_WORK", "/workspace/ecc-jobs/rivendell_external_v3/work")
os.environ.setdefault("EXTERNAL_CACHE", "/workspace/ecc-jobs/rivendell_external_v3/packages")
os.environ.setdefault("EXTERNAL_FETCH_INDEX", "/workspace/ecc-jobs/rivendell_external_v3/FETCH_INDEX.json")

# Point the v1 loader at v3 frozen files by a temporary bind of names? We'll
# call a local main that reads v3 paths instead of editing bench_external.py.


def _must_hashed():
    for name in ("manifest_v3.json", "labels_v3.json", "manifest_v3.sha256", "labels_v3.sha256"):
        if not (HERE / name).is_file():
            raise SystemExit("refusing to score: missing %s (freeze first)" % name)
    man_sha = (HERE / "manifest_v3.sha256").read_text().split()[0]
    lab_sha = (HERE / "labels_v3.sha256").read_text().split()[0]
    import hashlib
    def h(p):
        return hashlib.sha256((HERE / p).read_bytes()).hexdigest()
    if h("manifest_v3.json") != man_sha or h("labels_v3.json") != lab_sha:
        raise SystemExit("refusing to score: v3 hash mismatch")
    return man_sha, lab_sha


def main():
    man_sha, lab_sha = _must_hashed()
    # Monkeypatch only the file locations used by B.main, by writing through
    # the same functions with a thin wrapper of B.main's body.
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ["EXTERNAL_RESULTS"])
    man = json.loads((HERE / "manifest_v3.json").read_text())
    labels = json.loads((HERE / "labels_v3.json").read_text())
    packages = {p["id"]: p for p in man["packages"]}
    os.environ.setdefault("VERIFY_PYTHON", "/workspace/repro/pyenv/bin/python")
    os.environ.setdefault("VERIFY_R_PREFIX", "/workspace/repro/renv")
    done = B.load_done(out)
    nat_done = B.native_done_ids(done)
    print("v3 labels", lab_sha, "done", len(nat_done), flush=True)
    # Build a fetch index so B.fetch_row finds v3 payloads. Merge v1 cache paths.
    idx_path = Path(os.environ["EXTERNAL_FETCH_INDEX"])
    if not idx_path.exists():
        # synthesise from census + v1 index
        v1 = Path("/workspace/ecc-jobs/rivendell_external/FETCH_INDEX.json")
        v1p = (json.loads(v1.read_text()).get("packages") or {}) if v1.exists() else {}
        pkgs = {}
        for p in man["packages"]:
            pid = p["id"]
            url = p.get("v3_url") or p.get("authors_package_url")
            rec = dict(v1p.get(pid) or {})
            if p.get("v3_url") and Path(str((p.get("v3_census") or {}))).exists():
                pass
            # prefer existing downloaded path
            path = rec.get("path")
            if not path or not Path(str(path)).exists():
                alt = Path("/workspace/ecc-jobs/rivendell_external_v3/packages") / pid
                # find a payload
                if alt.exists():
                    files = list(alt.rglob("*"))
                    files = [f for f in files if f.is_file()]
                    path = str(files[0]) if files else rec.get("path")
            pkgs[pid] = {
                "id": pid,
                "url": url,
                "status": "downloaded" if path and Path(str(path)).exists() else rec.get("status") or "not_fetched",
                "path": path,
                "source": rec.get("source") or "v3",
            }
        idx_path.parent.mkdir(parents=True, exist_ok=True)
        idx_path.write_text(json.dumps({"packages": pkgs, "manifest_sha256": man_sha, "labels_sha256": lab_sha}, indent=2) + "\n")
    B.WORKDIR.mkdir(parents=True, exist_ok=True)
    todo = [x for x in labels["labels"]
            if x["id"] not in nat_done and x["package_id"] not in nat_done]
    for i, lab_row in enumerate(todo, 1):
        if Path("/workspace/ecc-jobs/rivendell_external_v3/STOP").exists():
            print("STOP", flush=True)
            break
        print("[%d/%d] %s %s" % (i, len(todo), lab_row["package_id"], lab_row["verdict"]), flush=True)
        try:
            row = B.score_one(lab_row, packages, man_sha, lab_sha)
        except Exception as e:
            row = {"id": lab_row["id"], "package_id": lab_row["package_id"],
                   "verdict": lab_row["verdict"], "labels_sha256": lab_sha,
                   "manifest_sha256": man_sha, "run_kind": "native",
                   "flagged": False, "not_runnable": True,
                   "not_runnable_reason": "scorer_error:%s:%s" % (type(e).__name__, e)}
        B.append_row(out, row)
        print("  flagged=%s not_runnable=%s reason=%s" % (
            row.get("flagged"), row.get("not_runnable"),
            row.get("not_runnable_reason") or row.get("flag_reason")), flush=True)
    rows = list(B.load_done(out).values())
    summary = B.summarise(rows, lab_sha, man_sha)
    summary["runner"] = "external_v3"
    summary["status"] = "complete" if len(rows) >= len(labels["labels"]) else "partial"
    summary["n_labels"] = len(labels["labels"])
    Path(os.environ["EXTERNAL_SUMMARY"]).write_text(json.dumps(summary, indent=2) + "\n")
    print("SUMMARY", json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
