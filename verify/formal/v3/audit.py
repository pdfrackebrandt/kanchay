"""Post-hoc audit of every statement a run judged faithful: a third model family that is not used in the gate or as critic
re-judges it against the claim and the retrieved definitions. Writes AUDIT.json in the run directory; it never changes outcomes.
Usage: audit.py SET.json RUN_DIR"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.environ.setdefault("FORMAL_REPAIR_ROUNDS", "0")
import formalize_v3 as V
import formalize as F
import models, defs

models.ROLES["auditor"] = [s for s in os.environ.get("FORMAL_AUDITOR", "openrouter:inclusionai/ling-3.2-flash:free").split(",") if s]
models.MAX_TOKENS["auditor"] = 8000


def main(set_path, run_dir):
    claims = {(p["arxiv"], c["label"]): c for p in json.load(open(set_path))["papers"] for c in p["claims"]}
    out = []
    for f in sorted(glob.glob(os.path.join(run_dir, "*.json"))):
        if f.endswith("AUDIT.json"):
            continue
        d = json.load(open(f))
        for r in d.get("claims", []):
            if not (r.get("faithfulness") or {}).get("faithful"):
                continue
            c = dict(claims[(r["arxiv"], r["label"])])
            c["defs"] = defs.excerpt(os.path.join(V.SRC_DIR, r["arxiv"]), c["statement"])
            st = r["statement_step"]
            code = F.strip_lean_comments((st.get("preamble") or "") + "\n\n" + st["head"])
            rep, model = models.call("auditor", V.judge_prompt(c, code, "direct"), os.path.join(run_dir, "audit.raw.jsonl"))
            v = F.parse_verdict(rep) or {"verdict": None}
            out.append({"arxiv": r["arxiv"], "label": r["label"], "outcome": r["outcome"], "auditor": model, "verdict": v.get("verdict"),
                        "problems": v.get("problems"), "hand_audit": None})
            print(r["arxiv"], r["label"], r["outcome"], v.get("verdict"), flush=True)
    json.dump(out, open(os.path.join(run_dir, "AUDIT.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
