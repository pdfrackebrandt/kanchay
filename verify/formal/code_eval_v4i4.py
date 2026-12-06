"""code-v4infra4 (owner decision 23 Nov 14:53 GMT): fourth separately disclosed infra round, built on code-v4infra3
(imported unchanged). Dev-only until frozen; to be applied to the fresh b4 batch, never to b3's headline numbers.
Classes from v4i2 / b3 logs, fixed before dev validation:
  Y1 missing output folders: writing to a RELATIVE path whose folder the package does not ship creates the folder
     (R: file/gzfile/bzfile/xzfile opened for writing, graphics devices, ggplot2::ggsave; Python: open() for writing,
     pandas' parent-folder check). Absolute (author-machine) paths unchanged. v4i4/rprofile_v4i4.R, sitecustomize_v4i4.py
  Y2 R packages bundled in the replication folder (a source package folder with DESCRIPTION 'Package:' + NAMESPACE, or a
     pkg_version.tar.gz) that a script loads and that is not installed: R CMD INSTALL into a per-source library in an
     OFFLINE sandbox before the run; library prepended to R_LIBS_USER.
  Y3 .rds / .RData / .rda outputs: every number they hold is printed as text (v4i4/dump_rdata.R, run in the offline
     sandbox) and enters the existing shipped-vs-regenerated comparison and the paper-number match, exactly like a
     .csv/.txt output (same regenerated-file rule, same tolerance). Input folders (data/, raw/, input/) stay excluded.
  Y4 runtime install.packages/update.packages in the offline sandbox: no-op for installed packages; CRAN mirror set.
  Y5 package-local Python module not importable: a top-level import found nowhere on sys.path is loaded from a folder
     <name>/__init__.py (or <name>.py) inside the staged package (last import finder; never shadows installed modules).
  Y7 pre-install skips Python import names that are the package's OWN modules (a <name>.py file or <name>/__init__.py
     inside the package): they are not fetched from PyPI (b3 log: a local inference.py triggered a multi-GB PyPI
     'inference' download) and so cannot shadow the package's code.
  Y6 README placeholder arguments: v4i3-X4 README command lines whose arguments contain a placeholder token
     ([cores], <n>, {path}) are dropped (the literal placeholder is not a value); other README lines are kept.
Usage: python3 code_eval_v4i4.py run MANIFEST OUTDIR [ids...]"""
import glob, hashlib, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_eval_v4i3 as V3  # noqa: E402
import code_eval_v4i2 as V2  # noqa: E402
import code_eval, code_check, pkg_install, sandbox  # noqa: E402

code_eval.VERSION = "code-v4infra4"
INFRA = V2.INFRA
Y = os.path.join(INFRA, "y4")
os.makedirs(Y, exist_ok=True)
RS = os.path.join(os.environ.get("VERIFY_R_PREFIX", "/work/repro/renv"), "bin", "Rscript")
DUMP = os.path.join(HERE, "v4i4", "dump_rdata.R")

# shims: v4i3 shims + Y1/Y4 (content-hashed dir)
_SRC = [os.path.join(HERE, "v4i4", n) for n in ("rprofile_v4i4.R", "sitecustomize_v4i4.py")]
_shims = os.path.join(INFRA, "verify_shims_v4i4_" + hashlib.sha256(b"".join(open(p, "rb").read() for p in _SRC)
                                                                     + code_check.SHIMS.encode()).hexdigest()[:12])
if not os.path.isfile(os.path.join(_shims, ".ready")):
    shutil.copytree(code_check.SHIMS, _shims, dirs_exist_ok=True)
    with open(os.path.join(_shims, "setwd_guard.R"), "a") as f:
        f.write("\n" + open(_SRC[0]).read())
    with open(os.path.join(_shims, "sitecustomize.py"), "a") as f:
        f.write("\n" + open(_SRC[1]).read())
    open(os.path.join(_shims, ".ready"), "w").write("ok\n")
code_check.SHIMS = _shims
_refresh = code_check._refresh_toolchain


