#!/usr/bin/env python3
"""
E3b-2 read-only probe for Dynabook G83/HR GPP_E_4 / GPE 0x6F.

Purpose
-------
1. Verify the running DSDT and the INT34C5 MMIO window.
2. Compare read methods (mmap vs pread vs devmem vs dd) on the same address.
3. Dump the whole GPP_E group (PADCFG0/1, HOSTSW_OWN, PAD_OWN, GPE STS/EN).
4. Sample GPP_E_4 RX/STS/GEN and the gpe6F/gpe6E/sci counters over time.
5. Capture read-only pinctrl/debugfs/IRQ/consumer information.

Safety
------
- /dev/mem is opened O_RDONLY; mmap is PROT_READ; pread only.
- No pwrite/os.write/ioctl/setpci/devmem-write/outb; no sysfs write; no EFI/ACPI change.
- The only writes are result files under --outdir.
- --plan-only returns before /dev/mem is opened.
- Fail closed on DSDT mismatch, missing iomem=relaxed, or missing INT34C5/6 coverage.

This script is a design artifact; audit it before running on hardware.
"""

import argparse
import hashlib
import json
import mmap
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from datetime import datetime, timezone

EXPECTED_DSDT = "b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c"
LPCB = 0xFD000000
COMM = 0x6A0000
GROUP = 14
PIN = 4
PADCFG_BASE = 0x0A70
HOSTSW_BASE = 0x0BC
PADOWN_BASE = 0x040
GPE_STS_BASE = 0x14C
GPE_EN_BASE = 0x16C
PAD_COUNT = 25
TARGET_PADCFG0 = LPCB + COMM + PADCFG_BASE + PIN * 0x10
TARGET_PADCFG1 = TARGET_PADCFG0 + 4
TARGET_STS = LPCB + COMM + GPE_STS_BASE
TARGET_EN = LPCB + COMM + GPE_EN_BASE
TARGET_HOSTSW = LPCB + COMM + HOSTSW_BASE
TARGET_PADOWN = LPCB + COMM + PADOWN_BASE

COUNTERS = {
    "gpe6F": "/sys/firmware/acpi/interrupts/gpe6F",
    "gpe6E": "/sys/firmware/acpi/interrupts/gpe6E",
    "sci": "/sys/firmware/acpi/interrupts/sci",
}


def u32(b):
    return struct.unpack("<I", b)[0]


def read_text(path, limit=200000):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read(limit)
    except Exception as exc:
        return f"<unavailable: {exc}>"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_iomem(text):
    ranges = []
    for line in text.splitlines():
        # e.g. "fd6a0000-fd6affff : INT34C5:00"
        if ":" not in line:
            continue
        left, name = line.split(":", 1)
        left = left.strip()
        if "-" not in left:
            continue
        try:
            a, b = left.split("-", 1)
            ranges.append((int(a, 16), int(b, 16), name.strip()))
        except ValueError:
            continue
    return ranges


def covering(addr, size, ranges):
    end = addr + size - 1
    return [r for r in ranges if r[0] <= addr and end <= r[1]]


def check_mmio(addr, size, ranges):
    matches = covering(addr, size, ranges)
    if not matches:
        return False, "not covered by /proc/iomem"
    if any("System RAM" in n for _, _, n in matches):
        return False, "REFUSE: System RAM overlay"
    for s, e, n in matches:
        if "INT34C5" in n or "INT34C6" in n:
            return True, f"{n} [{s:#x}-{e:#x}]"
    return False, "no covering INT34C5/INT34C6 range"


class PhysReader:
    """/dev/mem reader; O_RDONLY + PROT_READ only."""

    def __init__(self, path="/dev/mem"):
        self.path = path
        self.fd = os.open(path, os.O_RDONLY)
        self.pages = {}

    def close(self):
        for m in self.pages.values():
            try:
                m.close()
            except Exception:
                pass
        self.pages.clear()
        if self.fd is not None:
            try:
                os.close(self.fd)
            except Exception:
                pass
            self.fd = None

    def read_mmap(self, addr, size):
        out = bytearray()
        while size > 0:
            page = addr & ~0xFFF
            off = addr - page
            n = min(size, 0x1000 - off)
            if page not in self.pages:
                self.pages[page] = mmap.mmap(
                    self.fd, 0x1000, mmap.MAP_SHARED, mmap.PROT_READ, offset=page
                )
            out.extend(self.pages[page][off:off + n])
            addr += n
            size -= n
        return bytes(out)

    def u32_mmap(self, addr):
        return u32(self.read_mmap(addr, 4))

    def u32_pread(self, addr):
        data = os.pread(self.fd, 4, addr)
        if len(data) != 4:
            raise OSError(f"pread {addr:#x} returned {len(data)} bytes")
        return u32(data)

    def u32(self, addr):
        """mmap first; pread fallback. Read-only either way."""
        try:
            return self.u32_mmap(addr)
        except Exception:
            return self.u32_pread(addr)


