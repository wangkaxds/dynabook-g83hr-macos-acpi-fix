# 00 — Executive Summary (round 2 + phase 3 + phase 5)

> Phase-3 report: `phase3/PHASE3-REPORT.md`; phase-4: `phase4/PHASE4-REPORT.md`;
> phase-5: `phase5/PHASE5-REPORT.md`. **Phase 5 supersedes the next-step order in §6.**
> C remains the deployable baseline; B1 is still NO-GO.
>
> **Phase-5 changes (E3b-3 + causal closure + recovery audit):**
> - E3b-3 is clean (66/66, 44/44, 3/3, 2/2; SD↔workspace 67/67). The 5 s pause is real but is
>   **channel gating** (PCH `GPE0_EN.0x6F=0`, `gpe6F` frozen **5.499 s**) while E4 stays high;
>   it is **not** "E4 stopped". M1 (`kacpid_wq`) vs M2 (GPE enable reference) is unresolved.
> - `MISCCFG DW0/1/2=2/3/4` is a real Intel field; "`dw2=4` vs `GEI2=5`" is **not** a proven
>   contradiction (cross-boot, different encoding, `GPIO_CFG.DW2` unread). E4 is unaffected.
> - E16 is a potential **single-edge** second storm source; `STS=0` is not safety.
> - Fingerprint press is **inconclusive** (no marker); `usb_candidate_bound` is the generic
>   USB driver, not a fingerprint function driver.
> - **The real blocker is recovery:** no bootable medium equals C (SD is pre-C `92ce1a52…`;
>   the C `469ccc87…` backup has no `EFI/BOOT`). C recoverability ≤ **R1-**.
> - **Next single action:** build a bootable, hash-verified C USB and drill it — not more
>   sampling. See `phase5/NEXT-ACTION.md`.

> Read-only. No hardware register write, no EFI/ACPI/BIOS change, no SSDT install, no reboot.
> Stable macOS config `469ccc87…` remains the baseline.
> Full report: `13-E3B-COMPREHENSIVE-AUDIT.md`.

## 1. The finding

The 0x6F storm is an **orphan ACPI GPIO GPE**, not a device handler problem.

- Firmware configures **GPP_E_4** (group 14, pin 4, GPIO 324, Linux pin 230) as:
  - `PMODE=0` (GPIO), input (`TXDIS=1`, `RXDIS=0`),
  - `RXEVCFG=level`, `RXINV=0` (active high), `ROUTE_SCI=1`,
  - no internal pull (`PADCFG1.PULL=0`),
  - `HOSTSW_OWN` bit4=0 → ACPI/firmware-owned.
- `GPI_GPE_STS=0x14` (bit4=1), `GPI_GPE_EN=0x10010` (bit4=1, bit16=1).
- **No static ACPI consumer found**: 0 DSL/literal AML hits; `PINR` 30 pairs 0; `_L6F/AL6F`
  handles four other pads. C2's AML GPIO-descriptor parser used the wrong tag (`0x8E` is
  SerialBus; correct tag is `0x8C`); H3's correct `0x8C` parse found 25 descriptors (13 Io/12 Int), no static 324. Runtime
  AML/SMM/EC consumers are not fully excluded.
- `0x6F` is the Intel 2-tier GPIO GPE master; after ACPICA clears the PCH status,
  the GPIO `(STS & GEN)` re-asserts. The **352/s is the OS/ACPICA dispatch loop**, not the
  hardware signal frequency.
- The pad is high (`PADCFG0.RX=1`), but **continuous high vs one-time latch is not yet
  distinguished**; E3b is a single sample.
- **“No driver can claim it” is false**: `HOSTSW_OWN` bit4=0 is ACPI-owned, but Linux
  `intel_gpio_request_enable()` checks `PAD_OWN`, not HOSTSW; `PAD_OWN=0` (host domain)
  allows a raw GPIO request. Only the GPIO IRQ path is rejected in ACPI mode. No owner was
  observed; T2 must check `gpioinfo`/pinctrl.

## 2. Corrections to earlier documents

- `GPDI=GPP_B_20` (touchpad IRQ), **not** `g14p4`. The old “GPDI=g14p4” guess is wrong.
- `GFPI=GPP_E_3` (fingerprint IRQ); `GPLI=GPP_E_17` (**touch-panel IRQ**, TPL1); `GPLR=GPP_E_6`
  (touch-panel power/reset); none is E4. **C3 correction: TPL1 is a touch-panel controller
  (Atmel/Elan/N-trig/Wacom), not TrackPoint.**
