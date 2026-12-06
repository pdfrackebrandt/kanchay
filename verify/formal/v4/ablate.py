"""Run formal-v4 with components switched off, for the dev ablations the review asked for.
Usage: ablate.py OFF SET.json OUT_DIR [arxiv ...], where OFF is a comma list of decomp, deffirst, critic, loogle.
Each switch restores the formal-v3 behaviour for that component only; the gate and the prover are unchanged."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
off = set(sys.argv[1].split(","))
import formalize_v3 as V3
v3_critique = V3.critique
import formalize_v4 as V4
import formalize as F

F.VERSION = "formal-v4-minus-" + "-".join(sorted(off))
if "decomp" in off:
    V4.decompose = lambda c, log: []
if "deffirst" in off:
    V4.DEF_FIRST = ""
if "critic" in off:
    V3.critique = v3_critique
if "loogle" in off:
    V3.premise_search = V4._ps

if __name__ == "__main__":
    F.main(sys.argv[2], sys.argv[3], sys.argv[4:])
