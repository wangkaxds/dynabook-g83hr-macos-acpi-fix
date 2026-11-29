# Zero-write `_STA` probe — result

Boot: 2026-11-28, internal SSD, OpenCore 1.0.8 with `SSDT-P8PROBE.aml`.

The probe performs no MMIO or port I/O; its only write is the ACPI namespace
name `\_SB.P8RS`.

| Device | `_STA` | Meaning |
|---|---:|---|
| `P8A0` | 15 | table loaded; `P8A0` present. `P8B0/2/4=15` proves `_INI` ran (P8RS would stay 0 otherwise). |
| `P8B0` | 15 | `P8RS` bit0 = 1 |
| `P8B1` | 11 | bit0 = 0 |
| `P8B2` | 15 | |
| `P8B3` | 11 | |
| `P8B4` | 15 | `P8RS` = 0x15 exactly |
| `P8C0` | 9 | `_STA` 0x09 published |
| `P8C1` | 10 | `_STA` 0x0A published |

Conclusion: an OpenCore-added SSDT loads, `_INI` runs before sibling `_STA`
evaluations on this firmware, and non-standard `_STA` values reach
`IOACPIPlane`. The `E4R0..E4R4` oracle is therefore valid.

Source and AML: `experiments/phase8-zero-write-probe/`.
