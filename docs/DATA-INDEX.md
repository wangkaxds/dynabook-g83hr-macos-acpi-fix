# Data index

Machine-readable data is preferred over prose summaries. This page maps the
public datasets to their experiment, conditions, and caveats.

## Linux (read-only, SystemRescue)

**Conditions:** 2026-11-28 UTC; SystemRescue Linux 6.18.60-1-lts; Dynabook
G83/HR, BIOS 8.60; read-only `/proc`, `/sys`, `/dev/port`; phone-side HID/RNDIS
capture. No register write.

| Path | Format | What |
|---|---|---|
| `research/thunder/raw/linux/` | 17 text files + README | Original THUNDER captures (redacted): identity, interrupts, dmesg/journal, wakeup, ACPI params, PCI, timers. The 128 per-GPE files are represented by `data/linux/gpe-snapshot.csv`. |
| `data/linux/gpe-snapshot.csv` | CSV, 137 rows | `item,count,flags` for GPEs/fixed events from `04_acpi_int` |
| `data/linux/gpe-samples.csv` | CSV, 5 rows | gpe6F/gpe6E samples during the initial capture |
| `data/linux/storm-timeline.csv` | CSV, 240 rows | 1 Hz storm timeline (gpe6F/gpe6E/SCI) |
| `data/linux/long-timeline.csv` | CSV, 176 rows | Longer timeline after the storm |

The early THUNDER notes are **not** the final synthesis; read
`research/thunder/CORRECTIONS.md` first.

## Linux 04:52 negative capture

`evidence/linux-0452/` — the earlier 04:52 UTC boot where `SUMMARY.txt`
reported `gpe6F +0/10s`, `STS disabled` (“NOT REPRODUCED”). It is the negative
side of the time-to-storm gap; full tables are not included. See the README in
that directory.

## macOS (read-only)

**Conditions:** 2026-11-28, macOS 26.x on the research unit, C baseline;
read-only `ioreg`/`pmset`/`diskutil`. No NVRAM/EFI/ACPI change.

| Path | Format | What |
|---|---|---|
| `evidence/macos/` | 11 files (10 logs + README) | Stage-0 runtime note, `ioreg` ACPI/GPIO, `pmset` wake/sleep/assertions, SD/RP08 |
| `evidence/macos/macos-pmset-wakes.txt` | text, ~400 KB | Full `pmset -g log` wake/DarkWake/assertion lines |
| `evidence/macos/macos-runtime-note.md` | Markdown | Interpretation and caveats (some L3) |

## Phase 8 (single-unit hardware)

**Conditions:** 2026-11-28 20:15–20:56 local, internal SSD, OpenCore 1.0.8;
zero-write probe, Layer 1, Layer 2a; one 30 s and one 67 s resume.

| Path | Format | What |
|---|---|---|
| `evidence/phase8/PROBE-RESULT.md` | Markdown | Zero-write `_STA` oracle result |
| `evidence/phase8/LAYER1-RESULT.md` | Markdown | `E4RS=0x00`, runtime, 30 s resume |
| `evidence/phase8/LAYER2A-RESULT.md` | Markdown | OEM `_L6F` boot, 67 s resume, limits |
| `evidence/phase8/layer2a-gpe-sample.csv` | CSV, 386 rows | 10-minute 1 Hz ACPI counters |
| `evidence/phase8/acpi-oracle-layer1.txt` | text | Filtered raw E4MK/E4R `_STA` extract (L1) |
| `evidence/phase8/acpi-devices-*.csv` | CSV | Filtered ACPI device table (`_STA`/`_UID`/name) from the probe/Layer 1 dumps |

## Registers/ACPI

- `evidence/acpi/DSDT-EXCERPTS.md` — minimal necessary method excerpts.
- `evidence/acpi/TABLE-HASHES.txt` — OEM table hashes/versions.
- `research/architecture/` — GPIO mapping, call chain, interrupt mechanism,
  GNVS/device mapping, routing audit.
- `research/phase9/` — consolidated ACPI/GPIO and BIOS/cross-model reports
  (Phase 9).

## Experiment bundles

| Path | What |
|---|---|
| `experiments/e2-e3/` | E2/E3 A/B/C/pause data and scripts |
| `experiments/e3b/` | E3b GNVS probe/handoff |
| `experiments/e3b2/` | E3b-2 GNVS/pad data and probe |
| `experiments/e3b3/` | E3b-3 consolidated boot, samples, pinctrl, plans |

## Not published

Full OEM ACPI tables, BIOS binaries/updaters, full `ioreg`/SysReport dumps,
full EFI/config backups, and third-party EFI/kexts. Reasons and legal
alternatives are in `docs/PUBLICATION-COVERAGE.md`.

## Citation

When citing a result, cite the specific file and note its evidence level. Do
not cite a Phase 8 “no storm” as proof that GPE 0x6F was enabled; the enable
state was not independently read. See `docs/OPEN-QUESTIONS.md`.
