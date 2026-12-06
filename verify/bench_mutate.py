"""Held-out seeded-error bench for the code check.

Starts from correct tiny packages, injects a known change, and measures
whether the verifier detects it.

- Type A: mutate the script, keep the original correct shipped table.
  The number-differ should reject a result-changing edit.
- Type B: mutate the script and regenerate the shipped table, so the
  package is internally consistent but wrong. Detection must come from
  the metamorphic checks, the planted-shift test, or a non-reproduced
  verdict. Information-only flags (n_gap, hygiene) do not count.
- Type C: correct packages and benign edits. These must stay clean.
  Documented limitations (a legitimate absolute threshold on x) are
  labelled and scored separately.

The original four faulty fixtures (hard-coded table, unsorted lag,
absolute threshold, ignored data) are run as an in-sample Type B
reference and are not counted in held-out recall.

Usage:
  VERIFY_PYTHON=/work/repro/pyenv/bin/python python3 verify/bench_mutate.py [out.json]

Resumable: case ids already present in out.json are skipped.
"""
from __future__ import annotations

import json, os, shutil, sys, tempfile, textwrap, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures" / "known_truth"

# Official in-sample faults (items 10 / 11). Not held-out.
IN_SAMPLE_FAULTY = [
    "hardcoded_py",
    "lag_unsorted_py",
    "threshold_py",
    "ignore_data_py",
]

OLS_HELPER = r'''
import os, numpy as np, pandas as pd

def ols_yx(df, ycol="y", xcol="x"):
    y = df[ycol].to_numpy(float)
    x = df[xcol].to_numpy(float)
    X = np.column_stack([np.ones(len(x)), x])
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = max(len(y) - X.shape[1], 1)
    cov = (np.sum(resid ** 2) / dof) * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    denom = np.sum((y - y.mean()) ** 2)
    r2 = 1.0 - np.sum(resid ** 2) / denom if denom else 0.0
    return beta, se, int(len(y)), r2

def write_ols(path, beta, se, n, r2, xname="x"):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        f.write("term estimate se\n")
        f.write("Intercept %.6f %.6f\n" % (beta[0], se[0]))
        f.write("%s %.6f %.6f\n" % (xname, beta[1], se[1]))
        f.write("n %d\n" % n)
        f.write("r2 %.6f\n" % r2)
'''

FE_HELPER = r'''
import os, numpy as np, pandas as pd

def fe_ols(df, group="id"):
    d = df.copy()
    d["y_d"] = d.groupby(group)["y"].transform(lambda s: s - s.mean())
    d["x_d"] = d.groupby(group)["x"].transform(lambda s: s - s.mean())
    y, x = d["y_d"].to_numpy(float), d["x_d"].to_numpy(float)
    b = float(np.dot(x, y) / np.dot(x, x))
    resid = y - b * x
    dof = max(len(y) - 1 - d[group].nunique(), 1)
    s2 = np.sum(resid ** 2) / dof
    se = float(np.sqrt(s2 / np.dot(x, x)))
    return b, se, int(len(df))

def write_fe(path, b, se, n):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        f.write("term estimate se\n")
        f.write("x %.6f %.6f\n" % (b, se))
        f.write("n %d\n" % n)
'''

LAG_HELPER = r'''
import os, numpy as np, pandas as pd

def ols_ylag(df):
    y = df["y"].to_numpy(float)
    x = df["L_y"].to_numpy(float)
    X = np.column_stack([np.ones(len(x)), x])
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = max(len(y) - X.shape[1], 1)
    cov = (np.sum(resid ** 2) / dof) * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    return beta, se, int(len(y))

def write_lag(path, beta, se, n):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        f.write("term estimate se\n")
        f.write("Intercept %.6f %.6f\n" % (beta[0], se[0]))
        f.write("L_y %.6f %.6f\n" % (beta[1], se[1]))
        f.write("n %d\n" % n)
'''


def default_python():
    cand = os.environ.get("VERIFY_PYTHON") or "/work/repro/pyenv/bin/python"
    return cand if os.path.isfile(cand) else sys.executable


def prepare_env():
    os.environ.setdefault("VERIFY_PYTHON", default_python())
    sys.path.insert(0, str(HERE))


def load_code_check():
    prepare_env()
    import code_check
    code_check.PY = os.environ["VERIFY_PYTHON"]
    return code_check


