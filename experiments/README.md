# Experiments

Read-only Linux experiments from the frozen project. No hardware writes were performed.

| Directory | Status | Notes |
|---|---|---|
| `e2-e3/` | Executed 2026-11-28 | SD-card three-phase control + E3 GPIO probe |
| `e3b/` | Design; **NOT EXECUTED** | E3b-1 GNVS probe; superseded by E3b-2 |
| `e3b2/` | Executed once 2026-11-28 10:21 | GNVS/PADCFG read-only run |
| `e3b3/` | Executed once 2026-11-28 23:33 | Consolidated run + fingerprint formal/VOID |

Labels are preserved:

- **VOID** is a manual label on the second fingerprint run, not a machine state.
- **NOT EXECUTED** marks design artifacts that were never run.
- `PIN-IDENTITY.md` contains known errors; always read it with
  `errata/ERRATA-20261129.md`.

All CSVs/JSON are published with `boot_id`, USB serial, machine serial/UUID and local paths
redacted. Counter/register values are unchanged. No ACPI binary table is included.
