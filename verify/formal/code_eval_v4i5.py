"""code-v4infra5 (owner request 10 Dec 2026): fifth separately disclosed infra round on top of code-v4infra4 (imported
unchanged). Classes chosen from the failure categories of the 40 held-out packages (logs only, never outputs), fixed and
validated on development packages and synthetic fixtures before any held-out rerun:
  Z5 Linux binary R packages from Posit Package Manager first (current and deposit-date libraries); source fallback.
  Z1 R packages CRAN does not serve: newest CRAN Archive tarball (deposit date cap), then a GitHub ref named in the
     package's files, then R-universe; the last two are logged as version departures.
  Z6 missing system libraries for a package that fails to load: Debian packages from the PPM sysreqs API, apt-installed.
  Z2 version clash between libraries: newest binary of the too-old dependency in a per-run overlay library first.
  Z3 default non-interactive graphics device keeps a display list (dev.copy2pdf / dev.print work).
  Z4 sys.frame(1)$ofile at the top level of an Rscript run gives the script path (only in scripts using that idiom).
  Z7 common C build headers on the box (bz2, lzma, zlib, ffi, ssl, xml, jpeg, png, freetype, hdf5, blas) and R on
     PATH / R_HOME for Python builds (Python-R bridges such as rpy2).
  Z8 PyTorch from the CPU wheel index (the box has no GPU; CUDA wheels are several GB and filled the disk on dev).
  Z9 R packages listed in character vectors (lapply/sapply/for over library/require, character.only, install.packages,
     p_load, helper installers): quoted names in c(...) vectors of such files are pre-installed when they are CRAN package
     names (PPM package index) and at least half of the vector's entries are.
  Z10 an absolute input path that does not exist here (author machine) is resolved by the existing longest-suffix rule
      for reads (base connections and common readers); relative paths and writes unchanged (v4i5/rprofile_v4i5.R).
  Z11 volatile metadata is not a result: generator banners (xtable, stargazer, texreg, Hmisc), date-time stamps,
      R version strings and elapsed-time reports are removed from both shipped and regenerated text before comparison.
Details: v4i5/rpkg_v4i5.py, v4i5/rprofile_v4i5.R. Usage: python3 code_eval_v4i5.py run MANIFEST OUTDIR [ids...]"""
import hashlib, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_eval_v4i4 as V4  # noqa: E402
import code_eval_v4i3 as V3  # noqa: E402
import code_eval, code_check, pkg_install, sandbox  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "v4i5"))
import rpkg_v4i5 as RP  # noqa: E402

code_eval.VERSION = "code-v4infra5"
INFRA = V4.INFRA
LOG5 = {}

_SRC = [os.path.join(HERE, "v4i5", "rprofile_v4i5.R")]
_shims = os.path.join(INFRA, "verify_shims_v4i5_" + hashlib.sha256(b"".join(open(p, "rb").read() for p in _SRC)
                                                                     + code_check.SHIMS.encode()).hexdigest()[:12])
if not os.path.isfile(os.path.join(_shims, ".ready")):
    shutil.copytree(code_check.SHIMS, _shims, dirs_exist_ok=True)
    with open(os.path.join(_shims, "setwd_guard.R"), "a") as f:
        f.write("\n" + open(_SRC[0]).read())
    open(os.path.join(_shims, ".ready"), "w").write("ok\n")
code_check.SHIMS = _shims
_refresh = code_check._refresh_toolchain


def _refresh_toolchain():
    _refresh()
    for p in (_shims, RP.Z1LIB, RP.Z):
        if p not in code_check.RO:
            code_check.RO.append(p)


code_check._refresh_toolchain = _refresh_toolchain

Z7_DEBS = ["libbz2-dev", "liblzma-dev", "zlib1g-dev", "libffi-dev", "libssl-dev", "libxml2-dev", "libxslt1-dev",
           "libjpeg-dev", "libpng-dev", "libfreetype-dev", "libhdf5-dev", "libopenblas-dev", "gfortran", "pkg-config",
           "cmake"]


def z7_headers():
    miss = [d for d in Z7_DEBS if subprocess.run(["dpkg", "-s", d], capture_output=True).returncode != 0]
    if miss:
        r = subprocess.run(["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "-q",
                            "--no-install-recommends"] + miss, capture_output=True, text=True, timeout=3600)
        with open(RP.APTLOG, "a") as f:
            f.write("Z7 %s rc=%d\n%s\n" % (" ".join(miss), r.returncode, (r.stdout or "")[-1000:] + (r.stderr or "")[-300:]))
    return miss


R_HOME = subprocess.run([RP.RS.replace("Rscript", "R"), "RHOME"], capture_output=True, text=True).stdout.strip()
os.environ.setdefault("R_HOME", R_HOME)

_ir = pkg_install.install_r


def install_r(pkgs, timeout=1800):
    RP.binary_install([p for p in pkgs if not pkg_install._r_installed(p)], str(pkg_install.R_LIB))
    return _ir(pkgs, timeout)


