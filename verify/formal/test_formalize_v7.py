import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formalize_v7 as V7

POOL = ["openrouter:baidu/ernie-5.5-flash-preview:free", "openrouter:google/gemma-4-31b-it:free",
        "openrouter:inclusionai/ling-3.2-flash:free", "zen:mimo-v2.6-flash-free"]


class Repl:
    pass


def st(n):
    return {"ok": True, "preamble": "", "head": "theorem t%d : True := by" % n, "name": "t%d" % n}


class V7Test(unittest.TestCase):
    def setUp(self):
        self.saved = (V7.RA.pool, V7.RA.audit, V7.F.faithfulness, V7.V3.state, V7.V2.vacuity, V7.F.attempt, V7.F.negation)
        V7.RA.pool = lambda: list(POOL)
        V7.V2.vacuity = lambda repl, s: ""
        V7.F.attempt = lambda *a, **k: {"ok": False}
        V7.F.negation = lambda h: None
        self.restated = []
        self.audits = []

        def state(repl, c, raw, feedback0="", tries=None):
            self.restated.append(feedback0)
            return st(len(self.restated))
        V7.V3.state = state

    def tearDown(self):
        (V7.RA.pool, V7.RA.audit, V7.F.faithfulness, V7.V3.state, V7.V2.vacuity, V7.F.attempt, V7.F.negation) = self.saved

    def judges(self, verdicts):
        it = iter(verdicts)

        def fa(c, s, log):
            v = next(it)
            return {"faithful": v == "FAITHFUL", "backtranslation": "x", "backtranslator": "b",
                    "judge_bt": {"model": "openrouter:nvidia/nemotron-3.5-super-vl:free", "verdict": v, "problems": ["quantifier range wrong"]},
                    "judge_direct": {"model": "longcat", "verdict": v, "problems": []}, "why": "verdicts"}
        V7.F.faithfulness = fa

    def auditor(self, answers):
        it = iter(answers)

        def audit(c, s, jm, raw, order=None, **k):
            self.audits.append(list(order))
            v = next(it)
            m = order[0] if order and v else None
            return {"model": m, "verdict": v, "problems": ["missing hypothesis h"] if v == "DIVERGE" else [], "ok": v == "FAITHFUL"}
        V7.RA.audit = audit

    def run1(self):
        return V7.core(Repl(), {"arxiv": "2609.00001v1"}, {"label": "Lemma 1", "statement": "s"}, "/dev/null")

    def test_pass_after_audit_feedback(self):
        self.judges(["FAITHFUL", "FAITHFUL"])
        self.auditor(["DIVERGE", "FAITHFUL", "FAITHFUL", "FAITHFUL"])
        r = self.run1()
        self.assertEqual(r["rounds_needed"], 1)
        self.assertEqual(r["outcome"], "could-not-prove")
        self.assertIn("missing hypothesis h", self.restated[1])
        self.assertNotIn("ernie", self.restated[1].lower())
        first, second = self.audits[0][0], self.audits[1][0]
        independent = self.audits[2]
        self.assertTrue(all(V7.RA.family(m) not in {V7.RA.family(first), V7.RA.family(second), "nemotron"} for m in independent))
        self.assertEqual(self.audits[3], ["selfhost"])

    def test_judge_objection_is_fed_back_and_rounds_capped(self):
        self.judges(["DIVERGE"] * 4)
        self.auditor([])
        r = self.run1()
        self.assertEqual(len(r["v7_rounds"]), V7.ROUNDS + 1)
        self.assertEqual(r["outcome"], "could-not-state")
        self.assertIn("quantifier range wrong", self.restated[1])

    def test_unavailable_audit_stops_and_fails_closed(self):
        self.judges(["FAITHFUL"])
        self.auditor([None])
        r = self.run1()
        self.assertEqual(len(r["v7_rounds"]), 1)
        self.assertTrue(r["faithfulness"]["gate_unavailable"])
        self.assertEqual(r["outcome"], "could-not-state")

    def test_no_independent_auditor_left_fails_closed(self):
        V7.RA.pool = lambda: [POOL[0]]
        self.judges(["FAITHFUL"])
        self.auditor(["FAITHFUL", "FAITHFUL"])
        r = self.run1()
        self.assertEqual(r["second_audit"]["why"], "no independent auditor left")
        self.assertFalse(r["faithfulness"]["faithful"])

    def test_draw_is_seeded_per_round_and_never_claude(self):
        c = {"arxiv": "a", "label": "b"}
        self.assertEqual(V7.draw(c, 1, set()), V7.draw(c, 1, set()))
        with self.assertRaises(RuntimeError):
            V7.not_claude(["anthropic:claude-haiku-5-5"])

    def test_missing_judge_is_asked_again_and_given_verdict_kept(self):
        calls = []

        def fa(c, s, log):
            return {"faithful": False, "backtranslation": "x", "judge_bt": {"model": "n", "verdict": None},
                    "judge_direct": {"model": "l", "verdict": "FAITHFUL", "problems": []}}
        V7.F.faithfulness = fa
        saved = V7.F.models.call

        def call(role, prompt, log, *a, **k):
            calls.append(role)
            return ('{"verdict": "DIVERGE", "problems": ["p"]}' if len(calls) > 1 else None), "n"
        V7.F.models.call = call
        try:
            r = V7.judged({"label": "x", "statement": "s"}, st(0), "/dev/null", sleep=lambda t: None)
        finally:
            V7.F.models.call = saved
        self.assertEqual(calls, ["judge_bt", "judge_bt"])
        self.assertEqual(r["judge_direct"]["verdict"], "FAITHFUL")
        self.assertEqual(r["judge_bt"]["verdict"], "DIVERGE")
        self.assertFalse(r["faithful"])
        self.assertEqual(r["judge_retries"], 2)


if __name__ == "__main__":
    unittest.main()
