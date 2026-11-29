# E2/E3 bundle

Contemporaneous summary and raw outputs for the SD-card three-phase control (E2) and the
read-only GPIO probe (E3).

**Status:** executed 2026-11-28 on SystemRescue/Linux 6.18.60-1-lts.

**Reading note:** `E2E3_SUMMARY.md` is the early write-up. Its "root cause (high confidence)"
wording is stronger than the later consensus: the *mechanism* (orphan GPE 0x6F) reached L2,
but the board-level identity of GPP_E_4 remained L3. Use `research/phase1/06-ROOT-CAUSE-AUDIT.md`
and `research/phase6/13-E3B-COMPREHENSIVE-AUDIT.md` for the final levels.

No ACPI table binary is included. `SOURCE-SHA256SUMS.txt` is the original bundle manifest;
console logs and some helper files in it are not republished.

**Duplicate comparison files:** `compare_A_vs_B.txt` and `compare_A_vs_C.txt` are
byte-identical because the E3 probe reads static register values; B/C differ only by
label/time. The `A vs B` header in the C file is an artifact. Do not cite them as two
independent experiments. See `research/phase3/PHASE3-REPORT.md` for the A/B/C caveat.
