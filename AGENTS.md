# AGENTS.md: read this first, every session

1. `docs/OWNER_DECISIONS.md` holds locked product decisions. Do not reopen them without a fresh owner yes. Do not deploy, buy licences, open Stripe or contact anyone.
2. `docs/AGENT_ENGINEERING.md` holds binding rules for any change that calls a model, adds a loop or puts paper text into a prompt. It also lists what already exists, so extend that instead of rebuilding it, and it names the open gaps.
3. Tests pass before every commit: `python3 -m unittest discover -s platform/tests -v` and `python3 -m unittest web/tests/test_units.py web/tests/test_compare.py web/tests/test_score.py web/tests/test_known_truth_fixtures.py web/tests/test_metamorphic.py web/tests/test_known_truth.py web/tests/test_chance.py web/tests/test_stats.py web/tests/test_run_errors.py web/tests/test_hygiene.py web/tests/test_ots_stamp.py web/tests/test_mutate.py web/tests/test_e2e.py -v` (the end to end test needs bwrap, prlimit and pdfinfo).
4. `verify/run.sh` executes untrusted package code. Run it only inside `verify/sandbox.py` or on a throwaway machine.
5. No secrets in the repo. Keys come from `VERIFY_OR_KEYFILE` and `OPENCODE_ZEN_API_KEY` and are never printed, logged or committed.
6. `docs/BACKLOG.md` is the open task queue for the verifier (12 Nov 2026). Take items in its table order, one per branch, each with the test it names.
7. No new code comments: `python3 tools/comment_ratchet.py` must pass (CI runs it). Delete the comment, or put the decision in `docs/adr/NNNN-title.md` and leave a one-line `# ADR: docs/adr/NNNN-title.md` pointer. After removing comments, run it with `--update` to lower the baseline; it never rises.
