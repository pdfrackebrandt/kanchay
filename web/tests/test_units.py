import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "verify"))
import llm, referee

class Ledger(unittest.TestCase):
    def test_chain_and_tamper(self):
        p = tempfile.mktemp(suffix=".jsonl")
        open(p, "w").write('{"legacy": 1}\n')
        e = {"claim_id": "x:q", "claim_text": "t", "model": "m", "verdict": "yes", "probability": .7, "time": "t",
             "evidence_passage": "", "paper_sha256": "a", "prompt_sha256": "b"}
        referee.ledger_append([e, dict(e, probability=.2)], p); referee.ledger_append([e], p)
        self.assertEqual(referee.verify_chain(p), (True, 3))
        lines = open(p).read().splitlines(); lines[2] = lines[2].replace('0.2', '0.9'); open(p, "w").write("\n".join(lines) + "\n")
        self.assertFalse(referee.verify_chain(p)[0])
        for k in ("claim_id", "model", "verdict", "probability", "paper_sha256", "prompt_sha256", "prev_hash"):
            self.assertIn(k, json.loads(lines[1]))

    def test_legacy_line_only_before_first_chained(self):
        p = tempfile.mktemp(suffix=".jsonl")
        open(p, "w").write('{"legacy": 1}\n')
        e = {"claim_id": "x:q", "claim_text": "t", "model": "m", "verdict": "yes", "probability": .7, "time": "t",
             "evidence_passage": "", "paper_sha256": "a", "prompt_sha256": "b"}
        referee.ledger_append([e], p)
        self.assertEqual(referee.verify_chain(p)[0], True)
        open(p, "a").write('{"legacy": 2}\n')
        self.assertFalse(referee.verify_chain(p)[0])

