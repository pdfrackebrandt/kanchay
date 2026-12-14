#!/usr/bin/env python3
"""Score arm C once: freeze answers (sha256 manifest), decrypt the public test ground truth to a private temp file, run the unchanged
v5 scorer on arm C answers and on the agent's own answers (ablation C-direct), recompute without audit-flagged capsules, delete the temp file.
Usage: score_arm_c.py ANSWERS_DIR OUT_JSON"""
import hashlib, json, math, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); V5 = os.path.join(os.path.dirname(HERE), "v5")
ans, outp = sys.argv[1], sys.argv[2]
GPG = "/workspace/corebench_work/core_test.json.gpg"
blind = json.load(open("/workspace/corebench_work/blind_test.json")); ids = [t["capsule_id"] for t in blind]
man = {}
for c in ids:
    p = os.path.join(ans, c, "report.json")
    man[c] = hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
manifest = {"n": len(ids), "missing": [c for c in ids if man[c] is None], "files": man,
            "sha256_of_hashes": hashlib.sha256("".join("%s%s" % (c, man[c]) for c in ids).encode()).hexdigest()}
json.dump(manifest, open(os.path.join(ans, "..", "C_answers_frozen_manifest.json"), "w"), indent=1)
direct = os.path.join(os.path.dirname(os.path.abspath(ans)), "C_direct"); shutil.rmtree(direct, ignore_errors=True)
flags = {}
for c in ids:
    os.makedirs(os.path.join(direct, c), exist_ok=True)
    try: m = json.load(open(os.path.join(ans, c, "meta.json")))
    except Exception: m = {}
    own = (m.get("agent") or {}).get("own_answers") or {}
    json.dump({k: v for k, v in own.items() if v is not None} if isinstance(own, dict) else {}, open(os.path.join(direct, c, "report.json"), "w"))
    flags[c] = {"flagged": bool((m.get("audit") or {}).get("flagged")), "status": m.get("status"), "agent_cost_usd": (m.get("agent") or {}).get("agent_cost_usd"),
                "wall_s": m.get("wall_s"), "audit": m.get("audit")}
fd, gt = tempfile.mkstemp(suffix=".json", dir="/workspace/corebench_work"); os.close(fd); os.chmod(gt, 0o600)
res = {}
try:
    subprocess.run(["gpg", "--batch", "--yes", "--pinentry-mode", "loopback", "--passphrase", "reproducibility", "--output", gt, "--decrypt", GPG],
                   check=True, capture_output=True)
    for name, d in (("C", ans), ("C_direct", direct)):
        o = os.path.join(os.path.dirname(os.path.abspath(outp)), "score_%s.json" % name)
        subprocess.run([sys.executable, os.path.join(V5, "score_corebench.py"), gt, d, o], check=True, capture_output=True)
        res[name] = json.load(open(o))
finally:
    os.remove(gt)
def wilson(k, n, z=1.96):
    if n == 0: return [0, 0]
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 4), round((c + h) / d, 4)]
C = res["C"]; tasks = C["tasks"]
unflag = [c for c in ids if not flags[c]["flagged"]]
summary = {"arm": "C", "frozen_set_sha256": json.load(open(os.path.join(HERE, "FROZEN_ARM_C_HASHES.json")))["set_sha256"],
           "answers_sha256_of_hashes": manifest["sha256_of_hashes"],
           "tasks_correct": C["n_correct"], "tasks": C["n_tasks"], "accuracy": C["accuracy"], "wilson95": wilson(C["n_correct"], C["n_tasks"]),
           "nongpu": [C.get("nongpu_correct"), C.get("n_nongpu")],
           "questions": [sum(v["correct_written"] + v["correct_vision"] for v in tasks.values()), sum(v["total_written"] + v["total_vision"] for v in tasks.values())],
           "text_q": [sum(v["correct_written"] for v in tasks.values()), sum(v["total_written"] for v in tasks.values())],
           "figure_q": [sum(v["correct_vision"] for v in tasks.values()), sum(v["total_vision"] for v in tasks.values())],
           "flagged_capsules": [c for c in ids if flags[c]["flagged"]],
           "tasks_correct_excluding_flagged": sum(1 for c in unflag if tasks.get(c, {}).get("task_correct")), "n_unflagged": len(unflag),
           "C_direct_tasks_correct": res["C_direct"]["n_correct"],
           "agent_cost_usd_total": round(sum(flags[c]["agent_cost_usd"] or 0 for c in ids), 2),
           "errors": [c for c in ids if str(flags[c]["status"] or "").startswith(("error", "budget", "not run"))]}
json.dump({"summary": summary, "per_task": tasks, "per_task_direct": res["C_direct"]["tasks"], "meta": flags}, open(outp, "w"), indent=1)
print(json.dumps(summary, indent=1))
