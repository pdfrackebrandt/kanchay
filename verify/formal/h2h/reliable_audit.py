"""Reliable binding audit, used by the pre-declared gate rerun for every arm alike and by the frozen candidate.
The audit question and the parse are those of formal-v3 (judge prompt in "direct" mode, FAITHFUL needed). What changes is
availability:
- the pool is only free, non-Claude models whose family is known (POOL_FILE, ordered by a measured availability probe);
- for each claim, models of any family that judged that claim (and Claude, and the local Qwen model, which has its own audit
  in formal-v5) are skipped;
- each model is tried twice in a row, with exponential backoff and jitter, before the next model; whole rounds
  over the pool repeat until one model returns a parsable verdict, or until at least MIN_TRIES tries over at least MIN_SECONDS
  have failed, and only then does the audit fail closed; the first parsable verdict is final (a DIVERGE or UNCERTAIN is
  never retried on another model);
- every try is counted and returned (tries, failures by model and cause, seconds).
Usage: reliable_audit.py probe   (writes POOL_FILE)"""
import json, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
POOL_FILE = os.path.join(HERE, "auditor_pool.json")
MIN_SECONDS = int(os.environ.get("AUDIT_MIN_SECONDS", "1800"))
MIN_TRIES = int(os.environ.get("AUDIT_MIN_TRIES", "12"))
MAX_SECONDS = int(os.environ.get("AUDIT_MAX_SECONDS", "3600"))
SAME_MODEL_TRIES = 2
CANDIDATES = {
    "openrouter:baidu/ernie-5.5-flash-preview:free": "ernie",
    "openrouter:google/gemma-4-31b-it:free": "gemma",
    "openrouter:google/gemma-4-26b-a4b-it:free": "gemma",
    "openrouter:inclusionai/ling-3.2-flash:free": "ling",
    "zen:deepseek-v4.1-flash-free": "deepseek",
    "zen:mimo-v2.6-flash-free": "mimo",
    "zen:hy4-flash-free": "hunyuan",
}
EXCLUDED = {"nemotron": "family of the faithfulness judges", "claude": "translator family", "qwen": "has its own audit in formal-v5",
            "lfm-3-1.7b": "too small to judge", "big-pickle, iceman, beam, jev, tidepool-alpha, particle-1, flint": "family unknown"}


def family(spec):
    s = spec.lower()
    for f in ("nemotron", "gemma", "ernie", "ling", "deepseek", "mimo", "hy4", "longcat", "claude", "selfhost", "qwen"):
        if f in s:
            return {"hy4": "hunyuan", "selfhost": "qwen"}.get(f, f)
    return "unknown:" + s


def ask(spec, prompt, max_tokens=16000, timeout=600):
    import llm, models
    os.environ["VERIFY_LLM_MAX_TOKENS"] = str(max_tokens)
    if spec.startswith("openrouter:"):
        out, served = models._openrouter(spec.split(":", 1)[1], prompt, 0.0, max_tokens)
        if not served or not served.startswith(spec.split(":", 1)[1].replace(":free", "")):
            raise RuntimeError("served model mismatch")
    else:
        out = llm._ask1(spec, prompt, temperature=0.0, timeout=timeout) or ""
    return llm.strip_reasoning(out)


def pool():
    return json.load(open(POOL_FILE))["order"]


def audit(c, st, judge_models, log=None, sleep=time.sleep, asker=None, now=time.time, order=None):
    """Binding audit for one statement. judge_models: model specs that judged this claim; their families are skipped.
    ORDER overrides the pool (formal-v5 uses [\"selfhost\"] for its own Qwen audit, with the same retry rule)."""
    import formalize as F, formalize_v3 as V3
    asker = asker or ask
    banned = {family(m) for m in judge_models if m} | {"claude", "nemotron"}
    if order is None:
        banned.add("qwen")
        order = [m for m in pool() if family(m) not in banned]
    else:
        order = [m for m in order if family(m) not in banned]
    code = F.strip_lean_comments((st["preamble"] or "") + "\n\n" + st["head"])
    prompt = V3.judge_prompt(c, code, "direct")
    t0, tries, fails, rnd = now(), 0, {}, 0
    while order:
        for m in [x for x in order for _ in range(SAME_MODEL_TRIES)]:
            tries += 1
            try:
                r = asker(m, prompt)
                v = F.parse_verdict(r) if r and r.strip() else None
                cause = None if v else ("empty" if not (r or "").strip() else "unparsable")
            except Exception as e:
                v, cause = None, type(e).__name__ + ": " + str(e)[:80]
            if log:
                with open(log, "a") as f:
                    f.write(json.dumps({"role": "reliable_auditor", "model": m, "prompt": prompt, "verdict": v and v.get("verdict"),
                                        "error": cause}, ensure_ascii=False) + "\n")
            if v:
                return {"model": m, "verdict": v.get("verdict"), "problems": (v.get("problems") or [])[:6],
                        "ok": v.get("verdict") == "FAITHFUL", "tries": tries, "failures": fails, "seconds": round(now() - t0)}
            fails.setdefault(m, {}).setdefault(cause.split(":")[0], 0)
            fails[m][cause.split(":")[0]] += 1
            sleep(min(120, 5 * 2 ** min(rnd, 4)) * random.uniform(0.5, 1.5) if "429" in (cause or "") else random.uniform(1, 4))
        rnd += 1
        el = now() - t0
        if (tries >= MIN_TRIES and el >= MIN_SECONDS) or el >= MAX_SECONDS:
            break
        sleep(min(300, 30 * 2 ** min(rnd, 3)) * random.uniform(0.5, 1.5))
    return {"model": None, "verdict": None, "problems": [], "ok": False, "tries": tries, "failures": fails,
            "seconds": round(now() - t0), "failed_closed": True}


def install(qwen_audit=False):
    """Make formal-v3's binding audit (and, with QWEN_AUDIT, formal-v5's extra local-model audit) use this retry rule."""
    import formalize_v3 as V3

    def v3_audit(c, st, log, fa=None):
        jm = [(fa or {}).get("judge_bt", {}).get("model"), (fa or {}).get("judge_direct", {}).get("model")]
        a = audit(c, st, [m for m in jm if m] or ["nemotron"], log)
        if not qwen_audit:
            return a
        q = audit(c, st, [m for m in jm if m] or ["nemotron"], log, order=["selfhost"])
        return {"model": a["model"], "verdict": a["verdict"], "problems": a["problems"] + q["problems"], "ok": a["ok"] and q["ok"],
                "tries": a["tries"], "failures": a["failures"], "qwen": q}
    V3.audit = v3_audit
    return v3_audit


def probe():
    p = ('Reply with exactly this JSON and nothing else: {"verdict": "FAITHFUL", "problems": []}')
    res = []
    for m in CANDIDATES:
        ok, secs = 0, []
        for _ in range(3):
            t = time.time()
            try:
                r = ask(m, p, max_tokens=4000, timeout=120)
                ok += bool(r and "FAITHFUL" in r)
            except Exception:
                pass
            secs.append(time.time() - t)
            time.sleep(2)
        res.append({"model": m, "family": CANDIDATES[m], "ok": ok, "median_s": round(sorted(secs)[1], 1)})
        print(res[-1], flush=True)
    res.sort(key=lambda r: (-r["ok"], r["median_s"]))
    json.dump({"probed": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "results": res, "excluded": EXCLUDED,
               "order": [r["model"] for r in res if r["ok"] > 0] + [r["model"] for r in res if r["ok"] == 0]},
              open(POOL_FILE, "w"), indent=1)


if __name__ == "__main__" and sys.argv[1:] == ["probe"]:
    probe()
