# Phase 9 — open-source completeness

This phase did **not** run new hardware experiments and did not change the
alpha.2 validation. It audited the frozen archive against the public repo,
published additional raw data/tools/reports, and prepared the sibling-model
exchange pack.

## Consolidation reports

| File | What |
|---|---|
| `ACPI-GPIO-CONSOLIDATED.md` | Methods/call chains/registers/E4/E16/GPE 0x6F/EC 0x6E, with line references and publication boundaries |
| `BIOS-CROSSMODEL.md` | BIOS/updater analysis, G83/HR ↔ G83/HS comparison, physical-net evidence, failed routes |
| `OPEN-QUESTIONS-DETAIL.md` | Prioritized open questions and what would close them |
| `MACOS-PORT-REVIEW.md` | Public package index for the macOS/OpenCore port |
| `TOOLS-AUDIT.md` | Tool/script inventory, safety classes, audit status, known defects |

## What was added elsewhere

- `research/thunder/` — early THUNDER notes + redacted Linux captures + corrections.
- `research/agents/phase1-6/` — raw agent reports not previously synthesized.
- `research/history/` — early plans/audits, superseded but preserved.
- `research/phase9/phase8-agents/` — Phase 8 deployment/observability/red-team records.
- `research/prompts/` — historical agent briefs/prompts.
- `evidence/macos/`, `evidence/gpio/`, `data/linux/` — raw/derived data.
- `tools/` — new sanitizer, one-boot diagnostic, ESP template, tool index.
- `exchange/soimy-20261128/` — Chinese exchange pack.

## Limits

- No new hardware validation; alpha.2 remains single-unit, short-window.
- GPE 0x6F enable was not independently read; E16 is uncharacterised; long-term
  sleep is not verified.
- BIOS/OEM firmware and full ACPI tables are not redistributed.
- The tool audit found a credential-bearing local script; it is excluded and
  must be rotated by the owner.
