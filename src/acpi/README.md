# ACPI source

## Candidate

`SSDT-G83HR-E4INI.dsl` — Layer 1, Darwin-only E4 mask.

Build:

```bash
./scripts/build.sh
```

Outputs in `build/`:

| File | What |
|---|---|
| `SSDT-G83HR-E4INI.aml` | compiled candidate (1071 bytes, including oracle readers) |
| `disasm.dsl` | iasl disassembly for review |
| `static-check.json` | static safety checks |
| `logic-sim.json` | guard/RMW model results |
| `SHA256SUMS` | hashes of the above |

## Rules

- No `_L6F`, `_PRW`, `_WAK`, `_PTS`.
- No PCH `GPE0_EN` write (`0x187D`).
- Only `GPI_GPE_EN` bit4, 32-bit RMW, bit16 preserved.
- `Serialized`; method-local regions; fail-closed guards.
- No path writes bit4=1.

## Status

**EXPERIMENTAL — executed once on the maintainer's unit (2026-11-28).**
`E4RS=0x00`; no storm; 30 s resume passed. The build itself is offline.

Do not add it to another unit's EFI without the gates in
`docs/installation/`. The zero-write probe used to validate the oracle is in
`experiments/phase8-zero-write-probe/`.
