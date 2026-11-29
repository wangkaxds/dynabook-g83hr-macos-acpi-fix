# E3b — Read-only GNVS / GPP_E_4 probe (Linux handoff)

> Read-only. No register write, no GPIO/ACPI/EFI change, no reboot command in the script.
> Script: `e3b_gnvs_probe.py`, SHA256 `97caf41efa2395f05ccd274127602209255fd0b0c8b60c6835d926e089cfef13`.
> F v2 audit: `agents/F-e3b-script-audit-v2.md` (SHA256 `5a38ff8a…`): hardware read-only PASS; default/plan-only safe; `--read-pad` approved for one read-only run after plan-only checks; pad values still require cross-check.

## 0. Purpose

Read the GNVS GPIO descriptors that E3 did not capture (`0x465..0x47D`) and, optionally, the exact GPP_E_4 PADCFG/GPE registers, to decide whether GPP_E_4 is:

- touchpad IRQ (`GPDI`), TrackPoint (`GPLI`), Bluetooth (`GBTI/GBTK`), fingerprint (`GFPI/GFPS`), or
- an unused SATA DEVSLP/strap.

No SD-card removal is needed.

## 1. Boot and copy

- Boot SystemRescue from the 4GB UDisk; keep the SD card inserted.
- Kernel cmdline must contain `iomem=relaxed`.
- Mount SD (or use its auto-mount):

```bash
mkdir -p <SD_MOUNT>
mount /dev/mmcblk0p1 <SD_MOUNT>
mkdir -p <LINUX_TOOLS> <LINUX_OUT>
cp <SD_MOUNT>/gpe-diag/e3b_gnvs_probe.py <LINUX_TOOLS>/
```

If `/dev/mmcblk0p1` is absent or already mounted, use `lsblk -o NAME,SIZE,TYPE,MOUNTPOINT` and select the 29GB SD partition; do not mount the 4GB SystemRescue USB.

- Verify hash:

```bash
sha256sum <LINUX_TOOLS>/e3b_gnvs_probe.py
# expected 97caf41efa2395f05ccd274127602209255fd0b0c8b60c6835d926e089cfef13
```

## 2. Run order

### 2.1 Plan-only (no `/dev/mem`)

```bash
python3 <LINUX_TOOLS>/e3b_gnvs_probe.py \
  --plan-only --outdir <LINUX_OUT>/e3b-plan
```

Check the output for:

- DSDT SHA256 `b97a49fa…b44c`;
- GNVS/PNVA/SANV are in ACPI NVS/non-RAM.

`--plan-only` does **not** read `PNVA/PCHS/LPCB`; use the default GNVS run (2.2) to confirm `PCHS=2`, `LPCB=0xFD000000`, and the `INT34C5:00` window.

If any check fails, stop; do not run the next step.

### 2.2 GNVS read (default; no MMIO)

```bash
python3 <LINUX_TOOLS>/e3b_gnvs_probe.py \
  --outdir <LINUX_OUT>/e3b-gnvs
```

This reads GNVS/PNVA/SANV only. It prints/records:

- `GFPS 0x465`, `GFPI 0x469`, `GBTK 0x471`, `GBTI 0x475`, `GPDI 0x479`, `GPLI 0x47D`;
- a 24-bit scan for `(v & 0x00FFFFFF) == 0x000E0004`;
- ACPI device inventory (read-only).

Confirm here: `PCHS=2`, `LPCB=0xFD000000`, and `/proc/iomem` has `INT34C5:00` covering `0xFD6A0000–0xFD6AFFFF`. `--plan-only` does not read these.

### 2.3 Optional exact pad read

Run **only if 2.2** confirms `PCHS=2`, `LPCB=0xFD000000`, and `INT34C5:00` covering `0xFD6A0000`:

```bash
python3 <LINUX_TOOLS>/e3b_gnvs_probe.py \
  --read-pad --outdir <LINUX_OUT>/e3b-pad
```

It reads (O_RDONLY, PROT_READ):

- `PADCFG0 @0xFD6A0AB0`, `PADCFG1 @0xFD6A0AB4`;
- GPE STS `0xFD6A014C`, EN `0xFD6A016C`;
- `HOSTSW_OWN 0xFD6A00BC`, `PAD_OWN 0xFD6A0040`.

The script now requires a covering `INT34C5/INT34C6` window, checks `PCHS=2`/`LPCB=0xFD000000`, and validates the target descriptor. Pad values still require cross-check against GNVS ownership and device state before being used as evidence.

## 3. Interpretation

| Observation | Meaning |
|---|---|
| Exactly one of `GPDI/GBTI/GFPI/GFPS/GBTK/GPLI` equals `0x000E0004` | Likely board owner; cross-check its `_STA`/SDS/FPTT and PADCFG0 |
| No field matches; `PADCFG0.PMODE=1` (native) | Supports SATA DEVSLP/strap; GEN0 risk lower |
| No field matches; `PMODE=0`, RX input, level, driver owns pin | Device IRQ/wake; GEN0 only suppresses its GPE/wake |
| `PADCFG0.TX=1` / output | Output-driven strap; a GPE can still latch |
| All fields mismatch and no consumer | Likely unused/strap; still confirm PMODE |

Remember: a normal device IRQ acks via `GPI_IS`/`GPI_IE` (`0x100/0x120`), not `GPI_GPE_STS` (`0x140`); “device works” does not prove the GPE STS is clear.

## 4. Save and return

```bash
mkdir -p <SD_MOUNT>
mount /dev/mmcblk0p1 <SD_MOUNT>
DEST=<SD_MOUNT>/gpe-diag/e3b-$(date +%Y%m%d-%H%M%S)
mkdir -p "$DEST"
cp -a <LINUX_OUT>/e3b-* "$DEST"/
sync
umount <SD_MOUNT>
poweroff
```

- Remove the 4GB UDisk after poweroff; boot macOS normally (F12 → internal SSD if needed).
- Results are under `<SD_VOLUME>/gpe-diag/e3b-<time>/`.

## 5. Safety

- No `--read-pad` unless plan-only passes.
- No writes to `/dev/mem`, sysfs, EFI, ACPI tables, or internal disks; the only permitted write is the result files under the SD card's `gpe-diag/`.
- No SD-card removal in E3b.
- No `GEN0`/`CAGS`/RW1C; this is not a repair run.
- If `/dev/mem` is denied, check `cat /proc/cmdline | grep iomem=relaxed`; if missing, reboot and add it. Do not use `devmem` write.
- If the script reports `REFUSE`/`ABORT`, stop and preserve the output.
