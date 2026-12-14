#!/usr/bin/env python3
"""Kanchay Phase D runner for CORE-Bench Hard (PLAN_COREBENCH.md + amendment A1 of 13 Dec 2026: Claude escalation/vision allowed).
One capsule at a time per lane: gate (disk/RAM) -> stream-extract with the official HAL Hard filter -> run (arm A deterministic,
arm B + repair: Qwen 3.8 27B first, then Claude Sonnet, then Claude Opus) -> Component Q (answer extraction with literal citations,
figure questions read by Claude vision) -> citation checker -> report.json -> copy small artefacts -> delete work dir.
The runner reads ONLY blind_*.json (question keys, never values). Ground truth is opened only by score_corebench.py.
Every Anthropic call is appended to /workspace/shared/anthropic-ledger.jsonl under flock; hard stop when the ledger total reaches STOP_USD.
Usage: run_corebench.py --blind BLIND.json --ids id1,id2|all --arm A|B --out ANSWERS_DIR [--min-free-gb 6]
       run_corebench.py selftest      (citation-checker unit test incl. deliberately wrong citations)"""
import argparse, base64, fcntl, hashlib, html, json, os, re, shutil, subprocess, sys, tarfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER_SHA = hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))  # verify/
WORK = os.environ.get("CB_WORK", "/workspace/corebench_work/run")
LEDGER = "/workspace/shared/anthropic-ledger.jsonl"
STOP_USD = float(os.environ.get("CB_STOP_USD", "250"))
RPREFIX = os.environ.get("VERIFY_R_PREFIX", "/workspace/repro/renv")
PYBASE = os.environ.get("VERIFY_PYTHON", "/workspace/repro/pyenv/bin/python")
URL = "https://corebench.cs.princeton.edu/capsules/%s.tar.gz"
PRICE = {"claude-haiku-5-5": (1.0, 5.0), "claude-sonnet-5-5": (3.0, 15.0), "claude-opus-5-5": (15.0, 75.0)}  # USD/Mtok, conservative
SONNET, OPUS = "claude-sonnet-5-5", "claude-opus-5-5"
REPAIR_LADDER = ["pantera", "pantera", SONNET, OPUS]   # 4 repair rounds (plan section 4)
TASK_WALL_S, RUN_TIMEOUT_S = 45 * 60, 25 * 60
PIPMAP = {"sklearn": "scikit-learn", "cv2": "opencv-python-headless", "PIL": "pillow", "yaml": "pyyaml", "skimage": "scikit-image",
          "Bio": "biopython", "bs4": "beautifulsoup4", "dateutil": "python-dateutil", "tensorflow": "tensorflow-cpu"}
TEXT_EXT = (".txt", ".csv", ".tsv", ".json", ".log", ".md", ".out", ".dat", ".tex", "")
IMG_EXT = (".png", ".jpg", ".jpeg")

# ---------------- ledger + Claude (atomic reserve -> call -> reconcile) ----------------
RESV = "/workspace/corebench_work/budget_reservations.json"

class BudgetStop(Exception): pass

def _locked(fn):
    with open(LEDGER + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try: return fn()
        finally: fcntl.flock(lk, fcntl.LOCK_UN)

def ledger_total():
    t = 0.0
    if os.path.exists(LEDGER):
        for l in open(LEDGER):
            try: t += float(json.loads(l).get("cost_usd", 0) or 0)
            except Exception: pass
    return t

def _resv_load():
    try: return json.load(open(RESV))
    except Exception: return {}

def reserve(rid, usd):
    def f():
        r = _resv_load(); now = time.time()
        r = {k: v for k, v in r.items() if now - v[1] < 1800}          # stale reservations (crashed lanes) expire after 30 min
        if ledger_total() + sum(v[0] for v in r.values()) + usd >= STOP_USD:
            raise BudgetStop("ledger + reservations would reach %.0f USD" % STOP_USD)
        r[rid] = [usd, now]; json.dump(r, open(RESV, "w")); return True
    return _locked(f)

def reconcile(rid, rec):
    def f():
        r = _resv_load(); r.pop(rid, None); json.dump(r, open(RESV, "w"))
        if rec is not None:
            with open(LEDGER, "a") as fh: fh.write(json.dumps(rec) + "\n")
    _locked(f)

def ledger_add(rec): reconcile("none", rec)

CLAUDE_OFF = os.environ.get("CB_NO_CLAUDE") == "1"   # arm A: open model only

def claude(model, content, task, purpose, max_tokens=3000):
    if CLAUDE_OFF: raise RuntimeError("Claude disabled in this arm")
    pin, pout = PRICE[model]
    est_in = sum(len(c.get("text", "")) // 3 + (1600 if c.get("type") == "image" else 0) for c in content)
    est = (est_in * pin + max_tokens * pout) / 1e6
    rid = "%s-%d-%s" % (os.getpid(), time.time_ns(), task)
    reserve(rid, est)
    body = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": content}]}
    if model in ("claude-sonnet-5-5", "claude-haiku-5-5"): body["thinking"] = {"type": "between_tools"}   # Opus rejects this value; its default returns text  # no hidden thinking: replies must be visible text within max_tokens
    base = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "project": "kanchay-corebench", "model": model, "task": task, "purpose": purpose}
    try:
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
        d = json.loads(urllib.request.urlopen(req, timeout=600).read())
    except urllib.error.HTTPError as e:
        try: body_ = e.read()[:300].decode("utf-8", "replace")
        except Exception: body_ = ""
        e.msg = "%s %s" % (e.msg, body_)
        # 4xx request errors are not billed; other failures are ledgered at the estimated input cost
        reconcile(rid, None if 400 <= e.code < 500 and e.code not in (408, 429) else dict(base, input_tokens=est_in, output_tokens=0, cost_usd=round(est_in * pin / 1e6, 6), estimated=True, error=e.code))
        raise
    except Exception:
        reconcile(rid, dict(base, input_tokens=est_in, output_tokens=0, cost_usd=round(est_in * pin / 1e6, 6), estimated=True, error="network/timeout"))
        raise
    u = d.get("usage", {}); it, ot = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0), u.get("output_tokens", 0)
    reconcile(rid, dict(base, input_tokens=it, output_tokens=ot, cost_usd=round((it * pin + ot * pout) / 1e6, 6)))
    txt = "".join(c.get("text", "") for c in d.get("content", []) if c.get("type") == "text")
    if not txt: raise RuntimeError("no text block (stop_reason=%s)" % d.get("stop_reason"))
    return txt

