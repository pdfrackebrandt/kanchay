"""Kanchay v5 Component A: paper-table verification (see v5/PLAN_V5.md; thresholds fixed there before any dev number).
Targets: decimals with >= 3 significant digits on table rows (>= 3 numeric tokens) inside table blocks of the paper text
(from a 'Table N' caption to the next caption or numbered section), from pdftotext -layout when a PDF exists. Frozen and
hashed per package before any run; never shown to the runner or the repair agent. Match/chance: v4i2/targets.match.
Usage: paper_table_v5.py targets PAPER(.pdf|.txt) OUT.json | score TARGETS.json REGEN_TOKENS.json [failed_runs] [shipped_compared]"""
import hashlib, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v4i2"))
import targets as T  # noqa: E402

CAP = re.compile(r"^\s*(?:Online\s+)?(?:Appendix\s+)?Table\s+[A-Z]?\d+[.:]?", re.I)
END = re.compile(r"^\s*(?:Figure\s+[A-Z]?\d+|\d+(?:\.\d+)*\s+[A-Z][a-z]+|References\s*$|Appendix\s*$)")
RULE = {"full": {"targets": 30, "coverage": 0.80, "p": 1e-6, "margin": 0.5}, "partial": {"coverage": 0.30, "p": 1e-6}}


def text_of(path):
    if path.endswith(".pdf"):
        r = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, timeout=300)
        return r.stdout
    return open(path, errors="ignore").read()


def table_targets(text):
    out, inside, blocks = [], False, 0
    for line in text.splitlines():
        if CAP.match(line):
            inside, blocks = True, blocks + 1
            continue
        if inside and END.match(line):
            inside = False
        if inside and len(T.NUMTOK.findall(line)) >= 3:
            for t in T.decimals(line):
                if T.C._sig_digits(t) >= 3 and t not in out:
                    out.append(t)
    if blocks == 0:  # no captions found (e.g. plain-text paper): fall back to the v4i2 table-line rule, logged
        return T.table_targets(text), "fallback_table_lines"
    return out, "table_blocks:%d" % blocks


def make_targets(paper, out):
    txt = text_of(paper)
    tg, how = table_targets(txt)
    d = {"paper_sha256": hashlib.sha256(open(paper, "rb").read()).hexdigest(), "rule": how, "targets": tg}
    json.dump(d, open(out, "w"), indent=0)
    return d


def label(m, n_targets, failed_runs=0, shipped_compared=0):
    f, p = RULE["full"], RULE["partial"]
    if n_targets >= f["targets"] and m["coverage"] >= f["coverage"] and m["p_value"] < f["p"] \
            and m["coverage"] - m["chance_rate"] >= f["margin"] and not failed_runs:
        return "paper-full"
    if m["coverage"] >= p["coverage"] and m["p_value"] < p["p"]:
        return "paper-partial"
    return "none"


def outcome(base_outcome, shipped_reproduced, shipped_compared, paper_label, failed_runs):
    if shipped_compared:
        return "replicated" if shipped_reproduced and not failed_runs else base_outcome
    if paper_label == "paper-full" and not failed_runs:
        return "replicated"
    if paper_label == "paper-partial" and base_outcome in ("partial", "failed", "could-not-run"):
        return "partial"
    return base_outcome


def score(tgf, regenf, failed_runs=0, shipped_compared=0):
    tg = json.load(open(tgf))["targets"]
    rg = json.load(open(regenf))
    rg = rg.get("tokens", rg) if isinstance(rg, dict) else rg
    m = T.match(tg, rg, seed=os.path.basename(tgf))
    m["targets"] = len(tg)
    m["label"] = label(m, len(tg), failed_runs, shipped_compared)
    return m


if __name__ == "__main__":
    if sys.argv[1] == "targets":
        d = make_targets(sys.argv[2], sys.argv[3]); print(d["rule"], len(d["targets"]))
    else:
        print(json.dumps(score(sys.argv[2], sys.argv[3], *[int(x) for x in sys.argv[4:]])))
