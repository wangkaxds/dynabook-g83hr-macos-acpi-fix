# Manifests

- `PUBLIC-FILES.tsv` — the 183 **archive-derived** public files with archive source,
  action (`copy`/`excerpt`/`rewrite`) and SHA256 of the public file. New Phase 7
  files (README, docs, src, scripts, tests, build, agents) are listed in
  `../PUBLICATION-MANIFEST.md`, not here. The TSV itself is not listed.
- `redact.py` — optional redaction helper. The token table is **private**; it is only applied when `REDACT_TOKENS` points to a local JSON file. Public reproduction does not need it.
- `verify_manifest.py` — re-hashes `PUBLIC-FILES.tsv` entries and scans for leftover tokens.

Actions:

- `copy` — byte copy with redaction substitutions only.
- `excerpt` — a new file containing only targeted lines (ACPI methods, table hashes).
- `rewrite` — a new synthesis (baseline-C description, evidence-level definitions, filtered
  checksum list, per-directory notes).