def _refresh_toolchain():
    _refresh()
    for p in (_shims, os.path.dirname(DUMP)):
        if p not in code_check.RO:
            code_check.RO.append(p)


code_check._refresh_toolchain = _refresh_toolchain
LOG4 = {}

# Y6 README placeholder arguments
PLACE = re.compile(r"^[\[<{].*[\]>}]$")
_rl = V3.readme_lines


def readme_lines(blob, script):
    res = _rl(blob, script)
    keep = [a for a in res if not any(PLACE.match(t) for t in a)]
    if len(keep) != len(res):
        LOG4.setdefault("y6_dropped", []).append([os.path.basename(script), [a for a in res if a not in keep]])
    return keep


V3.readme_lines = readme_lines

# Y7 local Python modules are not PyPI packages
_nfs = pkg_install.named_from_scripts


def named_from_scripts(root):
    r_pkgs, py_pkgs = _nfs(root)
    local = set()
    for dp, dirs, files in os.walk(root):
        local.update(os.path.splitext(f)[0] for f in files if f.endswith(".py"))
        local.update(d for d in dirs if os.path.isfile(os.path.join(dp, d, "__init__.py")))
    skip = sorted(p for p in py_pkgs if p in local)
    if skip:
        LOG4["y7_local_not_installed"] = skip
    return r_pkgs, {p for p in py_pkgs if p not in local}


pkg_install.named_from_scripts = named_from_scripts

# Y2 bundled R packages
LIBCALL = re.compile(r"(?:library|require|requireNamespace|p_load)\s*\(\s*['\"]?([A-Za-z][\w.]*)")


def bundled(root):
    out = {}
    for d in glob.glob(os.path.join(root, "**", "DESCRIPTION"), recursive=True):
        txt = open(d, errors="ignore").read()
        m = re.search(r"^Package:\s*([A-Za-z][\w.]*)", txt, re.M)
        if m and os.path.isfile(os.path.join(os.path.dirname(d), "NAMESPACE")):
            out.setdefault(m.group(1), os.path.dirname(d))
    for t in glob.glob(os.path.join(root, "**", "*.tar.gz"), recursive=True):
        m = re.match(r"^([A-Za-z][\w.]*)_\d[\w.\-]*\.tar\.gz$", os.path.basename(t))
        if m:
            out.setdefault(m.group(1), t)
    return out


def install_bundled(root, rlibs):
    b = bundled(root)
    if not b:
        return None, {}
    used = set()
    for f in glob.glob(os.path.join(root, "**", "*.[Rr]"), recursive=True) + glob.glob(os.path.join(root, "**", "*.[Rr]md"), recursive=True):
        used.update(LIBCALL.findall(open(f, errors="ignore").read()))
    log = {}
    lib = None
    for pkg, src in sorted(b.items()):
        if pkg not in used:
            continue
        if any(os.path.isfile(os.path.join(l, pkg, "DESCRIPTION")) for l in rlibs if l):
            log[pkg] = "already installed"
            continue
        h = hashlib.sha256((pkg + src.replace(root, "")).encode() + (open(src, "rb").read() if os.path.isfile(src) else
                           open(os.path.join(src, "DESCRIPTION"), "rb").read())).hexdigest()[:12]
        lib = lib or os.path.join(Y, "bundled", h)
        os.makedirs(lib, exist_ok=True)
        tmp = os.path.join(Y, "build_" + h)
        shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        rcmd = os.path.join(os.path.dirname(RS), "R")
        env = {"R_LIBS_USER": ":".join([lib] + [l for l in rlibs if l]), "R_MAKEVARS_USER": os.path.join(INFRA, "Makevars_v4i2"),
               "PATH": os.path.dirname(RS) + ":/usr/bin:/bin"}
        cmd = sandbox.wrap([rcmd, "CMD", "INSTALL", "--no-test-load", "-l", lib, src], tmp,
                           list(code_check.RO) + [root] + [l for l in rlibs if l], 1800, extra=env)
        j = cmd.index("--bind")
        cmd = cmd[:j] + ["--bind", lib, lib] + cmd[j:]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
            ok = os.path.isfile(os.path.join(lib, pkg, "DESCRIPTION"))
            log[pkg] = "installed from %s" % os.path.relpath(src, root) if ok else "failed: " + ((p.stderr or "") + (p.stdout or ""))[-300:]
        except subprocess.TimeoutExpired:
            log[pkg] = "timeout"
        shutil.rmtree(tmp, ignore_errors=True)
    return lib, log


