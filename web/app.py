"""Kanchay local test UI. Python stdlib only (ThreadingHTTPServer on 127.0.0.1, token auth), styled with a sibling project's
ds.css (copied as-is). Wraps platform/core.py (credits; payments are STUBS, no money moves) and verify/run.sh.
Usage: RIVENDELL_ACCESS_FILE=... python3 web/app.py [port]   -> open http://127.0.0.1:PORT/?k=<token>"""
import time, hashlib, hmac, html, json, os, secrets, sqlite3, subprocess, sys, threading, uuid
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "platform")); import core
DATA = Path(os.environ.get("RIVENDELL_DATA", "/work/kanchay-demo/data")); DATA.mkdir(parents=True, exist_ok=True)
TOKEN = Path(os.environ["RIVENDELL_ACCESS_FILE"]).read_text().strip()
SALT = DATA / "salt.bin"
if not SALT.exists(): SALT.write_bytes(secrets.token_bytes(32))
P = core.Platform(str(DATA / "platform.db"), salt=SALT.read_bytes())
P.db = sqlite3.connect(str(DATA / "platform.db"), check_same_thread=False)
LOCK = threading.Lock()
DEMO = ROOT / "verify" / "demo" / "measuring_markets"
STATIC = {"/static/ds.css": ("ds.css", "text/css"),
          "/static/vendor/fonts/carlito-latin.woff2": ("vendor/fonts/carlito-latin.woff2", "font/woff2"),
          "/static/vendor/fonts/carlito-latin-ext.woff2": ("vendor/fonts/carlito-latin-ext.woff2", "font/woff2")}
E = html.escape

import ui, jobs, zipfile, io

def _cmd(d):
    a = ["bash", str(ROOT / "verify" / "run.sh"), str(d / "paper.pdf")]
    a.append(str(d / "code.zip") if (d / "code.zip").exists() else ""); a.append(str(d / "out")); return a
RUN = jobs.Runner(DATA / "jobs", _cmd, dict(os.environ, VERIFY_LEDGER=str(DATA / "ledger.jsonl")),
                  workers=int(os.environ.get("RIVENDELL_WORKERS", "1")), timeout=int(os.environ.get("RIVENDELL_JOB_TIMEOUT", str(3 * 3600))))
MAX_PDF, MAX_ZIP = int(os.environ.get("RIVENDELL_MAX_PDF_MB", "50")) * 2**20, int(os.environ.get("RIVENDELL_MAX_ZIP_MB", "500")) * 2**20
SEEN = {}  # (person, pdf sha) -> (job id, time): double-submit guard

def zip_problem(b):
    try:
        z = zipfile.ZipFile(io.BytesIO(b))
        sys.path.insert(0, str(ROOT / "verify")); import code_check
        code_check.safe_zip(z); return None
    except zipfile.BadZipFile: return "The code file is not a valid zip."
    except ValueError as e: return f"The code zip was refused: {e}."

def sign(pid): return f"{pid}.{hmac.new(TOKEN.encode(), str(pid).encode(), 'sha256').hexdigest()[:24]}"
def unsign(v):
    try:
        pid, _ = v.split("."); return int(pid) if hmac.compare_digest(sign(int(pid)), v) else None
    except Exception: return None

def jobs_of(pid):
    out = []
    for d in sorted((DATA / "jobs").glob("*"), key=lambda p: -p.stat().st_mtime) if (DATA / "jobs").exists() else []:
        try: m = json.loads((d / "meta.json").read_text())
        except Exception: continue
        if m.get("person") == pid: out.append((d, m))
    return out

def job_state(d):
    o = d / "out"; log = (d / "log.txt").read_text() if (d / "log.txt").exists() else ""
    st = jobs.read(d); has_code = (d / "code.zip").exists()
    def one(f, marker, needs=True):
        if not needs: return "skipped"
        if (o / f).exists(): return "done"
        if st["state"] in ("failed", "timeout"): return "stopped"
        if st["state"] == "queued": return "waiting"
        return "running" if marker in log else "waiting"
    s = {"math": one("math.json", "math check"), "code": one("code.json", "code check", has_code), "ref": one("referee.json", "AI referee")}
    if s["math"] == "running" and ("code check" in log or "AI referee" in log): s["math"] = "done"
    return s, st

