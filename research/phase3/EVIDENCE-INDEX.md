# Phase 3 — Evidence index (main agent)

> Read-only. Maintained by the main agent; agents write their own reports under `phase3/`.
> No hardware write, no reboot, no EFI/BIOS/SSDT change.

## 1. Existing verified data

| Item | Path | Integrity / note |
|---|---|---|
| E3b raw | `raw-data/e3b-20261128-102154/` | 12/12 SHA256 OK |
| E2/E3 raw | `raw-data/e2e3-20261128-082059/` | 34/34 SHA256 OK (round 1) |
| DSDT | `Captures/SysReport-20261127-0451/ACPI/DSDT.aml/.dsl` | SHA256 `b97a49fa…b44c` |
| SMBIOS | `Captures/SysReport-20261127-0451/SMBIOS/` | DataV1/V3; SKU `PCR10N`, board `A010D/0001` |
| PCI/ACPI captures | `Captures/SysReport-20261127-0451/` | round-1 source |
| Stable config | `Backups/stable-hardmask-20261127-1938/OC/config.plist` | SHA256 `469ccc87…` |
| BIOS v890 | `BIOS/v890/` | PE + encrypted CAB; no 8.90 ACPI |
| BIOS v860 updater | `agents/scratch/F2/bios_v860.exe` | downloaded, encrypted CAB; no firmware image |
| pmset settings | `phase3/sources/pmset-custom-20261128.txt` | hibernatemode 3, standby 1, delays 24 h/3 h |
| Sleep/SD test | `phase3/sources/pmset-sleep-sd-20261128.txt` | 14:20:07 sleep 59 s, no DarkWake, PWRB wake |
| SD disk timeline | `phase3/sources/macos-disk-sd-20261128.txt` | disk2 removed 14:19:49, created 14:21:05 |
| Kernel PM trace | `phase3/sources/macos-pm-kernel-20261128.txt` | Deep Idle/S0ix, hibernateState=0 |
| SD reader topology | `phase3/sources/sd-rp08-ioreg-20261128.txt` | RTS522A at `RP08@1c0000/PXSX@0` |

## 2. Existing reports and status

| Report | Path | Status |
|---|---|---|
| Integrated audit | `13-E3B-COMPREHENSIVE-AUDIT.md` | final round-2 |
| Executive | `00-EXECUTIVE-SUMMARY.md` | final round-2 |
| Next action | `11-NEXT-ACTION.md` | round-2 |
| Evidence inventory | `01-EVIDENCE-INVENTORY.md` | round-2 |
| H2 red team | `agents/H2-redteam.md` | independent, 1016 lines |
| F v2 script audit | `agents/F-e3b2-script-audit-v2.md` | YES, read-only; exact-`/dev` caveat |
| A2–G2 | `agents/` | drafts; quota error at completion |
| A3–J3 | `phase3/*.md` | **10/10 landed**, final; hashes in `SHA256SUMS.txt` |
| Phase-3 synthesis | `phase3/PHASE3-REPORT.md` | final; 10/10 integrated |
| E3b-2 script | `scripts/e3b2_readonly_probe.py` | `e9271d38…`; not executed |
| E3b-2 handoff | `E3B2-LINUX-HANDOFF.md` | design; no reboot authorized |

## 3. Fixed facts / corrections

- GPP_E_4: group 14, pin 4, GPIO 324, Linux 230; `PADCFG0=0x00080102`,
  `PADCFG1=0x30` (INTSEL 48), `STS=0x14`, `GEN=0x10010`,
  `HOSTSW_OWN=0x2080` (bit4=0 ACPI), `PAD_OWN=0` (host domain, not CSME).
