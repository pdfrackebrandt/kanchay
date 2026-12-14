"""Kanchay v5.3 repair arm driver (R4, PLAN_V5_3.md). Like v5/driver_v5.py, plus: packages with NO run (no entry point)
are eligible; up to 6 rounds; Qwen 3.8 27B first, Claude Sonnet when Qwen gives no new valid action, when the first error
repeats, or from round 4; the view unpacks nested package zips (R2); reruns use code_eval_v5_3.py with explicit --targets.
Usage: driver_v5_3.py MANIFEST DET_DIR REP_DIR ID --targets TARGETS.json|none"""
import json, os, shutil, subprocess, sys, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v4i3")); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import repair_v5_3 as R  # noqa: E402
import fixes_v5_3 as F  # noqa: E402
import x2 as X2  # noqa: E402
import code_check  # noqa: E402

A = sys.argv[1:]
if "--targets" not in A:
    sys.exit("v5.3: --targets PATH|none is required")
i = A.index("--targets"); TG = A[i + 1]; del A[i:i + 2]
M, DET, REP, RID = A
m = json.load(open(M)); data = os.path.join(m["data_dir"], RID, "pkg")
VIEW = os.path.join("/workspace/repro/infra_v5/view53", RID)
LOGF = os.path.join(REP, "%s.repair_calls.jsonl" % RID)
VIEWLOG = []
os.makedirs(REP, exist_ok=True)


def failed(cc):
    return [r for r in cc.get("runs") or [] if r.get("rc") != 0 or (r.get("error_cells") or 0) > 0]


def view():
    return F.build_view(data, VIEW, code_check.safe_zip, VIEWLOG)


cc0 = json.load(open(os.path.join(DET, RID + ".code_check.json")))
summary = {"id": RID, "version": "v5.3", "det_verdict": cc0.get("verdict"), "rounds": []}
eligible = bool(failed(cc0)) or (not cc0.get("runs") and cc0.get("verdict") in ("not-runnable",))
if not eligible or cc0.get("verdict") == "rejected":
    summary["skipped"] = "no failed run in deterministic arm"
    for ext in (".json", ".code_check.json", ".regen_tokens.json"):
        if os.path.exists(os.path.join(DET, RID + ext)):
            shutil.copy(os.path.join(DET, RID + ext), os.path.join(REP, RID + ext))
    json.dump(summary, open(os.path.join(REP, RID + ".repair_summary.json"), "w"), indent=1); sys.exit(0)
root = view()
R.CANARY["mask"] = F.target_masker(F.load_targets(TG, RID))
try:
    date = X2.deposit_date(RID)
except Exception:
    date = "unknown"
acts, cc_path, t0, failed_inst, tried = [], os.path.join(DET, RID + ".code_check.json"), time.time(), [], []
prev_sig, sig = None, R.signature(cc0)
for k in range(1, R.ROUNDS + 1):
    if time.time() - t0 > R.EXTRA_WALL_S:
        summary["stopped"] = "wall cap"; break
    use = "claude" if (k >= 4 or (prev_sig is not None and sig == prev_sig)) else "pantera"
    try:
        p = R.plan_rounds(cc_path, root, date, LOGF, use, failed_inst, tried, task=RID)
        new = [a for a in (p or {}).get("accepted", []) if a not in acts]
        if not new and use == "pantera":  # escalate within the round
            use = "claude"
            p = R.plan_rounds(cc_path, root, date, LOGF, use, failed_inst, tried, task=RID)
            new = [a for a in (p or {}).get("accepted", []) if a not in acts]
    except R.BudgetStop as e:
        summary["stopped"] = "budget: %s" % e; break
    for a in new:
        if a["type"] == "run_plan":
            acts = [x for x in acts if x["type"] != "run_plan"]
    summary["rounds"].append({"round": k, "use": use, "plan": p, "new_actions": new})
    if not new:
        summary["stopped"] = "no new valid action"; break
    acts += new
    ov = os.path.join(REP, "%s.overlay_r%d.json" % (RID, k)); json.dump({"id": int(RID), "actions": acts, "view": root}, open(ov, "w"), indent=1)
    od = os.path.join(REP, "r%d" % k)
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # EG v5.3 condition 1
    env.update(V5_OVERLAY=ov, CODE_EVAL_WORK=os.path.join("/workspace/repro/infra_v5/work_rep53", RID))
    try:  # EG v5.3 condition 9: rerun timeout
        subprocess.run([sys.executable, os.path.join(HERE, "code_eval_v5_3.py"), "run", M, od, "--targets", TG, RID], env=env, timeout=14400)
    except subprocess.TimeoutExpired:
        summary["stopped"] = "rerun timeout"; break
    cc_path = os.path.join(od, RID + ".code_check.json")
    if not os.path.exists(cc_path):
        summary["stopped"] = "runner error"; break
    cc = json.load(open(cc_path))
    bad = [x for x in (cc.get("repair_v5") or {}).get("installers", []) if x.get("rc") not in (0, None)]
    failed_inst += [{"cmd": x["cmd"][-300:], "rc": x["rc"], "tail": (x.get("tail") or "")[-300:]} for x in bad]
    badkeys = {R.R5._key(x["action"]) for x in bad if x.get("action")}
    tried += [x["action"] for x in bad if x.get("action") and R.R5._key(x["action"]) not in {R.R5._key(t) for t in tried}]
    acts = [a for a in acts if R.R5._key(a) not in badkeys]
    prev_sig, sig = sig, R.signature(cc)
    summary["rounds"][-1].update(failed_installs=[x["cmd"][-120:] for x in bad], verdict=cc.get("verdict"), failed_runs=len(failed(cc)), runs=len(cc.get("runs") or []))
    if cc.get("runs") and not failed(cc):
        break
last = [r for r in summary["rounds"] if "verdict" in r]
src = os.path.join(REP, "r%d" % last[-1]["round"]) if last else DET
for ext in (".json", ".code_check.json", ".regen_tokens.json"):
    if os.path.exists(os.path.join(src, RID + ext)):
        shutil.copy(os.path.join(src, RID + ext), os.path.join(REP, RID + ext))
summary.update(canary_masked=R.CANARY["masked"], view_log=VIEWLOG, escalations=sum(1 for r_ in summary["rounds"] if r_.get("use") == "claude"), final_from=src, seconds=round(time.time() - t0), claude_usd=round(R.SPENT["usd"], 4))
json.dump(summary, open(os.path.join(REP, RID + ".repair_summary.json"), "w"), indent=1, default=str)
shutil.rmtree(VIEW, ignore_errors=True)
print(RID, "v5.3 repair rounds", len(summary["rounds"]), "final", last[-1]["verdict"] if last else summary["det_verdict"], "claude_usd", summary["claude_usd"], flush=True)
