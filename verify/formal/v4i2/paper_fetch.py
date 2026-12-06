"""code-v4infra2 lever P1: find an open-access copy of the paper for packages whose manifest has no paper text.
Blind: uses only the manifest title/DOI and public scholarly APIs (OpenAlex, Zenodo related identifiers, Unpaywall,
arXiv, Semantic Scholar); never reads run outputs. Accepts a PDF only when its source title matches the manifest title
(SequenceMatcher ratio >= 0.9, same rule as code_eval.find_pdf). Writes OUT/<id>/paper.pdf, paper.txt and OUT/INDEX.json.
Usage: paper_fetch.py MANIFEST.json OUT_DIR"""
import difflib, hashlib, json, os, re, subprocess, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
UA = {"User-Agent": "verify-eval/1.0 (mailto:ecc-research@users.noreply.github.com)"}
MAIL = "ecc-research@users.noreply.github.com"


def get(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def jget(url):
    try:
        return json.loads(get(url))
    except Exception:
        return None


def sim(a, b):
    return difflib.SequenceMatcher(None, (a or "").lower().strip(" ."), (b or "").lower().strip(" .")).ratio()


def candidates(rec):
    title, out = rec["title"], []
    oa = (rec.get("paper") or {}).get("openalex")
    works = []
    if oa:
        w = jget("https://api.openalex.org/works/" + oa.rsplit("/", 1)[-1])
        if w: works.append(w)
    z = jget("https://zenodo.org/api/records/%d" % rec["id"]) or {}
    for ri in (z.get("metadata") or {}).get("related_identifiers") or []:
        if ri.get("scheme") == "doi" and ri.get("relation") in ("isSupplementTo", "isPartOf", "references", "isDocumentedBy", "isSupplementedBy"):
            doi = ri["identifier"]
            w = jget("https://api.openalex.org/works/doi:" + urllib.parse.quote(doi))
            if w: works.append(w)
            u = jget("https://api.unpaywall.org/v2/%s?email=%s" % (urllib.parse.quote(doi), MAIL))
            for loc in ((u or {}).get("oa_locations") or []):
                if loc.get("url_for_pdf"):
                    out.append(("unpaywall:" + doi, (u or {}).get("title"), loc["url_for_pdf"]))
    s = jget("https://api.openalex.org/works?search=%s&per-page=10" % urllib.parse.quote(title)) or {}
    works += [w for w in s.get("results", []) if sim(w.get("title"), title) >= 0.9]
    for w in works:
        for loc in [w.get("best_oa_location")] + (w.get("locations") or []):
            if loc and loc.get("pdf_url"):
                out.append(("openalex:" + w.get("id", ""), w.get("title"), loc["pdf_url"]))
        if (w.get("open_access") or {}).get("oa_url"):
            out.append(("openalex-oa:" + w.get("id", ""), w.get("title"), w["open_access"]["oa_url"]))
    try:
        x = get("http://export.arxiv.org/api/query?search_query=%s&max_results=5" % urllib.parse.quote('ti:"%s"' % re.sub(r"[^\w\s-]", " ", title)))
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for e in ET.fromstring(x).findall("a:entry", ns):
            t = " ".join((e.findtext("a:title", "", ns) or "").split())
            for l in e.findall("a:link", ns):
                if l.get("title") == "pdf":
                    out.append(("arxiv", t, l.get("href")))
    except Exception:
        pass
    ss = jget("https://api.semanticscholar.org/graph/v1/paper/search?query=%s&limit=5&fields=title,openAccessPdf" % urllib.parse.quote(title)) or {}
    for p in ss.get("data") or []:
        if (p.get("openAccessPdf") or {}).get("url"):
            out.append(("semanticscholar", p.get("title"), p["openAccessPdf"]["url"]))
    seen, res = set(), []
    for src, t, u in out:
        if u in seen: continue
        seen.add(u)
        if t is None or sim(t, title) >= 0.9:
            res.append((src, t, u))
    return res


def main(manifest, out):
    m = json.load(open(manifest))
    os.makedirs(out, exist_ok=True)
    idx_p = os.path.join(out, "INDEX.json")
    idx = json.load(open(idx_p)) if os.path.exists(idx_p) else {}
    for rec in m["records"]:
        rid = str(rec["id"])
        if os.path.exists(os.path.join(m["data_dir"], rid, "paper.txt")):
            idx[rid] = {"source": "manifest", "note": "paper text already in the frozen manifest data"}
            continue
        if rid in idx and idx[rid].get("sha256"):
            continue
        row = {"title": rec["title"], "tried": []}
        for src, t, u in candidates(rec):
            row["tried"].append(u)
            try:
                b = get(u, 120)
            except Exception:
                continue
            if b[:4] != b"%PDF":
                continue
            d = os.path.join(out, rid); os.makedirs(d, exist_ok=True)
            open(os.path.join(d, "paper.pdf"), "wb").write(b)
            subprocess.run(["pdftotext", "-layout", os.path.join(d, "paper.pdf"), os.path.join(d, "paper.txt")], check=False)
            row.update(source=src, source_title=t, pdf_url=u, sha256=hashlib.sha256(b).hexdigest())
            break
        idx[rid] = row
        print(rid, row.get("source", "none"), flush=True)
        json.dump(idx, open(idx_p, "w"), indent=1, ensure_ascii=False)
        time.sleep(1)
    json.dump(idx, open(idx_p, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