pkg_install.install_r = install_r
_br = V3.X2.build_r


def build_r(date, pkgs):
    RP.binary_install(pkgs, os.path.join(V3.X2.X2, "r", date), date)
    lib, log = _br(date, pkgs)
    log["z5_binary_first"] = True
    return lib, log


V3.X2.build_r = build_r
CRANIDX = os.path.join(RP.Z, "cran_index.txt")
VECUSE = re.compile(r"character\.only\s*=\s*T|[ls]apply\s*\([^)]*\b(?:library|require|requireNamespace)\b|for\s*\([^)]*\)[^\n]*\n?[^\n]*\b(?:library|require)\s*\(|install\.packages\s*\(|p_load\s*\(|ipak\s*\(|install_if_missing|check_and_install", re.S)
VEC = re.compile(r"\bc\s*\(([^()]*)\)")
QNAME = re.compile(r"['\"]([A-Za-z][A-Za-z0-9.]{1,40})['\"]")


def cran_names():
    if not os.path.isfile(CRANIDX) or os.path.getsize(CRANIDX) < 1000:
        import urllib.request
        txt = urllib.request.urlopen(RP.PPM.replace("__linux__/trixie/", "") + "latest/src/contrib/PACKAGES", timeout=120).read().decode("utf8", "ignore")
        open(CRANIDX, "w").write("\n".join(re.findall(r"^Package:\s*(\S+)", txt, re.M)))
    return set(open(CRANIDX).read().split())



def _nocomment(txt):
    out = []
    for line in txt.splitlines():
        q = None
        for i, ch in enumerate(line):
            if q:
                if ch == q and line[i - 1] != "\\":
                    q = None
            elif ch in "'\"":
                q = ch
            elif ch == "#":
                line = line[:i]
                break
        out.append(line)
    return "\n".join(out)


_nfs = pkg_install.named_from_scripts


