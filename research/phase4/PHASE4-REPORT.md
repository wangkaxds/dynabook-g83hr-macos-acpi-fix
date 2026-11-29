# Phase 4 — Stage 0 closeout and precise-fix research (final synthesis)

> Read-only. **C remains installed and is the only deployable baseline.** No hardware
> register write, no EFI/config/SSDT/ACPI/BIOS/EC change, no power-management change, no
> reboot/Linux, no B1/T4a/GEN0/CAGS, no third-party kext installation, no execution of the
> sibling hardware code. Public research, offline code reading, and existing-system
> read-only checks only.
>
> Six independent reports landed: `A-fingerprint.md`, `B-soimy-audit.md`,
> `C-compat-matrix.md`, `D-macos-precise-mask.md`, `E-linux-plan-v2.md`, `F-redteam.md`.
> Stage 0 closeout: `00-STAGE0-FINAL.md`. F's final follow-up audit of A–E/script is
> **PASS (read-only)**; the script is still not authorized to execute. B1 is not relaxed.

## 0. Bottom line

1. **C is still the answer unless the user needs a 0x6F wake that C suppresses.**
   No new evidence makes B1 deployable. C's cost is **not proven zero**: TB4 hotplug/wake,
   Wi-Fi/WWAN wake, sleep power, and Wi-Fi stability are untested; only SD non-wake was
   observed, and it is not attributed to C.
2. **Fingerprint identity is closed**: Synaptics **USB WBDI `06CB:00D4`** on xHCI
   `00:14.0` HS07/port 7. It is not the ACPI SPI `FPNT` path. `FPTT=0`/`FPNT._STA=0` only
   disables that SPI option. **E4 is not the fingerprint data IRQ/reset/power**; a
   fingerprint-FFC detect/wake sideband remains only an L3 weak hypothesis.
3. **The G83/HS repo is the strongest sibling evidence, not a local fix.** Commit
   `60c2af99` is a Linux/configfs/systemd SSDT that clears `GPI_GPE_EN` bit4. Its Python
   guard rejects G83/HR/8.60/DSDT `0x20230620`; its AML guard would pass on local static
   values. That guard split is the most dangerous porting point. It has no macOS, no E16,
   no S3, no wake-loss proof, no full EN snapshot, and an untested sleep ordering race.
4. **macOS precise masking has a lower-risk design direction but no deployable route.**
   The best first test is **C + Darwin-only `_INI` pre-mask without `_L6F`** (Layer 1),
   then OEM `_L6F`/`_PRW` + `_INI` (Layer 2), then a wrapper for resume (Layer 3). All
   require separate authorization and are still blocked by E16, GEN write semantics,
   S0ix resume, macOS ACPICA behavior, and rollback.
5. **One read-only Linux boot is optional, not default.** It can close fingerprint
   transport, GPIO 324 consumer, E16, level/latch, SANV/overlay, PCH GPE0 direct read, and
   `/dev/mem` method comparison; it cannot prove causality or make B1 GO. The script is
   **read-only-audited by F (final PASS)** but **not authorized** to execute without user
   approval; the author still labels it UNAUDITED.
6. **F red team confirms B1 NO-GO.** Its corrections are adopted: fingerprint presence was
   over-ranked; G83/HS success is not local proof; #20 is not globally dead; S0ix resume
   (not S3-only) is the real persistence test; B1's failure mode can be worse than C.

## 1. Stage 0 closeout

Full record: `phase4/00-STAGE0-FINAL.md`.

- 14:20 manual sleep was **59 s S0ix Deep Idle**, not S4 hibernate: `lastSleepType='Deep
  Idle'`, `hibernateState=0`, `IOPlatformSleepAction -> S0ixStandby`, no `Wake from
  Hibernate`, no actual Standby/Hibernate, sleepimage timestamp 02:28.
- SD `disk2` removed 14:19:49; sleep 14:20:07; `System Wake` 14:21:01; SD created 14:21:05;
  wake `PWRB/UserActivity` 14:21:06. No DarkWake; card enumerated after wake began.
- C removes RP08 `_PRW`; ioreg confirms SD reader is **Realtek RTS522A at RP08/PXSX**.
  The non-wake is consistent with C but not proof (macOS may not support SD-insert wake;
  no `_PRW` control).
- User-confirmed: BT/USB/SD read-write normal; manual wake works; no black screen; no
  Windows install; no SIM; fingerprint present. **Sleep power and Wi-Fi stability untested.**
