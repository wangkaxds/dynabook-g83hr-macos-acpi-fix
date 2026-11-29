# Phase 8 zero-write `_STA` oracle probe

**Status: executed once on the test unit (2026-11-28). Not part of the deployed
configuration.** The probe was removed after validation.

## Purpose

Prove three things without touching hardware registers:

1. an OpenCore-added SSDT loads on macOS;
2. ACPI `_INI` executes before sibling `_STA` evaluations;
3. arbitrary `_STA` values are published to `IOACPIPlane`.

## How it works

- `P8A0._INI` (Darwin only) writes `\_SB.P8RS = 0x15`.
- `P8B0..P8B4._STA` return `0x0F` when the matching `P8RS` bit is set, else
  `0x0B`.
- `P8C0._STA` returns `0x09`; `P8C1._STA` returns `0x0A`.

No `OperationRegion`, no MMIO, no port I/O. The only write is to the ACPI
namespace name `P8RS`.

## Result (2026-11-28, internal SSD)

| Device | `_STA` | Meaning |
|---|---:|---|
| `P8A0` | 15 | table loaded; `P8A0` present. `P8B0/2/4=15` proves `_INI` ran. |
| `P8B0` | 15 | `P8RS` bit0 = 1 |
| `P8B1` | 11 | bit0 = 0 |
| `P8B2` | 15 | |
| `P8B3` | 11 | |
| `P8B4` | 15 | `P8RS` = 0x15 exactly |
| `P8C0` | 9 | `_STA` 0x09 published |
| `P8C1` | 10 | `_STA` 0x0A published |

This validated the `E4R0..E4R4` oracle used by the Layer 1 candidate.

## Files

- `SSDT-P8PROBE.dsl` — source (`cd1926e5…`);
- `SSDT-P8PROBE.aml` — 489 bytes (`df050db3…`).

Build:

```sh
iasl -ve -p SSDT-P8PROBE.aml SSDT-P8PROBE.dsl
```

## Limits

This proves the oracle mechanics on one firmware/OS combination. It does not
prove any register value, and it is not a monitoring mechanism by itself.
