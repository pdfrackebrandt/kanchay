"""b6c screen, amendment A1 (no DOI-relation filter; paper gate decides). b6c screen (v5.1: publication date 2019-01-01..2024-12-31; also excludes every b6b screen pass). Derived from the b6b screen (Kanchay v5 Component C, rule in v5/PLAN_V5.md and sets/b6b_rule.json; written before any b6b record is listed).
Zenodo records whose title contains "replication package"/"replication files"/"replication code", newest first, open access,
with a related identifier of relation isSupplementTo/isSupplementedBy/references/isDocumentedBy pointing to a DOI;
language screen and size cap unchanged from screen_comm.py; excludes every earlier id. Lists file NAMES only (zip central
directory), never file contents. Usage: screen_b6c.py OUT.jsonl LAST_PAGE [FIRST_PAGE]"""
import collections, json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, "/workspace/lean_eval/code"); import rzip  # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__))
EXT = {".r": "R", ".rmd": "R", ".qmd": "R", ".py": "py", ".ipynb": "py", ".do": "stata", ".ado": "stata", ".m": "matlab", ".jl": "julia", ".f90": "fortran", ".gms": "gams", ".sas": "sas", ".mod": "dynare"}
REL = {"issupplementto", "issupplementedby", "references", "isdocumentedby", "isderivedfrom", "iscitedby"}
Q = '(title:"replication package" OR title:"replication files" OR title:"replication code") AND publication_date:[2019-01-01 TO 2024-12-31]'
USED = set(json.load(open(os.path.join(os.path.dirname(HERE), "sets", "used_ids_before_b6.json"))))
USED |= {json.loads(l)["id"] for l in open(os.path.join(os.path.dirname(HERE), "results", "SCREEN_b6b.jsonl")) if json.loads(l).get("reason") == "pass"}
for f in ("ELIGIBILITY_b6.json", "ELIGIBILITY_b6b.json"):
    try:
        USED |= {p["id"] for p in json.load(open(os.path.join(os.path.dirname(HERE), "results", f)))["packages"]}
    except Exception:
        pass


def page(p):
    url = "https://zenodo.org/api/records?" + urllib.parse.urlencode({"q": Q, "size": 25, "sort": "newest", "page": p, "access_status": "open"})
    for _ in range(5):
        try:
            return json.load(urllib.request.urlopen(url, timeout=60))
        except Exception:
            time.sleep(10)


out_path, maxp = sys.argv[1], int(sys.argv[2])
startp = int(sys.argv[3]) if len(sys.argv) > 3 else 1
done = {json.loads(l)["id"] for l in open(out_path)} if os.path.exists(out_path) else set()
out = open(out_path, "a")
for p in range(startp, maxp + 1):
    d = page(p)
    if not d or "hits" not in d:
        print("page", p, "failed", flush=True); continue
    for h in d["hits"]["hits"]:
        if h["id"] in done: continue
        md = h["metadata"]; fs = h.get("files", []); size = sum(f["size"] for f in fs)
        rels = [r for r in md.get("related_identifiers", []) if r.get("relation", "").lower() in REL and r.get("scheme") == "doi"
                and "zenodo" not in r.get("identifier", "").lower()]
        row = {"id": h["id"], "date": md.get("publication_date"), "title": md.get("title"), "size_mb": round(size / 1e6, 1),
               "doi": h.get("doi"), "paper_doi": rels[0]["identifier"] if rels else None, "access": md.get("access_right")}
        if h["id"] in USED: row["reason"] = "used"
        elif md.get("access_right") != "open": row["reason"] = "not-open"
        elif size > 300e6: row["reason"] = "size>300MB"
        else:
            c = collections.Counter(); names = []
            try:
                for f in fs:
                    if f["key"].lower().endswith(".zip"): names += [n for n, _ in rzip.listing(f["links"]["self"])]
                    else: names.append(f["key"])
            except Exception as e:
                row["reason"] = "listing-error:" + type(e).__name__
            for n in names:
                if "__MACOSX" in n: continue
                e = os.path.splitext(n)[1].lower()
                if e in EXT: c[EXT[e]] += 1
            row["langs"] = dict(c)
            if "reason" not in row:
                ok = (c["R"] + c["py"]) >= 1 and not any(c[k] for k in ("stata", "matlab", "julia", "fortran", "gams", "sas", "dynare"))
                row["reason"] = "pass" if ok else "lang"
        out.write(json.dumps(row) + "\n"); out.flush()
    print("page", p, "passes so far", sum(1 for l in open(out_path) if '"pass"' in l), flush=True)
