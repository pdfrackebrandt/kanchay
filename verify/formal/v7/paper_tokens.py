#!/usr/bin/env python3
"""v7 paper-table token collector (checker fix; does not modify the frozen v6 arm C files).

Bug in v6/paper_agent.py check(): regenerated text files are collected only if mtime >= t0, but then dropped when their
content hash equals a shipped output's content hash. An exact reproduction rewrites a shipped output with the same bytes,
so its numbers were dropped before the paper-table match.

Rule here, for text files with the v6 extensions and size limit (< 5 MB) that were written during the run (mtime >= t0;
before the run every shipped file is stamped mtime 0):
- a file at a shipped path (listed in the pre-run snapshot) is kept, even if its bytes equal the shipped copy;
- an untouched shipped file (mtime still the pre-run stamp) is ignored;
- a new file (not at a shipped path) whose content is identical to a shipped output is ignored (it can be a copy);
- any other new file written during the run is kept.
Usage: paper_tokens.py ROOT BEFORE.json T0   (BEFORE.json: {relative path: shipped text}, as code_check.snapshot returns)"""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
FORMAL = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(FORMAL)); sys.path.insert(0, os.path.join(FORMAL, "v4i2"))
import code_check
import targets as T

TEXT_EXT = (".txt", ".csv", ".tex", ".md", ".json", ".log", ".out", ".html", ".ipynb", ".tsv", ".dat", ".rout", ".lst")
MAX_SIZE = 5e6
SKIP_DIRS = ("_kanchay", ".rlib", ".git")


def _h(s):
    return hashlib.sha256(s.encode("utf-8", "ignore")).hexdigest()


def collect(root, before, t0):
    """Return (sorted unique tokens, sorted relative paths of the files that contributed)."""
    shipped_hashes = {_h(v) for v in before.values()}
    toks, used = [], []
    for r_, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in SKIP_DIRS]
        for f in fs:
            p = os.path.join(r_, f)
            rel = os.path.relpath(p, root)
            try:
                if not f.lower().endswith(TEXT_EXT) or os.path.getsize(p) >= MAX_SIZE: continue
                if os.path.getmtime(p) < t0: continue  # not written during the run (untouched shipped files keep stamp 0)
                s = open(p, errors="ignore").read()
            except OSError:
                continue
            if rel not in before and _h(s) in shipped_hashes: continue  # identical copy at a new path
            toks += T.decimals(code_check.PATHS.sub(" ", s))
            used.append(rel)
    return sorted(set(toks)), sorted(used)


def regen_tokens(root, before, t0):
    return collect(root, before, t0)[0]


if __name__ == "__main__":
    print(json.dumps(regen_tokens(sys.argv[1], json.load(open(sys.argv[2])), float(sys.argv[3]))))
