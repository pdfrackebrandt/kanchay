import json, glob, os, sys, math
R = "/work/lean_eval/runs"
G = "/work/lean_eval/h2h/gate_rerun"
ARMS = {"v2": ([R + "/dev_v2", R + "/dev2_v2"], ["v2_dev", "v2_dev2"]),
        "v3": ([R + "/dev_v3", R + "/dev2_v3_rerun", R + "/dev2_v3"], ["v3_dev", "v3_dev2_p0", "v3_dev2"]),
        "v4": ([R + "/dev2_v4"], ["v4_dev2"]),
        "DSR": (["/work/lean_eval/h2h/dsr_scored"], ["dsr"]),
        "v5": ([R + "/dev_v5", R + "/dev2_v5"], ["v5_dev_a", "v5_dev", "v5_dev2_a", "v5_dev2"]),
        "v5s": ([R + "/dev_v5s", R + "/dev2_v5s"], ["v5s_dev_a", "v5s_dev", "v5s_dev2_a", "v5s_dev2"]),
        "v7": ([R + "/dev_v7", R + "/dev2_v7"], ["v7_dev", "v7_dev2"])}
HAND = "/work/lean_eval/h2h/hand_audit.json"
def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(max(0, (c - h) / d), 3), round((c + h) / d, 3))
def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)
def load(dirs):
    out = {}
    for d in dirs:
        for f in sorted(glob.glob(d + "/2*.json")):
            for c in json.load(open(f))["claims"]:
                out.setdefault((c["arxiv"], c["label"]), c)
    return out
def rerun(names):
    out = {}
    for n in names:
        p = os.path.join(G, n + ".json")
        if os.path.exists(p):
            for r in json.load(open(p)):
                out.setdefault((r["arxiv"], r["label"]), r)
    return out
hand = json.load(open(HAND)) if os.path.exists(HAND) else {}
keys = set()
for f in ["/work/lean_eval/dev2_lean.json", "/work/kanchay/verify/formal/sets/lean_dev.json"]:
    for p in json.load(open(f))["papers"]:
        for c in p["claims"]: keys.add((p["arxiv"], c["label"]))
M = ["compiled", "nonvacuous", "both_judges", "audit_faithful_headline", "audit_faithful_rerun", "hand_faithful", "proved", "disproved",
     "false_verified"]
tab = {}
for a, (dirs, rr) in ARMS.items():
    d, g = load(dirs), rerun(rr)
    fl = {}
    for k in keys:
        if k not in d: continue
        c = d[k]; s = c.get("statement_step") or {}; fa = c.get("faithfulness") or {}
        bj = (fa.get("judge_bt") or {}).get("verdict") == "FAITHFUL" and (fa.get("judge_direct") or {}).get("verdict") == "FAITHFUL"
        head = c.get("outcome") in ("proved", "disproved", "could-not-prove")
        rr_ok = head or bool((g.get(k) or {}).get("faithful"))
        bj = bj or bool((g.get(k) or {}).get("judges_faithful"))
        hk = "%s|%s|%s" % (a, k[0], k[1])
        hf = rr_ok and hand.get(hk) == "faithful"
        fl[k] = {"compiled": bool(s.get("ok")), "nonvacuous": bool(s.get("ok")) and not c.get("vacuity"), "both_judges": bj,
                 "audit_faithful_headline": head, "audit_faithful_rerun": rr_ok, "hand_faithful": hf,
                 "proved": c.get("outcome") == "proved", "disproved": c.get("outcome") == "disproved",
                 "false_verified": c.get("outcome") in ("proved", "disproved") and hand.get(hk) == "unfaithful"}
    tab[a] = fl
    print("%-4s n=%2d " % (a, len(fl)) + " ".join("%s=%d" % (m, sum(v[m] for v in fl.values())) for m in M))
pend = [("%s|%s|%s" % (a, k[0], k[1])) for a in tab for k, v in tab[a].items() if v["audit_faithful_rerun"] and ("%s|%s|%s" % (a, k[0], k[1])) not in hand]
print("hand audit pending:", pend)
for w in ("v5", "v5s", "v7"):
    if w not in tab or not tab[w]: continue
    for a in ("v2", "v3", "v4", "DSR"):
        common = [k for k in keys if k in tab[a] and k in tab[w]]
        b = sum(tab[w][k]["hand_faithful"] and not tab[a][k]["hand_faithful"] for k in common)
        c = sum(tab[a][k]["hand_faithful"] and not tab[w][k]["hand_faithful"] for k in common)
        worse = [m for m in ("compiled", "nonvacuous", "audit_faithful_rerun", "proved", "disproved")
                 if sum(tab[w][k][m] for k in common) < sum(tab[a][k][m] for k in common)]
        print("%s vs %s: paired n=%d b=%d c=%d McNemar p=%.4f worse=%s" % (w, a, len(common), b, c, mcnemar(b, c), worse))
if tab.get("v7"):
    d = load(ARMS["v7"][0])
    rn = [c.get("rounds_needed") for c in d.values() if c.get("rounds_needed") is not None]
    used = sorted({(g.get("audit") or {}).get("model") for c in d.values() for g in (c.get("v7_rounds") or []) if (g.get("audit") or {}).get("model")})
    unav = sum(bool((c.get("faithfulness") or {}).get("gate_unavailable")) for c in d.values())
    print("v7 rounds needed per pass:", rn, "binding auditors used:", used, "gate-unavailable:", unav)
