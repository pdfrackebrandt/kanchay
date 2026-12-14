"""Kanchay verification portal: standard-library HTTP server (no third-party packages). Binds 127.0.0.1:8765 by default.
Uploads stream to disk with a running SHA-256; one job at a time runs engine.py in a child process (resource gate mirrors
the b6c runner: waits while free disk < 6 GB or MemAvailable < 3 GB)."""
import hashlib, html, json, os, queue, re, shutil, subprocess, sys, threading, time, uuid
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import archive as A  # noqa: E402
import badge as B  # noqa: E402
import engine as E  # noqa: E402
STATIC = os.path.join(HERE, "static"); FONTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "site", "fonts")
UP = os.path.join(E.TMP_ROOT, "uploads"); os.makedirs(UP, exist_ok=True); os.makedirs(E.JOBS, exist_ok=True)
MAX = {"package": 1024 ** 3, "paper": 80 * 1024 ** 2}
Q = queue.Queue(); CUR = {"job": None}; ARC = {"t": 0, "v": None}; LOCK = threading.Lock()
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".woff2": "font/woff2", ".svg": "image/svg+xml", ".json": "application/json"}


def free():
    st = os.statvfs("/"); disk = st.f_bavail * st.f_frsize / 1e9
    mem = next(int(l.split()[1]) for l in open("/proc/meminfo") if l.startswith("MemAvailable")) / 1024
    return round(disk, 2), round(mem)


def worker():
    while True:
        jid = Q.get(); CUR["job"] = jid
        try:
            while True:
                d, m = free()
                if d >= 6 and m >= 3000:
                    break
                _detail(jid, "waiting for resources (disk %.1f GB, RAM %d MB free)" % (d, m)); time.sleep(30)
            subprocess.run([sys.executable, os.path.join(HERE, "engine.py"), "run", jid], cwd=HERE)
        finally:
            CUR["job"] = None


def _detail(jid, msg):
    p = os.path.join(E.JOBS, jid, "status.json")
    if os.path.exists(p):
        s = json.load(open(p)); s["waiting"] = msg; json.dump(s, open(p, "w"))


def archive():
    with LOCK:
        if time.time() - ARC["t"] > 60:
            ARC["v"] = A.build(); ARC["t"] = time.time()
        return ARC["v"]


def find_record(key):
    """job id -> report.json; archive key -> archive entry"""
    p = os.path.join(E.JOBS, key, "report.json")
    if re.fullmatch(r"\d{12}", key) and os.path.exists(p):
        r = json.load(open(p)); return {"kind": "job", "badge": r["badge"]["label"], "report": r}
    for e in archive()["entries"]:
        if e["key"] == key:
            return {"kind": "archive", "badge": e["badge"], "entry": e}
    return None


