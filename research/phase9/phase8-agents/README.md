# Phase 8 agent records

These are the Phase 8 deployment/observability/red-team analyses, published to
preserve the reasoning behind the 2026-11-28 hardware test. They are **AI
process records**, not independent verification, and they are **not** a new
authorization.

- `A-PHASE8-RECOVERY.md` — recovery medium / backup plan.
- `B-PHASE8-CANDIDATE-AUDIT.md` — candidate audit and defects.
- `C-PHASE8-MACOS-OBSERVABILITY.md` — `E4RS` observability options and the
  `_STA` oracle.
- `D-PHASE8-REDTEAM.md` — deployment red team / stop conditions.

Oracle caveat: `E4MK=15` alone only proves the device exists; `_INI`
execution is proven by the reader pattern (all `0x0B` = `E4RS=0`; all `0x0F`
= `0xFFFF`/not run).

Read with `evidence/phase8/`, `docs/architecture/LAYER1.md`, and
`docs/architecture/LAYER2-LAYER3.md`. The alpha.2 limits still apply: GPE 0x6F
enable was not independently read, E16 is uncharacterised, and long-term sleep
is not verified.
