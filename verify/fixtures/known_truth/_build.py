"""Regenerate fixture data (seed 0, known coefficient 0.5) and the tables the scripts really produce."""
import csv, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED, BETA, INTERCEPT = 0, 0.5, 2.0

# official Python set plus language copies and an rds-only package
PACKAGES = {
    "ols_correct_py": "ols", "ols_correct_r": "ols",
    "fe_correct_py": "panel", "fe_correct_r": "panel",
    "hardcoded_py": "ols", "hardcoded_r": "ols",
    "lag_unsorted_py": "panel_shuf", "lag_unsorted_r": "panel_shuf",
    "threshold_py": "thresh", "threshold_r": "thresh",
    "ignore_data_py": "ols", "ignore_data_r": "ols",
    "rds_only_py": "rds",
}

def find_rscript():
    import shutil
    for p in (os.environ.get("VERIFY_R_PREFIX", ""), "/work/repro/renv/bin", "/usr/bin", "/usr/local/bin"):
        cand = os.path.join(p, "Rscript") if p else ""
        if cand and os.path.isfile(cand):
            return cand
    return shutil.which("Rscript")

def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    header = list(rows[0].keys())
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([r[h] for h in header])

def ols_cross_section():
    import numpy as np
    g = np.random.default_rng(SEED)
    n = 80
    x = g.normal(0.0, 1.0, n)
    y = INTERCEPT + BETA * x + g.normal(0.0, 0.4, n)
    return [{"y": float(y[i]), "x": float(x[i])} for i in range(n)]

def panel(shuffle=False, shuffle_seed=1):
    import numpy as np
    g = np.random.default_rng(SEED)
    n_id, n_t = 10, 8
    ids = np.repeat(np.arange(1, n_id + 1), n_t)
    t = np.tile(np.arange(1, n_t + 1), n_id)
    a = np.repeat(g.normal(0.0, 1.0, n_id), n_t)
    x = g.normal(0.0, 1.0, n_id * n_t)
    y = INTERCEPT + a + BETA * x + g.normal(0.0, 0.3, n_id * n_t)
    rows = [{"id": int(ids[i]), "t": int(t[i]), "y": float(y[i]), "x": float(x[i])} for i in range(len(y))]
    if shuffle:
        idx = np.random.default_rng(shuffle_seed).permutation(len(rows))
        rows = [rows[i] for i in idx]
    return rows

def threshold_sample():
    import numpy as np
    g = np.random.default_rng(SEED)
    n = 120
    x = g.normal(1.8, 1.0, n)
    y = INTERCEPT + BETA * x + g.normal(0.0, 0.4, n)
    return [{"y": float(y[i]), "x": float(x[i])} for i in range(n)]

def main():
    data = {
        "ols": ols_cross_section(),
        "panel": panel(False),
        "panel_shuf": panel(True),
        "thresh": threshold_sample(),
    }
    rs = find_rscript()
    for name, kind in PACKAGES.items():
        pkg = ROOT / name
        scripts = list(pkg.glob("main.py")) + list(pkg.glob("main.R"))
        if not scripts:
            raise SystemExit("missing script in %s" % pkg)
        script = scripts[0]
        if kind == "rds":
            (pkg / "data").mkdir(exist_ok=True)
            if not rs:
                raise SystemExit("Rscript needed to write data/data.rds")
            subprocess.run([rs, "-e",
                            'dir.create("data", showWarnings=FALSE); saveRDS(data.frame(y=1:5, x=1:5), "data/data.rds")'],
                           cwd=pkg, check=True)
        else:
            write_csv(pkg / "data" / "data.csv", data[kind])
        if script.suffix == ".R":
            if not rs:
                raise SystemExit("Rscript not found")
            cmd = [rs, script.name]
        else:
            cmd = [sys.executable, script.name]
        p = subprocess.run(cmd, cwd=pkg, capture_output=True, text=True)
        if p.returncode != 0:
            raise SystemExit("build failed in %s:\n%s\n%s" % (pkg, p.stdout, p.stderr))
        out = pkg / "results" / "table.txt"
        if not out.is_file() or not out.read_text().strip():
            raise SystemExit("no shipped table in %s" % pkg)
        print("built", name)

if __name__ == "__main__":
    main()
