"""formal-v5: the formal-v4 pipeline with Claude Haiku as the Lean translator (owner approval, 22 Nov 2026: "use Haiku as the
main Lean translator within the credits").
Roles: formalizer (first statement, compile-error repair, critic-guided restatement) and decomposer are claude-haiku-5-5,
called through ecc/ops/model_fallback.py (shared ledger, $270 cap across projects; a refused or failed call leaves the claim
unstated). No other role is Claude, so Claude never grades its own output:
- both faithfulness judges: unchanged from formal-v2 (non-Claude free models); back-translator: unchanged, plus the local
  Qwen 3.8 27B as a last fallback (the free back-translators often answered empty or 429 on 22 Nov);
- critic: free non-Claude models, then the local Qwen 3.8 27B;
- binding audit: two audits must both say FAITHFUL, the local Qwen 3.8 27B and the formal-v3 auditor chain (free non-Claude);
  an unavailable auditor counts as not faithful;
- prover: unchanged (local Qwen 3.8 27B).
Haiku runs with its default adaptive thinking, which counts against max_tokens, so the formalizer gets 16000 output tokens
and the decomposer 8000.
Usage: formalize_v5.py SET.json OUT_DIR [paper_index ...]"""
import os, sys, threading
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "ecc", "ops"))
import formalize_v4 as V4
import formalize_v3 as V3
import formalize as F
import models, llm
import model_fallback

F.VERSION = "formal-v5"
HAIKU = "anthropic:" + model_fallback.HAIKU
models.ROLES["formalizer"] = [HAIKU]
models.ROLES["decomposer"] = [HAIKU]
models.MAX_TOKENS["formalizer"] = 16000
models.MAX_TOKENS["decomposer"] = 8000
models.ROLES["critic"] = ["openrouter:google/gemma-4-31b-it:free", "openrouter:inclusionai/ling-3.2-flash:free",
                          "openrouter:google/gemma-4-26b-a4b-it:free", "selfhost"]
models.ROLES["backtranslator"] = list(models.ROLES["backtranslator"]) + ["selfhost"]
models.ROLES["auditor_qwen"] = ["selfhost"]
models.MAX_TOKENS["auditor_qwen"] = 8000
GATE_ROLES = ("backtranslator", "judge_bt", "judge_direct", "critic", "auditor", "auditor_qwen")
for r in GATE_ROLES:
    assert not any("anthropic" in s or "claude" in s for s in models.ROLES[r]), r
_role = threading.local()
_call = models.call
_ask1 = llm._ask1


def call(role, prompt, log, temperature=0.0, tries=3):
    _role.name = role
    return _call(role, prompt, log, temperature, tries if not models.ROLES[role][0].startswith("anthropic:") else 2)


def ask1(spec, prompt, temperature=0.0, timeout=1200, long=None):
    if spec.startswith("anthropic:"):
        if getattr(_role, "name", None) in GATE_ROLES:
            raise RuntimeError("Claude may not grade")
        return model_fallback.ask_anthropic(spec.split(":", 1)[1], prompt, int(os.environ.get("VERIFY_LLM_MAX_TOKENS", "4000")),
                                            purpose="formal-v5 " + str(getattr(_role, "name", "")), timeout=min(timeout, 600))
    return _ask1(spec, prompt, temperature=temperature, timeout=timeout, long=long)


models.call = call
llm._ask1 = ask1
_v3_audit = V3.audit


def audit(c, st, log):
    """Both the formal-v3 auditor chain and the local Qwen model must say FAITHFUL; either missing fails closed."""
    a = _v3_audit(c, st, log)
    code = F.strip_lean_comments((st["preamble"] or "") + "\n\n" + st["head"])
    r, model = models.call("auditor_qwen", V3.judge_prompt(c, code, "direct"), log)
    v = F.parse_verdict(r) or {"verdict": None}
    q = {"model": model, "verdict": v.get("verdict"), "problems": (v.get("problems") or [])[:6], "ok": v.get("verdict") == "FAITHFUL"}
    return {"model": a["model"], "verdict": a["verdict"], "problems": a["problems"] + q["problems"], "ok": a["ok"] and q["ok"],
            "qwen": q}


V3.audit = audit

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
