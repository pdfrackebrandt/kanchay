"""code-v4infra5 R package layer (classes from held-out failure categories, validated on dev and synthetic fixtures).
Z5 binary packages: missing CRAN packages are installed first as Linux binaries for this box's OS from Posit Package
   Manager (current: __linux__/trixie/latest; deposit-date library: __linux__/trixie/<date>), the request identifying
   the R platform as x86_64-pc-linux-gnu so binaries are served to the conda R build. Source builds stay as fallback.
Z1 packages not on CRAN: (a) newest CRAN Archive tarball (at or before the deposit date when one is known), (b) GitHub
   owner/repo named in the package's own files (install_github calls incl. vectors, github.com/owner/repo links whose
   repo name is the package name), (c) R-universe exact package match (universe of the maintainer preferred). Builds
   run in a bwrap sandbox with network but without /workspace or keys; what was installed and from where is logged.
Z6 system libraries: when a package fails to load because a shared library is missing, the Debian packages Posit
   Package Manager lists for it (sysreqs API) are apt-installed on the box, then loading is retried.
Z2 library consistency: when a package fails to load because an already-loaded dependency is too old (mixed per-date and
   current libraries), the newest binary of that dependency goes into a per-run overlay library placed first.
Every load check runs in the offline run sandbox."""
import fcntl, glob, hashlib, json, os, re, shutil, subprocess, urllib.request
import pkg_install, sandbox, code_check

INFRA = "/workspace/repro/infra_v4i"
Z = os.path.join(INFRA, "z5")
Z1LIB = os.path.join(Z, "z1lib")
os.makedirs(Z1LIB, exist_ok=True)
APTLOG = "/workspace/repro/apt_infra_v4i5.log"
RS = os.path.join(os.environ.get("VERIFY_R_PREFIX", "/workspace/repro/renv"), "bin", "Rscript")
PPM = "https://packagemanager.posit.co/cran/__linux__/trixie/"
UA = ('options(HTTPUserAgent=sprintf("R/%s R (%s)", getRversion(), paste(getRversion(), "x86_64-pc-linux-gnu", '
      '"x86_64", "linux-gnu"))); ')
LOG = {}
OK_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9.]*$")


def _rvec(names):
    return "c(%s)" % ",".join('"%s"' % n for n in names)


def _env(lib):
    e = pkg_install._install_env()
    e["R_LIBS_USER"] = lib
    return e


def has(lib, p):
    return os.path.isfile(os.path.join(lib, p, "DESCRIPTION"))


def binary_install(names, lib, date="latest", timeout=1800):
    names = [n for n in sorted(set(names)) if OK_NAME.match(n) and not has(lib, n)]
    if not names:
        return []
    os.makedirs(lib, exist_ok=True)
    expr = UA + 'options(Ncpus=4); install.packages(%s, lib="%s", repos="%s%s", dependencies=c("Depends","Imports","LinkingTo"), quiet=TRUE)' % (
        _rvec(names), lib, PPM, date)
    try:
        subprocess.run([RS, "-e", expr], capture_output=True, text=True, timeout=timeout, env=_env(lib))
    except subprocess.TimeoutExpired:
        pass
    got = [n for n in names if has(lib, n)]
    LOG.setdefault("z5_binary", {}).setdefault(date, []).extend(got)
    return got


def _net_wrap(expr, lib, extra_libs):
    tmp = os.path.join(Z, "netbuild_%d" % os.getpid())
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    env = {"R_LIBS_USER": ":".join([lib] + [l for l in extra_libs if l]), "MAKEFLAGS": "-j2",
           "R_MAKEVARS_USER": os.path.join(INFRA, "Makevars_v4i2"), "PATH": os.path.dirname(RS) + ":/usr/bin:/bin"}
    ro = list(code_check.RO) + [l for l in extra_libs if l and os.path.isdir(l)] + ["/etc/ssl", "/etc/resolv.conf"]
    w = sandbox.wrap([RS, "-e", expr], tmp, ro, 3600, extra=env)
    i = w.index("--unshare-all")
    w = w[:i + 1] + ["--share-net"] + w[i + 1:]
    j = w.index("--bind")
    w = w[:j] + ["--bind", lib, lib] + w[j:]
    return w, tmp


def _net_r(expr, lib, extra_libs, timeout=3600):
    w, tmp = _net_wrap(expr, lib, extra_libs)
    try:
        p = subprocess.run(w, capture_output=True, text=True, timeout=timeout)
        tail = ((p.stderr or "") + (p.stdout or ""))[-300:]
    except subprocess.TimeoutExpired:
        tail = "timeout"
    shutil.rmtree(tmp, ignore_errors=True)
    return tail


