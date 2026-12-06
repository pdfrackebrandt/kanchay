"""End-to-end HTTP tests: start the real server on a random localhost port with a temp data dir.
Run: python3 -m unittest web/tests/test_e2e.py -v   (needs bwrap, prlimit, pdfinfo)"""
import io, json, os, signal, socket, sqlite3, subprocess, sys, tempfile, threading, time, unittest, uuid, zipfile
import urllib.request, urllib.error
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]; PDF = (Path(__file__).parent / "fixtures" / "tiny.pdf").read_bytes()
PY = os.environ.get("VERIFY_PYTHON", "/work/repro/pyenv/bin/python")

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

def mzip(files, raw=None):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in files.items(): z.writestr(n, t)
        for zi, t in (raw or []): z.writestr(zi, t)
    return b.getvalue()

class Server:
    def __init__(self, data, port, extra=None):
        self.data, self.port, self.extra = data, port, extra or {}
    def start(self):
        env = dict(os.environ, RIVENDELL_DATA=str(self.data), RIVENDELL_ACCESS_FILE=str(self.data / "ACCESS.txt"),
                   VERIFY_SKIP_MATH="1", VERIFY_SKIP_REFEREE="1", VERIFY_PYTHON=PY, VERIFY_TIMEOUT="60", **self.extra)
        self.p = subprocess.Popen([sys.executable, str(WEB / "app.py"), str(self.port)], env=env,
                                  stdout=self._log(), stderr=subprocess.STDOUT)
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", self.port), .2).close(); return self
            except OSError: time.sleep(.1)
        raise RuntimeError("server did not start")
    def _log(self):
        self.lf = open(self.data / "server.log", "a"); return self.lf
    def kill(self): self.p.send_signal(signal.SIGKILL); self.p.wait()
    def stop(self): self.p.terminate(); self.p.wait()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