class H(BaseHTTPRequestHandler):
    server_version = "Kanchay/5.2"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json", extra=None):
        b = body if isinstance(body, bytes) else (json.dumps(body, indent=1) if not isinstance(body, str) else body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def file(self, path):
        if not os.path.isfile(path):
            return self.send(404, {"error": "not found"})
        self.send(200, open(path, "rb").read(), MIME.get(os.path.splitext(path)[1], "application/octet-stream"))

    def do_GET(self):
        u = urlparse(self.path); p = u.path
        if p in ("/", "/index.html", "/archive", "/upload") or p.startswith(("/verify/", "/archive/verify/")):
            return self.file(os.path.join(STATIC, "index.html"))
        if p.startswith("/static/") and "/.." not in p:
            return self.file(os.path.join(STATIC, os.path.basename(p)))
        if p.startswith("/fonts/") and "/.." not in p:
            return self.file(os.path.join(FONTS, os.path.basename(p)))
        if p == "/health":
            d, m = free()
            return self.send(200, {"ok": True, "service": "kanchay-portal", "engine": "Kanchay v5.2", "disk_free_gb": d, "mem_available_mb": m,
                                   "running_job": CUR["job"], "queued": Q.qsize(), "jobs": len(os.listdir(E.JOBS))})
        if p == "/api/archive":
            return self.send(200, archive())
        if p == "/api/jobs":
            out = []
            for j in sorted(os.listdir(E.JOBS), reverse=True)[:50]:
                sp = os.path.join(E.JOBS, j, "status.json")
                if os.path.exists(sp):
                    s = json.load(open(sp)); mt = json.load(open(os.path.join(E.JOBS, j, "meta.json")))
                    out.append({"job_id": j, "state": s.get("state"), "badge": s.get("badge"), "title": mt.get("title"), "created_utc": mt.get("created_utc")})
            return self.send(200, {"jobs": out})
        m = re.fullmatch(r"/api/jobs/(\d{12})(/certificate\.json)?", p)
        if m:
            d = os.path.join(E.JOBS, m.group(1))
            if not os.path.isdir(d):
                return self.send(404, {"error": "no such job"})
            if m.group(2):
                rp = os.path.join(d, "report.json")
                if not os.path.exists(rp):
                    return self.send(409, {"error": "not finished"})
                return self.send(200, open(rp, "rb").read(), "application/json",
                                 {"Content-Disposition": 'attachment; filename="kanchay-certificate-%s.json"' % m.group(1)})
            s = json.load(open(os.path.join(d, "status.json")))
            mt = json.load(open(os.path.join(d, "meta.json")))
            s["submission"] = {"title": mt.get("title"), "doi": mt.get("doi"), "repair": mt.get("repair"),
                               "package": {k: mt["package"][k] for k in ("name", "bytes", "sha256")},
                               "paper": {k: mt["paper"][k] for k in ("name", "bytes", "sha256")} if mt.get("paper") else None}
            rp = os.path.join(d, "report.json")
            if os.path.exists(rp):
                s["report"] = json.load(open(rp))
            return self.send(200, s)
        m = re.fullmatch(r"/api/record/([A-Za-z0-9-]+)", p)
        if m:
            r = find_record(m.group(1))
            return self.send(200, r) if r else self.send(404, {"error": "not found"})
        m = re.fullmatch(r"/badge/([A-Za-z0-9-]+)\.svg", p)
        if m:
            r = find_record(m.group(1))
            if not r:
                st = os.path.join(E.JOBS, m.group(1), "status.json")
                if os.path.exists(st):
                    return self.send(200, B.svg("IN PROGRESS"), "image/svg+xml")
                return self.send(404, {"error": "not found"})
            return self.send(200, B.svg(r["badge"]), "image/svg+xml", {"Cache-Control": "max-age=300"})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path); qs = parse_qs(u.query)
        if u.path == "/api/upload":
            kind = (qs.get("kind") or [""])[0]
            name = re.sub(r"[^A-Za-z0-9._ -]", "_", (qs.get("name") or ["upload"])[0])[:120]
            if kind not in MAX:
                return self.send(400, {"error": "kind must be package or paper"})
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX[kind]:
                return self.send(413, {"error": "file must be 1 byte to %d MB" % (MAX[kind] // 1024 ** 2)})
            if free()[0] < 6.5 + n / 1e9:
                return self.send(507, {"error": "server disk is full right now; try later"})
            tok = uuid.uuid4().hex; path = os.path.join(UP, tok); h = hashlib.sha256(); left = n; head = b""
            with open(path, "wb") as f:
                while left:
                    b = self.rfile.read(min(left, 1 << 20))
                    if not b:
                        break
                    if not head:
                        head = b[:5]
                    h.update(b); f.write(b); left -= len(b)
            if left or (kind == "package" and not head.startswith(b"PK")) or (kind == "paper" and not head.startswith(b"%PDF")):
                os.remove(path)
                return self.send(400, {"error": "incomplete upload" if left else ("not a .zip file" if kind == "package" else "not a PDF")})
            json.dump({"kind": kind, "name": name, "bytes": n, "sha256": h.hexdigest(), "path": path}, open(path + ".json", "w"))
            return self.send(200, {"token": tok, "sha256": h.hexdigest(), "bytes": n, "name": name})
        if u.path == "/api/jobs":
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad JSON"})
            def tok(t):
                if not t or not re.fullmatch(r"[0-9a-f]{32}", t) or not os.path.exists(os.path.join(UP, t + ".json")):
                    return None
                return json.load(open(os.path.join(UP, t + ".json")))
            pk, pp = tok(body.get("package")), tok(body.get("paper"))
            if not pk or pk["kind"] != "package":
                return self.send(400, {"error": "upload a replication package (.zip) first"})
            if body.get("paper") and (not pp or pp["kind"] != "paper"):
                return self.send(400, {"error": "paper upload not found"})
            jid = "9%011d" % (int(time.time() * 1000) % 10 ** 11)
            while os.path.exists(os.path.join(E.JOBS, jid)):
                jid = str(int(jid) + 1)
            os.makedirs(os.path.join(E.JOBS, jid))
            meta = {"job_id": jid, "created_utc": E.now(), "title": str(body.get("title") or "")[:300], "doi": str(body.get("doi") or "")[:200],
                    "repair": bool(body.get("repair")), "package": pk, "paper": pp}
            json.dump(meta, open(os.path.join(E.JOBS, jid, "meta.json"), "w"), indent=1)
            for t in (body.get("package"), body.get("paper")):
                if t and os.path.exists(os.path.join(UP, t + ".json")):
                    os.remove(os.path.join(UP, t + ".json"))
            j = E.Job(jid); j.save(); Q.put(jid)
            return self.send(201, {"job_id": jid, "queued_behind": Q.qsize() - 1 + (1 if CUR["job"] else 0)})
        return self.send(404, {"error": "not found"})


def main():
    # restart: re-queue unfinished jobs; drop orphan uploads older than a day
    for j in sorted(os.listdir(E.JOBS)):
        sp = os.path.join(E.JOBS, j, "status.json")
        if os.path.exists(sp) and json.load(open(sp)).get("state") in ("queued", "running"):
            Q.put(j)
    for f in os.listdir(UP):
        if time.time() - os.path.getmtime(os.path.join(UP, f)) > 86400:
            os.remove(os.path.join(UP, f))
    threading.Thread(target=worker, daemon=True).start()
    host, port = os.environ.get("PORTAL_HOST", "127.0.0.1"), int(os.environ.get("PORTAL_PORT", "8765"))
    for p in ([port] if os.environ.get("PORTAL_PORT") else range(port, port + 10)):  # 8765 may be held by another local preview
        try:
            srv = ThreadingHTTPServer((host, p), H); break
        except OSError:
            continue
    else:
        sys.exit("no free port")
    open(os.path.join(HERE, "data", "portal.port"), "w").write(str(p))
    print("Kanchay portal on http://%s:%d" % (host, p), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
