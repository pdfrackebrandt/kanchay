"""CODE check: run a replication package in a working copy, compare regenerated outputs to the outputs the
authors shipped, and look up regenerated numbers in the paper text.
Usage: code_check.py code_dir_or_zip paper.txt workdir out.json"""
import glob, json, math, os, random, re, shutil, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(__file__))
from numdiff import compare, nums, NUM
import sandbox

TIMEOUT = int(os.environ.get("VERIFY_TIMEOUT", "7200"))
PY = os.environ.get("VERIFY_PYTHON", sys.executable)
JUP = os.path.join(os.path.dirname(PY), "jupyter")
_SHIMS_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shims")  # labelled compat shims (random.sample on sets)
RO = [os.path.dirname(os.path.dirname(PY)), os.environ.get("VERIFY_R_PREFIX", "")]
# Shims are copied inside the already-exposed toolchain prefix so the sandbox sees no extra /work paths.
SHIMS = os.path.join(RO[0], "verify_shims")
try:
    import shutil; shutil.copytree(_SHIMS_SRC, SHIMS, dirs_exist_ok=True)
except OSError:
    SHIMS = _SHIMS_SRC; RO.append(SHIMS)
USE_SHIMS = os.environ.get("VERIFY_COMPAT_SHIMS", "1") != "0"


def _write(res, out, root=None):
    """Attach hygiene (information only) when a staged tree exists, then write code.json."""
    if root and os.path.isdir(root) and "hygiene" not in res:
        try:
            import hygiene as _hygiene
            res["hygiene"] = _hygiene.lint(root)
        except Exception as e:
            res["hygiene"] = {"issues": [{"kind": "lint_error", "where": None, "detail": str(e)[:200]}]}
    json.dump(res, open(out, "w"), indent=1)

def _refresh_toolchain():
    """Re-read VERIFY_PYTHON / VERIFY_R_PREFIX so a late env change still reaches the sandbox."""
    global PY, JUP, RO
    PY = os.environ.get("VERIFY_PYTHON", PY)
    JUP = os.path.join(os.path.dirname(PY), "jupyter")
    RO = [os.path.dirname(os.path.dirname(os.path.abspath(PY))), os.environ.get("VERIFY_R_PREFIX", "")]
    for _p in (os.environ.get("VERIFY_PKG_CACHE", "/work/jobs/rivendell_pkgcache") + "/r",
               os.environ.get("VERIFY_PKG_CACHE", "/work/jobs/rivendell_pkgcache") + "/py"):
        if os.path.isdir(_p) and _p not in RO:
            RO.append(_p)

MAX_UNZIP = int(float(os.environ.get("VERIFY_MAX_UNZIP_GB", "3")) * 2**30); MAX_FILES = 50000
OUT_EXT = (".tex", ".csv", ".txt", ".md")
SKIP = re.compile(r"(__MACOSX|/\.|/0_raw/|/raw/|/input/|/data/|readme|license)", re.I)

PATHS = re.compile(r"(?<![\w.])(?:/[\w.()+-]+){2,}/?")

def safe_zip(z):
    """Reject zip bombs, path traversal and symlink entries before anything is written."""
    infos = z.infolist()
    if len(infos) > MAX_FILES: raise ValueError(f"zip has {len(infos)} entries (limit {MAX_FILES})")
    if sum(i.file_size for i in infos) > MAX_UNZIP: raise ValueError("zip expands beyond the size limit")
    for i in infos:
        n = i.filename.replace("\\", "/")
        if n.startswith("/") or ".." in n.split("/") or ":" in n.split("/")[0]: raise ValueError("unsafe path in zip: " + n[:80])
        if (i.external_attr >> 16) & 0o170000 == 0o120000: raise ValueError("symlink in zip: " + n[:80])

