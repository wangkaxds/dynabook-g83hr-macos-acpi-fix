# Phase 3 — Shared brief (A–J)

> Read-only, macOS-side research. No hardware write, no reboot, no Linux entry, no EFI/config/SSDT/BIOS/EC change.
> This is a shared brief, not a conclusion. Verify every fact you use; do not treat A2–G2 as authority.

## 1. Goal

Determine the real physical purpose and root cause of the GPP_E_4 / GPE 0x6F storm on this
Dynabook G83/HR, ideally preserving normal hardware. If a root fix is not feasible, design a
safe, precise, reversible workaround. C is the stable baseline; there is no emergency.

## 2. Existing verified facts (L1/L2)

- E3b raw: `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`; 12/12 SHA256 OK.
- DSDT `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`;
  BIOS 8.60 (2023-07-19); TGL-LP i7-1165G7; SMBIOS Type 1 Product `dynabook G83/HR`;
  SMBIOS Version `A6G9HREAD521` (sales config); SMBIOS SKU `PCR10N` (VCCI/platform
  Part No); baseboard `A010D/0001`; PCB family `FCRYSY*` (exact HR revision unknown).
- GPP_E_4: group 14, pin 4, GPIO 324, Linux pin 230; `PADCFG0=0x00080102`,
  `PADCFG1=0x30`, `STS=0x14`, `GEN=0x10010`, `HOSTSW_OWN=0x2080` (bit4=0 ACPI),
  `PAD_OWN=0` (host domain, not CSME).
- GNVS: `GFPS=0`, `GFPI=GPP_E_3`, `WBBR=GPP_C_10`, `GBTK=GPP_B_4`, `GBTI=0`,
  `GPDI=GPP_B_20`, `GPLI=GPP_E_17`; whole-region `0x000E0004` scan 0; `PINR` 30 pairs 0.
- No static DSL/literal AML reference to GPP_E_4; `_L6F/AL6F` handles four other pads.
- EC `_GPE=0x6E`; 0x6E residual is separate from 0x6F.
- 352/s is the Linux ACPICA/OS dispatch loop; level vs latch is unresolved.
- Physical board net is unknown (L3); B1 is NO-GO; C is the baseline.

## 3. H2 corrections that must be inherited

1. `PADBAR` (community +0x00C) expected `0x700`; `0xA70` is `GPCL[14][2]` GPP_E PADCFG
   offset. Target `PADCFG0=0xFD6A0AB0` remains correct.
2. ACPI GPIO Connection tag is `0x8C`; `0x8D` PinFunction; `0x8E` SerialBus.
   C2's AML descriptor parser used the wrong tag; its DSL/byte conclusions stand, but the
   descriptor-layer evidence must be re-derived. Correct `0x8C` parse: 17 descriptors
   (11 Int/6 Io), no static 324.
3. `HOSTSW_OWN=0` is ACPI-owned, but Linux `intel_gpio_request_enable()` checks `PAD_OWN`,
   not HOSTSW; `PAD_OWN=0` (host domain) allows raw GPIO request. Only GPIO IRQ is rejected.
   “No driver can claim” is false; no owner was observed.
4. E3 A/B/C are not independent; their JSON is identical except label/time.
5. PCH GPE0 STS/EN 0x6F was not directly read; `gpe6F` counter only proves `STS&EN` at detect.
6. B1 (including no-op T4a) is NO-GO: E16, GEN write/lock, S3 rewrite, macOS ACPI
   interpreter, failure rollback, #20 confounder.

## 4. Rules

- Evidence levels: **L1** observed (file/line/URL/byte), **L2** high-confidence (multi-source),
  **L3** hypothesis (state falsifier), **L4** excluded (state test).
- Every claim needs a source: local path + line, URL + access date, or raw data.
- Distinguish “no evidence found” from “proved absent.”
- Do not use unverified sibling models as identical boards.
- Do not buy docs, bypass access controls, or run unknown executables.
- Downloads: only public, read-only; no BIOS updater execution; no flashing.
- No hardware writes, no reboot, no Linux boot, no EFI/config/SSDT changes.
- Write only your own report under `E3B-INVESTIGATION/phase3/`. Do not modify other reports.
- If a route is exhausted, record the blocker and stop; do not pad.
- Report sources and access dates. Do not fabricate commands, files, or reverse-engineering.

## 5. Agent reports

| Agent | File | Role |
|---|---|---|
| A | `A3-board-identity.md` | board manufacturing/part/PCB IDs, ODM, revisions |
| B | `B3-schematic-boardview.md` | schematic/boardview/repair docs, net names |
| C | `C3-sibling-configs.md` | G83 siblings, config differences, optional parts |
| D | `D3-windows-drivers.md` | Dynabook Windows drivers, INF/ACPI/GPIO consumers |
| E | `E3-bios-init.md` | 8.60/8.90 GPIO init tables, GPE enable source |
| F | `F3-intel-pinmap.md` | TGL-LP package pin, native/alternate functions, GPE semantics |
| G | `G3-public-cases.md` | public GPE/GPIO storm cases, fixes |
| H | `H3-runtime-consumers.md` | runtime ACPI/GPIO/OS interpreter consumers |
| I | `I3-experiment-value.md` | E3b-2 value/cost review, better experiment design |
| J | `J3-redteam.md` | independent red team of phase-3 evidence/conclusions |

## 6. Current references

- `13-E3B-COMPREHENSIVE-AUDIT.md` — integrated round-2 report.
- `00-EXECUTIVE-SUMMARY.md`; `11-NEXT-ACTION.md`; `01-EVIDENCE-INVENTORY.md`.
- `agents/H2-redteam.md`; `agents/F-e3b2-script-audit-v2.md`; `agents/STATUS.md`.
- `E3B2-LINUX-HANDOFF.md`; `scripts/e3b2_readonly_probe.py`.
- Raw: `raw-data/e3b-20261128-102154/`; `raw-data/e2e3-20261128-082059/`.
- ACPI: `Captures/SysReport-20261127-0451/ACPI/`.
- SMBIOS: `Captures/SysReport-20261127-0451/SMBIOS/`.
- Stable config: `Backups/stable-hardmask-20261127-1938/OC/config.plist` (`469ccc87…`).