- `/dev/mem` `0xFFFFFFFF` exact command/time was searched for and **not recovered**; only
  the E2E3 summary note remains. “strict devmem” is unproven (H2: strict `/dev/mem`
  normally returns `-EPERM`, not all-ones). Mark it unknown.

## 2. Fingerprint (Agent A)

Report: `phase4/A-fingerprint.md` (SHA256 `a25b2221…`).

| Item | Finding | Level |
|---|---|---|
| Manufacturer | Synaptics, USB VID `06CB` | L1 |
| Model/class | SecurePad-class integrated fingerprint, USB WBDI; exact sensor die unknown | L2/L3 |
| Transport | USB 2.0 FS (12 Mb/s), xHCI `00:14.0` (`8086:A0ED`), HS07/port 7 | **L1** |
| Device node | `IOUSBHostDevice@14700000`, `06CB:00D4`, serial `<USB_SERIAL>`; 1 vendor-specific interface, 3 endpoints, no HID | **L1** |
| macOS usability | USB-level enumerate, but no fingerprint kext/biometric service; `IOUSBHostInterface` has no child driver | L1 |
| `FPTT=0`/`FPNT._STA=0` | Only disables the **ACPI SPI** fingerprint path (FPC/EGIS/VFSI); not “no hardware” | L1/L2 |
| `FPNT` resources | SPI1; `GFPI=E3` (GpioInt level active-low); `GFPS` output; **no `_PRW`/`_DSM`** | L1 |
| Official support | G83/HR Windows page lists “Synaptics WBF FP Reader”; product page says sensor on ClickPad; service manual shows separate fingerprint FFC | L1/L2 |
| E4 role | **L4** for fingerprint data IRQ/reset/power; **L3 weak** for undocumented FFC detect/wake sideband | L3/L4 |

**Correction to Stage 0 ranking:** physical presence does not establish E4 connectivity.
E4 is input/level/active-high/SCI; a low-active fingerprint detect would be low, but E4 is
high. The stronger shape candidate remains **touchscreen detect (`TPNLDT-P3N`)**; fingerprint
sideband is a weak second. Current ranking: touchscreen detect ≈ fingerprint-FFC sideband >
smart-card detect > SATA/strap/NC; all L3.

What would change this: FFC pinout/continuity; a fingerprint-present vs fingerprint-absent
same-SKU E4 comparison; Linux enumeration of the USB device; a fingerprint-FFC pin that
routes to E4. None is available.

## 3. G83/HS code audit (Agent B)

Report: `phase4/B-soimy-audit.md` (SHA256 `92e2e687…`), repo
`soimy/dynabook-g83hs-acpi-fix` @ `60c2af9909e46d0d44caf79f14fbec770bb59c2f`
(2026-11-18, single author, 0 star/0 fork, no raw logs).

**What it actually is:** not a kernel module and not a `_L6F` handler. A Python loader writes
an SSDT into Linux `acpi_configfs`; the AML maps:

```text
E4GR = \LPCB + 0x006A014C, length 0x24
E4ST = +0x00 (STS)
E4ER = +0x20 (EN)
E4EN = +0x20 bit4 (the only write)
E4PR = \LPCB + 0x006A0AB0 (PADCFG0, read-only guard)
```

Guard: `LPCB==0xFD000000`, `GGPE(0x090E0004)==0x6F`, `(PADCFG0 & 0x06BE3F00)==0x00080100`.
It writes `E4EN=0` (disable), logs before/status/after, then removes the configfs table.
`restore` writes `E4EN=1`; it does **not** save/restore the full 32-bit EN snapshot.
`pause` restores bit4=1 before sleep; `resume` clears it after wake; `ExecStopPost=restore`.

**What it proves (L2, sibling/self-report):** on G83/HS 8.90 Linux, GEN bit4 is writable,
readback shows `0x10010→0x10000` (bit16 preserved), `gpe6F` 129.29→0→130.55/s, C3
0.23→50.47%. It is important mechanism/writability evidence.

**What it does not prove:** G83/HR 8.60, local DSDT `0x20230620`, macOS, E16, S3, wake loss,
shared 0x6F consumers, GEN lock/failure/partial write, board net. Its Python guard rejects
local (`G83/HR`, `8.60`, `0x20230620`); its AML guard would pass local static values. **Do not
bypass the Python guard to load the bare AML.**

**Flaws/gaps found:** 32-bit RMW is not atomic; `SIGKILL` has no cleanup; configfs group/
`aml_debug_output` can remain; `cleanup_group` can refuse a corrupted group; no full EN
snapshot; `pause` and the 6F mask have **no ordering constraint** (possible
“bit4=1 + 6F unmasked” window at sleep entry/exit); no E16/S3/macOS/raw log; no
failure injection. G3's “soimy README says macOS needs OpenCore” is **wrong**—the repo has
no macOS/OpenCore/Darwin strings; that claim belongs to the derived G83/HU repo A2.

