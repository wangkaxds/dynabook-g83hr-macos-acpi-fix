# E3b-2 — Next read-only experiment plan (design only)

> Status: design, not executed. **I3 review says do not make E3b-2 the default next step**:
> Stage 0 (user/visual/macOS runtime) and Stage 1 (public data) come first; if C has no
> perceptible loss and no 0x6F wake is needed, C is the end state. Use E3b-2 only if B1 or
> precise repair is still desired after Stage 0/1. See `phase3/I3-experiment-value.md`.
> Script is read-only. F v1 audit (`F-e3b2-script-audit.md`)
> covered `ce221ba6…`; F v2 (`F-e3b2-script-audit-v2.md`, SHA256 `efb19da7…`) covers the
> current `e9271d38…` and says **YES** for one read-only run. It notes only a narrow
> `--outdir` name guard gap for the exact path `/dev`; use `<LINUX_OUT>/...` and do not
> run with `--outdir /dev`. The script includes fixes for the listed conditions
> (System-RAM rejection, dword0-only GPE words, realpath/phase guard, mmap→pread fallback,
> monotonic time, CSV error column).
>
> No hardware register write, no RW1C/GEN0/CAGS, no EFI/ACPI/BIOS change, no SSDT install,
> no reboot in this plan except the user-approved Linux boot itself. No S3 in this round.

## 1. Goal

Close the two remaining evidence gaps:

1. Is GPP_E_4 really an **orphan ACPI GPE** (no ACPI consumer, no driver owner), or is it
   a live device wake/IRQ?
2. Is the pad a **continuous high level**, a **one-time latch**, or a **floating/pulsing**
   input? This decides whether `CAGS` alone could work, or `GEN0` is required.
3. Explain the reported `0xFFFFFFFF` manual `/dev/mem` read by comparing access methods.

No write experiment is included.

## 2. Script

`E3B-INVESTIGATION/scripts/e3b2_readonly_probe.py`
SHA256: `e9271d3844cc4aa6a3689806a243146a3503a0b1ba8cbbde1f2cc5691dc2cb01`

Read-only design:

- `/dev/mem` opened `O_RDONLY`; `mmap(PROT_READ)`; `pread` fallback.
- No `pwrite`/`os.write`/`ioctl`/`setpci`/`devmem` write/`outb`/sysfs write.
- `--plan-only` returns before `/dev/mem` is opened.
- Fail closed on DSDT mismatch, missing `iomem=relaxed`, or missing `INT34C5/6` coverage.
- Only writes result files under `--outdir`.

What it does:

1. DSDT hash + `/proc/iomem` + INT34C5 checks.
2. Read-only system capture: `runtime_status`, debugfs pinctrl (`pins`, `pinmux-pins`,
   `pinconf-pins`), `/sys/kernel/debug/gpio`, `/proc/interrupts`, filtered `dmesg`, `gpioinfo`.
3. Method comparison at target + neighbor: `mmap`, `pread`, `devmem` (if present), `dd`.
4. Full GPP_E sweep (25 pads): PADCFG0/1, HOSTSW_OWN, PAD_OWN; **GPE STS/EN dword0 only**
   (pads 0–24); do not read dword1–3 as GPP_E.
5. Target snapshot and 20 Hz time-series sampling of RX, STS bit4, GEN bit4, HOSTSW bit4,
   PAD_OWN, `gpe6F`, `gpe6E`, `sci`.

**Not covered by this script (I3 review):** `REVID`, `PADBAR`, `MISCCFG`, `PADCFGLOCK/TX`,
`GPI_IS/GPI_IE`, `/dev/port` PCH GPE0, ACPI `0x8C` parser, SANV. If needed, use a small
read-only `devmem <addr> 32` control block (no value argument) or a separately audited
delta script; do not assume the script covers them.

## 3. Run order (Linux / SystemRescue)

```bash
mkdir -p <SD_MOUNT>
mount /dev/mmcblk0p1 <SD_MOUNT>
mkdir -p <LINUX_TOOLS> <LINUX_OUT>
cp <SD_MOUNT>/gpe-diag/e3b2_readonly_probe.py <LINUX_TOOLS>/
sha256sum <LINUX_TOOLS>/e3b2_readonly_probe.py
# expected e9271d3844cc4aa6a3689806a243146a3503a0b1ba8cbbde1f2cc5691dc2cb01

python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --plan-only \
  --outdir <LINUX_OUT>/e3b2-plan
```

