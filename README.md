# dynabook-g83hr-macos-acpi-fix

**macOS/OpenCore adaptation and hardware research for the ACPI GPE 0x6F
interrupt storm on Dynabook G83/HR.**

> ## Status: EXPERIMENTAL — NOT DEPLOYED
>
> - The candidate SSDT in this repository has **never run on hardware**.
> - **Do not install it.** There is no bootable, verified recovery medium yet.
> - The only deployable configuration on the research unit remains **baseline C**
>   (an OpenCore patch set), documented in
>   [`docs/installation/C-BASELINE.md`](docs/installation/C-BASELINE.md).
> - The precise-mask causal test on G83/HR has **not** been done.
> - This is a research repository, not an installer or a supported fix.

---

## 1. Background

A Dynabook G83/HR running macOS (Tahoe 26.x) with OpenCore showed `kernel_task`
near 100%, ~15 W idle package power and ~64 °C, caused by an ACPI GPE storm:
SCI ≈ 324–363/s, `GpeLastDispatched = 0x6F`. The storm survived reboots and did
not stop during sleep. Earlier display work (Sharp SHP1562 / WhateverXe) is a
separate issue and is not the subject of this repository.

## 2. Supported / researched hardware

| Item | Value |
|---|---|
| Model | dynabook G83/HR (`A6G9HREAD521`, SKU `PCR10N`) |
| Board | `A010D/0001`, Version A0 |
| CPU / GPU | Intel Core i7-1165G7 / Iris Xe 96EU |
| Firmware | BIOS **Version 8.60** (2023-07-19) |
| OS | macOS 26.7.3, OpenCore 1.0.8 |
| Reference sibling | dynabook G83/HS, BIOS 8.90, Linux |

Other G83/HR units may differ. Reports are welcome
([hardware template](.github/ISSUE_TEMPLATE/hardware_report.yml)).

## 3. Symptoms

- `kernel_task` ~96–100%, high fan, ~15 W / 64 °C at idle.
- `/sys/firmware/acpi/interrupts/gpe6F` grows ~350–363/s (Linux).
- `ACPI Statistics`: SCI +1,618 in 5 s, `GpeLastDispatched = 111` (0x6F).
- Sleep does not stop it; reboot reproduces it.

## 4. Mechanism

```text
GPP_E_4 (GPIO324, level, SCI, RX=1)
  -> GPI_GPE_STS.bit4 = 1 (sticky)
  -> GPI_GPE_EN.bit4 = 1
  -> GPIO 2-tier OR
  -> PCH GPE0 0x6F (STS 0x186D bit7 / EN 0x187D bit7)
  -> SCI -> _L6F -> AL6F (no E4 path)
  -> ACPICA clears PCH STS, re-enables
  -> GPIO OR still 1 -> repeat (~360/s)
```

The ~360/s is the **OS/ACPICA dispatch rate**, not the physical signal
frequency. On Linux the same machine measured 360.8/s; the G83/HS sibling
reports ~129–131/s, which is another dispatch-rate difference.

## 5. E4 / E16 register state

| | E4 (GPP_E_4) | E16 (GPP_E_16) |
|---|---|---|
| GPIO / pin | 324 / 230 | 336 / 242 |
| Native mux name | `SATA_DEVSLP_0` | `ISH_GP_7` |
| `PADCFG0` | `0x00080102` | `0x02080100` |
| `PADCFG1` | `0x00000030` | `0x0000003C` |
| Trigger | level | **edge** |
| Route | SCI | SCI |
| `GPI_GPE_STS` | bit4=1 | bit16=**0** |
| `GPI_GPE_EN` | bit4=1 | bit16=**1** |
| `HOSTSW_OWN` | bit4=0 | bit16=0 |
| `PADCFGLOCK` | bit4=0 | bit16=0 |

The native names are Intel multiplexing names, **not** proven board nets. The
board-level signal of E4 remains unknown (L3).

## 6. G83/HR vs G83/HS

Same Tiger Lake-LP topology and the same E4/E16 register values; different
firmware (8.60 vs 8.90), DSDT OEM revision (`0x20230620` vs `0x20240103`), OS
(macOS vs Linux) and event rate. Similar values are not proof of identical
behaviour. Full table: [`docs/compatibility/HR-VS-HS.md`](docs/compatibility/HR-VS-HS.md).

## 7. Upstream and attribution

This work adapts the approach of **soimy/dynabook-g83hs-acpi-fix**
(MIT, © 2026 Shen Yiming), commit
`60c2af9909e46d0d44caf79f14fbec770bb59c2f`:

- https://github.com/soimy/dynabook-g83hs-acpi-fix

The upstream demonstrates on G83/HS (BIOS 8.90, Linux) that clearing
`GPI_GPE_EN` bit 4 for GPP_E_4 stops the 0x6F storm. We reuse the register
layout, the identity mask and the "clear bit4 only, read back" method; the
macOS/OpenCore implementation, guards, tests and research archive are
independent. See [`UPSTREAM.md`](UPSTREAM.md) and [`NOTICE.md`](NOTICE.md).

## 8. Porting principle

- Prefer the upstream-proven route over a new mechanism.
- Replace Linux-only pieces (configfs, systemd, `/dev/kmsg`, DMI guard) with
  OpenCore/Darwin equivalents.
- Do **not** copy the upstream `GGPE(...) == 0x6F` guard: on this machine the
  deployable C baseline includes patch `#20`, so `GGPE(0x000E0004)` returns **0x69**.
  Use hardware identity guards instead.
- Keep Layer 1 minimal: no `_L6F`, no PCH `GPE0_EN` write, no E16 mask.

## 9. Current implementation (Layer 1)

