"""Persistent Lean 4 REPL with Mathlib loaded once, run inside the verify sandbox (no network, read-only toolchain)."""
import json, os, re, shutil, subprocess, sys, tempfile, threading
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sandbox

PROJECT = os.environ.get("VERIFY_LEAN_PROJECT", "/work/repro/leanv")
REPL_BIN = os.environ.get("VERIFY_LEAN_REPL", "/work/lean_eval/repl/.lake/build/bin/repl")
CMD_TIMEOUT = int(os.environ.get("VERIFY_LEAN_CMD_TIMEOUT", "240"))
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
REJECT = re.compile(
    r"#eval\b|#exit\b|run_cmd\b|run_tac\b|\binitialize\b|\belab\b|\bmacro\b|\bsyntax\b|\bmacro_rules\b|"
    r"\baxiom\b|\bnative_decide\b|\bsorryAx\b|\bunsafe\b|\bimplemented_by\b|\bextern\b|\bpartial\b|"
    r"\bsorry\b|\badmit\b|\bopaque\b|\bnotation\b|\binfixl?r?\b|\bprefix\b|\bpostfix\b|\bimport\b|\bofReduceBool\b|\btrustCompiler\b|\bLean\.Elab\b|\bLean\.Meta\b|"
    r"\bset_option\s+(?!maxHeartbeats\b|maxRecDepth\b)\S+")


def rejected(s):
    return bool(REJECT.search(s or ""))


class Repl:
    def __init__(self):
        self.work = tempfile.mkdtemp(prefix="lean_repl_")
        os.environ.setdefault("VERIFY_SB_NPROC", str(sandbox._my_threads() + 4000))
        os.environ.setdefault("VERIFY_SB_MEM_GB", "16")
        lake = os.environ.get("VERIFY_LAKE", os.path.expanduser("~/.elan/toolchains/leanprover--lean4---v4.36.0-rc1/bin/lake"))
        ro = [PROJECT, os.path.dirname(os.path.dirname(REPL_BIN)), os.path.expanduser("~/.elan")]
        cmd = sandbox.wrap([lake, "env", REPL_BIN], self.work, ro=ro, cpu_seconds=86400,
                           extra={"PATH": os.path.dirname(lake) + ":/usr/bin:/bin",
                                  "ELAN_HOME": os.path.expanduser("~/.elan")})
        i = cmd.index("--chdir")
        cmd[i + 1] = sandbox.sandbox_mount_path(os.path.realpath(PROJECT))
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(os.path.join(self.work, "stderr.log"), "w"),
                                  text=True, bufsize=1)
        r = self._send({"cmd": "import Mathlib"}, timeout=900)
        if r is None or "env" not in r:
            raise RuntimeError("lean repl failed to import Mathlib: %s" % (r,))
        self.base = r["env"]

    def _send(self, obj, timeout=CMD_TIMEOUT):
        self.p.stdin.write(json.dumps(obj) + "\n\n"); self.p.stdin.flush()
        out, lines = {}, []
        def rd():
            while True:
                ln = self.p.stdout.readline()
                if not ln:
                    break
                if not ln.strip() and lines:
                    break
                if ln.strip():
                    lines.append(ln)
            try:
                out["r"] = json.loads("".join(lines))
            except Exception:
                out["r"] = None
        t = threading.Thread(target=rd, daemon=True); t.start(); t.join(timeout)
        if t.is_alive():
            self.close()
            return {"timeout": True}
        return out.get("r")

    def check(self, code, name=None, timeout=CMD_TIMEOUT):
        """Elaborate code in the Mathlib env. Returns ok, errors, axioms (None unless name given and ok)."""
        if name:
            code = code.rstrip() + "\n\n#print axioms %s\n" % name
        r = self._send({"cmd": code, "env": self.base}, timeout=timeout)
        if r is None:
            return False, "repl gave no answer", None
        if r.get("timeout"):
            return False, "timeout", None
        msgs = r.get("messages", [])
        errs = [m["data"] for m in msgs if m.get("severity") == "error"]
        sorries = r.get("sorries", [])
        ax = None
        if name:
            for m in msgs:
                d = m.get("data", "")
                if "does not depend on any axioms" in d:
                    ax = set()
                mm = re.search(r"depends on axioms:\s*\[([^\]]*)\]", d)
                if mm:
                    ax = {a.strip() for a in mm.group(1).split(",") if a.strip()}
        warn_sorry = any("declaration uses 'sorry'" in m.get("data", "") for m in msgs)
        ok = not errs and not sorries and not warn_sorry
        if ok and name and (ax is None or not ax <= ALLOWED_AXIOMS):
            ok = False
            errs.append("axioms not allowed: %s" % (sorted(ax) if ax is not None else "unknown"))
        text = "\n".join(errs)
        return ok, text, ax

    def elaborates(self, head):
        """Does the statement typecheck with a sorry proof? Used only to validate a statement, never as a proof."""
        r = self._send({"cmd": head.rstrip() + "\n  sorry", "env": self.base})
        if r is None or r.get("timeout"):
            return False, "timeout or no answer"
        errs = [m["data"] for m in r.get("messages", []) if m.get("severity") == "error"]
        return not errs, "\n".join(errs)

    def alive(self):
        return self.p.poll() is None

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass
        shutil.rmtree(self.work, ignore_errors=True)
