#!/usr/bin/env python3
"""Fetch pre-registered public packages, record hashes and licences.

Read-only, no accounts. Login walls are recorded and skipped. Payloads
are written only to a box-local cache (default
/workspace/ecc-jobs/rivendell_external/packages). Git sees the index,
not the files, unless a licence clearly allows redistribution and a
later step copies a tiny public extract.

Public Dataverse deposits are fetched through the dataset zip API, not
the landing page. Public Zenodo records are fetched through the files
API. Neither call uses an account or token.

Usage:
  python3 verify/external_bench/fetch_external.py [index.json]
"""
from __future__ import annotations

import hashlib, json, os, re, ssl, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CACHE = Path(os.environ.get(
    "EXTERNAL_CACHE", "/workspace/ecc-jobs/rivendell_external/packages"))
DEFAULT_INDEX = Path(os.environ.get(
    "EXTERNAL_INDEX", str(DEFAULT_CACHE.parent / "FETCH_INDEX.json")))
UA = "RivendellValidationBot/0.1 (read-only public replication packages; no account)"
LOGIN_HINTS = (
    "sign in", "sign-in", "log in", "log-in", "login", "create an account",
    "authenticate", "sso", "shibboleth",
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_manifest():
    man = json.loads((HERE / "manifest_v1.json").read_text())
    labels = json.loads((HERE / "labels_v1.json").read_text())
    by = {x["package_id"]: x for x in labels["labels"]}
    return man, by


# Payloads stream to disk in chunks; nothing larger than SMALL_MAX is ever held
# in memory. A whole-body r.read() of a multi-GB OSF zip OOM-killed the v2
# expansion three times on 13 Nov 2026.
CHUNK = 1 << 20
SMALL_MAX = int(os.environ.get("EXTERNAL_SMALL_MAX", str(64 * 2 ** 20)))
PAYLOAD_MAX = int(os.environ.get("EXTERNAL_PAYLOAD_MAX", str(2 * 2 ** 30)))
HEAD = 8192


class TooLarge(Exception):
    def __init__(self, nbytes, cap, final=None, status=None):
        super().__init__("payload over cap: %s > %s bytes" % (nbytes, cap))
        self.nbytes, self.cap, self.final, self.status = nbytes, cap, final, status


def _open(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    ctx = ssl.create_default_context()
    return urllib.request.urlopen(req, timeout=timeout, context=ctx)


def get(url, timeout=120, max_bytes=None):
    """Small in-memory GET (API JSON, landing pages). Capped; raises TooLarge."""
    cap = SMALL_MAX if max_bytes is None else max_bytes
    with _open(url, timeout) as r:
        final, ctype = r.geturl(), r.headers.get("Content-Type", "")
        status = getattr(r, "status", 200)
        clen = r.headers.get("Content-Length")
        if clen and clen.isdigit() and int(clen) > cap:
            raise TooLarge(int(clen), cap, final, status)
        buf = bytearray()
        while True:
            chunk = r.read(CHUNK)
            if not chunk:
                break
            buf += chunk
            if len(buf) > cap:
                raise TooLarge(len(buf), cap, final, status)
        return bytes(buf), final, ctype, status


def download(url, dest_dir: Path, timeout=300, max_bytes=None):
    """Stream url to dest_dir/download.part. Returns a dict with head bytes,
    sha256, size and the .part path; status 'too_large' (part removed) when the
    body exceeds max_bytes (default PAYLOAD_MAX, 2 GiB on disk)."""
    cap = PAYLOAD_MAX if max_bytes is None else max_bytes
    dest_dir.mkdir(parents=True, exist_ok=True)
    fd, part = tempfile.mkstemp(dir=str(dest_dir), prefix="download.", suffix=".part")
    os.close(fd)
    part = Path(part)
    h = hashlib.sha256()
    n = 0
    head = b""
    try:
        with _open(url, timeout) as r:
            final, ctype = r.geturl(), r.headers.get("Content-Type", "")
            status = getattr(r, "status", 200)
            clen = r.headers.get("Content-Length")
            if clen and clen.isdigit() and int(clen) > cap:
                part.unlink(missing_ok=True)
                return {"status": "too_large", "http": status, "final_url": final,
                        "content_type": ctype, "bytes": int(clen), "cap_bytes": cap}
            with open(part, "wb") as fh:
                while True:
                    chunk = r.read(CHUNK)
                    if not chunk:
                        break
                    n += len(chunk)
                    if n > cap:
                        fh.close()
                        part.unlink(missing_ok=True)
                        return {"status": "too_large", "http": status, "final_url": final,
                                "content_type": ctype, "bytes": n, "cap_bytes": cap}
                    if len(head) < HEAD:
                        head += chunk[:HEAD - len(head)]
                    h.update(chunk)
                    fh.write(chunk)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    return {"status": "ok", "http": status, "final_url": final, "content_type": ctype,
            "head": head, "sha256": h.hexdigest(), "bytes": n, "part": part}


def commit_download(dl: dict, dest_dir: Path, ext: str):
    dest = dest_dir / f"download.{ext}"
    Path(dl["part"]).replace(dest)
    return dest


def discard_download(dl: dict):
    if dl and dl.get("part"):
        Path(dl["part"]).unlink(missing_ok=True)


def looks_like_login(url: str, body: bytes, ctype: str) -> bool:
    u = (url or "").lower()
    if any(s in u for s in ("/login", "/signin", "/sign-in", "cas/login", "oauth")):
        return True
    if "text/html" in (ctype or "").lower():
        text = body[:8000].decode("utf-8", "replace").lower()
        if sum(h in text for h in LOGIN_HINTS) >= 2 and (
            "password" in text or "create an account" in text or "sign in" in text
        ):
            return True
    return False


def dataverse_pid(url: str):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    pid = (q.get("persistentId") or [None])[0]
    if pid:
        return urllib.parse.unquote(pid)
    m = re.search(r"(doi:10\.\d+/DVN/\w+)", urllib.parse.unquote(url), re.I)
    return m.group(1) if m else None


def dataverse_zip_url(url: str):
    pid = dataverse_pid(url)
    if not pid:
        return None
    host = urllib.parse.urlparse(url).netloc or "dataverse.harvard.edu"
    return f"https://{host}/api/access/dataset/:persistentId/?persistentId={urllib.parse.quote(pid, safe=':/.')}"


def zenodo_record_id(url: str):
    m = re.search(r"zenodo\.org/records/(\d+)|10\.5281/zenodo\.(\d+)", url or "", re.I)
    if not m:
        return None
    return m.group(1) or m.group(2)


def load_index(path: Path):
    if path.exists():
        return json.loads(path.read_text())
    return {"packages": {}}


def save_index(path: Path, idx: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(idx, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def write_payload(dest_dir: Path, data: bytes, ext: str):
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"download.{ext}"
    dest.write_bytes(data)
    return dest


def guess_ext(final: str, ctype: str, data: bytes):
    if data[:2] == b"PK" or "zip" in (ctype or "") or (final or "").lower().endswith(".zip"):
        return "zip"
    if data[:4] == b"%PDF" or "pdf" in (ctype or ""):
        return "pdf"
    if "json" in (ctype or ""):
        return "json"
    if "html" in (ctype or "") or data[:15].lower().startswith(b"<!doctype") or data[:6].lower().startswith(b"<html"):
        return "html"
    return "bin"


def fetch_dataverse(url: str, dest_dir: Path):
    zurl = dataverse_zip_url(url)
    if not zurl:
        return None
    dl = download(zurl, dest_dir, timeout=300)
    if dl["status"] == "too_large":
        return dict(dl, api_url=zurl, source="dataverse_public_api")
    final, ctype, status, data = dl["final_url"], dl["content_type"], dl["http"], dl["head"]
    if looks_like_login(final, data, ctype):
        discard_download(dl)
        return {"status": "login_required", "http": status, "final_url": final,
                "content_type": ctype, "api_url": zurl}
    ext = guess_ext(final, ctype, data)
    if ext == "html":
        discard_download(dl)
        return {"status": "landing_page", "http": status, "final_url": final,
                "content_type": ctype, "api_url": zurl, "note": "Dataverse API returned HTML"}
    dest = commit_download(dl, dest_dir, ext)
    return {
        "status": "downloaded",
        "http": status,
        "final_url": final,
        "api_url": zurl,
        "content_type": ctype,
        "sha256": dl["sha256"],
        "bytes": dl["bytes"],
        "path": str(dest),
        "source": "dataverse_public_api",
    }


def fetch_zenodo(url: str, dest_dir: Path):
    rec = zenodo_record_id(url)
    if not rec:
        return None
    api = f"https://zenodo.org/api/records/{rec}"
    data, final, ctype, status = get(api, timeout=90)
    meta = json.loads(data.decode())
    files = meta.get("files") or []
    if not files:
        return {"status": "no_files", "final_url": final, "api_url": api, "http": status}
    # Prefer a single zip; otherwise the largest file.
    def fscore(f):
        key = (f.get("key") or "").lower()
        return (0 if key.endswith(".zip") else 1, -(f.get("size") or 0))
    files = sorted(files, key=fscore)
    f = files[0]
    href = (f.get("links") or {}).get("content") or (f.get("links") or {}).get("self")
    if not href:
        return {"status": "no_files", "final_url": final, "api_url": api, "http": status}
    dl = download(href, dest_dir, timeout=300)
    if dl["status"] == "too_large":
        return dict(dl, api_url=href, source="zenodo_public_api", zenodo_file=f.get("key"))
    ffinal, fctype, fstatus, blob = dl["final_url"], dl["content_type"], dl["http"], dl["head"]
    if looks_like_login(ffinal, blob, fctype):
        discard_download(dl)
        return {"status": "login_required", "http": fstatus, "final_url": ffinal,
                "content_type": fctype, "api_url": href}
    ext = guess_ext(ffinal, fctype, blob)
    dest = commit_download(dl, dest_dir, ext if ext != "html" else "bin")
    lic = None
    try:
        lic = ((meta.get("metadata") or {}).get("license") or {}).get("id")
    except Exception:
        lic = None
    return {
        "status": "downloaded",
        "http": fstatus,
        "final_url": ffinal,
        "api_url": href,
        "content_type": fctype,
        "sha256": dl["sha256"],
        "bytes": dl["bytes"],
        "path": str(dest),
        "licence": lic,
        "source": "zenodo_public_api",
        "zenodo_file": f.get("key"),
        "zenodo_n_files": len(files),
    }


def osf_node_id(url: str):
    m = re.search(r"osf\.io/([a-z0-9]{5,10})(?:/|$|\?)", url or "", re.I)
    if m:
        return m.group(1).lower()
    m = re.search(r"10\.17605/OSF\.IO/([A-Z0-9]+)", url or "", re.I)
    return m.group(1).lower() if m else None


def osf_storage_total_bytes(nid, stop_after=None, get_json=None):
    """Sum public osfstorage file sizes. Stops early once stop_after is exceeded.

    get_json is a test hook: url -> parsed JSON:API document.
    """
    if get_json is None:
        def get_json(url):
            data, _, _, _ = get(url, timeout=90)
            return json.loads(data.decode())
    total = 0

    def walk(url):
        nonlocal total
        while url:
            if stop_after is not None and total > stop_after:
                return
            payload = get_json(url)
            for f in payload.get("data") or []:
                a = f.get("attributes") or {}
                if a.get("kind") == "file":
                    total += int(a.get("size") or 0)
                else:
                    href = (
                        ((f.get("relationships") or {}).get("files") or {})
                        .get("links", {}).get("related", {}).get("href")
                    )
                    if href:
                        walk(href)
                if stop_after is not None and total > stop_after:
                    return
            url = (payload.get("links") or {}).get("next")

    walk("https://api.osf.io/v2/nodes/%s/files/osfstorage/" % nid)
    return total


def fetch_osf(url: str, dest_dir: Path, max_bytes: int = 500 * 2 ** 20):
    """Public OSF storage zip. No account. Caps size so a huge node is not pulled."""
    nid = osf_node_id(url)
    if not nid:
        return None
    try:
        total = osf_storage_total_bytes(nid, stop_after=max_bytes)
        if total > max_bytes:
            return {"status": "too_large", "bytes": total, "cap_bytes": max_bytes,
                    "source": "osf_public_zip", "osf_node": nid, "note": "osf_api_size"}
    except Exception:
        pass
    zurl = f"https://files.osf.io/v1/resources/{nid}/providers/osfstorage/?zip="
    dest_dir.mkdir(parents=True, exist_ok=True)
    dl = download(zurl, dest_dir, timeout=180, max_bytes=max_bytes)
    if dl["status"] == "too_large":
        return dict(dl, api_url=zurl, source="osf_public_zip")
    final, ctype, status, data = dl["final_url"], dl["content_type"], dl["http"], dl["head"]
    if looks_like_login(final, data, ctype):
        discard_download(dl)
        return {"status": "login_required", "http": status, "final_url": final,
                "api_url": zurl, "content_type": ctype, "source": "osf_public_zip"}
    if data[:2] != b"PK" and data[:4] != b"%PDF":
        discard_download(dl)
        return {"status": "landing_page", "http": status, "final_url": final,
                "api_url": zurl, "content_type": ctype, "source": "osf_public_zip"}
    ext = "zip" if data[:2] == b"PK" else guess_ext(final, ctype, data)
    dest = commit_download(dl, dest_dir, ext)
    return {
        "status": "downloaded",
        "http": status,
        "final_url": final,
        "api_url": zurl,
        "content_type": ctype,
        "sha256": dl["sha256"],
        "bytes": dl["bytes"],
        "path": str(dest),
        "source": "osf_public_zip",
        "osf_node": nid,
    }



def fetch_one(rec, cache: Path, idx: dict):
    pid = rec["id"]
    url = rec.get("authors_package_url")
    row = idx["packages"].get(pid, {"id": pid, "url": url, "status": "pending"})
    if row.get("status") in {"downloaded", "login_required", "no_url", "too_large"}:
        return row
    if not url:
        row.update({"status": "no_url", "note": rec.get("notes")})
        return row
    dest_dir = cache / pid
    try:
        if "dataverse." in url or "persistentId=" in url:
            got = fetch_dataverse(url, dest_dir)
            if got:
                row.update(got)
                if rec.get("licence"):
                    row.setdefault("licence", rec.get("licence"))
                return row
        if "zenodo" in url:
            got = fetch_zenodo(url, dest_dir)
            if got:
                row.update(got)
                return row
        if osf_node_id(url):
            got = fetch_osf(url, dest_dir)
            if got:
                row.update(got)
                return row
        dl = download(url, dest_dir, timeout=90)
        if dl["status"] == "too_large":
            row.update({k: v for k, v in dl.items() if k not in ("head", "part")})
            return row
        data, final, ctype, status = dl["head"], dl["final_url"], dl["content_type"], dl["http"]
    except urllib.error.HTTPError as e:
        body = e.read() if e.fp else b""
        final = e.geturl() if hasattr(e, "geturl") else url
        if e.code in (401, 403) or looks_like_login(final, body, e.headers.get("Content-Type", "")):
            row.update({"status": "login_required", "http": e.code, "final_url": final})
            return row
        row.update({"status": f"http_{e.code}", "final_url": final})
        return row
    except Exception as e:
        row.update({"status": f"error:{type(e).__name__}", "error": str(e)[:300]})
        return row
    if looks_like_login(final, data, ctype):
        discard_download(dl)
        row.update({"status": "login_required", "http": status, "final_url": final,
                    "content_type": ctype})
        return row
    # If a generic GET landed on Dataverse/Zenodo HTML, try the public APIs.
    if "dataverse." in (final or url) or "persistentId=" in (final or url):
        got = fetch_dataverse(final or url, dest_dir)
        if got and got.get("status") == "downloaded":
            discard_download(dl)
            row.update(got)
            return row
    if "zenodo" in (final or url):
        got = fetch_zenodo(final or url, dest_dir)
        if got and got.get("status") == "downloaded":
            discard_download(dl)
            row.update(got)
            return row
    ext = guess_ext(final, ctype, data)
    dest = commit_download(dl, dest_dir, ext)
    row.update({
        "status": "downloaded" if ext != "html" else "landing_page",
        "http": status,
        "final_url": final,
        "content_type": ctype,
        "sha256": dl["sha256"],
        "bytes": dl["bytes"],
        "path": str(dest),
        "licence": rec.get("licence"),
    })
    return row


def main():
    cache = DEFAULT_CACHE
    index_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_INDEX
    cache.mkdir(parents=True, exist_ok=True)
    man, labels = load_manifest()
    idx = load_index(index_path)
    idx.setdefault("packages", {})
    idx["manifest_sha256"] = (HERE / "manifest_v1.sha256").read_text().split()[0]
    idx["labels_sha256"] = (HERE / "labels_v1.sha256").read_text().split()[0]
    pkgs = man["packages"]
    pkgs = sorted(pkgs, key=lambda r: (0 if r.get("label_id") else 1, r["id"]))
    for rec in pkgs:
        if Path("/workspace/ecc-jobs/rivendell_external/STOP").exists():
            break
        print(f"{rec['id']} {rec.get('authors_package_url')}", flush=True)
        row = fetch_one(rec, cache, idx)
        row["id"] = rec["id"]
        row["url"] = rec.get("authors_package_url")
        idx["packages"][rec["id"]] = row
        save_index(index_path, idx)
        print(f"  {row.get('status')} {row.get('bytes') or ''}", flush=True)
        time.sleep(0.2)
    from collections import Counter
    print("STATUS", Counter(v.get("status") for v in idx["packages"].values()))


if __name__ == "__main__":
    main()
