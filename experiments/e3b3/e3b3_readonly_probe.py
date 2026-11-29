#!/usr/bin/env python3
"""
E3b-3 -- consolidated read-only probe for Dynabook G83/HR GPP_E_4 / GPE 0x6F.

STATUS: UNAUDITED DESIGN ARTIFACT.
Do not run on hardware until an independent audit (F v3) has reviewed every
read path and confirmed this file's SHA256.  This script is the design draft for
the single consolidated read-only Linux boot described in
phase4/E-linux-plan-v2.md.

Purpose (one boot, read-only)
-----------------------------
1. fingerprint enumeration / driver binding (USB / I2C / SPI / HID / ACPI)
2. GPIO 324 (Linux pin 230) runtime consumer
3. time correlation of GPP_E_4 RX/STS/GEN with the gpe6F counter
4. E16 (GPP_E_16) status
5. direct PCH GPE0 0x6F STS/EN read feasibility via /dev/port
6. method comparison for the historical manual /dev/mem 0xFFFFFFFF read
7. local vs published G83/HS register/BIOS comparison

Safety
------
- /dev/mem opened O_RDONLY; mmap PROT_READ; pread only.
- /dev/port opened O_RDONLY; pread only.
- No pwrite/os.write/ioctl/setpci/devmem-write/outb; no sysfs write; no EFI/ACPI change.
- No S3, no modprobe, no driver bind/unbind, no i2cdetect, no gpioset.
- The only writes are result files under --outdir.
- --plan-only returns before /dev/mem or /dev/port is opened.
- Fail closed on DSDT mismatch, missing iomem=relaxed, or missing INT34C5/6 coverage.

Address provenance
------------------
All MMIO/I/O addresses below are the phase-3 verified values:
  PADCFG0/1 0xFD6A0AB0/AB4, GPE STS/EN 0xFD6A014C/016C, HOSTSW 0xFD6A00BC,
  PAD_OWN 0xFD6A0040, REVID 0xFD6A0000, PADBAR 0xFD6A000C,
  MISCCFG 0xFD6A0010, PADCFGLOCK 0xFD6A0098/009C, GPI_IS/IE 0xFD6A010C/012C,
  PCH GPE0 0x6F 0x186D/0x187D.
No new register addresses are introduced.
"""

import argparse
import glob
import hashlib
import json
import math
import mmap
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import time
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Verified constants (phase 3; do not invent new addresses)
# ---------------------------------------------------------------------------

EXPECTED_DSDT = "b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c"

LPCB = 0xFD000000
COMM = 0x6A0000
GROUP = 14
PIN = 4
PAD_COUNT = 25

PADCFG_BASE = 0x0A70
HOSTSW_BASE = 0x0BC
PADOWN_BASE = 0x040
GPE_STS_BASE = 0x14C
GPE_EN_BASE = 0x16C

TARGET_PADCFG0 = LPCB + COMM + PADCFG_BASE + PIN * 0x10          # 0xFD6A0AB0
TARGET_PADCFG1 = TARGET_PADCFG0 + 4                               # 0xFD6A0AB4
TARGET_STS = LPCB + COMM + GPE_STS_BASE                           # 0xFD6A014C
TARGET_EN = LPCB + COMM + GPE_EN_BASE                             # 0xFD6A016C
TARGET_HOSTSW = LPCB + COMM + HOSTSW_BASE                         # 0xFD6A00BC
TARGET_PADOWN = LPCB + COMM + PADOWN_BASE                         # 0xFD6A0040
NEIGHBOR_E0 = LPCB + COMM + PADCFG_BASE                           # 0xFD6A0A70

REVID = LPCB + COMM + 0x000
PADBAR = LPCB + COMM + 0x00C
MISCCFG = LPCB + COMM + 0x010
PADCFGLOCK = LPCB + COMM + 0x098
PADCFGLOCKTX = LPCB + COMM + 0x09C
GPI_IS = LPCB + COMM + 0x10C
GPI_IE = LPCB + COMM + 0x12C
PADOWN_DWORDS = [LPCB + COMM + 0x040, LPCB + COMM + 0x044,
                 LPCB + COMM + 0x048, LPCB + COMM + 0x04C]

# PCH GPE0 block from FACP GPE0_BLK=0x1860, length 0x20 (byte access).
# 0x6F -> 0x186D bit7 (STS), 0x187D bit7 (EN).  Phase-3 verified.
PCH_GPE0_STS_6F = 0x186D
PCH_GPE0_EN_6F = 0x187D

COUNTERS = {
    "gpe6F": "/sys/firmware/acpi/interrupts/gpe6F",
    "gpe6E": "/sys/firmware/acpi/interrupts/gpe6E",
    "sci": "/sys/firmware/acpi/interrupts/sci",
}

# GNVS fields verified in E3b raw-data / H3.  Offsets are relative to GNVS.
GNVS_FIELDS = {
    "GFPS": 0x465,
    "GFPI": 0x469,
    "WBBR": 0x46D,
    "GBTK": 0x471,
    "GBTI": 0x475,
    "GPDI": 0x479,
    "GPLI": 0x47D,
    "TPLT": 0x406,
    "TPDT": 0x40C,
    "TPDM": 0x40D,
    "FPTT": 0x412,
    "FPTM": 0x413,
}

# SANV fields verified in H3 §3.6.
SANV_BYTE_FIELDS = {
    "HGMD": 0x088,
    "SGGP": 0x08A,
    "P1GP": 0x097,
    "P2GP": 0x0A4,
    "P3GP": 0x0B1,
    "CPRT": 0x18C,
    "HGST": 0x1B6,
}
SANV_DWORD_FIELDS = {
    "P3WK": 0x0BE,
    "P0WK": 0x101,
    "P1WK": 0x105,
    "P2WK": 0x109,
}

FP_VIDS = {
    "06cb": "Synaptics",
    "138a": "Synaptics/Validity",
    "1c7a": "Egis",
    "10a5": "FPC",
    "27c6": "Goodix",
    "04f3": "Elan",
    "08ff": "AuthenTec",
    "147e": "UPEK",
    "0483": "STMicro",
}
# Strong keywords only.  "synaptics" alone is avoided because the touchpad is
# also Synaptics (I2C HID 06CB:CE46) and is not a fingerprint device.
FP_STRONG_KEYWORDS = (
    "fingerprint", "fpc", "egis", "goodix", "validity",
    "authentec", "upek", "vfsi", "wbdi",
)
FP_TOUCHPAD_IDS = {("06cb", "ce46")}

FILES_WRITTEN = []


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def u32(b):
    return struct.unpack("<I", b)[0]


def u16(b):
    return struct.unpack("<H", b)[0]


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def read_text(path, limit=200000):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read(limit)
    except Exception as exc:
        return "<unavailable: %s>" % exc


def read_bytes(path, limit=None):
    try:
        with open(path, "rb") as f:
            return f.read() if limit is None else f.read(limit)
    except Exception:
        return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def ensure_dir(path):
    if path:
        os.makedirs(path, exist_ok=True)


def write_text_file(path, text):
    ensure_dir(os.path.dirname(path))
    with open(path, "w") as f:
        f.write(text)
    FILES_WRITTEN.append(os.path.abspath(path))


def write_binary_file(path, data):
    ensure_dir(os.path.dirname(path))
    with open(path, "wb") as f:
        f.write(data)
    FILES_WRITTEN.append(os.path.abspath(path))


def run(cmd, timeout=10):
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True, errors="replace", timeout=timeout
        )
        return {
            "cmd": cmd,
            "rc": r.returncode,
            "out": r.stdout[-20000:],
            "err": r.stderr[-4000:],
        }
    except Exception as exc:
        return {"cmd": cmd, "error": str(exc)}


def run_bytes(cmd, timeout=10):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return {"cmd": cmd, "rc": r.returncode, "out": r.stdout,
                "err": r.stderr.decode("utf-8", "replace")[-4000:]}
    except Exception as exc:
        return {"cmd": cmd, "error": str(exc)}


TRUSTED_TOOL_PREFIXES = ("/usr/bin/", "/bin/", "/usr/sbin/", "/sbin/")


def which_tool(name):
    """Resolve a tool only from trusted system directories."""
    path = shutil.which(name)
    if not path:
        return None
    real = os.path.realpath(path)
    if not any(real.startswith(prefix) for prefix in TRUSTED_TOOL_PREFIXES):
        return None
    return path


def run_tool(name, args, timeout=10):
    path = which_tool(name)
    if not path:
        return {"cmd": [name] + list(args),
                "error": "tool unavailable or untrusted: %s" % name}
    return run([path] + list(args), timeout=timeout)


def driver_of(devpath):
    p = os.path.join(devpath, "driver")
    try:
        if os.path.islink(p) or os.path.exists(p):
            return os.path.basename(os.path.realpath(p))
    except Exception:
        pass
    return None


