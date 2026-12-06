"""formal-v5s: formal-v5 with claude-sonnet-5-5 (pinned) as the translator: formalizer and decomposer, including the
compile-repair and critic-guided restatement loops (owner approval, 22 Nov 2026 18:07 GMT). Gate, critic, auditors and prover are
exactly those of formal-v5, none of them Claude. Calls go through ecc/ops/model_fallback.py (shared ledger, $270 cap across
projects). This arm also has its own hard budget (RUN_BUDGET_USD, default $25), summed over every formal-v5s call in the
repo-side log; when the next call's worst-case estimate would pass it, the run stops (unfinished claims count as unstated).
Usage: formalize_v5s.py SET.json OUT_DIR [paper_index ...]"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formalize_v5 as V5
import formalize as F
import models
import model_fallback

F.VERSION = "formal-v5s"
MODEL = "claude-sonnet-5-5"
SONNET = "anthropic:" + MODEL
RUN_BUDGET_USD = float(os.environ.get("V5S_BUDGET_USD", "25"))
models.ROLES["formalizer"] = [SONNET]
models.ROLES["decomposer"] = [SONNET]
for r in V5.GATE_ROLES:
    assert not any("anthropic" in s or "claude" in s for s in models.ROLES[r]), r
_ask = model_fallback.ask_anthropic


def spent():
    """Dollars spent so far by formal-v5s calls, from the repo-side log."""
    total = 0.0
    if os.path.exists(model_fallback.LOCAL_LOG):
        for line in open(model_fallback.LOCAL_LOG):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if str(r.get("purpose", "")).startswith("formal-v5s"):
                total += float(r.get("cost_usd") or 0)
    return total


def ask_anthropic(model, prompt, max_tokens=4000, temperature=0.3, timeout=300, purpose="", post=None):
    assert model == MODEL, model
    s, est = spent(), model_fallback.estimate(model, prompt, max_tokens)
    if s + est > RUN_BUDGET_USD:
        print("V5S BUDGET STOP: spent %.4f + estimate %.4f would pass %.2f" % (s, est, RUN_BUDGET_USD), flush=True)
        raise SystemExit(3)
    return _ask(model, prompt, max_tokens, temperature, timeout, purpose.replace("formal-v5 ", "formal-v5s "), post)


model_fallback.ask_anthropic = ask_anthropic

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
