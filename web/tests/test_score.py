import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "verify"))
import score

def _write(lines):
    fd, path = tempfile.mkstemp(suffix=".jsonl"); os.close(fd)
    with open(path, "w") as f:
        for r in lines: f.write(json.dumps(r) + "\n")
    return path

class ScoreSchemas(unittest.TestCase):
    def test_new_schema_three_scored_with_interval(self):
        paper = "aa" * 16
        led = _write([
            {"claim_id": paper[:16] + ":q", "model": "m1", "probability": 0.8, "paper_sha256": paper, "time": "2026-01-01T00:00:00"},
            {"claim_id": paper[:16] + ":q", "model": "m1", "probability": 0, "paper_sha256": paper, "time": "2026-01-02T00:00:00"},
            {"claim_id": paper[:16] + ":q", "model": "m1", "probability": 1, "paper_sha256": paper, "time": "2026-01-03T00:00:00"},
        ])
        out = _write([
            {"pdf_sha256": paper, "question": "q", "outcome": 1, "source": "test", "resolved_at": "2026-06-01T00:00:00"},
        ])
        r = score.score(led, out)["m1"]
        self.assertEqual(r["n"], 3)
        self.assertIsNotNone(r["diff_ci"])
        self.assertEqual(len(r["diff_ci"]), 2)
        text = score.report({ "m1": r })
        self.assertIn("diff_ci=", text)
        self.assertIn("n=3", text)
        # integer 0 and 1 were scored: Brier = ((0.8-1)^2 + (0-1)^2 + (1-1)^2)/3
        self.assertAlmostEqual(r["brier"], ((0.8-1)**2 + 1 + 0) / 3)
        self.assertEqual(r["unscored"], 0)

    def test_forecast_after_resolved_at_is_excluded(self):
        paper = "bb" * 16
        led = _write([
            {"claim_id": paper[:16] + ":q", "model": "m2", "probability": 0.9, "paper_sha256": paper, "time": "2026-01-01T00:00:00"},
            {"claim_id": paper[:16] + ":q", "model": "m2", "probability": 0.1, "paper_sha256": paper, "time": "2026-12-01T00:00:00"},
        ])
        out = _write([
            {"paper_sha256": paper, "question": "q", "outcome": 1, "source": "test", "resolved_at": "2026-06-01T00:00:00"},
        ])
        r = score.score(led, out)["m2"]
        self.assertEqual(r["n"], 1)
        self.assertAlmostEqual(r["brier"], (0.9-1)**2)
        self.assertEqual(r["unscored"], 1)

    def test_old_schema_still_scores(self):
        paper = "cc" * 16
        led = _write([{"referee": "old", "pdf_sha256": paper, "calls": {"q": 0.2}, "ts": "2026-01-01T00:00:00"}])
        out = _write([{"pdf_sha256": paper, "question": "q", "outcome": 0, "source": "t"}])
        r = score.score(led, out)["old"]
        self.assertEqual(r["n"], 1)
        self.assertAlmostEqual(r["brier"], (0.2-0)**2)

if __name__ == "__main__": unittest.main()
