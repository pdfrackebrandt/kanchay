"""Runs the published DSR code (Apache-2.0, third_party/DSR) unmodified on our dev claims, in the API configuration its paper uses for
general LLMs: the "qwen" end-to-end formalization prompt, then DSR's global compiler-feedback repair (4 turns). Only the backends are
adapted: its OpenAI client is routed to the same free local model we use (Qwen 3.8 27B, through our slot limiter), its Kimina Lean
server is replaced by our Lean REPL with the same message format, and its GPU-only imports are stubbed (they are not used on this path).
Usage: dsr_adapter.py DSR_DIR SET.json [SET.json ...] OUT.json"""
import json, os, re, shutil, sys, threading, types
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def _stub(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m


class _Nop:
    def __init__(self, *a, **k):
        pass


_stub("vllm", LLM=_Nop, SamplingParams=_Nop)
_stub("transformers", AutoTokenizer=_Nop)
_stub("kimina_client", KiminaClient=_Nop)
_stub("openai", OpenAI=_Nop)

import formalize_v2 as V2
import formalize as F
import models, lean_repl

LOCK = threading.Semaphore(1)
REPL = {}
LOG = os.environ.get("DSR_LOG", "/work/lean_eval/h2h/dsr_calls.jsonl")


def flatten(messages):
    parts = []
    for m in messages:
        parts.append("%s:\n%s" % (m["role"].capitalize(), m["content"]))
    return "\n\n".join(parts) + "\n\nAssistant:\n"


def generate(self, messages):
    with LOCK:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        r, _ = models.call("formalizer", flatten(messages), LOG, temperature=0.7)
    return (r if r is not None else "[LLM ERROR]"), 0, 0


def scheduler(codes, client=None):
    with LOCK:
        if "r" not in REPL or not REPL["r"].alive():
            REPL["r"] = lean_repl.Repl()
        repl = REPL["r"]
        code = re.sub(r"^\s*import\s+Mathlib\s*\n", "", codes[0], count=1)
        r = repl._send({"cmd": code, "env": repl.base})
    msgs = []
    for m in (r or {}).get("messages", []) if r and not r.get("timeout") else [{"severity": "error", "pos": {"line": 1, "column": 0}, "data": "timeout or no answer"}]:
        msgs.append({"severity": m.get("severity"), "pos": m.get("pos") or {"line": 1, "column": 0}, "data": m.get("data", "")})
    return {"results": [{"response": {"messages": msgs}}]}


def main(dsr_dir, sets, out):
    sets = [os.path.abspath(s) for s in sets]
    out = os.path.abspath(out)
    work = os.path.join(os.path.dirname(out), "dsr_work")
    if not os.path.isdir(work):
        shutil.copytree(dsr_dir, work)
    os.chdir(work)
    sys.path.insert(0, work)
    import utils
    utils.APIModel.generate = generate
    utils.lean4_scheduler = scheduler
    import main as dsr_main
    from src.repairer import Repairer
    claims = []
    for s in sets:
        for p in json.load(open(s))["papers"]:
            for c in p["claims"]:
                claims.append({"arxiv": p["arxiv"], "label": c["label"], "informal_statement": c["statement"]})
    os.makedirs("benchmark", exist_ok=True)
    json.dump(claims, open("benchmark/ourdev.json", "w"), indent=1, ensure_ascii=False)
    path = "experiment/ourdev/qwen/qwen_pass@1.json"
    if not os.path.exists(path):
        dsr_main.run_inference("ourdev", "qwen", num_to_generate=1)
    Repairer("ourdev", "qwen", only_global=True, global_repair_turns=4).repair(path)
    rep = utils.read_json(path.replace(".json", "_g.json"))
    rows = []
    for item in rep:
        i = int(item["index"].split("_")[0]) - 1
        rows.append({**claims[i], "formal_statement": item["formal_statement"], "dsr_compile": item.get("Compile")})
    json.dump(rows, open(out, "w"), indent=1, ensure_ascii=False)
    print(len(rows), sum(1 for r in rows if r["dsr_compile"] in ("True", "Originally True")))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:-1], sys.argv[-1])
