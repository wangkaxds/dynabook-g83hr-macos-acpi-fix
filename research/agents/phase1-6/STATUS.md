# Agent Status — E3b investigation

> Main-agent tracker. Each agent owns a distinct report; no agent may modify raw data, EFI, ACPI, or hardware.

| Agent | Role | Session ID | Output | Status |
|---|---|---|---|---|
| A | Intel TGL-LP GPIO mapping | `ses_ddea41d60ffeZqLbhdCEAQqzBS` | `agents/A-gpio-mapping.md` | **completed** (SHA256 `00aacc02d7738eb852df9255b66f10554facb1b426ece32a43653ca09a02cd75`, 409 lines) |
| B | ACPI/AML call chain | `ses_ddea41d60ffdhOzSRRrVFh5ue1` | `agents/B-acpi-call-chain.md` | **completed** (SHA256 `047f5449974ca8410a5945c76f7b3421a962e6d121d0e139660b15516a407633`, 385 lines) |
| C | Interrupt/register semantics | `ses_ddea41d48ffe5raciMt5LeFbRF` | `agents/C-interrupt-mechanism.md` | **completed** (SHA256 `4a423fbb5e9cb9e4af42a366ed8b99f02c1707bda3543fb435ffe9c7164906db`, 520 lines) |
| D | GNVS / board device mapping | `ses_ddea41d46ffdR24GyamwZJWkMs` | `agents/D-gnvs-device-mapping.md` + `scripts/e3b_gnvs_probe.py` | **completed** (report `a8e7d5d7…`; original script `243a882b…`, patched `97caf41e…`; **not executed**) |
| E | Repair options | `ses_ddea41d46ffcUN2yuHClogsHXl` | `agents/E-repair-options.md` | **completed** (SHA256 `757660e2a4574d475ff8f86f4ed9f95ef6a55b5b6b4d75694ee6264f9eb6df3a`, 419 lines) |
| F | Safety / performance / functional audit | `ses_ddea41d45ffeRt4acPaMP6gI09` | `agents/F-safety-validation.md` | **completed** (SHA256 `494e89ce170aecd6a99d7dc60cb631e629873b961e8947d587c66e3e85e8bd85`, 739 lines) |
| F (follow-up) | Audit D's E3b script (original) | same session | `agents/F-e3b-script-audit.md` | **completed** (SHA256 `91777794f79f0332eb00811c825abb989555151561a1a8c31ef7044e19f77d33`) |
| F (v2) | Re-audit patched E3b script | same session | `agents/F-e3b-script-audit-v2.md` | **completed** (SHA256 `5a38ff8a77f3cdcb63b0c9ee2228e2f6005d0c4c17f8b9f928368e740d412684`); `--read-pad` read-only **APPROVED** |
| G | Independent red team | `ses_ddea41d42ffe03b2iyyOY8Bg0e` | `agents/G-redteam.md` | **completed** (SHA256 `8f36d7e21d6a0d2945654008bb15a367dc27f88500b03d4befe0cc0f758e4e15`, 14 KB) |

## Round 2 (E3b data integration)

| Agent | Role | Session ID | Output | Status |
|---|---|---|---|---|
| A2 | Register decode audit | `ses_dde47841bffeEwd4IFCRHHNbaW` | `agents/A2-register-decode-audit.md` | report landed (35 KB; structurally complete; agent final-message quota error) |
| B2 | Data reliability audit | `ses_dde47841affeHHf2KsoOsvcBMJ` | `agents/B2-data-reliability-audit.md` | report landed (78 KB; structurally complete; quota error at final message) |
| C2 | ACPI reference trace | `ses_dde47840afferYh2Ll4hZsD6Zt` | `agents/C2-acpi-reference-trace.md` | report landed (35 KB; ends with “报告结束”; quota error at final message) |
| D2 | Physical identity | `ses_dde478407ffdC37G2cEaTl7rLN` | `agents/D2-physical-identity.md` | report landed (51 KB; structurally complete; quota error at final message) |
| E2b | Causal chain audit | `ses_dde478407ffcg42beRB3kEEaX6` | `agents/E3b-causal-chain-audit.md` | report landed (57 KB; structurally complete; quota error at final message) |
| F2 | BIOS root cause | `ses_dde478407ffbzeOsiLpURxxyK7` | `agents/F2-bios-root-cause.md` | report landed (45 KB; structurally complete; quota error at final message) |
| G2 | Repair design | `ses_dde478402ffex0UZFiMF3dI3Ff` | `agents/G2-repair-design.md` | report landed (61 KB; structurally complete; quota error at final message) |
| H2 | Red team | `ses_ddd5c3252ffeJkb044yJLuLHxQ` | `agents/H2-redteam.md` | **completed (restart)** (SHA256 `9ef1cb71c1c27b6c6d6fee15ca9032316f1eca5c0430f91b4aade64e37ad7197`, 1016 lines); NO-GO for B1; main-agent `17-MAIN-REDTEAM.md` is supplementary, not H2 |
| F v2 | Re-audit final E3b2 script | `ses_ddd5c3251ffeKnTOD9PpQ8WoFL` | `agents/F-e3b2-script-audit-v2.md` | **completed** (SHA256 `efb19da7940090d7302d26a5e1503b199c2b6fce5c7700e11c6e6c9fabc6be86`); current script `e9271d38…`; YES for one read-only run; exact-`/dev` outdir caveat |

