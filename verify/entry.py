"""v1.2 widened R/Python entry-point detection. See docs/EXTERNAL_RUNNER_V1_2.md."""
from __future__ import annotations

import glob, os, re, shlex, shutil, subprocess
from pathlib import Path

HELPER_STEMS = {"helper", "helpers", "utils", "utility", "functions", "setup", "config", "helper_file", "helper_functions"}
STEM_ENTRIES = {
    "run_all", "master", "main", "run", "run_me", "replicate", "replication",
    "replication_code", "replication_script", "reproduce", "00_master", "00_run", "00_main",
}
CLASSIC_R = ("run_all.R", "master.R", "main.R", "run.R", "Master.R", "00_master.R")
CLASSIC_PY = ("main.py", "run_all.py", "master.py", "run.py")
CLASSIC_JL = ("main.jl", "run_all.jl", "run.jl", "master.jl", "Master.jl")
README_NAME = re.compile(r"^readme", re.I)
CODE_EXT = {".r", ".py"}
RMD_EXT = {".rmd"}
ANCILLARY_STEM = re.compile(r"^(power|helper|utils|functions|setup|config)([._-]|$)", re.I)
MAINISH = re.compile(r"(^an_main$|_maintext$|_main$|replicationscript|replication_code|run_me)", re.I)
NUMBERED = re.compile(r"^(\d+|[A-Z])([._\-]|$)")
STATA_TXT = re.compile(r"\b(clear\s+all|set\s+more\s+off|\breg\s+|\blogit\s+|\buse\s+[^\n]+\.dta|\bsave\s+[^\n]+\.dta|\bforeach\s+)", re.I)
RUN_FROM_ROOT = re.compile(
    r"set(?:ting)?\s+working directory to the\s+(?:replication[- ]file\s+)?(?:parent|project|root)"
    r"|run from the (?:package |project |repository )?root"
    r"|working directory (?:to|is) the (?:parent|project|root|replication)",
    re.I,
)
DATA_DIR = re.compile(r"\bdata/", re.I)


def _norm(name: str) -> str:
    return Path(name).stem.lower().replace("-", "_")


def _is_helper(name: str) -> bool:
    stem = _norm(name)
    if stem in HELPER_STEMS or stem.startswith("helper_") or stem.endswith("_helper"):
        return True
    if ANCILLARY_STEM.match(stem) and stem.split("_")[0] in {"helper", "utils", "functions", "setup", "config"}:
        return True
    return False


def _rel(path: str, root: str) -> str:
    return os.path.relpath(path, root).replace("\\", "/")


def _files(root: str, exts=None):
    out = []
    for f in glob.glob(root + "/**/*", recursive=True):
        if not os.path.isfile(f):
            continue
        rel = _rel(f, root)
        if rel.startswith("__MACOSX") or "/__MACOSX/" in rel or os.path.basename(f).startswith("._"):
            continue
        if exts is not None and Path(f).suffix.lower() not in exts:
            continue
        out.append(f)
    return out


