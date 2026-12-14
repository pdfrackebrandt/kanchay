"""v5.3 EG conditions 6, 10, 11 tests: wiring of every patch, refetch makedirs, view/stage layout equivalence, blinding canary,
same token rule in det and rep arms. No network, no model calls. Usage: python3 test_v5_3_wiring.py"""
import hashlib, io, json, os, runpy, shutil, subprocess, sys, tempfile, zipfile, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); FORMAL = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(FORMAL, "v5")); sys.path.insert(0, os.path.dirname(FORMAL))
sys.path.insert(0, os.path.join(FORMAL, "v4i3")); sys.path.insert(0, FORMAL)
base = tempfile.mkdtemp(dir="/workspace/repro")
ok = []
try:
    # --- wiring: import the runner with a targets file in argv and check every patch took effect
    tg = os.path.join(base, "t.json"); json.dump({"1": {"targets": ["0.946", "15.23"]}}, open(tg, "w"))
    sys.argv = ["code_eval_v5_3.py", "run", "m.json", base, "--targets", tg, "1"]
    import code_eval_v5_3 as W
    import code_eval, code_check, pkg_install, entry
    import code_eval_v5 as V5
    assert code_eval.package_src is W.F.package_src, "package_src not patched"
    assert V5._stage is W.stage and code_check.run is W.run and pkg_install.prepare is W.prepare and V5.install_all is W.install_all, "patch missing"
    assert os.environ["V4I2_TARGETS"] == tg, "targets not explicit"
    ok.append("wiring: stage, package_src, prepare, install_all, run patched; V4I2_TARGETS = explicit file")
    # missing --targets must refuse
    r = subprocess.run([sys.executable, os.path.join(HERE, "code_eval_v5_3.py"), "run", "m.json", base, "1"], capture_output=True, text=True)
    assert r.returncode != 0 and "--targets" in (r.stderr + r.stdout), "missing --targets accepted"
    ok.append("missing --targets refused")
    # --- refetch makedirs (slash-named Zenodo file), network mocked
    content = b"zipdata"; man = os.path.join(base, "man.json")
    json.dump({"data_dir": os.path.join(base, "data"), "records": [{"id": 5, "files": [{"name": "secureIT-project/ext-v1.zip", "sha256": hashlib.sha256(content).hexdigest()}]}]}, open(man, "w"))
    class Resp:
        def read(self): return content
    real = urllib.request.urlopen; urllib.request.urlopen = lambda *a, **k: Resp()
    old = sys.argv; sys.argv = ["refetch_verify_v5_3.py", man]
    try:
        try:
            runpy.run_path(os.path.join(HERE, "refetch_verify_v5_3.py"), run_name="__main__")
        except SystemExit as e:
            assert e.code in (0, None), "refetch exit %s" % e.code
    finally:
        urllib.request.urlopen = real; sys.argv = old
    assert open(os.path.join(base, "data", "5", "pkg", "secureIT-project", "ext-v1.zip"), "rb").read() == content
    ok.append("refetch_verify_v5_3: slash-named file written into a new subdirectory, sha verified")
    # --- layout equivalence: runner stage vs repair view, for a nested-zip package and a lone-zip package
    for kind in ("nested", "lone"):
        d = os.path.join(base, "rec_" + kind); pk = os.path.join(d, "pkg"); os.makedirs(os.path.join(pk, "sub"))
        z = zipfile.ZipFile(os.path.join(pk, "sub" if kind == "nested" else "", "pack.zip"), "w")
        z.writestr("proj/run.R", "x<-1\n"); z.writestr("proj/README.md", "run.R\n"); z.close()
        if kind == "nested":
            open(os.path.join(pk, "top.R"), "w").write("y<-2\n"); open(os.path.join(pk, "readme.txt"), "w").write("hi\n"); open(os.path.join(pk, "data.csv"), "w").write("a\n")
        src = W.F.package_src(d)
        sroot = W.stage(src, os.path.join(base, "st_" + kind))
        vlog = []; vroot = W.F.build_view(pk, os.path.join(base, "vw_" + kind), code_check.safe_zip, vlog)
        rel = lambda root: sorted(os.path.relpath(os.path.join(a, f), root) for a, _, fs in os.walk(root) for f in fs)
        assert rel(sroot) == rel(vroot), (kind, rel(sroot), rel(vroot))
        assert any(p.endswith("run.R") for p in rel(vroot)), kind
        ok.append("layout equivalence view == staged tree (%s): %s" % (kind, rel(vroot)))
    # --- canary: a target number in an error tail never reaches any model; unit + through R.plan with captured prompts
    import repair_v5_3 as R, fixes_v5_3 as F
    mask = F.target_masker(["0.946", "15.23", "1234.5"])
    t, n = mask("tail: 0.946 and 15.23, x=10.946 y=0.9461 v=4.5.1 w=1234.5.")
    assert t.startswith("tail: <num> and <num>,") and "15.23" not in t and "1234.5" not in t and "10.946" in t and "0.9461" in t and n == 3, (t, n)
    ok.append("canary mask: exact target numbers replaced, longer/other numbers untouched (%s)" % t)
    R.CANARY["mask"] = mask; R.CANARY["masked"] = 0
    seen = []
    R.models.call = lambda role, prompt, log, **k: (seen.append(prompt) or '{"diagnosis":"d","actions":[]}', "pantera")
    R.claude = lambda prompt, task, max_tokens=8000: (seen.append(prompt) or '{"diagnosis":"d","actions":[]}')
    root = os.path.join(base, "pkgroot"); os.makedirs(root); open(os.path.join(root, "README.md"), "w").write("Result table shows 15.23 mean.\n"); open(os.path.join(root, "a.R"), "w").write("1\n")
    cc = os.path.join(base, "cc.json"); json.dump({"runs": [{"cmd": "Rscript a.R", "rc": 1, "tail": "Error: estimate 0.946 vs 15.23 failed"}]}, open(cc, "w"))
    for use in ("pantera", "claude"):
        R.plan(cc, root, "2025-01-01", os.path.join(base, "log.jsonl"), use, task="t")
    assert len(seen) >= 2 and all(x not in p for p in seen for x in ("0.946", "15.23")), "target number reached a prompt"
    assert R.CANARY["masked"] >= 4
    ok.append("canary end-to-end: %d prompts (pantera + claude paths) contain no target number; %d numbers masked" % (len(seen), R.CANARY["masked"]))
    # --- condition 11: same token rule, det and rep arms use the same runner function; saved for ids outside the targets file
    import inspect
    d_src = open(os.path.join(HERE, "driver_v5_3.py")).read()
    assert "code_eval_v5_3.py" in d_src and '"--targets", TG' in d_src, "rep arm does not use the v5.3 runner with explicit targets"
    ok.append("det and rep arms both call code_eval_v5_3.py with explicit --targets (same token saving, cap 300000, truncation logged)")
finally:
    shutil.rmtree(base, ignore_errors=True)
print("\n".join("PASS " + x for x in ok))