Round-2 shared facts: `agents/E3B-ROUND2-BRIEF.md`. Raw data: `raw-data/e3b-20261128-102154/` (12/12 verified).

## Phase 5 (E3b-3 audit, causal closure, macOS design v2)

| Agent | Role | Session ID | Output | Status |
|---|---|---|---|---|
| A | Raw-data / experiment integrity audit | `ses_ddb5d84ebffeIbR5XObTNWCU72` | `phase5/A-data-audit.md` | **completed** (SHA256 `2427e9a8…`, 689 lines) |
| B | PCH 5.5 s GPE pause analysis | `ses_ddb5d84eaffeFfCmqPdn5RtZGp` | `phase5/B-gpe-pause-analysis.md` | **completed after one revision** (SHA256 `a022d42f…`) |
| C | E4/E16 register & routing audit | `ses_ddb5d84cdffeoCu15lZRnUy7CE` | `phase5/C-gpio-routing-audit.md` | **completed after one revision** (SHA256 `9584feb5…`, 819 lines) |
| D | Physical net re-review | `ses_ddb5d84b8ffeGEfg2Ude3odHuM` | `phase5/D-physical-net-review.md` | **completed** (SHA256 `0b6f9f33…`) |
| E | Causal experiment design | `ses_ddb5d84b7ffejYWyxJ6wRZZf9u` | `phase5/E-causal-experiment-design.md` | **completed** (SHA256 `46f00dd2…`); design GO / execution NO-GO |
| F | macOS Layer 1/2/3 v2 | `ses_ddb5d8491ffefx8HAAz4007wBf` | `phase5/F-macos-layered-design-v2.md` | **completed after one revision** (SHA256 `43fde420…`) |
| G | Recovery / rollback plan | `ses_ddb5d8484ffeqHZOP6xtHG5DAO` | `phase5/G-recovery-rollback-plan.md` | **completed** (SHA256 `d0f62db1…`); C recoverability ≤ R1- |
| H | Independent red team | `ses_ddb5d8483ffeKQtsDeaxg2gcid` | `phase5/H-independent-redteam.md` | **completed** (SHA256 `1277ee1c…`); C GO, all else NO-GO |

Phase-5 notes:

- **8/8 reports landed.** B/C/F revised after first submission; final hashes are in
  `phase5/SHA256SUMS.txt`. H audited the A/D/E/G finals but wrote before B/C/F landed; its
  Layer-1 critique targets phase-4 D, not F v2 (noted in `PHASE5-REPORT.md` §3).
- **No hardware writes** by any agent; no EFI/ACPI/BIOS/EC/NVRAM change; no reboot/Linux.
- **Authorization note:** the DSH-3 Linux run performed **2×15 s** fingerprint presses
  (VOID + formal) while the authorization was an optional single 15 s press. No writes; recorded
  by A §9 and `PHASE5-REPORT.md` Q1.
- Raw data (66/66, 44/44, 3/3, 2/2, VOID 3/3) is under
  `phase5/raw-data/e3b3-600969b7-20261128T233316Z/`; it was not modified (tree digest
  `ce2aba63…c23716` before/after A's audit).

## Safety boundary for all agents

- Read-only: no hardware register writes, no GPIO/ACPI changes, no EFI/BIOS changes.
- No reboot/shutdown; no V8.90/REA/Ghidra resumption.
- Only write under `E3B-INVESTIGATION/agents/` (D may also write `scripts/e3b_gnvs_probe.py`).
- Do not modify `<SD_VOLUME>/gpe-diag/e2e3-20261128-082059` or its copy.
- Evidence levels: Level 1 observed, Level 2 high-confidence inference, Level 3 hypothesis, Level 4 excluded/not supported.
