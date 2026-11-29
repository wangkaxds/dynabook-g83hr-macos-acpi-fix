#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
E3b - read-only GNVS / GPP_E_4 probe for Dynabook G83/HR (BIOS 8.60).

Question
    Which ACPI-described device, if any, uses GPP_E_4 / GPIO 324 /
    ACPI GPIO descriptor 0x000E0004?  If none, the pad is firmware-only
    (SATA DEVSLP strap, board strap, or an un-described signal).

What it reads
    * SHA-256 of /sys/firmware/acpi/tables/DSDT and the GNVS/PNVA bases
      parsed from that same AML (constants are only a fallback).
    * /proc/iomem, to require that the GNVS/PNVA addresses are inside an
      "ACPI Non-volatile Storage" range.
    * GNVS 0x3E0..0x4C0 (device-presence flags + GFPS/GFPI/WBBR/GBTK/
      GBTI/GPDI/GPLI) and the whole GNVS region for a masked 0x000E0004 scan.
    * Optionally, the exact GPP_E_4 pad window derived from GPCL[14]
      (PADCFG0/PADCFG1, GPIO GPE STS/EN, HOSTSW_OWN/PAD_OWN), only after
      the DSDT hash, PCHS==2, and a plausible LPCB have all been verified.

Safety
    * /dev/mem is opened os.O_RDONLY only.
    * mmap is mmap.PROT_READ only (MAP_SHARED).
    * No write to any register, sysfs, EFI variable, PCI config space or
      disk device.  No reboot, no module load, no shell command.
    * The only files written are <outdir>/e3b.json and <outdir>/e3b.txt.

Exit codes
    0  required checks passed and GNVS was read
    2  refused (hash/address/iomem/permission failure)
    3  partial (GNVS read, optional pad read unavailable)

Usage (on the rescue Linux, as root)
    python3 e3b_gnvs_probe.py --outdir /root/e3b-results
    python3 e3b_gnvs_probe.py --outdir . --plan-only   # no /dev/mem access
    python3 e3b_gnvs_probe.py --outdir /root/e3b-results --read-pad
        # also read the exact GPP_E_4 PADCFG0/1 and GPIO GPE STS/EN
