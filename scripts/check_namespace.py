#!/usr/bin/env python3
"""Namespace-conflict precheck for the E4 SSDT candidate.

Scans ACPI disassembly (.dsl) for definitions/references of the names the
candidate introduces, plus the OEM _L6F. This is a static check: it does not
load AML.

Usage:
  python3 scripts/check_namespace.py [--acpi-dir DIR]

Default DIR: the frozen archive's DSDT/SSDT directory, if present.
Exit 0 = no conflict; 1 = conflict or missing input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = (
    Path.home()
    / "Documents/Hackintosh-Diagnostics-ARCHIVE/20261129T004558Z"
    / "snapshot/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI"
)

# Names the candidate creates. A definition in OEM tables is a conflict.
CANDIDATE_NAMES = ["E4MK", "E4G0", "E4RS", "E4L", "E4B", "E4C", "E4K", "E4S", "E4E"]
# Names the candidate must not create.
FORBIDDEN_DEFS = ["_L6F", "_PRW", "_WAK", "_PTS", "XPRW"]


def scan(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    found = {}
    for name in CANDIDATE_NAMES + FORBIDDEN_DEFS:
        # Definition forms: Device (NAME), Method (NAME, ...), Name (NAME, ...
        pattern = re.compile(
            rf"\b(?:Device|Method|Name|OperationRegion|Field)\s*\(\s*{re.escape(name)}\b"
        )
        if pattern.search(text):
            found[name] = "definition"
        elif re.search(rf"\b{re.escape(name)}\b", text):
            found[name] = "reference"
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--acpi-dir", type=Path, default=DEFAULT_DIR)
    args = ap.parse_args()

    if not args.acpi_dir.is_dir():
        print(f"ACPI dir not found: {args.acpi_dir}", file=sys.stderr)
        print("Pass --acpi-dir with a directory of .dsl files.", file=sys.stderr)
        return 1

    files = sorted(args.acpi_dir.glob("*.dsl"))
    if not files:
        print(f"no .dsl files in {args.acpi_dir}", file=sys.stderr)
        return 1

    report = {"acpi_dir": "<ACPI_DIR>", "files": len(files), "conflicts": [], "notes": []}
    conflicts = 0
    for f in files:
        found = scan(f)
        for name, kind in found.items():
            if name in CANDIDATE_NAMES and kind == "definition":
                report["conflicts"].append({"file": f.name, "name": name, "kind": kind})
                conflicts += 1
            if name in FORBIDDEN_DEFS and kind == "definition":
                report["notes"].append({"file": f.name, "name": name, "kind": kind})
    report["status"] = "PASS" if conflicts == 0 else "FAIL"
    report["note"] = (
        "OEM _L6F/_PRW definitions are expected and are not conflicts; the "
        "candidate itself must not define them (checked separately)."
    )

    out = ROOT / "build/namespace-check.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(f"scanned {len(files)} .dsl files")
    print(f"candidate-name conflicts: {conflicts}")
    for c in report["conflicts"]:
        print(f"  CONFLICT {c['file']}: {c['name']} ({c['kind']})")
    for n in report["notes"][:10]:
        print(f"  note: OEM {n['name']} in {n['file']}")
    print(f"-> {out}")
    return 0 if conflicts == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