## 4. Compatibility (Agent C)

Report: `phase4/C-compat-matrix.md` (SHA256 `9413c972…`).

| Dimension | G83/HR local | G83/HS sibling | Verdict |
|---|---|---|---|
| Product / BIOS | G83/HR, 8.60 | G83/HS, 8.90 | **Cannot inherit** |
| Baseboard string | `A010D/0001` | `A010D/0001` | Shared string only; not PCB revision |
| DSDT OEM rev | `0x20230620` | `0x20240103` | **Different table** |
| GPIO base / INT34C5 | `0xFD6A0000` | same guard/window | Directly inheritable |
| E4 identity | group14/pin4, GPIO324, Linux230 | same | Directly inheritable |
| `PADCFG0` mask | `0x00080102 & 0x06BE3F00 = 0x00080100` | same guard value | Directly inheritable |
| `STS` / `GEN` | `0x14` / `0x10010` | same | Same raw value |
| `GGPE` / `ISME` | `0x6F` / 1 | same | Directly inheritable |
| `PADCFG1` / `HOSTSW_OWN` / `PAD_OWN` | `0x30` / `0x2080` / 0 | **not published** | Needs local, cannot assume |
| E16 | `GEN bit16=1`, `STS=0`, PADCFG/OWN unread | bit16=1, uncharacterized | Needs local; cannot inherit safety |
| `_L6F`/`AL6F` | exists, does not serve E4; `CPRT=0` | author says same gap; body not public | Mechanism likely; bytes not proven |
| `_PRW`/GGPE | 8 `GPRW(GGPE(...))`; C renames RP03/04/05/08 | no `_PRW` data | Needs local |
| Sleep | S0ix/S0ixStandby | s2idle | Same family only; S3 unproven |
| macOS/OpenCore | C; no GEN0 | repo has no macOS | **Cannot inherit** |

**Four “same” distinctions:** same register values ≠ same mechanism (mechanism is L2 sibling)
≠ same board net (unknown/L3) ≠ same BIOS table (different) ≠ same macOS behavior (unknown).
The 129.29/s and 352/s are OS dispatch rates; they cannot be extrapolated into each other.
C remains baseline; M1–M9 must pass before any port, M10–M11 need separate write authorization.

## 5. macOS precise masking (Agent D)

Report: `phase4/D-macos-precise-mask.md` (SHA256 `68d94430…`).

**Routes compared:**

| Route | Verdict | Key reason |
|---|---|---|
| C (`_L6F→XL6F`) | **baseline** | Zero storm, reversible; loses all 0x6F events |
| `_L6F` wrapper + `ISME`/`CAGS`/conditional `GEN0` | design only, **not first** | Wrapper existence can auto-enable 0x6F; persistent source re-locks; failure worse than C |
| C + `_INI` pre-mask, no `_L6F` | **Layer 1 recommendation** | `_INI` can run before GPE enable; failure cannot create a storm because no handler |
| OEM `_L6F`/`_PRW` + `_INI` | Layer 2 | Preserves other 0x6F events; requires Layer 1 proof + E16/S0ix gates |
| Layer 2 + wrapper | Layer 3 | Resume/S3 insurance only; not first |
| kext GPE/MMIO | **NO-GO** | Shared orphan GPE, no clean owner, VoodooGPIO race, SIP/kext security |
| pad reconfig / BIOS / EC | **NO-GO** | No board net; may break live device; BIOS 8.90 not a fix |

**Key semantics:** `ISME` reads `STS&GEN`; `CAGS` W1Cs `GPI_GPE_STS` bit4; `GEN0` is a
custom RMW of `GPI_GPE_EN` bit4 (OEM has no GEN-write method). ACPICA auto-enables GPEs that
have `_Lxx`/`_Exx` methods (ACPICA 20160930 is inside AppleACPIPlatform; macOS behavior L3).
`_INI` runs before GPE enable in ACPICA design (L2/L3); `GEN0` cannot fail-safe to C in-band
because `AcpiEvFinishGpe()` rewrites `GPE0_EN`; recovery is delete SSDT/restore C + reboot.
`L6FMASK`/`GPEMASK` are not persistent and `L6FMASK` defines `_L6F` (regression risk).
E16 remains a second potential source; any E4-only wrapper is not E16-safe.

