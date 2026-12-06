"""Minimal HTTP API for verify/run.sh: paper in, structured result out. See INTEGRATION.md."""
import hashlib, ipaddress, json, os, shutil, socket, subprocess, sys, threading, time, urllib.parse, urllib.request, uuid, zipfile
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("KANCHAY_DATA", "/tmp/kanchay-api")); DATA.mkdir(parents=True, exist_ok=True)
TIMEOUT = int(os.environ.get("KANCHAY_JOB_TIMEOUT", str(3 * 3600)))
MAX_BYTES = int(os.environ.get("KANCHAY_MAX_MB", "500")) * 2**20
SEM = threading.Semaphore(int(os.environ.get("KANCHAY_WORKERS", "1")))
URL_HOSTS = {h.strip().lower() for h in os.environ.get("KANCHAY_URL_HOSTS", "").split(",") if h.strip()}
ALLOW_PRIVATE = os.environ.get("KANCHAY_ALLOW_PRIVATE_URLS") == "1"
sys.path.insert(0, str(ROOT / "verify"))
import code_check


def _version():
    if os.environ.get("KANCHAY_VERSION"): return os.environ["KANCHAY_VERSION"]
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", "HEAD"], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception: return None


VERSION = _version()
CODE_MAP = {"reproduced": "replicated", "partial": "partial", "failed": "failed", "not-runnable": "could-not-run"}
app = FastAPI(title="Kanchay verify API", version="0.1.0")


def _check_url(url):
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("https", "http") or not u.hostname:
        raise HTTPException(400, "only http(s) URLs are accepted")
    if URL_HOSTS and u.hostname.lower() not in URL_HOSTS:
        raise HTTPException(400, "URL host not in KANCHAY_URL_HOSTS")
    if not ALLOW_PRIVATE:
        for info in socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80)):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                raise HTTPException(400, "URL resolves to a private address")


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_CheckedRedirect)


def _fetch(url, dest):
    _check_url(url)
    with _OPENER.open(url, timeout=120) as r, open(dest, "wb") as f:
        n = 0
        while chunk := r.read(1 << 20):
            n += len(chunk)
            if n > MAX_BYTES: raise HTTPException(413, "download too large")
            f.write(chunk)


def _save(upload, dest):
    n = 0
    with open(dest, "wb") as f:
        while chunk := upload.file.read(1 << 20):
            n += len(chunk)
            if n > MAX_BYTES: raise HTTPException(413, "upload too large")
            f.write(chunk)


def lean_summary(math):
    if not math: return {"status": "not-run", "statements": []}
    st = [{"label": s.get("label"), "status": s.get("status"),
           "lean_status": (s.get("lean") or {}).get("status")} for s in math.get("statements", [])]
    if any(s["status"] in ("failed", "conflict") for s in st): status = "fail"
    elif any(s["lean_status"] == "verified" for s in st): status = "pass"
    else: status = "none"
    return {"status": status, "statements": st}


def summarize(job, report):
    code = report.get("code") or {}
    rep = {"status": CODE_MAP.get(code.get("verdict"), "not-run") if code else "not-run",
           "numbers_compared": code.get("numbers_compared"), "mismatches": code.get("mismatches"),
           "wall_seconds": code.get("wall_seconds"), "why": code.get("why"),
           "basis": "regenerated numbers vs the outputs shipped in the package (rtol 1e-6), not vs the paper's tables"}
    meta = code.get("metamorphic") if isinstance(code.get("metamorphic"), dict) else {}
    rep["checks"] = {"tier": code.get("tier"), "metamorphic": meta.get("status"),
                     "known_truth": (code.get("known_truth") or {}).get("status"),
                     "hygiene_issues": len((code.get("hygiene") or {}).get("issues", []))}
    return {"job_id": job["job_id"], "status": "done", "paper_sha256": report.get("pdf_sha256"), "code_version": VERSION,
            "lean": lean_summary(report.get("math")), "replication": rep,
            "ai_opinion": {"calibrated": False, "mean": (report.get("referee") or {}).get("mean")},
            "logs": f"/v1/checks/{job['job_id']}/log", "report": f"/v1/checks/{job['job_id']}/report"}


