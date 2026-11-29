# Public research archive — index

Extracted from the frozen Phase 1–6 archive at
`<ARCHIVE>/20261129T004558Z/` (project snapshot + SD research tree).
The source archive was read-only; this tree is a selection, not a complete copy.

**Baseline C is the conservative configuration. Layer 1 and Layer 2a were
executed on the maintainer's unit on 2026-11-28; they are single-unit results,
not a general authorization.** Phase 9 (open-source completeness) added raw
data, tools, agent reports and a sibling-model exchange pack, but **no new
hardware validation**. Nothing here authorizes a register write, EFI/ACPI/
BIOS/EC change, or a reboot on another unit.

English reading guide: [`SUMMARY.en.md`](SUMMARY.en.md).

## Evidence levels

L1 observed · L2 source/spec + multi-source · L3 local inference · L4 excluded/not verified.
VOID and NOT EXECUTED labels are preserved. See `evidence/EVIDENCE-LEVELS.md` and
`errata/ERRATA-20261129.md`.

## Published files

| Public path | Archive source | Action | Level | Note |
|---|---|---|---|---|
| `research/phase9/` | (generated) | rewrite | L1–L4 | Phase 9 consolidations: ACPI/GPIO, BIOS/cross-model, open questions, macOS port, tools audit |
| `research/thunder/` | `snapshot/SD-gpe-diag/thunder-research/` | rewrite | L1–L3 | Early THUNDER notes + redacted Linux captures + `CORRECTIONS.md` |
| `research/agents/phase1-6/` | `snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/` | rewrite | L1–L3 | Raw agent reports (15 files), not independently verified |
| `research/history/` | `snapshot/Hackintosh-Diagnostics/` | rewrite | L2–L3 | Early plans/audits, superseded; kept for failure history |
| `research/phase9/phase8-agents/` | local Phase 8 records | rewrite | L3 | Deployment/observability/red-team reasoning |
| `research/prompts/` | E3B/phase briefs | rewrite | n/a | Historical AI-agent prompts; not instructions |
| `research/phase8/PHASE8-REPORT.md` | (generated) | rewrite | L3/L4 | Phase 8 single-unit hardware validation: probe, Layer 1, Layer 2a; limits recorded |
| `evidence/phase8/README.md` | (generated) | rewrite | L3/L4 index | Phase 8 evidence index and hashes |
| `evidence/phase8/PROBE-RESULT.md` | (generated) | rewrite | L3 | Zero-write `_STA` oracle result |
| `evidence/phase8/LAYER1-RESULT.md` | (generated) | rewrite | L3/L4 | Layer 1 `E4RS=0x00` and resume |
| `evidence/phase8/LAYER2A-RESULT.md` | (generated) | rewrite | L3/L4 | Layer 2a (OEM `_L6F`) no-storm result |
| `evidence/phase8/layer2a-gpe-sample.csv` | (generated) | rewrite | L3 raw | 386-point ACPI counter sample (Layer 2a, 20:45:36–20:56:25) |
| `evidence/phase8/acpi-devices-*.csv` | (generated) | rewrite | L3 raw | Filtered ACPI device tables (`_STA`/`_UID`/name) |
| `evidence/linux-0452/` | `snapshot/SD-gpe-diag/gpe-diag-20261128-045218.tar.gz` | rewrite | L1 | 04:52 negative capture (storm not reproduced); redacted text extracts |
| `evidence/macos/` | `snapshot/SD-gpe-diag/phase3/sources/` | rewrite | L1 | macOS runtime/pmset/SD logs, redacted |
| `evidence/gpio/` | `snapshot/SD-gpe-diag/e3b3-…/capture/` | rewrite | L1 raw | pinctrl/GPIO captures, redacted |
| `data/linux/` | derived from THUNDER `04_acpi_int`/timelines | rewrite | L1 raw | GPE snapshot, samples, storm/long timelines |
| `tools/` | self-developed scripts | rewrite | n/a | Read-only probes, sanitizer, ESP template, ACPI helpers |
| `exchange/soimy-20261128/` | (generated) | rewrite | L1–L3 | Chinese sibling-model exchange pack |
| `experiments/phase8-zero-write-probe/README.md` | (generated) | rewrite | L3 | Zero-write probe purpose/result |
| `experiments/phase8-zero-write-probe/SSDT-P8PROBE.dsl` | (generated) | rewrite | L3 | Probe ASL source |
| `experiments/phase8-zero-write-probe/SSDT-P8PROBE.aml` | (generated) | rewrite | L3 | Probe AML (489 B) |
| `audits/DATA-AUDIT-phase5-A.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/A-data-audit.md` | copy | L1 audit | E3b-3 raw-data integrity audit (66/66) |
| `audits/REDTEAM-final-17.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/17-MAIN-REDTEAM.md` | copy | L2 audit | Main-agent final red team (supplementary) |
| `audits/REDTEAM-phase2-G.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/G-redteam.md` | copy | L2 audit | Independent red team, round 2 |
| `audits/REDTEAM-phase2-H2.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/H2-redteam.md` | copy | L2 audit | H2 red team; NO-GO for B1 |
| `audits/REDTEAM-phase3-J3.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/J3-redteam.md` | copy | L2 audit | Phase 3 red team |
| `audits/REDTEAM-phase4-F.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/F-redteam.md` | copy | L2 audit | Phase 4 red team; PASS read-only |
| `audits/REDTEAM-phase5-H.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/H-independent-redteam.md` | copy | L2 audit | Phase 5 independent red team |
| `audits/SCRIPT-AUDIT-STATUS-phase4.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/SCRIPT-AUDIT-STATUS.md` | copy | L2 audit | Phase 4 script audit status |
| `audits/SCRIPT-AUDIT-e3b-Fv2.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/F-e3b-script-audit-v2.md` | copy | L2 audit | E3b probe script audit v2 |
| `audits/SCRIPT-AUDIT-e3b2-Fv2.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/F-e3b2-script-audit-v2.md` | copy | L2 audit | E3b-2 probe script audit v2 |
| `errata/ERRATA-20261129.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/ERRATA-20261129.md` | copy | L1 meta | Freeze-time errata; supersedes specific PIN-IDENTITY claims |
| `evidence/EVIDENCE-LEVELS.md` | (generated) | rewrite | n/a | L1-L4 definitions used by the archive |
| `evidence/acpi/DSDT-EXCERPTS.md` | (generated) | excerpt | L1 raw | Targeted DSDT/SSDT5 method excerpts only; no full table |
| `evidence/acpi/TABLE-HASHES.txt` | (generated) | excerpt | L1 raw | ACPI table SHA256 list; MSDM line omitted |
| `evidence/usb/06CB-00D4-descriptors.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/run/capture/usb-06cb_00d4.txt` | copy | L1 raw | USB descriptors; device serial redacted |
| `experiments/e2-e3/E2E3_SUMMARY.md` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/E2E3_SUMMARY.md` | copy | L1 observations + L2 inference | Contemporaneous E2/E3 summary; root-cause wording partly superseded |
| `experiments/e2-e3/SOURCE-SHA256SUMS.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/SHA256SUMS` | copy | L1 meta | Original bundle checksum list (34 entries); some console logs/tools not republished |
| `experiments/e2-e3/compare_A_vs_B.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/compare_A_vs_B.txt` | copy | L1 raw | E3 A vs B comparison |
| `experiments/e2-e3/compare_A_vs_C.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/compare_A_vs_C.txt` | copy | L1 raw | E3 A vs C comparison |
| `experiments/e2-e3/gpe-results/A-inserted/e3.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/A-inserted/e3.json` | copy | L1 raw | E2/E3 A-inserted raw output |
| `experiments/e2-e3/gpe-results/A-inserted/e3.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt` | copy | L1 raw | E2/E3 A-inserted raw output |
| `experiments/e2-e3/gpe-results/A-inserted/gpe6E_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/A-inserted/gpe6E_raw_start.txt` | copy | L1 raw | E2/E3 A-inserted raw output |
| `experiments/e2-e3/gpe-results/A-inserted/gpe6F_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/A-inserted/gpe6F_raw_start.txt` | copy | L1 raw | E2/E3 A-inserted raw output |
| `experiments/e2-e3/gpe-results/A-inserted/samples.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/A-inserted/samples.csv` | copy | L1 raw | E2/E3 A-inserted raw output |
| `experiments/e2-e3/gpe-results/A-inserted/summary.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/A-inserted/summary.txt` | copy | L1 raw | E2/E3 A-inserted raw output |
| `experiments/e2-e3/gpe-results/B-removed/e3.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/B-removed/e3.json` | copy | L1 raw | E2/E3 B-removed raw output |
| `experiments/e2-e3/gpe-results/B-removed/e3.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/B-removed/e3.txt` | copy | L1 raw | E2/E3 B-removed raw output |
| `experiments/e2-e3/gpe-results/B-removed/gpe6E_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/B-removed/gpe6E_raw_start.txt` | copy | L1 raw | E2/E3 B-removed raw output |
| `experiments/e2-e3/gpe-results/B-removed/gpe6F_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/B-removed/gpe6F_raw_start.txt` | copy | L1 raw | E2/E3 B-removed raw output |
| `experiments/e2-e3/gpe-results/B-removed/samples.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/B-removed/samples.csv` | copy | L1 raw | E2/E3 B-removed raw output |
| `experiments/e2-e3/gpe-results/B-removed/summary.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/B-removed/summary.txt` | copy | L1 raw | E2/E3 B-removed raw output |
| `experiments/e2-e3/gpe-results/C-returned/e3.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/C-returned/e3.json` | copy | L1 raw | E2/E3 C-returned raw output |
| `experiments/e2-e3/gpe-results/C-returned/e3.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/C-returned/e3.txt` | copy | L1 raw | E2/E3 C-returned raw output |
| `experiments/e2-e3/gpe-results/C-returned/gpe6E_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/C-returned/gpe6E_raw_start.txt` | copy | L1 raw | E2/E3 C-returned raw output |
| `experiments/e2-e3/gpe-results/C-returned/gpe6F_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/C-returned/gpe6F_raw_start.txt` | copy | L1 raw | E2/E3 C-returned raw output |
| `experiments/e2-e3/gpe-results/C-returned/samples.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/C-returned/samples.csv` | copy | L1 raw | E2/E3 C-returned raw output |
| `experiments/e2-e3/gpe-results/C-returned/summary.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/C-returned/summary.txt` | copy | L1 raw | E2/E3 C-returned raw output |
| `experiments/e2-e3/gpe-results/smoke/e3.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/smoke/e3.json` | copy | L1 raw | E2/E3 smoke raw output |
| `experiments/e2-e3/gpe-results/smoke/e3.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/smoke/e3.txt` | copy | L1 raw | E2/E3 smoke raw output |
| `experiments/e2-e3/gpe-results/smoke/gpe6E_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/smoke/gpe6E_raw_start.txt` | copy | L1 raw | E2/E3 smoke raw output |
| `experiments/e2-e3/gpe-results/smoke/gpe6F_raw_start.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/smoke/gpe6F_raw_start.txt` | copy | L1 raw | E2/E3 smoke raw output |
| `experiments/e2-e3/gpe-results/smoke/samples.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/smoke/samples.csv` | copy | L1 raw | E2/E3 smoke raw output |
| `experiments/e2-e3/gpe-results/smoke/summary.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e2e3-20261128-082059/gpe-results/smoke/summary.txt` | copy | L1 raw | E2/E3 smoke raw output |
| `experiments/e2-e3/scripts/gpe_e2_three_phase.sh` | `<ARCHIVE>/snapshot/SD-gpe-diag/gpe_e2_three_phase.sh` | copy | L1 tool | Our read-only Python/shell tool; MIT |
| `experiments/e2-e3/scripts/gpe_e3_compare.py` | `<ARCHIVE>/snapshot/SD-gpe-diag/gpe_e3_compare.py` | copy | L1 tool | Our read-only Python/shell tool; MIT |
| `experiments/e2-e3/scripts/gpe_e3_probe.py` | `<ARCHIVE>/snapshot/SD-gpe-diag/gpe_e3_probe.py` | copy | L1 tool | Our read-only Python/shell tool; MIT |
| `experiments/e2-e3/scripts/gpe_sampler.py` | `<ARCHIVE>/snapshot/SD-gpe-diag/gpe_sampler.py` | copy | L1 tool | Our read-only Python/shell tool; MIT |
| `experiments/e3b/E3B-LINUX-HANDOFF.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/E3B-LINUX-HANDOFF.md` | copy | L3 design | E3b-1 Linux handoff; script not executed per 05-GNVS-DEVICE-MAPPING |
| `experiments/e3b/e3b_gnvs_probe.py` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b_gnvs_probe.py` | copy | L1 tool | Our read-only GNVS probe; NOT EXECUTED per Phase 1 report |
| `experiments/e3b2/E3B2-LINUX-HANDOFF.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/E3B2-LINUX-HANDOFF.md` | copy | L3 design | E3b-2 handoff; one read-only run executed |
| `experiments/e3b2/SHA256SUMS.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/SHA256SUMS.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/cmdline.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/cmdline.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/e3b-gnvs/e3b.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/e3b-gnvs/e3b.json` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/e3b-gnvs/e3b.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/e3b-gnvs/e3b.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/e3b-pad/e3b.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/e3b-pad/e3b.json` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/e3b-pad/e3b.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/e3b-pad/e3b.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/e3b-plan/e3b.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/e3b-plan/e3b.json` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/e3b-plan/e3b.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/e3b-plan/e3b.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/e3b2_readonly_probe.py` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b2_readonly_probe.py` | copy | L1 tool | Our read-only probe; MIT; audited F v2 |
| `experiments/e3b2/int34c5-resources.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/int34c5-resources.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/iomem.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/iomem.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/lsblk.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/lsblk.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/script-sha256.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/script-sha256.txt` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b2/t3-full-stdout.log` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b-20261128-102154/t3-full-stdout.log` | copy | L1 raw/L1 meta | E3b-2 read-only GNVS/PADCFG run (2026-11-28 10:21) |
| `experiments/e3b3/PIN-IDENTITY.md` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/PIN-IDENTITY.md` | copy | L1 raw (known errors) | Contains 5 errors + 2 wording issues; read with errata/ERRATA-20261129.md |
| `experiments/e3b3/PLAN-causal-experiment.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/E-causal-experiment-design.md` | copy | L3 design | Causal experiment design; NOT EXECUTED; execution NO-GO |
| `experiments/e3b3/PLAN-linux-stage2.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/E-linux-plan-v2.md` | copy | L3 design | Stage 2 plan; executed once read-only |
| `experiments/e3b3/SHA256SUMS.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/SHA256SUMS.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/STAGE2-LINUX-HANDOFF.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/STAGE2-LINUX-HANDOFF.md` | copy | L3 design | Stage 2 one-boot handoff; executed as E3b-3 |
| `experiments/e3b3/boot_id.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/boot_id.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/cmdline.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/cmdline.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/e3b3_readonly_probe.py` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3_readonly_probe.py` | copy | L1 tool | Our read-only probe; MIT; UNAUDITED header retained as historical label |
| `experiments/e3b3/fingerprint-VOID-markers-not-visible/e3b3.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/fingerprint-VOID-markers-not-visible/e3b3.json` | copy | L1 raw/L1 meta | VOID: manual label, not machine state; preserved for completeness |
| `experiments/e3b3/fingerprint-VOID-markers-not-visible/e3b3.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/fingerprint-VOID-markers-not-visible/e3b3.txt` | copy | L1 raw/L1 meta | VOID: manual label, not machine state; preserved for completeness |
| `experiments/e3b3/fingerprint-VOID-markers-not-visible/samples/sample-fingerprint.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/fingerprint-VOID-markers-not-visible/samples/sample-fingerprint.csv` | copy | L1 raw/L1 meta | VOID: manual label, not machine state; preserved for completeness |
| `experiments/e3b3/fingerprint/e3b3.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/fingerprint/e3b3.json` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/fingerprint/e3b3.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/fingerprint/e3b3.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/fingerprint/samples/sample-fingerprint.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/fingerprint/samples/sample-fingerprint.csv` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/iomem.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/iomem.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/lsblk.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/lsblk.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/plan/e3b3-plan.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/plan/e3b3-plan.json` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/plan/e3b3-plan.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/plan/e3b3-plan.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/run/e3b3.json` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/run/e3b3.json` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/run/e3b3.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/run/e3b3.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/run/samples/sample-baseline.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/run/samples/sample-baseline.csv` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/run/samples/sample-pch.csv` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/run/samples/sample-pch.csv` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `experiments/e3b3/script-sha256.txt` | `<ARCHIVE>/snapshot/SD-gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/script-sha256.txt` | copy | L1 raw/L1 meta | E3b-3 read-only run (2026-11-28 23:33) |
| `research/architecture/02-GPIO-MAPPING.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/02-GPIO-MAPPING.md` | copy | L2 synthesis | GPIO mapping across Intel/Linux/ACPI numbering |
| `research/architecture/03-ACPI-CALL-CHAIN.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/03-ACPI-CALL-CHAIN.md` | copy | L2 synthesis | ACPI/AML call chain; actual boot values |
| `research/architecture/04-INTERRUPT-MECHANISM.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/04-INTERRUPT-MECHANISM.md` | copy | L2 synthesis | GPE count/register semantics |
| `research/architecture/05-GNVS-DEVICE-MAPPING.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/05-GNVS-DEVICE-MAPPING.md` | copy | L1/L2 synthesis | GNVS board-device mapping |
| `research/architecture/BASELINE-C.md` | (generated) | rewrite | L1 derived | Baseline C technical description without plist, from PROJECT-FROZEN and FIX-DESIGN |
| `research/architecture/C-gpio-routing-audit.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/C-gpio-routing-audit.md` | copy | L1/L3 analysis | E4/E16 register and routing audit |
| `research/architecture/D-macos-precise-mask.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/D-macos-precise-mask.md` | copy | L2/L3 design | macOS precise-mask design; design only |
| `research/architecture/F-macos-layered-design-v2.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/F-macos-layered-design-v2.md` | copy | L2/L3 design | Layered macOS design v2; NO-GO for deployment |
| `research/architecture/H3-runtime-consumers.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/H3-runtime-consumers.md` | copy | L2/L3 analysis | Runtime ACPI consumers and descriptor parse |
| `research/compatibility/A-fingerprint.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/A-fingerprint.md` | copy | L1/L3 analysis | Fingerprint USB WBDI identity |
| `research/compatibility/A3-board-identity.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/A3-board-identity.md` | copy | L1/L2 analysis | Board identity from SMBIOS/BIOS strings |
| `research/compatibility/B-soimy-audit.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/B-soimy-audit.md` | copy | L2 analysis | Sibling repository audit (text, MIT attribution) |
| `research/compatibility/B3-schematic-boardview.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/B3-schematic-boardview.md` | copy | L3 analysis | Schematic/boardview search; no public net name |
| `research/compatibility/C-compat-matrix.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/C-compat-matrix.md` | copy | L2/L3 analysis | HR/HS compatibility matrix |
| `research/compatibility/C3-sibling-configs.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/C3-sibling-configs.md` | copy | L2/L3 analysis | Sibling G83/HS config analysis |
| `research/compatibility/D-physical-net-review.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/D-physical-net-review.md` | copy | L3 analysis | Physical-net re-review; candidates L3 |
| `research/compatibility/D3-windows-drivers.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/D3-windows-drivers.md` | copy | L2 analysis | Windows driver inventory; no E4 consumer |
| `research/compatibility/F2-bios-root-cause.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/F2-bios-root-cause.md` | copy | L2/L3 analysis | BIOS root-cause investigation (text only) |
| `research/compatibility/F3-intel-pinmap.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/F3-intel-pinmap.md` | copy | L2 analysis | Intel TGL-LP pin map decode |
| `research/compatibility/G3-public-cases.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/G3-public-cases.md` | copy | L2/L3 analysis | Public cases and sibling reports |
| `research/phase1/00-EXECUTIVE-SUMMARY.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/00-EXECUTIVE-SUMMARY.md` | copy | L1-L3 synthesis | Round-2 + Phase 3/5 executive summary; supersedes next-step order |
| `research/phase1/01-EVIDENCE-INVENTORY.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/01-EVIDENCE-INVENTORY.md` | copy | L1-L3 synthesis | Evidence inventory; E2/E3/E3b raw provenance |
| `research/phase1/06-ROOT-CAUSE-AUDIT.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/06-ROOT-CAUSE-AUDIT.md` | copy | L1-L3 synthesis | Four-level root-cause audit; mechanism L2, pad identity L3 |
| `research/phase2/07-REPAIR-OPTIONS.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/07-REPAIR-OPTIONS.md` | copy | L2/L3 design | Repair options; B1 NO-GO after round 2 |
| `research/phase2/08-SAFETY-AND-ROLLBACK.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/08-SAFETY-AND-ROLLBACK.md` | copy | L2/L3 design | Safety and rollback audit; no writes performed |
| `research/phase2/09-VALIDATION-PLAN.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/09-VALIDATION-PLAN.md` | copy | L2/L3 design | Validation plan; design only, not executed |
| `research/phase2/11-NEXT-ACTION.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/11-NEXT-ACTION.md` | copy | L2/L3 design | Next-action summary at Phase 2 closure |
| `research/phase3/CANDIDATE-TABLE.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/CANDIDATE-TABLE.md` | copy | L2/L3 table | Phase 3 candidate table |
| `research/phase3/E3-bios-init.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/E3-bios-init.md` | copy | L1-L3 analysis | BIOS GPIO init investigation (text only) |
| `research/phase3/EVIDENCE-INDEX.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/EVIDENCE-INDEX.md` | copy | L1 index | Phase 3 evidence index |
| `research/phase3/I3-experiment-value.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/I3-experiment-value.md` | copy | L2/L3 analysis | Experiment-value review; E3b-2 not default |
| `research/phase3/PHASE3-REPORT.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase3/PHASE3-REPORT.md` | copy | L1-L3 synthesis | Phase 3 synthesis; 10/10 reports landed |
| `research/phase4/00-STAGE0-FINAL.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/00-STAGE0-FINAL.md` | copy | L1-L3 synthesis | Stage 0 closeout; fingerprint identity and C cost |
| `research/phase4/PHASE4-REPORT.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase4/PHASE4-REPORT.md` | copy | L1-L3 synthesis | Phase 4 synthesis; C remains baseline |
| `research/phase5/B-gpe-pause-analysis.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/B-gpe-pause-analysis.md` | copy | L1-L3 analysis | 5.499 s GPE pause analysis; M1/M2 unresolved |
| `research/phase5/CANDIDATE-TABLE.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md` | copy | L3 table | Physical-net candidate table; all candidates L3 |
| `research/phase5/DECISION-MATRIX.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/DECISION-MATRIX.md` | copy | L1-L3 decision | Route x capability gates; C GO, all else NO-GO |
| `research/phase5/EVIDENCE-INDEX.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/EVIDENCE-INDEX.md` | copy | L1 index | Phase 5 evidence index |
| `research/phase5/PHASE5-REPORT.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md` | copy | L1-L3 synthesis | Phase 5 synthesis; E3b-3 audit, causal closure, design v2 |
| `research/phase6/13-E3B-COMPREHENSIVE-AUDIT.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/13-E3B-COMPREHENSIVE-AUDIT.md` | copy | L1-L3 synthesis | Final comprehensive audit (36 KB) |
| `research/phase6/14-NEXT-EXPERIMENT-PLAN.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/14-NEXT-EXPERIMENT-PLAN.md` | copy | L3 design | NOT EXECUTED experiment plan; superseded by Phase 5 NEXT-ACTION |
| `research/phase6/ARCHIVE-INFO.md` | `<ARCHIVE>/ARCHIVE-INFO.txt` | copy | L1 meta | Archive root metadata; copied to .md, paths redacted |
| `research/phase6/PROJECT-FROZEN.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/PROJECT-FROZEN.md` | copy | L1 meta | Phase 6 freeze record and archive inventory |
| `research/phase6/RESUME-HERE.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/RESUME-HERE.md` | copy | L1-L3 synthesis | Freeze/resume entry point; superseded claims are marked in ERRATA |
| `research/recovery/G-recovery-rollback-plan.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/G-recovery-rollback-plan.md` | copy | L2/L3 design | Recovery/rollback plan; C recoverability <= R1- |
| `research/recovery/NEXT-ACTION.md` | `<ARCHIVE>/snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/phase5/NEXT-ACTION.md` | copy | L1/L2 | Single next action: bootable hash-verified C USB |
| `research/REDACTION.md` | (generated) | rewrite | n/a | Redaction rules and exceptions |
| `research/recovery/README.md` | (generated) | rewrite | n/a | Recovery-gap summary |
| `experiments/README.md` | (generated) | rewrite | n/a | Experiment layout and status labels |
| `experiments/e2-e3/README.md` | (generated) | rewrite | n/a | E2/E3 reading note |
| `experiments/e3b3/README.md` | (generated) | rewrite | n/a | E3b-3 status, VOID/errata pointers |
| `experiments/e3b3/VOID-NOTE.md` | (generated) | rewrite | n/a | VOID label explanation |
| `experiments/e3b3/PIN-IDENTITY.ERRATA.md` | (generated) | rewrite | n/a | PIN-IDENTITY citation warning |
| `experiments/e3b3/SHA256SUMS.public.txt` | (generated) | rewrite | n/a | E3b-3 manifest with MSDM line removed |
| `audits/README.md` | (generated) | rewrite | n/a | Audit scope note |
| `errata/README.md` | (generated) | rewrite | n/a | Errata reading note |
| `evidence/README.md` | (generated) | rewrite | n/a | Evidence scope note |
| `experiments/LICENSE` | (generated) | rewrite | n/a | MIT license for our scripts |
| `manifests/README.md` | (generated) | rewrite | n/a | Manifest/action definitions |
| `manifests/redact.py` | (generated) | rewrite | n/a | Redaction helper |
| `manifests/verify_manifest.py` | (generated) | rewrite | n/a | Hash + token verifier |
| `agents/F-PUBLIC-RESEARCH-ARCHIVE.md` | (generated) | rewrite | n/a | Selection, redaction and reproduction report (outside `research/`) |
| `research/INDEX.md` | (generated) | rewrite | n/a | This index |
| `manifests/PUBLIC-FILES.tsv` | (generated) | rewrite | n/a | Machine-readable list (self-excluded from its own rows) |
| `audits/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `errata/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `evidence/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `evidence/acpi/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `evidence/usb/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e2-e3/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e2-e3/gpe-results/A-inserted/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e2-e3/gpe-results/B-removed/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e2-e3/gpe-results/C-returned/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e2-e3/gpe-results/smoke/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e2-e3/scripts/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b2/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b2/e3b-gnvs/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b2/e3b-pad/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b2/e3b-plan/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/fingerprint/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/fingerprint-VOID-markers-not-visible/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/fingerprint-VOID-markers-not-visible/samples/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/fingerprint/samples/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/plan/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/run/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `experiments/e3b3/run/samples/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/architecture/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/compatibility/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/phase1/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/phase2/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/phase3/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/phase4/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/phase5/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/phase6/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |
| `research/recovery/SOURCE.md` | (generated) | rewrite | L1 meta | Per-directory provenance and hashes |

## Not published

| Source path / category | Reason |
|---|---|
| Full EFI trees (`Backups/`, `Builds/`, `Baseline-Working-Display/`, `Sources/`, `Downloads/`) | Full EFI, binaries, third-party kexts/drivers, machine identity |
| All `config.plist` copies (`cfg-*.plist`, `Backups/**/config.plist`, sibling `g83hs-config.plist`, phase4 cloned source) | PlatformInfo/serials/MLB/ROM; third-party plist |
| Full ioreg / SysReport dumps (`Captures/`) | Machine serials/UUIDs, USB serials, local paths; selected redacted macOS logs are in `evidence/macos/` |
| BIOS binaries and dumps (`BIOS/`, `*.bin`, DMI `DataV*.bin`) | Binary firmware; not redistributable |
| ACPI binary tables (`run/acpi/*`, `thunder-research/raw/acpi/tables/*`, dynamic SSDTs) | Binary tables; MSDM contains activation material |
| `pkg-inspect/` binaries | Third-party/pkg binaries |
| Third-party source/tools (`Tools/`, `.upstream/`, `phase3/sources/g83hs-efi/`, `phase4/sources/soimy-*`) | License/redistribution; no third-party source is copied |
| `phase3/sources/PL_G83_Jp_r01.pdf` | Third-party service document |
| `thunder-research/acpi/` and `raw/acpi/tables/` | Full OEM ACPI tables/binaries; notes and redacted Linux captures are in `research/thunder/` |
| `agents/scratch/` (except C2) | Unselected scratch scripts; C2 helpers are published in `tools/acpi/c2/` |
| Unselected early agent drafts | 15 substantive reports are published in `research/agents/phase1-6/`; the rest were superseded or duplicate |
| Unselected operational handoffs | Sanitized briefs/prompts are in `research/prompts/`; operational handoffs are not research records |
| `PROGRESS.md`, `HANDOFF.md` operational logs | Operational, not research records; plans/designs are in `research/history/` and `research/phase9/failed-asl/` |
| `gpe-diag-20261128-045218.tar.gz` | Compressed bundle (contains ACPI binaries and raw dumps) |
| `phase5/raw-data/` | Duplicate of the SD E3b/E3b-3 bundles already published selectively |
| `e2e3/gpeA.log`, `bc.log`, `e3b3` pinctrl dumps, `run/acpi/*` | Console/sysfs dumps; redundant with CSV/JSON or too raw |
| `Backups/internal-pre-l6fmask-20261127-1827.plist` | Root-only, unreadable at archive time (`root:staff`, mode 700) |

## Reproduction and limitations

- Copy rows marked `copy` from the archive, then run `manifests/redact.py`; rows marked
  `excerpt`/`rewrite` are regenerated from the cited line ranges/hashes.
- `manifests/PUBLIC-FILES.tsv` is the machine-readable list; `manifests/verify_manifest.py`
  re-hashes it and scans for leftover tokens.
- Known gaps: root-only plist; Intel TGL-LP PDFs absent (citations kept, not the PDFs);
  one absolute symlink makes the archive not fully self-contained; no bootable C medium.

See `agents/F-PUBLIC-RESEARCH-ARCHIVE.md` for selection criteria and the redaction report.
