"""Calibrated referee probabilities (Pareto fix for the constant 0.7 answers of bench_referee.py).
Instead of asking a free model to *write* a probability, ask one Yes/No replication question and read the model's own
token probabilities (Ollama logprobs): p = P(Yes) / (P(Yes) + P(No)). Then: an ensemble mean across free models,
and Platt scaling fitted leave-one-out (claim i is never used to fit its own calibration). Also a no-LLM baseline:
LOO logistic on the paper's own reported sample size and p-value. Same Frontier 39-claim benchmark, read-only.
Usage: python bench_referee_lp.py out.json   (BENCH_SCORE_ONLY=1 to rescore the cache)"""
import json, math, os, random, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
import llm

FR = "/workspace/frontier"; CL = "/workspace/frontier-notes/studies/papers/claims"
MODELS = os.environ.get("BENCH_LP_MODELS", "qwen2.5-coder:7b-instruct,qwen2.5:7b-instruct").split(",")
CHARS = int(os.environ.get("BENCH_LP_CHARS", "3500"))

def prompt(text, n, p):
    return ("You are an expert referee forecasting replications. Below is an anonymised excerpt of a published study. "
            f"The original study reported its headline effect with sample size n = {n} and two-sided p = {p:.3g}.\n"
            "A large, pre-registered, independent replication will repeat the headline test with a new sample. "
            "Consider sample size, p-value strength, effect plausibility and how surprising the claim is.\n\n"
            f"EXCERPT:\n{text}\n\n"
            "Question: will the replication find a statistically significant effect in the same direction as the original? "
            "Answer with one word, Yes or No.\nAnswer:")

VERBAL_TAIL = ("\n\nInstead of Yes/No, give your probability. Reply with only a number from 0 to 100 (decimals allowed): "
               "the probability, in percent, that the replication finds a significant effect in the same direction.\nProbability:")

def p_verbal(spec, pr, timeout=600):
    """Remote free models (OpenRouter ':free', OpenCode Zen '-free') expose no logprobs: verbal elicitation instead.
    The final number in the reply is the probability (reasoning models may think first)."""
    import re
    os.environ.setdefault("VERIFY_LLM_MAX_TOKENS", "6000")
    a = llm._ask1(spec, pr.rsplit("Answer with one word", 1)[0] + VERBAL_TAIL.lstrip("\n"), 0.0, timeout)
    a = re.sub(r"<think>.*?</think>", "", a or "", flags=re.S)
    nums = re.findall(r"(\d+(?:\.\d+)?)\s*%?", a)
    if not nums: return None
    v = float(nums[-1]); v = v / 100 if v > 1 else v
    return min(max(v, 0.0), 1.0)

def p_yes(model, pr, timeout=1800):
    if not llm.ollama_model_available(model):
        llm._log_ollama_skip(model)
        return None
    b = {"model": model, "prompt": pr, "stream": False, "logprobs": True, "top_logprobs": 20,
         "options": {"temperature": 0, "num_predict": 1, "num_ctx": 4096}}
    r = json.loads(urllib.request.urlopen(urllib.request.Request(
        os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/generate", json.dumps(b).encode(),
        {"Content-Type": "application/json"}), timeout=timeout).read())
    y = n = 0.0
    for t in r["logprobs"][0]["top_logprobs"]:
        w = t["token"].strip().lower()
        if w in ("yes", "y"): y += math.exp(t["logprob"])
        elif w in ("no", "n"): n += math.exp(t["logprob"])
    return (y / (y + n)) if y + n > 0 else None

def brier(ps, ys): return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
def ci(ps, ys, reps=2000):
    rng = random.Random(7); n = len(ys); sq = [(p - y) ** 2 for p, y in zip(ps, ys)]
    bs = sorted(sum(sq[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps)); return [round(bs[50], 3), round(bs[1949], 3)]
def paired(a, b, ys, reps=2000):  # Brier(b) - Brier(a); negative = b better
    rng = random.Random(11); n = len(ys); d = [(q - y) ** 2 - (p - y) ** 2 for p, q, y in zip(a, b, ys)]
    bs = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps))
    return {"delta": round(sum(d) / n, 4), "ci": [round(bs[50], 4), round(bs[reps - 51], 4)]}
def auroc(ps, ys):
    pos = [p for p, y in zip(ps, ys) if y]; neg = [p for p, y in zip(ps, ys) if not y]
    return round(sum((a > b) + .5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg)), 3)

def logit_fit(X, y, l2=1.0, it=50):  # Newton, intercept unpenalised
    k = len(X[0]); w = [0.0] * k
    for _ in range(it):
        g = [0.0] * k; H = [[0.0] * k for _ in range(k)]
        for x, t in zip(X, y):
            p = 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, x))))
            for i in range(k):
                g[i] += (p - t) * x[i]
                for j in range(k): H[i][j] += p * (1 - p) * x[i] * x[j]
        for i in range(1, k): g[i] += l2 * w[i]; H[i][i] += l2
        # solve H d = g (small k, Gaussian elimination)
        A = [H[i][:] + [g[i]] for i in range(k)]
        for i in range(k):
            piv = max(range(i, k), key=lambda r: abs(A[r][i])); A[i], A[piv] = A[piv], A[i]
            for r in range(k):
                if r != i and A[i][i]:
                    f = A[r][i] / A[i][i]; A[r] = [a - f * b for a, b in zip(A[r], A[i])]
        w = [wi - A[i][k] / A[i][i] for i, wi in enumerate(w)]
    return w
