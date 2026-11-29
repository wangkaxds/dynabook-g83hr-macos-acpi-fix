# 04:52 UTC Linux capture — storm not reproduced

**Conditions:** 2026-11-28 04:52 UTC; SystemRescue Linux 6.18.60-1-lts;
Dynabook G83/HR, BIOS 8.60; read-only. This is an earlier boot than the
05:35 capture in `research/thunder/raw/linux/`.

`SUMMARY.txt` reports `gpe6F +0/10s`, `STS disabled` (“NOT REPRODUCED”). By
05:35 the same boot showed ~352–359/s and `STS enabled`. The enable event
between those times was **not captured**; this bundle is the negative side of
that gap.

Files:

- `SUMMARY.txt`, `gpe-rates.txt`, `gpe-0.txt`, `gpe-10.txt` — GPE/rate summary;
- `dmesg.txt`, `journal-kernel.txt`, `acpi-errors.txt` — kernel logs;
- `ec-io.txt`, `ec-gpe.txt` — EC state;
- `ps-cpu.txt`, `top-threads.txt` — CPU/thread state;
- `acpi-tables-list.txt`, `acpi-tables-sha256.txt` — table names/hashes (no
  binary tables);
- `gpeA.log`, `bc.log`, `run_bc.sh` — E2/E3 console/tool copies (also under
  `experiments/e2-e3/`).

Identifiers were redacted. Full OEM ACPI tables are not included. Read with
`research/thunder/CORRECTIONS.md` and `docs/OPEN-QUESTIONS.md`
(“time-to-storm gap”).
