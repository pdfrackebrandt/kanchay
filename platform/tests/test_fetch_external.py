"""Streaming size-cap tests for verify/external_bench/fetch_external.py."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "verify" / "external_bench"
if str(BENCH) not in sys.path:
    sys.path.insert(0, str(BENCH))

import fetch_external as F  # noqa: E402


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _send(self, body: bytes, ctype="application/octet-stream", length=None, chunked=False):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        if chunked:
            self.send_header("Transfer-Encoding", "chunked")
        else:
            self.send_header("Content-Length", str(len(body) if length is None else length))
        self.end_headers()
        if chunked:
            # one chunk then terminator
            self.wfile.write(b"%x\r\n" % len(body) + body + b"\r\n0\r\n\r\n")
        else:
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        self.server.got_reads.append(path)
        if path == "/small":
            body = b"PK" + b"x" * 100
            self._send(body)
        elif path == "/chunked-big":
            # no useful Content-Length; stream 4 MiB
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            chunk = b"A" * (256 * 1024)
            for _ in range(16):
                self.wfile.write(b"%x\r\n" % len(chunk) + chunk + b"\r\n")
            self.wfile.write(b"0\r\n\r\n")
        elif path == "/clen-huge":
            # Advertise a huge length; fail the test if the body is read.
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(10 * 2**30))
            self.end_headers()
            self.server.clen_huge_opened = True
        elif path == "/api-small":
            self._send(b'{"ok": true}', ctype="application/json")
        else:
            self.send_response(404)
            self.end_headers()


def _serve():
    httpd = HTTPServer(("127.0.0.1", 0), _Handler)
    httpd.got_reads = []
    httpd.clen_huge_opened = False
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


class TestDownloadCaps(unittest.TestCase):
    def setUp(self):
        self.httpd = _serve()
        self.base = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = Path(self.tmp.name)

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def test_download_small_ok_and_hashed(self):
        dl = F.download(self.base + "/small", self.dest, max_bytes=1024)
        self.assertEqual(dl["status"], "ok")
        self.assertEqual(dl["bytes"], 102)
        self.assertEqual(dl["head"][:2], b"PK")
        body = Path(dl["part"]).read_bytes()
        self.assertEqual(dl["sha256"], hashlib.sha256(body).hexdigest())
        dest = F.commit_download(dl, self.dest, "zip")
        self.assertTrue(dest.exists())
        self.assertEqual(dest.read_bytes()[:2], b"PK")

    def test_chunked_body_over_cap_is_too_large_and_cleans_part(self):
        dl = F.download(self.base + "/chunked-big", self.dest, max_bytes=1024 * 1024)
        self.assertEqual(dl["status"], "too_large")
        self.assertGreater(dl["bytes"], 1024 * 1024)
        leftover = list(self.dest.glob("*.part"))
        self.assertEqual(leftover, [])

    def test_content_length_over_cap_does_not_keep_a_part(self):
        dl = F.download(self.base + "/clen-huge", self.dest, max_bytes=1024)
        self.assertEqual(dl["status"], "too_large")
        self.assertEqual(dl["bytes"], 10 * 2**30)
        leftover = list(self.dest.glob("*.part"))
        self.assertEqual(leftover, [])

    def test_get_raises_too_large(self):
        with self.assertRaises(F.TooLarge) as ctx:
            F.get(self.base + "/chunked-big", timeout=30, max_bytes=64 * 1024)
        self.assertGreater(ctx.exception.nbytes, 64 * 1024)

    def test_get_small_json(self):
        data, _, ctype, status = F.get(self.base + "/api-small", timeout=10, max_bytes=1024)
        self.assertEqual(status, 200)
        self.assertIn(b"ok", data)
        self.assertIn("json", ctype)


class TestOsfSizeAndResume(unittest.TestCase):
    def test_osf_storage_total_bytes_walks_and_stops(self):
        pages = {
            "https://api.osf.io/v2/nodes/abcde/files/osfstorage/": {
                "data": [
                    {"attributes": {"kind": "file", "size": 100}, "relationships": {}},
                    {
                        "attributes": {"kind": "folder", "name": "models"},
                        "relationships": {
                            "files": {
                                "links": {
                                    "related": {
                                        "href": "https://api.osf.io/v2/nodes/abcde/files/osfstorage/fold/"
                                    }
                                }
                            }
                        },
                    },
                ],
                "links": {"next": None},
            },
            "https://api.osf.io/v2/nodes/abcde/files/osfstorage/fold/": {
                "data": [
                    {"attributes": {"kind": "file", "size": 500}, "relationships": {}},
                    {"attributes": {"kind": "file", "size": 800}, "relationships": {}},
                ],
                "links": {"next": None},
            },
        }
        seen = []

        def get_json(url):
            seen.append(url)
            return pages[url]

        total = F.osf_storage_total_bytes("abcde", get_json=get_json)
        self.assertEqual(total, 1400)
        self.assertEqual(len(seen), 2)

        seen.clear()
        total = F.osf_storage_total_bytes("abcde", stop_after=150, get_json=get_json)
        self.assertGreater(total, 150)
        self.assertEqual(len(seen), 2)  # folder is entered, then stop after first large file

    def test_fetch_osf_precheck_skips_download(self):
        calls = {"download": 0}

        def fake_total(nid, stop_after=None, get_json=None):
            return 900 * 2**20

        real_download = F.download

        def guard(*a, **k):
            calls["download"] += 1
            return real_download(*a, **k)

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            orig_total, orig_dl = F.osf_storage_total_bytes, F.download
            try:
                F.osf_storage_total_bytes = fake_total
                F.download = guard
                got = F.fetch_osf("https://osf.io/abcde/", dest, max_bytes=500 * 2**20)
            finally:
                F.osf_storage_total_bytes = orig_total
                F.download = orig_dl
        self.assertEqual(got["status"], "too_large")
        self.assertEqual(got["note"], "osf_api_size")
        self.assertEqual(calls["download"], 0)

    def test_fetch_one_skips_recorded_too_large(self):
        rec = {"id": "pkg", "authors_package_url": "https://example.invalid/x"}
        idx = {"packages": {"pkg": {"id": "pkg", "status": "too_large", "bytes": 99}}}
        with tempfile.TemporaryDirectory() as tmp:
            row = F.fetch_one(rec, Path(tmp), idx)
        self.assertEqual(row["status"], "too_large")
        self.assertEqual(row["bytes"], 99)


if __name__ == "__main__":
    unittest.main()