def _copy_csv(src: Path, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def enrich_ols_csv(src: Path, dest: Path):
    """Add z, treated, age; keep the original y and x. Extra columns use seed 1."""
    import pandas as pd
    import numpy as np
    df = pd.read_csv(src)
    # Seed 1, not 0: the official x column was drawn with seed 0, so seed 0
    # would make z a copy of x and a wrong-column mutant would be a no-op.
    g = np.random.default_rng(1)
    df = df.copy()
    df["z"] = g.normal(0.0, 1.0, len(df))
    df["treated"] = (g.random(len(df)) < 0.5).astype(int)
    df["age"] = g.integers(10, 80, len(df))
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False)


def write_script(path: Path, body: str):
    path.write_text(textwrap.dedent(body).lstrip())


def run_script(pkg: Path):
    """Regenerate shipped outputs by running main.py in pkg (no sandbox; tiny trusted fixtures)."""
    py = default_python()
    import subprocess
    r = subprocess.run(
        [py, "main.py"], cwd=str(pkg),
        capture_output=True, text=True, timeout=60,
    )
    if r.returncode != 0:
        raise RuntimeError("script failed in %s: %s%s" % (pkg, r.stdout, r.stderr))


# ---------------------------------------------------------------------------
# Package builders. Each returns a directory with data/ and main.py, and for
# Type B/C a regenerated results/table.txt. Type A builders leave the table
# from a correct run in place, then overwrite main.py.
# ---------------------------------------------------------------------------

def pkg_from_official(dest: Path, official: str, script: str | None = None, enrich=False):
    src = FIX / official
    shutil.copytree(src, dest, dirs_exist_ok=True)
    if enrich:
        enrich_ols_csv(src / "data" / "data.csv", dest / "data" / "data.csv")
    if script is not None:
        write_script(dest / "main.py", script)
    return dest


def build_ols_correct(dest: Path, enrich=False) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    official = FIX / "ols_correct_py"
    if enrich:
        enrich_ols_csv(official / "data" / "data.csv", dest / "data" / "data.csv")
    else:
        _copy_csv(official / "data" / "data.csv", dest / "data" / "data.csv")
    write_script(dest / "main.py", OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''')
    run_script(dest)
    return dest


def build_fe_correct(dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    _copy_csv(FIX / "fe_correct_py" / "data" / "data.csv", dest / "data" / "data.csv")
    write_script(dest / "main.py", FE_HELPER + '''
df = pd.read_csv("data/data.csv")
b, se, n = fe_ols(df, group="id")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''')
    run_script(dest)
    return dest


def build_lag_sorted(dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    _copy_csv(FIX / "lag_unsorted_py" / "data" / "data.csv", dest / "data" / "data.csv")
    write_script(dest / "main.py", LAG_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["L_y"] = df.groupby("id")["y"].shift(1)
beta, se, n = ols_ylag(df.dropna())
write_lag("results/table.txt", beta, se, n)
''')
    run_script(dest)
    return dest


def apply_mutant(dest: Path, script: str, regenerate: bool):
    write_script(dest / "main.py", script)
    if regenerate:
        run_script(dest)


# Scripts (helpers already prepended by the case).
SCRIPTS = {
    "ols_correct": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_comment": OLS_HELPER + '''
# Benign: only a comment changes.
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_head40": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.head(40)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_iloc10": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.iloc[10:]
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_sign_flip": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
beta = beta.copy()
beta[1] = -beta[1]
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_wrong_column": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df, xcol="z")  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2, xname="x")
''',
    "ols_round_y": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.copy()
df["y"] = df["y"].round(0)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_filter_on_y": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df[df["y"] < df["y"].median()].copy()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_hardcode_intercept": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
beta = beta.copy()
beta[0] = 0.0
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_xsquared": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
d = df.copy()
d["x"] = d["x"] ** 2
beta, se, n, r2 = ols_yx(d)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_sort_y_head": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values("y").head(40)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_subset_treated": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df[df["treated"] == 1].copy()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_age18": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df[df["age"] >= 18].copy()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_threshold_x": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df[df["x"] >= 2].copy()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fe_correct": FE_HELPER + '''
df = pd.read_csv("data/data.csv")
b, se, n = fe_ols(df, group="id")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''',
    "fe_wrong_group": FE_HELPER + '''
df = pd.read_csv("data/data.csv")
b, se, n = fe_ols(df, group="t")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''',
    "fe_demean_y_only": FE_HELPER + r'''
import os, numpy as np, pandas as pd

def fe_y_only(df, group="id"):
    d = df.copy()
    d["y_d"] = d.groupby(group)["y"].transform(lambda s: s - s.mean())
    y, x = d["y_d"].to_numpy(float), d["x"].to_numpy(float)
    b = float(np.dot(x, y) / np.dot(x, x))
    resid = y - b * x
    dof = max(len(y) - 1 - d[group].nunique(), 1)
    s2 = np.sum(resid ** 2) / dof
    se = float(np.sqrt(s2 / np.dot(x, x)))
    return b, se, int(len(df))

df = pd.read_csv("data/data.csv")
b, se, n = fe_y_only(df, group="id")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''',
    "fe_pooled": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "lag_sorted": LAG_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["L_y"] = df.groupby("id")["y"].shift(1)
beta, se, n = ols_ylag(df.dropna())
write_lag("results/table.txt", beta, se, n)
''',
    "lag_future": LAG_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["L_y"] = df.groupby("id")["y"].shift(-1)
beta, se, n = ols_ylag(df.dropna())
write_lag("results/table.txt", beta, se, n)
''',
    "lag_shift2": LAG_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["L_y"] = df.groupby("id")["y"].shift(2)
beta, se, n = ols_ylag(df.dropna())
write_lag("results/table.txt", beta, se, n)
''',
}


