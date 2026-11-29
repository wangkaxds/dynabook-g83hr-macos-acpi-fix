#!/usr/bin/env python3
"""Sanitize a linux-gpe-diag.sh output bundle for sharing.

Usage: python3 sanitize-gpe-bundle.py <raw-bundle> <clean-bundle>

Removes files that are inherently identifying or contain full OEM firmware:
  - acpi-tables/ (full OEM ACPI tables; policy: do not redistribute)
  - dmidecode*, lsblk*, lsusb*, lspci -vv* (serials/UUIDs/USB serials)
  - any *.bin, *.rom, *.aml

Then replaces home paths, MACs, UUIDs, emails, private IPs, and labeled
serial/UUID fields with placeholders in the remaining text files.

This is a best-effort sanitizer. Review the output before publishing.
"""
import re
import shutil
import sys
from pathlib import Path

DROP_DIRS = {"acpi-tables", "acpi", "firmware"}
DROP_PREFIXES = ("dmidecode", "lsblk", "lsusb", "lspci-vv", "lspci_vv")
DROP_SUFFIX = {".bin", ".rom", ".aml", ".gz", ".zip", ".pdf"}

UUID_RE = re.compile(r"\b[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\b")
MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
HOME_RE = re.compile(r"/Users/[^/\s`()\]]+")
IP_RE = re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")
LABEL_RE = re.compile(
    r"(?im)^(\s*(?:serial(?:\s+number)?|uuid|system-uuid|product-uuid|board-serial|"
    r"product-serial|chassis-serial|asset-tag|volume uuid|disk / partition uuid)\s*[:=]\s*).*$"
)


def clean_text(s: str) -> str:
    s = HOME_RE.sub("<HOME>", s)
    s = UUID_RE.sub("<UUID>", s)
    s = MAC_RE.sub("<MAC>", s)
    s = EMAIL_RE.sub("<EMAIL>", s)
    s = IP_RE.sub("<LAN-IP>", s)
    s = LABEL_RE.sub(r"\1<REDACTED>", s)
    return s


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    if not src.is_dir():
        print(f"not a directory: {src}")
        return 2
    dropped = []
    copied = 0
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(src)
        if any(part in DROP_DIRS for part in rel.parts):
            dropped.append(str(rel))
            continue
        if p.name.startswith(DROP_PREFIXES) or p.suffix.lower() in DROP_SUFFIX:
            dropped.append(str(rel))
            continue
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            dropped.append(str(rel) + " (binary)")
            continue
        out.write_text(clean_text(text), encoding="utf-8")
        copied += 1
    (dst / "SANITIZE-NOTES.txt").write_text(
        "Dropped/skipped files (privacy or full-firmware policy):\n"
        + "\n".join(dropped)
        + "\n\nReview all remaining files before publishing.\n"
    )
    print(f"copied {copied} text files, dropped {len(dropped)}; review {dst}/SANITIZE-NOTES.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
