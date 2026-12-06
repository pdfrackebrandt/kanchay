"""(C) AI REFEREE: several free models, blinded prompts, structured probabilistic calls.
Every call is appended to verify/ledger.jsonl (timestamp, sha256 of the blinded prompt, the PDF and the record).
Usage: referee.py paper.txt pdf_sha256 out.json"""
import datetime, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import llm
from math_check import author_names

LEDGER = os.environ.get("VERIFY_LEDGER", os.path.join(os.path.dirname(__file__), "ledger.jsonl"))
MODELS = os.environ.get("VERIFY_REFEREES", "ollama:qwen2.5-coder:7b-instruct,ollama:llama3.2:3b-orig").split(",")
QUESTIONS = {  # each: id -> question; answer is a probability in [0,1]; outcome later 1/0
 "p_headline_reproduces": "An independent team reruns the authors' code and data: probability the headline estimate is reproduced within rounding.",
 "p_headline_robust": "Probability the headline result keeps its sign and significance under reasonable alternative specifications.",
 "p_proof_gap": "Probability that at least one formal proposition/theorem has a substantive gap or error (0.0 if the paper has none).",
 "p_top_journal": "Probability this paper is (or will be) published in a top-5 economics journal.",
 # authenticity signals: prompts for human follow-up, never findings of misconduct
 "p_fabrication": "Probability that reported numbers are internally inconsistent or impossible (e.g. means/SDs impossible for the sample size, table totals that do not add up, implausible digit patterns).",
 "p_plagiarism": "Probability that substantial text or the core idea is copied from prior work without credit.",
 "p_phacking": "Probability of p-hacking signals: key p-values bunched just below 0.05, many unreported specifications, outcome or sample choices that look selected after seeing results.",
}
SCORES = ["importance", "novelty", "method_fit"]  # 1-5, not Brier-scored, compared with humans later
EXTRACT = {  # facts copied from the paper (not judgements); feed the stats-only baseline
 "headline_n": "sample size behind the headline estimate, as reported (number, or null if not reported)",
 "headline_p": "two-sided p-value of the headline estimate, as reported or implied by its stars/SE (number, or null)",
}

def prompt(text):
    qs = "\n".join(f'- "{k}": {v}' for k, v in QUESTIONS.items())
    return ("You are a referee. Read the anonymised paper excerpt and answer with ONE JSON object only, keys:\n"
            f'{", ".join(chr(34)+s+chr(34) for s in SCORES)} (integers 1-5),\n{qs}\n(each a probability between 0 and 1),\n'
            + "".join(f'"{k}": {v},\n' for k, v in EXTRACT.items()) +
            '"key_risks": list of up to 3 short strings, "summary": one sentence.\n\nPAPER:\n' + text)

def parse(ans):
    m = re.search(r"\{.*\}", ans, re.S)
    if not m: return None
    try: j = json.loads(m.group(0))
    except Exception: return None
    out = {}
    for k in QUESTIONS:
        try: p = float(j[k]); out[k] = min(1.0, max(0.0, p / 100 if p > 1 else p))
        except Exception: out[k] = None
    for s in SCORES:
        try:
            v = int(j[s])
            out[s] = v if 1 <= v <= 5 else None
        except Exception:
            out[s] = None
    for k in EXTRACT:
        try: out[k] = float(j[k])
        except Exception: out[k] = None
    out["key_risks"] = [str(x)[:200] for x in (j.get("key_risks") or [])][:3]
    out["summary"] = str(j.get("summary", ""))[:400]
    return out

