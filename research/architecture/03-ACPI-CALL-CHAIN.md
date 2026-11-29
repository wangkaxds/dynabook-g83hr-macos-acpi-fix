# 03 — ACPI / AML Call Chain (final synthesis; B/A cross-checked)

> **ERRATA (2026-11-29):** statements below that call patch #20 "dead code" are
> **superseded**. #20 is dead only for the four `_PRW` renamed by #16–#19; other
> `PPRW` consumers still call `GGPE`, so #20 still affects them. See
> `errata/ERRATA-20261129.md` E-4.

> Sources: Agent B (`agents/B-acpi-call-chain.md`, SHA256 `047f5449…`), Agent A (`agents/A-gpio-mapping.md`), local DSDT `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`, SSDT-2/SSDT-5, phone-side copies.
> Status: call chain is fully traced; source pad identity remains L3.

## 1. Call graph (actual values on this boot)

```
_GPE._L6F (DSDT:28729, level-triggered)
├─ if CondRefOf(\_GPE.AL6F)                         [true]
│  └─ AL6F (SSDT-5:2905)
│     ├─ if (HGMD != 0x02)                          [HGMD=0 → true]
│     │  └─ if ISME(PSWP=0x090C0005/GPP_F_5)         [0]
│     ├─ if ISME(WLWK=0x090B0017/GPP_C_23)           [0; STS=0x3000 bit23=0]
│     ├─ if ISME(WWKP=0x090B0009/GPP_C_9)            [0; bit9=0]
│     └─ if ISME(PSW2=0x090C0004/GPP_F_4)            [0; STS=0/GEN=0]
│
└─ if (CPRT == 1)                                   [CPRT=0 → whole block skipped]
   ├─ if (SGGP=1) P0L6 → ISME(P0WK=0) ...
   ├─ if (P1GP=1) P1L6 → ISME(P1WK=0) ...
   ├─ if (P2GP=1) P2L6 → ISME(P2WK=0) ...
   └─ if (P3GP=1) P3L6 → ISME(P3WK=0) ...
```

- `AL6F`'s four pads are all `ISME=0`; `CAGS` is never called.
- `CPRT=0`; `P0WK..P3WK=0`; `P*L6` is doubly unreachable.
- No AML path touches group 14 / gpio 324.

## 2. Methods and semantics

| Method | Location | Behavior |
|---|---|---|
| `GGRP(pad)` | DSDT 10420 | `(pad >> 16) & 0xFF` → ACPI/EDK2 group |
| `GNMB(pad)` | DSDT 10426 | `pad & 0xFFFF` → pin |
| `GINF(g,f)` | DSDT 10377 | `PCHS==PCHL` → `GPCL[g][f]`, else `GPCH` |
| `GADR(g,f)` | DSDT 10401 | `LPCB + GPCL[g][0] + GPCL[g][f]` |
| `GGPE(pad)` | DSDT 10431 | direct `(GEI,GED)` → 1-tier number; **else `0x6F`** |
| `ISME(pad)` | DSDT 10820 | direct → 0; else `(STS & GEN) >> (pin&31) & 1` |
| `CAGS(pad)` | DSDT 10791 | direct → skip; else RW1C `STS = 1 << (pin&31)`; **does not write GEN** |
| `SHPO(pad,v)` | DSDT 10705 | writes `HOSTSW_OWN`, not GEN |
| `GEN0(pad)` | proposed SSDT | RMW `GPI_GPE_EN`, clear target bit; **not OEM** |

- `ISME(0x000E0004)` = `(0x14 & 0x10010) >> 4 = 1`, but no caller invokes it.
- `CAGS(0x000E0004)` would write `0x10` to `0xFD6A014C` (clear bit4, preserve bit2).
- `GEN0(0x000E0004)` would RMW `0xFD6A016C`: `0x10010 → 0x10000` (clear bit4, preserve bit16).
- Recommended order: **`GEN0` then `CAGS`**; clearing STS first while GEN=1 and the level persists would immediately re-latch.

