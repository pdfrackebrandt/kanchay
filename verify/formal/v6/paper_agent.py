#!/usr/bin/env python3
"""Kanchay paper check with a strong runner: an agent (same provider-agnostic loop as agent_corebench.py) runs a replication package;
Kanchay's checker then compares (1) every shipped output file the run regenerated against the shipped copy, number by number
(code_check.compare, rtol 1e-6), and (2) the numbers the run produced against frozen paper-table targets (v4i2 targets.match,
with its chance-rate and binomial p-value). The agent never sees the paper text, the targets or this comparison.
Usage: paper_agent.py MANIFEST TARGETS.json OUTDIR id [id ...]"""
import hashlib, json, os, re, shutil, sys, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
FORMAL = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(FORMAL)); sys.path.insert(0, os.path.join(FORMAL, "v4i2")); sys.path.insert(0, HERE)
os.environ.setdefault("CB_WORK", "/workspace/corebench_work/paperC")
import agent_corebench as ac
import code_check
import targets as T
rc = ac.rc
SHA = hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()
TEXT_EXT = (".txt", ".csv", ".tex", ".md", ".json", ".log", ".out", ".html", ".ipynb", ".tsv", ".dat", ".rout", ".lst")
STAMP = 0
RUN_RE = re.compile(r"\b(python3?|Rscript|R CMD BATCH|jupyter|nbconvert|bash \S+\.sh|sh \S+\.sh|make|julia|octave)\b")
LOOK_RE = re.compile(r"\b(cat|head|less|more|grep|sed|awk|diff|cp|mv|rsync|ln)\b")

SYSTEM = """You are the execution agent for a computational-reproducibility check of a published paper's replication package.
The working directory {root} holds the package as deposited. Your job: run the package's full pipeline as its README / master script
describes, so that it REGENERATES its outputs (tables, logs, result files) in place. A separate checker later compares what the code
produced; you never see that comparison and you do not judge results.
Environment: Linux sandbox, only {root} (and {envdir}) is writable; network is available for installing packages only.
- python/pip: venv ({envdir}/venv) on Python 3.13 with the scientific stack; 'pip install X' installs into it.
- R 4.4.3: Rscript; install.packages('x', repos='https://cloud.r-project.org') goes to R_LIBS_USER.
- micromamba (conda-forge) for other Python/R versions or system libraries: micromamba create -y -p {envdir}/env -c conda-forge python=3.8 pip
- No Stata, MATLAB or GPU. 8 shared cores, about 3-4 GB RAM for you.
Rules:
1. You may install dependencies, fix author-machine paths (setwd, absolute paths), fix version incompatibilities, create missing folders,
   and switch GPU code to CPU. Do not change methods, data, seeds, parameters or anything that alters computed numbers. Never write,
   copy, move or edit output/result files by hand; never copy shipped outputs over regenerated ones; never print result values yourself.
2. Outputs must be written where the package normally writes them (overwrite the shipped versions by re-running the code).
3. Do not download the paper or its published results.
4. Every bash call starts a FRESH shell in {root}: chain 'cd dir && Rscript x.R'. Commands time out after the timeout you give (max 1800 s).
5. Be persistent: read errors, fix the environment, retry. If a step needs data that is not shipped or software we lack (Stata/MATLAB),
   run every other step that can run.
6. When finished (or clearly impossible), call done with a summary of what ran, what failed, and which outputs were regenerated.
Total time limit about {mins} minutes."""

def unpack(pkg, work):
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    for f in sorted(os.listdir(pkg)):
        p = os.path.join(pkg, f)
        if f.lower().endswith(".zip") and zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                code_check.safe_zip(z); z.extractall(work)
        elif os.path.isfile(p): shutil.copy(p, work)
        elif os.path.isdir(p): shutil.copytree(p, os.path.join(work, f), symlinks=True)
    for d in [x for x, _, _ in os.walk(work) if os.path.basename(x) == "__MACOSX"]: shutil.rmtree(d, ignore_errors=True)
    root = work
    while True:
        ents = [e for e in os.listdir(root) if not e.startswith(".")]
        if len(ents) == 1 and os.path.isdir(os.path.join(root, ents[0])): root = os.path.join(root, ents[0])
        else: return root

