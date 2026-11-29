# Research method and evidence rules

This project is a research archive, not a lab notebook with one author. The
rules below are what kept it reproducible and what external researchers should
apply when extending it.

## 1. Evidence labels

| Label | Meaning |
|---|---|
| **L1 observed** | Directly read from a file, register, log, or command output, with a path/line or timestamp. |
| **L2 source/spec** | Supported by kernel/ACPICA/Intel documentation or multiple independent sources. |
| **L3 inferred** | A local inference from L1/L2; may be wrong. |
| **L4 excluded** | Considered and ruled out, or not verifiable with available evidence. |
| **NOT EXECUTED** | A plan/design that was never run. |
| **VOID** | A label or claim that was later found invalid; the raw file is kept for provenance. |

AI-generated analysis is **not** L1. It is at most L3 until a file/register/log
supports it. Every report should state its level and its limits.

## 2. Read-only first

The project reached a working mitigation (C) without writing hardware. The
sequence was deliberate:

1. Read-only Linux/macOS captures (E2/E3/E3b/E3b-2/E3b-3).
2. Static ACPI/BIOS analysis and cross-model comparison.
3. Offline SSDT design, compilation, static checks, and logic simulation.
4. A zero-write `_STA` oracle probe to prove table load/`_INI`/publish.
5. One authorized hardware write (Layer 1), then one minimal Layer 2a test.
6. Freeze and daily observation.

Any future write experiment should follow the same order and stop at the first
unexpected readback.

## 3. One variable at a time

- Freeze the config hash before a boot.
- Change one patch/table per step.
- Record the same-boot baseline (`GpeLastDispatched`, `GpeCount`, `acpi-wake-gpe`,
  sleep/wake, devices).
- Keep a rollback config on the same medium and a second boot medium.
- Do not change `GGPE` fallback and `_L6F` rename in the same step.

## 4. Preserve failures and contradictions

The archive keeps:

- failed/abandoned designs (B1/GEN0, broad masks, wrapper variants);
- VOID samples (fingerprint markers not visible);
- wrong hypotheses and their errata;
- contradictory measurements (e.g., 5.499 s pause mechanism M1 vs M2);
- experiments that could not be completed and why.

These are data. Do not delete them to make the story cleaner.

## 5. AI-agent collaboration

The project used multiple agents in parallel. The useful pattern was:

- a shared brief with exact paths, constraints, and evidence labels;
- one bounded question per agent;
- independent verification of every claim against files;
- a red-team/auditor role that is allowed to say “NO-GO”;
- the main agent resolves conflicts and owns the final text.

The historical briefs/prompts are published (sanitized) under
`research/prompts/`. They are context, not instructions to run on hardware.

## 6. Publication and redaction

Default public, with explicit exceptions: credentials, serials/UUIDs/MACs,
personal email, SMBIOS/Windows activation data, private communications, full
EFI/config, BIOS/OEM firmware/full ACPI tables, and third-party material
without redistribution rights.

For excluded material the repository provides one of: a sanitized extract, a
self-written analysis, a hash/version, or an acquisition/reproduction method.
See `docs/PUBLICATION-COVERAGE.md` and `research/REDACTION.md`.

## 7. What “verified” means here

- **Verified on hardware** means executed on the maintainer's unit, with the
  config/AML hashes and the observed outputs recorded. It is still single-unit.
- **Verified offline** means compiled/checked/simulated; it does not prove
  execution.
- **Reproduced** means an independent person ran the same commands and got the
  same result. The repo provides commands and hashes, but most experiments have
  not been independently reproduced yet.
