"""formal-v7 candidate (dev only until frozen): formal-v6 (definition-first setup context, claude-haiku-5-5 as the writer) plus an
audit-feedback repair loop.
- Round 0 states the claim as formal-v6 does. A statement that elaborates and is not vacuous goes through the FULL gate, fresh in
  every round: back-translation, both faithfulness judges (unchanged), then the binding audit (h2h/reliable_audit.py retry rule;
  fails closed). The binding auditor of each round is drawn independently: the eligible pool is shuffled with a seed made from
  the claim and the round number.
- When a judge or an audit rejects the statement with a verdict, its listed objections (without model names) go back to the
  writer, which restates; up to ROUNDS repair rounds. A gate that gives no verdict (unavailable) ends the loop, failing closed.
- A statement that passes must also pass a second independent audit by a pool model whose family judged nothing in this claim,
  audited no round, and produced none of the fed-back objections, so it never saw or shaped the repair. Its verdict is never fed
  back. Fails closed, also when no such model is left. The local Qwen 3.8 27B audit of formal-v5 is also required, after the
  loop, and its verdict is never fed back either. A pass therefore needs both judges, a binding auditor, an independent auditor
  and the Qwen audit.
- Availability: a back-translation or judge step that gives no verdict is retried (judged(); the missing part only, same frozen
  models and prompts, a given verdict is never asked again), so a rate limit is not read as a rejection.
- No gate role is Claude; formal-v5's check that Claude may not grade stays in force.
Usage: formalize_v7.py SET.json OUT_DIR [paper_index ...]"""
import hashlib, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "h2h"))
import formalize_v6
import formalize_v5 as V5
import formalize_v4 as V4
import formalize_v3 as V3
import formalize_v2 as V2
import formalize as F
import model_fallback
import reliable_audit as RA

F.VERSION = "formal-v7"
ROUNDS = int(os.environ.get("V7_ROUNDS", "3"))
TRIES = int(os.environ.get("V7_TRIES", "3"))
JUDGE_RETRIES = int(os.environ.get("V7_JUDGE_RETRIES", "5"))
SEED = os.environ.get("V7_SEED", "formal-v7")
_ask_anthropic = model_fallback.ask_anthropic


def ask_anthropic(model, prompt, max_tokens=4000, temperature=0.3, timeout=300, purpose="", post=None):
    assert model == model_fallback.HAIKU, model
    return _ask_anthropic(model, prompt, max_tokens, temperature, timeout, purpose.replace("formal-v5 ", "formal-v7 "), post)


model_fallback.ask_anthropic = ask_anthropic


def not_claude(specs):
    bad = [s for s in specs if "claude" in s.lower() or "anthropic" in s.lower()]
    if bad:
        raise RuntimeError("Claude may not grade: %s" % bad)
    return specs


def draw(c, k, banned):
    """Shuffled eligible pool for round K of claim C; the seed depends only on the claim and the round."""
    order = [m for m in RA.pool() if RA.family(m) not in banned]
    rng = random.Random(hashlib.sha256(("%s|%s|%s|%d" % (SEED, c.get("arxiv", ""), c["label"], k)).encode()).hexdigest())
    rng.shuffle(order)
    return not_claude(order)


def judge_models(fa):
    return [m for m in ((fa.get("judge_bt") or {}).get("model"), (fa.get("judge_direct") or {}).get("model")) if m]


