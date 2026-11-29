# Publication coverage

This repository is a **curated public research archive**, not a byte-for-byte
mirror of the private ~2.3 GB frozen archive. The policy is “default public,
exceptions retained”; the exceptions are listed here so readers know what is
missing and why.

## Included

| Area | Where | What |
|---|---|---|
| Research reports | `research/` | Phase 1–8 syntheses, architecture, compatibility, recovery, errata, prompts, raw agent reports |
| Raw data (redacted) | `research/thunder/raw/`, `evidence/`, `data/` | Linux read-only captures, macOS power logs, Phase 8 counters/device tables |
| Experiment bundles | `experiments/` | E2/E3, E3b, E3b-2, E3b-3 data/scripts |
| Tools | `tools/`, `scripts/`, `tests/` | Read-only probes, sanitizer, build/static/logic checks, ESP install template |
| macOS port | `src/acpi/`, `build/`, `docs/architecture/` | Layer 1 SSDT source/AML, C/L1/L2a design, oracle, results |
| Process | `research/prompts/`, `research/agents/`, `audits/`, `errata/` | Agent briefs, raw analyses, red teams, corrections |
| Exchange pack | `exchange/soimy-20261128/` | Chinese technical pack for the sibling-model maintainer |

## Sanitized or replaced

| Source | Public treatment |
|---|---|
| Raw Linux/macOS logs | home paths, MACs, UUIDs, emails, serial-number labels replaced; USB serials redacted |
| OEM ACPI tables | **not** redistributed; only hashes/versions and minimal method excerpts |
| BIOS/updaters | **not** redistributed; only hashes, version strings, entropy/format analysis and methods |
| OpenCore configs | **not** redistributed; only the ACPI patch list/behavior and a parameterized template |
| `ioreg`/SysReport dumps | full dumps not published; filtered ACPI device tables/CSV and selected properties |
| Third-party code | not copied; references/licenses in `NOTICE.md` and upstream links |

## Excluded (with reason)

| Category | Reason | Alternative |
|---|---|---|
| Full EFI trees and `config.plist` | PlatformInfo/serials/MLB/ROM; private configuration | Patch list/behavior, install template, hashes |
| BIOS binaries/updaters (`*.exe`, `cab_*.bin`, `candidate_15mb.bin`) | Third-party firmware; not redistributable; failed transform is not evidence | Version/hash/format analysis in `research/phase9/BIOS-CROSSMODEL.md` |
| Full OEM ACPI tables (DSDT/SSDT/AML, MSDM) | Third-party firmware; MSDM is activation material | Table hashes, minimal excerpts, our analysis |
| Raw ioreg/SysReport/`pmset` full dumps with identifiers | Serials/UUIDs/MACs/USB serials | Redacted selected logs and filtered CSVs |
| `Tools/verify_gpe_fix.sh` | Contains a literal sudo password | Excluded; credential must be removed/rotated |
| Third-party EFI/kexts/PDFs (`Sources/`, `Builds/`, `Downloads/`, service manual) | License/redistribution | Upstream links, hashes, analysis |
| Private emails/communications | Privacy | Neutral summary of the technical exchange only |
| Unrelated display/black-screen/dictation research | Out of scope for this GPE repository | Separate project; not mirrored |

## Coverage caveats

- The frozen archive has **7595** files/~2.3 GB (2.17 GB tar.gz); much of it is EFI/kexts/BIOS,
  duplicate build trees, raw identity dumps, and unrelated display work. The
  public repo covers the GPE/ACPI/GPIO/macOS-port research, not every byte.
- Some public files are **rewrites**, not copies: early reports were corrected
  or synthesized. The per-directory `SOURCE.md` and `research/thunder/CORRECTIONS.md`
  record the relationship.
- The exact public file count/size is in `PUBLICATION-MANIFEST.md`.
- If you need a withheld item for verification, open an issue describing the
  research need; do not ask for firmware/EFI or personal data.

## What is still valuable but not yet published

See `docs/OPEN-QUESTIONS.md` and the Phase 9 independent audit. The main gaps
are board-level net identification, a same-boot PCH `GPE0_EN/STS` read, E16
characterisation, long-term sleep data, and a second-unit register dump.
