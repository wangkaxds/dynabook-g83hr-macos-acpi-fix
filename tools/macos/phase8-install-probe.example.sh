#!/usr/bin/env bash
# phase8-install-probe.example.sh — TEMPLATE, not a general installer.
#
# This script backs up an OpenCore config and copies the reviewed Layer 1 AML
# into an ESP. It does NOT edit config.plist: you must add the ACPI/Add entry
# yourself with a plist editor and re-run ocvalidate. It performs no hardware
# register write.
#
# Use only on a machine you own, with a verified recovery medium. Do not run on
# another unit based on this repository.
#
# Usage:
#   sudo DISK=disk0s1 MOUNT=<ESP> \
#     AML=build/SSDT-G83HR-E4INI.aml \
#     bash tools/macos/phase8-install-probe.example.sh
#
# Rollback:
#   sudo cp "$MOUNT/EFI/OC/config.plist.pre-example-<ts>" "$MOUNT/EFI/OC/config.plist"
#   sudo rm -f "$MOUNT/EFI/OC/ACPI/SSDT-G83HR-E4INI.aml"
set -euo pipefail

DISK="${DISK:-}"
MOUNT="${MOUNT:-}"
AML="${AML:-build/SSDT-G83HR-E4INI.aml}"
OCVALIDATE="${OCVALIDATE:-}"

if [ -z "$DISK" ] || [ -z "$MOUNT" ]; then
  echo "usage: DISK=disk0s1 MOUNT=<ESP> AML=build/SSDT-G83HR-E4INI.aml $0" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ]; then
  echo "run as root (sudo) so the ESP can be mounted/read-write" >&2
  exit 2
fi
if [ ! -f "$AML" ]; then
  echo "AML not found: $AML" >&2
  exit 2
fi

TS="$(date +%Y%m%d-%H%M%S)"
OC="$MOUNT/EFI/OC"
if [ ! -f "$OC/config.plist" ]; then
  echo "config.plist not found under $OC; mount the ESP first" >&2
  exit 2
fi

echo "== backup =="
cp "$OC/config.plist" "$OC/config.plist.pre-example-$TS"
echo "backup: $OC/config.plist.pre-example-$TS"

echo "== copy AML =="
mkdir -p "$OC/ACPI"
cp "$AML" "$OC/ACPI/SSDT-G83HR-E4INI.aml"
shasum -a 256 "$OC/ACPI/SSDT-G83HR-E4INI.aml" || true

cat <<EOF

== manual step required ==
Add this to ACPI/Add (enabled), then run ocvalidate:

  Comment: Layer 1: Darwin-only GPP_E_4 GPI_GPE_EN bit4 clear (E4-only, fail-closed)
  Enabled: true
  Path:    SSDT-G83HR-E4INI.aml

If OCVALIDATE is set, run it now:
  "$OCVALIDATE" "$OC/config.plist"

Rollback:
  cp "$OC/config.plist.pre-example-$TS" "$OC/config.plist"
  rm -f "$OC/ACPI/SSDT-G83HR-E4INI.aml"

The ESP is not unmounted by this script.
EOF
