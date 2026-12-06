"""code-v4infra3 (owner decision 23 Nov 13:06/13:24 GMT): separately disclosed third infra round on top of code-v4infra2
(imported unchanged). Classes chosen from v4i2 error classes, fixed before dev validation:
  X1 author-machine executable paths: absolute tool path that does not exist here (options(tikzLatex=
     "/Library/TeX/texbin/pdflatex"), /usr/local/bin/python3 ...) -> same base name on PATH (R system/system2/options;
     Python subprocess/os.system). v4i3/rprofile_v4i3.R, v4i3/sitecustomize_v4i3.py.
  X4 README-documented invocations with arguments: if the README gives explicit command lines for a planned script
     (R CMD BATCH ... '--args a b' s.R [out], Rscript s.R a b, python s.py a b), those lines are run, in README order,
     instead of the bare script (same cwd, toolchain interpreters).
  X5 per-script working directory: when README-declared / numbered scripts live in different directories the v3 rule
     ran all of them from the package root; X5 runs each from the directory the v3 _cwd_for rule gives for that script
     alone (its own folder unless the README says run from root, names the script by its root-relative path, or the
     script uses a data/ path), so outputs land where the package keeps them.
  X2 deposit-date library versions (v4i3/x2.py): if the default run has a failing script and the package pins no
     versions, the whole package is rerun once with Python (uv, CPython of that time, --exclude-newer) and/or R (Posit
     PPM snapshot) libraries as of the Zenodo deposit date; that rerun is the official result, the default is kept.
Usage: python3 code_eval_v4i3.py run MANIFEST OUTDIR [ids...]"""
import os, re, shlex, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_eval_v4i2 as V2  # noqa: E402
import code_eval, code_check, entry  # noqa: E402

code_eval.VERSION = "code-v4infra3"
INFRA = V2.INFRA

# X1: shims = v4i2 shims + v4i3 R profile and Python sitecustomize
import hashlib
_X1 = [os.path.join(HERE, "v4i3", n) for n in ("rprofile_v4i3.R", "sitecustomize_v4i3.py")]
_shims = os.path.join(INFRA, "verify_shims_v4i3_" + hashlib.sha256(b"".join(open(p, "rb").read() for p in _X1)).hexdigest()[:12])
if not os.path.isfile(os.path.join(_shims, ".ready")):
    import shutil
    shutil.copytree(code_check.SHIMS, _shims, dirs_exist_ok=True)
    with open(os.path.join(_shims, "setwd_guard.R"), "a") as f:
        f.write("\n" + open(os.path.join(HERE, "v4i3", "rprofile_v4i3.R")).read())
    with open(os.path.join(_shims, "sitecustomize.py"), "a") as f:
        f.write("\n" + open(os.path.join(HERE, "v4i3", "sitecustomize_v4i3.py")).read())
    open(os.path.join(_shims, ".ready"), "w").write("ok\n")
code_check.SHIMS = _shims
_refresh = code_check._refresh_toolchain


def _refresh_toolchain():
    _refresh()
    if _shims not in code_check.RO:
        code_check.RO.append(_shims)


code_check._refresh_toolchain = _refresh_toolchain

# X4/X5: plan post-processing
CMD = re.compile(r"^cd (\S+|'[^']*') && \S+ (\S+|'[^']*')$")
INV = re.compile(r"^\s*(?:\$\s*)?(R\s+CMD\s+BATCH\b.*|Rscript\s+.*|python3?\s+.*)$", re.M)
LOG = {}


def readme_lines(blob, script):
    """README command lines that run `script` (basename) with at least one argument."""
    out, b = [], re.escape(os.path.basename(script))
    for m in INV.finditer(blob or ""):
        line = m.group(1).strip().rstrip("&").strip()
        try:
            tok = shlex.split(line)
        except ValueError:
            continue
        if not any(re.fullmatch(r"(?:.*/)?" + b, t) for t in tok):
            continue
        if tok[0] == "R":  # R CMD BATCH [opts] [--args ...] script [outfile]
            args = []
            for t in tok[3:]:
                if t.startswith("--args"):
                    args += t.split()[1:]
            if args:
                out.append(args)
        else:
            i = next(k for k, t in enumerate(tok) if re.fullmatch(r"(?:.*/)?" + b, t))
            if len(tok) > i + 1:
                out.append(tok[i + 1:])
    seen, res = set(), []
    for a in out:
        if tuple(a) not in seen:
            seen.add(tuple(a)); res.append(a)
    return res


def readme_blob(root):
    import glob
    out = []
    for f in sorted(glob.glob(os.path.join(root, "**", "*"), recursive=True)):
        b = os.path.basename(f).lower()
        if "readme" in b and os.path.isfile(f) and b.endswith((".txt", ".md", ".rst", "readme")) and os.path.getsize(f) < 2_000_000:
            out.append(open(f, errors="ignore").read())
    return "\n".join(out)


_plan = entry.plan