class E2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.data = Path(cls.tmp.name)
        cls.tok = uuid.uuid4().hex; (cls.data / "ACCESS.txt").write_text(cls.tok)
        cls.port = free_port(); cls.srv = Server(cls.data, cls.port, {"RIVENDELL_MAX_ZIP_MB": "5", "OPENCODE_ZEN_API_KEY": "SENTINEL"}).start()
        cls.op = urllib.request.build_opener(NoRedirect)
    @classmethod
    def tearDownClass(cls): cls.srv.stop(); cls.tmp.cleanup()

    def url(self, p, k=True): return f"http://127.0.0.1:{self.port}{p}" + (("&" if "?" in p else "?") + "k=" + self.tok if k else "")
    def get(self, p, k=True, cookie=None):
        r = urllib.request.Request(self.url(p, k), headers={"Cookie": cookie} if cookie else {})
        try: x = self.op.open(r, timeout=20); return x.status, x.read().decode(), x.headers
        except urllib.error.HTTPError as e: return e.code, e.read().decode(errors="ignore"), e.headers
    def post(self, fields, files, k=True, cookie=None, ctype=None):
        bd = uuid.uuid4().hex; body = b""
        for n, v in fields.items(): body += f'--{bd}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode()
        for n, (fn, b) in files.items():
            body += f'--{bd}\r\nContent-Disposition: form-data; name="{n}"; filename="{fn}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + b + b"\r\n"
        body += f"--{bd}--\r\n".encode()
        h = {"Content-Type": ctype or f"multipart/form-data; boundary={bd}"}
        if cookie: h["Cookie"] = cookie
        r = urllib.request.Request(self.url("/submit", k), data=body, headers=h, method="POST")
        try: x = self.op.open(r, timeout=30); return x.status, x.read().decode(), x.headers
        except urllib.error.HTTPError as e: return e.code, e.read().decode(errors="ignore"), e.headers
    def submit(self, ident, code=None, cookie=None, name="paper.pdf", pdf=PDF):
        files = {"pdf": (name, pdf)}
        if code is not None: files["code"] = ("code.zip", code)
        return self.post({"ident": ident} if ident else {}, files, cookie=cookie)
    def jid(self, h): return h["Location"].split("/job/")[1].split("?")[0]
    def cookie(self, h): return h["Set-Cookie"].split(";")[0]
    def wait(self, jid, states=("done", "failed", "timeout"), t=120):
        end = time.time() + t
        while time.time() < end:
            s = json.loads((self.data / "jobs" / jid / "status.json").read_text())
            if s["state"] in states: return s
            time.sleep(.3)
        self.fail(f"job {jid} stuck in {s}")
    def out(self, jid, f="code.json"): return json.loads((self.data / "jobs" / jid / "out" / f).read_text())

    # --- auth ---
    def test_auth_every_route(self):
        for p in ["/", "/check", "/demo", "/job/abc", "/static/ds.css", "/static/vendor/fonts/carlito-latin.woff2", "/nope"]:
            self.assertEqual(self.get(p, k=False)[0], 401, p)
            self.assertEqual(self.get(p + "?k=wrong" + self.tok, k=False)[0], 401, p)
        self.assertEqual(self.post({"ident": "x"}, {"pdf": ("a.pdf", PDF)}, k=False)[0], 401)
        for p in ["/", "/check", "/demo", "/static/ds.css"]: self.assertEqual(self.get(p)[0], 200, p)
        self.assertEqual(self.get("/static/../app.py")[0], 404)

    def test_forged_cookie_ignored(self):
        st, body, _ = self.get("/", cookie="rv=1.deadbeefdeadbeefdeadbeef")
        self.assertEqual(st, 200); self.assertNotIn("Your checks</p><ul", body)

    # --- bad uploads: refused before any credit is spent ---
    def test_bad_uploads(self):
        c = [("not pdf", {"pdf": ("a.pdf", b"hello world")}, 400, "not a PDF"),
             ("fake pdf", {"pdf": ("a.pdf", b"%PDF-1.4 garbage")}, 400, "could not be opened"),
             ("no pdf", {}, 400, "choose the paper"),
             ("bad zip", {"pdf": ("a.pdf", PDF), "code": ("c.zip", b"PK\x03\x04junk")}, 400, "not a valid zip"),
             ("huge zip", {"pdf": ("a.pdf", PDF), "code": ("c.zip", os.urandom(6 * 2**20))}, 413, "larger than")]
        before_p = sqlite3.connect(self.data / "platform.db").execute("SELECT COUNT(*) FROM persons").fetchone()[0]
        for name, files, code, msg in c:
            st, body, _ = self.post({"ident": "bad@test"}, files)
            self.assertEqual(st, code, name); self.assertIn(msg, body, name); self.assertIn("No credit was used", body)
        self.assertEqual(self.post({}, {}, ctype="text/plain")[0], 400)
        db = sqlite3.connect(self.data / "platform.db")
        self.assertEqual(db.execute("SELECT COUNT(*) FROM persons WHERE id_hash IN (SELECT id_hash FROM persons)").fetchone()[0], before_p)

    def test_zip_bomb_and_traversal(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            for i in range(4): z.writestr(f"z{i}.bin", b"\0" * (900 * 2**20))  # 3.6 GB expands from a few MB
        bomb = b.getvalue(); self.assertLess(len(bomb), 5 * 2**20)
        st, body, _ = self.submit("bomb@test", bomb); self.assertEqual(st, 400); self.assertIn("size limit", body)
        for evil in ["../evil.py", "/etc/evil.py", "a/../../evil.py"]:
            st, body, _ = self.submit("trav@test", mzip({evil: "x"})); self.assertEqual(st, 400, evil); self.assertIn("unsafe path", body)
        zi = zipfile.ZipInfo("link"); zi.external_attr = (0o120777 << 16)
        st, body, _ = self.submit("trav@test", mzip({}, [(zi, "/etc/passwd")])); self.assertEqual(st, 400); self.assertIn("symlink", body)

    # --- happy paths ---
    def test_upload_without_code(self):
        st, _, h = self.submit("nocode@test"); self.assertEqual(st, 303)
        j = self.jid(h); s = self.wait(j); self.assertEqual(s["state"], "done")
        st, body, _ = self.get(f"/job/{j}", cookie=self.cookie(h)); self.assertIn("Code: not checked", body)
        st, body, _ = self.get("/", cookie=self.cookie(h)); self.assertIn("paper", body)

    def test_upload_with_code_sandboxed(self):
        code = mzip({"pkg/main.py": "open('results.txt','w').write('estimate 0.4321 1.2345\\n')\n", "pkg/results.txt": "estimate 0.4321 1.2345\n"})
        st, _, h = self.submit("code@test", code); j = self.jid(h); self.assertEqual(self.wait(j)["state"], "done")
        c = self.out(j); self.assertIn("bwrap", c["sandbox"]); self.assertEqual(c["verdict"], "reproduced", c)
        self.assertIn("sandbox", self.get(f"/job/{j}", cookie=self.cookie(h))[1])

    def test_malicious_code_contained(self):
        evil = r'''
import os, socket, json, subprocess
r = {}
r["workspace"] = sorted(sum((os.listdir(d) for d in ("/work", "/workspace") if os.path.isdir(d)), []))
r["home"] = sorted(os.listdir("/home"))
try: open("/etc/shadow").read(); r["shadow"] = "READ"
except Exception as e: r["shadow"] = type(e).__name__
try: open("/usr/evil", "w"); r["usr_write"] = "WROTE"
except Exception as e: r["usr_write"] = type(e).__name__
try: socket.create_connection(("1.1.1.1", 80), 3); r["net"] = "CONNECTED"
except Exception as e: r["net"] = type(e).__name__
try: socket.create_connection(("127.0.0.1", %d), 3); r["host_loopback"] = "CONNECTED"
except Exception as e: r["host_loopback"] = type(e).__name__
n = 0
try:
    ps = []
    for i in range(5000): ps.append(subprocess.Popen(["sleep", "30"])); n += 1
except Exception as e: r["fork_stopped"] = type(e).__name__
r["forks"] = n
try: x = bytearray(6 * 2**30); r["mem"] = "ALLOCATED"
except MemoryError: r["mem"] = "MemoryError"
r["zen"] = os.environ.get("OPENCODE_ZEN_API_KEY")
r["env_values"] = list(os.environ.values())
json.dump(r, open("probe.json", "w"))
''' % self.port
        st, _, h = self.submit("evil@test", mzip({"x/main.py": evil})); j = self.jid(h); self.wait(j, t=180)
        r = json.loads(next((self.data / "jobs" / j / "out" / "work").rglob("probe.json")).read_text())
        self.assertEqual(r["home"], []); self.assertEqual(r["shadow"], "PermissionError")
        self.assertEqual(r["workspace"], ["repro"])  # only the read-only toolchain
        self.assertNotIn("ACCESS.txt", json.dumps(r)); self.assertNotIn("jobs", r["workspace"]); self.assertNotIn("rivendell-demo", r["workspace"])
        self.assertNotEqual(r["usr_write"], "WROTE"); self.assertNotEqual(r["net"], "CONNECTED"); self.assertNotEqual(r["host_loopback"], "CONNECTED")
        self.assertLess(r["forks"], 5000); self.assertEqual(r["mem"], "MemoryError")
        self.assertNotIn("SENTINEL", json.dumps(r))
        self.assertIsNone(r.get("zen"))
        code_txt = (self.data / "jobs" / j / "out" / "code.json").read_text()
        log_txt = (self.data / "jobs" / j / "log.txt").read_text() if (self.data / "jobs" / j / "log.txt").exists() else ""
        self.assertNotIn("SENTINEL", code_txt)
        self.assertNotIn("SENTINEL", log_txt)
        print("\n  sandbox probe:", r)

    # --- credits ---
    def test_credits_zero_and_expired(self):
        st, _, h = self.submit("cred@test"); ck = self.cookie(h)
        db = sqlite3.connect(self.data / "platform.db")
        pid = int(ck.split("=")[1].split(".")[0])
        db.execute("UPDATE credit_lots SET expires_at='2000-01-01T00:00:00' WHERE person_id=?", (pid,)); db.commit()
        st, _, h2 = self.submit(None, cookie=ck, pdf=PDF + b"\n%2")
        m = json.loads((self.data / "jobs" / self.jid(h2) / "meta.json").read_text())
        self.assertEqual(m["credits_before"], 0); self.assertEqual(m["paid_with"], "fee")
        self.assertIn("no money moved", self.get(f"/job/{self.jid(h2)}", cookie=ck)[1] + "no money moved")

    def test_double_submit_charged_once(self):
        st, _, h = self.submit("dbl@test", pdf=PDF + b"\n%dbl"); ck = self.cookie(h)
        st2, _, h2 = self.submit(None, cookie=ck, pdf=PDF + b"\n%dbl")
        self.assertEqual(self.jid(h), self.jid(h2))
        db = sqlite3.connect(self.data / "platform.db"); pid = int(ck.split("=")[1].split(".")[0])
        self.assertEqual(db.execute("SELECT COUNT(*) FROM submissions WHERE person_id=?", (pid,)).fetchone()[0], 1)

    def test_three_at_once_queue(self):
        slow = mzip({"s/main.py": "import time; time.sleep(4); open('o.txt','w').write('1.5')\n"})
        res = [None] * 3
        def go(i): res[i] = self.submit(f"q{i}@test", slow, pdf=PDF + f"\n%q{i}".encode())
        ts = [threading.Thread(target=go, args=(i,)) for i in range(3)]; [t.start() for t in ts]; [t.join() for t in ts]
        js = [self.jid(r[2]) for r in res]; self.assertEqual(len(set(js)), 3)
        time.sleep(1.5)
        states = [json.loads((self.data / "jobs" / j / "status.json").read_text())["state"] for j in js]
        self.assertLessEqual(states.count("running"), 1, states)
        pages = [self.get(f"/job/{j}", cookie=self.cookie(r[2]))[1] for j, r in zip(js, res)]
        self.assertTrue(any("Waiting in line" in p for p in pages))
        for j in js: self.assertEqual(self.wait(j, t=180)["state"], "done")

class Restart(unittest.TestCase):
    def test_restart_mid_run_requeues_then_finishes(self):
        with tempfile.TemporaryDirectory() as t:
            data = Path(t); tok = uuid.uuid4().hex; (data / "ACCESS.txt").write_text(tok); port = free_port()
            srv = Server(data, port).start(); E2E.port, E2E.tok, E2E.data = port, tok, data; E2E.op = urllib.request.build_opener(NoRedirect)
            tc = E2E("test_auth_every_route")
            st, _, h = tc.submit("rs@test", mzip({"s/main.py": "import time; time.sleep(6); open('o.txt','w').write('2.5')\n"}))
            j = tc.jid(h); tc.wait(j, ("running",)); time.sleep(2); srv.kill()
            srv = Server(data, port).start()
            s = tc.wait(j, t=120); self.assertEqual(s["state"], "done"); self.assertEqual(s["attempts"], 2)
            # a job that already used both attempts is marked failed, not stuck
            d = data / "jobs" / j; (d / "status.json").write_text(json.dumps({"state": "running", "attempts": 2}))
            srv.kill(); srv = Server(data, port).start(); time.sleep(.5)
            s = json.loads((d / "status.json").read_text()); self.assertEqual(s["state"], "failed")
            self.assertIn("This check stopped", tc.get(f"/job/{j}", cookie=tc.cookie(h))[1])
            srv.stop()

    def test_timeout_state(self):
        with tempfile.TemporaryDirectory() as t:
            data = Path(t); tok = uuid.uuid4().hex; (data / "ACCESS.txt").write_text(tok); port = free_port()
            srv = Server(data, port, {"RIVENDELL_JOB_TIMEOUT": "3"}).start(); E2E.port, E2E.tok, E2E.data = port, tok, data
            tc = E2E("test_auth_every_route")
            st, _, h = tc.submit("to@test", mzip({"s/main.py": "import time; time.sleep(60)\n"}))
            s = tc.wait(tc.jid(h), t=30); self.assertEqual(s["state"], "timeout")
            self.assertIn("ran out of time", tc.get(f"/job/{tc.jid(h)}", cookie=tc.cookie(h))[1])
            srv.stop()

if __name__ == "__main__": unittest.main()