- `PADBAR` expected `0x700`; `0xA70` is `GPCL[14][2]` GPP_E PADCFG group offset.
- **Board identity clue:** `A010D/0001` is reported as the motherboard for G83/HS, G83/HV,
  Portege X30L-J and GCX83/PLE in public HW probes/Geekbench; this is **not** proof that all
  are identical or that G83/HR uses the same revision. Treat as L2/L3 and verify by revision.
  Sources: `https://linux-hardware.org/?id=board:dynabook-a010d-0001` (accessed 2026-11-28);
  Geekbench G83/HS/HV pages (model `A010D/0001`).
- **Official G83 parts list clue:** `PL_G83_Jp_r01.pdf` lists mother-board assemblies
  `A5A0048126L0`, `A5A0048126M0`, `G33C0009Q110`. This proves these FRUs exist for the G83
  family; it does **not** prove which one is in this G83/HR. Source:
  `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/PL_G83_Jp_r01.pdf`.
- **G83/HS sibling EFI clue:** `xiananliu/g83-11gen-hackintosh-tahoe-efi` is a G83/HS
  (TGL i5-1135G7, same `A010D/0001` board) Hackintosh repo. Its config uses the same
  RP03/04/05/08 `_PRW`→XPRW pattern and an EC GPE 0x6E power-button wake SSDT; it does
  **not** contain a `_L6F` or GPP_E_4 patch. This is evidence that the `_PRW` suppression
  pattern is shared, not proof of the same 0x6F mechanism. Its `SSDT-G83-RPWAKE.dsl` comments:
  RP03/RP04/RP05 are empty ports, RP08 hosts the Realtek SD reader, they appear in DarkWake
  reasons, and macOS must not arm their GPIO wake sources. `SSDT-G83-PWRWAKE.dsl` adds a
  PWRB `_PRW` for EC GPE **0x6E** (power button), separate from 0x6F. Local read-only clone:
  `phase3/sources/g83hs-efi/`.
- **macOS runtime (Stage 0):** `VoodooGPIO` reports `Last wake source = "GPE 0x6e (EC),
  GPE 0x6f"`, `Wake GPEs armed during halt = "GPE 0x69, GPE 0x6d, GPE 0x6e (EC)"`,
  `ACPI Statistics = {SciCount=345394, GpeCount=345289, GpeLastDispatched=110}`;
  `pmset` reports `Total Sleep/Wakes ... :115`. See
  `phase3/sources/macos-runtime-note.md`. These are L1 values but L3 interpretation:
  cumulative counters and stale properties; not a current 352/s rate.
- **`/dev/mem` `0xFFFFFFFF`:** exact manual command/time not recovered from workspace,
  DSH, shell history, opencode shell outputs, or the opencode DB. Only
  `raw-data/e2e3-20261128-082059/E2E3_SUMMARY.md:65` notes the all-ones read and calls it
  “strict devmem”; that explanation is unproven (H2: strict `/dev/mem` normally returns
  `-EPERM`, not all-ones). Mark command/address/width/boot **unknown**; do not use as
  evidence.
- **Manual sleep + SD test (2026-11-28 14:20):** `hibernatemode 3`, `standby 1`,
  `standbydelayhigh=86400`, `standbydelaylow=10800`. Sleep lasted **59 s** as
  `S0ixStandby`/`Deep Idle`; no `Wake from Hibernate`, no actual `Standby`/`Hibernate`;
  `hibernateState=0`; `sleepimage` timestamp 02:28. SD `disk2` removed 14:19:49, sleep
  14:20:07, no DarkWake, `System Wake` 14:21:01, disk2 created 14:21:05, final wake
  `PWRB/UserActivity` 14:21:06. So this was **not hibernate**, and there is **no log
  evidence of an SD-triggered background wake**. C removes RP08 `_PRW`, so the non-wake is
  consistent but not proof; a control with `_PRW` restored is missing.
- **Stage-0 functional status (user):** BT/USB/SD read-write normal; manual wake works;
  no wake black screen; no Windows install; no SIM slot; fingerprint = Synaptics USB WBDI
  `06CB:00D4`. TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power draw, and Wi-Fi stability are
  **untested**; SD auto-wake does not work but is **not attributed to C**.