def stage(src, work):
    if os.path.exists(work): shutil.rmtree(work)
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            safe_zip(z)
            z.extractall(work)
        for inner in glob.glob(work + "/**/*.zip", recursive=True):
            pass
    else:
        shutil.copytree(src, work, symlinks=True)
    for d in glob.glob(work + "/**/__MACOSX", recursive=True): shutil.rmtree(d, ignore_errors=True)
    # if single top folder, descend
    while True:
        ents = [e for e in os.listdir(work) if not e.startswith(".")]
        if len(ents) == 1 and os.path.isdir(os.path.join(work, ents[0])): work = os.path.join(work, ents[0])
        else: return work

def languages(root):
    ext = {}
    for f in glob.glob(root + "/**/*", recursive=True):
        e = os.path.splitext(f)[1].lower()
        ext[e] = ext.get(e, 0) + 1
    L = {"R": ext.get(".r", 0), "Python": ext.get(".py", 0) + ext.get(".ipynb", 0), "Stata": ext.get(".do", 0),
         "MATLAB": ext.get(".m", 0), "Julia": ext.get(".jl", 0)}
    return {k: v for k, v in L.items() if v}

def snapshot(root):
    snap = {}
    for f in glob.glob(root + "/**/*", recursive=True):
        rel = os.path.relpath(f, root)
        if os.path.isfile(f) and f.lower().endswith(OUT_EXT) and not SKIP.search("/" + rel) and os.path.getsize(f) < 2_000_000:
            snap[rel] = open(f, errors="ignore").read()
    return snap

def _cell_text(c):
    t = ""
    for o in c.get("outputs", []):
        if o.get("output_type") == "stream" and o.get("name") == "stderr": continue  # warnings/log noise, not results
        if o.get("output_type") == "error": continue
        t += "".join(o.get("text", "")) if "text" in o else "".join(o.get("data", {}).get("text/plain", ""))
    return "\n".join(l for l in t.splitlines() if "findfont" not in l and "<Figure size" not in l).replace("np.float64(", "(")

def nb_text(p):
    nb = json.load(open(p))
    return [_cell_text(c) for c in nb.get("cells", []) if c.get("cell_type") == "code"]

def cause(ename, evalue):
    v = f"{ename}: {evalue}"
    if "latex" in v.lower(): return "needs LaTeX (not on the sandbox)"
    if ename in ("URLError", "ConnectionError", "gaierror") or "name resolution" in v: return "needs internet (sandbox is offline)"
    if ename in ("ModuleNotFoundError", "ImportError"): return "missing package"
    if ename == "MemoryError": return "out of memory"
    if ename == "NameError": return "depends on an earlier cell that failed"
    if "Population must be a sequence" in v: return "Python-version incompatibility"
    return "code error in rerun"

ENVINFO = re.compile(r"__version__|sys\.version|python_version\(|watermark")

def nb_cells(orig, rerun):
    """Cell-by-cell comparison: a number is only checked if its cell ran cleanly in the rerun."""
    A = [c for c in json.load(open(orig)).get("cells", []) if c.get("cell_type") == "code"]
    B = [c for c in json.load(open(rerun)).get("cells", []) if c.get("cell_type") == "code"]
    out = {"checked": 0, "mismatch": 0, "not_checked": 0, "causes": {}, "cells": []}
    for i, (a, b) in enumerate(zip(A, B)):
        ta, tb = PATHS.sub(" ", _cell_text(a)), PATHS.sub(" ", _cell_text(b))
        na = len(nums(ta))
        errs = [o for o in b.get("outputs", []) if o.get("output_type") == "error"]
        orig_err = any(o.get("output_type") == "error" for o in a.get("outputs", []))
        if errs and not orig_err:
            why = cause(errs[0].get("ename", ""), str(errs[0].get("evalue", "")))
            if na:
                out["not_checked"] += na; out["causes"][why] = out["causes"].get(why, 0) + na
                out["cells"].append({"cell": i, "not_checked": na, "why": why})
            continue
        if not na and not nums(tb): continue
        if ENVINFO.search("".join(a.get("source", ""))):  # prints Python/package versions: environment, not results
            out["environment_cells"] = out.get("environment_cells", 0) + 1; continue
        c = compare(ta, tb, rtol=1e-6); m = c["n_mismatch"]
        out["checked"] += c["n_compared"]; out["mismatch"] += m
        if m: out["cells"].append({"cell": i, "compared": c["n_compared"], "mismatch": m, "first": c["first_mismatches"][:3]})
    return out

