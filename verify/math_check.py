"""MATH check: extract theorem-like statements from the paper text, check symbolic ones with sympy,
attempt Lean 4 + Mathlib for up to N core lemmas. Usage: math_check.py paper.txt out.json"""
import json, os, re, subprocess, sys, tempfile, random
import sympy as sp
from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application
sys.path.insert(0, os.path.dirname(__file__))
import llm, sandbox, shutil

LEAN_PROJECT = os.environ.get("VERIFY_LEAN_PROJECT", "")
N_LEAN = int(os.environ.get("VERIFY_N_LEAN", "2"))
MAX_STMTS = int(os.environ.get("VERIFY_MAX_STMTS", "8"))
HEAD = re.compile(r"^\s*(Theorem|Lemma|Proposition|Corollary|Claim|Result|Assumption|Definition)\s*([A-Z]?\d+(\.\d+)*)?\b", re.M)
SAFE = re.compile(r"^[A-Za-z0-9_+\-*/^(). ,]*$")
# Names a model may use in a claim. global_dict also holds Integer, Float, Rational, Symbol, Function.
_ALLOWED = {"sqrt", "log", "exp", "Abs", "Min", "Max", "sin", "cos", "tan", "pi", "E"}
_SCI = re.compile(r"(?<![A-Za-z_])(?:\d+\.\d*|\.\d+|\d+)[eE][+-]?\d+")

def _expr_names(s):
    """Names in s, after scientific literals are stripped so the e in 1e-3 is not a name."""
    return re.findall(r"[A-Za-z_]\w*", _SCI.sub(" ", s))

def _unknown_names(s, declared):
    allow = set(declared) | _ALLOWED
    return [n for n in _expr_names(s) if n not in allow]

def _parse_globals():
    return {"sqrt": sp.sqrt, "log": sp.log, "exp": sp.exp, "Abs": sp.Abs, "Min": sp.Min, "Max": sp.Max,
            "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "pi": sp.pi, "E": sp.E,
            "Integer": sp.Integer, "Float": sp.Float, "Rational": sp.Rational, "Symbol": sp.Symbol, "Function": sp.Function}

def author_names(text):
    head = text.split("Abstract")[0][:1500]
    return [w for w in re.findall(r"\b[A-Z][a-zé'´\-]+(?:-[A-Z][a-z]+)?\b", head)]

def extract(text):
    out = []
    for m in HEAD.finditer(text):
        if m.group(1) in ("Definition", "Assumption"):
            continue
        body = text[m.start(): m.start() + 1500]
        stop = re.search(r"\n\s*(Proof\b|\n\n\n)", body)
        body = body[: stop.start()] if stop else body[:900]
        label = (m.group(1) + " " + (m.group(2) or "")).strip()
        if m.group(2) and not any(o["label"] == label for o in out):
            out.append({"label": label, "statement": re.sub(r"\s+", " ", body).strip()[:900]})
    return out[:MAX_STMTS]

