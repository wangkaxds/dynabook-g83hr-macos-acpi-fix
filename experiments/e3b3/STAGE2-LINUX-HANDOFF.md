# Stage 2 — Linux read-only handoff (one boot)

> Authorized: **one** consolidated read-only Linux experiment. The user enters Linux
> manually. The main agent does not reboot or enter Linux. C remains unchanged; no B1/T4a/
> GEN0/CAGS/register write/S3/EFI/ACPI/SSDT/BIOS/EC/third-party module.

## 1. Approved artifacts (SD)

Copy/verify these on the SD card `gpe-diag/`:

| Artifact | SD path | SHA256 |
|---|---|---|
| Probe script | `e3b3_readonly_probe.py` | `faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01` |
| DSH prompt | `DSH-GO-PROMPT-STAGE2.md` | see `phase4/SHA256SUMS.txt` |
| Plan | `phase4/E-linux-plan-v2.md` | `af06510a…` |
| F audit | `phase4/F-redteam.md` | `97f33e61…` |
| Audit status | `phase4/SCRIPT-AUDIT-STATUS.md` | see manifest |
| Phase-3 report | `phase3/PHASE3-REPORT.md` | `fedfc7db…` |
| C config (reference, unchanged) | `Backups/stable-hardmask-20261127-1938/OC/config.plist` | `469ccc87…` |

The script header still says `UNAUDITED`; F's final PASS is authoritative for this exact
hash. Do not edit the script; any byte change invalidates the approved hash.

## 2. Run order

1. macOS: copy script to `<SD_VOLUME>/gpe-diag/e3b3_readonly_probe.py`; verify
   `faf81fd7…`; eject the volume (not the card); shut down normally.
2. Boot SystemRescue 4 GB UDisk; add `iomem=relaxed` to the kernel line.
3. Mount SD, copy script to `<LINUX_TOOLS>/`, verify hash.
4. Mount debugfs if needed; create `OUT=<SD_MOUNT>/gpe-diag/e3b3-<boot_id8>-<UTC>/`.
5. `--plan-only`; require DSDT `b97a49fa…`, `iomem=relaxed`, INT34C5, six targets,
   NVS/SANV, `boot_id`; no `/dev/mem` open.
6. Main run: `--seconds 30 --pch-seconds 5`; no interaction, no lid close.
7. Optional 15 s fingerprint press only if the main run found a candidate and the user
   agrees; it is not required.
8. `sha256sum -c`, `sync`, `umount`, `poweroff`; leave SD in the slot.
9. macOS: verify `SHA256SUMS`, copy the whole `e3b3-*` directory to the Mac; report paths
   and hashes.

## 3. What this run can/cannot decide

Can answer (read-only): E16 current PADCFG/ownership/STS/GEN; GPIO 324/pin 230 consumer;
fingerprint USB/I2C/SPI/HID/ACPI enumeration and driver binding; PCH GPE0 0x6F STS/EN
readability; E4 RX/STS/GEN vs `gpe6F` time correlation; `REVID/PADBAR/MISCCFG/
PADCFGLOCK/GPI_IS/IE`; SANV/overlay; mmap/pread/devmem/dd method differences; local vs
published G83/HS values.

Cannot prove: E4 is the unique physical source; GEN writability/lock; S0ix/S3 persistence;
macOS ACPICA execution; failure rollback; physical board net; that a precise mask is safe.
B1 remains NO-GO even if all read-only results support the mechanism.

## 4. Stop conditions

- Script/DSDT hash mismatch; no `iomem=relaxed`; target outside INT34C5/6 or in System RAM.
- `/dev/mem` open fails (`partial:no-devmem`): stop MMIO; do not change permissions.
- Target `0xFFFFFFFF` with a second method disagreeing: stop interpretation.
- `consumer_flags.any_consumer=true`: finish read-only; no write experiment.
- RX random/floating: save CSV; do not write.
- Any request to write/change EFI/ACPI/BIOS/EC/S3: stop.
- Hang >5 min: long-press power off; preserve SD; report; do not retry repeatedly.

## 5. After the run

Do not install/compile/run B1 or the soimy code. Do not update BIOS. Keep C. Provide
`e3b3-plan.txt`, `e3b3.txt/json`, `SHA256SUMS`, raw CSVs, ACPI table hashes, capture files,
and any fingerprint phase files. The main agent will integrate the results into Phase 4
without relaxing B1.
