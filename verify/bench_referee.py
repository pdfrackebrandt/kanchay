"""Brier score of Rivendell's AI referees against known replication outcomes (Frontier's 39-claim benchmark,
read-only). Each claim's paper text (full text if Frontier cached it, else title + abstract) goes through the SAME
blinded referee prompt the app uses. Predictions are appended to a ledger in the FRONTIER_SYNERGY schema.
Usage: python bench_referee.py out.json [ledger.jsonl]"""
import hashlib, json, os, random, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import llm, referee

FR = "/workspace/frontier"; CL = "/workspace/frontier-notes/studies/papers/claims"
KEYS = ["p_headline_robust", "p_headline_reproduces"]

def brier(ps, ys): return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
def boot(ps, ys, base, reps=2000):
    rng = random.Random(7); n = len(ys); d = [(p - y) ** 2 - (b - y) ** 2 for p, b, y in zip(ps, base, ys)]
    bs = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps))
    return [round(bs[int(.025 * reps)], 4), round(bs[int(.975 * reps)], 4)]

def main(out, ledger):
    claims = json.load(open(f"{FR}/benchmarks/replication.json"))["claims"]
    ab = json.load(open(f"{CL}/_abstracts.json")) if os.path.exists(f"{CL}/_abstracts.json") else {}
    cache_p = out + ".cache.json"; cache = json.load(open(cache_p)) if os.path.exists(cache_p) else {}
    llm.FALLBACK = ""
    for spec in ([] if os.environ.get("BENCH_SCORE_ONLY") else referee.MODELS):  # one model at a time: no Ollama model swaps between calls
      for c in claims:
        ft = f"{CL}/{c['id']}.txt"
        txt = open(ft, errors="ignore").read() if os.path.exists(ft) else ""
        src = "full text" if txt else "abstract"
        if not txt: txt = c["title"] + "\n\nAbstract\n" + (ab.get(c.get("openalex") or "", "") or "")
        body = llm.blind(txt)[: int(os.environ.get("VERIFY_REFEREE_CHARS", "12000"))]
        p = referee.prompt(body); ph = hashlib.sha256(p.encode()).hexdigest(); sha = hashlib.sha256(txt.encode()).hexdigest()
        if True:
            k = f"{spec}|{c['id']}"
            if k in cache: continue
            llm.SPEC = spec; t0 = time.time()
            if llm._is_ollama(spec) and not llm.ollama_model_available(llm._ollama_model(spec)):
                llm._log_ollama_skip(llm._ollama_model(spec)); ans = "ERROR unavailable"
            else:
                try: ans = llm.ask(p)
                except llm.OllamaUnavailable: ans = "ERROR unavailable"
                except Exception as e: ans = f"ERROR {e}"
            calls = referee.parse(ans); cache[k] = {"calls": calls, "src": src, "s": round(time.time() - t0)}
            if calls:
                referee.ledger_append([{"claim_id": f"bench:{c['id']}:{q}", "claim_text": referee.QUESTIONS[q], "model": spec,
                    "verdict": "yes" if calls[q] >= .5 else "no", "probability": calls[q],
                    "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "evidence_passage": (calls.get("summary") or "")[:300],
                    "paper_sha256": sha, "prompt_sha256": ph} for q in KEYS if calls.get(q) is not None], ledger)
            json.dump(cache, open(cache_p, "w")); print(c["id"], spec, src, calls and {q: calls[q] for q in KEYS}, cache[k]["s"], "s", flush=True)
    ys = [int(c["replicated"]) for c in claims]; res = {"n": len(ys), "replicated": sum(ys), "rows": {}}
    base_loo = [(sum(ys) - y) / (len(ys) - 1) for y in ys]
    res["baselines"] = {"0.5": 0.25, "loo base rate": round(brier(base_loo, ys), 4),
                        "prediction market (humans)": round(brier([c["market_belief"] for c in claims], ys), 4)}
    for q in KEYS:
        for spec in referee.MODELS + ["mean"]:
            ps, ok = [], 0
            for c in claims:
                if spec == "mean":
                    v = [cache.get(f"{m}|{c['id']}", {}).get("calls") for m in referee.MODELS]
                    v = [x[q] for x in v if x and x.get(q) is not None]
                else:
                    x = cache.get(f"{spec}|{c['id']}", {}).get("calls"); v = [x[q]] if x and x.get(q) is not None else []
                ps.append(sum(v) / len(v) if v else 0.5); ok += bool(v)
            res["rows"][f"{q} · {spec}"] = {"brier": round(brier(ps, ys), 4), "answered": ok,
                "vs_0.5_delta_ci": boot(ps, ys, [.5] * len(ys)), "vs_loo_base_delta_ci": boot(ps, ys, base_loo),
                "accuracy": round(sum((p >= .5) == y for p, y in zip(ps, ys)) / len(ys), 3), "mean_p": round(sum(ps) / len(ps), 3)}
    res["note"] = ("Outcome = a new-sample replication (Frontier benchmark). Rivendell's closest question is p_headline_robust; "
                   "p_headline_reproduces asks about rerunning the same code/data, so it is a proxy. Missing answers count as 0.5.")
    json.dump(res, open(out, "w"), indent=1); print(json.dumps(res["baselines"]), json.dumps(res["rows"], indent=0))

if __name__ == "__main__": main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "/workspace/repro/bench_ref_ledger.jsonl")