def parse_iomem(text):
    ranges = []
    for line in text.splitlines():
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
            return True, "%s [%#x-%#x]" % (n, s, e)
    return False, "no covering INT34C5/INT34C6 range"


def check_nvs(addr, size, ranges):
    matches = covering(addr, size, ranges)
    if not matches:
        return False, "not covered by /proc/iomem"
    if any("System RAM" in n for _, _, n in matches):
        return False, "REFUSE: System RAM overlay"
    for s, e, n in matches:
        if "ACPI Non-volatile Storage" in n:
            return True, "%s [%#x-%#x]" % (n, s, e)
    return False, "not ACPI Non-volatile Storage"


def find_name_dword(blob, name):
    """Find AML Name(name, DWord) and return the DWord value."""
    if not blob:
        return None
    pat = b"\x08" + name + b"\x0c"
    i = blob.find(pat)
    if i < 0 or i + len(pat) + 4 > len(blob):
        return None
    return u32(blob[i + len(pat):i + len(pat) + 4])


def find_region_base(blob, name):
    """Find OperationRegion(name, SystemMemory, DWord, ...) base."""
    if not blob:
        return None
    pat = b"\x5b\x80" + name + b"\x00\x0c"
    i = blob.find(pat)
    if i < 0 or i + len(pat) + 4 > len(blob):
        return None
    return u32(blob[i + len(pat):i + len(pat) + 4])


