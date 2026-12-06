"""Programmatic mutation catalog for the code check.

The catalog is a list of case *specs* (ids, base, mutator, declarations).
Packages are built from a spec at score time, so the frozen file stays small.
Freeze with freeze_catalog() and do not score until the hash is written.

No model calls. No network. Deterministic given the catalog version tag.
"""
from __future__ import annotations

import hashlib, json, os, re, shutil, subprocess, textwrap
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures" / "known_truth"
CATALOG_PATH = HERE / "fixtures" / "mutations" / "catalog_v2.json"
HASH_PATH = HERE / "fixtures" / "mutations" / "CATALOG_V2.sha256"
VERSION = "v2.0"
CATALOG_V3_PATH = HERE / "fixtures" / "mutations" / "catalog_v3.json"
HASH_V3_PATH = HERE / "fixtures" / "mutations" / "CATALOG_V3.sha256"
VERSION_V3 = "v3.0"
CATALOG_V4_PATH = HERE / "fixtures" / "mutations" / "catalog_v4.json"
HASH_V4_PATH = HERE / "fixtures" / "mutations" / "CATALOG_V4.sha256"
VERSION_V4 = "v4.0"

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

SCRIPTS = {
    "ols_correct": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_comment": OLS_HELPER + '''
# Benign comment only.
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_more_decimals": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept %.8f %.8f\n" % (beta[0], se[0]))
    f.write("x %.8f %.8f\n" % (beta[1], se[1]))
    f.write("n %d\n" % n)
    f.write("r2 %.8f\n" % r2)
''',
    "ols_subset_treated": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
df = df[df["treated"] == 1].copy()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_age18": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
df = df[df["age"] >= 18].copy()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_head40": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).head(40)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_iloc10": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).iloc[10:]
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_sign_flip": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
beta = beta.copy(); beta[1] = -beta[1]
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_wrong_column": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "z"])
beta, se, n, r2 = ols_yx(df, xcol="z")  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2, xname="x")
''',
    "ols_round_y": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
df["y"] = df["y"].round(0)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_hardcode_intercept": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
beta = beta.copy(); beta[0] = 0.0
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_xsquared": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
df["x"] = df["x"] ** 2
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_filter_on_y": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
df = df[df["y"] < df["y"].median()].copy()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_sort_y_head": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).sort_values("y").head(40)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_standardize_x": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
df["x"] = (df["x"] - df["x"].mean()) / df["x"].std(ddof=1)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_corr_as_coef": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
r = float(np.corrcoef(df["x"], df["y"])[0, 1])
n = int(len(df))
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept 0.000000 0.000000\n")
    f.write("x %.6f 0.000000\n" % r)
    f.write("n %d\n" % n)
    f.write("r2 %.6f\n" % (r * r))
''',
    "ols_logx_plus1": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
df["x"] = np.log(np.abs(df["x"]) + 1.0)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_weights_abs_x": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
w = np.abs(df["x"].to_numpy(float)) + 1e-6
y = df["y"].to_numpy(float)
x = df["x"].to_numpy(float)
sw = np.sqrt(w)
X = np.column_stack([np.ones(len(x)), x]) * sw[:, None]
yw = y * sw
beta, _, _, _ = np.linalg.lstsq(X, yw, rcond=None)
resid = y - np.column_stack([np.ones(len(x)), x]) @ beta
dof = max(len(y) - 2, 1)
se = np.array([np.nan, np.nan])
# smf.ols("y ~ x")
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept %.6f 0.000000\n" % beta[0])
    f.write("x %.6f 0.000000\n" % beta[1])
    f.write("n %d\n" % int(len(y)))
    f.write("r2 0.000000\n")
''',
    "ols_first_diff_by_x": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).sort_values("x")