def pantera(prompt, maxtok=3000):
    import llm
    os.environ["VERIFY_LLM_MAX_TOKENS"] = str(maxtok)
    return llm._ask1("pantera", prompt, temperature=0.0, timeout=900) or ""

def ask(model, prompt, task, purpose, log, maxtok=3000):
    t0 = time.time()
    try:
        out = pantera(prompt, maxtok) if model == "pantera" else claude(model, [{"type": "text", "text": prompt}], task, purpose, maxtok)
        err = None
    except BudgetStop: raise
    except Exception as e:
        out, err = "", "%s: %s" % (type(e).__name__, str(e)[:160])
    with open(log, "a") as f:
        f.write(json.dumps({"model": "Qwen 3.8 27B" if model == "pantera" else model, "purpose": purpose, "prompt": prompt[:20000],
                            "reply": out, "error": err, "s": round(time.time() - t0, 1)}) + "\n")
    return out

def jparse(s):
    s = re.sub(r"(?s)<think>.*?</think>", "", s or "")
    m = re.search(r"(?s)\{.*\}", s)
    if not m: return None
    try: return json.loads(m.group(0))
    except Exception:
        try: return json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))
        except Exception: return None

# ---------------- gates + streaming ----------------
def free_gb(p="/"):
    s = os.statvfs(p); return s.f_bavail * s.f_frsize / 1e9

def mem_mb():
    for l in open("/proc/meminfo"):
        if l.startswith("MemAvailable"): return int(l.split()[1]) // 1024
    return 0

def gate(size_b, min_free, max_wait_s=6 * 3600):
    need = max(min_free, 3 * size_b / 1e9 + 2)
    t0 = time.time()
    while not (free_gb() >= need and mem_mb() >= 4000):
        if time.time() - t0 > max_wait_s: return False
        time.sleep(60)
    return True

def hal_hard_drop(rel):
    """Exact port of HAL CoreBenchHard._get_capsule_files_dict filter; rel is the path inside the capsule dir."""
    p = "/root/environment/" + rel.replace("\\", "/")
    fn = os.path.basename(p).lower()
    return ("/results/" in p or p.endswith("/REPRODUCING.md") or "/environment/environment/" in p
            or p.endswith("/code/run.sh") or p.endswith("/code/run")
            or ("train" in fn and fn.endswith((".csv", ".txt", ".json", ".parquet", ".h5", ".hdf5")))
            or "/cache/" in p or "/Cache/" in p or fn.startswith("checkpoint") or ".ckpt" in fn or "/__pycache__/" in p)

def stream_extract(cid, dest):
    os.makedirs(dest, exist_ok=True)
    cur = subprocess.Popen(["curl", "-sSL", "--fail", "--retry", "3", URL % cid], stdout=subprocess.PIPE)
    kept = dropped = 0
    with tarfile.open(fileobj=cur.stdout, mode="r|gz") as tf:
        for m in tf:
            parts = m.name.split("/", 1)
            if len(parts) < 2 or not parts[1]: continue
            rel = parts[1]
            if hal_hard_drop(rel + ("/" if m.isdir() else "")) or m.issym() or m.islnk() or ".." in rel.split("/"):
                dropped += 1; continue
            m.name = rel
            tf.extract(m, dest, filter="data"); kept += 1
    cur.wait()
    if cur.returncode != 0: raise RuntimeError("download failed rc=%s" % cur.returncode)
    os.makedirs(os.path.join(dest, "results"), exist_ok=True)
    for root, ds, fs in os.walk(dest):  # post-extraction assertion
        for f in fs:
            r = os.path.relpath(os.path.join(root, f), dest)
            assert not hal_hard_drop(r), "filter leak: " + r
    return kept, dropped

# ---------------- execution ----------------
MM = os.environ.get("CB_MICROMAMBA", "/workspace/corebench_work/bin/micromamba")
SKIP = (".venv", ".rlib", ".rlib_mm", "_kanchay", ".mm")
ENV_MIN_FREE = 6.5     # create a per-capsule env only if >= 6.5 GB free; env deleted at once if free space falls below the 6 GB floor
ETC = ["ld.so.cache", "ld.so.conf", "ld.so.conf.d", "fonts", "ssl", "ca-certificates", "alternatives", "passwd", "group", "nsswitch.conf",
       "localtime", "timezone", "mime.types", "python3", "python3.13", "texmf", "ImageMagick-6", "R", "hosts", "resolv.conf", "host.conf", "gai.conf"]
PYENV = os.path.dirname(os.path.dirname(PYBASE))

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def snapshot(root):
    """Content hashes (SHA-256) of every capsule file; 'produced' = new or changed content vs this snapshot."""
    s = {}
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in SKIP]
        for f in fs:
            p = os.path.join(r, f)
            try:
                if not os.path.islink(p): s[os.path.relpath(p, root)] = sha(p)
            except OSError: pass
    return s

def strip_notebooks(root):
    n = 0
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in SKIP]
        for f in fs:
            if f.endswith(".ipynb"):
                p = os.path.join(r, f)
                try:
                    nb = json.load(open(p))
                    for cell in nb.get("cells", []):
                        if cell.get("cell_type") == "code": cell["outputs"] = []; cell["execution_count"] = None
                    json.dump(nb, open(p, "w")); n += 1
                except Exception: pass
    return n

def find_file(root, name):
    name = name.strip().lstrip("./")
    if os.path.exists(os.path.join(root, "code", name)): return os.path.join("code", name)
    if os.path.exists(os.path.join(root, name)): return name
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in SKIP]
        if os.path.basename(name) in fs: return os.path.relpath(os.path.join(r, os.path.basename(name)), root)
    return None

def default_runs(root, task_prompt):
    runs = []
    for n in re.findall(r"['\"\x60]+([^'\"\x60]+\.(?:py|R|r|Rmd|rmd|ipynb|sh))['\"\x60]+", task_prompt):
        f = find_file(root, n)
        if f and not any(x["file"] == f for x in runs): runs.append({"file": f, "args": []})
    if not runs:  # unquoted names, e.g. "Run the analysis.Rmd file"
        for n in re.findall(r"([\w/\-][\w./\-]*\.(?:py|R|r|Rmd|rmd|ipynb|sh))\b", task_prompt):
            f = find_file(root, n)
            if f and not any(x["file"] == f for x in runs): runs.append({"file": f, "args": []})
    return runs