- `PADCFG1=0x30` is **INTSEL=48**, not a pull setting.
- `PAD_OWN=0` is **host domain (not CSME)**, not ACPI ownership; `HOSTSW_OWN` bit4=0 is the
  ACPI ownership proof.
- `FPTT=0` disables the ACPI SPI fingerprint device, but the **physical clickpad fingerprint
  sensor is present** (Stage 0); `GFPI=E3` remains set. `TPLT=0` (no touch panel) yet
  `GPLI=E17`: firmware GNVS/GPIO tables are **not device-presence-conditional**.
- The manual `0xFFFFFFFF` is **unresolved**: exact command/address/width/boot were searched
  for and not recovered. Only the E2E3 summary note remains; “strict devmem” is unproven
  (H2: strict `/dev/mem` normally returns `-EPERM`, not all-ones). Do not use it as evidence
  for or against C; a method comparison is still pending.

## 3. Physical identity

Chip-side identity is certain; board net is **unknown (L3)**.

- **L4 excluded**: touchpad IRQ, TPL1 touch-panel IRQ/reset, BT, WWAN, SD reader,
  EC/lid/AC, USB-C PD, ACPI-described fingerprint IRQ, native SATA function.
- **Stage 0 facts:** the clickpad fingerprint is a **Synaptics USB WBDI `06CB:00D4`** on
  xHCI HS07/port 7; macOS enumerates but has no driver. ACPI `FPTT=0`/`FPNT _STA=0` disables
  the separate **SPI** fingerprint path (`GFPI=E3`/`GFPS`), not the USB sensor. No SIM slot
  (WWAN module/wiring unconfirmed).
- **L3 candidates (F-corrected):** touchscreen detect (`TPNLDT-P3N`, no touch panel; shape
  match) ≈ fingerprint-FFC detect/wake sideband (USB sensor, E4 is not its IRQ/reset/power;
  presence ≠ E4) > smart-card detect (`SCRMDL-P3N`/CN2170) > SATA_DEVSLP_0 residual/strap/NC.
- No public schematic/boardview; no 8.90 ACPI/SPI dump; no Windows GPIO trace.
- Do not name the net from `SATA_DEVSLP_0` alone; do not treat GNVS zero hits as “no device”.

## 4. Root-cause degree

| Layer | Level |
|---|---|
| Orphan ACPI GPIO GPE / missing handler | **L2** |
| Firmware GNVS/GPIO table not SKU-trimmed | **L2** |
| Physical board net and exact BIOS table entry | **L3** |
| BIOS 8.90 fix / exact code line | **L4/unknown** |

## 5. Repair decision

| Option | Verdict |
|---|---|
| C — current global `_L6F→XL6F` | **Keep as baseline**; safe/reversible; suppresses all 0x6F |
| B1 — `GEN0(0x000E0004)` only | Mechanism valid; **NO-GO now** |
| D — `CAGS` handler | Only if stale/transient; persistent high re-latches |
| A — pad/BIOS root fix | Needs boardview/BIOS table; not safe now |

**B1 blockers:**

1. **GPP_E_16** (`GEN` bit16=1, `STS`=0, ACPI-owned, no handler): B1 re-enables 0x6F;
   preserving bit16 is necessary but not sufficient.
2. B1's **net wake change vs C** is unproven: C already suppresses 0x6F, so E4 wake is
   already lost; B1 may restore other 0x6F wake but the net list is unmeasured.
3. `GEN` write/lock semantics unproven; `PADCFGLOCK/TX` not read.
4. **S0ix resume** (and S3 if available) may rewrite GEN; wrapper re-clear unproven.
5. #20 `GGPE 0x6F→0x69` is dead only for the four renamed `_PRW`; other `PPRW` consumers
   still call `GGPE`, so #20 can change their fallback. B1 must remove #20 and trace all.
6. No exact-cell control (wrapper without GEN0) on macOS.
7. macOS is not Linux ACPICA; auto-enable/dispatch may differ, so the wrapper may never run.
8. If GEN0 is locked/no-op/partial, 0x6F is enabled but E4 remains; a failed B1 can be worse
   than C. Any B1 write, including a no-op T4a probe, is **NO-GO** now.

