# Layer 1 — E4 precise-mask candidate

**Status: EXPERIMENTAL — NOT DEPLOYED. Not hardware-validated.**

## What it is

One SSDT (`src/acpi/SSDT-G83HR-E4INI.dsl`, compiled to
`build/SSDT-G83HR-E4INI.aml`) with three namespace objects under `\_SB`:

- `E4RS` — result code (readback/debug);
- `E4G0(Arg0)` — self-contained guard + 32-bit RMW;
- `E4MK` — fake device whose `_INI` calls `E4G0` only when `_OSI("Darwin")`.

It **does not** define `_L6F`, `_PRW`, `_WAK`, `_PTS`; it does not write PCH
`GPE0_EN`; it does not touch E16.

## Only write

```text
GPI_GPE_EN @ LPCB + 0x006A016C
  value = (old & 0xFFFFFFEF)   // clear bit 4
  readback: whole dword == (old & 0xFFFFFFEF); bit4==0 and every other bit unchanged
```

## Guards (ordered, fail-closed)

| Code | Guard |
|---:|---|
| `0x02` | `Arg0 != 0x000E0004` (only GPP_E_4) |
| `0x03` | `LPCB == 0` or `0xFFFFFFFF` |
| `0x04` | `LPCB != 0xFD000000` |
| `0x05` | `PADBAR & 0xFFFF != 0x700` |
| `0x06` | `(PADCFG0 & 0x06BE3F00) != 0x00080100` (E4 identity; E16 fails this) |
| `0x07` | `PADCFGLOCK.bit4 == 1` (GEN read-only) |
| `0x0B` | `GEN` read is `0`/`0xFFFFFFFF` |
| `0x08` | `GEN.bit4` already 0 |
| `0x09` | write did not take (readback bit4 still 1) |
| `0x0A` | any bit outside bit4 changed (incl. bit16); **no restore**, bit4 stays 0 |
| `0x0C` | `HOSTSW_OWN.bit4 != 0` (pad not ACPI-owned) |
| `0x0D` | `PCHS != PCHL` (unexpected PCH table selection) |
| `0x0E` | `MISCCFG` routes GPP_E direct (`0xC` in DW0/1/2); do not mask |
| `0x0F` | `_OSI("Darwin")` false; refuse to touch hardware on another OS |
| `0x10` | `MISCCFG` read is `0`/`0xFFFFFFFF` |
| `0x11` | `PADCFGLOCK` read is `0`/`0xFFFFFFFF` |
| `0x12` | `HOSTSW_OWN` read is `0`/`0xFFFFFFFF` |

Why not the upstream `GGPE(...) == 0x6F` guard: on this machine the deployable C
baseline includes patch `#20`, which changes the `GGPE` fallback to **0x69**.
The upstream guard would refuse to run. The port uses hardware identity guards
instead, which are independent of the AML route.

## Failure behaviour

- **No write on any guard failure.**
- `0x09` (write did not take) leaves the register as found; no retry, no enable.
- `0x0A` (any bit outside bit4 changed, including bit16) does **not** write again; bit4 stays 0; no retry.
- There is **no path that writes bit4=1**. Rollback is "remove the SSDT and
  reboot" (see `docs/recovery/ROLLBACK.md`).

## Interpreter caveats

- The method uses **method-local named** `OperationRegion`/`Field` objects, the
  same pattern as the OEM `GPC0`/`SPC0`. A second call may fail on some
  interpreters if they do not clean method-local nodes; `_INI` calls it once.
  A failure is fail-closed (no write).
- `_INI` execution and order on macOS is **L3**, not observed.
- `E4RS` has no normal user-space reader yet; see `agents/E-TEST-AND-RECOVERY.md`.

## What it proves / does not prove

| Proves | Does not prove |
|---|---|
| The SSDT compiles and is namespace-clean (offline) | That macOS executes `_INI` |
| The guard/bit logic passes the static + model tests | That `GEN` is writable on this firmware |
| The RMW preserves every non-target bit (full-dword readback) in the model | That the mask stops the storm (C already does) |
| The failure paths are fail-closed | S0ix resume behaviour |
| — | The board net of GPP_E_4 |

## Build and test

```bash
./scripts/build.sh
```

- iasl 20260930, 0 errors / 0 warnings / 6 remarks;
- `build/SSDT-G83HR-E4INI.aml` (768 bytes);
- `scripts/check_candidate.py`: 41/41 static checks;
- `tests/simulate_guard.py`: 23/23 logic cases (including E16 preservation).

The AML is **not executed** by the build or tests. No hardware is accessed.

## Deployment gate

Layer 1 must not be installed until **all** of the following exist:

1. A bootable, hash-verified, C-equivalent USB (two media) and a rollback drill.
2. A separate authorization for loading an SSDT.
3. A way to read `E4RS` (or equivalent) on macOS.
4. A documented decision that Layer 1's limited information is worth the risk.

See `docs/installation/CANDIDATE-NOT-FOR-INSTALL.md` and
`docs/recovery/RECOVERY-MEDIA-GAP.md`.
