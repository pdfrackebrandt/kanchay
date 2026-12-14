"""Kanchay v5 Component B: bounded repair agent (Qwen 3.8 27B first). Design in v5/PLAN_V5.md (EG round 1 adopted).
Runs only after the deterministic v4i5b run has failed runs. The model sees: failing command, last 3 KB of its error output,
package file NAMES, README (first 8 KB), R/Python versions, deposit date. It never sees shipped output contents, paper text,
targets or scores. It returns JSON actions from a closed whitelist; each is validated here and logged. No edits to package
source; no alias/symlink action (EG round 1). Caps: 3 rounds, 6 actions per round, 90 min extra wall per package.
STATUS 13 Dec 2026: planner + validator smoke-tested on dev; apply/rerun hooks NOT yet validated (do not freeze before that).
Usage: repair_v5.py plan CODE_CHECK.json PKG_ROOT DEPOSIT_DATE"""
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import models  # noqa: E402

ROUNDS, MAX_ACTIONS, EXTRA_WALL_S = 3, 6, 5400
OK_R = re.compile(r"^[A-Za-z][A-Za-z0-9.]*$")
OK_PY = re.compile(r"^[A-Za-z0-9_.\-]+(\[[\w,]+\])?(==[\w.]+)?$")
OK_APT = re.compile(r"^[a-z0-9][a-z0-9+.\-]+$")
OK_GH = re.compile(r"^[\w.-]+/[\w.-]+(@[\w./-]+)?$")
R_REPOS = {"cran", "archive", "r-universe", "inla", "github"}
models.ROLES.setdefault("repair", [s for s in os.environ.get("V5_REPAIR_MODELS", "pantera,openrouter:nvidia/nemotron-3.5-super-vl:free").split(",") if s])
models.MAX_TOKENS.setdefault("repair", 3000)

PROMPT = """You repair the software environment of a research code package so its scripts can run unchanged.
You may NOT edit any source file and you will never see expected results. Reply with JSON only:
{"diagnosis": "...", "actions": [ ... ]} with at most %d actions, each one of:
{"type":"install_r","name":"PKG","repo":"cran|archive|r-universe|inla|github","ref":"owner/repo@ref (github only)"}
{"type":"install_py","spec":"pkg==version"}
{"type":"install_local_r","path":"relative/path/to/R/package/dir/or/tar.gz/inside/the/deposit"}
{"type":"install_local_py","path":"relative/path/to/python/package/dir/or/wheel/inside/the/deposit"}
{"type":"apt","name":"debian-package"}
{"type":"mkdir","path":"relative/dir/inside/package"}
{"type":"run_plan","steps":[{"script":"path/relative/to/package/root","cwd":"relative/dir","args":["only if the README states them"],"invoke":"relative|absolute"}]}
  (run_plan must list EVERY script from the commands run below, in the order you want; you may change order, cwd and
   README-stated args, but you may not drop or add scripts. "invoke":"absolute" calls the script by its full path, for
   scripts that locate themselves from their own file path.)
{"type":"prelude_assign","name":"r_variable","path":"relative/path/that/exists"}
Failed installs from earlier rounds are listed at the end; choose a different allowed repo or fix instead of repeating them.\nIf nothing in this list can fix it (missing data, commercial solver, needs more compute) return {"diagnosis":"...","actions":[]}.

Deposit date: %s. R %s, Python %s.
Package files (names only):
%s
README (truncated):
%s
Commands run (in order, with return codes):
%s
Error output of the failing commands (last 3 KB total):
%s
"""


def files_of(root, cap=400):
    out = []
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x != "__MACOSX"]  # archive junk, not package files
        for f in fs:
            out.append(os.path.relpath(os.path.join(d, f), root))
    return sorted(out)[:cap]


def readme(root):
    for f in files_of(root, 5000):
        if "readme" in f.lower() and f.lower().endswith((".md", ".txt", "")):
            try:
                return open(os.path.join(root, f), errors="ignore").read()[:8000]
            except OSError:
                pass
    return ""


