# G83/HR ↔ G83/HS compatibility

This is a register-level comparison, not a claim that the two machines are the
same product. The sibling data comes from the public
`soimy/dynabook-g83hs-acpi-fix` repository (commit `60c2af9…`, Linux/BIOS 8.90)
and is at most L2 (public, self-reported, raw files readable). The local data is
L1 (read from this unit's files/registers).

## Identity and firmware

| Item | G83/HR (this unit) | G83/HS (sibling) | Transfer? |
|---|---|---|---|
| Product | dynabook G83/HR | dynabook G83/HS | ✘ different model |
| Type 1 Version | `A6G9HREAD521` | not published | ✘ |
| Type 1 SKU | `PCR10N` | not published | ✘ |
| Board DMI | `A010D/0001`, A0 | `A010D/0001` | △ shared string, not proven same PCB revision/population |
| BIOS / EC | 8.60 (2023-07-19) / 5.20 | 8.90 / ~5.30 (inferred) | ✘ different ACPI/firmware |
| DSDT OEM revision | `0x20230620` | `0x20240103` | ✘ different table |
| CPU | i7-1165G7 (TGL-U) | 11th-gen TGL-U (exact SKU not published) | △ same platform family |
| OS/kernel in sibling test | macOS 26.x / OpenCore 1.0.8 | Linux 7.2.15 | ✘ different OS |
| PCH GPIO controller | `INT34C5`, `LPCB=0xFD000000` | `INT34C5`, `LPCB=0xFD000000` | ✔ same controller window |

## Shared register facts (published on both, unless marked local-only)

| Item | Value | Notes |
|---|---|---|
| GPP_E group / pin | group 14 / pin 4 | ACPI `0x090E0004`; GPIO 324; Linux pin 230 |
| GPIO community | `LPCB + 0x6A0000` | `fd6a0000-fd6affff : INT34C5:00` |
| `PADCFG0` | `0x00080102` | raw local; HS publishes only the identity mask |
| `GPI_GPE_STS` | `0x00000014` | bit4=E4, bit2=status-only |
| `GPI_GPE_EN` | `0x00010010` | bit4=E4, bit16=E16 |
| `HOSTSW_OWN` | `0x00002080` | local only; HS not published |
| `PAD_OWN` | `0` | local only; HS not published |
| `GGPE(0x090E0004)` | `0x69` on C (`#20`), `0x6F` without `#20` | local C uses `#20`; HS raw reports 0x6F |
| `ISME` | `1` | both units |

## What does *not* transfer

- **Board-level net**: neither unit has named what GPP_E_4 is connected to.
  Both sibling and local reports say the board signal is unidentified. The same
  register value can come from different absent options/straps.
- **BIOS/ACPI tables**: 8.60 vs 8.90 and different DSDT revisions. The sibling
  installer explicitly rejects G83/HR, BIOS 8.60, and DSDT `0x20230620`.
- **macOS execution/S0ix**: the sibling fix is Linux/configfs/systemd; it
  restores GEN before sleep and reapplies on wake. It does not prove macOS
  `_INI` order, `_STA` caching, or S0ix behavior.
- **E16**: not characterised on either side in the published data.
- **Wake loss/shared 0x6F consumers**: not measured on the local unit; C's cost
  is not proven zero.

## Sibling fix vs this port

| Aspect | soimy G83/HS | this repo |
|---|---|---|
| Mechanism | clear `GPP_E_GPI_GPE_EN` bit4 | same target bit, Darwin-only `_INI` |
| Loader | configfs + systemd service | OpenCore SSDT Add |
| Sleep/wake | restore before sleep, reapply after wake | one-shot `_INI`; resume persistence not proven |
| OS | Linux | macOS/OpenCore |
| Guard | DMI/BIOS/DSDT identity + register guards | register identity + `_OSI("Darwin")` |
| Observability | Python readback + sysfs | `E4R0..E4R4` `_STA` oracle |
| Validation | G83/HS 8.90 Linux | G83/HR 8.60 macOS, single unit |

## Exchange topics for soimy

1. Byte-level DSDT/SSDT differences around `_L6F`, `AL6F`, `GGPE`, `GEN0`,
   `CAGS`, `ISME`, `_PRW` (analysis/hashes, not full tables).
2. Same-boot E4/E16 PADCFG0/1, STS/GEN, HOSTSW_OWN, PAD_OWN, MISCCFG, and
   PMC `GPIO_CFG.DWx` values.
3. A common register/board comparison table; identify the E4 net if either
   side has a boardview/FFC photo.
4. A cross-OS test matrix: Linux read-only, macOS read-only, then a controlled
   write with the same stop conditions.
5. How to observe GPE 0x6F enable state independently (PCH `GPE0_EN`/`GPE0_STS`
   or a kernel/kext reader), so “no storm” is not confused with “not enabled”.

See [`../exchange/soimy-20261128/`](../exchange/soimy-20261128/) for the
Chinese exchange pack.
