"""code-v3: code-v2 plus two environment repairs found on dev packages, applied as wrappers so frozen files stay unchanged.
1. Path repair for data reads and writes: an R profile extension resolves author-machine or wrong-directory paths given to
   base file connections and common reader functions by a unique path-suffix match inside the package.
2. Session carry-over: when a plan runs several R scripts in order, each script starts with the packages attached by the
   scripts before it, as when an author runs them in one R session.
3. Package detection also sees `pkg::fn` uses and package vectors with trailing comments.
4. The compat functions survive a script's `rm(list = ls(all.names = TRUE))` (v2's source()/setwd() wrappers then failed).
Usage: code_eval_v3.py run MANIFEST.json OUT_DIR [record_id ...]"""
import hashlib, os, re, shlex, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_eval_v2
import code_eval, code_check, pkg_install

code_eval.VERSION = "code-v3"
_shims = os.path.join(os.path.dirname(code_check.SHIMS), "verify_shims_v3")
shutil.copytree(code_check.SHIMS, _shims, dirs_exist_ok=True)
with open(os.path.join(_shims, "setwd_guard.R"), "w") as out:
    out.write(open(os.path.join(HERE, "v2", "rprofile_v2.R")).read())
    out.write("\n")
    out.write(open(os.path.join(HERE, "v3", "rprofile_v3_extra.R")).read())
code_check.SHIMS = _shims
PRELOAD_DIR = os.path.join(_shims, "preload")
os.makedirs(PRELOAD_DIR, exist_ok=True)
LOADS = re.compile(r"(?:library|require|requireNamespace)\s*\(\s*['\"]?([A-Za-z][\w.]*)")
PLOAD = re.compile(r"p_load\s*\(([^)]*)\)")


def loaded_by(path):
    """Packages a script attaches with library(), require() or pacman::p_load()."""
    try:
        txt = open(path, errors="ignore").read()
    except OSError:
        return []
    names = [m.group(1) for m in LOADS.finditer(txt)]
    for m in PLOAD.finditer(txt):
        names += [n for n in re.findall(r"[A-Za-z][\w.]*", m.group(1)) if n not in ("char", "install", "update", "TRUE", "FALSE", "c")]
    out = []
    for n in names:
        if n not in out and n.lower() not in pkg_install.R_BASE and n != "pacman":
            out.append(n)
    return out


def r_scripts(cmds):
    """(absolute script path) for each plain Rscript command, in plan order."""
    seq = []
    for c in cmds or []:
        if not (isinstance(c, list) and len(c) == 3 and c[:2] == ["bash", "-c"]):
            continue
        m = re.match(r"cd (.+?) && (\S+) (.+)$", c[2])
        if not m:
            continue
        try:
            cwd, prog, script = shlex.split(m.group(1))[0], shlex.split(m.group(2))[0], shlex.split(m.group(3))
        except ValueError:
            continue
        if not prog.endswith("Rscript") or len(script) != 1 or not script[0].lower().endswith(".r"):
            continue
        seq.append(os.path.realpath(os.path.join(cwd, script[0])))
    return seq


def preload_map(cmds):
    rows, carried = [], []
    for s in r_scripts(cmds):
        if carried:
            rows.append("%s\t%s" % (s, ",".join(carried)))
        for p in loaded_by(s):
            if p not in carried:
                carried.append(p)
    return rows


NS_USE = re.compile(r"(?<![\w.:])([A-Za-z][\w.]*[A-Za-z0-9])::(?::)?[A-Za-z.]")
_named_v2 = pkg_install.named_from_scripts


def strip_r_comments(txt):
    """Drops R comments outside string literals, so package vectors written with trailing comments still parse."""
    out = []
    for line in txt.splitlines():
        q, cut = None, len(line)
        for i, ch in enumerate(line):
            if q:
                if ch == q and line[i - 1] != "\\":
                    q = None
            elif ch in "'\"":
                q = ch
            elif ch == "#":
                cut = i
                break
        out.append(line[:cut])
    return "\n".join(out)


def named_from_scripts(root):
    """v2 detection, plus packages used as pkg::fn and package vectors that carry trailing comments."""
    r_pkgs, py_pkgs = _named_v2(root)
    extra = set()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.lower().endswith((".r", ".rmd")):
                try:
                    txt = strip_r_comments(open(os.path.join(dp, f), errors="ignore").read())
                except OSError:
                    continue
                extra |= {m.group(1) for m in NS_USE.finditer(txt)}
                extra |= code_eval_v2.vector_packages(txt)
    extra = {p for p in extra if p.lower() not in pkg_install.R_BASE and p not in ("base", "utils", "stats", "methods", "graphics", "grDevices", "datasets", "tools", "parallel", "grid", "splines", "stats4", "tcltk", "compiler")}
    return set(r_pkgs) | extra, py_pkgs


pkg_install.named_from_scripts = named_from_scripts
_prepare = pkg_install.prepare


def prepare(root, cmds=None):
    info = _prepare(root, cmds)
    env = dict(info.get("env") or {})
    env["VERIFY_PKG_ROOT"] = os.path.realpath(root)
    rows = preload_map(cmds)
    if rows:
        p = os.path.join(PRELOAD_DIR, hashlib.sha1(os.path.realpath(root).encode()).hexdigest() + ".txt")
        open(p, "w").write("\n".join(rows) + "\n")
        env["VERIFY_PRELOAD"] = p
        info["preload_rows"] = len(rows)
    info["env"] = env
    return info


pkg_install.prepare = prepare

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
