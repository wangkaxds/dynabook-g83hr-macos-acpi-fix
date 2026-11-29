# RESUME-HERE — developer entry point

This file is for a new contributor or agent picking up the repository.
**Read this before changing anything.**

## 0. What this repository is

- A **research archive** for the Dynabook G83/HR ACPI GPE 0x6F storm
  (Phase 1–6, redacted for publication).
- A **Layer-1 candidate** (Darwin-only E4 mask) with offline build/tests.
- **Not** an installer, **not** a stable fix, **not** hardware-validated.

Current baseline on the research unit: **C** (OpenCore patches). The candidate
is **EXPERIMENTAL — NOT DEPLOYED**.

## 1. Read order

1. `README.md` / `README.zh-CN.md` — status and scope.
2. `docs/architecture/OVERVIEW.md` — mechanism and layers.
3. `docs/architecture/LAYER1.md` — what the candidate does, guards, codes.
4. `docs/compatibility/HR-VS-HS.md` and `REGISTERS.md` — hardware facts.
5. `docs/recovery/RECOVERY-MEDIA-GAP.md` — why nothing may be installed.
6. `research/INDEX.md` — the research map (Phase 1–6).
7. `errata/` — VOID / NOT EXECUTED / corrected claims.
8. `PUBLICATION-MANIFEST.md` — what is public and what is not.
9. `agents/H-INDEPENDENT-REDTEAM.md` — unresolved risks.

## 2. Build and test (offline only)

```bash
./scripts/build.sh
```

Expected:

- `build/SSDT-G83HR-E4INI.aml` (692 bytes);
- `build/disasm.dsl`;
- `build/static-check.json` — 39/39;
- `build/logic-sim.json` — 20/20;
- `build/SHA256SUMS`.

No hardware is accessed. The AML is **not executed**.

## 3. Hard rules

- No register/MMIO/PCI/EC write, no B1/T4a/GEN0/CAGS execution.
- No AML load/execute, no SSDT/kext install, no EFI/config/NVRAM/BIOS/EC change.
- No reboot/Linux/sleep test, no boot-media creation/format.
- Do not mask E16; preserve `GPI_GPE_EN` bit16 in any RMW.
- Do not restore `_L6F`; do not re-enable shared GPE 0x6F.
- Do not remove patch `#20` without tracing every `PPRW` consumer.
- Do not publish serials, UUIDs, keys, tokens, full EFI/config, or BIOS binaries.
- Keep VOID / NOT EXECUTED / L1–L4 labels.

## 4. Current state

| Item | State |
|---|---|
| Candidate ASL/AML | written, compiled offline, static + model tested |
| macOS execution | **not tested** |
| Hardware write | **not authorized / not performed** |
| Causal efficacy (mask vs storm) | **not proven**; needs Layer 2 |
| E16 | armed orphan; not characterised; do not mask |
| GEN writability | L3; `PADCFGLOCK.bit4=0` is not proof |
| S0ix resume rewrite | untested |
| Recovery medium | **missing**; no bootable C-equivalent USB |

## 5. Next five tasks (in order)

1. **Recovery medium**: build a bootable, hash-verified C USB (two media) and
   drill it. This is the first blocker for any real test. See
   `docs/recovery/RECOVERY-MEDIA-GAP.md`.
2. **`E4RS` observability**: define how a future test reads the result code
   (ACPI debug, a signed helper, or an agreed proxy).
3. **Offline hardening**: add more logic cases (e.g. 0xFFFFFFFF reads, partial
   write, concurrent writer model) and a namespace-conflict checker.
4. **Layer 2 design review**: E16 characterisation, `#20`/`PPRW` trace, resume
   measurement plan. No implementation before the gates.
5. **Publication maintenance**: keep `PUBLICATION-MANIFEST.md`, `errata/`, and
   research hashes current.

## 6. Do not repeat

- E2/E3/E3b/E3b-2/E3b-3 read-only collection.
- Phase 1–5 auditing.
- G83/HS sibling audit, BIOS 8.90 investigation, Intel pin-map decode.
- The board-net search (no boardview/FFC/continuity; remains L3).

## 7. Frozen source archive

The complete Phase 6 v3 archive (7595 files) is **not** in this repository.
It remains at the research site:

- local: `~/Documents/Hackintosh-Diagnostics-ARCHIVE/20261129T004558Z/`
- SD: `/Volumes/OPENCORE/gpe-diag/archive/20261129T004558Z/`
- manifest SHA256: `b5a3d6ac7cab38fcfe5b3980648c47fc76488b2f9b85f409b0a41a35dc8947fd`

This repo contains the redacted, publishable subset. The archive is the source
of truth for raw data and exact hashes.

## 8. How to continue safely

- If you only have this repo: you can review, build, and test offline.
- If you want a real test: stop. The recovery medium and a separate hardware
  authorization do not exist. Open an issue with a plan, not a patch that
  writes registers.
- If you have a second G83/HR: a redacted register report is the most useful
  contribution (hardware template).