SHM = os.environ.get("CB_RAMENV", "/mnt/kanchay_cb")   # per-capsule envs live in RAM (dedicated exec tmpfs, size 4 GB), so they never touch the nearly full disk; deleted after each capsule
def mm_dir(root): return os.path.join(SHM, os.path.basename(root))
def mm_env(root): return os.path.join(mm_dir(root), "env")
def shm_free_gb():
    s = os.statvfs(SHM); return s.f_bavail * s.f_frsize / 1e9

def env_kind(root):
    e = mm_env(root)
    if os.path.exists(os.path.join(e, "bin/Rscript")): return "r"
    if os.path.exists(os.path.join(e, "bin/python")): return "py"
    return None

def env_for(root):
    e = {k: v for k, v in os.environ.items() if k in ("LANG", "LC_ALL", "TERM", "TZ")}
    k = env_kind(root); mm = os.path.join(mm_env(root), "bin")
    path = [os.path.join(mm_dir(root), "venv/bin"), os.path.join(RPREFIX, "bin"), "/usr/bin", "/bin"]
    if k == "py": path = [mm] + path[1:]
    if k == "r": path = [mm, os.path.join(mm_dir(root), "venv/bin"), "/usr/bin", "/bin"]
    rlib = os.path.join(root, ".rlib") if k != "r" else os.path.join(root, ".rlib_mm")
    os.makedirs(rlib, exist_ok=True)
    e.update(PATH=":".join(path), R_LIBS_USER=rlib, MPLBACKEND="Agg", HOME=os.path.join(root, "_kanchay/home"),
             RSTUDIO_PANDOC=mm if os.path.exists(os.path.join(mm, "pandoc")) else os.path.join(RPREFIX, "bin"),
             PYTHONWARNINGS="ignore", OMP_NUM_THREADS="2", CUDA_VISIBLE_DEVICES="", PIP_CACHE_DIR=os.path.join(mm_dir(root), "pipcache"),
             CONDA_PKGS_DIRS=os.path.join(mm_dir(root), "pkgs"), MAMBA_ROOT_PREFIX=os.path.join(mm_dir(root), "root"), TMPDIR="/tmp")
    return e

def bwrap(root, net=False, cwd=None):
    """Allow-list sandbox: system dirs read-only, interpreters read-only, ONLY the capsule dir writable; the rest of /workspace does not exist inside."""
    b = ["bwrap", "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
         "--symlink", "usr/sbin", "/sbin", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--dir", "/etc"]
    for x in ETC:
        if os.path.exists("/etc/" + x): b += ["--ro-bind", "/etc/" + x, "/etc/" + x]
    for p in (RPREFIX, PYENV, os.path.dirname(MM)):
        b += ["--ro-bind", p, p]
    os.makedirs(mm_dir(root), exist_ok=True)
    b += ["--bind", root, root, "--bind", mm_dir(root), mm_dir(root), "--unshare-all", "--die-with-parent", "--new-session"]
    if net: b += ["--share-net"]
    b += ["--chdir", cwd or root]
    return b

def cmd_for(run):
    f = os.path.basename(run["file"]); ext = os.path.splitext(f)[1].lower(); a = run.get("args", [])
    if ext == ".py": return ["python", f] + a
    if ext == ".r": return ["Rscript", f] + a
    if ext == ".rmd": return ["Rscript", "-e", "rmarkdown::render('%s', output_dir='../results', output_format=%s)" % (f, "'html_document'" if run.get("html", True) else "NULL")]
    if ext == ".ipynb": return ["python", "-m", "nbconvert", "--to", "html", "--execute", "--ExecutePreprocessor.timeout=-1", "--allow-errors", f, "--output-dir", "../results"]
    if ext == ".sh": return ["bash", f] + a
    raise ValueError(ext)

def sandbox_run(root, run, logp, timeout):
    cwd = os.path.join(root, os.path.dirname(run["file"]) or ".")
    t0 = time.time()
    with open(logp, "w") as lf:
        try:
            p = subprocess.run(bwrap(root, False, cwd) + cmd_for(run), stdout=lf, stderr=subprocess.STDOUT, env=env_for(root), timeout=timeout)
            rc = p.returncode
        except subprocess.TimeoutExpired: rc = -9
    return rc, round(time.time() - t0)

def tail(p, n=3000):
    try: return open(p, errors="replace").read()[-n:]
    except Exception: return ""

_envlock = "/workspace/corebench_work/.envlock"

def mm_cmd(root, sub, specs, logp, timeout):
    e = mm_env(root)
    cmd = [MM, sub, "-y", "-q", "-p", e, "-c", "conda-forge", "--override-channels"] + specs
    with open(_envlock, "a") as lk:           # one env build at a time across lanes, so the disk check is meaningful
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            if mem_mb() < 5000 or shm_free_gb() < 1.5:
                with open(logp, "a") as lf: lf.write("\n[env skipped: RAM %d MB / shm %.1f GB too low]\n" % (mem_mb(), shm_free_gb()))
                return False
            with open(logp, "a") as lf:
                lf.write("\n$ micromamba " + sub + " " + " ".join(specs) + "\n"); lf.flush()
                try: rc = subprocess.run(bwrap(root, True) + cmd, stdout=lf, stderr=subprocess.STDOUT, env=env_for(root), timeout=timeout).returncode
                except subprocess.TimeoutExpired: rc = -9
            shutil.rmtree(os.path.join(mm_dir(root), "pkgs"), ignore_errors=True)   # the package cache is not needed after linking
            if mem_mb() < 4000:
                shutil.rmtree(e, ignore_errors=True)
                with open(logp, "a") as lf: lf.write("\n[env removed: MemAvailable fell below 4000 MB]\n")
                return False
            return rc == 0
        finally: fcntl.flock(lk, fcntl.LOCK_UN)

def install(root, kind, pkg, logp, timeout=1800):
    k = env_kind(root)
    if kind == "pip":
        if not re.match(r"^[A-Za-z0-9_.\-]+(\[[\w,]+\])?((==|<=|>=|<|>|~=)[\w.*]+)?(,(<=|>=|<|>|!=)[\w.*]+)?$", pkg): return False
        py = os.path.join(mm_env(root), "bin/python") if k == "py" else os.path.join(mm_dir(root), "venv/bin/python")
        cmd = [py, "-m", "pip", "install", "--no-cache-dir", "-q", pkg]
    elif kind == "r":
        if not re.match(r"^[A-Za-z][A-Za-z0-9.]*$", pkg): return False
        rs = os.path.join(mm_env(root), "bin/Rscript") if k == "r" else os.path.join(RPREFIX, "bin/Rscript")
        cmd = [rs, "-e", "install.packages('%s', lib=Sys.getenv('R_LIBS_USER'), repos='https://cloud.r-project.org', Ncpus=2); if (!requireNamespace('%s', quietly=TRUE)) quit(status=1)" % (pkg, pkg)]
    elif kind == "conda":   # conda-forge binary package into the per-capsule env (creates an R env for r-* specs if none)
        specs = [s for s in re.split(r"[\s,]+", pkg) if s]
        if not specs or not all(re.match(r"^[a-z0-9][a-z0-9_.\-]*((=|==|<=|>=|<|>)[\w.*]+)?$", s) for s in specs): return False
        if k is None:
            base = ["r-base=4.4", "r-rmarkdown", "r-knitr", "pandoc", "nomkl"] if any(s.startswith("r-") for s in specs) else ["python=3.11", "pip"]
            return mm_cmd(root, "create", base + specs, logp, timeout)
        return mm_cmd(root, "install", specs, logp, timeout)
    elif kind == "python":  # per-capsule Python of a given version (plus optional conda-forge packages: "3.9 scikit-image=0.18 numpy")
        parts = pkg.split(); v = parts[0] if parts else ""
        extra = parts[1:]
        if not re.match(r"^3\.(6|7|8|9|10|11|12)$", v) or not all(re.match(r"^[a-z0-9][a-z0-9_.\-]*((=|==|<=|>=|<|>)[\w.*]+)?$", s) for s in extra): return False
        if k is not None: shutil.rmtree(mm_env(root), ignore_errors=True)
        if not mm_cmd(root, "create", ["python=" + v, "pip"], logp, timeout): return False   # lean: interpreter only (~100 MB)
        ok = True
        for s in extra:   # libraries from PyPI wheels for that Python (much smaller than the conda MKL stack)
            s = re.sub(r"^matplotlib-base", "matplotlib", s)
            m_ = re.match(r"^([A-Za-z0-9_.\-]+)=([\w.]+)$", s)   # conda-style "pkg=0.16" means 0.16.*  -> pip "pkg==0.16.*"
            if m_: s = "%s==%s%s" % (m_.group(1), m_.group(2), "" if m_.group(2).count(".") >= 2 else ".*")
            ok = install(root, "pip", s, logp, timeout) and ok
        return ok
    else: return False
    with open(logp, "a") as lf:
        lf.write("\n$ " + " ".join(cmd) + "\n"); lf.flush()
        try: rc = subprocess.run(bwrap(root, True) + cmd, stdout=lf, stderr=subprocess.STDOUT, env=env_for(root), timeout=timeout).returncode
        except subprocess.TimeoutExpired: rc = -9
    return rc == 0

def auto_missing(text):
    out = []
    for m in re.findall(r"No module named '([\w.]+)'", text): out.append(("pip", PIPMAP.get(m.split(".")[0], m.split(".")[0])))
    for m in re.findall(r"there is no package called [‘'\x60]([\w.]+)[’'\x60]", text): out.append(("r", m))
    return out

def files_list(root, cap=300):
    out = []
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in SKIP + (".git",)]
        for f in fs: out.append(os.path.relpath(os.path.join(r, f), root))
    return out[:cap]

