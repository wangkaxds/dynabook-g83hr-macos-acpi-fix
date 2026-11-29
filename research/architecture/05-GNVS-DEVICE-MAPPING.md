# 05 — GNVS / Board Device Mapping (final; D report)

> Sources: Agent D (`agents/D-gnvs-device-mapping.md`, SHA256 `a8e7d5d7…`), Agent D's read-only probe `scripts/e3b_gnvs_probe.py` (SHA256 `97caf41e…`, **not executed**), local DSDT/SSDT, E3 raw GNVS dump.
> Status: GNVS offsets/consumers verified; **g14p4 board identity still Level 3**.

## 1. GNVS fields (verified offsets, 32-bit, byte-aligned)

| Field | Offset | Absolute (GNVS `0x59AED000`) | Known value |
|---|---:|---:|---|
| `GFPS` | `0x465` | `0x59AED465` | **not read** |
| `GFPI` | `0x469` | `0x59AED469` | **not read** |
| `GBTK` | `0x471` | `0x59AED471` | **not read** |
| `GBTI` | `0x475` | `0x59AED475` | **not read** |
| `GPDI` | `0x479` | `0x59AED479` | **not read** |
| `GPLI` | `0x47D` | `0x59AED47D` | **not read** |
| `PSWP` | `0x95B` | `0x59AED95B` | `0x090C0005` (g12p5) |
| `PSW2` | `0x961` | `0x59AED961` | `0x090C0004` (g12p4) |
| `WWKP` | `0x970` | `0x59AED970` | `0x090B0009` (g11p9) |
| `WLWK` | `0x9A3` | `0x59AED9A3` | `0x090B0017` (g11p23) |

The E3 probe only dumped `0x950..0x9E0`; the `0x465..0x47D` window was not read.

## 2. Encoding

- AML uses only `group = (v >> 16) & 0xFF`, `pin = v & 0xFFFF`; **bits 31..24 are ignored**.
- Actual GNVS values carry a `0x09` tag, e.g. `PSWP=0x090C0005`; the ACPI GPIO encoding for the candidate is `0x000E0004` (group14/pin4).
- E3b must compare `(v & 0x00FFFFFF) == 0x000E0004`; do not compare the full 32-bit value to `0x090E0004` only.
- `GNUM(0x000E0004)` = GPCL[14][6] + 4 = 0x140 + 4 = **324**.

## 3. Known GNVS consumers

| Device | Field(s) | Resource/meaning |
|---|---|---|
| `I2C0..I2C3.TPD0` | `GPDI` | I2C HID touchpad IRQ (`GpioInt Level ActiveLow ExclusiveAndWake`) |
| `I2C0..I2C3.TPL1` | `GPLI` | TrackPoint IRQ (`GpioInt Level ActiveLow Exclusive`, not wake) |
| `UA00.BTH0` | `GBTI`, `GBTK` | Bluetooth IRQ/wake + BT kill |
| `SPI1/SPI2.FPNT` | `GFPI`, `GFPS` | Fingerprint IRQ + power/reset |
| `RP03/04/05/08` | `WWKP/WLWK/PSW2/PSWP` | PCIe/readers wake (values are g11/g12, already not g14p4) |

- No DSDT/SSDT literal references `group14/pin4/gpio324`; only these runtime GNVS values can indirectly reference it.
- `SHPO(GPDI,1)` writes `HOSTSW_OWN`; it does **not** clear `GPI_GPE_STS`. A working device IRQ and a latched GPE STS can coexist.

## 4. New clue: `GPLR = 0x090E0006` (GPP_E_6)

- E3 raw GNVS dump at `0x978`: `06 00 0e 09` = `0x090E0006` → group14/pin6 (GPP_E_6).
- `GPLR` is used by `SSDT-5` as the `I2C1.TPL1` (TrackPoint) power/reset auxiliary GPIO.
- This proves **GPP_E is already used by a board device** (TrackPoint power/reset), so `GPDI = g14p4` (touchpad IRQ) is a plausible candidate. It is **not proof**: the touchpad IRQ may be another pin.

## 5. Candidate table

| Candidate | Field | Known value | If it matches `0x000E0004` | If not |
|---|---|---|---|---|
| Touchpad IRQ | `GPDI` | unknown | Strong: GPP_E used, level IRQ, plausible | Look elsewhere |
| TrackPoint IRQ | `GPLI` | unknown | Possible; `Exclusive`, not wake | Not this device |
| Bluetooth IRQ/wake | `GBTI` | unknown | Possible; but `Edge` is less likely to form a level storm | Not this device |
| Bluetooth kill | `GBTK` | unknown | Output; can still set GPE STS, but not a device IRQ | Not this device |
| Fingerprint IRQ | `GFPI` | unknown | Possible; check `FPTT`/`SDS7/8` | Not this device |
| Fingerprint power/reset | `GFPS` | unknown | Output; can set GPE STS | Not this device |
| WWAN/WLAN/SD/PCIe wake | `WWKP/WLWK/PSW2/PSWP` | g11p9/g11p23/g12p4/g12p5 | — | **Level 4 excluded** |
| SATA DEVSLP/strap | none | — | All fields mismatch; PADCFG0 PMODE=1/native, no owner | Any field matches |

## 6. E3b read-only design

Script: `scripts/e3b_gnvs_probe.py`, SHA256 `97caf41e…`, **not executed**; F v2 audit PASS.

1. Verify `/sys/firmware/acpi/tables/DSDT` SHA256 `b97a49fa…b44c`; fail closed.
2. Parse `GNVS`/`PNVA`/`SANV` bases from the same AML; constants only as fallback.
3. `/proc/iomem` must show ACPI NVS/non-RAM for all three; no System RAM overlap.
4. Read `GNVS 0x3E0..0x4C0` (SDS/FPTT/TPDT + GPIO fields) and the full GNVS; scan with 24-bit mask; check `PINR()` 8-bit group/pin pairs.
5. Optional `--read-pad`: exact `PADCFG0/1 @ LPCB+0x6A0AB0/AB4`, GPE STS/EN `+0x14C/+0x16C`, HOSTSW_OWN `+0xBC`, PAD_OWN `+0x40`; 4-byte aligned/width; fail closed outside `GPI0._CRS`.
6. `/dev/mem` O_RDONLY; mmap PROT_READ; output only `e3b.json`/`e3b.txt`; no register/sysfs/EFI/disk write; no reboot.

## 7. Interpretation

- If exactly one of `GPDI/GBTI/GFPI/GFPS/GBTK/GPLI` (plus `WBBR`) equals `0x000E0004` → that device is the likely board owner; cross-check its `_STA`/SDS/FPTT and PADCFG0.
- If none matches and PADCFG0 shows PMODE=1/native or output/high-Z with no driver → SATA DEVSLP/strap hypothesis; `GEN0` risk is lower.
- If none matches but PADCFG0 shows GPIO input + level + a device owner → the value may be stale/configured elsewhere; continue with pinmux/pin ownership.

## 8. Status / unresolved

- GNVS offsets, encoding, consumers: **Level 1/2**.
- `GPLR=GPP_E_6` and GPP_E group in use: **Level 1** observation; `GPDI=g14p4` is **Level 3**.
- Actual `GPDI/GBTI/GFPI/GFPS/GBTK/GPLI` values: **unknown**; E3b needed.
- PMODE/level/latch/GEN setter: **unknown**.
- Do not install any `GEN0` artifact before E3b and separate authorization.