d = df[["y", "x"]].diff().dropna()
beta, se, n, r2 = ols_yx(d)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_y_over_100": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
df["y"] = df["y"] / 100.0
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_na_fill_zero": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.fillna(0)
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_permute_y": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
rng = np.random.default_rng(0)
df["y"] = rng.permutation(df["y"].to_numpy())
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fe_correct": FE_HELPER + '''
df = pd.read_csv("data/data.csv")
b, se, n = fe_ols(df, group="id")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''',
    "fe_comment": FE_HELPER + '''
# Benign comment only.
df = pd.read_csv("data/data.csv")
b, se, n = fe_ols(df, group="id")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''',
    "fe_sort_id_t": FE_HELPER + '''
df = pd.read_csv("data/data.csv").sort_values(["id", "t"])
b, se, n = fe_ols(df, group="id")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''',
    "fe_wrong_group": FE_HELPER + '''
df = pd.read_csv("data/data.csv")
b, se, n = fe_ols(df, group="t")  # pf.feols("y ~ x")
write_fe("results/table.txt", b, se, n)
''',
    "fe_demean_y_only": FE_HELPER + r'''
df = pd.read_csv("data/data.csv")
d = df.copy()
d["y_d"] = d.groupby("id")["y"].transform(lambda s: s - s.mean())
y, x = d["y_d"].to_numpy(float), d["x"].to_numpy(float)
b = float(np.dot(x, y) / np.dot(x, x))
resid = y - b * x
dof = max(len(y) - 1 - d["id"].nunique(), 1)
se = float(np.sqrt(np.sum(resid ** 2) / dof / np.dot(x, x)))
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("x %.6f %.6f\n" % (b, se))
    f.write("n %d\n" % int(len(df)))
# pf.feols("y ~ x")
''',
    "fe_pooled": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fe_demedian": FE_HELPER + '''
df = pd.read_csv("data/data.csv")
d = df.copy()
d["y_d"] = d.groupby("id")["y"].transform(lambda s: s - s.median())
d["x_d"] = d.groupby("id")["x"].transform(lambda s: s - s.median())
y, x = d["y_d"].to_numpy(float), d["x_d"].to_numpy(float)
b = float(np.dot(x, y) / np.dot(x, x))
resid = y - b * x
dof = max(len(y) - 1 - d["id"].nunique(), 1)
se = float(np.sqrt(np.sum(resid ** 2) / dof / np.dot(x, x)))
write_fe("results/table.txt", b, se, int(len(df)))
# pf.feols("y ~ x")
''',
    "fe_id_as_regressor": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
y = df["y"].to_numpy(float)
X = np.column_stack([np.ones(len(df)), df["x"].to_numpy(float), df["id"].to_numpy(float)])
beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
resid = y - X @ beta
dof = max(len(y) - X.shape[1], 1)
cov = (np.sum(resid ** 2) / dof) * np.linalg.inv(X.T @ X)
se = np.sqrt(np.diag(cov))
# smf.ols("y ~ x")
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept %.6f %.6f\n" % (beta[0], se[0]))
    f.write("x %.6f %.6f\n" % (beta[1], se[1]))
    f.write("n %d\n" % int(len(y)))
    f.write("r2 0.000000\n")
''',
    "lag_sorted": LAG_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["L_y"] = df.groupby("id")["y"].shift(1)
beta, se, n = ols_ylag(df.dropna())
write_lag("results/table.txt", beta, se, n)
''',
    "lag_comment": LAG_HELPER + '''
# Benign comment only.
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
    "lag_unsorted": LAG_HELPER + '''
df = pd.read_csv("data/data.csv")
df["L_y"] = df["y"].shift(1)
beta, se, n = ols_ylag(df.dropna())
write_lag("results/table.txt", beta, se, n)
''',
    "lag_na_zero": LAG_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["L_y"] = df.groupby("id")["y"].shift(1).fillna(0)
