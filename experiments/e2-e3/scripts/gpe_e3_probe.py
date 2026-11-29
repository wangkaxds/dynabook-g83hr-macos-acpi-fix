#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Read-only E3 probe for the Dynabook G83/HR 0x6F investigation.

It reads, via /dev/mem opened O_RDONLY only:
  - GNVS  (ACPI NVS, static physical address from DSDT)
  - PNVA  (ACPI NVS, contains PCHS/LPCB/GEI0..2/GED0..2)
  - SANV  (ACPI NVS, contains CPRT/P0WK..P3WK)
  - GPIO GPE STS/GEN registers derived from DSDT GPCL/GPCH

It never writes to /dev/mem, sysfs, PCI config space, or any MMIO register.
The GPIO reads are exact DSDT-derived addresses, not a blind MMIO scan.

Expected DSDT: b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c
Expected BIOS: 8.60 (2023-07-19), Dynabook G83/HR

Usage:
  python3 gpe_e3_probe.py --label A-inserted --outdir <LINUX_OUT>
  python3 gpe_e3_probe.py --label A --monitor-seconds 10
"""

import argparse
import json
import mmap
import os
import re
import struct
import sys
import time
from datetime import datetime, timezone

# --- Physical addresses from the decompiled DSDT (BIOS 8.60) -------------
GNVS_BASE = 0x59AED000
GNVS_LEN = 0x0ABD
PNVA_BASE = 0x59B26B18
PNVA_LEN = 0x02D8
SANV_BASE = 0x59B26098
SANV_LEN = 0x01BC

# GNVS field offsets (Field (GNVS, ...) at DSDT line 669)
GNVS_FIELDS = {
    "PSWP": (0x95B, 4),
    "RPNB": (0x95F, 1),
    "PSW2": (0x961, 4),
    "RPN2": (0x965, 1),
    "WWKP": (0x970, 4),
    "WLWK": (0x9A3, 4),
    "WLRP": (0x9A7, 1),
    "WWRP": (0x9D6, 1),
}

# PNVA field offsets (Field (PNVA, ...) at DSDT line 9465)
PNVA_FIELDS = {
    "PCHS": (0x00, 2),
    "LPCB": (0x9C, 4),
    "GEI0": (0xA0, 1),
    "GEI1": (0xA1, 1),
    "GEI2": (0xA2, 1),
    "GED0": (0xA3, 1),
    "GED1": (0xA4, 1),
    "GED2": (0xA5, 1),
}

# SANV field offsets (Field (SANV, ...) at DSDT line 462)
SANV_FIELDS = {
    "HGMD": (0x88, 1),
    "SGGP": (0x8A, 1),
    "P1GP": (0x97, 1),
    "P2GP": (0xA4, 1),
    "P3GP": (0xB1, 1),
    "P3WK": (0xBE, 4),
    "P0WK": (0x101, 4),
    "P1WK": (0x105, 4),
    "P2WK": (0x109, 4),
    "CPRT": (0x18C, 1),
    "HGST": (0x1B6, 1),
}

# GPCL / GPCH from DSDT lines 9941 / 10141.
# Each row: [community offset, pad count, padbar, gpi_sts, gpi_en,
#            GPE STS offset, GPIO number base]
# GADR(group, 5) = LPCB + row[0] + row[5]
# GADR(group, 6) = LPCB + row[0] + row[6]  (only row[6] used as number base)
GPCL = [
    [0x006E0000, 0x1A, 0x0700, 0xB0, 0x20, 0x0140, 0x0000],
    [0x006E0000, 0x10, 0x08A0, 0xB4, 0x30, 0x0144, 0x0020],
    [0x006E0000, 0x19, 0x09A0, 0xB8, 0x38, 0x0148, 0x0040],
    [0x00690000, 0x08, 0x0700, 0xB0, 0x20, 0x0140, 0x0160],
    [0x00690000, 0x09, 0x0780, 0xB4, 0x24, 0xFFFF, 0xFFFF],
    [0x006C0000, 0x11, 0x0700, 0xB0, 0x20, 0x0140, 0xFFFF],
    [0x006D0000, 0x08, 0x0700, 0xB0, 0x20, 0x0140, 0x0060],
    [0x006D0000, 0x18, 0x0780, 0xB4, 0x24, 0x0144, 0x0080],
    [0x006D0000, 0x15, 0x0900, 0xB8, 0x30, 0x0148, 0x00A0],
    [0x006D0000, 0x18, 0x0A50, 0xBC, 0x3C, 0x014C, 0x00C0],
    [0x006D0000, 0x1B, 0x0BD0, 0xC0, 0x48, 0x0150, 0x00E0],
    [0x006A0000, 0x18, 0x0700, 0xB0, 0x20, 0x0140, 0x0100],
    [0x006A0000, 0x19, 0x0880, 0xB4, 0x2C, 0x0144, 0x0120],
    [0x006A0000, 0x06, 0x0A10, 0xB8, 0x3C, 0xFFFF, 0xFFFF],
    [0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140],
    [0x006A0000, 0x0A, 0x0C00, 0xC0, 0x50, 0xFFFF, 0xFFFF],
    [0x006B0000, 0x0F, 0x0700, 0xB0, 0x20, 0xFFFF, 0xFFFF],
    [0x006B0000, 0x5B, 0x07F0, 0xB4, 0x28, 0xFFFF, 0xFFFF],
]

GPCH = [
    [0x006E0000, 0x19, 0x0600, 0xC0, 0x20, 0x0140, 0x0000],
    [0x006E0000, 0x14, 0x0790, 0xC4, 0x30, 0x0144, 0x0020],
    [0x006E0000, 0x18, 0x08D0, 0xC8, 0x3C, 0x0148, 0x0040],
    [0x006E0000, 0x08, 0x0A70, 0xCC, 0x4C, 0x014C, 0x0060],
    [0x006D0000, 0x18, 0x0600, 0xC0, 0x20, 0x0140, 0x0080],
    [0x006D0000, 0x18, 0x07A0, 0xC4, 0x30, 0x0144, 0x00A0],
    [0x006D0000, 0x08, 0x0920, 0xC8, 0x3C, 0x0148, 0x00C0],
    [0x006D0000, 0x10, 0x09A0, 0xCC, 0x40, 0x014C, 0x00E0],
    [0x006D0000, 0x1B, 0x0AB0, 0xD0, 0x4C, 0x0150, 0x0100],
    [0x006C0000, 0x0D, 0x0600, 0xC0, 0x20, 0x0140, 0xFFFF],
    [0x006B0000, 0x0D, 0x0600, 0xC0, 0x20, 0x0140, 0x0120],
    [0x006B0000, 0x18, 0x06D0, 0xC4, 0x28, 0x0144, 0x0140],
    [0x006B0000, 0x54, 0xFFFF, 0xC8, 0x34, 0x0148, 0xFFFF],
    [0x006A0000, 0x18, 0x0600, 0xC0, 0x20, 0x0140, 0x0160],
    [0x006A0000, 0x0A, 0x0780, 0xC4, 0x2C, 0x0144, 0x0180],
    [0x006A0000, 0x0C, 0x0820, 0xC8, 0x34, 0x0148, 0x01A0],
    [0x00690000, 0x0F, 0x0600, 0xC0, 0x20, 0x0140, 0x01C0],
    [0x00690000, 0x09, 0x06F0, 0xC4, 0x28, 0x0164, 0xFFFF],
    [0x00690000, 0x0E, 0x0780, 0xC8, 0x30, 0x0168, 0xFFFF],
]

PAD_NAMES = [
    ("PSWP", "GNVS", "PSWP", "PEG0/RP05"),
    ("WLWK", "GNVS", "WLWK", "RP03"),
    ("WWKP", "GNVS", "WWKP", "RP04"),
    ("PSW2", "GNVS", "PSW2", "RP08 / RTS522A reader"),
    ("P0WK", "SANV", "P0WK", "PEG0"),
    ("P1WK", "SANV", "P1WK", "PEG1"),
    ("P2WK", "SANV", "P2WK", "PEG2"),
    ("P3WK", "SANV", "P3WK", "PEG3"),
]


class PhysReader:
    """Read-only /dev/mem access with one-page mmap cache."""

    def __init__(self, path="/dev/mem"):
        self.path = path
        self.fd = None
        self.pages = {}
        self.error = None
        try:
            self.fd = os.open(path, os.O_RDONLY)
        except OSError as exc:
            self.error = exc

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

    def read(self, addr, size):
        if self.fd is None:
            raise RuntimeError(f"/dev/mem unavailable: {self.error}")
        out = bytearray()
        while size > 0:
            page = addr & ~0xFFF
            off = addr - page
            n = min(size, 0x1000 - off)
            if page not in self.pages:
                try:
                    self.pages[page] = mmap.mmap(
                        self.fd, 0x1000, mmap.MAP_SHARED, mmap.PROT_READ, offset=page
                    )
                except (OSError, ValueError) as exc:
                    # Fallback to pread; some kernels allow it where mmap does not.
                    data = os.pread(self.fd, n, addr)
                    if len(data) != n:
                        raise OSError(f"pread {addr:#x} failed: {exc}") from exc
                    out.extend(data)
                    addr += n
                    size -= n
                    continue
            out.extend(self.pages[page][off : off + n])
            addr += n
            size -= n
        return bytes(out)

    def u8(self, addr):
        return self.read(addr, 1)[0]

    def u16(self, addr):
        return struct.unpack("<H", self.read(addr, 2))[0]

    def u32(self, addr):
        return struct.unpack("<I", self.read(addr, 4))[0]


def load_iomem():
    ranges = []
    try:
        with open("/proc/iomem", "r", errors="replace") as f:
            for line in f:
                if ":" not in line:
                    continue
                left, name = line.split(":", 1)
                parts = left.strip().split("-")
                if len(parts) != 2:
                    continue
                try:
                    start = int(parts[0].strip(), 16)
                    end = int(parts[1].strip(), 16)
                except ValueError:
                    continue
                ranges.append((start, end, name.strip()))
    except OSError:
        pass
    return ranges


def region_for(addr, ranges):
    for start, end, name in ranges:
        if start <= addr <= end:
            return start, end, name
    return None


def check_addr(addr, ranges, kind):
    r = region_for(addr, ranges)
    if r:
        name = r[2]
        if "System RAM" in name:
            return False, f"REFUSE: System RAM [{r[0]:#x}-{r[1]:#x}] {name}"
        return True, f"{name} [{r[0]:#x}-{r[1]:#x}]"
    if kind == "gpio":
        if addr >= 0x80000000:
            return True, "not in /proc/iomem; >0x80000000 (MMIO assumption)"
        return False, "REFUSE: not in /proc/iomem and <0x80000000"
    return True, "not in /proc/iomem (ACPI NVS assumed)"


def read_field(reader, base, fields, name):
    off, width = fields[name]
    if width == 1:
        return reader.u8(base + off)
    if width == 2:
        return reader.u16(base + off)
    if width == 4:
        return reader.u32(base + off)
    raise ValueError(f"unsupported width {width}")


def decode_pad(pad, pkg):
    info = {"pad": pad}
    if pad == 0:
        info["zero"] = True
    group = (pad >> 16) & 0xFF
    pin = pad & 0xFFFF
    dword = pin >> 5
    bit = pin & 0x1F
    info.update({"group": group, "pin": pin, "dword": dword, "bit": bit})
    if group >= len(pkg):
        info["error"] = f"group {group} >= package size {len(pkg)}"
        return info
    row = pkg[group]
    info.update(
        {
            "community": row[0],
            "pad_count": row[1],
            "sts_off": row[5],
            "gpio_base": row[6],
            "in_range": pin < row[1],
        }
    )
    if row[0] == 0xFFFF or row[5] == 0xFFFF:
        info["available"] = False
        info["error"] = "package row has no GPE STS offset"
    return info


def read_pad_state(reader, ranges, info, lpcb, direct):
    if "error" in info:
        return info
    if not info.get("in_range", False):
        # The AML does not check pad_count; it reads the 32-bit STS/GEN word.
        # Keep reading, but mark it so a firmware out-of-range pad is visible.
        info["warning"] = f"pin {info['pin']} outside pad_count {info['pad_count']}"
    if not info.get("available", True):
        return info
    sts_addr = lpcb + info["community"] + info["sts_off"] + info["dword"] * 4
    gen_addr = sts_addr + 0x20
    info["sts_addr"] = sts_addr
    info["gen_addr"] = gen_addr
    ok, why = check_addr(sts_addr, ranges, "gpio")
    info["region"] = why
    if not ok:
        info["available"] = False
        info["error"] = why
        return info
    try:
        sts = reader.u32(sts_addr)
        gen = reader.u32(gen_addr)
    except Exception as exc:
        info["available"] = False
        info["error"] = f"read failed: {exc}"
        return info
    info["available"] = True
    info["sts"] = sts
    info["gen"] = gen
    info["sts_bit"] = (sts >> info["bit"]) & 1
    info["gen_bit"] = (gen >> info["bit"]) & 1
    info["direct"] = (info["group"], info["dword"]) in direct
    info["isme"] = 0 if info["direct"] else (info["sts_bit"] & info["gen_bit"])
    return info


def hexdump(reader, base, start, length):
    data = reader.read(base + start, length)
    lines = []
    for i in range(0, len(data), 16):
        chunk = data[i : i + 16]
        hexpart = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"  {start + i:04x}: {hexpart:<47}  {asc}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Read-only E3 GNVS/GPIO probe")
    ap.add_argument("--label", required=True)
    ap.add_argument("--outdir", default="./gpe-results")
    ap.add_argument("--monitor-seconds", type=int, default=0,
                    help="sample the 8 candidate pads once per second for N seconds")
    ap.add_argument("--no-scan", action="store_true", help="skip the all-group STS/GEN scan")
    args = ap.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.label):
        ap.error("--label must match [A-Za-z0-9._-]+")

    outdir = os.path.join(args.outdir, args.label)
    os.makedirs(outdir, exist_ok=True)
    txt_path = os.path.join(outdir, "e3.txt")
    json_path = os.path.join(outdir, "e3.json")

    lines = []

    def out(s=""):
        print(s, flush=True)
        lines.append(s)

    out("=" * 78)
    out(f"E3 read-only probe  label={args.label}")
    out(f"time={datetime.now().astimezone().isoformat()}  kernel={os.uname().release}")
    out("=" * 78)

    reader = PhysReader()
    if reader.fd is None:
        out(f"FATAL: cannot open /dev/mem: {reader.error}")
        out("Remediation: boot the rescue medium with the kernel argument iomem=relaxed,")
        out("or run as root on a kernel that permits read-only /dev/mem access.")
        with open(txt_path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return 2

    ranges = load_iomem()

    values = {}
    errors = {}
    try:
        for name in GNVS_FIELDS:
            try:
                values[name] = read_field(reader, GNVS_BASE, GNVS_FIELDS, name)
            except Exception as exc:
                errors[name] = str(exc)
        for name in PNVA_FIELDS:
            try:
                values[name] = read_field(reader, PNVA_BASE, PNVA_FIELDS, name)
            except Exception as exc:
                errors[name] = str(exc)
        for name in SANV_FIELDS:
            try:
                values[name] = read_field(reader, SANV_BASE, SANV_FIELDS, name)
            except Exception as exc:
                errors[name] = str(exc)
    except Exception as exc:
        out(f"FATAL: field read failed: {exc}")
        reader.close()
        with open(txt_path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return 2

    if errors:
        out("Field read errors:")
        for k, v in sorted(errors.items()):
            out(f"  {k}: {v}")

    pchs = values.get("PCHS")
    lpcb = values.get("LPCB")
    pkg = GPCL if pchs == 2 else GPCH
    pkg_name = "GPCL" if pchs == 2 else "GPCH"

    out("")
    out("--- ACPI NVS field snapshot -------------------------------------------")
    out(f"GNVS  base={GNVS_BASE:#010x} len={GNVS_LEN:#x}  ({check_addr(GNVS_BASE, ranges, 'nvs')[1]})")
    out(f"PNVA  base={PNVA_BASE:#010x} len={PNVA_LEN:#x}  ({check_addr(PNVA_BASE, ranges, 'nvs')[1]})")
    out(f"SANV  base={SANV_BASE:#010x} len={SANV_LEN:#x}  ({check_addr(SANV_BASE, ranges, 'nvs')[1]})")
    out("")
    out("GNVS:")
    for name in ("PSWP", "RPNB", "PSW2", "RPN2", "WWKP", "WLWK", "WLRP", "WWRP"):
        v = values.get(name)
        if v is not None:
            out(f"  {name:5s} = {v:#010x} ({v})   addr={GNVS_BASE + GNVS_FIELDS[name][0]:#010x}")
    out("PNVA:")
    for name in ("PCHS", "LPCB", "GEI0", "GEI1", "GEI2", "GED0", "GED1", "GED2"):
        v = values.get(name)
        if v is not None:
            out(f"  {name:5s} = {v:#010x} ({v})   addr={PNVA_BASE + PNVA_FIELDS[name][0]:#010x}")
    out("SANV:")
    for name in ("HGMD", "SGGP", "P1GP", "P2GP", "P3GP", "P3WK", "P0WK", "P1WK", "P2WK", "CPRT", "HGST"):
        v = values.get(name)
        if v is not None:
            out(f"  {name:5s} = {v:#010x} ({v})   addr={SANV_BASE + SANV_FIELDS[name][0]:#010x}")

    out("")
    out(f"PCHS={pchs:#x}, PCHL=0x2 -> selected package {pkg_name} ({len(pkg)} groups)")
    if lpcb is None:
        out("LPCB missing; cannot derive GPIO addresses.")
        reader.close()
        with open(txt_path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return 2
    if lpcb in (0, 0xFFFFFFFF):
        out(f"LPCB={lpcb:#x} is not a usable GPIO/P2SB base; stopping before GPIO reads.")
        reader.close()
        with open(txt_path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return 2
    ok, why = check_addr(lpcb, ranges, "gpio")
    out(f"LPCB={lpcb:#010x}  region={why}")
    if not ok:
        out("Refusing GPIO reads: LPCB is in System RAM.")
        reader.close()
        with open(txt_path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return 2

    gei = [values.get("GEI0", 0xFF), values.get("GEI1", 0xFF), values.get("GEI2", 0xFF)]
    ged = [values.get("GED0", 0xFF), values.get("GED1", 0xFF), values.get("GED2", 0xFF)]
    direct = {(gei[i], ged[i]) for i in range(3)}
    out(f"GEI0..2={gei}  GED0..2={ged}  direct dwords={sorted(direct)}")

    out("")
    out("--- The 8 pads handled by AL6F / P*L6 ---------------------------------")
    pad_states = {}
    for label, region, field, target in PAD_NAMES:
        pad = values.get(field)
        if pad is None:
            out(f"{label}: field missing")
            continue
        info = decode_pad(pad, pkg)
        info["target"] = target
        info = read_pad_state(reader, ranges, info, lpcb, direct)
        pad_states[label] = info
        if not info.get("available", False):
            out(f"{label:5s} pad={pad:#010x} group={info.get('group')} pin={info.get('pin')} "
                f"-> unavailable: {info.get('error')}")
            continue
        out(
            f"{label:5s} pad={pad:#010x} group={info['group']:#04x} pin={info['pin']:#06x} "
            f"dword={info['dword']} bit={info['bit']} direct={info['direct']} "
            f"STS@{info['sts_addr']:#010x}={info['sts']:#010x} "
            f"GEN@{info['gen_addr']:#010x}={info['gen']:#010x} "
            f"STS_bit={info['sts_bit']} GEN_bit={info['gen_bit']} ISME={info['isme']} "
            f"target={target}"
            + (f"  WARNING={info['warning']}" if info.get("warning") else "")
        )

    scan_rows = []
    candidates = []
    if not args.no_scan:
        out("")
        out("--- All DSDT-defined GPIO GPE STS/GEN words ---------------------------")
        out("Legend: g=group d=dword; STS/GEN are 32-bit; bits beyond pad_count are marked")
        out("outside-pad-count but still read, matching the AML (which does not check pad_count).")
        out("  candidate = STS bit 1, GEN bit 1, not a direct GEI/GED dword")
        for group, row in enumerate(pkg):
            comm, pad_count, _padbar, _gpi_sts, _gpi_en, sts_off, gpio_base = row
            if comm == 0xFFFF or sts_off == 0xFFFF or pad_count == 0:
                continue
            dwords = (pad_count + 31) // 32
            for dword in range(dwords):
                sts_addr = lpcb + comm + sts_off + dword * 4
                gen_addr = sts_addr + 0x20
                ok, why = check_addr(sts_addr, ranges, "gpio")
                if not ok:
                    out(f"g={group:02d} d={dword} {sts_addr:#010x} REFUSE {why}")
                    continue
                try:
                    sts = reader.u32(sts_addr)
                    gen = reader.u32(gen_addr)
                except Exception as exc:
                    out(f"g={group:02d} d={dword} {sts_addr:#010x} read failed: {exc}")
                    continue
                if sts == 0 and gen == 0:
                    continue
                is_direct = (group, dword) in direct
                bits = []
                for bit in range(32):
                    pin = dword * 32 + bit
                    outside = pin >= pad_count
                    sbit = (sts >> bit) & 1
                    gbit = (gen >> bit) & 1
                    if not sbit and not gbit:
                        continue
                    gpio = gpio_base + pin if gpio_base != 0xFFFF else None
                    cls = []
                    if outside:
                        cls.append("outside-pad-count")
                    if sbit and gbit and not is_direct:
                        cls.append("0x6F-candidate")
                        candidates.append(
                            {
                                "group": group,
                                "dword": dword,
                                "bit": bit,
                                "pin": pin,
                                "gpio": gpio,
                                "sts_addr": sts_addr,
                                "gen_addr": gen_addr,
                            }
                        )
                    if is_direct:
                        cls.append("direct")
                    if sbit and not gbit:
                        cls.append("status-only")
                    if gbit and not sbit:
                        cls.append("gen-only")
                    bits.append(
                        f"bit={bit:02d} pin={pin:03d} gpio={gpio if gpio is not None else '--'} "
                        f"STS={sbit} GEN={gbit} {'/'.join(cls) if cls else ''}"
                    )
                out(
                    f"g={group:02d} d={dword} community={comm:#08x} STS@{sts_addr:#010x}={sts:#010x} "
                    f"GEN@{gen_addr:#010x}={gen:#010x} direct={is_direct}"
                )
                scan_rows.append(
                    {
                        "group": group,
                        "dword": dword,
                        "community": comm,
                        "sts_addr": sts_addr,
                        "gen_addr": gen_addr,
                        "sts": sts,
                        "gen": gen,
                        "direct": is_direct,
                    }
                )
                for b in bits:
                    out(f"    {b}")

    monitor = {}
    if args.monitor_seconds > 0:
        out("")
        out(f"--- Monitor the 8 pads for {args.monitor_seconds}s (1s interval) ----------")
        counts = {label: {"sts": 0, "gen": 0, "isme": 0} for label, *_ in PAD_NAMES}
        for _ in range(args.monitor_seconds):
            for label, _region, field, _target in PAD_NAMES:
                pad = values.get(field)
                if pad is None:
                    continue
                info = decode_pad(pad, pkg)
                info = read_pad_state(reader, ranges, info, lpcb, direct)
                if info.get("available", False):
                    counts[label]["sts"] += int(info.get("sts_bit", 0))
                    counts[label]["gen"] += int(info.get("gen_bit", 0))
                    counts[label]["isme"] += int(info.get("isme", 0))
            time.sleep(1)
        for label, *_ in PAD_NAMES:
            c = counts[label]
            out(f"{label:5s} STS_set={c['sts']}/{args.monitor_seconds} "
                f"GEN_set={c['gen']}/{args.monitor_seconds} ISME={c['isme']}/{args.monitor_seconds}")
            monitor[label] = c

    out("")
    out("--- Raw hex windows ---------------------------------------------------")
    try:
        out("GNVS 0x950..0x9e0:")
        out(hexdump(reader, GNVS_BASE, 0x950, 0x90))
        out("PNVA 0x90..0xb0:")
        out(hexdump(reader, PNVA_BASE, 0x90, 0x20))
        out("SANV 0x80..0x1c0:")
        out(hexdump(reader, SANV_BASE, 0x80, 0x140))
    except Exception as exc:
        out(f"hexdump failed: {exc}")

    out("")
    out("--- Interpretation ----------------------------------------------------")
    hgmd = values.get("HGMD")
    cprt = values.get("CPRT")
    if hgmd == 2:
        out("HGMD == 2: AL6F skips the PSWP (PEG0/RP05) branch.")
    if cprt != 1:
        out(f"CPRT={cprt}: _L6F does not call P0L6..P3L6; P0WK..P3WK are not handled on this boot.")
    else:
        out("CPRT == 1: _L6F may call P0L6..P3L6; check SGGP/P1GP/P2GP/P3GP above.")
    psw2 = values.get("PSW2")
    psw2_state = pad_states.get("PSW2", {})
    if psw2 == 0:
        out("PSW2 == 0: the RP08/reader PSW2 branch is not armed by GNVS on this boot.")
    elif psw2_state.get("isme"):
        out("PSW2 is nonzero and ISME=1: RP08 / RTS522A reader WAKE# is the strongest candidate.")
    elif psw2_state.get("direct"):
        out("PSW2 is nonzero but its (group,dword) is a direct GEI/GED mapping; CAGS will not clear it.")
    elif psw2_state.get("available"):
        out("PSW2 is nonzero but STS&GEN=0 at this sample; it is not currently asserting.")
    else:
        out(f"PSW2 is nonzero but could not be evaluated: {psw2_state.get('error')}")

    if candidates:
        out("0x6F candidates (STS=1, GEN=1, not direct):")
        seen = set()
        for c in candidates:
            key = (c["group"], c["dword"], c["bit"])
            if key in seen:
                continue
            seen.add(key)
            out(f"  group={c['group']} dword={c['dword']} bit={c['bit']} pin={c['pin']} "
                f"gpio={c['gpio'] if c['gpio'] is not None else '--'} "
                f"STS@{c['sts_addr']:#x} GEN@{c['gen_addr']:#x}")
    else:
        out("No 0x6F candidate found in the DSDT-defined GPE STS/GEN words.")
        out("If gpe6F is still storming, the source is outside this table, or GEN is")
        out("enabled in a way not visible here, or the 0x6F routing is not GPIO-based.")

    out("")
    out("No register was written. /dev/mem was opened O_RDONLY and mapped PROT_READ.")
    reader.close()

    with open(txt_path, "w") as f:
        f.write("\n".join(lines) + "\n")

    payload = {
        "label": args.label,
        "time": datetime.now(timezone.utc).isoformat(),
        "kernel": os.uname().release,
        "bases": {"GNVS": GNVS_BASE, "PNVA": PNVA_BASE, "SANV": SANV_BASE},
        "values": values,
        "pchs": pchs,
        "pkg": pkg_name,
        "lpcb": lpcb,
        "gei": gei,
        "ged": ged,
        "pads": pad_states,
        "scan": scan_rows,
        "candidates": candidates,
        "monitor": monitor,
        "errors": errors,
    }
    with open(json_path, "w") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
    out(f"wrote {txt_path}")
    out(f"wrote {json_path}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[e3] interrupted", file=sys.stderr)
        sys.exit(130)
