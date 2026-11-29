# 13 — E3b comprehensive audit (round 2)

> Phase-3 report: `phase3/PHASE3-REPORT.md`; agent reports in `phase3/`.

> Read-only. No hardware register write, no RW1C/GEN0/CAGS, no EFI/ACPI/BIOS change,
> no SSDT installation, no reboot. Stable config `469ccc87…` remains the baseline.
> This report integrates the E3b raw data, all 8 round-2 reports (A2–H2), the F v2 script
> audit, the main-agent cross-audit, and the main-agent supplementary red team. A2–G2 were
> written before a provider quota error at completion; H2 and F v2 completed on restart.
> Treat the reports as drafts for cross-audit; see §14.

## 0. Executive summary

**The storm is an orphan ACPI GPIO GPE, not a device handler problem.**

- Firmware configured **GPP_E_4** as a GPIO input, level-active-high, routed to SCI,
  ACPI-owned, with **GEN bit4=1**.
- **In the E3 GPCL/dword0 snapshot, GPP_E_4 is the only candidate** (`STS&GEN=1`,
  non-direct); this is not an absolute “only possible source” claim. E16 is `GEN=1/STS=0`;
  PCH GPE0 STS/EN was not directly read.
- No static ACPI consumer is known: 0 DSL references, 0 literal AML byte hits, and the
  correct `0x8C` GPIO-descriptor parse has no static 324. C2's AML descriptor parser used the
  wrong tag (`0x8E` is SerialBus, not GpioInt), so its descriptor-layer evidence is invalid;
  the DSL/data-flow conclusion still stands. Runtime AML/SMM/EC consumers are not fully excluded.
- The pad is high (`PADCFG0.RX=1`), so after ACPICA clears the PCH GPE0 0x6F status the
  GPIO 2-tier OR re-asserts. The observed **352/s is the OS/ACPICA dispatch loop rate**,
  not a 352 Hz hardware signal. Continuous high vs one-time latch is not yet distinguished.
- **“No driver can claim it” is false**: `HOSTSW_OWN` bit4=0 is ACPI-owned, but Linux
  `intel_gpio_request_enable()` only checks `PAD_OWN`; `PAD_OWN=0` (host domain) allows a raw
  GPIO request. Only the GPIO IRQ path is rejected in ACPI mode. No owner was observed; T2
  must check `gpioinfo`/pinctrl consumers.
- The physical board net is still **L3/unknown**. **A/F-corrected ranking:** touchscreen
  detect (`TPNLDT-P3N`; shape) ≈ fingerprint-FFC sideband (physical sensor is Synaptics USB
  WBDI `06CB:00D4`, not SPI/I2C; E4 is not its IRQ/reset/power) > smart-card detect >
  SATA_DEVSLP_0 residual/strap/NC. Known devices (touchpad, TPL1 touch-panel IRQ/reset, BT,
  WWAN, SD, EC, USB-C PD, **ACPI-described** fingerprint IRQ) are excluded as E4.
- Current **C** (global `_L6F→XL6F`) is the only deployable baseline.
- **B1 (`GEN0(0x000E0004)`) is mechanically valid but NO-GO now**: GPP_E_16 is a second
  `GEN=1/STS=0` ACPI-owned orphan; `GEN` write semantics/lock, S0ix-resume rewrite, and wake
  change are unproven; macOS is not Linux ACPICA, so wrapper execution/auto-enable is not guaranteed;
  a failed B1 can be worse than C (0x6F enabled, no working clear); #20 is a confounder.
- The manual `0xFFFFFFFF` is **unresolved**: exact command/address/width/boot were searched
  for and not recovered. Only the E2E3 summary note remains; “strict devmem” is unproven
  (H2: strict `/dev/mem` normally returns `-EPERM`, not all-ones). A wrong address/PCI
  config/different boot is a hypothesis, not a recovered fact; do not use it as evidence.

## 1. Data integrity and acquisition

| Item | Result |
|---|---|
| SD source | `<SD_VOLUME>/gpe-diag/e3b-20261128-102154/` |
| Local copy | `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/` |
| Integrity | `SHA256SUMS.txt` 12 entries; **12/12 OK** on SD and local copy |
| Kernel / cmdline | Linux 6.18.60-1-lts; `iomem=relaxed` present |
| Script | `97caf41efa2395f05ccd274127602209255fd0b0c8b60c6835d926e089cfef13`; matches |
| DSDT | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`; matches |
| GNVS/PNVA/SANV | all in ACPI NVS `0x59AAF000–0x59B6AFFF` |
| PCHS / LPCB | `2` / `0xFD000000` |
| INT34C5 | covers `0xFD6A0000–0xFD6AFFFF`; all six target addresses pass |

The E3b `e3b-pad` and `e3b-gnvs` runs have identical GNVS windows, identical DSDT/cmdline,
and consistent timestamps; B2 recomputed all 22 decoded GNVS fields from the raw window and
found them identical. This is L1 for the data files; the pad values remain a **single-boot,
single-method, single-read** L2 observation.

## 2. Independent register decode

A2 independently checked Intel EDK2, coreboot, Linux `pinctrl-intel`/`pinctrl-tigerlake`,
and the DSDT. Key results:

| Register | Value | Decode |
|---|---:|---|
| `PADCFG0` | `0x00080102` | `PMODE=0` (GPIO), `TXDIS=1`, `RXDIS=0`, `RXEVCFG=0` (level), `RXINV=0`, `ROUTE_SCI=1`, `RXDIS=0`, `RXSTATE=1`, `TXSTATE=0` |
| `PADCFG1` | `0x00000030` | hardware reset default: `INTSEL=0x30` (IRQ48), `TERM/PULL=NONE`, `IOSTERM=0`; **not a pull setting** |
| `HOSTSW_OWN` | `0x00002080` | bit4=0 → **ACPI/firmware owns** (host software does not) |
| `PAD_OWN` | `0x00000000` | pin4 nibble=0 → **host domain, not CSME**; not an ACPI-ownership proof |
| `GPI_GPE_STS` | `0x00000014` | bit4=1 (E4), bit2=1 (status-only) |
| `GPI_GPE_EN` | `0x00010010` | bit4=1 (E4), bit16=1 (E16) |

Corrections to earlier/DSH-Go wording:

- `PADCFG1=0x30` is **INTSEL=48**, not `TERM`/pull.
- `PAD_OWN=0` is **host domain**, not ACPI. The pad is “host domain + ACPI-owned”.
- `GPDI` is `GPP_B_20` (touchpad IRQ), **not** GPP_E_4. The old “GPDI=g14p4” guess is wrong.
- `GFPI=GPP_E_3` (fingerprint IRQ); `GPLI=GPP_E_17` (touch-panel IRQ, TPL1); `GPLR=GPP_E_6`
  (touch-panel reset); none is E4.

The six addresses match `GPCL[14]` and the `GADR/GINF/ISME/CAGS/SHPO/GGPO` formulas:

```
GPP_E_4: group 14, pin 4, community 0x6A0000, GPIO 324, Linux pin 230,
         full EDK2 pad 0x090E0004, ACPI group/pin 0x000E0004
