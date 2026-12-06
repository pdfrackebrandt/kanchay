"""Freeze formal-v3 / code-v3: the v2 manifest fields plus the v3 wrapper files and the batch-3 set hashes.
Usage: freeze_v3.py OUT.json (run from verify/formal)."""
import json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "v2"))
import freeze
import freeze_v2

V3 = ["formal/formalize_v3.py", "formal/code_eval_v3.py", "formal/v3/defs.py", "formal/v3/rprofile_v3_extra.R", "formal/v3/audit.py",
      "formal/v3/freeze_v3.py"]


def main(out):
    freeze.PIPELINE = freeze.PIPELINE + freeze_v2.V2 + V3
    s = lambda p: os.path.join(HERE, "sets", p)
    freeze.main("formal-v3/code-v3", s("lean_heldout.json"), s("lean_dev.json"), s("code_selection.json"), s("code_heldout.json"), s("code_dev.json"), out)
    m = json.load(open(out))
    m["batches"] = {"heldout-b2": freeze.sha(os.path.join(HERE, "FROZEN_B2_SETS_HASHES.json")),
                    "heldout-b3": freeze.sha(os.path.join(HERE, "FROZEN_B3_SETS_HASHES.json"))}
    m["runtime_env"] = {k: os.environ.get(k) for k in ("FORMAL_STATE_TRIES", "FORMAL_SELFHOST_TIMEOUT", "FORMAL_OPENROUTER_TIMEOUT",
                                                        "FORMAL_PROVER_MAX_TOKENS", "FORMAL_PROBE_TRIES", "FORMAL_REPAIR_ROUNDS",
                                                        "FORMAL_REPAIR_TRIES", "FORMAL_CRITIC", "FORMAL_AUDITOR", "VERIFY_TIMEOUT",
                                                        "VERIFY_R_PREFIX", "VERIFY_PYTHON")}
    json.dump(m, open(out, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
