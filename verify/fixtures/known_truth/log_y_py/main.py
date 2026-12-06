"""OLS of log(y) on x: a transformed outcome, so the planted shift is not applicable."""
import os, numpy as np, pandas as pd

df = pd.read_csv("data/data.csv")
# smf.ols("log(y) ~ x")
d = df[df["y"] > 0].copy()
y = np.log(d["y"].to_numpy(float))
x = d["x"].to_numpy(float)
X = np.column_stack([np.ones(len(x)), x])
beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
resid = y - X @ beta
dof = max(len(y) - 2, 1)
cov = (np.sum(resid ** 2) / dof) * np.linalg.inv(X.T @ X)
se = np.sqrt(np.diag(cov))
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept %.6f %.6f\n" % (beta[0], se[0]))
    f.write("x %.6f %.6f\n" % (beta[1], se[1]))
    f.write("n %d\n" % len(y))
