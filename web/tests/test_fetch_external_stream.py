"""fetch_external streams payloads to disk and caps size (13 Nov 2026 OOM fix)."""
import http.server, socketserver, sys, threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "verify" / "external_bench"))
import fetch_external as F  # noqa: E402


@pytest.fixture()
def server(tmp_path):
    root = tmp_path / "srv"
    root.mkdir()
    (root / "big.bin").write_bytes(b"x" * 300_000)
    (root / "pkg.zip").write_bytes(b"PK" + b"\0" * 5000)

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(root), **k)

        def log_message(self, *a):
            pass

    srv = socketserver.TCPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield "http://127.0.0.1:%d" % srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def test_download_streams_and_commits(server, tmp_path):
    d = tmp_path / "out"
    dl = F.download(server + "/pkg.zip", d)
    assert dl["status"] == "ok" and dl["bytes"] == 5002 and dl["head"][:2] == b"PK"
    dest = F.commit_download(dl, d, "zip")
    assert dest.read_bytes()[:2] == b"PK"
    assert [p.name for p in d.iterdir()] == ["download.zip"]


def test_download_too_large_leaves_nothing(server, tmp_path):
    d = tmp_path / "out"
    dl = F.download(server + "/big.bin", d, max_bytes=100_000)
    assert dl["status"] == "too_large" and dl["bytes"] >= 100_000
    assert list(d.iterdir()) == []


def test_get_is_capped(server):
    with pytest.raises(F.TooLarge):
        F.get(server + "/big.bin", max_bytes=1000)
    data, *_ = F.get(server + "/pkg.zip")
    assert len(data) == 5002
