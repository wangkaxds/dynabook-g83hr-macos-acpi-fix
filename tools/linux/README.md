# Linux read-only capture tools

## `linux-gpe-diag.sh`

One-boot diagnostic bundle collector for a Dynabook G83/HR-class machine.

**Read `../SAFETY.md` first.** It:

- reads `/proc`, `/sys`, `dmidecode`, `lsblk`, `lsusb`, `lspci`, ACPI debugfs;
- `modprobe`s `acpi_debugger`/`ec_sys` and mounts debugfs (kernel side effects);
- evaluates a fixed list of AML names via `acpidbg` (a control method could
  have side effects; the list is intended to be data fields);
- copies full OEM ACPI tables into the bundle;
- documents a mask/unmask test but does **not** execute it.

The output bundle is **not** safe to publish as-is. Sanitize it:

```sh
python3 sanitize-gpe-bundle.py /path/to/raw-bundle /path/to/clean-bundle
```

The sanitizer removes `acpi-tables/`, `dmidecode*`, `lsblk*`, `lsusb*`,
`lspci-vv*`, binaries, and replaces home paths/MACs/UUIDs/emails/private IPs
and labeled serial fields. Review `SANITIZE-NOTES.txt` and the remaining files
before sharing.

## Other Linux probes

The E2/E3/E3b/E3b-2/E3b-3 scripts are kept with their experiment bundles:

- `experiments/e2-e3/scripts/`
- `experiments/e3b/`
- `experiments/e3b2/`
- `experiments/e3b3/`

E3/E2 are hardcoded for BIOS 8.60 and do not enforce the DSDT hash. E3b/E3b-2/
E3b-3 have identity gates; read their headers and `docs/tools/AUDIT-STATUS.md`.
