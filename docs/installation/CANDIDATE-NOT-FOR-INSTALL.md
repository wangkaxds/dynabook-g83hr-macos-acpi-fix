# The candidate is NOT for installation

> **EXPERIMENTAL — NOT DEPLOYED.**
> `src/acpi/SSDT-G83HR-E4INI.dsl` / `build/SSDT-G83HR-E4INI.aml` has never run
> on hardware. It is published for review and for a future, separately
> authorized experiment.

## Do not

- Do not add the AML to `EFI/OC/ACPI` or `config.plist`.
- Do not load it with `acpi_configfs`, a kext, or any runtime loader.
- Do not distribute an EFI or installer containing it.
- Do not tell other users it is a fix.

## Why not

| Missing evidence | Consequence |
|---|---|
| macOS `_INI` reachability/order | the mask may never run |
| GEN write semantics on 8.60 | the write may be ignored, partial, or SMM-trapped |
| E16 characterisation | an E16 edge could become a second storm source if 0x6F is ever dispatchable |
| S0ix resume behaviour | firmware may rewrite GEN after wake |
| Bootable C-equivalent recovery medium | a failed test may leave the machine unbootable |
| `E4RS` observability | a "success" cannot be read back by a normal user |

## What a future test would require

1. A bootable, hash-verified C-equivalent USB on two media, plus a drill.
2. A separate written authorization for loading an SSDT.
3. A readback path for `E4RS` (or an agreed proxy).
4. A same-boot baseline, PCH `EN7` logging, and a pause detector (the 5.499 s
   pause can create a false positive).
5. A rollback plan with a pass/fail decision and a stop condition.
6. Independent review (red team) of the exact AML and the exact config diff.

See `docs/recovery/` and `agents/H-INDEPENDENT-REDTEAM.md`. Until then, the
correct action is: **do nothing to the machine.**
