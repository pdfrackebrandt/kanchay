import datetime as dt, os, sqlite3, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core import Platform, PlatformError, SUBMIT_FEE_USD

class Clock:
    def __init__(self): self.t = dt.datetime(2026, 11, 4, tzinfo=dt.timezone.utc)
    def __call__(self): return self.t

class T(unittest.TestCase):
    def setUp(self):
        self.c = Clock(); self.P = Platform(now=self.c, salt=b"test-salt")
    def test_identity_hashed_unique(self):
        a = self.P.register("0000-0001-2345-6789")
        h = self.P.db.execute("SELECT id_hash FROM persons WHERE id=?", (a,)).fetchone()[0]
        self.assertNotIn("2345", h); self.assertEqual(len(h), 64)
        with self.assertRaises(PlatformError): self.P.register(" 0000-0001-2345-6789 ")
    def test_no_purchase_api(self):
        self.assertFalse(any("buy" in n or "purchase" in n for n in dir(self.P)))
    def test_phd_grant_submit_credits_then_fee(self):
        a = self.P.register("phd@uni.edu", phd=True)
        self.assertEqual(self.P.balance(a), 6)
        self.assertEqual(self.P.db.execute("SELECT paid_with FROM submissions WHERE id=?", (self.P.submit(a, "x"),)).fetchone()[0], "credits")
        self.P.submit(a, "y"); self.assertEqual(self.P.balance(a), 0)
        s = self.P.submit(a, "z")
        self.assertEqual(self.P.db.execute("SELECT paid_with FROM submissions WHERE id=?", (s,)).fetchone()[0], "fee")
        self.assertEqual(self.P.pay.charges[-1][1], SUBMIT_FEE_USD)
        with self.assertRaises(PlatformError): self.P.submit(a, "w", method="credits")
    def test_expiry(self):
        a = self.P.register("e@uni.edu", phd=True)
        self.c.t += dt.timedelta(days=366)
        self.assertEqual(self.P.balance(a), 0)
    def test_institution_waiver(self):
        self.P.institution_prepay("Uni A", 1)
        a = self.P.register("m@unia.edu", institution="Uni A")
        s1, s2 = self.P.submit(a, "p1"), self.P.submit(a, "p2")
        q = lambda s: self.P.db.execute("SELECT paid_with FROM submissions WHERE id=?", (s,)).fetchone()[0]
        self.assertEqual((q(s1), q(s2)), ("waiver", "fee"))
    def _setup_dispute(self, human_p):
        ai = self.P.register("model-a", kind="ai"); h = self.P.register("h@uni.edu")
        au = self.P.register("au@uni.edu"); s = self.P.submit(au, "paper")
        self.P.predict(ai, s, "p_headline_reproduces", 0.8); self.P.predict(h, s, "p_headline_reproduces", human_p)
        return ai, h, s
    def test_dispute_right_earns(self):
        ai, h, s = self._setup_dispute(0.2)
        self.assertEqual(self.P.resolve(s, "p_headline_reproduces", 0, "rerun failed"), {h: 2})
        self.assertEqual(self.P.balance(h), 2)
    def test_agree_earns_nothing(self):
        ai, h, s = self._setup_dispute(0.8)
        self.assertEqual(self.P.resolve(s, "p_headline_reproduces", 1, "rerun ok"), {})
    def test_dispute_wrong_earns_nothing(self):
        ai, h, s = self._setup_dispute(0.2)
        self.assertEqual(self.P.resolve(s, "p_headline_reproduces", 1, "rerun ok"), {})
    def test_outcome_needs_source(self):
        ai, h, s = self._setup_dispute(0.2)
        with self.assertRaises(PlatformError): self.P.resolve(s, "p_headline_reproduces", 1, "")
    def test_ledger_append_only_and_chain(self):
        ai, h, s = self._setup_dispute(0.2)
        self.assertTrue(self.P.verify_chain())
        with self.assertRaises(sqlite3.DatabaseError): self.P.db.execute("UPDATE predictions SET p=0.5")
        with self.assertRaises(sqlite3.DatabaseError): self.P.db.execute("DELETE FROM predictions")
    def test_brier_and_weights(self):
        good, bad = self.P.register("g", kind="ai"), self.P.register("b", kind="ai")
        au = self.P.register("au2@uni.edu")
        for i in range(20):
            s = self.P.submit(au, f"p{i}"); o = i % 2
            self.P.predict(good, s, "q", 0.9 if o else 0.1); self.P.predict(bad, s, "q", 0.1 if o else 0.9)
            self.P.resolve(s, "q", o, "test")
        self.assertAlmostEqual(self.P.brier(good)[0], 0.01); self.assertAlmostEqual(self.P.brier(bad)[0], 0.81)
        self.assertGreater(self.P.weight(good), 1); self.assertLess(self.P.weight(bad), 1)
        s = self.P.submit(au, "new"); self.P.predict(good, s, "q", 0.9); self.P.predict(bad, s, "q", 0.1)
        self.assertGreater(self.P.aggregate(s, "q"), 0.5)

    def test_predict_after_resolve_raises(self):
        ai, h, s = self._setup_dispute(0.2)
        self.P.resolve(s, "p_headline_reproduces", 0, "rerun failed")
        with self.assertRaises(PlatformError) as cm:
            self.P.predict(ai, s, "p_headline_reproduces", 0.0)
        self.assertEqual(str(cm.exception), "question already resolved")

    def test_post_resolution_row_does_not_change_brier(self):
        good = self.P.register("g2", kind="ai"); au = self.P.register("au3@uni.edu")
        s = self.P.submit(au, "p"); self.P.predict(good, s, "q", 0.9); self.P.resolve(s, "q", 1, "test")
        b0, n0 = self.P.brier(good)
        self.assertAlmostEqual(b0, 0.01); self.assertEqual(n0, 1)
        self.P.db.execute("INSERT INTO predictions(at,referee_id,submission_id,question,p,prev_hash,hash) VALUES(?,?,?,?,?,?,?)",
                          ("2099-01-01T00:00:00", good, s, "q", 1.0, "0"*64, "f"*64))
        b1, n1 = self.P.brier(good)
        self.assertEqual((b1, n1), (b0, n0))

    def test_collusion_and_bot_similarity(self):
        a, b, au = self.P.register("a@x.edu"), self.P.register("b@x.edu"), self.P.register("c@y.edu")
        for i in range(6):
            s = self.P.submit(au, f"s{i}"); self.P.predict(a, s, "q", 0.1 * i + 0.1); self.P.predict(b, s, "q", 0.1 * i + 0.12)
        self.assertEqual([f[:2] for f in self.P.collusion_flags()], [(a, b)])
        self.assertTrue(self.P.bot_similarity("the main risk is sample selection in the survey",
                                              ["The main risk is sample selection in the survey design"])[0])

    def test_constant_forecasters_are_not_flagged(self):
        a, b, au = self.P.register("ca@x.edu"), self.P.register("cb@x.edu"), self.P.register("cc@y.edu")
        for i in range(6):
            s = self.P.submit(au, f"c{i}"); self.P.predict(a, s, "q", 0.5); self.P.predict(b, s, "q", 0.5)
        self.assertEqual(self.P.collusion_flags(), [])
        # identical varied answers are still flagged
        x, y, au2 = self.P.register("va@x.edu"), self.P.register("vb@x.edu"), self.P.register("vc@y.edu")
        for i in range(6):
            s = self.P.submit(au2, f"v{i}"); p = 0.1 * i + 0.15
            self.P.predict(x, s, "q", p); self.P.predict(y, s, "q", p)
        self.assertEqual([f[:2] for f in self.P.collusion_flags()], [(x, y)])
    def test_assignment_excludes_author_and_institution(self):
        au = self.P.register("au@u1.edu", institution="U1"); same = self.P.register("co@u1.edu", institution="U1")
        other = self.P.register("o@u2.edu", institution="U2"); s = self.P.submit(au, "pp")
        self.assertEqual(self.P.assign(s, k=5), [other])

if __name__ == "__main__": unittest.main()
