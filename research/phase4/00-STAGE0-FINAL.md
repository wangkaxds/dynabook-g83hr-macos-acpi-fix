# Stage 0 — Final record (2026-11-28)

> Read-only. No hardware register write, no EFI/config/SSDT/ACPI/BIOS/EC change, no
> power-management change, no reboot/Linux, no B1. C remains installed.
> This file is the Phase-4 closeout; detailed captures remain in `phase3/sources/`.

## 1. Bottom line

- The 14:20 sleep was **S0ix “Deep Idle” (safe sleep)**, not S4 hibernate.
- SD insert did **not** auto-wake in this run; the card enumerated only after the manual wake.
  It is **not** attributed to C. C removes RP08 `_PRW`, so the non-wake is consistent with C,
  but a control with `_PRW` restored is missing.
- The only plausible C-linked cost candidate is SD/RP wake; **no actual loss has been
  demonstrated**. Sleep power draw and Wi-Fi stability are **untested**, not “normal”.
- The manual `/dev/mem` `0xFFFFFFFF` command/time was searched for and **not recovered**;
  mark command/address/width/boot **unknown**.

## 2. User-confirmed functional status

| Item | Status |
|---|---|
| ClickPad fingerprint sensor | **Present**: Synaptics USB WBDI `06CB:00D4` on xHCI HS07/port 7; macOS enumerates but has no driver. ACPI SPI `FPNT` is disabled (`FPTT=0`) and is a separate path. |
| SIM slot / WWAN | No SIM slot; internal WWAN module/wiring **unconfirmed** |
| Windows install | **None**; whole internal SSD is macOS |
| Bluetooth under C | **Normal** (user) |
| USB under C | **Normal** (user) |
| SD read/write under C | **Normal** (user) |
| TB4/USB4 hotplug & wake | **Not tested** (USB data works; hotplug/wake separate) |
| Wi-Fi stability / Wi-Fi wake | **Not tested**; do not mark normal |
| WWAN wake | No SIM slot; module/wiring unknown; **not tested** |
| Wake after sleep | Manual wake works |
| Wake black screen | **Not observed** |
| SD insert auto-wake | **Does not wake**; not attributed to C |
| Sleep power draw | **Not tested** |
| Other functional loss | None obvious reported; not exhaustively tested |

**C cost is not proven zero.** F red team notes `_L6F` is a community Thunderbolt-hotplug
path and `SSDT-G83-L6FHPME` is disabled; C may affect TB4 hotplug/wake. The user's
“USB normal” does not test TB4 hotplug/wake. Sleep power, Wi-Fi stability/wake, and WWAN
wake are also untested.

## 3. Power configuration (read-only)

`pmset -g custom`:

| Setting | AC | Battery |
|---|---|---|
| `hibernatemode` | 3 (safe sleep) | 3 |
| `standby` | 1 | 1 |
| `standbydelayhigh` | 86400 (24 h) | 86400 |
| `standbydelaylow` | 10800 (3 h) | 10800 |
| `highstandbythreshold` | 50 | 50 |
| `sleep` | 0 (never auto) | 15 min |
| `displaysleep` | 10 min | 5 min |
| `powernap` / `womp` / `proximitywake` | 0 / 0 / 0 | 0 / — / 0 |
| `autopoweroff` | not listed | not listed |

`pmset -g stats` (this boot): Sleep 106, Dark Wake 103, User Wake 3.

`pmset -g log` (window includes earlier boots):
- `Entering Sleep` 117; `DarkWake` 114; `Wake from Deep Idle` 118;
- `Wake from Hibernate` **0**; actual `Standby`/`Hibernate` transitions **0**;
- 113 RTC/Maintenance + 3 PWRB/UserActivity; **0 lines containing GPE**.

## 4. 14:20 manual sleep + SD insert

| Time | Event |
|---|---|
| 14:19:49 | `/dev/disk2` (SD `<SD_LABEL>`) removed |
| 14:20:07 | `Sleep ... 'Software Sleep pid=209' ... 59 secs` |
| 14:20:07 | kernel: `lastSleepType='Deep Idle'`, `hibernateState=0`, `hibernateMode=3` |
| 14:20:14 | `IOPlatformSleepAction -> S0ixStandby`; `ACPI S0 WAKE`; `PWRB (User)` is the last reason, not a new wake |
| 14:20:14–14:21:01 | no kernel/SD events (S0ix) |
| 14:21:01 | `PMRD: System Wake` |
| 14:21:04 | display on; HID/user-activity path |
| 14:21:05 | disk arbitration creates `/dev/disk2` — after wake began |
| 14:21:06 | `Wake from Deep Idle [CDNVA] : due to PWRB/UserActivity Assertion` |

