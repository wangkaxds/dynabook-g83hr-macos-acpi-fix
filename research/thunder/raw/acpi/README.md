# ACPI table metadata (not the tables)

This directory contains only table names/counts from the THUNDER capture:

- `ls.txt` — table listing;
- `names.txt` — method/namespace name counts.

The full OEM DSDT/SSDT AML binaries and the decompiled `DSDT.dsl` are **not
redistributed**. They are third-party firmware content; the repository keeps:

- table hashes and versions in `evidence/acpi/TABLE-HASHES.txt`;
- minimal, necessary method excerpts in `evidence/acpi/DSDT-EXCERPTS.md`;
- self-written call-chain/register analysis in `research/architecture/` and
  `research/phase9/`.

The MSDM table (Windows activation) is deliberately excluded.

To reproduce the extraction on a machine you own, use `acpidump`/`acpixtract`
or `iasl -d` on your own firmware; do not use this repository to obtain the
vendor firmware.
