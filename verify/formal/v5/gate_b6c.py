"""b6c paper gate (v5.1, metadata only, before any package file is downloaded or opened): for each screen pass in screening order,
blind open-access paper fetch with the v4i2/paper_fetch.py candidate rules (title cleaned by code_eval.paper_title), then table
targets by v5/paper_table_v5.py; keep records with >= 10 targets. Writes GATED.jsonl (screen rows that pass, reason='pass'),
PAPERS_DIR/<id>/paper.pdf|paper.txt, and TARGETS_B6C.json. Stops after MAX_GATED gated records.
Usage: gate_b6c.py SCREEN.jsonl PAPERS_DIR GATED.jsonl TARGETS.json [MAX_GATED]"""
import hashlib, json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(H)
sys.path.insert(0, F); sys.path.insert(0, os.path.join(F, "v4i2")); sys.path.insert(0, H)
import code_eval, paper_fetch as PF, paper_table_v5 as A  # noqa: E402
scr, pdir, gated_p, tg_p = sys.argv[1:5]; MAXG = int(sys.argv[5]) if len(sys.argv) > 5 else 60
tg = json.load(open(tg_p)) if os.path.exists(tg_p) else {}
done = {json.loads(l)["id"] for l in open(gated_p)} if os.path.exists(gated_p) else set()
logp = gated_p + ".log"; seen = {json.loads(l)["id"] for l in open(logp)} if os.path.exists(logp) else set()
out, log = open(gated_p, "a"), open(logp, "a")
for line in open(scr):
    r = json.loads(line)
    if r.get("reason") != "pass" or r["id"] in seen:
        continue
    if len(done) >= MAXG:
        break
    rec = {"id": r["id"], "title": code_eval.paper_title(r["title"] or "")}
    got, src = None, None
    for s, t, u in PF.candidates(rec):
        try:
            b = PF.get(u, 120)
        except Exception:
            continue
        if b[:4] == b"%PDF":
            got, src = b, s + " " + u; break
    row = {"id": r["id"], "paper": bool(got), "source": src}
    if got:
        d = os.path.join(pdir, str(r["id"])); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "paper.pdf"), "wb").write(got)
        txt = A.text_of(os.path.join(d, "paper.pdf")); open(os.path.join(d, "paper.txt"), "w").write(txt)
        t, how = A.table_targets(txt)
        row.update(targets=len(t), rule=how)
        if len(t) >= 10:
            tg[str(r["id"])] = {"paper_sha256": hashlib.sha256(got).hexdigest(), "rule": how, "source": src, "targets": t}
            json.dump(tg, open(tg_p, "w"), indent=0)
            out.write(json.dumps(r) + "\n"); out.flush(); done.add(r["id"])
    log.write(json.dumps(row) + "\n"); log.flush()
    print(r["id"], row.get("targets"), "gated" if r["id"] in done else "", flush=True)
print("gated", len(done))
