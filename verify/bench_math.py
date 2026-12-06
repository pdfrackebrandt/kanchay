"""Honest success rate of the maths checker on simple, known propositions (12 true, 4 false).
A 'hit' on a true statement = verified (sympy proof or Lean compile) ; on a false one = failed/counterexample.
Usage: VERIFY_LEAN_PROJECT=... python bench_math.py out.json [--no-lean]"""
import json, os, sys, time
import math_check as M

CASES = [
 (True,  "Lemma 1. For all real a and b, a^2 + b^2 >= 2ab."),
 (True,  "Lemma 2. For all real x and y, (x + y)^2 = x^2 + 2xy + y^2."),
 (True,  "Proposition 1. For positive x and y, the arithmetic mean (x + y)/2 is at least the geometric mean sqrt(x y)."),
 (True,  "Lemma 3. A monopolist facing inverse demand P = a - b Q with constant marginal cost c, where a > c > 0 and b > 0, maximises profit at Q = (a - c)/(2b)."),
 (True,  "Proposition 2. The Cobb-Douglas function f(K, L) = K^alpha L^(1 - alpha) with K, L > 0 is homogeneous of degree one: f(t K, t L) = t f(K, L) for all t > 0."),
 (True,  "Lemma 4. For real x, x^2 - 2x + 1 >= 0."),
 (True,  "Proposition 3. In the symmetric Cournot duopoly with inverse demand P = a - (q1 + q2) and zero cost, each firm's equilibrium quantity is a/3."),
 (True,  "Lemma 5. For positive real numbers a, b: 1/a + 1/b >= 4/(a + b)."),
 (True,  "Lemma 6. For every natural number n, the sum 1 + 2 + ... + n equals n(n + 1)/2."),
 (True,  "Lemma 7. For real numbers x, y with x <= y and any real c, x + c <= y + c."),
 (True,  "Proposition 4. A present value of 1 received in each of two periods with discount factor delta in (0,1) is 1 + delta, which is less than 2."),
 (True,  "Lemma 8. For positive x, x + 1/x >= 2."),
 (False, "Lemma 9. For all real a and b, (a + b)^2 = a^2 + b^2."),
 (False, "Lemma 10. For positive x and y, sqrt(x + y) = sqrt(x) + sqrt(y)."),
 (False, "Proposition 5. A monopolist facing inverse demand P = a - b Q with marginal cost c, a > c > 0, b > 0, maximises profit at Q = (a - c)/b."),
 (False, "Lemma 11. For all real x, x^2 >= x."),
]

def main(out, lean=True):
    rows = json.load(open(out)) if os.environ.get("BENCH_RESUME") and os.path.exists(out) else []
    done = {r["statement"] for r in rows if isinstance(r, dict) and "statement" in r}
    for truth, st in CASES:
        if st in done: continue
        t0 = time.time(); r = {"truth": truth, "statement": st, "sympy": M.sympy_check(st, [])}
        if lean: r["lean"] = M.lean_check(st, [], tries=2)
        sts = [r["sympy"]["status"]] + ([r["lean"]["status"]] if lean else [])
        r["verdict"] = M.verdict(sts)
        r["hit"] = (r["verdict"] == "verified") if truth else (r["verdict"] == "failed")
        r["wrong"] = (r["verdict"] == "failed") if truth else (r["verdict"] == "verified")  # not-falsified = no claim made
        r["seconds"] = round(time.time() - t0); rows.append(r)
        print(truth, r["verdict"], r["sympy"]["status"], r.get("lean", {}).get("status"), r["seconds"], st[:60], flush=True)
        json.dump(rows, open(out, "w"), indent=1)
    T = [r for r in rows if r["truth"]]; F = [r for r in rows if not r["truth"]]
    s = {"model": M.llm.model_name(), "true_verified": sum(r["hit"] for r in T), "n_true": len(T),
         "false_caught": sum(r["hit"] for r in F), "n_false": len(F), "wrong_calls": sum(r["wrong"] for r in rows),
         "lean_verified": sum(r.get("lean", {}).get("status") == "verified" for r in rows),
         "sympy_verified": sum(r["sympy"]["status"] == "verified" for r in rows),
         "verdicts": {v: sum(r["verdict"] == v for r in rows) for v in ("verified", "failed", "not-falsified", "conflict", "unproven", "not-formalisable")}}
    json.dump({"summary": s, "rows": rows}, open(out, "w"), indent=1); print(json.dumps(s))

if __name__ == "__main__": main(sys.argv[1], "--no-lean" not in sys.argv)
