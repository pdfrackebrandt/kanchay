"""Next held-out batch under the same mechanical Lean-track rule: continue the feed in submission order,
skipping every paper already screened by an earlier batch or used as dev. Usage: select_batch.py FEED.xml N SRC_ROOT OUT.json PRIOR.json..."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import select_papers


def main(feed, n, root, out, priors):
    seen = set()
    for p in priors:
        d = json.load(open(p))
        seen |= {x["arxiv"] for x in d.get("screened", [])} | {x["arxiv"] for x in d.get("papers", [])}
    base = select_papers.entries
    select_papers.entries = lambda f: ((a, t) for a, t in base(f) if a not in seen and a.split("v")[0] not in {s.split("v")[0] for s in seen})
    select_papers.main(feed, n, root, out)
    d = json.load(open(out))
    d["rule"] = __doc__.strip() + "\n" + d["rule"]
    d["excluded_prior"] = sorted(seen)
    json.dump(d, open(out, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5:])
