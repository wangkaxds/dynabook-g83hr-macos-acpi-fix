# Phase 4 — Stage 0 closeout and precise-fix research (read-only)

> Inherit all phase-3 results. **C stays installed and is the baseline.** No hardware writes,
> no EFI/config/SSDT/ACPI/BIOS/EC changes, no power-management changes, no reboot/Linux,
> no B1/T4a/GEN0/CAGS, no third-party kext installation, no execution of the soimy hardware
> code. Public web research, offline code reading, and existing-system read-only checks are
> allowed.

## Inputs (read before writing)

- `phase4/00-STAGE0-FINAL.md` (Stage-0 closeout)
- `phase3/PHASE3-REPORT.md`
- `13-E3B-COMPREHENSIVE-AUDIT.md`
- `agents/H2-redteam.md`, `phase3/J3-redteam.md`
- `phase3/CANDIDATE-TABLE.md`
- `phase3/sources/macos-runtime-note.md` and the 2026-11-28 pmset/SD captures
- `14-NEXT-EXPERIMENT-PLAN.md`, `scripts/e3b2_readonly_probe.py`, `E3B2-LINUX-HANDOFF.md`
- `phase3/G3-public-cases.md`, `phase3/A3-board-identity.md`, `phase3/C3-sibling-configs.md`,
  `phase3/D3-windows-drivers.md`, `phase3/E3-bios-init.md`, `phase3/F3-intel-pinmap.md`,
  `phase3/H3-runtime-consumers.md`, `phase3/I3-experiment-value.md`

## Stage 0 final facts (user-confirmed)

- ClickPad has a physical fingerprint sensor.
- No SIM slot; internal WWAN module/wiring unconfirmed.
- Whole internal SSD is macOS; no Windows install.
- Under C: Bluetooth normal, USB normal, SD read/write normal, manual wake works, no wake
  black screen observed.
- SD insert does **not** auto-wake; not attributed to C.
- Sleep power draw **not tested**; Wi-Fi stability **not specifically tested**.
- 14:20 sleep was 59 s S0ix Deep Idle, not hibernate; no DarkWake; SD enumerated after wake.
- Manual `/dev/mem` `0xFFFFFFFF` command/time was searched for in workspace/DSH/shell/opencode
  records and **not recovered**; mark unknown, do not attribute to strict devmem.

## Output rules

- Write only your own file: `phase4/A-fingerprint.md`, `B-soimy-audit.md`,
  `C-compat-matrix.md`, `D-macos-precise-mask.md`, `E-linux-plan-v2.md`, `F-redteam.md`.
- Repo clones/captures go under `phase4/sources/` (read-only from the target).
- Use L1/L2/L3/L4 labels; cite URL + access date, or local path/line/offset.
- Do not duplicate phase-3 material; focus on new questions.
- Do not run the soimy hardware-modification code or any install script.
- If evidence is missing, say exactly what is missing and how to obtain it.
