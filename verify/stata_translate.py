"""Translate Stata-primary packages to Python or R with Selfhost.

Wrapper around the official code check. Native plan() still reports
Stata as not-runnable. See docs/EXTERNAL_RUNNER_V1_2.md.
"""
from __future__ import annotations

import ast, os, re, shutil, subprocess, tempfile
from pathlib import Path

import entry
import llm

CAP = 12
MAX_CHARS = 100_000
ASK_TIMEOUT = 1200  # 20 minutes, pre-registered
DATA_EXT = {".dta", ".csv", ".tsv", ".xlsx", ".xls", ".rds", ".rda", ".sav", ".txt"}


def is_stata_primary(root: str) -> bool:
    kind, reason, meta = entry.plan(root)
    if kind != "not-runnable":
        return False
    if meta.get("stata_only") or meta.get("rule") in {"stata_only", "stata_primary"}:
        return True
    return "Stata" in str(reason or "")


def _do_files(root: str):
    kind, reason, meta = entry.plan(root)
    files = [os.path.join(root, rel) for rel in (meta.get("stata_files") or [])]
    if files:
        return [f for f in files if os.path.isfile(f)]
    return entry.list_stata(root, "")


def collect_source(root: str, cap: int = MAX_CHARS):
    files = _do_files(root)
    parts, used, truncated = [], 0, False
    for f in files:
        try:
            body = open(f, errors="ignore").read()
        except OSError:
            continue
        header = "\n\n*** file: %s ***\n" % os.path.basename(f)
        chunk = header + body
        if used + len(chunk) > cap:
            remain = cap - used
            if remain > 80:
                parts.append(chunk[:remain] + "\n[truncated]\n")
            truncated = True
            break
        parts.append(chunk)
        used += len(chunk)
    data = []
    for dirpath, _, names in os.walk(root):
        for n in names:
            if Path(n).suffix.lower() in DATA_EXT and not n.startswith("."):
                data.append(n)
    return "".join(parts), sorted(set(data)), truncated, [os.path.basename(f) for f in files]


def _extract_script(text: str):
    if not text:
        return None, None
    m = re.search(r"```(?:python|py|Python)\s*\n(.*?)```", text, re.S)
    if m:
        return m.group(1).strip() + "\n", "python"
    m = re.search(r"```(?:r|R)\s*\n(.*?)```", text, re.S)
    if m:
        return m.group(1).strip() + "\n", "R"
    m = re.search(r"```\s*\n(.*?)```", text, re.S)
    if m:
        body = m.group(1).strip() + "\n"
        lang = "R" if re.search(r"^\s*(library|require|read_dta|%>% )", body, re.M) else "python"
        return body, lang
    # bare script
    s = text.strip()
    if re.search(r"^(import |from |library\(|require\()", s, re.M):
        lang = "R" if re.search(r"^(library|require)\(", s, re.M) else "python"
        return s + ("\n" if not s.endswith("\n") else ""), lang
    return None, None


def parses(script: str, lang: str) -> bool:
    if not script or not script.strip():
        return False
    if lang == "python":
        try:
            ast.parse(script)
            return True
        except SyntaxError:
            return False
    # R: try parse() if Rscript is available; otherwise a light brace check
    rs = None
    prefix = os.environ.get("VERIFY_R_PREFIX", "/work/repro/renv")
    cand = os.path.join(prefix, "bin", "Rscript")
    if os.path.isfile(cand):
        rs = cand
    if rs:
        try:
            r = subprocess.run(
                [rs, "-e", "p <- parse(text=readLines('stdin')); if (length(p)==0) quit(status=1)"],
                input=script, capture_output=True, text=True, timeout=30,
            )
            return r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    return script.count("{") == script.count("}")


