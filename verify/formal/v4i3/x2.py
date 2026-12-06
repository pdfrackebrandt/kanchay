"""code-v4infra3 X2: package-library versions as of the deposit date, for packages that pin no versions.
Python: uv venv with the newest CPython minor released before the deposit date (uv-managed, conda-free, under INFRA)
and the scripts' imported packages resolved with --exclude-newer <deposit date>. R: the scripts' packages (with deps)
installed from the Posit Package Manager CRAN snapshot at the deposit date into a per-date library that is put first
on R_LIBS_USER (packages that fail to build fall back to the current library). Network only here, never in the run
sandbox. Trigger (fixed before dev): default v4i3 run has a failing script and the package is unpinned."""
import glob, hashlib, json, os, re, subprocess, urllib.request
import pkg_install

INFRA = "/work/repro/infra_v4i"
X2 = os.path.join(INFRA, "x2")
os.makedirs(X2, exist_ok=True)
UVPY = os.path.join(X2, "uvpython")
PIP_NAME = {"sklearn": "scikit-learn", "cv2": "opencv-python", "PIL": "pillow", "yaml": "pyyaml", "bs4": "beautifulsoup4",
            "skimage": "scikit-image", "Bio": "biopython", "dateutil": "python-dateutil", "statsmodels": "statsmodels"}
PY_GA = [("2020-10-05", "3.9"), ("2021-10-04", "3.10"), ("2022-10-24", "3.11"), ("2023-10-02", "3.12"),
         ("2024-10-07", "3.13"), ("2025-10-07", "3.14")]


def deposit_date(rid):
    cache = os.path.join(X2, "dates.json")
    d = json.load(open(cache)) if os.path.exists(cache) else {}
    if str(rid) not in d:
        m = json.loads(urllib.request.urlopen("https://zenodo.org/api/records/%s" % rid, timeout=60).read())
        d[str(rid)] = m["metadata"].get("publication_date") or m.get("created", "")[:10]
        json.dump(d, open(cache, "w"))
    return d[str(rid)]


def pinned(root):
    if glob.glob(os.path.join(root, "**", "renv.lock"), recursive=True):
        return "renv.lock"
    for f in glob.glob(os.path.join(root, "**", "*requirements*.txt"), recursive=True) + \
             glob.glob(os.path.join(root, "**", "environment*.y*ml"), recursive=True) + \
             glob.glob(os.path.join(root, "**", "poetry.lock"), recursive=True) + glob.glob(os.path.join(root, "**", "Pipfile.lock"), recursive=True):
        if re.search(r"[=<>]=\s*\d", open(f, errors="ignore").read()):
            return os.path.basename(f)
    for f in glob.glob(os.path.join(root, "**", "*.[Rr]"), recursive=True):
        if re.search(r"install_version\s*\(", open(f, errors="ignore").read()):
            return "install_version"
    return ""


def pyver(date):
    v = "3.9"
    for d, x in PY_GA:
        if date >= d:
            v = x
    return v


def build_py(date, pkgs):
    names = sorted({PIP_NAME.get(p, p) for p in pkgs})
    key = hashlib.sha256(("%s|%s" % (date, ",".join(names))).encode()).hexdigest()[:12]
    venv = os.path.join(X2, "py", key)
    log = {"date": date, "python": pyver(date), "venv": venv, "installed": [], "failed": []}
    py = os.path.join(venv, "bin", "python")
    env = dict(os.environ, UV_PYTHON_INSTALL_DIR=UVPY, UV_CACHE_DIR=os.path.join(X2, "uvcache"))
    if not os.path.exists(py):
        r = subprocess.run(["uv", "venv", "-q", "--python", log["python"], "--python-preference", "only-managed", venv],
                           capture_output=True, text=True, env=env, timeout=900)
        if r.returncode != 0:
            log["failed"].append({"venv": r.stderr[-300:]})
            return None, log
    base = ["pip", "setuptools<70", "wheel"]
    for n in base + names:
        r = subprocess.run(["uv", "pip", "install", "-q", "--python", py, "--exclude-newer", date + "T23:59:59Z", n],
                           capture_output=True, text=True, env=env, timeout=1800)
        (log["installed"] if r.returncode == 0 else log["failed"]).append(n if r.returncode == 0 else {"package": n, "tail": r.stderr[-200:]})
    fr = subprocess.run(["uv", "pip", "freeze", "--python", py], capture_output=True, text=True, env=env)
    log["freeze"] = fr.stdout.split()
    subprocess.run(["rm", "-rf", os.path.join(X2, "uvcache")])
    return py, log


def build_r(date, pkgs):
    lib = os.path.join(X2, "r", date)
    os.makedirs(lib, exist_ok=True)
    log = {"date": date, "lib": lib, "repo": "https://packagemanager.posit.co/cran/" + date}
    rs = os.path.join(os.environ.get("VERIFY_R_PREFIX", "/work/repro/renv"), "bin", "Rscript")
    need = [p for p in sorted(pkgs) if not os.path.isfile(os.path.join(lib, p, "DESCRIPTION"))]
    if need:
        expr = ('options(Ncpus=2); install.packages(c(%s), lib="%s", repos="%s", dependencies=c("Depends","Imports","LinkingTo"), quiet=TRUE)'
                % (",".join('"%s"' % p for p in need), lib, log["repo"]))
        env = dict(os.environ, PATH=os.path.dirname(rs) + ":" + os.environ.get("PATH", ""), R_LIBS_USER=lib, MAKEFLAGS="-j2", R_MAKEVARS_USER=os.path.join(INFRA, "Makevars_v4i2"))
        try:
            r = subprocess.run([rs, "-e", expr], capture_output=True, text=True, env=env, timeout=5400)
            log["tail"] = (r.stderr or "")[-400:]
        except subprocess.TimeoutExpired:
            log["tail"] = "timeout"
    log["installed"] = sorted(os.path.basename(os.path.dirname(f)) for f in glob.glob(os.path.join(lib, "*", "DESCRIPTION")))
    log["missing"] = [p for p in pkgs if p not in log["installed"]]
    return lib, log
