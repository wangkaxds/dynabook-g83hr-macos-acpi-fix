# Architecture overview

## The fault in one paragraph

On the Dynabook G83/HR, firmware configures **GPP_E_4** (GPIO 324) as a
GPIO input, level-triggered, routed to SCI. Its pad is high; the GPIO GPE status
bit latches (`GPI_GPE_STS.bit4=1`) and the GPIO GPE enable bit is set
(`GPI_GPE_EN.bit4=1`). The pad is not a direct `(GEI,GED)` group, so its event
aggregates into the Intel **2-tier** GPE **0x6F**. The OEM `_L6F` handler reaches
`AL6F`, which clears only the PSWP/WLWK/WWKP/PSW2 pads; it has no path for E4.
ACPICA clears the PCH GPE status and re-enables, the GPIO OR re-asserts, and the
OS dispatches the same GPE again at the scheduler/workqueue rate (~350–363/s on
this unit). The rate is an **OS dispatch rate**, not the physical signal
frequency.

## Evidence levels

| Level | Meaning |
|---|---|
| **L1** | Observed in a raw file, register read, or exact source line |
| **L2** | Public source/spec + multi-source agreement (e.g. Intel Vol2, ACPICA) |
| **L3** | Local inference with data + source, but no direct trace |
| **L4** | Excluded / unsupported |

The board-level net of GPP_E_4 is **L3/unknown**. `SATA_DEVSLP_0` and `ISH_GP_7`
are Intel native mux names, not proven board nets.

## Baseline C (the conservative deployable configuration)

C is an OpenCore ACPI patch set, not a driver:

- `#16–#19` rename RP03/04/05/08 `_PRW` → `XPRW` (with `SSDT-G83-RPWAKE`).
- `#20` changes the `GGPE` fallback literal `0x6F` → `0x69`.
- `#21` renames `_L6F` → `XL6F`; **no `_L6F` handler exists**.
- `-s0ixecwake`, S0ixStandby configuration.

Effect: ACPICA only auto-enables GPEs that have a `_Lxx` method; without `_L6F`,
0x6F is not enabled, so the storm stops. C **removes the dispatch**, it does not
fix the pad. C's cost is not proven zero (RP03/04/05/08 wake, TB4 hotplug,
Wi-Fi/WWAN wake, sleep power are untested).

## Layer 1 / 2 / 3

| Layer | Goal | Status |
|---|---|---|
| **1** | Mask only E4's `GPI_GPE_EN` bit4 while keeping full C; Darwin-only; no `_L6F`; no PCH EN write | Executed on the test unit 2026-11-28: `E4RS=0x00`, no storm, 30 s resume; single unit |
| **2** | Restore normal shared-GPE processing (`_L6F`/`_PRW`/`#20`) with E4 masked | **Layer 2a** executed on the test unit (`_L6F` restored): no storm at boot or after 67 s resume; Layer 2b/3 design only |
| **3** | Wrapper for resume/S3 if firmware rewrites GEN | Design only; not needed unless Layer 2 proves rewrite |

Under C, Layer 1 cannot prove storm suppression: 0x6F never dispatches. Layer 1
proves the SSDT loads, the guards pass, and the readback is sane. Layer 2a is
the first consistency observation (not a causal test); it is single-unit and short-window. E16 remains
uncharacterised.

## Diagrams

```text
GPP_E_4 (GPIO324, level, SCI, RX=1)
   -> GPI_GPE_STS.bit4=1 (RW/1C sticky)
   -> GPI_GPE_EN.bit4=1
   -> GPIO 2-tier OR
   -> PCH GPE0 0x6F (STS 0x186D bit7 / EN 0x187D bit7)
   -> SCI -> _L6F -> AL6F (no E4 path)
   -> ACPICA clears PCH STS, re-enables
   -> GPIO OR still 1 -> repeat (~360/s)
```

```text
Layer 1 (this candidate):
  _INI (Darwin only)
    -> E4G0(0x000E0004)
       guards: LPCB, PADBAR, PADCFG0, PADCFGLOCK, GEN sanity
       -> 32-bit RMW: GEN &= ~0x10  (bit16 preserved)
       -> readback: bit4=0, bit16 unchanged
       -> E4RS = code
```

## What is deliberately absent

- No `_L6F`, `_PRW`, `_WAK`, `_PTS`.
- No PCH `GPE0_EN` write.
- No E16 mask.
- No kext, no daemon, no polling.
- No automatic restore/enable path.