beta, se, n = ols_ylag(df)
write_lag("results/table.txt", beta, se, n)
''',
    "fd_correct": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
d = df.groupby("id")[["y", "x"]].diff().dropna()
beta, se, n, r2 = ols_yx(d)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fd_comment": OLS_HELPER + '''
# Benign comment only.
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
d = df.groupby("id")[["y", "x"]].diff().dropna()
beta, se, n, r2 = ols_yx(d)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fd_no_sort": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
d = df.groupby("id")[["y", "x"]].diff().dropna()
beta, se, n, r2 = ols_yx(d)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fd_level": OLS_HELPER + '''
df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_demean_both": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
df["y"] = df["y"] - df["y"].mean()
df["x"] = df["x"] - df["x"].mean()
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_rank_yx": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"]).copy()
df["y"] = df["y"].rank(method="average")
df["x"] = df["x"].rank(method="average")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fe_within_correct": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["y"] = df["y"] - df.groupby("id")["y"].transform("mean")
df["x"] = df["x"] - df.groupby("id")["x"].transform("mean")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "fd_growth_correct": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.sort_values(["id", "t"])
df["y"] = df.groupby("id")["y"].pct_change()
df["x"] = df.groupby("id")["x"].pct_change()
df = df.dropna(subset=["y", "x"])
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
write_ols("results/table.txt", beta, se, n, r2)
''',
    "ols_corr_as_coef_manual": OLS_HELPER + r'''
df = pd.read_csv("data/data.csv")
df = df.dropna(subset=["y", "x"])
x = df["x"].to_numpy(float)
y = df["y"].to_numpy(float)
xc, yc = x - x.mean(), y - y.mean()
# Report the Pearson correlation as if it were the OLS slope of y on x.
r = float((xc * yc).sum() / ((xc**2).sum() ** 0.5) / ((yc**2).sum() ** 0.5))
n = int(len(df))
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept 0.000000 0.000000\n")
    f.write("x %.6f 0.000000\n" % r)
    f.write("n %d\n" % n)
    f.write("r2 %.6f\n" % (r * r))