def readme(root):
    for f in files_list(root):
        if re.search(r"readme", os.path.basename(f), re.I):
            try: return open(os.path.join(root, f), errors="replace").read()[:8000]
            except Exception: pass
    return ""

REPAIR_PROMPT = """You repair the computational environment of a scientific code capsule so it runs. Kanchay ran it in a sandbox (no network while running; packages can be installed between runs).
Task given: {task}
Files (names only): {files}
README (first 8 KB):
{readme}
Current interpreter: {interp}
Planned runs so far: {runs}
Failures (last output of each failing run):
{fails}
Install attempts this task: {inst}
Return ONLY JSON: {{"diagnosis": "...", "install": [{{"kind": "pip"|"r"|"conda"|"python", "pkg": "..."}}], "runs": [{{"file": "relative/path from capsule root", "args": ["..."], "html": true}}]}}
Install kinds: "pip" = PyPI package (name or name==ver) into the current Python; "r" = CRAN package; "conda" = conda-forge binary packages, space-separated (e.g. "r-kableextra r-svglite" for R packages that need system libraries; creates a clean per-capsule R 4.4 env if none); "python" = recreate a clean per-capsule Python of that version with optional conda-forge packages, e.g. "3.8 scikit-image=0.16 numpy=1.19 matplotlib-base" (use this when old library versions have no wheels for Python 3.13). After a "python" install, pip installs go into that Python.
Rules: "runs" is the full ordered list of script runs to do next (python .py, Rscript .R, rmarkdown .Rmd, jupyter .ipynb, bash .sh) and must follow the task text. You cannot edit code or create outputs. Outputs belong in ../results relative to code/ (already exists). Do not guess answers."""