## 3. Why gpio 324 is untouched

1. 0x6F is a **2-tier shared GPE**; `GGPE` intentionally returns 0x6F for non-direct group 14.
2. `_L6F` receives no pad argument; it can only call hard-coded helpers.
3. `AL6F` hard-codes four pads (GPP_F_5, GPP_C_23, GPP_C_9, GPP_F_4); group 14 is absent.
4. `P*L6` descriptors are zero and `CPRT=0`.
5. A full search of DSDT/SSDT-1..11, dynamic SSDT12–19, and phone-side tables found **no literal** `0x000E0004/0x090E0004/0x144/324`; only runtime GNVS values (`GPDI/GPLI/GBTI/GBTK/GFPI/GFPS`) could indirectly reference it.
6. Therefore `CAGS` never clears bit4; `(STS & GEN)` remains 1; the 2-tier hardware keeps reasserting 0x6F.

## 4. Who writes GEN?

- **No OEM AML writes `GPI_GPE_EN`**: only `ISME` reads `GENX`; `CAGS` writes STS; `SHPO` writes `HOSTSW_OWN`.
- Linux `pinctrl-intel` does not write `GPI_GPE_EN` in this path either.
- The GEN bits (bit4/bit16) are set by firmware-side GPIO configuration (BIOS/FSP/ME/SMM) at boot; the exact component is **unknown** (Level 2/3).
- Consequence: after a future `GEN0` write, S3/reboot may re-set GEN; persistence must be tested.

## 5. macOS config interaction

- `GGPE 0x6F→0x69` patch #20 is **dead code** in the current config: RP03/04/05/08 `_PRW` were renamed to `XPRW` by #16–#19, so no active `_PRW` consumes `GGPE`.
- The active macOS suppressor is #21 `_L6F→XL6F`; it removes the handler/auto-enable, not the source.
- A control experiment that restores `_L6F` with #20 still present should reproduce the storm (because #20 is dead); this is a useful prediction to test.
- Linux uses the unpatched DSDT; macOS uses the patched DSDT. The hardware pad is the same, but the routing differs.

## 6. Full-search results

| Area | Result |
|---|---|
| `_L69` (27837) | PCIe HPME only; no GPIO/CAGS |
| `_L6D` (27705) | XHCI/HDAS/GLAN/CNVW/XDCI/TBT; no GPIO/CAGS |
| `GpioInt/GpioIo` | only DSDT; no literal 324; runtime GNVS values only |
| `_PRW` (DSDT 54 / SSDT-2 11 / SSDT-4 20) | no group14 path |
| `_DSW` (5/4/12/5) | no group14 path |
| `_Qxx` (82) | no group14 path |
| Dynamic SSDT12–19 | CPU PM only; no `_L6F/_E6F/_PRW/GPIO` |
| Second 0x6F handler | none found |
| `GEN0` | only in our proposed SSDT, not OEM |

## 7. Evidence status / unresolved

| Claim | Level |
|---|---|
| 0x6F is 2-tier shared; GPP_E not direct | **L1/L2** |
| `ISME(0x000E0004)=1`; current chain never calls it | **L1** |
| No OEM AML writes GEN | **L1** (full-table search) |
| GEN is firmware-set | **L2/3** (no writer found; exact component unknown) |
| #20 is dead code; #21 is the suppressor | **L2** (patch order + renamed `_PRW`) |
| Correct future sequence `GEN0`→`CAGS` | **L2/3** (semantics; not tested) |

**Unresolved:** GPP_E_4 board identity; PMODE/level/latch; whether firmware rewrites GEN after S3/reboot; whether `CAGS`-only is sufficient (likely not without GEN=0).

**Do not install** the existing `SSDT-G83-GEN0.dsl`: it calls `GEN0(\PSW2)`, which is a no-op for the actual source.
