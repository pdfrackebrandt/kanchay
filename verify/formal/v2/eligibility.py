"""Public-data eligibility for the code track, decided from package READMEs only (never from run outputs).
A package is excluded (private or proprietary data) when any README file in it matches RESTRICTED.
Usage: eligibility.py MANIFEST.json [MANIFEST.json ...] > OUT.json"""
import json, os, re, subprocess, sys, tempfile, zipfile

FROZEN = r"confidential|restricted[- ]access|cannot be (shared|redistributed)|not (publicly )?available"
EXTRA = (r"proprietary|\bWRDS\b|\bCRSP\b|Compustat|Bloomberg|Datastream|data use agreement|licen[cs]e agreement|"
         r"must (be )?(purchased|requested|obtained) from")
RESTRICTED = re.compile(FROZEN + "|" + EXTRA, re.I)
README = re.compile(r"(^|/)read[ _-]?me[^/]*\.(md|txt|pdf|rst)$", re.I)


def readme_texts(pk):
    out = []
    for f in sorted(os.listdir(pk)):
        p = os.path.join(pk, f)
        names = []
        if f.lower().endswith(".zip"):
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if README.search(n) and "__MACOSX" not in n:
                        names.append((n, z.read(n)))
        elif README.search(f):
            names.append((f, open(p, "rb").read()))
        for n, b in names:
            if n.lower().endswith(".pdf"):
                with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
                    t.write(b); t.flush()
                    txt = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, text=True).stdout
            else:
                txt = b.decode("utf-8", "ignore")
            out.append((n, txt))
    return out


def main(manifests):
    rows = []
    for m in manifests:
        M = json.load(open(m))
        for r in M["records"]:
            pk = os.path.join(M["data_dir"], str(r["id"]), "pkg")
            texts = readme_texts(pk) if os.path.isdir(pk) else []
            hits = sorted({h.group(0).lower() for _, t in texts for h in RESTRICTED.finditer(t)})
            rows.append({"id": r["id"], "manifest": os.path.basename(m), "readmes": len(texts), "eligible_public_data": not hits, "matched_terms": hits})
    print(json.dumps({"rule": __doc__.strip(), "regex": RESTRICTED.pattern, "packages": rows}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