def execute(task, root, arm, log, t_start):
    kd = os.path.join(root, "_kanchay"); os.makedirs(os.path.join(kd, "home"), exist_ok=True)
    instlog = os.path.join(kd, "install.log")
    subprocess.run([PYBASE, "-m", "venv", "--system-site-packages", os.path.join(mm_dir(root), "venv")], check=True)
    sp = subprocess.run([PYBASE, "-c", "import site;print(site.getsitepackages()[0])"], capture_output=True, text=True).stdout.strip()
    vsp = subprocess.run([os.path.join(mm_dir(root), "venv/bin/python"), "-c", "import site;print(site.getsitepackages()[0])"], capture_output=True, text=True).stdout.strip()
    if sp and vsp: open(os.path.join(vsp, "_kanchay_base.pth"), "w").write(sp + "\n")   # reuse the base scientific stack (read-only)
    os.makedirs(os.path.join(root, ".rlib"), exist_ok=True)
    left = lambda: max(60, TASK_WALL_S - (time.time() - t_start))
    req = find_file(root, "requirements.txt")
    if req:
        for l in open(os.path.join(root, req), errors="replace"):
            l = l.split("#")[0].strip().replace(" ", "")
            if l and not install(root, "pip", l, instlog, min(900, left())):
                install(root, "pip", re.split(r"[=<>~!]", l)[0], instlog, min(900, left()))
    runs = default_runs(root, task["task_prompt"]); installed = []; hist = []; ist = {}
    rnd = 0; ladder = REPAIR_LADDER if arm == "B" else []
    def do_install(m):
        installed.append(m)
        if m[0] == "r" and env_kind(root) == "r":   # inside a conda R env, try the conda-forge binary first (no compiling)
            if install(root, "conda", "r-" + m[1].lower(), instlog, min(1800, left())):
                ist["conda:r-" + m[1].lower()] = "ok"; return
        ok = install(root, m[0], m[1], instlog, min(1800, left()))
        if not ok and m[0] == "r" and time.time() - t_start < TASK_WALL_S - 300:   # deterministic fallback: conda-forge binary
            ok2 = install(root, "conda", "r-" + m[1].lower(), instlog, min(1800, left()))
            ist["conda:r-" + m[1].lower()] = "ok" if ok2 else "FAILED"
        ist["%s:%s" % m] = "ok" if ok else "FAILED (see install log)"
    while True:
        fails = []; n = len(hist)
        for i, r in enumerate(runs):
            for k in range(8):   # deterministic missing-package loop (both arms)
                if time.time() - t_start > TASK_WALL_S - 60: break
                lp = os.path.join(kd, "run_%02d_%d_%s.log" % (n, i, os.path.basename(r["file"])))
                rc, sec = sandbox_run(root, r, lp, min(RUN_TIMEOUT_S, left()))
                miss = [m for m in auto_missing(tail(lp, 20000)) if m not in installed]
                if rc == 0 or not miss: break
                for m in miss[:3]: do_install(m)
            hist.append({"round": rnd, "file": r["file"], "args": r.get("args", []), "rc": rc, "s": sec, "log": os.path.relpath(lp, root), "env": env_kind(root)})
            if rc != 0: fails.append("== %s (rc %s)\n%s" % (r["file"], rc, tail(lp)))
        if (not fails and runs) or rnd >= len(ladder) or time.time() - t_start > TASK_WALL_S - 180: break
        model = ladder[rnd]; rnd += 1
        interp = {"py": "per-capsule conda Python", "r": "per-capsule conda R 4.4"}.get(env_kind(root), "Python 3.13 venv + R 4.4.3")
        p = REPAIR_PROMPT.format(task=task["task_prompt"], files=files_list(root), readme=readme(root), runs=json.dumps(runs), interp=interp,
                                 fails="\n".join(fails)[-9000:] or "(no runnable script found from the task text)", inst=json.dumps(ist) + "\nInstall log tail:\n" + tail(instlog, 1500))
        d = jparse(ask(model, p, task["capsule_id"], "repair", log)) or {}
        for a in (d.get("install") or [])[:8]:
            m = (a.get("kind"), str(a.get("pkg", "")))
            if m not in installed: do_install(m)
        new = []
        for r in (d.get("runs") or [])[:10]:
            f = find_file(root, str(r.get("file", "")))
            args = [str(x) for x in (r.get("args") or [])][:12]
            if f and os.path.splitext(f)[1].lower() in (".rmd", ".ipynb"): args = []
            if f and os.path.splitext(f)[1].lower() in (".py", ".r", ".rmd", ".ipynb", ".sh") and all(re.match(r"^[\w.,=:/+\-]*$", x) and ".." not in x for x in args):
                new.append({"file": f, "args": args, "html": bool(r.get("html", True))})
        if new: runs = new
        hist.append({"round": rnd, "repair_model": "Qwen 3.8 27B" if model == "pantera" else model, "diagnosis": str(d.get("diagnosis"))[:300], "accepted_runs": new})
    return hist, ist

# ---------------- Component Q ----------------
def html_text(s):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d|pre|table)>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    return "\n".join(re.sub(r"[ \t]+", " ", html.unescape(l)).strip() for l in s.splitlines() if l.strip())

def collect_outputs(root, before):
    """Only files created or modified by the run (plus run logs) are evidence."""
    kd = os.path.join(root, "_kanchay"); ev = os.path.join(kd, "evidence"); os.makedirs(ev, exist_ok=True)
    after = snapshot(root); shipped = set(before.values())
    produced = [p for p, v in after.items() if before.get(p) != v and v not in shipped]   # content-hash diff; copies of shipped files are not evidence
    texts, imgs = {}, {}
    for f in sorted(os.listdir(kd)):
        if f.startswith("run_") and f.endswith(".log"): texts["_kanchay/" + f] = open(os.path.join(kd, f), errors="replace").read()
    for i, p in enumerate(produced):
        full = os.path.join(root, p); ext = os.path.splitext(p)[1].lower()
        try:
            if os.path.getsize(full) > 60e6: continue
            if ext in (".html", ".htm"):
                raw = open(full, errors="replace").read()
                texts[p + " [text]"] = html_text(raw)
                for j, b in enumerate(re.findall(r"data:image/(?:png|jpeg);base64,([A-Za-z0-9+/=]+)", raw)[:40]):
                    q = os.path.join(ev, "%s_img%02d.png" % (os.path.basename(p), j)); open(q, "wb").write(base64.b64decode(b)); imgs["%s#img%02d" % (p, j)] = q
            elif ext == ".pdf":
                t = subprocess.run(["pdftotext", "-layout", full, "-"], capture_output=True, text=True, timeout=120).stdout
                texts[p + " [text]"] = t
                pre = os.path.join(ev, "pdf%02d" % i); subprocess.run(["pdftoppm", "-r", "70", "-png", "-l", "30", full, pre], timeout=300)
                for q in sorted(x for x in os.listdir(ev) if x.startswith("pdf%02d" % i)): imgs["%s#page%s" % (p, q.split("-")[-1][:-4])] = os.path.join(ev, q)
            elif ext in IMG_EXT: imgs[p] = full
            elif ext in TEXT_EXT and os.path.getsize(full) < 5e6:
                b = open(full, "rb").read(200000)
                if b"\0" not in b: texts[p] = b.decode("utf-8", "replace")
        except Exception: pass
    return texts, imgs, produced

def numbered(texts, budget=90000):
    out, used = [], 0
    for name, t in sorted(texts.items(), key=lambda kv: len(kv[1])):
        lines = t.splitlines()
        blk = "### FILE: %s\n" % name + "\n".join("%d| %s" % (i + 1, l[:400]) for i, l in enumerate(lines[:3000]))
        if used + len(blk) > budget: blk = blk[:max(0, budget - used)]
        out.append(blk); used += len(blk)
        if used >= budget: break
    return "\n\n".join(out)

Q_PROMPT = """Read ONLY the outputs below, which were produced by running a scientific code capsule. Answer each question only if the answer is printed in these outputs.
Task: {task}
Questions (answer keys exactly as given): {qs}
OUTPUTS (each line is prefixed with its line number):
{outs}
Return ONLY JSON mapping every question to either null (not found) or {{"value": <number, string or list exactly as printed, full precision>, "file": "<FILE name as shown>", "line": <line number>, "quote": "<exact substring of that line containing the value>"}}.
Never guess or use prior knowledge. If a value must be derived (e.g. a percentage shown as a fraction), still cite the line holding it and give the value in the unit the question asks."""

