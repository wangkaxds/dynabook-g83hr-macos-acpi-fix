# Agent reports — status map

These are historical agent/red-team reports. They are useful for method and
failure history, but **do not treat them as current verdicts**. The current
single-unit status is in `README.md`, `evidence/phase8/`, and
`research/phase9/`.

| Report | Phase | Status |
|---|---|---|
| `A-ARCHIVE-RECOVERY.md` | Phase 6 | historical archive recovery |
| `B-UPSTREAM-PORTING.md` | Phase 7 | historical upstream analysis |
| `C-HARDWARE-COMPATIBILITY.md` | Phase 7 | historical compatibility/guard design |
| `D-MACOS-IMPLEMENTATION.md` | Phase 7/8 | implementation record; Phase 8 update included |
| `E-TEST-AND-RECOVERY.md` | Phase 7 | historical test/recovery plan |
| `F-PUBLIC-RESEARCH-ARCHIVE.md` | Phase 6/7 | historical publication selection |
| `G-PUBLICATION-AUDIT.md` | Phase 7 | historical publication audit |
| `H-INDEPENDENT-REDTEAM.md` | Phase 7 | historical red team; H1/H2 fixed |

Current build: **1071 B, 41/41 static, 25/25 logic**. Current hardware status:
Layer 1 `E4RS=0x00`; Layer 2a no storm in a short window; GPE 0x6F enable was
not independently read, E16 is uncharacterised, long-term sleep is not verified.
