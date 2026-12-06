"""Pre-install CRAN/PyPI packages into a box-local cache, then bind-mount them.

Network is used only on the host, never inside the sandbox. No GitHub remotes,
no private indexes, no logins. See docs/EXTERNAL_RUNNER_V1_2.md.
"""
from __future__ import annotations

import os, re, shutil, subprocess, sys
from pathlib import Path

CACHE = Path(os.environ.get("VERIFY_PKG_CACHE", "/work/jobs/rivendell_pkgcache"))
R_LIB = CACHE / "r"
PY_LIB = CACHE / "py"

R_BASE = {
    "base", "stats", "utils", "graphics", "grdevices", "methods", "datasets",
    "grid", "splines", "stats4", "tcltk", "tools", "compiler", "parallel",
    "translations", "spatial",
}
PY_STDLIB = {
    "abc", "argparse", "ast", "asyncio", "base64", "collections", "copy", "csv",
    "datetime", "decimal", "enum", "fnmatch", "functools", "glob", "hashlib",
    "io", "itertools", "json", "logging", "math", "multiprocessing", "os",
    "pathlib", "pickle", "platform", "pprint", "random", "re", "shutil",
    "statistics", "string", "subprocess", "sys", "tempfile", "textwrap", "time",
    "traceback", "typing", "unittest", "urllib", "warnings", "zipfile", "zlib",
    "__future__", "builtins", "contextlib", "dataclasses", "inspect", "operator",
    "struct", "types", "uuid", "xml", "html", "http", "email", "sqlite3",
    "concurrent", "ctypes", "gc", "importlib", "pkgutil", "site", "ssl",
}

LIBRARY_RE = re.compile(r"""(?:library|require)\s*\(\s*['\"]?([A-Za-z][\w.]*)""", re.I)
P_LOAD = re.compile(r"""p_load\s*\(([^)]*)\)""", re.I)
IMPORT_RE = re.compile(r"""^(?:import|from)\s+([A-Za-z_]\w*)""", re.M)
GITHUB = re.compile(r"github::|gitlab::|bitbucket::|devtools::install_github|remotes::install_github|pip\s+install\s+git\+", re.I)


def _rscript():
    cand = os.environ.get("VERIFY_R_PREFIX", "")
    for p in ((os.path.join(cand, "bin", "Rscript") if cand else ""),
              "/work/repro/renv/bin/Rscript", shutil.which("Rscript") or ""):
        if p and os.path.isfile(p):
            return p
    return None


def _py():
    return os.environ.get("VERIFY_PYTHON") or sys.executable


def named_from_scripts(root):
    r_pkgs, py_pkgs = set(), set()
    for dirpath, _, files in os.walk(root):
        for name in files:
            ext = os.path.splitext(name)[1].lower()
            path = os.path.join(dirpath, name)
            if ext not in {".r", ".rmd", ".py", ".ipynb"}:
                continue
            try:
                text = open(path, errors="ignore").read()
            except OSError:
                continue
            if ext in {".r", ".rmd"}:
                r_pkgs.update(m.group(1) for m in LIBRARY_RE.finditer(text))
                for m in P_LOAD.finditer(text):
                    for tok in re.findall(r"[A-Za-z][\w.]*", m.group(1)):
                        if tok.lower() not in {"character.only", "true", "false", "install"}:
                            r_pkgs.add(tok)
            else:
                py_pkgs.update(m.group(1) for m in IMPORT_RE.finditer(text))
    # lock files
    for lock in Path(root).rglob("renv.lock"):
        try:
            import json
            data = json.loads(lock.read_text(errors="ignore"))
            pkgs = (data.get("Packages") or {})
            r_pkgs.update(pkgs.keys())
        except Exception:
            pass
    desc = Path(root) / "DESCRIPTION"
    if desc.is_file():
        try:
            body = desc.read_text(errors="ignore")
            for key in ("Depends", "Imports", "Suggests"):
                m = re.search(r"^" + key + r":\s*(.*?)\n(?=[A-Z][\w]+:|\Z)", body, re.S | re.M)
                if m:
                    for tok in re.findall(r"[A-Za-z][\w.]*", m.group(1)):
                        if tok.lower() not in {"r", "depends", "imports"}:
                            r_pkgs.add(tok)
        except OSError:
            pass
    for req in list(Path(root).rglob("requirements.txt"))[:3]:
        try:
            for line in req.read_text(errors="ignore").splitlines():
                s = line.strip()
                if not s or s.startswith("#") or GITHUB.search(s):
                    continue
                name = re.split(r"[<>=!~;\[]", s, 1)[0].strip()
                if re.match(r"^[A-Za-z][\w-]*$", name):
                    py_pkgs.add(name.replace("-", "_") if False else name)
        except OSError:
            pass
    r_pkgs = {p for p in r_pkgs if p.lower() not in R_BASE}
    py_pkgs = {p for p in py_pkgs if p.lower() not in PY_STDLIB}
    return r_pkgs, py_pkgs