def scan_pattern(data, pat):
    hits = []
    start = 0
    while True:
        i = data.find(pat, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
    return hits


# ---------------------------------------------------------------------------
# Physical readers (read-only)
# ---------------------------------------------------------------------------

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
            raise OSError("pread %#x returned %d bytes" % (addr, len(data)))
        return u32(data)

    def u32(self, addr):
        try:
            return self.u32_mmap(addr)
        except Exception:
            return self.u32_pread(addr)

    def read_bytes(self, addr, size):
        try:
            return self.read_mmap(addr, size)
        except Exception:
            data = os.pread(self.fd, size, addr)
            if len(data) != size:
                raise OSError("pread %#x returned %d/%d bytes" % (addr, len(data), size))
            return data


class PchReader:
    """/dev/port reader; O_RDONLY + pread only."""

    def __init__(self, path="/dev/port"):
        self.path = path
        self.fd = os.open(path, os.O_RDONLY)

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except Exception:
                pass
            self.fd = None

    def read(self, port, size=1):
        data = os.pread(self.fd, size, port)
        if len(data) != size:
            raise OSError("pread port %#x returned %d/%d bytes" % (port, len(data), size))
        return data


# ---------------------------------------------------------------------------
# Decoders
# ---------------------------------------------------------------------------

def decode_padcfg0(v):
    rxevcfg = (v >> 25) & 0x3
    return {
        "raw": v,
        "tx_state": v & 1,
        "rx_state": (v >> 1) & 1,
        "tx_disable": (v >> 8) & 1,
        "rx_disable": (v >> 9) & 1,
        "pmode": (v >> 10) & 0x7,
        "route_ioapic": (v >> 20) & 1,
        "route_sci": (v >> 19) & 1,
        "route_smi": (v >> 18) & 1,
        "route_nmi": (v >> 17) & 1,
        "rxevcfg": rxevcfg,
        "rxevcfg_name": {0: "level", 1: "edge", 2: "disabled", 3: "edge-both"}.get(
            rxevcfg, "?"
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
        "term": (v >> 10) & 0xF,
        "iosstate": (v >> 14) & 0xF,
    }


def classify_e16(row):
    if not row or "padcfg0" not in row:
        return "unknown"
    p0 = row["padcfg0"]
    if p0.get("pmode", 0) != 0:
        return "native-function"
    if p0.get("tx_disable", 0) == 0:
        return "output"
    if p0.get("route_sci", 0) == 1:
        return "gpio-input-sci"
    return "gpio-input-no-sci"


# ---------------------------------------------------------------------------
# Captures
# ---------------------------------------------------------------------------

def capture_identity():
    info = {}
    info["uname"] = dict(platform.uname()._asdict())
    info["proc_version"] = read_text("/proc/version", 4096).strip()
    info["cmdline"] = read_text("/proc/cmdline", 4096).strip()
    info["boot_id"] = read_text("/proc/sys/kernel/random/boot_id", 256).strip()
    info["uptime"] = read_text("/proc/uptime", 256).strip()
    dmi = {}
    for name in (
        "sys_vendor", "product_name", "product_version", "product_sku",
        "board_vendor", "board_name", "board_version",
        "bios_vendor", "bios_version", "bios_date", "chassis_type",
    ):
        dmi[name] = read_text("/sys/class/dmi/id/" + name, 512).strip()
    info["dmi"] = dmi
    if which_tool("dmidecode"):
        t0 = run_tool("dmidecode", ["-t", "0"], timeout=10)
        info["dmidecode_t0"] = t0
        text = t0.get("out", "") + "\n" + t0.get("err", "")
        m = re.search(r"EC Firmware Revision:\s*(\S+)", text)
        info["ec_firmware_revision"] = m.group(1) if m else None
    else:
        info["dmidecode_t0"] = "unavailable"
        info["ec_firmware_revision"] = None
    info["lsblk"] = run_tool("lsblk", ["-o", "NAME,SIZE,TYPE,MOUNTPOINT"], timeout=10)
    return info


def capture_tools():
    names = [
        "devmem", "busybox", "dd", "gpioinfo", "lsusb", "lspci",
        "dmidecode", "dmesg", "timeout", "findmnt", "lsblk",
    ]
    out = {}
    for n in names:
        p = which_tool(n)
        out[n] = {
            "path": p,
            "realpath": os.path.realpath(p) if p else None,
        }
    return out


def capture_acpi(outdir):
    src = "/sys/firmware/acpi/tables"
    dst = os.path.join(outdir, "acpi")
    ensure_dir(dst)
    files = []
    patterns = {
        "le_090e0004": bytes.fromhex("04000e09"),
        "le_000e0004": bytes.fromhex("04000e00"),
        "dword_090e0004": bytes.fromhex("0c04000e09"),
        "dword_000e0004": bytes.fromhex("0c04000e00"),
        "aei": b"_AEI",
        "l6f": b"_L6F",
        "e6f": b"_E6F",
    }
    if not os.path.isdir(src):
        return {"available": False, "files": [], "dynamic_present": False}
    for root, _dirs, names in os.walk(src):
        for name in sorted(names):
            p = os.path.join(root, name)
            if not os.path.isfile(p):
                continue
            data = read_bytes(p)
            if data is None:
                continue
            rel = os.path.relpath(p, src)
            outname = rel.replace(os.sep, "_").replace("/", "_")
            outpath = os.path.join(dst, outname)
            write_binary_file(outpath, data)
            counts = {k: data.count(v) for k, v in patterns.items()}
            files.append({
                "name": rel,
                "size": len(data),
                "sha256": sha256_bytes(data),
                "patterns": counts,
                "contains_e4": any(
                    counts[k] for k in
                    ("le_090e0004", "le_000e0004",
                     "dword_090e0004", "dword_000e0004")
                ),
                "contains_aei": counts["aei"] > 0,
            })
    sums = "\n".join("%s  %s" % (f["sha256"], f["name"]) for f in files) + "\n"
    write_text_file(os.path.join(dst, "acpi-tables.sha256"), sums)
    return {
        "available": True,
        "files": files,
        "dynamic_present": os.path.isdir(os.path.join(src, "dynamic")),
        "pattern_counts": {
            k: sum(f["patterns"].get(k, 0) for f in files) for k in patterns
        },
    }


def capture_fingerprint(outdir):
    capdir = os.path.join(outdir, "capture")
    ensure_dir(capdir)
    info = {}

    info["lsusb"] = run_tool("lsusb", [], timeout=10)
    info["lsusb_tree"] = run_tool("lsusb", ["-t"], timeout=10)
    info["lspci"] = run_tool("lspci", ["-nn"], timeout=10)

    usb = []
    for dev in sorted(glob.glob("/sys/bus/usb/devices/*")):
        if not os.path.exists(os.path.join(dev, "idVendor")):
            continue
        d = {
            "path": dev,
            "idVendor": read_text(os.path.join(dev, "idVendor"), 32).strip(),
            "idProduct": read_text(os.path.join(dev, "idProduct"), 32).strip(),
            "manufacturer": read_text(os.path.join(dev, "manufacturer"), 512).strip(),
            "product": read_text(os.path.join(dev, "product"), 512).strip(),
            "bDeviceClass": read_text(os.path.join(dev, "bDeviceClass"), 32).strip(),
            "bDeviceSubClass": read_text(os.path.join(dev, "bDeviceSubClass"), 32).strip(),
            "bDeviceProtocol": read_text(os.path.join(dev, "bDeviceProtocol"), 32).strip(),
            "bNumInterfaces": read_text(os.path.join(dev, "bNumInterfaces"), 32).strip(),
            "speed": read_text(os.path.join(dev, "speed"), 32).strip(),
            "version": read_text(os.path.join(dev, "version"), 32).strip(),
            "busnum": read_text(os.path.join(dev, "busnum"), 32).strip(),
            "devnum": read_text(os.path.join(dev, "devnum"), 32).strip(),
            "modalias": read_text(os.path.join(dev, "modalias"), 512).strip(),
            "driver": driver_of(dev),
        }
        usb.append(d)
    info["usb_devices"] = usb

    interfaces = []
    for dev in sorted(glob.glob("/sys/bus/usb/devices/*:*")):
        interfaces.append({
            "path": dev,
            "bInterfaceClass": read_text(os.path.join(dev, "bInterfaceClass"), 32).strip(),
            "bInterfaceSubClass": read_text(os.path.join(dev, "bInterfaceSubClass"), 32).strip(),
            "bInterfaceProtocol": read_text(os.path.join(dev, "bInterfaceProtocol"), 32).strip(),
            "modalias": read_text(os.path.join(dev, "modalias"), 512).strip(),
            "driver": driver_of(dev),
        })
    info["usb_interfaces"] = interfaces

    i2c = []
    for dev in sorted(glob.glob("/sys/bus/i2c/devices/*")):
        i2c.append({
            "path": dev,
            "name": read_text(os.path.join(dev, "name"), 512).strip(),
            "modalias": read_text(os.path.join(dev, "modalias"), 512).strip(),
            "driver": driver_of(dev),
        })
    info["i2c_devices"] = i2c

    spi = []
    for dev in sorted(glob.glob("/sys/bus/spi/devices/*")):
        spi.append({
            "path": dev,
            "modalias": read_text(os.path.join(dev, "modalias"), 512).strip(),
            "driver": driver_of(dev),
        })
    info["spi_devices"] = spi

    hid = []
    for dev in sorted(glob.glob("/sys/bus/hid/devices/*")):
        hid.append({
            "path": dev,
            "modalias": read_text(os.path.join(dev, "modalias"), 512).strip(),
            "uevent": read_text(os.path.join(dev, "uevent"), 1024).strip(),
            "driver": driver_of(dev),
        })
    info["hid_devices"] = hid

    acpi = []
    interesting_hids = (
        "FPNT", "TOSB1000", "ATML", "SPFD", "INT34C5", "INT34C6",
        "PNP0C50", "USBC000", "TOS6208", "VALZ",
    )
    for dev in sorted(glob.glob("/sys/bus/acpi/devices/*")):
        hid_val = read_text(os.path.join(dev, "hid"), 128).strip()
        path_val = read_text(os.path.join(dev, "path"), 512).strip()
        acpi.append({
            "path": dev,
            "hid": hid_val,
            "status": read_text(os.path.join(dev, "status"), 32).strip(),
            "acpi_path": path_val,
            "modalias": read_text(os.path.join(dev, "modalias"), 512).strip(),
            "driver": driver_of(dev),
            "interesting": any(k in (hid_val + " " + path_val) for k in interesting_hids),
        })
    info["acpi_devices"] = acpi

    platform_devs = []
    for dev in sorted(glob.glob("/sys/bus/platform/devices/*")):
        name = os.path.basename(dev)
        if any(k in name for k in ("INT34C", "PNP0C50", "PNP0C0A", "PNP0C0C", "PNP0C0D", "PNP0C0E")):
            platform_devs.append({
                "path": dev,
                "name": name,
                "driver": driver_of(dev),
            })
    info["platform_devices"] = platform_devs

    modules = []
    for line in read_text("/proc/modules", 200000).splitlines():
        name = line.split(" ", 1)[0] if line else ""
        low = name.lower()
        if any(k in low for k in ("fpc", "synaptics", "egis", "goodix", "elan",
                                  "hid", "i2c", "spi", "gpio", "pinctrl")):
            modules.append(name)
    info["modules_filtered"] = sorted(set(modules))

    dmesg = run_tool("dmesg", [], timeout=10)
    text = dmesg.get("out", "")
    info["dmesg_filtered"] = "\n".join(
        l for l in text.splitlines()
        if any(k in l.lower() for k in (
            "fingerprint", "fpc", "synaptics", "egis", "goodix", "validity",
            "authentec", "upek", "vfsi", "wbdi", "int34c", "i2c", "spi", "hid",
        ))
    )[-20000:]

    usb_candidates = [
        d for d in usb
        if (d["idVendor"].lower(), d["idProduct"].lower()) not in FP_TOUCHPAD_IDS
        and (
            d["idVendor"].lower() in FP_VIDS
            or any(k in (d["manufacturer"] + " " + d["product"]).lower()
                   for k in FP_STRONG_KEYWORDS)
        )
    ]
    i2c_candidates = [
        d for d in i2c
        if any(k in (d["name"] + " " + d["modalias"]).lower()
               for k in FP_STRONG_KEYWORDS)
    ]
    spi_candidates = [
        d for d in spi
        if any(k in d["modalias"].lower() for k in FP_STRONG_KEYWORDS)
    ]
    hid_candidates = [
        d for d in hid
        if (
            any(k in (d["modalias"] + " " + d["uevent"]).lower()
                for k in FP_STRONG_KEYWORDS)
            or (
                any(v in (d["modalias"] + " " + d["uevent"]).lower()
                    for v in FP_VIDS)
                and "ce46" not in (d["modalias"] + " " + d["uevent"]).lower()
            )
        )
    ]
    acpi_candidates = [
        d for d in acpi
        if d["interesting"] and any(k in (d["hid"] + " " + d["acpi_path"]) for k in interesting_hids)
    ]

    info["candidates"] = {
        "usb": usb_candidates,
        "i2c": i2c_candidates,
        "spi": spi_candidates,
        "hid": hid_candidates,
        "acpi": acpi_candidates,
    }

    for d in usb_candidates:
        vid = d["idVendor"].lower()
        pid = d["idProduct"].lower()
        if vid and pid:
            r = run_tool("lsusb", ["-v", "-d", "%s:%s" % (vid, pid)], timeout=20)
            info["lsusb_v_%s_%s" % (vid, pid)] = r
            if r.get("out"):
                write_text_file(
                    os.path.join(capdir, "usb-%s_%s.txt" % (vid, pid)),
                    r["out"],
                )

    fpnt = [d for d in acpi if "FPNT" in (d["hid"] + " " + d["acpi_path"])]
    spfd = [d for d in acpi if "SPFD" in (d["hid"] + " " + d["acpi_path"])]
    info["summary"] = {
        "usb_candidate_present": bool(usb_candidates),
        "usb_candidate_bound": any(d.get("driver") for d in usb_candidates),
        "i2c_candidate_present": bool(i2c_candidates),
        "i2c_candidate_bound": any(d.get("driver") for d in i2c_candidates),
        "spi_candidate_present": bool(spi_candidates),
        "spi_candidate_bound": any(d.get("driver") for d in spi_candidates),
        "hid_candidate_present": bool(hid_candidates),
        "hid_candidate_bound": any(d.get("driver") for d in hid_candidates),
        "acpi_fpnt": fpnt,
        "acpi_spfd": spfd,
        "any_candidate": bool(
            usb_candidates or i2c_candidates or spi_candidates or hid_candidates
        ),
    }
    return info


def capture_gpio(outdir):
    capdir = os.path.join(outdir, "capture")
    ensure_dir(capdir)
    info = {"pinctrl_present": False, "consumer_flags": {}}
    bases = sorted(
        glob.glob("/sys/kernel/debug/pinctrl/*INT34C5*") +
        glob.glob("/sys/kernel/debug/pinctrl/*INT34C6*")
    )
    info["pinctrl_bases"] = bases
    pinmux_text = ""
    pinconf_text = ""
    for base in bases:
        info["pinctrl_present"] = True
        name = os.path.basename(base)
        for fname in ("pins", "pinmux-pins", "pinconf-pins", "gpio-ranges"):
            p = os.path.join(base, fname)
            txt = read_text(p, 200000)
            if not txt.startswith("<unavailable"):
                write_text_file(os.path.join(capdir, "pinctrl-%s-%s.txt" % (name, fname)), txt)
            if fname == "pinmux-pins":
                pinmux_text += "\n" + txt
            if fname == "pinconf-pins":
                pinconf_text += "\n" + txt

    debug_gpio = read_text("/sys/kernel/debug/gpio", 200000)
    if not debug_gpio.startswith("<unavailable"):
        write_text_file(os.path.join(capdir, "debug-gpio.txt"), debug_gpio)

    gpioinfo = run_tool("gpioinfo", [], timeout=10)
    if gpioinfo.get("out"):
        write_text_file(os.path.join(capdir, "gpioinfo.txt"), gpioinfo["out"])

    interrupts = "\n".join(
        l for l in read_text("/proc/interrupts").splitlines()
        if "INT34C" in l or "gpio" in l.lower()
    )
    write_text_file(os.path.join(capdir, "interrupts-filtered.txt"), interrupts)

    dmesg = run_tool("dmesg", [], timeout=10)
    dmesg_filtered = "\n".join(
        l for l in dmesg.get("out", "").splitlines()
        if any(k in l.lower() for k in (
            "int34c", "gpio", "acpi:event", "cannot be used as irq", "gpe"
        ))
    )[-20000:]
    write_text_file(os.path.join(capdir, "dmesg-filtered.txt"), dmesg_filtered)

    pinmux_line = "\n".join(
        l for l in pinmux_text.splitlines()
        if "pin 230" in l or "SATA_DEVSLP_0" in l
    )
    pinconf_line = "\n".join(
        l for l in pinconf_text.splitlines()
        if "pin 230" in l or "SATA_DEVSLP_0" in l
    )
    gpioinfo_line = "\n".join(
        l for l in gpioinfo.get("out", "").splitlines()
        if "line 324" in l or "gpio-324" in l
    )
    debug_gpio_line = "\n".join(
        l for l in debug_gpio.splitlines()
        if "gpio-324" in l or "SATA_DEVSLP_0" in l
    )

    pinmux_gpio = bool(re.search(r"pin 230 .*GPIO", pinmux_line))
    pinmux_device = bool(re.search(r"pin 230 .*device", pinmux_line))
    gpioinfo_used = bool(re.search(r"line 324:.*\bused\b", gpioinfo_line))
    debug_consumer = bool(re.search(r"gpio-324\s+\([^)]*\)\s+", debug_gpio_line)) and \
        "SATA_DEVSLP_0" not in debug_gpio_line

    info.update({
        "pinmux_line_230": pinmux_line,
        "pinconf_line_230": pinconf_line,
        "gpioinfo_line_324": gpioinfo_line,
        "debug_gpio_line_324": debug_gpio_line,
        "interrupts_filtered": interrupts,
        "dmesg_filtered": dmesg_filtered,
        "gpioinfo_available": bool(gpioinfo.get("out")),
        "consumer_flags": {
            "pinmux_gpio_owner": pinmux_gpio,
            "pinmux_device_owner": pinmux_device,
            "gpioinfo_used": gpioinfo_used,
            "debug_gpio_consumer": debug_consumer,
            "any_consumer": bool(
                pinmux_gpio or pinmux_device or gpioinfo_used or debug_consumer
            ),
        },
    })
    return info


def capture_power():
    info = {}
    base = "/sys/bus/platform/devices/INT34C5:00"
    for name in ("runtime_status", "control", "runtime_usage",
                 "autosuspend_delay_ms", "runtime_active_kids",
                 "runtime_suspended_time"):
        info[name] = read_text(os.path.join(base, "power", name), 256).strip()
    return info


# ---------------------------------------------------------------------------
# MMIO reads
# ---------------------------------------------------------------------------

def check_targets(ranges):
    checks = {}
    targets = {
        "target_padcfg0": TARGET_PADCFG0,
        "target_padcfg1": TARGET_PADCFG1,
        "target_sts": TARGET_STS,
        "target_en": TARGET_EN,
        "target_hostsw": TARGET_HOSTSW,
        "target_padown": TARGET_PADOWN,
    }
    for label, addr in targets.items():
        ok, why = check_mmio(addr, 4, ranges)
        checks[label] = {"addr": addr, "ok": ok, "why": why}
    controls = {
        "revid": REVID,
        "padbar": PADBAR,
        "misccfg": MISCCFG,
        "padcfglock": PADCFGLOCK,
        "padcfglocktx": PADCFGLOCKTX,
        "gpi_is": GPI_IS,
        "gpi_ie": GPI_IE,
        "padown_0x44": PADOWN_DWORDS[1],
        "padown_0x48": PADOWN_DWORDS[2],
    }
    for label, addr in controls.items():
        ok, why = check_mmio(addr, 4, ranges)
        checks[label] = {"addr": addr, "ok": ok, "why": why}
    return checks


def method_compare(reader, ranges, out):
    results = {}
    addresses = {
        "target_padcfg0": TARGET_PADCFG0,
        "neighbor_e0_padcfg0": NEIGHBOR_E0,
        "target_sts": TARGET_STS,
        "target_en": TARGET_EN,
        "padbar": PADBAR,
        "misccfg": MISCCFG,
    }
    devmem = which_tool("devmem")
    busybox = which_tool("busybox")
    base_cmd = None
    if devmem:
        base_cmd = [devmem]
    elif busybox:
        base_cmd = [busybox, "devmem"]

    for label, addr in addresses.items():
        ok, why = check_mmio(addr, 4, ranges)
        entry = {"addr": addr, "check": {"ok": ok, "why": why}, "methods": {}}
        if not ok:
            results[label] = entry
            out("  %-22s @%#010x: SKIP %s" % (label, addr, why))
            continue
        try:
            entry["methods"]["mmap"] = reader.u32_mmap(addr)
        except Exception as exc:
            entry["methods"]["mmap"] = "ERROR: %s" % exc
        try:
            entry["methods"]["pread"] = reader.u32_pread(addr)
        except Exception as exc:
            entry["methods"]["pread"] = "ERROR: %s" % exc
        if base_cmd:
            r = run(base_cmd + [hex(addr), "32"], timeout=5)
            val = None
            m = re.search(r"0x([0-9a-fA-F]+)", (r.get("out", "") + " " + r.get("err", "")))
            if m:
                val = int(m.group(1), 16)
            entry["methods"]["devmem"] = {"rc": r.get("rc"), "value": val,
                                          "out": (r.get("out", "") + r.get("err", "")).strip()[:200]}
        else:
            entry["methods"]["devmem"] = "unavailable"
        dd_path = which_tool("dd")
        if dd_path:
            r = run_bytes(
                [dd_path, "if=/dev/mem", "bs=4", "count=1",
                 "skip=%d" % (addr // 4), "status=none"],
                timeout=5,
            )
            if r.get("out") is not None and len(r["out"]) == 4:
                entry["methods"]["dd"] = u32(r["out"])
            else:
                entry["methods"]["dd"] = "short/error: %s" % (
                    r.get("err", "")[:120] or "no output"
                )
        else:
            entry["methods"]["dd"] = "unavailable"
        results[label] = entry
        out("  %-22s @%#010x: %s" % (label, addr, entry["methods"]))

    # Width / offset controls at the target, all read-only.
    width_results = {}
    if base_cmd:
        for width in (8, 16, 32):
            r = run(base_cmd + [hex(TARGET_PADCFG0), str(width)], timeout=5)
            m = re.search(r"0x([0-9a-fA-F]+)", (r.get("out", "") + " " + r.get("err", "")))
            width_results[str(width)] = {
                "rc": r.get("rc"),
                "value": int(m.group(1), 16) if m else None,
                "out": (r.get("out", "") + r.get("err", "")).strip()[:120],
            }
    results["width_controls_target_padcfg0"] = width_results
    return results


def read_control_regs(reader, ranges, out):
    regs = {
        "REVID": REVID,
        "PADBAR": PADBAR,
        "MISCCFG": MISCCFG,
        "PADCFGLOCK": PADCFGLOCK,
        "PADCFGLOCKTX": PADCFGLOCKTX,
        "GPI_IS": GPI_IS,
        "GPI_IE": GPI_IE,
    }
    raw = {}
    for name, addr in regs.items():
        ok, why = check_mmio(addr, 4, ranges)
        if not ok:
            raw[name] = {"addr": addr, "error": why}
            continue
        try:
            v = reader.u32(addr)
            raw[name] = {"addr": addr, "raw": v}
        except Exception as exc:
            raw[name] = {"addr": addr, "error": str(exc)}

    padown = {}
    for i, addr in enumerate(PADOWN_DWORDS):
        ok, why = check_mmio(addr, 4, ranges)
        if ok:
            try:
                padown["0x%02X" % (0x40 + i * 4)] = reader.u32(addr)
            except Exception as exc:
                padown["0x%02X" % (0x40 + i * 4)] = "ERROR: %s" % exc

    misccfg = raw.get("MISCCFG", {}).get("raw")
    decoded = {}
    if isinstance(misccfg, int):
        decoded = {
            "dw0": (misccfg >> 8) & 0xF,
            "dw1": (misccfg >> 12) & 0xF,
            "dw2": (misccfg >> 16) & 0xF,
            "contains_0xC": any(((misccfg >> s) & 0xF) == 0xC for s in (8, 12, 16)),
        }

    padbar = raw.get("PADBAR", {}).get("raw")
    padbar_ok = isinstance(padbar, int) and (padbar & 0xFFFF) == 0x0700

    def bit(name, n):
        v = raw.get(name, {}).get("raw")
        return (v >> n) & 1 if isinstance(v, int) else None

    result = {
        "registers": raw,
        "all_ones_registers": [
            name for name, r in raw.items()
            if isinstance(r.get("raw"), int) and r["raw"] == 0xFFFFFFFF
        ],
        "padown_dwords": padown,
        "misccfg_decoded": decoded,
        "padbar_low16": (padbar & 0xFFFF) if isinstance(padbar, int) else None,
        "padbar_expected_0x700": padbar_ok,
        "padcfglock_bit4": bit("PADCFGLOCK", 4),
        "padcfglocktx_bit4": bit("PADCFGLOCKTX", 4),
        "gpi_is_bit4": bit("GPI_IS", 4),
        "gpi_ie_bit4": bit("GPI_IE", 4),
        "padcfglock_bit16": bit("PADCFGLOCK", 16),
        "gpi_is_bit16": bit("GPI_IS", 16),
        "gpi_ie_bit16": bit("GPI_IE", 16),
        "e4_padown_2bit": (padown.get("0x40", 0) >> 8) & 0x3 if isinstance(padown.get("0x40"), int) else None,
        "e4_padown_4bit": (padown.get("0x40", 0) >> 16) & 0xF if isinstance(padown.get("0x40"), int) else None,
        "e16_padown_2bit": (padown.get("0x44", 0) >> 0) & 0x3 if isinstance(padown.get("0x44"), int) else None,
        "e16_padown_4bit": (padown.get("0x48", 0) >> 0) & 0xF if isinstance(padown.get("0x48"), int) else None,
    }
    out("  control registers: %s" % json.dumps(result, ensure_ascii=False))
    return result


def sweep_group(reader, ranges, out):
    hostsw = 0
    sts = 0
    en = 0
    read_errors = []
    try:
        hostsw = reader.u32(TARGET_HOSTSW)
    except Exception as exc:
        read_errors.append("HOSTSW: %s" % exc)
    try:
        sts = reader.u32(TARGET_STS)
    except Exception as exc:
        read_errors.append("STS: %s" % exc)
    try:
        en = reader.u32(TARGET_EN)
    except Exception as exc:
        read_errors.append("EN: %s" % exc)
    padown = {}
    for addr in PADOWN_DWORDS:
        try:
            padown[addr] = reader.u32(addr)
        except Exception:
            padown[addr] = None

    rows = []
    for pin in range(PAD_COUNT):
        padcfg0_addr = LPCB + COMM + PADCFG_BASE + pin * 0x10
        padcfg1_addr = padcfg0_addr + 4
        row = {"pin": pin}
        ok, why = check_mmio(padcfg0_addr, 8, ranges)
        if not ok:
            row["error"] = "guard: %s" % why
            rows.append(row)
            continue
        try:
            row["padcfg0"] = decode_padcfg0(reader.u32(padcfg0_addr))
            row["padcfg1"] = decode_padcfg1(reader.u32(padcfg1_addr))
        except Exception as exc:
            row["error"] = str(exc)
        row["hostsw_own_bit"] = (hostsw >> pin) & 1
        row["sts_bit"] = (sts >> pin) & 1
        row["gen_bit"] = (en >> pin) & 1
        d4 = padown.get(PADOWN_DWORDS[pin // 8])
        d2 = padown.get(PADOWN_DWORDS[pin // 16])
        row["padown_4bit"] = ((d4 >> ((pin % 8) * 4)) & 0xF) if isinstance(d4, int) else None
        row["padown_2bit"] = ((d2 >> ((pin % 16) * 2)) & 0x3) if isinstance(d2, int) else None
        rows.append(row)
    out("  GPP_E sweep: %d pads; errors=%s; E4 %s; E16 %s" % (
        len(rows), read_errors,
        json.dumps(rows[PIN], ensure_ascii=False),
        json.dumps(rows[16], ensure_ascii=False),
    ))
    return rows


def read_gpe_words(reader, ranges, out):
    item = {"dword": 0, "sts_addr": TARGET_STS, "en_addr": TARGET_EN}
    try:
        item["sts"] = reader.u32(TARGET_STS)
        item["en"] = reader.u32(TARGET_EN)
        item["sts_bits"] = [i for i in range(PAD_COUNT) if (item["sts"] >> i) & 1]
        item["gen_bits"] = [i for i in range(PAD_COUNT) if (item["en"] >> i) & 1]
        item["both_bits"] = [i for i in range(PAD_COUNT)
                             if ((item["sts"] >> i) & 1) and ((item["en"] >> i) & 1)]
    except Exception as exc:
        item["error"] = str(exc)
    out("  GPE dword0: %s" % json.dumps(item, ensure_ascii=False))
    return [item]


def read_sanv(reader, ranges, dsdt_blob, out):
    gnvs_base = find_region_base(dsdt_blob, b"GNVS")
    sanb = find_name_dword(dsdt_blob, b"SANB")
    sanl = find_name_dword(dsdt_blob, b"SANL")
    result = {
        "gnvs_base": gnvs_base,
        "sanv_base": sanb,
        "sanv_len": sanl,
        "gnvs_fields": {},
        "sanv_fields": {},
        "whole_scan": {},
        "flags": {},
    }
    if not gnvs_base or not sanb or not sanl:
        result["skipped"] = "GNVS/SANB/SANL parse failed"
        out("  SANV: SKIP (%s)" % result["skipped"])
        return result

    ok_g, why_g = check_nvs(gnvs_base, 0x0ABD, ranges)
    ok_s, why_s = check_nvs(sanb, sanl, ranges)
    result["nvs_checks"] = {"gnvs": {"ok": ok_g, "why": why_g},
                            "sanv": {"ok": ok_s, "why": why_s}}
    if not ok_g or not ok_s:
        result["skipped"] = "NVS coverage failed"
        out("  SANV: SKIP (%s)" % result["skipped"])
        return result

    for name, off in GNVS_FIELDS.items():
        try:
            result["gnvs_fields"][name] = {
                "offset": off,
                "raw": reader.u32(gnvs_base + off),
            }
        except Exception as exc:
            result["gnvs_fields"][name] = {"offset": off, "error": str(exc)}

    for name, off in SANV_BYTE_FIELDS.items():
        try:
            result["sanv_fields"][name] = {
                "offset": off,
                "raw": reader.read_bytes(sanb + off, 1)[0],
            }
        except Exception as exc:
            result["sanv_fields"][name] = {"offset": off, "error": str(exc)}
    for name, off in SANV_DWORD_FIELDS.items():
        try:
            result["sanv_fields"][name] = {
                "offset": off,
                "raw": reader.u32(sanb + off),
            }
        except Exception as exc:
            result["sanv_fields"][name] = {"offset": off, "error": str(exc)}

    # Whole-region scan for any 0x??0E0004 value.
    for label, base, length in (("gnvs", gnvs_base, 0x0ABD), ("sanv", sanb, sanl)):
        try:
            data = reader.read_bytes(base, length)
            hits = scan_pattern(data, b"\x04\x00\x0e")
            result["whole_scan"][label] = {
                "len": length,
                "hits": [{"offset": h,
                          "u32": u32(data[h:h + 4]) if h + 4 <= len(data) else None}
                         for h in hits],
            }
        except Exception as exc:
            result["whole_scan"][label] = {"error": str(exc)}

    def val(name):
        v = result["sanv_fields"].get(name, {}).get("raw")
        return v if isinstance(v, int) else None

    pnwk = [val(n) for n in ("P0WK", "P1WK", "P2WK", "P3WK")]
    result["flags"] = {
        "cprt": val("CPRT"),
        "hgmd": val("HGMD"),
        "hgst": val("HGST"),
        "p0wk_e4": any(v is not None and (v & 0x00FFFFFF) == 0x000E0004 for v in pnwk),
        "p0l6_executable": val("CPRT") == 1,
        "p0ew_scope_present": val("HGMD") == 2 and val("HGST") == 1,
        "any_gnvs_e4": any(
            isinstance(f.get("raw"), int) and (f["raw"] & 0x00FFFFFF) == 0x000E0004
            for f in result["gnvs_fields"].values()
        ),
    }
    out("  SANV flags: %s" % json.dumps(result["flags"], ensure_ascii=False))
    return result


# ---------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------

def csv_value(v):
    if v is None:
        return ""
    return str(v).replace(",", " ").replace("\n", " ").replace("\r", " ")


def parse_counter(path):
    txt = read_text(path, 4096).strip().split()
    if not txt:
        return None
    try:
        return int(txt[0])
    except ValueError:
        return None


def sample(reader, outdir, phase, seconds, interval, pch_reader=None, markers=False):
    samples_dir = os.path.join(outdir, "samples")
    ensure_dir(samples_dir)
    csv_path = os.path.join(samples_dir, "sample-%s.csv" % phase)
    keys = [
        "t", "phase", "wall_utc", "rx", "tx", "pmode", "rxevcfg", "rxinv",
        "rxdis", "txdis", "sts4", "gen4", "hostsw4", "padown2",
        "padcfg0", "padcfg1", "sts", "en", "hostsw", "padown",
        "gpe6F", "gpe6E", "sci",
        "pch_sts_6f", "pch_en_6f", "pch_sts_byte", "pch_en_byte",
        "pch_error", "error",
    ]
    rows = []
    f = open(csv_path, "w")
    f.write(",".join(keys) + "\n")
    f.flush()
    FILES_WRITTEN.append(os.path.abspath(csv_path))
    t0 = time.monotonic()
    printed5 = False
    printed10 = False
    try:
        while True:
            t = time.monotonic() - t0
            if t > seconds:
                break
            if markers and phase == "fingerprint":
                if t >= 5 and not printed5:
                    print("MARK t=5s: PRESS and hold the fingerprint area now")
                    printed5 = True
                if t >= 10 and not printed10:
                    print("MARK t=10s: RELEASE the fingerprint area")
                    printed10 = True
            row = {
                "t": round(t, 3),
                "phase": phase,
                "wall_utc": utc_now(),
            }
            try:
                p0 = reader.u32(TARGET_PADCFG0)
                p1 = reader.u32(TARGET_PADCFG1)
                sts = reader.u32(TARGET_STS)
                en = reader.u32(TARGET_EN)
                hostsw = reader.u32(TARGET_HOSTSW)
                padown = reader.u32(TARGET_PADOWN)
                d0 = decode_padcfg0(p0)
                row.update({
                    "rx": d0["rx_state"],
                    "tx": d0["tx_state"],
                    "pmode": d0["pmode"],
                    "rxevcfg": d0["rxevcfg"],
                    "rxinv": d0["rxinv"],
                    "rxdis": d0["rx_disable"],
                    "txdis": d0["tx_disable"],
                    "sts4": (sts >> PIN) & 1,
                    "gen4": (en >> PIN) & 1,
                    "hostsw4": (hostsw >> PIN) & 1,
                    "padown2": (padown >> ((PIN % 16) * 2)) & 0x3,
                    "padcfg0": p0,
                    "padcfg1": p1,
                    "sts": sts,
                    "en": en,
                    "hostsw": hostsw,
                    "padown": padown,
                })
            except Exception as exc:
                row["error"] = str(exc)
            for name, path in COUNTERS.items():
                row[name] = parse_counter(path)
            if pch_reader is not None:
                try:
                    sts_b = pch_reader.read(PCH_GPE0_STS_6F, 1)[0]
                    en_b = pch_reader.read(PCH_GPE0_EN_6F, 1)[0]
                    row["pch_sts_6f"] = (sts_b >> 7) & 1
                    row["pch_en_6f"] = (en_b >> 7) & 1
                    row["pch_sts_byte"] = sts_b
                    row["pch_en_byte"] = en_b
                except Exception as exc:
                    row["pch_error"] = str(exc)
            rows.append(row)
            f.write(",".join(csv_value(row.get(k, "")) for k in keys) + "\n")
            if len(rows) % 10 == 0:
                f.flush()
            sleep_for = interval - ((time.monotonic() - t0) - t)
            time.sleep(max(0.0, sleep_for))
    finally:
        f.flush()
        f.close()
    return rows, csv_path


def analyze(rows):
    n = len(rows)
    valid = [r for r in rows if not r.get("error")]
    summary = {
        "n": n,
        "valid": len(valid),
        "rx1": sum(1 for r in valid if r.get("rx") == 1),
        "sts4_1": sum(1 for r in valid if r.get("sts4") == 1),
        "gen4_1": sum(1 for r in valid if r.get("gen4") == 1),
        "rx_changes": 0,
        "sts_falls": 0,
        "gen_changes": 0,
    }
    for a, b in zip(valid, valid[1:]):
        if a.get("rx") != b.get("rx"):
            summary["rx_changes"] += 1
        if a.get("sts4") == 1 and b.get("sts4") == 0:
            summary["sts_falls"] += 1
        if a.get("gen4") != b.get("gen4"):
            summary["gen_changes"] += 1

    g = [(r["t"], r["gpe6F"]) for r in valid
         if isinstance(r.get("gpe6F"), int)]
    if len(g) >= 2:
        dt = g[-1][0] - g[0][0]
        summary["gpe6F_start"] = g[0][1]
        summary["gpe6F_end"] = g[-1][1]
        summary["gpe6F_delta"] = g[-1][1] - g[0][1]
        summary["gpe6F_rate_per_s"] = round(
            (g[-1][1] - g[0][1]) / dt, 3
        ) if dt > 0 else None
        summary["gpe6F_advancing_samples"] = sum(
            1 for a, b in zip(g, g[1:]) if b[1] != a[1]
        )
    else:
        summary["gpe6F_rate_per_s"] = None

    pch_sts = [r for r in valid if "pch_sts_6f" in r]
    if pch_sts:
        summary["pch_samples"] = len(pch_sts)
        summary["pch_sts1"] = sum(1 for r in pch_sts if r.get("pch_sts_6f") == 1)
        summary["pch_en1"] = sum(1 for r in pch_sts if r.get("pch_en_6f") == 1)
        summary["pch_both"] = sum(
            1 for r in pch_sts
            if r.get("pch_sts_6f") == 1 and r.get("pch_en_6f") == 1
        )

    interp = []
    if n == 0:
        interp.append("no samples")
    elif not valid:
        interp.append("all samples failed; inspect error column")
    elif summary["rx1"] == len(valid) and (summary.get("gpe6F_rate_per_s") or 0) > 50:
        interp.append("RX=1 in every valid sample and gpe6F is advancing: persistent-high; GEN0 is the candidate precise fix")
    elif summary["rx1"] == 0 and summary["sts4_1"] > 0:
        interp.append("RX=0 while STS bit4 is set: stale latch possible; CAGS alone may suffice")
    elif summary["rx_changes"] > max(3, len(valid) // 20):
        interp.append("RX toggles repeatedly: floating input or active device; do not write")
    elif (summary.get("gpe6F_rate_per_s") or 0) < 5:
        interp.append("gpe6F is not storming in this sample; do not infer B1 from this boot")
    else:
        interp.append("mixed result; inspect the CSV before interpreting")

    if pch_sts:
        if summary.get("pch_sts1", 0) == 0 and summary.get("pch_en1", 0) == 0:
            interp.append("direct PCH read saw 0/0 while gpe6F may be advancing: address/window or timing issue")
        elif summary.get("pch_sts1", 0) > 0 and summary.get("pch_en1", 0) == 0:
            interp.append("direct PCH read mostly STS=1/EN=0: consistent with the ACPICA dispatch window")
        elif summary.get("pch_both", 0) > 0:
            interp.append("direct PCH read observed STS=1/EN=1: consistent with detect")
    return summary, interp


# ---------------------------------------------------------------------------
# Comparison / interpretation
# ---------------------------------------------------------------------------

def build_comparison(identity, target, e16, controls, fp_summary):
    dmi = identity.get("dmi", {}) if identity else {}
    padcfg0 = target.get("padcfg0", {}).get("raw") if target else None
    sts = target.get("sts") if target else None
    gen = target.get("en") if target else None
    comp = {
        "local": {
            "bios_version": dmi.get("bios_version"),
            "bios_date": dmi.get("bios_date"),
            "product_name": dmi.get("product_name"),
            "product_version": dmi.get("product_version"),
            "product_sku": dmi.get("product_sku"),
            "board_name": dmi.get("board_name"),
            "board_version": dmi.get("board_version"),
            "ec_firmware_revision": identity.get("ec_firmware_revision") if identity else None,
        },
        "published_g83hs": {
            "bios_version": "8.90",
            "board_string": "A010D/0001",
            "sts_expected": 0x14,
            "gen_expected": 0x10010,
            "padcfg0_mask": 0x06BE3F00,
            "padcfg0_expected": 0x00080100,
        },
        "same_register_state_as_published_sibling": None,
        "padcfg0_mask_ok": None,
        "bios_differs_from_sibling": None,
        "e16_class": classify_e16(e16) if e16 else None,
        "fingerprint_any_candidate": fp_summary.get("any_candidate") if fp_summary else None,
        "misccfg_contains_0xC": controls.get("misccfg_decoded", {}).get("contains_0xC") if controls else None,
        "notes": [],
    }
    if isinstance(padcfg0, int):
        comp["padcfg0_mask_ok"] = (padcfg0 & 0x06BE3F00) == 0x00080100
    if isinstance(sts, int) and isinstance(gen, int):
        comp["same_register_state_as_published_sibling"] = (
            sts == 0x14 and gen == 0x10010
        )
    if dmi.get("bios_version"):
        comp["bios_differs_from_sibling"] = dmi["bios_version"] != "8.90"
    if comp["bios_differs_from_sibling"]:
        comp["notes"].append(
            "Local BIOS is not 8.90; the sibling's 8.90 result cannot be assumed for this unit."
        )
    if comp["same_register_state_as_published_sibling"]:
        comp["notes"].append(
            "STS/GEN match the published G83/HS values (0x14/0x10010); same mechanism is likely."
        )
    if comp["padcfg0_mask_ok"] is False:
        comp["notes"].append(
            "PADCFG0 mask check does not match the published G83/HS check; re-read before any write."
        )
    if comp["misccfg_contains_0xC"]:
        comp["notes"].append(
            "MISCCFG contains 0xC: GPP_E may be direct-routed; the 0x6F chain must be re-evaluated."
        )
    return comp


# ---------------------------------------------------------------------------
# Finish
# ---------------------------------------------------------------------------

def finish(outdir, result, lines, name):
    txt_path = os.path.join(outdir, name + ".txt")
    js_path = os.path.join(outdir, name + ".json")
    planned = sorted(set(FILES_WRITTEN + [txt_path, js_path]))
    result.setdefault("safety", {})["files_written"] = planned
    result["safety"]["result_files_written"] = len(planned)
    write_text_file(txt_path, "\n".join(lines) + "\n")
    write_text_file(js_path, json.dumps(result, indent=2, ensure_ascii=False))
    sums = []
    for p in sorted(set(FILES_WRITTEN)):
        if not os.path.exists(p):
            continue
        if os.path.basename(p) == "SHA256SUMS":
            continue
        sums.append("%s  %s" % (sha256_file(p), os.path.relpath(p, outdir)))
    write_text_file(os.path.join(outdir, "SHA256SUMS"), "\n".join(sums) + "\n")
    print("\nwrote %s\nwrote %s" % (txt_path, js_path))
    print("conclusion=%s" % result.get("conclusion"))
    return 0 if result.get("conclusion") in ("ok", "plan-only") else 2


def refuse(outdir, result, lines, reason, name):
    result["conclusion"] = "refused:" + reason
    lines.append("REFUSE: " + reason)
    return finish(outdir, result, lines, name)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="E3b-3 consolidated read-only probe")
    ap.add_argument("--outdir", default="")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--phase", default="baseline")
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--interval", type=float, default=0.05)
    ap.add_argument("--pch-seconds", type=float, default=5.0)
    ap.add_argument("--markers", action="store_true")
    ap.add_argument("--skip-capture", action="store_true")
    ap.add_argument("--skip-methods", action="store_true")
    ap.add_argument("--skip-sweep", action="store_true")
    ap.add_argument("--skip-controls", action="store_true")
    ap.add_argument("--skip-sanv", action="store_true")
    ap.add_argument("--skip-pch", action="store_true")
    args = ap.parse_args()

    if not math.isfinite(args.seconds) or not (0.0 <= args.seconds <= 600.0):
        print("REFUSE: --seconds must be finite and 0..600", file=sys.stderr)
        return 2
    if not math.isfinite(args.pch_seconds) or not (0.0 <= args.pch_seconds <= 600.0):
        print("REFUSE: --pch-seconds must be finite and 0..600", file=sys.stderr)
        return 2
    if not math.isfinite(args.interval) or not (0.01 <= args.interval <= 60.0):
        print("REFUSE: --interval must be finite and 0.01..60", file=sys.stderr)
        return 2

    phase = args.phase
    if not re.fullmatch(r"[A-Za-z0-9._-]+", phase):
        print("REFUSE: unsafe phase %r" % phase, file=sys.stderr)
        return 2

    boot_id = read_text("/proc/sys/kernel/random/boot_id", 256).strip()
    boot_short = (boot_id.split("-")[0] or "unknown")[:8]

    outdir = args.outdir or ("./gpe-results/e3b3-" + boot_short)
    outdir = os.path.realpath(outdir)
    low = outdir.lower()
    forbidden = ("/dev", "/proc", "/sys", "/efi", "/boot", "/system")
    if low in ("/", ""):
        print("REFUSE: unsafe outdir %r" % outdir, file=sys.stderr)
        return 2
    for f in forbidden:
        if low == f or low.startswith(f + "/"):
            print("REFUSE: unsafe outdir %r" % outdir, file=sys.stderr)
            return 2
    if not os.path.isabs(outdir):
        print("REFUSE: outdir must be absolute", file=sys.stderr)
        return 2
    os.makedirs(outdir, exist_ok=True)
    marker_name = "e3b3-plan.json" if args.plan_only else "e3b3.json"
    if os.path.exists(os.path.join(outdir, marker_name)):
        print("REFUSE: outdir already contains %s" % marker_name, file=sys.stderr)
        return 2

    name = "e3b3-plan" if args.plan_only else "e3b3"
    lines = []

    def out(s=""):
        print(s)
        lines.append(str(s))

    result = {
        "schema": "e3b3-readonly/1",
        "mode": "plan-only" if args.plan_only else "run",
        "timestamp_utc": utc_now(),
        "boot_id": boot_id,
        "phase": phase,
        "outdir": outdir,
        "safety": {
            "devmem_open": "O_RDONLY",
            "mmap_prot": "PROT_READ",
            "devport_open": "O_RDONLY",
            "hardware_writes": 0,
            "result_files_written": 0,
            "files_written": [],
        },
        "provenance": {
            "script_path": os.path.abspath(__file__),
            "script_sha256": sha256_file(os.path.abspath(__file__)),
        },
    }

    dsdt_path = "/sys/firmware/acpi/tables/DSDT"
    out("DSDT: %s" % dsdt_path)
    if not os.path.exists(dsdt_path):
        return refuse(outdir, result, lines, "no-dsdt", name)
    digest = sha256_file(dsdt_path)
    out("  sha256=%s" % digest)
    out("  expected=%s" % EXPECTED_DSDT)
    if digest != EXPECTED_DSDT:
        result["dsdt"] = {"sha256": digest, "expected": EXPECTED_DSDT}
        return refuse(outdir, result, lines, "dsdt-mismatch", name)
    result["dsdt"] = {"sha256": digest, "expected": EXPECTED_DSDT}

    cmdline = read_text("/proc/cmdline", 4096).strip()
    out("cmdline: %s" % cmdline)
    result["cmdline"] = cmdline
    if "iomem=relaxed" not in cmdline:
        return refuse(outdir, result, lines, "no-iomem-relaxed", name)

    iomem_text = read_text("/proc/iomem")
    ranges = parse_iomem(iomem_text)
    result["iomem"] = {
        "int34c": [
            {"start": s, "end": e, "name": n}
            for s, e, n in ranges if "INT34C" in n
        ],
        "nvs": [
            {"start": s, "end": e, "name": n}
            for s, e, n in ranges if "ACPI Non-volatile Storage" in n
        ],
    }
    checks = check_targets(ranges)
    result["checks"] = checks
    out("\nMMIO checks:")
    core_ok = True
    for label, c in checks.items():
        out("  %-20s: %s %s" % (label, "OK" if c["ok"] else "FAIL", c["why"]))
        if label in ("target_padcfg0", "target_padcfg1", "target_sts",
                     "target_en", "target_hostsw", "target_padown") and not c["ok"]:
            core_ok = False
    if not core_ok:
        return refuse(outdir, result, lines, "mmio-check", name)

    dsdt_blob = read_bytes(dsdt_path)
    gnvs_base = find_region_base(dsdt_blob, b"GNVS") if dsdt_blob else None
    sanb = find_name_dword(dsdt_blob, b"SANB") if dsdt_blob else None
    sanl = find_name_dword(dsdt_blob, b"SANL") if dsdt_blob else None
    result["acpi_names"] = {"gnvs_base": gnvs_base, "sanv_base": sanb, "sanv_len": sanl}
    out("\nACPI names: GNVS=%s SANB=%s SANL=%s" % (
        hex(gnvs_base) if gnvs_base else None,
        hex(sanb) if sanb else None,
        hex(sanl) if sanl else None,
    ))
    if gnvs_base and sanb and sanl:
        ok_g, why_g = check_nvs(gnvs_base, 0x0ABD, ranges)
        ok_s, why_s = check_nvs(sanb, sanl, ranges)
        out("  GNVS NVS: %s %s" % ("OK" if ok_g else "FAIL", why_g))
        out("  SANV NVS: %s %s" % ("OK" if ok_s else "FAIL", why_s))
        result["nvs_checks"] = {"gnvs": {"ok": ok_g, "why": why_g},
                                "sanv": {"ok": ok_s, "why": why_s}}

    tools = capture_tools()
    result["tools"] = tools
    out("\nTools: %s" % json.dumps(tools, ensure_ascii=False))
    for p in ("/dev/mem", "/dev/port"):
        try:
            st = os.stat(p)
            result["tools"][p] = {"mode": oct(st.st_mode), "size": st.st_size}
            out("  %s mode=%s" % (p, oct(st.st_mode)))
        except Exception as exc:
            result["tools"][p] = {"error": str(exc)}
            out("  %s: %s" % (p, exc))

    if args.plan_only:
        result["conclusion"] = "plan-only"
        out("\nplan-only: no /dev/mem or /dev/port opened")
        return finish(outdir, result, lines, name)

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------
    identity = capture_identity()
    result["identity"] = identity
    out("\nIdentity: %s" % json.dumps(identity.get("dmi", {}), ensure_ascii=False))

    if not args.skip_capture:
        out("\nCapturing ACPI tables")
        try:
            result["acpi"] = capture_acpi(outdir)
            out("  tables=%d dynamic=%s" % (
                len(result["acpi"].get("files", [])),
                result["acpi"].get("dynamic_present"),
            ))
        except Exception as exc:
            result["acpi"] = {"error": str(exc)}
            out("  ACPI capture failed: %s" % exc)
        out("\nCapturing fingerprint enumeration")
        try:
            result["fingerprint"] = capture_fingerprint(outdir)
            out("  summary=%s" % json.dumps(
                result["fingerprint"].get("summary", {}), ensure_ascii=False
            ))
        except Exception as exc:
            result["fingerprint"] = {"error": str(exc)}
            out("  fingerprint capture failed: %s" % exc)
        out("\nCapturing GPIO/pinctrl")
        try:
            result["gpio"] = capture_gpio(outdir)
            out("  consumer_flags=%s" % json.dumps(
                result["gpio"].get("consumer_flags", {}), ensure_ascii=False
            ))
        except Exception as exc:
            result["gpio"] = {"error": str(exc)}
            out("  GPIO capture failed: %s" % exc)
        try:
            result["power"] = capture_power()
            out("  runtime_status=%r" % result["power"].get("runtime_status"))
        except Exception as exc:
            result["power"] = {"error": str(exc)}
            out("  power capture failed: %s" % exc)

    reader = None
    mmio_ok = False
    try:
        reader = PhysReader()
        mmio_ok = True
    except Exception as exc:
        result["devmem_error"] = str(exc)
        out("\n/dev/mem open failed: %s" % exc)

    target = None
    sweep = None
    controls = None
    if mmio_ok:
        if not args.skip_methods:
            out("\nMethod comparison")
            try:
                result["methods"] = method_compare(reader, ranges, out)
            except Exception as exc:
                result["methods"] = {"error": str(exc)}
                out("  method comparison failed: %s" % exc)
        if not args.skip_controls:
            out("\nControl registers")
            try:
                controls = read_control_regs(reader, ranges, out)
                result["controls"] = controls
            except Exception as exc:
                result["controls"] = {"error": str(exc)}
                out("  control register read failed: %s" % exc)
        if not args.skip_sweep:
            out("\nGPP_E group sweep")
            try:
                sweep = sweep_group(reader, ranges, out)
                result["sweep"] = sweep
                result["gpe_words"] = read_gpe_words(reader, ranges, out)
            except Exception as exc:
                result["sweep"] = {"error": str(exc)}
                out("  GPP_E sweep failed: %s" % exc)
        if not args.skip_sanv:
            out("\nGNVS/SANV")
            try:
                result["sanv"] = read_sanv(reader, ranges, dsdt_blob, out)
            except Exception as exc:
                result["sanv"] = {"error": str(exc)}
                out("  SANV read failed: %s" % exc)

        out("\nTarget snapshot")
        try:
            target = {
                "padcfg0": decode_padcfg0(reader.u32(TARGET_PADCFG0)),
                "padcfg1": decode_padcfg1(reader.u32(TARGET_PADCFG1)),
                "sts": reader.u32(TARGET_STS),
                "en": reader.u32(TARGET_EN),
                "hostsw": reader.u32(TARGET_HOSTSW),
                "padown": reader.u32(TARGET_PADOWN),
            }
            target["all_ones_target"] = any(
                isinstance(target.get(k), int) and target.get(k) == 0xFFFFFFFF
                for k in ("sts", "en", "hostsw", "padown")
            )
            result["target"] = target
            out("  %s" % json.dumps(target, ensure_ascii=False))
        except Exception as exc:
            result["target_error"] = str(exc)
            out("  target read failed: %s" % exc)

        if args.seconds > 0:
            out("\nSampling %s: %.1fs @ %.2fs" % (phase, args.seconds, args.interval))
            try:
                rows, csv_path = sample(
                    reader, outdir, phase, args.seconds, args.interval,
                    pch_reader=None, markers=args.markers,
                )
                summary, interp = analyze(rows)
                result.setdefault("samples", {})[phase] = {
                    "csv": csv_path,
                    "summary": summary,
                    "interpretation": interp,
                }
                out("  summary=%s" % json.dumps(summary, ensure_ascii=False))
                out("  interpretation=%s" % json.dumps(interp, ensure_ascii=False))
            except Exception as exc:
                result.setdefault("samples", {})[phase] = {"error": str(exc)}
                out("  sampling failed: %s" % exc)

        if not args.skip_pch and args.pch_seconds > 0:
            out("\nPCH GPE0 0x6F direct read feasibility (/dev/port)")
            pch_reader = None
            try:
                pch_reader = PchReader()
                result["pch"] = {"available": True}
                rows, csv_path = sample(
                    reader, outdir, "pch", args.pch_seconds, args.interval,
                    pch_reader=pch_reader, markers=False,
                )
                summary, interp = analyze(rows)
                result["pch"].update({"csv": csv_path, "summary": summary,
                                      "interpretation": interp})
                out("  summary=%s" % json.dumps(summary, ensure_ascii=False))
                out("  interpretation=%s" % json.dumps(interp, ensure_ascii=False))
            except Exception as exc:
                result["pch"] = {"available": False, "error": str(exc)}
                out("  /dev/port unavailable: %s" % exc)
            finally:
                if pch_reader is not None:
                    pch_reader.close()

    if reader is not None:
        reader.close()

    e16 = None
    if sweep:
        e16 = next((r for r in sweep if r.get("pin") == 16), None)
    result["e16"] = e16

    fp_summary = (result.get("fingerprint") or {}).get("summary", {})
    try:
        result["comparison"] = build_comparison(
            identity, target, e16, controls, fp_summary
        )
        out("\nComparison: %s" % json.dumps(result["comparison"], ensure_ascii=False))
    except Exception as exc:
        result["comparison"] = {"error": str(exc)}
        out("\nComparison failed: %s" % exc)

    interpretation = []
    if result.get("gpio", {}).get("consumer_flags", {}).get("any_consumer"):
        interpretation.append(
            "A Linux pinctrl/gpiolib consumer may exist for pin 324; do not proceed to any write."
        )
    if e16:
        interpretation.append("E16 classification: %s" % classify_e16(e16))
    if fp_summary.get("any_candidate"):
        interpretation.append(
            "Fingerprint candidate(s) enumerated; inspect the fingerprint section before naming E4."
        )
    if result.get("controls", {}).get("misccfg_decoded", {}).get("contains_0xC"):
        interpretation.append(
            "MISCCFG contains 0xC; stop B1 and re-evaluate the 0x6F routing."
        )
    if result.get("sanv", {}).get("flags", {}).get("p0wk_e4"):
        interpretation.append(
            "SANV PnWK contains 0x000E0004; ACPI data-plane reference exists; stop B1."
        )
    if (result.get("controls", {}).get("all_ones_registers")
            or (target or {}).get("all_ones_target")):
        interpretation.append(
            "0xFFFFFFFF observed in a target/control read; do not treat it as a valid "
            "register value. Check method, runtime_status, BAR and boot before interpreting."
        )
    interpretation.append(
        "Read-only run: it cannot prove causality, GEN writability, S3 persistence, "
        "macOS behavior, or the physical board net. B1 remains NO-GO."
    )
    result["interpretation"] = interpretation
    out("\nInterpretation:")
    for s in interpretation:
        out("  - " + s)

    result["conclusion"] = "ok" if mmio_ok else "partial:no-devmem"
    return finish(outdir, result, lines, name)


if __name__ == "__main__":
    sys.exit(main())
