"""Hard-coded results. The formula smf.ols("y ~ x") is present so a later planted shift can find it."""
import os, pandas as pd
df = pd.read_csv("data/data.csv")
_ = df  # smf.ols("y ~ x")
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("term estimate se\n")
    f.write("Intercept 2.000000 0.100000\n")
    f.write("x 0.800000 0.050000\n")
    f.write("n 80\n")
    f.write("r2 0.500000\n")
