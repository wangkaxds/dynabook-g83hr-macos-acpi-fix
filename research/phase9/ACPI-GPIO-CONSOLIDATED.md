# ACPI / GPIO / register / firmware index — GPP_E_4 and GPE 0x6F

> Phase 9 Agent B consolidation. Read-only analysis; no hardware write, no EFI/config change.
> This is an **analysis index**, not a copy of any OEM ACPI table or firmware.
>
> Evidence labels: **observed (L1)** = raw register/file/AML line; **derived (L2)** =
> multi-source mechanism inference; **inferred (L3)** = local hypothesis with data but no
> direct trace; **not executed** = design only. AI-generated analysis is not a verified fact.

## 0. Provenance and line-reference convention

| Artifact | Text SHA256 (disassembly) | AML/table SHA256 | Note |
|---|---|---|---|
| `DSDT.dsl` | `128969c948627daa1e6011e5bcd598ead77c7e363533a438303c14341cd89009` | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` | iasl 20230628 text; OEM `TOSHIB/A010D/0x20230620` |
| `SSDT2.dsl` | `2b202bf1b1718aeaadf5a906a6cab9433aeaeb362bffe5c3d1de1fd2bd18b9b6` | `af5492179a2282baae1a09bda58fd787cad9ecbd55d25f2a843b23c8b4a7deb2` | `P0L6..P3L6`; 2,788 lines |
| `SSDT5.dsl` | `0942ae78891343d7cfc465ad5689fd6de9002483ef421137439a5763464936e4` | `0f2fbcb535d9abc9aeaa408e45f446c60f7bc2d8d518973478bcf4334a97c3ae` | OEM Table ID `TglU_Rvp`; `AL6F` |

All line numbers below are **1-based in the disassembly text**. The AML hashes are from
`evidence/acpi/TABLE-HASHES.txt`. Re-disassembling with another iasl can shift line numbers;
the text hash is the pin. The text hash differs from the AML hash by construction.

Primary source root for the three `.dsl` files:
`<ARCHIVE>/snapshot/SD-gpe-diag/thunder-research/acpi/`.
Runtime register data: `E3b-3` (`e3b3-600969b7-20261128T233316Z`) and `E3b-2`
(`e3b-20261128-102154`); these are different boots and must not be merged silently.

### 0.1 Source map

| Source | Used for | Note |
|---|---|---|
| `SD/thunder-research/acpi/DSDT.dsl` | all DSDT line refs; `_L6F`, `GGPE`, `CAGS`, `ISME`, `_PRW`/`PPRW`, GPCL, EC | text `128969c9…`; AML `b97a49fa…` |
| `SD/thunder-research/acpi/SSDT5.dsl` | `AL6F` and its four pads | OEM `TglU_Rvp` |
| `SD/thunder-research/acpi/SSDT2.dsl` | `P0L6..P3L6` | conditional PEG wake |
| `SD/e3b3-…/run/e3b3.txt` | E4/E16 register values, 5 s PCH window, 30 s counts | E3b-3 |
| `SD/e3b-…/e3b-pad/e3b.txt` | PNVA `GEI/GED`, `CPRT/HGMD` | E3b-2 |
| `SD/e3b-…/e3b-gnvs/e3b.txt` | GNVS values | E3b-2 |
| `LIVE/E3B-INVESTIGATION/agents/F2-bios-root-cause.md` | E4/GPE root cause, GNVS decode, BIOS 8.60/8.90 | project analysis |
| `SD/phase3/F3-intel-pinmap.md` | TGL-LP pin numbering, PADCFG fields, 2-tier 0x6F | **apply errata** for “5=GPP_S” |
| `SD/phase3/E3-bios-init.md` | EDK2 `GpioSetPadConfig` path, PE/CAB analysis | project analysis |
| `SD/phase5/C-gpio-routing-audit.md` / repo updated copy | E4/E16 register audit, MISCCFG, locks | repo copy is current |
| `SD/phase5/B-gpe-pause-analysis.md` | 5.499 s pause, EC 0x6E mechanism | E3b-3 |
| `repo/docs/architecture/`, `repo/evidence/acpi/`, `repo/evidence/phase8/` | public syntheses, excerpts, Phase 8 results | already public |

## 1. What is actually established

1. **E4 is an ACPI-owned, level-triggered, active-high GPIO input routed to SCI**:
   `PADCFG0=0x00080102`, `PADCFG1=0x00000030`, `HOSTSW_OWN.bit4=0`, `PAD_OWN=0`,
   `GPI_GPE_STS.bit4=1`, `GPI_GPE_EN.bit4=1`. Observed (L1) on E3b-3.
2. **E4 is not a direct `(GEI,GED)` group.** `GGRP(0x000E0004)=14`,
   `GNMB(...)=4`; `GEI0..2/GED0..2 = 2/3/5, 0/0/0` (E3b-2 PNVA). Therefore
   `GGPE(0x000E0004)` returns the fallback **0x6F** (L1/L2).
3. **Hardware 0x6F is the Intel 2-tier GPIO master**:
   `0x6F = 96 + 15`, `GPE0_STS[127:96].bit15`, logical OR of tier-2 GPIO
   `sci_wake`; PCH I/O `0x186D` bit7 / `0x187D` bit7. Derived (L2) from Intel
   Vol2 p.68/71/72 and EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`.
4. **The OEM `_L6F` chain does not serve E4.** `_L6F` calls `AL6F` and, only if
   `CPRT==1`, `P0L6..P3L6`. `CPRT=0`; `AL6F` only handles
   `PSWP/WLWK/WWKP/PSW2`; no `ISME/CAGS(0x000E0004)`, no group-14 loop.
   Observed (L1).
5. **No `_E6F` edge handler, no second 0x6F handler, and no OEM AML writer of
   `GPI_GPE_EN` were found** in a full DSDT/SSDT-1..11/dynamic SSDT-12..19 search.
   Observed (L1) for the static tables; runtime/SMM writers remain inferred-unknown.
6. **`GGPE`'s 0x6F is a fallback, not a route or an identity.** Any non-direct
   `(group,dword)` gets 0x6F; `GGPE(0x000E0004)` and `GGPE(0x000E0010)` both
   return 0x6F. Hardware routing is proved by `GPI_GPE_STS/EN.bit4` +
   non-direct MISCCFG + PCH `0x6F` STS, not by the AML return value. Derived (L2).