**Not hibernate (L2):** 59 s is far below the 3 h/24 h standby delays; no
`Wake from Hibernate`; no actual Standby/Hibernate line; `hibernateState=0`;
`/var/vm/sleepimage` is timestamped 02:28 (boot), not 14:20. “Deep Idle” is S0ix.

**No SD-triggered background wake observed (L2):** no DarkWake between 14:20:07 and
14:21:04; the card appeared after `System Wake`. The wake reason is `PWRB/UserActivity`,
not SD/GPE. The log cannot fully exclude card-detect as the initial trigger because the
reader is powered down in S0ix; a control is needed.

## 5. C and SD/RP

- `ioreg` confirms the SD reader is **Realtek RTS522A** at
  `IOACPIPlane:/_SB/PC00@0/RP08@1c0000/PXSX@0`.
- C has RP03/RP04/RP05/RP08 `_PRW → XPRW`; RP08's PCIe PME wake is intentionally not armed.
- Therefore the SD non-wake is **consistent** with C, but not proof: macOS may not support
  SD-insert wake even with `_PRW` restored, and the reader enumerates only after wake.
- To attribute, run a control with RP08 `_PRW` restored (or C disabled) + same sleep/SD
  insert, plus a no-insert control. Both require a config change and separate authorization.

## 6. `/dev/mem` `0xFFFFFFFF`

Searched workspace, `E3B-DSH-GO-PROMPT.md`, `E3B-LINUX-HANDOFF.md`,
`E3B2-LINUX-HANDOFF.md`, shell history, opencode shell/tool outputs, and opencode DB strings.
**Exact command/time not recovered.** The only record is
`raw-data/e2e3-20261128-082059/E2E3_SUMMARY.md:65` (“direct `/dev/mem` read returned
`0xffffffff` (strict devmem limit)”). That explanation is **unproven**: H2 notes strict
`/dev/mem` normally returns `-EPERM`, not all-ones. H2’s audit also lists a plausible
wrong-unit example, `dd if=/dev/mem bs=4 skip=$((0xFD6A0AB0)) count=1` (block units, not
bytes), but there is no record it was the historical command. Treat address/width/boot as
unknown. Do not use this as evidence for or against C.

## 7. Fingerprint Stage-0 correction

- The physical ClickPad fingerprint sensor is present and is a **Synaptics SecurePad-class
  USB WBDI device**: VID:PID `06CB:00D4`, serial `<USB_SERIAL>`, xHCI `00:14.0` (`8086:A0ED`)
  HS07/port 7, 12 Mb/s, one vendor-specific interface with 3 endpoints. macOS enumerates it
  at USB level but has no fingerprint driver/biometric service.
- Official G83/HR Windows package lists **Synaptics WBF FP Reader** (`TCH0813700A.exe`), and
  the product page says the fingerprint sensor is on the ClickPad. The G83 service manual
  shows separate ClickPad FFC and fingerprint FFC.
- ACPI `FPTT=0` / `FPNT._STA=0` only disables the **ACPI SPI fingerprint device** (FPC/EGIS/
  VFSI option); it is a separate path from the USB sensor. `FPNT` is under `SPI1`, its ACPI
  IRQ is `GFPI=GPP_E_3`, power/reset is `GFPS` output, and it has no `_PRW/_DSM`.
- **F red-team correction:** presence ≠ E4 connectivity. E4 is not the fingerprint data
  IRQ/reset/power. E4 high contradicts a low-active fingerprint detect and matches an absent
  touch panel (`TPNLDT` idle-high). A fingerprint-FFC detect/wake sideband remains only an
  L3 weak hypothesis; do **not** rank fingerprint #1 without FFC/board continuity.
  Touchscreen detect remains at least as strong (both L3).

## 8. What is still missing

1. RP08 `_PRW` control test + no-insert control (config change authorization).
2. Exact physical SD insertion time.
3. Whether macOS/this reader supports SD-insert wake at all.
4. Manual `/dev/mem` command/time (unknown).
5. Sleep power draw (untested).
6. Wi-Fi stability (untested).
7. Whether the user needs SD/RP wake.

## 9. Captures

- `phase3/sources/macos-runtime-note.md`
- `phase3/sources/pmset-custom-20261128.txt`
- `phase3/sources/pmset-sleep-sd-20261128.txt`
- `phase3/sources/macos-disk-sd-20261128.txt`
- `phase3/sources/macos-pm-kernel-20261128.txt`
- `phase3/sources/sd-rp08-ioreg-20261128.txt`