def _readmes(root: str):
    texts = []
    for f in _files(root):
        if not README_NAME.search(os.path.basename(f)):
            continue
        ext = Path(f).suffix.lower()
        try:
            if ext == ".pdf":
                dest = f + ".txt"
                if not os.path.exists(dest) or os.path.getsize(dest) < 20:
                    subprocess.run(["pdftotext", "-layout", f, dest], check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(dest):
                    texts.append((_rel(f, root), open(dest, errors="ignore").read()))
            elif ext in {".docx"}:
                # skip binary; the pre-reg allows txt/md/rst/pdf
                continue
            else:
                texts.append((_rel(f, root), Path(f).read_text(errors="ignore")))
        except OSError:
            continue
    return texts


def _code_scripts(root: str):
    return [f for f in _files(root, {".r", ".py", ".rmd"}) if not _is_helper(os.path.basename(f))]


def _is_stata_text(path: str, readme_blob: str) -> bool:
    name = os.path.basename(path).lower()
    if name.endswith(".do"):
        return True
    if not name.endswith(".txt"):
        return False
    if re.search(r"stata|\.do\b|do[- ]file", name) or re.search(r"stata do file|" + re.escape(os.path.basename(path)), readme_blob or "", re.I):
        try:
            text = Path(path).read_text(errors="ignore")[:8000]
        except OSError:
            return True
        return bool(STATA_TXT.search(text) or re.search(r"stata", readme_blob or "", re.I))
    try:
        text = Path(path).read_text(errors="ignore")[:4000]
    except OSError:
        return False
    return bool(STATA_TXT.search(text) and re.search(r"stata", name + " " + (readme_blob or ""), re.I))


def list_stata(root: str, readme_blob: str = ""):
    out = []
    for f in _files(root):
        if _is_stata_text(f, readme_blob):
            out.append(f)
    return out


def _py():
    return os.environ.get("VERIFY_PYTHON") or shutil.which("python3") or "python3"


def _rscript():
    cand = os.environ.get("VERIFY_R_PREFIX", "")
    for p in (os.path.join(cand, "bin", "Rscript") if cand else "",
              "/work/repro/renv/bin/Rscript", shutil.which("Rscript") or ""):
        if p and os.path.isfile(p):
            return p
    return "Rscript"


def _script_arg(path: str, cwd: str) -> str:
    """Path to the script from cwd (relative if it stays under cwd)."""
    rel = os.path.relpath(path, cwd)
    return path if rel.startswith("..") else rel


def _cmd_for(path: str, cwd: str):
    ext = Path(path).suffix.lower()
    script = _script_arg(path, cwd)
    qcwd, qscript = shlex.quote(cwd), shlex.quote(script)
    qrs, qpy = shlex.quote(_rscript()), shlex.quote(_py())
    if ext in {".r"}:
        return "R", ["bash", "-c", "cd %s && %s %s" % (qcwd, qrs, qscript)]
    if ext == ".py":
        return "python", ["bash", "-c", "cd %s && %s %s" % (qcwd, qpy, qscript)]
    if ext == ".rmd":
        rpath = script.replace("\\", "/").replace('"', r"\"")
        return "R", ["bash", "-c",
                     "cd %s && %s -e 'rmarkdown::render(\"%s\")'" % (qcwd, qrs, rpath)]
    if ext == ".sh":
        return "shell", ["bash", "-c", "cd %s && bash %s" % (qcwd, qscript)]
    return None, None


def _cwd_for(root: str, entry: str, readme_blob: str) -> str:
    entry_dir = os.path.dirname(entry) or root
    rel = _rel(entry, root)
    if entry_dir == os.path.realpath(root) or os.path.abspath(entry_dir) == os.path.abspath(root):
        return root
    if RUN_FROM_ROOT.search(readme_blob or ""):
        return root
    if re.search(r"\b" + re.escape(rel) + r"\b", readme_blob or "") or re.search(
            r"(?:Rscript|python3?|R CMD BATCH)\s+" + re.escape(rel), readme_blob or "", re.I):
        return root
    if (os.path.isdir(os.path.join(root, "data")) or os.path.isdir(os.path.join(root, "Data"))):
        try:
            text = Path(entry).read_text(errors="ignore")[:20000]
        except OSError:
            text = ""
        if DATA_DIR.search(text) or DATA_DIR.search(readme_blob or ""):
            return root
    return entry_dir


def _readme_scripts(root: str, readme_blob: str):
    if not readme_blob:
        return []
    existing = {os.path.basename(f).lower(): f for f in _files(root, {".r", ".py", ".rmd"})}
    existing_rel = {_rel(f, root).lower(): f for f in _files(root, {".r", ".py", ".rmd"})}

    def _resolve(name, start, endpos):
        name = name.replace("\\", "/").lstrip("./")
        f = existing_rel.get(name.lower()) or existing.get(os.path.basename(name).lower())
        if not f or _is_helper(os.path.basename(f)):
            return None
        sent = readme_blob[max(0, start - 80):endpos + 80]
        if re.search(r"\b(helper|utility|library|utils)\b", sent, re.I) and not re.search(
                r"\b(run|replicate|reproduc|execute|source)\b", sent, re.I):
            return None
        return f

    # Prefer scripts the README actually invokes.
    cmd_pat = re.compile(r"(?:Rscript|R CMD BATCH|python3?)\s+([A-Za-z0-9_./\\-]+\.(?:R|r|py|Rmd|rmd))", re.I)
    found = []
    for m in cmd_pat.finditer(readme_blob):
        f = _resolve(m.group(1), m.start(), m.end())
        if f and f not in found:
            found.append(f)
    if found:
        return found
    name_pat = re.compile(r"\b([A-Za-z0-9_./\\-]+\.(?:R|r|py|Rmd|rmd))\b")
    for m in name_pat.finditer(readme_blob):
        f = _resolve(m.group(1), m.start(), m.end())
        if f and f not in found:
            found.append(f)
    return found


def _stata_primary(root: str, r_py_entries: list, readme_blob: str, stata_files: list) -> bool:
    if not stata_files:
        return False
    if not r_py_entries:
        return True
    # If README assigns main text tables / all results to Stata and only
    # figures/appendix/power to R/Python, it is Stata-primary.
    if readme_blob and re.search(r"main (?:text )?tables.*stata|reproduce \(in stata\) all regression tables reported in the main text|all analysis originally undertaken in stata|software used:\s*all analysis originally", readme_blob, re.I):
        # unless README also says an R script reproduces the main results / all tables
        if not re.search(r"(replicate all (?:figures and )?tables|produces all figures, tables|run the file run_me|main results.*\bR\b)", readme_blob, re.I):
            return True
    # Ancillary-only R/Python (power, etc.)
    if all(ANCILLARY_STEM.match(_norm(os.path.basename(f))) or _is_helper(os.path.basename(f))
           or re.search(r"power", os.path.basename(f), re.I) for f in r_py_entries):
        return True
    return False


def plan(root: str):
    """Return (kind, commands, meta) or ('not-runnable', reason, meta)."""
    readmes = _readmes(root)
    blob = "\n".join(t for _, t in readmes)
    meta = {"cwd": root, "readme": [r for r, _ in readmes], "rule": None, "stata_files": []}

    if os.path.exists(os.path.join(root, "run_all.sh")):
        cmds = []
        if not os.path.exists(os.path.join(root, "local_env.sh")) and os.path.exists(os.path.join(root, "lib/setup/local_env_template.sh")):
            shutil.copy(os.path.join(root, "lib/setup/local_env_template.sh"), os.path.join(root, "local_env.sh"))
        for g in sorted(glob.glob(root + "/*/get_inputs.sh")):
            cmds.append(["bash", "-c", "cd '%s' && bash get_inputs.sh" % os.path.dirname(g)])
        cmds.append(["bash", "-c", "cd '%s' && SHELL=/bin/bash bash run_all.sh" % root])
        meta["rule"] = "run_all.sh"
        return "shell", cmds, meta

    repro = [p for p in ([os.path.join(root, "reproduce.sh")] + sorted(glob.glob(root + "/**/reproduce.sh", recursive=True))) if os.path.isfile(p)]
    if repro:
        meta["rule"] = "reproduce.sh"
        meta["cwd"] = os.path.dirname(repro[0])
        return "shell", [["bash", "-c", "cd '%s' && bash reproduce.sh" % os.path.dirname(repro[0])]], meta

    for name in CLASSIC_R:
        hit = glob.glob(root + "/**/" + name, recursive=True)
        if hit:
            cwd = _cwd_for(root, hit[0], blob)
            meta.update(rule="classic_R", cwd=cwd)
            _k, cmd = _cmd_for(hit[0], cwd)
            return "R", [cmd], meta
    for name in CLASSIC_PY:
        hit = glob.glob(root + "/**/" + name, recursive=True)
        if hit:
            cwd = _cwd_for(root, hit[0], blob)
            meta.update(rule="classic_py", cwd=cwd)
            _k, cmd = _cmd_for(hit[0], cwd)
            return "python", [cmd], meta

    makes = []
    for name in ("Makefile", "makefile", "GNUmakefile"):
        if os.path.isfile(os.path.join(root, name)):
            makes.append(os.path.join(root, name))
        else:
            makes.extend(sorted(glob.glob(root + "/**/" + name, recursive=True)))
    if makes:
        meta.update(rule="makefile", cwd=os.path.dirname(makes[0]))
        return "make", [["bash", "-c", "cd '%s' && make" % os.path.dirname(makes[0])]], meta

    nbs = sorted(f for f in glob.glob(root + "/**/*.ipynb", recursive=True) if ".ipynb_checkpoints" not in f)
    if nbs:
        meta["rule"] = "notebooks"
        return "notebooks", nbs, meta

    for name in CLASSIC_JL:
        hit = glob.glob(root + "/**/" + name, recursive=True)
        if hit:
            if shutil.which("julia"):
                meta.update(rule="classic_jl", cwd=os.path.dirname(hit[0]))
                return "julia", [["bash", "-c", "cd '%s' && julia '%s'" % (os.path.dirname(hit[0]), name)]], meta
            return "not-runnable", "not-runnable (julia not installed)", meta

    # Widened rules
    candidates = []

    # stem names
    for f in _files(root, {".r", ".py"}):
        if _is_helper(os.path.basename(f)):
            continue
        if _norm(os.path.basename(f)) in STEM_ENTRIES:
            candidates.append(("stem", f))

    # README-declared
    for f in _readme_scripts(root, blob):
        candidates.append(("readme", f))

    # mainish names
    for f in _files(root, {".r", ".py"}):
        if _is_helper(os.path.basename(f)):
            continue
        if MAINISH.search(_norm(os.path.basename(f))):
            candidates.append(("mainish", f))

    # pick first widened exact/stem/readme/mainish, but collect all readme scripts
    readme_scripts = [f for kind, f in candidates if kind == "readme"]
    other = []
    seen = set()
    for kind, f in candidates:
        if f not in seen:
            seen.add(f)
            if kind != "readme":
                other.append((kind, f))

    stata = list_stata(root, blob)
    meta["stata_files"] = [_rel(s, root) for s in stata]

    def _finish(kind_rule, files):
        files = [f for f in files if os.path.isfile(f)]
        if not files:
            return None
        if _stata_primary(root, files, blob, stata):
            return "stata_primary"
        cwd = _cwd_for(root, files[0], blob)
        # if scripts live in different dirs, prefer package root when mixed
        if len({os.path.dirname(f) for f in files}) > 1:
            cwd = root
        cmds, kinds = [], set()
        for f in files:
            k, cmd = _cmd_for(f, cwd)
            if cmd:
                cmds.append(cmd)
                kinds.add(k)
        if not cmds:
            return None
        lang = "R" if kinds == {"R"} else ("python" if kinds == {"python"} else "shell")
        meta.update(rule=kind_rule, cwd=cwd, entries=[_rel(f, root) for f in files])
        return lang, cmds, meta

    if readme_scripts:
        got = _finish("readme", readme_scripts)
        if got == "stata_primary":
            pass
        elif got:
            return got

    if other:
        # one best file (stem or mainish)
        got = _finish(other[0][0], [other[0][1]])
        if got and got != "stata_primary":
            return got

    # numbered scripts in a single directory
    bydir = {}
    for f in _files(root, {".r", ".py"}):
        if _is_helper(os.path.basename(f)):
            continue
        if NUMBERED.match(os.path.basename(f)):
            bydir.setdefault(os.path.dirname(f), []).append(f)
    numbered = None
    for d, fs in bydir.items():
        if len(fs) >= 2:
            numbered = sorted(fs, key=lambda p: os.path.basename(p).lower())
            break
    if numbered:
        got = _finish("numbered", numbered)
        if got and got != "stata_primary":
            return got

    # single analysis script
    scripts = _code_scripts(root)
    scripts = [f for f in scripts if Path(f).suffix.lower() in {".r", ".py"}]
    if len(scripts) == 1:
        got = _finish("single", scripts)
        if got and got != "stata_primary":
            return got

    # Rmd
    rmds = [f for f in _files(root, {".rmd"}) if not _is_helper(os.path.basename(f))]
    prefer = [f for f in rmds if _norm(os.path.basename(f)) in {"analyze", "main", "run", "master"}]
    rmd = (prefer[0] if prefer else (rmds[0] if len(rmds) == 1 else None))
    if rmd:
        got = _finish("rmd", [rmd])
        if got and got != "stata_primary":
            return got

    # Not runnable: Stata or no entry
    # language inventory
    exts = {}
    for f in _files(root):
        e = Path(f).suffix.lower()
        exts[e] = exts.get(e, 0) + 1
    has_stata = bool(stata) or exts.get(".do", 0) > 0
    has_r = exts.get(".r", 0) + exts.get(".rmd", 0)
    has_py = exts.get(".py", 0)
    if has_stata and not has_r and not has_py and not exts.get(".ipynb"):
        return "not-runnable", "Stata-only package: Stata is proprietary and not on the sandbox (free LLM translation to R/Python is a separate, flagged step)", {**meta, "rule": "stata_only", "stata_only": True}
    if has_stata:
        rel = _rel(stata[0], root) if stata else "*.do"
        other = []
        if has_r:
            other.append("R")
        if has_py:
            other.append("Python")
        why = "The main script is Stata (%s); Stata is proprietary and not on the sandbox." % rel
        if other:
            why += " The other code (%s) has no recognised entry point under the v1.2 rule, so it was not run" % ", ".join(other)
        return "not-runnable", why, {**meta, "rule": "stata_primary", "stata_only": not other}
    if exts.get(".m", 0):
        oct = "installed" if shutil.which("octave") else "not installed"
        why = ("MATLAB-only package: proprietary and not on the sandbox "
               "(not runnable now; Octave later, octave: %s)." % oct)
        return "not-runnable", why, {**meta, "rule": "matlab"}
    return "not-runnable", "no recognised entry point (v1.2: run_all/reproduce/Makefile/master/main/run_me/README-declared/numbered/single analysis script, notebooks)", {**meta, "rule": "no_entry"}