7. **E16 is an armed orphan**: `PADCFG0=0x02080100` (GPIO input, single edge,
   SCI), `GEN.bit16=1`, `STS.bit16=0`, no AML consumer. `STS=0` only means
   “no edge yet this boot”; one register-level edge (board polarity L3) can
   latch the sticky status and drive 0x6F. Observed (L1) values; future
   behavior inferred (L2/L3).
8. **EC GPE 0x6E is separate**: `Device (EC)._GPE=0x6E`, no `_L6E`/`_E6E`;
   Linux installs a raw GPE handler for the EC, so it keeps running while the
   0x6F method path is stalled. Observed (L1) AML; Linux mechanism derived (L2).
9. **RP08's `_PRW`/`PPRW` is an enabler of 0x6F, not the source**:
   `PPRW -> GPRW(GGPE(PSW2),4)`, `PSW2=0x090C0004` (group 12), so `GGPE`
   returns 0x6F. The source pad is the separate E4/GPP_E_4. Derived (L2);
   ACPICA reference behavior is L2, local attribution L3.
10. **The board net of E4 remains unknown (L3).** `SATA_DEVSLP_0` and `ISH_GP_7`
    are Intel native mux names, not Dynabook board nets. No public
    schematic/boardview names E4.

## 2. Namespace and device map

| Object | Location | Role | Evidence |
|---|---|---|---|
| `\_SB.PC00` | DSDT | PCIe root complex; contains RP03/RP04/RP05/RP08 and PEG0..3 | L1 |
| `\_SB.PC00.RP08` | Device at DSDT 7369; `_PRW` added in `Scope` at 15967 | SD reader root port; `PPRW` fallback to 0x6F | L1 |
| `\_SB.PC00.RP03/04/05` | Devices at DSDT 7299/7313/7327; `_PRW` at 14607/14879/15151 | Wi-Fi/WWAN/PEG wake paths; `PPRW` consumers | L1 |
| `\_SB.PC00.PEG0..PEG3` | DSDT | PCIe graphics; `AL6F` notifies PEG0 for PSWP | L1 |
| `\_SB.GPI0` | Device at DSDT 22191 | GPIO controller; `_HID` returns `INT34C5` for LP (`PCHS!=PCHH`) | L1 |
| `\_SB.PC00.LPCB.EC` | Device at DSDT 93284 | Embedded Controller; `_GPE=0x6E` | L1 |
| `\_SB.GGPE/CAGS/ISME/SHPO` | DSDT 10431/10791/10820/10705 | Generic GPIO-to-GPE helpers, not E4-specific | L1 |
| `\_GPE._L6F` | DSDT 28728 | Level GPE handler for 0x6F | L1 |
| `\_GPE.AL6F` | SSDT5 2905 | Handles four RVP wake pads only | L1 |
| `\_GPE.P0L6..P3L6` | SSDT2 1517..1558 | Conditional PEG wake handlers, skipped when `CPRT=0` | L1 |
| `\_SB.GEN0` | proposed SSDT, not OEM | Design-only helper to clear one `GPI_GPE_EN` bit | not executed |

`GPI0._CRS` (LP branch, DSDT 22258-22291) exposes the GPP_E community base
`LPCB + 0x006A0000` as `CML4` at 22288. `0xFD6A0000` is therefore inside
`GPI0._CRS`, not inside the PNP0C02 PCHRESV range. `GPI0._HID` returns
`INT34C5` when `PCHS != PCHH` (DSDT 22193-22209).

## 3. Method index

| Method | File:lines | Semantics | Caller / callee | Publication |
|---|---|---|---|---|
| `GINF(g,f)` | DSDT 10377-10387 | `PCHS==PCHL ? GPCL[g][f] : GPCH[g][f]` | called by `GADR`, `GNUM` | excerpt-safe |
| `GADR(g,f)` | DSDT 10401-10406 | `LPCB + GPCL[g][0] + GPCL[g][f]` | called by `GGPE`? no; by `CAGS`, `ISME`, `SHPO`, `SGRA` | excerpt-safe |
| `GNUM(pad)` | DSDT 10408-10413 | `GINF(group,6) + pin` -> ACPI GPIO number | resource methods | excerpt-safe |
| `GGRP(pad)` | DSDT 10420-10424 | `(pad >> 16) & 0xFF` | `GGPE`, `CAGS`, `ISME`, `SHPO` | excerpt-safe |
| `GNMB(pad)` | DSDT 10426-10429 | `pad & 0xFFFF` | same | excerpt-safe |
| `GGPE(pad)` | DSDT 10431-10464 | direct `(GEI,GED)` -> 1-tier number; **else 0x6F** | `_PRW`/`PPRW` stack | excerpt-safe |
| `SHPO(pad,v)` | DSDT 10705-10730 | RMW `HOSTSW_OWN` bit; **not** STS/GEN | `AL6F`, `P0L6..P3L6` | excerpt-safe |
| `CAGS(pad)` | DSDT 10791-10818 | if non-direct, RW1C `GPI_GPE_STS` bit; **does not write GEN** | `AL6F`, `P0L6..P3L6` | excerpt-safe |
| `ISME(pad)` | DSDT 10820-10848 | if direct -> 0; else `(STS & GEN) >> (pin&31) & 1` | `AL6F`, `P0L6..P3L6` | excerpt-safe |
| `SGRA(pad,v)` | DSDT 10748-10767 | writes `PADCFG0` bit20 (IOxAPIC route) | `TPD0/TPL1` paths | line ref only |
| `SGWP(pad,v)` | DSDT 10769-10789 | writes `PADCFG1[13:10]` (TERM) at pad+0x04; **not** PMODE | no caller found | line ref only |
| `GPMV/SPMV` | DSDT 10653-10688 | read/write `PADCFG0[12:10]` PMODE | no caller found for SPMV | line ref only |
| `_L6F()` | DSDT 28728-28769 | `AL6F`; if `CPRT==1`, `P0L6..P3L6` | ACPICA GPE dispatch | excerpt-safe |
| `_L69()` | DSDT 27836 | PCIe/USB4 HPME notifications; no GPIO `CAGS` | ACPICA | line ref only |
| `_L6D()` | DSDT 27704 | XHCI/HDAS/GLAN/CNVW/XDCI/TBT `GPEH()` | ACPICA | line ref only |
| `_L62()` | DSDT 28703 | thermal status notify | ACPICA | line ref only |
| `_L66()` | DSDT 28719 | graphics GSCI | ACPICA | line ref only |
| `_PRW()` RP08 | DSDT 15967-15975 | `PPRW()` if present, else `GPRW(0x69,4)` | ACPICA `_PRW` scan | excerpt-safe |
| `PPRW()` RP08 | DSDT 8529-8540 (block 8524-8542) | if `PSW2/RPN2==8` -> `GPRW(GGPE(PSW2),4)`; if `WLWK/WLRP==8` -> `GPRW(GGPE(WLWK),4)` | `_PRW` | excerpt-safe |
| `GPRW(gpe,dev)` | DSDT 25749-25767 | build wake package `PRWP` with `SS1..SS4` | `_PRW`, `PPRW` | excerpt-safe |
| `AL6F()` | SSDT5 2905-2946 | four `ISME/SHPO/Notify/CAGS` blocks | `_L6F` | excerpt-safe |
| `P0L6..P3L6()` | SSDT2 1517-1558 | four PEG wake blocks if `CPRT==1` | `_L6F` | excerpt-safe |
| `GEN0(pad)` | proposed SSDT | RMW `GPI_GPE_EN`, clear target bit; **not OEM** | design only | analysis-only |

