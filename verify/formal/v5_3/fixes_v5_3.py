"""Kanchay v5.3 shared fixes R1 (stdlib shadow quarantine) and R2 (nested package zips). See PLAN_V5_3.md."""
import fcntl, glob, json, os, shutil, sys, zipfile
SCRIPT_EXT = (".r", ".py", ".rmd", ".qmd", ".ipynb", ".sh", ".jl", ".do", ".m")
STDLIB = set(sys.stdlib_module_names) - {"__future__"}


def quarantine_stdlib_shadows(paths, log, exclude=None):
    """R1: move pip-installed top-level modules named like stdlib modules out of PYTHONPATH install dirs (only files listed in
    a *.dist-info/RECORD; never inside the staged package root 'exclude'). Found on 13 Dec: the shared install cache
    /workspace/ecc-jobs/rivendell_pkgcache/py had received the PyPI backport typing-3.7.4.3 at 12:35 London time."""
    ex = os.path.realpath(exclude) if exclude else None
    for d in paths:
        rd = os.path.realpath(d) if d else ""
        if not d or not os.path.isdir(d) or not rd.startswith("/workspace/") or (ex and (rd == ex or rd.startswith(ex + os.sep))):
            continue
        for rec in glob.glob(os.path.join(d, "*.dist-info", "RECORD")):
            try:
                rows = [l.split(",")[0] for l in open(rec, errors="ignore")]
            except OSError:
                continue
            tops = {r.split("/")[0] for r in rows if r and not r.startswith(("..", "/"))}
            for t in tops:
                name = t[:-3] if t.endswith(".py") else t
                if name not in STDLIB:
                    continue
                p = os.path.join(d, t)
                if not os.path.exists(p):
                    continue
                q = os.path.join(d, ".v53_quarantine")
                try:  # EG v5.3 condition 3: locked, never fatal
                    os.makedirs(q, exist_ok=True)
                    with open(os.path.join(q, ".lock"), "a") as lk:
                        fcntl.flock(lk, fcntl.LOCK_EX)
                        if os.path.exists(p):
                            dst = os.path.join(q, t)
                            if os.path.exists(dst):
                                shutil.rmtree(dst, ignore_errors=True) if os.path.isdir(dst) else os.remove(dst)
                            shutil.move(p, dst)
                            log.append({"quarantined": p, "dist": os.path.basename(os.path.dirname(rec))})
                except OSError as e:
                    log.append({"quarantine_error": p, "why": str(e)[:120]})


def _has_script(z):
    return any(n.lower().endswith(SCRIPT_EXT) and "__MACOSX" not in n for n in z.namelist())


def unpack_nested(root, safe_zip, log, levels=2):
    """R2: unpack zips in subdirectories (and top level of a directory package) that contain scripts, next to the zip."""
    for _ in range(levels):
        done = 0
        for zp in sorted(glob.glob(os.path.join(root, "**", "*.zip"), recursive=True)):
            if "__MACOSX" in zp:
                continue
            dst = os.path.join(os.path.dirname(zp), os.path.splitext(os.path.basename(zp))[0])
            if os.path.exists(dst):
                continue
            try:
                with zipfile.ZipFile(zp) as z:
                    if not _has_script(z):
                        continue
                    safe_zip(z); z.extractall(dst)
                log.append({"unpacked": os.path.relpath(zp, root)}); done += 1
            except Exception as e:
                log.append({"not_unpacked": os.path.relpath(zp, root), "why": "%s: %s" % (type(e).__name__, str(e)[:120])})
        for m in glob.glob(root + "/**/__MACOSX", recursive=True):
            shutil.rmtree(m, ignore_errors=True)
        if not done:
            break


def package_src(d):
    """R2: like code_eval.package_src, but finds the single package zip anywhere in pkg/ (slash-named Zenodo files)."""
    pk = os.path.join(d, "pkg")
    allf = [os.path.join(a, f) for a, _, fs in os.walk(pk) for f in fs]
    zips = [f for f in allf if f.lower().endswith(".zip")]
    if len(zips) == 1 and len(allf) <= 3:
        return zips[0]
    return pk


def build_view(data, view, safe_zip, log):
    """Repair-planner view of a package, laid out exactly like the runner's staged tree (EG v5.3 condition 6): a lone package
    zip is extracted in place; otherwise files are copied and zips holding scripts are unpacked next to the zip (unpack_nested)."""
    shutil.rmtree(view, ignore_errors=True); os.makedirs(view)
    allf = [os.path.join(a, f) for a, _, fs in os.walk(data) for f in fs]
    zips = [f for f in allf if f.lower().endswith(".zip")]
    if len(zips) == 1 and len(allf) <= 3:
        try:
            with zipfile.ZipFile(zips[0]) as z:
                safe_zip(z); z.extractall(view)
        except Exception as e:
            log.append({"not_unpacked": os.path.relpath(zips[0], data), "why": "%s: %s" % (type(e).__name__, str(e)[:120])})
        for m in glob.glob(view + "/**/__MACOSX", recursive=True):
            shutil.rmtree(m, ignore_errors=True)
    else:
        for p in allf:
            dst = os.path.join(view, os.path.relpath(p, data)); os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy(p, dst)
        unpack_nested(view, safe_zip, log)
    root = view
    while True:
        ents = [e for e in os.listdir(root) if not e.startswith(".")]
        if len(ents) == 1 and os.path.isdir(os.path.join(root, ents[0])):
            root = os.path.join(root, ents[0])
        else:
            return root


# ---- EG v5.3 condition 10: blinding canary -------------------------------------------------------------------------------
import re


def target_masker(targets):
    """Returns f(text) -> (masked_text, n_masked): every paper-table target number is replaced by <num> (blinding canary)."""
    ts = sorted({str(t).strip() for t in targets if str(t).strip()}, key=len, reverse=True)
    if not ts:
        return (lambda x: (x, 0))
    rx = re.compile(r"(?<![\d.])(?:" + "|".join(re.escape(t) for t in ts) + r")(?!\d|\.\d)")
    return lambda x: rx.subn("<num>", x or "")


def load_targets(path, rid):
    if not path or path == "none" or not os.path.isfile(path):
        return []
    d = json.load(open(path))
    d = d.get(str(rid), d) if isinstance(d, dict) else {}
    return d.get("targets", []) if isinstance(d, dict) else []
