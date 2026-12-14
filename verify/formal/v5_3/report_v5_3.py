"""v5.3 b6c report: three columns per paper (v5.2 det, v5.3 det, v5.3 rep), paper-table label per arm (v5/paper_table_v5.py rules),
blinding canary scan over every repair prompt, rounds / escalations / Claude spend. Read-only.
Usage: report_v5_3.py [RUN_DIR=/workspace/lean_eval/runs/b6c_v53] [V52_DIR=/workspace/lean_eval/runs/b6c_v52]"""
import glob, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(F, "v5")); sys.path.insert(0, HERE); sys.path.insert(0, F); sys.path.insert(0, os.path.dirname(F))
import paper_table_v5 as A  # noqa: E402
import fixes_v5_3 as X  # noqa: E402
O = sys.argv[1] if len(sys.argv) > 1 else "/workspace/lean_eval/runs/b6c_v53"
O2 = sys.argv[2] if len(sys.argv) > 2 else "/workspace/lean_eval/runs/b6c_v52"
T = json.load(open(os.path.join(F, "v5", "TARGETS_B6C.json")))


def load(d, i):
    p = os.path.join(d, i + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


def paper(d, i):
    tok = os.path.join(d, i + ".regen_tokens.json")
    if not os.path.exists(tok) or i not in T:
        return "no-tokens"
    j = load(d, i) or {}
    cp = os.path.join(d, i + ".code_check.json")
    cc = json.load(open(cp)) if os.path.exists(cp) else {}
    failed = len([r for r in cc.get("runs") or [] if r.get("rc") != 0 or (r.get("error_cells") or 0) > 0])
    with tempfile.NamedTemporaryFile("w", suffix="_%s.json" % i, delete=False) as f:
        json.dump(T[i], f)
    m = A.score(f.name, tok, failed, (j.get("evidence") or {}).get("numbers_compared_to_shipped", 0)); os.unlink(f.name)
    return m["label"]


print("%-10s %-14s %-26s %-26s %s" % ("id", "v5.2 det", "v5.3 det (outcome/paper)", "v5.3 rep (outcome/paper)", "rounds/escalations/claude_usd"))
cnt = {"v5.2 det": {}, "v5.3 det": {}, "v5.3 rep": {}}
for i in sorted(T, key=int):
    a, b, c = load(O2 + "/det", i), load(O + "/det", i), load(O + "/rep", i)
    sp = os.path.join(O, "rep", i + ".repair_summary.json")
    s = json.load(open(sp)) if os.path.exists(sp) else {}
    cell = lambda j, d: ("%s/%s" % (j["outcome"], paper(d, i)) if j else "-")
    for k, j in (("v5.2 det", a), ("v5.3 det", b), ("v5.3 rep", c)):
        o = j["outcome"] if j else "-"; cnt[k][o] = cnt[k].get(o, 0) + 1
    print("%-10s %-14s %-26s %-26s %s" % (i, (a or {}).get("outcome", "-"), cell(b, O + "/det"), cell(c, O + "/rep"),
          "%d/%s/%s" % (len(s.get("rounds", [])), s.get("escalations", "-"), s.get("claude_usd", "-")) if s else "-"))
for k in cnt:
    print(k, cnt[k])
viol = 0
for f in glob.glob(O + "/rep/*.repair_calls.jsonl"):
    i = os.path.basename(f).split(".")[0]
    mask = X.target_masker(T.get(i, {}).get("targets", []))
    for l in open(f):
        d = json.loads(l)
        if d.get("prompt") and mask(d["prompt"])[1]:
            viol += 1
print("canary violations (target number in a logged repair prompt):", viol)
