"""Prepare an OpenTimestamps stamp of a weekly ledger-head hash.

Default is dry-run: write a local receipt, do not call `ots`, do not open a
network connection. A real `ots stamp` runs only when both --stamp and
VERIFY_OTS_OWNER_YES=1 are set (a logged owner yes). Until then, the weekly
hash already written in the decisions log is the anchor.
"""
from __future__ import annotations

import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path

HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
OWNER_ENV = "VERIFY_OTS_OWNER_YES"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chain_head(path: Path) -> str | None:
    """SHA-256 of the last non-empty line, the chain head; None if the file is empty."""
    last = ""
    with path.open(errors="ignore") as f:
        for line in f:
            if line.strip():
                last = line if line.endswith("\n") else line + "\n"
    if not last:
        return None
    return hashlib.sha256(last.encode()).hexdigest()


def receipt(hash_hex: str, source: str, mode: str, **extra) -> dict:
    rec = {"hash": hash_hex.lower(), "source": source, "mode": mode, "stamped": mode == "stamp",
           "note": "no calendar submission" if mode == "dry-run" else "submitted to calendar servers"}
    rec.update({k: v for k, v in extra.items() if v is not None})
    return rec


def write_receipt(out: Path, rec: dict) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=1) + "\n")
    return out


def dry_run(hash_hex: str, source: str, out: Path, head: str | None = None) -> dict:
    rec = receipt(hash_hex, source, "dry-run", chain_head=head)
    write_receipt(out, rec)
    return rec


def stamp(hash_hex: str, source: str, out: Path, head: str | None = None) -> dict:
    """Call `ots stamp` on a one-line file holding the hash. Requires owner yes."""
    if os.environ.get(OWNER_ENV) != "1":
        raise SystemExit(
            f"refusing to stamp: set {OWNER_ENV}=1 only after a logged owner yes"
        )
    payload = out.with_suffix(".hash")
    payload.write_text(hash_hex.lower() + "\n")
    try:
        subprocess.run(["ots", "stamp", str(payload)], check=True)
    except FileNotFoundError:
        payload.unlink(missing_ok=True)
        raise SystemExit("ots is not installed; no calendar submission was made")
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"ots stamp failed ({e.returncode}); no receipt committed")
    rec = receipt(hash_hex, source, "stamp", chain_head=head, payload=str(payload),
                  ots=str(payload) + ".ots")
    write_receipt(out, rec)
    return rec


def resolve(ledger: str | None, hash_hex: str | None) -> tuple[str, str, str | None]:
    if hash_hex:
        if not HEX64.match(hash_hex):
            raise SystemExit("hash must be 64 hex characters")
        return hash_hex.lower(), "hash:" + hash_hex.lower(), None
    if not ledger:
        raise SystemExit("give a ledger file or --hash")
    path = Path(ledger)
    if not path.is_file():
        raise SystemExit(f"ledger not found: {path}")
    return file_sha256(path), str(path), chain_head(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Dry-run (default) or stamp a weekly ledger-head hash.")
    ap.add_argument("ledger", nargs="?", help="path to a ledger JSONL file")
    ap.add_argument("--hash", dest="hash_hex", help="stamp or dry-run this 64-character hex hash directly")
    ap.add_argument("--out", help="dry-run receipt path (default: <ledger or hash>.ots.dry-run)")
    ap.add_argument("--stamp", action="store_true",
                    help="real ots stamp; also requires VERIFY_OTS_OWNER_YES=1; default is dry-run")
    args = ap.parse_args(argv)
    hash_hex, source, head = resolve(args.ledger, args.hash_hex)
    if args.out:
        out = Path(args.out)
    elif args.ledger:
        out = Path(args.ledger).with_suffix(Path(args.ledger).suffix + ".ots.dry-run")
    else:
        out = Path(hash_hex + ".ots.dry-run")
    if args.stamp:
        rec = stamp(hash_hex, source, out if out.suffix != ".dry-run" else out.with_suffix(""), head)
    else:
        rec = dry_run(hash_hex, source, out, head)
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
