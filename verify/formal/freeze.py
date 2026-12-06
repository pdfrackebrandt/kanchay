"""Write the frozen held-out manifest: set membership with input hashes, and pipeline file hashes.
Usage: freeze.py VERSION LEAN_HELDOUT.json LEAN_DEV.json CODE_SELECTION.json CODE_HELDOUT_MANIFEST.json CODE_DEV_MANIFEST.json OUT.json"""
import hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
VERIFY = os.path.dirname(HERE)
PIPELINE = ["formal/formalize.py", "formal/lean_repl.py", "formal/models.py", "formal/tex_claims.py", "formal/select_papers.py",
            "formal/code_eval.py", "formal/judge_calib.py", "formal/summarize.py", "formal/freeze.py",
            "math_check.py", "code_check.py", "sandbox.py", "llm.py", "pkg_install.py", "metamorphic.py", "known_truth.py", "numdiff.py", "nbdiff.py"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def claims_hash(papers):
    return hashlib.sha256(json.dumps([[p["arxiv"], [c["statement"] for c in p["claims"]]] for p in papers], ensure_ascii=False).encode()).hexdigest()


def main(version, lh, ld, csel, cmh, cmd, out):
    L, D = json.load(open(lh)), json.load(open(ld))
    CH, CD = json.load(open(cmh)), json.load(open(cmd))
    lean_proj = os.environ.get("VERIFY_LEAN_PROJECT", "/work/repro/leanv")
    repl = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.environ.get("VERIFY_LEAN_REPL", "/work/lean_eval/repl/.lake/build/bin/repl")))))
    def git_rev(d):
        try:
            return subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        except Exception:
            return None
    m = {
        "version": version,
        "lean": {"heldout": [{"arxiv": p["arxiv"], "source_sha256": p["source_sha256"], "n_claims": len(p["claims"])} for p in L["papers"]],
                 "heldout_claims_sha256": claims_hash(L["papers"]), "heldout_n_claims": sum(len(p["claims"]) for p in L["papers"]),
                 "dev": [{"arxiv": p["arxiv"], "source_sha256": p["source_sha256"], "n_claims": len(p["claims"])} for p in D["papers"]],
                 "dev_claims_sha256": claims_hash(D["papers"]),
                 "toolchain": open(os.path.join(lean_proj, "lean-toolchain")).read().strip(),
                 "mathlib_rev": json.load(open(os.path.join(lean_proj, "lake-manifest.json")))["packages"][[x["name"] for x in json.load(open(os.path.join(lean_proj, "lake-manifest.json")))["packages"]].index("mathlib")]["rev"],
                 "repl_rev": git_rev(repl)},
        "code": {"selection_rule": json.load(open(csel))["rule"],
                 "heldout": [{"zenodo": r["id"], "files": r["files"], "paper_pdf_sha256": r["paper"].get("sha256"), "paper_url": r["paper"].get("pdf_url")} for r in CH["records"]],
                 "dev": [{"zenodo": r["id"], "files": r["files"]} for r in CD["records"]]},
        "pipeline_sha256": {f: sha(os.path.join(VERIFY, f)) for f in PIPELINE if os.path.exists(os.path.join(VERIFY, f))},
    }
    json.dump(m, open(out, "w"), indent=1, ensure_ascii=False)
    print("lean heldout", len(m["lean"]["heldout"]), m["lean"]["heldout_n_claims"], "code heldout", len(m["code"]["heldout"]))


if __name__ == "__main__":
    main(*sys.argv[1:8])
