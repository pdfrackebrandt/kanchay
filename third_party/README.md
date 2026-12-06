# Third-party code and licences

Only permissively licensed code (MIT, Apache-2.0, BSD) is reused. Each reused project keeps its LICENSE and the upstream commit.

| Directory | Upstream | Licence | Use here |
|---|---|---|---|
| `DSR/` | https://github.com/XiaoyangLiu-sjtu/DSR | Apache-2.0 | Code copied unchanged (src/, configs/, main.py, utils.py). Run unmodified in the head-to-head (verify/formal/h2h/dsr_adapter.py swaps only its model and Lean backends); its decomposition prompt and parser are imported by formal-v4 (verify/formal/v4/dsr_bridge.py). |
| `licenses/lean-lsp-mcp/` | https://github.com/oOo0oOo/lean-lsp-mcp | MIT | Idea only: premise-search services it wraps (LeanSearch, Loogle). No code copied. |
| `licenses/LeanSearch-v2/` | https://github.com/frenzymath/LeanSearch-v2 | Apache-2.0 | Its public search API is called (formal-v3/v4). No code copied. |
| `licenses/loogle/` | https://github.com/nomeata/loogle | Apache-2.0 | Its public JSON API is called as a fallback (formal-v4). No code copied. |
| `licenses/lean4-skills/` | https://github.com/cameronfreer/lean4-skills | MIT | Idea only: error-class repair hints, rewritten in our own words (formal-v3). |
| `licenses/EnvBench/` | https://github.com/JetBrains-Research/EnvBench | MIT | Idea only: error-driven environment setup (code-v4). Not runnable here (Docker, Python/JVM only). |
| `licenses/ResearchEnvBench/` | https://github.com/No-518/ResearchEnvBench | MIT | Idea only (code-v4). Not runnable here (Docker, proprietary agent backends). |

Read-only references (not reused): SocSci-Repro-Bench (CC BY 4.0, not in the permissive list above), REPRO-Bench (no licence).