- ACPI GPIO Connection tag `0x8C`; `0x8D` PinFunction; `0x8E` SerialBus.
  C2's descriptor parser tag is wrong; DSL/byte conclusions stand; correct `0x8C` parse
  has no static 324.
- `HOSTSW_OWN=0` ACPI-owned does not prevent a raw GPIO request; Linux checks `PAD_OWN`.
  Only GPIO IRQ is rejected in ACPI mode.
- E3 A/B/C are not independent; identical JSON except label/time.
- PCH GPE0 STS/EN 0x6F not directly read; `gpe6F` sysfs only.
- B1 including no-op T4a: NO-GO.

## 4. Phase-3 answers (A3–J3)

1. **Board identity (A3):** `PCR10N` = SMBIOS SKU/VCCI platform Part No, not PCB;
   `A6G9HREAD521` = Type 1 Version/sales config; `A010D/0001` = shared baseboard string;
   `FCRYSY*` = PCB family (exact HR revision unknown).
2. **Schematic (B3):** no public/verifiable schematic or boardview; official manuals are
   connector-level; no public net name for GPP_E_4.
3. **Sibling/option (C3):** `TPL1` is a touch-panel controller. **A/F-corrected:** the
   physical fingerprint is **Synaptics USB WBDI `06CB:00D4`** on HS07; the ACPI `FPNT` is a
   separate disabled SPI path (`GFPI=E3`, `GFPS` output, no `_PRW/_DSM`). E4 is not its
   IRQ/reset/power; candidates are touchscreen detect (shape) ≈ fingerprint-FFC sideband
   (weak) > smart-card detect > strap/NC; all L3, no named net. No SIM slot; WWAN weaker.
4. **Windows (D3):** no public INF/ACPI ID/driver consumes GPIO 324 or handles 0x6F;
   controller MMIO ownership ≠ pin use; `_L6F` is AML, not a driver.
5. **BIOS (E3):** 8.60/8.90 are encrypted Delphi CABs; `PADCFG0/1+GEN` matches EDK2
   `GpioIntSci`; 8.90 still affected on G83/HS, not a proven fix.
6. **Pin map (F3):** TGL-LP FCBGA1449; ACPI 14/4, GPIO 324, Linux 230; default NF1
   `SATA_DEVSLP_0`; `PADCFG1=0x30` is reset default; `0x6F` = tier-2 GPIO SCI OR.
7. **Public cases (G3):** G83/HS GEN0 case matches mechanism and works on Linux/8.90;
   G83/HU 8.60 storm; no G83/HR public case; macOS EFI has no GEN0.
8. **Runtime (H3):** 25 `0x8C` descriptors, no static 324; no GNVS/PINR/overlay E4;
   SANV not sampled; runtime/SMM/EC consumer remains L3.
9. **E3b-2 value (I3):** not the default; one read-only Tier A boot only if B1 is still
   wanted; script doesn't cover several claimed controls.
10. **Route (J3):** C is the only deployable baseline; B1 NO-GO; Stage 0/1 GO; Stage 2
    conditional; BIOS flash/disassembly NO-GO.
11. **Stage 0 sleep/SD (2026-11-28 14:20):** `hibernatemode 3` safe sleep; 59 s S0ix Deep
    Idle, not hibernate; no DarkWake; SD enumerated after wake; wake `PWRB/UserActivity`.
    C removes RP08 `_PRW`, consistent with no SD wake but not proven; control missing.

## 5. Rules for agents

- L1/L2/L3/L4 labels; source URL + access date; local path/line/offset.
- Do not buy/bypass/run unknown binaries; no BIOS flash; no hardware write/reboot.
- Do not treat sibling boards as identical; do not infer a board net from a native pin name.
- Report blockers and stop; no padding.
- Write only your own `phase3/*.md`.
