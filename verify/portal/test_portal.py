"""Portal tests against a running server. Usage: test_portal.py [BASE_URL] [--e2e PACKAGE.zip PAPER.pdf]
Checks: / serves HTML, /health, /api/archive has real entries (each with an on-disk source artefact), /badge/<id>.svg is valid
SVG; with --e2e, uploads a real package + paper, polls the job to completion and checks the badge, SVG and audit certificate."""
import hashlib, json, os, sys, time, urllib.request, xml.dom.minidom
HERE = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]
BASE = a.pop(0) if a and a[0].startswith("http") else "http://127.0.0.1:%s" % open(os.path.join(HERE, "data", "portal.port")).read().strip()


def get(p, raw=False):
    r = urllib.request.urlopen(BASE + p, timeout=60); b = r.read()
    return (r.status, r.headers.get("Content-Type"), b) if raw else json.loads(b)


def post(p, data, ctype="application/json"):
    q = urllib.request.Request(BASE + p, data=data, method="POST", headers={"Content-Type": ctype})
    return json.loads(urllib.request.urlopen(q, timeout=600).read())


ok = 0
def check(c, msg):
    global ok
    print(("PASS " if c else "FAIL ") + msg, flush=True)
    if not c:
        sys.exit(1)
    ok += 1


s, ct, b = get("/", True); check(s == 200 and "text/html" in ct and b"Kanchay" in b and b"/static/app.js" in b, "/ serves the portal HTML")
h = get("/health"); check(h.get("ok") and h.get("service") == "kanchay-portal", "/health ok (disk %.1f GB free)" % h["disk_free_gb"])
arc = get("/api/archive")
check(arc["n"] >= 60 and all(os.path.exists(e["source"]) for e in arc["entries"]), "/api/archive: %d real entries, every one backed by an on-disk artefact %s" % (arc["n"], arc["counts"]))
ng = [e for e in arc["entries"] if e["id"] == "21419250"]
check(ng and ng[0]["badge"] == "KANCHAY VERIFIED" and ng[0]["shipped"]["compared"] == 492 and ng[0]["tables"]["found"] == 126, "Network Goods 21419250: 492/492 shipped + 126/126 paper tables")
s, ct, b = get("/badge/dev-21419250.svg", True)
check(s == 200 and "svg" in ct and xml.dom.minidom.parseString(b).documentElement.tagName == "svg", "/badge/dev-21419250.svg is valid SVG")
if "--e2e" in a:
    i = a.index("--e2e"); pkg, pdf = a[i + 1], a[i + 2]
    up = {}
    for kind, f in (("package", pkg), ("paper", pdf)):
        d = open(f, "rb").read()
        up[kind] = post("/api/upload?kind=%s&name=%s" % (kind, os.path.basename(f)), d, "application/octet-stream")
        check(up[kind]["sha256"] == hashlib.sha256(d).hexdigest(), "upload %s: server SHA-256 matches local (%s…)" % (kind, up[kind]["sha256"][:16]))
    j = post("/api/jobs", json.dumps({"package": up["package"]["token"], "paper": up["paper"]["token"], "repair": True,
                                     "title": os.environ.get("E2E_TITLE", ""), "doi": os.environ.get("E2E_DOI", "")}).encode())
    jid = j["job_id"]; print("job", jid, flush=True); t0 = time.time(); last = None
    while True:
        st = get("/api/jobs/" + jid)
        cur = [(x["key"], x["state"]) for x in st["stages"]]
        if cur != last:
            print("  %4ds %s" % (time.time() - t0, " ".join("%s:%s" % c for c in cur)), flush=True); last = cur
        if st["state"] in ("done", "error"):
            break
        time.sleep(5)
    check(st["state"] == "done", "job finished (%s)" % (st.get("error") or st.get("badge")))
    rep = get("/api/jobs/%s/certificate.json" % jid)
    body = {k: v for k, v in rep.items() if k != "certificate_sha256"}
    check(hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() == rep["certificate_sha256"], "audit certificate self-hash verifies")
    check(rep["submission"]["package"]["sha256"] == up["package"]["sha256"] and rep["submission"]["paper"]["sha256"] == up["paper"]["sha256"], "certificate carries the package and paper SHA-256")
    s, ct, b = get("/badge/%s.svg" % jid, True)
    check(s == 200 and rep["badge"]["label"].encode() in b and xml.dom.minidom.parseString(b), "/badge/%s.svg valid, label %s" % (jid, rep["badge"]["label"]))
    check(not os.path.exists(os.path.join("/workspace/repro/infra_v5/portal_tmp", jid)), "temporary job directory removed")
    sh, pt = rep["shipped_outputs"], rep["published_tables"]
    print("RESULT", json.dumps({"job": jid, "badge": rep["badge"]["label"], "shipped": "%s/%s" % (sh["numbers_compared"] - sh["mismatches"], sh["numbers_compared"]),
                                "tables": "%s/%s" % (pt.get("found"), pt.get("targets")), "chance": pt.get("chance_rate"), "p": pt.get("p_value"),
                                "repair_invoked": rep["repair"]["invoked"], "runtime_s": rep["runtime_seconds"],
                                "kept_bytes": sum(os.path.getsize(os.path.join(HERE, "data", "jobs", jid, f)) for f in os.listdir(os.path.join(HERE, "data", "jobs", jid)))}))
print("all %d checks passed" % ok)