def rd(d, n):
    p = d / n; return json.loads(p.read_text()) if p.exists() else None

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "no-referrer"); self.end_headers(); self.wfile.write(b)
    def _k(self):
        k = (parse_qs(urlparse(self.path).query).get("k") or [""])[0]
        return k if hmac.compare_digest(k, TOKEN) else None
    def _pid(self):
        c = self.headers.get("Cookie", "")
        for part in c.split(";"):
            if part.strip().startswith("rv="): return unsign(part.strip()[3:])
    def _cred(self, pid):
        with LOCK: return P.balance(pid) if pid else None
    def do_GET(self):
        k = self._k(); path = urlparse(self.path).path
        if not k: return self._send(401, "Not authorised: open the link with ?k=<token>.", "text/plain")
        if path in STATIC:
            f, t = STATIC[path]; return self._send(200, (HERE / "static" / f).read_bytes(), t)
        pid = self._pid(); cr = self._cred(pid)
        if path == "/":
            rec = []
            for d, m in jobs_of(pid)[:8] if pid else []:
                st, js = job_state(d)
                if js["state"] in ("failed", "timeout"):
                    rec.append((m.get("name", "Paper"), "Ran out of time" if js["state"] == "timeout" else "Stopped: " + js.get("reason", ""), f"/job/{d.name}?k={k}", "danger")); continue
                if js["state"] == "done":
                    sm = ui.summarize(rd(d / "out", "math.json"), rd(d / "out", "code.json"), rd(d / "out", "referee.json"))
                    rec.append((m.get("name", "Paper"), " · ".join(t for _, t, _, _ in sm), f"/job/{d.name}?k={k}", "ok"))
                else: rec.append((m.get("name", "Paper"), "Waiting in line…" if js["state"] == "queued" else "Checking now…", f"/job/{d.name}?k={k}", "accent"))
            return self._send(200, ui.home(k, cr, rec))
        if path == "/check": return self._send(200, ui.check(k, cr, pid is not None))
        if path == "/demo":
            return self._send(200, ui.result("Measuring Markets", "Example. A real stored result from an earlier run; nothing is rerun here.",
                rd(DEMO, "math.json"), rd(DEMO, "code.json"), rd(DEMO, "referee.json"), k, cr))
        if path.startswith("/job/") and path[5:].isalnum():
            d = DATA / "jobs" / path[5:]
            if (d / "meta.json").exists():
                m = json.loads((d / "meta.json").read_text()); st, js = job_state(d)
                if js["state"] in ("queued", "running"): return self._send(200, ui.progress(k, cr, st, js, d.name, m, RUN.position(d)))
                if js["state"] in ("failed", "timeout"):
                    return self._send(200, ui.stopped(k, cr, st, js, m, "\n".join((d / "log.txt").read_text().splitlines()[-30:]) if (d / "log.txt").exists() else ""))
                fee = " (fee is demo, no money moved)" if m["paid_with"] == "fee" else ""
                log = ui.E("\n".join((d / "log.txt").read_text().splitlines()[-30:]))
                return self._send(200, ui.result(m.get("name", "Your paper"), f"Checked for {ui.E(m['pseudonym'])} · paid with {ui.E(m['paid_with'])}{fee}.",
                    rd(d / "out", "math.json"), rd(d / "out", "code.json"), rd(d / "out", "referee.json"), k, cr)
                    .replace("</main>", f"<details class=card><summary><span class=status>Run log</span><span class=chev>›</span></summary><div class=body><pre>{log}</pre></div></details></main>"))
        self._send(404, "Not found", "text/plain")
    def do_POST(self):
        k = self._k()
        if not k or urlparse(self.path).path != "/submit": return self._send(401, "Not authorised", "text/plain")
        pid0 = self._pid(); cr = self._cred(pid0)
        bad = lambda msg, code=400: self._send(code, ui.problem(k, cr, msg))
        try: n = int(self.headers.get("Content-Length", 0))
        except ValueError: return bad("The upload was malformed.")
        if n > MAX_PDF + MAX_ZIP + 2**20: return bad(f"The upload is too large. Limits: PDF {MAX_PDF >> 20} MB, code zip {MAX_ZIP >> 20} MB.", 413)
        if "multipart/form-data" not in (self.headers.get("Content-Type") or ""): return bad("The upload was malformed.")
        msg = BytesParser(policy=HTTP).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + self.rfile.read(n))
        f = {}
        for p in msg.iter_parts() if msg.is_multipart() else []:
            nm = p.get_param("name", header="content-disposition"); f[nm] = (p.get_filename(), p.get_payload(decode=True) or b"")
        txt = lambda x: (f.get(x, (None, b""))[1]).decode(errors="ignore").strip()[:200]
        pdf = f.get("pdf", (None, b""))[1]; code = f.get("code", (None, b""))[1]
        if not pdf: return bad("Please choose the paper's PDF.")
        if len(pdf) > MAX_PDF: return bad(f"The PDF is larger than {MAX_PDF >> 20} MB.", 413)
        if not pdf.startswith(b"%PDF"): return bad("That file is not a PDF.")
        if subprocess.run(["pdfinfo", "-"], input=pdf, capture_output=True).returncode != 0: return bad("That PDF could not be opened. It may be damaged.")
        if code:
            if len(code) > MAX_ZIP: return bad(f"The code zip is larger than {MAX_ZIP >> 20} MB.", 413)
            zp = zip_problem(code)
            if zp: return bad(zp)
        if not (txt("ident") or pid0): return bad("Please enter your ORCID or email so credits can be tracked.")
        sha = hashlib.sha256(pdf + b"|" + hashlib.sha256(code).digest()).hexdigest()
        with LOCK:
            r = P.db.execute("SELECT id,pseudonym FROM persons WHERE id=?", (pid0,)).fetchone() if pid0 else None
            if not r:
                h = P.id_hash(txt("ident")); r = P.db.execute("SELECT id,pseudonym FROM persons WHERE id_hash=?", (h,)).fetchone()
            if not r:
                pid = P.register(txt("ident"), phd=bool(txt("phd")), institution=txt("inst") or None)
                r = P.db.execute("SELECT id,pseudonym FROM persons WHERE id=?", (pid,)).fetchone()
            pid, pseud = r
            prev = SEEN.get((pid, sha))
            if prev and time.time() - prev[1] < 600 and (DATA / "jobs" / prev[0]).exists():
                jid = prev[0]  # same files again within 10 minutes: show the first run, charge nothing
            else:
                before = P.balance(pid)
                jid = uuid.uuid4().hex[:12]; d = DATA / "jobs" / jid; d.mkdir(parents=True); (d / "paper.pdf").write_bytes(pdf)
                if code: (d / "code.zip").write_bytes(code)
                sid = P.submit(pid, hashlib.sha256(pdf).hexdigest())
                paid = P.db.execute("SELECT paid_with FROM submissions WHERE id=?", (sid,)).fetchone()[0]; P.db.commit()
                (d / "meta.json").write_text(json.dumps({"pseudonym": pseud, "paid_with": paid, "credits_before": before, "credits_after": P.balance(pid), "submission": sid, "person": pid, "name": (f.get("pdf")[0] or "paper.pdf").rsplit(".",1)[0][:80]}))
                SEEN[(pid, sha)] = (jid, time.time()); RUN.submit(d)
        self.send_response(303); self.send_header("Location", f"/job/{jid}?k={k}")
        self.send_header("Set-Cookie", f"rv={sign(pid)}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000"); self.end_headers()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    RUN.recover()
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
