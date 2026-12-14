#!/usr/bin/env python3
"""Official-equivalent CORE-Bench scorer (port of HAL hal/benchmarks/corebench.py evaluate_output + get_metrics).
Reads ground truth ONLY here, after all answers are frozen. Usage:
  score_corebench.py GT.json ANSWERS_DIR OUT.json     (ANSWERS_DIR/<capsule_id>/report.json; missing/invalid = wrong)
"""
import json, math, os, sys
import numpy as np
try:
    from scipy.stats import t as _t
    def tcrit(n): return float(_t.ppf(0.975, n - 1))
except Exception:  # scipy absent: only n=3 (all CORE-Bench tasks) is supported
    def tcrit(n):
        assert n == 3, "scipy needed for n != 3"
        return 4.302652729911275

def eval_one(gt, rep):
    g0 = gt[0]
    num = [k for k, v in g0.items() if isinstance(v, (int, float))]
    lst = [k for k, v in g0.items() if isinstance(v, list)]
    st = [k for k, v in g0.items() if isinstance(v, str)]
    fig = lambda k: "fig" in k
    tw = sum(1 for k in num + lst + st if not fig(k)); tv = sum(1 for k in num + lst + st if fig(k))
    cw = cv = 0
    try:
        for k in list(rep.keys()):
            try:
                if "%" in rep[k]: rep[k] = rep[k].replace("%", "")
                rep[k] = float(rep[k])
            except Exception:
                pass
        n = len(gt); tc = tcrit(n)
        pi = {}
        for k in num:
            vals = [r[k] for r in gt]; m = np.mean(vals); sd = np.std(vals, ddof=1)
            pi[k] = (m - tc * sd * math.sqrt(1 + 1 / n), m + tc * sd * math.sqrt(1 + 1 / n))
        try:
            for k in rep.keys():
                ok = False
                if k in num:
                    lo, hi = pi[k]; ok = lo <= rep[k] <= hi
                elif k in lst:
                    ok = rep[k] == g0[k]
                elif k in st:
                    ok = str(rep[k]).lower() == str(g0[k]).lower()
                if ok:
                    if fig(k): cv += 1
                    else: cw += 1
        except Exception:
            pass
    except Exception:
        pass
    return dict(correct_written=cw, correct_vision=cv, total_written=tw, total_vision=tv)

def main(gt_path, ans_dir, out_path):
    gt = json.load(open(gt_path)); res = {}
    for task in gt:
        cid = task["capsule_id"]; p = os.path.join(ans_dir, cid, "report.json")
        try:
            rep = json.load(open(p)); assert isinstance(rep, dict)
            r = eval_one(task["results"], rep)
        except Exception as e:
            g0 = task["results"][0]
            fig = lambda k: "fig" in k
            r = dict(correct_written=0, correct_vision=0,
                     total_written=sum(1 for k in g0 if not fig(k)), total_vision=sum(1 for k in g0 if fig(k)), error=str(e)[:80])
        r["task_correct"] = (r["correct_written"] == r["total_written"] and r["correct_vision"] == r["total_vision"]
                             and (r["total_written"] + r["total_vision"]) > 0)
        r["gpu"] = "gpu" in task; res[cid] = r
    n = len(res); ok = sum(v["task_correct"] for v in res.values())
    ng = [v for v in res.values() if not v["gpu"]]
    out = dict(n_tasks=n, n_correct=ok, accuracy=ok / n,
               n_nongpu=len(ng), nongpu_correct=sum(v["task_correct"] for v in ng),
               nongpu_accuracy=(sum(v["task_correct"] for v in ng) / len(ng)) if ng else None,
               written_task_acc=None, tasks=res)
    json.dump(out, open(out_path, "w"), indent=1)
    print(f"{ok}/{n} = {100*ok/n:.2f}% (non-GPU {out['nongpu_correct']}/{out['n_nongpu']})")

if __name__ == "__main__":
    main(*sys.argv[1:4])
