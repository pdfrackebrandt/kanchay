"""formal-v3: formal-v2 plus three dev-tuned changes, applied as wrappers so frozen files stay unchanged.
1. Paper definitions: the formalizer and both faithfulness judges also see where the claim's notions are introduced in the
   paper's LaTeX source (v3/defs.py). The back-translator still sees only the Lean code.
2. Error-class repair hints: Lean elaboration errors are fed back with a short fix hint per error class, and unknown dotted
   Mathlib names get close-match suggestions from a public premise-search service (cached, rate-limited, fail-soft).
3. Roundtrip semantic repair: when the gate rejects an elaborating, non-vacuous statement, a critic that is not one of the
   gating judges lists discrepancies against the paper, the formalizer restates, and the full gate runs again (2 rounds).
   Acceptance is still decided by the two independent judges and the kernel checks.
4. Binding audit: a statement the judges pass must also pass a third model family used neither in the gate nor as critic
   (fails closed when that model is unavailable).
Usage: formalize_v3.py SET.json OUT_DIR [arxiv ...]"""
import hashlib, json, os, re, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "v3"))
import formalize_v2 as V2
import formalize as F
import models, lean_repl
import defs

F.VERSION = "formal-v3"
SRC_DIR = os.environ.get("FORMAL_SRC_DIR", "/work/lean_eval/arx/src")
REPAIR_ROUNDS = int(os.environ.get("FORMAL_REPAIR_ROUNDS", "2"))
REPAIR_TRIES = int(os.environ.get("FORMAL_REPAIR_TRIES", "3"))
CRITIC_DEFAULT = "openrouter:google/gemma-4-31b-it:free,selfhost"
AUDITOR_DEFAULT = "openrouter:inclusionai/ling-3.2-flash:free,openrouter:google/gemma-4-26b-a4b-it:free,openrouter:baidu/ernie-5.5-flash-preview:free"
models.ROLES["critic"] = [s for s in os.environ.get("FORMAL_CRITIC", CRITIC_DEFAULT).split(",") if s]
models.MAX_TOKENS["critic"] = 4000
models.ROLES["auditor"] = [s for s in os.environ.get("FORMAL_AUDITOR", AUDITOR_DEFAULT).split(",") if s]
models.MAX_TOKENS["auditor"] = 8000
DEFS_HEAD = "Definitions and notation from the paper (where the claim's notions are introduced):\n"


JUDGE_CAVEAT = ("\nThe excerpt above was retrieved automatically and may be incomplete or wrong. If the formalization models a notion in a "
                "way that neither the claim nor the excerpt supports, that is a DIVERGE.")


def defs_block(c, judge=False):
    d = c.get("defs") or ""
    return ("\n\n" + DEFS_HEAD + F.quoted(d) + (JUDGE_CAVEAT if judge else "")) if d else ""


def statement_prompt(c, feedback=""):
    p = V2.statement_prompt(c, "")
    head, sep, tail = p.partition("\n\nClaim (")
    p = head + defs_block(c) + sep + tail
    return p + (("\n\n" + feedback) if feedback else "")


_judge_prompt = F.judge_prompt


def judge_prompt(c, other, kind):
    p = _judge_prompt(c, other, kind)
    head, sep, tail = p.partition("\n\nOriginal claim:\n")
    return head + defs_block(c, judge=True) + sep + tail


SEARCH_CACHE = os.environ.get("FORMAL_SEARCH_CACHE", "/work/lean_eval/leansearch_cache.json")
SEARCH_URL = "https://leansearch.net/search"
_last = [0.0]


def _cache():
    try:
        return json.load(open(SEARCH_CACHE))
    except (OSError, ValueError):
        return {}


def premise_search(query):
    """Up to 5 Mathlib declaration names for a query, from cache or the public search service; [] on any failure."""
    cache = _cache()
    if query in cache:
        return cache[query]
    wait = 11.0 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    names = []
    try:
        req = urllib.request.Request(SEARCH_URL, data=json.dumps({"query": [query], "num_results": 5}).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "verify-eval/1.0"})
        res = json.loads(urllib.request.urlopen(req, timeout=20).read())
        for item in (res[0] if res and isinstance(res[0], list) else res):
            r = item.get("result", item) if isinstance(item, dict) else {}
            n = r.get("name")
            if isinstance(n, list):
                n = ".".join(n)
            if n:
                names.append(str(n))
    except Exception:
        return []
    cache = _cache()
    cache[query] = names[:5]
    tmp = SEARCH_CACHE + ".tmp%d" % os.getpid()
    json.dump(cache, open(tmp, "w"))
    os.replace(tmp, SEARCH_CACHE)
    return names[:5]


UNKNOWN = re.compile(r"[Uu]nknown (?:identifier|constant|namespace) [`'‘]?([^\s`'’]+)|The identifier `([^`]+)` is unknown")