**#20 correction:** `GGPE 0x6F→0x69` is dead only for the four `_PRW` renamed by #16–#19;
other `PPRW` consumers (RP01/RP09/RP21/PXSX) still call `GGPE`. A precise test must remove
#20 and trace every consumer.

**F follow-up says D is design-only and not deployable as written:** the D SSDT only
`External`s `GEN0` without defining it; Layer 2 must disable #20; the `_L6F` wrapper must be
`Serialized`/Mutex, not `NotSerialized` + shared counter; first do a read-only `_INI`
reachability/order test (log only); current backup has only `OC/`, no `EFI/BOOT` or USB test
ESP. D's Layer 1 is a future separately authorized candidate, not a current “GO”.

## 6. Linux read-only plan (Agent E)

Report: `phase4/E-linux-plan-v2.md` (SHA256 `af06510a…`); script
`phase4/scripts/e3b3_readonly_probe.py` (SHA256 `faf81fd7…`; F PASS, author UNAUDITED).

One consolidated boot, only if the user still wants B1/precise repair:

1. `--plan-only`: DSDT hash `b97a49fa…`, `iomem=relaxed`, INT34C5 window, six target
   addresses, NVS/SANV, `boot_id`; no `/dev/mem`/`/dev/port` opened.
2. Main run: ACPI table snapshot, fingerprint enumeration (USB/I2C/SPI/HID/ACPI + driver),
   GPI 324 consumer (`pinctrl` pin 230, `gpioinfo` line 324), 25-pad sweep, E16, SANV,
   `REVID/PADBAR/MISCCFG/PADCFGLOCK/GPI_IS/IE`, method comparison, 30 s baseline, 5 s PCH
   `0x186D/0x187D` sampling.
3. Optional 15 s fingerprint-press phase (no writes).
4. SHA256SUMS, sync, umount, poweroff.

Explicitly **not** included: 10 kHz, S3, 6 phases, any write, install, network, BIOS/Secure
Boot change. The plan is a decision gate, not a B1 GO: it can close runtime consumer,
E16, latch/persistent, SANV/overlay, PCH direct read, and `/dev/mem` anomalies, but cannot
name the board net or prove GEN write/macOS/rollback. If C is acceptable and no 0x6F wake is
needed, skip the boot.

**Script status:** E's DSH prompt and audit checklist are in `E-linux-plan-v2.md`. F final
verdict is **PASS (read-only-audited)** after S1–S6 fixes; the author still labels it
UNAUDITED. It is **not authorized** to execute without user approval. Do not run before that.

## 7. Independent red team (Agent F)

Report: `phase4/F-redteam.md` (SHA256 `97f33e61…`; final follow-up PASS).

Adopted corrections:

- **Fingerprint:** A's USB WBDI finding closes the identity; F is right that physical
  presence is not E4 connectivity. E4 is not fingerprint IRQ/reset/power; touchscreen detect
  remains at least as strong. Do not rank fingerprint #1.
- **G83/HS:** same register values/mechanism only; no same net/BIOS/macOS. DSDT
  `0x20230620` vs `0x20240103`; Python guard rejects local.
- **E16:** still uncharacterized; B1a leaves a second potential source; C suppresses it.
- **S0ix:** actual path is S0ix, not S3; test S0ix resume (and S3 if available). G3's
  sleep test restores before sleep/reapplies after, so it does not prove permanent GEN0.
- **#20:** not globally dead; other `PPRW` consumers still active.
- **B1 design:** `_L6F` NotSerialized/`GATN` race, brittle exact guard, 3-strike permanent
  stop, no `XL6F`, no `CondRefOf`, method-local OperationRegion, dword RMW, over-strict
  readback, no in-band fail-safe; backup only `OC/`, no `EFI/BOOT`/USB test ESP.
- **C cost:** not zero; TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power, Wi-Fi stability
  untested; `_L6F` is a TB-hotplug path; `L6FHPME` disabled.
- **B1:** NO-GO unchanged. C: GO as baseline, with untested items explicit.

F's follow-up found S1–S6; S1–S5 were fixed and S6 was then fully fixed with
`run_tool()`/trusted paths. F final verdict: **PASS (read-only-audited), not authorized to
execute without user approval**. The author still labels the script UNAUDITED; the DSH
prompt/§10.2 hash is `faf81fd7…`.

## 8. Updated causal evidence levels

