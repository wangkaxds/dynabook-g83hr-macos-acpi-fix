# Evidence

Public evidence artifacts that are not full raw dumps:

- `EVIDENCE-LEVELS.md` — L1–L4 definitions and status labels.
- `acpi/DSDT-EXCERPTS.md` — targeted `GGPE`, `_L6F`, `AL6F`, `GPCL`, `PNVA` excerpts with
  DSDT/SSDT5 hashes. No full DSDT and no AML binary.
- `acpi/TABLE-HASHES.txt` — ACPI table SHA256 list; MSDM omitted.
- `usb/06CB-00D4-descriptors.txt` — USB descriptors for the fingerprint WBDI device;
  device serial redacted.

Raw CSVs/JSON live under `experiments/`. `run/acpi/*` binary tables are deliberately absent.
