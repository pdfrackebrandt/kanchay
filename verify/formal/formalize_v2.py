"""formal-v2: formalize.py with dev-tuned statement step, applied as a wrapper so the frozen v1 file stays unchanged.
Changes: 5 statement attempts with temperature 0.7 after the first (v1 retried at temperature 0 and repeated itself);
Lean 4 / Mathlib syntax guidance; undefined paper notions become explicit binders instead of placeholder definitions.
Usage: formalize_v2.py PAPERS.json OUT_DIR [paper_index ...]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formalize as F
import re
import lean_repl, models

PLACEHOLDER = re.compile(r"(?:def|abbrev)\s+[^\n]*:\s*Prop\s*:=\s*(?:True|False)\b|\.\.\.|…")

F.VERSION = "formal-v2"
_ask1 = models.llm._ask1
SELFHOST_TIMEOUT = int(os.environ.get("FORMAL_SELFHOST_TIMEOUT", "300"))


def _ask1_bounded(spec, prompt, temperature=0.0, timeout=1200, long=None):
    if spec.startswith("selfhost"):
        timeout = min(timeout, SELFHOST_TIMEOUT)
    return _ask1(spec, prompt, temperature=temperature, timeout=timeout, long=long)


models.llm._ask1 = _ask1_bounded
OR_TIMEOUT = int(os.environ.get("FORMAL_OPENROUTER_TIMEOUT", "300"))


class _BoundedRequest:
    """urllib.request as seen by models.py, with each OpenRouter socket wait capped at OR_TIMEOUT seconds."""
    def __getattr__(self, name):
        import urllib.request
        return getattr(urllib.request, name)

    @staticmethod
    def urlopen(req, timeout=None, **kw):
        import urllib.request
        return urllib.request.urlopen(req, timeout=min(timeout or OR_TIMEOUT, OR_TIMEOUT), **kw)


class _BoundedUrllib:
    request = _BoundedRequest()


models.urllib = _BoundedUrllib()
models.MAX_TOKENS["prover"] = int(os.environ.get("FORMAL_PROVER_MAX_TOKENS", "2000"))
F.STATE_TRIES = int(os.environ.get("FORMAL_STATE_TRIES", "5"))
GUIDE = ("\nLean 4 / Mathlib conventions to follow:\n"
         "- Put every variable, type and hypothesis in the theorem's own binders; do not use `variable` lines.\n"
         "- Model a notion the paper defines elsewhere as an explicit binder of the right type (for example `(u : A → Θ → ℝ)` or "
         "`(IsFeasible : (S → ℝ) → Prop)`) together with the hypotheses the paper states about it. Never write a placeholder "
         "definition such as `def P : Prop := True`, and never write `...`.\n"
         "- Finite types need instances in binders, e.g. `{S : Type} [Fintype S] [DecidableEq S]`.\n"
         "- Sums: `∑ i ∈ s, f i` or `∑ i, f i`; intervals: `Set.Icc a b`; real powers: `x ^ (r : ℝ)` with `Real.rpow`.\n"
         "- Identifiers are ASCII letters, digits, `_` and `'`; write subscripts as `x1`, not `x₁` after a dot or in `def` names.\n")
_orig_prompt = F.statement_prompt


def statement_prompt(c, feedback=""):
    p = _orig_prompt(c, "")
    head, sep, tail = p.partition("Reply with one ```lean block")
    p = head + GUIDE + sep + tail
    return p + (("\n\n" + feedback) if feedback else "")


def state(repl, c, log):
    feedback, last, st_last = "", "", None
    for t in range(F.STATE_TRIES):
        r, model = models.call("formalizer", statement_prompt(c, feedback), log, temperature=0.0 if t == 0 else 0.7)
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
        if PLACEHOLDER.search(body):
            feedback, last = ("Your previous reply used a placeholder (a Prop defined as True/False, or `...`). Model the notion "
                              "as an explicit binder with its stated hypotheses instead."), "placeholder definition"
            continue
        ok, err = repl.elaborates((pre + "\n\n" if pre else "") + head)
        if ok:
            st = {"ok": True, "preamble": pre, "head": head, "name": name, "attempts": t + 1, "model": model}
            vac = vacuity(repl, st)
            if not vac:
                return st
            st_last = st
            last = "vacuous: " + vac
            feedback = ("Your previous statement:\n```lean\n%s\n%s\n  sorry\n```\nelaborates but is vacuous (%s). State the claim's actual "
                        "hypotheses and conclusion; the conclusion must say what the paper asserts." % (pre, head, vac))
            continue
        last = err[:1500]
        feedback = ("Your previous statement:\n```lean\n%s\n%s\n  sorry\n```\nLean errors:\n%s\nFix the statement (not the meaning)."
                    % (pre, head, err[:1500]))
    if st_last is not None:
        st_last["attempts"] = F.STATE_TRIES
        return st_last
    return {"ok": False, "why": "statement did not elaborate after %d attempts: %s" % (F.STATE_TRIES, last[:300])}


_vacuity = F.vacuity
TRUE_UNDER_BINDERS = re.compile(r"(?:∀[^,]*,\s*)*\(?\s*True\s*\)?\s*")


def vacuity(repl, st):
    """v1 gates, plus a conclusion that is True under leading universal binders."""
    decl, binders, concl = F.split_conclusion(st["head"])
    if concl is not None and TRUE_UNDER_BINDERS.fullmatch(concl.strip()):
        return "conclusion is True"
    return _vacuity(repl, st)


PROBE_TRIES = int(os.environ.get("FORMAL_PROBE_TRIES", "1"))


def run_claim(repl, paper, c, raw):
    """v2 order: the faithfulness gate runs before the prover. A statement that fails the gate gets a single proof probe
    (so proofs the gate rejects are still counted) and no disproof; a statement that passes gets the full v1 proof and disproof budget."""
    import hashlib
    rec = {"arxiv": paper["arxiv"], "label": c["label"], "statement_sha256": hashlib.sha256(c["statement"].encode()).hexdigest()}
    st = F.state(repl, c, raw)
    rec["statement_step"] = st
    if not st["ok"]:
        rec.update(outcome="could-not-state", reason="not formalised: " + st["why"][:200])
        return rec
    vac = vacuity(repl, st)
    rec["vacuity"] = vac
    fa = F.faithfulness(c, st, raw) if not vac else {"faithful": False, "why": "vacuous: " + vac}
    rec["faithfulness"] = fa
    tries = F.PROOF_TRIES if fa["faithful"] else PROBE_TRIES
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


F.vacuity = vacuity
F.run_claim = run_claim
F.statement_prompt = statement_prompt
F.state = state

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
