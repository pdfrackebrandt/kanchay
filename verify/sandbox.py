"""Run untrusted replication code with free local isolation: bubblewrap (no network, no view of /work or
/home, private /tmp, own PID namespace) plus rlimits (address space, CPU time, file size, process count).
Env: VERIFY_SANDBOX=0 disables (trusted local use only). VERIFY_SB_MEM_GB, VERIFY_SB_NPROC, VERIFY_SB_FSIZE_GB."""
import hashlib, os, shutil, subprocess

def available():
    return os.environ.get("VERIFY_SANDBOX", "1") != "0" and shutil.which("bwrap") and shutil.which("prlimit")

def _my_threads():
    """RLIMIT_NPROC counts every thread of this uid (not processes), so the budget must start from that."""
    uid, n = os.getuid(), 0
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            st = open(f"/proc/{d}/status").read()
            if f"\nUid:\t{uid}\t" in st: n += int(st.split("\nThreads:\t", 1)[1].split()[0])
        except (OSError, IndexError, ValueError): pass
    return n

THREAD_CAPS = {"OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "NUMEXPR_MAX_THREADS": "2", "MALLOC_ARENA_MAX": "2"}
ENV_ALLOW = ("PATH", "HOME", "TMPDIR", "LANG", "PYTHONPATH")
SECRET_NAMES = {"OPENCODE_ZEN_API_KEY", "VERIFY_OR_KEYFILE", "RIVENDELL_ACCESS_FILE"}
SECRET_PARTS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "AUTHORIZATION")
KEYFILE_VARS = ("VERIFY_OR_KEYFILE", "RIVENDELL_ACCESS_FILE")
HIDDEN = ("/work", "/workspace", "/home", "/tmp", "/root", "/run")


WORKSPACE_ROOT = "/work"
WORKSPACE_ONLY_CHILD = "repro"
REMAP_ROOT = "/run/verify-ro"  # /run is already a sandbox tmpfs; /opt is read-only after --ro-bind / /


def sandbox_mount_path(host_path):
    """Sandbox destination for a host path. Only /work/repro stays visible under /work."""
    host = os.path.realpath(host_path)
    ws = os.path.realpath(WORKSPACE_ROOT) if os.path.lexists(WORKSPACE_ROOT) else os.path.abspath(WORKSPACE_ROOT)
    if host == ws or host.startswith(ws + os.sep):
        rel = os.path.relpath(host, ws)
        first = rel.split(os.sep)[0]
        if rel != "." and first == WORKSPACE_ONLY_CHILD:
            return host
        digest = hashlib.sha256(host.encode()).hexdigest()[:12]
        return f"{REMAP_ROOT}/{digest}"
    return host


def rewrite_paths(text, remaps):
    """Longest-prefix rewrite of a string or colon-separated path list.

    A component matches when it equals a host path or starts with host + os.sep.
    Longer host paths win. remaps is a sequence of (host, sandbox) pairs.
    """
    if not isinstance(text, str) or not remaps:
        return text
    ordered = sorted(remaps, key=lambda kv: len(kv[0]), reverse=True)

    def one(s):
        for host, sb in ordered:
            if s == host:
                return sb
            if host and s.startswith(host + os.sep):
                return sb + s[len(host):]
        return s

    if ":" in text:
        return ":".join(one(part) for part in text.split(":"))
    return one(text)



def _is_secret_name(k):
    if k in SECRET_NAMES: return True
    u = k.upper()
    return any(p in u for p in SECRET_PARTS)

def sandbox_env(extra=None, home=None, tmpdir=None):
    """Minimal environment a package process may see. Host keys and tokens stay out."""
    env = {}
    for k in ENV_ALLOW:
        if os.environ.get(k): env[k] = os.environ[k]
    if "LANG" not in env: env["LANG"] = "C.UTF-8"
    for k, v in os.environ.items():
        if k.startswith("R_LIBS") and not _is_secret_name(k): env[k] = v
    for k, v in THREAD_CAPS.items():
        env[k] = os.environ.get("VERIFY_SB_" + k, v)
    # explicit hash seed in every sandboxed process unless the caller overrides it
    env["PYTHONHASHSEED"] = os.environ.get("VERIFY_HASHSEED", "0")
    if extra:
        env.update(extra)
    if home is not None: env["HOME"] = home
    if tmpdir is not None: env["TMPDIR"] = tmpdir
    for k in list(env):
        if _is_secret_name(k): env.pop(k, None)
    return env

def _already_hidden(path):
    path = os.path.realpath(path)
    for h in HIDDEN:
        if not os.path.exists(h): continue
        rh = os.path.realpath(h)
        if path == rh or path.startswith(rh + os.sep): return True
    return False

def secret_dirs():
    """Directories of key files that the default tmpfs hides do not already cover."""
    out, seen = [], set()
    for k in KEYFILE_VARS:
        p = os.environ.get(k)
        if not p: continue
        d = os.path.realpath(p)
        if os.path.isfile(d) or (not os.path.isdir(d) and not os.path.islink(d)):
            d = os.path.dirname(d)
        if d in ("", "/", os.sep) or _already_hidden(d) or d in seen: continue
        if os.path.isdir(d):
            seen.add(d); out.append(d)
    return out

def wrap(cmd, work, ro=(), cpu_seconds=7200, extra=None):
    """cmd: argv list. work: the only writable directory. ro: extra read-only paths re-exposed (toolchains).
    extra: env vars merged into the cleared-environment allowlist (hash seed, shims path)."""
    if not available(): return cmd
    work_host = os.path.realpath(work)
    remaps = []
    def _reg(host):
        sb = sandbox_mount_path(host)
        if sb != host:
            remaps.append((host, sb))
        return sb
    work_sb = _reg(work_host)
    a = ["bwrap", "--ro-bind", "/", "/"]
    for h in HIDDEN:
        if os.path.isdir(h) or h in ("/tmp", "/run"):
            a += ["--tmpfs", h]
    for d in secret_dirs():
        a += ["--tmpfs", d]
    a += ["--dev", "/dev", "--proc", "/proc"]
    for p in ro:
        if p and os.path.exists(p):
            host = os.path.realpath(p)
            a += ["--ro-bind", host, _reg(host)]
    env = sandbox_env(extra=extra, home=work_sb, tmpdir=work_sb)
    env = {k: rewrite_paths(v, remaps) for k, v in env.items()}
    a += ["--bind", work_host, work_sb, "--chdir", work_sb, "--clearenv"]
    for k in sorted(env):
        a += ["--setenv", k, env[k]]
    a += ["--unshare-all", "--die-with-parent", "--new-session", "--"]
    mem = int(float(os.environ.get("VERIFY_SB_MEM_GB", "4")) * 2**30)
    fsz = int(float(os.environ.get("VERIFY_SB_FSIZE_GB", "2")) * 2**30)
    nproc = int(os.environ.get("VERIFY_SB_NPROC", str(_my_threads() + 400)))
    lim = ["prlimit", f"--as={mem}", f"--cpu={cpu_seconds}", f"--fsize={fsz}", f"--nproc={nproc}", "--core=0", "--"]
    cmd = [rewrite_paths(c, remaps) if isinstance(c, str) else c for c in cmd]
    return lim + a + list(cmd)