_prep = pkg_install.prepare


def prepare(root, cmds=None):
    info = _prep(root, cmds)
    env = dict(info.get("env") or {})
    rl = (env.get("R_LIBS_USER") or "").split(":")
    try:
        lib, log = install_bundled(root, rl + [str(pkg_install.R_LIB)])
    except Exception as e:
        lib, log = None, {"error": "%s: %s" % (type(e).__name__, e)}
    if log:
        LOG4["y2_bundled"] = log
    if lib:
        env["R_LIBS_USER"] = lib + (":" + env["R_LIBS_USER"] if env.get("R_LIBS_USER") else "")
        info["ro"] = list(info.get("ro") or []) + [lib]
    info["env"] = env
    return info


pkg_install.prepare = prepare

# Y3 .rds/.RData comparison
REXT = (".rds", ".rdata", ".rda")
_CACHE = {}


def rdump(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (path, st.st_mtime, st.st_size)
    if key in _CACHE:
        return _CACHE[key]
    if st.st_size > 50_000_000:
        _CACHE[key] = None
        return None
    tmp = os.path.join(Y, "dump_%d" % os.getpid())
    os.makedirs(tmp, exist_ok=True)
    cmd = sandbox.wrap([RS, "--vanilla", DUMP, path], tmp, list(code_check.RO) + [os.path.dirname(path)], 300,
                       extra={"R_LIBS_USER": str(pkg_install.R_LIB)})
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=400)
        out = p.stdout if p.returncode == 0 and not p.stdout.startswith("LOAD-ERROR") else None
    except subprocess.TimeoutExpired:
        out = None
    shutil.rmtree(tmp, ignore_errors=True)
    _CACHE[key] = out
    return out


_snap = code_check.snapshot


def snapshot(root):
    snap = _snap(root)
    n = 0
    for f in sorted(glob.glob(root + "/**/*", recursive=True)):
        rel = os.path.relpath(f, root)
        if os.path.isfile(f) and f.lower().endswith(REXT) and not code_check.SKIP.search("/" + rel) and n < 200:
            t = rdump(f)
            if t:
                snap[rel] = t
                n += 1
    return snap


code_check.snapshot = snapshot
_tok = V2.regen_tokens


def regen_tokens(work, t0):
    toks = _tok(work, t0)
    for f in glob.glob(os.path.join(work, "**", "*"), recursive=True):
        try:
            if os.path.isfile(f) and f.lower().endswith(REXT) and os.path.getmtime(f) >= t0:
                t = rdump(f)
                if t:
                    toks += V2.T.decimals(t)
        except OSError:
            continue
    return toks


V2.regen_tokens = regen_tokens
_run3 = code_check.run


def run(src, paper_txt, work, out):
    LOG4.clear()
    _run3(src, paper_txt, work, out)
    cc = json.load(open(out))
    y1 = sorted({l.strip() for s in V2.CAP.get("out", []) for l in s.splitlines() if l.strip().startswith(("[v4i4-Y1]", "[v4i4-Y4]", "[v4i4-Y5]"))})
    rfiles = [f.get("file") for f in cc.get("files") or [] if str(f.get("file", "")).lower().endswith(REXT)]
    cc["infra_v4i4"] = dict(LOG4, y1_y4_events=y1[:200], y3_rdata_files_compared=rfiles)
    json.dump(cc, open(out, "w"), indent=1)


code_check.run = run

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