def parse_counter(path):
    txt = read_text(path, 4096).strip().split()
    if not txt:
        return None
    try:
        return int(txt[0])
    except ValueError:
        return None


def decode_padcfg0(v):
    return {
        "raw": v,
        "tx_state": v & 1,
        "rx_state": (v >> 1) & 1,
        "tx_disable": (v >> 8) & 1,
        "rx_disable": (v >> 9) & 1,
        "pmode": (v >> 10) & 0x7,
        "route_sci": (v >> 19) & 1,
        "route_smi": (v >> 18) & 1,
        "route_nmi": (v >> 17) & 1,
        "route_ioapic": (v >> 20) & 1,
        "rxevcfg": (v >> 25) & 0x3,
        "rxevcfg_name": {0: "level", 1: "edge", 2: "disabled", 3: "edge-both"}.get(
            (v >> 25) & 0x3, "?"
        ),
        "rxinv": (v >> 23) & 1,
        "rxraw1": (v >> 28) & 1,
        "rxpadstsel": (v >> 29) & 1,
        "reset": (v >> 30) & 0x3,
    }


def decode_padcfg1(v):
    return {
        "raw": v,
        "irq": v & 0xFF,
        "iosterm": (v >> 8) & 0x3,
        "pull": (v >> 10) & 0xF,
        "iosstate": (v >> 14) & 0xF,
    }


def capture_system(outdir):
    info = {}
    info["cmdline"] = read_text("/proc/cmdline", 4096).strip()
    iomem = read_text("/proc/iomem")
    info["iomem_int34c"] = [
        {"start": s, "end": e, "name": n}
        for s, e, n in parse_iomem(iomem)
        if "INT34C" in n
    ]
    info["runtime_status"] = read_text(
        "/sys/bus/platform/devices/INT34C5:00/power/runtime_status", 256
    ).strip()
    info["runtime_control"] = read_text(
        "/sys/bus/platform/devices/INT34C5:00/power/control", 256
    ).strip()
    info["pinctrl_pins"] = read_text(
        "/sys/kernel/debug/pinctrl/INT34C5:00/pins", 20000
    )
    info["pinctrl_mux"] = read_text(
        "/sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins", 20000
    )
    info["pinctrl_conf"] = read_text(
        "/sys/kernel/debug/pinctrl/INT34C5:00/pinconf-pins", 20000
    )
    info["debug_gpio"] = read_text("/sys/kernel/debug/gpio", 20000)
    info["interrupts"] = "\n".join(
        l for l in read_text("/proc/interrupts").splitlines()
        if "INT34C" in l or "gpio" in l.lower()
    )
    dmesg = subprocess.run(
        ["dmesg"], capture_output=True, text=True, errors="replace"
    )
    info["dmesg"] = "\n".join(
        l for l in dmesg.stdout.splitlines()
        if any(k in l.lower() for k in ("int34c", "gpio", "acpi:event"))
    )[-20000:]
    if shutil.which("gpioinfo"):
        gi = subprocess.run(
            ["gpioinfo"], capture_output=True, text=True, errors="replace"
        )
        info["gpioinfo"] = "\n".join(
            l for l in gi.stdout.splitlines()
            if "INT34C" in l or "gpio" in l.lower()
        )[-20000:]
    else:
        info["gpioinfo"] = "<gpioinfo unavailable>"
    return info


