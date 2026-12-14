"""Re-fetch b4 (default) or b5 (argv[1] manifest) package files and verify each byte-for-byte against the sha256 frozen in
sets/code_heldout_b4.json (does NOT rewrite the manifest). Exit 1 on any mismatch."""
import hashlib, json, os, sys, time, urllib.parse, urllib.request
m = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "/workspace/rivendell/verify/formal/sets/code_heldout_b4.json"))
bad = 0
ONLY = set(int(x) for x in sys.argv[2:])
for r in m["records"]:
    if ONLY and r["id"] not in ONLY:
        continue
    d = os.path.join(m["data_dir"], str(r["id"]), "pkg"); os.makedirs(d, exist_ok=True)  # v5.3: parents for slash names below
    for f in r["files"]:
        p = os.path.join(d, f["name"]); os.makedirs(os.path.dirname(p), exist_ok=True)
        if not (os.path.exists(p) and hashlib.sha256(open(p, "rb").read()).hexdigest() == f["sha256"]):
            u = "https://zenodo.org/api/records/%d/files/%s/content" % (r["id"], urllib.parse.quote(f["name"]))
            for _ in range(3):
                try:
                    open(p, "wb").write(urllib.request.urlopen(u, timeout=900).read()); break
                except Exception as e:
                    print("retry", r["id"], f["name"], e, flush=True); time.sleep(10)
        ok = os.path.exists(p) and hashlib.sha256(open(p, "rb").read()).hexdigest() == f["sha256"]
        bad += not ok
        print(r["id"], f["name"], "OK" if ok else "MISMATCH", flush=True)
print("mismatches", bad); sys.exit(1 if bad else 0)