def octave_status():
    """Honest Octave detection for the approved later MATLAB path (owner decision: A then C).
    Does not run .m files; only reports whether `octave` is on PATH."""
    import shutil
    return "installed" if shutil.which("octave") else "not installed"

def plan(root):
    """Return (kind, commands) or ('not-runnable', reason). v1.2 entry rules.

    The two-tuple API is unchanged so metamorphic re-runs keep working.
    Extra metadata is on plan.last_meta.
    """
    import entry as _entry
    kind, cmds, meta = _entry.plan(root)
    plan.last_meta = meta
    return kind, cmds


_RUN_ERR = re.compile(
    r"^(Error(?: in|:)|Execution halted|Traceback \(most recent call last\))",
    re.M,
)
_LOG_NAME = re.compile(r"\.(log|Rout|out)$", re.I)
_NLAB = re.compile(r"\b(?:N|Obs|Observations)\s*[=:]\s*([\d,]+)", re.I)
_TABLE_LAB = re.compile(r"\bTable\s+([A-Za-z0-9]+)", re.I)


def _scan_run_text(text):
    hits = []
    for m in _RUN_ERR.finditer(text or ""):
        line = (text or "")[m.start():].splitlines()[0][:200]
        hits.append({"pattern": m.group(1), "snippet": line})
    return hits


def _logs_at(root):
    out = {}
    for f in glob.glob(root + "/**/*", recursive=True):
        if not os.path.isfile(f) or not _LOG_NAME.search(f):
            continue
        try:
            out[os.path.relpath(f, root)] = (os.path.getmtime(f), open(f, errors="ignore").read())
        except OSError:
            pass
    return out


def _log_hits(before, after):
    hits = []
    for rel, (mt, body) in after.items():
        prev = before.get(rel)
        if prev is not None and prev[0] == mt and prev[1] == body:
            continue
        for h in _scan_run_text(body):
            hits.append(dict(h, log=rel))
    return hits


def _n_vals(text):
    return [int(x.replace(",", "")) for x in _NLAB.findall(text or "")]


def _table_id(text, name=""):
    m = _TABLE_LAB.search(text or "") or _TABLE_LAB.search(name or "")
    return m.group(1) if m else None


def _n_near_label(text, label=None):
    if not label:
        return _n_vals(text)
    found = []
    for m in _TABLE_LAB.finditer(text or ""):
        if m.group(1).lower() != str(label).lower():
            continue
        window = (text or "")[max(0, m.start() - 80): m.end() + 400]
        found.extend(_n_vals(window))
    return found


def n_gaps(paper_text, after):
    """Regenerated N/Obs/Observations that differ from the paper's, near the same table label."""
    gaps = []
    for rel in sorted(after):
        body = after[rel]
        rerun = _n_vals(body)
        if not rerun:
            continue
        paper_ns = _n_near_label(paper_text, _table_id(body, rel))
        if not paper_ns:
            continue
        for n in rerun:
            if n not in paper_ns:
                gaps.append({"file": rel, "paper": paper_ns[0], "rerun": n})
                break
    return gaps