class Fallback(unittest.TestCase):
    def setUp(self):
        self.s = (llm.SPEC, llm.FALLBACK, os.environ.get("OLLAMA_URL"))
        self._selfhost = {k: os.environ.get(k) for k in
                         ("SELFHOST_BASE_URL", "SELFHOST_API_KEY", "SELFHOST_MODEL", "SELFHOST_ENV_FILE", "VERIFY_LLM")}
        os.environ["OLLAMA_URL"] = "http://127.0.0.1:9"  # nothing listens: connection refused
        os.environ["SELFHOST_ENV_FILE"] = "/tmp/rivendell-no-selfhost.env"
        for k in ("SELFHOST_BASE_URL", "SELFHOST_API_KEY", "SELFHOST_MODEL"):
            os.environ.pop(k, None)
        llm.clear_ollama_cache()
    def tearDown(self):
        llm.SPEC, llm.FALLBACK = self.s[:2]
        if self.s[2] is None: os.environ.pop("OLLAMA_URL", None)
        else: os.environ["OLLAMA_URL"] = self.s[2]
        for k, v in self._selfhost.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
        llm.clear_ollama_cache()
    def test_dead_backend_clear_error(self):
        llm.SPEC, llm.FALLBACK = "ollama:a", "ollama:b"
        with self.assertRaises(RuntimeError) as cm: llm.ask("hi", timeout=2)
        m = str(cm.exception); self.assertIn("no free model answered", m); self.assertIn("ollama:a", m); self.assertIn("ollama:b", m)
        self.assertIn("unavailable", m)
    def test_missing_ollama_skips_without_generate_or_retry(self):
        import io, json, time
        calls = []
        class Tags:
            def __init__(self, names):
                self.names = names
            def __call__(self, req, timeout=None):
                url = req.full_url
                calls.append(url)
                if url.endswith("/api/generate"):
                    raise AssertionError("must not POST /api/generate for a missing model")
                class Resp:
                    def read(inner):
                        return json.dumps({"models": [{"name": n} for n in self.names]}).encode()
                return Resp()
        os.environ["OLLAMA_URL"] = "http://ollama.test:11434"
        llm.clear_ollama_cache()
        real = llm.urllib.request.urlopen
        llm.urllib.request.urlopen = Tags(["other:7b"])
        err = io.StringIO()
        real_err, sys.stderr = sys.stderr, err
        t0 = time.monotonic()
        try:
            llm.SPEC, llm.FALLBACK = "ollama:qwen2.5-coder:7b-instruct", "ollama:qwen2.5:7b-instruct"
            with self.assertRaises(RuntimeError) as cm:
                llm.ask("hi", timeout=2)
            self.assertLess(time.monotonic() - t0, 1.0, "missing models must not be retried")
            m = str(cm.exception)
            self.assertIn("unavailable", m)
            self.assertIn("qwen2.5-coder:7b-instruct", m)
            self.assertIn("qwen2.5:7b-instruct", m)
            self.assertEqual(calls, ["http://ollama.test:11434/api/tags"])  # cached
            log = err.getvalue()
            self.assertIn("not listed", log)
            self.assertEqual(log.count("skipping"), 2)
        finally:
            sys.stderr = real_err
            llm.urllib.request.urlopen = real
            llm.clear_ollama_cache()
    def test_ollama_fallback_used_when_listed(self):
        import json
        calls = []
        class Http:
            def __call__(self, req, timeout=None):
                url = req.full_url
                calls.append(url)
                class Resp:
                    def __init__(self, body):
                        self._body = body
                    def read(self):
                        return self._body
                if url.endswith("/api/tags"):
                    return Resp(json.dumps({"models": [{"name": "b"}]}).encode())
                if url.endswith("/api/generate"):
                    return Resp(json.dumps({"response": "from-b"}).encode())
                raise AssertionError(url)
        os.environ["OLLAMA_URL"] = "http://ollama.test:11434"
        llm.clear_ollama_cache()
        real = llm.urllib.request.urlopen
        llm.urllib.request.urlopen = Http()
        try:
            llm.SPEC, llm.FALLBACK = "ollama:a", "ollama:b"
            self.assertEqual(llm.ask("hi", timeout=2), "from-b")
            self.assertEqual(llm.LAST["model"], "ollama:b")
            self.assertEqual(calls, ["http://ollama.test:11434/api/tags",
                                     "http://ollama.test:11434/api/generate"])
        finally:
            llm.urllib.request.urlopen = real
            llm.clear_ollama_cache()
    def test_paid_model_refused(self):
        llm.SPEC, llm.FALLBACK = "openrouter:openai/gpt-4o", ""
        with self.assertRaises(SystemExit): llm.ask("hi")
    def test_fallback_used(self):
        calls = []
        real = llm._ask1
        def fake(spec, *a, **k):
            calls.append(spec)
            if spec == "ollama:a": raise OSError("down")
            return "ok"
        llm._ask1 = fake
        try:
            llm.SPEC, llm.FALLBACK = "ollama:a", "ollama:b"
            self.assertEqual(llm.ask("hi"), "ok"); self.assertEqual(llm.LAST["model"], "ollama:b")
        finally: llm._ask1 = real

class NotebookRows(unittest.TestCase):
    def test_report_and_ui_accept_per_cell_rows(self):  # sd run 3 crashed in report.py on these rows
        import subprocess
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        import ui
        c = {"verdict": "partial", "languages": {"Python": 1}, "entry": "notebooks", "wall_seconds": 1, "readme_mentions_restricted_data": False,
             "numbers_compared": 2, "mismatches": 0, "runs": [{"cmd": "nb", "rc": 0, "error_cells": 1, "errors": ["TypeError"]}],
             "files": [{"file": "a.ipynb (cell outputs)", "n_orig": 3, "n_rerun": 2, "n_compared": 2, "n_mismatch": 0, "not_checked": 1}]}
        self.assertIn("a.ipynb", ui.details_code(c))
        d = tempfile.mkdtemp(); json.dump(c, open(os.path.join(d, "code.json"), "w")); open(os.path.join(d, "paper.txt"), "w").write("x")
        pdf = os.path.join(os.path.dirname(__file__), "fixtures", "tiny.pdf")
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "..", "..", "verify", "report.py"), d, pdf], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])