def _prompt(source: str, data_files: list, retry_note: str = "") -> str:
    names = data_files[:80]
    body = (
        "Translate the following statistical analysis, written in Stata, into a single "
        "self-contained script that produces the same numerical tables.\n"
        "Write either Python (pandas, numpy, statsmodels) or R (base, dplyr, fixest or sandwich).\n"
        "Read data files by their basename from the working directory or a data/ subdirectory. "
        "For Stata .dta files use pandas.read_stata or haven::read_dta.\n"
        "Write numeric tables under results/ as plain text (csv or txt). Do not use the network. "
        "Do not invent data or results. Keep regression specifications, sample restrictions, "
        "weights, and clustering as in the source.\n"
        "Reply with only one fenced code block and no commentary.\n"
    )
    if retry_note:
        body += "The previous script did not parse. Return a syntactically valid script only.\n"
        body += "Parser note: %s\n" % retry_note[:400]
    body += "Data file basenames present: %s\n" % (", ".join(names) if names else "(none listed)")
    body += "Source:\n%s\n" % source
    # Blind identity: urls, emails, long paths. Do not pass paper title or author names.
    return llm.blind(body)


def translate_into(root: str, dest: str, paper_identity=()) -> dict:
    """Write a translated main.py or main.R into dest (a copy of the package).

    Returns a status dict. dest must already be a directory (working copy).
    """
    source, data_files, truncated, do_names = collect_source(root)
    info = {
        "status": "skipped",
        "truncated": truncated,
        "n_do": len(do_names),
        "do_files": do_names,
        "lang": None,
        "attempts": 0,
        "why": None,
    }
    if not source.strip():
        info["why"] = "no do-file source"
        return info
    prompt = _prompt(source, data_files)
    script, lang, err = None, None, None
    for attempt, note in ((1, ""), (2, err or "syntax error")):
        # rebuild prompt on retry with the actual parser note
        if attempt == 2:
            prompt = _prompt(source, data_files, retry_note=info.get("parse_error") or "syntax error")
        try:
            info["attempts"] = attempt
            raw = llm.ask(prompt, temperature=0.0, timeout=ASK_TIMEOUT, long=True)
            script, lang = _extract_script(raw)
            if not script:
                info["parse_error"] = "no fenced script in the model reply"
                continue
            if parses(script, lang):
                break
            info["parse_error"] = "script did not parse (%s)" % lang
            script, lang = None, None
        except Exception as e:
            info["status"] = "skipped"
            info["why"] = "translation_%s:%s" % (type(e).__name__, str(e)[:240])
            return info
    if not script:
        info["status"] = "failed"
        info["why"] = info.get("parse_error") or "no parseable script"
        return info
    name = "main.py" if lang == "python" else "main.R"
    path = os.path.join(dest, name)
    # If dest already has a main.py/R from something else, write beside it as translated_main.*
    if os.path.exists(path):
        path = os.path.join(dest, "translated_main.py" if lang == "python" else "translated_main.R")
        # entry.plan prefers classic main.py - if a pre-existing main.py is ancillary, problem.
        # Prefer overwriting a placeholder; if a real main.py exists this package should
        # have been native-runnable. Write main.py anyway into a clear name and also
        # copy to main.py only when missing.
    if not os.path.exists(os.path.join(dest, "main.py")) and not os.path.exists(os.path.join(dest, "main.R")):
        path = os.path.join(dest, name)
    open(path, "w").write(script)
    info.update(status="ok", lang=lang, script=os.path.basename(path), why=None)
    return info


def reproduced(code: dict) -> bool:
    """Pre-registered translation pass criterion."""
    if not code or code.get("verdict") in {"not-runnable", "rejected", "error"}:
        return False
    failed = [r for r in (code.get("runs") or []) if r.get("rc") not in (0, "0") or r.get("error_cells", 0) > 0]
    compared = int(code.get("numbers_compared") or 0)
    mismatches = int(code.get("mismatches") or 0)
    if compared > 0:
        return mismatches == 0 and not failed
    # no shipped outputs: official paper_match must have found == of and of >= 1
    matches = []
    for f in code.get("files") or []:
        pm = f.get("paper_match") or {}
        if pm.get("of"):
            matches.append(pm)
    if not matches:
        return False
    return all(pm.get("found") == pm.get("of") and pm.get("of", 0) >= 1 for pm in matches) and not failed
