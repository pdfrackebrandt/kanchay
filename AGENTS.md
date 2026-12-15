# AGENTS.md

Kanchay reruns a paper's code in a sandbox, compares the numbers with what the authors shipped and with the paper's tables, and checks maths claims. Read [README.md](README.md) first.

## Where to start

- [README.md](README.md): what it does, headline results, caveats, repo map.
- [verify/formal/results/README.md](verify/formal/results/README.md): results index.
- [RESULTS_DEC_2026.md](RESULTS_DEC_2026.md): current results.
- [verify/formal/results/PITCH_GROK.md](verify/formal/results/PITCH_GROK.md): one-page pitch.
- [docs/README.md](docs/README.md): which docs are current and which are old plans.
- [INTEGRATION.md](INTEGRATION.md): HTTP API, Docker, badge spec.

## Tests (run before every commit)

```
python3 -m unittest discover -s platform/tests
python3 -m unittest web/tests/test_units.py web/tests/test_compare.py web/tests/test_score.py web/tests/test_known_truth_fixtures.py web/tests/test_metamorphic.py web/tests/test_known_truth.py web/tests/test_chance.py web/tests/test_stats.py web/tests/test_run_errors.py web/tests/test_hygiene.py web/tests/test_ots_stamp.py web/tests/test_mutate.py web/tests/test_e2e.py
```

The end-to-end test needs `bwrap`, `prlimit` and `pdfinfo`.

## Safety

- `verify/run.sh` executes untrusted package code. Run it only through `verify/sandbox.py` or on a throwaway machine.
- No secrets in the repo. Keys come from environment variables (`VERIFY_OR_KEYFILE`, `OPENCODE_ZEN_API_KEY`) and are never printed, logged or committed.
- Do not deploy, buy anything or contact anyone from here.

## Do not edit

- Frozen hash files (`FROZEN_*HASHES*.json` under `verify/formal/` and its version folders) and the code and sets they cover, especially `verify/formal/v5/` and `verify/formal/v6/`.
- Recorded results: `verify/formal/results/`. They are evidence. Add new files, do not rewrite old ones, and do not change a reported number.
- Never tune on held-out sets, and never rerun a task because of its answer.

## Rules for changes

- Work on `main`. No extra branches.
- Report only numbers a file in this repo records. Call the local model "Qwen 3.8 27B".
- Changes that call a model, add a loop or put paper text into a prompt: follow [docs/AGENT_ENGINEERING.md](docs/AGENT_ENGINEERING.md) (its mentions of `OWNER_DECISIONS.md` point to a file that is not published).
- No new code comments. `python3 tools/comment_ratchet.py` is the check. Put a decision in `docs/adr/NNNN-title.md` instead.
