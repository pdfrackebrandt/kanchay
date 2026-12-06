"""formal-v6 candidate (dev only until frozen): formal-v5 plus the paper's setup context for the formalizer.
Besides the local definitions excerpt of formal-v3, the formalizer and the decomposer also see the paper's definition-like
environments and its model or setup section (v6/setup_context.py), so a notion the claim uses is less often missing. The gate
is unchanged and does not see the extra context: back-translator, judges, critic and binding audits are those of formal-v5
(none Claude). Translator: claude-haiku-5-5, as in formal-v5.
Usage: formalize_v6.py SET.json OUT_DIR [paper_index ...]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "v6"))
import formalize_v5
import formalize_v4 as V4
import formalize_v3 as V3
import formalize as F
import setup_context

F.VERSION = "formal-v6"
SETUP_HEAD = "Setup of the paper (definitions, assumptions and the model section, for the formalizer):\n"
_sp = V4.statement_prompt
_dec = V4.decompose
_run = F.run_claim


def with_setup(c):
    if not c.get("setup"):
        return c
    c2 = dict(c)
    c2["defs"] = SETUP_HEAD + c["setup"] + "\n\n" + (c.get("defs") or "")
    return c2


def statement_prompt(c, feedback=""):
    return _sp(with_setup(c), feedback)


def decompose(c, log):
    return _dec(with_setup(c), log)


def run_claim(repl, paper, c, raw):
    c = dict(c)
    c["setup"] = setup_context.context(os.path.join(V3.SRC_DIR, paper["arxiv"]))
    rec = _run(repl, paper, c, raw)
    rec["setup_chars"] = len(c["setup"])
    return rec


V4.decompose = decompose
V3.statement_prompt = statement_prompt
F.statement_prompt = statement_prompt
F.run_claim = run_claim

if __name__ == "__main__":
    F.main(sys.argv[1], sys.argv[2], sys.argv[3:])
