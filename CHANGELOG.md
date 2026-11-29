# Changelog

All notable changes to this project are documented here.
The format is based on Keep a Changelog; this project uses pre-release versions.

## [0.1.0-alpha.1] — 2026-11-29

**Status: EXPERIMENTAL — NOT DEPLOYED. No hardware validation.**

### Added

- macOS/OpenCore Layer-1 candidate `src/acpi/SSDT-G83HR-E4INI.dsl`:
  Darwin-only `E4MK._INI` + self-contained `E4G0`; clears `GPI_GPE_EN` bit 4
  (GPP_E_4) with a 32-bit RMW, preserves bit 16 (E16), readback verification,
  fail-closed guards, and `E4RS` result codes.
- Compiled candidate `build/SSDT-G83HR-E4INI.aml` (692 bytes) and disassembly
  `build/disasm.dsl`.
- Offline build script `scripts/build.sh` (iasl 20260930).
- Static safety checker `scripts/check_candidate.py` (39 checks).
- Logic model `tests/simulate_guard.py` (20 cases, including E16 preservation).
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
