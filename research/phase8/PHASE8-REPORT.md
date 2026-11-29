# Phase 8 — single-unit hardware validation (2026-11-28)

**Status: completed on the maintainer's unit; the unit is frozen on Layer 2a
for daily observation. Experimental; not a general fix.**

## 1. Objective

Validate the Layer 1 E4 mask on real hardware, then run the smallest Layer 2
test that can show whether the mask suppresses the shared GPE 0x6F storm:

1. prove an OpenCore-added SSDT loads and `_INI` executes;
2. execute the E4-only `GPI_GPE_EN.bit4` RMW and read `E4RS` from macOS;
3. restore OEM `_L6F` with E4 already masked, and observe 0x6F.

## 2. Recovery medium

- The internal ESP was fully backed up (files + SHA256) before any change.
- A phone-C OpenCore medium was available and **user-confirmed** booted (F12); the OS cannot independently distinguish it from the internal ESP because both use config `469ccc87…`, and the phone file set is not byte-identical to C. Sleep was not tested on that boot.
- No SD-card boot route was used.
- The internal ESP was the test location; the phone C was not modified.

## 3. Zero-write probe

`SSDT-P8PROBE` proved the oracle mechanics without MMIO:

| Device | `_STA` | Meaning |
|---|---:|---|
| `P8A0` | 15 | table loaded; `_INI` executed |
| `P8B0..P8B4` | 15/11/15/11/15 | `P8RS` = 0x15 |
| `P8C0` | 9 | `_STA` 0x09 published |
| `P8C1` | 10 | `_STA` 0x0A published |

This established that `_INI` runs before sibling `_STA` evaluations and that
`IOACPIPlane` publishes the values. The probe was then removed.

## 4. Layer 1

Config: C + `SSDT-G83HR-E4INI.aml` (1071 B, with `E4R0..E4R4` readers).
`ocvalidate`: 0 issues.

| Device | `_STA` | Meaning |
|---|---:|---|
| `E4MK` | 15 | setter present; the reader pattern proves `_INI` ran and `E4RS=0` |
| `E4R0..E4R4` | 11/11/11/11/11 | **`E4RS = 0x00`** |

Result: bit4 cleared, whole-dword readback matched, no other bit changed.
Runtime: `GpeLastDispatched=110` (0x6E), ~24 GPE/s, `acpi-wake-gpe=110`, no
ACPI error, no panic; a 30 s clamshell resume passed.

## 5. Layer 2a

Change: disable only the DSDT patch `G83 _L6F -> XL6F`, restoring OEM `_L6F`.
Keep the Layer 1 SSDT, `GGPE 0x6F -> 0x69`, the RP03/04/05/08 `_PRW` renames,
and the `L6FHPME`/`L6FMASK`/`GPEMASK` SSDTs disabled. Config `78ed7bda…`.

| Check | Result |
|---|---|
| `E4RS` | 0x00 |
| `GpeLastDispatched` | 110 at 0/10/20 s and after resume |
| GPE rate | ~24.6/s at boot, ~24.8/s after resume |
| `acpi-wake-gpe` | 50×0x69, 7×0x6D, 1×0x6E, **0×0x6F** |
| T4 resume | 67 s clamshell sleep; wake; no storm |
| Logs | no `_L6F`/`AL6F`/`AE_NOT_FOUND`/ACPI error |
| Functions | Wi-Fi/BT/SDXC/USB normal |

Interpretation: restoring OEM `_L6F` did not reproduce the storm in this
window; the E4 mask is the likely reason. This is a first **consistency observation**, not a causal test (PCH `EN7`/
`GPE0_STS` was not read). It is single-unit and short-window.

The 10-minute sample (`evidence/phase8/layer2a-gpe-sample.csv`) has 386 points
over 649 s: `GpeLastDispatched=110` in all 386, average 21.3 GPE/s, per-sample
delta 26–45 (median 37), no burst.

## 6. Limits and open items

- **GPE 0x6F enable state is not independently confirmed.** No PCH `GPE0_EN`
  bit 7 or `GPE0_STS` bit 7 read was performed; "no storm" is inferred from
  `GpeLastDispatched=110`, `acpi-wake-gpe` (0×0x6F), and the counter rate.
- **E16 is uncharacterised.** `GEN16=1`, `STS16=0` is prior Linux data; no E16
  GEN/STS read or edge test was made here. Do not mask E16.
- **Long-term sleep stability is not verified.** Only one 30 s (Layer 1) and
  one 67 s (Layer 2a) clamshell resume, plus a 10-minute sample.
- The `_STA` oracle is cached at enumeration; it cannot prove live
  `GPI_GPE_EN.bit4` persistence after `_INI` or resume.
- Long-term stability and every possible 0x6F source are not proven.
- No result transfers to another G83/HR without a new authorization and a
  recovery drill.
- The test unit is **frozen on Layer 2a**; daily observation only, no further
  configuration changes. See `docs/recovery/ROLLBACK.md` for the Layer 1 and C
  rollback paths.

## 7. Deferred work

- The sibling-model maintainer (soimy) confirmed that the two models' register
  data are highly consistent and offered to exchange research materials and
  discuss a cross-model/cross-OS general fix. That exchange is deferred; no
  further research or configuration changes are planned in this phase.

## 8. Evidence

- `evidence/phase8/PROBE-RESULT.md`
- `evidence/phase8/LAYER1-RESULT.md`
- `evidence/phase8/LAYER2A-RESULT.md`
- `experiments/phase8-zero-write-probe/`
