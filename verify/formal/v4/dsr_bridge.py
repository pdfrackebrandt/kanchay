"""Bridge to the published DSR code (Apache-2.0, third_party/DSR): its claim-decomposition prompt and parser, imported unchanged.
DSR's GPU and API client imports are stubbed because only the prompt text and the parser are used here."""
import os, sys, types

DSR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "third_party", "DSR")


class _Nop:
    def __init__(self, *a, **k):
        pass


for _name, _attrs in (("vllm", {"LLM": _Nop, "SamplingParams": _Nop}), ("transformers", {"AutoTokenizer": _Nop}),
                      ("kimina_client", {"KiminaClient": _Nop}), ("openai", {"OpenAI": _Nop})):
    if _name not in sys.modules:
        _m = types.ModuleType(_name)
        for _k, _v in _attrs.items():
            setattr(_m, _k, _v)
        sys.modules[_name] = _m
sys.path.insert(0, os.path.realpath(DSR))
import configs.config_prompt as config_prompt
from src.decomposer import Decomposer

SYSTEM, INSTRUCTION = config_prompt.decompose_prompt_nl2nlcomp()


def decompose_prompt(statement):
    return SYSTEM.strip() + "\n\n" + INSTRUCTION.format(problem_statement=statement)


def parse(reply):
    """[conditions, conclusion], or None when DSR's parser rejects the reply."""
    out = Decomposer.parse_conditions_and_conclusion(None, reply or "")
    if out in (["[LLM ERROR]"], ["[PARSE ERROR]"]):
        return None
    return out