def _ensure_r_guard(root, extra_dirs=()):
    """Drop a setwd-guard into the staged tree so Rscript loads it as .Rprofile.

    R_PROFILE_USER can be hidden by the sandbox tmpfs; a file in the writable
    work directory (cwd and HOME) is always visible. The guard is attached
    on the search path so it survives rm(list = ls(all = TRUE)).
    """
    if not USE_SHIMS:
        return
    src = os.path.join(_SHIMS_SRC, "setwd_guard.R")
    if not os.path.isfile(src):
        return
    body = open(src, errors="ignore").read()
    targets = {root}
    meta = getattr(plan, "last_meta", None) or {}
    if meta.get("cwd"):
        targets.add(meta["cwd"])
    for d in extra_dirs:
        if d:
            targets.add(d)
    for d in targets:
        if not os.path.isdir(d):
            continue
        dst = os.path.join(d, ".Rprofile")
        try:
            if os.path.isfile(dst):
                existing = open(dst, errors="ignore").read()
                if ".rivendell_setwd_guarded" in existing:
                    continue
                open(dst, "w").write(body + "\n" + existing)
            else:
                open(dst, "w").write(body)
        except OSError:
            pass


def _execute(root, work, kind, cmds, ENV):
    """Run the planned commands on a staged copy. Returns (runs, nb_pairs)."""
    extra = []
    if work:
        extra.append(work)
        extra.append(os.path.dirname(work))
    if ENV and ENV.get("HOME"):
        extra.append(ENV["HOME"])
    _ensure_r_guard(root, extra)
    runs, nb_pairs = [], []
    extra = dict(ENV)
    if kind == "notebooks":
        for nb in cmds:
            dst = os.path.join(work + "_executed", os.path.relpath(nb, root)); os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                p = subprocess.run(sandbox.wrap([JUP, "nbconvert", "--to", "notebook", "--execute", "--allow-errors",
                                    f"--ExecutePreprocessor.timeout={TIMEOUT}", "--output", os.path.abspath(dst), nb],
                                                os.path.dirname(work), RO, TIMEOUT, extra=extra),
                                   cwd=os.path.dirname(nb), capture_output=True, text=True, timeout=TIMEOUT + 60, env=ENV)
            except subprocess.TimeoutExpired:
                runs.append({"cmd": "nbconvert " + os.path.relpath(nb, root), "rc": "timeout", "tail": ""}); break
            errs = len(re.findall(r'"output_type": "error"', open(dst).read())) if os.path.exists(dst) else -1
            full = (p.stdout or "") + (p.stderr or "")
            r = {"cmd": "nbconvert " + os.path.relpath(nb, root), "rc": p.returncode, "error_cells": errs, "tail": full[-1500:]}
            hits = _scan_run_text(full)
            if hits:
                r["run_errors"] = hits
            if os.path.exists(dst) and errs > 0:
                try:
                    en = json.load(open(dst)); r["errors"] = sorted({f"{o.get('ename')}: {str(o.get('evalue'))[:160]}" for c in en.get("cells", []) for o in c.get("outputs", []) if o.get("output_type") == "error"})[:8]
                except ValueError: pass
            runs.append(r)
            if os.path.exists(dst): nb_pairs.append((nb, dst))
    else:
        for c in cmds:
            before_logs = _logs_at(root)
            try: p = subprocess.run(sandbox.wrap(c, os.path.dirname(work), RO, TIMEOUT, extra=extra), capture_output=True, text=True, timeout=TIMEOUT, env=ENV)
            except subprocess.TimeoutExpired: runs.append({"cmd": c[-1][-200:], "rc": "timeout", "tail": ""}); break
            full = (p.stdout or "") + (p.stderr or "")
            rec = {"cmd": c[-1][-200:], "rc": p.returncode, "tail": full[-1500:]}
            hits = _scan_run_text(full) + _log_hits(before_logs, _logs_at(root))
            if hits:
                rec["run_errors"] = hits
            runs.append(rec)
            if p.returncode != 0 and "run_all" in c[-1]: break
    return runs, nb_pairs

def _mismatch_indices(a, b, rtol=1e-6):
    """Mismatch indices from the aligned compare (unmatched tokens included)."""
    return [m[0] for m in compare(a, b, rtol=rtol).get("all_mismatches", [])]