### 3.1 Exact `_L6F` control flow

`_L6F` is a level-triggered GPE method (DSDT 28728). It is **not** an edge
method and there is no `_E6F` in any table.

```asl
Method (_L6F, 0, NotSerialized)              // DSDT 28728
{
    If (CondRefOf (\_GPE.AL6F)) { AL6F () }  // 28730-28733
    If ((CPRT == One))                       // 28735: observed CPRT=0
    {
        If ((SGGP == One)) { ... P0L6 () }    // 28737-28743
        If ((P1GP == One)) { ... P1L6 () }    // 28745-28751
        If ((P2GP == One)) { ... P2L6 () }    // 28753-28759
        If ((P3GP == One)) { ... P3L6 () }    // 28761-28767
    }
}
```

`AL6F` (SSDT5 2905-2946) is:

```asl
Method (AL6F, 0, NotSerialized)
{
    If ((HGMD != 0x02)) { If (\_SB.ISME (PSWP)) { ... CAGS (PSWP) } }
    If (\_SB.ISME (WLWK)) { ... CAGS (WLWK) }
    If (\_SB.ISME (WWKP)) { ... CAGS (WWKP) }
    If (\_SB.ISME (PSW2)) { ... CAGS (PSW2) }
}
```

Observed values: `HGMD=0`, `CPRT=0` (E3b-2 SANV). `PSWP=0x090C0005`,
`WLWK=0x090B0017`, `WWKP=0x090B0009`, `PSW2=0x090C0004` (E3b GNVS).
The four `ISME` results were 0 on the E3b boot; even if one were 1, the action
is `SHPO` + `Notify` + `CAGS` for that pad only, never group 14.

### 3.2 `GGPE` / `CAGS` / `ISME` semantics

`GGPE` (DSDT 10431-10464) computes `Local2 = pin >> 5` and compares
`(group, Local2)` with `(GEI0,GED0)`, `(GEI1,GED1)`, `(GEI2,GED2)`.
If no match, it returns `0x6F` (10440). If matched, it returns
`((index - Local2) * 0x20) + pin` (10462).

`CAGS` (DSDT 10791-10818) takes the non-direct branch:
`Local3 = GADR(group,5)`; if `(Local3 & 0xFFFF) != 0xFFFF`, it creates a
4-byte region at `Local3 + (pin>>5)*4` and writes `1 << (pin & 0x1F)` to
`STSX`. It **never** writes `GENX`.

`ISME` (DSDT 10820-10848) takes the non-direct branch:
`Local2 = GADR(group,5) + (pin>>5)*4`; it creates a 0x24-byte region with
`STSX` at +0 and `GENX` at +0x20, then returns
`((STSX & GENX) >> (pin & 0x1F)) & 1`.

For E4: `GADR(14,5) = 0xFD6A014C`; `GEN` is at `+0x20 = 0xFD6A016C`;
`ISME(0x000E0004) = (0x14 & 0x10010) >> 4 & 1 = 1`; `CAGS(0x000E0004)`
would write `0x10` to `0xFD6A014C`; **no caller does either**.

### 3.3 `_PRW` / `PPRW` / `GPRW` chain

`Device (RP08)` at DSDT 7369 has `_ADR/_PRT` only. A later
`Scope (_SB.PC00.RP08)` adds `_PRW` at 15967:

```asl
Method (_PRW, 0, NotSerialized)
{
    If (CondRefOf (\_SB.PC00.RP08.PPRW)) { Return (PPRW ()) }
    Return (GPRW (0x69, 0x04))
}
```

`PPRW` is conditionally created at DSDT 8524-8542 when
`(PSW2 != 0 && RPN2 == 8) || (WLWK != 0 && WLRP == 8)`:

```asl
Method (PPRW, 0, NotSerialized)
{
    If ((PSW2 != Zero) && (RPN2 == 0x08))
        { Return (GPRW (GGPE (PSW2), 0x04)) }
    If ((WLWK != Zero) && (WLRP == 0x08))
        { Return (GPRW (GGPE (WLWK), 0x04)) }
}
```

On this boot `PSW2=0x090C0004` (group 12) and `RPN2=8`, so `PPRW` exists and
`GGPE(PSW2)` returns 0x6F. This is the **wake-enable reference** path; it does
not make PSW2 the source. `PSW2` itself has `STS/GEN=0` (L1), so it is an
enabler, not the storm source.

`GPRW` (DSDT 25749-25767) builds the `PRWP` package from `SS1..SS4`; it does
not touch GPIO registers.

### 3.4 `GEN0` — proposed helper, not OEM

