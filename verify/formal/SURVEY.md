# Survey: Lean checking and code replication (Nov 2026)

What the current best methods are, and what this pipeline adopts under its constraints: free models only, CPU box, no paid APIs, about 3 GB free disk.

## Lean side

| Method | What it is | Adopted? |
|---|---|---|
| Goedel-Prover-V2 (8B/32B, ICLR 2026) | Whole-proof prover trained to self-correct from Lean compiler errors. 8B reaches 84.6% miniF2F pass@32; 32B is the strongest open standalone prover on PutnamBench (86/672). | **Adopted the method, not the weights:** each proof gets several rounds where the Lean errors go back to the model. The weights are not run: no GPU, and the disk has no room for an 8B model. |
| DeepSeek-Prover-V2, Kimina-Prover | Subgoal decomposition, long-CoT whole proofs. Best results need thousands of samples. | Not adopted: the sample budgets are out of reach on free quota. |
| Agentic provers (Goedel-Architect, NEAR agent, Aleph, Mistral Prover) | Saturate miniF2F and PutnamBench with frontier models and large budgets. | Not adopted: they need paid frontier models. This is the main gap to the state of the art. |
| Lean REPL (leanprover-community/repl) | Keeps Mathlib loaded and checks commands in about 0.1 s, against about 37 s per cold `lake env lean`. | **Adopted.** It runs inside the existing bubblewrap sandbox, with no network. |
| Mathlib cache (`lake exe cache get`) | Prebuilt .olean files. | **Adopted.** Mathlib is not built from source. |
| Faithfulness by back-translation plus an independent judge (arXiv 2610.20573; 2606.31134; roundtrip verification, EMNLP 2026 Findings) | A translator that never sees the original turns the Lean statement (comments stripped) into English, and a judge compares that with the original. A direct judge compares the Lean with the original. Accept only if both say FAITHFUL. | **Adopted.** It uses three model families (Gemma, Nemotron, DeepSeek), all different from the formalizer (Qwen), and it gates every "proved" and "disproved". |
| Vacuity checks (same papers; leanscreen) | Reject statements whose hypotheses are contradictory, or whose conclusion is `True`. | **Adopted**, deterministically: if `False` follows from the hypotheses by fixed automation, the statement is rejected. |
| Counterexample probing | Try to prove the negation. | **Adopted:** the pipeline tries to prove `¬ ∀ binders, conclusion`, and a compiled proof of that negation counts as "disproved". |
| LeanDojo / Lean Copilot, premise retrieval (LeanSearch, Loogle) | Retrieval of Mathlib lemmas for the prover. | Not in v1. It is a candidate Pareto step, because Loogle is a public, keyless service. |
| Kernel gates | No `sorry`, `admit`, `axiom` or `native_decide`; only the standard axioms (`propext`, `Classical.choice`, `Quot.sound`) via `#print axioms`; statement fixed by the pipeline, never by the prover. | **Kept** from `verify/math_check.py` and tightened (`set_option`, `attribute`, `opaque`, `import` are also rejected). |

## Replication side

| Benchmark or tool | Lesson | Adopted? |
|---|---|---|
| CORE-Bench (2024), SocSci-Repro-Bench (2026) | Agents with frontier models (Claude Code) reach 78% paper-level reproduction, but only on materials pre-screened as reproducible. REPRO-Bench's best agent agrees with the true reproducibility score only 36.6% of the time. | **Adopted the honest-denominator lesson:** the held-out set is not screened for runnability, only for language, so could-not-run is counted rather than filtered out. |
| PaperBench, SciReplicate | Re-implementation from the paper text, not reruns of the authors' code. | Not adopted: out of scope. The product reruns the authors' code. |
| Package sources: Zenodo (REStud), Harvard Dataverse, openICPSR (AEA), ICPSR | Zenodo and Dataverse need no account. openICPSR and ICPSR need a login for downloads. | **Zenodo `restud-replication`**: public API, zip listing by HTTP range requests, no account. AEA/openICPSR is excluded: it needs an account, which is not ours to create. |
| Environment repair (agents install missing packages) | The main cause of could-not-run. | **Kept:** `verify/pkg_install.py` pre-installs CRAN and PyPI packages and binds them read-only. Agentic repair with a model is a candidate later step. |
| Comparison target | Shipped outputs first, then decimals found in the paper text against a decoy chance rate. | **Kept:** `verify/code_check.py`, with rtol 1e-6, a second hash seed for instability, and a binomial chance test for matches against the paper. |
