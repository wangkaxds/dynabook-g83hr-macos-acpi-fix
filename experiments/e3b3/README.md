# E3b-3 bundle

One consolidated read-only Linux boot (2026-11-28 23:33 UTC) plus a second labelled
fingerprint run.

**Status:** executed read-only. `run/acpi/*` binary tables are **not** published. Only
hashes are in `evidence/acpi/TABLE-HASHES.txt`.

**VOID:** `fingerprint-VOID-markers-not-visible/` is a manual label. The VOID JSON still
points at the formal `fingerprint/` outdir; it is retained for completeness, not used for
conclusions. See `VOID-NOTE.md`.

**PIN-IDENTITY:** the raw sheet is preserved, but it contains 5 errors + 2 wording issues.
Read `PIN-IDENTITY.ERRATA.md` and `errata/ERRATA-20261129.md` before citing it.

**Plans:** `PLAN-linux-stage2.md` was executed once read-only; `PLAN-causal-experiment.md`
is **NOT EXECUTED** and execution was NO-GO.

**Header label:** `e3b3_readonly_probe.py` still says `UNAUDITED DESIGN ARTIFACT`. That
header was frozen to keep the approved SHA256 `faf81fd7…`; the independent script audit
ended **FINAL: PASS** for the one-boot read-only scope. See
`audits/SCRIPT-AUDIT-STATUS-phase4.md` and `docs/tools/AUDIT-STATUS.md`. The label is a
provenance artefact, not a current “safe to run anywhere” statement.

`SHA256SUMS.public.txt` is the original manifest with the `MSDM` line removed; the archive
keeps the full 66/66 manifest.
