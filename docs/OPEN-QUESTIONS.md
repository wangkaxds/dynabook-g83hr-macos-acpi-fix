# Open questions

These are unresolved as of the 2026-11-28 freeze. They are ordered by how much
they affect a general fix, not by how easy they are.

| # | Question | Current status | Why it matters | Evidence |
|---:|---|---|---|---|
| 1 | What is the board-level net of GPP_E_4? | **L3 inference only.** Candidates: touchscreen detect / fingerprint FFC sideband / smart-card detect / SATA strap / NC. No boardview, FFC pinout, or continuity. | Without it, “E4 is the storm source” is a register-level mechanism, not a named device. | `research/phase5/D-physical-net-review.md`, `research/phase5/CANDIDATE-TABLE.md` |
| 2 | What causes the 5.499 s pause (M1 vs M2)? | **Unresolved.** E3b-3 had no `gpe6F` flags; PCH `EN7=0` was observed during the pause. | “Storm count = 0” can be a gated channel, not a fix. A causal test must log PCH `EN7` and `gpe6F` flags. | `research/phase5/B-gpe-pause-analysis.md` |
| 3 | Is `GPI_GPE_EN.bit4` writable and does it stay 0? | **One successful RMW** (`E4RS=0x00`) on the test unit; no independent live GEN read after `_INI` or resume. | The mask's persistence is the difference between a boot-time workaround and a durable fix. | `docs/architecture/LAYER1.md`, `evidence/phase8/LAYER1-RESULT.md` |
| 4 | Was GPE 0x6F actually enabled and silent in Layer 2a? | **Not independently confirmed.** No PCH `GPE0_EN`/`GPE0_STS` read. “No storm” is inferred from `GpeLastDispatched=110`, `acpi-wake-gpe` (0×0x6F), and counter rates. | Without this, the L2a no-storm result could be “0x6F never enabled” rather than “E4 masked”. | `evidence/phase8/LAYER2A-RESULT.md`, `docs/architecture/LAYER2-LAYER3.md` |
| 5 | Does E16 ever assert? | **Uncharacterised.** `GEN16=1`, `STS16=0` is prior Linux data; no E16 GEN/STS read or edge test in Phase 8. | A single E16 edge can latch sticky `STS16` and drive shared 0x6F; `AL6F` does not handle it. Do not mask. | `research/phase5/PHASE5-REPORT.md` §Q4, `docs/architecture/LAYER2-LAYER3.md` |
| 6 | Does S0ix/S3 resume rewrite GEN/STS? | **Not verified.** One 30 s (Layer 1) and one 67 s (Layer 2a) clamshell resume, plus a 10-minute sample. No multi-day/repeated sleep data. | A resume rewrite could re-arm the storm. | `evidence/phase8/`, `docs/architecture/LAYER2-LAYER3.md` |
| 7 | What does C cost in wake sources? | **Not proven zero.** RP03/04/05/08 `_PRW` are renamed; TB4 hotplug, Wi-Fi/WWAN wake, sleep power, Wi-Fi stability untested. | C removes 0x6F dispatch; it is a trade, not a free fix. | `docs/installation/C-BASELINE.md` |
| 8 | Does `_L6F`/`AL6F` handle every 0x6F source? | **Only partially known.** `AL6F` handles PSWP/WLWK/WWKP/PSW2; it does not clear E4/E16. | A new 0x6F source can storm even with E4 masked. | `evidence/acpi/DSDT-EXCERPTS.md`, `research/architecture/03-ACPI-CALL-CHAIN.md` |
| 9 | Are G83/HR and G83/HS register-identical? | **Highly consistent per the sibling maintainer**, but not independently byte-compared on both units in this repo. | A cross-model fix needs a register/compatibility matrix and same-boot evidence. | `docs/COMPATIBILITY.md`, `research/compatibility/` |
| 10 | Is there a general, cross-OS fix? | **Open.** Linux and macOS reach the same 2-tier GPE; the pad owner and the board net are still unknown. | The current work is a precise mask + a macOS port, not a root-cause fix. | `research/phase5/PHASE5-REPORT.md`, `research/architecture/F-macos-layered-design-v2.md` |

## Time-to-storm gap

At 04:52 UTC the same Linux boot reported `gpe6F +0/10s` and `STS disabled`
(“NOT REPRODUCED”); by 05:35 UTC it was ~352–359/s. The enable event between
those times was not captured. Any reproduction must start logging at early boot
and record the first transition; a post-storm steady state is not enough.

## What would close them

- Boardview/FFC/continuity for GPP_E_4/E16.
- A same-boot Linux/macOS capture with PCH `GPE0_EN`/`GPE0_STS`, `gpe6F` flags,
  `GEI/GED`, and PMC `GPIO_CFG.DWx`.
- A signed/read-only live GEN reader (or a second `_STA` oracle that re-runs
  after resume; `_INI` does not re-run).
- Repeated sleep/wake and multi-day observation.
- A second G83/HR/HS unit with the same register dump.
