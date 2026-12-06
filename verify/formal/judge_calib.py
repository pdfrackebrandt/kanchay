"""Dev-only calibration of the faithfulness gate on planted unfaithful mutants. Usage: judge_calib.py DEV_PAPERS.json DEV_RESULTS_DIR OUT.json"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import formalize


def top_groups(binders):
    out, depth, start = [], 0, None
    for i, ch in enumerate(binders):
        if ch in "([{⦃":
            if depth == 0:
                start = i
            depth += 1
        elif ch in ")]}⦄":
            depth -= 1
            if depth == 0 and start is not None:
                out.append((start, i + 1))
    return out


def mutants(st):
    decl, binders, concl = formalize.split_conclusion(st["head"])
    if decl is None:
        return []
    out = [("negated-conclusion", dict(st, head="%s %s : ¬ (%s) := by" % (decl, binders, concl)))]
    flip = {"≤": "<", "<": "≤", "≥": ">", ">": "≥"}
    m = re.search(r"≤|≥|(?<![<>=-])<(?![=-])|(?<![<>=-])>(?![=])", concl)
    if m:
        out.append(("flipped-strictness", dict(st, head="%s %s : %s := by" % (decl, binders, concl[:m.start()] + flip[m.group(0)] + concl[m.end():]))))
    m = re.search(r"(?<![\w.])(\d+)(?![\w.])", concl)
    if m:
        out.append(("perturbed-constant", dict(st, head="%s %s : %s := by" % (decl, binders, concl[:m.start()] + str(int(m.group(1)) + 1) + concl[m.end():]))))
    depth = 0
    for i, ch in enumerate(concl):
        depth += 1 if ch in "([{" else -1 if ch in ")]}" else 0
        if ch == "∧" and depth == 0:
            out.append(("dropped-conjunct", dict(st, head="%s %s : %s := by" % (decl, binders, concl[:i].strip()))))
            break
    for a, b in reversed(top_groups(binders)):
        g = binders[a:b]
        if re.match(r"\(\s*h\w*\s*:", g):
            out.append(("dropped-hypothesis", dict(st, head="%s %s : %s := by" % (decl, (binders[:a] + binders[b:]).strip(), concl))))
            break
    return out


def main(papers_json, res_dir, out):
    claims = {(p["arxiv"], c["label"]): c for p in json.load(open(papers_json))["papers"] for c in p["claims"]}
    rows = []
    raw = out + ".raw.jsonl"
    for f in sorted(glob.glob(os.path.join(res_dir, "*.json"))):
        if f.endswith(".raw.jsonl"):
            continue
        for r in json.load(open(f))["claims"]:
            st = r.get("statement_step") or {}
            if not st.get("ok"):
                continue
            c = claims[(r["arxiv"], r["label"])]
            for kind, m in mutants(st):
                fa = formalize.faithfulness(c, m, raw)
                rows.append({"arxiv": r["arxiv"], "label": r["label"], "mutant": kind, "accepted_as_faithful": fa["faithful"],
                             "judge_bt": (fa.get("judge_bt") or {}).get("verdict"), "judge_direct": (fa.get("judge_direct") or {}).get("verdict"),
                             "original_accepted": (r.get("faithfulness") or {}).get("faithful")})
                print(r["arxiv"], r["label"], kind, fa["faithful"], flush=True)
    acc = sum(x["accepted_as_faithful"] for x in rows)
    json.dump({"n_mutants": len(rows), "accepted_as_faithful": acc, "rows": rows}, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
