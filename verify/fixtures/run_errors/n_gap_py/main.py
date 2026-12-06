"""Writes a labelled sample size and a coefficient, then exits 0."""
import os
os.makedirs("results", exist_ok=True)
with open("results/table.txt", "w") as f:
    f.write("Table 1\n")
    f.write("N = 480\n")
    f.write("estimate 0.500\n")
