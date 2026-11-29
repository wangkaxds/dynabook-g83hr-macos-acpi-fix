# RESUME-HERE — developer entry point

This file is for a new contributor or agent picking up the repository.
**Read this before changing anything.**

## 0. What this repository is

- A **research archive** for the Dynabook G83/HR ACPI GPE 0x6F storm
  (Phase 1–8, redacted for publication; Phase 9 added raw data/tools).
- A **Layer 1 candidate** (Darwin-only E4 mask) with offline build/tests and a
  **single-unit hardware result** (2026-11-28).
- **Not** an installer, **not** a general fix, **not** long-term validated.
  Phase 9 did **not** add a new hardware validation or change alpha.2 limits.

The conservative baseline is **C** (OpenCore patches). The maintainer's test
unit currently runs **Layer 2a** (Layer 1 + OEM `_L6F` restored); that state is
documented, not shipped as an installer.

## 1. Read order

1. `README.md` / `README.zh-CN.md` — status and scope.
2. `docs/architecture/OVERVIEW.md` — mechanism and layers.
3. `docs/architecture/LAYER1.md` — what the candidate does, guards, codes,
   2026-11-28 execution result.
4. `docs/architecture/LAYER2-LAYER3.md` — Layer 2a result and the remaining
   Layer 2b/3 design.
5. `docs/COMPATIBILITY.md` and `docs/ACPI-GPIO-INDEX.md` — hardware facts.
6. `evidence/phase8/` — sanitized probe, Layer 1, and Layer 2a results.
7. `docs/recovery/ROLLBACK.md` — how to return the test unit to Layer 1 or C.
8. `docs/INDEX.md` — goal-based navigation (data, tools, reproduce, coverage).
9. `research/INDEX.md` — the research map (Phase 1–9).
10. `errata/` — VOID / NOT EXECUTED / corrected claims.
11. `PUBLICATION-MANIFEST.md` — what is public and what is not.
12. `agents/H-INDEPENDENT-REDTEAM.md` — unresolved risks.

## 2. Build and test (offline only)

```bash
./scripts/build.sh
```

Expected:

- `build/SSDT-G83HR-E4INI.aml` (1071 bytes, including the oracle readers);
- `build/disasm.dsl`;
- `build/static-check.json` — 41/41;
- `build/logic-sim.json` — 25/25;
- `build/SHA256SUMS`.

The build and tests do not execute AML or access hardware. The 2026-11-28
hardware run was a separate, explicitly authorized test.

## 3. Hard rules

The 2026-11-28 probe/Layer 1/Layer 2a boots were a one-off exception on the
maintainer's unit, with a phone-C medium that was user-confirmed booted (not machine-verified). The rules below
apply to any contributor **without a new, explicit hardware authorization**:

- No register/MMIO/PCI/EC write, no B1/T4a/GEN0/CAGS execution.
- No AML load/execute, no SSDT/kext install, no EFI/config/NVRAM/BIOS/EC change.
- No reboot/Linux/sleep test, no boot-media creation/format.
- Do not mask E16; preserve `GPI_GPE_EN` bit16 in any RMW.
- Do not restore `_L6F` on another unit; do not re-enable shared GPE 0x6F.
- Do not remove the `GGPE 0x6F→0x69` patch without tracing every `PPRW` consumer.
- Do not publish serials, UUIDs, keys, tokens, full EFI/config, or BIOS binaries.
- Keep VOID / NOT EXECUTED / L1–L4 labels.

## 4. Current state

| Item | State |
|---|---|
| Candidate ASL/AML | written, compiled, 41/41 static, 25/25 model, 1071 B |
| macOS execution | **PASS on the maintainer's unit** (2026-11-28): `E4RS=0x00` |
| Hardware write | performed once on the maintainer's unit (authorized) |
| Efficacy status | **not proven**; L2a no-storm is consistent but no PCH `EN7`/`GPE0_STS` read; long-term open |
| E16 | armed orphan; uncharacterised; written risk acceptance for the test |
| GEN persistence | no live read after `_INI`/resume; oracle is cached |
| Recovery | phone C user-confirmed booted (not machine-verified); internal ESP backup; no general USB |
| Test-unit config | Layer 2a `78ed7bda…`; Layer 1 rollback `00edee32…` |
| GPE 0x6F enable | **not independently read**; "no storm" is inferred |
| E16 | uncharacterised; do not mask |
| Long-term sleep | **not verified** (one 30 s + one 67 s resume + 10 min sample) |

## 5. Current mode: frozen, daily observation

The test unit is **frozen on Layer 2a**. Do not change the EFI/config, do not
re-run the hardware test, and do not start Layer 2b unless the user explicitly
reopens the work.

1. Observe daily use for long-term stability (storm, panic, sleep/wake,
   Wi-Fi/BT/SD/USB). Record anomalies with time and `GpeLastDispatched`.
2. If a storm or unbootable state appears, use `docs/recovery/ROLLBACK.md`
   (Layer 2a → Layer 1, or Layer 2a → C) and the phone-C boot.
3. The sibling-model maintainer (soimy) confirmed highly consistent register
   data and offered an exchange; cross-model/cross-OS work is **deferred**
   until that communication happens.
4. Keep the local Phase 8 backup, `PUBLICATION-MANIFEST.md`, and `evidence/`
   current; do not publish raw ioreg/EFI.
5. Do not call the result a general fix. E16 and live GEN persistence remain
   open; GPE 0x6F enable was not independently confirmed.
6. Phase 9 (open-source completeness) is complete: it added raw data, tools,
   prompts/agent records, and the sibling exchange pack. It did **not** add a
   new hardware validation or relax the alpha.2 limits.

## 6. Do not repeat

- The 2026-11-28 probe/Layer 1/Layer 2a boots — recorded in `evidence/phase8/`.
- E2/E3/E3b/E3b-2/E3b-3 read-only collection.
- Phase 1–5 auditing.
- G83/HS sibling audit, BIOS 8.90 investigation, Intel pin-map decode.
- The board-net search (no boardview/FFC/continuity; remains L3).

## 7. Frozen source archive

The complete Phase 6 v3 archive (7595 files) is **not** in this repository.
It remains at the research site:

- local: `<HOME>/Documents/Hackintosh-Diagnostics-ARCHIVE/20261129T004558Z/`
- SD: `<SD_VOLUME>/gpe-diag/archive/20261129T004558Z/`
- manifest SHA256: `b5a3d6ac7cab38fcfe5b3980648c47fc76488b2f9b85f409b0a41a35dc8947fd`

This repo contains the redacted, publishable subset. The archive is the source
of truth for raw data and exact hashes.

## 8. How to continue safely

- If you only have this repo: you can review, build, and test offline.
- The 2026-11-28 result is one unit and short-window. It is not a green light
  for another G83/HR. Open an issue with a plan, not a patch that writes
  registers.
- If you have a second G83/HR: a redacted register report is the most useful
  contribution (hardware template).
