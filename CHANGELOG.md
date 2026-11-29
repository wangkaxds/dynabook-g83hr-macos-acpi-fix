# Changelog

All notable changes to this project are documented here.
The format is based on Keep a Changelog; this project uses pre-release versions.

## [0.1.0-alpha.2] — 2026-11-28

**Status: single-unit hardware validation. Experimental; not a general fix
and not long-term validated.**

### Added

- Zero-write `_STA` oracle probe (`SSDT-P8PROBE`) and its sanitized result:
  `P8B0..P8B4` = 15/11/15/11/15, `P8C0/P8C1` = 9/10. Proves the table loads,
  `_INI` runs before sibling `_STA`, and non-standard `_STA` values reach
  `IOACPIPlane`.
- `E4R0..E4R4` oracle readers in the Layer 1 candidate; each reader publishes
  one `E4RS` bit as `_STA` 0x0F/0x0B.
- Sanitized Phase 8 evidence in `evidence/phase8/`.
- Layer 2a result: disabling only the `_L6F → XL6F` patch restores OEM `_L6F`
  while E4 stays masked; no 0x6F storm at boot, after a 67 s clamshell resume,
  or in a 10-minute 386-point sample on the test unit.

### Changed

- Candidate AML is now **1071 bytes** (was 778); static checks 41/41 and logic
  model 25/25 are unchanged.
- `docs/architecture/LAYER1.md` records the 2026-11-28 execution result and its
  limits; `docs/architecture/LAYER2-LAYER3.md` records Layer 2a and the
  remaining gates.
- `docs/recovery/ROLLBACK.md` documents the actual L2a → Layer 1 and L2a → C
  paths for the test unit.

### Validated on the maintainer's unit (2026-11-28)

- Layer 1: `E4RS=0x00`; bit4 cleared; whole-dword readback matched; no storm;
  30 s resume passed.
- Layer 2a: `E4RS=0x00`; `GpeLastDispatched=110`; ~24.6 GPE/s;
  `acpi-wake-gpe` 0×0x6F; 67 s resume passed.

### Limits

- **GPE 0x6F enable state is not independently confirmed.** No PCH
  `GPE0_EN`/`GPE0_STS` read; "no storm" is inferred from
  `GpeLastDispatched`, `acpi-wake-gpe`, and counter rates.
- **E16 is uncharacterised**; do not mask it.
- **Long-term sleep stability is not verified.** One 30 s (Layer 1) and one
  67 s (Layer 2a) resume, plus a 10-minute sample.
- The `_STA` oracle is cached; live `GPI_GPE_EN` persistence after
  `_INI`/resume is not proven.
- One unit, short window. Do not install on another unit without a new
  authorization and recovery drill.

## [0.1.0-alpha.1] — 2026-11-29

**Status: EXPERIMENTAL — NOT DEPLOYED. No hardware validation.**

### Added

- macOS/OpenCore Layer-1 candidate `src/acpi/SSDT-G83HR-E4INI.dsl`:
  Darwin-only `E4MK._INI` + self-contained `E4G0`; clears `GPI_GPE_EN` bit 4
  (GPP_E_4) with a 32-bit RMW, preserves bit 16 (E16), readback verification,
  fail-closed guards, and `E4RS` result codes.
- Compiled candidate `build/SSDT-G83HR-E4INI.aml` (778 bytes) and disassembly
  `build/disasm.dsl`.
- Offline build script `scripts/build.sh` (iasl 20260930).
- Static safety checker `scripts/check_candidate.py` (39 checks).
- Logic model `tests/simulate_guard.py` (25 cases, including E16 preservation).
- Documentation: README (EN/zh-CN), architecture, compatibility, installation
  gate, recovery gap, Layer 2/3 design notes.
- Public research archive extracted from the frozen Phase 1–6 project:
  reports, agent/red-team reports, E2/E3/E3b/E3b-3 data, scripts, errata,
  freeze report, decision matrix.
- Publication manifest, privacy/license audit, independent red-team report.
- Issue templates for bug, hardware, and research reports.

### Inherited / documented

- Current deployable baseline **C** (`_L6F→XL6F`, `_PRW→XPRW`, `GGPE 0x6F→0x69`,
  config `469ccc87…`) remains the only deployable configuration. This
  repository does not change it.
- The 5.499 s GPE 0x6F pause and the E16 armed-orphan risk are documented.
- The recovery-media gap is documented: no bootable C-equivalent medium exists.

### Not done

- No hardware register write, no AML load/execute, no SSDT/kext install.
- No EFI/config/NVRAM/BIOS/EC change.
- No causal validation of the precise mask on G83/HR.
- No macOS execution test of `_INI`/`E4G0`.
- No bootable recovery medium.

### Known issues

- `E4RS` observability on macOS is not solved (no user-space ACPI namespace
  reader is included).
- The Layer-1 candidate cannot prove storm suppression under C (0x6F is already
  suppressed by C); Layer 2 is required for efficacy proof.
- `GEN` write semantics, S0ix resume rewrite, and the board net remain unknown.
