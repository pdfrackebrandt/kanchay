"""Frozen catalog of true and false mathematical statements for the maths checker.

Statements are generated from known identities and inequalities, plus
systematic perturbations that make a true claim false. No paper text, no
names, no URLs. Freeze before scoring.

Usage: python3 verify/math_gen.py
"""
from __future__ import annotations

import hashlib, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG_PATH = HERE / "fixtures" / "math_bench" / "catalog_v1.json"
HASH_PATH = HERE / "fixtures" / "math_bench" / "CATALOG_V1.sha256"
VERSION = "math-v1.0"

# Official 16 from bench_math.py, included so one run covers them.
OFFICIAL = [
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


def _pairs():
    return [("a", "b"), ("x", "y"), ("u", "v"), ("p", "q"), ("s", "t"), ("m", "n")]


def generate():
    rows = []

    def add(truth, statement, family, official=False):
        rows.append({
            "id": "M%04d" % (len(rows) + 1),
            "truth": bool(truth),
            "statement": statement,
            "family": family,
            "official": bool(official),
            "version": VERSION,
        })

    for truth, st in OFFICIAL:
        fam = "official_true" if truth else "official_false"
        add(truth, st, fam, official=True)

    # Squares and expansions
    for a, b in _pairs():
        add(True, f"Lemma. For all real {a} and {b}, ({a} + {b})^2 = {a}^2 + 2{a}{b} + {b}^2.", "expansion")
        add(True, f"Lemma. For all real {a} and {b}, ({a} - {b})^2 = {a}^2 - 2{a}{b} + {b}^2.", "expansion")
        add(True, f"Lemma. For all real {a} and {b}, {a}^2 - {b}^2 = ({a} - {b})({a} + {b}).", "expansion")
        add(True, f"Lemma. For all real {a} and {b}, {a}^2 + {b}^2 >= 2{a}{b}.", "quadratic")
        add(True, f"Lemma. For all real {a} and {b}, ({a} + {b})^2 >= 4{a}{b}.", "quadratic")
        add(True, f"Lemma. For all real {a}, {a}^2 >= 0.", "quadratic")
        add(False, f"Lemma. For all real {a} and {b}, ({a} + {b})^2 = {a}^2 + {b}^2.", "expansion_false")
        add(False, f"Lemma. For all real {a} and {b}, ({a} - {b})^2 = {a}^2 + 2{a}{b} + {b}^2.", "expansion_false")
        add(False, f"Lemma. For all real {a} and {b}, {a}^2 + {b}^2 >= 3{a}{b}.", "quadratic_false")
        add(False, f"Lemma. For all real {a} and {b}, {a}^2 + {b}^2 <= 2{a}{b}.", "quadratic_false")
        add(False, f"Lemma. For all real {a}, {a}^2 >= {a}.", "quadratic_false")
        add(False, f"Lemma. For all real {a}, {a}^2 + 1 <= 0.", "quadratic_false")

    # Completing the square / shifted quadratics
    for x, c in [("x", 1), ("x", 2), ("y", 1), ("z", 3), ("t", 4), ("w", 5)]:
        add(True, f"Lemma. For every real {x}, {x}^2 - {2*c}{x} + {c*c} >= 0.", "completed_square")
        add(True, f"Lemma. For every real {x}, ({x} - {c})^2 >= 0.", "completed_square")
        add(False, f"Lemma. For every real {x}, {x}^2 - {2*c}{x} + {c*c} <= 0.", "completed_square_false")
        add(False, f"Lemma. For every real {x}, ({x} - {c})^2 <= -1.", "completed_square_false")

    # AM-GM and harmonic
    for a, b in _pairs():
        add(True, f"Proposition. For positive {a} and {b}, ({a} + {b})/2 >= sqrt({a} {b}).", "amgm")
        add(True, f"Proposition. For positive {a} and {b}, 1/{a} + 1/{b} >= 4/({a} + {b}).", "harmonic")
        add(True, f"Lemma. For positive {a}, {a} + 1/{a} >= 2.", "amgm")
        add(False, f"Proposition. For positive {a} and {b}, ({a} + {b})/2 <= sqrt({a} {b}).", "amgm_false")
        add(False, f"Proposition. For positive {a} and {b}, 1/{a} + 1/{b} <= 2/({a} + {b}).", "harmonic_false")
        add(False, f"Lemma. For positive {a}, {a} + 1/{a} <= 1.", "amgm_false")
        add(False, f"Lemma. For positive {a} and {b}, sqrt({a} + {b}) = sqrt({a}) + sqrt({b}).", "sqrt_false")

    # Three-variable AM-GM and expansions
    for a, b, c in [("a", "b", "c"), ("x", "y", "z"), ("p", "q", "r")]:
        add(True, f"Lemma. For all real {a}, {b}, {c}, ({a} + {b} + {c})^2 = {a}^2 + {b}^2 + {c}^2 + 2{a}{b} + 2{a}{c} + 2{b}{c}.", "expansion")
        add(True, f"Proposition. For positive {a}, {b}, {c}, ({a} + {b} + {c})/3 >= ({a}{b}{c})^(1/3).", "amgm")
        add(False, f"Lemma. For all real {a}, {b}, {c}, ({a} + {b} + {c})^2 = {a}^2 + {b}^2 + {c}^2.", "expansion_false")
        add(False, f"Proposition. For positive {a}, {b}, {c}, ({a} + {b} + {c})/3 <= ({a}{b}{c})^(1/3).", "amgm_false")

    # Cauchy and related
    for a, b, c, d in [("a", "b", "c", "d"), ("w", "x", "y", "z")]:
        add(True, f"Lemma. For all real {a}, {b}, {c}, {d}, ({a}^2 + {b}^2)({c}^2 + {d}^2) >= ({a}{c} + {b}{d})^2.", "cauchy")
        add(False, f"Lemma. For all real {a}, {b}, {c}, {d}, ({a}^2 + {b}^2)({c}^2 + {d}^2) <= ({a}{c} + {b}{d})^2.", "cauchy_false")

    # Order
    for x, y in _pairs():
        add(True, f"Lemma. For real {x}, {y} with {x} <= {y} and any real c, {x} + c <= {y} + c.", "order")
        add(True, f"Lemma. For real {x}, {y} with {x} <= {y} and any c >= 0, c{x} <= c{y}.", "order")
        add(False, f"Lemma. For real {x}, {y} with {x} <= {y} and any real c, {x} + c >= {y} + c.", "order_false")
        add(False, f"Lemma. For real {x}, {y} with {x} <= {y} and any c >= 0, c{x} >= c{y} + 1.", "order_false")

    # Finite sums
    add(True, "Lemma. For every natural number n, the sum 1 + 2 + ... + n equals n(n + 1)/2.", "sum")
    add(True, "Lemma. For every natural number n, the sum of the first n odd numbers 1 + 3 + ... + (2n - 1) equals n^2.", "sum")
    add(True, "Lemma. For every natural number n, 1^2 + 2^2 + ... + n^2 equals n(n + 1)(2n + 1)/6.", "sum")
    add(True, "Lemma. For every natural number n, 1^3 + 2^3 + ... + n^3 equals (n(n + 1)/2)^2.", "sum")
    add(True, "Lemma. For every natural number n, the geometric sum 1 + 2 + 4 + ... + 2^n equals 2^(n + 1) - 1.", "sum")
    add(False, "Lemma. For every natural number n, the sum 1 + 2 + ... + n equals n(n + 1)/3.", "sum_false")
    add(False, "Lemma. For every natural number n, 1^2 + 2^2 + ... + n^2 equals n^2 (n + 1)/2.", "sum_false")
    add(False, "Lemma. For every natural number n, 1^3 + 2^3 + ... + n^3 equals n^3.", "sum_false")
    add(False, "Lemma. For every natural number n, 1 + 2 + 4 + ... + 2^n equals 2^n.", "sum_false")

    # Trig and exp (kept elementary)
    add(True, "Lemma. For every real x, sin(x)^2 + cos(x)^2 = 1.", "trig")
    add(True, "Lemma. For every real x, cos(x)^2 - sin(x)^2 = cos(2x).", "trig")
    add(True, "Lemma. For every real x, exp(x) >= 1 + x.", "exp")
    add(True, "Lemma. For every real x, exp(x) > 0.", "exp")
    add(False, "Lemma. For every real x, sin(x)^2 + cos(x)^2 = 0.", "trig_false")
    add(False, "Lemma. For every real x, exp(x) <= 1 + x.", "exp_false")
    add(False, "Lemma. For every real x, exp(x) < 0.", "exp_false")

    # Economics
    add(True, "Lemma. A monopolist facing inverse demand P = a - b Q with constant marginal cost c, where a > c > 0 and b > 0, maximises profit at Q = (a - c)/(2b).", "monopoly")
    add(True, "Lemma. A monopolist facing inverse demand P = a - b Q with constant marginal cost c, where a > c > 0 and b > 0, maximises profit at a price P = (a + c)/2.", "monopoly")
    add(True, "Proposition. The Cobb-Douglas function f(K, L) = K^alpha L^(1 - alpha) with K, L > 0 and 0 < alpha < 1 is homogeneous of degree one: f(t K, t L) = t f(K, L) for all t > 0.", "homogeneity")
    add(True, "Proposition. The function f(K, L) = K^2 L^2 with K, L > 0 is homogeneous of degree four: f(t K, t L) = t^4 f(K, L) for all t > 0.", "homogeneity")
    add(True, "Proposition. In the symmetric Cournot duopoly with inverse demand P = a - (q1 + q2) and zero cost, each firm's equilibrium quantity is a/3.", "cournot")
    add(True, "Proposition. In the symmetric Cournot duopoly with inverse demand P = a - (q1 + q2) and zero cost, the equilibrium price is a/3.", "cournot")
    add(True, "Proposition. A present value of 1 received in each of two periods with discount factor delta in (0,1) is 1 + delta, which is less than 2.", "discount")
    add(True, "Lemma. For a discount factor delta in (0,1), the infinite geometric present value 1 + delta + delta^2 + ... equals 1/(1 - delta).", "discount")
    add(False, "Lemma. A monopolist facing inverse demand P = a - b Q with marginal cost c, a > c > 0, b > 0, maximises profit at Q = (a - c)/b.", "monopoly_false")
    add(False, "Lemma. A monopolist facing inverse demand P = a - b Q with marginal cost c, a > c > 0, b > 0, maximises profit at Q = (a - c)/(4b).", "monopoly_false")
    add(False, "Proposition. The Cobb-Douglas function f(K, L) = K^alpha L^(1 - alpha) with K, L > 0 is homogeneous of degree two: f(t K, t L) = t^2 f(K, L) for all t > 0.", "homogeneity_false")
    add(False, "Proposition. In the symmetric Cournot duopoly with inverse demand P = a - (q1 + q2) and zero cost, each firm's equilibrium quantity is a/2.", "cournot_false")
    add(False, "Proposition. A present value of 1 received in each of two periods with discount factor delta in (0,1) is 1 + delta, which is greater than 2.", "discount_false")
    add(False, "Lemma. For a discount factor delta in (0,1), 1 + delta + delta^2 + ... equals 1/(1 + delta).", "discount_false")

    # More coefficient perturbations of the 2ab inequality
    for k in (1, 2, 4, 5):
        #  a^2 + b^2 >= k ab  is true for k <= 2, false for k > 2
        for a, b in [("a", "b"), ("x", "y")]:
            truth = k <= 2
            add(truth, f"Lemma. For all real {a} and {b}, {a}^2 + {b}^2 >= {k}{a}{b}.",
                "quadratic" if truth else "quadratic_false")

    # Log / positivity (elementary)
    add(True, "Lemma. For positive x and y, log(x y) = log(x) + log(y).", "log")
    add(True, "Lemma. For positive x and t > 0, log(x^t) = t log(x).", "log")
    add(False, "Lemma. For positive x and y, log(x + y) = log(x) + log(y).", "log_false")
    add(False, "Lemma. For positive x and t > 0, log(x^t) = log(x) + t.", "log_false")

    # More letters for the core quadratic and expansion families
    for a, b in [("c", "d"), ("r", "s"), ("alpha", "beta"), ("k", "ell")]:
        add(True, f"Lemma. For all real {a} and {b}, ({a} + {b})^2 = {a}^2 + 2*{a}*{b} + {b}^2.", "expansion")
        add(True, f"Lemma. For all real {a} and {b}, {a}^2 + {b}^2 >= 2*{a}*{b}.", "quadratic")
        add(True, f"Lemma. For positive {a} and {b}, ({a} + {b})/2 >= sqrt({a}*{b}).", "amgm")
        add(True, f"Lemma. For positive {a}, {a} + 1/{a} >= 2.", "amgm")
        add(False, f"Lemma. For all real {a} and {b}, ({a} + {b})^2 = {a}^2 + {b}^2.", "expansion_false")
        add(False, f"Lemma. For all real {a} and {b}, {a}^2 + {b}^2 >= 5*{a}*{b}.", "quadratic_false")
        add(False, f"Lemma. For positive {a} and {b}, ({a} + {b})/2 <= sqrt({a}*{b}).", "amgm_false")
        add(False, f"Lemma. For positive {a}, {a} + 1/{a} <= 0.", "amgm_false")

    # Linear inequalities and rearrangements
    for a, b in [("a", "b"), ("x", "y"), ("u", "v"), ("p", "q")]:
        add(True, f"Lemma. For real {a} >= 0 and {b} >= 0, {a}*{b} <= (({a} + {b})/2)^2.", "rearrange")
        add(True, f"Lemma. For real {a} and {b}, ({a} + {b})^2 <= 2*{a}^2 + 2*{b}^2.", "rearrange")
        add(True, f"Lemma. For real {a} and {b}, |{a} + {b}| <= |{a}| + |{b}|.", "triangle")
        add(True, f"Lemma. For real {a} and {b}, |{a}*{b}| = |{a}| |{b}|.", "triangle")
        add(False, f"Lemma. For real {a} and {b}, ({a} + {b})^2 >= 2*{a}^2 + 2*{b}^2 + 1.", "rearrange_false")
        add(False, f"Lemma. For real {a} and {b}, |{a} + {b}| >= |{a}| + |{b}|.", "triangle_false")

    # Integer / natural comparisons
    for n in ("n", "k", "m"):
        add(True, f"Lemma. For every natural number {n}, 2^{n} >= {n} + 1.", "integer")
        add(True, f"Lemma. For every natural number {n} >= 1, {n}! >= 1.", "integer")
        add(True, f"Lemma. For every integer {n}, {n}({n} + 1) is even.", "integer")
        add(False, f"Lemma. For every natural number {n}, 2^{n} <= {n}.", "integer_false")
        add(False, f"Lemma. For every integer {n}, {n}({n} + 1) is odd.", "integer_false")

    # More monopoly / CES-style true and false variants
    add(True, "Lemma. With inverse demand P = a - Q and marginal cost c, a > c > 0, a uniform-price monopolist chooses Q = (a - c)/2.", "monopoly")
    add(True, "Lemma. For a competitive firm with inverse demand P = a - b Q taken as given at price P, and constant marginal cost c, supply is positive only if P >= c.", "competition")
    add(True, "Proposition. The function f(x) = x^alpha with x > 0 and 0 < alpha < 1 is strictly concave.", "concavity")
    add(True, "Proposition. The function f(x) = x^2 is convex on the real line.", "concavity")
    add(False, "Lemma. With inverse demand P = a - Q and marginal cost c, a > c > 0, a uniform-price monopolist chooses Q = a - c.", "monopoly_false")
    add(False, "Proposition. The function f(x) = x^alpha with x > 0 and 0 < alpha < 1 is strictly convex.", "concavity_false")
    add(False, "Proposition. The function f(x) = x^2 is concave on the real line.", "concavity_false")

    # Bernoulli / (1+x)^n lower bound, n = 2,3,4
    for n in (2, 3, 4, 5):
        add(True, f"Lemma. For every real x >= -1, (1 + x)^{n} >= 1 + {n}x.", "bernoulli")
        add(False, f"Lemma. For every real x >= -1, (1 + x)^{n} <= 1 + {n}x.", "bernoulli_false")

    return rows


def catalog_stats(rows):
    return {
        "n": len(rows),
        "n_true": sum(1 for r in rows if r["truth"]),
        "n_false": sum(1 for r in rows if not r["truth"]),
        "n_official": sum(1 for r in rows if r.get("official")),
        "families": sorted({r["family"] for r in rows}),
    }


def canonical_bytes(rows):
    payload = {"version": VERSION, "cases": rows}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def catalog_hash(rows):
    return hashlib.sha256(canonical_bytes(rows)).hexdigest()


def freeze(path=None, hash_path=None):
    rows = generate()
    path = Path(path or CATALOG_PATH)
    hash_path = Path(hash_path or HASH_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = catalog_hash(rows)
    payload = {"version": VERSION, "sha256": digest, "stats": catalog_stats(rows), "cases": rows}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    hash_path.write_text(digest + "\n")
    return digest, catalog_stats(rows), path


def load_frozen(path=None, hash_path=None):
    path = Path(path or CATALOG_PATH)
    hash_path = Path(hash_path or HASH_PATH)
    payload = json.loads(path.read_text())
    rows = payload["cases"]
    digest = catalog_hash(rows)
    recorded = (hash_path.read_text().strip() if hash_path.exists() else payload.get("sha256"))
    if digest != recorded:
        raise RuntimeError("math catalog hash mismatch")
    return payload


if __name__ == "__main__":
    digest, stats, path = freeze()
    print(json.dumps({"sha256": digest, "path": str(path), **{k: stats[k] for k in ("n", "n_true", "n_false", "n_official")}}, indent=2))