If plan-only passes:

```bash
python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 20 \
  --phase baseline --outdir <LINUX_OUT>/e3b2-baseline
```

Then one phase per physical action (15–20 s each):

| Phase | User action during the sample |
|---|---|
| `baseline` | none; lid open; no cable change |
| `touchpad` | move finger and click/drag on the clickpad |
| `fingerprint` | press the fingerprint area (only if the unit has a sensor) |
| `usbc` | plug/unplug a USB-C device or cable (repeat) |
| `ac` | unplug/plug the AC adapter (repeat) |
| `idle` | no action again |

Commands:

```bash
python3 <LINUX_TOOLS>/e3b2_readonly_probe.py --seconds 15 \
  --phase touchpad --skip-methods --skip-sweep --skip-capture \
  --outdir <LINUX_OUT>/e3b2-touchpad
# ... repeat for each phase
```

Do **not** close the lid, do not suspend, do not toggle rfkill/sysfs, do not run `--read-pad`
(it is always read-only in this script).

Save and power off:

```bash
DEST=<SD_MOUNT>/gpe-diag/e3b2-$(date +%Y%m%d-%H%M%S)
mkdir -p "$DEST"
cp -a <LINUX_OUT>/e3b2-* "$DEST"/
sync
umount <SD_MOUNT>
poweroff
```

## 4. Interpretation

| Observation | Meaning |
|---|---|
| Full sweep: only pin4 `STS=1 & GEN=1`; pin2 STS-only; pin16 GEN-only | Confirms E3b; no new 0x6F source |
| pinctrl shows no driver / `ACPI:Event` / unclaimed for GPP_E_4 | Orphan ACPI GPE; B1 software-safe |
| pinctrl shows a driver consumer, or HOSTSW bit4=1 | B1 could affect a live device; stop and re-evaluate |
| `RX=1` in every sample; `gpe6F` ~352/s | Continuous high level; `GEN0` needed |
| `RX` toggles or is mostly 0 while STS stays 1 | One-time latch or pulse; `CAGS` may suffice, but `GEN0` still safe |
| `RX` changes only in one phase | Candidate device: touchpad/fingerprint/USB-C/AC |
| `mmap` valid but `pread`/`devmem`/`dd` = `0xFFFFFFFF` | Access-path difference; explains the manual read |
| All methods valid after `runtime_status=active` | Earlier manual read likely before runtime resume |
| `gpe6F` continues with `GEN` bit4=0 (future write test) | Another 0x6F source; B1 insufficient |

## 5. Falsification / stop conditions

- DSDT hash or INT34C5 coverage mismatch: stop; do not read.
- Any target address outside INT34C5/6: stop.
- A driver claims GPP_E_4 or `HOSTSW_OWN` bit4=1: B1 safety case is weakened; do not write.
- AML byte-level search finds a consumer: orphan conclusion is false; do not write.
- The pad is a present-device wake that the user needs: do not use `GEN0` without a handler/root fix.
- `RX` toggles randomly: floating input; `GEN0` suppresses the storm, but a pad pull/BIOS fix is the true root fix.

## 6. What this experiment does **not** do

- No `GEN0`, `CAGS`, RW1C, `GEN=0`, `devmem` write, `setpci` write.
- No EFI/config.plist/SSDT/BIOS/EC change.
- No S3 (separate authorization; the EC `0x6E` path is separate).
- No B1 installation.

## 7. Decision tree after E3b-2

1. **Orphan + continuous high + no driver** → B1 `GEN0(0x000E0004)` is the precise software fix;
   prepare pre-write checklist and request separate authorization.
2. **Orphan + latch** → `CAGS(0x000E0004)` alone may stop the storm; B1 optional for persistence.
3. **Live device wake/IRQ** → do not use `GEN0`; design a handler or root fix, or keep the global
   mask until the device is understood.
4. **Floating input** → `GEN0` stops the storm; consider a pad pull/BIOS fix as the true root fix.
5. **Another 0x6F source** → re-run the full sweep and E3-style scan; do not write.
