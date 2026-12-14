#!/usr/bin/env python3
"""Elephant-Goldfish review of Phase D amendment A1 + run_corebench.py: fresh zero-context reviewers (Qwen 3.8 27B, Claude Haiku, Claude Sonnet).
Writes verdicts to /workspace/corebench_work/eg_a1.json. Claude calls go through run_corebench.claude (ledger + budget stop)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_corebench as rc
plan = open(os.path.join(rc.HERE, "PLAN_COREBENCH.md")).read()
code = open(os.path.join(rc.HERE, "run_corebench.py")).read()
smoke = open(sys.argv[1]).read() if len(sys.argv) > 1 else ""
P = """You are a fresh reviewer with no prior context. Below is a pre-registered benchmark protocol (CORE-Bench Hard run of a reproducibility tool), its amendments A1 (section 11) and A2 (section 12, answering an earlier review's 11 conditions), the runner code, and a 3-task train smoke-test summary.
1) RESTATE the amendment and what the runner does in 3-5 lines. 2) ATTACK: list the most serious concrete problems (leakage of ground truth or shipped outputs, citation-checker holes, budget/ledger holes, sandbox escapes, deviations from the official HAL Hard filter or metric, overclaiming). Point to code lines. 3) VERDICT: one of GO, GO WITH CONDITIONS, NO-GO, followed by numbered conditions.
Return JSON: {"restate": "...", "attacks": ["..."], "verdict": "...", "conditions": ["..."]}

=== PLAN ===
%s
=== run_corebench.py ===
%s
=== SMOKE SUMMARY ===
%s""" % (plan[-20000:], code, smoke[:6000])
TAG = os.environ.get("CB_EG_TAG", "a1")
log = "/workspace/corebench_work/eg_%s_calls.jsonl" % TAG
OUT = "/workspace/corebench_work/eg_%s.json" % TAG
out = json.load(open(OUT)) if os.path.exists(OUT) else {}
for m in (("pantera", rc.SONNET) if TAG != "a1" else ("pantera", "claude-haiku-5-5", rc.SONNET)):
    k = "Qwen 3.8 27B" if m == "pantera" else m
    if isinstance(out.get(k), dict) and out[k].get("verdict"): continue
    r = rc.ask(m, P, "eg-" + TAG, "eg_review", log, 4000 if m == "pantera" else 16000)
    out["Qwen 3.8 27B" if m == "pantera" else m] = rc.jparse(r) or {"raw": r[:4000]}
json.dump(out, open(OUT, "w"), indent=1)
for k, v in out.items(): print(k, "|", v.get("verdict"), "|", json.dumps(v.get("conditions"))[:1500])
