"""code-v4infra2 lever P2/P3: paper targets and the paper-target match.
Targets: decimals with >= 3 significant digits that sit on table-like lines of the paper text (a line with >= 3 numeric
tokens), deduplicated; frozen per package before any run. Match: coverage = share of targets found among the regenerated
decimals (exact printed string, leading zeros or sign ignored, or the regenerated value rounded to the target's printed
decimals); chance = the same share for decoys of the targets (value moved 5-30%, same printed precision, 20 draws);
p = binomial tail of found given n and chance. Usage: targets.py freeze PAPERS_DIR OUT.json"""
import glob, json, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import code_check as C

DEC = re.compile(r"(?<![\w.])[-+]?\d[\d,]*\.\d+(?![\w.])|(?<![\w.\d])[-+]?\.\d+(?![\w.])")
NUMTOK = re.compile(r"(?<![\w.])[-+]?(?:\d[\d,]*\.?\d*|\.\d+)(?![\w])")


def decimals(text):
    return [t.replace(",", "") for t in DEC.findall(text or "")]


def table_targets(paper_text):
    out = []
    for line in (paper_text or "").splitlines():
        if len(NUMTOK.findall(line)) >= 3:
            for t in decimals(line):
                if C._sig_digits(t) >= 3 and t not in out:
                    out.append(t)
    return out


def _norm(t):
    return t.lstrip("+-").lstrip("0") or "0"


def _index(regen):
    exact = {_norm(t) for t in regen}
    vals = set()
    for t in regen:
        try:
            vals.add(abs(float(t)))
        except ValueError:
            pass
    return exact, vals


def _hit(t, exact, rounded_cache):
    if _norm(t) in exact:
        return True
    d = C._printed_decimals(t)
    try:
        v = abs(float(t))
    except ValueError:
        return False
    s = rounded_cache.get(d)
    return s is not None and round(v, d) in s


def match(targets, regen, seed=""):
    exact, vals = _index(regen)
    ds = {C._printed_decimals(t) for t in targets}
    cache = {d: {round(v, d) for v in vals} for d in ds if 0 <= d <= 8}
    n = len(targets)
    if n == 0:
        return {"found": 0, "coverage": 0.0, "chance_rate": 0.0, "p_value": 1.0}
    found = sum(1 for t in targets if _hit(t, exact, cache))
    rng = random.Random("%s|%d" % (seed, n))
    hits = 0
    for _ in range(C.CHANCE_DRAWS):
        for t in targets:
            d = C._printed_decimals(t)
            s = C._fmt_decoy(C._decoy(float(t), d, rng), d)
            if _hit(s, exact, cache):
                hits += 1
    chance = hits / float(C.CHANCE_DRAWS * n)
    p = C.binom_tail(found, n, max(chance, 1e-9))
    return {"found": found, "coverage": round(found / n, 4), "chance_rate": round(chance, 4), "p_value": float("%0.3g" % p)}


def freeze(papers_dir, manifests, out):
    res = {}
    for man in manifests:
        m = json.load(open(man))
        for r in m["records"]:
            rid = str(r["id"])
            p = os.path.join(m["data_dir"], rid, "paper.txt")
            src = "manifest"
            if not os.path.isfile(p):
                hits = glob.glob(os.path.join(papers_dir, "*", rid, "paper.txt"))
                p, src = (hits[0], "paper_fetch") if hits else (None, None)
            if not p:
                continue
            tg = table_targets(open(p, errors="ignore").read())
            import hashlib
            res[rid] = {"source": src, "paper_sha256": hashlib.sha256(open(p, "rb").read()).hexdigest(), "targets": tg}
    json.dump(res, open(out, "w"), indent=0)
    print(len(res), "packages with targets;", sum(len(v["targets"]) for v in res.values()), "targets")


if __name__ == "__main__" and sys.argv[1] == "freeze":
    freeze(sys.argv[2], sys.argv[4:], sys.argv[3])