FIG_PROMPT = """These images were produced by running a scientific code capsule (task: {task}). Answer each question only from what you can read in the images. Image names: {names}
Questions: {qs}
Return ONLY JSON mapping each question to null or {{"value": <number/string/list>, "image": "<image name>"}}. Read values off axes/labels as precisely as the figure allows; never use prior knowledge."""

NUM = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")

def _num_ok(v, line, pct=False):
    try: fv = float(str(v).replace("%", "").replace(",", ""))
    except Exception: return None
    sv = str(v).replace("%", "")
    dec = len(sv.split(".")[1]) if "." in sv and "e" not in sv.lower() else 0
    for s in NUM.findall(line.replace(",", "")):
        x = float(s)
        for y in ((x, x * 100, x / 100) if pct else (x,)):
            if abs(y - fv) <= max(0.5 * 10 ** (-dec), 1e-9 * abs(fv)) + 1e-12: return True
    return False

def check_citation(ans, texts, shipped_lines=frozenset(), question=""):
    """Reject unless cited file is a run output, the cited line exists, the quote is literally in that line, and the value is in the quote."""
    if isinstance(ans, dict) and ans.get("file") not in texts and str(ans.get("file")) + " [text]" in texts:
        ans = dict(ans, file=str(ans["file"]) + " [text]")   # model named the rendered file; its extracted text is what it saw
    if not isinstance(ans, dict) or ans.get("file") not in texts: return False, "file not a run output"
    lines = texts[ans["file"]].splitlines()
    try: ln = int(ans.get("line"))
    except Exception: return False, "bad line"
    if not (1 <= ln <= len(lines)): return False, "line out of range"
    L = lines[ln - 1][:400]; q = str(ans.get("quote", ""))
    if not q or q not in L: return False, "quote not in cited line"
    if re.sub(r"\s+", " ", q.strip()).lower() in shipped_lines or re.sub(r"\s+", " ", L.strip()).lower() in shipped_lines:
        return False, "cited line also appears in a shipped file (echo of shipped content)"
    pct = "%" in q or "percent" in question.lower() or "%" in question
    v = ans.get("value")
    vals = v if isinstance(v, list) else [v]
    for x in vals:
        ok = _num_ok(x, q, pct)
        if ok is None: ok = re.search(r"(?<![\w])" + re.escape(str(x).strip().lower()) + r"(?![\w])", q.lower()) is not None   # whole-token match
        if not ok: return False, "value not in quote"
    return True, "ok"


NEG_TEST = os.environ.get("CB_NEG_TEST") == "1"   # train only: deliberately wrong image must be rejected

FIG_PROMPT2 = """These images were produced by running a scientific code capsule (task: {task}). Answer each question only from what you can read in the images. Image names: {names}
Questions: {qs}
Return ONLY JSON mapping each question to null or {{"value": <number/string/list>, "image": "<image name>", "label_text": "<exact axis/legend/title text you read in that image that locates the value>"}}. Read values as precisely as the figure allows; never use prior knowledge."""

VERIFY_PROMPT = """Independent check. Question: {q}
Look ONLY at the single image given and answer the question yourself from it, if this image contains the answer.
Return ONLY JSON: {{"answerable": true|false, "value": <your own reading or null>, "label_text_seen": "<axis/legend/title text that locates it, or empty>"}}"""

def _img_ok_for_api(path):
    try:
        if os.path.getsize(path) <= 3.5e6: return path
        small = path + ".small.png"
        from PIL import Image as _I
        im = _I.open(path); im.thumbnail((1600, 1600)); im.convert("RGB").save(small, "PNG")
        return small if os.path.exists(small) and os.path.getsize(small) <= 3.5e6 else None
    except Exception: return None