There is **no `GEN0` method in the OEM DSDT/SSDT2/SSDT5**. `GEN0` exists only
in design documents and the old `SSDT-G83-GEN0.dsl`; it is not part of the
shipped firmware. Its formula (design-only, from `G2-repair-design.md`) is:

```
GGRP(pad) = (pad >> 16) & 0xFF
GNMB(pad) = pad & 0xFFFF
STS base  = GADR(group, 5)                    // E4: 0xFD6A014C
dword     = pin >> 5                          // E4: 0
GEN addr  = STS base + dword*4 + 0x20         // E4: 0xFD6A016C
mask      = ~(1 << (pin & 0x1F))              // E4: 0xFFFFFFEF
```

For E4 the design guard requires `Arg0 == 0x000E0004`, `dword == 0`,
`GADR(14,5) == 0xFD6A014C`, `GEN` read not `0`/`0xFFFFFFFF`, and
`GEN == 0x00010010`; it then does one 32-bit write of `0x00010000` and
requires whole-dword readback. It is **not executed** in this project.

The old `SSDT-G83-GEN0.dsl` calls `GEN0(\PSW2)` (`PSW2=GPP_F_4`), so it does
not touch E4; it is obsolete and a regression risk. Do not publish it as a
fix. The current Layer 1 candidate uses a self-contained `E4G0`/`_INI` path
instead; see `docs/architecture/LAYER1.md`.

## 4. Register and address derivation

### 4.1 From AML to MMIO

```
LPCB                 = PNVA.LPCB = 0xFD000000          (DSDT 9520)
GPP_E community      = GPCL[14][0] = 0x006A0000        (DSDT 10099)
PADBAR               = 0x00000700                      (raw 0xFD6A000C)
GPP_E PADCFG base    = GPCL[14][2] = 0x00000A70        (DSDT 10101)
PADCFG pad stride    = 0x10                            (TGL 4 x DW)
E4  PADCFG0          = LPCB + 0x6A0000 + 0xA70 + 4*0x10  = 0xFD6A0AB0
E16 PADCFG0          = LPCB + 0x6A0000 + 0xA70 + 16*0x10 = 0xFD6A0B70
GPI_GPE_STS (g14 dw0)= LPCB + 0x6A0000 + 0x014C          = 0xFD6A014C
GPI_GPE_EN  (g14 dw0)= STS + 0x20                        = 0xFD6A016C
HOSTSW_OWN (g14)     = LPCB + 0x6A0000 + 0x00BC          = 0xFD6A00BC
PAD_OWN (g14 dw0)    = LPCB + 0x6A0000 + 0x0040          = 0xFD6A0040
PADCFGLOCK           = LPCB + 0x6A0000 + 0x0098          = 0xFD6A0098
PADCFGLOCKTX         = LPCB + 0x6A0000 + 0x009C          = 0xFD6A009C
GPI_IS               = LPCB + 0x6A0000 + 0x010C          = 0xFD6A010C
GPI_IE               = LPCB + 0x6A0000 + 0x012C          = 0xFD6A012C
MISCCFG              = LPCB + 0x6A0000 + 0x0010          = 0xFD6A0010
REVID                = LPCB + 0x6A0000 + 0x0000          = 0xFD6A0000
```

`GPCL[14]` is `{0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140}`
(DSDT 10097-10106). The `0x19` is 25 pads; `0x0140` is the GPIO base 320,
so `GNUM(0x000E0004)=324`. `PADBAR` is at community +0x00C, not `0xA70`.

| Namespace | E4 | E16 | Source |
|---|---|---|---|
| ACPI group/pin | 14/4 (`0x000E0004`) | 14/16 (`0x000E0010`) | `GGRP`/`GNMB`; `GPCL[14]` |
| ACPI GPIO number | 324 | 336 | `GNUM` = `GINF(group,6)+pin`; base 320 |
| EDK2 `GPIO_PAD` | `0x090E0004` | `0x090E0010` | chipset `0x09` + group `0x0E` + pin |
| Linux pinctrl pin | 230 | 242 | `pinctrl-tigerlake.c` GPP_E 226–250 |
| Linux GPIO offset | 324 | 336 | GPIO base 320 |
| Community base | `LPCB+0x6A0000` | same | `GPCL[14][0]`; `GPI0._CRS` |
| Native mux name (not board net) | `SATA_DEVSLP_0` | `ISH_GP_7` | Intel Vol1; Linux pin names |

`GGRP` masks `0x00FF0000` and `GNMB` masks `0xFFFF`; the `0x09` chipset byte
in `0x090E0004` is ignored by AML. Do not mix ACPI group 14, MISCCFG
encoding `0xC`, and Linux community 4; they are different numbering systems.

### 4.2 PCH GPE0 block

`FACP.GPE0_BLK=0x1860`, length `0x20` (live `FACP-1.dsl:39-45,147-152`).
STS is `0x1860..0x186F`, EN is `0x1870..0x187F`.

```
GPE 0x6F = 111 = 96 + 15 -> byte 0x0D, bit 7
  STS 0x186D bit7, EN 0x187D bit7
GPE 0x6E = 110 = 96 + 14 -> byte 0x0D, bit 6
  STS 0x186D bit6, EN 0x187D bit6
```

The `0x6F` 5 s window shows `STS=0x80` (bit7=1), `EN=0x62`
(bits 1/5/6 = 0x69/0x6D/0x6E; bit7=0). `0x62` is a **byte value**, not GPE
0x62; GPE 0x62 is a different byte/bit. Observed (L1).

### 4.3 E4 / E16 decoded

| Field (PADCFG0) | Bits | E4 `0x00080102` | E16 `0x02080100` |
|---|---:|---|---|
| `PADRSTCFG` | 31:30 | 0 | 0 |
| `RXPADSTSEL` | 29 | 0 | 0 |
| `RXRAW1` | 28 | 0 | 0 |
| reserved / NAFVWE | 27 | 0 | 0 |
| `RXEVCFG` | 26:25 | **0 = level** | **1 = single edge** |
| `PREGFRXSEL` | 24 | 0 | 0 |
| `RXINV` | 23 | 0 = no invert | 0 = no invert |
| `RXTXENCFG` | 22:21 | 0 | 0 |
| `GPIROUTIOXAPIC` | 20 | 0 | 0 |
| `GPIROUTSCI` | 19 | **1** | **1** |
| `GPIROUTSMI` | 18 | 0 | 0 |
| `GPIROUTNMI` | 17 | 0 | 0 |
| `PMODE` | 12:10 | **0 = GPIO** | **0 = GPIO** |
| `GPIORXDIS` | 9 | **0 = input enabled** | **0** |
| `GPIOTXDIS` | 8 | **1 = TX Hi-Z** | **1** |
| `GPIORXSTATE` | 1 | **1 = high** | **0 = low** |
| `GPIOTXSTATE` | 0 | 0 | 0 |