TOOLCHAIN_PREFIX = os.environ.get("VERIFY_R_PREFIX", "/work/repro/renv")
TOOLCHAIN_BIN = os.path.join(TOOLCHAIN_PREFIX, "bin")


def _install_env():
    """Host env for CRAN/PyPI installs: conda toolchain on PATH so source packages can build."""
    env = dict(os.environ)
    bin_dir = TOOLCHAIN_BIN
    if os.path.isdir(bin_dir):
        env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
        pref = "x86_64-conda-linux-gnu-"
        for var, name in (("CC", "cc"), ("CXX", "c++"), ("FC", "gfortran"), ("F77", "gfortran")):
            exe = os.path.join(bin_dir, pref + name)
            if os.path.isfile(exe):
                env[var] = exe
        make = os.path.join(bin_dir, "make")
        if os.path.isfile(make):
            env["MAKE"] = make
    env["R_LIBS_USER"] = str(R_LIB)
    return env


def _r_installed(name):
    if (R_LIB / name).is_dir():
        return True
    prefix = os.environ.get("VERIFY_R_PREFIX", "/work/repro/renv")
    if (Path(prefix) / "lib" / "R" / "library" / name).is_dir():
        return True
    for p in os.environ.get("R_LIBS", "").split(":"):
        if p and Path(p).joinpath(name).is_dir():
            return True
    return False


def _py_installed(name):
    # import name may differ from dist name; check both cache and host
    mod = name.replace("-", "_")
    if any((PY_LIB / p).exists() for p in (mod, name, name.replace("-", "_"))):
        return True
    try:
        __import__(mod)
        return True
    except Exception:
        return False


def install_r(pkgs, timeout=300):
    rs = _rscript()
    if not rs or not pkgs:
        return []
    R_LIB.mkdir(parents=True, exist_ok=True)
    failed = []
    for p in sorted(pkgs):
        if _r_installed(p):
            continue
        # Depends+Imports only (not Suggests). install.packages often exits 0 even
        # when a package fails to install, so we always re-check _r_installed.
        # Public CRAN binary mirror first (Posit PPM). The user-agent is required
        # for Linux binaries; without it the mirror serves source tarballs that
        # may need cmake or a compiler the box does not have on PATH.
        expr = (
            "options(HTTPUserAgent=sprintf('R/%%s R (%%s)', getRversion(), paste(getRversion(), R.version[['platform']], R.version[['arch']], R.version[['os']]))); "
            "install.packages(%r, lib=%r, repos=c('https://packagemanager.posit.co/cran/__linux__/bookworm/latest', 'https://cloud.r-project.org'), dependencies=NA)"
            % (p, str(R_LIB))
        )
        try:
            r = subprocess.run([rs, "-e", expr], capture_output=True, text=True, timeout=timeout,
                               env=_install_env())
            if not _r_installed(p):
                failed.append({"package": p, "lang": "R", "tail": ((r.stderr or "") + (r.stdout or ""))[-400:]})
        except (subprocess.TimeoutExpired, OSError) as e:
            failed.append({"package": p, "lang": "R", "tail": type(e).__name__})
    return failed


def install_py(pkgs, timeout=180):
    if not pkgs:
        return []
    PY_LIB.mkdir(parents=True, exist_ok=True)
    failed = []
    py = _py()
    for p in sorted(pkgs):
        if _py_installed(p):
            continue
        try:
            r = subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check",
                                "-q", "--target", str(PY_LIB), p],
                               capture_output=True, text=True, timeout=timeout)
            if r.returncode != 0 and not _py_installed(p):
                failed.append({"package": p, "lang": "python", "tail": ((r.stderr or "") + (r.stdout or ""))[-400:]})
        except (subprocess.TimeoutExpired, OSError) as e:
            failed.append({"package": p, "lang": "python", "tail": type(e).__name__})
    return failed


def prepare(root, cmds=None):
    """Install missing named packages; return env and extra RO binds."""
    r_pkgs, py_pkgs = named_from_scripts(root)
    failed = install_r(r_pkgs) + install_py(py_pkgs)
    env, ro = {}, []
    if R_LIB.exists():
        env["R_LIBS_USER"] = str(R_LIB)
        ro.append(str(R_LIB))
    if PY_LIB.exists():
        env["PYTHONPATH"] = str(PY_LIB) + (os.pathsep + os.environ.get("PYTHONPATH", "") if os.environ.get("PYTHONPATH") else "")
        ro.append(str(PY_LIB))
    return {"env": env, "ro": ro, "failed": failed, "r_pkgs": sorted(r_pkgs), "py_pkgs": sorted(py_pkgs)}
