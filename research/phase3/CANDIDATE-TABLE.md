# GPP_E_4 — Candidate physical-identity table (phase 3)

> Read-only synthesis. No probabilities; evidence levels only. This table is a work list, not a verdict.
> H2 corrections apply: `PADBAR=0x700`; tag `0x8C`; `PAD_OWN=0` is host domain, not ACPI;
> `HOSTSW_OWN=0` is ACPI-owned; “no driver can claim” is false.

## 0. Fixed chip-side facts

- GPP_E_4: group 14, pin 4, GPIO 324, Linux pin 230; default NF1 `SATA_DEVSLP_0`.
- `PADCFG0=0x00080102`: GPIO input, TX disabled, RX=1, level, active-high, SCI, no pull.
- `PADCFG1=0x30`: INTSEL=48; no pull.
- `STS=0x14` (bit2+bit4); `GEN=0x10010` (bit4+bit16); `HOSTSW_OWN=0x2080` (bit4=0 ACPI);
  `PAD_OWN=0` (host domain).
- GNVS/PINR/static AML: no GPP_E_4 descriptor. `_L6F/AL6F` handles four other pads.
- Physical net: **unknown (L3)**; board net name cannot be inferred from the default pin name.

## 1. Candidate table

> **F red-team correction (2026-11-28):** physical fingerprint presence is **not** evidence
> that GPP_E_4 connects to it. `FPNT` is under `SPI1`; its ACPI IRQ is `GFPI=GPP_E_3`, its
> power/reset is `GFPS` (GpioIo output), and E4 is **not** in `_CRS/_PRW/_DSM`. E4 is an
> input/level/active-high/SCI pin; E4 high contradicts a low-active fingerprint detect and
> matches an absent touch panel (`TPNLDT` idle-high). Without FFC/board continuity, do not
> rank fingerprint #1. **Ranking:** touchscreen detect (shape) ≈ fingerprint auxiliary
> (presence only) > smart-card detect > SATA_DEVSLP_0 residual/strap/NC; all L3. The table
> below is a work list, not a probability ranking.
> **C3 correction:** `TPL1`/`GPLI`/`GPLR` are touch-panel IRQ/reset, not TrackPoint.
> **Stage 0 facts:** clickpad fingerprint present; no SIM slot (WWAN module/wiring
> unconfirmed). `FPTT=0`/`FPNT _STA=0` means the ACPI SPI fingerprint device is disabled,
> not that no fingerprint hardware exists.