`PADCFG1`: E4 `0x30` -> `INTSEL=48`, `TERM=0`; E16 `0x3C` -> `INTSEL=60`,
`TERM=0`. `INTSEL` is RO and is not written by EDK2 `GpioSetPadConfig`;
`0x30/0x3C` are hardware reset defaults, not pull settings. `PADCFG2=0`.

`PADCFG0 & 0x06BE3F00 == 0x00080100` is the E4 identity mask; E16 fails it.
This mask is used by the proposed/current guard, not by the OEM AML.

### 4.4 Ownership, locks, status/enable

| Register | E4 | E16 | Meaning |
|---|---:|---:|---|
| `HOSTSW_OWN` bit | 0 | 0 | ACPI mode; input events update `GPI_GPE_STS`, not `GPI_STS` |
| `PAD_OWN` nibble | `00` Host | `00` Host | host domain; not ACPI ownership |
| `PADCFGLOCK` bit | 0 | 0 | PADCFG/GPI_GPE_EN/NMI_EN/SMI_EN **not** locked |
| `PADCFGLOCKTX` bit | 1 | 1 | only `GPIOTxState` locked |
| `GPI_IS` / `GPI_IE` | 0 / 0 | 0 / 0 | no GPIO IRQ path |
| `GPI_GPE_STS` bit | **1** | **0** | sticky RW1C; E4 asserted, E16 not yet |
| `GPI_GPE_EN` bit | **1** | **1** | GPE generation enabled |

`GPI_GPE_STS` is set when the pad is an input, host-owned, and the signal is
high (or low if `RXINV`); it is cleared only by writing 1. `GPI_GPE_EN` gates
SCI/wake but does not prevent STS from setting. `GPI_GPE_EN=0` does not clear
STS. This is why `CAGS`-only (STS clear) is not enough while `GEN=1` and the
level persists.

`PADCFGLOCK` is often misread. Intel Vol2 p.1110 says it locks PADCFG
(excluding `GPIOTxState`), `GPI_NMI_EN`, `GPI_SMI_EN`, and **`GPI_GPE_EN`**.
Local bit4=0 means this lock is **not** applied; it does not prove the GEN
bit is writable (SMM trap/partial-write semantics remain untested).

## 5. GPE 0x6F and EC 0x6E

### 5.1 0x6F is a shared tier-2 master

`0x6F = 96 + 15` is the PMC-side `GPIO_TIER2_SCI_STS` bit, a logical OR of
all tier-2 GPIO `sci_wake`, not a per-pad bit. GPP_E is not in any direct
window: `MISCCFG.GPE0_DW0/1/2 = 2/3/4`, and `0xC` (GPP_E) is not among them.
Therefore E4 contributes through the tier-2 OR, not through an AML route.
Derived (L2); the local `GPI_GPE_STS/EN.bit4` observation is L1.

The AML `GGPE` fallback `0x6F` and the hardware tier-2 `0x6F` are numerically
equal only because firmware chose the hardware master number as the fallback.
`GGPE` would still return 0x6F even if the hardware route were different; it
cannot identify E4. Do not use `GGPE==0x6F` as a source proof.

### 5.2 0x6E is the EC GPE

`Device (EC)` at DSDT 93284 has `_HID=PNP0C09`, `_CRS` I/O `0x62/0x66`
(plus `0x6A0/0x6F8/0x6FC`), and `_GPE=0x6E` at 93320. There is no
`_L6E`/`_E6E` method in DSDT/SSDT2/SSDT5. Linux's EC driver installs a raw
GPE handler for `ec->gpe`; it clears STS and manages EN in its own transaction
path, so 0x6E continues at ~21/s while 0x6F is stalled. Derived (L2) from
Linux `ec.c`; local 0x6E/0x6F counts are L1.

`0x6E` is not a second 0x6F and is not touched by the C baseline. Any repair
that masks 0x6E would break EC events; the project explicitly leaves it alone.

### 5.3 The 5.499 s pause

Observed (L1) in E3b-3: after the last 0x6F increment at `t=29.843`, the
counter froze for 5.499 s while:

- E4 `RX=1`, `STS4=1`, `GEN4=1`, `PADCFG0=0x00080102` (100/100 unchanged);
- PCH `GPE0_STS 0x6F=1`, `GPE0_EN 0x6F=0` (100/100);
- `gpe6E` +105 and SCI +105 (~21/s).

This is state **B**: source still asserted, shared PCH gate closed. The
preferred mechanism is **M2**: a GPE runtime-enable reference dropped to 0
(e.g. RP08/reader `_PRW` runtime PM), which clears hardware EN until re-added.
**M1** (method dispatch stall on `kacpid_wq`) remains an alternative but
requires an unobserved 5.5 s method/queue block. The SD-card log target is a
confound because the reader is on RP08 and its `_PRW` maps to 0x6F. Neither
mechanism is proven for this exact boot (L3). For any future mask test,
require **GEN4=0 and PCH EN7=1**, not just “gpe6F stopped”.

## 6. GNVS / PNVA / SANV

These are runtime ACPI NVS regions. Addresses are boot-specific; do not
publish full dumps. Offsets below are from the DSDT field declarations.

