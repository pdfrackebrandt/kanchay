"""Scores externally produced Lean statements with our frozen formal-v2 gate and prover budget: the statement is used as given
(no retries), then the v2 order runs unchanged (vacuity checks, back-translation and two independent judges, proof probe or full
proof and disproof budget, kernel axiom check). Usage: score_lean.py STATEMENTS.json SET.json [SET.json ...] OUT_DIR"""
import json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import formalize_v2 as V2
import formalize as F
import lean_repl

EXTERNAL = {}


def external_state(repl, c, log):
    code = EXTERNAL.get((c["_arxiv"], c["label"]))
    if not code:
        return {"ok": False, "why": "no external statement"}
    m = F.CODE.search(code)
    pre, head, name = F.split_statement(m.group(1) if m else code)
    if not head:
        return {"ok": False, "why": "external output has no single theorem"}
    body = (pre or "") + "\n" + head.replace(":= by", "")
    if lean_repl.rejected(body):
        return {"ok": False, "why": "external statement uses a rejected construct"}
    if V2.PLACEHOLDER.search(body):
        return {"ok": False, "why": "external statement uses a placeholder"}
    ok, err = repl.elaborates((pre + "\n\n" if pre else "") + head)
    if not ok:
        return {"ok": False, "why": "statement did not elaborate: " + err[:300]}
    return {"ok": True, "preamble": pre, "head": head, "name": name, "attempts": 1, "model": "external"}


_run = V2.run_claim


def run_claim(repl, paper, c, raw):
    return _run(repl, paper, {**c, "_arxiv": paper["arxiv"]}, raw)


def main(stmts, sets, out_dir):
    for r in json.load(open(stmts)):
        EXTERNAL[(r["arxiv"], r["label"])] = r["formal_statement"]
    F.VERSION = "external-scored-by-formal-v2"
    F.state = external_state
    F.run_claim = run_claim
    papers = []
    for s in sets:
        papers += json.load(open(s))["papers"]
    tmp = os.path.join(out_dir, "_set.json")
    os.makedirs(out_dir, exist_ok=True)
    json.dump({"papers": papers}, open(tmp, "w"))
    F.main(tmp, out_dir, [])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:-1], sys.argv[-1])
