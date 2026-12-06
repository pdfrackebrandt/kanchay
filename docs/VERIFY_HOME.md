# One home for `verify/`: shared use by both trees

Dated: 13 Nov 2026. This supersedes backlog item 16's "no runtime import" rule.
That earlier change left a README pointer only. An owner yes (relayed 13 Nov 2026)
asked for one home that both repositories can actually use.

This note is the design. Implementation waits until any in-flight `verify/`
edits in this tree are committed, then rebases onto them. This change does not
edit `verify/` product code, frozen catalogs, manifests, or hash files.

## Fault

The product tree already ships the live checker (`verify/`), frozen catalogs,
benches, the local platform, and the web UI. The research tree used to carry
an older unused copy of `verify/`. That copy was replaced with a one-line
README pointer (commit `8eb0cf3`), and this tree's README already names itself
the home.

The pointer is not a use mechanism:

- nothing in the research tree can locate, import, or invoke the checker
- there is no recorded commit pin and no test that the pointer still resolves
- a second, drifted copy of `platform/core.py` still sits in the research tree
  (out of scope here; listed as follow-up only)

The research tree's automated journal (`journal/`) is a separate pipeline with
its own sandbox, injection guard, ledger, and referee. It is not this product
tree, and this product tree is not the journal. The research programme does
not currently feed packages into this checker. This change does not merge
`journal/` into `verify/` or the other way around.

## Change

**Home:** this product tree.

**Mechanism:** a pip-installable facade package in this tree, plus a locator,
commit pin, and thin `run.sh` shim in the research tree. Not a vendored second
copy of `verify/` (that would undo `8eb0cf3` and risk catalog drift). Not a git
submodule of this private tree (auth and a nested full checkout are heavier
than a pin plus a path).

Frozen research-tree hashes stay valid: no hashed file, and not
`test_frozen_hashes.py`, is edited. No force-push.

### 1. Product tree (this repository)

Add two paths only, outside `verify/`:

- `pyproject.toml` at the repository root, defining project name
  `rivendell-verify`, Python `>=3.11`, no runtime dependencies, setuptools
  backend, package find limited to `rivendell_verify` (the facade only; the
  flat scripts under `verify/` are not installed as top-level modules).
- `rivendell_verify/__init__.py` with this public API:

  - `product_root() -> pathlib.Path` — directory that contains this package
    and `verify/` (parent of `rivendell_verify/`).
  - `verify_dir() -> pathlib.Path` — `product_root() / "verify"`.
  - `load(module_stem: str)` — load `verify_dir() / f"{module_stem}.py"` with
    `importlib.util.spec_from_file_location` under the unique module name
    `rivendell_verify.<stem>`. `module_stem` must be a single `[A-Za-z_][A-Za-z0-9_]*`
    segment; reject any stem containing `.`, `/`, `\\`, or `..`. Does **not**
    mutate `sys.path` (so `guard` / `sandbox` cannot shadow the research
    journal's modules).

`verify/run.sh` remains the CLI entry point. Checker behaviour and existing
function signatures do not change. Frozen catalogs, manifests, and `*.sha256`
files are not touched.

A unittest, collected by the existing `python3 -m unittest discover -s platform/tests`
command, asserts: `verify_dir()` contains `run.sh` and `code_check.py`;
`load("sandbox")` has callables `available` and `wrap`; `load()` does not
insert any new `sys.path` entry.

### 2. Research tree locator and pin

New files under that tree's `verify/` directory (which today holds only the
pointer README):

- `HOME_PIN.json`
- `locate.py`
- `run.sh` (shim)
- README updated to name the pin, `VERIFY_HOME`, the shim, and this document
- `test_locate.py`, collected by the research tree's pytest run

`locate.py` never adds the product `verify/` directory to `sys.path` at import
time. Tests pass an explicit `research_root`. In production,
`research_root` is `Path(__file__).resolve().parent.parent` (the parent of the
`verify/` folder that contains `locate.py`). Paths are POSIX and are resolved
with `Path.resolve()`.

#### Pin schema

`verify/HOME_PIN.json` is UTF-8 JSON, exactly these keys (unknown keys are an
error; all four are required):

| key | rule |
| --- | --- |
| `commit` | 40 lowercase hex characters, a full product-tree commit SHA |
| `recorded_date` | `YYYY-MM-DD` (UTC date the pin was written) |
| `sibling_dirname` | non-empty string, no `/` or `..`; the directory name of this product tree when it sits next to the research tree. The value written at implementation is `rivendell`. |
| `markers` | non-empty list of relative POSIX paths, none absolute, none containing `..`. The value written at implementation is `["verify/run.sh","verify/code_check.py","platform/core.py","web/app.py"]`. |

A tree is a valid home only if every marker path exists as a file under it.
That set distinguishes this product tree from the research tree (whose
`verify/` folder has no `run.sh` / `code_check.py`).

#### `locate(research_root, env=None) -> Path | None`

`env` defaults to `os.environ`.