def method_compare(reader, ranges, out):
    results = {}
    addresses = {
        "target_padcfg0": TARGET_PADCFG0,
        "neighbor_padcfg0": LPCB + COMM + PADCFG_BASE,  # GPP_E_0
        "target_sts": TARGET_STS,
        "target_en": TARGET_EN,
    }
    devmem = shutil.which("devmem") or shutil.which("busybox")
    for label, addr in addresses.items():
        ok, why = check_mmio(addr, 4, ranges)
        entry = {"addr": addr, "check": {"ok": ok, "why": why}, "methods": {}}
        if not ok:
            results[label] = entry
            continue
        try:
            entry["methods"]["mmap"] = reader.u32_mmap(addr)
        except Exception as exc:
            entry["methods"]["mmap"] = f"ERROR: {exc}"
        try:
            entry["methods"]["pread"] = reader.u32_pread(addr)
        except Exception as exc:
            entry["methods"]["pread"] = f"ERROR: {exc}"
        if devmem:
            try:
                cmd = [devmem]
                if os.path.basename(devmem) == "busybox":
                    cmd.append("devmem")
                cmd += [hex(addr), "32"]
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                entry["methods"]["devmem"] = {
                    "cmd": cmd,
                    "rc": r.returncode,
                    "out": (r.stdout + r.stderr).strip()[:200],
                }
            except Exception as exc:
                entry["methods"]["devmem"] = f"ERROR: {exc}"
        else:
            entry["methods"]["devmem"] = "unavailable"
        if shutil.which("dd"):
            try:
                r = subprocess.run(
                    ["dd", "if=/dev/mem", "bs=4", "count=1",
                     f"skip={addr // 4}", "status=none"],
                    capture_output=True, timeout=5,
                )
                if len(r.stdout) == 4:
                    entry["methods"]["dd"] = u32(r.stdout)
                else:
                    entry["methods"]["dd"] = f"short read: {len(r.stdout)} bytes"
            except Exception as exc:
                entry["methods"]["dd"] = f"ERROR: {exc}"
        else:
            entry["methods"]["dd"] = "unavailable"
        results[label] = entry
        out(f"  {label} @{addr:#010x}: {entry['methods']}")
    return results


def sweep_group(reader, ranges, out):
    rows = []
    for pin in range(PAD_COUNT):
        padcfg0 = LPCB + COMM + PADCFG_BASE + pin * 0x10
        padcfg1 = padcfg0 + 4
        hostsw = LPCB + COMM + HOSTSW_BASE
        padown = LPCB + COMM + PADOWN_BASE + (pin >> 3) * 4
        row = {"pin": pin}
        try:
            ok0, _ = check_mmio(padcfg0, 4, ranges)
            ok1, _ = check_mmio(padcfg1, 4, ranges)
            okh, _ = check_mmio(hostsw, 4, ranges)
            oko, _ = check_mmio(padown, 4, ranges)
            if ok0:
                row["padcfg0"] = decode_padcfg0(reader.u32(padcfg0))
            if ok1:
                row["padcfg1"] = decode_padcfg1(reader.u32(padcfg1))
            if okh:
                hv = reader.u32(hostsw)
                row["hostsw_own_raw"] = hv
                row["hostsw_own_bit"] = (hv >> pin) & 1
            if oko:
                pv = reader.u32(padown)
                row["pad_own_raw"] = pv
                row["pad_own_2bit"] = (pv >> ((pin & 7) * 4)) & 0x3
        except Exception as exc:
            row["error"] = str(exc)
        rows.append(row)
        if pin == PIN:
            out(f"  GPP_E_{pin}: {json.dumps(row, ensure_ascii=False)}")
    return rows


def read_gpe_words(reader, ranges, out):
    words = []
    # Group 14 has 25 pads: only dword0 (pads 0..24) belongs to this group.
    # dword1..3 are outside the 25-pad group and must not be labeled GPP_E.
    for dword in range(1):
        sts = LPCB + COMM + GPE_STS_BASE + dword * 4
        en = LPCB + COMM + GPE_EN_BASE + dword * 4
        item = {"dword": dword, "sts_addr": sts, "en_addr": en}
        try:
            ok_s, _ = check_mmio(sts, 4, ranges)
            ok_e, _ = check_mmio(en, 4, ranges)
            if ok_s:
                item["sts"] = reader.u32(sts)
            if ok_e:
                item["en"] = reader.u32(en)
        except Exception as exc:
            item["error"] = str(exc)
        words.append(item)
        out(f"  GPE dword{dword} (pads 0-24): STS={item.get('sts', '?'):#010x} "
            f"EN={item.get('en', '?'):#010x}"
            if isinstance(item.get("sts"), int) and isinstance(item.get("en"), int)
            else f"  GPE dword{dword}: {item}")
    return words


