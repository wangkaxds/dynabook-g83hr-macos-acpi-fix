# Phase 3 — Dynabook G83/HR GPE 0x6F investigation (final synthesis)

> Read-only. No hardware write, no reboot, no Linux entry, no EFI/config/SSDT/BIOS/EC change.
> This is the main-agent synthesis; individual agent reports live in `phase3/`.
> Status: **10/10 phase-3 reports landed** (A3–J3, final hashes in §14); round-2 A2–G2 remain drafts.

## 1. Executive summary

**Do not make E3b-2 the default next step.** Public/zero-cost evidence should come first.

1. **C is the current stable baseline.** It removes RP03/04/05/08 `_PRW` and `_L6F`; the
   G83/HS sibling EFI (same `A010D/0001` family) uses only the `_PRW` removal and reports
   RP03/04/05 as empty ports, RP08 as the SD reader. If the user does not need SD/RP/TB4/
   Wi-Fi/WWAN wake, C's perceptible cost may be low. **J3/F: this is not proven** — macOS reports `Last wake
   source` including 0x6F, while the halt-armed set is 0x69/0x6d/0x6e. Stage-0 `pmset` now
   shows 113 RTC/Maintenance + 3 PWRB wakes, **zero GPE wake reasons**, and **zero
   hibernate/standby transitions**. The user's 14:20 test was **59 s S0ix Deep Idle**, not
   hibernate; no DarkWake; the SD card enumerated after wake; wake reason was
   `PWRB/UserActivity`. C removes RP08 `_PRW`, so the SD non-wake is consistent with C but
   not proof; a control with `_PRW` restored is still missing. `_L6F` is a community
   Thunderbolt-hotplug path (`L6FHPME` disabled), so TB4 hotplug/wake, Wi-Fi/WWAN wake,
   sleep power, and Wi-Fi stability remain untested; C cost is not proven zero.
2. **A3 board identity:** `PCR10N` is the SMBIOS SKU field / VCCI platform Part No, not a
   PCB number; `A6G9HREAD521` is the Type 1 Version/sales configuration; `A010D/0001` is the
   shared baseboard string; `FCRYSY*` is the PCB family (exact G83/HR revision unknown).
3. **B3:** no public, verifiable schematic/boardview for PCR10N/A010D/FCRYSY; official
   service manuals are connector-level; no public source names GPP_E_4's board net.
4. **G3 public case:** a G83/HS (`A010D/0001`, BIOS 8.90, Linux 7.2.15) repo
   `soimy/dynabook-g83hs-acpi-fix` reports the same `STS=0x14`/`GEN=0x10010`/`PADCFG0`
   mask/`GGPE=0x6F`/`ISME=1` (PADCFG1/HOSTSW/PAD_OWN not published) and a **GEN bit4 clear**
   that drops `gpe6F` 129.29→0/s and restores CPU C3_ACPI 0.23→50.47%; restoring bit4 returns
   to 130.55/s. This strongly supports the B1 mechanism on a sibling, but it is not this
   G83/HR (PCR10N, BIOS 8.60), is Linux-only, and leaves E16/wake/S0ix-resume/macOS unresolved.
   A G83/HU BIOS 8.60 report (~300/s) and a G83/HS macOS EFI (`_PRW` only, no GEN0) also exist.
   BIOS 8.90 is still affected on the sibling, so it is not a fix.
5. **I3:** E3b-2 is a safety gate, not a B1 pass; its script does not cover several controls
   claimed in the old 14-plan; a Linux boot only helps if the user still wants B1/precise
   repair after Stage 0/1.
6. **Stage 0 macOS:** `VoodooGPIO` reports last wake source `GPE 0x6e (EC), GPE 0x6f`;
   halt-armed GPEs are 0x69/0x6d/0x6e; cumulative ACPI counters and 115 sleep/wakes are not
   a current 352/s rate. The 14:20 test was S0ix Deep Idle, not hibernate. Interpretation is L3.
7. **B1 remains NO-GO.** E16, GEN write/lock, S0ix-resume rewrite (S3 if available), macOS
   interpreter, failure rollback, and physical net/wake are unresolved.
8. **D3:** no public G83/HR Windows INF/ACPI ID/driver consumes GPIO 324 or handles 0x6F.
   The Intel GPIO driver owns the controller MMIO window, not the pin; OEM AML `_L6F` is
   the GPE handler, not a Windows driver.
9. **J3:** E3 A/B/C are one static snapshot; only 13 GPCL groups were scanned (5 skipped);
   C's cost is not proven zero; the old `SSDT-G83-GEN0.dsl` is a regression risk because it
   defines `_L6F`.

## 2. Board identity (A3)

| Field | Value | Meaning |
|---|---|---|
| Product | `dynabook G83/HR` | sales series, 2020-11 |
| Type 1 Version | `A6G9HREAD521` | sales configuration/型番 |
| Type 1 SKU | `PCR10N` | VCCI/platform Part No, not PCB |
| Baseboard | `A010D/0001`, `Version A0` | shared DMI baseboard string |
| PCB family | `FCRYSY*` (FCRYSY2/FCRYSY4 candidates) | exact HR revision unknown |
| OEM/design | Dynabook Inc.; DBH Hangzhou (L2) | no external ODM evidence |
| BIOS | 8.60, 2023-07-19; EC 5.20 | 8.90 updater covers G83/HR/HS/HU/HV/GCX83 |

- `A010D/0001` is shared by G83/HR, HS, HU, HV, Portege X30L-J; **not** proof of identical
  PCB revision or population.
- Japanese GCODE list has 3 `MOTHER BOARD ASSY` candidates; EMEA X30L-J has multiple
  `P000...` FRUs; exact HR mapping is unknown.
- The phase-3 brief's earlier “board string PCR10N / SKU A6G9HREAD521” was a field swap;
  A3 corrects it.

## 3. Schematic / boardview (B3)

- No public, verifiable schematic or boardview for PCR10N/A010D/FCRYSY.
- Official X30L-J manual (960-943) and Japanese G83 manual are connector/FRU level only.
- No public document names GPP_E_4's board net; `SATA_DEVSLP_0` is the SoC default NF1 name.
- Badcaps “specification” pages are auto-generated shells; VinaFix/BiosVip are BIOS dumps.
- Even a `FCRYSY2` boardview would need proof that it matches this `A010D/0001` revision.
- Remaining routes: authorized service/NDA, high-resolution board photos, multimeter/
  continuity (requires disassembly/authorization), cross-SKU comparison. No purchase/bypass.

## 3b. Intel pin mapping (F3)

- GPP_E4: TGL-LP FCBGA1449, ACPI group/pin 14/4, ACPI GPIO 324, Linux pin 230,
  EDK2 `0x090E0004`, coreboot global pad 247.
- NF1 `SATA_DEVSLP_0` is a PCH **open-drain output**; the native function is not active
  (`PMODE=0`, `TXDIS=1`, input). `SATA_DEVSLP_0` is a mux/default name, not a board net.
- `PADCFG1=0x30` is the hardware reset default: `TERM=0` (no pull), `INTSEL=48` (RO).
  It is not a BIOS pull/ownership setting.
- F3 vs A2/B2 nuance: Intel TGL-LP Vol2 describes `PAD_OWN` as **2 bits/pad**; Linux
  `PADOWN_BITS=4` is a nibble stride. Pin4's value is 0 either way; the ACPI ownership
  conclusion uses `HOSTSW_OWN` bit4=0.
- GPIO `GPI_GPE_STS` and PCH `GPE0_STS` are sticky W1C; `STS=1` does not prove the pad is
  currently high. Single `RX=1` only favors persistent-high; latch model remains possible.
- `0x6F` is `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER`; F3 maps it to
  `GPE0_STS[127:96].bit15`, the OR of all tier-2 GPIO `sci_wake`. DSDT `GEI=[2,3,5]` vs
  Intel reset `[2,3,4]` is a runtime-unread difference; E4→0x6F only requires group 0xC
  not in the direct set, which both satisfy.
- Consequence: level-high, one-shot latch, and idle-high/active-low polarity error remain
  indistinguishable at the ACPI/PCH layer (L3).

## 4. Sibling configurations (C3)

Known from A3/B3 and public sources:

- `A010D/0001` appears on G83/HR, G83/HS, G83/HU, G83/HV, Portege X30L-J, GCX83/PLE.
- G83/HS Hackintosh EFI (xiananliu) uses RP03/04/05/08 `_PRW`→XPRW and a PWRB `_PRW` for
  EC GPE 0x6E; it has **no** `_L6F` or GPP_E_4 patch. Its comments: RP03/04/05 empty,
  RP08 SD reader, “macOS must not arm their GPIO wake sources.” This is a same-family
  community workaround, not an independent proof for this exact G83/HR revision.
- **C cost (L2/L3):** the sibling `SSDT-G83-RPWAKE.dsl` says RP03/RP04/RP05 are empty
  ports and RP08 is the Realtek SD reader. Removing their `_PRW` therefore likely costs
  **SD reader wake** (and any unused RP wake). But `_L6F` is also a community
  Thunderbolt-hotplug path (`SSDT-G83-L6FHPME` is disabled); C may affect TB4 hotplug/wake,
  and Wi-Fi/WWAN wake, sleep power, and Wi-Fi stability are untested. **C cost is not proven
  zero**; “USB normal” does not test TB4. This is a sibling clue, not a measurement.
- C3 confirms the same board family (`A010D/0001` on HR/HS/HU; GCX83/HS interchange
  evidence; X30L-J overseas sibling), but **not identical PCB revision/population**.
- C3's key correction: `TPL1` is a **touch-panel** controller (Atmel/Elan/N-trig/Wacom),
  not TrackPoint; `GPLI=GPP_E_17` is touch-panel IRQ, `GPLR=GPP_E_6` is touch-panel reset;
  `TPLT=0` means no touch panel. The touchpad is `TPD0`/`GPDI=GPP_B_20`.
- C3's original ranking: touchscreen detect (`TPNLDT-P3N` on X30L-J LCD harness) >
  fingerprint auxiliary > smart-card detect (`SCRMDL-P3N`/CN2170) > board ID/storage strap >
  SATA_DEVSLP name; all L3. **A/F correction:** the physical fingerprint is Synaptics USB
  WBDI `06CB:00D4`, not SPI/I2C; E4 is not its IRQ/reset/power. Presence does not move
  fingerprint to #1; touchscreen detect remains #1 (shape), fingerprint-FFC sideband #2.
  Known devices are L4.
- G83/HR–HV options are nearly the same (touch/fingerprint/LTE/privacy/TB4); differences are
  CPU/vPro, BT version, battery S/L (1× USB4 vs 2× TB4), capacity. “Sibling has option X”
  does not explain E4; the generic multi-SKU firmware table does.

## 5. Windows drivers (D3)

- No public G83/HR Windows package/INF/ACPI ID/interface was found that declares, requests,
  or consumes GPIO 324/GPP_E_4, or registers a driver-level GPE 0x6F handler.
- Official packages include Intel Serial IO GPIO (`INT34C5`) and dynabook System Driver
  (`TOS6208`/`VALZ`); the GPIO driver owns the 64 KiB controller window, but that is not a
  pin consumer. A pin needs an ACPI `GpioIo`/`GpioInt`/`_AEI` client; the local ACPI has no
  324 client.
- The GPE 0x6F handler is OEM AML (`_L6F`), not a Windows driver. Windows `Acpi.sys`
  interprets AML and dispatches GPEs; no public vendor driver interface registers arbitrary
  GPE handlers. “Driver exists” does not mean “this pin is used.”
- Device ACPI resources: TPD0 `GPDI=GPP_B_20`, TPL1 `GPLI=GPP_E_17`, FPNT `GFPI=GPP_E_3`,
  BTH0 `GBTK=GPP_B_4`, EC `_GPE=0x6E`, UCSI EC-backed; none is E4.
- Windows may inherit the same orphan GPE if it auto-enables 0x6F; that is **L3** and was not
  tested. A Windows install/trace would be a separate experiment; no Windows trace is
  available.

## 6. BIOS/firmware (E3)

- The 8.60/8.90 updater is a **Delphi `CabExecutorEx.exe`**, not a firmware image.
  `/10/CAB` is 9,310,208 / 15,070,384 bytes, entropy 8.0, no `MSCF/_FVH/DSDT/SSDT/valid MZ`;
  `/10/OPT` is 224 bytes. Imports include `WinVerifyTrust`/`CryptQueryObject`/
  `CryptMsgGetParam`, but **no** `CryptDecrypt`/`BCrypt*`; no AES S-box/SHA-256 K constants.
  Static decryption is not feasible; no updater execution, no flashing.
- `.text` differs only 3.129% between 8.60 and 8.90; `.rsrc` growth is almost entirely CAB.
  Official release notes have no GPIO/GPE/ACPI/SCI words. No 8.90 DSDT/SSDT/SPI dump.
  G3's G83/HS sibling is on BIOS **8.90 and still affected**, so **8.90 is not a fix**;
  G83/HR 8.90 remains untested (cannot claim either way).
- E3's L2: `PADCFG0=0x00080102` + `PADCFG1=0x30` + `GEN bit4=1` is the standard EDK2
  `GpioIntSci` table output. `GpioSetPadConfig()` writes PADCFG0/1, HOSTSW_OWN, then
  `GPI_GPE_EN` for `GpioIntSci`; pad config and GEN enable are the same table entry.
  `HOSTSW_OWN=0` (`GpioHostOwnAcpi`) and `PAD_OWN=0` pass the host-owned check.
  `OSYS`/`_OSI` affect AML `_CRS`, not PADCFG/GEN; `_PTS/_WAK` do not touch GPIO/GPE.
- Public TGL-U RVP GPIO table has E3/E7/E8/E22/E23, **no E4**; E4 is an OEM board table,
  another SKU table, or FSP default. The exact SKU/board branch is unknown.
- The likely root cause remains a generic GPIO/GNVS table not trimmed per SKU; the exact
  GPP_E_4 entry is not visible without a firmware image/GPIO table.

## 7. Public cases (G3)

Known similar symptoms (HP Omen, XMG, Asrock, generic GPE storms) use `echo disable >
/sys/firmware/acpi/interrupts/gpeXX` or BIOS updates; they are **similar symptoms**, not
proof of the same mechanism. Public examples include HP Omen `gpe6F` storms, XMG Fusion
`gpe6F`, ThinkPad T14p Gen4, ASUS P3605CVA, kernel bug 188331, Intel NUC11TNHi70L,
and generic Fedora/Arch `irq/9-acpi` threads. Same GPE number ≠ same source; only two
public items name GPP_E4/GPIO 324 (G3 below), and one is derived from the other.

**G3 found the closest public cases:**

- `soimy/dynabook-g83hs-acpi-fix`: G83/HS, `A010D/0001`, BIOS 8.90, Linux 7.2.15. Same
  GPP_E4 registers; GEN bit4 clear 129.29→0/s, CPU C3_ACPI 0.23→50.47%; restore 130.55/s.
  This is a sibling, not this G83/HR; Linux-only; no E16/wake/S0ix-resume/macOS.
- `kdjsf049/dynabook-gpe6f-fix`: G83/HU BIOS 8.60 ~300/s; sleep-only mask; derived from the
  G83/HS repo, not independent.
- `xiananliu/g83-11gen-hackintosh-tahoe-efi`: G83/HS macOS EFI uses RP `_PRW`→XPRW and
  S0ixStandby; no GPP_E4 GEN0 and no `_L6F` rename. macOS GEN0 remains unverified.
- BIOS 8.90 on the G83/HS sibling is still affected; **8.90 is not a fix**.

No Dynabook G83/HR case is confirmed yet.

## 7b. Stage 0 — macOS runtime and sleep/SD test (read-only, 2026-11-28)

Sources: `phase3/sources/macos-runtime-note.md`, `macos-gpe-runtime.txt`,
`pmset-custom-20261128.txt`, `pmset-sleep-sd-20261128.txt`,
`macos-disk-sd-20261128.txt`, `macos-pm-kernel-20261128.txt`,
`sd-rp08-ioreg-20261128.txt`; fingerprint identity from `phase4/A-fingerprint.md`.

**User answers (final Stage 0):**

| Item | Status |
|---|---|
| ClickPad fingerprint | **Synaptics USB WBDI `06CB:00D4`** (HS07/port 7); macOS enumerates, no driver. ACPI SPI `FPNT` disabled (`FPTT=0`) |
| SIM / WWAN | No SIM slot; WWAN module/wiring unconfirmed |
| Windows install | None (whole SSD is macOS) |
| BT / USB / SD read-write under C | Normal (user) |
| TB4/USB4 hotplug & wake | **Not tested** (USB data works; hotplug/wake separate) |
| Wi-Fi stability / Wi-Fi wake | **Not tested**; do not mark normal |
| WWAN wake | No SIM slot; module/wiring unknown; **not tested** |
| Wake after sleep | Manual wake works; no black screen observed |
| SD insert auto-wake | Does not wake; **not attributed to C** |
| Sleep power draw | **Not tested** |
| Other functional loss | None obvious reported; not exhaustively tested |

**C cost is not proven zero:** `_L6F` is a community Thunderbolt-hotplug path and
`SSDT-G83-L6FHPME` is disabled; TB4 hotplug/wake is untested. “USB normal” does not test TB4.

C + manual sleep + SD insert → screen stayed off, manual wake required; user suspected
hibernate/deep sleep. That suspicion is resolved below: it was S0ix, not hibernate.

**Actual power settings (`pmset -g custom`):**

| Setting | AC | Battery |
|---|---|---|
| `hibernatemode` | 3 (safe sleep) | 3 |
| `standby` / delays | 1; `standbydelayhigh=86400` (24 h), `standbydelaylow=10800` (3 h) | same |
| `highstandbythreshold` | 50 | 50 |
| `sleep` | 0 (never auto) | 15 min |
| `displaysleep` | 10 min | 5 min |
| `powernap` / `womp` / `proximitywake` | 0 / 0 / 0 | 0 / — / 0 |
| `autopoweroff` | not listed | not listed |

**Actual 14:20 test (L1):**

| Time | Event |
|---|---|
| 14:19:49 | `/dev/disk2` (SD `<SD_LABEL>`) removed — 18 s before sleep |
| 14:20:07 | `Sleep ... 'Software Sleep pid=209' ... 59 secs` |
| 14:20:07 | kernel: `lastSleepType='Deep Idle'`, `hibernateState=0`, `hibernateMode=3` |
| 14:20:14 | `IOPlatformSleepAction -> S0ixStandby`; `ACPI S0 WAKE`; `PWRB (User)` is the last wake reason, **not a new wake** |
| 14:20:14–14:21:01 | no kernel/SD events (S0ix) |
| 14:21:01 | `PMRD: System Wake` |
| 14:21:04 | display on; HID/user-activity path |
| 14:21:05 | disk arbitration creates `/dev/disk2` — SD enumerated **after** wake began |
| 14:21:06 | `Wake from Deep Idle [CDNVA] : due to PWRB/UserActivity Assertion` |

**Interpretation:**

- **Not hibernate (L2).** `hibernatemode 3` is safe sleep (RAM retained, hibernate image as
  fallback). Sleep lasted only 59 s; standby was due after 3 h/24 h, not 59 s. There is
  **no `Wake from Hibernate`**, no actual `Standby`/`Hibernate` line, `hibernateState=0`, and
  `/var/vm/sleepimage` is still timestamped 02:28 (boot), not 14:20. “Deep Idle” here is
  **S0ix**, not S4.
- **No SD-triggered background wake observed (L2).** No `DarkWake` between 14:20:07 and
  14:21:04; the card appeared at 14:21:05, after `System Wake` and display-on. Wake reason is
  `PWRB/UserActivity`, not SD/GPE.
- **C relation (L1/L2 for topology, L3 for causality).** `ioreg` confirms the SD reader is
  **Realtek RTS522A at `IOACPIPlane:/_SB/PC00@0/RP08@1c0000/PXSX@0`**. C has
  RP03/04/05/08 `_PRW→XPRW`, so the RP08 SD reader's PCIe PME wake is intentionally not
  armed. The non-wake is consistent with C, but not proof: macOS may not support SD-insert
  wake even with `_PRW` restored, and the reader only enumerates after wake. A control with
  `_PRW` restored is needed.
- **Current wake pattern (L2):** whole `pmset -g log` has 113 RTC/Maintenance DarkWakes and
  3 PWRB/UserActivity Wakes, **0 GPE lines**, **0 hibernate/standby transitions**. The
  ~5-minute DarkWakes are scheduled maintenance (`mDNSResponder`/`powerd`/
  `GaugingMitigationActions`), not a 352/s storm.
- **Fingerprint identity (A):** the physical sensor is **Synaptics USB WBDI `06CB:00D4`**
  on xHCI `00:14.0` HS07/port 7 (12 Mb/s, vendor-specific, 3 endpoints). macOS enumerates it
  but has no driver. Official G83/HR lists “Synaptics WBF FP Reader”; the service manual
  shows a separate fingerprint FFC. ACPI `FPTT=0`/`FPNT._STA=0` only disables the **SPI**
  fingerprint path; `FPNT` IRQ is `GFPI=E3`, power/reset is `GFPS` output, and it has no
  `_PRW/_DSM`. E4 is not the USB fingerprint's data IRQ/reset/power. A fingerprint-FFC
  detect/wake sideband is only L3 weak; E4 high contradicts a low-active detect. Do not rank
  fingerprint #1; touchscreen detect remains at least as strong.

**Still missing:** a control with RP08 `_PRW` restored (or C disabled) + same sleep/SD insert;
a no-insert control; exact physical insertion time; whether macOS supports SD-insert wake at
all; sleep power draw; Wi-Fi stability. The manual `/dev/mem` command/time that printed
`0xFFFFFFFF` was searched for in workspace/DSH/shell/opencode records and **not recovered**;
only the E2E3 summary note remains, and its “strict devmem” explanation is unproven (H2:
strict `/dev/mem` normally returns `-EPERM`, not all-ones). The command/address/width/boot are
**unknown**, not evidence. No Windows install is available.

## 8. Candidate physical identity

See `phase3/CANDIDATE-TABLE.md`. **F red-team correction:** physical fingerprint presence
is not E4-connectivity evidence; `FPNT` is SPI1, its IRQ is E3, its power/reset is `GFPS`
output, and E4 high contradicts a low-active fingerprint detect. Ranking (all L3):

1. **Touchscreen detect / auxiliary input** (`TPNLDT-P3N` on the X30L-J LCD harness; this
   unit has no touch panel, so a low-active detect would idle high; strongest shape match).
2. **Fingerprint auxiliary net** (physical sensor is Synaptics USB WBDI `06CB:00D4`, not
   SPI/I2C; E4 is not its IRQ/reset/power; only a possible fingerprint-FFC detect/wake
   sideband remains L3).
3. **Smart-card detect / unpopulated CN2170** (`SCRMDL-P3N`; G83/HR has no smart card in
   SMBIOS; no SIM slot, so WWAN is weaker).
4. **SATA_DEVSLP_0 residual / board strap / NC** (default NF1 name only).
5. Other undocumented wake/strap.

L4: touchpad IRQ, TPL1 touch-panel IRQ/reset (not TrackPoint), BT, WWAN (also no SIM slot),
EC/lid/AC, USB-C PD, ACPI-described fingerprint IRQ, native SATA function. The board net
cannot be named from the default pin name or GNVS zero hits.

## 9. Updated causal chain (scope-limited)

```
GPP_E_4: GPIO input, level, active-high, SCI, no pull, RX=1
  → GPI_GPE_STS.bit4=1 (0xFD6A014C=0x14)
  → GPI_GPE_EN.bit4=1 (0xFD6A016C=0x10010)
  → 2-tier GPIO GPE OR → PCH GPE0 0x6F
  → SCI → _L6F → AL6F (no CAGS for E4; CPRT=0)
  → ACPICA clears PCH STS, re-enables → GPIO OR still 1 → repeat (~352/s)
