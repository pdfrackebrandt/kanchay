"""Freeze formal-v2 / code-v2: the v1 manifest fields plus the v2 wrapper files, the shim profile and the batch-2 set hashes.
Usage: freeze_v2.py OUT.json (run from verify/formal)."""
import json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import freeze

V2 = ["formal/formalize_v2.py", "formal/code_eval_v2.py", "formal/v2/rprofile_v2.R", "formal/v2/strata.py", "formal/v2/funnel.py",
      "formal/v2/select_batch.py", "formal/v2/freeze_sets.py", "formal/v2/freeze_v2.py", "entry.py"]


def main(out):
    freeze.PIPELINE = freeze.PIPELINE + V2
    s = lambda p: os.path.join(HERE, "sets", p)
    freeze.main("formal-v2/code-v2", s("lean_heldout.json"), s("lean_dev.json"), s("code_selection.json"), s("code_heldout.json"), s("code_dev.json"), out)
    m = json.load(open(out))
    m["batches"] = {"heldout-b2": freeze.sha(os.path.join(HERE, "FROZEN_B2_SETS_HASHES.json"))}
    m["runtime_env"] = {k: os.environ.get(k) for k in ("FORMAL_STATE_TRIES", "FORMAL_SELFHOST_TIMEOUT", "FORMAL_OPENROUTER_TIMEOUT",
                                                        "FORMAL_PROVER_MAX_TOKENS", "FORMAL_PROBE_TRIES", "VERIFY_TIMEOUT")}
    json.dump(m, open(out, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1])
