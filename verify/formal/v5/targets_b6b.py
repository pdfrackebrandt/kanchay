"""Freeze b6b paper-table targets (Component A) from the blind paper fetch, before any b6b run. Usage: targets_b6b.py"""
import glob, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import paper_table_v5 as A
P = "/workspace/lean_eval/code/papers_v4i2/b6b"
m = json.load(open(os.path.join(os.path.dirname(H), "sets", "code_heldout_b6b.json")))
out = {}
for r in m["records"]:
    rid = str(r["id"]); pdf = os.path.join(P, rid, "paper.pdf")
    if os.path.isfile(pdf):
        tg, how = A.table_targets(A.text_of(pdf))
        import hashlib
        out[rid] = {"paper_sha256": hashlib.sha256(open(pdf, "rb").read()).hexdigest(), "rule": how, "targets": tg}
json.dump(out, open(os.path.join(H, "TARGETS_B6B.json"), "w"), indent=0)
print(len(out), "of", len(m["records"]), "papers;", sum(len(v["targets"]) for v in out.values()), "targets;", sum(1 for v in out.values() if len(v["targets"]) >= 30), "with >= 30 targets")