def hints(err):
    """Short fix hints for the error classes seen on dev statements."""
    out = []
    names = []
    for m in UNKNOWN.finditer(err):
        n = (m.group(1) or m.group(2) or "").strip(".")
        if n and n not in names:
            names.append(n)
    for n in names[:3]:
        if "." in n:
            sug = [s for s in premise_search(n.replace(".", " ").replace("_", " ")) if s != n]
            out.append("`%s` is not a Mathlib name.%s" % (n, (" Close Mathlib names: " + ", ".join("`%s`" % s for s in sug) + ".") if sug else
                                                         " Use an existing Mathlib name or state the notion as a binder."))
        else:
            out.append("`%s` is unknown. If it is a notion from the paper, add it as an explicit binder of the right type with the "
                       "hypotheses the paper states about it; if it is meant to be a Mathlib name, use the exact Mathlib name." % n)
    if "failed to synthesize" in err:
        out.append("An instance is missing: add instance binders such as `[Fintype S] [DecidableEq S] [LinearOrder α]`, or use a type "
                   "that has the structure (for example `S → ℝ` instead of a Finset for vectors; Finset has no addition).")
    if "stuck" in err and "typeclass" in err:
        out.append("A type is not determined: add type ascriptions so every binder has a concrete type.")
    if re.search(r"unexpected token '(λ|,|begin|assume|at)'|unexpected token 'λ'", err):
        out.append("Use Lean 4 syntax: `fun x => e` (not `λ x, e`), `∀ x, P x`, `∃ x, P x`, `∑ i ∈ s, f i`; no Lean 3 `begin ... end`.")
    elif "unexpected" in err:
        out.append("This is a parse error: check brackets, `fun x => e`, `∀ x ∈ s, P x`, and that every binder is `(x : T)`.")
    if "mismatch" in err and ("Type u" in err or "sort" in err):
        out.append("Universe mismatch: declare every carrier type as `(X : Type)` rather than `Type*` or `Type u`.")
    if "Invalid field" in err or "invalid field" in err:
        out.append("That field or projection does not exist on this type; use a function that exists for it or state the notion as a binder.")
    if "Function expected" in err:
        out.append("A term is applied to arguments but is not a function: declare its type as a function type in the binders.")
    return ("\nFix hints:\n- " + "\n- ".join(out)) if out else ""


def state(repl, c, log, feedback0="", tries=None):
    """v2 statement step with the v3 prompt, error-class hints and an optional opening feedback (used by semantic repair)."""
    tries = tries or F.STATE_TRIES
    feedback, last, st_last = feedback0, "", None
    for t in range(tries):
        r, model = models.call("formalizer", statement_prompt(c, feedback), log, temperature=0.0 if (t == 0 and not feedback0) else 0.7)
        if r is None:
            return {"ok": False, "why": "formalizer unavailable: " + model}
        if "NOT_FORMALISABLE" in r and not F.CODE.search(r):
            return {"ok": False, "why": "model: " + r.strip()[:300], "declined": True}
        m = F.CODE.search(r)
        if not m:
            feedback, last = "Your reply had no ```lean block. Reply with one.", "no code block"
            continue
        pre, head, name = F.split_statement(m.group(1))
        if not head:
            feedback, last = "The block must end with exactly one theorem whose proof is `sorry`.", "no single theorem"
            continue
        body = (pre or "") + "\n" + head.replace(":= by", "")
        if lean_repl.rejected(body):
            bad = sorted(set(x.group(0) for x in lean_repl.REJECT.finditer(body)))
            feedback, last = ("Your previous reply used constructs that are not allowed: %s. Definitions must be complete (no sorry), "
                              "only `import Mathlib`, and no axiom, opaque, notation, macro, syntax or set_option." % ", ".join(bad)), "rejected construct: " + ", ".join(bad)
            continue
        if V2.PLACEHOLDER.search(body):
            feedback, last = ("Your previous reply used a placeholder (a Prop defined as True/False, or `...`). Model the notion "
                              "as an explicit binder with its stated hypotheses instead."), "placeholder definition"
            continue
        ok, err = repl.elaborates((pre + "\n\n" if pre else "") + head)
        if ok:
            st = {"ok": True, "preamble": pre, "head": head, "name": name, "attempts": t + 1, "model": model}
            vac = V2.vacuity(repl, st)
            if not vac:
                return st
            st_last = st
            last = "vacuous: " + vac
            feedback = ("Your previous statement:\n```lean\n%s\n%s\n  sorry\n```\nelaborates but is vacuous (%s). State the claim's actual "
                        "hypotheses and conclusion; the conclusion must say what the paper asserts." % (pre, head, vac))
            continue
        last = err[:1500]
        feedback = ("Your previous statement:\n```lean\n%s\n%s\n  sorry\n```\nLean errors:\n%s%s\nFix the statement (not the meaning)."
                    % (pre, head, err[:1500], hints(err)))
    if st_last is not None:
        st_last["attempts"] = tries
        return st_last
    return {"ok": False, "why": "statement did not elaborate after %d attempts: %s" % (tries, last[:300])}