def _unstable_between(after, after2, rels, nb_pairs, nb_pairs2):
    """Numbers that differ between two of our own reruns: list of {file, index}."""
    out = []
    for rel in rels:
        if rel not in after or rel not in after2: continue
        for i in _mismatch_indices(after[rel], after2[rel]):
            out.append({"file": rel, "index": i})
    # notebook cell outputs: walk paired executed notebooks in order
    for a, b in nb_pairs:
        # first-run notebook path a may not equal second-run path; match by relative name of the executed dst? 
        # We match executed notebooks by the source relative path ending.
        key = os.path.basename(a)
        b2 = None
        for a2, d2 in nb_pairs2:
            if os.path.basename(a2) == key and os.path.relpath(a2, os.path.dirname(os.path.dirname(a2))) == os.path.relpath(a, os.path.dirname(os.path.dirname(a))):
                b2 = d2; break
        if b2 is None:
            # fallback: same basename of source
            for a2, d2 in nb_pairs2:
                if os.path.basename(a2) == os.path.basename(a):
                    b2 = d2; break
        if not b2 or not os.path.exists(b) or not os.path.exists(b2): continue
        cells1, cells2 = nb_text(b), nb_text(b2)
        # compare concatenated cell text numbers, recording a running index
        t1, t2 = chr(10).join(PATHS.sub(" ", t) for t in cells1), chr(10).join(PATHS.sub(" ", t) for t in cells2)
        name = os.path.basename(a) + " (cell outputs)"
        for i in _mismatch_indices(t1, t2):
            out.append({"file": name, "index": i})
    return out


# Paper cross-check chance baseline (local reimplementation of the decoy method; no shared module).
CHANCE_DRAWS = 20

def _printed_decimals(s):
    t = s.replace(",", "").lower()
    if "e" in t:
        mant, _, exp = t.partition("e")
        frac = len(mant.split(".", 1)[1]) if "." in mant else 0
        try:
            return frac - int(exp)
        except ValueError:
            return frac
    return len(s.split(".", 1)[1]) if "." in s else 0

def _sig_digits(s):
    t = s.replace(",", "").lstrip("+-").lower()
    if "e" in t:
        t, _, _ = t.partition("e")
    t = t.replace(".", "").lstrip("0")
    return len(t)

def _decoy(r, d, rng):
    """r moved 5-30% with a random sign, printed to the same d decimals, never r itself."""
    step = 10.0 ** (-d) if d >= 0 else 10.0 ** (-max(d, 0))
    if r == 0:
        return rng.randint(1, 9) * step * rng.choice((-1, 1))
    x = round(r * (1 + rng.choice((-1, 1)) * rng.uniform(0.05, 0.30)), d)
    if abs(x - r) < step / 2:
        x = r + step * rng.choice((-1, 1))
    return x

def _fmt_decoy(x, d):
    if d >= 0:
        return ("%." + str(d) + "f") % x
    # scientific-style fallback for a negative decimal-place count
    return ("%." + str(max(-d, 0)) + "e") % x

