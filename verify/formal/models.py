"""Free-model calls for the formal pipeline, with role-pinned models and raw-reply logging."""
import json, os, sys, time, threading, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import llm

os.environ.setdefault("VERIFY_OR_KEYFILE", "/work/oc-lanes/keys/openrouter.key")
ROLES = {
    "formalizer": [s for s in os.environ.get("FORMAL_FORMALIZER", "selfhost").split(",") if s],
    "prover": [s for s in os.environ.get("FORMAL_PROVER", "selfhost").split(",") if s],
    "backtranslator": [s for s in os.environ.get("FORMAL_BACKTRANSLATOR", "openrouter:baidu/ernie-5.5-flash-preview:free,zen:deepseek-v4.1-flash-free").split(",") if s],
    "judge_bt": [s for s in os.environ.get("FORMAL_JUDGE_BT", "openrouter:nvidia/nemotron-3.5-super-vl:free,openrouter:google/gemma-4-31b-it:free").split(",") if s],
    "judge_direct": [s for s in os.environ.get("FORMAL_JUDGE_DIRECT", "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free,zen:longcat-2.5-free").split(",") if s],
}
MAX_TOKENS = {"formalizer": 4000, "prover": 6000, "backtranslator": 16000, "judge_bt": 16000, "judge_direct": 16000}
_lock = threading.Lock()


def call(role, prompt, log, temperature=0.0, tries=3):
    """Ask the first model of the role that answers. Every reply (or failure) is appended to the log file."""
    errs = []
    for spec in ROLES[role]:
        for a in range(tries):
            os.environ["VERIFY_LLM_MAX_TOKENS"] = str(MAX_TOKENS[role])
            t0 = time.time()
            try:
                if spec.startswith("openrouter:"):
                    out, served = _openrouter(spec.split(":", 1)[1], prompt, temperature, MAX_TOKENS[role])
                    want = spec.split(":", 1)[1].replace(":free", "")
                    if not served or not served.startswith(want):
                        _log(log, {"role": role, "model": spec, "prompt": prompt, "error": "served model mismatch: %s" % served})
                        errs.append(spec + ": served " + str(served))
                        break
                else:
                    out = llm._ask1(spec, prompt, temperature=temperature, timeout=900) or ""
                out = llm.strip_reasoning(out)
                _log(log, {"role": role, "model": spec, "prompt": prompt, "reply": out, "seconds": round(time.time() - t0, 1)})
                if out.strip():
                    return out, spec
                errs.append(spec + ": empty")
            except SystemExit:
                raise
            except Exception as e:
                msg = "%s: %s" % (type(e).__name__, str(e)[:120])
                errs.append(spec + ": " + msg)
                _log(log, {"role": role, "model": spec, "prompt": prompt, "error": msg})
                time.sleep(min(60, 8 * (a + 1)) if "429" in msg else 3)
    return None, "; ".join(errs[-4:])


def _openrouter(model, prompt, temperature, max_tokens):
    if not model.endswith(":free"):
        raise SystemExit("only :free OpenRouter models are allowed")
    key = open(os.environ["VERIFY_OR_KEYFILE"]).read().strip()
    body = {"model": model, "temperature": temperature, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + key})
    d = json.loads(urllib.request.urlopen(req, timeout=900).read())
    if "choices" not in d:
        raise RuntimeError("no choices: %s" % str(d.get("error"))[:120])
    return d["choices"][0]["message"].get("content") or "", d.get("model")


def _log(path, obj):
    with _lock:
        with open(path, "a") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
