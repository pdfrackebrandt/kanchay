Held-out seeded-error bench for the code check (`verify/bench_mutate.py`).

`RESULTS.json` is written only by a real run of the bench, never by hand.
The pass bars and the scoring rules are in `docs/VALIDATION_PLAN.md`.

`catalog_v2.json` and `CATALOG_V2.sha256` are the frozen v2 catalog
(`python3 verify/mutate_gen.py`). Do not score a catalog whose hash does
not match `CATALOG_V2.sha256`. Results for v2 go in `RESULTS_V2.json`.