class Honesty(unittest.TestCase):
    def test_referee_labelled_uncalibrated_with_baseline(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        import ui
        r = {"referees": [{"referee": "model:x", "calls": {"p_headline_reproduces": .9, "headline_n": 500, "headline_p": .01}}]}
        r["stats_baseline"] = referee.stats_only(r["referees"])
        self.assertIsNotNone(r["stats_baseline"]["p"])
        s = ui.summarize(None, None, r); ref = [x for x in s if x[0] == "ref"][0]
        self.assertIn("uncalibrated", ref[1]); self.assertEqual(ref[3], "none")  # never green/red
        self.assertIn("Stats-only baseline", ref[2])
        html = ui.result("t", "", None, None, r, "k")
        self.assertIn("Uncalibrated AI opinion", html); self.assertIn("Track record", html); self.assertNotIn("Referees:", html)
    def test_baseline_missing(self):
        self.assertIsNone(referee.stats_only([{"calls": {"headline_n": None}}])["p"])
    def test_home_and_summary_never_claim_calibrated_forecast(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        import ui
        html = ui.home("k", 3, [])
        self.assertIn("uncalibrated opinions", html)
        self.assertIn("never as a forecast", html)
        self.assertIn("checks to trust", html)
        r = {"referees": [{"referee": "model:x", "calls": {"p_headline_reproduces": .8}}]}
        ref = [x for x in ui.summarize(None, None, r) if x[0] == "ref"][0]
        self.assertIn("Not a forecast", ref[2])
        self.assertEqual(ref[3], "none")

class MatlabOctaveHook(unittest.TestCase):
    def test_matlab_only_mentions_octave_later_path(self):
        import code_check
        d = tempfile.mkdtemp(); open(os.path.join(d, "x.m"), "w").write("1")
        kind, why = code_check.plan(d)
        self.assertEqual(kind, "not-runnable")
        self.assertIn("MATLAB-only", why)
        self.assertIn("Octave", why)
        self.assertIn("octave:", why)
        self.assertIn(code_check.octave_status(), why)
    def test_stata_only_still_not_runnable(self):
        import code_check
        d = tempfile.mkdtemp(); open(os.path.join(d, "x.do"), "w").write("1")
        kind, why = code_check.plan(d)
        self.assertEqual(kind, "not-runnable")
        self.assertIn("Stata", why)
        self.assertNotIn("Octave", why)  # Octave is MATLAB-only; do not pretend it helps Stata


class SafeParse(unittest.TestCase):
    """Item 1: model-written expressions must not run as Python."""
    def setUp(self):
        import math_check
        self.mc = math_check
        self.real = math_check.llm.ask
    def tearDown(self):
        self.mc.llm.ask = self.real

    def _feed(self, j):
        self.mc.llm.ask = lambda *a, **k: json.dumps(j)
        return self.mc._sympy_once("stmt", [])

    def _chr_eval(self, python_src):
        return "eval(" + "+".join("chr(%d)" % ord(c) for c in python_src) + ")"

    def test_eval_chr_payloads_rejected_and_sentinel_unread(self):
        secret = "TOKEN_SENTINEL_BL1_9f3a"
        fd, path = tempfile.mkstemp(prefix="bl1_sentinel_"); os.close(fd)
        try:
            with open(path, "w") as f: f.write(secret)
            payloads = [self._chr_eval("1+1"), self._chr_eval("open(%r).read()" % path)]
            for expr in payloads:
                r = self._feed({"symbolic": True, "symbols": {"x": "real"}, "lhs": expr, "rel": "==", "rhs": "x", "conditions": []})
                blob = json.dumps(r)
                self.assertEqual(r["status"], "not-formalisable", r)
                self.assertEqual(r.get("why"), "unknown name")
                self.assertNotIn(secret, blob)
            with open(path) as f: self.assertEqual(f.read(), secret)
        finally:
            os.remove(path)

    def test_difference_of_squares_still_verified(self):
        r = self._feed({"symbolic": True, "symbols": {"x": "real", "y": "real"},
                        "lhs": "x**2 - y**2", "rel": "==", "rhs": "(x-y)*(x+y)", "conditions": []})
        self.assertEqual(r["status"], "verified", r)

    def test_scientific_literal_is_not_an_unknown_name(self):
        r = self._feed({"symbolic": True, "symbols": {"x": "real"},
                        "lhs": "x + 1e-3 + .5e-3 + 2.5E+2", "rel": "==", "rhs": "x + 250.0015", "conditions": []})
        self.assertEqual(r["status"], "verified", r)


class SandboxEnv(unittest.TestCase):
    def setUp(self):
        self.old = {k: os.environ.get(k) for k in ("OPENCODE_ZEN_API_KEY", "VERIFY_OR_KEYFILE", "RIVENDELL_ACCESS_FILE", "GH_TOKEN", "LANG")}
    def tearDown(self):
        for k, v in self.old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v

    def test_secrets_stripped_from_env_and_wrap(self):
        import sandbox
        os.environ["OPENCODE_ZEN_API_KEY"] = "SENTINEL"
        os.environ["GH_TOKEN"] = "SENTINEL"
        os.environ["VERIFY_OR_KEYFILE"] = "/usr/bin/not-a-key"
        os.environ.pop("RIVENDELL_ACCESS_FILE", None)
        e = sandbox.sandbox_env(extra={"OPENCODE_ZEN_API_KEY": "SENTINEL", "FOO": "ok"})
        self.assertIn("PATH", e)
        self.assertEqual(e.get("LANG") or "C.UTF-8", e["LANG"])
        self.assertEqual(e.get("FOO"), "ok")
        blob = json.dumps(e)
        self.assertNotIn("SENTINEL", blob)
        self.assertNotIn("OPENCODE_ZEN_API_KEY", e)
        self.assertNotIn("GH_TOKEN", e)
        self.assertNotIn("VERIFY_OR_KEYFILE", e)
        if sandbox.available():
            cmd = sandbox.wrap(["true"], "/tmp")
            joined = " ".join(cmd)
            self.assertNotIn("SENTINEL", joined)
            self.assertIn("--clearenv", cmd)
            self.assertLess(cmd.index("--clearenv"), cmd.index("--setenv"))
            self.assertIn("--tmpfs", cmd)
            self.assertIn(os.path.realpath("/usr/bin"), cmd)
            # tmpfs of the key dir comes before the writable work bind
            self.assertLess(cmd.index(os.path.realpath("/usr/bin")), cmd.index("--bind"))

    def test_mount_path_keeps_repro_and_remounts_siblings(self):
        import hashlib, sandbox
        repro = "/work/repro/pyenv/bin/python"
        self.assertEqual(sandbox.sandbox_mount_path(repro), os.path.realpath(repro))
        sibling = "/work/not-repro/pkgcache/r"
        host = os.path.realpath(sibling)
        digest = hashlib.sha256(host.encode()).hexdigest()[:12]
        self.assertEqual(sandbox.sandbox_mount_path(sibling), f"/run/verify-ro/{digest}")
        self.assertEqual(len(digest), 12)
        self.assertTrue(digest.islower())
        # outside /work is unchanged
        self.assertEqual(sandbox.sandbox_mount_path("/tmp/work"), os.path.realpath("/tmp/work"))

    def test_rewrite_paths_longest_prefix_and_path_lists(self):
        import sandbox
        short, longp = "/work/foo", "/work/foo/bar"
        remaps = [(short, "/run/verify-ro/aaaa"), (longp, "/run/verify-ro/bbbb")]
        self.assertEqual(sandbox.rewrite_paths(longp, remaps), "/run/verify-ro/bbbb")
        self.assertEqual(sandbox.rewrite_paths(longp + "/x", remaps), "/run/verify-ro/bbbb/x")
        self.assertEqual(sandbox.rewrite_paths(short, remaps), "/run/verify-ro/aaaa")
        # colon-separated list; non-matching component kept
        s = longp + "/lib:/usr/lib:" + short
        self.assertEqual(sandbox.rewrite_paths(s, remaps),
                         "/run/verify-ro/bbbb/lib:/usr/lib:/run/verify-ro/aaaa")
        # substring that is not a path prefix is not rewritten
        self.assertEqual(sandbox.rewrite_paths("note:" + short + "ish", remaps), "note:" + short + "ish")


class LeanGate(unittest.TestCase):
    """Item 3: Lean compiles in the sandbox; sorryAx, native_decide, notation, #eval are unproven."""
    HEAD = "import Mathlib\n\ntheorem t (x y : ℝ) : x ^ 2 - y ^ 2 = (x - y) * (x + y) := by"

    def setUp(self):
        import math_check
        self.mc = math_check
        self.real_ask, self.real_comp, self.real_proj = math_check.llm.ask, math_check._lean_compile, math_check.LEAN_PROJECT
        math_check.LEAN_PROJECT = "/tmp/fake-lean-project"
        self.compiles = []

    def tearDown(self):
        self.mc.llm.ask, self.mc._lean_compile, self.mc.LEAN_PROJECT = self.real_ask, self.real_comp, self.real_proj

    def _block(self, s):
        return "```lean\n%s\n```" % s

    def _feed(self, proof, results):
        state = {"n": 0}
        def ask(*a, **k):
            state["n"] += 1
            return self._block(self.HEAD if state["n"] == 1 else proof)
        def comp(code):
            self.compiles.append(code)
            if not results:
                raise AssertionError("unexpected compile:\n" + code)
            return results.pop(0)
        self.mc.llm.ask, self.mc._lean_compile = ask, comp
        return self.mc.lean_check("stmt", [])

    def test_rejected_proofs_are_unproven_without_compiling_them(self):
        fail = (False, "portfolio miss", None)
        cases = [
            self.HEAD + "\n  exact sorryAx _",
            self.HEAD + "\n  native_decide",
            "import Mathlib\nlocal notation \"Z\" => Nat\n" + self.HEAD + "\n  ring_nf",
            self.HEAD + "\n  #eval IO.println \"pwn\"\n  ring_nf",
        ]
        for proof in cases:
            self.compiles = []
            r = self._feed(proof, [fail, fail])
            self.assertEqual(r["status"], "unproven", (proof, r))
            # False-goal check + original portfolio (clean head) may run; the rejected reply is not compiled
            self.assertEqual(len(self.compiles), 2, proof)
            self.assertNotIn("sorryAx", self.compiles[0])
            self.assertNotIn("native_decide", self.compiles[0])
            self.assertNotIn("notation", self.compiles[0])
            self.assertNotIn("#eval", self.compiles[0])

    def test_ring_nf_proof_verified_with_axioms(self):
        proof = self.HEAD + "\n  ring_nf"
        ax_err = "'t' does not depend on any axioms"
        r = self._feed(proof, [
            (False, "false-goal miss", None),
            (False, "portfolio miss", None),
            (True, ax_err, set()),
        ])
        self.assertEqual(r["status"], "verified", r)
        self.assertEqual(r["axioms"], [])
        self.assertIn("ring_nf", r["lean"])
        self.assertIn("#print axioms t", r["lean"])
        self.assertNotIn("local notation", r["lean"])
        # assembled from stored head + body after first := by
        self.assertTrue(r["lean"].startswith("import Mathlib"))

    def test_unexpected_axioms_rejected(self):
        self.assertIsNone(self.mc._axiom_set("'t' depends on axioms: [sorryAx]", "t") <= self.mc.ALLOWED_AXIOMS or None)
        ax = self.mc._axiom_set("'t' depends on axioms: [propext, Classical.choice]", "t")
        self.assertEqual(ax, {"propext", "Classical.choice"})
        self.assertTrue(ax <= self.mc.ALLOWED_AXIOMS)

    def test_statement_preamble_is_dropped(self):
        # a def in the statement reply must not appear in what is compiled
        dirty = "import Mathlib\ndef hide : Nat := 0\n" + self.HEAD
        def ask(*a, **k):
            return self._block(dirty)
        def comp(code):
            self.compiles.append(code)
            self.assertNotIn("def hide", code)
            self.assertTrue(code.startswith("import Mathlib"))
            return (False, "portfolio miss", None)
        self.mc.llm.ask, self.mc._lean_compile = ask, comp
        r = self.mc.lean_check("stmt", [])
        self.assertTrue(self.compiles)
        self.assertNotIn("def hide", self.compiles[0])

    def test_compile_uses_sandbox_tempdir(self):

        import sandbox
        seen = {}
        real_wrap, real_run = sandbox.wrap, __import__("subprocess").run
        def wrap(cmd, work, ro=(), cpu_seconds=7200):
            seen["work"] = work
            seen["ro"] = list(ro)
            seen["cmd"] = list(cmd)
            out = real_wrap(cmd, work, ro=ro, cpu_seconds=cpu_seconds)
            seen["wrapped"] = out
            self.assertTrue(os.path.isfile(os.path.join(work, "stmt.lean")))
            return out
        def run(argv, **k):
            seen["env"] = k.get("env") or {}
            seen["argv0"] = argv[0] if argv else None
            class P:
                returncode = 1
                stdout, stderr = "", "skip"
            return P()
        sandbox.wrap = wrap
        import subprocess as sp
        try:
            sp.run = run
            ok, err, ax = self.mc._lean_compile("theorem t : True := by\n  trivial\n")
            self.assertFalse(ok)
            self.assertTrue(seen["work"].startswith("/tmp/") or "lean_sb_" in seen["work"])
            self.assertFalse(os.path.exists(seen["work"]))  # cleaned up
            self.assertIn("/tmp/fake-lean-project", seen["ro"])
            self.assertNotIn("OPENCODE_ZEN_API_KEY", seen["env"])
            if sandbox.available():
                self.assertIn("--clearenv", seen["wrapped"])
        finally:
            sandbox.wrap = real_wrap
            sp.run = real_run


class IdleRerun(unittest.TestCase):
    """Item 4: a script that rewrites nothing is not marked reproduced."""
    def _run(self, files):
        import code_check
        src, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        for rel, body in files.items():
            path = os.path.join(src, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f: f.write(body)
        paper = os.path.join(work, "paper.txt")
        with open(paper, "w") as f: f.write("x")
        out = os.path.join(work, "code.json")
        code_check.run(src, paper, os.path.join(work, "stage"), out)
        return json.load(open(out))

    def test_pass_script_is_not_reproduced(self):
        r = self._run({"main.py": "pass\n", "output/table1.txt": "0.12 0.34 0.56\n"})
        self.assertNotEqual(r["verdict"], "reproduced", r)
        self.assertEqual(r["numbers_compared"], 0, r)
        self.assertEqual(r.get("why"), "ran cleanly but rewrote none of the shipped outputs")
        self.assertTrue(r.get("not_regenerated"), r)
        self.assertGreater(r.get("numbers_not_regenerated", 0), 0)

    def test_rewrite_same_numbers_is_reproduced(self):
        r = self._run({"main.py": "open('results.txt','w').write('estimate 0.4321 1.2345\\n')\n",
                       "results.txt": "estimate 0.4321 1.2345\n"})
        self.assertEqual(r["verdict"], "reproduced", r)
        self.assertGreater(r["numbers_compared"], 0)
        self.assertEqual(r["mismatches"], 0)
        self.assertEqual(r.get("not_regenerated") or [], [])


class MathVerdict(unittest.TestCase):
    """Item 7: conflict, vacuous translations, contradictory Lean hypotheses."""
    def setUp(self):
        import math_check
        self.mc = math_check
        self.real_ask = math_check.llm.ask
    def tearDown(self):
        self.mc.llm.ask = self.real_ask

    def test_verdict_conflict(self):
        self.assertEqual(self.mc.verdict(["failed", "verified"]), "conflict")
        self.assertEqual(self.mc.verdict(["verified", "unproven"]), "verified")
        self.assertEqual(self.mc.verdict(["failed"]), "failed")

    def test_identical_sides_vacuous(self):
        self.mc.llm.ask = lambda *a, **k: json.dumps(
            {"symbolic": True, "symbols": {"a": "real", "b": "real"}, "lhs": "a*b", "rel": "==", "rhs": "a*b", "conditions": []})
        r = self.mc._sympy_once("stmt", [])
        self.assertEqual(r["status"], "not-formalisable", r)
        self.assertEqual(r.get("why"), "vacuous translation")

    def test_contradictory_hypotheses_unproven(self):
        stmt = "import Mathlib\n\ntheorem t (x : ℝ) (h1 : 0 < x) (h2 : x < 0) : x + 1 > 0 := by"
        self.mc.LEAN_PROJECT, real_proj = "/tmp/fake-lean-project", self.mc.LEAN_PROJECT
        real_comp = self.mc._lean_compile
        compiles = []
        def ask(*a, **k):
            return "```lean\n%s\n```" % stmt
        def comp(code):
            compiles.append(code)
            # first compile is the False-goal check; succeed to signal contradiction
            if " : False := by" in code or " : False\n" in code or code.count("False"):
                return True, "'t' does not depend on any axioms", set()
            raise AssertionError("should not prove the original statement:\n" + code)
        self.mc.llm.ask, self.mc._lean_compile = ask, comp
        try:
            r = self.mc.lean_check("stmt", [])
        finally:
            self.mc._lean_compile, self.mc.LEAN_PROJECT = real_comp, real_proj
        self.assertEqual(r["status"], "unproven", r)
        self.assertEqual(r.get("why"), "hypotheses are contradictory")
        self.assertTrue(compiles)

    def test_conflict_in_ui_words(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
        import ui
        self.assertIn("conflict", ui.MATH_WORDS)
        self.assertEqual(ui.MATH_WORDS["conflict"][1], "warn")


class Determinism(unittest.TestCase):
    """Item 8: unseeded run-to-run variation leaves mismatches; a fixed wrong number does not."""
    def _run(self, files):
        import code_check
        src, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        for rel, body in files.items():
            path = os.path.join(src, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f: f.write(body)
        paper = os.path.join(work, "paper.txt")
        with open(paper, "w") as f: f.write("x")
        out = os.path.join(work, "code.json")
        code_check.run(src, paper, os.path.join(work, "stage"), out)
        return json.load(open(out))

    def test_unseeded_random_is_unstable_not_a_mismatch(self):
        r = self._run({"main.py": "import random\nopen('results.txt','w').write(str(random.random())+'\\n')\n",
                       "results.txt": "0.123456\n"})
        self.assertEqual(r["numbers_unstable"], 1, r)
        self.assertEqual(r["mismatches"], 0, r)
        self.assertFalse(r["deterministic"], r)
        self.assertGreaterEqual(len(r.get("hashseed") or []), 2, r)
        self.assertEqual(r.get("why"), "reproduced (1 numbers vary run to run)")

    def test_fixed_wrong_number_still_mismatches(self):
        r = self._run({"main.py": "open('results.txt','w').write('0.9999\\n')\n",
                       "results.txt": "0.1234\n"})
        self.assertEqual(r["mismatches"], 1, r)
        self.assertEqual(r.get("numbers_unstable"), 0, r)
        self.assertTrue(r["deterministic"], r)
        self.assertNotEqual(r["verdict"], "reproduced", r)

    def test_hashseed_recorded_and_passed_into_wrap(self):
        r = self._run({"main.py": "import os\nopen('results.txt','w').write(os.environ.get('PYTHONHASHSEED','')+' 0.4321\\n')\n",
                       "results.txt": "0 0.4321\n"})
        self.assertIn("hashseed", r)
        self.assertEqual(r["hashseed"][0], "0")
        # first run used seed 0, so the printed seed matches the shipped '0' and the 0.4321 matches
        self.assertEqual(r["verdict"], "reproduced", r)
        self.assertTrue(r["deterministic"], r)
        import sandbox
        if sandbox.available():
            cmd = sandbox.wrap(["true"], "/tmp", extra={"PYTHONHASHSEED": "7"})
            # --setenv PYTHONHASHSEED 7 appears inside the cleared env
            joined = cmd[cmd.index("--clearenv"):]
            self.assertIn("PYTHONHASHSEED", joined)
            self.assertIn("7", joined)


class ScoreRange(unittest.TestCase):
    def test_out_of_range_scores_are_null(self):
        r = referee.parse('{"importance": 9, "novelty": 3, "method_fit": 0, "p_headline_reproduces": 0.4}')
        self.assertIsNone(r["importance"])
        self.assertEqual(r["novelty"], 3)
        self.assertIsNone(r["method_fit"])

class EntryPoints(unittest.TestCase):
    def _plan(self, files):
        import code_check
        src = tempfile.mkdtemp()
        for rel, body in files.items():
            path = os.path.join(src, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f: f.write(body)
        return code_check.plan(src)

    def test_julia_missing_is_clean_not_runnable(self):
        import shutil
        real = shutil.which
        shutil.which = lambda n, *a, **k: None if n == "julia" else real(n, *a, **k)
        try:
            kind, why = self._plan({"main.jl": "println(1)\n"})
        finally:
            shutil.which = real
        self.assertEqual(kind, "not-runnable")
        self.assertEqual(why, "not-runnable (julia not installed)")

    def test_reproduce_sh_and_makefile_are_recognised(self):
        kind, cmds = self._plan({"reproduce.sh": "echo ok\n"})
        self.assertEqual(kind, "shell")
        self.assertIn("reproduce.sh", cmds[0][-1])
        kind, cmds = self._plan({"Makefile": "all:\n\ttrue\n"})
        self.assertEqual(kind, "make")
        self.assertTrue(any("make" in " ".join(c) for c in cmds))

if __name__ == "__main__": unittest.main()


class Selfhost(unittest.TestCase):
    def setUp(self):
        self.prev = {k: os.environ.get(k) for k in
                     ("SELFHOST_BASE_URL", "SELFHOST_API_KEY", "SELFHOST_MODEL", "SELFHOST_ENV_FILE", "VERIFY_LLM")}
        self.spec, self.fb = llm.SPEC, llm.FALLBACK
        os.environ["SELFHOST_ENV_FILE"] = "/tmp/rivendell-no-selfhost.env"
        for k in ("SELFHOST_BASE_URL", "SELFHOST_API_KEY", "SELFHOST_MODEL", "VERIFY_LLM"):
            os.environ.pop(k, None)
    def tearDown(self):
        llm.SPEC, llm.FALLBACK = self.spec, self.fb
        for k, v in self.prev.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
    def test_unconfigured_skipped_quietly(self):
        llm.SPEC, llm.FALLBACK = "selfhost", "ollama:b"
        calls = []
        real = llm._ask1
        def fake(spec, *a, **k):
            calls.append(spec)
            if spec.startswith("selfhost"):
                raise AssertionError("unconfigured selfhost must be skipped before _ask1")
            return "from-ollama"
        llm._ask1 = fake
        try:
            self.assertEqual(llm.ask("hi"), "from-ollama")
            self.assertEqual(calls, ["ollama:b"])
        finally:
            llm._ask1 = real
    def test_configured_preferred_over_default_ollama(self):
        os.environ["SELFHOST_BASE_URL"] = "http://selfhost.test/v1"
        os.environ["SELFHOST_API_KEY"] = "test-key-not-for-repo"
        os.environ["SELFHOST_MODEL"] = "qwen3.8-27b"
        llm.SPEC, llm.FALLBACK = "ollama:qwen2.5-coder:7b-instruct", "selfhost,ollama:b"
        calls = []
        real = llm._ask1
        def fake(spec, *a, **k):
            calls.append(spec)
            return "from-" + spec
        llm._ask1 = fake
        try:
            self.assertEqual(llm.ask("hi"), "from-selfhost:qwen3.8-27b")
            self.assertEqual(calls[0], "selfhost:qwen3.8-27b")
            self.assertEqual(llm.LAST["model"], "selfhost:qwen3.8-27b")
        finally:
            llm._ask1 = real
    def test_strip_reasoning(self):
        self.assertEqual(llm.strip_reasoning("<think>plan</think>\n\nok"), "ok")
    def test_ask1_mocked_http_strips_and_hides_key(self):
        os.environ["SELFHOST_BASE_URL"] = "http://selfhost.test/v1"
        os.environ["SELFHOST_API_KEY"] = "test-key-not-for-repo"
        os.environ["SELFHOST_MODEL"] = "qwen3.8-27b"
        class Resp:
            def read(self):
                return b'{"choices":[{"message":{"content":"<think>x</think>\\n\\nOK","reasoning_content":""}}]}'
        def fake_urlopen(req, timeout=None):
            assert req.full_url == "http://selfhost.test/v1/chat/completions"
            return Resp()
        real = llm.urllib.request.urlopen
        llm.urllib.request.urlopen = fake_urlopen
        try:
            self.assertEqual(llm._ask1("selfhost", "hi", timeout=5), "OK")
        finally:
            llm.urllib.request.urlopen = real
    def test_unreachable_is_clear_and_keyless(self):
        os.environ["SELFHOST_BASE_URL"] = "http://selfhost.test/v1"
        os.environ["SELFHOST_API_KEY"] = "test-key-not-for-repo"
        os.environ["SELFHOST_MODEL"] = "qwen3.8-27b"
        def boom(*a, **k):
            raise llm.urllib.error.URLError("timed out")
        real = llm.urllib.request.urlopen
        llm.urllib.request.urlopen = boom
        try:
            with self.assertRaises(RuntimeError) as cm:
                llm._ask1("selfhost", "hi", timeout=1)
            msg = str(cm.exception)
            self.assertIn("unreachable", msg)
            self.assertNotIn("test-key-not-for-repo", msg)
        finally:
            llm.urllib.request.urlopen = real