| Region | Base | Length | Role | Key fields / values |
|---|---:|---:|---|---|
| `GNVS` | `0x59AED000` | `0x0ABD` | OS-visible NVS; AML reads GPIO descriptors | `GFPS 0x465`, `GFPI 0x469`, `WBBR 0x46D`, `GBTK 0x471`, `GBTI 0x475`, `GPDI 0x479`, `GPLI 0x47D`; `PSWP 0x95B`, `PSW2 0x961`, `WWKP 0x970`, `GPLR 0x978`, `WLWK 0x9A3` |
| `PNVA` | `0x59B26B18` | `0x02D8` | firmware GPIO group/GPE table | `PCHS`, `LPCB`, `GEI0..2`, `GED0..2` |
| `SANV` | `0x59B26098` | `0x01BC` | firmware scratch/ACPI NVS | `HGMD` 517, `SGGP` 519, `CPRT` 640; `CPRT=0`, `HGMD=0` observed |

Observed GNVS values (E3b-2 boot; **not** re-read in E3b-3):

| Field | Offset | Value | Decode | Consequence |
|---|---:|---:|---|---|
| `GFPS` | 0x465 | `0x00000000` | unset | fingerprint power/reset not on E4 |
| `GFPI` | 0x469 | `0x090E0003` | g14/p3 = GPP_E_3 | fingerprint IRQ, not E4 |
| `WBBR` | 0x46D | `0x090B000A` | g11/p10 = GPP_C_10 | no DSDT consumer |
| `GBTK` | 0x471 | `0x09000004` | g0/p4 = GPP_B_4 | BT kill, not E4 |
| `GBTI` | 0x475 | `0x00000000` | unset | BT IRQ not on E4 |
| `GPDI` | 0x479 | `0x09000014` | g0/p20 = GPP_B_20 | touchpad IRQ; **not** g14p4 |
| `GPLI` | 0x47D | `0x090E0011` | g14/p17 = GPP_E_17 | TrackPoint IRQ |
| `GPLR` | 0x978 | `0x090E0006` | g14/p6 = GPP_E_6 | TrackPoint reset/aux |
| `PSWP` | 0x95B | `0x090C0005` | g12/p5 = GPP_F_5 | RP05/PEG wake |
| `PSW2` | 0x961 | `0x090C0004` | g12/p4 = GPP_F_4 | RP08 reader wake; **not** E4 |
| `WWKP` | 0x970 | `0x090B0009` | g11/p9 = GPP_C_9 | RP04 WWAN wake |
| `WLWK` | 0x9A3 | `0x090B0017` | g11/p23 = GPP_C_23 | RP03 Wi-Fi wake |

`GPDI=GPP_B_20` is the corrected value; earlier “GPDI=g14p4” was wrong
(`ERRATA-20261129.md` E-2). The GNVS fields show the firmware does **not**
trim tables by device presence: `FPTT=0` yet `GFPI=GPP_E_3`;
`TPLT=0` yet `GPLI/GPLR` are set. This supports the “absent-device residue”
class, but does not name E4.

`PNVA` values: `PCHS=2` (LP), `LPCB=0xFD000000`, `GEI=[2,3,5]`,
`GED=[0,0,0]`. The `GEI/GED` table is consumed by `GGPE`, `CAGS`, `ISME`;
it does not program hardware routing. `SANV` `CPRT=0` is the direct reason
`_L6F` skips `P0L6..P3L6`; `HGMD=0` permits the PSWP block. `SGGP` was not
individually reported; it is irrelevant while `CPRT=0`.

## 7. G83/HR vs G83/HS

| Item | G83/HR (this unit) | G83/HS (upstream sibling) | Level |
|---|---|---|---|
| Product / board | `G83/HR`, `A6G9HREAD521`, `PCR10N`; `A010D/0001` A0 | `G83/HS`; `A010D/0001` | L1 / L2 |
| BIOS / EC | 8.60 (2023-07-19) / EC 5.20 | 8.90 / EC 5.30 (reported) | L1 / L2 |
| DSDT OEM rev | `0x20230620` | `0x20240103` | L1 / L2 |
| GPP_E mapping | ACPI 14/4; GPIO 324; Linux 230; community `0x6A0000` | same guard/offsets | L1 / L2 |
| E4 `PADCFG0` | `0x00080102` | `0x00080102` (guard mask) | L1 / L2 |
| E4 `PADCFG1` | `0x30` (INTSEL 48, TERM 0) | not published | L1 / L3 |
| E4 `HOSTSW_OWN` / `PAD_OWN` | `0x2080` (bit4=0) / 0 | not published | L1 / L3 |
| E4 locks | `PADCFGLOCK.bit4=0`, `PADCFGLOCKTX.bit4=1` | not published | L1 / L3 |
| STS / GEN | `0x14` / `0x10010` | `0x14` / `0x10010` | L1 / L2 |
| E16 | `0x02080100`, edge, GEN16=1, STS16=0 | GEN16=1, otherwise uncharacterised | L1 / L3 |
| Shared GPE | 0x6F | 0x6F | L1 / L2 |
| `GGPE` fallback | 0x6F OEM; 0x69 under local C (`#20`) | 0x6F | L1 / L2 |
| `_L6F` | exists; no E4 path | author reports same gap | L1 / L2 |
| Sleep | S0ix / S0ixStandby | s2idle | L1 / L2 |
| Event rate | ~350-363/s macOS; 360.8/s Linux | ~129-131/s | L1 / L2 |
| Causal mask test | **L2a single-unit attempt (2026-11-28); no independent replication; PCH EN7 not read** | author reports success | L3 / L2 self-report |

**May be inherited:** register layout, E4 identity mask, 2-tier 0x6F
aggregation, “clear bit4 only” method, EC 0x6E separation.

**May not be inherited:** BIOS/ACPI behavior, `_L6F`/`AL6F` byte-level body,
E16 safety, macOS `_INI`/ACPICA behavior, GEN write/erase semantics, S0ix
resume rewrite, board-level net, that the sibling’s 129->0 result reproduces
on this unit. The sibling’s 8.90 is still affected; it is not a BIOS fix.

## 8. BIOS / firmware analysis — methods and results

### 8.1 Static updater analysis (read-only)

| Item | 8.60 | 8.90 |
|---|---:|---:|
| EXE size | 12,037,696 | 17,798,112 |
| EXE SHA256 | `4d9d768a…` | `0da77645…` |
| `/10/CAB` size | 9,310,208 | 15,070,384 |
| `/10/OPT` | 224 B | 224 B |
| PE class | PE32 GUI i386, 11 sections, Delphi 29.0 | same |
| CAB entropy | 8.0000 | 8.0000 |

