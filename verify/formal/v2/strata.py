"""Code-track strata for v2 reports: entry-point rule and symlink entries per package, from frozen run outputs."""
import glob, json, os, sys, zipfile
from collections import Counter


def symlinks(data_dir, rid, files):
    n = 0
    for f in files:
        p = os.path.join(data_dir, str(rid), "pkg", f["name"])
        if p.lower().endswith(".zip") and os.path.exists(p):
            with zipfile.ZipFile(p) as z:
                n += sum(1 for i in z.infolist() if (i.external_attr >> 16) & 0o170000 == 0o120000)
    return n


def main(manifest, out_dir):
    m = json.load(open(manifest))
    rows, by = [], Counter()
    for r in m["records"]:
        res = os.path.join(out_dir, "%d.json" % r["id"])
        if not os.path.exists(res):
            continue
        outcome = json.load(open(res))["outcome"]
        cc = os.path.join(out_dir, "%d.code_check.json" % r["id"])
        rule = json.load(open(cc)).get("entry_rule") if os.path.exists(cc) else None
        links = symlinks(m["data_dir"], r["id"], r["files"])
        stratum = "llm_readme" if rule == "llm_readme" else ("symlink" if links else "rule_based")
        by[(stratum, outcome)] += 1
        rows.append({"id": r["id"], "outcome": outcome, "entry_rule": rule, "symlink_entries": links, "stratum": stratum})
    print(json.dumps({"rows": rows, "counts": {"%s/%s" % k: v for k, v in sorted(by.items())}}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
