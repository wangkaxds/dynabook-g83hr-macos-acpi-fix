# E3b-2 — Read-only GPP_E / GPE probe (Linux handoff)

> Read-only. No register write, no RW1C/GEN0/CAGS, no EFI/ACPI/BIOS change, no SSDT install.
> Script: `e3b2_readonly_probe.py`
> SHA256: `e9271d3844cc4aa6a3689806a243146a3503a0b1ba8cbbde1f2cc5691dc2cb01`
> F v2 audit: `F-e3b2-script-audit-v2.md` (SHA256 `efb19da7…`): **YES** for one read-only run;
> no hardware write path. Narrow caveat: do **not** use `--outdir /dev`; use `<LINUX_OUT>/...`.
> Main report: `13-E3B-COMPREHENSIVE-AUDIT.md`.

## 0. Purpose

Close the remaining E3b gaps:

1. Is GPP_E_4 **persistent high**, a **one-time latch**, or **floating/active-low**?
2. Is GPP_E_16 a second live orphan (`GEN` bit16=1, `STS` bit16=0)?
3. Why did the manual `/dev/mem` read return `0xFFFFFFFF` while the E3b script read valid data?
4. Is there any pinctrl/IRQ/ACPI consumer for pin 324?

No write experiment. No S3 in this run.

## 1. Boot and copy

- Boot SystemRescue (4 GB UDisk); keep the SD card inserted.
- Kernel cmdline must contain `iomem=relaxed`.
- Mount the SD (usually `mmcblk0p1`; if auto-mounted, use its mountpoint):

```bash
mkdir -p <SD_MOUNT>
mount /dev/mmcblk0p1 <SD_MOUNT>
mkdir -p <LINUX_TOOLS> <LINUX_OUT>
cp <SD_MOUNT>/gpe-diag/e3b2_readonly_probe.py <LINUX_TOOLS>/
sha256sum <LINUX_TOOLS>/e3b2_readonly_probe.py
# expected e9271d3844cc4aa6a3689806a243146a3503a0b1ba8cbbde1f2cc5691dc2cb01
```

If the hash differs: stop.

## 2. Plan-only

```bash
python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --plan-only \
  --outdir <LINUX_OUT>/e3b2-plan
```

Require:

- DSDT `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`;
- `iomem=relaxed`;
- `INT34C5:00` covers `0xFD6A0000–0xFD6AFFFF`;
- all six target addresses `ok`.

If any fails: stop.

## 3. Baseline (full sweep + method comparison + sampling)

```bash
python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 20 \
  --phase baseline --outdir <LINUX_OUT>/e3b2-baseline
```

Optional read-only controls (no write; skip if `devmem` is unavailable):

```bash
devmem 0xFD6A0000 32   # REVID; expect != 0xFFFFFFFF
devmem 0xFD6A000C 32   # PADBAR; expect low 16 bits == 0x0700
devmem 0xFD6A010C 32   # GPI_IS GPP_E (group 3)
devmem 0xFD6A012C 32   # GPI_IE GPP_E (group 3)
```

`0xA70` is the GPP_E PADCFG group offset, **not** PADBAR; the target `PADCFG0` remains
`0xFD6A0AB0`.

This reads:

- full GPP_E 25-pad `PADCFG0/1`, `HOSTSW_OWN`, `PAD_OWN`;
- `GPI_GPE_STS/EN` dword0 only (pads 0–24; dword1–3 are not GPP_E);
- target `PADCFG0/1`, `STS`, `GEN`, `HOSTSW`, `PAD_OWN`;
- method comparison (mmap/pread/devmem/dd) at target + neighbor;
- read-only pinctrl/debugfs/IRQ/`dmesg`/`gpioinfo` capture;
- 20 s sample: RX, STS bit4, GEN bit4, `gpe6F`, `gpe6E`, `sci`.

## 4. Device-interaction phases

Run each 15 s; use `--skip-methods --skip-sweep --skip-capture` to avoid repeating the
full capture:

```bash
python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 15 \
  --phase touchpad --skip-methods --skip-sweep --skip-capture \
  --outdir <LINUX_OUT>/e3b2-touchpad

python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 15 \
  --phase fingerprint --skip-methods --skip-sweep --skip-capture \
  --outdir <LINUX_OUT>/e3b2-fingerprint

python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 15 \
  --phase usbc --skip-methods --skip-sweep --skip-capture \
  --outdir <LINUX_OUT>/e3b2-usbc

python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 15 \
  --phase ac --skip-methods --skip-sweep --skip-capture \
  --outdir <LINUX_OUT>/e3b2-ac

python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 15 \
  --phase idle --skip-methods --skip-sweep --skip-capture \
  --outdir <LINUX_OUT>/e3b2-idle
```

Physical actions:

| Phase | Action |
|---|---|
| `baseline` | none; lid open; no cable change |
| `touchpad` | move finger / click-drag |
| `fingerprint` | press the clickpad fingerprint area **only if the unit has one** |
| `usbc` | plug/unplug a USB-C device/cable (repeat) |
| `ac` | unplug/plug AC (repeat) |
| `idle` | none |

Do **not** close the lid, do not suspend, do not write sysfs/rfkill, do not run `--outdir /dev`.

## 5. Save and poweroff

```bash
mountpoint -q <SD_MOUNT> || mount /dev/mmcblk0p1 <SD_MOUNT>
DEST=<SD_MOUNT>/gpe-diag/e3b2-$(date +%Y%m%d-%H%M%S)
mkdir -p "$DEST"
cp -a <LINUX_OUT>/e3b2-* "$DEST"/
sync
umount <SD_MOUNT>
poweroff
```

Remove the 4 GB UDisk; boot macOS; the SD stays in the slot. Results are under
`<SD_VOLUME>/gpe-diag/e3b2-<time>/`.

## 6. Interpretation

| Observation | Meaning |
|---|---|
| Only E4 `STS&GEN=1`; E16 `GEN=1/STS=0` | Confirms E3b; E16 is a second orphan |
| E16 `PADCFG0/1` looks like a live wake / ISH | B1 must preserve/handle E16; do not clear it blindly |
| RX=1 in every sample; gpe6F ~352/s | Persistent high; GEN0 needed |
| RX mostly 0 or toggling while STS stays 1 | Latch/floating/edge; CAGS-only may be viable |
| RX changes only in one phase | Candidate device: touchpad/fingerprint/USB-C/AC |
| pinctrl/IRQ shows a driver consumer for pin 324 | B1 may break a live device; stop |
| mmap valid but pread/devmem/dd = 0xFFFFFFFF | Access-path/address/boot difference; explains manual read |
| All methods agree after runtime active | Earlier manual read likely wrong address/PCI config |

## 7. Stop conditions

- DSDT/INT34C mismatch; any target read is `0xFFFFFFFF` without a second method.
- A driver claims pin 324 or `HOSTSW_OWN` bit4=1.
- ACPI/AML consumer found (C2 says none in tables; runtime finding would change it).
- `RX` toggles randomly: stop and preserve data; do not write.
- Any unexpected output write path.

## 8. Safety

- No `GEN0`, `CAGS`, RW1C, `GEN=0`, `devmem` write, `setpci` write.
- No EFI/config/SSDT/BIOS/EC change; no S3.
- Only result files under `<LINUX_OUT>/...`; no `/dev` outdir.
- `--plan-only` first; use the expected boot.
