# Register reference (G83/HR, BIOS 8.60)

All values below are from the frozen research archive (E3b-3 and local DSDT).
They are a **snapshot**, not a guarantee for another boot or unit.

## E4 — GPP_E_4

| Item | Value |
|---|---|
| ACPI pad | `0x000E0004` (group 14, pin 4) |
| GPIO / Linux pin | 324 / 230 |
| Native mux name | `SATA_DEVSLP_0` (**not** a board net) |
| `PADCFG0` | `0x00080102` |
| `PADCFG1` | `0x00000030` (`INTSEL=48`, RO default) |
| `PADCFG2` | `0` |
| `PMODE` | 0 (GPIO) |
| Direction | `TXDIS=1`, `RXDIS=0` (input) |
| Trigger / route | `RXEVCFG=level`, `RXINV=0`, `ROUTE_SCI=1`, `IOAPIC=0` |
| Pad state | `RXSTATE=1` (sampled high; not DC proof) |
| `HOSTSW_OWN` | bit4=0 (ACPI) |
| `PAD_OWN` | 0 (host domain) |
| `PADCFGLOCK` | bit4=0 (GEN not locked by this mechanism) |
| `PADCFGLOCKTX` | bit4=1 (TX state only) |
| `GPI_GPE_STS` | `0x14` (bit4=1; bit2 status-only) |
| `GPI_GPE_EN` | `0x10010` (bit4=1; bit16=E16) |

## E16 — GPP_E_16

| Item | Value |
|---|---|
| ACPI pad | `0x000E0010` (group 14, pin 16) |
| GPIO / Linux pin | 336 / 242 |
| Native mux name | `ISH_GP_7` (**not** a board net) |
| `PADCFG0` | `0x02080100` (edge, SCI, `RXSTATE=0`) |
| `PADCFG1` | `0x0000003C` (`INTSEL=60`, RO default) |
| `HOSTSW_OWN` | bit16=0 |
| `PADCFGLOCK` / `TX` | bit16=0 / 1 |
| `GPI_GPE_STS` | bit16=**0** |
| `GPI_GPE_EN` | bit16=**1** |

E16 is an **armed orphan**: edge + sticky `GPI_GPE_STS` + `GEN=1` + no AML
clear. `STS=0` only means "no edge yet this boot". Any RMW of `GPI_GPE_EN`
must preserve bit16 and verify it.

## Addresses

| Register | Address |
|---|---|
| GPIO community (GPP_E) | `LPCB + 0x006A0000`, `LPCB=0xFD000000` |
| `REVID` | `0xFD6A0000` |
| `PADBAR` | `0xFD6A000C` (=`0x700`) |
| `PADCFGLOCK` | `0xFD6A0098` |
| `PADCFGLOCKTX` | `0xFD6A009C` |
| `GPI_GPE_STS` | `0xFD6A014C` |
| `GPI_GPE_EN` | `0xFD6A016C` |
| E4 `PADCFG0/1/2` | `0xFD6A0AB0/4/8` |
| E16 `PADCFG0/1/2` | `0xFD6A0B70/4/8` |
| `MISCCFG` | `0xFD6A0010` (`GPE0_DW0/1/2=2/3/4`) |

## PCH GPE0

`FACP.GPE0_BLK=0x1860`, length `0x20`. GPE `0x6F` → byte offset `0x0D`, bit 7:

- STS `0x186D` (bit7 = 0x6F status)
- EN `0x187D` (bit7 = 0x6F enable)

The **Layer 1 candidate does not write these addresses.**

## Signals

- `_L6F` → `AL6F` handles `PSWP`, `WLWK`, `WWKP`, `PSW2` only.
- `GGPE(pad)` returns the mapped GPE for direct groups, else the fallback
  (`0x6F` OEM, `0x69` with patch `#20`). It is an AML convention, not the
  hardware route.
- The 5.499 s pause is PCH `EN7=0` while E4 stays high (channel gated, not
  source stop). Any causal test must record PCH `EN7` and `gpe6F` flags.