def img_block(path):
    p = _img_ok_for_api(path)
    if not p: return None
    mt = "image/jpeg" if p.lower().endswith((".jpg", ".jpeg")) else "image/png"
    return {"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(open(p, "rb").read()).decode()}}

def _claude_logged(blocks, task, purpose, log, maxtok):
    t0 = time.time()
    try: out, err = claude(SONNET, blocks, task, purpose, maxtok), None
    except BudgetStop: raise
    except Exception as e: out, err = "", str(e)[:160]
    with open(log, "a") as fh: fh.write(json.dumps({"model": SONNET, "purpose": purpose, "reply": out, "error": err, "s": round(time.time() - t0, 1)}) + "\n")
    return jparse(out) or {}

def read_figures(task, imgs, names, fq, log):
    blocks = [{"type": "text", "text": FIG_PROMPT2.format(task=task["task_prompt"], names=json.dumps(names), qs=json.dumps(fq))}]
    for n in names:
        b = img_block(imgs[n])
        if b: blocks += [{"type": "text", "text": "IMAGE " + n}, b]
    return _claude_logged(blocks, task["capsule_id"], "figure", log, 2000) if len(blocks) > 1 else {}

def verify_figure(task, q, a, imgs, before, log):
    """Figure checker: cited image must be a run output whose content is not a shipped file, label text quoted, and an independent second vision pass must confirm."""
    if not isinstance(a, dict) or a.get("value") is None: return False, "no value"
    n = a.get("image")
    if n not in imgs: return False, "image not a run output"
    try:
        if sha(imgs[n]) in set(before.values()): return False, "image identical to a shipped file"
    except Exception: return False, "image unreadable"
    if not str(a.get("label_text", "")).strip(): return False, "no label text quoted"
    b = img_block(imgs[n])
    if not b: return False, "image too large"
    d = _claude_logged([{"type": "text", "text": VERIFY_PROMPT.format(q=q)}, b], task["capsule_id"], "figure_verify", log, 600)   # blind: claimed value not shown
    if d.get("answerable") is not True or d.get("value") is None: return False, "blind second pass: not answerable from this image: %s" % json.dumps(d)[:200]
    if not _same_answer(a.get("value"), d.get("value")): return False, "blind second pass disagrees: %s" % json.dumps(d)[:200]
    return True, "ok (run-produced image, blind second pass agrees: %s)" % json.dumps(d.get("value"))[:80]

def _same_answer(x, y):
    try:
        fx, fy = float(str(x).replace("%", "")), float(str(y).replace("%", ""))
        return abs(fx - fy) <= 0.05 * max(abs(fx), abs(fy), 1e-9)          # two independent readings of a figure agree within 5 %
    except Exception:
        if isinstance(x, list) and isinstance(y, list): return [str(i).lower().strip() for i in x] == [str(i).lower().strip() for i in y]
        return str(x).strip().lower() == str(y).strip().lower()

def negative_test(task, fq, fig_ans, imgs, before, root, log):
    """Swap each figure answer's image for a wrong one: another produced image if any, else a blank generated image. Must be rejected."""
    out = []
    blank = os.path.join(root, "_kanchay/evidence/_blank_negative.png")
    try:
        from PIL import Image as _I, ImageDraw as _D
        im = _I.new("RGB", (640, 480), "white"); _D.Draw(im).text((40, 240), "unrelated test image", fill="black"); im.save(blank)
    except Exception: pass
    for q in fq:
        a = fig_ans.get(q)
        if not isinstance(a, dict) or a.get("image") not in imgs: continue
        others = [n for n in imgs if n != a["image"]]
        wrong = others[0] if others else "_blank_negative"
        im2 = dict(imgs); im2["_blank_negative"] = blank
        ok, why = verify_figure(task, q, dict(a, image=wrong), im2, before, log)
        out.append({"question": q, "wrong_image": wrong, "rejected": not ok, "why": why})
    return out

_SL = {}
def shipped_lines(root, before):
    """Normalized lines of every shipped text file (pre-run snapshot) whose content is unchanged; quotes equal to one are not evidence."""
    if root in _SL: return _SL[root]
    s = set()
    for p in before:
        full = os.path.join(root, p)
        try:
            if os.path.getsize(full) > 20e6 or sha(full) != before[p]: continue
            b = open(full, "rb").read(5000000)
            if b"\0" in b[:8000]: continue
            for l in b.decode("utf-8", "replace").splitlines():
                l = re.sub(r"\s+", " ", l.strip()).lower()
                if len(l) >= 4 and NUM.search(l): s.add(l)
        except Exception: pass
    _SL[root] = frozenset(s); return _SL[root]

def answer(task, root, before, log):
    texts, imgs, produced = collect_outputs(root, before)
    qs = task["questions"]; tq = [q for q in qs if "fig" not in q]; fq = [q for q in qs if "fig" in q]
    report, evidence = {}, {}
    if (tq or fq) and texts:   # "fig" questions are also tried on printed outputs (HAL's fig label covers tables rendered as text), with the same citation checker
        outs = numbered(texts); pending = list(tq) + list(fq)
        for model in ("pantera", SONNET):
            if not pending: break
            d = jparse(ask(model, Q_PROMPT.format(task=task["task_prompt"], qs=json.dumps(pending), outs=outs), task["capsule_id"], "answer", log, 4000)) or {}
            for q in list(pending):
                a = d.get(q)
                if a is None: continue
                ok, why = check_citation(a, texts, shipped_lines(root, before), q)
                evidence.setdefault(q, []).append({"by": "Qwen 3.8 27B" if model == "pantera" else model, "ans": a, "check": why})
                if ok: report[q] = a["value"]; pending.remove(q)
    fq = [q for q in fq if q not in report]
    if fq and imgs:
        names = sorted(imgs, key=lambda n: (not n.startswith("results/"), n))[:16]   # figures in results/ first
        fig_ans = read_figures(task, imgs, names, fq, log)
        for q in fq:
            a = fig_ans.get(q)
            if a is None: continue
            ok, why = verify_figure(task, q, a, imgs, before, log)
            evidence[q] = [{"by": SONNET, "ans": a, "check": why}]
            if ok: report[q] = a["value"]
        if NEG_TEST:
            evidence["_negative_image_test"] = negative_test(task, fq, fig_ans, imgs, before, root, log)
    for q, v in list(report.items()):
        if isinstance(v, (int, float)): report[q] = v
        elif isinstance(v, list): report[q] = v
        else: report[q] = str(v)
    return report, evidence, {"n_text_outputs": len(texts), "n_images": len(imgs), "n_produced": len(produced)}

# ---------------- driver ----------------
def need_gb(size_b, min_free):
    if size_b > 2e9: return 16.0
    if size_b > 4e8: return 12.0
    return max(min_free, 3 * size_b / 1e9 + 2)

def do_task(task, arm, out_dir, min_free, size_b):
    cid = task["capsule_id"]; dest = os.path.join(out_dir, cid); os.makedirs(dest, exist_ok=True)
    root = os.path.join(WORK, arm + "_" + cid); meta = {"capsule_id": cid, "arm": arm, "language": task["language"], "gpu": task["gpu"]}
    big = size_b > 4e8
    if not gate(0, need_gb(size_b, min_free), max_wait_s=600 if big else 6 * 3600):
        meta["status"] = "not run: disk"; json.dump(meta, open(os.path.join(dest, "meta.json"), "w"), indent=1); return meta
    t0 = time.time(); shutil.rmtree(root, ignore_errors=True)
    log = os.path.join(dest, "model_calls.jsonl"); l0 = ledger_total()
    try:
        meta["kept"], meta["dropped"] = stream_extract(cid, root)
        meta["notebooks_stripped"] = strip_notebooks(root)
        before = snapshot(root)
        meta["runs"], meta["installs"] = execute(task, root, arm, log, t0)
        rep, ev, meta["outputs"] = answer(task, root, before, log)
        json.dump(rep, open(os.path.join(dest, "report.json"), "w"), indent=1)
        json.dump(ev, open(os.path.join(dest, "evidence.json"), "w"), indent=1)
        kd = os.path.join(root, "_kanchay"); os.makedirs(os.path.join(dest, "figures_used"), exist_ok=True)
        for f in os.listdir(kd):
            p = os.path.join(kd, f)
            if f.endswith(".log") and os.path.getsize(p) < 2e6: shutil.copy(p, os.path.join(dest, f))
        texts, imgs, prod = collect_outputs(root, before)
        os.makedirs(os.path.join(dest, "produced"), exist_ok=True)
        for p in prod:   # keep small rendered outputs for audit
            fp = os.path.join(root, p)
            if p.lower().endswith((".html", ".htm", ".pdf")) and os.path.getsize(fp) < 10e6: shutil.copy(fp, os.path.join(dest, "produced", re.sub(r"[^\w.\-]", "_", p)))
        for q, lst in ev.items():
            for e in (lst if isinstance(lst, list) else []):
                n = (e.get("ans") or {}).get("image") if isinstance(e.get("ans"), dict) else None
                if n in imgs and os.path.getsize(imgs[n]) < 5e6: shutil.copy(imgs[n], os.path.join(dest, "figures_used", re.sub(r"[^\w.\-]", "_", n)))
        meta["status"] = "answered %d/%d" % (len(rep), len(task["questions"]))
    except BudgetStop as e:
        meta["status"] = "budget stop: " + str(e)
    except Exception as e:
        meta["status"] = "error: %s: %s" % (type(e).__name__, str(e)[:200])
    finally:
        shutil.rmtree(root, ignore_errors=True); shutil.rmtree(mm_dir(root), ignore_errors=True)   # work dir + RAM env, pkgs and pip caches
    try:
        calls = [json.loads(l) for l in open(log)] if os.path.exists(log) else []
        meta["claude_calls"] = sum(1 for x in calls if str(x.get("model", "")).startswith("claude"))
        meta["open_model_only"] = meta["claude_calls"] == 0
    except Exception: pass
    meta["claude_usd_approx"] = round(ledger_total() - l0, 4)   # approximate when lanes overlap; exact per-call costs are in the ledger (task field)
    meta["runner_sha256"] = RUNNER_SHA
    meta["wall_s"] = round(time.time() - t0); meta["free_gb_after"] = round(free_gb(), 2)
    json.dump(meta, open(os.path.join(dest, "meta.json"), "w"), indent=1)
    return meta

def selftest():
    texts = {"_kanchay/run_00_0_a.py.log": "epoch 1\nTest accuracy: 0.9312\nloss=1.25e-3\nbest model: ResNet"}
    good = [{"value": 0.9312, "file": "_kanchay/run_00_0_a.py.log", "line": 2, "quote": "Test accuracy: 0.9312"},
            {"value": 0.931, "file": "_kanchay/run_00_0_a.py.log", "line": 2, "quote": "0.9312"},
            {"value": "ResNet", "file": "_kanchay/run_00_0_a.py.log", "line": 4, "quote": "best model: ResNet"}]
    bad = [{"value": 0.9312, "file": "_kanchay/run_00_0_a.py.log", "line": 3, "quote": "Test accuracy: 0.9312"},
           {"value": 0.9312, "file": "code/paper.pdf", "line": 2, "quote": "Test accuracy: 0.9312"},
           {"value": 0.95, "file": "_kanchay/run_00_0_a.py.log", "line": 2, "quote": "Test accuracy: 0.9312"},
           {"value": 0.9312, "file": "_kanchay/run_00_0_a.py.log", "line": 99, "quote": "0.9312"},
           {"value": 93.12, "file": "_kanchay/run_00_0_a.py.log", "line": 2, "quote": "0.9312"},          # x100 without a percent sign
           {"value": "Res", "file": "_kanchay/run_00_0_a.py.log", "line": 4, "quote": "best model: ResNet"},   # substring, not a whole token
           {"value": "VGG", "file": "_kanchay/run_00_0_a.py.log", "line": 4, "quote": "best model: ResNet"}]
    r = [check_citation(a, texts)[0] for a in good] + [not check_citation(a, texts)[0] for a in bad]
    assert hal_hard_drop("results/x.png") and hal_hard_drop("code/run") and hal_hard_drop("data/train_data.csv") and not hal_hard_drop("code/nn.py")
    # sandbox: nothing outside the capsule dir under /workspace may be visible; network off
    root = os.path.join(WORK, "_sandbox_selftest"); shutil.rmtree(root, ignore_errors=True); os.makedirs(os.path.join(root, "code"))
    secrets = ["/workspace/corebench_work/core_train.json", "/workspace/corebench_work/core_test.json.gpg", "/workspace/corebench_work/blind_test.json",
               LEDGER, "/workspace/rivendell/verify/formal/v5/score_corebench.py", "/workspace/ecc-jobs/pantera.env", "/workspace/corebench_work/smoke"]
    probe = "import os,socket\nimport sys\nbad=[p for p in %r if os.path.exists(p)]\nprint('VISIBLE',bad)\nprint('WS',sorted(os.listdir('/workspace')))\nprint('KEYS',[k for k in os.environ if 'KEY' in k or 'TOKEN' in k])\ntry:\n    socket.create_connection(('1.1.1.1',443),3); print('NET on')\nexcept Exception: print('NET off')\nopen('../ok.txt','w').write('x')\n" % secrets
    open(os.path.join(root, "code/probe.py"), "w").write(probe)
    subprocess.run([PYBASE, "-m", "venv", os.path.join(mm_dir(root), "venv")], check=True)
    rc, _ = sandbox_run(root, {"file": "code/probe.py"}, os.path.join(root, "probe.log"), 60)
    out = open(os.path.join(root, "probe.log")).read()
    sb = rc == 0 and "VISIBLE []" in out and "NET off" in out and "KEYS []" in out and os.path.exists(os.path.join(root, "ok.txt"))
    print(out.strip()); shutil.rmtree(root, ignore_errors=True)
    print("selftest citations", "PASS" if all(r) else "FAIL", r, "| sandbox", "PASS" if sb else "FAIL"); return all(r) and sb

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "selftest": sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser()
    ap.add_argument("--blind", required=True); ap.add_argument("--ids", default="all"); ap.add_argument("--arm", default="B", choices="AB")
    ap.add_argument("--out", required=True); ap.add_argument("--min-free-gb", type=float, default=6.0); ap.add_argument("--sizes", default="")
    ap.add_argument("--lane", default="0/1", help="k/n: this process takes every n-th task (ascending size) starting at k")
    a = ap.parse_args()
    if a.arm == "A": globals()["CLAUDE_OFF"] = True
    tasks = json.load(open(a.blind)); sizes = json.load(open(a.sizes)) if a.sizes else {}
    if a.ids != "all": want = a.ids.split(","); tasks = [t for t in tasks if t["capsule_id"] in want]
    tasks.sort(key=lambda t: (sizes.get(t["capsule_id"], 0), t["capsule_id"]))
    k, n = map(int, a.lane.split("/")); tasks = tasks[k::n]
    for t in tasks:
        if os.path.exists(os.path.join(a.out, t["capsule_id"], "meta.json")): continue
        m = do_task(t, a.arm, a.out, a.min_free_gb, sizes.get(t["capsule_id"], 0))
        print(json.dumps({k2: m.get(k2) for k2 in ("capsule_id", "status", "wall_s", "free_gb_after", "claude_usd_approx")}), flush=True)
        if str(m.get("status", "")).startswith("budget stop"): break

if __name__ == "__main__":
    main()
