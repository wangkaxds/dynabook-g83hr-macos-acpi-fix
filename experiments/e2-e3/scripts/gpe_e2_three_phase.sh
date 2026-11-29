#!/bin/bash
# Read-only E2/E3 orchestration for the Dynabook G83/HR 0x6F investigation.
#
# E2: SD card inserted -> physically removed -> reinserted, >=60s per phase.
# E3: read-only GNVS/GPIO snapshot in each phase (no register writes).
#
# The only "write" is unmounting the SD card filesystem before physical removal.
# It never writes to the internal SSD, EFI, /dev/mem, sysfs, or PCI config space.
#
# Usage:
#   ./gpe_e2_three_phase.sh all [seconds]     # interactive, three phases
#   ./gpe_e2_three_phase.sh A [seconds]       # card inserted
#   ./gpe_e2_three_phase.sh B [seconds]       # card already removed
#   ./gpe_e2_three_phase.sh C [seconds]       # card already reinserted
#   ./gpe_e2_three_phase.sh e3                # E3 snapshot only
#
# Environment:
#   OUTBASE=<LINUX_OUT>   output root
#   E3_MONITOR=5                seconds to monitor the 8 pads per phase
#   NO_E3=1                     skip E3
#
# Run from /root (not from the SD card): phase B removes the SD card.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUTBASE="${OUTBASE:-<LINUX_OUT>}"
SECS="${2:-${SECS:-120}}"
E3_MONITOR="${E3_MONITOR:-5}"
NO_E3="${NO_E3:-0}"

