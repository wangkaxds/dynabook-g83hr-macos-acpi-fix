#!/usr/bin/env bash
# linux-gpe-diag.sh — read-only ACPI GPE storm diagnostics for Dynabook G83/HR
#
# PUBLIC COPY WARNING:
# - The output bundle contains serials/UUIDs/MACs/USB serials and full OEM
#   ACPI tables. Run tools/linux/sanitize-gpe-bundle.py before sharing.
# - It modprobes acpi_debugger/ec_sys, mounts debugfs, and evaluates AML names
#   through acpidbg; that is not strictly read-only.
# - The mask/unmask test is documented but NOT executed.
# - Set PHONE_LABEL to your recovery volume label for the extra refusal.
#
# Run from a Linux Live USB:
#   sudo bash linux-gpe-diag.sh
# or one line:
#   sudo mkdir -p /mnt/sd && sudo mount -L OPENCORE /mnt/sd && sudo bash /mnt/sd/gpe-diag/linux-gpe-diag.sh
#
# SAFETY:
# - No writes to ACPI/PCI/MMIO/IO registers.
# - No writes to internal disks, the macOS rescue phone (${PHONE_LABEL}), or the SD
#   card's EFI directory.
# - Output goes ONLY to a volume labelled OPENCORE (the SD card) or, if that is
#   not mounted, to /root (Live USB RAM). It deliberately does NOT scan generic
#   /media/*/* mounts, so it cannot write to ${PHONE_LABEL}.
# - The only system changes are: mount debugfs, modprobe acpi_debugger/ec_sys.
# - The GPE mask/unmask test is NOT executed; it is only documented in
#   MASK-TEST.txt and requires separate authorization.

set -u

# PUBLIC COPY: set PHONE_LABEL to your recovery device volume label.
# The primary output guard is the OPENCORE volume check; this is an extra refusal.
PHONE_LABEL="${PHONE_LABEL:-PHONE_UEFI}"

TS="$(date +%Y%m%d-%H%M%S)"
OUT="${GPE_OUT:-}"

if [ -z "$OUT" ]; then
    for d in /media/*/OPENCORE /run/media/*/OPENCORE /mnt/OPENCORE; do
        if [ -d "$d" ] && [ -w "$d" ]; then
            OUT="$d/gpe-diag-$TS"
            break
        fi
    done
fi
if [ -z "$OUT" ]; then
    OUT="/root/gpe-diag-$TS"
fi

case "$OUT" in
    *"$PHONE_LABEL"*|*"$(printf '%s' "$PHONE_LABEL" | tr '[:upper:]' '[:lower:]')"*)
        echo "REFUSING: output path points at $PHONE_LABEL ($OUT)"
        exit 1
        ;;
esac

mkdir -p "$OUT" || { echo "cannot create $OUT"; exit 1; }
echo "=== output: $OUT ==="

# ---------- tool availability ----------
{
    for c in lspci setpci dmidecode acpidump iasl acpidbg xxd od python3 tar sha256sum awk; do
        if command -v "$c" >/dev/null 2>&1; then
            echo "OK: $c"
        else
            echo "MISSING: $c"
        fi
    done
} > "$OUT/tools.txt" 2>&1