def _run(job_id, env_extra):
    d = DATA / job_id; meta = json.loads((d / "job.json").read_text())
    with SEM:
        meta.update(status="running", started=time.time()); (d / "job.json").write_text(json.dumps(meta))
        cmd = ["bash", str(ROOT / "verify" / "run.sh"), str(d / "paper.pdf"),
               str(d / "code.zip") if (d / "code.zip").exists() else "", str(d / "out")]
        env = dict(os.environ, **env_extra)
        try:
            with open(d / "log.txt", "wb") as log:
                rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, timeout=TIMEOUT).returncode
            rp = d / "out" / "report.json"
            if rc == 0 and rp.exists():
                meta.update(status="done", result=summarize(meta, json.loads(rp.read_text())))
            else:
                meta.update(status="error", error=f"run.sh exit {rc}")
        except subprocess.TimeoutExpired:
            meta.update(status="error", error="timeout")
        meta["finished"] = time.time(); (d / "job.json").write_text(json.dumps(meta))


@app.post("/v1/checks", status_code=202)
def create_check(paper: Optional[UploadFile] = File(None), paper_url: Optional[str] = Form(None),
                 code: Optional[UploadFile] = File(None), code_url: Optional[str] = Form(None),
                 skip_math: bool = Form(False), skip_referee: bool = Form(True)):
    if not paper and not paper_url: raise HTTPException(400, "send paper (PDF) or paper_url")
    job_id = uuid.uuid4().hex; d = DATA / job_id; d.mkdir()
    try:
        _save(paper, d / "paper.pdf") if paper else _fetch(paper_url, d / "paper.pdf")
        if code: _save(code, d / "code.zip")
        elif code_url: _fetch(code_url, d / "code.zip")
    except Exception:
        shutil.rmtree(d, ignore_errors=True); raise
    if not (d / "paper.pdf").read_bytes()[:5] == b"%PDF-":
        shutil.rmtree(d, ignore_errors=True); raise HTTPException(400, "paper is not a PDF")
    if (d / "code.zip").exists():
        try:
            with zipfile.ZipFile(d / "code.zip") as z: code_check.safe_zip(z)
        except (zipfile.BadZipFile, ValueError) as e:
            shutil.rmtree(d, ignore_errors=True); raise HTTPException(400, f"code zip refused: {e}")
    meta = {"job_id": job_id, "status": "queued", "created": time.time(),
            "paper_sha256": hashlib.sha256((d / "paper.pdf").read_bytes()).hexdigest()}
    (d / "job.json").write_text(json.dumps(meta))
    env = {"VERIFY_SKIP_MATH": "1" if skip_math else "0", "VERIFY_SKIP_REFEREE": "1" if skip_referee else "0"}
    threading.Thread(target=_run, args=(job_id, env), daemon=True).start()
    return {"job_id": job_id, "status": "queued", "poll": f"/v1/checks/{job_id}"}


def _job(job_id):
    p = DATA / job_id / "job.json"
    if not job_id.isalnum() or not p.exists(): raise HTTPException(404, "no such job")
    return json.loads(p.read_text())


@app.get("/v1/checks/{job_id}")
def get_check(job_id: str):
    m = _job(job_id)
    return m.get("result") or {k: m.get(k) for k in ("job_id", "status", "paper_sha256", "error")}


@app.get("/v1/checks/{job_id}/log", response_class=PlainTextResponse)
def get_log(job_id: str):
    _job(job_id); p = DATA / job_id / "log.txt"
    return p.read_text(errors="replace") if p.exists() else ""


@app.get("/v1/checks/{job_id}/report")
def get_report(job_id: str):
    _job(job_id); p = DATA / job_id / "out" / "report.json"
    if not p.exists(): raise HTTPException(404, "report not ready")
    return json.loads(p.read_text())


@app.get("/healthz")
def healthz(): return {"ok": True}