Methods: custom PE/resource parse, import scan, entropy/block scan, `.text`
diff. The outer EXE is a Delphi `CabExecutorEx.exe`; imports are
`WinVerifyTrust`/`CryptQueryObject`/`CryptMsg*` plus process/temp APIs, with
no `CryptDecrypt`/`BCrypt*` and no AES/SHA tables. The CAB has no
`MSCF`/`PK`/`_FVH`/`DSDT`/`SSDT`/valid `MZ` header. `.text` differs by
72,509/2,317,312 bytes (3.129%), max run 307 bytes; `.rsrc` growth is almost
entirely the CAB (+5,760,176). Result: **the updater is not a firmware image
and cannot be statically decrypted with the available material** (L1/L2).
Official release notes contain no GPIO/GPE/ACPI/SCI text. 8.90 fix status is
**unknown**; do not claim it fixes or does not fix E4.

### 8.2 EDK2 path reconstruction

The target values match an EDK2 `GPIO_INIT_CONFIG` entry using
`GpioIntSci`:
`PADCFG0=0x00080102` equals `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)`
DW0 plus the RO `RXSTATE=1`; `HOSTSW_OWN.bit4=0` matches
`GpioHostOwnAcpi`; `PAD_OWN=0` passes `GpioIsPadHostOwned()`.
`GpioSetPadConfig()` writes `PADCFG0/1`, `HOSTSW_OWN`, and then
`GPI_GPE_EN` from the same `InterruptConfig`; `GpioIntSci` (0x9) sets both
SCI route and GEN. `GpioIntApic` (0x11) would set APIC route and leave GEN=0,
so the observed SCI=1 + GEN=1 uniquely matches `GpioIntSci` in the standard
enum. Derived (L2). The actual component (BIOS/FSP/ME/SMM) is **inferred (L3)**.
`PADCFG1.INTSEL` is not written by that path; `0x30` is the RO default.

### 8.3 Full-table negative search

Searches of DSDT, SSDT-1..11, dynamic SSDT-12..19 for
`0x000E0004`/`0x090E0004`/`GPP_E_4`/`324` found no literal E4 descriptor.
`_L6F` has no E4 branch; no `_E6F`; no second 0x6F handler; no AML `GENX`
write. Dynamic SSDT-12..19 are CPU PM only (no `_L6F`/`_E6F`/`_PRW`/GPIO).
Observed (L1) for static tables. This does not exclude SMM/EC/firmware
direct MMIO (L3).

## 9. Board-net evidence and open questions

| Candidate | Support | Against | Status |
|---|---|---|---|
| Touchscreen detect (`TPNLDT-P3N`) | GPP_E is display/touch group; low-active detect would idle high; E4 is input/level/high | no continuity; no touch device in this DSDT | L3, strongest shape |
| Fingerprint FFC sideband | physical USB fingerprint present (`06CB:00D4` on HS07) | E4 is not its IRQ/reset/power; `FPNT` IRQ is `GFPI=GPP_E_3`, `GFPS=0`; E4 high contradicts low-active detect | L3 weak |
| Smart-card detect (`SCRMDL-P3N`) | X30L-J has smart-card connector/detect | no smart card in SMBIOS; no continuity | L3 |
| SATA DEVSLP residual / strap / NC | default NF1 name; no SATA controller in macOS PCI list | native DEVSLP0 is an output; E4 is input/SCI; name is not a net | L3 name-only |
| Trackpad/TrackPoint/BT/WWAN/SD/EC | those paths exist | their GNVS/ACPI descriptors point to B20/E17/E6/B4/C9/C23/F4/0x6E, not E4 | L4 for named paths |

No public schematic/boardview names E4. `A010D/0001` is a shared DMI string,
not a proven PCB revision. `board_signal_identified=false` in the sibling
project too. All remaining candidates predict the same observable “E4 high”,
so more sampling/register reads cannot break the equivalence class. To close:
boardview/continuity, fingerprint FFC pinout, same-SKU presence/absence
comparison, or a board-level net name. These are hardware/teardown actions,
not read-only software.

Open questions:

1. What is the physical net of GPP_E_4, and is it active-high or idle-high low-active?
2. Does E16 ever take an edge? What is its board net and AML/SMM/EC consumer?
3. Is `GPI_GPE_EN.bit4` writable on this 8.60 unit (SMM trap, RW1C, lock)?
4. Does S0ix/S3 firmware rewrite GEN after the `_INI` write?
5. Is the 5.499 s pause M2 (reference drop) or M1 (dispatch stall)? Same-boot flags are missing.
6. Does `GPIO_CFG.DW2` (PMC `0x1920`) match `MISCCFG.DW2=4`? Cross-boot `GEI2=5` is not a same-boot contradiction.
7. Does 8.90 change `_L6F/AL6F`, GNVS, or pad/GEN? No 8.90 ACPI/SPI dump.
8. Does macOS ACPICA run `_INI` before `AcpiUpdateAllGpes` and preserve bit16 on resume? L3.
9. What is C’s cost for TB4/Wi-Fi/WWAN wake and sleep power? Not proven zero.

## 10. Publication boundary — what is safe

**Safe as analysis/excerpt:** the named methods and field rows in the table
below; hashes; derived register/GNVS tables; negative search results; the
call-chain diagrams. These are excerpts, not complete tables.

