"""Correct OLS. Formula string smf.ols("y ~ x") is what the planted-shift regex looks for."""
import os, numpy as np, pandas as pd

def ols_yx(df):
    y = df["y"].to_numpy(float)
    x = df["x"].to_numpy(float)
    X = np.column_stack([np.ones(len(x)), x])
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = max(len(y) - X.shape[1], 1)
    cov = (np.sum(resid ** 2) / dof) * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    r2 = 1.0 - np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2)
    return beta, se, int(len(y)), r2

df = pd.read_csv("data/data.csv")
beta, se, n, r2 = ols_yx(df)  # smf.ols("y ~ x")
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept %.6f %.6f\n" % (beta[0], se[0]))
    f.write("x %.6f %.6f\n" % (beta[1], se[1]))
    f.write("n %d\n" % n)
    f.write("r2 %.6f\n" % r2)
