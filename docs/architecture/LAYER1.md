# Layer 1 — E4 precise-mask candidate

**Status: EXPERIMENTAL — executed on the maintainer's G83/HR on 2026-11-28.
Single-unit result; not a general fix and not long-term validated.**

## What it is

One SSDT (`src/acpi/SSDT-G83HR-E4INI.dsl`, compiled to
`build/SSDT-G83HR-E4INI.aml`) with these namespace objects under `\_SB`:

- `E4RS` — result code (readback/debug);
- `E4G0(Arg0)` — self-contained guard + 32-bit RMW;
- `E4MK` — setter device whose `_INI` calls `E4G0` only when `_OSI("Darwin")`;
- `E4R0..E4R4` — read-only oracle readers. Each `_STA` returns `0x0F` when the
  matching `E4RS` bit is set and `0x0B` otherwise. All five `0x0B` means
  `E4RS=0x00`; all five `0x0F` means `E4RS` is still `0xFFFF` (`_INI` did not run before the
  readers, or was skipped on a non-Darwin OS).

It **does not** define `_L6F`, `_PRW`, `_WAK`, `_PTS`; it does not write PCH
`GPE0_EN`; it does not touch E16.

## Only write

```text
GPI_GPE_EN @ LPCB + 0x006A016C
  value = (old & 0xFFFFFFEF)   // clear bit 4
  readback: whole dword == (old & 0xFFFFFFEF); bit4==0 and every other bit unchanged
```

## Execution result — 2026-11-28

### Zero-write probe (earlier boot, same firmware)

`SSDT-P8PROBE` validated the oracle mechanics with **no MMIO write**:

| Device | `_STA` | Meaning |
|---|---:|---|
| `P8A0` | 15 | table loaded; `P8A0` present. `P8B0/2/4=15` proves `_INI` ran. |
| `P8B0..P8B4` | 15/11/15/11/15 | `P8RS` = 0x15 |
| `P8C0` | 9 | arbitrary `_STA` 0x09 published |
| `P8C1` | 10 | arbitrary `_STA` 0x0A published |

This established that an OpenCore-added SSDT loads, `_INI` runs before sibling
`_STA` evaluations, and non-standard `_STA` values reach `IOACPIPlane`.

### Layer 1 boot

| Device | `_STA` | Meaning |
|---|---:|---|
| `E4MK` | 15 | setter present; the all-0x0B reader pattern proves `_INI` ran and `E4RS=0` (0xFFFF would be all 0x0F) |
| `E4R0..E4R4` | 11/11/11/11/11 | **`E4RS = 0x00`** |

`E4G0` returned success: bit4 cleared, whole-dword readback equals
`old & 0xFFFFFFEF`, no other bit changed.

Runtime, first two minutes and after a 30 s clamshell sleep/wake:

- `GpeLastDispatched` = 110 (0x6E), stable; not 111 (0x6F);
- `GpeCount`/`SciCount` rate ~24/s, same as the C baseline;
- `acpi-wake-gpe` = 110;
- no ACPI error, no panic; Wi-Fi/BT/SDXC/USB normal.

These are **single-unit, point-in-time** results. The sanitized record is in
`evidence/phase8/`; the Layer 2a efficacy test is in
`docs/architecture/LAYER2-LAYER3.md`.

## Guards (ordered, fail-closed)

| Code | Guard (actual execution order) |
|---:|---|
| `0x0F` | `_OSI("Darwin")` false; refuse to touch hardware on another OS |
| `0x02` | `Arg0 != 0x000E0004` (only GPP_E_4) |
| `0x03` | `LPCB == 0` or `0xFFFFFFFF` |
| `0x04` | `LPCB != 0xFD000000` |
| `0x0D` | `PCHS != PCHL` (unexpected PCH table selection) |
| `0x05` | `PADBAR & 0xFFFF != 0x700` |
| `0x10` | `MISCCFG` is `0`/`0xFFFFFFFF`/not the known-good `0x0E0432FB` |
| `0x0E` | `MISCCFG` routes GPP_E direct (`0xC` in DW0/1/2); do not mask |
| `0x06` | `(PADCFG0 & 0x06BE3F00) != 0x00080100` (E4 identity; E16 fails this) |
| `0x11` | `PADCFGLOCK` read is `0`/`0xFFFFFFFF` |
| `0x07` | `PADCFGLOCK.bit4 == 1` (conservative; Intel lists GEN under the lock, but `0x09` is the write-result test) |
| `0x12` | `HOSTSW_OWN` read is `0`/`0xFFFFFFFF` |
| `0x0C` | `HOSTSW_OWN.bit4 != 0` (pad not ACPI-owned) |
| `0x0B` | `GEN` read is `0`/`0xFFFFFFFF` (pre-write) |
| `0x08` | `GEN.bit4` already 0 |
| — | **one 32-bit write:** `GEN = GEN & 0xFFFFFFEF` |
| `0x0B` | readback is `0`/`0xFFFFFFFF` (post-write invalid) |
| `0x09` | write did not take (readback == original; bit4 still 1) |
| `0x0A` | any other dword change (incl. bit4=1 + another bit, or bit4=0 + another bit); **no restore** |
| `0x00` | success (readback == pre-read & `0xFFFFFFEF`) |