GHVEC = re.compile(r"install_github\s*\((.*?)\)", re.S)
GHREF = re.compile(r"['\"]([\w.-]+/[\w.-]+?)(?:@[\w./-]+)?['\"]")
GHURL = re.compile(r"github\.com/([\w.-]+)/([\w.-]+)", re.I)


def github_refs(root):
    refs = {}
    for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
        if not os.path.isfile(f) or not re.search(r"\.(r|rmd|md|txt|R)$|README|DESCRIPTION", os.path.basename(f), re.I):
            continue
        try:
            txt = open(f, errors="ignore").read()
        except OSError:
            continue
        for m in GHVEC.finditer(txt):
            for r in GHREF.findall(m.group(1)):
                refs.setdefault(r.split("/")[1].lower(), r)
        for o, r in GHURL.findall(txt):
            r = re.sub(r"\.git$", "", r)
            refs.setdefault(r.lower(), o + "/" + r)
    return refs


def archive_url(pkg, date=None):
    try:
        html = urllib.request.urlopen("https://cran.r-project.org/src/contrib/Archive/%s/" % pkg, timeout=60).read().decode()
    except Exception:
        return None
    rows = re.findall(r'href="(%s_([\d.\-]+)\.tar\.gz)".*?(\d{4}-\d{2}-\d{2})' % re.escape(pkg), html)
    if date:
        rows = [r for r in rows if r[2] <= date] or rows
    if not rows:
        return None
    def key(r):
        return [int(x) for x in re.split(r"[.\-]", r[1]) if x.isdigit()]
    best = max(rows, key=key)
    return "https://cran.r-project.org/src/contrib/Archive/%s/%s" % (pkg, best[0])


def universe(pkg):
    try:
        d = json.loads(urllib.request.urlopen("https://r-universe.dev/api/search?q=package:%s&limit=20" % pkg, timeout=60).read())
    except Exception:
        return None
    c = [r for r in d.get("results", []) if r.get("Package") == pkg]
    if not c:
        return None
    own = [r for r in c if r.get("_user") and r.get("_user") == (r.get("maintainer") or {}).get("login")]
    return (own or sorted(c, key=lambda r: -float(r.get("_score") or 0)))[0].get("_user")


def resolve(missing, root, base_libs, date=None):
    """Z1: install packages that CRAN does not serve; returns {pkg: source} for those now installed."""
    out = {}
    missing = [m for m in sorted(set(missing)) if OK_NAME.match(m) and not has(Z1LIB, m)]
    if not missing:
        return out
    binary_install(["remotes"], str(pkg_install.R_LIB))
    refs = github_refs(root)
    libs = [str(pkg_install.R_LIB)] + list(base_libs)
    rep = 'options(repos=c(CRAN="%slatest")); ' % PPM
    for p in missing:
        tried = []
        u = archive_url(p, date)
        if u:
            tried.append(("cran-archive", u, _net_r(UA + rep + 'remotes::install_url("%s", lib="%s", upgrade="never", dependencies=NA, quiet=TRUE)' % (u, Z1LIB), Z1LIB, libs)))
        r = refs.get(p.lower())
        if r and not has(Z1LIB, p):
            tried.append(("github", r, _net_r(UA + rep + 'remotes::install_github("%s", lib="%s", upgrade="never", dependencies=NA, quiet=TRUE)' % (r, Z1LIB), Z1LIB, libs)))
        if not has(Z1LIB, p):
            u = universe(p)
            if u:
                tried.append(("r-universe", u, _net_r(UA + 'install.packages("%s", lib="%s", repos=c("https://%s.r-universe.dev", "%slatest"), dependencies=NA, quiet=TRUE)' % (p, Z1LIB, u, PPM), Z1LIB, libs)))
        ok = has(Z1LIB, p)
        if ok:
            out[p] = tried[-1][0] + ":" + tried[-1][1]
        LOG.setdefault("z1", {})[p] = {"installed": ok, "source": tried[-1][0] if ok else None,
                                       "version_departure": bool(ok and tried[-1][0] != "cran-archive"),
                                       "tried": [[a, b] if ok else [a, b, c[-200:]] for a, b, c in tried]}
    return out


LOADCHECK = ('ps <- %s; for (p in ps) { m <- tryCatch({ suppressPackageStartupMessages(loadNamespace(p)); "OK" }, '
             'error=function(e) conditionMessage(e)); cat("@@", p, "\\t", gsub("[\\r\\n]+", " ", m), "\\n", sep="") }')


