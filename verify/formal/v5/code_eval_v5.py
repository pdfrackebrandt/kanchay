"""Kanchay v5 runner: code-v4infra5b (frozen 64c30e37095c, imported unchanged) plus the Component B repair overlay.
Without V5_OVERLAY this is exactly v4i5b (the deterministic arm). With V5_OVERLAY = JSON {"id", "actions": [...]} of actions
validated by repair_v5.py, they are applied and logged under code_check.json["repair_v5"]:
  install_r / install_py   into a per-package overlay library (R installs in the v4i5 network install sandbox)
  apt                      only if apt-cache knows the name; every installer command and rc logged
  mkdir                    relative directory created in the staged copy
  run_plan                 replaces the planned commands by the listed scripts (must exist in the staged copy) in that order,
                           with cwd and README-stated args; commands built by the same entry._cmd_for as the default plan
  prelude_assign           R variable = absolute staged path; written to a PER-RUN copy of the shim directory (R profile),
                           the shared shim directory is never modified
No package source file is edited. Usage: python3 code_eval_v5.py run MANIFEST OUTDIR [ids...]"""
import json, os, shlex, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import code_eval_v4i5b as B  # noqa: E402  (applies all v4i5b patches)
import code_eval, code_check, pkg_install, entry  # noqa: E402

RP = B.RP
OVR = os.environ.get("V5_OVERLAY")
LOG = {"applied": [], "not_applied": [], "installers": []}
ACTS = json.load(open(OVR)) if OVR else None
SHARED_SHIMS = code_check.SHIMS
if ACTS:
    code_eval.VERSION = "code-v5-repair"
    BASE = os.path.join("/workspace/repro/infra_v5/overlay", str(ACTS["id"]))
    RLIB, PYLIB = os.path.join(BASE, "r"), os.path.join(BASE, "py")
    os.makedirs(RLIB, exist_ok=True); os.makedirs(PYLIB, exist_ok=True)


CUR = {"a": None}


def _log(kind, cmd, rc, tail=""):
    LOG["installers"].append({"kind": kind, "cmd": cmd, "rc": rc, "tail": (tail or "")[-300:], "action": CUR["a"]})


def install_all():
    view = ACTS.get("view")
    for a in ACTS["actions"]:
        t = a["type"]
        CUR["a"] = a
        if t in ("install_local_r", "install_local_py"):  # G1: package shipped inside the deposit
            src = _find(view, a["path"]) if view else None
            if not src:
                _log(t, "missing " + a["path"], 1, "path not found in package view"); continue
            if t == "install_local_r":
                expr = 'install.packages("%s", lib="%s", repos=NULL, type="source")' % (src, RLIB)
                before = set(os.listdir(RLIB))
                tail = RP._net_r(expr, RLIB, [str(pkg_install.R_LIB), view])
                _log(t, expr, 0 if (set(os.listdir(RLIB)) - before or "* DONE (" in (tail or "")) else 1, tail)
            else:
                cmd = ["uv", "pip", "install", "-q", "--python", pkg_install._py(), "--target", PYLIB, src]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800); _log(t, " ".join(cmd), r.returncode, r.stderr)
            continue
        if t == "install_r":
            if RP.has(RLIB, a["name"]):
                continue
            repo = a["repo"]
            if repo == "github":
                expr = 'remotes::install_github("%s", lib="%s", upgrade="never", dependencies=TRUE)' % (a["ref"], RLIB)
            elif repo == "archive":
                expr = 'install.packages("%s", lib="%s", repos=NULL, type="source")' % (RP.archive_url(a["name"]) or "", RLIB)
            else:
                rep = {"cran": RP.PPM + "latest", "r-universe": "https://%s.r-universe.dev" % a["name"].lower(),
                       "inla": "https://inla.r-inla-download.org/R/stable"}[repo]
                expr = RP.UA + 'install.packages("%s", lib="%s", repos=c("%s", "%slatest"), dependencies=c("Depends","Imports","LinkingTo"))' % (a["name"], RLIB, rep, RP.PPM)
            tail = RP._net_r(expr, RLIB, [str(pkg_install.R_LIB)])
            _log("install_r", expr, 0 if RP.has(RLIB, a["name"]) else 1, tail)
        elif t == "install_py":
            c = ["uv", "pip", "install", "-q", "--python", pkg_install._py(), "--target", PYLIB, "--torch-backend", "cpu", a["spec"]]
            r = subprocess.run(c, capture_output=True, text=True, timeout=1800); _log("install_py", " ".join(c), r.returncode, r.stderr)
        elif t == "apt":
            chk = subprocess.run(["apt-cache", "show", a["name"]], capture_output=True, text=True)
            if chk.returncode != 0:
                _log("apt", "apt-cache show " + a["name"], chk.returncode, "not a Debian package; skipped"); continue
            r = B._apt(["install", "-y", "-q", "--no-install-recommends", a["name"]]); _log("apt", "apt-get install " + a["name"], r.returncode, r.stderr)


