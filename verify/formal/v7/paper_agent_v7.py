#!/usr/bin/env python3
"""v7 entry point for the Kanchay paper check: the unchanged v6 paper_agent flow, with paper-table tokens collected by
v7/paper_tokens.py instead of the v6 collector.

v6 check() drops regenerated text files whose content equals a shipped output, so an exact reproduction (byte-identical)
lost its paper-table numbers. v7 keeps a file rewritten at a shipped path even when its bytes are unchanged, ignores
untouched shipped files, and ignores identical copies at new paths.

Nothing under v6 is edited. Before each check, this module replaces paper_agent.check in memory with check_v7, and wraps
paper_agent.unpack in memory to record every shipped file the collector can read. That record matters because
code_check.snapshot keeps only .tex/.csv/.txt/.md under 2 MB outside raw/input/data/readme/license paths, while the
collector reads more extensions (.log, .json, .out, ...) up to 5 MB. Without the record, a shipped .log rewritten in
place would look like a new path, and an identical copy of it at a new path would not be recognised as a copy.

Shipped-output comparison, audit and result format are those of v6. Each result.json also records
token_collector = "v7" and the sha256 of this file and of v7/paper_tokens.py.
Usage: paper_agent_v7.py MANIFEST TARGETS.json OUTDIR id [id ...]   (same arguments as v6/paper_agent.py)"""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
FORMAL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(FORMAL, "v6"))
sys.path.insert(0, HERE)
import paper_agent as PA
import paper_tokens as PT

SHA = hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()
PT_SHA = hashlib.sha256(open(os.path.join(HERE, "paper_tokens.py"), "rb").read()).hexdigest()
_V6_CHECK = PA.check
_V6_UNPACK = PA.unpack
SHIPPED = {}  # abspath(root) -> {relative path: shipped text} for every collector-readable file present before the run


def shipped_readable(root):
    """Every file present in root that the v7 collector could read (same extensions, size limit and skipped dirs)."""
    out = {}
    for r_, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in PT.SKIP_DIRS]
        for f in fs:
            p = os.path.join(r_, f)
            try:
                if f.lower().endswith(PT.TEXT_EXT) and os.path.getsize(p) < PT.MAX_SIZE:
                    out[os.path.relpath(p, root)] = open(p, errors="ignore").read()
            except OSError:
                pass
    return out


def unpack_v7(pkg, work):
    root = _V6_UNPACK(pkg, work)
    SHIPPED.clear()
    SHIPPED[os.path.abspath(root)] = shipped_readable(root)
    return root


def collector_before(root, before):
    """Shipped paths for the token collector: the snapshot plus the pre-run record of collector-readable shipped files."""
    aug = dict(SHIPPED.get(os.path.abspath(root), {}))
    aug.update(before)
    return aug


def check_v7(root, before, t0, kd, steps_log):
    c = _V6_CHECK(root, before, t0, kd, steps_log)  # shipped-output comparison exactly as v6
    toks, used = PT.collect(root, collector_before(root, before), t0)
    c["regen_tokens"] = toks
    c["token_collector"] = "v7"
    return c


def install():
    PA.unpack = unpack_v7
    PA.check = check_v7


def do(man, tg_all, out, rid):
    install()
    res = PA.do(man, tg_all, out, rid)
    res["token_collector"] = "v7"
    res["paper_agent_v7_sha256"] = SHA
    res["paper_tokens_sha256"] = PT_SHA
    json.dump(res, open(os.path.join(out, rid, "result.json"), "w"), indent=1)
    return res


if __name__ == "__main__":
    man, tgf, out = sys.argv[1:4]; ids = sys.argv[4:]
    tg_all = json.load(open(tgf)); os.makedirs(PA.rc.WORK, exist_ok=True)
    for rid in ids:
        if os.path.exists(os.path.join(out, rid, "result.json")): continue
        r = do(man, tg_all, out, rid)
        print(json.dumps({k: r.get(k) for k in ("id", "status", "numbers_compared_to_shipped", "mismatches", "paper_target", "wall_s")}), flush=True)
        if str(r.get("status", "")).startswith("budget stop"): break
