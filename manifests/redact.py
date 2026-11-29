#!/usr/bin/env python3
"""Reapply path/MAC/email redaction, plus an optional private token map.

Usage: REDACT_TOKENS=/path/to/tokens.json python3 redact.py <directory>
The token JSON is a flat {"literal": "replacement"} object. The exact serial/UUID
token map is intentionally NOT published; publishing it would defeat the redaction.
The already-published archive only needs hash verification, not re-redaction.
"""
import json
import os
import re
import sys
from pathlib import Path

HOME_RE = re.compile(r"(?:/Users/[^/\s`()\]]+|~/(?!<)[^\s`()\]]+)")
MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")
VOLUME_RE = re.compile(r"/Volumes/(?!<)[^/\s`()\]]+")
SERIAL_LABEL_RE = re.compile(r"(?i)\b(Serial Number|Device Serial Number)\b\s*[:=]\s*(?!<)[^\s,}\"]+")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
ALLOWED = {"devel@edk2.groups.io", "tech@openbsd.org"}

def redact(text, tokens):
    text = HOME_RE.sub("<HOME>", text)
    text = VOLUME_RE.sub("<VOLUME>", text)
    text = SERIAL_LABEL_RE.sub(lambda m: m.group(1) + ": <REDACTED>", text)
    text = MAC_RE.sub("<MAC>", text)
    def mail(m):
        s = m.group(0)
        return s if s in ALLOWED or re.match(r"^[\w.+-]+@v\d", s) else "<EMAIL>"
    text = EMAIL_RE.sub(mail, text)
    for old, new in tokens.items():
        text = text.replace(old, new)
    return text

def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    tokens = {}
    if os.environ.get("REDACT_TOKENS"):
        tokens = json.loads(Path(os.environ["REDACT_TOKENS"]).read_text())
    root = Path(sys.argv[1])
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() in (".png", ".jpg", ".pdf", ".gz", ".bin"):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        new = redact(text, tokens)
        if new != text:
            p.write_text(new, encoding="utf-8")
            print("redacted", p)

if __name__ == "__main__":
    main()