def ledger_append(entries, path=None):
    """Append-only JSONL in the shared ledger schema, hash-chained via prev_hash (sha256 of the previous line)."""
    import fcntl
    path = path or LEDGER
    with open(path, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.seek(0)
        last = ""
        for line in f:
            if line.strip(): last = line.rstrip("\n")
        prev = hashlib.sha256(last.encode()).hexdigest() if last else "0" * 64
        for e in entries:
            line = json.dumps(dict(e, prev_hash=prev), sort_keys=True); f.write(line + "\n"); prev = hashlib.sha256(line.encode()).hexdigest()
        fcntl.flock(f, fcntl.LOCK_UN)

def verify_chain(path=None):
    prev = "0" * 64; n = 0; chained = False
    with open(path or LEDGER) as f: lines = f.readlines()
    for line in lines:
        line = line.rstrip("\n")
        if not line: continue
        j = json.loads(line)
        if "prev_hash" not in j:
            if chained: return False, n  # legacy lines only before the first chained line
            prev = hashlib.sha256(line.encode()).hexdigest(); continue
        chained = True
        if j["prev_hash"] != prev: return False, n
        prev = hashlib.sha256(line.encode()).hexdigest(); n += 1
    return True, n

def run(paper_txt, pdf_sha, out):
    raw = open(paper_txt, errors="ignore").read()
    head = raw[:raw.lower().find("abstract")] if "abstract" in raw.lower()[:5000] else raw[:1500]
    # blind: drop the title page block (names/affiliations), then strip names, urls, emails
    body = raw[len(head):] if len(head) < 5000 else raw
    text = llm.blind(body, author_names(raw))[: int(os.environ.get("VERIFY_REFEREE_CHARS", "12000"))]
    p = prompt(text); ph = hashlib.sha256(p.encode()).hexdigest()
    recs = []
    llm.FALLBACK = ""  # a referee is a named model: never let another model answer under its name
    for spec in MODELS:
        llm.SPEC = spec
        if llm._is_ollama(spec) and not llm.ollama_model_available(llm._ollama_model(spec)):
            llm._log_ollama_skip(llm._ollama_model(spec))
            ans = "ERROR unavailable"
        else:
            try: ans = llm.ask(p)
            except llm.OllamaUnavailable: ans = "ERROR unavailable"
            except Exception as e: ans = f"ERROR {e}"
        rec = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "pdf_sha256": pdf_sha,
               "referee": "model:" + spec, "prompt_sha256": ph, "questions_version": 3,
               "calls": parse(ans), "raw_sha256": hashlib.sha256(ans.encode()).hexdigest()}
        rec["record_sha256"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
        if rec["calls"]:
            ev = (rec["calls"].get("summary") or "")[:300]
            ledger_append([{"claim_id": f"{pdf_sha[:16]}:{k}", "claim_text": QUESTIONS[k], "model": spec,
                            "verdict": "yes" if rec["calls"][k] >= 0.5 else "no", "probability": rec["calls"][k], "time": rec["ts"],
                            "evidence_passage": ev, "paper_sha256": pdf_sha, "prompt_sha256": ph}
                           for k in QUESTIONS if rec["calls"].get(k) is not None])
        else: rec["error"] = ans[:200] if ans.startswith("ERROR") else "answer was not valid JSON"
        recs.append(rec)
    agg = {}
    for k in QUESTIONS:
        v = [r["calls"][k] for r in recs if r["calls"] and r["calls"][k] is not None]
        agg[k] = round(sum(v) / len(v), 3) if v else None
    json.dump({"questions": QUESTIONS, "referees": recs, "mean": agg, "stats_baseline": stats_only(recs)}, open(out, "w"), indent=1)

def stats_only(recs):
    """No-LLM baseline from the median extracted headline n and p (the extraction is by the models; the forecast is not)."""
    import statistics, stats_baseline
    get = lambda k: [r["calls"][k] for r in recs if r.get("calls") and isinstance(r["calls"].get(k), (int, float))]
    ns, ps = get("headline_n"), get("headline_p")
    if not ns or not ps: return {"p": None, "why": "the headline sample size or p-value was not found in the text"}
    n, p = statistics.median(ns), statistics.median(ps); q = stats_baseline.predict(n, p)
    return {"p": None if q is None else round(q, 3), "n": n, "p_value": p,
            "why": None if q is not None else "the extracted sample size or p-value was not usable"}

if __name__ == "__main__":
    run(*sys.argv[1:4])
