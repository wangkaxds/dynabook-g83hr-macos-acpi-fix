# dynabook-g83hr-macos-acpi-fix

**macOS/OpenCore adaptation and hardware research for the ACPI GPE 0x6F
interrupt storm on Dynabook G83/HR.**

> ## Status: EXPERIMENTAL — single-unit hardware validation
>
> - The Layer 1 SSDT was executed on the maintainer's G83/HR on 2026-11-28:
>   `E4RS=0x00` (bit4 cleared, full-dword readback matched), no storm, and a
>   30 s clamshell resume passed.
> - A minimal Layer 2a test (OEM `_L6F` restored, E4 still masked) also ran:
>   no 0x6F storm at boot or after a 67 s resume.
> - This is **one unit, short-window** evidence.
> - **GPE 0x6F enable state is not independently confirmed**: no PCH
>   `GPE0_EN`/`GPE0_STS` read was performed; "no storm" is inferred from
>   `GpeLastDispatched`, `acpi-wake-gpe`, and counter rates.
> - **E16 is uncharacterised** (`GEN16=1`, `STS16=0` is prior Linux data);
>   do not mask it.
> - **Long-term sleep stability is not verified**: one 30 s (Layer 1) and one
>   67 s (Layer 2a) clamshell resume, plus a 10-minute sample.
> - The `_STA` oracle is cached; live `GPI_GPE_EN` persistence is not proven.
> - The test unit is frozen on Layer 2a; daily observation only, no further
>   configuration changes.
> - **Do not install this on another unit.** The conservative baseline remains
>   **C**, documented in
>   [`docs/installation/C-BASELINE.md`](docs/installation/C-BASELINE.md).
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

Same Tiger Lake-LP topology and the same **E4 STS/GEN and PADCFG0
identity-mask** values; different firmware (8.60 vs 8.90), DSDT OEM revision
(`0x20230620` vs `0x20240103`), OS (macOS vs Linux) and event rate. HS
`PADCFG1`/`HOSTSW_OWN`/`PAD_OWN`/lock values are not published; E16 is
uncharacterised. Similar values are not proof of identical behaviour. Full table: [`docs/compatibility/HR-VS-HS.md`](docs/compatibility/HR-VS-HS.md).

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

## 9. Current implementation (Layer 1 + oracle)

`src/acpi/SSDT-G83HR-E4INI.dsl` → `build/SSDT-G83HR-E4INI.aml` (1071 bytes):

- `E4MK._INI` runs only under `_OSI("Darwin")`;
- `E4G0(0x000E0004)` guards `LPCB`, `PADBAR`, `PADCFG0`, `PADCFGLOCK`, `GEN`;
- one 32-bit RMW: `GPI_GPE_EN &= ~0x10`, preserving bit 16 (E16);
- readback verifies the full dword equals `original & 0xFFFFFFEF` **against the pre-read snapshot** (bit4 cleared; bit16 and other bits unchanged in that snapshot; a concurrent writer can be overwritten and still return `0x00`);
- `E4RS` returns a result code (`0x00` success, `0x02–0x12` failures);
- `E4R0..E4R4` publish each `E4RS` bit as `_STA` 0x0F/0x0B (all 0x0B = 0x00);
- no `_L6F`, no `_PRW`, no `_WAK`, no `_PTS`, no PCH `GPE0_EN` write, no E16 mask;
- no path in the AML writes bit4=1; that is a property of the store value, not proof the store was accepted. Rollback is "remove the SSDT and reboot".

Executed on the test unit: `E4RS=0x00`, `GpeLastDispatched=110`, no storm,
30 s resume passed. See [`evidence/phase8/`](evidence/phase8/).

Details: [`docs/architecture/LAYER1.md`](docs/architecture/LAYER1.md).

## 10. Tests and single-unit execution

Offline:

| Test | Result |
|---|---|
| `iasl` 20260930 compile | 0 errors, 0 warnings, 6 remarks |
| AML header/length/checksum/OEM ID | pass |
| Forbidden names (`_L6F`, `_PRW`, `_WAK`, `_PTS`, `XPRW`) | none |
| Forbidden PCH GPE0 constants (`0x187D`, `0x186D`, …) | none |
| Guard/RMW static checks | 41/41 |
| Logic simulation (25 cases, incl. E16 preservation, lock, readback failure, other-bit/readback stop) | 25/25 |

