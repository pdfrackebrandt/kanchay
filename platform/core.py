"""Local prototype of the review platform (docs/PLATFORM_SPEC.md). SQLite only. No real payments or identity
providers: PaymentProvider/IdentityProvider are stubs. Credits cannot be purchased (no such function exists)."""
import datetime as dt, hashlib, hmac, json, math, secrets, sqlite3

SUBMIT_CREDITS, SUBMIT_FEE_USD, PHD_GRANT, CREDIT_TTL_DAYS = 3, 4.00, 6, 365
DISPUTE_MARGIN, BONUS_IMPROVEMENT, N0, K = 0.3, 0.25, 10, 8.0

SCHEMA = """
CREATE TABLE persons(id INTEGER PRIMARY KEY, id_hash TEXT UNIQUE NOT NULL, pseudonym TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('human','ai')), institution_id INTEGER, phd INTEGER DEFAULT 0, phd_granted INTEGER DEFAULT 0,
  flagged INTEGER DEFAULT 0);
CREATE TABLE institutions(id INTEGER PRIMARY KEY, name TEXT UNIQUE, waivers_left INTEGER DEFAULT 0);
CREATE TABLE credit_lots(id INTEGER PRIMARY KEY, person_id INTEGER, amount INTEGER, remaining INTEGER,
  granted_at TEXT, expires_at TEXT, reason TEXT);
CREATE TABLE credit_events(id INTEGER PRIMARY KEY, person_id INTEGER, delta INTEGER, reason TEXT, at TEXT);
CREATE TABLE payments(id INTEGER PRIMARY KEY, payer TEXT, amount_usd REAL, purpose TEXT, status TEXT, at TEXT);
CREATE TABLE submissions(id INTEGER PRIMARY KEY, person_id INTEGER, paper_sha256 TEXT, paid_with TEXT, at TEXT);
CREATE TABLE predictions(id INTEGER PRIMARY KEY, at TEXT, referee_id INTEGER, submission_id INTEGER, question TEXT,
  p REAL CHECK(p>=0 AND p<=1), prev_hash TEXT, hash TEXT UNIQUE);
CREATE TABLE outcomes(submission_id INTEGER, question TEXT, outcome INTEGER CHECK(outcome IN (0,1)), source TEXT NOT NULL,
  at TEXT, pred_cutoff INTEGER, PRIMARY KEY(submission_id, question));
CREATE TRIGGER pred_no_update BEFORE UPDATE ON predictions BEGIN SELECT RAISE(ABORT,'append-only'); END;
CREATE TRIGGER pred_no_delete BEFORE DELETE ON predictions BEGIN SELECT RAISE(ABORT,'append-only'); END;
"""

class PlatformError(Exception): pass

class StubPayment:
    """Records intent only. Moves no money."""
    def __init__(self): self.charges = []
    def charge(self, payer, amount, purpose):
        self.charges.append((payer, amount, purpose)); return "stub-ok"

class StubIdentity:
    """Pretends the ORCID / university email was verified. A real provider would do OAuth / email OTP."""
    def verify(self, identifier): return identifier.strip().lower()

