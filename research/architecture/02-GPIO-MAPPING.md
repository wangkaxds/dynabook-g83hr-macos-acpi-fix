# 02 — GPIO Mapping (final synthesis; A/G/F cross-checked)

> Sources: Agent A (`agents/A-gpio-mapping.md`, SHA256 `00aacc02…`), Agent G (`agents/G-redteam.md`, SHA256 `8f36d7e2…`), local DSDT `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`, Linux 6.18 `pinctrl-tigerlake.c`.
> Status: mapping is independently cross-checked; **board-level net name and actual PMODE remain unknown**.

## 1. Same pad, different numbering systems

| Layer | Value | Meaning |
|---|---|---|
| ACPI/EDK2 `GpioPad` | `0x090E0004` | chipset `0x09`, group `0x0E`=14, pin 4 |
| ACPI group/pin (masked) | `0x000E0004` | value used by `GGRP`/`GNMB` (the `0x09` chipset byte is ignored) |
| GPCL package index | `14` | `GPCL[14]` |
| Intel GPIO community | `4` (PCR port `0x6A`) | base `LPCB + 0x6A0000` |
| Linux community array | `tgllp_communities[2]` | TGL-LP community 4 |
| Linux padgroup | `INTEL_GPP(3, 226, 250, 320)` | GPP_E |
| Linux pinctrl pin | **230** | `226 + 4` |
| GPIO number | **324** | `320 + 4` |
| Pad name | **GPP_E_4** | — |
| Native function 1 | `SATA_DEVSLP_0` | default NF1 name, not a board net |

Do not confuse ACPI group 14 with community 4 or Linux padgroup 3. They all point to the same pad.

## 2. `GPCL[14]` row and independent cross-checks

```asl
Package (0x07) {
    0x006A0000,   // community base offset (PCR port 0x6A)
    0x19,         // 25 pads
    0x0A70,       // PADCFG base
    0xBC,         // HOSTSW_OWN
    0x40,         // PAD_OWN
    0x014C,       // GPI_GPE_STS
    0x0140        // GPIO number base = 320
}
```

| Field | GPCL[14] | Independent source |
|---|---:|---|
| pad count | 25 | EDK2 `GPP_E_PAD_MAX=25`; Linux 226–250 |
| PADCFG | `0xA70` | EDK2 `GPP_E_PADCFG_OFFSET`; `0x700 + (24+25+6)*0x10` |
| HOSTSW_OWN | `0xBC` | EDK2; Linux `reg_num=3` → `0xB0+3*4` |
| PAD_OWN | `0x40` | EDK2; Linux `0x20+(3+4+1)*4` |
| GPE STS | `0x14C` | EDK2 `GPP_E_GPI_GPE_STS` |
| GPE EN | `0x16C` | `STS + 0x20`, same as DSDT `ISME` |

> Probe comment correction: `gpe_e3_probe.py` labels `[3]/[4]` as `gpi_sts/gpi_en`; DSDT shows `[3]=HOSTSW_OWN`, `[4]=PAD_OWN`. The GPE logic uses `[5]`, so the candidate is unaffected.

## 3. Address math

```
LPCB                         = 0xFD000000
GPCL[14] community           = 0x6A0000
GPP_E GPE STS (dword 0)      = 0xFD6A014C
GPP_E GPE EN  (dword 0)      = 0xFD6A016C
GPP_E_4 PADCFG_DW0           = 0xFD6A0AB0
target bit                   = 4
mask                         = 0x00000010
observed STS                 = 0x00000014  (bit2 + bit4)
observed GEN                 = 0x00010010  (bit4 + bit16)
```

`0xFD6A0000` is not in the PNP0C02 PCHRESV range `0xFD000000–0xFD68FFFF`, but it **is** in `\_SB.GPI0._CRS` (RBFL branch) as `Memory32Fixed(LPCB+0x6A0000, 0x10000)`. `GPI0._HID` returns `INT34C5` for `PCHS=2`, `PCHH=1`, `GPHD=0`. PNP0C02 is not the correct GPIO validator.

## 4. Why 0x6F

- `0x6F` is the Intel **2-tier master GPE** (`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER=0x6F`).
- Direct `(GEI,GED)` entries are `(2,0), (3,0), (5,0)`; GPP_E (group 14) is not among them.
- `GGPE()` therefore returns `0x6F` for this pad; the 2-tier GPIO GPE logic aggregates all non-direct pads under it.
- `_L6F` only handles `AL6F`'s four pads (`PSWP/WLWK/WWKP/PSW2`) and, when `CPRT=1`, `P0L6..P3L6`. `CPRT=0`; all four `AL6F` pads have `ISME=0`; no AML path writes group 14's STS.

## 5. GPP_E_4 mux and what is still unknown

| PMODE | Function | Direction |
|---:|---|---|
| 0 | GPIO (GPP_E_4) | PADCFG-defined |
| 1 | `SATA_DEVSLP0` (NF1) | output (definitional; actual mode unread) |
| 2–7 | not applicable | — |

- The laptop has no SATA controller in the macOS PCI list (`0:17.0` absent), so SATA is likely disabled; that does **not** prove the pad is unused.
- **Actual PMODE, input direction, RX state, RXEVCFG, RXINV, route-SCI, and edge-latch state were not read.**
- `SATA_DEVSLP_0` is only the default NF1 name. The board net could be a touchpad/fingerprint/Bluetooth IRQ or a strap.

## 6. TGL-H excluded

| Item | TGL-LP (this laptop) | TGL-H |
|---|---|---|
| `PCHS` | 2 (`PCHL`) | 1 (`PCHH`) |
| GPP_E group index | 14 | 10 |
| GPP_E pads / base | 25 / 320 | 13 / 288 |
| GPP_E community | `0x6A0000` | `0x6B0000` |
| `0x000E0004` would mean | GPP_E_4 / GPIO 324 | GPP_J_4 / GPIO 388 |

Four independent facts (`PCHS=2`, `INT34C5`, LPC `A082`, i7-1165G7) confirm TGL-LP.

## 7. Evidence status

| Claim | Level |
|---|---|
| GPCL[14]=GPP_E; GPIO 324=GPP_E_4; pin 230; ACPI 0x000E0004 | **L1/L2** |
| STS/GEN address and values | **L1** (E3 read; A/F/G cross-check) |
| 0x6F is a 2-tier master GPE; GPP_E not direct | **L1/L2** |
| `_L6F` does not clear GPP_E_4 | **L1/L2** |
| Board signal (SATA/touchpad/fingerprint/Bluetooth/strap) | **L3 — unknown** |
| Actual PMODE / level vs latch / GEN setter | **L3 — unknown** |
| TGL-H mapping | **L4 — excluded** |

## 8. What must be read next

1. GNVS `0x465..0x479` (`GFPS/GFPI/GBTK/GBTI/GPDI`) to see whether any equals `0x090E0004`.
2. PADCFG_DW0 at `0xFD6A0AB0` for PMODE/RXSTATE/RXEVCFG/RXINV/route-SCI.
3. Pin 230 (not 324) in `pinmux-pins`/`pinconf-pins`; GPIO line 324 in `gpioinfo`.
4. High-frequency read-only correlation of GPE0 STS/EN, GPIO STS/GEN, `PADCFG0.RXSTATE`, and `gpe6F`.

Do not install `GEN0` before these. Do not write any register; the current `SSDT-G83-GEN0.dsl` is still targeted at `PSW2` and is obsolete.