def binom_tail(k, n, p):
    """P(X >= k) for X ~ Binomial(n, p), in log space so large tables do not overflow."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    p = min(max(p, 1e-12), 1 - 1e-12)
    lp, lq = math.log(p), math.log1p(-p)
    terms = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq
             for i in range(k, n + 1)]
    top = max(terms)
    return min(1.0, math.exp(top) * sum(math.exp(t - top) for t in terms))

def paper_match(tokens, paper_text, seed=""):
    """found/of among tokens of 3+ significant digits, plus a decoy chance rate and binomial tail."""
    paper_tokens = set(NUM.findall(paper_text or ""))
    def _hit(s):
        return s in paper_tokens or s.lstrip("0") in paper_tokens or s.lstrip("+-0") in paper_tokens
    kept = [t for t in tokens if _sig_digits(t) >= 3]
    found = sum(1 for t in kept if _hit(t))
    n = len(kept)
    if n == 0:
        return {"found": 0, "of": 0, "chance_rate": 0.0, "p_value": 1.0}
    rng = random.Random("%s|%d" % (seed, n))
    hits = 0
    for _ in range(CHANCE_DRAWS):
        for t in kept:
            try:
                r = float(t.replace(",", ""))
            except ValueError:
                continue
            s = _fmt_decoy(_decoy(r, _printed_decimals(t), rng), _printed_decimals(t))
            if _hit(s):
                hits += 1
    chance = hits / float(CHANCE_DRAWS * n)
    p = binom_tail(found, n, chance)
    return {"found": found, "of": n, "chance_rate": round(chance, 4), "p_value": float("%0.3g" % p)}

def run(src, paper_txt, work, out):
    t0 = time.time()
    _refresh_toolchain()
    try: root = stage(src, work)
    except (ValueError, zipfile.BadZipFile) as e:
        json.dump({"verdict": "rejected", "why": str(e), "languages": {}, "entry": "-", "readme_mentions_restricted_data": False,
                   "wall_seconds": 0, "numbers_compared": 0, "mismatches": 0}, open(out, "w"), indent=1); return
    langs = languages(root)
    readme = " ".join(open(f, errors="ignore").read()[:20000] for f in glob.glob(root + "/**/[Rr][Ee][Aa][Dd][Mm][Ee]*", recursive=True) if f.endswith((".md", ".txt")))
    confidential = bool(re.search(r"confidential|restricted[- ]access|cannot be (shared|redistributed)|not (publicly )?available", readme, re.I))
    before = snapshot(root)
    kind, cmds = plan(root)
    meta = getattr(plan, "last_meta", {}) or {}
    res = {"sandbox": "bwrap: no network, no /work or /home, rlimits" if sandbox.available() else "none", "languages": langs, "entry": kind, "readme_mentions_restricted_data": confidential, "runs": [], "files": [],
           "entry_rule": meta.get("rule"), "entry_cwd": meta.get("cwd"), "stata_only": bool(meta.get("stata_only"))}
    if kind == "not-runnable":
        res.update(verdict="not-runnable", why=cmds, wall_seconds=round(time.time() - t0)); _write(res, out, root); return
    # v1.2: pre-install CRAN/PyPI packages into a host cache, then bind-mount.
    try:
        import pkg_install
        pkg_info = pkg_install.prepare(root, cmds)
        res["pkg_install"] = {k: pkg_info[k] for k in ("r_pkgs", "py_pkgs", "failed") if k in pkg_info}
        for pth in pkg_info.get("ro") or []:
            if pth and pth not in RO:
                RO.append(pth)
        pkg_env = dict(pkg_info.get("env") or {})
    except Exception as e:
        pkg_env = {}
        res["pkg_install"] = {"failed": [{"package": "prepare", "tail": "%s: %s" % (type(e).__name__, e)}]}
    SEED1 = os.environ.get("VERIFY_HASHSEED", "0")
    SEED2 = os.environ.get("VERIFY_HASHSEED2", "1")
    if SEED2 == SEED1:
        SEED2 = "2" if SEED1 == "1" else "1"
    extra_env = {"PYTHONHASHSEED": SEED1}
    extra_env.update(pkg_env)
    ENV = sandbox.sandbox_env(extra=extra_env)
    if USE_SHIMS and kind in ("notebooks", "python"):
        ENV["PYTHONPATH"] = SHIMS + (os.pathsep + ENV["PYTHONPATH"] if ENV.get("PYTHONPATH") else "")
        res["compat_shims"] = ["random.sample(set) restored as in Python <= 3.10 (tuple(set)); set-order-dependent results may still differ"]
    # Ignore setwd/chdir to a path that does not exist (author-machine working directories).
    rprofile = os.path.join(SHIMS, "setwd_guard.R")
    if USE_SHIMS and os.path.isfile(rprofile):
        ENV["R_PROFILE_USER"] = rprofile
        if rprofile not in RO and SHIMS not in RO:
            RO.append(os.path.dirname(rprofile) if os.path.isdir(SHIMS) else SHIMS)
        res.setdefault("compat_shims", [])
        if "setwd/chdir to a missing path is ignored" not in " ".join(res.get("compat_shims") or []):
            res["compat_shims"] = list(res.get("compat_shims") or []) + ["setwd/chdir to a missing path is ignored"]
    res["hashseed"] = [SEED1]
    STAMP = 0
    for rel in before:
        try: os.utime(os.path.join(root, rel), (STAMP, STAMP))
        except OSError: pass
    runs, nb_pairs = _execute(root, work, kind, cmds, ENV)
    res["runs"] = runs
    run_errors = []
    for r in runs:
        for h in r.get("run_errors") or []:
            run_errors.append({"cmd": r.get("cmd"), **h})
    if run_errors:
        res["run_errors"] = run_errors
    after = snapshot(root)
    paper = open(paper_txt, errors="ignore").read() if paper_txt else ""
    gaps = n_gaps(paper, after)
    if gaps:
        res["n_gap"] = gaps
    paper_tokens = set(NUM.findall(paper))
    tot = mm = 0
    def add(name, orig, new):
        nonlocal tot, mm
        orig, new = PATHS.sub(" ", orig), PATHS.sub(" ", new)  # file paths (job ids, user dirs) are not results
        c = compare(orig, new, rtol=1e-6)
        toks = [t for t in NUM.findall(new) if "." in t]  # decimals are table-like; integers are too ambiguous
        found = sum(t in paper_tokens or t.lstrip("0") in paper_tokens for t in toks)
        c.update(file=name, decimals_in_output=len(toks), decimals_found_in_paper=found,
                 paper_match=paper_match(toks, paper, seed=name))
        if c["n_orig"]: tot += c["n_compared"]; mm += c["n_mismatch"]
        res["files"].append(c)
    not_regenerated, numbers_not_regenerated = [], 0
    for rel in sorted(set(before) & set(after)):
        try: regenerated = os.path.getmtime(os.path.join(root, rel)) != STAMP
        except OSError: regenerated = True
        if regenerated:
            add(rel, before[rel], after[rel])
        else:
            not_regenerated.append(rel)
            numbers_not_regenerated += len(nums(PATHS.sub(" ", before[rel])))
    for rel in sorted(set(after) - set(before)):
        add(rel + " (new)", "", after[rel])
    res["files"] = [f for f in res["files"] if f["n_rerun"] or f["n_orig"]]
    res["not_regenerated"], res["numbers_not_regenerated"] = not_regenerated, numbers_not_regenerated
    nc_total, causes = 0, {}
    for a, b in nb_pairs:
        r = nb_cells(a, b); tot += r["checked"]; mm += r["mismatch"]; nc_total += r["not_checked"]
        for k, v in r["causes"].items(): causes[k] = causes.get(k, 0) + v
        res["files"].append({"file": os.path.relpath(a, root) + " (cell outputs)", "n_orig": r["checked"] + r["not_checked"],
                             "n_rerun": r["checked"], "n_compared": r["checked"], "n_mismatch": r["mismatch"],
                             "not_checked": r["not_checked"], "not_checked_why": r["causes"], "cells": r["cells"][:40]})
    if nb_pairs: res["numbers_not_checked"], res["not_checked_why"] = nc_total, causes
    failed_runs = [r for r in res["runs"] if r["rc"] != 0 or r.get("error_cells", 0) > 0]
    unstable = []
    if mm > 0 and tot > 0 and not failed_runs:
        work2 = work.rstrip("/") + "_seed2"
        try:
            root2 = stage(src, work2)
            kind2, cmds2 = plan(root2)
            if kind2 != "not-runnable":
                ENV2 = dict(ENV)
                ENV2["PYTHONHASHSEED"] = SEED2
                runs2, nb_pairs2 = _execute(root2, work2, kind2, cmds2, ENV2)
                failed2 = [r for r in runs2 if r["rc"] != 0 or r.get("error_cells", 0) > 0]
                if not failed2:
                    res["hashseed"] = [SEED1, SEED2]
                    after2 = snapshot(root2)
                    regen = []
                    for rel in sorted(set(before) & set(after) & set(after2)):
                        try: regenerated = os.path.getmtime(os.path.join(root, rel)) != STAMP
                        except OSError: regenerated = True
                        if regenerated: regen.append(rel)
                    for rel in sorted((set(after) - set(before)) & set(after2)):
                        regen.append(rel)
                    unstable = _unstable_between(after, after2, regen, nb_pairs, nb_pairs2)
        except (ValueError, zipfile.BadZipFile, OSError, subprocess.TimeoutExpired):
            unstable = []
        finally:
            shutil.rmtree(work2, ignore_errors=True)
            shutil.rmtree(work2 + "_executed", ignore_errors=True)
        if unstable:
            # drop shipped-output mismatches at the same (file, index)
            by_file = {}
            for u in unstable:
                by_file.setdefault(u["file"], set()).add(u["index"])
            drop = 0
            for rel in sorted(set(before) & set(after)):
                try: regenerated = os.path.getmtime(os.path.join(root, rel)) != STAMP
                except OSError: regenerated = True
                if not regenerated: continue
                orig, new = PATHS.sub(" ", before[rel]), PATHS.sub(" ", after[rel])
                for i in _mismatch_indices(orig, new):
                    if i in by_file.get(rel, ()):
                        drop += 1
            for rel in sorted(set(after) - set(before)):
                orig, new = "", PATHS.sub(" ", after[rel])
                name = rel + " (new)"
                for i in _mismatch_indices(orig, new):
                    if i in by_file.get(rel, ()) or i in by_file.get(name, ()):
                        drop += 1
            for a, b in nb_pairs:
                # match the name used in res["files"]
                name = os.path.relpath(a, root) + " (cell outputs)"
                # reconstruct per-cell mismatch indices is heavier; drop by concatenated compare
                A = [c for c in json.load(open(a)).get("cells", []) if c.get("cell_type") == "code"]
                B = [c for c in json.load(open(b)).get("cells", []) if c.get("cell_type") == "code"]
                t1 = chr(10).join(PATHS.sub(" ", _cell_text(c)) for c in A)
                t2 = chr(10).join(PATHS.sub(" ", _cell_text(c)) for c in B)
                keys = by_file.get(name, set()) | by_file.get(os.path.basename(a) + " (cell outputs)", set())
                for i in _mismatch_indices(t1, t2):
                    if i in keys:
                        drop += 1
            mm = max(0, mm - drop)
    res["numbers_unstable"] = len(unstable)
    res["unstable_indices"] = unstable
    res["deterministic"] = len(unstable) == 0
    res["numbers_compared"], res["mismatches"] = tot, mm
    if tot == 0:
        res["verdict"] = "not-runnable" if failed_runs else "partial"
        if failed_runs:
            res["why"] = "runs failed and produced nothing comparable"
        elif not_regenerated:
            res["why"] = "ran cleanly but rewrote none of the shipped outputs"
        else:
            res["why"] = "no shipped outputs to compare against"
    else:
        share = 1 - mm / max(tot, 1)
        res["match_share"] = round(share, 4)
        res["verdict"] = ("reproduced" if mm == 0 and not failed_runs else "partial" if share >= 0.9 else "failed")
        if res.get("numbers_unstable") and mm == 0 and not failed_runs:
            res["why"] = "reproduced (%d numbers vary run to run)" % res["numbers_unstable"]
    if res.get("run_errors") and res.get("verdict") == "reproduced":
        res["verdict"] = "partial"
        res["why"] = "run errors in stdout, stderr, or logs"
    res["wall_seconds"] = round(time.time() - t0)
    if res.get("verdict") == "reproduced":
        import metamorphic
        metamorphic.attach(res, src, work, ENV, after, time.time() - t0)
        import known_truth
        known_truth.attach(res, src, work, ENV, after, time.time() - t0)
    _write(res, out, root)

if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "", sys.argv[3], sys.argv[4])
