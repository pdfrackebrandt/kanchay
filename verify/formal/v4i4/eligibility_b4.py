"""b4 eligibility for the frozen v4i4 run on fresh batch b4 (owner 23 Nov 14:53 GMT); same rule as b3, decided from metadata only (README text,
file names and code text; never from any run). Starts from ELIGIBILITY_b4.json (README restricted-data rule, made
22 Nov before any b3 code run) and additionally excludes packages whose README or code requires a commercial solver.
Usage: python3 v4i4/eligibility_b4.py OUT.json"""
import io, json, os, re, sys, zipfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOLVER = re.compile(r"\b(gurobi(?:py)?|cplex|docplex|knitro|mosek|xpress|baron|ampl)\b", re.I)
CODE = (".r", ".rmd", ".py", ".ipynb", ".jl", ".m", ".do", ".ado", ".txt", ".md", ".toml", ".yml", ".yaml", ".cfg")


def texts(d):
    def scan(z):
        for n in z.namelist():
            l = n.lower()
            if l.endswith(".zip"):
                try:
                    yield from scan(zipfile.ZipFile(io.BytesIO(z.read(n))))
                except Exception:
                    pass
            elif l.endswith(CODE) or "readme" in l:
                try:
                    yield n, z.read(n)[:2_000_000].decode("utf8", "ignore")
                except Exception:
                    pass
    for root, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(root, f)
            if f.lower().endswith(".zip"):
                try:
                    yield from scan(zipfile.ZipFile(p))
                except Exception:
                    pass
            elif f.lower().endswith(CODE) or "readme" in f.lower():
                yield f, open(p, errors="ignore").read(2_000_000)


def main(out):
    base = json.load(open(os.path.join(HERE, "results", "ELIGIBILITY_b4.json")))
    man = json.load(open(os.path.join(HERE, "sets", "code_heldout_b4.json")))
    rows = []
    for e in base["packages"]:
        hits = set()
        for n, t in texts(os.path.join(man["data_dir"], str(e["id"]), "pkg")):
            for m in SOLVER.finditer(t):
                hits.add(m.group(1).lower())
        e = dict(e, commercial_solver=sorted(hits))
        e["eligible_v4i4_b4"] = bool(e["eligible_public_data"] and not hits)
        rows.append(e)
    json.dump({"rule": base["rule"] + "\nv4i4 b4 (same as v4i3 b3): also excluded when README or code text names a commercial solver: " + SOLVER.pattern,
               "packages": rows}, open(out, "w"), indent=1)
    print(sum(r["eligible_v4i4_b4"] for r in rows), "of", len(rows), "eligible;", [(r["id"], r["commercial_solver"]) for r in rows if r["commercial_solver"]])


if __name__ == "__main__":
    main(sys.argv[1])
