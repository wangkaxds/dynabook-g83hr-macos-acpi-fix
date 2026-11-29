# Research timeline

Dates are local (America/Los_Angeles) unless marked UTC. The frozen archive was
created at **2026-11-29 00:45 UTC** (2026-11-28 16:45 local); Phase 8 hardware
work happened after that archive.

| Date | Phase | What happened | Evidence |
|---|---|---|---|
| 2026-11-26 | P0 | Initial GPE 0x6F storm characterization; baseline C established. | `research/phase1/00-EXECUTIVE-SUMMARY.md`, `research/architecture/BASELINE-C.md` |
| 2026-11-27 | E2/E3, C | Read-only Linux SD-card experiments; C hardening; display/black-screen work (separate project, not this repo). | `experiments/e2-e3/`, `research/phase1/` |
| 2026-11-28 morning | E3b, E3b-2 | GNVS/PADCFG read-only captures; PCH direct read; E16 data. | `experiments/e3b2/`, `research/phase3/` |
| 2026-11-28 midday | E3b-3, Phase 3–5 | Fingerprint/pinctrl capture; GPIO routing audit; causal chain; E16 orphan; Layer 1/2/3 design; independent red teams. | `experiments/e3b3/`, `research/phase3/`, `research/phase4/`, `research/phase5/`, `audits/` |
| 2026-11-28 16:45 | Phase 6 | Freeze and archive (7595 files, 7595/7595 SHA256); C remains the conservative baseline. | `research/phase6/PROJECT-FROZEN.md`, `research/phase6/ARCHIVE-INFO.md` |
| 2026-11-28 afternoon | Phase 7 | macOS/OpenCore port: Layer 1 SSDT, offline build/checks, publication `v0.1.0-alpha.1`. | `src/acpi/`, `build/`, `docs/architecture/LAYER1.md` |
| 2026-11-28 evening | Phase 8 | Internal-ESP backup; zero-write `_STA` probe; Layer 1 execution (`E4RS=0x00`); Layer 2a (OEM `_L6F`) no-storm test; 10-minute sample. | `evidence/phase8/`, `docs/architecture/LAYER2-LAYER3.md`, `research/phase8/PHASE8-REPORT.md` |
| 2026-11-28 night | Phase 9 | Open-source completeness audit; raw-data/tool/agent-report publication; exchange pack for the sibling-model maintainer. | this repository (`research/`, `tools/`, `data/`, `exchange/`) |

## Notes

- The 2026-11-28 Phase 8 result is **single-unit, short-window**. It does not
  change the alpha.2 limitations: GPE 0x6F enable was not independently read,
  E16 is uncharacterised, and long-term sleep stability is not verified.
- The frozen archive is the source of truth for raw Phase 1–6 data. The public
  repository contains a redacted selection; see
  `docs/PUBLICATION-COVERAGE.md`.
- The display/black-screen work in the local research directory is a separate
  project and is not included here except where it touches the same machine
  and boot environment.
