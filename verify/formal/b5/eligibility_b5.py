"""b5 selected-population eligibility (PROTOCOL addendum b5, pre-registered 23 Nov ~18:05 GMT before screening).
Inputs: screen jsonl files in source order (jeea_replication, then ectj-replication-repository). For each screen 'pass'
not used in any earlier set: Zenodo metadata (access_right, licence, description), then download the files one record
at a time, record sha256, extract README + code text (zip members), apply B5-3 (restricted-data README rule +
commercial-solver regex) and B5-4 (OMIT regex on description + READMEs), keep the text only and DELETE the archive
(re-fetched and byte-verified before the run). Stops at 25 eligible. Never runs code.
Usage: python3 b5/eligibility_b5.py OUT.json TEXT_DIR used_ids.json screen1.jsonl [screen2.jsonl ...]"""
import hashlib, html, io, json, os, re, sys, time, urllib.request, zipfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "v2")); sys.path.insert(0, os.path.join(HERE, "v4i3"))
import eligibility as EL  # README restricted-data rule (frozen)
from eligibility_b3 import SOLVER, CODE
OMIT = re.compile(r"not included|must be (downloaded|obtained|requested|purchased)|available (up)?on request|upon request|synthetic|simulated data|fake data|publicly shareable|excluded from (the|this) (replication )?package|cannot be (shared|redistributed|made public)|need(s)? to (download|obtain|request)|download (the )?(raw )?data from|confidential", re.I)
UA = {"User-Agent": "verify-eval/1.0 (mailto:ecc-research@users.noreply.github.com)"}


def get(u, t=900):
    for k in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
        except Exception:
            time.sleep(10 * (k + 1))
    raise RuntimeError("download failed " + u)


def _dec(n, b):
    if n.lower().endswith(".pdf"):
        import subprocess, tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(b); f.flush()
            return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, timeout=120).stdout
    return b[:2_000_000].decode("utf8", "ignore")


def texts_of(blob, name):
    out = []
    def scan(z):
        for n in z.namelist():
            l = n.lower()
            if l.endswith(".zip"):
                try: scan(zipfile.ZipFile(io.BytesIO(z.read(n))))
                except Exception: pass
            elif l.endswith(CODE) or "readme" in l:
                try: out.append((n, _dec(n, z.read(n))))
                except Exception: pass
    if name.lower().endswith(".zip"):
        try: scan(zipfile.ZipFile(io.BytesIO(blob)))
        except Exception: pass
    elif name.lower().endswith(CODE) or "readme" in name.lower():
        out.append((name, _dec(name, blob)))
    return out


def main(out, tdir, used_p, *screens):
    used = set(json.load(open(used_p)))
    os.makedirs(tdir, exist_ok=True)
    rows, n_el = [], 0
    for s in screens:
        for line in open(s):
            r = json.loads(line)
            if r.get("reason") != "pass" or r["id"] in used or n_el >= int(os.environ.get("B5_CAP", "25")):
                continue
            meta = json.loads(get("https://zenodo.org/api/records/%d" % r["id"], 60))
            md = meta.get("metadata", {})
            lic = (md.get("license") or {}).get("id") if isinstance(md.get("license"), dict) else md.get("license")
            row = {"id": r["id"], "source": os.path.basename(s), "title": md.get("title"), "access_right": md.get("access_right"),
                   "license": lic, "files": []}
            desc = html.unescape(re.sub("<[^>]+>", " ", md.get("description") or ""))
            tx = []
            for f in meta.get("files", []):
                b = get(f["links"]["self"])
                row["files"].append({"name": f["key"], "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)})
                tx += texts_of(b, f["key"]); del b
            json.dump(tx, open(os.path.join(tdir, "%d.json" % r["id"]), "w"))
            readmes = "\n".join(t for n, t in tx if EL.README.search(n) or "readme" in n.lower())
            solver = sorted({m.group(1).lower() for n, t in tx for m in SOLVER.finditer(t)})
            restricted = bool(EL.RESTRICTED.search(readmes))
            omit = sorted({m.group(0).lower() for m in OMIT.finditer(desc + "\n" + readmes)})
            row.update(b5_1=(row["access_right"] == "open" and bool(lic)), b5_3_restricted=restricted, b5_3_solver=solver,
                       b5_4_omit_hits=omit, has_readme=bool(readmes))
            row["eligible_b5"] = bool(row["b5_1"] and not restricted and not solver and not omit)
            n_el += row["eligible_b5"]
            rows.append(row)
            print(r["id"], "ELIGIBLE" if row["eligible_b5"] else "excluded", lic, restricted, solver, omit[:3], flush=True)
            json.dump({"rule": "PROTOCOL addendum b5 (B5-1..B5-4)", "OMIT": OMIT.pattern, "packages": rows,
                       "n_eligible": n_el}, open(out, "w"), indent=1)
    print("eligible", n_el, "of", len(rows))


if __name__ == "__main__":
    main(*sys.argv[1:])
