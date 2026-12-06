"""Persistent job queue. Each job dir holds status.json {state, reason, attempts, queued_at, started_at, finished_at}.
States: queued -> running -> done | failed | timeout. On start-up, jobs left 'running' by a dead server are
re-queued once, then marked failed, so nothing shows 'Checking' forever."""
import json, os, queue, signal, subprocess, threading, time
from pathlib import Path

MAX_ATTEMPTS = 2

def now(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

def read(d):
    p = d / "status.json"
    if p.exists():
        try: return json.loads(p.read_text())
        except Exception: pass
    if (d / "done").exists(): return {"state": "done"}  # legacy
    return {"state": "failed", "reason": "Older test run interrupted by a server restart."}

def write(d, **kw):
    s = read(d) if (d / "status.json").exists() else {}
    s.update(kw); tmp = d / "status.json.tmp"; tmp.write_text(json.dumps(s)); os.replace(tmp, d / "status.json"); return s

class Runner:
    def __init__(self, root_dir, build_cmd, env, workers=1, timeout=3 * 3600):
        self.root, self.build, self.env, self.timeout = Path(root_dir), build_cmd, env, timeout
        self.q = queue.Queue(); self.procs = {}
        for _ in range(workers): threading.Thread(target=self._work, daemon=True).start()

    def recover(self):
        if not self.root.exists(): return
        for d in sorted(self.root.iterdir(), key=lambda p: p.stat().st_mtime):
            if not (d / "status.json").exists(): continue
            s = read(d)
            if s["state"] == "running" and s.get("pgid"):
                try: os.killpg(s["pgid"], signal.SIGKILL)  # orphaned checker from the dead server
                except (ProcessLookupError, PermissionError): pass
            if s["state"] == "running":
                if s.get("attempts", 0) >= MAX_ATTEMPTS:
                    write(d, state="failed", reason="The server stopped twice during this check.", finished_at=now())
                else:
                    write(d, state="queued", reason="Restarted after a server restart."); self.q.put(d)
            elif s["state"] == "queued": self.q.put(d)

    def submit(self, d):
        write(d, state="queued", attempts=0, queued_at=now()); self.q.put(d)

    def position(self, d):
        items = list(self.q.queue)
        return items.index(d) + 1 if d in items else 0

    def _work(self):
        while True:
            d = self.q.get()
            try: self._run(d)
            except Exception as e: write(d, state="failed", reason=f"Internal error: {type(e).__name__}", finished_at=now())

    def _run(self, d):
        s = write(d, state="running", started_at=now(), attempts=read(d).get("attempts", 0) + 1)
        with open(d / "log.txt", "a") as lg:
            p = subprocess.Popen(self.build(d), stdout=lg, stderr=subprocess.STDOUT, env=self.env, cwd=d, start_new_session=True)
            write(d, pgid=p.pid)
            try: rc = p.wait(timeout=self.timeout)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL); p.wait()
                write(d, state="timeout", reason=f"Stopped after {self.timeout // 60} minutes.", finished_at=now()); return
        if rc == 0 and (d / "out" / "report.json").exists(): write(d, state="done", finished_at=now())
        else: write(d, state="failed", reason=f"The checker exited with code {rc}. See the run log.", finished_at=now())
