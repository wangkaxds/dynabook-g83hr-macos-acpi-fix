# C2 derived ACPI analysis

Outputs from the C2 AML helpers in `tools/acpi/c2/` against the BIOS 8.60
decompiled DSDT/SSDT tree. They are **derived analysis**, not raw firmware:

- `calls.txt` — helper/method call index;
- `helper_calls.json`, `gnvs_fields.json`, `sanv_fields.json`,
  `aml_scan.json` — field offsets and name scans.

The original DSDT/SSDT `.dsl` is not redistributed. Line numbers are tied to
that specific disassembly; re-run the helpers on your own tables and check the
table hashes in `evidence/acpi/TABLE-HASHES.txt`.
