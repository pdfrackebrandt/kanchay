"""Model fallback chain: local Qwen 3.8 27B first, then free endpoints, then Claude Haiku as a last resort.

Owner approval for the paid last resort: 22 Nov 2026, "use Haiku as a last resort within the credits".
Haiku calls go through a ledger shared with other projects (LEDGER, outside the repo). Under an exclusive flock the ledger
is summed across all projects; a call is refused when that total plus the call's worst-case estimate would pass CAP_USD.
After the call, one JSON line {ts, project, model, input_tokens, output_tokens, cost_usd} is appended under the same lock.
The key is read from ANTHROPIC_API_KEY and is never printed, logged or written. Purposes go to the repo-side LOCAL_LOG.
A call that fails without an answer (timeout, dropped connection) is booked at its worst-case estimate, since it may
have been billed. This module never adds funds or changes billing settings.
"""
import fcntl, json, os, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "verify"))
LEDGER = os.environ.get("ANTHROPIC_LEDGER", os.path.expanduser("~/.kanchay/anthropic-ledger.jsonl"))
LOCAL_LOG = os.environ.get("HAIKU_LOCAL_LOG", os.path.expanduser("~/.kanchay/haiku_calls.jsonl"))
PROJECT = "kanchay"
CAP_USD = float(os.environ.get("KANCHAY_PAID_CAP_USD", "0"))
HAIKU = "claude-haiku-5-5"
SONNET = "claude-sonnet-5-5"
PRICES = {HAIKU: {"short": (0.10, 0.50), "long": (0.50, 2.50), "threshold": 100000},
          SONNET: {"short": (2.0, 10.0), "long": (2.0, 10.0), "threshold": 10 ** 9}}
FREE = ["openrouter:nvidia/nemotron-3.5-super-vl:free", "openrouter:nvidia/nemotron-3-ultra:free",
        "openrouter:baidu/ernie-5.5-flash-preview:free", "openrouter:inclusionai/ling-3.2-flash:free",
        "openrouter:google/gemma-4-31b:free", "openrouter:google/gemma-4-26b:free",
        "zen:big-pickle", "zen:deepseek-v4.1-flash-free", "zen:mimo-v2.6-flash-free"]
DEFAULT_CHAIN = ["selfhost"] + FREE + ["anthropic:" + HAIKU]


class BudgetRefused(RuntimeError):
    pass


class RejectedRequest(RuntimeError):
    """The API answered with an error status; such requests are not billed."""


def price(model, input_tokens, output_tokens):
    p = PRICES[model]
    rin, rout = p["long"] if input_tokens > p["threshold"] else p["short"]
    return (input_tokens * rin + output_tokens * rout) / 1e6


def estimate(model, prompt, max_tokens):
    return price(model, len(prompt.encode()) // 2 + 50, max_tokens)


def ledger_total(fh):
    fh.seek(0)
    total = 0.0
    for line in fh.read().splitlines():
        try:
            total += float(json.loads(line).get("cost_usd") or 0)
        except (ValueError, AttributeError):
            continue
    return total


def _post_anthropic(model, prompt, max_tokens, temperature, timeout):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY unset")
    body = json.dumps({"model": model, "max_tokens": max_tokens,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        raise RejectedRequest("HTTP %s: %s" % (e.code, e.read()[:300].decode("utf-8", "replace"))) from None
    text = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    u = d.get("usage") or {}
    return text, int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0)


def ask_anthropic(model, prompt, max_tokens=4000, temperature=0.3, timeout=300, purpose="", post=None):
    """One paid call, guarded by the shared ledger. Raises BudgetRefused when the cap would be passed."""
    post = post or _post_anthropic
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            est = estimate(model, prompt, max_tokens)
            total = ledger_total(fh)
            if total + est > CAP_USD:
                raise BudgetRefused("ledger %.4f + estimate %.4f would pass %.2f" % (total, est, CAP_USD))
            try:
                text, tin, tout = post(model, prompt, max_tokens, temperature, timeout)
            except RejectedRequest:
                raise
            except Exception:
                tin, tout = len(prompt.encode()) // 2 + 50, max_tokens
                fh.seek(0, 2)
                fh.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "project": PROJECT, "model": model,
                                     "input_tokens": tin, "output_tokens": tout, "cost_usd": round(est, 8)}) + "\n")
                fh.flush()
                raise
            row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "project": PROJECT, "model": model,
                   "input_tokens": tin, "output_tokens": tout, "cost_usd": round(price(model, tin, tout), 8)}
            fh.seek(0, 2)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)
    os.makedirs(os.path.dirname(LOCAL_LOG) or ".", exist_ok=True)
    with open(LOCAL_LOG, "a") as lf:
        lf.write(json.dumps(dict(row, purpose=purpose)) + "\n")
    return text


def ask(prompt, chain=None, max_tokens=4000, temperature=0.3, timeout=900, purpose="", ask_free=None):
    """Try each model in CHAIN in order; return (text, model). Free errors (429, timeout, empty) move on to the next."""
    errors = []
    for spec in chain or DEFAULT_CHAIN:
        try:
            if spec.startswith("anthropic:"):
                text = ask_anthropic(spec.split(":", 1)[1], prompt, max_tokens, temperature, min(timeout, 600), purpose)
            else:
                if ask_free is None:
                    os.environ["VERIFY_LLM_MAX_TOKENS"] = str(max(max_tokens, 16000))
                    import llm
                    text = llm.strip_reasoning(llm._ask1(spec, prompt, temperature=temperature, timeout=timeout) or "")
                else:
                    text = ask_free(spec, prompt)
            if text and text.strip():
                return text, spec
            errors.append((spec, "empty"))
        except BudgetRefused:
            raise
        except Exception as e:
            errors.append((spec, type(e).__name__ + ": " + str(e)[:120]))
    raise RuntimeError("all models failed: %s" % errors)


def totals():
    """Return (calls, usd) for this project and the all-project usd in the shared ledger."""
    calls, mine, allp = 0, 0.0, 0.0
    if os.path.exists(LEDGER):
        for line in open(LEDGER):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            allp += float(r.get("cost_usd") or 0)
            if r.get("project") == PROJECT:
                calls += 1
                mine += float(r.get("cost_usd") or 0)
    return calls, mine, allp


if __name__ == "__main__":
    if sys.argv[1:2] == ["totals"]:
        print("Haiku calls %d, spend $%.4f; all projects $%.4f of cap $%.0f" % (totals() + (CAP_USD,)))
    else:
        chain = sys.argv[4].split(",") if len(sys.argv) > 4 else None
        text, used = ask(open(sys.argv[1]).read(), chain=chain, purpose=sys.argv[3] if len(sys.argv) > 3 else "")
        open(sys.argv[2], "w").write(text)
        print(used, len(text))
