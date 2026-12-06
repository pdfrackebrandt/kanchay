"""Code track: fetch a Zenodo replication package and an open-access copy of its paper, rerun it with verify/code_check.py,
and map the verdict to replicated | partial | failed | could-not-run.
Usage: code_eval.py prep SELECTION.json KEY OUT_MANIFEST.json DATA_DIR
       code_eval.py run MANIFEST.json OUT_DIR [record_id ...]"""
import difflib, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

VERSION = "code-v1"
WORK_ROOT = os.environ.get("CODE_EVAL_WORK", "/work/repro/formal_eval_work")
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_MAX_THREADS"):
    os.environ.setdefault("VERIFY_SB_" + _k, "1")
UA = {"User-Agent": "verify-eval/1.0 (mailto:ecc-research@users.noreply.github.com)"}


def get(url, timeout=300):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def paper_title(t):
    t = re.sub(r"^\s*replication (package|code|packages|archive)s?\s*(for|of)?\s*(the)?\s*(paper|manuscript)?:?\s*", "", t, flags=re.I)
    return t.strip(" \"'“”`:-")


def find_pdf(title, dest):
    q = urllib.parse.quote(title)
    try:
        res = json.loads(get("https://api.openalex.org/works?search=%s&per-page=10" % q, 60)).get("results", [])
    except Exception as e:
        return {"why": "openalex error %s" % type(e).__name__}
    best = None
    for w in res:
        s = difflib.SequenceMatcher(None, (w.get("title") or "").lower(), title.lower()).ratio()
        if s >= 0.9:
            best = w
            break
    if not best:
        return {"why": "no OpenAlex work with a matching title"}
    urls = []
    for loc in [best.get("best_oa_location")] + (best.get("locations") or []):
        if loc and loc.get("pdf_url") and loc["pdf_url"] not in urls:
            urls.append(loc["pdf_url"])
    for u in urls:
        try:
            b = get(u, 120)
            if b[:4] == b"%PDF":
                open(dest, "wb").write(b)
                return {"openalex": best["id"], "pdf_url": u, "sha256": hashlib.sha256(b).hexdigest()}
        except Exception:
            continue
    return {"openalex": best["id"], "why": "no downloadable open-access PDF (%d candidate urls)" % len(urls)}


def prep(selection, key, out_manifest, data_dir):
    sel = json.load(open(selection))[key]
    os.makedirs(data_dir, exist_ok=True)
    rows = []
    for r in sel:
        rid = r["id"]
        meta = json.loads(get("https://zenodo.org/api/records/%d" % rid, 60))
        d = os.path.join(data_dir, str(rid))
        os.makedirs(os.path.join(d, "pkg"), exist_ok=True)
        files = []
        for f in meta.get("files", []):
            p = os.path.join(d, "pkg", f["key"])
            if not os.path.exists(p):
                open(p, "wb").write(get(f["links"]["self"], 900))
            files.append({"name": f["key"], "sha256": sha(p), "bytes": os.path.getsize(p)})
        title = paper_title(meta["metadata"]["title"])
        pdf = find_pdf(title, os.path.join(d, "paper.pdf"))
        if pdf.get("sha256"):
            subprocess.run(["pdftotext", "-layout", os.path.join(d, "paper.pdf"), os.path.join(d, "paper.txt")], check=False)
        rows.append({"id": rid, "doi": meta.get("doi"), "title": title, "files": files, "paper": pdf})
        print(rid, len(files), "pdf" if pdf.get("sha256") else pdf.get("why"), flush=True)
        time.sleep(1)
    json.dump({"version": VERSION, "selection": key, "data_dir": data_dir, "records": rows}, open(out_manifest, "w"), indent=1, ensure_ascii=False)


def package_src(d):
    pk = os.path.join(d, "pkg")
    zips = [f for f in sorted(os.listdir(pk)) if f.lower().endswith(".zip")]
    if len(zips) == 1 and len(os.listdir(pk)) <= 3:
        return os.path.join(pk, zips[0])
    return pk


