"""Kanchay portal job engine. One uploaded replication package (+ optional paper PDF) through the real Kanchay v5.2
pipeline, unchanged: v5/paper_table_v5.py freezes published-table targets from the PDF BEFORE any run (never shown to the
runner or the repair agent); v5/code_eval_v5.py runs the package in the bwrap sandbox (deterministic v4i5b arm); if runs
failed and repair is enabled, v5/driver_v5.py runs the blinded repair agent (Qwen 3.8 27B, local); paper_table_v5.score
matches regenerated numbers against the frozen targets (chance rate + binomial p). Shipped-output matches and
published-table matches are reported separately, never merged. All unpacked/temporary files are deleted afterwards; only the
compact audit report (data/jobs/<id>/report.json) is kept.
Usage: engine.py run JOB_ID"""
import datetime, hashlib, json, os, re, shutil, subprocess, sys, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
FORMAL = os.path.join(os.path.dirname(HERE), "formal")
V5 = os.path.join(FORMAL, "v5")
JOBS = os.path.join(HERE, "data", "jobs")
INFRA = "/workspace/repro/infra_v5"
TMP_ROOT = os.environ.get("PORTAL_TMP", os.path.join(INFRA, "portal_tmp"))
PANTERA_ENV = "/workspace/ecc-jobs/pantera.env"
SCRIPT_TIMEOUT = os.environ.get("PORTAL_SCRIPT_TIMEOUT", "3600")
JOB_WALL_S = int(os.environ.get("PORTAL_JOB_WALL_S", str(4 * 3600)))
STAGES = [("fingerprint", "SHA-256 fingerprint"), ("targets", "Freeze published-table targets"), ("run", "Sandboxed run"),
          ("repair", "Blinded repair agent (Qwen 3.8 27B)"), ("tables", "Published-table verification"), ("badge", "Badge issued")]
