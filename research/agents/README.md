# Raw agent reports

This directory contains source analyses produced by the project's research
agents before they were synthesized into the phase reports. They are kept
because they contain the detailed line references, failed hypotheses, and
second-round audits that the syntheses necessarily compress.

- `phase1-6/` — ACPI/GPIO, register, interrupt, GNVS, physical-identity,
  repair-design, safety, and causal-chain reports from the Phase 1–5 agent
  rounds.

Read them with the evidence labels in each report. They are **not** independent
third-party verification; they are internal analyses, many of which were later
superseded or corrected. The synthesized/deduplicated versions are in
`research/architecture/`, `research/phase3/`, `research/phase4/`,
`research/phase5/`, and `audits/`.

Some reports reference archive-relative paths (e.g.
`Captures/SysReport-.../ACPI/`) that are not published. Those paths identify
the source used at the time; they are not links to downloadable files.