def plan(root):
    kind, cmds, meta = _plan(root)
    if kind in ("not-runnable",) or not isinstance(cmds, list):
        return kind, cmds, meta
    blob = readme_blob(root)
    files, cwds = [], []
    for c in cmds:
        m = CMD.match(c[2]) if isinstance(c, list) and len(c) == 3 and c[:2] == ["bash", "-c"] else None
        files.append(os.path.normpath(os.path.join(shlex.split(m.group(1))[0], shlex.split(m.group(2))[0])) if m else None)
        cwds.append(shlex.split(m.group(1))[0] if m else None)
    x = {"x5_cwd": {}, "x4_args": {}}
    new = []
    if files and all(files) and kind in ("R", "python", "shell"):
        mixed = len({os.path.dirname(f) for f in files}) > 1
        for f, c, cwd in zip(files, cmds, cwds):
            if mixed and os.path.abspath(cwd) == os.path.abspath(root):
                c2 = entry._cwd_for(root, f, blob)
                if os.path.abspath(c2) != os.path.abspath(cwd):
                    cwd = c2
                    x["x5_cwd"][entry._rel(f, root)] = entry._rel(cwd, root) or "."
            k, base = entry._cmd_for(f, cwd)
            if base is None:
                new.append(c); continue
            argsets = readme_lines(blob, f) if k in ("R", "python") else []
            if argsets:
                x["x4_args"][entry._rel(f, root)] = argsets
                for a in argsets:
                    new.append(["bash", "-c", base[2] + " " + " ".join(shlex.quote(t) for t in a)])
            else:
                new.append(base)
        cmds = new
    LOG.clear(); LOG.update(x)
    meta["v4i3"] = x
    return kind, cmds, meta


entry.plan = plan
_run2 = code_check.run


# X2: deposit-date library versions (v4i3/x2.py), rerun trigger fixed before dev validation
sys.path.insert(0, os.path.join(HERE, "v4i3"))
import x2 as X2  # noqa: E402
import pkg_install  # noqa: E402
X2S = {"py": None, "rlib": None}
_py0 = entry._py
entry._py = lambda: X2S["py"] or _py0()
_prep = pkg_install.prepare


def _prepare(root, cmds=None):
    info = _prep(root, cmds)
    env = dict(info.get("env") or {})
    if X2S["rlib"]:
        env["R_LIBS_USER"] = X2S["rlib"] + (":" + env["R_LIBS_USER"] if env.get("R_LIBS_USER") else "")
    if X2S["py"] and env.get("PYTHONPATH"):
        env["PYTHONPATH"] = os.pathsep.join(p for p in env["PYTHONPATH"].split(os.pathsep) if p != str(pkg_install.PY_LIB))
    info["env"] = env
    return info


pkg_install.prepare = _prepare


def _staged(work):
    w = work
    while True:
        ents = [e for e in os.listdir(w) if not e.startswith(".")]
        if len(ents) == 1 and os.path.isdir(os.path.join(w, ents[0])):
            w = os.path.join(w, ents[0])
        else:
            return w


def _x1(cc):
    x1 = sorted({l.strip() for s in V2.CAP.get("out", []) for l in s.splitlines() if l.strip().startswith("[v4i3-X1]")})
    tools = {}
    for l in x1:
        t = l.split("->")[-1].strip()
        try:
            import subprocess as _s
            tools[t] = (_s.run([t, "--version"], capture_output=True, text=True, timeout=20).stdout or "").splitlines()[:1]
        except Exception:
            tools[t] = []
    return x1, tools


def run(src, paper_txt, work, out):
    import json, shutil
    X2S.update(py=None, rlib=None)
    _run2(src, paper_txt, work, out)
    cc = json.load(open(out))
    x1, tools = _x1(cc)
    cc["infra_v4i3"] = dict(LOG, x1_substitutions=x1, x1_tool_versions=tools)
    json.dump(cc, open(out, "w"), indent=1)
    failed = [r for r in cc.get("runs") or [] if r.get("rc") != 0 or r.get("error_cells", 0) > 0]
    if not failed or not os.path.isdir(work):
        return
    root = _staged(work)
    pin = X2.pinned(root)
    rid = V2.rec_id(src)
    x2log = {"trigger": "failed scripts: %d" % len(failed), "pinned": pin}
    if pin or not rid:
        cc["infra_v4i3"]["x2"] = dict(x2log, applied=False)
        json.dump(cc, open(out, "w"), indent=1)
        return
    try:
        date = X2.deposit_date(rid)
        r_pkgs, py_pkgs = pkg_install.named_from_scripts(root)
        langs = " ".join(r.get("cmd", "") for r in cc.get("runs") or [])
        if py_pkgs and ("python" in langs or ".py" in langs):
            X2S["py"], x2log["py"] = X2.build_py(date, py_pkgs)
        if r_pkgs and ("Rscript" in langs or "rmarkdown" in langs):
            X2S["rlib"], x2log["r"] = X2.build_r(date, r_pkgs)
        x2log["date"] = date
    except Exception as e:
        x2log["error"] = "%s: %s" % (type(e).__name__, e)
    if not (X2S["py"] or X2S["rlib"]):
        cc["infra_v4i3"]["x2"] = dict(x2log, applied=False)
        json.dump(cc, open(out, "w"), indent=1)
        return
    base = out.replace(".code_check.json", "")
    shutil.move(out, base + ".default.code_check.json")
    if os.path.exists(base + ".regen_tokens.json"):
        shutil.move(base + ".regen_tokens.json", base + ".default.regen_tokens.json")
    try:
        _run2(src, paper_txt, work, out)
    finally:
        X2S.update(py=None, rlib=None)
    cc = json.load(open(out))
    x1, tools = _x1(cc)
    cc["infra_v4i3"] = dict(LOG, x1_substitutions=x1, x1_tool_versions=tools,
                            x2=dict(x2log, applied=True, default_verdict=json.load(open(base + ".default.code_check.json")).get("verdict")))
    json.dump(cc, open(out, "w"), indent=1)


code_check.run = run

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