def judged(c, st, raw, sleep=time.sleep):
    """The frozen back-translation and two judges, with availability retries: a missing back-translation reruns the whole step,
    and a judge that gives no verdict is asked again (same frozen models and prompt); a verdict already given is kept, never
    asked again. Up to JUDGE_RETRIES retries with exponential backoff and jitter; the retry count is recorded."""
    fa = F.faithfulness(c, st, raw)
    retries = 0
    while retries < JUDGE_RETRIES:
        if fa.get("backtranslation") is None:
            pass
        elif not any((fa.get(j) or {}).get("verdict") is None for j in ("judge_bt", "judge_direct")):
            break
        sleep(min(600, 60 * 2 ** retries) * random.uniform(0.5, 1.5))
        retries += 1
        if fa.get("backtranslation") is None:
            fa = F.faithfulness(c, st, raw)
            continue
        code = F.strip_lean_comments((st["preamble"] or "") + "\n\n" + st["head"])
        for j, other, kind in (("judge_bt", fa["backtranslation"], "bt"), ("judge_direct", code, "direct")):
            if (fa.get(j) or {}).get("verdict") is None:
                r, m = F.models.call(j, F.judge_prompt(c, other, kind), raw)
                fa[j] = {"model": m, **(F.parse_verdict(r) or {"verdict": None})}
        v1, v2 = fa["judge_bt"].get("verdict"), fa["judge_direct"].get("verdict")
        fa["faithful"] = v1 == "FAITHFUL" and v2 == "FAITHFUL"
        if not fa["faithful"]:
            fa["why"] = "verdicts: back-translation judge %s, direct judge %s" % (v1, v2)
        else:
            fa.pop("why", None)
    fa["judge_retries"] = retries
    return fa


def gate(c, st, raw, k, seen):
    """Full gate for one statement in round K. SEEN collects the families that judged, audited or objected."""
    fa = judged(c, st, raw)
    jm = judge_models(fa)
    seen.update(RA.family(m) for m in jm)
    g = {"round": k, "backtranslator": fa.get("backtranslator"),
         "judge_bt": {x: (fa.get("judge_bt") or {}).get(x) for x in ("model", "verdict", "problems")},
         "judge_direct": {x: (fa.get("judge_direct") or {}).get(x) for x in ("model", "verdict", "problems")},
         "judge_retries": fa.get("judge_retries", 0)}
    if not fa["faithful"]:
        verdicts = [g["judge_bt"]["verdict"], g["judge_direct"]["verdict"]]
        probs = [p for j in ("judge_bt", "judge_direct") if g[j]["verdict"] in ("DIVERGE", "UNCERTAIN") for p in (g[j]["problems"] or [])]
        g.update(passed=False, why=fa.get("why"), unavailable=fa.get("backtranslation") is None or None in verdicts and not probs)
        return g, fa, probs
    order = draw(c, k, {RA.family(m) for m in jm} | {"claude", "nemotron", "qwen"})
    a = RA.audit(c, st, jm, raw, order=order)
    if a.get("model"):
        seen.add(RA.family(a["model"]))
    g.update(audit=a, audit_order=order)
    probs = list(a.get("problems") or []) if a.get("verdict") in ("DIVERGE", "UNCERTAIN") else []
    if a["ok"]:
        g.update(passed=True)
    else:
        g.update(passed=False, why="binding audit verdict %s" % a.get("verdict"), unavailable=a.get("verdict") is None)
    return g, fa, probs


def feedback(st, probs):
    listed = "\n- ".join(str(p)[:400] for p in probs[:8]) if probs else "(the reviewers gave no specific problem)"
    return ("Your previous statement:\n```lean\n%s\n%s\n  sorry\n```\nelaborates, but independent reviewers comparing it with the paper "
            "rejected it and listed these problems:\n- %s\nRestate the claim faithfully: the same hypotheses, quantifier ranges and "
            "conclusion as the paper, notions modelled as in the paper's definitions. Fix every listed problem and change nothing else."
            % (st["preamble"] or "", st["head"], listed))


def second_audit(c, st, raw, jm, seen):
    banned = set(seen) | {RA.family(m) for m in jm} | {"claude", "nemotron", "qwen"}
    order = not_claude([m for m in RA.pool() if RA.family(m) not in banned])
    if not order:
        return {"model": None, "verdict": None, "problems": [], "ok": False, "failed_closed": True, "why": "no independent auditor left",
                "banned": sorted(banned)}
    a = RA.audit(c, st, jm, raw, order=order)
    a["banned"] = sorted(banned)
    return a