`src/acpi/SSDT-G83HR-E4INI.dsl` → `build/SSDT-G83HR-E4INI.aml` (674 bytes):

- `E4MK._INI` runs only under `_OSI("Darwin")`;
- `E4G0(0x000E0004)` guards `LPCB`, `PADBAR`, `PADCFG0`, `PADCFGLOCK`, `GEN`;
- one 32-bit RMW: `GPI_GPE_EN &= ~0x10`, preserving bit 16 (E16);
- readback verifies the full dword equals `original & 0xFFFFFFEF` (bit4 cleared, bit16 and all other bits unchanged);
- `E4RS` returns a result code (`0x00` success, `0x02–0x0E` failures);
- no `_L6F`, no `_PRW`, no `_WAK`, no `_PTS`, no PCH `GPE0_EN` write, no E16 mask;
- no path writes bit4=1; rollback is "remove the SSDT and reboot".

Details: [`docs/architecture/LAYER1.md`](docs/architecture/LAYER1.md).

## 10. Offline tests passed

| Test | Result |
|---|---|
| `iasl` 20260930 compile | 0 errors, 0 warnings, 6 remarks |
| AML header/length/checksum/OEM ID | pass |
| Forbidden names (`_L6F`, `_PRW`, `_WAK`, `_PTS`, `XPRW`) | none |
| Forbidden PCH GPE0 constants (`0x187D`, `0x186D`, …) | none |
| Guard/RMW static checks | 39/39 |
| Logic simulation (19 cases, incl. E16 preservation, lock, readback failure, other-bit/readback restore) | 19/19 |

**These are offline checks.** They do not prove macOS execution, hardware
writability, or efficacy. See `build/static-check.json`, `build/logic-sim.json`.

## 11. Not yet validated

- macOS `_INI` reachability and order relative to GPE enable.
- `GPI_GPE_EN` write semantics on BIOS 8.60 (SMM/trap/partial write).
- E16 future behaviour.
- S0ix/S3 resume rewrite of `GPI_GPE_EN`.
- That the mask stops the storm (C already suppresses 0x6F, so Layer 1 cannot
  prove efficacy; Layer 2 is required).
- The board-level net of GPP_E_4/E16.

## 12. Current deployable baseline C

OpenCore patches `#16–#19` (`_PRW→XPRW`), `#20` (`GGPE 0x6F→0x69`), `#21`
(`_L6F→XL6F`, no handler), `-s0ixecwake`; config SHA256
`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`.
C removes 0x6F dispatch; it does not fix the pad. Its cost is not proven zero
(RP03/04/05/08 wake, TB4 hotplug, Wi-Fi/WWAN wake, sleep power untested).

## 13. Known issues and safety limits

- **No bootable C-equivalent recovery medium.** See
  [`docs/recovery/RECOVERY-MEDIA-GAP.md`](docs/recovery/RECOVERY-MEDIA-GAP.md).
- The 5.499 s pause (PCH `EN7=0`) means "storm count = 0" is not proof of a mask;
  a causal test must log PCH `EN7` and `gpe6F` flags.
- `PADCFGLOCK.bit4=0` means GEN is not locked by that mechanism; it does **not**
  prove GEN is writable.
- E16 (`GEN16=1`, `STS16=0`, edge, sticky) is an armed orphan. `STS=0` is not
  safety. Do not mask it.
- The candidate is not a validated fix; do not distribute it as one.

## 14. Research navigation

- [`research/`](research/) — Phase 1–6 reports, architecture, compatibility,
  errata, freeze record (redacted for publication).
- [`research/SUMMARY.en.md`](research/SUMMARY.en.md) — English reading guide to
  the Chinese-language research archive.
- [`experiments/`](experiments/) — E2/E3, E3b, E3b-2, E3b-3 data and plans.
- [`evidence/`](evidence/) — selected raw CSVs/JSON and timelines.
- [`audits/`](audits/) — independent red-team and publication audits.
- [`agents/`](agents/) — independent agent reports.
- [`errata/`](errata/) — VOID / NOT EXECUTED / corrected claims.
- [`PUBLICATION-MANIFEST.md`](PUBLICATION-MANIFEST.md) — what is published and
  what is not, with reasons.

Start with [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md),
then [`RESUME-HERE.md`](RESUME-HERE.md).

## 15. Build

Requirements: `iasl` (ACPICA 20260930), Python 3.9+.

```bash
./scripts/build.sh
```

Outputs: `build/SSDT-G83HR-E4INI.aml`, `build/disasm.dsl`,
`build/static-check.json`, `build/logic-sim.json`, `build/SHA256SUMS`.

## 16. Future validation and rollback

No real test is authorized by this repository. A future test needs:

1. a bootable, hash-verified C-equivalent USB (two media) and a drill;
2. a separate written authorization for loading an SSDT;
3. a readback path for `E4RS`;
4. a same-boot baseline, PCH `EN7` logging, and a pause detector;
5. a rollback plan and a stop condition.

See [`docs/recovery/ROLLBACK.md`](docs/recovery/ROLLBACK.md) and
[`docs/architecture/LAYER2-LAYER3.md`](docs/architecture/LAYER2-LAYER3.md).
**Do not install the candidate before all five exist.**

## 17. Contributing

Redacted hardware reports, independent reviews, negative results and
documentation fixes are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and
[`SECURITY.md`](SECURITY.md) first. Never commit serials, UUIDs, keys, tokens,
full EFI/config, or BIOS binaries.

## License

Code: MIT (`LICENSE`). Original documents: CC BY 4.0 (`LICENSE-DOCS.md`).
Third-party material keeps its own license; see `NOTICE.md`.