def load_check(pkgs, env, ro):
    pkgs = [p for p in sorted(set(pkgs)) if OK_NAME.match(p)]
    if not pkgs:
        return {}
    tmp = os.path.join(Z, "lc_%d" % os.getpid())
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    res = {}
    for i in range(0, len(pkgs), 1):
        w = sandbox.wrap([RS, "--vanilla", "-e", LOADCHECK % _rvec(pkgs[i:i + 1])], tmp, list(code_check.RO) + list(ro), 300,
                         extra={"R_LIBS_USER": env.get("R_LIBS_USER", "")})
        try:
            out = subprocess.run(w, capture_output=True, text=True, timeout=400).stdout
        except subprocess.TimeoutExpired:
            out = ""
        for line in out.splitlines():
            if line.startswith("@@") and "\t" in line:
                p, m = line[2:].split("\t", 1)
                res[p] = m.strip()
    shutil.rmtree(tmp, ignore_errors=True)
    return res


SOFAIL = re.compile(r"/([A-Za-z][\w.]*)/libs/[^ ]*\.so'?:?\s*(lib[\w+.\-]*\.so[\w.]*)")
VERCONF = re.compile(r"namespace .([A-Za-z][\w.]*). [\d.\-]+ is (?:already|being) loaded, but [>=<]+ ([\d.\-]+) is required")
NOPKG = re.compile(r"there is no package called .([A-Za-z][\w.]*).")


def apt_sysreqs(pkg):
    try:
        u = "https://packagemanager.posit.co/__api__/repos/cran/sysreqs?all=false&pkgname=%s&distribution=debian&release=13" % pkg
        d = json.loads(urllib.request.urlopen(u, timeout=60).read())
    except Exception as e:
        return {"error": str(e)[:100]}
    debs = sorted({x for r in d.get("requirements", []) for x in (r.get("requirements") or {}).get("packages", [])})
    debs = [x for x in debs if re.match(r"^[a-z0-9][a-z0-9+.\-]+$", x)]
    if not debs:
        return {"debs": []}
    with open(APTLOG + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        r = subprocess.run(["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "-q",
                            "--no-install-recommends"] + debs, capture_output=True, text=True, timeout=1800)
        with open(APTLOG, "a") as f:
            f.write("%s %s rc=%d\n%s\n" % (pkg, " ".join(debs), r.returncode, (r.stdout or "")[-1500:] + (r.stderr or "")[-500:]))
        if "rJava" == pkg or "default-jdk" in debs:
            subprocess.run([os.path.join(os.path.dirname(RS), "R"), "CMD", "javareconf"], capture_output=True, text=True, timeout=600)
    return {"debs": debs, "rc": r.returncode}


def repair(pkgs, env, ro, rounds=5):
    """Z6/Z2 (+ missing dependency): load-check every package the scripts name; repair; return overlay lib or None."""
    overlay = None
    hist = []
    for _ in range(rounds):
        res = load_check(pkgs, env, ro)
        bad = {p: m for p, m in res.items() if m != "OK"}
        hist.append({"bad": {p: m[:200] for p, m in bad.items()}})
        if not bad:
            break
        acted = False
        for p, m in bad.items():
            so = SOFAIL.search(m)
            vc = VERCONF.search(m)
            np_ = NOPKG.search(m)
            if so:
                LOG.setdefault("z6_sysreqs", {})[so.group(1)] = apt_sysreqs(so.group(1)) | {"missing_so": so.group(2)}
                acted = True
            elif vc:
                key = hashlib.sha256(env.get("R_LIBS_USER", "").encode()).hexdigest()[:12]
                overlay = overlay or os.path.join(Z, "overlay", key)
                got = binary_install([vc.group(1)], overlay)
                LOG.setdefault("z2_overlay", {})[vc.group(1)] = {"needed": vc.group(2), "installed": has(overlay, vc.group(1))}
                if got and overlay not in env.get("R_LIBS_USER", "").split(":"):
                    env["R_LIBS_USER"] = overlay + ":" + env.get("R_LIBS_USER", "")
                    ro = list(ro) + [overlay]
                acted = acted or bool(got) or has(overlay, vc.group(1))
            elif np_ and np_.group(1) != p:
                got = binary_install([np_.group(1)], str(pkg_install.R_LIB))
                acted = acted or bool(got)
        if not acted:
            break
    LOG["load_check"] = hist
    return overlay