def core(repl, paper, c, raw):
    c = dict(c, arxiv=paper["arxiv"])
    rec = {"arxiv": paper["arxiv"], "label": c["label"], "statement_sha256": hashlib.sha256(c["statement"].encode()).hexdigest(),
           "defs_chars": len(c.get("defs") or "")}
    st = V3.state(repl, c, raw)
    rec["statement_step"] = st
    if not st["ok"]:
        rec.update(outcome="could-not-state", reason="not formalised: " + st["why"][:200])
        return rec
    vac = V2.vacuity(repl, st)
    rec["vacuity"] = vac
    rounds, seen, fa, passed = [], set(), {"faithful": False, "why": "vacuous: " + vac} if vac else None, False
    k = 0
    while not vac:
        g, fa, probs = gate(c, st, raw, k, seen)
        g["statement"] = {"preamble": st["preamble"], "head": st["head"]}
        rounds.append(g)
        if g["passed"]:
            passed = True
            break
        if g.get("unavailable") or k >= ROUNDS:
            break
        new = V3.state(repl, c, raw, feedback0=feedback(st, probs), tries=TRIES)
        if not new.get("ok"):
            g["restate_failed"] = new.get("why", "")[:300]
            break
        nv = V2.vacuity(repl, new)
        if nv:
            g["restated_vacuous"] = nv
            break
        st, k = new, k + 1
        rec["statement_step"] = {**new, "repaired": True, "round": k}
    rec["v7_rounds"] = rounds
    if passed:
        jm = judge_models(fa)
        a2 = second_audit(c, st, raw, jm, seen)
        q = RA.audit(c, st, jm, raw, order=["selfhost"])
        rec["second_audit"], rec["qwen_audit"] = a2, q
        fa = {**fa, "audit": rounds[-1]["audit"], "audit2": a2, "qwen": q}
        if a2["ok"] and q["ok"]:
            rec["rounds_needed"] = k
        else:
            fa.update(faithful=False, why="independent audit verdict %s, Qwen audit verdict %s" % (a2.get("verdict"), q.get("verdict")),
                      gate_unavailable=a2.get("verdict") is None or q.get("verdict") is None)
    elif fa is not None and not vac:
        fa = {**fa, "faithful": False, "why": rounds[-1].get("why") or fa.get("why", "")}
        fa["gate_unavailable"] = bool(rounds[-1].get("unavailable"))
    rec["faithfulness"] = fa
    ok = bool(fa.get("faithful"))
    tries = F.PROOF_TRIES if ok else V2.PROBE_TRIES
    pf = F.attempt(repl, st["preamble"], st["head"], st["name"], raw, tries, "proof")
    rec["proof"], rec["proof_budget"] = pf, tries
    dp = None
    if not pf["ok"] and ok:
        neg = F.negation(st["head"])
        if neg:
            dp = F.attempt(repl, st["preamble"], neg[0], neg[1], raw, F.DISPROOF_TRIES, "disproof")
    rec["disproof"] = dp
    if not ok:
        rec["rejected_unfaithful_proof"] = bool(pf["ok"])
        rec["rejected_unfaithful_disproof"] = False
        rec.update(outcome="could-not-state", reason="formal statement judged unfaithful: " + str(fa.get("why", ""))[:200])
    elif pf["ok"]:
        rec.update(outcome="proved", reason=pf["by"])
    elif dp and dp["ok"]:
        rec.update(outcome="disproved", reason=dp["by"])
    else:
        rec.update(outcome="could-not-prove", reason="faithful statement; no proof or disproof compiled")
    return rec


V4._v3_run = core
not_claude([m for r in V5.GATE_ROLES for m in V5.models.ROLES[r]] + RA.pool())

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
