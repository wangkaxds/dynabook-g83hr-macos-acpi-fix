# Tool safety and audit status

**No tool in this repository is a general-purpose fix.** Read the class and the
known limitations before running anything.

## Safety classes

| Class | Meaning | Examples |
|---|---|---|
| **R** read-only | Reads files/sysfs; no writes | `gpe_sampler.py`, `e3b*_readonly_probe.py` |
| **R+** read-only with kernel side effects | Mounts debugfs / loads modules / evaluates AML | `linux-gpe-diag.sh` (does not write registers by design) |
| **C** config-write | Modifies an ESP/config/SSDT; requires admin and a backup | `phase8-install-probe.example.sh` |
| **W** hardware-write | Writes a register; **not published as a runnable tool** | Layer 1 SSDT (source/AML only, via OpenCore) |

## Known issues (Phase 9 audit)

1. **Credential-bearing script excluded.** A local macOS helper
   (`Tools/verify_gpe_fix.sh`) contains a literal sudo password. It is **not**
   published. The password must be removed/rotated by the owner. Do not copy it
   from the private archive.
2. **E3/E2 scripts are model-specific.** `gpe_e3_probe.py` hardcodes the
   BIOS 8.60 GNVS/PNVA/SANV bases and GPCL/GPCH tables. It has a DSDT hash in
   the docstring, but the E3 version does not enforce it. Use only on the same
   board/BIOS; prefer E3b/E3b-2/E3b-3, which have identity gates.
3. **`linux-gpe-diag.sh` output contains identifiers and full OEM ACPI tables.**
   Run `sanitize-gpe-bundle.py` before sharing anything. The script also
   `modprobe`s `acpi_debugger`/`ec_sys`, mounts debugfs, and evaluates AML names
   via `acpidbg`; that is not strictly read-only. Do not run the documented
   mask/unmask test.
4. **`<LINUX_OUT>` is a documentation placeholder, not a path.** Public scripts
   now default to `./gpe-results`; if you copy a command from a handoff, replace
   `<LINUX_OUT>` with a real directory.
5. **E3b-2 `/dev` gap fixed** in the public copy (`low == "/dev"` rejected).
   The archive original is unchanged.
6. **E3b-3 `UNAUDITED` header** is a provenance label; see
   `docs/tools/AUDIT-STATUS.md`. The independent audit ended `FINAL: PASS` for
   the one-boot read-only scope.

## Do not

- Do not run any tool as a “fix” on another machine.
- Do not run a hardware-write tool without a verified recovery medium and a new
  authorization.
- Do not publish raw bundles containing serials/UUIDs/MACs/USB serials, full
  EFI/config, BIOS/OEM firmware, or full ACPI tables.
- Do not mask E16.
