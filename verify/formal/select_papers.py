"""Mechanical Lean-track selection: arXiv primary econ.TH papers in submission order within a date window,
kept when the LaTeX source has at least one theorem-like statement. Usage: select_papers.py FEED.xml N SRC_ROOT OUT.json"""
import hashlib, json, os, sys, time, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__))
import tex_claims

NS = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}


def entries(feed):
    for e in ET.parse(feed).getroot().findall("a:entry", NS):
        if e.find("x:primary_category", NS).get("term") != "econ.TH":
            continue
        yield e.find("a:id", NS).text.rsplit("/", 1)[-1], e.find("a:published", NS).text


def fetch(aid, root):
    dest = os.path.join(root, aid)
    blob_path = dest + ".src"
    if not os.path.exists(blob_path):
        req = urllib.request.Request("https://arxiv.org/e-print/" + aid, headers={"User-Agent": "verify-eval/1.0"})
        open(blob_path, "wb").write(urllib.request.urlopen(req, timeout=120).read())
        time.sleep(3)
    blob = open(blob_path, "rb").read()
    if not os.path.isdir(dest):
        tex_claims.unpack(blob, dest)
    return dest, hashlib.sha256(blob).hexdigest()


def main(feed, n, root, out):
    os.makedirs(root, exist_ok=True)
    kept, screened = [], []
    for aid, pub in entries(feed):
        if len(kept) >= n:
            break
        try:
            dest, h = fetch(aid, root)
            cl = tex_claims.claims(tex_claims.read_tex(dest))
            reason = "pass" if cl else "no theorem-like statement in LaTeX source"
        except Exception as e:
            cl, h, reason = [], None, "fetch/unpack error: %s" % type(e).__name__
        screened.append({"arxiv": aid, "published": pub, "reason": reason, "n_claims": len(cl)})
        if cl:
            kept.append({"arxiv": aid, "published": pub, "source_sha256": h, "claims": cl})
    json.dump({"feed": os.path.basename(feed), "rule": __doc__.strip(), "max_claims_per_paper": tex_claims.MAX_CLAIMS,
               "screened": screened, "papers": kept}, open(out, "w"), indent=1, ensure_ascii=False)
    print(len(kept), "kept of", len(screened), "screened")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4])
