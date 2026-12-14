# Research shortlist, 22 Nov 2026 (INTERIM)

Goal: find changes that should raise held-out results without loosening any gate. Free-to-run work with code or open weights is preferred.
Ranked by expected gain per unit of effort for this pipeline, using the failure counts measured on dev.

## Track A: claims to Lean 4 + Mathlib

Measured on dev (formal-v2, 25 claims): every compiled statement was judged unfaithful. The judges' reasons are mostly that notions defined
elsewhere in the paper (named axioms, rules, allocations) were modelled wrongly: the formalizer only saw about 3000 characters before the claim.
Compiler feedback errors across all attempts: 14 unknown identifiers (mostly paper notions, some invented Mathlib names), 14 missing
type-class instances, 11 Lean 3 or parse errors, and a few type or field errors.

| Rank | Idea | Source | Expected gain | Effort | Status |
|---|---|---|---|---|---|
| 1 | Give the formalizer and the judges the paper's own definitions of the claim's notions (retrieved from the LaTeX source) | Dependency and context retrieval in recent autoformalization work, e.g. [Roundtrip verification and repair](https://arxiv.org/abs/2604.25031), [Sage](https://arxiv.org/abs/2609.35790) | High: targets the main rejection reason | Low | Adopted in the v3 candidate (`v3/defs.py`) |
| 2 | Roundtrip semantic repair: a critic that is not a gate judge lists discrepancies, the formalizer restates, and the full gate reruns | [Sage](https://arxiv.org/abs/2609.35790) (compiler feedback lifts compile rate from about 73% to 95-96%, and semantic feedback is needed for faithfulness); [Roundtrip verification and repair](https://arxiv.org/abs/2604.25031); FormalEvolve (EMNLP 2026 Findings) | Medium-high | Low | Adopted in the v3 candidate (2 rounds) |
| 3 | Error-class repair hints in the compiler feedback loop | [lean4-skills compilation-errors reference](https://github.com/cameronfreer/lean4-skills) and its compiler-guided repair notes (hints rewritten in our own words) | Medium (compile rate) | Very low | Adopted in the v3 candidate |
| 4 | Mathlib name retrieval for unknown identifiers (premise search) | [LeanSearch v2](https://github.com/frenzymath/LeanSearch-v2) ([paper](https://arxiv.org/abs/2605.13137)) with a free public API (about 3 requests per 30 s); [Loogle](https://loogle.lean-lang.org); [lean-lsp-mcp](https://github.com/oOo0oOo/lean-lsp-mcp), which wraps leansearch, loogle, leanfinder and premise hammers; the paraphrase-failure study [arXiv 2604.23135](https://arxiv.org/abs/2604.23135) finds 34-50% of compile failures are unknown identifiers | Medium | Low | Adopted for dotted names only (cached, rate-limited, fail-soft) |
| 5 | Operator-tree structural repair of near-miss statements | [DSR operator-tree repair](https://arxiv.org/abs/2604.19000) | Medium | Medium-high | Not adopted (later candidate) |
| 6 | Dedicated open formalizers: Kimina-Autoformalizer-7B, Goedel-V2-Formalizer-8B/32B; open provers: Kimina-Prover, Goedel-Prover-V2, DeepSeek-Prover-V2; Herald (informal-to-formal translation and data) | Listed in the DSR table and the projects' model cards | Possibly high | Needs a GPU host; no free hosted endpoint found | Not usable under the free-only rule |
| 7 | Leanstral 1.5 (open weights, Apache-2.0) | [model card](https://huggingface.co/mistralai/Leanstral-1.5-119B-A6B) | High for proofs | Free API retired 30 Sep 2026; self-hosting needs several GPUs | Not usable |
| 8 | An agent playbook for formalization (AGENTS.md rules, draft-then-repair loop, LSP diagnostics) | The owner-linked [Lean course](https://github.com/davidmunozlahoz/lean-course), day 3 (AI-assisted formalization) | Process ideas behind 1-4 | n/a | Used as guidance |

## Track B: rerunning replication code

Measured on dev (code-v2, 5 packages, plus 10 new dev packages): failures are hard-coded author paths in data reads, relative paths run from
the wrong directory, scripts that rely on packages attached by an earlier script in the same R session, and commercial solvers (not fixable).

| Rank | Idea | Source | Expected gain | Effort | Status |
|---|---|---|---|---|---|
| 1 | Resolve author-machine and wrong-directory paths in every data read and write by a unique path-suffix match inside the package | Failure taxonomy in ["AI Coding Agents Can Reproduce Social Science Findings"](https://arxiv.org/abs/2606.11447) (missing packages, hard-coded paths, version drift, deprecated APIs) and [SocSci-Repro-Bench](https://github.com/malizad/SocSci-Repro-Bench) | Medium-high | Low | Adopted in the v3 candidate (R profile extension) |
| 2 | Session carry-over for ordered R scripts (later scripts start with packages attached earlier) | Same taxonomy; observed on dev | Medium | Very low | Adopted in the v3 candidate |
| 3 | Error-driven agentic repair of the environment (install the missing package, rerun) | [ResearchEnvBench](https://arxiv.org/abs/2603.06739); EnvBench-style agents | Medium | Medium | Partly covered by the existing pre-install step; not adopted yet |
| 4 | Stata/Matlab to open-language conversion | [REPRO-Bench](https://arxiv.org/abs/2507.18901) discussion; ["Code in the Machine"](https://ajolex.github.io/code-in-the-machine/WP2026_07_full.html) | High coverage gain, high risk of changing results | High | Not adopted; conversions would need their own faithfulness check |
| 5 | Agent-driven code edits to make scripts run | [PaperBench](https://arxiv.org/abs/2504.01848)-style agents | Possibly high | High; edits can change results | Not adopted: would need a diff audit so that "replicated" stays honest |

## Notes
- X searches were mostly noise; they surfaced the Leanstral 1.5 release and a MathForm-8B formalizer post (neither runnable free here).
- All adopted changes are new wrapper files; the frozen v1 and v2 files are untouched.
