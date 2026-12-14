#!/usr/bin/env python3
"""Elephant-Goldfish round 7: fresh zero-context reviewers (Qwen 3.8 27B, Claude Sonnet) restate, attack and give go/no-go on arm C
(PLAN_ARM_C.md + agent_corebench.py + paper_agent.py + train/dev summary). Claude calls go through run_corebench.claude (ledger, budget stop).
Usage: eg_arm_c.py DEV_SUMMARY.txt"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v5"))
import run_corebench as rc
rd = lambda f: open(os.path.join(HERE, f)).read()
P = """You are a fresh reviewer with no prior context. Below: a protocol for a new arm ("arm C") of a reproducibility tool on the public CORE-Bench Hard test set
and on published replication packages, the two new scripts, and a train/dev summary. The checker functions it imports (citation checker, figure double-read,
scorer) were frozen and reviewed earlier and are not shown.
1) RESTATE what arm C does in 3-5 lines. 2) ATTACK: the most serious concrete problems (ground-truth or shipped-output leakage, the agent fabricating values
that the checker would accept, sandbox/network holes, budget/ledger holes, parallel-lane collisions, split discipline, overclaiming in comparisons). Point to code.
3) VERDICT: GO, GO WITH CONDITIONS, or NO-GO, with numbered conditions.
Return JSON: {"restate": "...", "attacks": ["..."], "verdict": "...", "conditions": ["..."]}
=== PLAN_ARM_C.md ===
%s
=== agent_corebench.py ===
%s
=== paper_agent.py ===
%s
=== TRAIN/DEV SUMMARY ===
%s""" % (rd("PLAN_ARM_C.md"), rd("agent_corebench.py"), rd("paper_agent.py"), open(sys.argv[1]).read()[:6000])
TAG = os.environ.get("CB_EG_TAG", "c7")
log = "/workspace/corebench_work/eg_%s_calls.jsonl" % TAG
OUT = "/workspace/corebench_work/eg_%s.json" % TAG
out = json.load(open(OUT)) if os.path.exists(OUT) else {}
for m in ("pantera", rc.SONNET):
    k = "Qwen 3.8 27B" if m == "pantera" else m
    if isinstance(out.get(k), dict) and out[k].get("verdict"): continue
    r = rc.ask(m, P, "eg-" + TAG, "eg_review", log, 6000 if m == "pantera" else 16000)
    out[k] = rc.jparse(r) or {"raw": r[:6000]}
    json.dump(out, open(OUT, "w"), indent=1)
for k, v in out.items(): print(k, "|", v.get("verdict"), "|", json.dumps(v.get("conditions"))[:3000])
