# PLATFORM_SPEC: verified-paper review platform (local prototype only)

Status: design approved 4 Nov 2026. The prototype is `platform/` (Python + SQLite). It is **not live**: no
payment processor, no ORCID/email provider and no external accounts are wired. Payments and identity checks are stubs.

## 1. What a submission gets
1. **Machine checks** (from `verify/`): Lean 4 + Mathlib on core lemmas, sympy on symbolic claims, and a sandbox
   rerun of the code compared with the paper's numbers. Results: verified / failed / not-formalisable, and
   reproduced / partial / failed / not-runnable.
2. **AI referees**: several blinded free models. Each gives a probability for every question below, plus 1-5 scores:
   - novelty, importance, method fit;
   - authenticity: `p_fabrication` (numbers inconsistent with the data or internally impossible, e.g. GRIM/SPRITE,
     digit tests, rerun mismatch), `p_plagiarism` (text or idea overlap above a threshold against prior work),
     `p_phacking` (p-curve bunching just below .05, specification search, forking paths);
   - `p_headline_reproduces`, `p_headline_robust`, `p_proof_gap`.
   An authenticity probability is a **signal for human follow-up**, never a public accusation. Nothing is
   published about an individual on the basis of a model call.
3. **Human referees** (optional): they see the AI calls and may agree or dispute with their own probability.

## 2. Ledger and scoring
- Every prediction (AI or human) is an append-only row: timestamp (UTC), referee pseudonym, submission hash,
  question, probability, the prior row's hash and its own hash (a hash chain, so edits are detectable).
  Rows are never updated or deleted; corrections are new rows.
- Outcomes are resolved later, with a source (replication result, erratum, retraction, misconduct finding,
  publication record).
- Score: Brier = mean (p - o)^2 over resolved questions. Always answering 0.5 scores 0.25.
- **Referee weight** = exp(-k * (Brier - 0.25)) with shrinkage toward weight 1 for small n:
  w = (n * w_raw + n0 * 1) / (n + n0), with n0 = 10 and k = 8. The aggregate probability is the weighted mean of
  the referees' logits.

## 3. Credits and fee
- Submitting costs **3 credits OR a $4 fee**. Credits **cannot be bought**; there is no purchase endpoint.
- **Earning credit**: a human earns credit only when they **dispute** an AI call (their probability is on the
  other side of 0.5, or at least 0.3 away from it) **and** the outcome proves them right, i.e. their Brier on that
  question beats the AI's. The award is 1 credit plus 1 more if the improvement is ≥ 0.25. Agreeing earns nothing.
- **PhD starter grant**: 6 credits, once per verified person, on verification with a PhD-student flag.
- **Expiry**: every credit lot expires 365 days after it is granted. Spending uses the oldest unexpired lot first (FIFO).
- **Institution waiver**: an institution prepays a block of N fee-waived submissions (a payment stub in the
  prototype). A verified member's submission uses one waiver instead of the fee. Waivers are not credits and
  cannot be transferred.
- The fee path calls a `PaymentProvider` interface; the prototype only has `StubPayment` (it records intent, moves
  no money).

## 4. Identity and integrity
- One verified person per account: ORCID iD or a university email, verified by an external provider (stubbed).
  Only `HMAC-SHA256(server_secret_salt, normalised identifier)` is stored; a duplicate hash is refused.
- Public identity is a random pseudonym. Referee assignment is uniformly random among eligible referees, after
  excluding self, the same institution, and pairs with prior co-review collusion flags.
- **Collusion checks**: unusually high pairwise agreement between referees across submissions (e.g. > 0.9
  correlation of probabilities over ≥ 5 shared items) and reciprocal favourable reviews raise flags.
- **Bot-similarity checks**: human free-text answers too close to a model output (cosine similarity of embeddings
  or n-gram overlap above a threshold) and human probabilities equal to an AI call raise flags. Flags reduce
  earnings eligibility and go to a human moderator.
- **De-anonymisation** only for fraud, under preset rules: two independent moderators plus a documented finding.
  The rule set is published before launch, and every unmasking is logged in the ledger.

## 5. Prototype scope (platform/)
SQLite schema: persons, institutions, credit_lots, credit_events, waivers, submissions, predictions (hash chain),
outcomes. Functions: register (hashed identity), grant PhD credits, submit (credits → waiver → fee stub), record
predictions, resolve outcomes, award dispute credit, expire credits, Brier and weights, collusion flag.
Tests in `platform/tests/`. Out of scope: web UI, real payments, real identity providers, deployment.

## 6. Blind design review (4 Nov 2026) and responses
Reviewer: a local open model on a blinded copy. Restate: correct. Verdict: go. 8 holes; responses:
1. Non-formalisable proofs: reported as `not-formalisable`, never as a pass or a fail.
2. How AI probabilities are made: they are model-elicited and uncalibrated until scored. That is the point of the
   ledger, and weights only move after resolved outcomes.
3, 6. Dispute: the human's latest p is on the other side of 0.5 from the mean AI p, or |p_h - p_ai| >= 0.3.
   Proven right: (p_h - o)^2 < (p_ai - o)^2. Bonus when the Brier improvement is >= 0.25.
4, 5. Brier is the standard mean squared error. k = 8 and n0 = 10 are prototype constants to be tuned on
   resolved data. Shrinkage keeps weights bounded for small n, and for large n the weight converges to exp(-8(B - 0.25)).
7. Collusion: Pearson correlation > 0.9 over >= 5 shared items (implemented). Reciprocal-review detection is not
   in the prototype.
8. Bot similarity: Jaccard overlap of word 3-grams >= 0.6 against any AI output (implemented). Embedding
   similarity and exact-probability copying are not in the prototype.
