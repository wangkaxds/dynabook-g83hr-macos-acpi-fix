# Research summary (English)

This is a reading guide to the Chinese-language research archive. It is a
summary, not a substitute for the evidence files.

## What was investigated

A Dynabook G83/HR (Tiger Lake-LP, BIOS 8.60) running macOS 26.7.3 showed an
ACPI GPE 0x6F storm: SCI ≈ 324–363/s, `kernel_task` ≈ 100%, ~15 W / 64 °C.
The storm survived reboots and did not stop during sleep.

## Phase map

| Phase | Question | Main output |
|---|---|---|
| 1 | What is the pad / GPE chain? | register decode, DSDT/AML trace, E2/E3 |
| 2 | Is the data reliable? | data-reliability audit, `0xFFFFFFFF` caveat |
| 3 | What is the physical identity? | board identity, sibling configs, Intel pin map, Windows consumers |
| 4 | Is the sibling fix portable? | soimy audit, compatibility matrix, macOS design, red team |
| 5 | Does E3b-3 close the causal gap? | E3b-3 audit, 5.499 s pause, E16, precise-mask design |
| 6 | Freeze and archive | 7595-file archive, freeze report, errata |
| 7 | Port + publish | this repo: Layer-1 candidate + public research |

## Key findings

1. **Chip-side identity (L1).** GPP_E_4 = group 14 / pin 4 / GPIO324 / Linux
   pin 230; `PADCFG0=0x00080102` (GPIO, input, level, SCI, RX=1);
   `GPI_GPE_STS=0x14`; `GPI_GPE_EN=0x10010`.
2. **Mechanism (L2).** GPP_E is not a direct `(GEI,GED)` group; its event
   aggregates into the 2-tier GPE 0x6F. `_L6F`/`AL6F` has no E4 path, so ACPICA
   clears the PCH status and re-enables, and the GPIO OR re-asserts. ~360/s is
   the OS dispatch rate, not the signal frequency.
3. **The board net is unknown (L3).** `SATA_DEVSLP_0` and `ISH_GP_7` are Intel
   native mux names, not board nets. Candidates (touchscreen detect, fingerprint
   FFC sideband, smart-card detect, SATA/strap/NC) all predict "high"; no
   boardview/FFC/continuity is available.
4. **Fingerprint = USB WBDI `06CB:00D4` (L1)**, xHCI HS07/port 7. E4 is not its
   data IRQ/reset/power (L4). `FPNT._STA=0` only disables the SPI path.
5. **C is the only deployable baseline.** `_L6F→XL6F` removes the handler; ACPICA
   does not auto-enable 0x6F. C's cost is not proven zero.
6. **E16 is an armed orphan (L3).** edge, `GEN16=1`, `STS16=0`, no AML clear; a
   single edge can latch and drive 0x6F if 0x6F is dispatchable. `STS=0` is not
   safety.
7. **The 5.499 s pause is channel gating (L1).** `gpe6F` frozen
   `23:35:31.671654 → 23:35:37.171075`, PCH `EN7=0`, E4 still high. M1
   (`kacpid_wq`) vs M2 (GPE enable reference) is unresolved.
8. **The recovery gap is the real blocker.** No bootable, hash-verified,
   C-equivalent USB exists. C recoverability is at most R1-.

## Evidence levels

- **L1** observed in a raw file/register/line.
- **L2** public source/spec + multi-source agreement.
- **L3** local inference, not directly observed.
- **L4** excluded/unsupported.

Do not upgrade a claim without new evidence. `errata/ERRATA-20261129.md` marks
superseded claims; `VOID` and `NOT EXECUTED` labels are intentional.

## How to read

1. `research/phase5/PHASE5-REPORT.md` — the most complete synthesis (Chinese;
   tables and identifiers are readable without Chinese).
2. `research/phase5/DECISION-MATRIX.md` — gates and NO-GO list.
3. `research/compatibility/REGISTERS.md` (in `docs/compatibility/`) — register
   values.
4. `experiments/e3b3/` — the cleanest raw dataset (CSV/JSON, redacted).
5. `audits/` — independent red teams.

## What this archive does not prove

- The board net of E4/E16.
- That GEN is writable on this firmware.
- That macOS executes `_INI` in the required order.
- That the mask stops the storm (C already suppresses 0x6F).
- That C costs nothing.
- That any candidate is safe to install.

See `README.md` for the current candidate and its limits.
