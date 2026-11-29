# ACPI / GPIO technical index

A one-page map of the mechanism. The detailed consolidation is
[`../research/phase9/ACPI-GPIO-CONSOLIDATED.md`](../research/phase9/ACPI-GPIO-CONSOLIDATED.md);
the research archive is in [`../research/architecture/`](../research/architecture/).

## Mechanism in one paragraph

GPP_E_4 is a GPIO input configured as level-active-high and routed to SCI
(`PADCFG0=0x00080102`). GPP_E is **not** in a direct GPE window
(`MISCCFG=0x0E0432FB`, `GPE0_DW0/1/2=2/3/4`), so it aggregates under the Intel
2-tier shared GPE **0x6F** (`GPE0_STS[127:96].bit15`, I/O `0x186D.bit7` /
`0x187D.bit7`). E4 is armed (`GPI_GPE_EN.bit4=1`, `STS.bit4=1`). The OEM
`_L6F`/`AL6F` handler only services PSWP/WLWK/WWKP/PSW2; `CPRT=0` skips
`P0L6..P3L6`, and no handler clears E4. The level source re-asserts, ACPICA
re-enables, and the dispatch loop runs at ~352/s. E16 (`ISH_GP_7`) is a second
armed orphan (`GEN16=1`, `STS16=0`, edge, sticky).

## Key methods

| Method/object | Role | Evidence |
|---|---|---|
| `_L6F` | Shared GPE 0x6F method; calls `AL6F`; conditionally `P0L6..P3L6` | DSDT 28728–28769; L1 |
| `AL6F` | Handles PSWP/WLWK/WWKP/PSW2; uses `ISME`/`SHPO`/`CAGS`; no E4/E16 | SSDT5 2905–2946; L1 |
| `P0L6..P3L6` | Four RVP pads; unreachable when `CPRT=0` | SSDT2; L1 |
| `GGPE(group,pin)` | Returns a GPE number; fallback `0x6F` for non-direct pads | DSDT 10431–10464; L1/L2 |
| `CAGS` | Writes `GPI_GPE_STS` (RW1C) | SSDT5; L1 |
| `ISME` | Reads `STS & GEN` | SSDT5; L1 |
| `_PRW`/`PPRW` | Wake GPE selection; `#20` changes fallback to 0x69 | DSDT; L1/L2 |

## Registers

| Pad | Register | Value | Notes |
|---|---|---|---|
| E4 | `PADCFG0` | `0x00080102` | GPIO, TXDIS=1, RXEVCFG=level, ROUTE_SCI=1, RXSTATE=1 |
| E4 | `PADCFG1` | `0x30` | INTSEL=48; not pull |
| E4 | `HOSTSW_OWN` | `0x2080` | bit4=0: ACPI/firmware owns |
| E4 | `PAD_OWN` | `0` | host domain |
| E4 | `GPI_GPE_STS` | `0x14` | bit4=1; bit2 status-only |
| E4 | `GPI_GPE_EN` | `0x10010` | bit4=E4; bit16=E16 |
| E16 | `PADCFG0` | `0x02080100` | edge, ROUTE_SCI=1 |
| E16 | `PADCFG1` | `0x3C` | IRQ 60 |
| E16 | `GPI_GPE_STS` | bit16=0 | sticky W1C; no edge this boot |
| E16 | `GPI_GPE_EN` | bit16=1 | armed but unasserted |
| PCH | `GPE0_STS/EN` | `0x186D/0x187D` bit7 | 2-tier master 0x6F |

## Where to read more

- Detailed line refs and publication boundaries:
  [`../research/phase9/ACPI-GPIO-CONSOLIDATED.md`](../research/phase9/ACPI-GPIO-CONSOLIDATED.md)
- GPIO mapping: [`../research/architecture/02-GPIO-MAPPING.md`](../research/architecture/02-GPIO-MAPPING.md)
- Call chain: [`../research/architecture/03-ACPI-CALL-CHAIN.md`](../research/architecture/03-ACPI-CALL-CHAIN.md)
- Interrupt semantics: [`../research/architecture/04-INTERRUPT-MECHANISM.md`](../research/architecture/04-INTERRUPT-MECHANISM.md)
- GNVS/device mapping: [`../research/architecture/05-GNVS-DEVICE-MAPPING.md`](../research/architecture/05-GNVS-DEVICE-MAPPING.md)
- Routing audit: [`../research/architecture/C-gpio-routing-audit.md`](../research/architecture/C-gpio-routing-audit.md)
- Minimal OEM excerpts: [`../evidence/acpi/DSDT-EXCERPTS.md`](../evidence/acpi/DSDT-EXCERPTS.md)

## Caveats

- `GGPE(E4)=0x6F` is a fallback constant, not proof of a route.
- Board-level net of E4/E16 is still L3/unknown.
- E16 is not characterised; do not mask it.
- The Phase 8 “no storm” does not prove 0x6F was enabled; see
  [`OPEN-QUESTIONS.md`](OPEN-QUESTIONS.md).
