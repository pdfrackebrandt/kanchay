"""Freeze a new held-out batch before it is scored: membership, input hashes and file hashes of the set files.
Usage: freeze_sets.py BATCH_NAME LEAN_SET.json CODE_SELECTION.json CODE_MANIFEST.json OUT.json"""
import hashlib, json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from freeze import claims_hash, sha


def main(name, lean, csel, cman, out):
    L, CM = json.load(open(lean)), json.load(open(cman))
    m = {"batch": name,
         "lean": {"heldout": [{"arxiv": p["arxiv"], "source_sha256": p["source_sha256"], "n_claims": len(p["claims"])} for p in L["papers"]],
                  "heldout_claims_sha256": claims_hash(L["papers"]), "heldout_n_claims": sum(len(p["claims"]) for p in L["papers"])},
         "code": {"selection_rule": json.load(open(csel))["rule"],
                  "heldout": [{"zenodo": r["id"], "files": r["files"], "paper_pdf_sha256": r["paper"].get("sha256")} for r in CM["records"]]},
         "set_files": {os.path.basename(p): sha(p) for p in (lean, csel, cman)}}
    json.dump(m, open(out, "w"), indent=1)
    print(len(m["lean"]["heldout"]), m["lean"]["heldout_n_claims"], len(m["code"]["heldout"]))


if __name__ == "__main__":
    main(*sys.argv[1:6])