def catalog():
    """Declared before the run. held_out False => in-sample reference only."""
    def B(cid, base, script, should_detect, may_miss=False, expected=(), enrich=False, limitation=False, held_out=True):
        return {
            "id": cid, "type": "B", "base": base, "script": script,
            "should_detect": should_detect, "may_miss": may_miss,
            "expected": list(expected), "enrich": enrich,
            "limitation": limitation, "held_out": held_out, "regen": True,
        }

    def A(cid, base, script, should_detect=True, enrich=False, held_out=True):
        return {
            "id": cid, "type": "A", "base": base, "script": script,
            "should_detect": should_detect, "may_miss": False,
            "expected": ["mismatch"], "enrich": enrich,
            "limitation": False, "held_out": held_out, "regen": False,
        }

    def C(cid, base, script, enrich=False, limitation=False, official=None):
        return {
            "id": cid, "type": "C", "base": base, "script": script,
            "should_detect": False, "may_miss": False,
            "expected": [], "enrich": enrich,
            "limitation": limitation, "held_out": True, "regen": True,
            "official": official,
        }

    cases = [
        # Type C: clean / benign / documented limitation.
        C("C_ols_correct", "ols", "ols_correct", official="ols_correct_py"),
        C("C_fe_correct", "fe", "fe_correct", official="fe_correct_py"),
        C("C_lag_sorted", "lag", "lag_sorted"),
        C("C_ols_comment", "ols", "ols_comment"),
        C("C_ols_subset_treated", "ols", "ols_subset_treated", enrich=True),
        C("C_ols_age18", "ols", "ols_age18", enrich=True),
        C("C_ols_threshold_x", "official", None, limitation=True, official="threshold_py"),
        # Type A: result-changing edit, original table kept.
        A("A_ols_head40", "ols", "ols_head40"),
        A("A_ols_sign_flip", "ols", "ols_sign_flip"),
        A("A_ols_wrong_column", "ols", "ols_wrong_column", enrich=True),
        A("A_ols_round_y", "ols", "ols_round_y"),
        A("A_ols_xsquared", "ols", "ols_xsquared"),
        A("A_fe_wrong_group", "fe", "fe_wrong_group"),
        A("A_lag_future", "lag", "lag_future"),
        A("A_ols_noop", "ols", "ols_comment"),  # benign on a correct table: must still reproduce
        # Type B held-out (internally consistent but wrong).
        B("B_ols_head40", "ols", "ols_head40", True, expected=("row_shuffle",)),
        B("B_ols_iloc10", "ols", "ols_iloc10", True, expected=("row_shuffle",)),
        B("B_ols_sign_flip", "ols", "ols_sign_flip", True, expected=("known_truth",)),
        B("B_ols_wrong_column", "ols", "ols_wrong_column", True,
          expected=("unit_rescale", "known_truth"), enrich=True),
        B("B_ols_round_y", "ols", "ols_round_y", True, expected=("known_truth",)),
        B("B_ols_hardcode_intercept", "ols", "ols_hardcode_intercept", True,
          expected=("y_shift",)),
        B("B_ols_xsquared", "ols", "ols_xsquared", True, expected=("known_truth",)),
        B("B_ols_filter_on_y", "ols", "ols_filter_on_y", True, may_miss=False,
          expected=("y_shift",)),
        B("B_ols_sort_y_head", "ols", "ols_sort_y_head", True, may_miss=True,
          expected=("known_truth",)),
        B("B_fe_wrong_group", "fe", "fe_wrong_group", False, may_miss=False,
          expected=(), limitation=True),
        B("B_fe_demean_y_only", "fe", "fe_demean_y_only", True, may_miss=True,
          expected=("known_truth",)),
        B("B_fe_pooled", "fe", "fe_pooled", False, may_miss=False,
          expected=(), limitation=True),
        B("B_lag_future", "lag", "lag_future", True, may_miss=False, expected=("lookahead",)),
        B("B_lag_shift2", "lag", "lag_shift2", False, may_miss=False, expected=(), limitation=True),
        # In-sample Type B reference (official fixtures, not held-out).
        {
            "id": "B_in_hardcoded", "type": "B", "base": "official",
            "official": "hardcoded_py", "should_detect": True, "may_miss": False,
            "expected": ["jitter"], "enrich": False, "limitation": False,
            "held_out": False, "regen": False, "script": None,
        },
        {
            "id": "B_in_lag_unsorted", "type": "B", "base": "official",
            "official": "lag_unsorted_py", "should_detect": True, "may_miss": False,
            "expected": ["row_shuffle"], "enrich": False, "limitation": False,
            "held_out": False, "regen": False, "script": None,
        },
        {
            "id": "B_in_threshold", "type": "B", "base": "official",
            "official": "threshold_py", "should_detect": True, "may_miss": False,
            "expected": ["unit_rescale"], "enrich": False, "limitation": False,
            "held_out": False, "regen": False, "script": None,
        },
        {
            "id": "B_in_ignore", "type": "B", "base": "official",
            "official": "ignore_data_py", "should_detect": True, "may_miss": False,
            "expected": ["jitter"], "enrich": False, "limitation": False,
            "held_out": False, "regen": False, "script": None,
        },
    ]
    # A_ols_noop is a Type A control: should_detect is False.
    for c in cases:
        if c["id"] == "A_ols_noop":
            c["should_detect"] = False
            c["expected"] = []
            c["type"] = "C"  # score with the clean set: edited comment, original table
            # Actually it uses Type A protocol (no regen) but is a clean case.
            # Keep type C for scoring; regen False so the table stays the correct one.
            c["regen"] = False
    return cases


