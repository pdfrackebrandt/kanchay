"""Ratchet lint that blocks new code comments.

Every tracked .py and .sh file has a comment count in the baseline. The check
fails when a file has more comments than its baseline entry, and a file with no
entry has a baseline of zero. `--update` lowers entries and never raises them.

Not counted: shebangs, encoding lines, tool pragmas, a licence line in the leading comment block,
and a one-line pointer `# ADR: docs/adr/NNNN-title.md` to an existing record.
"""

import argparse
import io
import json
import re
import subprocess
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "tools" / "comment_baseline.json"
SUFFIXES = (".py", ".sh")
ADR = re.compile(r"^#\s*ADR:\s*(docs/adr/\d{4}-[\w.-]+\.md)\s*$")
ENCODING = re.compile(r"^#.*coding[:=]")
PRAGMA = re.compile(r"^#\s*(noqa\b|type:|pragma\b|pylint:|fmt:|isort:|shellcheck\s)", re.I)
LICENCE = re.compile(r"licen[cs]e|copyright|spdx", re.I)


def exempt(text, line, header):
    if line <= 2 and (text.startswith("#!") or ENCODING.match(text)):
        return True
    if PRAGMA.match(text) or ADR.match(text):
        return True
    return header and LICENCE.search(text) is not None


def leading_block(comments):
    block, expected = set(), 1
    for line, _ in comments:
        if line != expected:
            break
        block.add(line)
        expected += 1
    return block


def count_comments(comments):
    header = leading_block(comments)
    return sum(1 for ln, t in comments if not exempt(t, ln, ln in header))


def python_comments(source):
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    return [(t.start[0], t.string) for t in tokens if t.type == tokenize.COMMENT]


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def shell_comments(source):
    out, heredocs, quote = [], [], None
    for number, line in enumerate(source.splitlines(), 1):
        if heredocs:
            if line.lstrip("\t") == heredocs[0]:
                heredocs.pop(0)
            continue
        i, n, start_quote, cut = 0, len(line), quote, len(line)
        while i < n:
            c = line[i]
            if quote == "'":
                if c == "'":
                    quote = None
            elif quote == '"':
                if c == "\\":
                    i += 1
                elif c == '"':
                    quote = None
            elif c == "\\":
                i += 1
            elif c in "'\"":
                quote = c
            elif c == "#" and (i == 0 or line[i - 1] in " \t;&|()"):
                out.append((number, line[i:]))
                cut = i
                break
            i += 1
        if start_quote is None and quote is None:
            heredocs.extend(m.group(2) for m in HEREDOC.finditer(line[:cut]))
    return out


def comments_in(path):
    source = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".py":
        return python_comments(source)
    return shell_comments(source)


def git_files(root):
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True, text=True
    ).stdout.split("\0")
    return [p for p in listed if p and (root / p).is_file()]


def tracked_files(root):
    return sorted(p for p in git_files(root) if p.endswith(SUFFIXES))


def current_counts(root):
    counts = {}
    for rel in tracked_files(root):
        try:
            n = count_comments(comments_in(root / rel))
        except (tokenize.TokenError, SyntaxError) as error:
            raise SystemExit(f"{rel}: cannot tokenize ({error}); fix the file before linting")
        if n:
            counts[rel] = n
    return counts


def dangling_pointers(root):
    tracked = set(git_files(root))
    missing = []
    for rel in tracked_files(root):
        for line, text in comments_in(root / rel):
            match = ADR.match(text)
            if match and match.group(1) not in tracked:
                missing.append(f"{rel}:{line}: {match.group(1)} is not a tracked file")
    return missing


def check(counts, baseline):
    return [
        f"{rel}: {n} comments, baseline {baseline.get(rel, 0)}"
        for rel, n in sorted(counts.items())
        if n > baseline.get(rel, 0)
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="lower the baseline to current counts")
    parser.add_argument("--init", action="store_true", help="write the first baseline")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    path = args.baseline or root / "tools" / "comment_baseline.json"
    counts = current_counts(root)

    if args.init:
        if path.exists():
            print(f"{path} exists; use --update", file=sys.stderr)
            return 2
        dangling = dangling_pointers(root)
        if dangling:
            print("\n".join(dangling), file=sys.stderr)
            return 1
        path.write_text(json.dumps(counts, indent=1, sort_keys=True) + "\n")
        print(f"baseline written: {sum(counts.values())} comments in {len(counts)} files")
        return 0

    baseline = json.loads(path.read_text()) if path.exists() else {}
    failures = check(counts, baseline) + dangling_pointers(root)
    if failures:
        print("New code comments are not allowed. Delete them, or record the decision", file=sys.stderr)
        print("in docs/adr/ and leave a one-line pointer such as `# ADR: docs/adr/0001-x.md`.", file=sys.stderr)
        print("\n".join(failures), file=sys.stderr)
        return 1
    if args.update:
        path.write_text(json.dumps(counts, indent=1, sort_keys=True) + "\n")
        print(f"baseline lowered: {sum(baseline.values())} -> {sum(counts.values())}")
        return 0
    print(f"comment ratchet ok: {sum(counts.values())} comments, baseline {sum(baseline.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