class Platform:
    def __init__(self, path=":memory:", salt=None, payments=None, identity=None, now=None):
        self.db = sqlite3.connect(path)
        if not self._has_schema():
            self.db.executescript(SCHEMA)
        self._migrate()
        self.salt = salt or secrets.token_bytes(32)
        self.pay, self.idp = payments or StubPayment(), identity or StubIdentity()
        self._now = now or (lambda: dt.datetime.now(dt.timezone.utc))

    def _has_schema(self):
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE name='persons'").fetchone() is not None

    def _migrate(self):
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(outcomes)")}
        if "pred_cutoff" not in cols:
            self.db.execute("ALTER TABLE outcomes ADD COLUMN pred_cutoff INTEGER")
            self.db.execute("""UPDATE outcomes SET pred_cutoff=(
                SELECT MAX(id) FROM predictions p
                WHERE p.submission_id=outcomes.submission_id AND p.question=outcomes.question)
                WHERE pred_cutoff IS NULL""")
    def now(self): return self._now()
    def _ts(self): return self.now().isoformat(timespec="seconds")

    # identity
    def id_hash(self, identifier):
        return hmac.new(self.salt, self.idp.verify(identifier).encode(), hashlib.sha256).hexdigest()
    def register(self, identifier, kind="human", institution=None, phd=False):
        h = self.id_hash(identifier)
        if self.db.execute("SELECT 1 FROM persons WHERE id_hash=?", (h,)).fetchone():
            raise PlatformError("identity already has an account")
        inst = self._inst(institution) if institution else None
        pseud = ("ai-" if kind == "ai" else "ref-") + secrets.token_hex(4)
        cur = self.db.execute("INSERT INTO persons(id_hash,pseudonym,kind,institution_id,phd) VALUES(?,?,?,?,?)",
                              (h, pseud, kind, inst, int(phd)))
        pid = cur.lastrowid
        if phd and kind == "human":
            self._grant(pid, PHD_GRANT, "phd_starter"); self.db.execute("UPDATE persons SET phd_granted=1 WHERE id=?", (pid,))
        return pid

    def _inst(self, name):
        r = self.db.execute("SELECT id FROM institutions WHERE name=?", (name,)).fetchone()
        return r[0] if r else self.db.execute("INSERT INTO institutions(name) VALUES(?)", (name,)).lastrowid

    # ADR: docs/adr/0001-credits-earn-only.md
    def _grant(self, pid, n, reason):
        t = self.now()
        self.db.execute("INSERT INTO credit_lots(person_id,amount,remaining,granted_at,expires_at,reason) VALUES(?,?,?,?,?,?)",
                        (pid, n, n, t.isoformat(), (t + dt.timedelta(days=CREDIT_TTL_DAYS)).isoformat(), reason))
        self.db.execute("INSERT INTO credit_events(person_id,delta,reason,at) VALUES(?,?,?,?)", (pid, n, reason, self._ts()))
    def balance(self, pid):
        return self.db.execute("SELECT COALESCE(SUM(remaining),0) FROM credit_lots WHERE person_id=? AND expires_at>?",
                               (pid, self.now().isoformat())).fetchone()[0]
    def _spend(self, pid, n, reason):
        lots = self.db.execute("SELECT id,remaining FROM credit_lots WHERE person_id=? AND remaining>0 AND expires_at>? "
                               "ORDER BY expires_at", (pid, self.now().isoformat())).fetchall()
        if sum(r for _, r in lots) < n: raise PlatformError("insufficient credits")
        left = n
        for lid, r in lots:
            take = min(r, left); left -= take
            self.db.execute("UPDATE credit_lots SET remaining=remaining-? WHERE id=?", (take, lid))
            if not left: break
        self.db.execute("INSERT INTO credit_events(person_id,delta,reason,at) VALUES(?,?,?,?)", (pid, -n, reason, self._ts()))

    def institution_prepay(self, name, n_waivers):
        iid = self._inst(name)
        self.pay.charge("institution:%d" % iid, SUBMIT_FEE_USD * n_waivers, "prepaid waivers")
        self.db.execute("INSERT INTO payments(payer,amount_usd,purpose,status,at) VALUES(?,?,?,?,?)",
                        ("institution:%d" % iid, SUBMIT_FEE_USD * n_waivers, "waivers", "stub", self._ts()))
        self.db.execute("UPDATE institutions SET waivers_left=waivers_left+? WHERE id=?", (n_waivers, iid))

    # submission: credits -> institution waiver -> fee (stub)
    def submit(self, pid, paper_sha256, method="auto"):
        kind, inst = self.db.execute("SELECT kind,institution_id FROM persons WHERE id=?", (pid,)).fetchone()
        if kind != "human": raise PlatformError("only humans submit")
        paid = None
        if method in ("auto", "credits") and self.balance(pid) >= SUBMIT_CREDITS:
            self._spend(pid, SUBMIT_CREDITS, "submission"); paid = "credits"
        elif method in ("auto", "waiver") and inst and self.db.execute(
                "UPDATE institutions SET waivers_left=waivers_left-1 WHERE id=? AND waivers_left>0", (inst,)).rowcount:
            paid = "waiver"
        elif method in ("auto", "fee"):
            self.pay.charge("person:%d" % pid, SUBMIT_FEE_USD, "submission")
            self.db.execute("INSERT INTO payments(payer,amount_usd,purpose,status,at) VALUES(?,?,?,?,?)",
                            ("person:%d" % pid, SUBMIT_FEE_USD, "submission", "stub", self._ts()))
            paid = "fee"
        if not paid: raise PlatformError("cannot pay with " + method)
        return self.db.execute("INSERT INTO submissions(person_id,paper_sha256,paid_with,at) VALUES(?,?,?,?)",
                               (pid, paper_sha256, paid, self._ts())).lastrowid

    # predictions ledger (hash chain)
    def predict(self, referee_id, sub_id, question, p):
        if not 0 <= p <= 1: raise PlatformError("p must be in [0,1]")
        if self.db.execute("SELECT 1 FROM outcomes WHERE submission_id=? AND question=?", (sub_id, question)).fetchone():
            raise PlatformError("question already resolved")
        prev = self.db.execute("SELECT hash FROM predictions ORDER BY id DESC LIMIT 1").fetchone()
        prev = prev[0] if prev else "0" * 64; at = self._ts()
        h = hashlib.sha256(json.dumps([prev, at, referee_id, sub_id, question, p]).encode()).hexdigest()
        self.db.execute("INSERT INTO predictions(at,referee_id,submission_id,question,p,prev_hash,hash) VALUES(?,?,?,?,?,?,?)",
                        (at, referee_id, sub_id, question, p, prev, h))
        return h
    def verify_chain(self):
        prev = "0" * 64
        for at, r, s, q, p, ph, h in self.db.execute("SELECT at,referee_id,submission_id,question,p,prev_hash,hash FROM predictions ORDER BY id"):
            if ph != prev or hashlib.sha256(json.dumps([prev, at, r, s, q, p]).encode()).hexdigest() != h: return False
            prev = h
        return True

    def resolve(self, sub_id, question, outcome, source):
        if not source: raise PlatformError("outcome needs a source")
        cutoff = self.db.execute("SELECT MAX(id) FROM predictions WHERE submission_id=? AND question=?",
                                 (sub_id, question)).fetchone()[0]
        self.db.execute("INSERT INTO outcomes(submission_id,question,outcome,source,at,pred_cutoff) VALUES(?,?,?,?,?,?)",
                        (sub_id, question, int(outcome), source, self._ts(), cutoff))
        return self._award_disputes(sub_id, question, int(outcome))

    def _latest(self, sub_id, question, kind):
        return self.db.execute("""SELECT pr.referee_id, pr.p FROM predictions pr JOIN persons pe ON pe.id=pr.referee_id
            WHERE pr.submission_id=? AND pr.question=? AND pe.kind=? AND pr.id IN
            (SELECT MAX(p2.id) FROM predictions p2
             LEFT JOIN outcomes o ON o.submission_id=p2.submission_id AND o.question=p2.question
             WHERE p2.submission_id=? AND p2.question=?
               AND (o.submission_id IS NULL OR (o.pred_cutoff IS NOT NULL AND p2.id <= o.pred_cutoff))
             GROUP BY p2.referee_id)""",
            (sub_id, question, kind, sub_id, question)).fetchall()

    def _award_disputes(self, sub_id, question, o):
        ai = self._latest(sub_id, question, "ai")
        if not ai: return {}
        ai_p = sum(p for _, p in ai) / len(ai); ai_b = (ai_p - o) ** 2
        awards = {}
        for hid, p in self._latest(sub_id, question, "human"):
            flagged = self.db.execute("SELECT flagged FROM persons WHERE id=?", (hid,)).fetchone()[0]
            disputes = (p - 0.5) * (ai_p - 0.5) < 0 or abs(p - ai_p) >= DISPUTE_MARGIN
            improvement = ai_b - (p - o) ** 2
            if disputes and improvement > 0 and not flagged:
                n = 1 + (improvement >= BONUS_IMPROVEMENT)
                self._grant(hid, n, f"dispute_win:{sub_id}:{question}"); awards[hid] = n
        return awards

    # scoring
    def brier(self, referee_id):
        rows = self.db.execute("""SELECT pr.p, o.outcome FROM predictions pr JOIN outcomes o
            ON o.submission_id=pr.submission_id AND o.question=pr.question
            WHERE pr.referee_id=? AND (o.pred_cutoff IS NOT NULL AND pr.id <= o.pred_cutoff)
              AND pr.id IN
            (SELECT MAX(p2.id) FROM predictions p2 JOIN outcomes o2
               ON o2.submission_id=p2.submission_id AND o2.question=p2.question
             WHERE p2.referee_id=? AND o2.pred_cutoff IS NOT NULL AND p2.id <= o2.pred_cutoff
             GROUP BY p2.submission_id, p2.question)""", (referee_id, referee_id)).fetchall()
        return (sum((p - o) ** 2 for p, o in rows) / len(rows), len(rows)) if rows else (None, 0)
    def weight(self, referee_id):
        b, n = self.brier(referee_id)
        if b is None: return 1.0
        return (n * math.exp(-K * (b - 0.25)) + N0) / (n + N0)
    def aggregate(self, sub_id, question):
        rows = self._latest(sub_id, question, "ai") + self._latest(sub_id, question, "human")
        if not rows: return None
        lg = lambda p: math.log(min(max(p, 1e-4), 1 - 1e-4) / (1 - min(max(p, 1e-4), 1 - 1e-4)))
        ws = [(self.weight(r), lg(p)) for r, p in rows]
        z = sum(w * l for w, l in ws) / sum(w for w, _ in ws)
        return 1 / (1 + math.exp(-z))

    # integrity
    def collusion_flags(self, min_shared=5, threshold=0.9):
        """Pairs of humans whose probabilities correlate > threshold over >= min_shared shared items."""
        rows = self.db.execute("""SELECT referee_id, submission_id||'/'||question, p FROM predictions pr JOIN persons pe
            ON pe.id=pr.referee_id WHERE pe.kind='human'""").fetchall()
        by = {}
        for r, k, p in rows: by.setdefault(r, {})[k] = p
        flags = []
        ids = sorted(by)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                ks = sorted(set(by[a]) & set(by[b]))
                if len(ks) < min_shared: continue
                x, y = [by[a][k] for k in ks], [by[b][k] for k in ks]
                mx, my = sum(x) / len(x), sum(y) / len(y)
                sx = math.sqrt(sum((v - mx) ** 2 for v in x)); sy = math.sqrt(sum((v - my) ** 2 for v in y))
                if sx == 0 or sy == 0:
                    continue  # correlation is undefined; a constant forecaster is handled by the Brier weight
                c = sum((u - mx) * (v - my) for u, v in zip(x, y)) / (sx * sy)
                if c > threshold: flags.append((a, b, round(c, 3)))
        return flags
    def bot_similarity(self, human_text, ai_texts, n=3, threshold=0.6):
        """Jaccard overlap of word n-grams between a human answer and any AI output."""
        g = lambda t: {tuple(t.lower().split()[i:i + n]) for i in range(max(0, len(t.split()) - n + 1))}
        h = g(human_text)
        best = max((len(h & g(a)) / max(1, len(h | g(a))) for a in ai_texts), default=0.0)
        return best >= threshold, round(best, 3)
    def flag(self, pid): self.db.execute("UPDATE persons SET flagged=1 WHERE id=?", (pid,))

    def assign(self, sub_id, k=2, rng=None):
        """Uniform random humans, excluding the author, the author's institution and flagged accounts."""
        rng = rng or secrets.SystemRandom()
        author, inst = self.db.execute("SELECT s.person_id, p.institution_id FROM submissions s JOIN persons p ON p.id=s.person_id WHERE s.id=?", (sub_id,)).fetchone()
        pool = [r for (r,) in self.db.execute("SELECT id FROM persons WHERE kind='human' AND flagged=0 AND id!=? "
                "AND (institution_id IS NULL OR ? IS NULL OR institution_id!=?)", (author, inst, inst))]
        return rng.sample(pool, min(k, len(pool)))
