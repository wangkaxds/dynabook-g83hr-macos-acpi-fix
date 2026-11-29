# UPSTREAM — what was reused, what changed

## Reference project

| Item | Value |
|---|---|
| Repository | https://github.com/soimy/dynabook-g83hs-acpi-fix |
| Commit audited | `60c2af9909e46d0d44caf79f14fbec770bb59c2f` |
| Commit date | 2026-11-18 |
| Author | Shen Yiming |
| License | MIT |
| Target | Dynabook G83/HS, BIOS 8.90, Linux (Omarchy, kernel 7.2.15) |

At the time of this port the upstream `HEAD` was still `60c2af99…`; no newer
commit was available. Re-check with:

```bash
git ls-remote https://github.com/soimy/dynabook-g83hs-acpi-fix.git HEAD
```

## What the upstream does

0. Note: `acpi/manifest.json` only registers the CHRG SSDT. The three GPP_E4
   AML payload hashes are hardcoded in `fix/gpp_e4_fix.py` instead.
1. Refuses to run unless DMI is `dynabook G83/HS`, board `A010D/0001`, BIOS
   `Version 8.90`, DSDT OEM revision `0x20240103`, and the INT34C5 GPIO window
   is present.
2. Loads a compiled SSDT through Linux `acpi_configfs`.
3. The SSDT maps `LPCB + 0x006A014C` (length `0x24`), defines `E4ST` (STS) and
   `E4ER` (EN), and a 1-bit `E4EN` at EN bit 4.
4. Guards: `LPCB == 0xFD000000`, `GGPE(0x090E0004) == 0x6F`, and
   `(PADCFG0 & 0x06BE3F00) == 0x00080100`.
5. Writes `E4EN = 0` (disable) or `E4EN = 1` (restore), logs before/status/after,
   and relies on the Python loader to read the receipt and clean up configfs.
6. A sleep helper restores bit 4 before sleep and re-clears it after resume;
   systemd units provide start/stop ordering.

## Reused in this project

- The **register layout**: `GPI_GPE_STS` at `LPCB + 0x6A014C` (dword 0),
  `GPI_GPE_EN` at `+0x20`, target bit 4, 32-bit access.
- The **identity mask** `PADCFG0 & 0x06BE3F00 == 0x00080100`.
- The **32-bit RMW + readback** pattern and the "clear bit 4 only" rule.
- The idea of a **readback receipt** (here a namespace name, not `/dev/kmsg`).

## Changed for macOS / G83/HR

| Upstream | This project | Why |
|---|---|---|
| Linux `acpi_configfs` loader | OpenCore `ACPI → Add` SSDT | macOS has no configfs |
| `verify_machine()` DMI strings | ACPI-side hardware guards; user-side checklist | AML cannot read DMI; avoid copying BIOS strings |
| `GGPE(...) == 0x6F` | **Removed**; hardware identity guards | On our C baseline patch #20 makes `GGPE` return **0x69**, so the upstream guard would refuse to run |
| `Debug` prints / `/dev/kmsg` | `\_SB.E4RS` result code | no `/dev/kmsg` on macOS |
| systemd sleep service | documented resume risk; no daemon | no systemd; Layer 1 does not add a kext |
| DSDT OEM-rev pin | DSDT SHA256 + PADCFG0/PADBAR/LPCB guards | DSDT may differ; identity must be local |
| `E4EN=1` restore path | **no re-enable path** in the candidate | restoring bit 4 can re-arm the shared GPE; rollback is "remove SSDT + reboot" |

## What was not copied

- No Python loader, systemd unit, configfs helper, or Linux-specific AML.
- No upstream binary/EFI/kext.
- No upstream `verify_machine()` string checks (they would reject G83/HR).

## What upstream does not prove for this machine

- BIOS 8.60 / DSDT `0x20230620` behaviour.
- macOS `AppleACPIPlatform` execution order and MMIO access.
- Board-level net of GPP_E_4.
- E16 (`GEN16=1`) behaviour after a mask.
- S0ix/S3 resume rewrite of `GPI_GPE_EN`.
- That clear-and-restore causality holds on G83/HR.

## Attribution

See `NOTICE.md`. If you reuse this project's ASL or text, keep the upstream MIT
notice and this project's MIT/CC BY notices.
