"""Item 17: OpenTimestamps script, dry-run only (no real stamp)."""
import hashlib, json, os, tempfile, unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "verify"))
import ots_stamp


class OtsDryRun(unittest.TestCase):
    def test_dry_run_hash_matches_file_and_writes_no_ots(self):
        work = Path(tempfile.mkdtemp())
        ledger = work / "ledger.jsonl"
        ledger.write_text('{"n": 1}\n{"n": 2}\n')
        expected = hashlib.sha256(ledger.read_bytes()).hexdigest()
        out = work / "receipt.ots.dry-run"
        # default invocation is dry-run (no --stamp)
        rc = ots_stamp.main([str(ledger), "--out", str(out)])
        self.assertEqual(rc, 0)
        rec = json.loads(out.read_text())
        self.assertEqual(rec["hash"], expected)
        self.assertEqual(rec["mode"], "dry-run")
        self.assertFalse(rec["stamped"])
        # no real OpenTimestamps receipt
        self.assertFalse(list(work.glob("*.ots")))
        self.assertNotIn(".ots", [p.suffix for p in work.iterdir() if p.suffix == ".ots"])

    def test_stamp_without_owner_yes_does_not_submit(self):
        work = Path(tempfile.mkdtemp())
        ledger = work / "ledger.jsonl"
        ledger.write_text("{}\n")
        os.environ.pop("VERIFY_OTS_OWNER_YES", None)
        with self.assertRaises(SystemExit):
            ots_stamp.stamp(hashlib.sha256(ledger.read_bytes()).hexdigest(), str(ledger), work / "receipt")
        self.assertFalse(list(work.glob("*.ots")))
        self.assertFalse(list(work.glob("*.hash")))


if __name__ == "__main__":
    unittest.main()