Why not the upstream `GGPE(...) == 0x6F` guard: on this machine the deployable C
baseline includes the `GGPE 0x6F→0x69` patch, which changes the fallback to
**0x69**.
The upstream guard would refuse to run. The port uses hardware identity guards
instead, which are independent of the AML route.

## Failure behaviour

- **No write on any guard failure.**
- `0x09` (write did not take) leaves the register as found; no retry, no enable.
- `0x0A` (any other dword change, including bit4=1 with another bit, or bit4=0 with another bit) does **not** write again; no retry.
- There is **no path that writes bit4=1**. Rollback is "remove the SSDT and
  reboot" (see `docs/recovery/ROLLBACK.md`).

## Interpreter caveats

- The method uses **method-local named** `OperationRegion`/`Field` objects, the
  same pattern as the OEM `GPC0`/`SPC0`. A second call may fail on some
  interpreters if they do not clean method-local nodes; `_INI` calls it once.
  A failure is fail-closed (no write).
- `_INI` execution and cross-device order are **observed on this unit**
  (2026-11-28): `E4MK._INI` ran before the `E4R0..E4R4` `_STA` evaluations.
  This is not a generic guarantee for other firmware/OS combinations.
- `E4RS` is read through the `_STA` oracle. The value is cached at enumeration;
  it is not a live MMIO read and cannot show a later rewrite.

## Evidence limits (do not overclaim)

- **"No path writes bit4=1" is a property of the store value, not proof that the
  store was accepted, applied to the intended address, or not trapped.** A
  readback/execution result is required.
- **Firmware may re-set the bit.** The `_INI` write is one-shot; firmware, SMM,
  or the OS may rewrite `GPI_GPE_EN` at boot, on resume, or later. A `bit4=0`
  observation is point-in-time only.
- **Whole-dword readback compares against the pre-read snapshot, not the live
  register.** A concurrent firmware/SMM/OS change to another bit between the
  read and the write can be overwritten by this RMW, and the post-write readback
  still equals the masked snapshot (`0x00`). It cannot exclude a transient, a
  reverted change, a concurrent writer, or prove bit16 was 1 before.
- **Only execution evidence counts.** Compilation, disassembly, static checks,
  and the logic model prove syntax/masks/ordering, not that macOS loads the
  table, runs `_INI`, accepts the store, preserves bit16, or survives resume.
- `MISCCFG` is **necessary but not sufficient**: Intel also requires the PMC
  `GPIO_CFG.DWx` cross-check (PMC `0x1920`), which this candidate does not read.
  The tier-2 premise remains **L2**.
- `PAD_OWN` is not checked; `HOSTSW_OWN` alone does not exclude a CSME/ISH
  owner on another unit.

## What it proves / does not prove

| Proves | Does not prove |
|---|---|
| The SSDT compiles and is namespace-clean (offline) | That the same execution happens on another unit |
| The guard/bit logic passes the static + model tests | That `GEN.bit16` was 1 before the write (only that it was preserved) |
| macOS loads the table and executes `_INI` (test unit) | A live, independent GEN read after `_INI` or resume |
| `E4G0` returns `0x00`; full-dword readback matches the masked value (test unit) | Long-term stability or resume persistence of `bit4=0` |
| No storm in the first two minutes and after a 30 s resume (test unit) | That the mask stops every future 0x6F source (E16 remains open) |
| The `_STA` oracle publishes `E4RS` | The board net of GPP_E_4 |

## Build and test

```bash
./scripts/build.sh
```

- iasl 20260930, 0 errors / 0 warnings / 6 remarks;
- `build/SSDT-G83HR-E4INI.aml` (1071 bytes, including the oracle readers);
- `scripts/check_candidate.py`: 41/41 static checks;
- `tests/simulate_guard.py`: 25/25 logic cases (including E16 preservation).

The build and tests are offline. The AML is not executed by them; the
2026-11-28 execution was a separate authorized hardware test.

## Deployment gate

The maintainer's unit was deployed on 2026-11-28 under a one-off authorization.
This repository does **not** ship the EFI/config and does not authorize another
unit.

For any other unit, all of the following are still required:

1. A bootable, hash-verified, C-equivalent recovery medium and a rollback drill.
2. A separate authorization for loading an SSDT.
3. A way to read `E4RS` (the `_STA` oracle included here is one option).
4. A documented decision that Layer 1's limited information is worth the risk.

See `docs/installation/CANDIDATE-NOT-FOR-INSTALL.md` and
`docs/recovery/RECOVERY-MEDIA-GAP.md`.
