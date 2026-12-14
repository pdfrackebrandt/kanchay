"""Kanchay v5.3 repair planner (R4, PLAN_V5_3.md): Qwen 3.8 27B first, Claude Sonnet escalation; same blinding and the same
validator as v5.2 (v5/repair_v5.py, imported unchanged). Every Anthropic call goes to the shared ledger under flock."""
import fcntl, json, os, re, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["V5_REPAIR_MODELS"] = "pantera"  # no free models
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v5"))
import repair_v5 as R5  # noqa: E402
import models  # noqa: E402
models.ROLES["repair"] = ["pantera"]

ROUNDS, EXTRA_WALL_S = 6, 9000
LEDGER = "/workspace/shared/anthropic-ledger.jsonl"
STOP_USD = 250.0
PKG_CAP_USD = float(os.environ.get("V53_PKG_CAP_USD", "1.5"))
CLAUDE = os.environ.get("V53_CLAUDE_MODEL", "claude-sonnet-5-5")
PRICE = {"claude-haiku-5-5": (1.0, 5.0), "claude-sonnet-5-5": (3.0, 15.0), "claude-opus-5-5": (15.0, 75.0)}
SPENT = {"usd": 0.0}
CANARY = {"mask": (lambda x: (x, 0)), "masked": 0}  # set by the driver: replaces any paper-table target number in a prompt
ENTRY_HINT = ("\nNo entry point was recognised, so no command ran. Inspect the package files and README and propose a run_plan "
              "of scripts that exist in the package, in the order the README or file names imply (only README-stated args).")
TOOL = re.compile(r"command not found|pandoc|not found in PATH|cannot find .{0,40}executable|No such file or directory: '(?:latex|pdflatex|make|gs|java)", re.I)
TOOL_HINT = ("\nHint: a system program is missing. If so, propose apt with the Debian 13 package that provides it.")


class BudgetStop(Exception):
    pass


def ledger_total():
    t = 0.0
    with open(LEDGER + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_SH)
        try:
            for l in open(LEDGER):
                try:
                    t += float(json.loads(l).get("cost_usd", 0) or 0)
                except Exception:
                    pass
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)
    return t


def ledger_add(rec):
    with open(LEDGER + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            with open(LEDGER, "a") as f:
                f.write(json.dumps(rec) + "\n")
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def claude(prompt, task, max_tokens=8000):  # Sonnet may spend tokens on thinking; 3000 returned empty text
    pin, pout = PRICE[CLAUDE]
    worst = (len(prompt) // 3 * pin + max_tokens * pout) / 1e6
    if ledger_total() + worst >= STOP_USD:
        raise BudgetStop("ledger would reach %.0f USD" % STOP_USD)
    if SPENT["usd"] + worst > PKG_CAP_USD:
        raise BudgetStop("package Claude cap %.2f USD" % PKG_CAP_USD)
    body = {"model": CLAUDE, "max_tokens": max_tokens, "thinking": {"type": "between_tools"}, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
    d = json.loads(urllib.request.urlopen(req, timeout=600).read())
    u = d.get("usage", {}); it, ot = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0), u.get("output_tokens", 0)
    c = round((it * pin + ot * pout) / 1e6, 6); SPENT["usd"] += c
    ledger_add({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "project": "kanchay-v5_3", "model": CLAUDE,
                "input_tokens": it, "output_tokens": ot, "cost_usd": c, "task": task, "purpose": "repair"})
    return "".join(x.get("text", "") for x in d.get("content", []) if x.get("type") == "text")


def ask(use, prompt, log, task):
    prompt, n = CANARY["mask"](prompt); CANARY["masked"] += n  # EG v5.3 condition 10: no target number ever leaves the box
    if use == "claude":
        t0 = time.time()
        try:
            out = claude(prompt, task)
        except BudgetStop:
            raise
        except Exception as e:
            R5.models._log(log, {"role": "repair", "model": CLAUDE, "error": "%s: %s" % (type(e).__name__, str(e)[:120])})
            return None, CLAUDE
        R5.models._log(log, {"role": "repair", "model": CLAUDE, "prompt": prompt, "reply": out, "seconds": round(time.time() - t0, 1)})
        return out, CLAUDE
    return models.call("repair", prompt, log)


def signature(cc):
    """First failing error line (paths and numbers removed): used to detect a repeated error."""
    for r in cc.get("runs") or []:
        if r.get("rc") not in (0, None):
            t = [l for l in (r.get("tail") or "").splitlines() if re.search(r"error|exception|not found|cannot", l, re.I)]
            return re.sub(r"[\d/]+", "", (t[-1] if t else (r.get("tail") or "")[-160:]))[:200]
    return "no-runs" if not cc.get("runs") else None


def plan(cc_path, root, date, log, use, rejected_before=None, failed_installs=None, tried=(), task=""):
    cc = json.load(open(cc_path))
    runs = cc.get("runs") or []
    failed = [r for r in runs if r.get("rc") not in (0, None) or (r.get("error_cells") or 0) > 0]
    if runs and not failed:
        return None
    files = R5.files_of(root); rd = R5.readme(root)
    rel = lambda t: R5.WORKDIR.sub("<pkg>/", t or "")
    order = "\n".join("%d. %s (rc %s)" % (i + 1, rel(r.get("cmd")), r.get("rc")) for i, r in enumerate(runs)) or "(none)"
    tails = "\n---\n".join("%s:\n%s" % (rel(r.get("cmd")), rel((r.get("tail") or "")[-600:])) for r in failed[:5])[-3000:] or (cc.get("why") or "")[:500]
    prompt = R5.PROMPT % (R5.MAX_ACTIONS, date, "4.5", "3.13", "\n".join(files), rd, order, tails)
    if not runs:
        prompt += ENTRY_HINT
    if rejected_before:
        prompt += "\nThese actions were rejected earlier (reason in 'why'); do not repeat them:\n" + json.dumps(rejected_before)[:2500]
    if any(R5.MISSING.search(r.get("tail") or "") for r in failed):
        prompt += R5.HINT
    if any(TOOL.search(r.get("tail") or "") for r in failed):
        prompt += TOOL_HINT
    if failed_installs:
        prompt += "\nFailed installs from earlier rounds (command, rc, output tail):\n" + json.dumps(failed_installs)[:2500]
    d, spec, tries = {}, None, 0
    for tries in (1, 2):
        out, spec = ask(use, prompt, log, task)
        m = re.search(r"\{.*\}", out or "", re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
        except ValueError:
            d = {}
        if isinstance(d, dict) and "actions" in d:
            break
        d = {}
    defaults = list(dict.fromkeys(x for x in (R5.script_of(r.get("cmd")) for r in runs) if x))
    ok, rej = R5.validate(d.get("actions"), root, rd, files, defaults, tried)
    return {"model": spec, "use": use, "tries": tries, "diagnosis": d.get("diagnosis"), "accepted": ok, "rejected": rej, "default_scripts": defaults}


def plan_rounds(cc_path, root, date, log, use, failed_installs=None, tried=(), task=""):
    rej, hist = [], []
    for _ in range(2):
        p = plan(cc_path, root, date, log, use, rej, failed_installs, tried, task)
        if p is None:
            return None
        hist.append(p)
        if p["accepted"] or not p["rejected"]:
            break
        rej += p["rejected"]
    out = dict(hist[-1]); out["attempts"] = hist
    return out