```

Limits: E3 A/B/C are not independent; PCH GPE0 STS/EN not directly read; E16 is
`GEN=1/STS=0`; level vs latch unresolved; no write experiment. H3: the 8
`GPRW(GGPE(...),4)` calls use `PSWP/PSW2/WLWK/WWKP`; OSPM enables shared 0x6F for those
*other* wake pads, and E4 is an extra OR source — this explains “no E4 reference, yet 0x6F
enabled.”

## 10. Red team / evidence limits

- H2/H3: PADBAR=0x700 (not 0xA70); tag `0x8C`; `PAD_OWN=0` host domain; “no driver can
  claim” false; B1 no-op also NO-GO.
- “No static ACPI reference” ≠ no runtime consumer; C2's parser used the wrong tag.
  H3's correct `0x8C` parse found 25 descriptors (13 GpioIo/12 GpioInt), no static 324;
  `_DSM` GpioInt returns pins 20/337, not E4; runtime/SMM/EC/driver consumers remain L3.
  SANV `P0WK..P3WK` is the remaining ACPI data gap; the E3b-2 script does not read SANV.
- Do not promote any single candidate to fact without a board net/continuity/config test.
- **Cross-report corrections:**
  - A3: `PCR10N` is SMBIOS SKU/platform Part No; `A6G9HREAD521` is Type 1 Version/sales
    config. C3/E3 still use the old labels (“board PCR10N”, “SKU A6G9HREAD521”); use A3.
    D3 corrected its header.
  - C3: `TPL1` is a touch-panel controller, not TrackPoint; `GPLI=E17`/`GPLR=E6` are
    touch-panel IRQ/reset. D2's TrackPoint label is wrong.
  - **Stage 0/F red team:** the clickpad fingerprint sensor is physically present, but
    `FPTT=0`/`FPNT _STA=0` only disables the ACPI SPI device. `FPNT` is SPI1 with IRQ
    `GFPI=E3`; `GFPS` is an output; `FPNT` has no `_PRW/_DSM`; E4 is not in `_CRS`.
    Presence ≠ E4 connectivity; do not
    rank fingerprint #1. Touchscreen detect remains at least as strong (both L3).
  - **A (fingerprint):** the physical sensor is **Synaptics USB WBDI `06CB:00D4`**
    (xHCI HS07/port 7), not SPI/I2C. `FPNT` is a separate disabled SPI path with
    `GFPI=E3`/`GFPS`, and has no `_PRW/_DSM`. E4 is not its IRQ/reset/power.
  - **B (soimy):** G3's “soimy README says macOS needs OpenCore” is wrong; the repo has no
    macOS/OpenCore strings—that claim belongs to the derived G83/HU repo A2. Its “raw
    registers” are decoded summaries, not raw dumps.
  - **C (compat):** same raw values only for `STS/GEN/PADCFG0 mask/GGPE/ISME`; PADCFG1/
    HOSTSW/PAD_OWN are not published. DSDT rev `0x20230620` vs `0x20240103`; BIOS 8.60 vs
    8.90. Same pad/mechanism ≠ same net/BIOS/macOS.
  - **Stage 0:** the 14:20 manual sleep was **59 s S0ix Deep Idle**, not hibernate; no
    DarkWake; SD enumerated after wake; wake reason `PWRB/UserActivity`. C's RP08 `_PRW`
    removal is consistent with the non-wake, but a control is missing.
  - H3: H2's 17 `0x8C` descriptors was incomplete; H3 found 25. C2's tag error is confirmed.
  - F3: Intel TGL-LP describes `PAD_OWN` as 2 bits/pad; Linux `PADOWN_BITS=4` is a nibble
    stride. Pin4=0 either way; HOSTSW=0 is the ACPI ownership proof.
  - E3: 8.90 is a Delphi CabExecutor CAB, not a firmware image; no decrypt API; 8.90 sibling
    still affected (G3), so not a fix.
  - G3: public G83/HS GEN0 is same mechanism but not this G83/HR; B1 local remains NO-GO.
  - J3: E3/A/B/C are one static snapshot, not three independent samples; only 13 GPCL groups
    were scanned (5 skipped `sts_off=0xFFFF`); C cost is not proven zero — `pmset` shows no
    GPE wake reason and no 0x6F loop, but TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power,
    and Wi-Fi stability are untested (SD insert did not wake; control missing); old
    `SSDT-G83-GEN0.dsl` is a **regression risk** because it defines `_L6F`; E3b has no
    `boot_id`; `PAD_OWN` width is
    disputed (A2/B2/H2 4-bit vs F3 2-bit) — T1 must read both 0x44 and 0x48 for E16.

## 11. E3b-2 value (I3)

- Script `e9271d38…`: F v2 YES for one read-only run; exact-`/dev` outdir caveat.
- Covers: GPP_E sweep/E16, GPE dword0, method comparison, pinctrl/IRQ/dmesg, 20 Hz sample.
- H3 caveat: `pinmux-pins` uses pin **230**; `gpioinfo` uses line offset **324**. Searching
  324 in `pinmux-pins` is a false negative. `UNCLAIMED`/`unused` only proves no Linux
  pinctrl/gpiolib consumer at sample time, not no ACPI/SMM/EC/firmware consumer.
- Does **not** cover: MISCCFG, PADBAR/REVID, PADCFGLOCK, GPI_IS/IE, `/dev/port`, 0x8C parser,
  SANV. Use optional read-only `devmem` controls or a separately audited delta script.
- It cannot name the physical net; it can only exclude bad cases (E16, consumer, latch,
  method) and strengthen convergence. It does not prove B1 works.
- **G3 public case:** GEN bit4 is writable and effective on a G83/HS sibling (BIOS 8.90,
  Linux); this partially closes the “GEN can be written” blocker, but not E16, wake,
  S0ix-resume, macOS, or failure rollback. It makes a **controlled local GEN0 test** more reasonable,
  not automatically safe.
- **Recommendation:** Stage 0/1 first; use E3b-2 only if the user still wants B1/precise
  repair and Stage 1 cannot decide. Do not run six phases; one consolidated Tier A boot.
  A local GEN0 write is still separate authorization.

## 12. Recommended next action

1. **Stage 0 (zero cost):** answered: fingerprint present; no SIM slot; C + manual sleep +
   SD insert → no wake; sleep was 59 s S0ix Deep Idle, not hibernate; no DarkWake; SD
   enumerated after wake; wake reason `PWRB/UserActivity`. Still open:
   - Do you need SD reader / RP03/04/05 wake? (If not, C's remaining cost may be acceptable.)
   - A control with RP08 `_PRW` restored (or C disabled) + same sleep/SD insert, plus a
     no-insert control, to attribute the non-wake to C.
   - Exact physical SD insertion time and the manual `/dev/mem` command/time.
   - Any Windows install/original drivers; any regression besides SD wake.
2. **Stage 1 (public): complete.** A3–J3 landed. G3 found a same-mechanism G83/HS GEN0
   fix and a G83/HU 8.60 storm; BIOS 8.90 is not a fix. D3 found no Windows consumer;
   B3 found no public boardview. No public source names the net, so a boardview/sibling/
   Windows consumer will not decide it without new material.
3. **Stage 2 (only if needed):** one consolidated read-only Tier A Linux boot:
   `--plan-only` → 30 s baseline → optional read-only `devmem` controls (REVID/PADBAR/
   MISCCFG/PADCFGLOCK/GPI_IS/IE) → optional 4×10 s interaction; no S3, no writes.
   A local GEN0 write is **not** part of Tier A; it needs separate authorization and the
   pre-write checklist.
4. **Stage 3:** B1 only after separate authorization, full ESP + USB test backup,
   E16/level/GEN-lock/S0ix-resume/macOS/failure-rollback closure.

C remains the baseline; B1 is NO-GO.

## 13. Sources

- `phase3/A3-board-identity.md`, `B3-schematic-boardview.md`, `C3-sibling-configs.md`,
  `D3-windows-drivers.md`, `E3-bios-init.md`, `F3-intel-pinmap.md`, `G3-public-cases.md`,
  `H3-runtime-consumers.md`, `I3-experiment-value.md`, `J3-redteam.md`.
- `phase3/CANDIDATE-TABLE.md`, `sources/macos-runtime-note.md`, `sources/g83hs-efi/`.
- `13-E3B-COMPREHENSIVE-AUDIT.md`, `agents/H2-redteam.md`, `agents/F-e3b2-script-audit-v2.md`.
- Full URLs/access dates are in the individual reports.

## 14. Agent reports (final)

**10/10 reports landed:**

| Agent | File | SHA256 |
|---|---|---|
| A3 board identity | `A3-board-identity.md` | `a3d76e9d…` |
| B3 schematic | `B3-schematic-boardview.md` | `130f2b3b…` |
| C3 sibling configs | `C3-sibling-configs.md` | `59e6733a…` |
| D3 Windows drivers | `D3-windows-drivers.md` | `0a35adda…` |
| E3 BIOS init | `E3-bios-init.md` | `8121d1c2…` |
| F3 Intel pinmap | `F3-intel-pinmap.md` | `4c2b3e82…` |
| G3 public cases | `G3-public-cases.md` | `edeeb5e9…` |
| H3 runtime consumers | `H3-runtime-consumers.md` | `5514f59f…` |
| I3 experiment value | `I3-experiment-value.md` | `ac7e0ff7…` |
| J3 red team | `J3-redteam.md` | `948bc2e2…` |

A2–G2 (round 2) had a provider quota error at completion; they remain drafts. H2/F v2 are
complete. The main-agent red team is supplementary, not a substitute for H2/J3.
