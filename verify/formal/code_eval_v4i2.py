"""code-v4infra2: code-v4infra plus a second, separately disclosed round of generic fixes and the paper-target lever.
Chosen from error classes (never from comparing outputs); see PROTOCOL.md addendum code-v4infra2.
  C1 C++ toolchain (g++, build-essential) on the box, for torch.compile and other compiled extensions.
  C2 C++ standard clash: R code that asks for C++11 (Rcpp plugin cpp11) is compiled as gnu++14 (a superset), via a
     user Makevars (newer RcppArmadillo needs C++14: "deduced return type only available with -std=c++14").
  C3 R packages a script installs with remotes/devtools::install_github("owner/repo[@ref]") or
     remotes::install_version("pkg", "ver") are pre-installed at that ref/version, built inside a bwrap sandbox that has
     network but sees only the toolchain and a target library (never /work or keys); the resolved commit is recorded.
  C3b R profile: those runtime install calls become no-ops when the package is installed.
  P  paper-target lever: when the manifest has no paper text, a blind open-access copy found by v4i2/paper_fetch.py
     before any run is used; paper targets (decimals with >= 3 significant digits on table-like lines) are frozen
     before the run (v4i2/targets.py); after the run, every decimal in new or modified text outputs plus full run
     stdout/stderr is matched against them (decoy chance control). Pre-registered rule: targets >= 20, coverage >= 0.5,
     binomial p < 1e-6, no failed run, and no shipped outputs compared -> evidence.paper_target_pass = true. The automated
     outcome label is NOT changed (EG condition): a pass only nominates the package for the blind hand check, and only a
     hand-confirmed match of the paper's main estimates counts as a full replication. Regenerated tokens are saved (OUT/<id>.regen_tokens.json) for controls.
Usage: code_eval_v4i2.py run MANIFEST.json OUT_DIR [record_id ...]"""
import glob, hashlib, json, os, re, shutil, subprocess as _sp, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "v4i2"))
import code_eval_v4i as V  # noqa: E402
import code_eval, code_check, pkg_install, sandbox  # noqa: E402
import targets as T  # noqa: E402

code_eval.VERSION = "code-v4infra2"
INFRA = V.INFRA
GHLIB = os.path.join(INFRA, "ghlib")
MAKEVARS = os.path.join(INFRA, "Makevars_v4i2")
PAPERS = os.environ.get("V4I2_PAPERS", "/work/lean_eval/code/papers_v4i2")
TARGETS = os.environ.get("V4I2_TARGETS", os.path.join(HERE, "v4i2", "TARGETS_FROZEN.json"))
os.makedirs(GHLIB, exist_ok=True)
open(MAKEVARS, "w").write("CXX11STD = -std=gnu++14\n")

# shims: v4i shims + C3b profile appended to setwd_guard.R
_shims = os.path.join(INFRA, "verify_shims_v4i2")
if not os.path.isfile(os.path.join(_shims, ".ready")):
    shutil.copytree(code_check.SHIMS, _shims, dirs_exist_ok=True)
    with open(os.path.join(_shims, "setwd_guard.R"), "a") as f:
        f.write("\n" + open(os.path.join(HERE, "v4i2", "rprofile_v4i2.R")).read())
    open(os.path.join(_shims, ".ready"), "w").write("ok\n")
code_check.SHIMS = _shims

_refresh = code_check._refresh_toolchain


def _refresh_toolchain():
    _refresh()
    for p in (GHLIB, _shims, INFRA):
        if os.path.isdir(p) and p not in code_check.RO:
            code_check.RO.append(p)


code_check._refresh_toolchain = _refresh_toolchain

# C3 detection
GH = re.compile(r"(?:remotes|devtools)?:{0,3}install_github\s*\(\s*(?:repo\s*=\s*)?['\"]([\w.-]+/[\w.-]+)(?:@([\w./-]+))?['\"]")
IV = re.compile(r"install_version\s*\(\s*(?:package\s*=\s*)?['\"]([A-Za-z][\w.]*)['\"]\s*,\s*(?:version\s*=\s*)?['\"]([\w.-]+)['\"]")


def remote_installs(root):
    gh, iv = {}, {}
    for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
        if not f.lower().endswith((".r", ".rmd")):
            continue
        try:
            txt = open(f, errors="ignore").read()
        except OSError:
            continue
        for m in GH.finditer(txt):
            gh[m.group(1)] = m.group(2) or ""
        for m in IV.finditer(txt):
            iv[m.group(1)] = m.group(2)
    return gh, iv


def net_wrap(cmd, work, ro):
    w = sandbox.wrap(cmd, work, ro, 3600, extra={"R_LIBS_USER": GHLIB + ":" + str(pkg_install.R_LIB), "MAKEFLAGS": "-j2",
                                                  "R_MAKEVARS_USER": MAKEVARS})
    i = w.index("--unshare-all")
    return w[:i + 1] + ["--share-net"] + w[i + 1:]