"""

import argparse
import hashlib
import json
import mmap
import os
import platform
import re
import struct
import sys
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Constants bound to DSDT b97a49fa... (BIOS 8.60).  They are verified at
# runtime; a mismatch is refused unless the value can be parsed from the AML.
# ---------------------------------------------------------------------------

EXPECTED_DSDT_SHA256 = (
    "b97a49fa70c0a5f47a530e783b2debe7"
    "dc2945bd47180d7a983395c74078b44c"
)
DSDT_PATH = "/sys/firmware/acpi/tables/DSDT"
IOMEM_PATH = "/proc/iomem"
CMDLINE_PATH = "/proc/cmdline"

GNVS_FALLBACK_BASE = 0x59AED000
GNVS_FALLBACK_LEN = 0x0ABD
PNVA_FALLBACK_BASE = 0x59B26B18
PNVA_FALLBACK_LEN = 0x02D8
SANV_FALLBACK_BASE = 0x59B26098
SANV_FALLBACK_LEN = 0x01BC

GNVS_WINDOW_START = 0x3E0
GNVS_WINDOW_END = 0x4C0          # exclusive; covers presence + the five pins

# ---------------------------------------------------------------------------
# GPCL from DSDT lines 9941..10140 (PCHS == PCHL == 2 selects GPCL).
# Row: [community offset, pad count, PADBAR offset, HOSTSW_OWN,
#       PAD_OWN, GPIO GPE STS offset, ACPI GPIO number base]
# GADR(group, n) = LPCB + row[0] + row[n]
# GNUM(desc)     = row[6] + (desc & 0xFFFF)
# ---------------------------------------------------------------------------
GPCL = [
    [0x006E0000, 0x1A, 0x0700, 0xB0, 0x20, 0x0140, 0x0000],  # g0  GPP_B
    [0x006E0000, 0x10, 0x08A0, 0xB4, 0x30, 0x0144, 0x0020],  # g1  GPP_T
    [0x006E0000, 0x19, 0x09A0, 0xB8, 0x38, 0x0148, 0x0040],  # g2  GPP_A
    [0x00690000, 0x08, 0x0700, 0xB0, 0x20, 0x0140, 0x0160],  # g3  GPP_R
    [0x00690000, 0x09, 0x0780, 0xB4, 0x24, 0xFFFF, 0xFFFF],  # g4  unused
    [0x006C0000, 0x11, 0x0700, 0xB0, 0x20, 0x0140, 0xFFFF],  # g5  unused
    [0x006D0000, 0x08, 0x0700, 0xB0, 0x20, 0x0140, 0x0060],  # g6  GPP_S
    [0x006D0000, 0x18, 0x0780, 0xB4, 0x24, 0x0144, 0x0080],  # g7  GPP_H
    [0x006D0000, 0x15, 0x0900, 0xB8, 0x30, 0x0148, 0x00A0],  # g8  GPP_D
    [0x006D0000, 0x18, 0x0A50, 0xBC, 0x3C, 0x014C, 0x00C0],  # g9  GPP_U
    [0x006D0000, 0x1B, 0x0BD0, 0xC0, 0x48, 0x0150, 0x00E0],  # g10 vGPIO
    [0x006A0000, 0x18, 0x0700, 0xB0, 0x20, 0x0140, 0x0100],  # g11 GPP_C
    [0x006A0000, 0x19, 0x0880, 0xB4, 0x2C, 0x0144, 0x0120],  # g12 GPP_F
    [0x006A0000, 0x06, 0x0A10, 0xB8, 0x3C, 0xFFFF, 0xFFFF],  # g13 HVCMOS
    [0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140],  # g14 GPP_E
    [0x006A0000, 0x0A, 0x0C00, 0xC0, 0x50, 0xFFFF, 0xFFFF],  # g15 JTAG
    [0x006B0000, 0x0F, 0x0700, 0xB0, 0x20, 0xFFFF, 0xFFFF],  # g16 unused
    [0x006B0000, 0x5B, 0x07F0, 0xB4, 0x28, 0xFFFF, 0xFFFF],  # g17 unused
]

# Linux tgllp pin-table mapping (pinctrl-tigerlake.c), by DSDT group.
# name, first Linux pin index, ACPI GPIO base (from GPCL row[6])
GROUP_INFO = {
    0: ("GPP_B", 0, 0),
    1: ("GPP_T", 26, 32),
    2: ("GPP_A", 42, 64),
    3: ("GPP_R", 260, 352),
    6: ("GPP_S", 67, 96),
    7: ("GPP_H", 75, 128),
    8: ("GPP_D", 99, 160),
    9: ("GPP_U", 120, 192),
    10: ("vGPIO", 144, 224),
    11: ("GPP_C", 171, 256),
    12: ("GPP_F", 195, 288),
    14: ("GPP_E", 226, 320),
}

# GNVS fields used by the E3b decision.  Offsets computed from the
# Field (GNVS, ...) block at DSDT line 669; widths are in bytes.
GNVS_FIELDS = {
    # presence / policy
    "SDS0": (0x3FB, 1), "SDS1": (0x3FC, 1), "SDS2": (0x3FD, 1),
    "SDS3": (0x3FE, 1), "SDS7": (0x402, 1), "SDS8": (0x403, 1),
    "SDS9": (0x404, 1),
    "TPLT": (0x406, 1), "TPLM": (0x407, 1),
    "TPDT": (0x40C, 1), "TPDM": (0x40D, 1),
    "FPTT": (0x412, 1), "FPTM": (0x413, 1),
    "SDM9": (0x437, 1),
    "USTP": (0x43B, 1),
    # GPIO descriptors consumed by _CRS/_INI
    "GFPS": (0x465, 4),   # fingerprint power / reset, GpioIo output
    "GFPI": (0x469, 4),   # fingerprint interrupt, GpioInt
    "WBBR": (0x46D, 4),   # unreferenced in this DSDT; decoded for completeness
    "GBTK": (0x471, 4),   # Bluetooth kill, GpioIo output
    "GBTI": (0x475, 4),   # Bluetooth interrupt, GpioInt
    "GPDI": (0x479, 4),   # touchpad interrupt, GpioInt
    "GPLI": (0x47D, 4),   # trackpoint interrupt, GpioInt
}

TARGET_GROUP = 14
TARGET_PIN = 4
TARGET_ACPI_GPIO = 324
TARGET_MASKED = 0x000E0004

# DSDT consumers of the five descriptors (for the text report).
CONSUMERS = {
    "GFPS": "SPI1/SPI2.FPNT _CRS GpioIo output (power/reset)",
    "GFPI": "SPI1/SPI2.FPNT _CRS GpioInt (fingerprint IRQ)",
    "WBBR": "unreferenced in this DSDT; decoded for completeness",
    "GBTK": "UA00.BTH0 _CRS GpioIo output (BT kill)",
    "GBTI": "UA00.BTH0 _CRS GpioInt (BT IRQ/wake)",
    "GPDI": "I2C0..I2C3.TPD0 _CRS GpioInt (touchpad IRQ)",
    "GPLI": "I2C0..I2C3.TPL1 _CRS GpioInt (trackpoint IRQ)",
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def u16(b, o=0):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o=0):
    return struct.unpack_from("<I", b, o)[0]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_iomem(path=IOMEM_PATH):
    ranges = []
    try:
        with open(path, "r", errors="replace") as f:
            for line in f:
                m = re.match(r"\s*([0-9a-fA-F]+)-([0-9a-fA-F]+)\s*:\s*(.*)$", line)
                if not m:
                    continue
                ranges.append((int(m.group(1), 16), int(m.group(2), 16),
                               m.group(3).strip()))
    except OSError:
        pass
    return ranges


def covering_ranges(addr, size, ranges):
    end = addr + size - 1
    return [(start, stop, name) for start, stop, name in ranges
            if start <= addr and end <= stop]


def is_nvs_name(name):
    low = name.lower()
    return ("acpi" in low and ("non-volatile" in low or "nvs" in low)) or \
           "acpi nvs" in low


def is_ram_name(name):
    return "system ram" in name.lower()


def check_nvs(addr, size, ranges):
    matches = covering_ranges(addr, size, ranges)
    if not matches:
        return False, "not covered by any /proc/iomem range"
    if any(is_ram_name(n) for _, _, n in matches):
        return False, "REFUSE: System RAM overlay"
    nvs = [m for m in matches if is_nvs_name(m[2])]
    if not nvs:
        return False, "REFUSE: no covering ACPI NVS range"
    s, e, n = nvs[0]
    return True, f"{n} [{s:#x}-{e:#x}]"


def check_mmio(addr, size, ranges):
    """Require a non-RAM /proc/iomem range before any MMIO read."""
    matches = covering_ranges(addr, size, ranges)
    if not matches:
        return False, "not listed in /proc/iomem; refusing MMIO read"
    if any(is_ram_name(n) for _, _, n in matches):
        return False, "REFUSE: System RAM overlay"
    for s, e, n in matches:
        if ("INT34C5" in n or "INT34C6" in n) and s <= addr and addr + size - 1 <= e:
            return True, f"{n} [{s:#x}-{e:#x}]"
    return False, "REFUSE: no covering INT34C5/INT34C6 range"


# ---------------------------------------------------------------------------
# AML parsing (only the two constant forms used by this DSDT)
# ---------------------------------------------------------------------------

def _aml_termarg_const(aml, p):
    if p >= len(aml):
        raise ValueError("AML termarg out of bounds")
    op = aml[p]
    if op == 0x00:
        return 0, p + 1
    if op == 0x01:
        return 1, p + 1
    if op == 0x0A:
        return aml[p + 1], p + 2
    if op == 0x0B:
        return u16(aml, p + 1), p + 3
    if op == 0x0C:
        return u32(aml, p + 1), p + 5
    if op == 0x0E:
        return struct.unpack_from("<Q", aml, p + 1)[0], p + 9
    raise ValueError(f"unsupported AML termarg opcode {op:#x} at {p:#x}")


def parse_opregion_const(aml, name):
    """Parse OperationRegion(name, SystemMemory, <const>, <const>)."""
    sig = b"\x5b\x80" + name
    i = aml.find(sig)
    if i < 0:
        return None
    p = i + len(sig)
    space = aml[p]
    p += 1
    if space != 0x00:            # SystemMemory only
        return None
    try:
        base, p = _aml_termarg_const(aml, p)
        length, p = _aml_termarg_const(aml, p)
    except (IndexError, ValueError):
        return None
    return {"base": base, "len": length, "aml_offset": i}


def parse_name_const(aml, name):
    """Parse Name(name, <integer constant>) for a 4-character root name."""
    sig = b"\x08" + name
    i = aml.find(sig)
    if i < 0:
        return None
    p = i + len(sig)
    try:
        value, _ = _aml_termarg_const(aml, p)
    except (IndexError, ValueError):
        return None
    return {"value": value, "aml_offset": i}


# ---------------------------------------------------------------------------
# Read-only physical memory
# ---------------------------------------------------------------------------

class PhysReader:
    """/dev/mem reader; O_RDONLY + PROT_READ only, one-page mmap cache."""

    def __init__(self, path="/dev/mem", enabled=True):
        self.path = path
        self.fd = None
        self.pages = {}
        self.error = None
        self.enabled = enabled
        if not enabled:
            return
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
                        self.fd, 0x1000, mmap.MAP_SHARED,
                        mmap.PROT_READ, offset=page,
                    )
                except (OSError, ValueError) as exc:
                    # Some kernels allow pread() where mmap() is denied.
                    data = os.pread(self.fd, n, addr)
                    if len(data) != n:
                        raise OSError(f"pread {addr:#x} failed: {exc}") from exc
                    out.extend(data)
                    addr += n
                    size -= n
                    continue
            out.extend(self.pages[page][off:off + n])
            addr += n
            size -= n
        return bytes(out)

    def u8(self, addr):
        return self.read(addr, 1)[0]

    def u16(self, addr):
        return u16(self.read(addr, 2))

    def u32(self, addr):
        return u32(self.read(addr, 4))


# ---------------------------------------------------------------------------
# GNVS decoding
# ---------------------------------------------------------------------------

def decode_desc(value, package_ok=True):
    """Decode the AML GPIO descriptor.  Only bits 16..23 and 0..15 matter."""
    info = {"raw": value}
    if value in (0, 0xFFFFFFFF):
        info.update({"set": False, "reason": "zero or all-ones"})
        return info
    tag = (value >> 24) & 0xFF
    group = (value >> 16) & 0xFF
    pin = value & 0xFFFF
    info.update({"set": True, "tag": tag, "group": group, "pin": pin})
    if not package_ok:
        info.update({"valid": False,
                     "reason": "PCHS != 2: GPCH mapping not implemented"})
        return info
    if group >= len(GPCL):
        info.update({"valid": False, "reason": f"group {group} >= {len(GPCL)}"})
        return info
    row = GPCL[group]
    info.update({
        "valid": True,
        "community": row[0],
        "pad_count": row[1],
        "gpio_base": row[6],
        "in_pad_count": pin < row[1],
    })
    if row[6] != 0xFFFF:
        info["acpi_gpio"] = row[6] + pin
    if group in GROUP_INFO:
        gname, linux_base, _ = GROUP_INFO[group]
        info["group_name"] = gname
        info["linux_pin"] = linux_base + pin
    return info


def decode_target(info):
    if not info.get("valid"):
        return False
    if not info.get("set"):
        return False
    return info["group"] == TARGET_GROUP and info["pin"] == TARGET_PIN


def field_value(window, off, width):
    b = window[off:off + width]
    if len(b) != width:
        return None
    if width == 1:
        return b[0]
    if width == 2:
        return u16(b)
    if width == 4:
        return u32(b)
    return None


def decode_padcfg0(v):
    return {
        "raw": v,
        "padrstcfg": (v >> 30) & 0x3,
        "rxraw1": (v >> 28) & 0x1,
        "rxpadstsel": (v >> 29) & 0x1,
        "rxevcfg": (v >> 25) & 0x3,
        "rxevcfg_name": {0: "level", 1: "edge", 2: "disabled",
                         3: "edge-both"}.get((v >> 25) & 0x3, "?"),
        "rxinv": (v >> 23) & 0x1,
        "gpioutioapic": (v >> 20) & 0x1,
        "gpioutsci": (v >> 19) & 0x1,
        "gpioutsmi": (v >> 18) & 0x1,
        "gpioutnmi": (v >> 17) & 0x1,
        "pmode": (v >> 10) & 0x7,
        "gpiorxdis": (v >> 9) & 0x1,
        "gpiotxdis": (v >> 8) & 0x1,
        "gpiorxstate": (v >> 1) & 0x1,
        "gpiotxstate": v & 0x1,
    }


def decode_padcfg1(v):
    return {
        "raw": v,
        "term_up": (v >> 13) & 0x1,
        "term": (v >> 10) & 0x7,
        "term_20k": (v >> 2) & 0x1,
        "term_5k": (v >> 1) & 0x1,
        "term_1k": v & 0x1,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Read-only E3b GNVS / GPP_E_4 probe (no writes).")
    ap.add_argument("--outdir", default=".", help="output directory")
    ap.add_argument("--plan-only", action="store_true",
                    help="run checks only; never open /dev/mem")
    ap.add_argument("--skip-scan", action="store_true",
                    help="skip the whole-GNVS 0x000E0004 scan")
    ap.add_argument("--skip-sysfs", action="store_true",
                    help="skip the read-only ACPI device inventory")
    ap.add_argument("--read-pad", action="store_true",
                    help="enable the optional GPP_E_4 PADCFG/GPE read")
    args = ap.parse_args(argv)

    started = datetime.now(timezone.utc)
    result = {
        "schema": "e3b-gnvs-probe/1",
        "timestamp_utc": started.isoformat(),
        "host": {
            "kernel": os.uname().release,
            "arch": platform.machine(),
            "cmdline": "",
        },
        "safety": {
            "devmem_open": "O_RDONLY",
            "mmap_prot": "PROT_READ",
            "writes": 0,
            "files_written": [],
        },
        "dsdt": {},
        "iomem": {"nvs_ok": False, "checks": {}},
        "addresses": {},
        "target": {
            "group": TARGET_GROUP,
            "pin": TARGET_PIN,
            "acpi_gpio": TARGET_ACPI_GPIO,
            "masked_descriptor": TARGET_MASKED,
        },
        "gnvs": {},
        "decode": {},
        "target_scan": [],
        "padcfg": None,
        "sysfs": {},
        "conclusion": "unknown",
        "errors": [],
    }
    lines = []

    def out(s=""):
        print(s, flush=True)
        lines.append(s)

    def err(msg):
        result["errors"].append(msg)
        out(f"ERROR: {msg}")

    out("=" * 78)
    out("E3b read-only GNVS / GPP_E_4 probe")
    out(f"time={started.astimezone().isoformat()}  kernel={os.uname().release}")
    out("safety: /dev/mem O_RDONLY, PROT_READ; no register/sysfs/EFI writes")
    out("=" * 78)

    try:
        with open(CMDLINE_PATH, "r", errors="replace") as f:
            cmdline = f.read().strip()
        result["host"]["cmdline"] = cmdline
    except OSError:
        cmdline = ""
    out(f"cmdline: {cmdline or '<unreadable>'}")
    if "iomem=relaxed" not in cmdline:
        out("WARNING: iomem=relaxed not present; strict /dev/mem may refuse reads.")

    # ---- 1. DSDT hash and AML bases --------------------------------------
    aml = None
    try:
        with open(DSDT_PATH, "rb") as f:
            aml = f.read()
        dsdt_hash = hashlib.sha256(aml).hexdigest()
    except OSError as exc:
        dsdt_hash = None
        err(f"cannot read {DSDT_PATH}: {exc}")

    result["dsdt"] = {
        "path": DSDT_PATH,
        "sha256": dsdt_hash,
        "expected": EXPECTED_DSDT_SHA256,
        "match": dsdt_hash == EXPECTED_DSDT_SHA256,
    }
    out(f"DSDT sha256: {dsdt_hash or '<unreadable>'}")
    out(f"expected   : {EXPECTED_DSDT_SHA256}")

    if dsdt_hash is None:
        out("REFUSED: no DSDT, cannot bind GNVS offsets or GPIO addresses.")
        result["conclusion"] = "refused:no-dsdt"
        write_outputs(args.outdir, result, lines)
        return 2
    if dsdt_hash != EXPECTED_DSDT_SHA256:
        out("REFUSED: DSDT hash mismatch.  Do not reuse the old GNVS/GPCL")
        out("constants for this boot.")
        result["conclusion"] = "refused:dsdt-mismatch"
        write_outputs(args.outdir, result, lines)
        return 2

    gnvs_parsed = parse_opregion_const(aml, b"GNVS")
    pnvb = parse_name_const(aml, b"PNVB")
    pnvl = parse_name_const(aml, b"PNVL")
    sanb = parse_name_const(aml, b"SANB")
    sanl = parse_name_const(aml, b"SANL")
    out(f"AML GNVS OperationRegion: {gnvs_parsed}")
    out(f"AML Name PNVB: {pnvb}")
    out(f"AML Name PNVL: {pnvl}")
    out(f"AML Name SANB: {sanb}")
    out(f"AML Name SANL: {sanl}")

    gnvs_base = gnvs_parsed["base"] if gnvs_parsed else GNVS_FALLBACK_BASE
    gnvs_len = gnvs_parsed["len"] if gnvs_parsed else GNVS_FALLBACK_LEN
    pnva_base = pnvb["value"] if pnvb else PNVA_FALLBACK_BASE
    pnva_len = pnvl["value"] if pnvl else PNVA_FALLBACK_LEN
    sanv_base = sanb["value"] if sanb else SANV_FALLBACK_BASE
    sanv_len = sanl["value"] if sanl else SANV_FALLBACK_LEN

    result["addresses"] = {
        "gnvs_base": gnvs_base,
        "gnvs_len": gnvs_len,
        "gnvs_source": "aml" if gnvs_parsed else "fallback-constant",
        "pnva_base": pnva_base,
        "pnva_len": pnva_len,
        "pnva_source": "aml-name" if (pnvb and pnvl) else "fallback-constant",
        "sanv_base": sanv_base,
        "sanv_len": sanv_len,
        "sanv_source": "aml-name" if (sanb and sanl) else "fallback-constant",
    }
    out(f"GNVS base={gnvs_base:#010x} len={gnvs_len:#06x} "
        f"({result['addresses']['gnvs_source']})")
    out(f"PNVA base={pnva_base:#010x} len={pnva_len:#06x} "
        f"({result['addresses']['pnva_source']})")
    out(f"SANV base={sanv_base:#010x} len={sanv_len:#06x} "
        f"({result['addresses']['sanv_source']})")

    known = {
        "GNVS": (GNVS_FALLBACK_BASE, GNVS_FALLBACK_LEN),
        "PNVA": (PNVA_FALLBACK_BASE, PNVA_FALLBACK_LEN),
        "SANV": (SANV_FALLBACK_BASE, SANV_FALLBACK_LEN),
    }
    observed = {
        "GNVS": (gnvs_base, gnvs_len),
        "PNVA": (pnva_base, pnva_len),
        "SANV": (sanv_base, sanv_len),
    }
    result["addresses"]["matches_known_constants"] = {
        k: observed[k] == known[k] for k in known
    }
    if not all(result["addresses"]["matches_known_constants"].values()):
        out("WARNING: parsed bases differ from the known BIOS 8.60 constants;")
        out("         using the parsed values.  Re-check the DSDT hash.")
    else:
        out("Bases match the known BIOS 8.60 constants.")

    # ---- 2. /proc/iomem checks ------------------------------------------
    ranges = parse_iomem()
    nvs_ranges = [(s, e, n) for s, e, n in ranges if is_nvs_name(n)]
    result["iomem"]["nvs_ranges"] = [
        {"start": s, "end": e, "name": n} for s, e, n in nvs_ranges
    ]
    out("\nACPI NVS ranges:")
    for s, e, n in nvs_ranges:
        out(f"  {s:#010x}-{e:#010x}  {n}")

    ok, why = check_nvs(gnvs_base, gnvs_len, ranges)
    result["iomem"]["checks"]["gnvs"] = {"ok": ok, "why": why}
    out(f"GNVS: {'OK' if ok else 'FAIL'} - {why}")
    if not ok:
        err("GNVS address is not inside ACPI NVS; refusing to read it.")

    ok_pnva, why_pnva = check_nvs(pnva_base, pnva_len, ranges)
    result["iomem"]["checks"]["pnva"] = {"ok": ok_pnva, "why": why_pnva}
    out(f"PNVA: {'OK' if ok_pnva else 'FAIL'} - {why_pnva}")
    ok_sanv, why_sanv = check_nvs(sanv_base, sanv_len, ranges)
    result["iomem"]["checks"]["sanv"] = {"ok": ok_sanv, "why": why_sanv}
    out(f"SANV: {'OK' if ok_sanv else 'FAIL'} - {why_sanv}")
    result["iomem"]["nvs_ok"] = bool(ok and ok_pnva and ok_sanv)

    if not (ok and ok_pnva and ok_sanv):
        result["conclusion"] = "refused:address-not-nvs"
        write_outputs(args.outdir, result, lines)
        return 2

    if args.plan_only:
        out("\n--plan-only: checks complete; /dev/mem not opened.")
        result["conclusion"] = "plan-only"
        write_outputs(args.outdir, result, lines)
        return 0

    # ---- 3. Read GNVS window and PNVA -----------------------------------
    reader = PhysReader(enabled=True)
    if reader.fd is None:
        err(f"cannot open /dev/mem O_RDONLY: {reader.error}")
        out("Remediation: boot with iomem=relaxed and run as root.")
        result["conclusion"] = "refused:no-devmem"
        write_outputs(args.outdir, result, lines)
        return 2

    try:
        window = reader.read(gnvs_base + GNVS_WINDOW_START,
                             GNVS_WINDOW_END - GNVS_WINDOW_START)
        result["gnvs"]["window"] = {
            "start": gnvs_base + GNVS_WINDOW_START,
            "len": len(window),
            "hex": window.hex(),
        }
        out("\nGNVS window %#x..%#x:" %
            (gnvs_base + GNVS_WINDOW_START, gnvs_base + GNVS_WINDOW_END))
        for i in range(0, len(window), 16):
            chunk = window[i:i + 16]
            hexpart = " ".join(f"{b:02x}" for b in chunk)
            asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            out(f"  {GNVS_WINDOW_START + i:04x}: {hexpart:<47}  {asc}")
    except Exception as exc:
        err(f"GNVS window read failed: {exc}")
        window = None

    # PNVA: PCHS at 0x00, LPCB at 0x9C, GEI at 0xA0..0xA2, GED at 0xA3..0xA5
    pnva_ok = False
    pchs = lpcb = None
    gei = ged = None
    try:
        pnva = reader.read(pnva_base, 0xA8)
        pchs = u16(pnva, 0x00)
        lpcb = u32(pnva, 0x9C)
        gei = [pnva[0xA0], pnva[0xA1], pnva[0xA2]]
        ged = [pnva[0xA3], pnva[0xA4], pnva[0xA5]]
        pnva_ok = True
        result["addresses"].update({
            "pchs": pchs, "lpcb": lpcb, "gei": gei, "ged": ged,
        })
        out(f"\nPNVA: PCHS={pchs} LPCB={lpcb:#010x} "
            f"GEI={gei} GED={ged}")
    except Exception as exc:
        err(f"PNVA read failed: {exc}")
        out("\nPNVA read failed; optional pad read will be skipped.")

    # SANV cross-check: CPRT must stay 0 for the AL6F/P*L6 path to be skipped.
    try:
        sanv = reader.read(sanv_base, 0x1BC)
        cprt = sanv[0x18C]
        hgmd = sanv[0x88]
        result["addresses"]["sanv_cprt"] = cprt
        result["addresses"]["sanv_hgmd"] = hgmd
        out(f"SANV: CPRT={cprt} HGMD={hgmd} "
            f"(CPRT=0 means _L6F skips P*L6)")
    except Exception as exc:
        err(f"SANV read failed: {exc}")

    # ---- 4. Decode the five descriptors + presence flags ----------------
    if window is not None:
        decoded = {}
        for name, (off, width) in GNVS_FIELDS.items():
            rel = off - GNVS_WINDOW_START
            val = field_value(window, rel, width)
            entry = {"offset": off, "width": width, "value": val}
            if width == 4:
                entry["desc"] = decode_desc(val, package_ok=(pchs == 2))
                entry["is_target"] = decode_target(entry["desc"])
                if name in CONSUMERS:
                    entry["consumer"] = CONSUMERS[name]
            decoded[name] = entry
        result["decode"] = decoded

        out("\nGNVS field decode:")
        for name in ("GFPS", "GFPI", "WBBR", "GBTK", "GBTI", "GPDI", "GPLI"):
            e = decoded[name]
            d = e["desc"]
            if not d.get("set"):
                out(f"  {name} @0x{e['offset']:03X} = {e['value']:#010x}  "
                    f"<unset>")
                continue
            extra = ""
            if d.get("valid"):
                extra = (f"group={d['group']} pin={d['pin']} "
                         f"{d.get('group_name', '?')}_{d['pin']} "
                         f"acpi_gpio={d.get('acpi_gpio', 'n/a')} "
                         f"linux_pin={d.get('linux_pin', 'n/a')}")
            out(f"  {name} @0x{e['offset']:03X} = {e['value']:#010x}  "
                f"tag={d.get('tag', 0):#04x} {extra}"
                f"{'  <== GPP_E_4' if e['is_target'] else ''}")

        out("\nPresence/policy flags:")
        for name in ("SDS0", "SDS1", "SDS2", "SDS3", "SDS7", "SDS8",
                     "SDS9", "TPDT", "TPDM", "TPLT", "TPLM", "FPTT",
                     "FPTM", "SDM9"):
            e = decoded[name]
            out(f"  {name} @0x{e['offset']:03X} = {e['value']:#04x}")

        hits = [n for n in ("GFPS", "GFPI", "WBBR", "GBTK", "GBTI",
                            "GPDI", "GPLI")
                if decoded[n]["is_target"]]
        if hits:
            result["conclusion"] = "target-used-by:" + ",".join(hits)
            out(f"\nRESULT: GPP_E_4 is used by {', '.join(hits)}.")
        else:
            result["conclusion"] = "target-not-in-gnvs-pins"
            out("\nRESULT: none of GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI "
                "is GPP_E_4.")

    # ---- 5. Whole-GNVS scan (masked 24-bit compare) ---------------------
    whole = None
    if window is not None:
        try:
            whole = reader.read(gnvs_base, gnvs_len)
            result["gnvs"]["whole_len"] = len(whole)
            result["gnvs"]["osys"] = u16(whole, 0)
            out(f"\nGNVS OSYS = {result['gnvs']['osys']:#06x} "
                f"(TPD0 uses GpioInt if >= 0x07DC and TPDM==0)")
        except Exception as exc:
            err(f"GNVS whole-region read failed: {exc}")

    if whole is not None and not args.skip_scan:
        try:
            hits = []
            for off in range(0, len(whole) - 3):
                v = u32(whole, off)
                if (v & 0x00FFFFFF) == TARGET_MASKED:
                    hits.append({"offset": off, "value": v})
            result["target_scan"] = hits
            out(f"\nGNVS whole-region scan for (value & 0x00FFFFFF) == "
                f"{TARGET_MASKED:#08x}: {len(hits)} hit(s)")
            for h in hits[:32]:
                known = next((n for n, (o, w) in GNVS_FIELDS.items()
                              if o == h["offset"] and w == 4), "?")
                out(f"  off=0x{h['offset']:03X} value={h['value']:#010x} "
                    f"field={known}")
        except Exception as exc:
            err(f"GNVS whole-region scan failed: {exc}")

    # ---- 5b. PINR() 8-bit pin/group pairs (C0..C5, F0..F5) --------------
    if whole is not None:
        try:
            pairs = []
            # C<i>P<j> at 0x499 + i*0x28 + j; C<i>G<j> at +4.
            for i in range(6):
                base = 0x499 + i * 0x28
                for j in range(4):
                    pin = whole[base + j]
                    grp = whole[base + 4 + j]
                    pairs.append({
                        "name": f"C{i}P{j}/C{i}G{j}",
                        "pin": pin, "group": grp,
                        "is_target": (pin == TARGET_PIN and
                                      grp == TARGET_GROUP),
                    })
            # F<i>GP at 0x78B + i*0x1B; F<i>GG is 16-bit at +1.
            for i in range(6):
                base = 0x78B + i * 0x1B
                pin = whole[base]
                grp = u16(whole, base + 1)
                pairs.append({
                    "name": f"F{i}GP/F{i}GG",
                    "pin": pin, "group": grp,
                    "is_target": (pin == TARGET_PIN and
                                  grp == TARGET_GROUP),
                })
            result["pinr_pairs"] = pairs
            ph = [p for p in pairs if p["is_target"]]
            out(f"\nPINR() group/pin pairs checked: {len(pairs)}; "
                f"matches g14/pin4: {len(ph)}")
            for p in ph:
                out(f"  {p['name']} pin={p['pin']} group={p['group']}")
        except Exception as exc:
            err(f"PINR pair scan failed: {exc}")

    # ---- 6. Optional exact GPP_E_4 pad window ---------------------------
    if not args.read_pad:
        out("\nPad read skipped (optional; use --read-pad to enable).")
    elif pnva_ok and pchs == 2:
        if lpcb is None or lpcb != 0xFD000000:
            out(f"\nPad read skipped: LPCB {lpcb!r} != expected 0xFD000000.")
        elif not (0xE0000000 <= lpcb <= 0xFFFFFFFF) or (lpcb & 0xFFF):
            out(f"\nPad read skipped: implausible LPCB {lpcb:#010x}.")
        elif TARGET_PIN >= GPCL[TARGET_GROUP][1]:
            out("\nPad read skipped: target pin outside GPCL pad count.")
        else:
            try:
                padcfg0_addr = lpcb + 0x6A0000 + 0x0A70 + TARGET_PIN * 0x10
                padcfg1_addr = padcfg0_addr + 4
                gpe_sts_addr = lpcb + 0x6A0000 + 0x014C
                gpe_en_addr = gpe_sts_addr + 0x20
                # SHPO/GHPO use GADR(group,3) = HOSTSW_OWN (bit per pad):
                # 1 = host/OS owns the pad, 0 = ACPI/firmware owns it.
                hostsw_addr = lpcb + 0x6A0000 + 0xBC
                # GGPO uses GADR(group,4) = PAD_OWN (2 bits per pad in this
                # DSDT; modern Linux uses 4 bits per pad).  Read raw only.
                padown_addr = lpcb + 0x6A0000 + 0x40

                checks = {}
                for label, addr in (
                    ("padcfg0", padcfg0_addr), ("padcfg1", padcfg1_addr),
                    ("gpe_sts", gpe_sts_addr), ("gpe_en", gpe_en_addr),
                    ("hostsw_own", hostsw_addr),
                    ("pad_own", padown_addr),
                ):
                    ok_m, why_m = check_mmio(addr, 4, ranges)
                    checks[label] = {"addr": addr, "ok": ok_m, "why": why_m}
                result["iomem"]["checks"]["gpp_e_4"] = checks

                if all(c["ok"] for c in checks.values()):
                    cfg0 = reader.u32(padcfg0_addr)
                    cfg1 = reader.u32(padcfg1_addr)
                    sts = reader.u32(gpe_sts_addr)
                    en = reader.u32(gpe_en_addr)
                    hostsw = reader.u32(hostsw_addr)
                    padown = reader.u32(padown_addr)
                    plausible = not all(x == 0xFFFFFFFF
                                        for x in (cfg0, cfg1, sts, en,
                                                  hostsw, padown))
                    result["padcfg"] = {
                        "group": TARGET_GROUP, "pin": TARGET_PIN,
                        "addr_padcfg0": padcfg0_addr,
                        "addr_padcfg1": padcfg1_addr,
                        "addr_gpe_sts": gpe_sts_addr,
                        "addr_gpe_en": gpe_en_addr,
                        "addr_hostsw_own": hostsw_addr,
                        "addr_pad_own": padown_addr,
                        "padcfg0": decode_padcfg0(cfg0),
                        "padcfg1": decode_padcfg1(cfg1),
                        "gpe_sts": sts,
                        "gpe_sts_bit": (sts >> TARGET_PIN) & 1,
                        "gpe_en": en,
                        "gpe_en_bit": (en >> TARGET_PIN) & 1,
                        "hostsw_own": hostsw,
                        "hostsw_own_bit": (hostsw >> TARGET_PIN) & 1,
                        "pad_own": padown,
                        # DSDT GGPO reads 2 bits at (pin & 7) * 4.
                        "pad_own_2bit": (padown >> ((TARGET_PIN & 7) * 4)) & 0x3,
                        # Modern PADOWN_BITS=4 uses the same shift, 4 bits.
                        "pad_own_4bit": (padown >> ((TARGET_PIN & 7) * 4)) & 0xF,
                        "plausible": plausible,
                    }
                    out("\nGPP_E_4 pad window (derived, read-only):")
                    out(f"  PADCFG0 @{padcfg0_addr:#010x} = {cfg0:#010x}")
                    out(f"  PADCFG1 @{padcfg1_addr:#010x} = {cfg1:#010x}")
                    out(f"  GPE STS @{gpe_sts_addr:#010x} = {sts:#010x} "
                        f"bit4={result['padcfg']['gpe_sts_bit']}")
                    out(f"  GPE EN  @{gpe_en_addr:#010x} = {en:#010x} "
                        f"bit4={result['padcfg']['gpe_en_bit']}")
                    out(f"  HOSTSW_OWN @{hostsw_addr:#010x} = {hostsw:#010x} "
                        f"bit4={result['padcfg']['hostsw_own_bit']} "
                        f"(1=host/OS owns)")
                    out(f"  PAD_OWN @{padown_addr:#010x} = {padown:#010x} "
                        f"2bit={result['padcfg']['pad_own_2bit']} "
                        f"4bit={result['padcfg']['pad_own_4bit']:#x}")
                    d0 = result["padcfg"]["padcfg0"]
                    out(f"  PMODE={d0['pmode']} RXEVCFG={d0['rxevcfg_name']} "
                        f"RXINV={d0['rxinv']} RXDIS={d0['gpiorxdis']} "
                        f"TXDIS={d0['gpiotxdis']} RX={d0['gpiorxstate']} "
                        f"TX={d0['gpiotxstate']} SCI={d0['gpioutsci']}")
                    if not plausible:
                        out("  WARNING: all-ones read; strict /dev/mem or "
                            "wrong address.  Treat as unavailable.")
                else:
                    out("\nPad read skipped: one or more addresses failed "
                        "the /proc/iomem check.")
            except Exception as exc:
                err(f"pad window read failed: {exc}")
    else:
        out("\nPad read skipped: PCHS != 2 or PNVA unavailable.")

    # ---- 7. Read-only ACPI device inventory -----------------------------
    if not args.skip_sysfs:
        sysfs = {}
        base = "/sys/bus/acpi/devices"
        try:
            for entry in sorted(os.listdir(base)):
                p = os.path.join(base, entry)
                try:
                    with open(os.path.join(p, "status")) as f:
                        status = f.read().strip()
                except OSError:
                    continue
                if status != "15":
                    continue
                try:
                    with open(os.path.join(p, "hid")) as f:
                        hid = f.read().strip()
                except OSError:
                    hid = ""
                try:
                    with open(os.path.join(p, "path")) as f:
                        path = f.read().strip()
                except OSError:
                    path = ""
                wanted = any(x in path for x in
                             ("TPD0", "TPL1", "BTH0", "FPNT"))
                if wanted or hid in ("TOSB1000", "PNP0C50", "INT33E1",
                                     "INT34C5", "INT34C6", "INTC1058"):
                    sysfs[entry] = {"hid": hid, "status": status,
                                    "path": path}
            result["sysfs"] = sysfs
            out(f"\nACPI devices with status 15 (relevant): {len(sysfs)}")
            for k, v in sysfs.items():
                out(f"  {k}: {v['hid']} {v['path']}")
        except OSError as exc:
            out(f"\nACPI sysfs inventory skipped: {exc}")

    reader.close()
    write_outputs(args.outdir, result, lines)

    if result["conclusion"].startswith("refused"):
        return 2
    if args.read_pad and result["padcfg"] is None:
        return 3
    return 0


def write_outputs(outdir, result, lines):
    try:
        os.makedirs(outdir, exist_ok=True)
        txt = os.path.join(outdir, "e3b.txt")
        js = os.path.join(outdir, "e3b.json")
        result["safety"]["files_written"] = [txt, js]
        with open(txt, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        with open(js, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, sort_keys=False)
            f.write("\n")
        print(f"\nwrote {txt}")
        print(f"wrote {js}")
    except OSError as exc:
        print(f"ERROR: cannot write outputs: {exc}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
