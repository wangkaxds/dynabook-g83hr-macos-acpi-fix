# Reproduce the offline and read-only work

This guide covers what can be reproduced **without writing hardware**. A real
Layer 1/Layer 2a test requires the same machine class, a verified recovery
medium, and a new authorization; it is not a casual reproduction.

## 1. Build and check the Layer 1 SSDT (offline)

Requirements: `iasl` (ACPICA 20260930), Python 3.9+.

```sh
git clone https://github.com/wangkaxds/dynabook-g83hr-macos-acpi-fix
cd dynabook-g83hr-macos-acpi-fix
./scripts/build.sh
shasum -a 256 -c build/SHA256SUMS
```

Expected public artifacts:

- `build/SSDT-G83HR-E4INI.aml` — 1071 bytes,
  `d3529f0194a3313efa4714a0cd900cb7ce964a9d6d4f21489cc531d05ce1dfc0`;
- `build/disasm.dsl`, `build/static-check.json` (41/41),
  `build/logic-sim.json` (25/25).

The build does not load or execute AML.

## 2. Run the static checks and logic model separately

```sh
python3 scripts/check_candidate.py
python3 tests/simulate_guard.py
```

The namespace precheck needs the OEM ACPI `.dsl` tables; see
`scripts/check_namespace.py --help`. The committed `namespace-check.json` is
the result for the research unit's tables.

## 3. Re-run the zero-write oracle probe (optional, offline build)

Source/AML: `experiments/phase8-zero-write-probe/`.

```sh
iasl -ve -p /tmp/SSDT-P8PROBE.aml experiments/phase8-zero-write-probe/SSDT-P8PROBE.dsl
shasum -a 256 /tmp/SSDT-P8PROBE.aml
# expected df050db3b8f70fec3fb09a7c4bde258589b64cf429abbd8597df773affe8288f
```

Loading it requires OpenCore and a reboot; that is a hardware test, not an
offline reproduction. The probe performs no MMIO/port I/O.

## 4. Linux read-only captures

The E2/E3/E3b/E3b-2/E3b-3 scripts are published under `tools/linux/`
(see `docs/TOOLS-INDEX.md`). They read `/proc`, `/sys`, `/dev/port`, and
`/sys/kernel/debug/pinctrl`; they must be audited before use and must not be
modified to add writes.

Typical read-only checks:

```sh
grep -E 'gpe6F|gpe6E|sci' /sys/firmware/acpi/interrupts/* 2>/dev/null
cat /proc/interrupts
cat /proc/iomem
```

The original captures and their conditions are in
`research/thunder/raw/linux/` and `evidence/` (see `docs/DATA-INDEX.md`).

## 5. macOS read-only checks (on a comparable unit)

The Phase 8 observations used:

```sh
ioreg -l -p IOACPIPlane -w0
ioreg -lw0 -c AppleACPIPlatformExpert | grep -E 'ACPI Statistics|acpi-wake-gpe'
pmset -g log | grep -E 'Sleep|Wake'
```

`E4RS` is read through the `E4R0..E4R4` `_STA` oracle, not a live MMIO read.
The values are cached at enumeration.

## 6. What cannot be reproduced from this repo alone

- Full OEM ACPI tables and BIOS binaries (not redistributed).
- Full EFI/config backups (private; excluded).
- The exact hardware write on another unit (requires authorization, recovery
  medium, and the same board/firmware assumptions).
- The 5.499 s pause mechanism and the board-level E4 net (still L3).

## 7. Safety

Do **not** deploy the candidate on another unit based on this guide. The
alpha.2 result is one unit and short-window. E16 is uncharacterised, GPE 0x6F
enable was not independently confirmed, and long-term sleep stability is not
verified.