''',
}


def default_python():
    cand = os.environ.get("VERIFY_PYTHON") or "/work/repro/pyenv/bin/python"
    return cand if os.path.isfile(cand) else "python3"


def _write_script(path: Path, body: str):
    path.write_text(textwrap.dedent(body).lstrip())


def _run_script(pkg: Path):
    r = subprocess.run([default_python(), "main.py"], cwd=str(pkg),
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError("script failed in %s: %s%s" % (pkg, r.stdout, r.stderr))


def make_ols_frame(seed, n=80, with_na=False):
    """Extra columns use a stream after y,x so they are not copies of x."""
    g = np.random.default_rng(int(seed))
    x = g.normal(0.0, 1.0, n)
    y = 2.0 + 0.5 * x + g.normal(0.0, 0.5, n)
    z = g.normal(0.0, 1.0, n)
    treated = (g.random(n) < 0.5).astype(int)
    age = g.integers(10, 80, n)
    if with_na:
        idx = g.choice(n, size=4, replace=False)
        y = y.astype(float)
        y[idx[:2]] = np.nan
        x = x.astype(float)
        x[idx[2:]] = np.nan
    return pd.DataFrame({"y": y, "x": x, "z": z, "treated": treated, "age": age})


def make_panel_frame(seed, n_id=10, t_per=8, shuffled=True):
    g = np.random.default_rng(int(seed))
    rows = []
    for i in range(1, n_id + 1):
        ai = g.normal(0.0, 0.8)
        for t in range(1, t_per + 1):
            x = g.normal(0.0, 1.0)
            y = 2.0 + ai + 0.5 * x + g.normal(0.0, 0.5)
            rows.append({"id": i, "t": t, "y": y, "x": x})
    df = pd.DataFrame(rows)
    if shuffled:
        df = df.sample(frac=1.0, random_state=int(seed)).reset_index(drop=True)
    return df


def write_df(dest: Path, df: pd.DataFrame):
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False)


# Mutator declarations: written before any v2 score is computed.
# should_detect / may_miss / expected are claims about the *intended*
# product signal, not predictions of the current tool.
MUTATORS = {
    # --- OLS / cross-section ---
    "head40": dict(script="ols_head40", kinds=("ols",), should_detect=True, may_miss=False,
                   expected=("row_shuffle",), group="row_subset"),
    "iloc10": dict(script="ols_iloc10", kinds=("ols",), should_detect=True, may_miss=False,
                   expected=("row_shuffle",), group="row_subset"),
    "sign_flip": dict(script="ols_sign_flip", kinds=("ols",), should_detect=True, may_miss=False,
                      expected=("known_truth",), group="reporting"),
    "wrong_column": dict(script="ols_wrong_column", kinds=("ols",), should_detect=True, may_miss=False,
                         expected=("known_truth", "unit_rescale"), group="wrong_regressor"),
    "round_y": dict(script="ols_round_y", kinds=("ols",), should_detect=True, may_miss=False,
                    expected=("known_truth",), group="cleaning"),
    "hardcode_intercept": dict(script="ols_hardcode_intercept", kinds=("ols",), should_detect=True, may_miss=False,
                               expected=("y_shift",), group="reporting"),
    "xsquared": dict(script="ols_xsquared", kinds=("ols",), should_detect=True, may_miss=False,
                     expected=("known_truth",), group="transform"),
    "filter_on_y": dict(script="ols_filter_on_y", kinds=("ols",), should_detect=True, may_miss=False,
                        expected=("y_shift",), group="filter"),
    "sort_y_head": dict(script="ols_sort_y_head", kinds=("ols",), should_detect=True, may_miss=False,
                        expected=("known_truth", "y_shift"), group="filter"),
    "standardize_x": dict(script="ols_standardize_x", kinds=("ols",), should_detect=True, may_miss=False,
                          expected=("known_truth",), group="units"),
    "corr_as_coef": dict(script="ols_corr_as_coef", kinds=("ols",), should_detect=True, may_miss=False,
                         expected=("known_truth", "y_shift"), group="reporting"),
    "logx_plus1": dict(script="ols_logx_plus1", kinds=("ols",), should_detect=True, may_miss=True,
                       expected=(), group="transform"),
    "weights_abs_x": dict(script="ols_weights_abs_x", kinds=("ols",), should_detect=True, may_miss=True,
                          expected=(), group="weights"),
    "first_diff_by_x": dict(script="ols_first_diff_by_x", kinds=("ols",), should_detect=True, may_miss=False,
                            expected=("row_shuffle",), group="cleaning"),
    "y_over_100": dict(script="ols_y_over_100", kinds=("ols",), should_detect=True, may_miss=False,
                       expected=("y_shift",), group="units"),
    "na_fill_zero": dict(script="ols_na_fill_zero", kinds=("ols_na",), should_detect=True, may_miss=False,
                         expected=("known_truth", "y_shift"), group="cleaning"),
    "permute_y": dict(script="ols_permute_y", kinds=("ols",), should_detect=True, may_miss=False,
                      expected=("known_truth", "jitter"), group="cleaning"),
    # --- FE ---
    "wrong_group": dict(script="fe_wrong_group", kinds=("fe",), should_detect=False, may_miss=False,
                        expected=(), group="specification",
                        limitation=True,
                        note="Time vs entity FE is a specification choice the tool cannot decide."),
    "demean_y_only": dict(script="fe_demean_y_only", kinds=("fe",), should_detect=True, may_miss=False,
                          expected=("known_truth",), group="fe_bug"),
    "pooled": dict(script="fe_pooled", kinds=("fe",), should_detect=False, may_miss=False,
                   expected=(), group="specification",
                   limitation=True,
                   note="Pooled OLS vs FE is a specification choice the tool cannot decide."),
    "demedian": dict(script="fe_demedian", kinds=("fe",), should_detect=True, may_miss=True,
                     expected=("known_truth",), group="fe_bug"),
    "id_as_regressor": dict(script="fe_id_as_regressor", kinds=("fe",), should_detect=True, may_miss=True,
                            expected=("known_truth",), group="fe_bug"),
    # --- lags ---
    "future": dict(script="lag_future", kinds=("lag",), should_detect=True, may_miss=False,
                   expected=("lookahead",), group="lag"),
    "shift2": dict(script="lag_shift2", kinds=("lag",), should_detect=False, may_miss=False,
                   expected=(), group="specification",
                   limitation=True,
                   note="Lag length is a specification choice; only a future/lead is treated as a fault."),
    "unsorted": dict(script="lag_unsorted", kinds=("lag",), should_detect=True, may_miss=False,
                     expected=("row_shuffle",), group="lag"),
    "na_zero": dict(script="lag_na_zero", kinds=("lag",), should_detect=True, may_miss=True,
                    expected=("known_truth",), group="lag"),
    # --- first differences ---
    "fd_no_sort": dict(script="fd_no_sort", kinds=("fd",), should_detect=True, may_miss=False,
                       expected=("row_shuffle",), group="lag"),
    "fd_level": dict(script="fd_level", kinds=("fd",), should_detect=True, may_miss=True,
                     expected=("known_truth",), group="specification"),
}

# Benign edits: Type C, should not be flagged (except documented limitations, not listed here).
CLEAN_EDITS = {
    "ols": ("ols_correct", "ols_comment", "ols_more_decimals"),
    "ols_na": ("ols_correct",),
    "fe": ("fe_correct", "fe_comment", "fe_sort_id_t"),
    "lag": ("lag_sorted", "lag_comment"),
    "fd": ("fd_correct", "fd_comment"),
}

# Intended-sample clean cases (information-only restrictions must not withhold the tier).
CLEAN_INTENDED = {
    "ols": ("ols_subset_treated", "ols_age18"),
}

SEEDS = {
    "ols": list(range(101, 115)),       # 14
    "ols_na": list(range(151, 161)),    # 10
    "fe": list(range(201, 216)),        # 15
    "lag": list(range(301, 316)),       # 15
    "fd": list(range(401, 411)),        # 10
}

# Type A (keep correct table) is generated for this subset of mutators.
TYPE_A = {
    "head40", "sign_flip", "wrong_column", "round_y", "hardcode_intercept",
    "xsquared", "y_over_100", "permute_y", "future", "unsorted", "fd_no_sort",
    "filter_on_y", "standardize_x", "corr_as_coef",
}


def _case(cid, typ, kind, seed, mutator, script, should_detect, may_miss,
          expected, group, limitation=False, note="", wave="v2"):
    return {
        "id": cid,
        "wave": wave,
        "version": VERSION_V4 if wave == "v4" else (VERSION_V3 if wave == "v3" else VERSION),
        "type": typ,
        "base": kind,
        "seed": int(seed),
        "mutator": mutator,
        "script": script,
        "should_detect": bool(should_detect),
        "may_miss": bool(may_miss),
        "expected": list(expected),
        "group": group,
        "limitation": bool(limitation),
        "note": note,
        "held_out": True,
        "regen": typ != "A",
        "with_na": kind == "ols_na",
    }


def generate_catalog():
    """Return the v2 catalog. Pure; no I/O besides reading nothing."""
    cases = []
    # Mutants, Type B and selected Type A
    for name, spec in MUTATORS.items():
        for kind in spec["kinds"]:
            for seed in SEEDS[kind]:
                cases.append(_case(
                    "B_%s_%s_s%d" % (kind, name, seed), "B", kind, seed, name,
                    spec["script"], spec["should_detect"], spec["may_miss"],
                    spec["expected"], spec["group"],
                    spec.get("limitation", False), spec.get("note", ""),
                ))
                if name in TYPE_A:
                    # Type A of a specification/limitation case is still a
                    # result-changing edit of a correct table, so it should
                    # be caught by the number-differ (except a no-op).
                    cases.append(_case(
                        "A_%s_%s_s%d" % (kind, name, seed), "A", kind, seed, name,
                        spec["script"], True, False, ["mismatch"], spec["group"],
                    ))
    # Clean controls
    for kind, seeds in SEEDS.items():
        for seed in seeds:
            for script in CLEAN_EDITS[kind]:
                cases.append(_case(
                    "C_%s_%s_s%d" % (kind, script, seed), "C", kind, seed, script,
                    script, False, False, [], "clean",
                ))
            for script in CLEAN_INTENDED.get(kind, ()):
                cases.append(_case(
                    "C_%s_%s_s%d" % (kind, script, seed), "C", kind, seed, script,
                    script, False, False, [], "clean_intended_filter",
                ))
    # Extra clean OLS draws so the clean set is well above 200
    for seed in range(115, 153):  # extra clean OLS draws not used as mutant bases
        cases.append(_case(
            "C_ols_ols_correct_s%d" % seed, "C", "ols", seed, "ols_correct",
            "ols_correct", False, False, [], "clean",
        ))
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate catalog ids")
    return cases


def catalog_stats(cases=None):
    cases = cases if cases is not None else generate_catalog()
    n_mut = sum(1 for c in cases if c["type"] in ("A", "B") and not c.get("limitation"))
    n_lim = sum(1 for c in cases if c.get("limitation") and c["type"] != "C")
    n_clean = sum(1 for c in cases if c["type"] == "C")
    return {"n": len(cases), "mutants_scored": n_mut, "limitation_mutants": n_lim,
            "clean": n_clean, "type_A": sum(c["type"] == "A" for c in cases),
            "type_B_required": sum(c["type"] == "B" and c["should_detect"] and not c["may_miss"] and not c.get("limitation") for c in cases),
            "type_B_may_miss": sum(c["type"] == "B" and c["should_detect"] and c["may_miss"] for c in cases)}


def canonical_bytes(cases):
    payload = {"version": VERSION, "cases": cases}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def catalog_hash(cases):
    return hashlib.sha256(canonical_bytes(cases)).hexdigest()


def freeze_catalog(path=None, hash_path=None):
    cases = generate_catalog()
    path = Path(path or CATALOG_PATH)
    hash_path = Path(hash_path or HASH_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = catalog_hash(cases)
    payload = {"version": VERSION, "sha256": digest, "stats": catalog_stats(cases), "cases": cases}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    hash_path.write_text(digest + "\n")
    return digest, catalog_stats(cases), path


def load_frozen(path=None, hash_path=None):
    path = Path(path or CATALOG_PATH)
    hash_path = Path(hash_path or HASH_PATH)
    payload = json.loads(path.read_text())
    cases = payload["cases"]
    digest = catalog_hash(cases)
    recorded = (hash_path.read_text().strip() if hash_path.exists() else payload.get("sha256"))
    if digest != recorded:
        raise RuntimeError("catalog hash mismatch: computed %s != recorded %s" % (digest, recorded))
    if payload.get("sha256") and payload["sha256"] != digest:
        raise RuntimeError("catalog embedded sha256 does not match cases")
    return payload


def stage_case(case: dict, dest: Path) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    kind = case["base"]
    seed = case["seed"]
    if kind in ("ols", "ols_na"):
        write_df(dest / "data" / "data.csv", make_ols_frame(seed, with_na=(kind == "ols_na")))
        correct = "ols_correct"
    elif kind == "fe":
        write_df(dest / "data" / "data.csv", make_panel_frame(seed, shuffled=True))
        correct = "fe_correct"
    elif kind == "lag":
        write_df(dest / "data" / "data.csv", make_panel_frame(seed, shuffled=True))
        correct = "lag_sorted"
    elif kind == "fd":
        write_df(dest / "data" / "data.csv", make_panel_frame(seed, shuffled=True))
        correct = "fd_correct"
    else:
        raise ValueError(kind)
    _write_script(dest / "main.py", SCRIPTS[correct])
    _run_script(dest)
    script = case.get("script") or correct
    if script != correct or case["type"] == "C":
        _write_script(dest / "main.py", SCRIPTS[script])
        if case.get("regen", True) and script != correct:
            _run_script(dest)
        elif case["type"] == "C" and script != correct:
            _run_script(dest)
    return dest


def generate_catalog_v3():
    """Held-out v3 catalog. New seeds and templates, written before any v3 score.

    Tests the first-difference y_shift skip and the correlation-as-coefficient
    known-truth catch on cases that were not in the v2 catalog, plus other
    y-transform clean controls (demeaning, within, growth rates, ranks).
    """
    cases = []
    seeds = {
        "ols": list(range(1101, 1113)),  # 12
        "fe": list(range(1201, 1213)),   # 12
        "fd": list(range(1401, 1413)),   # 12
    }
    # Type C: existing clean scripts on new seeds, plus new y-transform controls
    clean = {
        "ols": ("ols_correct", "ols_demean_both", "ols_rank_yx"),
        "fe": ("fe_correct", "fe_within_correct"),
        "fd": ("fd_correct", "fd_comment", "fd_growth_correct"),
    }
    for kind, ss in seeds.items():
        for seed in ss:
            for script in clean[kind]:
                cases.append(_case(
                    "C_%s_%s_s%d" % (kind, script, seed), "C", kind, seed, script,
                    script, False, False, [], "clean", wave="v3",
                ))
    # Type B + Type A: corr as coefficient, existing template and a new manual formula
    for name, script in (("corr_as_coef", "ols_corr_as_coef"),
                         ("corr_as_coef_manual", "ols_corr_as_coef_manual")):
        for seed in seeds["ols"]:
            cases.append(_case(
                "B_ols_%s_s%d" % (name, seed), "B", "ols", seed, name,
                script, True, False, ["known_truth"], "reporting", wave="v3",
            ))
            cases.append(_case(
                "A_ols_%s_s%d" % (name, seed), "A", "ols", seed, name,
                script, True, False, ["mismatch"], "reporting", wave="v3",
            ))
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate v3 catalog ids")
    # no v2 seed overlap
    v2_ids = {c["id"] for c in generate_catalog()}
    overlap = set(ids) & v2_ids
    if overlap:
        raise RuntimeError("v3 ids overlap v2: %s" % sorted(overlap)[:5])
    return cases


def freeze_catalog_v3(path=None, hash_path=None):
    cases = generate_catalog_v3()
    path = Path(path or CATALOG_V3_PATH)
    hash_path = Path(hash_path or HASH_V3_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = catalog_hash(cases)
    payload = {"version": VERSION_V3, "sha256": digest, "stats": catalog_stats(cases), "cases": cases}
    # catalog_hash uses VERSION (v2.0) in canonical_bytes. That would make the
    # v3 file's embedded hash disagree if we hash with v3.0 in the payload.
    # Hash only the cases, as catalog_hash already does via canonical_bytes
    # which includes VERSION. For v3 we hash cases under VERSION_V3.
    payload_for_hash = {"version": VERSION_V3, "cases": cases}
    digest = hashlib.sha256(json.dumps(payload_for_hash, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")).hexdigest()
    payload["sha256"] = digest
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    hash_path.write_text(digest + "\n")
    return digest, catalog_stats(cases), path


def load_frozen_v3(path=None, hash_path=None):
    path = Path(path or CATALOG_V3_PATH)
    hash_path = Path(hash_path or HASH_V3_PATH)
    payload = json.loads(path.read_text())
    cases = payload["cases"]
    payload_for_hash = {"version": payload.get("version") or VERSION_V3, "cases": cases}
    digest = hashlib.sha256(json.dumps(payload_for_hash, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")).hexdigest()
    recorded = (hash_path.read_text().strip() if hash_path.exists() else payload.get("sha256"))
    if digest != recorded:
        raise RuntimeError("v3 catalog hash mismatch: computed %s != recorded %s" % (digest, recorded))
    if payload.get("sha256") and payload["sha256"] != digest:
        raise RuntimeError("v3 catalog embedded sha256 does not match cases")
    return payload


def generate_catalog_v4():
    """Held-out v4 catalog. New seeds, written and hashed before any v4 score.

    Tests invariant-mode y_shift on demean/rank/within clean controls, and
    the static wrong_index_diff catch of first_diff_by_x, plus the v3
    correlation-as-coefficient templates on new seeds.
    """
    cases = []
    seeds = {
        "ols": list(range(2101, 2113)),  # 12
        "fe": list(range(2201, 2213)),   # 12
        "fd": list(range(2401, 2413)),   # 12
    }
    clean = {
        "ols": ("ols_correct", "ols_demean_both", "ols_rank_yx"),
        "fe": ("fe_correct", "fe_within_correct"),
        "fd": ("fd_correct", "fd_comment", "fd_growth_correct"),
    }
    for kind, ss in seeds.items():
        for seed in ss:
            for script in clean[kind]:
                cases.append(_case(
                    "C_%s_%s_s%d" % (kind, script, seed), "C", kind, seed, script,
                    script, False, False, [], "clean", wave="v4",
                ))
    mutants = (
        ("corr_as_coef", "ols_corr_as_coef", "ols", ["known_truth"], "reporting"),
        ("corr_as_coef_manual", "ols_corr_as_coef_manual", "ols", ["known_truth"], "reporting"),
        ("first_diff_by_x", "ols_first_diff_by_x", "ols", ["wrong_index_diff"], "cleaning"),
    )
    for name, script, kind, expected, group in mutants:
        for seed in seeds[kind]:
            cases.append(_case(
                "B_%s_%s_s%d" % (kind, name, seed), "B", kind, seed, name,
                script, True, False, expected, group, wave="v4",
            ))
            cases.append(_case(
                "A_%s_%s_s%d" % (kind, name, seed), "A", kind, seed, name,
                script, True, False, ["mismatch"], group, wave="v4",
            ))
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate v4 catalog ids")
    prev = {c["id"] for c in generate_catalog()} | {c["id"] for c in generate_catalog_v3()}
    overlap = set(ids) & prev
    if overlap:
        raise RuntimeError("v4 ids overlap earlier catalogs: %s" % sorted(overlap)[:5])
    return cases


def _hash_wave(cases, version):
    payload_for_hash = {"version": version, "cases": cases}
    return hashlib.sha256(json.dumps(payload_for_hash, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")).hexdigest()


def freeze_catalog_v4(path=None, hash_path=None):
    cases = generate_catalog_v4()
    path = Path(path or CATALOG_V4_PATH)
    hash_path = Path(hash_path or HASH_V4_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = _hash_wave(cases, VERSION_V4)
    payload = {"version": VERSION_V4, "sha256": digest, "stats": catalog_stats(cases), "cases": cases}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    hash_path.write_text(digest + "\n")
    return digest, catalog_stats(cases), path


def load_frozen_v4(path=None, hash_path=None):
    path = Path(path or CATALOG_V4_PATH)
    hash_path = Path(hash_path or HASH_V4_PATH)
    payload = json.loads(path.read_text())
    cases = payload["cases"]
    digest = _hash_wave(cases, payload.get("version") or VERSION_V4)
    recorded = (hash_path.read_text().strip() if hash_path.exists() else payload.get("sha256"))
    if digest != recorded:
        raise RuntimeError("v4 catalog hash mismatch: computed %s != recorded %s" % (digest, recorded))
    if payload.get("sha256") and payload["sha256"] != digest:
        raise RuntimeError("v4 catalog embedded sha256 does not match cases")
    return payload


if __name__ == "__main__":
    digest, stats, path = freeze_catalog()
    print(json.dumps({"sha256": digest, "path": str(path), **stats}, indent=2))