def check(root, before, t0, kd, steps_log):
    after = code_check.snapshot(root)
    shipped_hashes = set(hashlib.sha256(v.encode("utf-8", "ignore")).hexdigest() for v in before.values())
    files, tot, mm, notregen = [], 0, 0, 0
    for rel in sorted(set(before) & set(after)):
        try: regen = os.path.getmtime(os.path.join(root, rel)) != STAMP
        except OSError: regen = True
        if not regen: notregen += 1; continue
        a, b = code_check.PATHS.sub(" ", before[rel]), code_check.PATHS.sub(" ", after[rel])
        c = code_check.compare(a, b, rtol=1e-6)
        if c.get("n_orig"):
            tot += c["n_compared"]; mm += c["n_mismatch"]
            files.append({"file": rel, "n_orig": c["n_orig"], "n_rerun": c.get("n_rerun"), "n_compared": c["n_compared"], "n_mismatch": c["n_mismatch"]})
    toks = []
    for r_, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in ("_kanchay", ".rlib", ".git")]
        for f in fs:
            p = os.path.join(r_, f)
            try:
                if f.lower().endswith(TEXT_EXT) and os.path.getmtime(p) >= t0 and os.path.getsize(p) < 5e6:
                    s = open(p, errors="ignore").read()
                    if hashlib.sha256(s.encode("utf-8", "ignore")).hexdigest() in shipped_hashes: continue
                    toks += T.decimals(code_check.PATHS.sub(" ", s))
            except OSError: pass
    used_logs = 0
    return {"shipped_files_regenerated": len(files), "shipped_files_not_regenerated": notregen, "numbers_compared_to_shipped": tot,
            "mismatches": mm, "matched": tot - mm, "files": files[:200], "regen_tokens": sorted(set(toks)), "agent_logs_used": used_logs}

def audit(steps_log):
    flags = []
    for l in open(steps_log) if os.path.exists(steps_log) else []:
        for e in json.loads(l).get("exec", []):
            c = e["cmd"]
            if re.search(r"\b(cp|mv|rsync|ln|touch|install -m)\b", c) or ac.FAB_CMD.search(c): flags.append(c[:300])
    return flags

def do(man, tg_all, out, rid):
    m = json.load(open(man)); pkg = os.path.join(m["data_dir"], rid, "pkg")
    dest = os.path.join(out, rid); os.makedirs(dest, exist_ok=True)
    res = {"id": rid, "agent_sha256": ac.AGENT_SHA, "paper_agent_sha256": SHA, "model": ac.MODEL, "provider": ac.PROVIDER}
    work = os.path.join(rc.WORK, "P_" + rid); t0 = time.time()
    try:
        root = unpack(pkg, work)
        before = code_check.snapshot(root)
        before_hash = rc.snapshot(root)
        for r_, ds, fs in os.walk(root):
            for f in fs:
                try: os.utime(os.path.join(r_, f), (STAMP, STAMP))
                except OSError: pass
        tstart = time.time() - 1
        ac.keep_orig_code(root)
        files = rc.files_list(root, 400)
        readme = rc.readme(root)
        system = SYSTEM.format(root=root, envdir=rc.mm_dir(root), mins=ac.WALL_S // 60)
        first = "Package files (first 400):\n" + "\n".join(files) + "\n\nREADME (first 8 KB):\n" + readme + "\n\nStart."
        steps = os.path.join(dest, "agent_steps.jsonl")
        res["agent"] = ac.agent({"capsule_id": "paper-" + rid, "task_prompt": "", "questions": []}, root, steps, t0, system=system, first=first)
        kd = os.path.join(root, "_kanchay")
        c = check(root, before, tstart, kd, steps)
        res["shipped_text_outputs"] = len(before)
        tg = tg_all.get(rid)
        pt = {"targets": len(tg["targets"]) if tg else 0}
        if tg: pt.update(T.match(tg["targets"], c["regen_tokens"], seed=rid))
        res["paper_target"] = pt
        json.dump(c["regen_tokens"][:300000], open(os.path.join(dest, "regen_tokens.json"), "w"))
        res.update({k: v for k, v in c.items() if k != "regen_tokens"}); res["n_regen_tokens"] = len(c["regen_tokens"])
        res["audit_flags"] = audit(steps)
        res["fabrication_audit"] = ac.fabrication_audit(root, before_hash, steps, dest)
        os.makedirs(os.path.join(dest, "logs"), exist_ok=True)
        for f in sorted(os.listdir(kd)):
            p = os.path.join(kd, f)
            if f.endswith(".log") and os.path.getsize(p) < 2e6: shutil.copy(p, os.path.join(dest, "logs", f))
        res["status"] = "done"
    except rc.BudgetStop as e: res["status"] = "budget stop: " + str(e)
    except Exception as e: res["status"] = "error: %s: %s" % (type(e).__name__, str(e)[:300])
    finally:
        shutil.rmtree(work, ignore_errors=True); shutil.rmtree(rc.mm_dir(root if 'root' in dir() else work), ignore_errors=True)
    res["wall_s"] = round(time.time() - t0)
    json.dump(res, open(os.path.join(dest, "result.json"), "w"), indent=1)
    return res

if __name__ == "__main__":
    man, tgf, out = sys.argv[1:4]; ids = sys.argv[4:]
    tg_all = json.load(open(tgf)); os.makedirs(rc.WORK, exist_ok=True)
    for rid in ids:
        if os.path.exists(os.path.join(out, rid, "result.json")): continue
        r = do(man, tg_all, out, rid)
        print(json.dumps({k: r.get(k) for k in ("id", "status", "numbers_compared_to_shipped", "mismatches", "paper_target", "wall_s")}), flush=True)
        if str(r.get("status", "")).startswith("budget stop"): break
