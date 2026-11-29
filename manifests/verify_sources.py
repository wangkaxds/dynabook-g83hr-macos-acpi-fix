#!/usr/bin/env python3
"""Verify each SOURCE.md 'Public SHA256' against the actual public file.

Usage: python3 manifests/verify_sources.py
Exit 0 = all existing rows match; 1 = mismatch/missing.
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    bad = []
    checked = 0
    for src in ROOT.rglob("SOURCE.md"):
        if any(x in src.parts for x in (".git", "_internal", ".upstream")):
            continue
        for line in src.read_text().splitlines():
            if not line.startswith("| `") or line.count("|") < 6:
                continue
            parts = line.split("|")
            rel = parts[1].strip().strip("`")
            expected = parts[5].strip().strip("`")
            p = src.parent / rel
            if not p.exists():
                bad.append(f"missing {src.relative_to(ROOT)} -> {rel}")
                continue
            actual = hashlib.sha256(p.read_bytes()).hexdigest()
            checked += 1
            if expected != actual:
                bad.append(f"hash {src.relative_to(ROOT)} -> {rel}")
    if bad:
        print("\n".join(bad[:50]))
        print(f"FAIL: {len(bad)} mismatch/missing, {checked} checked")
        return 1
    print(f"OK: {checked} SOURCE.md public hashes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
