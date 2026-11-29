# Phase 8 evidence

Sanitized record of the 2026-11-28 hardware session on the maintainer's
Dynabook G83/HR (BIOS 8.60, macOS 26.x, OpenCore 1.0.8).

No raw `ioreg` dumps, serials, UUIDs, MAC addresses, or EFI files are
published. Only `_STA` values, counters, hashes, and short conclusions are
included.

## Files

- `PROBE-RESULT.md` — zero-write `_STA` oracle validation.
- `LAYER1-RESULT.md` — Layer 1 execution and 30 s resume.
- `acpi-oracle-layer1.txt` — filtered raw E4MK/E4R0..4 `_STA` extract.
- `LAYER2A-RESULT.md` — Layer 2a (OEM `_L6F`) boot, 67 s resume, 10-minute sample.
- `layer2a-gpe-sample.csv` — 386 ACPI counter samples (20:45:36–20:56:25).

## Evidence levels

- **L1** — static/disassembly fact.
- **L2** — source code or firmware mechanism.
- **L3** — observed on the test unit this session.
- **L4** — user-visible behavior/stability.

The results below are **L3/L4, single unit, short window**. They are not a
general fix and do not transfer to another unit without a new authorization
and recovery drill.

## Hashes

| Artifact | SHA256 |
|---|---|
| Layer 1 config (`C + E4INI`) | `00edee32b2afcd0136c332fdb1fe68a02f1108d7b690cdc0d981173df2467c28` |
| Layer 2a config (`C + E4INI`, `_L6F→XL6F` disabled) | `78ed7bda0eca4d467592a9758d1ea69f1c9cf832bfbf789971df842b884de794` |
| Candidate AML (1071 B) | `d3529f0194a3313efa4714a0cd900cb7ce964a9d6d4f21489cc531d05ce1dfc0` |
| Probe AML (489 B) | `df050db3b8f70fec3fb09a7c4bde258589b64cf429abbd8597df773affe8288f` |
| C baseline config | `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893` |