Old `GEN0(PSW2)` / `SSDT-G83-GEN0.dsl` is **obsolete and a regression risk**; PSW2 is
GPP_F_4 with STS/GEN=0, and the old SSDT also defines `_L6F` (can re-enable 0x6F). Do not install.

**C cost is not proven zero, but the 14:20 SD test narrows it.** macOS reports `Last wake
source = GPE 0x6e (EC), GPE 0x6f`, while the halt-armed set is `0x69/0x6d/0x6e` (no 0x6F).
`pmset -g log` shows **113 RTC/Maintenance DarkWakes, 3 PWRB/UserActivity Wakes, 0 GPE
lines, 0 hibernate/standby transitions**. In the user's test, manual sleep lasted **59 s in
S0ix Deep Idle** (not hibernate); no DarkWake occurred; the SD card enumerated only after
wake; wake reason was `PWRB/UserActivity`. `ioreg` confirms the SD reader is **Realtek
RTS522A at `.../RP08@1c0000/PXSX@0`**; C renames RP08 `_PRW`, so the non-wake is
**consistent** with C, but not proof: macOS may not support SD-insert wake at all, and a
control with `_PRW` restored is missing. **TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power,
and Wi-Fi stability are untested**; `_L6F` is a community TB-hotplug path and `L6FHPME` is
disabled. Do not assume zero cost.

## 6. Next steps (phase-3 order)

1. **Stage 0 (zero cost):** user answered: fingerprint present, no SIM slot, no Windows
   install, BT/USB/SD read-write normal, manual wake works, no black screen; C + manual sleep
   + SD insert → no auto-wake, but **not attributed to C**. `pmset` shows 59 s S0ix Deep Idle
   (not hibernate), no DarkWake, SD enumerated after wake, `PWRB/UserActivity` wake. **C cost
   is not proven zero:** TB4 hotplug/wake, Wi-Fi stability/wake, WWAN wake, and sleep power
   are **untested** (`_L6F` is a TB-hotplug path; `L6FHPME` disabled). `/dev/mem`
   command/time is **unknown** after searching workspace/DSH/shell/opencode records.
   Remaining: whether SD/RP/TB4/WiFi/WWAN wake is needed; a control with RP08 `_PRW`
   restored is needed to prove C's cost.
2. **Stage 1 (public): complete.** A3–J3 landed; no public source names the board net;
   G83/HS GEN0 works on Linux but is not this G83/HR; BIOS 8.90 is not a fix.
3. **Stage 2 (conditional):** only if the user still wants B1/precise repair, run **one**
   consolidated read-only Tier A Linux boot: `--plan-only` → 30 s baseline → optional
   read-only `devmem` controls (REVID/PADBAR/MISCCFG/PADCFGLOCK/GPI_IS/IE) → optional
   4×10 s interaction; no S3, no 6 phases, no 10 kHz, no writes. Record `boot_id`.
4. **Stage 3 (NO-GO):** B1 write, BIOS 8.90 flash, disassembly, or SSDT install needs
   separate authorization, full ESP + USB backup, and closure of E16/wake/S0ix-resume/macOS/
   failure-rollback.

## 7. Agent status (honest)

- Round-2 roles A2–H2: **8 reports landed**. A2–G2 were written before a provider quota
  error at completion; H2 completed on restart (`9ef1cb71…`); F v2 completed (`efb19da7…`).
  Use them as drafts for cross-audit, not as “all agent processes returned normally.”
- **H2 red team: completed** `agents/H2-redteam.md` (1016 lines; B1 NO-GO); main-agent
  `17-MAIN-REDTEAM.md` is supplementary, not H2.
- **F script v2: completed** `agents/F-e3b2-script-audit-v2.md` (SHA256 `efb19da7…`);
  current script `e9271d38…` is **YES** for one read-only run; only an exact-`/dev`
  outdir name-guard caveat (use `<LINUX_OUT>/...`).
- **Phase 3: 10/10 reports landed** (A3–J3). Key changes: board-name corrections (A3),
  no boardview (B3), `TPL1` touch-panel correction (C3), no Windows consumer (D3),
  encrypted CAB/8.90 not a fix (E3), TGL-LP pin map (F3), G83/HS GEN0 case (G3),
  25 descriptors/no static 324 (H3), E3b-2 value review (I3), independent NO-GO (J3).
- No hardware writes; no EFI/ACPI/BIOS/SSDT changes; no reboot.
