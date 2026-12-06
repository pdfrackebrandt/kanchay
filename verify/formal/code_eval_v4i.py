"""code-v4infra: the code-v4 runner (dev-built: v2 + v3 + v4 wrappers) plus generic environment fixes chosen from the
error classes of the frozen v2 held-out could-not-run records, never from comparing outputs. No paper-specific change.
Applied as a wrapper, so every frozen file stays unchanged. See PROTOCOL.md, addendum code-v4infra.
Environment fixes:
  E1 `python`, `python3`, `pip` on PATH inside the sandbox point to the toolchain Python (was: "python: command not found").
  E2 toolchain bin (pandoc 3.x, Rscript) on PATH for shell entry points (was: "pandoc version 2.8 or higher is required").
  E3 address-space limit 4 GB -> VERIFY_SB_MEM_GB (default 12) plus box swap (was: torch / R "cannot allocate").
  E4 thread budget +400 -> +4000 (was: "Error creating thread: Resource temporarily unavailable").
  E5 per-command wall limit 3600 s -> 7200 s, the code_check default (was: rc timeout).
  E6 package install limits R 300 s -> 1800 s, Python 180 s -> 1200 s (was: TimeoutExpired installing a CRAN package).
  E7 Julia 1.10 + IJulia, Jupyter kernelspecs julia-1.0 .. julia-1.11 mapped to it; Julia packages named by `using`/`import`
     in .jl/.ipynb files pre-installed on the host (was: "No such kernel named julia-1.x").
  E8 exact `name==version` pins in requirements.txt, for packages the scripts import and whose installed version differs,
     installed into a per-package directory first on PYTHONPATH (was: library-version crash with pins in the package).
     torch/torchvision/torchaudio pins come from the PyTorch CPU wheel index (no GPU in the sandbox; the CUDA wheels
     filled the disk, ENOSPC). pip runs with --no-cache-dir.
  E9 LaTeX: lmodern, fonts-recommended, latex-extra, cm-super, dvipng installed on the box (was: "File `lmodern.sty' not
     found"; matplotlib usetex "cm-super package, required by Matplotlib").
  E10 Python twin of the v3 R read-path repair (unique path-suffix match inside the package) in sitecustomize.
Usage: code_eval_v4i.py run MANIFEST.json OUT_DIR [record_id ...]"""
import glob, hashlib, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
INFRA = os.environ.get("VERIFY_INFRA_DIR", "/work/repro/infra_v4i")
os.environ.setdefault("VERIFY_SB_MEM_GB", "12")
os.environ["VERIFY_TIMEOUT"] = os.environ.get("VERIFY_TIMEOUT_V4I", "7200")
BIN = os.path.join(INFRA, "bin")
R_PREFIX = os.environ.get("VERIFY_R_PREFIX", "/work/repro/renv")
os.environ["PATH"] = BIN + os.pathsep + os.path.join(R_PREFIX, "bin") + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import code_eval_v4  # noqa: E402  (imports v3 -> v2)
import code_eval, code_check, pkg_install, sandbox  # noqa: E402

code_eval.VERSION = "code-v4infra"
code_check.TIMEOUT = int(os.environ["VERIFY_TIMEOUT"])
JULIA_HOME = os.path.join(INFRA, "julia-1.10.10")
JULIA = os.path.join(JULIA_HOME, "bin", "julia")
DEPOT = os.path.join(INFRA, "julia_depot")
JUPYTER_DIR = os.path.join(INFRA, "jupyter")
PINS = os.path.join(INFRA, "pins")
for _d in (DEPOT, JUPYTER_DIR, PINS, os.path.join(INFRA, "tmp")):
    os.makedirs(_d, exist_ok=True)  # must exist before the sandbox binds are computed

# E10: shims dir = v3 shims + Python read-path repair appended to sitecustomize.
_shims = os.path.join(INFRA, "verify_shims_v4i")
if not os.path.isfile(os.path.join(_shims, ".ready")):
    shutil.copytree(code_check.SHIMS, _shims, dirs_exist_ok=True)
    with open(os.path.join(_shims, "sitecustomize.py"), "a") as f:
        f.write(open(os.path.join(HERE, "v4i", "sitecustomize_extra.py")).read())
    open(os.path.join(_shims, ".ready"), "w").write("ok\n")
code_check.SHIMS = _shims

# E1: shims for python / python3 / pip
os.makedirs(BIN, exist_ok=True)
for name, line in (("python", 'exec %s "$@"'), ("python3", 'exec %s "$@"'), ("pip", 'exec %s -m pip "$@"'), ("pip3", 'exec %s -m pip "$@"')):
    p = os.path.join(BIN, name)
    body = "#!/bin/sh\n" + (line % code_check.PY) + "\n"
    if not os.path.isfile(p) or open(p).read() != body:
        open(p, "w").write(body)
        os.chmod(p, 0o755)