_prep = pkg_install.prepare


def prepare(root, cmds=None):
    info = _prep(root, cmds)
    if not ACTS:
        return info
    env = dict(info.get("env") or {})
    env["R_LIBS_USER"] = RLIB + (":" + env["R_LIBS_USER"] if env.get("R_LIBS_USER") else "")
    env["PYTHONPATH"] = PYLIB + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    info["env"] = env
    info["ro"] = list(info.get("ro") or []) + [RLIB, PYLIB]
    return info


pkg_install.prepare = prepare


def _find(root, rel):
    p = os.path.normpath(os.path.join(root, rel))
    if os.path.exists(p) and p.startswith(os.path.abspath(root)):
        return p
    rel = os.path.normpath(rel)
    for d, ds, fs in os.walk(root):
        for n in fs + ds:
            q = os.path.join(d, n)
            if q.endswith(os.sep + rel):
                return q
    return None


STATE = {"root": None}
_stage = code_check.stage


def stage(src, work):
    root = _stage(src, work)
    STATE["root"] = root
    if ACTS:
        pre = []
        for a in ACTS["actions"]:
            if a["type"] == "mkdir":
                os.makedirs(os.path.join(root, os.path.normpath(a["path"])), exist_ok=True); LOG["applied"].append(a)
            elif a["type"] == "prelude_assign":
                p = _find(root, a["path"])
                if p:
                    pre.append('%s <- "%s"' % (a["name"], p.replace("\\", "/").replace('"', ""))); LOG["applied"].append(a)
                else:
                    LOG["not_applied"].append(dict(a, why="path not found in staged copy"))
        if pre:
            mine = os.path.join(BASE, "shims_%d" % os.getpid())
            shutil.rmtree(mine, ignore_errors=True)
            shutil.copytree(SHARED_SHIMS, mine)
            with open(os.path.join(mine, "setwd_guard.R"), "a") as f:
                f.write("\n# v5 prelude_assign (per-run copy)\n" + "\n".join(pre) + "\n")
            code_check.SHIMS = mine
        else:
            code_check.SHIMS = SHARED_SHIMS
    return root


code_check.stage = stage
_plan = entry.plan


def plan(root):
    kind, cmds, meta = _plan(root)
    rp = [a for a in (ACTS or {}).get("actions", []) if a["type"] == "run_plan"]
    if not rp:
        return kind, cmds, meta
    new, kinds = [], set()
    for s in rp[-1]["steps"]:
        f = _find(root, s["script"])
        if not f or not os.path.isfile(f):
            LOG["not_applied"].append(dict(s, why="script not found")); continue
        cwd = _find(root, s.get("cwd") or "") if s.get("cwd") else os.path.dirname(f)
        cwd = cwd if cwd and os.path.isdir(cwd) else os.path.dirname(f)
        if s.get("invoke") == "absolute":  # F1: call the script by its absolute staged path
            _sa = entry._script_arg
            entry._script_arg = lambda path, cwd_: path
            try:
                k, base = entry._cmd_for(f, cwd)
            finally:
                entry._script_arg = _sa
        else:
            k, base = entry._cmd_for(f, cwd)
        if base is None:
            LOG["not_applied"].append(dict(s, why="unsupported script type")); continue
        args = [str(x) for x in (s.get("args") or [])]
        new.append(["bash", "-c", base[2] + ("" if not args else " " + " ".join(shlex.quote(t) for t in args))])
        kinds.add(k)
    if new:
        LOG["applied"].append(rp[-1])
        meta = dict(meta or {}, v5_run_plan=[c[2] for c in new])
        return (kinds.pop() if len(kinds) == 1 else "R" if "R" in kinds else "python"), new, meta
    return kind, cmds, meta


entry.plan = plan
_run = code_check.run


def run(src, paper_txt, work, out):
    if ACTS:
        install_all()
    try:
        _run(src, paper_txt, work, out)
    finally:
        code_check.SHIMS = SHARED_SHIMS
    if ACTS:
        cc = json.load(open(out)); cc["repair_v5"] = dict(LOG, overlay=OVR); json.dump(cc, open(out, "w"), indent=1)


code_check.run = run

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
