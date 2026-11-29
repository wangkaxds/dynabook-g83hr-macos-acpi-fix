# G83/HR vs G83/HS compatibility

The two machines share the same Tiger Lake-LP GPIO topology and the same
register values at the E4/E16 pads, but they differ in firmware and OS. Similar
values are **not** proof of identical behaviour.

| Item | G83/HR (this unit) | G83/HS (upstream) | Level |
|---|---|---|---|
| Product | dynabook G83/HR, `A6G9HREAD521`, SKU `PCR10N` | dynabook G83/HS | L1 / L2 |
| Board | `A010D/0001`, A0 | `A010D/0001` | L1 / L2 |
| BIOS | **Version 8.60**, 2023-07-19 | **Version 8.90** | L1 / L2 |
| EC firmware | **5.20** (SMBIOS Type 0 raw bytes; the E3b probe could not read it) | 5.30 (upstream) | L1 / L2 |
| DSDT OEM rev | `0x20230620` | `0x20240103` | L1 / L2 |
| DSDT SHA256 | `b97a49fa…b44c` | not published | L1 / L3 |
| OS | macOS 26.7.3 / OpenCore 1.0.8 | Linux 7.2.15 / Omarchy | L1 / L2 |
| GPIO community | `LPCB + 0x6A0000`, `PADBAR=0x700` | same | L1 / L2 |
| E4 pad | GPP_E_4, pin 4, GPIO324 | same | L1 / L2 |
| E4 PADCFG0 | `0x00080102` | `0x00080102` (guard mask) | L1 / L2 |
| E4 PADCFG1 | `0x00000030` | not published | L1 / L3 |
| E4 HOSTSW/PAD_OWN | `0x2080` / `0` | not published | L1 / L3 |
| E4 locks | `PADCFGLOCK.bit4=0`, `PADCFGLOCKTX.bit4=1` | not published | L1 / L3 |
| STS / GEN | `0x14` / `0x10010` | `0x14` / `0x10010` | L1 / L2 |
| E16 | `0x02080100`, edge, GEN16=1, STS16=0 | bit16=1, uncharacterised | L1 / L3 |
| Shared GPE | 0x6F | 0x6F | L1 / L2 |
| `GGPE` fallback | **0x69 on C** (`#20`), 0x6F without `#20` | 0x6F | L1 / L2 |
| `_L6F` | exists; no E4 path | author reports the same gap | L1 / L2 |
| Sleep | S0ix / S0ixStandby | s2idle | L1 / L2 |
| Event rate | ~350–363/s (macOS), 360.8/s (Linux) | ~129–131/s | L1 / L2 |
| Causal mask test | **L2a single-unit attempt (2026-11-28); no independent replication; PCH EN7 not read** | author reports success | L3 / L2 (self-report) |

## What may be inherited

- The register layout and bit position (L1 + Intel Vol2).
- The identity mask `PADCFG0 & 0x06BE3F00 == 0x00080100` (L1 local + L2 upstream).
- The 2-tier 0x6F aggregation (L2 mechanism).
- The "clear bit4 only, read back" method (L2 upstream, L3 local).

## What may not be inherited

- BIOS behaviour, DSDT details, `_PRW`/`GGPE`/`#20` behaviour.
- E16 safety.
- macOS `_INI` order and MMIO access.
- GEN write semantics, S0ix resume rewrite.
- The board-level net of E4 or E16.
- That the upstream success reproduces on this unit.

## Local guard alternative

The upstream Python guard checks DMI strings. AML cannot read DMI. This project
uses ACPI-visible hardware identity instead:

`LPCB == 0xFD000000` → `PADBAR & 0xFFFF == 0x700` →
`PADCFG0 & 0x06BE3F00 == 0x00080100` → `PADCFGLOCK.bit4 == 0` →
`GEN` sane → `GEN.bit4 == 1`.

A userspace checklist (model/BIOS/DSDT SHA256) can be added later, but it is
not a substitute for the in-AML guards.