def sample(reader, ranges, outdir, phase, seconds, interval):
    rows = []
    t0 = time.monotonic()
    out(f"\nSampling phase={phase} seconds={seconds} interval={interval}")
    while True:
        t = time.monotonic() - t0
        if t > seconds:
            break
        try:
            p0 = reader.u32(TARGET_PADCFG0)
            sts = reader.u32(TARGET_STS)
            en = reader.u32(TARGET_EN)
            hostsw = reader.u32(TARGET_HOSTSW)
            padown = reader.u32(TARGET_PADOWN)
            row = {
                "t": round(t, 3),
                "phase": phase,
                "rx": (p0 >> 1) & 1,
                "tx": p0 & 1,
                "sts4": (sts >> PIN) & 1,
                "gen4": (en >> PIN) & 1,
                "hostsw4": (hostsw >> PIN) & 1,
                "padown2": (padown >> ((PIN & 7) * 4)) & 0x3,
                "padcfg0": p0,
                "sts": sts,
                "en": en,
            }
        except Exception as exc:
            row = {"t": round(t, 3), "phase": phase, "error": str(exc)}
        for name, path in COUNTERS.items():
            row[name] = parse_counter(path)
        rows.append(row)
        time.sleep(max(0.0, interval))
    # summarize
    total = len(rows)
    rx1 = sum(1 for r in rows if r.get("rx") == 1)
    sts1 = sum(1 for r in rows if r.get("sts4") == 1)
    gen1 = sum(1 for r in rows if r.get("gen4") == 1)
    out(f"  samples={total} rx=1:{rx1} sts4=1:{sts1} gen4=1:{gen1}")
    return rows