def stage_case(case: dict, dest: Path) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    official = case.get("official")
    if case["base"] == "official" or (official and case["id"].startswith("C_") and case["script"] in (None, "ols_correct", "fe_correct")):
        # Official clean packages used as-is when possible.
        if official in ("ols_correct_py", "fe_correct_py") and not case.get("enrich") and case.get("script") in (None, "ols_correct", "fe_correct"):
            shutil.copytree(FIX / official, dest, dirs_exist_ok=True)
            return dest
        if official and case["script"] is None:
            shutil.copytree(FIX / official, dest, dirs_exist_ok=True)
            return dest
    if case["base"] == "ols":
        build_ols_correct(dest, enrich=case.get("enrich", False))
    elif case["base"] == "fe":
        build_fe_correct(dest)
    elif case["base"] == "lag":
        build_lag_sorted(dest)
    else:
        raise ValueError(case["base"])
    script_name = case.get("script")
    if script_name:
        apply_mutant(dest, SCRIPTS[script_name], regenerate=case.get("regen", False))
    return dest


def meta_violations(code: dict) -> list[str]:
    names = []
    for t in (code.get("metamorphic") or {}).get("tests") or []:
        if t.get("violations"):
            names.append(t.get("name") or "unknown")
    return names


def product_detected(code: dict) -> bool:
    """User-visible product signal: not a clean top-tier reproduction, or planted shift not recovered."""
    if code.get("verdict") != "reproduced":
        return True
    if code.get("tier") and code.get("tier") != "reproduced+invariant":
        return True
    if not code.get("tier") and code.get("verdict") == "reproduced":
        # Pre-tier behaviour: a bare reproduced is clean.
        pass
    kt = (code.get("known_truth") or {}).get("status")
    if kt == "not-recovered":
        return True
    return False


def clean_top(code: dict) -> bool:
    return not product_detected(code)