| Claim | Level | Note |
|---|---|---|
| GPP_E4 = group14/pin4, GPIO324, Linux230; `PADCFG0=0x00080102`, `STS=0x14`, `GEN=0x10010`, `HOSTSW=0x2080`, `PAD_OWN=0` | **L1** | E3b + DSDT/Intel |
| `_L6F` exists but does not serve E4; `AL6F` serves PSWP/WLWK/WWKP/PSW2; `CPRT=0` | **L1** | Local DSDT/SSDT |
| E4 → GPIO 2-tier → shared GPE 0x6F | **L2 mechanism**; local current-source causality **L3** | No same-boot clear-source test; PCH raw unread |
| G83/HS GEN bit4 writable/effective (129.29→0) | **L2 sibling/self-report** | No raw logs/third-party; 8.90/Linux |
| Fingerprint = Synaptics USB WBDI `06CB:00D4` on HS07 | **L1** | macOS USB descriptor + official ID/driver pages |
| E4 = fingerprint data IRQ/reset/power | **L4** | USB transport; FPNT IRQ=E3; GFPS output |
| E4 = fingerprint-FFC detect/wake sideband | **L3 weak** | No FFC pinout/continuity |
| Physical board net | **L3/unknown** | No boardview; sibling also `board_signal_identified:false` |
| E16 future behavior | **L3** | `GEN=1/STS=0`; PADCFG/OWN unread |
| GEN write/lock on local 8.60 | **L3** | Sibling 8.90 only; `PADCFGLOCK/TX` unread |
| macOS precise mask executes | **L3** | ACPICA 20160930 inference; no macOS GEN0 precedent |
| S0ix resume rewrites GEN | **L3** | Not measured |
| C cost zero | **L4/unsupported** | TB4/WiFi/WWAN/sleep power/Wi-Fi untested |

**Causal chain (scope-limited):**

```text
GPP_E4: GPIO input, level, active-high, SCI, no pull, RX=1
  -> GPI_GPE_STS.bit4=1, GPI_GPE_EN.bit4=1
  -> 2-tier GPIO OR -> PCH GPE0 0x6F
  -> SCI -> _L6F -> AL6F (no E4)
  -> ACPICA clears PCH STS, re-enables
  -> GPIO OR still 1 -> ~352/s (OS dispatch rate)
```

The chain is L2 mechanism; “E4 is the only/current physical source” is L3.

## 9. Decision and next actions

**Current decision: C remains; B1 NO-GO; no hardware write.**

1. **If C is acceptable** (no SD/RP/TB4/WiFi/WWAN wake needed): stop at C. Complete the
   untested items first (sleep power, Wi-Fi stability, TB4 hotplug/wake, Wi-Fi/WWAN wake),
   and keep `L6FHPME`/`L6FMASK`/`GPEMASK` disabled.
2. **If B1/precise repair is still wanted:** first run **one** consolidated read-only Linux
   boot only after F's script audit passes; use the DSH prompt in `E-linux-plan-v2.md`,
   record `boot_id`, and do not do S3/writes. Use the results to close E16/consumer/
   latch/SANV/PCH questions.
3. **If a precise macOS test is eventually authorized:** start with **Layer 1** (C +
   Darwin-only `_INI` pre-mask, no `_L6F`), then Layer 2 (OEM `_L6F`/`_PRW` + `_INI`), then
   Layer 3 (wrapper for resume). Each needs a separate authorization, full ESP + USB test
   ESP, and a written rollback. Do not start with a `_L6F` wrapper under C.
4. **Do not:** install the old `SSDT-G83-GEN0.dsl` (PSW2), `L6FMASK`, `GPEMASK`, a kext,
   a BIOS 8.90 update, or bypass the sibling Python guard to load bare AML.
5. **Root fix** still needs boardview/continuity/BIOS GPIO table; current candidates are
   L3 and the fingerprint is not E4.

## 10. Hash table (this synthesis)

| File | SHA256 |
|---|---|
| `phase4/00-STAGE0-FINAL.md` | `aca95a96…` |
| `phase4/PHASE4-BRIEF.md` | `dc01d093…` |
| `phase4/A-fingerprint.md` | `a25b2221…` |
| `phase4/B-soimy-audit.md` | `92e2e687…` |
| `phase4/C-compat-matrix.md` | `9413c972…` |
| `phase4/D-macos-precise-mask.md` | `68d94430…` |
| `phase4/E-linux-plan-v2.md` | `af06510a…` |
| `phase4/F-redteam.md` | `97f33e61…` |
| `phase4/scripts/e3b3_readonly_probe.py` | `faf81fd7…` (F PASS; author UNAUDITED) |

Full per-file hashes and the F follow-up hash are in `phase4/SHA256SUMS.txt` after the
final audit. The old phase-3 manifest remains the source for phase-3 files.
