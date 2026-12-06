"""formal-v6s candidate (dev only until frozen): formal-v6 with claude-sonnet-5-5 as the translator (as formal-v5s), with its
own hard budget (V6S_BUDGET_USD, default $10) summed over formal-v6s calls in the repo-side log.
Usage: formalize_v6s.py SET.json OUT_DIR [paper_index ...]"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formalize_v5s as V5S
import formalize_v6
import formalize as F
import model_fallback

F.VERSION = "formal-v6s"
BUDGET = float(os.environ.get("V6S_BUDGET_USD", "10"))
_ask = V5S._ask


def spent():
    total = 0.0
    if os.path.exists(model_fallback.LOCAL_LOG):
        for line in open(model_fallback.LOCAL_LOG):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if str(r.get("purpose", "")).startswith("formal-v6s"):
                total += float(r.get("cost_usd") or 0)
    return total


def ask_anthropic(model, prompt, max_tokens=4000, temperature=0.3, timeout=300, purpose="", post=None):
    assert model == V5S.MODEL, model
    s, est = spent(), model_fallback.estimate(model, prompt, max_tokens)
    if s + est > BUDGET:
        print("V6S BUDGET STOP: spent %.4f + estimate %.4f would pass %.2f" % (s, est, BUDGET), flush=True)
        raise SystemExit(3)
    return _ask(model, prompt, max_tokens, temperature, timeout, purpose.replace("formal-v5 ", "formal-v6s "), post)


model_fallback.ask_anthropic = ask_anthropic

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
