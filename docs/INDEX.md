# Documentation index

A navigation map for external researchers. Start with the row that matches
your goal; you do not need to read every report.

## Start here

| If you want… | Read |
|---|---|
| The 2-minute status and limits | [`../README.md`](../README.md) / [`../README.zh-CN.md`](../README.zh-CN.md) |
| The developer entry point | [`../RESUME-HERE.md`](../RESUME-HERE.md) |
| What happened when | [`TIMELINE.md`](TIMELINE.md) |
| The full research archive map | [`../research/INDEX.md`](../research/INDEX.md) |
| What is public vs withheld | [`PUBLICATION-COVERAGE.md`](PUBLICATION-COVERAGE.md) |

## By goal

### Understand the ACPI/GPIO mechanism

- [`ACPI-GPIO-INDEX.md`](ACPI-GPIO-INDEX.md) — methods, call chains, registers,
  E4/E16, GPE 0x6F, EC 0x6E.
- [`../research/architecture/02-GPIO-MAPPING.md`](../research/architecture/02-GPIO-MAPPING.md)
- [`../research/architecture/03-ACPI-CALL-CHAIN.md`](../research/architecture/03-ACPI-CALL-CHAIN.md)
- [`../research/architecture/04-INTERRUPT-MECHANISM.md`](../research/architecture/04-INTERRUPT-MECHANISM.md)
- [`../evidence/acpi/DSDT-EXCERPTS.md`](../evidence/acpi/DSDT-EXCERPTS.md) — minimal
  excerpts only; full OEM tables are not redistributed.

### Reproduce or verify an experiment

- [`REPRODUCE.md`](REPRODUCE.md) — environments, commands, expected outputs.
- [`DATA-INDEX.md`](DATA-INDEX.md) — raw CSV/JSON/log index.
- [`../experiments/README.md`](../experiments/README.md) — E2/E3/E3b/E3b-2/E3b-3.
- [`../evidence/phase8/README.md`](../evidence/phase8/README.md) — 2026-11-28
  hardware evidence.

### Understand the macOS/OpenCore port

- [`architecture/LAYER1.md`](architecture/LAYER1.md) — E4-only mask, guards,
  `_STA` oracle, single-unit result.
- [`architecture/LAYER2-LAYER3.md`](architecture/LAYER2-LAYER3.md) — Layer 2a
  result and Layer 2b/3 design.
- [`installation/C-BASELINE.md`](installation/C-BASELINE.md) — conservative C.
- [`installation/CANDIDATE-NOT-FOR-INSTALL.md`](installation/CANDIDATE-NOT-FOR-INSTALL.md)
- [`recovery/ROLLBACK.md`](recovery/ROLLBACK.md)

### Use the self-developed tools

- [`TOOLS-INDEX.md`](TOOLS-INDEX.md) — every script, safety class, dependency,
  and public path.
- [`../tools/README.md`](../tools/README.md)

### See the open problems

- [`OPEN-QUESTIONS.md`](OPEN-QUESTIONS.md) — unresolved items and why they
  matter.
- [`COMPATIBILITY.md`](COMPATIBILITY.md) — G83/HR vs G83/HS.
- [`../research/compatibility/`](../research/compatibility/)

### Study the research process

- [`RESEARCH-METHOD.md`](RESEARCH-METHOD.md) — evidence levels, agent workflow,
  what was tried and abandoned.
- [`../research/prompts/README.md`](../research/prompts/README.md) — historical
  AI-agent prompts/briefs (sanitized).
- [`../research/agents/README.md`](../research/agents/README.md) — raw agent
  reports not already synthesized.
- [`../audits/`](../audits/) — independent red teams.
- [`../errata/`](../errata/) — corrected/void claims.

### The sibling-model exchange

- [`SOIMY-EXCHANGE.md`](SOIMY-EXCHANGE.md) (Chinese) — scope and index of the
  exchange pack.
- [`../exchange/soimy-20261128/`](../exchange/soimy-20261128/) — the pack
  contents (also attached to the research release as a ZIP).

## Conventions

- **L1** observed, **L2** source/spec, **L3** local inference, **L4** excluded/
  not verified. See [`../evidence/EVIDENCE-LEVELS.md`](../evidence/EVIDENCE-LEVELS.md).
- AI-generated analysis is labeled and is **not** a verified fact.
- “No storm” is an observation, not proof that GPE 0x6F was enabled and silent;
  see the explicit limits in the README and Layer 2a report.