if os.path.isfile(JULIA) and not os.path.exists(os.path.join(BIN, "julia")):
    os.symlink(JULIA, os.path.join(BIN, "julia"))

# E3/E4 at wrap time
_wrap = sandbox.wrap


def wrap(cmd, work, ro=(), cpu_seconds=7200, extra=None):
    os.environ["VERIFY_SB_NPROC"] = str(sandbox._my_threads() + 4000)
    return _wrap(cmd, work, ro, cpu_seconds, extra)


sandbox.wrap = wrap

# read-only toolchain dirs visible in the sandbox
_refresh = code_check._refresh_toolchain


def _refresh_toolchain():
    _refresh()
    for p in (BIN, _shims, JULIA_HOME, DEPOT, JUPYTER_DIR, PINS):
        if os.path.isdir(p) and p not in code_check.RO:
            code_check.RO.append(p)


code_check._refresh_toolchain = _refresh_toolchain

# E6
_ir, _ip = pkg_install.install_r, pkg_install.install_py
pkg_install.install_r = lambda pkgs, timeout=1800: _ir(pkgs, timeout)
pkg_install.install_py = lambda pkgs, timeout=1200: _ip(pkgs, timeout)

# E7 Julia
JL_USE = re.compile(r"^\s*(?:using|import)\s+([A-Za-z][\w.]*(?:\s*,\s*[A-Za-z][\w.]*)*)", re.M)
JL_STD = {"Base", "Core", "Main"}


def julia_packages(root):
    names = set()
    for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
        low = f.lower()
        try:
            if low.endswith(".jl"):
                txt = open(f, errors="ignore").read()
            elif low.endswith(".ipynb"):
                nb = json.load(open(f, errors="ignore"))
                if "julia" not in json.dumps(nb.get("metadata", {})).lower():
                    continue
                txt = "\n".join("".join(c.get("source", "")) for c in nb.get("cells", []) if c.get("cell_type") == "code")
            else:
                continue
        except (OSError, ValueError):
            continue
        for m in JL_USE.finditer(txt):
            for n in re.split(r"\s*,\s*", m.group(1)):
                n = n.split(".")[0].split(":")[0].strip()
                if n and n not in JL_STD:
                    names.add(n)
    return sorted(names)


def julia_env():
    return {"JULIA_DEPOT_PATH": DEPOT, "JULIA_PKG_SERVER_REGISTRY_PREFERENCE": "eager", "PATH": os.environ["PATH"],
            "HOME": os.environ.get("HOME", "/home/user"), "JULIA_NUM_THREADS": "2"}


def install_julia(pkgs, timeout=3600):
    if not os.path.isfile(JULIA):
        return [{"package": p, "lang": "julia", "tail": "julia not installed"} for p in pkgs]
    os.makedirs(DEPOT, exist_ok=True)
    failed = []
    want = sorted(set(pkgs) | {"IJulia"})
    code = ("import Pkg; ok=String[]; bad=String[]; for p in ARGS; try; Pkg.add(p); push!(ok,p); catch e; push!(bad,p); end; end; "
            "try; Pkg.precompile(); catch; end; println(\"BAD:\", join(bad, \",\"))")
    try:
        r = subprocess.run([JULIA, "--startup-file=no", "-e", code] + want, capture_output=True, text=True, timeout=timeout,
                           env=julia_env())
        bad = re.findall(r"BAD:(.*)", r.stdout or "")
        for p in (bad[-1].split(",") if bad and bad[-1] else []):
            failed.append({"package": p, "lang": "julia", "tail": (r.stderr or "")[-300:]})
        if not bad:
            failed += [{"package": p, "lang": "julia", "tail": ((r.stderr or "") + (r.stdout or ""))[-300:]} for p in want]
    except (subprocess.TimeoutExpired, OSError) as e:
        failed += [{"package": p, "lang": "julia", "tail": type(e).__name__} for p in want]
    write_kernels()
    return failed


def write_kernels():
    for minor in range(0, 12):
        d = os.path.join(JUPYTER_DIR, "kernels", "julia-1.%d" % minor)
        os.makedirs(d, exist_ok=True)
        argv = [JULIA, "-i", "--color=yes", "--startup-file=no", "-e", "import IJulia; IJulia.run_kernel()", "{connection_file}"]
        json.dump({"display_name": "Julia 1.%d (served by Julia 1.10)" % minor, "argv": argv, "language": "julia",
                   "interrupt_mode": "signal", "env": {"JULIA_DEPOT_PATH": "/tmp/jldepot:" + DEPOT}},
                  open(os.path.join(d, "kernel.json"), "w"), indent=1)