1. If `env.get("VERIFY_HOME")` is a non-empty string (after strip): resolve it
   relative to `research_root` if it is not absolute. If the resolved path is a
   valid home (all markers present as files), return it. If the path does not
   exist, or exists but is missing any marker, raise `VerifyHomeError` (do not
   fall through to the sibling). An empty or whitespace-only `VERIFY_HOME` is
   treated as unset. If the two trees are not adjacent siblings,
   `VERIFY_HOME` is required; no further search is performed.
2. If `VERIFY_HOME` is unset: look only at
   `research_root.parent / pin["sibling_dirname"]`. If that path is a valid
   home, return it. Otherwise return `None`. No other names are guessed, and
   the filesystem is not searched further.
3. When `VERIFY_HOME` is set and valid, the sibling is not consulted.

#### Other API

- `VerifyHomeError` — raised for a set-but-invalid `VERIFY_HOME`, a bad pin
  file, or a rejected `load` stem.
- `load_pin(research_root) -> dict` — reads and validates the pin.
- `pin_is_ancestor(home, commit) -> bool` — runs
  `git -C <home> merge-base --is-ancestor <commit> HEAD` and returns True iff
  the exit code is 0. The product tree may be ahead of the pin. It may not be
  behind the pin or on an unrelated history. If `git` is missing, or `home` is
  not a git work tree, raise `VerifyHomeError` (do not return False; that
  would look like a failed ancestry check). `--write-pin` overwrites `commit`
  and `recorded_date` in the existing pin file and does not add or remove
  keys.
- `load_module(home, module_stem)` — same importlib rule and stem constraints
  as `rivendell_verify.load`, unique name `verify_home.<stem>`, no `sys.path`
  mutation.
- CLI: `python3 locate.py --print-home` prints the home path and exits 0, or
  exits 2 if none; `--write-pin` sets `commit` to
  `git -C <home> rev-parse HEAD` and `recorded_date` to today's UTC date,
  leaving `sibling_dirname` and `markers` unchanged, and exits 2 if no home,
  if `git` is missing, or if `home` is not a git work tree. Tests never
  auto-write the pin.

Ancestry in tests: if the located home is not a git work tree, or `git` is
missing, skip the ancestry assertion (`pytest.skip`), do not treat it as a
pass in `--write-pin`.

#### Public signatures checked when a home is present

`load_module` on the located home must expose:

| file | names |
| --- | --- |
| `code_check.py` | callable `run` with at least 4 positional parameters |
| `math_check.py` | callable `main` with at least 2; callable `extract` |
| `sandbox.py` | callable `available`; callable `wrap` with at least 3 positional parameters |
| `guard.py` | callables `guard_text`, `guard_pdf`; classes `GuardReport`, `GuardError` |
| `score.py` | callable `score` with at least 2 positional parameters |

These are existence and arity checks only. They do not run package code.

#### `run.sh` shim

The research tree's `verify/run.sh` is a bash shim: it runs
`python3 "$HERE/locate.py" --print-home` and `exec`s that home's
`verify/run.sh` with the same arguments. If locate exits non-zero, the shim
exits 2 and prints a short message to stderr telling the operator to set
`VERIFY_HOME`. It does not invent a local run.

### 3. Out of scope (recorded, not done)

- No journal module is switched onto this home in this change.
- The drifted `platform/` copy in the research tree is not replaced here.
- No repository is made public, and no real OpenTimestamps stamp is taken.

## Acceptance

1. Elephant-Goldfish review of this design is recorded (restate ok, hostile
   notes, final concreteness GO) before implementation starts.
2. After in-flight `verify/` work in this tree is committed and this work is
   rebased onto it: both full test suites pass, including the new locator and
   facade tests. The research-tree leak guard must stay green (tests write
   only under `tmp_path`).
3. `git diff` for this work does not include any file under this tree's
   `verify/` directory, any `*.sha256`, any frozen catalog or manifest, or
   the research tree's `test_frozen_hashes.py` or hash-recorded files.
4. A research-tree test with `VERIFY_HOME` pointing at a temporary valid
   marker tree returns that path; a set-but-invalid `VERIFY_HOME` raises;
   unset with no sibling returns `None`; a set env wins over a sibling; the
   shim invokes the home `run.sh`. When the real home is present, the pin is
   an ancestor of `HEAD` and the signature table holds.


## Review (Elephant-Goldfish, 13 Nov 2026)

Blinded note (no personal names, repository names, URLs, or machine paths).
Model for every step: `selfhost:qwen3.8-27b`.

- Restate: ok (accurate and complete under Fault, Change, Acceptance).
- Hostile x2: one real gap, now closed above — `pin_is_ancestor` (and
  `--write-pin`) raise / exit 2 if `git` is missing or the home is not a work
  tree, instead of an unspecified False. Other findings were already settled
  in the note (all four pin keys required, invalid `VERIFY_HOME` raises,
  `--write-pin` only refreshes `commit` and `recorded_date`, arities are
  minima, hashed files are those already recorded by the existing frozen-hash
  test, unknown pin keys are an error and are tested).
- Final concreteness: GO.
