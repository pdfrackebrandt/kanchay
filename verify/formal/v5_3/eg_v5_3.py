"""EG review of PLAN_V5_3.md + v5.3 code by Qwen 3.8 27B and Claude Sonnet (zero context). Writes lean_eval/eg/rv5_3_*.txt."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import repair_v5_3 as R
src = "\n\n".join("=== %s ===\n%s" % (f, open(os.path.join(HERE, f)).read()) for f in ("PLAN_V5_3.md", "fixes_v5_3.py", "code_eval_v5_3.py", "repair_v5_3.py", "driver_v5_3.py"))
P = ("You are a fresh, zero-context reviewer of a change to a blinded automated research-code replication pipeline. "
     "1) Restate the plan in 5 lines. 2) Attack it: blinding leaks (could the repair model see expected numbers?), ways the "
     "fixes could inflate results or break the deterministic arm, safety (zip handling, deleting package files, budget/ledger, "
     "API key exposure), bugs in the code. 3) End with exactly one line 'VERDICT: GO', 'VERDICT: GO WITH CONDITIONS' or "
     "'VERDICT: NO-GO' followed by numbered conditions.\n\n" + src)
os.makedirs("/workspace/lean_eval/eg", exist_ok=True)
which = sys.argv[1]
if which == "qwen":
    out, _ = R.models.call("repair", P, "/workspace/lean_eval/eg/rv5_3_calls.jsonl")
else:
    R.PKG_CAP_USD = 1.0
    R.CLAUDE = "claude-sonnet-5-5"; out = R.claude(P, "eg-v5_3", max_tokens=12000)
open("/workspace/lean_eval/eg/rv5_3_%s.txt" % which, "w").write(out or "")
print(which, "done", len(out or ""))