SCRIPT_EXT = (".r", ".py", ".rmd", ".qmd", ".ipynb", ".sh", ".jl")


def script_of(cmd):
    """Script named in a runner command (last path-like token with a script extension, or the rmarkdown::render target)."""
    m = re.search(r"render\(\\?[\"']([^\"'\\]+)", cmd or "")
    if m:
        return os.path.basename(m.group(1))
    toks = re.findall(r"[^\s'\"]+", (cmd or "").split("&&")[-1])
    for t in reversed(toks):
        if t.lower().endswith(SCRIPT_EXT):
            return os.path.basename(t)
    return None


WORKDIR = re.compile(r"/[^\s'\"]*?/work_\d+/?")


def norm_path(p):
    """F1b: an absolute path inside a run work directory becomes package-relative; '<pkg>/' prefix removed."""
    p = str(p or "")
    if p.startswith("<pkg>/"):
        return p[6:]
    m = WORKDIR.match(p)
    return p[m.end():] if m else p


def _rel_ok(p):
    p = str(p or "")
    n = os.path.normpath(p)
    return bool(p) and not p.startswith(("/", "~")) and ".." not in n.split(os.sep) and not re.match(r"^[A-Za-z]:", p)


def _key(a):
    """Canonical form of an action for the tried set (EG v5.2 condition 2)."""
    out = {}
    for k, v in a.items():
        if k == "why":
            continue
        if isinstance(v, str):
            v = v.strip()
            if k in ("path", "script", "cwd"):
                v = os.path.normpath(norm_path(v))
            elif k in ("name", "spec", "repo", "ref", "type"):
                v = v.lower()
        out[k] = v
    return json.dumps(out, sort_keys=True)


def validate(actions, root, readme_text, files, default_scripts=(), tried=()):
    ok, rej = [], []
    fset = set(files)
    tk = {_key(x) for x in tried or ()}
    for a in (actions or [])[:MAX_ACTIONS]:
        t = a.get("type")
        good = False
        if _key(a) in tk:  # G2: never repeat an install that already failed
            rej.append(dict(a, why=["already tried and failed"]))
            continue
        if t in ("install_local_r", "install_local_py"):  # G1
            pth = os.path.normpath(norm_path(a.get("path"))) if a.get("path") else ""
            a = dict(a, path=pth)
            good = _rel_ok(pth) and (os.path.exists(os.path.join(root, pth)) or any(f == pth or f.startswith(pth.rstrip("/") + "/") or f.endswith("/" + pth) for f in fset))
            if not good:
                a = dict(a, why=["path must be relative and exist inside the deposit"])
            (ok if good else rej).append(a)
            continue
        if t == "install_r":
            good = bool(OK_R.match(a.get("name", ""))) and a.get("repo") in R_REPOS and (a.get("repo") != "github" or bool(OK_GH.match(a.get("ref", ""))))
        elif t == "install_py":
            good = bool(OK_PY.match(a.get("spec", "")))
        elif t == "apt":
            good = bool(OK_APT.match(a.get("name", ""))) and subprocess.run(["apt-cache", "show", a.get("name", "")], capture_output=True).returncode == 0
        elif t == "mkdir":
            p = os.path.normpath(a.get("path", ""))
            good = bool(p) and not p.startswith(("/", "..")) and ".." not in p.split(os.sep)
        elif t == "run_plan":
            st = [dict(s_, script=norm_path(s_.get("script")), **({"cwd": norm_path(s_.get("cwd"))} if s_.get("cwd") else {})) for s_ in (a.get("steps") or [])]
            a = dict(a, steps=st)
            why = []
            for s_ in st:
                sc = os.path.normpath(s_.get("script")) if s_.get("script") else s_.get("script")
                if not _rel_ok(sc) or (s_.get("cwd") and not _rel_ok(s_.get("cwd"))):
                    why.append("path must be relative inside the package: %s" % sc)
                elif not (os.path.exists(os.path.join(root, sc)) or any(f == sc or f.endswith("/" + str(sc)) for f in fset)):
                    why.append("script not in package: %s" % sc)
                if any(str(x) not in readme_text for x in (s_.get("args") or [])):
                    why.append("args not stated in README: %s" % s_.get("args"))
                if s_.get("invoke") not in (None, "relative", "absolute"):
                    why.append("invoke must be relative or absolute")
            names = [os.path.basename(str(s_.get("script"))) for s_ in st]
            missing = [d for d in default_scripts if d not in names]
            extra = [n for n in names if n not in default_scripts] if default_scripts else []
            if missing:
                why.append("drops default scripts: %s" % missing)
            if extra:
                why.append("adds scripts not in the default run: %s" % extra)
            good = bool(st) and not why
            if why:
                a = dict(a, why=why)
        elif t == "prelude_assign":
            good = bool(re.match(r"^[A-Za-z_][\w.]*$", a.get("name", ""))) and os.path.exists(os.path.join(root, a.get("path", "\0")))
        (ok if good else rej).append(a)
    return ok, rej


