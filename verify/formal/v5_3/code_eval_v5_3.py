"""Kanchay v5.3 runner = frozen v5.2 runner (v5/code_eval_v5.py, imported unchanged) + R1, R2, R3 (PLAN_V5_3.md).
Usage: code_eval_v5_3.py run MANIFEST OUTDIR --targets TARGETS.json|none ID [ID...]   (--targets is required, R3)"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[1:]
if "--targets" not in A:
    sys.exit("v5.3: --targets PATH|none is required (no silent default)")
i = A.index("--targets"); TG = A[i + 1]; del A[i:i + 2]
TG = None if TG == "none" else os.path.abspath(TG)
if TG and not os.path.isfile(TG):
    sys.exit("v5.3: targets file not found: %s" % TG)
os.environ["V4I2_TARGETS"] = TG or os.path.join(HERE, "EMPTY_TARGETS.json")
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v5"))
import code_eval_v5 as V5  # noqa: E402  (frozen v5.2 runner and all earlier patches)
import code_eval, code_check, pkg_install  # noqa: E402
import code_eval_v4i2 as V2  # noqa: E402
import fixes_v5_3 as F  # noqa: E402

LOG3 = {"targets_file": TG, "quarantine": [], "zips": [], "tokens_saved_by": None}
_stage0 = V5._stage


def stage(src, work):  # R2: nested package zips, applied before the v5 overlay actions in V5.stage
    root = _stage0(src, work)
    F.unpack_nested(root, code_check.safe_zip, LOG3["zips"])
    while True:
        ents = [e for e in os.listdir(root) if not e.startswith(".")]
        if len(ents) == 1 and os.path.isdir(os.path.join(root, ents[0])):
            root = os.path.join(root, ents[0])
        else:
            return root


V5._stage = stage
code_eval.package_src = F.package_src
_prep = pkg_install.prepare


def prepare(root, cmds=None):  # R1
    info = _prep(root, cmds)
    pp = ((info.get("env") or {}).get("PYTHONPATH") or "").split(os.pathsep)
    F.quarantine_stdlib_shadows(pp + [getattr(V5, "PYLIB", "")], LOG3["quarantine"], exclude=root)
    return info


pkg_install.prepare = prepare
_inst = V5.install_all


def install_all():  # R1 also right after overlay installs
    _inst()
    F.quarantine_stdlib_shadows([getattr(V5, "PYLIB", "")], LOG3["quarantine"])


V5.install_all = install_all
_run = code_check.run


def run(src, paper_txt, work, out):  # R3: tokens always saved when a targets file is given
    LOG3.update(quarantine=[], zips=[], tokens_saved_by=None)  # EG v5.3 condition 5: per package
    t0 = time.time() - 1
    try:
        _run(src, paper_txt, work, out)
    finally:
        tok = out.replace(".code_check.json", ".regen_tokens.json")
        if TG and tok != out:
            if os.path.exists(tok):
                LOG3["tokens_saved_by"] = "v4i2"
            else:
                try:
                    toks = V2.regen_tokens(work, t0)
                    json.dump(sorted(set(toks))[:300000], open(tok, "w")); LOG3["tokens_saved_by"] = "v5_3"
                    LOG3["tokens_truncated"] = max(0, len(set(toks)) - 300000)
                except Exception as e:
                    LOG3["tokens_saved_by"] = "error: %s" % e
        if os.path.exists(out):
            cc = json.load(open(out)); cc["v5_3"] = LOG3; json.dump(cc, open(out, "w"), indent=1)


code_check.run = run

if __name__ == "__main__":
    code_eval.run(A[1], A[2], A[3:])
