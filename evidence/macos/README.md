# macOS runtime evidence (read-only)

Captured on the research unit on 2026-11-28, before Phase 8. All commands were
read-only (`ioreg`, `pmset`, `diskutil`); no NVRAM/EFI/ACPI change.

| File | What |
|---|---|
| `macos-runtime-note.md` | Stage-0 narrative: ACPI stats, sleep/wake, SD, `VoodooGPIO` binding |
| `macos-gpe-runtime.txt` | filtered `ioreg` ACPI/GPIO properties |
| `macos-pm-kernel-20261128.txt` | filtered power-management kernel lines |
| `macos-pmset-wakes.txt` | `pmset -g log` wake/DarkWake/assertion lines |
| `pmset-custom-20261128.txt` | `pmset -g custom` / `-g stats` |
| `pmset-sleep-sd-20261128.txt` | manual sleep/SD test capture |
| `pmset-wake-tail.txt` | wake-reason tail |
| `macos-disk-sd-20261128.txt` | disk/SD state |
| `sd-card-reader-20261128.txt` | SD reader presence/identity |
| `sd-rp08-ioreg-20261128.txt` | RP08/SD-related `ioreg` |

Identifiers (serials/UUIDs/MACs/user names) were replaced with placeholders.
The raw captures remain in the private archive. These files are **L1
observations**, not proof of causality; the original note marks interpretation
as L3 where applicable.

Key caveat from the note: `Last wake source` included GPE 0x6F, but it may be
from an earlier boot/config. Do not use it as proof that 0x6F is currently
armed or that C is ineffective.