PADCFG0 = LPCB + 0x6A0000 + 0x0A70 + 4*0x10 = 0xFD6A0AB0
STS     = LPCB + 0x6A0000 + 0x014C        = 0xFD6A014C
GEN     = STS + 0x20                      = 0xFD6A016C
```

No evidence of an address-mapping error. The only unread related registers are
`PADCFGLOCK/TX`, `REVID`, `PADBAR`, and the E16 PADCFG/STS/ownership; T1 covers them.

**PADBAR correction (H2):** `PADBAR` itself (community +0x00C, `0xFD6A000C`) is expected
`0x700`; `0xA70` is `GPCL[14][2]`, the GPP_E group's PADCFG offset (`0x700 + 0x180 + 0x190
+ 0x60`), not the PADBAR value. A2's `PADBAR=0xA70` wording is wrong; the target address
`0xFD6A0AB0` remains correct. Read `REVID`, `PADBAR & 0xFFFF == 0x700`, and
`GPCL[14][2]==0xA70` together in T1.

**GPI_IS/GPI_IE correction (H2):** for GPP_E (group index 3), `GPI_IS=0x10C`,
`GPI_IE=0x12C` (base `0x100/0x120` + 3×4), not `0x104/0x124`. This is a T1 comparison
register, not the target.

## 3. GNVS and ACPI reference trace

### 3.1 GNVS values

| Field | Value | Decode |
|---|---:|---|
| `GFPS` | 0 | unset |
| `GFPI` | `0x090E0003` | GPP_E_3, GPIO 323, fingerprint IRQ |
| `WBBR` | `0x090B000A` | GPP_C_10 |
| `GBTK` | `0x09000004` | GPP_B_4, BT kill |
| `GBTI` | 0 | unset |
| `GPDI` | `0x09000014` | GPP_B_20, touchpad IRQ |
| `GPLI` | `0x090E0011` | GPP_E_17, touch-panel IRQ (TPL1; C3 correction) |

- Whole-GNVS 24-bit scan for `0x000E0004`: **0 hits**.
- `PINR` 30 pairs: **0** group14/pin4.
- `GFPI` is set even though `FPTT=0` (FPNT `_STA=0`); `GPLI` is set even though `TPLT=0`
  (TPL1 `_STA=0`). The firmware GNVS/GPIO tables are **not device-presence-conditional**.

### 3.2 ACPI/AML trace

C2 exhaustively searched all 14 DSL files, 32 AML files, GPIO resource templates, `_AEI`,
`_CRS`, `_PRW`, `_DSM`, `PINR`, and the `GNUM/INUM/GGPE/CAGS/ISME/SHPO/SGRA/SGWP/GGPO/
GGIV/SGOV` call graph. **H2 found a tag error in C2's AML GPIO descriptor parser**:

- ACPI GPIO Connection is a single tag **`0x8C`**, with `ConnectionType` at +4 (0=Int,
  1=Io). `0x8D` is PinFunction; `0x8E` is SerialBus. C2's `gpio_desc_scan.py`/`gpio_spans2.py`
  treated `0x8D`/`0x8E` as GpioInt; the 82 “descriptors” were mostly UART/I2C SerialBus.
- H3's correct `0x8C` parse found **25 descriptors (13 GpioIo, 12 GpioInt)**; H2's 17
  (11 Int/6 Io) was incomplete. Static pin sets: `{0x0000, 0xFFFF, 0x0008, 0x008F, 0x008D,
  0x0165, 0x0001}` — **no 0x0144/324**. Runtime pins are filled by `GNUM`/`PINR`; all
  call sites are enumerated and none resolves to (14,4).
- `_DSM`: 8 `TPD0/TPL1._DSM` return GpioInt via `TP7D()`, but the pins are `GPDI=20` or
  `GPLI=337`, not E4; 12 `DSC/FLM._DSM` use `GPPI` C*/F* pairs, none E4. C2's “no _DSM
  GPIO” was wrong; the conclusion (no E4) still holds.
- `_PRW`: 8 `GPRW(GGPE(...),4)` calls use `PSWP/PSW2/WLWK/WWKP`; no 0x6F literal. OSPM
  enables shared 0x6F for those *other* wake pads; E4 is an extra OR source. This explains
  “no E4 reference, yet 0x6F enabled.”
- Stable config's 8 Add SSDT/13 Patch overlay introduces no E4/0x8C; after patch `_L6F`=0,
  `Return(0x6F)`=0. SANV `P0WK..P3WK` is the remaining ACPI data gap; E3b-2 script does
  not read SANV.

Verified conclusions:

- Text: `0x0E0004`, `0x000E0004`, `0x090E0004`, `GPP_E_4`: **0**.
- AML bytes: `04 00 0E 09` / `04 00 0E 00`: **0**; only a false positive `04 0E` in
  SSDT-3.
- Correct `0x8C` descriptor parse: 0 static 324; runtime `GNUM/PINR` values still need a
  full check.
- `PINR`: 30 pairs, 0 target; it does not cover every `_CRS`, but the remaining `_CRS`
  are covered by the six GNVS descriptors/static pin lists, all ≠ E4.
- `0x6F`: only the `GGPE()` fallback at `DSDT.dsl:10440`; `_L6F/AL6F` handles
  `PSWP/WLWK/WWKP/PSW2` and `P0L6..P3L6`, never E4.
- **No OEM AML writes GEN**; `CAGS` writes STS only; `SHPO` writes HOSTSW_OWN.

Runtime residual unknowns (L3): SANV `P0WK..P3WK` not fully sampled, SMM/firmware direct
MMIO, dynamic AML overlay, Windows-only driver/ACPI trace, raw GPIO driver claim. None is a
known ACPI path.

## 4. Data reliability and the `0xFFFFFFFF` manual read

B2 audited the script line by line and reproduced the GNVS decode offline:

- `PhysReader` opens `/dev/mem` `O_RDONLY`, maps with `PROT_READ`, falls back to `pread`;
  page-aligned, no write path.
- `check_mmio` requires an INT34C5/6 covering range (the E3b version also rejects System RAM).
- Address chain and all six values are internally consistent; `PADCFG0=0x00080102` exactly
  equals coreboot's `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)` DW0 (`0x00080100`) plus
  the read-only `RXSTATE=1`.
- The old script's `PADCFG1` decoder is wrong; the raw `0x30` is saved in JSON, and A2/B2
  decode it correctly as INTSEL=48/no pull.
- `plausible` only rejects all-six-`0xFFFFFFFF`; it is a weak detector, not a correctness
  proof. The current data has no all-ones value.
- A full-ones read is typical of a wrong address/PCI config/no response, not of a valid
  `PADCFG0`. `read_mem()`/`mmap_mem_prepare()` return `-EPERM` on strict-devmem rejection,
  not `0xFFFFFFFF`.
- **Hypothesis only:** the manual read may have used a wrong address/offset, PCI config or
  an unbacked BAR, or a different boot/power state. This is L3; the exact command/time was
  searched for in workspace/DSH/shell/opencode records and **not recovered**.
- **No second read yet.** T1's method comparison (mmap/pread/devmem/dd, target + neighbor)
  is required before the pad values are used as write prerequisites.

## 5. Physical identity

D2 investigated the board, ACPI topology, PCI, SMBIOS, Linux/Windows device presence,
dynabook G83/HR specifications, the G83 service manual, and public Intel RVP tables.

Known/excluded (L4):

| Candidate | Why excluded |
|---|---|
| Touchpad IRQ | `GPDI=GPP_B_20`; TPD0 present on B20; E4 not its IRQ |
| Touch panel IRQ/reset (TPL1) | `GPLI=GPP_E_17`, `GPLR=GPP_E_6`; `TPLT=0` (touch panel absent). **C3 correction: TPL1 is a touch-panel controller (Atmel/Elan/N-trig/Wacom), not TrackPoint.** E4 is not those pins. |
| Touchpad (`TPD0`) | `GPDI=GPP_B_20`; TPD0 present on B20; E4 not its IRQ |
| Fingerprint IRQ (ACPI-described) | `GFPI=GPP_E_3`; FPNT absent (`FPTT=0`). **Stage 0/A: the physical clickpad fingerprint is Synaptics USB WBDI `06CB:00D4` on HS07; the ACPI SPI path is a separate disabled device.** E4 is not its IRQ/reset/power. |
| Fingerprint power/reset **as an ACPI-described signal** | `GFPS=0`; E4 is input/SCI, not output. An **undocumented** fingerprint auxiliary/reset net remains **L3**, not L4. |
| Bluetooth IRQ/kill | `GBTI=0`, `GBTK=GPP_B_4`; BT is USB; BTH0 absent |
| WWAN/WLAN wake | `WBBR=GPP_C_10`, `WWKP=GPP_C_9`, `WLWK=GPP_C_23`; no WWAN in SMBIOS; **no SIM slot (Stage 0)** |
| SD reader | RP08/`PSW2=GPP_F_4`; not E4 |
| EC / lid / AC | EC `_GPE=0x6E`; lid/AC are EC paths |
| USB-C PD | UCSI `USBC000` is EC-backed (SSDT-10); no E4 |
| SATA native | No SATA controller; NVMe only; `PMODE=0`, not native |

Remaining candidates (L3; F-corrected ranking, not proof):

1. **Touchscreen detect / auxiliary input** — GPP_E is the display/touch group; the X30L-J
   LCD harness `CN5390` carries `TPNLDT-P3N` (touch-panel detect, low-active); this unit has
   `TPLT=0` (no touch panel), so a low-active detect would idle high — matching E4's
   input/level-high/SCI shape. E4's connection to `TPNLDT-P3N` is not proven.
2. **Fingerprint auxiliary net** — the physical sensor is **Synaptics USB WBDI `06CB:00D4`**
   on xHCI HS07, not SPI/I2C. ACPI `FPNT` is a separate disabled SPI path (`GFPI=E3`,
   `GFPS` output, no `_PRW/_DSM`); E4 is not the USB sensor's IRQ/reset/power, and E4 high
   contradicts a low-active fingerprint detect. Only a fingerprint-FFC detect/wake sideband
   remains L3 weak.
3. **Smart-card detect / unpopulated CN2170** — X30L-J has a smart-card connector with
   `SCRMDL-P3N` (low-active detect); G83/HR has no smart card in SMBIOS; no SIM slot, so
   WWAN is weaker; CN2170 population on PCR10N is unknown.
4. **SATA_DEVSLP_0 residual / board strap / NC** — default NF1 name; no SATA controller;
   `PMODE=0` proves native SATA is not active. Name evidence only; SCI/GPE enable is not
   explained by SATA function.
5. Other undocumented wake/strap (sensor, hall, board ID) — no positive evidence.

**Conclusion:** the chip-side identity is certain; the board net is unknown. No public
schematic/boardview; no 8.90 ACPI/SPI dump; no Windows GPIO trace. Do not name the net from
the default pin name or from GNVS zero hits.

## 6. Causal chain and level-vs-latch

E2b rebuilt the chain with register-level evidence:

```
GPP_E_4 (PMODE=0, input, no pull, RX=1, level, SCI)
  → GPI_GPE_STS.bit4=1 (0xFD6A014C=0x14) & GPI_GPE_EN.bit4=1 (0xFD6A016C=0x10010)
  → 2-tier GPIO GPE OR → PCH GPE0_STS 0x6F (0x186D bit7)
  → GPE0_EN 0x6F (0x187D bit7) → SCI (IRQ9)
  → _L6F → AL6F (no CAGS for E4; CPRT=0 skips P0L6..P3L6)
  → ACPICA finish_gpe clears PCH STS, restores EN
  → GPIO OR still 1 → PCH STS re-latches → ~352/s