def first_json(s):
    m = re.search(r"\{.*\}", s, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None

def sympy_check(st, names):
    """A counterexample is only reported ('failed') when two independently worded translations both yield one:
    a single mistranslation (e.g. dropping t inside f(tK, tL)) must not accuse a true statement."""
    r = _sympy_once(st, names)
    if r["status"] != "failed": return r
    for temp in (0.0, 0.4):  # a second translation that cannot be parsed is no evidence either way: try once more
        r2 = _sympy_once(st, names, CAREFUL, temp)
        if r2["status"] != "not-formalisable": break
    if r2["status"] == "failed":
        r["second_translation"] = r2.get("claim"); return r
    return {"status": "unproven", "method": "sympy: translations disagree", "claim": r.get("claim"), "claim2": r2.get("claim"),
            "why": "first translation had a counterexample, an independent second translation did not (%s)" % r2["status"]}

CAREFUL = ("Be literal: substitute every argument exactly as written (e.g. g(2 x) means replacing x by 2*x inside the definition of g), "
           "expand definitions in both sides, and keep every stated condition.\n")

def _sympy_once(st, names, extra="", temp=0.0):
    p = (extra + "You translate one mathematical statement from an economics paper into a sympy-checkable claim.\n"
         "If the statement is an algebraic identity or inequality between explicit expressions, reply ONLY JSON: "
         '{"symbolic": true, "symbols": {"x": "positive"}, "lhs": "...", "rel": "==|<=|>=|<|>", "rhs": "...", "conditions": ["x>y"]}\n'
         "Each symbol's domain is exactly one word: positive, nonnegative or real. Use Python/sympy syntax (** for powers). If it is existential, measure-theoretic, about algorithms, "
         'probability spaces or otherwise not an explicit expression claim, reply ONLY {"symbolic": false, "why": "..."}.\n\n'
         "Statement:\n" + llm.blind(st, names))
    j = first_json(llm.ask(p, temperature=temp))
    if not j or not j.get("symbolic"):
        return {"status": "not-formalisable", "method": "sympy", "why": (j or {}).get("why", "model gave no symbolic form")}
    try:
        for k in ("lhs", "rhs"):
            if not SAFE.match(j[k]) or "__" in j[k]: return {"status": "not-formalisable", "method": "sympy", "why": "unsafe expression rejected"}
        def _dom(a):  # strongest stated domain; a copied template like "positive|real" is read as positive
            a = str(a).lower()
            return next(({k: True} for k in ("positive", "nonnegative", "real") if k in a), {})
        syms = {n: sp.Symbol(n, **_dom(a))
                for n, a in j.get("symbols", {}).items() if re.match(r"^[A-Za-z_]\w*$", n)}
        for s in (j["lhs"], j["rhs"], *j.get("conditions", [])):
            if _unknown_names(s, syms): return {"status": "not-formalisable", "method": "sympy", "why": "unknown name"}
        tr = standard_transformations + (implicit_multiplication_application,)
        gd = _parse_globals()
        L = parse_expr(j["lhs"].replace("^", "**"), local_dict=syms, global_dict=gd, transformations=tr)
        R = parse_expr(j["rhs"].replace("^", "**"), local_dict=syms, global_dict=gd, transformations=tr)
        conds = [parse_expr(c.replace("^", "**"), local_dict=syms, global_dict=gd, transformations=tr)
                 for c in j.get("conditions", []) if SAFE.match(c.replace(">", "").replace("<", "").replace("=", ""))]
    except Exception as e:
        return {"status": "not-formalisable", "method": "sympy", "why": "parse error: %s" % e, "claim": j}
    rel = j.get("rel", "==")
    # written sides (not evaluated srepr: x+1e-3 and x+0.001 fold to the same tree)
    def _written(s):
        return re.sub(r"\s+", "", str(s).replace("^", "**"))
    fs = L.free_symbols | R.free_symbols
    if conds: fs = fs | set().union(*[c.free_symbols for c in conds])
    if _written(j["lhs"]) == _written(j["rhs"]) or not fs:
        return {"status": "not-formalisable", "method": "sympy", "why": "vacuous translation", "claim": j}
    if rel == "==" and sp.simplify(L - R) == 0:
        return {"status": "verified", "method": "sympy.simplify", "claim": j}
    if rel in ("<=", ">=") and not conds:  # proof via sympy's sign assumptions on rewritten forms (no side conditions)
        d = (L - R) if rel == ">=" else (R - L)
        for form in (d, sp.factor(d), sp.simplify(d), sp.together(d), sp.factor(sp.together(d))):
            try:
                if form.is_nonnegative is True:
                    return {"status": "verified", "method": "sympy sign proof (rewritten difference is provably >= 0)", "claim": j}
            except Exception: pass
    # numeric falsification on random points satisfying stated conditions
    fs = list((L - R).free_symbols | set().union(*[c.free_symbols for c in conds]) if conds else (L - R).free_symbols)
    ok_pts = 0
    rng = random.Random(0)
    for _ in range(4000):
        pt = {s: (rng.uniform(0.01, 10) if (s.is_positive or s.is_nonnegative) else rng.uniform(-10, 10)) for s in fs}
        try:
            if conds and not all(bool(c.subs(pt)) for c in conds): continue
            d = float((L - R).subs(pt)); rv = float(R.subs(pt))
        except Exception:  # complex or undefined at this point (e.g. a non-integer power of a negative): skip it
            continue
        ok_pts += 1
        bad = {"==": abs(d) > 1e-8 * (1 + abs(rv)), "<=": d > 1e-9, ">=": d < -1e-9, "<": d >= 0, ">": d <= 0}[rel]
        if bad:
            return {"status": "failed", "method": "sympy numeric counterexample", "claim": j,
                    "counterexample": {str(k): v for k, v in pt.items()}, "note": "check the translation before trusting this"}
        if ok_pts >= 500: break
    if ok_pts == 0:
        return {"status": "not-formalisable", "method": "sympy", "why": "no admissible test points", "claim": j}
    return {"status": "not-falsified", "method": "sympy numeric (%d points; not a proof)" % ok_pts, "claim": j}

LEAN_REJECT = re.compile(
    r"#eval\b|run_cmd\b|\binitialize\b|\belab\b|\bmacro\b|\bsyntax\b|\bnotation\b|"
    r"\binstance\b|\baxiom\b|\bnative_decide\b|\bsorryAx\b|\bunsafe\b|\bimplemented_by\b|"
    r"\bsorry\b|\badmit\b")
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

def _lean_rejected(s):
    return bool(LEAN_REJECT.search(s or ""))

def _thm_name(head):
    m = re.search(r"\b(?:theorem|lemma)\s+([A-Za-z_][\w']*)", head)
    return m.group(1) if m else None

def _clean_head(raw):
    """Keep only import Mathlib and the first theorem/lemma, cut at := by. Drop any preamble."""
    m = re.search(r"\b(?:theorem|lemma)\b", raw)
    if not m: return None
    thm = re.split(r":=\s*by\b|:=", raw[m.start():])[0].rstrip() + " := by"
    return "import Mathlib\n\n" + thm

def _split_conclusion(head):
    body = head[:-6].rstrip() if head.rstrip().endswith(":= by") else head
    depth, cut = 0, None
    for i, ch in enumerate(body):
        if ch in "([{": depth += 1
        elif ch in ")]}": depth -= 1
        elif ch == ":" and depth == 0: cut = i
    if cut is None: return None, None
    return body[:cut], body[cut + 1:].strip()

def _with_goal(head, goal):
    prefix, _ = _split_conclusion(head)
    if prefix is None: return None
    return prefix.rstrip() + " : " + goal + " := by"

def _proof_body(reply):
    m = re.search(r":=\s*by\b", reply)
    return None if not m else reply[m.end():]

def _axiom_set(err, name):
    if not name or not err: return None
    if re.search(r"'%s' does not depend on any axioms" % re.escape(name), err):
        return set()
    m = re.search(r"'%s' depends on axioms:\s*\[([^\]]*)\]" % re.escape(name), err)
    if not m: return None
    return {a.strip() for a in m.group(1).split(",") if a.strip()}

def _lean_file(head, body, name):
    code = head.rstrip() + "\n" + (body or "").lstrip("\n")
    if name: code = code.rstrip() + "\n\n#print axioms %s\n" % name
    return code

def _lean_ro():
    ro = [LEAN_PROJECT]
    for p in (os.environ.get("ELAN_HOME", ""), os.path.expanduser("~/.elan"),
              os.path.dirname(shutil.which("lake") or ""), os.path.dirname(shutil.which("lean") or "")):
        if p: ro.append(p)
    return ro

def _lean_compile(code):
    work = tempfile.mkdtemp(prefix="lean_sb_")
    try:
        path = os.path.join(work, "stmt.lean")
        open(path, "w").write(code)
        wrapped = sandbox.wrap(["lake", "env", "lean", path], work, ro=_lean_ro(), cpu_seconds=900)
        p = subprocess.run(wrapped, cwd=LEAN_PROJECT or work, capture_output=True, text=True,
                           timeout=900, env=sandbox.sandbox_env())
        err = p.stdout + p.stderr
        ok = p.returncode == 0 and not re.search(r"\berror\b", err)
        ax = _axiom_set(err, _thm_name(code)) if ok else None
        if ok and (ax is None or not ax <= ALLOWED_AXIOMS):
            return False, err, ax
        return ok, err, ax
    except subprocess.TimeoutExpired:
        return False, "timeout", None
    finally:
        shutil.rmtree(work, ignore_errors=True)

def portfolio(stmt):
    """Fixed, generic automation (no model, not tuned per case): simp/ring/field_simp/linarith/positivity, sqrt and
    division normal forms, induction for sums, then nlinarith with square hints over the binder variables (last, since
    a heartbeat timeout cannot be caught by `first`)."""
    vs, nats = [], []
    for grp, ty in re.findall(r"\(([^():]+):\s*(ℝ|Real|ℕ|Nat|ℚ|ℤ)\s*\)", stmt):
        names = [v for v in grp.split() if re.match(r"^[A-Za-zα-ωΑ-Ω_][\w']*$", v)]
        vs += names; nats += names if ty in ("ℕ", "Nat") else []
    vs = list(dict.fromkeys(vs))[:4]
    pos = re.findall(r"\((\w+)\s*:\s*0\s*<\s*[^()]+\)", stmt)[:3]
    hints = [f"sq_nonneg ({a} - {b})" for i, a in enumerate(vs) for b in vs[i + 1:]] + [f"sq_nonneg ({a} - 1)" for a in vs]
    hints += [f"mul_pos {a} {b}" for i, a in enumerate(pos) for b in pos[i + 1:]] + pos
    h = ", ".join(hints)
    ge = "(try rw [ge_iff_le])"
    alts = ["(intros; ring_nf; done)", "(intros; norm_num; done)", "(intros; simp; done)", "(intros; linarith)",
            "(intros; positivity)", "(intros; field_simp; ring_nf; done)",
            f"(intros; {ge}; apply Real.sqrt_le_iff.mpr; constructor <;> nlinarith [{h}, Real.sqrt_nonneg 0])",
            f"(intros; {ge}; rw [Real.le_sqrt (by positivity) (by positivity)]; nlinarith [{h}])"]
    for v in nats[:1]:
        alts.append(f"(induction {v} with\n    | zero => simp\n    | succ k ih => rw [Finset.sum_range_succ, ih]; push_cast; ring)")
        alts.append(f"(induction {v} with\n    | zero => simp\n    | succ k ih => simp only [Finset.sum_range_succ] at *; push_cast at *; nlinarith [ih])")
    alts += [f"(intros; {ge}; rw [← sub_nonneg]; field_simp; {ge}; rw [le_div_iff₀ (by positivity)]; nlinarith [{h}])",
             f"(intros; {ge}; rw [div_add_div _ _ (by positivity) (by positivity), div_le_div_iff₀ (by positivity) (by positivity)]; nlinarith [{h}])",
             f"(intros; {ge}; rw [le_div_iff₀ (by positivity)]; nlinarith [{h}])",
             f"(intros; {ge}; rw [div_le_iff₀ (by positivity)]; nlinarith [{h}])",
             f"(intros; field_simp; {ge}; rw [le_div_iff₀ (by positivity)]; nlinarith [{h}])",
             f"(intros; field_simp; {ge}; rw [div_le_iff₀ (by positivity)]; nlinarith [{h}])",
             f"(intros; field_simp; nlinarith [{h}])",
             f"(intros; nlinarith [{h}])"]
    alts = [a[:-1] + "; done)" if not a.endswith("done)") else a for a in alts]
    return "\n  first\n  | " + "\n  | ".join(alts) + "\n"

def lean_check(st, names, tries=2):
    if not LEAN_PROJECT:
        return {"status": "not-formalisable", "method": "lean", "why": "no Lean project configured"}
    sp_ = ("Formalise this statement from an economics paper as ONE Lean 4 Mathlib theorem STATEMENT, without a proof. "
           "Use ℝ for real numbers and named hypotheses as binders, e.g. `theorem t (x y : ℝ) (hx : 0 < x) : x + y ≥ y := by`. "
           "Lean 4 syntax only (never `begin`/`end`). Keep every assumption the statement gives and add none. "
           "If it cannot be stated faithfully, reply only NOT_FORMALISABLE: <reason>. Reply with one ```lean block containing "
           "`import Mathlib` and the theorem line ending in `:= by`.\n\nStatement:\n" + llm.blind(st, names))
    r = llm.ask(sp_)
    if "NOT_FORMALISABLE" in r and "```" not in r:
        return {"status": "not-formalisable", "method": "lean", "why": r.strip()[:300]}
    m = re.search(r"```(?:lean4?)?\n(.*?)```", r, re.S)
    if not m: return {"status": "not-formalisable", "method": "lean", "why": "model gave no Lean statement"}
    head = _clean_head(m.group(1))
    if not head:
        return {"status": "not-formalisable", "method": "lean", "why": "model gave no Lean statement"}
    name = _thm_name(head)
    if _lean_rejected(head) or not name:
        return {"status": "unproven", "method": "lean", "why": "rejected Lean construct" if _lean_rejected(head) else "no theorem name"}
    _, concl = _split_conclusion(head)
    if concl == "True":
        return {"status": "unproven", "method": "lean", "why": "conclusion is True"}
    false_head = _with_goal(head, "False")
    if false_head:
        fcode = _lean_file(false_head, portfolio(false_head), name)
        ok_f, err_f, _ = _lean_compile(fcode)
        if ok_f:
            return {"status": "unproven", "method": "lean", "why": "hypotheses are contradictory", "lean": fcode}
    code = _lean_file(head, portfolio(head), name); ok, err, ax = _lean_compile(code)
    if ok: return {"status": "verified", "method": "lean4+mathlib compiled (fixed tactic portfolio)", "lean": code,
                   "axioms": sorted(ax), "note": "proof compiles; statement fidelity to the paper must be checked by a human"}
    base = ("Prove this Lean 4 Mathlib theorem. Lean 4 tactic syntax only (`by` blocks; never `begin`/`end`); no sorry/admit/axiom. "
            "Do not change the statement. Reply with one ```lean block containing the whole file.\n\n```lean\n" + head + "\n  sorry\n```")
    prompt, code2, log = base, "", [err[-800:]]
    for t in range(tries):
        r = llm.ask(prompt); m = re.search(r"```(?:lean4?)?\n(.*?)```", r, re.S)
        if not m: log.append("no code block"); continue
        code2 = m.group(1)
        body = _proof_body(code2)
        if body is None:
            log.append("no := by body"); continue
        if _lean_rejected(head) or _lean_rejected(code2) or _lean_rejected(body) or re.search(r"^\s*begin\b", code2, re.M):
            log.append("used a rejected Lean construct or Lean 3 syntax"); prompt = base + "\n\nNot allowed: sorry/admit/axiom, #eval, notation, native_decide, or begin/end (Lean 3)."; continue
        assembled = _lean_file(head, body, name)
        ok, err, ax = _lean_compile(assembled)
        if ok: return {"status": "verified", "method": "lean4+mathlib compiled (model-written proof)", "lean": assembled, "axioms": sorted(ax), "attempts": t + 1,
                       "note": "proof compiles; statement fidelity to the paper must be checked by a human"}
        log.append(err[-800:]); prompt = base + "\n\nYour previous attempt:\n```lean\n" + code2 + "\n```\nLean errors:\n" + err[-1500:] + "\nFix it."
    return {"status": "unproven", "method": "lean4+mathlib", "why": "no proof compiled (portfolio + %d model attempts); this is not evidence the statement is false" % tries,
            "last_error": log[-1] if log else "", "lean": code2 or head}

def verdict(sts):
    """'failed' only on a sympy counterexample; a Lean proof that did not compile is 'unproven', never 'failed'.
    'conflict' when one checker verified and another found a counterexample."""
    if "verified" in sts and "failed" in sts: return "conflict"
    if "verified" in sts: return "verified"
    if "failed" in sts: return "failed"
    if "not-falsified" in sts: return "not-falsified"
    if "unproven" in sts: return "unproven"
    return "not-formalisable"

def main(txt, out):
    text = open(txt, errors="ignore").read()
    names = author_names(text)
    stmts = extract(text)
    res = []
    for i, s in enumerate(stmts):
        r = {"label": s["label"], "statement": s["statement"], "sympy": sympy_check(s["statement"], names)}
        res.append(r)
    # Lean on up to N_LEAN statements, symbolic ones first
    order = sorted(range(len(res)), key=lambda i: res[i]["sympy"]["status"] == "not-formalisable")
    for i in order[:N_LEAN]:
        res[i]["lean"] = lean_check(res[i]["statement"], names)
    for r in res:
        sts = [r["sympy"]["status"]] + ([r["lean"]["status"]] if "lean" in r else [])
        r["status"] = verdict(sts)
    json.dump({"model": llm.model_name(), "n_statements": len(res), "statements": res}, open(out, "w"), indent=1)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
