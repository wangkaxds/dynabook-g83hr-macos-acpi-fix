# Sanitizing a diagnostic bundle

`tools/linux/linux-gpe-diag.sh` produces a bundle that is useful for research
but **not safe to publish as-is**. It contains:

- SMBIOS serials/UUIDs (system, board, chassis);
- disk serials, USB serials, MAC addresses;
- full OEM ACPI tables (including MSDM on some machines);
- local paths and app names.

Use the sanitizer before sharing:

```sh
python3 tools/linux/sanitize-gpe-bundle.py /path/to/raw-bundle /path/to/clean-bundle
```

It removes `acpi-tables/`, `dmidecode*`, `lsblk*`, `lsusb*`, `lspci-vv*`,
binaries, and replaces home paths/MACs/UUIDs/emails/private IPs and labeled
serial fields. **Review** `SANITIZE-NOTES.txt` and every remaining file before
uploading.

## Policy

- Do not publish full OEM ACPI tables or BIOS binaries. Keep hashes and
  minimal analysis excerpts.
- Do not publish full EFI/config or `PlatformInfo`/SMBIOS identities.
- Do not publish private emails/communications.
- If a file cannot be sanitized reliably, exclude it and publish a summary or a
  reproduction method instead.

See `docs/PUBLICATION-COVERAGE.md` and `research/REDACTION.md`.