def signals(code: dict) -> dict:
    return {
        "verdict": code.get("verdict"),
        "tier": code.get("tier"),
        "mismatches": code.get("mismatches"),
        "why": code.get("why") or "",
        "metamorphic_status": (code.get("metamorphic") or {}).get("status"),
        "metamorphic_violations": meta_violations(code),
        "known_truth": (code.get("known_truth") or {}).get("status"),
        "known_truth_why": (code.get("known_truth") or {}).get("why") or "",
        "run_errors": bool(code.get("run_errors")),
        "n_gap": code.get("n_gap") or [],
        "hygiene_issues": len((code.get("hygiene") or {}).get("issues") or []),
        "product_detected": product_detected(code),
    }


def run_one(code_check, pkg: Path, paper_text: str = "x") -> dict:
    work = tempfile.mkdtemp(prefix="mutate_run_")
    paper = os.path.join(work, "paper.txt")
    with open(paper, "w") as f:
        f.write(paper_text)
    out = os.path.join(work, "code.json")
    try:
        code_check.run(str(pkg), paper, os.path.join(work, "stage"), out)
        with open(out) as f:
            return json.load(f)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def classify(case: dict, code: dict) -> dict:
    sig = signals(code)
    detected = sig["product_detected"]
    if case.get("limitation") and case["type"] != "A":
        kind = "limitation_flagged" if detected else "limitation_clean"
        return {**sig, "kind": kind, "caught": True, "detected": detected}
    if case["type"] == "A":
        # Type A: we care about the number-differ (verdict), not the tier.
        if case["should_detect"]:
            caught = code.get("verdict") != "reproduced"
            kind = "hit" if caught else "miss"
        else:
            caught = code.get("verdict") == "reproduced"
            kind = "hit" if caught else "false_alarm"
    elif case["type"] == "B":
        if case["should_detect"]:
            caught = detected
            if caught:
                kind = "hit"
            elif case.get("may_miss"):
                kind = "miss_allowed"
            else:
                kind = "miss"
        else:
            kind = "hit" if not detected else "false_alarm"
            caught = not detected
    else:  # C
        if case.get("limitation"):
            kind = "limitation_flagged" if detected else "limitation_clean"
            caught = True  # not scored in FPR
        else:
            caught = not detected
            kind = "hit" if caught else "false_alarm"
    return {**sig, "kind": kind, "caught": caught, "detected": detected}


def load_done(path: Path) -> dict:
    if not path.exists():
        return {"cases": []}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return {"cases": []}


def summarise(rows: list[dict]) -> dict:
    def sel(*preds):
        return [r for r in rows if all(p(r) for p in preds)]

    ho = lambda r: r.get("held_out")
    typ = lambda t: (lambda r: r["type"] == t)
    A = sel(ho, typ("A"), lambda r: r["should_detect"])
    C = sel(ho, typ("C"), lambda r: not r.get("limitation"))
    B_req = sel(ho, typ("B"), lambda r: r["should_detect"] and not r.get("may_miss"))
    B_may = sel(ho, typ("B"), lambda r: r["should_detect"] and r.get("may_miss"))
    B_all = sel(ho, typ("B"), lambda r: r["should_detect"])
    B_in = sel(lambda r: (not r.get("held_out")) and r["type"] == "B")
    lim = sel(typ("C"), lambda r: r.get("limitation"))

    def rate(group, pred):
        return (sum(1 for r in group if pred(r)), len(group))

    def frac(pair):
        n, d = pair
        return None if d == 0 else n / d

    a_hits = rate(A, lambda r: r["kind"] == "hit")
    # Type A recall is hits among should_detect (caught by verdict != reproduced)
    c_fa = rate(C, lambda r: r["kind"] == "false_alarm")
    b_req_hits = rate(B_req, lambda r: r["kind"] == "hit")
    b_may_hits = rate(B_may, lambda r: r["kind"] == "hit")
    b_all_hits = rate(B_all, lambda r: r["kind"] == "hit")
    b_in_hits = rate(B_in, lambda r: r["kind"] == "hit")
    return {
        "n_done": len(rows),
        "type_A_recall": {"hits": a_hits[0], "n": a_hits[1], "rate": frac(a_hits)},
        "type_C_false_alarms": {"flags": c_fa[0], "n": c_fa[1], "rate": frac(c_fa)},
        "type_B_heldout_required": {"hits": b_req_hits[0], "n": b_req_hits[1], "rate": frac(b_req_hits)},
        "type_B_heldout_may_miss": {"hits": b_may_hits[0], "n": b_may_hits[1], "rate": frac(b_may_hits)},
        "type_B_heldout_all": {"hits": b_all_hits[0], "n": b_all_hits[1], "rate": frac(b_all_hits)},
        "type_B_in_sample": {"hits": b_in_hits[0], "n": b_in_hits[1], "rate": frac(b_in_hits)},
        "limitations": [{"id": r["id"], "kind": r["kind"], "detected": r["detected"]} for r in lim],
        "bars": {
            "type_A_recall_is_1": frac(a_hits) == 1.0 if a_hits[1] else None,
            "type_C_fpr_is_0": frac(c_fa) == 0.0 if c_fa[1] else None,
            "type_B_required_at_least_0.8": (frac(b_req_hits) is not None and frac(b_req_hits) >= 0.8),
        },
    }