def main():
    ap = argparse.ArgumentParser(description="E3b-2 read-only GPP_E_4 probe")
    ap.add_argument("--outdir", default="")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--phase", default="snapshot")
    ap.add_argument("--seconds", type=float, default=15.0)
    ap.add_argument("--interval", type=float, default=0.05)
    ap.add_argument("--skip-methods", action="store_true")
    ap.add_argument("--skip-sweep", action="store_true")
    ap.add_argument("--skip-capture", action="store_true")
    args = ap.parse_args()

    phase = args.phase
    if not re.fullmatch(r"[A-Za-z0-9._-]+", phase):
        print(f"REFUSE: unsafe phase {phase!r}", file=sys.stderr)
        return 2

    outdir = args.outdir or (
        "./gpe-results/e3b2-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    )
    outdir = os.path.realpath(outdir)
    low = outdir.lower()
    if (
        low in ("/", "", "/dev")
        or "/efi" in low
        or "/boot" in low
        or "/system" in low
        or "/dev/" in low
    ):
        print(f"REFUSE: unsafe outdir {outdir!r}", file=sys.stderr)
        return 2
    os.makedirs(outdir, exist_ok=True)
    lines = []

    def out(s=""):
        print(s)
        lines.append(str(s))

    result = {
        "schema": "e3b2-readonly/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "phase": phase,
        "safety": {
            "devmem_open": "O_RDONLY",
            "mmap_prot": "PROT_READ",
            "writes": 0,
            "files_written": [],
        },
    }

    dsdt = "/sys/firmware/acpi/tables/DSDT"
    out(f"DSDT: {dsdt}")
    if not os.path.exists(dsdt):
        out("REFUSE: DSDT not found (not Linux?)")
        result["conclusion"] = "refused:no-dsdt"
        return finish(outdir, result, lines)
    digest = sha256_file(dsdt)
    out(f"  sha256={digest}")
    out(f"  expected={EXPECTED_DSDT}")
    if digest != EXPECTED_DSDT:
        out("REFUSE: DSDT hash mismatch")
        result["conclusion"] = "refused:dsdt-mismatch"
        result["dsdt"] = {"sha256": digest, "expected": EXPECTED_DSDT}
        return finish(outdir, result, lines)
    result["dsdt"] = {"sha256": digest, "expected": EXPECTED_DSDT}

    cmdline = read_text("/proc/cmdline", 4096).strip()
    out(f"cmdline: {cmdline}")
    result["cmdline"] = cmdline
    if "iomem=relaxed" not in cmdline:
        out("REFUSE: iomem=relaxed missing")
        result["conclusion"] = "refused:no-iomem-relaxed"
        return finish(outdir, result, lines)

    iomem_text = read_text("/proc/iomem")
    ranges = parse_iomem(iomem_text)
    result["iomem"] = {
        "int34c": [
            {"start": s, "end": e, "name": n}
            for s, e, n in ranges if "INT34C" in n
        ]
    }
    checks = {}
    for label, addr in (
        ("target_padcfg0", TARGET_PADCFG0),
        ("target_padcfg1", TARGET_PADCFG1),
        ("target_sts", TARGET_STS),
        ("target_en", TARGET_EN),
        ("target_hostsw", TARGET_HOSTSW),
        ("target_padown", TARGET_PADOWN),
    ):
        ok, why = check_mmio(addr, 4, ranges)
        checks[label] = {"addr": addr, "ok": ok, "why": why}
    result["checks"] = checks
    out("\nMMIO checks:")
    for label, c in checks.items():
        out(f"  {label}: {'OK' if c['ok'] else 'FAIL'} {c['why']}")
    if not all(c["ok"] for c in checks.values()):
        out("REFUSE: target address not covered by INT34C5/6")
        result["conclusion"] = "refused:mmio-check"
        return finish(outdir, result, lines)

    if args.plan_only:
        out("\nplan-only: no /dev/mem opened")
        result["conclusion"] = "plan-only"
        return finish(outdir, result, lines)

    out("\nOpening /dev/mem O_RDONLY")
    reader = PhysReader()
    try:
        if not args.skip_capture:
            out("\nCapturing read-only system info")
            result["system"] = capture_system(outdir)
            out(f"  runtime_status={result['system'].get('runtime_status')!r}")
            out(f"  gpioinfo={'present' if 'gpioinfo' in result['system'] else 'no'}")
        if not args.skip_methods:
            out("\nMethod comparison")
            result["methods"] = method_compare(reader, ranges, out)
        if not args.skip_sweep:
            out("\nGPP_E group sweep")
            result["sweep"] = sweep_group(reader, ranges, out)
            out("\nGPE words")
            result["gpe_words"] = read_gpe_words(reader, ranges, out)
        out("\nTarget snapshot")
        result["target"] = {
            "padcfg0": decode_padcfg0(reader.u32(TARGET_PADCFG0)),
            "padcfg1": decode_padcfg1(reader.u32(TARGET_PADCFG1)),
            "sts": reader.u32(TARGET_STS),
            "en": reader.u32(TARGET_EN),
            "hostsw": reader.u32(TARGET_HOSTSW),
            "padown": reader.u32(TARGET_PADOWN),
        }
        out(f"  {json.dumps(result['target'], ensure_ascii=False)}")
        if args.seconds > 0:
            rows = sample(reader, ranges, outdir, phase, args.seconds, args.interval)
            csv_path = os.path.join(outdir, f"sample-{phase}.csv")
            keys = ["t", "phase", "rx", "tx", "sts4", "gen4", "hostsw4",
                    "padown2", "padcfg0", "sts", "en", "gpe6F", "gpe6E", "sci", "error"]
            with open(csv_path, "w") as f:
                f.write(",".join(keys) + "\n")
                for r in rows:
                    f.write(",".join(str(r.get(k, "")) for k in keys) + "\n")
            result["safety"]["files_written"].append(csv_path)
            result["sample_summary"] = {
                "n": len(rows),
                "rx1": sum(1 for r in rows if r.get("rx") == 1),
                "sts4_1": sum(1 for r in rows if r.get("sts4") == 1),
                "gen4_1": sum(1 for r in rows if r.get("gen4") == 1),
            }
    finally:
        reader.close()

    result["conclusion"] = "ok"
    return finish(outdir, result, lines)


def finish(outdir, result, lines):
    txt = os.path.join(outdir, "e3b2.txt")
    js = os.path.join(outdir, "e3b2.json")
    result["safety"]["files_written"] += [txt, js]
    with open(txt, "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(js, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\nwrote {txt}\nwrote {js}")
    print(f"conclusion={result.get('conclusion')}")
    return 0 if result.get("conclusion") in ("ok", "plan-only") else 2


if __name__ == "__main__":
    sys.exit(main())