```

Evidence:

- `0x6F` is `GPIO_TIER_2` in coreboot's GPE0 bitmap (`96 + 15 = 111`); group 14 is
  non-direct (`GEI/GED=[2,3,5]/[0,0,0]`).
- In the GPCL groups actually scanned (**13 groups with GPE STS; 5 skipped because `sts_off=0xFFFF`**),
  only E4 has `STS&GEN=1`; bit2 is GEN=0, bit16 is STS=0.
  This is scope-limited: `MISCCFG`/PCH GPE0 and undeclared groups were not read; PCH
  GPE0 STS/EN 0x6F was not directly read (the `gpe6F` counter only proves `STS&EN` at detect).
  E3 A/B/C are not three independent validations: their `e3.json` fields are identical except
  label/time (H2), so “card inserted/removed/returned” is one static snapshot repeated.
- 374 1 Hz samples: `STS enabled` 91.2%, `EN/STS enabled` 5.1%, `STS disabled` 3.7%,
  `EN=1/STS=0` 0. The `STS disabled` state is **STS=1/EN=0**, not “source gone”.
- 352/s ≈ 2.84 ms/event; the `EN=0` dispatch window is ~2.59 ms (91.2%); `kworker`
  2.64 ms/event matches. It is the software loop, not the signal frequency.

**Open:** level vs latch. The data prove the 2-tier OR never deasserted, but not that the pad
is continuously high. Models:

- A: pad continuously high; clearing STS re-latches immediately.
- B: one-time boot latch; pad now low; STS stays because no handler clears it.
- C: active-low idle-high IRQ; `RXINV=0` is a polarity error.
- D: floating input; no internal pull; may toggle.

E3b's single `RX=1` favors A/C, but cannot distinguish. T1/R2 is required. This distinction
determines whether `CAGS`-only (D) can work, or `GEN0`/pad-config is required.

## 7. BIOS/firmware root cause

F2 findings:

- **No AML handler** for g14/pin4; `_L6F`/`AL6F` only handle the four RVP wake pads; `CPRT=0`.
- The pad is ACPI-owned, SCI-routed, level, input, no pull; normal Windows/Linux GPIO drivers
  cannot claim it (HOSTSW=0).
- GNVS/GPIO values are **static firmware initialization**, not AML writes. `GFPI` is set
  despite `FPTT=0`; `GPLI`/`GPLR` are set despite `TPLT=0` (touch panel absent).
- Part of the table matches Intel TGL-U RVP (`SSDT-5` OEM table `TglU_Rvp`): `GPP_E3=FPS_INT`,
  `GPP_C23=WIFI_WAKE_N`, `GPP_F5=PCIe slot wake`, `GPP_F4=X1 slot wake`. The public RVP table
  **has no GPP_E_4 entry**; E4 is an OEM/other-SKU/FSP default, not a simple RVP copy.
- Likely root cause: **firmware GPIO/GNVS table is not trimmed per SKU**; an optional/absent
  device net or strap is configured as an ACPI SCI input and GEN-enabled, with no AML consumer.
- **BIOS 8.90:** updater is an encrypted/opaque CAB; no 8.90 DSDT/SSDT/SPI dump. Official
  release notes mention USB-C LAN boot stability, shutdown power, EC 5.30 — no GPIO/GPE/ACPI.
  Cannot claim 8.90 fixes or does not fix.
- **8.60 image:** the official updater was still downloadable (`bios_v860.exe`, 12,037,696 B,
  SHA256 `4d9d768a…`), but its CAB is encrypted/opaque; no 8.60 firmware/SPI image. The
  running 8.60 ACPI tables are complete and usable as the 8.60 baseline.

## 8. Repair options and B1 blockers

### 8.1 Comparison

| Option | What it does | Verdict |
|---|---|---|
| **C — global mask** | `_L6F→XL6F`, no 0x6F handler | Current baseline; safe/reversible; suppresses all 0x6F events (AL6F four pads, P0L6..P3L6, E4/E16 orphans) |
| **B1 — precise GEN** | Keep #21, add `_L6F` wrapper, `GEN0(0x000E0004)`; optional `CAGS` | Mechanism valid; **NO-GO now** due to E16, wake change, GEN lock/S0ix-resume, macOS interpreter, failure rollback, #20 confounder |
| **D — handler** | `_L6F` wrapper checks `ISME(0x000E0004)`, `CAGS(0x000E0004)` (+Notify) | Only if stale/transient; persistent high re-latches; no owner to Notify |
| **A — root fix** | Correct PMODE/pull/trigger/invert/route or BIOS GPIO table | Only with boardview/BIOS table; not safe now; BIOS flash infeasible |

**C cost is not proven zero, but the 14:20 SD test narrows it.** macOS reports `Last wake
source = GPE 0x6e (EC), GPE 0x6f`, while the halt-armed set is 0x69/0x6d/0x6e (no 0x6F).
Phase-3 `pmset -g log` shows 113 RTC/Maintenance DarkWakes, 3 PWRB/UserActivity Wakes,
**0 GPE lines**, and **0 hibernate/standby transitions**. The user's manual sleep lasted
**59 s in S0ix Deep Idle** (not hibernate); no DarkWake occurred; the SD card enumerated only
after wake; wake reason was `PWRB/UserActivity`. `ioreg` confirms the SD reader is
**Realtek RTS522A at `.../RP08@1c0000/PXSX@0`**; C renames RP08 `_PRW`, so the non-wake is
consistent with C, but not proof: macOS may not support SD-insert wake at all, and a control
with `_PRW` restored is missing. **TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power, and
Wi-Fi stability are untested**; `_L6F` is a community TB-hotplug path and `L6FHPME` is
disabled. The G83/HS sibling uses `_PRW` removal alone, but that is not proof for this
G83/HR revision.

### 8.2 Why B1 is blocked

1. **GPP_E_16**: `GEN` bit16=1, `STS` bit16=0, ACPI-owned, no handler. B1 re-installs `_L6F`
   and re-enables 0x6F; if E16 asserts later, the storm can return while B1 only clears E4.
   Preserving bit16 is necessary but not sufficient.
2. **Wake loss**: if E4 is a live device wake, GEN0 removes it. No owner/ACPI consumer is
   known, but the physical net is L3.
3. **GEN write semantics**: `GEN` is believed RW (coreboot `gpi_enable_gpe`), but no OEM AML
   writes it; lock/SAI/read-only must be tested. `PADCFGLOCK/TX` not read.
4. **S0ix resume (and S3 if available)**: firmware may rewrite GEN; wrapper may re-clear on
   the first `_L6F`, but this is unproven; a `_WAK`/`_PTS` hook may be needed. Test S0ix
   resume first; S3 may be unreachable.
5. **#20 confounder**: the `GGPE 0x6F→0x69` patch is dead only for the four `_PRW` renamed
   by #16–#19. Other `PPRW` consumers (RP01/RP09/RP21/PXSX) still call `GGPE`; #20 can
   change their fallback to 0x69. A B1 test must remove #20 and trace every `PPRW` consumer.
6. **No T2b control**: the exact B1 test cell (wrapper without GEN0) has not reproduced the
   storm on macOS; Linux is not the same ACPI config.
7. **macOS ACPI interpreter**: all auto-enable/dispatch evidence is Linux ACPICA. macOS may
   not auto-enable 0x6F, or may dispatch differently; the wrapper may never run. B1's
   “deployable on macOS” is L3.
8. **No failure rollback**: if GEN0 is locked/no-op/partially written, the 0x6F handler is
   present but E4 is still enabled; that can be worse than C (which has no handler). A failed
   B1 needs a tested `_WAK`/`_INI` retry or immediate rollback.
9. **Any B1 write, including a no-op T4a probe, is NO-GO** under the current evidence and the
   user's safety boundary.

### 8.3 What B1 would do (design only)

```
GEN0(0x000E0004):
  GGRP=14, GNMB=4, dword=0, bit=4, mask=0x10
  GADR(14,5) = 0xFD6A014C
  GENX = 0xFD6A016C
  And(GENX, Not(0x10), GENX) → 0x00010010 → 0x00010000