# E8 pinned Python requirements
PIN = re.compile(r"^\s*([A-Za-z][\w.\-]*)\s*==\s*([\w.\-+]+)\s*$")


def pinned(root):
    pins = {}
    for req in sorted(glob.glob(os.path.join(root, "**", "requirements*.txt"), recursive=True))[:3]:
        for line in open(req, errors="ignore").read().splitlines():
            m = PIN.match(line.split("#")[0])
            if m:
                pins[m.group(1).lower()] = m.group(2)
    return pins


MOD = {"scikit-learn": "sklearn", "pillow": "PIL", "pyyaml": "yaml", "python-dateutil": "dateutil", "opencv-python": "cv2",
       "beautifulsoup4": "bs4", "scikit-image": "skimage"}
TORCH = {"torch", "torchvision", "torchaudio"}


def imported(root):
    mods = set()
    for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
        if f.lower().endswith((".py", ".ipynb")):
            try:
                mods |= {m.lower() for m in pkg_install.IMPORT_RE.findall(open(f, errors="ignore").read().replace("\\n", "\n"))}
            except OSError:
                pass
    return mods


def host_version(name):
    try:
        env = dict(os.environ, PYTHONPATH=str(pkg_install.PY_LIB))
        r = subprocess.run([code_check.PY, "-c", "import importlib.metadata as m,sys;print(m.version(sys.argv[1]))", name],
                           capture_output=True, text=True, timeout=60, env=env)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def install_pins(pins, root):
    mods = imported(root)
    diff = {n: v for n, v in pins.items() if MOD.get(n, n.replace("-", "_")).lower() in mods and host_version(n) != v}
    if not diff:
        return None, {"pinned": pins, "differs": {}}
    key = hashlib.sha1(json.dumps(sorted(diff.items())).encode()).hexdigest()[:16]
    d = os.path.join(PINS, key)
    info = {"pinned": pins, "differs": diff, "dir": d}
    if not os.path.isfile(os.path.join(d, ".ok")):
        os.makedirs(d, exist_ok=True)
        idx = (["--index-url", "https://download.pytorch.org/whl/cpu", "--extra-index-url", "https://pypi.org/simple"]
               if TORCH & set(diff) else [])
        env = dict(os.environ, TMPDIR=os.path.join(INFRA, "tmp"))
        r = subprocess.run([code_check.PY, "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir", "-q", "--target", d]
                           + idx + ["%s==%s" % kv for kv in sorted(diff.items())], capture_output=True, text=True, timeout=1800, env=env)
        if r.returncode != 0:
            info["failed"] = ((r.stderr or "") + (r.stdout or ""))[-400:]
            shutil.rmtree(d, ignore_errors=True)
            return None, info
        open(os.path.join(d, ".ok"), "w").write("ok\n")
    return d, info


_prepare = pkg_install.prepare
INFRA_LOG = {}


def prepare(root, cmds=None):
    info = _prepare(root, cmds)
    env = dict(info.get("env") or {})
    log = {}
    jl = julia_packages(root)
    if jl:
        bad = install_julia(jl)
        info["failed"] = list(info.get("failed") or []) + bad
        log["julia_packages"] = jl
        env["JULIA_DEPOT_PATH"] = "/tmp/jldepot:" + DEPOT
        env["JUPYTER_PATH"] = JUPYTER_DIR
    elif os.path.isdir(os.path.join(JUPYTER_DIR, "kernels")):
        env["JUPYTER_PATH"] = JUPYTER_DIR
    pins = pinned(root)
    if pins:
        d, pinfo = install_pins(pins, root)
        log["pins"] = pinfo
        if d:
            env["PYTHONPATH"] = d + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["RSTUDIO_PANDOC"] = os.path.join(R_PREFIX, "bin")
    info["env"] = env
    INFRA_LOG.clear()
    INFRA_LOG.update(log)
    return info


pkg_install.prepare = prepare

# record the infra settings in every code_check json
_run = code_check.run


def run(src, paper_txt, work, out):
    _run(src, paper_txt, work, out)
    try:
        cc = json.load(open(out))
        cc["infra_v4i"] = {"mem_gb": os.environ.get("VERIFY_SB_MEM_GB"), "timeout": code_check.TIMEOUT,
                           "nproc_extra": 4000, **INFRA_LOG}
        json.dump(cc, open(out, "w"), indent=1)
    except Exception:
        pass


code_check.run = run

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
