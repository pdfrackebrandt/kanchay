"""formal-v4: formal-v3 plus structure from the published DSR method (Apache-2.0, third_party/DSR), applied as wrappers.
1. Decomposition: DSR's own decomposition prompt and parser split the claim into atomic conditions and one conclusion; the
   formalizer must encode each numbered condition as a binder or hypothesis and the conclusion as the goal.
2. Definition-first: when the retrieved paper excerpt defines a notion, the formalizer writes it as a complete definition that
   follows the paper instead of an opaque binder.
3. Component-level semantic repair (DSR's local repair, at the meaning level): the critic checks every numbered condition and the
   conclusion separately and names the failing components; the restatement targets those components.
4. Premise search: unknown dotted names also fall back to Loogle when LeanSearch has no answer.
The gate is unchanged from v3 (back-translation, two independent judges with the excerpt, binding third-family audit, kernel).
Usage: formalize_v4.py SET.json OUT_DIR [arxiv ...]"""
import json, os, re, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "v4"))
import formalize_v3 as V3
import formalize as F
import models
import dsr_bridge

F.VERSION = "formal-v4"
models.ROLES["decomposer"] = [s for s in os.environ.get("FORMAL_DECOMPOSER", "selfhost").split(",") if s]
models.MAX_TOKENS["decomposer"] = 3000
DEF_FIRST = ("\n- If the definitions excerpt defines a notion the claim uses, write it as a complete `def` or `structure` that "
             "follows that definition exactly (same quantifiers and conditions); use an explicit binder with stated hypotheses only "
             "for notions the excerpt does not define.\n")


def decompose(c, log):
    ctx = c["statement"]
    if c.get("defs"):
        ctx = c["statement"] + "\n\n(Definitions used above, for reference only:)\n" + c["defs"][:3000]
    r, _ = models.call("decomposer", dsr_bridge.decompose_prompt(ctx), log)
    return dsr_bridge.parse(r)


def structure_block(c):
    d = c.get("decomp")
    if not d:
        return ""
    conds, concl = d
    lines = "\n".join("C%d. %s" % (i + 1, x) for i, x in enumerate(conds))
    return ("\n\nStructure of the claim (atomic conditions and conclusion). Encode every condition C1..C%d as a binder or a "
            "hypothesis and the conclusion as the theorem's goal; add nothing else:\n%s\nConclusion. %s" % (len(conds), lines, concl))


_v3_prompt = V3.statement_prompt


def statement_prompt(c, feedback=""):
    p = _v3_prompt(c, "")
    head, sep, tail = p.partition("Reply with one ```lean block")
    p = head + DEF_FIRST + sep + tail
    head, sep, tail = p.partition("\n\nClaim (")
    claim_end = tail.find(F.FENCE, tail.find(F.FENCE) + 1)
    if claim_end > 0:
        tail = tail[:claim_end + len(F.FENCE)] + structure_block(c) + tail[claim_end + len(F.FENCE):]
    p = head + sep + tail
    return p + (("\n\n" + feedback) if feedback else "")


def critique(c, st, log):
    """Component-level critic: every numbered condition and the conclusion are checked separately."""
    code = F.strip_lean_comments((st["preamble"] or "") + "\n\n" + st["head"])
    p = V3.judge_prompt(c, code, "direct")
    if c.get("decomp"):
        p += ("\n\nCheck each component of the claim separately and start every problem with its label (C1, C2, ... or "
              "Conclusion):" + structure_block(c))
    r, model = models.call("critic", p, log)
    v = F.parse_verdict(r)
    if not v or v.get("verdict") == "FAITHFUL":
        return [], model
    return [str(x)[:400] for x in (v.get("problems") or [])][:8], model


LOOGLE = "https://loogle.lean-lang.org/json?q="
_ps = V3.premise_search


def premise_search(query):
    names = _ps(query)
    if names:
        return names
    name = query.strip().replace(" ", ".")
    try:
        time.sleep(3)
        req = urllib.request.Request(LOOGLE + urllib.parse.quote(name), headers={"User-Agent": "verify-eval/1.0"})
        res = json.loads(urllib.request.urlopen(req, timeout=20).read())
        return [h["name"] for h in (res.get("hits") or [])[:5] if h.get("name")]
    except Exception:
        return []


_v3_run = V3.run_claim


def run_claim(repl, paper, c, raw):
    c = dict(c)
    import defs
    c["defs"] = defs.excerpt(os.path.join(V3.SRC_DIR, paper["arxiv"]), c["statement"])
    c["decomp"] = decompose(c, raw)
    rec = _v3_run(repl, paper, c, raw)
    rec["decomposition"] = c["decomp"]
    return rec


V3.statement_prompt = statement_prompt
V3.critique = critique
V3.premise_search = premise_search
F.statement_prompt = statement_prompt
F.run_claim = run_claim

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