CAGS(0x000E0004) optional:
  write 0x10 to STS 0xFD6A014C → 0x14 → 0x04 (bit2 preserved)
```

Success criterion is **GEN bit4=0 and gpe6F rate falls**, not STS=0x04. If E4 is persistent
high, CAGS clears but STS re-latches; GEN0 is the only closure.

### 8.4 Existing artifacts

- `Sources/ACPI/SSDT-G83-GEN0.dsl` and `FIX-DESIGN-GPE-0X6F.md` still target `PSW2` (GPP_F_4).
  **Do not install.** PSW2 STS/GEN=0; it is the RP08 `_PRW` enabler, not the source.
  **J3 regression note:** the old SSDT also defines `_L6F`; installing it would re-introduce a
  handler (and can re-enable 0x6F) while `GEN0(PSW2)` still does not fix E4. It is not merely
  a no-op.
- The current macOS config has #21 `_L6F→XL6F`, #16–#19 `_PRW→XPRW`, #20 GGPE patch (dead
  only for the four renamed `_PRW`; other `PPRW` consumers still see 0x69), no `_PRW` for
  RP03/04/05/08 on Darwin. A macOS control must restore OEM `_PRW` and remove #20; #21 must
  stay if a B1 wrapper is used.

## 9. Cross-audit: disagreements and resolutions

| Conflict | Resolution |
|---|---|
| D2/G2 say `PAD_OWN=0` → ACPI | A2/B2: `PAD_OWN` 0 = host domain (not CSME); `HOSTSW_OWN` bit4=0 is the ACPI ownership proof. Use A2/B2. This does not change the B1 mechanism, which uses HOSTSW/GEN. |
| Old C: `STS disabled` = source gone | E2b: `STS` token means hardware STS=1; `EN` missing means EN=0. The OR remains high. |
| Old B1: preserve bit16 is enough | G2: preserving bit16 does not prevent E16 from storming later; E16 must be characterized. |
| A2: `PADCFG1=0x30` INTSEL=48 | B2/F2 agree; old script's `TERM` decode is wrong; raw value saved. |
| B2: manual `0xFFFFFFFF` likely wrong address/PCI config | A2 agrees; a method comparison is still required; do not assume script or manual is correct. |
| D2: fingerprint auxiliary strongest | F2: g14p4 is not fingerprint IRQ/power/reset; “auxiliary net” is L3 only. Keep as candidate, not fact. |
| F2: 8.90 may fix | No 8.90 ACPI/SPI dump; cannot claim. |
| G2: B1 no-go | E2b level/latch + E16 + S0ix-resume/write lock support the no-go. |
| A2: `PADBAR=0xA70` | H2: actual `PADBAR=0x700`; `0xA70` is `GPCL[14][2]` group offset. Target `0xFD6A0AB0` still correct. |
| C2: AML `0x8E` = GpioInt | H2: `0x8C` is GPIO Connection; `0x8D` PinFunction; `0x8E` SerialBus. H3's correct `0x8C` parse found 25 descriptors (13 Io/12 Int), no 324; H2's 17 was incomplete. C2's descriptor-layer evidence invalid; DSL/byte conclusions stand. |
| F2/A2: “no driver can claim” | H2: Linux request checks `PAD_OWN`, not HOSTSW/ACPI; `PAD_OWN=0` allows raw GPIO request; only GPIO IRQ is rejected. No owner observed; T2 must check. |
| `PAD_OWN` width: A2/B2/H2 4-bit vs F3 2-bit | Intel TGL-LP Vol2 says 2 bits/pad; Linux `PADOWN_BITS=4` is a nibble stride. Pin4=0 either way; HOSTSW=0 proves ACPI. T1 should read both E16 candidate offsets (0x44/0x48). |
| H2: B1 including no-op NO-GO | H2 adds macOS interpreter/failure-rollback blockers; adopt. |

## 10. Evidence levels and root-cause degree

| Level | Statements |
|---|---|
| **L1 observed** | 12/12 hashes; DSDT/script hashes; PADCFG0/1/STS/EN/HOSTSW/PADOWN values; GNVS values; no ACPI **DSL** or literal AML-byte reference (C2 descriptor-layer parser has a tag error; H3's correct `0x8C` parse found 25 descriptors, no static 324); no AML GEN write; EC `_GPE=0x6E`; source checks. |
| **L2 high-confidence** | Pad is GPIO input, level, active-high, SCI, ACPI-owned; **in the sampled GPCL/dword0 scope** E4 is the only `STS&GEN=1`; 0x6F is 2-tier master; `_L6F` misses E4; 352/s is the OS loop; firmware GNVS/GPIO table is not SKU-trimmed. |
| **L3 hypothesis** | Physical net (fingerprint auxiliary / SATA residual / touchscreen / strap); persistent vs latch; active-low polarity error; SMM/EC direct MMIO; 8.90 fix; E16 future behavior; **runtime ACPI/raw-GPIO consumer**; macOS B1 execution. |
| **L4 excluded** | SD insertion as steady source; PSW2/RP08 as source; AL6F pads as source; touchpad/BT/WWAN/SD/EC/PD/fingerprint IRQ as E4; native SATA function; “EN=0 means GPE disabled”; “352/s is hardware frequency”; TGL-H; “no driver can ever claim” (false). |

**Root-cause localization:**

- **Mechanism:** L2 (orphan ACPI GPIO GPE; missing handler).
- **Firmware configuration:** L2 (ACPI-owned SCI input + GEN, no consumer; generic tables).
- **Physical board net:** L3 (unknown; candidates).
- **BIOS code line / 8.90 fix:** L4/unknown (no image/ACPI).

## 11. Next minimal experiments

All are read-only unless marked; no B1 write.

### T1 — Full GPP_E scan + E16 + method comparison

- Read 25 pads' `PADCFG0/1`, `HOSTSW_OWN`, `PAD_OWN`, `PADCFGLOCK/TX`, `STS`, `GEN`;
  E16's PADCFG/ownership; all GPCL groups' STS/GEN.
- Read controls: `REVID @0xFD6A0000`, `PADBAR @0xFD6A000C` (expect `& 0xFFFF == 0x700`),
  `GNVS OSYS`; `GPI_IS/GPI_IE` for GPP_E (`0x10C/0x12C`); `MISCCFG` and PCH GPE0
  `STS/EN 0x6F` (0x186D/0x187D) where safely readable.
  **MISCCFG nuance (I3):** it selects the three direct GPE0 routes (0x6C/0x6D/0x6E), not the
  0x6F 2-tier OR. Use it only as a “E4 not direct-routed” falsifier; “not 2/3/5” is not a
  0x6F-chain error.
- Re-run the ACPI `0x8C` GPIO-descriptor parser (not `0x8D`/`0x8E`) and the `PINR`/`GNUM`
  runtime values; check SANV `P0WK..P3WK`. A static 324 or runtime consumer falsifies the
  orphan claim.
- Method comparison: mmap/pread/devmem/dd on target + neighbor + NVS.
- Expected: only E4 `STS&GEN=1` in the sampled scope; E16 `GEN=1/STS=0`; method values agree;
  manual all-ones reproduced only at wrong address/PCI config/different boot.
- Falsifies: second `STS&GEN=1`; E16 is a live wake; method disagreement; address error;
  ACPI/driver consumer found.
- Risk: read-only; SIGBUS on bad address; use verified INT34C5 window.
- Rollback: none.

### T2 — High-frequency RX/STS/GEN/0x6F sampling

- ≥1 kHz, 10 s; `PADCFG0.RXSTATE`, `STS` bit4, `GEN` bit4, PCH GPE0 STS/EN 0x6F, `gpe6F`.
- Expected if persistent: RX=1/STS=1/GEN=1, ~352/s.
- Falsifies: RX mostly 0/toggling → latch/floating/edge; CAGS-only may be viable.
- Risk: read-only.

### T3 — Device interaction matrix

- Baseline, touchpad, fingerprint (if present), USB-C, AC, idle.
- Expected: absent/strap net unchanged; a phase change identifies a candidate.
- Falsifies: live device wake → B1 may lose wake; do not GEN0 without handler.
- Risk: physical actions only; no lid close/S3.

### T4 — S0ix resume (and S3 if available) persistence (read-only except suspend)

- Before/after **S0ix** (the actual path): PADCFG0, STS, GEN, gpe6F, gpe6E; record the first
  `_L6F` after resume. Repeat S3 only if the machine actually supports it.
- Expected: firmware may rewrite GEN; wrapper (future) must re-clear.
- Falsifies: GEN returns with no `_L6F` → need `_WAK`/`_PTS` or C.
- Risk: suspend may fail; separate authorization.

### T5 — Write semantics / B1 (only after separate authorization)

- No-op RMW to GEN, read back; then clear bit4, read back; verify bit16.
- Control: wrapper without GEN0 must reproduce the storm in the exact test cell.
- Expected: `0x10010 → 0x10000`; storm stops; no other bit change.
- Falsifies: no change/lock; another bit changes; storm persists → stop.
- Risk: hardware write; full ESP + USB test ESP + stable config backup; rollback by reboot.

## 12. Script and safety-audit status

- Next-stage script: `E3B-INVESTIGATION/scripts/e3b2_readonly_probe.py`
  SHA256 `e9271d3844cc4aa6a3689806a243146a3503a0b1ba8cbbde1f2cc5691dc2cb01`.
- F v2 (`agents/F-e3b2-script-audit-v2.md`, SHA256 `efb19da7…`) independently re-audited
  the current hash and says **YES** for one read-only Linux run. No hardware write path.
  It notes one narrow name-guard gap: `--outdir` equal to the exact path `/dev` is not
  rejected; use `<LINUX_OUT>/...` and never `--outdir /dev`. The old F v1 conditions
  (System RAM, dword1–3, realpath/phase, pread fallback, CSV error) are closed.
- Remaining non-blocking caveats: `u32` fallback does not record which method was used;
  PADBAR `0xFD6A000C` not read at runtime; `dmesg` has no timeout; `--seconds inf` can loop.
- Linux handoff: `E3B2-LINUX-HANDOFF.md` (SHA256 `23763eeb…`) copied to SD `gpe-diag/`;
  script + handoff + this report + F v2 are on the SD.
- F v1 audit (`F-e3b2-script-audit.md`) covers `ce221ba6…`; it is superseded for the current
  hash by F v2.

## 13. Safety and rollback

- Current: C only; stable config `469ccc87…`; no EFI/ACPI/BIOS/SSDT change.
- Any future B1 test: full ESP backup (OC + BOOT), USB test ESP, stable config backup,
  complete pre-write checklist, separate authorization.
- Rollback: remove B1 SSDT/restore config; reboot; GEN is volatile; verify OEM GEN returns.
- Do not flash BIOS/EC; do not write PADCFG; do not restore OEM `_PRW` on the internal ESP
  for a test.

## 14. Agent count, status, and limitations

**Actual round-2 launches:** 8 independent roles A2–H2, plus one F script re-audit.

| Role | Report | Status |
|---|---|---|
| A2 register decode | `agents/A2-register-decode-audit.md` | landed, structurally complete |
| B2 data reliability | `agents/B2-data-reliability-audit.md` | landed, structurally complete |
| C2 ACPI reference | `agents/C2-acpi-reference-trace.md` | landed, ends “报告结束” |
| D2 physical identity | `agents/D2-physical-identity.md` | landed, structurally complete |
| E2b causal chain | `agents/E3b-causal-chain-audit.md` | landed, structurally complete |
| F2 BIOS root cause | `agents/F2-bios-root-cause.md` | landed, structurally complete |
| G2 repair design | `agents/G2-repair-design.md` | landed, structurally complete |
| H2 red team | `agents/H2-redteam.md` | **completed (restart)** (1016 lines, SHA256 `9ef1cb71…`); B1 NO-GO |
| F v2 script audit | `agents/F-e3b2-script-audit-v2.md` | **completed** (SHA256 `efb19da7…`); YES for one read-only run; exact-`/dev` outdir caveat |

Important: A2–G2 were written at 02:53–02:57 and have final conclusions/even code fences,
but the provider also reported a quota error at completion. H2 completed on restart. All 8
roles now have reports, but they are used as **drafts for cross-audit**, not as “all agent
processes completed normally.” The main-agent red team is supplementary; H2 is the primary
red-team report.

**Phase 3: 10/10 reports landed** (A3–J3), final hashes in `phase3/SHA256SUMS.txt`. They
correct board naming (A3), rule out a public schematic (B3), correct `TPL1` (C3), find no
Windows consumer (D3), show the BIOS CAB is opaque and 8.90 is not a fix (E3), map the
TGL-LP pin (F3), document the G83/HS GEN0 case (G3), parse 25 `0x8C` descriptors with no
static 324 (H3), reassess E3b-2 value (I3), and independently confirm B1 NO-GO (J3).

## 15. Plain-language summary

这台 G83/HR 的 0x6F 风暴，不是 SD 卡、不是 RP08 读卡器，也不是 EC。BIOS 把 **GPP_E_4**
这个 GPIO 配成了“ACPI 所有的电平 SCI 输入”，并打开了它的 GPE 使能；ACPI 表里没有找到
直接/间接引用，运行时消费者仍未完全排除。引脚被板级上拉或悬空保持高电平，于是系统每次
清掉 GPE 状态后它立刻又触发，形成约 **352 次/秒** 的循环。这个 352 是操作系统/ACPI 的
派发速度，不是硬件信号频率。

现在能确定的是“**孤儿 GPE**”这个软件/固件层面的原因；还不能确定它具体连到哪个
板级网络。最可能是一个**本 SKU 没装的可选设备**（指纹辅助、SATA 残留、触摸屏等）或
板级 strap；触摸板、蓝牙、WWAN、读卡器、EC、USB-C PD 等已知设备已经排除。

修复上：
- 当前**全局屏蔽 C** 是安全基线，但会连同其他 0x6F 唤醒一起屏蔽。
- **精准 B1**（只清 GPP_E_4 的 GEN bit4）机制成立，但现在**不能部署**：
  GPP_E_16 也是一个 `GEN=1/STS=0` 的孤儿；GEN 是否可写/是否被锁、S0ix resume 是否重写、
  是否会丢失某个 wake，都还没证明。
- 下一步先做**只读**的全组扫描、高频采样、设备交互和 S0ix resume 持久性（S3 若可用）；
  只有全部通过，才谈 B1 写入。

## 16. What is needed next (phase-3 order)

1. **Stage 0 (zero cost):** user answered: fingerprint present, no SIM slot, no Windows
   install, BT/USB/SD read-write normal, manual wake works, no black screen; C + manual sleep
   + SD insert → no auto-wake, not attributed to C. `pmset` shows 59 s S0ix Deep Idle (not
   hibernate), no DarkWake, SD enumerated after wake, `PWRB/UserActivity` wake; 113
   RTC/Maintenance, 3 PWRB, 0 GPE, 0 hibernate/standby transitions. Sleep power and Wi-Fi
   stability are untested; `/dev/mem` command/time is unknown after searching records. This
   narrows C's cost to SD/RP wake; a control with RP08 `_PRW` restored is missing.
2. **Stage 1 (public): complete.** A3–J3 landed; no public source names the board net;
   G83/HS GEN0 works on Linux but is not this G83/HR; BIOS 8.90 is not a fix.
3. **Stage 2 (conditional):** only if the user still wants B1/precise repair, one
   consolidated read-only Tier A Linux boot (`--plan-only`, 30 s baseline, optional
   `devmem` controls, 4×10 s interaction; no S3/6 phases/10 kHz/writes; record `boot_id`).
4. **Stage 3 (NO-GO):** B1 write, BIOS flash, disassembly, SSDT install need separate
   authorization, full ESP/USB backup, and closure of E16/wake/S0ix-resume/macOS/rollback.
5. Do not install the old `SSDT-G83-GEN0.dsl`; do not target PSW2.

---

*End of comprehensive audit. Read-only; no hardware/EFI/ACPI/BIOS change; no B1 install.*

---

## 17. Phase-5 addendum (E3b-3)

Full synthesis: `phase5/PHASE5-REPORT.md`; evidence index: `phase5/EVIDENCE-INDEX.md`;
decision: `phase5/DECISION-MATRIX.md`; next action: `phase5/NEXT-ACTION.md`.

**What changed vs this audit:**

1. **E3b-3 is clean.** Main 66/66, `run` 44/44, `fingerprint` 3/3, VOID 3/3, `plan` 2/2;
   SD↔workspace 67/67. Baseline 360.805/s; PCH Δ0; fingerprint 363.297/s.
2. **The 5 s pause is channel gating, not source stop.** `gpe6F` frozen **5.499 s**
   (`23:35:31.671654 → 23:35:37.171075`), PCH `EN.0x6F=0`, while `rx=1/sts4=1/gen4=1` are
   100/100. State B. The script's own "normal ACPICA dispatch window" note is **not** evidence;
   the normal window is 2.6–2.8 ms. M1 (`kacpid_wq`) vs M2 (GPE enable reference) **open**.
3. **`MISCCFG DW0/1/2=2/3/4` is a real Intel field** (Vol2 §27.4.3 p.1106), not a pseudo-decode;
   but "`dw2=4` vs `GEI2=5`" is **not** a contradiction (cross-boot, different encoding,
   `GPIO_CFG.DW2` unread). E4/E16 group 14 is in neither set; tier-2 0x6F stands.
4. **F3 correction:** `GEI2=5` is **not** LP GPP_S (`GPCL[5]=0x006C0000`, 17 pads;
   LP GPP_S is `GPCL[6]=0x006D0000`, 8 pads).
5. **E16 remains an armed orphan** (edge + sticky STS + GEN=1 + no AML clear). `STS=0` is not
   safety. Do not mask it.
6. **Press is inconclusive** (no marker); `usb_candidate_bound` is the generic `usb` driver.
7. **Recovery is the top blocker:** no bootable medium equals C (SD pre-C `92ce1a52…`; C
   `469ccc87…` backup has no `EFI/BOOT`; internal ESP unmountable RO). C ≤ R1-.
8. **Decision unchanged:** C only; B1/T4a/GEN0/CAGS/Layer 1/2/3 **NO-GO**.

The old §8/§11/§16 ordering is superseded by `phase5/NEXT-ACTION.md` (build a bootable C USB
and drill it first).