def critique(c, st, log):
    """Problems a non-gating critic finds between the paper's claim and the Lean statement; [] when it finds none."""
    code = F.strip_lean_comments((st["preamble"] or "") + "\n\n" + st["head"])
    r, model = models.call("critic", judge_prompt(c, code, "direct"), log)
    v = F.parse_verdict(r)
    if not v or v.get("verdict") == "FAITHFUL":
        return [], model
    return [str(p)[:400] for p in (v.get("problems") or [])][:6], model


def semantic_repair(repl, c, st, raw):
    """Up to REPAIR_ROUNDS critic-guided restatements; returns (statement, faithfulness, rounds log)."""
    rounds = []
    for k in range(REPAIR_ROUNDS):
        probs, cm = critique(c, st, raw)
        if not probs:
            rounds.append({"round": k + 1, "critic": cm, "problems": [], "stopped": "critic found no problem"})
            break
        fb = ("Your previous statement:\n```lean\n%s\n%s\n  sorry\n```\nelaborates, but a reviewer comparing it with the paper found these "
              "problems:\n- %s\nRestate the claim faithfully: same hypotheses and conclusion as the paper, notions modelled as in the "
              "paper's definitions." % (st["preamble"] or "", st["head"], "\n- ".join(probs)))
        new = state(repl, c, raw, feedback0=fb, tries=REPAIR_TRIES)
        entry = {"round": k + 1, "critic": cm, "problems": probs, "restated": bool(new.get("ok"))}
        if not new.get("ok"):
            rounds.append(entry)
            break
        vac = V2.vacuity(repl, new)
        if vac:
            entry["vacuity"] = vac
            rounds.append(entry)
            break
        fa = F.faithfulness(c, new, raw)
        entry["faithful"] = fa["faithful"]
        rounds.append(entry)
        st = new
        if fa["faithful"]:
            return st, fa, rounds
    return None, None, rounds


def audit(c, st, log):
    """Binding third check: a model family used neither in the gate nor as critic must also say FAITHFUL. Fails closed."""
    code = F.strip_lean_comments((st["preamble"] or "") + "\n\n" + st["head"])
    r, model = models.call("auditor", judge_prompt(c, code, "direct"), log)
    v = F.parse_verdict(r) or {"verdict": None}
    return {"model": model, "verdict": v.get("verdict"), "problems": (v.get("problems") or [])[:6], "ok": v.get("verdict") == "FAITHFUL"}


def run_claim(repl, paper, c, raw):
    """v2 order with the v3 statement step; a gate-rejected, non-vacuous statement goes through semantic repair before the
    v2 proof logic runs on whichever statement is final."""
    c = dict(c)
    c["defs"] = defs.excerpt(os.path.join(SRC_DIR, paper["arxiv"]), c["statement"])
    rec = {"arxiv": paper["arxiv"], "label": c["label"], "statement_sha256": hashlib.sha256(c["statement"].encode()).hexdigest(),
           "defs_chars": len(c["defs"])}
    st = state(repl, c, raw)
    rec["statement_step"] = st
    if not st["ok"]:
        rec.update(outcome="could-not-state", reason="not formalised: " + st["why"][:200])
        return rec
    vac = V2.vacuity(repl, st)
    rec["vacuity"] = vac
    fa = F.faithfulness(c, st, raw) if not vac else {"faithful": False, "why": "vacuous: " + vac}
    if not vac and not fa["faithful"] and REPAIR_ROUNDS > 0:
        rec["first_statement"] = {"preamble": st["preamble"], "head": st["head"], "faithfulness_why": fa.get("why")}
        st2, fa2, rounds = semantic_repair(repl, c, st, raw)
        rec["semantic_repair"] = rounds
        if st2 is not None:
            st, fa = st2, fa2
            rec["statement_step"] = {**st, "repaired": True}
    if fa["faithful"]:
        au = audit(c, st, raw)
        fa = {**fa, "audit": au}
        if not au["ok"]:
            fa.update(faithful=False, why="binding audit verdict %s" % au["verdict"])
    rec["faithfulness"] = fa
    tries = F.PROOF_TRIES if fa["faithful"] else V2.PROBE_TRIES
    pf = F.attempt(repl, st["preamble"], st["head"], st["name"], raw, tries, "proof")
    rec["proof"] = pf
    rec["proof_budget"] = tries
    dp = None
    if not pf["ok"] and fa["faithful"]:
        neg = F.negation(st["head"])
        if neg:
            dp = F.attempt(repl, st["preamble"], neg[0], neg[1], raw, F.DISPROOF_TRIES, "disproof")
    rec["disproof"] = dp
    if not fa["faithful"]:
        rec["rejected_unfaithful_proof"] = bool(pf["ok"])
        rec["rejected_unfaithful_disproof"] = False
        rec.update(outcome="could-not-state", reason="formal statement judged unfaithful: " + fa.get("why", "")[:200])
    elif pf["ok"]:
        rec.update(outcome="proved", reason=pf["by"])
    elif dp and dp["ok"]:
        rec.update(outcome="disproved", reason=dp["by"])
    else:
        rec.update(outcome="could-not-prove", reason="faithful statement; no proof or disproof compiled")
    return rec


F.statement_prompt = statement_prompt
F.judge_prompt = judge_prompt
F.state = state
F.run_claim = run_claim

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
