# Stage 2 script audit status (2026-11-28)

## 1. Exact version

| Item | Value |
|---|---|
| Script | `phase4/scripts/e3b3_readonly_probe.py` |
| SHA256 | `faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01` |
| Lines | 1885 |
| Author status label | `UNAUDITED DESIGN ARTIFACT` (static header) |
| Independent audit | `phase4/F-redteam.md`, SHA256 `97f33e61e301a64916f9eb577c6ed03cad072558de9fa282261cc37501441d21` |
| F final verdict | **FINAL: PASS** — read-only-audited for the one-boot experiment; not authorized to execute without user approval |

## 2. Why the header still says UNAUDITED

The `UNAUDITED` string is the author's (Agent E) static header, written before the independent
F follow-up audit. F's final PASS is recorded in `F-redteam.md` (the `FINAL: PASS` line at
the end of the follow-up section). **Do not edit the script header to change this label**:
any byte change would change the SHA256 and invalidate the exact version the user approved
(`faf81fd7…`) and the DSH prompt hash. The audit status is external and authoritative for
this Stage 2 run; the script content is unchanged from the audited version.

F's residual: trusted-path symlink/TOCTOU only; the intended environment is a clean
SystemRescue image, and the script has no hardware write path. The author's UNAUDITED label
is therefore a provenance label, not a finding of an unaudited script.

## 3. Audit findings already fixed

F's follow-up found S1–S6; the current `faf81fd7…` contains:

- S1: E16 2-bit PAD_OWN uses `0x44`; 4-bit uses `0x48`.
- S2: finite/range validation for `--seconds`, `--pch-seconds`, `--interval`.
- S3: `hardware_writes: 0` + `result_files_written`.
- S5: per-pad `check_mmio` in the GPP_E sweep.
- S6: `which_tool()`/`run_tool()` trusted paths for dmidecode/lsblk/lsusb/lspci/dmesg/
  gpioinfo/dd; `devmem`/`busybox` use resolved paths.

## 4. Authorization boundary

This is **one Linux read-only experiment**, manually entered by the user:

- Allowed: `/dev/mem`/`/dev/port` O_RDONLY reads, sysfs/debugfs/proc reads, `lsusb`/`lspci`/
  `dmesg`/`gpioinfo` reads, result files on the SD card.
- Forbidden: B1, T4a, GEN0, CAGS, any register write, S3/suspend, EFI/config/SSDT/ACPI/
  BIOS/EC change, package installation, third-party module/kext.
- C (`Backups/stable-hardmask-20261127-1938/OC/config.plist`,
  SHA256 `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`)
  remains unchanged.
- The main agent will not reboot or enter Linux; the user enters manually.

## 5. Expected checksums

```text
script       faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01
F report     97f33e61e301a64916f9eb577c6ed03cad072558de9fa282261cc37501441d21
E plan       af06510ac689853c42eae81527c4b8c8f9f2c2b886a8397031e58cf434132d9a
phase3       fedfc7db76e2708c09726c6de6c13cf4b80b89043afcc93802401c5707fea1ca
C config     469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893
```
