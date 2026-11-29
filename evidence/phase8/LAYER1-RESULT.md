# Layer 1 execution — result

Boot: 2026-11-28 20:28 local, internal SSD. Config `00edee32…` (C + E4INI),
AML `d3529f01…` (1071 B, including the oracle readers).

## Oracle

| Device | `_STA` | Meaning |
|---|---:|---|
| `E4MK` | 15 | setter present; the all-0x0B readers prove `_INI` ran and `E4RS=0` |
| `E4R0` | 11 | `E4RS` bit0 = 0 |
| `E4R1` | 11 | bit1 = 0 |
| `E4R2` | 11 | bit2 = 0 |
| `E4R3` | 11 | bit3 = 0 |
| `E4R4` | 11 | bit4 = 0 |

**`E4RS = 0x00`.** `E4G0` returned success: `GPI_GPE_EN.bit4` cleared, whole
dword readback equals `old & 0xFFFFFFEF` (against the pre-read snapshot), no
other bit changed in that comparison. This does **not** exclude a concurrent
writer being overwritten; the RMW writes the pre-read snapshot back.

## Runtime

The oracle raw extract is `acpi-oracle-layer1.txt`. The counter table below is a
terminal observation; a raw counter log was not retained. Do not treat the five
samples as a continuous 1 Hz series.

| Sample | `GpeLastDispatched` | `GpeCount` |
|---|---:|---:|
| 1 | 110 | 2368 |
| 2 | 110 | 2581 |
| 3 | 110 | 2788 |
| 4 | 110 | 3156 |
| 5 | 110 | 3492 |

Rate ~24 GPE/s overall. `acpi-wake-gpe` = 110. No ACPI error, no panic.

Sleep/wake: 30 s clamshell sleep, wake by lid/PWRB; counters normal.

## Limits

- One unit, one boot, short window.
- The oracle is cached at enumeration; it does not prove live `GEN` persistence.
- C has no `_L6F`, so this boot cannot prove efficacy against 0x6F; Layer 2a
  is the efficacy test.
