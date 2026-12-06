import json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v3"))
import reliable_audit as RA

C = {"statement": "For all x, x = x.", "label": "Lemma 1"}
ST = {"preamble": "", "head": "theorem t (x : ℕ) : x = x :="}


class Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class T(unittest.TestCase):
    def setUp(self):
        fd, RA.POOL_FILE = tempfile.mkstemp()
        json.dump({"order": ["openrouter:google/gemma-4-31b-it:free", "openrouter:baidu/ernie-5.5-flash-preview:free",
                             "zen:deepseek-v4.1-flash-free"]}, open(RA.POOL_FILE, "w"))

    def test_skips_judge_family_and_claude(self):
        seen = []
        def asker(m, p):
            seen.append(m)
            return '{"verdict": "FAITHFUL", "problems": []}'
        r = RA.audit(C, ST, ["openrouter:google/gemma-4-31b-it:free"], asker=asker)
        self.assertTrue(r["ok"])
        self.assertEqual(seen, ["openrouter:baidu/ernie-5.5-flash-preview:free"])

    def test_retries_then_succeeds(self):
        n = [0]
        def asker(m, p):
            n[0] += 1
            if n[0] < 5:
                raise RuntimeError("HTTP Error 429")
            return '{"verdict": "DIVERGE", "problems": ["x"]}'
        clk = Clock()
        r = RA.audit(C, ST, ["nemotron"], asker=asker, sleep=clk.sleep, now=clk.now)
        self.assertFalse(r["ok"])
        self.assertEqual(r["verdict"], "DIVERGE")
        self.assertEqual(r["tries"], 5)

    def test_fails_closed_only_after_min_time_and_tries(self):
        clk = Clock()
        r = RA.audit(C, ST, ["nemotron"], asker=lambda m, p: "", sleep=clk.sleep, now=clk.now)
        self.assertTrue(r["failed_closed"])
        self.assertGreaterEqual(r["tries"], RA.MIN_TRIES)
        self.assertGreaterEqual(clk.t, RA.MIN_SECONDS)
        self.assertEqual(sum(v["empty"] for v in r["failures"].values()), r["tries"])

    def test_qwen_order_override(self):
        seen = []
        r = RA.audit(C, ST, ["nemotron"], asker=lambda m, p: seen.append(m) or '{"verdict": "FAITHFUL"}', order=["selfhost"])
        self.assertEqual(seen, ["selfhost"])
        self.assertTrue(r["ok"])

    def test_family(self):
        self.assertEqual(RA.family("zen:hy4-flash-free"), "hunyuan")
        self.assertEqual(RA.family("selfhost"), "qwen")
        self.assertEqual(RA.family("anthropic:claude-haiku-5-5"), "claude")


if __name__ == "__main__":
    unittest.main()