def outcome(cc):
    v = cc.get("verdict")
    runs = cc.get("runs") or []
    failed = [r for r in runs if r.get("rc") != 0 or r.get("error_cells", 0) > 0]
    pm_found = sum((f.get("paper_match") or {}).get("found", 0) for f in cc.get("files", []))
    pm_of = sum((f.get("paper_match") or {}).get("of", 0) for f in cc.get("files", []))
    ps = [(f.get("paper_match") or {}).get("p_value", 1.0) for f in cc.get("files", []) if (f.get("paper_match") or {}).get("of")]
    evidence = {"code_check_verdict": v, "numbers_compared_to_shipped": cc.get("numbers_compared", 0), "mismatches": cc.get("mismatches", 0),
                "runs": len(runs), "failed_runs": len(failed), "paper_decimals_found": pm_found, "paper_decimals_of": pm_of,
                "paper_match_min_p": min(ps) if ps else None}
    if v in ("not-runnable", "rejected"):
        tails = " ".join((r.get("tail") or "")[-400:] for r in runs)
        evidence["could_not_run_cause"] = ("timeout" if re.search(r"timed? ?out|TimeoutExpired", tails, re.I) else
                                           "missing data" if re.search(r"cannot open (file|the connection)|No such file|does not exist|FileNotFoundError|file not found", tails, re.I) else
                                           "no entry point or unsupported" if not runs else "crash")
        return "could-not-run", cc.get("why") or v, evidence
    evidence["matches_paper"] = bool(pm_of >= 10 and pm_found / pm_of >= 0.8 and ps and min(ps) < 1e-3)
    if v == "reproduced":
        return "replicated", "all %d regenerated numbers match the shipped outputs" % cc.get("numbers_compared", 0), evidence
    if v == "failed":
        return "failed", "match share %s against shipped outputs" % cc.get("match_share"), evidence
    if cc.get("numbers_compared", 0) == 0:
        if failed and not cc.get("files"):
            return "could-not-run", "runs failed and produced nothing comparable", evidence
        if pm_of >= 10 and pm_found >= 10 and pm_found / pm_of >= 0.8 and ps and min(ps) < 1e-3 and not failed:
            return "replicated", "no shipped outputs; %d of %d regenerated decimals appear in the paper" % (pm_found, pm_of), evidence
        if failed:
            return "partial", "some runs failed; nothing to compare against shipped outputs", evidence
        return "partial", "ran, but %d of %d regenerated decimals found in the paper text (no shipped outputs)" % (pm_found, pm_of), evidence
    return "partial", cc.get("why") or "match share %s" % cc.get("match_share"), evidence


def run(manifest, out_dir, ids=None):
    import code_check
    m = json.load(open(manifest))
    os.makedirs(out_dir, exist_ok=True)
    for r in m["records"]:
        if ids and str(r["id"]) not in ids:
            continue
        outp = os.path.join(out_dir, "%d.json" % r["id"])
        if os.path.exists(outp):
            continue
        d = os.path.join(m["data_dir"], str(r["id"]))
        os.makedirs(WORK_ROOT, exist_ok=True)
        work = os.path.join(WORK_ROOT, "work_%d" % r["id"])
        cj = os.path.join(out_dir, "%d.code_check.json" % r["id"])
        txt = os.path.join(d, "paper.txt") if os.path.exists(os.path.join(d, "paper.txt")) else ""
        t0 = time.time()
        try:
            code_check.run(package_src(d), txt, work, cj)
            cc = json.load(open(cj))
        except Exception as e:
            cc = {"verdict": "not-runnable", "why": "pipeline error: %s: %s" % (type(e).__name__, str(e)[:300])}
        o, why, ev = outcome(cc)
        json.dump({"version": VERSION, "id": r["id"], "title": r["title"], "paper_text": bool(txt), "outcome": o, "reason": why,
                   "evidence": ev, "seconds": round(time.time() - t0)}, open(outp, "w"), indent=1)
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(work + "_executed", ignore_errors=True)
        print(r["id"], o, why[:150], flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "prep":
        prep(*sys.argv[2:6])
    else:
        run(sys.argv[2], sys.argv[3], sys.argv[4:])
