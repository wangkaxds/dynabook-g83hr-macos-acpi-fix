# Baseline C — the conservative deployable configuration

**Do not change C as part of this repository.** C is the conservative mitigation
for other units; it is not a fix for the pad. The maintainer's test unit
currently runs the experimental Layer 2a (Layer 1 + OEM `_L6F`); C remains the
fallback and the baseline for any unit without a new authorization.

## Composition

OpenCore ACPI patches (config SHA256
`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`):

| Patch | Effect |
|---|---|
| `#16–#19` | RP03/RP04/RP05/RP08 `_PRW` → `XPRW`, paired with `SSDT-G83-RPWAKE` |
| `#20` | `GGPE` fallback literal `0x6F` → `0x69` |
| `#21` | `_L6F` → `XL6F`; **no `_L6F` handler** |
| boot-arg | `-s0ixecwake`; S0ixStandby configuration |

Disabled legacy attempts: `SSDT-G83-GPEMASK`, `L6FHPME`, `L6FMASK`.

## Why it works

ACPICA only auto-enables GPEs that have a `_Lxx`/`_Exx` method. With no `_L6F`,
the shared GPE 0x6F is never enabled, so the E4 source cannot dispatch. This is
**dispatch removal**, not a pad fix.

## Effect

- 0x6F storm stops; `GpeLastDispatched` is 0x6E; `acpi-wake-gpe` has no 0x6F.
- No driver, no polling, no register write at runtime.

## Cost (not proven zero)

- RP03/04/05/08 lose `_PRW` wake (SD reader is RP08).
- `_L6F` is a community TB4 hotplug path; `L6FHPME` is disabled.
- Untested: TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power, Wi-Fi stability.
- One manual sleep observation (59 s S0ix Deep Idle, no DarkWake, SD enumerated
  after wake, `PWRB/UserActivity`) is consistent with C but not causal proof.

## Why C stays

No alternative has passed the gates: GEN write semantics, E16, S0ix resume,
macOS execution, and a bootable C-equivalent recovery medium are all unresolved.
C is reversible by removing the patches, but **the recovery medium gap means
"reversible" is not yet "recoverable"** (see `docs/recovery/`).

## Do not

- Do not remove `#21` to "test" the storm without a full recovery medium.
- Do not remove `#20` without tracing every `PPRW` consumer.
- Layer 1 is **C + the E4INI SSDT** by definition; do not add any other
  experimental change in the same first test.
