# The candidate is not for installation on another unit

> **EXPERIMENTAL — single-unit hardware-validated (2026-11-28).**
> `src/acpi/SSDT-G83HR-E4INI.dsl` / `build/SSDT-G83HR-E4INI.aml` ran on the
> maintainer's G83/HR: `E4RS=0x00`, no storm, 30 s resume passed. It has **not**
> run on another unit. The result is single-unit and short-window.

## Do not

- Do not add the AML to another unit's `EFI/OC/ACPI` or `config.plist`.
- Do not load it with `acpi_configfs`, a kext, or any runtime loader.
- Do not distribute an EFI or installer containing it.
- Do not tell other users it is a general fix.

## What the test unit established

| Evidence | Result |
|---|---|
| macOS `_INI` reachability/order | observed: `E4MK._INI` ran before the oracle readers |
| GEN write semantics on 8.60 | one successful RMW; full-dword readback matched |
| `E4RS` observability | `_STA` oracle; `E4RS=0x00` |
| Boot stability | `GpeLastDispatched=110`; ~24 GPE/s; no storm |
| Resume | 30 s (Layer 1) and 67 s (Layer 2a) clamshell resumes passed |

## Still missing / not transferable

| Missing evidence | Consequence |
|---|---|
| E16 characterisation | an E16 edge could become a second storm source if 0x6F is dispatchable |
| Live GEN read after `_INI`/resume | the oracle is cached; persistence is not proven |
| Long-term stability | short-window result only |
| Bootable recovery medium on another unit | a failed test may leave that machine unbootable |
| A second G83/HR result | no result transfers without a new authorization |

## What another unit would require

1. A bootable, hash-verified C-equivalent USB/SD on two media, plus a drill.
2. A separate written authorization for loading an SSDT.
3. A readback path for `E4RS` (the `_STA` oracle is one option).
4. A same-boot baseline, PCH `EN7` logging, and a pause detector (the 5.499 s
   pause can create a false positive).
5. A rollback plan with a pass/fail decision and a stop condition.
6. Independent review of the exact AML and the exact config diff.

See `docs/recovery/` and `agents/H-INDEPENDENT-REDTEAM.md`. For another unit,
the correct action is: **do nothing to the machine.**