| # | Candidate | Support | Against | Missing | Discriminating test | Level |
|---:|---|---|---|---|---|---|
| 1 | Fingerprint auxiliary net (detect/wake/reset sideband) | **Physical sensor is Synaptics USB WBDI `06CB:00D4`** on xHCI HS07/port 7 (A, L1); official G83/HR “Synaptics WBF FP Reader”; service manual shows separate fingerprint FFC | **Presence ≠ connectivity**: E4 is not the USB sensor's IRQ/reset/power; ACPI `FPNT` is a separate disabled SPI path (`FPTT=0`, IRQ `GFPI=E3`, `GFPS` output, no `_PRW/_DSM`); E4 high contradicts a low-active fingerprint detect; no boardview/FFC pinout | Board net name; fingerprint FFC pinout; whether E4 is an undocumented detect/wake sideband; E4 level direction | Boardview/continuity; sibling with fingerprint vs without; fingerprint FFC pinout; high-frequency RX while touching sensor; E4 vs GFPS/GFPI | L3 (weak; presence only) |
| 2 | SATA_DEVSLP_0 residual / SATA strap / NC | Default NF1 name; G83 has NVMe-only config; `PMODE=0` means native SATA not active; generic firmware may leave unused SATA pad | No SATA controller (00:17.0 absent); NVMe Samsung; SCI/GPE enable is not explained by SATA function; input not output; C3 ranks name-only | Board net; M.2 DEVSLP pin state; BIOS GPIO table entry; whether pad is NC | Boardview; M.2 connector DEVSLP continuity; sibling SATA vs NVMe; pad pull/state | L3 (name only) |
| 3 | Touchscreen detect / auxiliary input | GPP_E is display/touch group; X30L-J LCD harness `CN5390` has `TPNLDT-P3N` (touch detect, low-active); `TPLT=0` (no touch), so detect would idle high; E4 input/level-high/SCI matches; C3's top candidate | E4 is not proven connected to `TPNLDT-P3N`; no touch device in this DSDT; no boardview | Board net/continuity; touch vs non-touch SKU E4 state; LCD harness pinout | Cross-SKU comparison; boardview/continuity; device interaction (no touch device here) | L3 (strongest configuration+shape) |
| 4 | Touchpad reset/power/wake | Touchpad present (`TPD0` on I2C0); `GPDI=B20`; TPL1 is touch panel, not TrackPoint | `GPDI=B20` is TPD0 IRQ; E4 not in TPD0 `_CRS`; no ACPI reference | Board net; touchpad reset/power rails | Boardview; touchpad connector; T2 | L4 for ACPI IRQ; L3 for undocumented sideband |
| 5 | Bluetooth IRQ/kill | BT present (AX201 USB) | `GBTI=0`, `GBTK=GPP_B_4`; BT is USB; BTH0 absent; no E4 reference | None for ACPI BT path | T2 BT toggle (if safe) | L4 for ACPI BT IRQ/kill |
| 6 | EC / lid / AC | EC present; EC SCI is a common wake | EC `_GPE=0x6E`; 0x6E residual separate; lid/AC are EC paths; no E4 reference | EC GPIO map; board net | EC `_GPE`/`_Q` trace; boardview; AC/lid interaction | L4 for EC SCI; L3 for undocumented EC sideband |
| 7 | USB-C PD/UCSI | USB-C present; PD events are wake sources | UCSI `USBC000` is EC-backed (SSDT-10); no E4 GPIO reference; EC `_GPE=0x6E` | PD interrupt routing; board net | USB-C plug/unplug; UCSI/EC trace; boardview | L4 for ACPI UCSI IRQ; L3 for sideband |
| 8 | WWAN/LTE wake | G83 supports LTE option; `WBBR=GPP_C_10` | No WWAN in SMBIOS; **no SIM slot (user, Stage 0)**; `WWKP=GPP_C_9`, `WLWK=GPP_C_23`; E4 not those | Whether LTE SKU uses E4; board net; internal module/wiring | Sibling LTE vs non-LTE; boardview; SIM slot | L4 for ACPI WWAN wake; L3 for undocumented sideband (weaker) |
| 9 | Board config strap / boot strap | Pad input high, no pull; firmware may read a strap; generic GPIO table | SCI/GEN/level suggests wake/event, not a simple strap; no ACPI consumer; C3 rank lower | Strap net; BIOS GPIO table; board ID resistors | Boardview; BIOS GPIO table; sibling configs | L3 |
| 10 | Unpopulated/NC optional device | G83 has many options; firmware tables not SKU-trimmed; `GFPI`/`GPLI` set for absent devices | No positive net evidence; “NC” cannot be proven without boardview | Board net; population options; BOM | Boardview/BOM; sibling photos; X-ray/continuity | L3 (default bucket) |
| 11 | Smart-card detect / unpopulated CN2170 | X30L-J has `CN2170 SmartCard slot` and `SCRMDL-P3N` low-active detect; G83/HR has no smart card in SMBIOS | CN2170 population on PCR10N unknown; E4 not proven connected; no ACPI | Board net; connector population | Boardview/continuity; sibling smart-card SKU | L3 |
| 12 | Other (hall/sensor/TPM/debug) | Not documented in SMBIOS; generic GPIO possible | No positive evidence; some are EC/ISH | Board net; device presence | Boardview; device inventory; T2 | L3 (no positive evidence) |

## 2. How to use this table

- Do **not** promote any candidate to fact without a board net name, continuity, or a
  configuration-difference test.
- The highest-value evidence is a **boardview/schematic** or a **same-board sibling with a
  different option**; both can distinguish candidates without a Linux boot.
- A Linux device-interaction test can only **correlate**; it cannot name the net unless the
  action changes RX/STS and the device is known.
- B1 safety does not depend on naming the net, but it does depend on **no live owner/wake**;
  T2 must check `gpioinfo`/pinctrl and the device matrix.

## 3. Current best statement

> GPP_E_4 is a firmware-configured, ACPI-owned, level SCI input with no known static ACPI
> consumer. The board net is unknown. F-corrected ranking: touchscreen detect
> (`TPNLDT-P3N`; shape) ≈ fingerprint auxiliary (physical presence only; no E4
> connectivity) > smart-card detect (`SCRMDL-P3N`) > SATA_DEVSLP_0 residual/strap/NC; all
> L3. The safest current action is C (global mask); B1 is NO-GO until
> E16/level/latch/GEN-lock/S0ix-resume/macOS are closed.