MISSING = re.compile(r"cannot open file|No such file or directory|FileNotFoundError", re.I)
HINT = ("\nHint: an input file is missing. Check whether another script of this package writes that file; if so, propose a "
        "run_plan that orders ALL the default scripts so that producers run first.")


def plan(cc_path, root, date, log, rejected_before=None, failed_installs=None, tried=()):
    cc = json.load(open(cc_path))
    failed = [r for r in cc.get("runs", []) if r.get("rc") not in (0, None)]
    if not failed:
        return None
    files = files_of(root)
    rd = readme(root)
    rel = lambda t: WORKDIR.sub("<pkg>/", t or "")  # F1b: package-relative paths in what the planner sees
    order = "\n".join("%d. %s (rc %s)" % (i + 1, rel(r.get("cmd")), r.get("rc")) for i, r in enumerate(cc.get("runs", [])))
    tails = "\n---\n".join("%s:\n%s" % (rel(r.get("cmd")), rel((r.get("tail") or "")[-600:])) for r in failed[:5])[-3000:]
    prompt = PROMPT % (MAX_ACTIONS, date, "4.5", "3.12", "\n".join(files), rd, order, tails)
    if rejected_before:
        prompt += "\nThese actions were rejected earlier (reason in 'why' when given: invalid name on this Debian 13 system, or not allowed); do not repeat them:\n" + json.dumps(rejected_before)
    if any(MISSING.search(r.get("tail") or "") for r in failed):  # G3: fixed general hint, no file names added
        prompt += HINT
    if failed_installs:
        prompt += "\nFailed installs from earlier rounds (command, rc, output tail):\n" + json.dumps(failed_installs)[:2500]
    d, spec, tries = {}, None, 0
    for tries in (1, 2):  # F4: one retry on an empty or unparseable reply
        out, spec = models.call("repair", prompt, log)
        m = re.search(r"\{.*\}", out or "", re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
        except ValueError:
            d = {}
        if isinstance(d, dict) and "actions" in d:
            break
        d = {}
    defaults = [x for x in (script_of(r.get("cmd")) for r in cc.get("runs", [])) if x]
    defaults = list(dict.fromkeys(defaults))
    ok, rej = validate(d.get("actions"), root, rd, files, defaults, tried)
    return {"model": spec, "tries": tries, "diagnosis": d.get("diagnosis"), "accepted": ok, "rejected": rej, "default_scripts": defaults}


def plan_rounds(cc_path, root, date, log, failed_installs=None, tried=()):
    """Up to ROUNDS planning attempts; rejected actions are fed back. Returns the first plan with accepted actions."""
    rej, hist = [], []
    for k in range(ROUNDS):
        p = plan(cc_path, root, date, log, rej, failed_installs, tried)
        if p is None:
            return None
        hist.append(p)
        if p["accepted"] or not p["rejected"]:
            break
        rej += p["rejected"]
    out = dict(hist[-1]); out["rounds"] = hist
    return out


if __name__ == "__main__" and sys.argv[1] == "plan":
    print(json.dumps(plan_rounds(sys.argv[2], sys.argv[3], sys.argv[4], "/workspace/repro/v5dev/repair_calls.jsonl"), indent=1))