def install_remotes(gh, iv):
    log = {"github": {}, "version": {}}
    rs = os.path.join(V.R_PREFIX, "bin", "Rscript")
    ro = [V.R_PREFIX, str(pkg_install.R_LIB), V.BIN, "/etc/ssl", "/etc/resolv.conf"]
    jobs = [("github", r, ref, 'remotes::install_github("%s%s", lib="%s", upgrade="never", dependencies=NA, quiet=TRUE)' % (r, "@" + ref if ref else "", GHLIB)) for r, ref in gh.items()]
    jobs += [("version", p, v, 'remotes::install_version("%s", version="%s", lib="%s", upgrade="never", dependencies=NA, repos="https://cloud.r-project.org", quiet=TRUE)' % (p, v, GHLIB)) for p, v in iv.items()]
    for kind, name, ref, expr in jobs:
        pkg = name.split("/")[-1]
        desc = os.path.join(GHLIB, pkg, "DESCRIPTION")
        if not os.path.isfile(desc):
            tmp = os.path.join(INFRA, "netbuild"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
            # target library must be writable: bind it explicitly
            cmd = net_wrap([rs, "-e", expr], tmp, ro)
            j = cmd.index("--bind")
            cmd = cmd[:j] + ["--bind", GHLIB, GHLIB] + cmd[j:]
            try:
                p = _sp.run(cmd, capture_output=True, text=True, timeout=3600)
                tail = ((p.stderr or "") + (p.stdout or ""))[-300:]
            except _sp.TimeoutExpired:
                tail = "timeout"
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            tail = "cached"
        sha = ""
        if os.path.isfile(desc):
            dtxt = open(desc).read()
            m = re.search(r"^RemoteSha:\s*(\S+)", dtxt, re.M) or re.search(r"^Version:\s*(\S+)", dtxt, re.M)
            sha = m.group(1) if m else ""
        log[kind][name] = {"ref": ref, "installed": os.path.isfile(desc), "resolved": sha, "tail": "" if os.path.isfile(desc) else tail}
    return log


# P: paper text and targets
FROZEN = json.load(open(TARGETS)) if os.path.exists(TARGETS) else {}


def rec_id(src):
    m = re.search(r"/(\d+)/pkg(?:/|$)", src)
    return m.group(1) if m else None


CAP = {}
_prepare = pkg_install.prepare
LOG2 = {}


def prepare(root, cmds=None):
    info = _prepare(root, cmds)
    env = dict(info.get("env") or {})
    gh, iv = remote_installs(root)
    if gh or iv:
        LOG2["remote_installs"] = install_remotes(gh, iv)
    env["R_LIBS_USER"] = GHLIB + (":" + env["R_LIBS_USER"] if env.get("R_LIBS_USER") else "")
    env["R_MAKEVARS_USER"] = MAKEVARS
    info["env"] = env
    info["ro"] = list(info.get("ro") or []) + [GHLIB, INFRA]
    return info


pkg_install.prepare = prepare


class _Proxy:
    """subprocess stand-in for code_check: records full output of sandboxed runs for the paper-target match."""
    def __getattr__(self, k):
        return getattr(_sp, k)

    def run(self, *a, **kw):
        p = _sp.run(*a, **kw)
        try:
            if a and isinstance(a[0], list) and a[0] and a[0][0] == "prlimit":
                CAP.setdefault("out", []).append((p.stdout or "") + "\n" + (p.stderr or ""))
        except Exception:
            pass
        return p


code_check.subprocess = _Proxy()
TEXT_EXT = (".txt", ".csv", ".tex", ".md", ".json", ".log", ".out", ".html", ".ipynb", ".tsv", ".dat", ".rout", ".lst")
_run = code_check.run


def regen_tokens(work, t0):
    toks = []
    for base in (work, work + "_executed"):
        for f in glob.glob(os.path.join(base, "**", "*"), recursive=True):
            try:
                if os.path.isfile(f) and f.lower().endswith(TEXT_EXT) and os.path.getmtime(f) >= t0 and os.path.getsize(f) < 5_000_000:
                    toks += T.decimals(code_check.PATHS.sub(" ", open(f, errors="ignore").read()))
            except OSError:
                continue
    for s in CAP.get("out", []):
        toks += T.decimals(code_check.PATHS.sub(" ", s))
    return toks


def run(src, paper_txt, work, out):
    rid = rec_id(src)
    psrc = "manifest" if paper_txt else ""
    if not paper_txt and rid:
        for b in ("b1", "b2", "dev", "dev3", "b3"):
            p = os.path.join(PAPERS, b, rid, "paper.txt")
            if os.path.isfile(p):
                paper_txt, psrc = p, "paper_fetch:" + b
                break
    CAP.clear(); LOG2.clear()
    t0 = time.time() - 1
    _run(src, paper_txt, work, out)
    cc = json.load(open(out))
    tg = FROZEN.get(rid) if rid else None
    pt = {"paper_source": psrc or None, "targets": len(tg["targets"]) if tg else 0}
    if tg:
        toks = regen_tokens(work, t0)
        pt.update(T.match(tg["targets"], toks, seed=rid))
        json.dump(sorted(set(toks))[:300000], open(out.replace(".code_check.json", ".regen_tokens.json"), "w"))
    cc["paper_target"] = pt
    cc["infra_v4i2"] = LOG2.copy()
    json.dump(cc, open(out, "w"), indent=1)


code_check.run = run
_outcome = code_eval.outcome


def outcome(cc):
    o, why, ev = _outcome(cc)
    pt = cc.get("paper_target") or {}
    ev["paper_target"] = {k: pt.get(k) for k in ("paper_source", "targets", "found", "coverage", "chance_rate", "p_value")}
    failed = [r for r in cc.get("runs") or [] if r.get("rc") != 0 or r.get("error_cells", 0) > 0]
    ev["paper_target_pass"] = bool(o == "partial" and not cc.get("numbers_compared") and not failed and (pt.get("targets") or 0) >= 20
                                   and (pt.get("coverage") or 0) >= 0.5 and (pt.get("p_value") if pt.get("p_value") is not None else 1) < 1e-6)
    return o, why, ev


code_eval.outcome = outcome

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