def run_inter(code_check, rows: list[dict]) -> dict:
    """Second run of the two official clean packages; compare to the first."""
    out = {"pairs": [], "disagreements": 0}
    for cid, official in (("C_ols_correct", "ols_correct_py"), ("C_fe_correct", "fe_correct_py")):
        first = next((r for r in rows if r["id"] == cid), None)
        if first is None:
            continue
        work = tempfile.mkdtemp(prefix="mutate_inter_")
        try:
            pkg = Path(work) / "pkg"
            shutil.copytree(FIX / official, pkg)
            code = run_one(code_check, pkg)
            sig = signals(code)
            keys = ("verdict", "tier", "known_truth", "product_detected")
            a = {k: first.get(k) for k in keys}
            b = {k: sig.get(k) for k in keys}
            agree = a == b
            out["pairs"].append({"id": cid, "first": a, "second": b, "agree": agree})
            if not agree:
                out["disagreements"] += 1
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return out


def save(path: Path, payload: dict):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=False))
    tmp.replace(path)


def main(out=None, only_ids=None, with_inter=True, verbose=True):
    prepare_env()
    out = Path(out or os.environ.get("MUTATE_OUT") or (HERE / "fixtures" / "mutations" / "RESULTS.json"))
    out.parent.mkdir(parents=True, exist_ok=True)
    code_check = load_code_check()
    cases = catalog()
    if only_ids:
        want = set(only_ids)
        cases = [c for c in cases if c["id"] in want]
    state = load_done(out)
    done = {r["id"]: r for r in state.get("cases") or [] if "id" in r and "kind" in r}
    rows = list(done.values())
    for case in cases:
        if case["id"] in done:
            if verbose:
                print("skip", case["id"], done[case["id"]].get("kind"), flush=True)
            continue
        t0 = time.time()
        work = tempfile.mkdtemp(prefix="mutate_pkg_")
        rec = {"id": case["id"], "type": case["type"], "held_out": case["held_out"],
               "should_detect": case["should_detect"], "may_miss": case.get("may_miss", False),
               "limitation": case.get("limitation", False), "expected": case.get("expected") or []}
        try:
            pkg = Path(work) / "pkg"
            stage_case(case, pkg)
            code = run_one(code_check, pkg)
            rec.update(classify(case, code))
            rec["seconds"] = round(time.time() - t0, 2)
            rec["error"] = None
        except Exception as e:
            rec["kind"] = "error"
            rec["caught"] = False
            rec["detected"] = False
            rec["error"] = "%s: %s" % (type(e).__name__, e)
            rec["seconds"] = round(time.time() - t0, 2)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        rows.append(rec)
        done[case["id"]] = rec
        payload = {"summary": summarise(rows), "cases": rows, "inter_run": state.get("inter_run")}
        save(out, payload)
        if verbose:
            print(rec["id"], rec.get("kind"), rec.get("verdict"), rec.get("tier"),
                  rec.get("known_truth"), rec.get("metamorphic_violations"),
                  rec["seconds"], rec.get("error") or "", flush=True)
    payload = {"summary": summarise(rows), "cases": rows, "inter_run": state.get("inter_run")}
    if with_inter and not only_ids:
        payload["inter_run"] = run_inter(code_check, rows)
        payload["summary"]["inter_run_disagreements"] = payload["inter_run"]["disagreements"]
    save(out, payload)
    if verbose:
        print(json.dumps(payload["summary"], indent=2))
        if payload.get("inter_run"):
            print("inter_run", json.dumps(payload["inter_run"], indent=2))
    return payload


if __name__ == "__main__":
    dest = sys.argv[1] if len(sys.argv) > 1 else None
    main(dest)