Hardware (maintainer's unit, 2026-11-28):

| Test | Result |
|---|---|
| Zero-write `_STA` oracle probe | `P8B0..4` 15/11/15/11/15; `P8C0/1` 9/10 |
| Layer 1 `_INI` + write | `E4RS=0x00`; readback matched |
| Layer 1 boot | `GpeLastDispatched=110`; ~24 GPE/s; no storm |
| Layer 1 30 s resume | passed; counters normal |
| Layer 2a (OEM `_L6F`) boot + 67 s resume | no storm; 0×0x6F wake GPEs |
| Layer 2a 10-minute sample (386 points) | 110 only; ~21.3 GPE/s; max 1-sample delta 45 |

The offline checks do not prove execution; the hardware rows are single-unit,
short-window observations. See `build/static-check.json`,
`build/logic-sim.json`, and [`evidence/phase8/`](evidence/phase8/).

## 11. Not yet validated

- Long-term stability, and `GPI_GPE_EN.bit4` persistence after resume (the
  oracle is cached at enumeration, not a live read).
- E16 future behaviour (edge, sticky `STS16`, `GEN16=1`); still uncharacterised.
- `_L6F`/`AL6F` behaviour for every possible 0x6F source.
- The board-level net of GPP_E_4/E16.
- Another G83/HR unit (BIOS 8.60 or different) — no result is transferable
  without a new authorization and recovery drill.

## 12. Current deployable baseline C

OpenCore patches: RP03/04/05/08 `_PRW→XPRW`, `GGPE 0x6F→0x69`, `_L6F→XL6F`
(no handler), `-s0ixecwake`; config SHA256
`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`.
C removes 0x6F dispatch; it does not fix the pad. Its cost is not proven zero
(RP03/04/05/08 wake, TB4 hotplug, Wi-Fi/WWAN wake, sleep power untested).

The maintainer's test unit currently runs **Layer 2a** (Layer 1 + OEM `_L6F`
restored) and is **frozen** for daily observation. The repo does not ship that
EFI/config; see
[`docs/architecture/LAYER2-LAYER3.md`](docs/architecture/LAYER2-LAYER3.md) and
[`docs/recovery/ROLLBACK.md`](docs/recovery/ROLLBACK.md).

## 13. Known issues and safety limits

- **No general recovery medium is shipped.** The maintainer's phone C was
  **user-confirmed booted** (F12) on that unit; the OS cannot independently
  distinguish it from the internal ESP because both use config `469ccc87…`,
  and the phone file set is not byte-identical. Sleep was not tested. The repo
  does not provide a bootable C USB. See
  [`docs/recovery/RECOVERY-MEDIA-GAP.md`](docs/recovery/RECOVERY-MEDIA-GAP.md).
- The 5.499 s pause (PCH `EN7=0`) means "storm count = 0" is not proof of a mask;
  a causal test must log PCH `EN7` and `gpe6F` flags.
- `PADCFGLOCK.bit4=0` means GEN is not locked by that mechanism; it does **not**
  prove GEN is writable.
- E16 (`GEN16=1`, `STS16=0`, edge, sticky) is an armed orphan. `STS=0` is not
  safety. Do not mask it.
- The 2026-11-28 results are one unit and short-window; the candidate is not a
  general validated fix. Do not distribute it as one.

## 14. Research navigation

- [`docs/INDEX.md`](docs/INDEX.md) — goal-based navigation map.
- [`research/`](research/) — Phase 1–9 reports, architecture, compatibility,
  THUNDER, raw agents, prompts, history, failed ASL, errata, freeze record.
- [`research/SUMMARY.en.md`](research/SUMMARY.en.md) — English reading guide to
  the Chinese-language research archive.
- [`experiments/`](experiments/) — E2/E3, E3b, E3b-2, E3b-3 data and plans,
  plus the Phase 8 zero-write probe.
- [`evidence/`](evidence/) — selected raw CSVs/JSON, macOS/GPIO captures,
  timelines, and Phase 8 results.
- [`data/`](data/) — derived Linux GPE snapshot/samples/timelines.
- [`tools/`](tools/) — research tools with safety classes and audit status.
- [`exchange/`](exchange/) — Chinese sibling-model exchange pack.
- [`audits/`](audits/) — independent red-team and publication audits.
- [`agents/`](agents/) — independent agent reports.
- [`errata/`](errata/) — VOID / NOT EXECUTED / corrected claims.
- [`PUBLICATION-MANIFEST.md`](PUBLICATION-MANIFEST.md) — what is published and
  what is not, with reasons.

Start with [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md),
then [`RESUME-HERE.md`](RESUME-HERE.md). Phase 9 added raw data/tools and an
exchange pack; it did **not** add a new hardware validation.

## 15. Build

Requirements: `iasl` (ACPICA 20260930), Python 3.9+.

```bash
./scripts/build.sh
```

Outputs: `build/SSDT-G83HR-E4INI.aml`, `build/disasm.dsl`,
`build/static-check.json`, `build/logic-sim.json`, `build/SHA256SUMS`.

## 16. Validation status and rollback

A single-unit test was performed on the maintainer's G83/HR on 2026-11-28
(Layer 1 and Layer 2a). See [`evidence/phase8/`](evidence/phase8/). It does
**not** authorize another unit.

Another unit still needs:

1. a bootable, hash-verified C-equivalent USB/SD (two media) and a drill;
2. a separate written authorization for loading an SSDT;
3. a readback path for `E4RS` (the `_STA` oracle is one option);
4. a same-boot baseline, PCH `EN7` logging, and a pause detector;
5. a rollback plan and a stop condition.

See [`docs/recovery/ROLLBACK.md`](docs/recovery/ROLLBACK.md) and
[`docs/architecture/LAYER2-LAYER3.md`](docs/architecture/LAYER2-LAYER3.md).
**Do not install the candidate on another unit before all five exist.**

## 17. Contributing

Redacted hardware reports, independent reviews, negative results and
documentation fixes are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and
[`SECURITY.md`](SECURITY.md) first. Never commit serials, UUIDs, keys, tokens,
full EFI/config, or BIOS binaries.

## License

Code: MIT (`LICENSE`). Original documents: CC BY 4.0 (`LICENSE-DOCS.md`).
Third-party material keeps its own license; see `NOTICE.md`.