def named_from_scripts(root):
    r_pkgs, py_pkgs = _nfs(root)
    try:
        cran = None
        extra = set()
        for dp, _, files in os.walk(root):
            for fn in files:
                if not fn.lower().endswith((".r", ".rmd")):
                    continue
                txt = _nocomment(open(os.path.join(dp, fn), errors="ignore").read())
                if not VECUSE.search(txt):
                    continue
                cran = cran if cran is not None else cran_names()
                for v in VEC.findall(txt):
                    names = QNAME.findall(v)
                    hits = [n for n in names if n in cran]
                    if hits and len(hits) * 2 >= len(names):
                        extra.update(hits)
        new = sorted(extra - set(r_pkgs))
        if new:
            LOG5["z9_vector_packages"] = new
        r_pkgs = set(r_pkgs) | extra
    except Exception as e:
        LOG5["z9_error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
    return r_pkgs, py_pkgs


pkg_install.named_from_scripts = named_from_scripts

TORCH = {"torch", "torchvision", "torchaudio"}
CPU_IDX = "https://download.pytorch.org/whl/cpu"
_ipy = pkg_install.install_py


def install_py(pkgs, timeout=1200):
    t = sorted(p for p in pkgs if p in TORCH and not pkg_install._py_installed(p))
    if t:
        pkg_install.PY_LIB.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([pkg_install._py(), "-m", "pip", "install", "--disable-pip-version-check", "-q", "--target",
                            str(pkg_install.PY_LIB), "--index-url", CPU_IDX, "--extra-index-url", "https://pypi.org/simple"] + t,
                           capture_output=True, text=True, timeout=timeout)
        LOG5["z8_torch_cpu"] = {"pkgs": t, "rc": r.returncode, "tail": (r.stderr or "")[-200:] if r.returncode else ""}
    return _ipy(pkgs, timeout)


pkg_install.install_py = install_py
_bp = V3.X2.build_py


def build_py(date, pkgs):
    t = sorted({p for p in pkgs if p in TORCH})
    py, log = _bp(date, [p for p in pkgs if p not in TORCH])
    if py and t:
        env = dict(os.environ, UV_PYTHON_INSTALL_DIR=V3.X2.UVPY, UV_CACHE_DIR=os.path.join(V3.X2.X2, "uvcache"))
        base = ["uv", "pip", "install", "-q", "--python", py, "--index-url", CPU_IDX, "--extra-index-url", "https://pypi.org/simple",
                "--index-strategy", "unsafe-best-match"]
        r = subprocess.run(base + ["--exclude-newer", date + "T23:59:59Z"] + t, capture_output=True, text=True, env=env, timeout=1800)
        if r.returncode != 0:
            r = subprocess.run(base + t, capture_output=True, text=True, env=env, timeout=1800)
            log["z8_torch_no_date_cap"] = True
        log["z8_torch_cpu"] = {"pkgs": t, "rc": r.returncode, "tail": (r.stderr or "")[-200:] if r.returncode else ""}
        subprocess.run(["rm", "-rf", os.path.join(V3.X2.X2, "uvcache")])
    return py, log


V3.X2.build_py = build_py

_prep = pkg_install.prepare


def prepare(root, cmds=None):
    info = _prep(root, cmds)
    env = dict(info.get("env") or {})
    r_pkgs = list(info.get("r_pkgs") or [])
    if not r_pkgs:
        return info
    libs = [l for l in env.get("R_LIBS_USER", "").split(":") if l]
    base = os.path.join(os.environ.get("VERIFY_R_PREFIX", "/workspace/repro/renv"), "lib", "R", "library")
    date = os.path.basename(V3.X2S["rlib"]) if V3.X2S.get("rlib") else None
    still = [p for p in r_pkgs if not any(RP.has(l, p) for l in libs + [base, RP.Z1LIB])]
    try:
        if still:
            RP.resolve(still, root, libs, date)
        if any(RP.has(RP.Z1LIB, p) for p in r_pkgs) or os.listdir(RP.Z1LIB):
            env["R_LIBS_USER"] = ":".join(libs + [RP.Z1LIB])
        ro = list(info.get("ro") or []) + [RP.Z1LIB]
        ov = RP.repair(r_pkgs, env, ro)
        if ov:
            ro.append(ov)
        info["ro"] = ro
    except Exception as e:
        RP.LOG["error"] = "%s: %s" % (type(e).__name__, str(e)[:300])
    info["env"] = env
    return info


pkg_install.prepare = prepare

VOL = [re.compile(p) for p in (
    r"(?im)^[ \t]*%+[ \t]*latex table generated in R [\d.]+ by xtable [\d.\-]+ package[^\n]*",
    r"(?im)^[ \t]*%+[ \t]*Table created by stargazer v\.[\d.]+[^\n]*",
    r"(?im)^[ \t]*%+[ \t]*Date and time:[^\n]*",
    r"(?im)^[ \t]*%+[ \t]*(?:created|generated|produced) (?:by|with|using) (?:texreg|Hmisc|modelsummary|kableExtra|knitr|R)\b[^\n]*",
    r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?[ \t]+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?[ \t]+\d{1,2},?[ \t]+(?:\d{4}[ \t]*-?[ \t]*)?\d{1,2}:\d{2}(?::\d{2})?(?:[ \t]+[A-Z]{2,5})?(?:[ \t]+\d{4})?",
    r"\b\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?",
    r"\bR version \d+\.\d+\.\d+(?:[ \t]+\(\d{4}-\d{2}-\d{2}\))?",
    r"(?i)\bTime difference of [\d.]+ \w+",
    r"(?im)^[ \t]*user[ \t]+system[ \t]+elapsed[ \t]*\n[ \t]*[\d.]+[ \t]+[\d.]+[ \t]+[\d.]+[^\n]*",
    r"(?i)\b(?:completed|finished|done|elapsed|took|run ?time|runtime)\b[^\n\d]{0,20}[\d.]+[ \t]*(?:s|sec|secs|seconds|mins?|minutes|hours?)\b",
)]


RAW = []


class _Volatile:
    def __init__(self, base):
        self.base = base

    def sub(self, rep, s, *a, **kw):
        s = self.base.sub(rep, s, *a, **kw)
        raw = s
        for rx in VOL:
            s, k = rx.subn(" ", s)
            if k:
                LOG5["z11_removed"] = LOG5.get("z11_removed", 0) + k
        RAW.append((s, raw))
        del RAW[:-2]
        return s

    def __getattr__(self, k):
        return getattr(self.base, k)


code_check.PATHS = _Volatile(code_check.PATHS)
_cmp = code_check.compare


def compare(a, b, *x, **kw):
    c = _cmp(a, b, *x, **kw)
    ra, rb = (RAW[0][1], RAW[1][1]) if len(RAW) == 2 and RAW[0][0] == a and RAW[1][0] == b else (a, b)
    if (ra, rb) != (a, b) and a:
        c0 = _cmp(ra, rb, *x, **kw)
        LOG5["z11_raw_compared"] = LOG5.get("z11_raw_compared", 0) + c0["n_compared"]
        LOG5["z11_raw_mismatches"] = LOG5.get("z11_raw_mismatches", 0) + c0["n_mismatch"]
    return c


code_check.compare = compare
_run4 = code_check.run


def run(src, paper_txt, work, out):
    LOG5.clear()
    RP.LOG.clear()
    LOG5["z7_installed_now"] = z7_headers()
    _run4(src, paper_txt, work, out)
    cc = json.load(open(out))
    z = sorted({l.strip() for s in V4.V2.CAP.get("out", []) for l in s.splitlines() if l.strip().startswith("[v4i5-")})
    cc["infra_v4i5"] = dict(LOG5, rpkg=json.loads(json.dumps(RP.LOG, default=str)), z_events=z[:200])
    json.dump(cc, open(out, "w"), indent=1)


code_check.run = run

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
