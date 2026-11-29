#!/usr/bin/env python3
"""Remove absolute home paths from build artifacts before publication."""

from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DISASM = ROOT / "build/disasm.dsl"


def main() -> int:
    if not DISASM.exists():
        print(f"missing {DISASM}", file=sys.stderr)
        return 1
    text = DISASM.read_text()
    # Path-independent: the header may use /var or /private/var for the same file.
    text = re.sub(
        r"(?m)^( \* Disassembly of ).*/build/(SSDT-G83HR-E4INI\.aml)$",
        r"\1build/\2",
        text,
    )
    text = text.replace(str(ROOT) + "/", "")
    text = re.sub(r"/Users/[^/\s]+/", "<HOME>/", text)
    text = re.sub(r"/home/[^/\s]+/", "<HOME>/", text)
    DISASM.write_text(text)
    if "/Users/" in text or "/home/" in text:
        print("absolute home path remains", file=sys.stderr)
        return 1
    print(f"normalized {DISASM.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
