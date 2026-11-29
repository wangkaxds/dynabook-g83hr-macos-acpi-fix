#!/usr/bin/env python3
"""Verify PUBLIC-FILES.tsv hashes and scan for generic leftover patterns.

The exact serial/UUID token map is intentionally not published. This verifier
checks hashes, local paths, MAC-shaped strings and email-shaped strings, and
reports UUID-shaped strings for manual classification.
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "home_path": re.compile(r"(?:/Users/(?!<)[^/\s`]+|~/(?!<)[^\s`]+)"),
    "volume_path": re.compile(r"/Volumes/(?!<)[^/\s`]+"),
    "serial_label": re.compile(r"(?i)\b(Serial Number|Device Serial Number)\b\s*[:=]\s*(?!<)[^\s,}\"]+"),
    "mac": re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b"),
    "email": re.compile(r"[\w.+-]+@[\w.-]+\.\w+"),
    "uuid": re.compile(r"\b[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\b"),
}
ALLOWED_EMAILS = {"devel@edk2.groups.io", "tech@openbsd.org"}
ALLOWED_UUIDS = {
    "4D1FDA02-38C7-4A6A-9CC6-4BCCA8B30102",  # OpenCore NVRAM protocol GUID
    "6eca187c-8fb2-4eae-9c80-fd9ef9d8c91e",  # LOLDrivers URL
}

def sha(p):
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()

def main():
    bad = []
    rows = (ROOT / "manifests/PUBLIC-FILES.tsv").read_text().splitlines()[1:]
    for line in rows:
        rel, src, action, digest = line.split("	")
        p = ROOT / rel
        if not p.exists():
            bad.append(f"missing {rel}")
        elif sha(p) != digest:
            bad.append(f"hash {rel}")
    targets = [ROOT / x for x in
               ("research", "experiments", "evidence", "audits", "errata",
                "agents", "docs", "src", "build", "data", "tools", "exchange",
                "manifests", ".github")]
    files = []
    for d in targets:
        if d.is_dir():
            files.extend(x for x in d.rglob("*") if x.is_file())
    files.extend(ROOT / x for x in
                 ("README.md", "README.zh-CN.md", "RESUME-HERE.md", "UPSTREAM.md",
                  "NOTICE.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md",
                  "PUBLICATION-MANIFEST.md", "RELEASE-NOTES-ERRATA.md", "LICENSE", "LICENSE-DOCS.md"))
    skip_suffix = {".png", ".jpg", ".jpeg", ".pdf", ".gz", ".zip", ".aml",
                   ".bin", ".rom", ".dmg", ".iso"}
    regex_files = {"redact.py", "verify_manifest.py", "normalize_build.py", "sanitize-gpe-bundle.py"}
    for p in files:
        if p.suffix.lower() in skip_suffix:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for name, pat in PATTERNS.items():
            if name in ("home_path", "volume_path", "serial_label") and p.name in regex_files:
                continue
            for m in pat.finditer(text):
                s = m.group(0)
                if name == "email":
                    if s in ALLOWED_EMAILS or re.match(r"^[\w.+-]+@v\d", s):
                        continue
                    if not re.search(r"[A-Za-z0-9]", s.split("@")[0]):
                        continue
                if name == "uuid" and s in ALLOWED_UUIDS:
                    continue
                if name == "uuid":
                    # Report only a masked prefix; never print a full UUID.
                    print(f"review uuid {s[:8]}\u2026 in {p.relative_to(ROOT)}")
                    continue
                bad.append(f"{name} {s} in {p.relative_to(ROOT)}")
    if bad:
        print(chr(10).join(bad))
        return 1
    print(f"OK: {len(rows)} files verified")
    return 0

if __name__ == "__main__":
    sys.exit(main())
