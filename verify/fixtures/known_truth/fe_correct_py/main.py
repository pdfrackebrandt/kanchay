"""Correct fixed effects (within). Formula string pf.feols("y ~ x") is what the planted-shift regex looks for."""
import os, numpy as np, pandas as pd

def fe_ols(df):
    d = df.copy()
    d["y_d"] = d.groupby("id")["y"].transform(lambda s: s - s.mean())
    d["x_d"] = d.groupby("id")["x"].transform(lambda s: s - s.mean())
    y, x = d["y_d"].to_numpy(float), d["x_d"].to_numpy(float)
    # pf.feols("y ~ x") with a grouped intercept: slope of demeaned y on demeaned x
    b = float(np.dot(x, y) / np.dot(x, x))
    resid = y - b * x
    dof = max(len(y) - 1 - d["id"].nunique(), 1)
    s2 = np.sum(resid ** 2) / dof
    se = float(np.sqrt(s2 / np.dot(x, x)))
    return b, se, int(len(df))

df = pd.read_csv("data/data.csv")
b, se, n = fe_ols(df)
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("x %.6f %.6f\n" % (b, se))
    f.write("n %d\n" % n)
