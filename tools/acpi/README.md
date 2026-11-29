# ACPI AML analysis helpers (C2)

Read-only Python helpers used to scan a decompiled DSDT/SSDT tree. They do not
open `/dev/mem`, write registers, or change EFI/config.

| Script | What |
|---|---|
| `aml_scan.py` | AML byte/name scan |
| `calls.py` | method call extraction |
| `extract_prw.py` | `_PRW`/GPE extraction |
| `gnvs_offsets.py` | GNVS field offsets |
| `gpio_desc_scan.py` | GPIO descriptor scan |
| `gpio_spans.py`, `gpio_spans2.py` | GPIO span extraction |

Inputs are a decompiled `.dsl` tree (not included; OEM tables are not
redistributed). Line numbers are tied to the BIOS 8.60 disassembly; re-run on
your own tables and verify hashes before trusting output.

Derived JSON/TXT from the original run are in
`research/phase9/c2-derived/`. These are analysis artifacts, not hardware
evidence.
