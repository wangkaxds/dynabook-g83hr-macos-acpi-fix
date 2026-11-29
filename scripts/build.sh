#!/bin/bash
# Offline build + static checks for the G83/HR E4 Layer-1 candidate.
# No hardware access. No AML execution.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IASL="${IASL:-$(command -v iasl || true)}"
if [ -z "$IASL" ] || [ ! -x "$IASL" ]; then
  IASL="$HOME/Documents/Hackintosh-Diagnostics/Tools/acpica/acpica-unix-20260930/generate/unix/bin/iasl"
fi

if [ ! -x "$IASL" ]; then
  echo "iasl not found. Install ACPICA (iasl) or set IASL=/path/to/iasl." >&2
  exit 1
fi

mkdir -p "$ROOT/build"
echo "== iasl =="
"$IASL" -v | head -2
echo "== compile =="
"$IASL" -ve -p "$ROOT/build/SSDT-G83HR-E4INI.aml" "$ROOT/src/acpi/SSDT-G83HR-E4INI.dsl"
echo "== disassemble =="
"$IASL" -d -p "$ROOT/build/disasm" "$ROOT/build/SSDT-G83HR-E4INI.aml" >/dev/null
python3 "$ROOT/scripts/normalize_build.py"
echo "== static checks =="
python3 "$ROOT/scripts/check_candidate.py"
echo "== namespace precheck =="
ACPI_DIR="${ACPI_DIR:-$HOME/Documents/Hackintosh-Diagnostics-ARCHIVE/20261129T004558Z/snapshot/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI}"
if [ -d "$ACPI_DIR" ]; then
  python3 "$ROOT/scripts/check_namespace.py" --acpi-dir "$ACPI_DIR"
else
  echo "SKIP: OEM ACPI dumps not present (set ACPI_DIR to run this check)"
fi
echo "== logic simulation =="
python3 "$ROOT/tests/simulate_guard.py"
echo "== hashes =="
(
  cd "$ROOT"
  shasum -a 256 \
    src/acpi/SSDT-G83HR-E4INI.dsl \
    build/SSDT-G83HR-E4INI.aml \
    build/disasm.dsl \
    build/static-check.json \
    build/namespace-check.json \
    build/logic-sim.json \
    > build/SHA256SUMS
  cat build/SHA256SUMS
)
echo "OK: build/SSDT-G83HR-E4INI.aml"
