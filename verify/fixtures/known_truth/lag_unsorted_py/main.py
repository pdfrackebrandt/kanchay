"""Lag taken in file order, not after sorting the panel."""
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

df = pd.read_csv("data/data.csv")
df["L_y"] = df["y"].shift(1)
beta, se, n = ols_ylag(df.dropna())
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept %.6f %.6f\n" % (beta[0], se[0]))
    f.write("L_y %.6f %.6f\n" % (beta[1], se[1]))
    f.write("n %d\n" % n)