| Excerpt | File:lines | Why safe |
|---|---|---|
| `_L6F` | `DSDT.dsl:28728-28769` | one method; no identifiers |
| `GGPE` | `DSDT.dsl:10431-10464` | one method; already in public `evidence/acpi/DSDT-EXCERPTS.md` |
| `SHPO` | `DSDT.dsl:10705-10730` | one method |
| `CAGS` | `DSDT.dsl:10791-10818` | one method |
| `ISME` | `DSDT.dsl:10820-10848` | one method |
| `GGRP/GNMB/GADR/GNUM` | `DSDT.dsl:10377-10429` | four small helpers |
| `AL6F` | `SSDT5.dsl:2905-2946` | one method; already public excerpt |
| `P0L6..P3L6` | `SSDT2.dsl:1517-1558` | four small methods |
| `PPRW` RP08 | `DSDT.dsl:8524-8542` | one conditional method |
| `_PRW` RP08 | `DSDT.dsl:15967-15975` | one method |
| `GPRW` | `DSDT.dsl:25749-25767` | one method |
| `GPCL[14]` row | `DSDT.dsl:10097-10106` | one 7-value package |
| `GPI0._CRS` LP branch | `DSDT.dsl:22258-22291` | resource template; no serial |
| `EC` device | `DSDT.dsl:93284-93320` | `_HID/_CRS/_GPE`; no serial |
| GNVS GPIO fields | `DSDT.dsl:1054-1061` + 2025-2055 | field names/offsets, not full map |
| PNVA subset | `DSDT.dsl:9462-9464`, 9520-9526 | base + `LPCB/GEI/GED` only |
| SANV subset | `DSDT.dsl:459-461`, 517-519, 640 | base + `HGMD/SGGP/CPRT` only |
| FACP GPE0 | live `FACP-1.dsl:39-45,147-152` | GPE0 block address/length |

**Do not publish:** whole `DSDT.dsl`, `SSDT2.dsl`, `SSDT5.dsl`; any AML
binary; full `GPCL`/`GPCH` packages; full GNVS/PNVA/SANV field maps; BIOS
EXE/CAB/OPT; raw E3b/E3b-3 dumps (may contain serials/UUIDs/MACs/disk
labels); EFI/config.plist; third-party EFI/kexts. See `candidates.txt`.

## 11. Overclaims to avoid

| Overclaim | Correct statement | Basis |
|---|---|---|
| “E4 is SATA_DEVSLP_0” | `SATA_DEVSLP_0` is Intel native mux NF1, an **output**; E4 is GPIO input/SCI; board net unknown | Intel Vol1 p.159; C audit §3.2 |
| “E16 is ISH_GP_7” | `ISH_GP_7` is a mux label; `PAD_OWN=0`, `PMODE=0`, ISH is not owner | C audit §3.2 |
| “`PAD_OWN=0` means ACPI-owned” | `PAD_OWN=0` is host domain; ACPI ownership is `HOSTSW_OWN.bit4=0` | F2; C audit §2.5 |
| “`PADCFGLOCK` does not lock GEN” | Intel says it does; local bit4=0 means not locked, but writability is unproven | Intel Vol2 p.1110; C audit §2.6 |
| “`SGWP` writes PMODE” | `SPMV` writes `PADCFG0[12:10]` PMODE; `SGWP` writes `PADCFG1[13:10]` (TERM) at pad+0x04; earlier docs conflated them | DSDT 10669-10688, 10769-10789; Intel Vol2 p.1103-1104 |
| “`PADCFG1=0x30` is a pull” | It is `INTSEL=48` + `TERM=0`, RO default | C audit §2.2 |
| “`STS=1` proves the pad is currently high” | STS is sticky RW1C; only `RXSTATE`/live RX is evidence, and 20 Hz samples are not DC | ERRATA E-1; C audit §3.3 |
| “352/s is the hardware frequency” | It is the OS/ACPICA dispatch rate | Phase 5 §4; `04-INTERRUPT-MECHANISM.md` |
| “`GGPE=0x6F` proves E4 routing” | 0x6F is a fallback for any non-direct group; hardware tier-2 proof is separate | C audit §4.4 |
| “0x6F is the EC/PCIe bit” | 0x6E is EC; 0x6F is tier-2 GPIO master | F3 §6.4; B-gpe §2.2 |
| “`#20` is dead code” | It is dead only for the four renamed `_PRW`; other `PPRW` consumers still call `GGPE` | ERRATA E-4 |
| “C fixes the source” | C removes dispatch; it does not clear E4 GEN or fix the pad | `OVERVIEW.md`; `LAYER2-LAYER3.md` |
| “`GPDI=g14p4`” | `GPDI=GPP_B_20`; corrected | ERRATA E-2; F2 §4.2 |
| “`GEI2=5` is GPP_S” | `GPCL[5]=0x006C0000` 17 pads; LP GPP_S is `GPCL[6]=0x006D0000` 8 pads | C audit §4.3(d) |
| “MISCCFG DW2=4 vs GEI2=5 is a routing bug” | Cross-boot, different numbering; PMC `GPIO_CFG.DW2` unread; E4 unaffected | Phase 5 Q3 |
| “E16 is safe because STS=0” | STS=0 is a single sweep; one edge latches; no AML clear path | Phase 5 Q4 |
| “E4 is the fingerprint IRQ/reset/power” | Fingerprint is USB WBDI `06CB:00D4`; `FPNT` is a separate SPI path; E4 is not its resource | Phase 4 §2; F2 §4.4 |
| “BIOS 8.90 fixes/does not fix 0x6F” | Unknown; no 8.90 ACPI/SPI image | E3 §6.2 |
| “`GEN0` is OEM” | It is a proposed SSDT helper; old `GEN0(PSW2)` is obsolete/no-op for E4 | `03-ACPI-CALL-CHAIN.md`; G2 §4.8 |
| “C costs nothing” | TB4/Wi-Fi/WWAN wake and sleep power are untested | Phase 4 bottom line |

## 12. Evidence status summary

| Claim | Level |
|---|---|
| E4/E16 register values and addresses | observed (L1), single boot/sweep |
| `_L6F`/`AL6F` do not serve E4 | observed (L1) static AML |
| `GGPE` fallback / 2-tier 0x6F | derived (L2) from AML + Intel + EDK2 |
| RP08 `_PRW`/`PPRW` enabler path | derived (L2); local ACPICA attribution L3 |
| E16 armed orphan / future storm | observed values (L1); mechanism L2; future L3 |
| EC 0x6E separate / raw handler | observed AML (L1); Linux mechanism L2 |
| 5.499 s pause = state B | observed (L1); M2/M1 attribution L3 |
| GEN write semantics / S0ix rewrite | inferred (L3), not tested |
| Board net of E4/E16 | inferred (L3), unknown |
| BIOS 8.90 effect | unknown (L3) |
| Phase 8 Layer 1 execution / Layer 2a no-storm | L1 execution observed; L2a consistency only; efficacy **not proven** (PCH `EN7` not read) |