say() { printf '%s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

need_root() {
    [ "$(id -u)" -eq 0 ] || die "run as root"
}

check_tools() {
    command -v python3 >/dev/null 2>&1 || die "python3 missing"
    [ -f "$SCRIPT_DIR/gpe_sampler.py" ] || die "gpe_sampler.py missing in $SCRIPT_DIR"
    [ -f "$SCRIPT_DIR/gpe_e3_probe.py" ] || die "gpe_e3_probe.py missing in $SCRIPT_DIR"
}

sd_mounts() {
    findmnt -rn -o TARGET,SOURCE 2>/dev/null | awk '$2 ~ /^\/dev\/mmcblk0/ {print $1}'
}

sd_present() {
    [ -e /dev/mmcblk0 ]
}

unmount_sd() {
    local m
    m="$(sd_mounts || true)"
    if [ -z "$m" ]; then
        say "SD card is not mounted."
        return 0
    fi
    while IFS= read -r m; do
        [ -n "$m" ] || continue
        say "umount $m"
        umount "$m" || return 1
    done <<< "$m"
    if [ -n "$(sd_mounts || true)" ]; then
        say "Still mounted after umount:"
        sd_mounts
        return 1
    fi
    sync
    return 0
}

wait_removed() {
    local i
    for i in $(seq 1 30); do
        if ! sd_present; then
            say "SD card is gone (/dev/mmcblk0 absent)."
            return 0
        fi
        sleep 1
    done
    say "WARNING: /dev/mmcblk0 is still present after 30s; continuing anyway."
    say "If the card is physically out, the reader may not have noticed yet."
    return 0
}

wait_present() {
    local i
    for i in $(seq 1 60); do
        if sd_present; then
            say "SD card is present (/dev/mmcblk0 exists)."
            return 0
        fi
        sleep 1
    done
    say "WARNING: /dev/mmcblk0 did not appear within 60s."
    return 1
}

run_e3() {
    local label="$1"
    [ "$NO_E3" = "1" ] && return 0
    python3 "$SCRIPT_DIR/gpe_e3_probe.py" \
        --label "$label" \
        --outdir "$OUTBASE" \
        --monitor-seconds "$E3_MONITOR" || {
        say "E3 probe failed for $label (continuing; E2 data is still valid)."
    }
}

run_phase() {
    local label="$1"
    mkdir -p "$OUTBASE/$label" || die "cannot create $OUTBASE/$label"
    say ""
    say "================================================================"
    say "PHASE $label  ($SECS s sampling)"
    say "================================================================"
    python3 "$SCRIPT_DIR/gpe_sampler.py" \
        --label "$label" \
        --seconds "$SECS" \
        --outdir "$OUTBASE" || die "sampler failed for $label"
    run_e3 "$label"
}

phase_a() {
    run_phase "A-inserted"
}

phase_b() {
    say ""
    say "Phase B: unmount the SD card, then physically remove it."
    unmount_sd || die "could not unmount the SD card; close anything using it and retry"
    say ""
    say ">>> Physically REMOVE the SD card now."
    say ">>> Do not touch the USB rescue stick or the internal SSD."
    read -r -p "Press Enter after the SD card is out: " _ || true
    wait_removed
    sleep 5
    run_phase "B-removed"
}

phase_c() {
    say ""
    say "Phase C: reinsert the SD card."
    say ">>> Physically INSERT the SD card now (same slot)."
    read -r -p "Press Enter after the SD card is inserted: " _ || true
    wait_present || true
    sleep 5
    run_phase "C-reinserted"
}

copy_to_sd() {
    local mp src dest
    mp="$(sd_mounts | head -1 || true)"
    if [ -z "$mp" ]; then
        say ""
        say "SD card is not mounted; results remain in $OUTBASE."
        say "Mount it and copy manually:"
        say "  mkdir -p <SD_MOUNT> && mount /dev/mmcblk0p1 <SD_MOUNT>"
        say "  cp -a $OUTBASE <SD_MOUNT>/gpe-diag/"
        return 0
    fi
    dest="$mp/gpe-diag/e2-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$dest" || return 1
    cp -a "$OUTBASE"/. "$dest"/ || return 1
    sync
    say "Copied results to $dest"
}

summary() {
    say ""
    say "================================================================"
    say "SUMMARY"
    say "================================================================"
    for d in "$OUTBASE"/A-inserted "$OUTBASE"/B-removed "$OUTBASE"/C-reinserted; do
        [ -d "$d" ] || continue
        say ""
        say "--- $(basename "$d")"
        [ -f "$d/summary.txt" ] && sed -n '1,40p' "$d/summary.txt"
        [ -f "$d/e3.txt" ] && grep -E '^(PSW2|PSWP|WLWK|WWKP|P[0-3]WK|0x6F candidates|  group=|No 0x6F|LPCB|PCHS|GEI)' "$d/e3.txt" | head -30
    done
    say ""
    say "E2 criterion: phase B gpe6F should be ~0/s and gpe6E ~21/s if the"
    say "reader is the source. If gpe6F stays ~360/s, the source is elsewhere;"
    say "use the E3 0x6F-candidate rows to identify the pad."
    if [ -f "$OUTBASE/A-inserted/e3.json" ] && [ -f "$OUTBASE/B-removed/e3.json" ]; then
        say ""
        say "--- E3 compare A-inserted vs B-removed"
        python3 "$SCRIPT_DIR/gpe_e3_compare.py" \
            --a "$OUTBASE/A-inserted/e3.json" \
            --b "$OUTBASE/B-removed/e3.json" || true
    fi
    if [ -f "$OUTBASE/B-removed/e3.json" ] && [ -f "$OUTBASE/C-reinserted/e3.json" ]; then
        say ""
        say "--- E3 compare B-removed vs C-reinserted"
        python3 "$SCRIPT_DIR/gpe_e3_compare.py" \
            --a "$OUTBASE/B-removed/e3.json" \
            --b "$OUTBASE/C-reinserted/e3.json" || true
    fi
    copy_to_sd
}

usage() {
    cat <<EOF
Usage: $0 {all|A|B|C|e3} [seconds]

  all   run A (inserted), B (removed), C (reinserted) interactively
  A     sample with the SD card inserted
  B     unmount + prompt removal + sample removed
  C     prompt reinsert + sample reinserted
  e3    run one read-only E3 snapshot

Environment: OUTBASE=$OUTBASE SECS=$SECS E3_MONITOR=$E3_MONITOR NO_E3=$NO_E3
EOF
}

need_root
check_tools

case "${1:-all}" in
    all)
        phase_a
        phase_b
        phase_c
        summary
        ;;
    A|a|phase-a)
        phase_a
        ;;
    B|b|phase-b)
        phase_b
        ;;
    C|c|phase-c)
        phase_c
        ;;
    e3|E3)
        mkdir -p "$OUTBASE"
        python3 "$SCRIPT_DIR/gpe_e3_probe.py" \
            --label "e3-$(date +%Y%m%d-%H%M%S)" \
            --outdir "$OUTBASE" \
            --monitor-seconds "$E3_MONITOR"
        ;;
    *)
        usage
        exit 2
        ;;
esac