def loo(feats, ys):
    out = []
    for i in range(len(ys)):
        X = [[1.0] + f for j, f in enumerate(feats) if j != i]; y = [t for j, t in enumerate(ys) if j != i]
        w = logit_fit(X, y); x = [1.0] + feats[i]; out.append(1 / (1 + math.exp(-sum(a * b for a, b in zip(w, x)))))
    return out
lg = lambda p: math.log(min(max(p, 1e-4), 1 - 1e-4) / (1 - min(max(p, 1e-4), 1 - 1e-4)))

QUOTA = {}
def main(out):
    claims = json.load(open(f"{FR}/benchmarks/replication.json"))["claims"]
    ab = json.load(open(f"{CL}/_abstracts.json")) if os.path.exists(f"{CL}/_abstracts.json") else {}
    cp = out + ".cache.json"; cache = json.load(open(cp)) if os.path.exists(cp) else {}
    for m in ([] if os.environ.get("BENCH_SCORE_ONLY") else MODELS):
        local_model = m.split(":", 1)[1] if m.startswith("ollama:") else m
        remote = m.split(":", 1)[0] in ("openrouter", "zen")
        if not remote and not llm.ollama_model_available(local_model):
            llm._log_ollama_skip(local_model)
            continue  # no generate, no retries
        for c in claims:
            k = f"{m}|{c['id']}"
            if k in cache: continue
            ft = f"{CL}/{c['id']}.txt"; full = open(ft, errors="ignore").read() if os.path.exists(ft) else ""
            txt = c["title"] + "\n\nAbstract\n" + (ab.get(c.get("openalex") or "", "") or "") + ("\n\n" + full if full else "")
            pr = prompt(llm.blind(txt)[:CHARS], c["n_original"], c["p_original_two_sided"]); t0 = time.time()
            try: p = p_verbal(m, pr) if remote else p_yes(m, pr)
            except Exception as e:
                msg = str(e)[:120]; print(k, "ERROR", type(e).__name__, msg, flush=True)
                if "429" in msg or "quota" in msg.lower() or "limit" in msg.lower():
                    QUOTA[m] = QUOTA.get(m, 0) + 1
                    if QUOTA[m] >= 3: print(m, "quota/rate limited 3x: skipping rest", flush=True); break
                time.sleep(20 if remote else 0); continue
            if remote: time.sleep(float(os.environ.get("BENCH_REMOTE_SLEEP", "4")))
            cache[k] = {"p": p, "s": round(time.time() - t0), "full": bool(full)}
            json.dump(cache, open(cp, "w")); print(k, p and round(p, 3), cache[k]["s"], "s", flush=True)
    ys = [int(c["replicated"]) for c in claims]; n = len(ys)
    rows = {}
    def add(name, ps, note=""):
        rows[name] = {"brier": round(brier(ps, ys), 4), "brier_ci": ci(ps, ys), "auroc": auroc(ps, ys),
                      "vs_0.5": paired([.5] * n, ps, ys), "vs_market": paired([c["market_belief"] for c in claims], ps, ys),
                      "accuracy": round(sum((p >= .5) == y for p, y in zip(ps, ys)) / n, 3), "mean_p": round(sum(ps) / n, 3), "note": note}
    add("0.5 (no information)", [.5] * n)
    add("LOO base rate", [(sum(ys) - y) / (n - 1) for y in ys])
    add("prediction market (humans)", [c["market_belief"] for c in claims])
    add("stats only: LOO logistic on log n, -log10 p (no LLM)",
        loo([[math.log(c["n_original"]), -math.log10(max(c["p_original_two_sided"], 1e-12))] for c in claims], ys))
    have = [m for m in MODELS if all(cache.get(f"{m}|{c['id']}", {}).get("p") is not None for c in claims)]
    for m in have:
        raw = [cache[f"{m}|{c['id']}"]["p"] for c in claims]
        add(f"{m} raw P(Yes)", raw); add(f"{m} LOO Platt", loo([[lg(p)] for p in raw], ys))
    for tag, grp in (("ensemble", [m for m in have if not m.startswith(("openrouter:", "zen:"))]), ("remote ensemble", [m for m in have if m.startswith(("openrouter:", "zen:"))])):
        if len(grp) > 1:
            ens = [sum(cache[f"{m}|{c['id']}"]["p"] for m in grp) / len(grp) for c in claims]
            add(f"{tag} mean raw", ens); add(f"{tag} LOO Platt", loo([[lg(p)] for p in ens], ys))
    res = {"n": n, "replicated": sum(ys), "models_complete": have, "answered": {m: sum(f"{m}|{c['id']}" in cache for c in claims) for m in MODELS},
           "rows": rows, "quota_hits": QUOTA, "note": "Brier: lower is better. CIs: 95% bootstrap. vs_*: paired Brier difference, negative = better than that baseline."}
    json.dump(res, open(out, "w"), indent=1); print(json.dumps(res, indent=1))

if __name__ == "__main__": main(sys.argv[1])