# ---------- basic system ----------
{
    echo "== date"; date
    echo "== uname"; uname -a
    echo "== os-release"; cat /etc/os-release 2>/dev/null
    echo "== cmdline"; cat /proc/cmdline 2>/dev/null
    echo "== power states"; cat /sys/power/state 2>/dev/null; cat /sys/power/mem_sleep 2>/dev/null
    echo "== cpu"; grep -m1 'model name' /proc/cpuinfo 2>/dev/null
    echo "== dmidecode bios/system"; dmidecode -t bios -t system -t baseboard 2>/dev/null
    echo "== mounts"; findmnt -no SOURCE,LABEL,FSTYPE,TARGET 2>/dev/null || mount 2>/dev/null
    echo "== lsblk"; lsblk -o NAME,SIZE,MODEL,SERIAL,FSTYPE,LABEL,MOUNTPOINT 2>/dev/null
    echo "== lsusb"; lsusb 2>/dev/null
    echo "== lspci -nn"; lspci -nn 2>/dev/null
    echo "== lspci -t"; lspci -t 2>/dev/null
    echo "== lsmod"; lsmod 2>/dev/null
    echo "== proc interrupts"; cat /proc/interrupts 2>/dev/null
    echo "== acpi interrupts sci"; cat /sys/firmware/acpi/interrupts/sci 2>/dev/null
    echo "== pci power states"
    for p in /sys/bus/pci/devices/*; do
        [ -e "$p/power_state" ] || continue
        echo -n "$(basename "$p") "; cat "$p/power_state" 2>/dev/null
    done
} > "$OUT/system.txt" 2>&1

# ---------- ACPI tables (raw; analyze later on macOS with iasl) ----------
mkdir -p "$OUT/acpi-tables"
cp -a /sys/firmware/acpi/tables/. "$OUT/acpi-tables/" 2>/dev/null || true
ls -l "$OUT/acpi-tables" > "$OUT/acpi-tables-list.txt" 2>&1
( cd "$OUT/acpi-tables" && sha256sum * > "$OUT/acpi-tables-sha256.txt" 2>/dev/null ) || true

# ---------- dmesg / ACPI errors ----------
dmesg > "$OUT/dmesg.txt" 2>&1 || true
dmesg 2>/dev/null | grep -i -E 'Aborting method|AE_NOT_FOUND|AE_AML|_L6F|AL6F|GPE|ACPI Error|ACPI Exception|No handler' \
    > "$OUT/acpi-errors.txt" 2>&1 || true
dmesg 2>/dev/null | grep -i -E 'acpi_mask_gpe|masked GPE|GPE.*disabled|ACPI: GPE|GPE 0x6F|_L6F|AL6F' \
    > "$OUT/acpi-mask-and-l6f.txt" 2>&1 || true
command -v journalctl >/dev/null 2>&1 && journalctl -k -b > "$OUT/journal-kernel.txt" 2>&1 || true

# ---------- GPE counters: two samples 10s apart ----------
gpe_snapshot() {
    for f in /sys/firmware/acpi/interrupts/*; do
        [ -f "$f" ] || continue
        echo "== $f"
        cat "$f" 2>/dev/null
    done
}
gpe_snapshot > "$OUT/gpe-0.txt" 2>&1
sleep 10
gpe_snapshot > "$OUT/gpe-10.txt" 2>&1

awk '
FNR==NR {
    if ($0 ~ /^== /) { g=substr($0,4); sub(/.*\//,"",g); next }
    if (g != "" && $1 ~ /^[0-9]+$/) { first[g]=$1; next }
    next
}
{
    if ($0 ~ /^== /) { g=substr($0,4); sub(/.*\//,"",g); next }
    if (g != "" && $1 ~ /^[0-9]+$/) {
        d=$1-first[g];
        if (d>0) printf "%8d %8.1f  %s\n", d, d/10.0, g;
    }
}
' "$OUT/gpe-0.txt" "$OUT/gpe-10.txt" | sort -nr > "$OUT/gpe-rates.txt" 2>&1

# ---------- acpidbg: GNVS / GPIO mapping values (read-only namespace) ----------
mount -t debugfs none /sys/kernel/debug 2>/dev/null || true
modprobe acpi_debugger 2>/dev/null || true
DBG=/sys/kernel/debug/acpi/acpidbg
if [ -e "$DBG" ]; then
    : > "$OUT/acpidbg.txt"
    for obj in \
        '\_SB.PSWP' '\_SB.PC00.PSWP' \
        '\_SB.WLWK' '\_SB.PC00.WLWK' \
        '\_SB.WWKP' '\_SB.PC00.WWKP' \
        '\_SB.PSW2' '\_SB.PC00.PSW2' \
        '\_SB.P0WK' '\_SB.PC00.P0WK' \
        '\_SB.P1WK' '\_SB.PC00.P1WK' \
        '\_SB.P2WK' '\_SB.PC00.P2WK' \
        '\_SB.P3WK' '\_SB.PC00.P3WK' \
        '\_SB.GEI0' '\_SB.PC00.GEI0' \
        '\_SB.GEI1' '\_SB.PC00.GEI1' \
        '\_SB.GEI2' '\_SB.PC00.GEI2' \
        '\_SB.GED0' '\_SB.PC00.GED0' \
        '\_SB.GED1' '\_SB.PC00.GED1' \
        '\_SB.GED2' '\_SB.PC00.GED2' \
        '\_SB.CPRT' '\_SB.PC00.CPRT' \
        '\_SB.SGGP' '\_SB.PC00.SGGP' \
        '\_SB.P1GP' '\_SB.PC00.P1GP' \
        '\_SB.P2GP' '\_SB.PC00.P2GP' \
        '\_SB.P3GP' '\_SB.PC00.P3GP' \
        '\_SB.PCHS' '\_SB.PCHL' \
        '\_SB.WLRP' '\_SB.WWRP' '\_SB.RPNB' '\_SB.RPN2' \
        ; do
        {
            echo "### $obj"
            printf 'Evaluate %s\n' "$obj" > "$DBG" 2>/dev/null || true
            timeout 2 cat "$DBG" 2>/dev/null || true
            echo
        } >> "$OUT/acpidbg.txt" 2>&1
    done
else
    echo "acpidbg not available (CONFIG_ACPI_DEBUGGER or debugfs missing)" > "$OUT/acpidbg.txt"
fi

# ---------- GPIO / pinctrl / EC (read-only) ----------
ls -l /sys/kernel/debug/acpi > "$OUT/debugfs-acpi-list.txt" 2>&1 || true
cat /sys/kernel/debug/gpio > "$OUT/gpio.txt" 2>&1 || true
ls -l /sys/kernel/debug/pinctrl > "$OUT/pinctrl-list.txt" 2>&1 || true
modprobe ec_sys 2>/dev/null || true
if [ -d /sys/kernel/debug/ec/ec0 ]; then
    cat /sys/kernel/debug/ec/ec0/gpe > "$OUT/ec-gpe.txt" 2>&1 || true
    if command -v xxd >/dev/null 2>&1; then
        xxd /sys/kernel/debug/ec/ec0/io > "$OUT/ec-io.txt" 2>&1 || true
    else
        od -Ax -tx1z /sys/kernel/debug/ec/ec0/io > "$OUT/ec-io.txt" 2>&1 || true
    fi
else
    echo "ec_sys/ec0 not available" > "$OUT/ec-gpe.txt"
fi

# ---------- PCIe Root Status / PMCSR (read-only) ----------
lspci -vv > "$OUT/lspci-vv.txt" 2>&1 || true
: > "$OUT/pcie-root.txt"
for bdf in $(lspci -D 2>/dev/null | awk '/Root Port|PCI bridge/{print $1}'); do
    {
        echo "### $bdf"
        lspci -s "$bdf" 2>/dev/null
        echo -n "RootSta: "; setpci -s "$bdf" CAP_EXP+0x24.l 2>/dev/null || echo "n/a"
        echo -n "PMCSR:   "; setpci -s "$bdf" CAP_PM+0x04.w 2>/dev/null || echo "n/a"
    } >> "$OUT/pcie-root.txt" 2>&1
done

# all devices: PMCSR (PME status/enable) and Root Status where present
: > "$OUT/pcie-pm-all.txt"
for bdf in $(lspci -D 2>/dev/null | awk '{print $1}'); do
    {
        echo "### $bdf"
        lspci -s "$bdf" 2>/dev/null
        echo -n "PMCSR:   "; setpci -s "$bdf" CAP_PM+0x04.w 2>/dev/null || echo "n/a"
        echo -n "RootSta: "; setpci -s "$bdf" CAP_EXP+0x24.l 2>/dev/null || echo "n/a"
    } >> "$OUT/pcie-pm-all.txt" 2>&1
done

# key devices: full 256-byte config space (read-only)
lspci -xxx -s 00:1c.0 00:1d.0 00:0d.2 00:14.3 00:06.0 > "$OUT/pci-config-dump.txt" 2>&1 || true

for bdf in 00:1c.0 00:1d.0 00:0d.2 00:14.3 00:06.0; do
    {
        echo "### $bdf"
        lspci -vv -s "$bdf" 2>/dev/null
    } >> "$OUT/pcie-detail.txt" 2>&1
done

# ---------- process snapshot ----------
top -b -H -n1 > "$OUT/top-threads.txt" 2>&1 || true
ps aux --sort=-%cpu > "$OUT/ps-cpu.txt" 2>&1 || true

# ---------- summary / storm verdict ----------
{
    echo "== gpe rates (delta/10s, per_s, gpe)"
    cat "$OUT/gpe-rates.txt" 2>/dev/null
    echo
    echo "== storm verdict"
    rate=$(awk '/gpe6F/ {print $1; exit}' "$OUT/gpe-rates.txt" 2>/dev/null)
    if [ -n "${rate:-}" ] && [ "$rate" -gt 100 ] 2>/dev/null; then
        echo "STORM REPRODUCED: gpe6F +$rate/10s (>100)"
    else
        echo "NOT REPRODUCED (or gpe6F absent): gpe6F +${rate:-0}/10s"
    fi
    echo
    echo "== acpidbg"
    head -40 "$OUT/acpidbg.txt" 2>/dev/null
    echo
    echo "== tools"
    cat "$OUT/tools.txt" 2>/dev/null
} > "$OUT/SUMMARY.txt" 2>&1

# ---------- optional mask test instructions (NOT executed) ----------
cat > "$OUT/MASK-TEST.txt" <<'EOF'
Optional, reversible GPE mask test (run manually only after separate authorization):

  cat /sys/firmware/acpi/interrupts/gpe6F
  # observe top / gpe6F counter, then:
  echo mask | sudo tee /sys/firmware/acpi/interrupts/gpe6F
  # watch CPU and counter; then restore:
  echo unmask | sudo tee /sys/firmware/acpi/interrupts/gpe6F

This writes only the kernel ACPICA mask state (not a hardware register) and is
reversible. Do not run it until the baseline data above has been collected.
EOF

# ---------- package ----------
cd "$(dirname "$OUT")" || exit 1
tar czf "$(basename "$OUT").tar.gz" "$(basename "$OUT")" 2>/dev/null || true
sha256sum "$(basename "$OUT").tar.gz" > "$(basename "$OUT").tar.gz.sha256" 2>/dev/null || true

echo
echo "=== done ==="
echo "output dir:  $OUT"
echo "archive:     $(dirname "$OUT")/$(basename "$OUT").tar.gz"
echo "sha256:      $(dirname "$OUT")/$(basename "$OUT").tar.gz.sha256"
echo
echo "Storm verdict:"
grep -A2 'storm verdict' "$OUT/SUMMARY.txt" 2>/dev/null || true
echo
echo "Please copy the .tar.gz (or the whole output dir) to the SD card if it is not already there."
echo "Then power off, remove the 4GB Linux USB, and boot back into macOS."
