"""Static package hygiene lint. Information only; never part of the verdict."""
import glob, os, re

SKIP = re.compile(r"(__MACOSX|/\.|/0_raw/|/raw/|/input/|/data/|/results/|/output/|readme|license)", re.I)
SRC_EXT = {".py", ".r", ".jl", ".do", ".m", ".sh", ".ipynb", ".scala", ".js"}
LOCKS = ("renv.lock", "requirements.txt", "environment.yml", "Project.toml")
README = re.compile(r"^readme(\.md|\.txt|\.rst)?$", re.I)
ENTRY = (
    "run_all.sh", "reproduce.sh", "run_all.R", "master.R", "main.R", "run.R", "Master.R",
    "00_master.R", "main.py", "run_all.py", "master.py", "run.py", "main.jl", "run_all.jl",
    "run.jl", "master.jl", "Master.jl", "Makefile", "makefile", "GNUmakefile",
)
ABS_PATH = re.compile(
    r"(?:(?<![A-Za-z0-9_./])/(?:Users|home|usr|opt|mnt|data|tmp|workspace|Users)/|[A-Za-z]:[\\/])"
)
BACKSLASH_PATH = re.compile(r"[A-Za-z]:\\|(?:[A-Za-z0-9._-]+\\){2,}")
RAND = re.compile(r"\b(?:sample|rnorm|bootstrap)\s*\(|\bnp\.random\b|\brandom\.(?:random|randint|choice|sample|normal)\s*\(")
SEED = re.compile(
    r"\bset\.seed\s*\(|\bnp\.random\.seed\s*\(|\brandom\.seed\s*\(|\bRandom\.seed!\s*\("
    r"|\brandom\.Random\s*\(|\bnp\.random\.default_rng\s*\(|\brandom_state\s*="
)
VERSION = re.compile(
    r"\b(?:python|r|julia|stata|matlab|octave|rversion)\s*[>=:<]*\s*\d+(?:\.\d+)*"
    r"|\bversion\s*[: ]\s*\d",
    re.I,
)


def _rel(path, root):
    return os.path.relpath(path, root).replace("\\", "/")


def _iter_src(root):
    for f in glob.glob(root + "/**/*", recursive=True):
        if not os.path.isfile(f):
            continue
        rel = "/" + _rel(f, root)
        ext = os.path.splitext(f)[1].lower()
        if ext not in SRC_EXT:
            continue
        if SKIP.search(rel):
            continue
        try:
            yield f, rel.lstrip("/"), open(f, errors="ignore").read()
        except OSError:
            pass


def _has_entry(root):
    names = {os.path.basename(f) for f in glob.glob(root + "/**/*", recursive=True) if os.path.isfile(f)}
    if any(n in names for n in ENTRY):
        return True
    if glob.glob(root + "/**/*.ipynb", recursive=True):
        return True
    return False


def _locks(root):
    found = []
    for f in glob.glob(root + "/**/*", recursive=True):
        if os.path.isfile(f) and os.path.basename(f) in LOCKS:
            found.append(_rel(f, root))
    return found


def _readmes(root):
    out = []
    for f in glob.glob(root + "/**/*", recursive=True):
        if os.path.isfile(f) and README.match(os.path.basename(f)):
            try:
                out.append((_rel(f, root), open(f, errors="ignore").read()))
            except OSError:
                pass
    return out


def lint(root):
    """Return {"issues": [{"kind", "where", "detail"}, ...]}."""
    issues = []
    if not _has_entry(root):
        issues.append({"kind": "no_master_script", "where": None, "detail": "no recognised master or entry script"})
    for path, rel, text in _iter_src(root):
        for m in ABS_PATH.finditer(text):
            line = text[m.start():].splitlines()[0][:160]
            issues.append({"kind": "absolute_path", "where": rel, "detail": line.strip()})
            break
        for m in BACKSLASH_PATH.finditer(text):
            line = text[m.start():].splitlines()[0][:160]
            issues.append({"kind": "backslash_path", "where": rel, "detail": line.strip()})
            break
    if not _locks(root):
        issues.append({
            "kind": "no_lock_file",
            "where": None,
            "detail": "dependencies not declared (no renv.lock, requirements.txt, environment.yml, or Project.toml)",
        })
    readmes = _readmes(root)
    if not readmes:
        issues.append({"kind": "no_readme_versions", "where": None, "detail": "no README that names runtime or software versions"})
    elif not any(VERSION.search(body) for _, body in readmes):
        where = readmes[0][0]
        issues.append({"kind": "no_readme_versions", "where": where, "detail": "README does not name a runtime or software version"})
    package_text = "\n".join(text for _, _, text in _iter_src(root))
    has_seed = bool(SEED.search(package_text))
    for path, rel, text in _iter_src(root):
        if RAND.search(text) and not has_seed:
            issues.append({"kind": "no_seed", "where": rel, "detail": "sample/rnorm/np.random/bootstrap appears and no seed is set in the package"})
            break
    return {"issues": issues}


if __name__ == "__main__":
    import json, sys
    print(json.dumps(lint(sys.argv[1]), indent=1))