ENGINE_FILES = ["v5/code_eval_v5.py", "v5/driver_v5.py", "v5/paper_table_v5.py", "v5/repair_v5.py", "code_eval_v4i5b.py"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Job:
    def __init__(self, jid):
        self.jid = str(jid); self.dir = os.path.join(JOBS, self.jid); self.tmp = os.path.join(TMP_ROOT, self.jid)
        self.meta = json.load(open(os.path.join(self.dir, "meta.json")))
        sp = os.path.join(self.dir, "status.json")
        self.st = json.load(open(sp)) if os.path.exists(sp) else None
        if not self.st or self.st.get("state") in ("queued", "running"):
            self.st = {"job_id": self.jid, "state": "queued", "created_utc": self.meta.get("created_utc"),
                       "stages": [{"key": k, "label": l, "state": "pending", "detail": ""} for k, l in STAGES]}

    def save(self):
        tmp = os.path.join(self.dir, "status.json.tmp"); json.dump(self.st, open(tmp, "w"), indent=1)
        os.replace(tmp, os.path.join(self.dir, "status.json"))

    def stage(self, key, state, detail=""):
        for s in self.st["stages"]:
            if s["key"] == key:
                s["state"] = state; s["detail"] = detail
                s["t_start" if state == "running" else "t_end"] = time.time()
        self.save()


def scrub(s, job):
    s = (s or "").replace(job.tmp, "<job>")
    for d in (os.path.join(INFRA, "work_rep", job.jid), os.path.join(INFRA, "view", job.jid), os.path.join(INFRA, "overlay", job.jid)):
        s = s.replace(d, "<job>")
    return re.sub(r"(?i)(api[_-]?key|token|secret|password)\s*[=:]\s*\S+", r"\1=<redacted>", s)


def pantera_env():
    """Pantera endpoint for the repair agent only; values stay in the child process environment, never written or logged."""
    if not os.path.exists(PANTERA_ENV):
        return {}
    r = subprocess.run(["bash", "-c", "set -a; . '%s' >/dev/null 2>&1; env -0" % PANTERA_ENV], capture_output=True, timeout=30)
    env = {}
    for kv in r.stdout.split(b"\0"):
        k, _, v = kv.decode(errors="ignore").partition("=")
        if k.startswith("PANTERA_"):
            env[k] = v
    return env


def _preexec():
    try:
        open("/proc/self/oom_score_adj", "w").write("1000")
    except OSError:
        pass
    os.nice(5)


def failed(cc):
    return [r for r in cc.get("runs") or [] if r.get("rc") != 0 or (r.get("error_cells") or 0) > 0]


def check_zip(p):
    if not zipfile.is_zipfile(p):
        raise ValueError("replication package is not a valid .zip file")
    z = zipfile.ZipFile(p); total = 0
    for i in z.infolist():
        n = i.filename
        if n.startswith("/") or ".." in n.split("/"):
            raise ValueError("zip contains an unsafe path: %s" % n[:120])
        total += i.file_size
    if total > 4 * 1024 ** 3:
        raise ValueError("unpacked package would exceed 4 GB")
    return len(z.infolist()), total


def run(jid):
    job = Job(jid); m = job.meta; t0 = time.time()
    job.st.update(state="running", started_utc=now()); job.save()
    sys.path.insert(0, V5); sys.path.insert(0, os.path.join(FORMAL, "v4i2"))
    import paper_table_v5 as PT  # noqa: E402
    rep = {"schema": "kanchay.audit/1", "job_id": job.jid, "engine": {"name": "Kanchay v5.2", "files_sha256": {
        f: sha256(os.path.join(FORMAL, f)) for f in ENGINE_FILES}}}
    try:
        rep["engine"]["git_commit"] = subprocess.run(["git", "-C", FORMAL, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        # 1 fingerprint
        job.stage("fingerprint", "running")
        pkg, pdf = m["package"]["path"], (m.get("paper") or {}).get("path")
        for f, key in ((pkg, "package"), (pdf, "paper")):
            if f and sha256(f) != m[key]["sha256"]:
                raise ValueError("%s changed after upload (SHA-256 mismatch)" % key)
        n_files, unpacked = check_zip(pkg)
        sub = {"title": m.get("title") or None, "doi": m.get("doi") or None, "repair_enabled": bool(m.get("repair")),
               "package": {k: m["package"][k] for k in ("name", "bytes", "sha256")}, "package_files": n_files, "package_unpacked_bytes": unpacked,
               "paper": {k: m["paper"][k] for k in ("name", "bytes", "sha256")} if pdf else None}
        rep["submission"] = sub
        job.stage("fingerprint", "done", "package %s…" % m["package"]["sha256"][:16] + (" · paper %s…" % m["paper"]["sha256"][:16] if pdf else ""))
        # data dir in the layout code_eval expects: <data_dir>/<id>/pkg/<package>.zip (paper kept OUT of it: blinded runner)
        data = os.path.join(job.tmp, "data"); pk = os.path.join(data, job.jid, "pkg"); os.makedirs(pk, exist_ok=True)
        shutil.move(pkg, os.path.join(pk, "package.zip"))
        man = os.path.join(job.tmp, "manifest.json")
        json.dump({"version": "portal", "data_dir": data, "records": [{"id": int(job.jid), "title": sub["title"] or "uploaded package"}]}, open(man, "w"))
        # 2 targets, frozen before any run
        job.stage("targets", "running")
        tgraw, tgv = os.path.join(job.tmp, "targets_raw.json"), os.path.join(job.tmp, "targets_v4i2.json")
        tg = None
        if pdf:  # pdftotext -layout needs the .pdf name; kept outside the runner's data dir (blinded)
            ppdf = os.path.join(job.tmp, "paper.pdf"); shutil.move(pdf, ppdf); pdf = ppdf
            tg = PT.make_targets(pdf, tgraw)
            if not tg["targets"]:
                tg = None
        json.dump({job.jid: {"source": "upload", "paper_sha256": m["paper"]["sha256"], "targets": tg["targets"]}} if tg else {}, open(tgv, "w"))
        rep["published_tables"] = {"available": bool(tg), "targets": len(tg["targets"]) if tg else 0, "rule": tg["rule"] if tg else None,
                                   "targets_sha256": hashlib.sha256(json.dumps(tg["targets"]).encode()).hexdigest() if tg else None,
                                   "frozen_utc": now() if tg else None}
        job.stage("targets", "done" if tg else "skipped", ("%d table numbers frozen (%s), hidden from the runner" % (len(tg["targets"]), tg["rule"])) if tg
                  else ("no paper PDF uploaded" if not pdf else "no table numbers found in the PDF"))
        # 3 sandboxed run (deterministic arm)
        job.stage("run", "running", "bwrap sandbox: no network; R + Python toolchains")
        env = dict(os.environ, VERIFY_R_PREFIX="/workspace/repro/renv", VERIFY_PYTHON="/workspace/repro/pyenv/bin/python",
                   V4I2_TARGETS=tgv, V4I2_PAPERS=os.path.join(job.tmp, "no_papers"), VERIFY_TIMEOUT=SCRIPT_TIMEOUT,
                   CODE_EVAL_WORK=os.path.join(job.tmp, "work_det"))
        for k in list(env):
            if k.startswith(("PANTERA_", "ANTHROPIC_", "OPENROUTER_", "OPENAI_")):
                env.pop(k)
        det = os.path.join(job.tmp, "det")
        lg = open(os.path.join(job.tmp, "det.log"), "w")
        subprocess.run(["python3", os.path.join(V5, "code_eval_v5.py"), "run", man, det, job.jid], cwd=FORMAL, env=env,
                       stdout=lg, stderr=subprocess.STDOUT, preexec_fn=_preexec, timeout=JOB_WALL_S)
        dj = os.path.join(det, job.jid + ".json")
        if not os.path.exists(dj):
            raise RuntimeError("runner produced no result: " + scrub(open(lg.name, errors="ignore").read()[-400:], job))
        cc = json.load(open(os.path.join(det, job.jid + ".code_check.json")))
        d0 = json.load(open(dj))
        job.stage("run", "done", "%s · %d script(s), %d failed" % (d0["outcome"], len(cc.get("runs") or []), len(failed(cc))))
        final = det
        # 4 repair
        rep["repair"] = {"enabled": bool(m.get("repair")), "invoked": False, "model": "Qwen 3.8 27B", "deterministic_outcome": d0["outcome"], "rounds": []}
        if m.get("repair") and failed(cc) and cc.get("verdict") != "rejected":
            pe = pantera_env()
            if not pe:
                job.stage("repair", "skipped", "local model endpoint not configured")
            else:
                job.stage("repair", "running", "planner sees file names, README and error tails only, never outputs, paper or targets")
                rdir = os.path.join(job.tmp, "rep")
                renv = dict(env, **pe); renv["V5_REPAIR_MODELS"] = "pantera"; renv.pop("CODE_EVAL_WORK", None)
                lg2 = open(os.path.join(job.tmp, "rep.log"), "w")
                subprocess.run(["python3", os.path.join(V5, "driver_v5.py"), man, det, rdir, job.jid], cwd=FORMAL, env=renv,
                               stdout=lg2, stderr=subprocess.STDOUT, preexec_fn=_preexec, timeout=JOB_WALL_S)
                sp = os.path.join(rdir, job.jid + ".repair_summary.json")
                if os.path.exists(sp) and os.path.exists(os.path.join(rdir, job.jid + ".json")):
                    s = json.load(open(sp)); final = rdir
                    rep["repair"].update(invoked=True, stopped=s.get("stopped"), seconds=s.get("seconds"), rounds=[{
                        "round": r.get("round"), "verdict": r.get("verdict"), "failed_runs": r.get("failed_runs"), "runs": r.get("runs"),
                        "actions": [scrub(json.dumps(a), job)[:300] for a in r.get("new_actions") or []],
                        "failed_installs": [scrub(x, job) for x in r.get("failed_installs") or []],
                        "planner": None if not r.get("plan") else {"model": "Qwen 3.8 27B", "diagnosis": scrub(str((r["plan"] or {}).get("diagnosis") or ""), job)[:600],
                                    "rejected": [scrub(json.dumps(x), job)[:300] for x in (r["plan"] or {}).get("rejected") or []][:10]},
                        "planner_ran": bool(r.get("plan"))} for r in s.get("rounds") or []])
                    job.stage("repair", "done", "%d round(s); %s" % (len(s.get("rounds") or []), s.get("stopped") or "no failed run left"))
                else:
                    job.stage("repair", "error", "repair driver produced no result; deterministic result kept")
        else:
            job.stage("repair", "skipped", "not enabled" if not m.get("repair") else "no failed script: nothing to repair")
        cc = json.load(open(os.path.join(final, job.jid + ".code_check.json"))); dj = json.load(open(os.path.join(final, job.jid + ".json")))
        ev = dj.get("evidence") or {}
        fr = len(failed(cc)); shipped_n = cc.get("numbers_compared") or 0
        rep["shipped_outputs"] = {"verdict": cc.get("verdict"), "numbers_compared": shipped_n, "mismatches": cc.get("mismatches") or 0,
                                  "match_share": cc.get("match_share"), "deterministic": cc.get("deterministic"),
                                  "files": [{"file": scrub(f.get("file"), job), "compared": f.get("n_compared"), "mismatches": f.get("n_mismatch")}
                                            for f in (cc.get("files") or [])[:60]]}
        rep["runs"] = [{"cmd": scrub(r.get("cmd"), job)[-300:], "rc": r.get("rc"), "tail": scrub(r.get("tail"), job)[-700:]} for r in cc.get("runs") or []]
        rep["sandbox"] = cc.get("sandbox"); rep["entry_rule"] = cc.get("entry_rule")
        # 5 published tables
        job.stage("tables", "running")
        label = "none"; pt = rep["published_tables"]
        rg = os.path.join(final, job.jid + ".regen_tokens.json")
        if tg and os.path.exists(rg):
            sc = PT.score(tgraw, rg, fr, shipped_n); label = sc["label"]
            import targets as T  # noqa: E402
            toks = json.load(open(rg)); exact, vals = T._index(toks)
            ds = {T.C._printed_decimals(t) for t in tg["targets"]}
            cache = {d: {round(v, d) for v in vals} for d in ds if 0 <= d <= 8}
            hit = [t for t in tg["targets"] if T._hit(t, exact, cache)]
            pt.update(found=sc["found"], coverage=sc["coverage"], chance_rate=sc["chance_rate"], p_value=sc["p_value"], label=label,
                      matched=hit[:300], unmatched=[t for t in tg["targets"] if t not in set(hit)][:300])
            job.stage("tables", "done", "%d of %d published table numbers regenerated (chance %.1f%%, p = %.3g)" % (sc["found"], sc["targets"], 100 * sc["chance_rate"], sc["p_value"]))
        else:
            job.stage("tables", "skipped", "no frozen targets" if not tg else "no regenerated numbers to compare")
        # 6 badge
        job.stage("badge", "running")
        fo = PT.outcome(dj.get("outcome"), cc.get("verdict") == "reproduced", shipped_n, label, fr)
        if fo == "replicated" and shipped_n and cc.get("verdict") == "reproduced":
            b = "KANCHAY VERIFIED"
        elif fo == "replicated":
            b = "PAPER-VERIFIED"
        else:
            b = {"partial": "PARTIAL", "failed": "FAILED"}.get(fo, "COULD NOT RUN")
        rep["outcome"] = {"final": fo, "runner_outcome": dj.get("outcome"), "reason": scrub(dj.get("reason"), job), "failed_runs": fr,
                          "runner_version": dj.get("version"), "could_not_run_cause": ev.get("could_not_run_cause")}
        rep["badge"] = {"label": b}
        rep["runtime_seconds"] = round(time.time() - t0); rep["issued_utc"] = now()
        rep["certificate_sha256"] = hashlib.sha256(json.dumps(rep, sort_keys=True).encode()).hexdigest()
        json.dump(rep, open(os.path.join(job.dir, "report.json"), "w"), indent=1)
        job.stage("badge", "done", b)
        job.st.update(state="done", finished_utc=now(), badge=b)
    except Exception as e:  # noqa: BLE001
        for s in job.st["stages"]:
            if s["state"] == "running":
                s["state"] = "error"; s["detail"] = scrub("%s: %s" % (type(e).__name__, e), job)[:400]
        job.st.update(state="error", error=scrub("%s: %s" % (type(e).__name__, e), job)[:400], finished_utc=now())
    finally:
        job.save()
        for d in (() if os.environ.get("PORTAL_KEEP_TMP") else (job.tmp,)) + ( os.path.join(INFRA, "overlay", job.jid), os.path.join(INFRA, "view", job.jid), os.path.join(INFRA, "work_rep", job.jid)):
            shutil.rmtree(d, ignore_errors=True)
        for k in ("package", "paper"):
            p = (m.get(k) or {}).get("path")
            if p and os.path.exists(p):
                os.remove(p)


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2])
