"""Kanchay v5 repair arm driver (Component B). For one package whose deterministic v4i5b run (DET_DIR/<id>.code_check.json)
has failed runs: up to ROUNDS planning+rerun rounds, actions accumulate, 90 min extra wall cap; stops at the first round with no
failed run. The planner sees file names + README of a read-only view of the package and the error tails of the latest run;
never shipped output contents, paper text or targets. Final round result is copied to REP_DIR/<id>.json and .code_check.json.
Usage: driver_v5.py MANIFEST DET_DIR REP_DIR ID"""
import glob, json, os, shutil, subprocess, sys, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v4i3"))
import repair_v5 as R  # noqa: E402
import x2 as X2  # noqa: E402

M, DET, REP, RID = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
m = json.load(open(M)); data = os.path.join(m["data_dir"], RID, "pkg")
VIEW = os.path.join("/workspace/repro/infra_v5/view", RID)
LOGF = os.path.join(REP, "%s.repair_calls.jsonl" % RID)
os.makedirs(REP, exist_ok=True)


def failed(cc):
    return [r for r in cc.get("runs") or [] if r.get("rc") != 0 or (r.get("error_cells") or 0) > 0]


def view():
    shutil.rmtree(VIEW, ignore_errors=True); os.makedirs(VIEW)
    for f in sorted(os.listdir(data)):
        p = os.path.join(data, f)
        if f.lower().endswith(".zip"):
            try:
                zipfile.ZipFile(p).extractall(VIEW)
            except Exception:
                pass
        else:
            shutil.copy(p, VIEW)
    return VIEW


cc0 = json.load(open(os.path.join(DET, RID + ".code_check.json")))
summary = {"id": RID, "det_verdict": cc0.get("verdict"), "rounds": []}
if not failed(cc0) or cc0.get("verdict") == "rejected":
    summary["skipped"] = "no failed run in deterministic arm"
    shutil.copy(os.path.join(DET, RID + ".json"), os.path.join(REP, RID + ".json"))
    shutil.copy(os.path.join(DET, RID + ".code_check.json"), os.path.join(REP, RID + ".code_check.json"))
    json.dump(summary, open(os.path.join(REP, RID + ".repair_summary.json"), "w"), indent=1); sys.exit(0)
root = view()
try:
    date = X2.deposit_date(RID)
except Exception:
    date = "unknown"
acts, cc_path, t0, failed_inst, tried = [], os.path.join(DET, RID + ".code_check.json"), time.time(), [], []
for k in range(1, R.ROUNDS + 1):
    if time.time() - t0 > R.EXTRA_WALL_S:
        summary["stopped"] = "wall cap"; break
    p = R.plan_rounds(cc_path, root, date, LOGF, failed_inst, tried)
    new = [a for a in (p or {}).get("accepted", []) if a not in acts]
    for a in new:  # a later run_plan replaces an earlier one
        if a["type"] == "run_plan":
            acts = [x for x in acts if x["type"] != "run_plan"]
    summary["rounds"].append({"round": k, "plan": p, "new_actions": new})
    if not new:
        summary["stopped"] = "no new valid action"; break
    acts += new
    ov = os.path.join(REP, "%s.overlay_r%d.json" % (RID, k)); json.dump({"id": int(RID), "actions": acts, "view": root}, open(ov, "w"), indent=1)
    od = os.path.join(REP, "r%d" % k)
    env = dict(os.environ, V5_OVERLAY=ov, CODE_EVAL_WORK=os.path.join("/workspace/repro/infra_v5/work_rep", RID))
    subprocess.run([sys.executable, os.path.join(HERE, "code_eval_v5.py"), "run", M, od, RID], env=env)
    cc_path = os.path.join(od, RID + ".code_check.json")
    if not os.path.exists(cc_path):
        summary["stopped"] = "runner error"; break
    cc = json.load(open(cc_path))
    bad = [x for x in (cc.get("repair_v5") or {}).get("installers", []) if x.get("rc") not in (0, None)]
    failed_inst += [{"cmd": x["cmd"][-300:], "rc": x["rc"], "tail": (x.get("tail") or "")[-300:]} for x in bad]  # F2
    badkeys = {R._key(x["action"]) for x in bad if x.get("action")}
    tried += [x["action"] for x in bad if x.get("action") and R._key(x["action"]) not in {R._key(t) for t in tried}]  # G2
    acts = [a for a in acts if R._key(a) not in badkeys]  # failed installs are not re-run in later rounds
    summary["rounds"][-1].update(failed_installs=[x["cmd"][-120:] for x in bad], verdict=cc.get("verdict"), failed_runs=len(failed(cc)), runs=len(cc.get("runs") or []))
    if not failed(cc):
        break
last = [r for r in summary["rounds"] if "verdict" in r]
src = os.path.join(REP, "r%d" % last[-1]["round"]) if last else DET
for ext in (".json", ".code_check.json", ".regen_tokens.json"):
    if os.path.exists(os.path.join(src, RID + ext)):
        shutil.copy(os.path.join(src, RID + ext), os.path.join(REP, RID + ext))
summary["final_from"] = src; summary["seconds"] = round(time.time() - t0)
json.dump(summary, open(os.path.join(REP, RID + ".repair_summary.json"), "w"), indent=1, default=str)
shutil.rmtree(VIEW, ignore_errors=True)
print(RID, "repair rounds", len(summary["rounds"]), "final", last[-1]["verdict"] if last else summary["det_verdict"], flush=True)
