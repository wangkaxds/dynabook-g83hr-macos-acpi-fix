#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Read-only ACPI GPE sampler for the Dynabook G83/HR 0x6F investigation.

It only reads:
  /sys/firmware/acpi/interrupts/gpe6F
  /sys/firmware/acpi/interrupts/gpe6E
  /sys/firmware/acpi/interrupts/sci        (if present)
  /sys/firmware/acpi/interrupts/gpe_all    (if present)
  /proc/interrupts                        (fallback for SCI)

No sysfs writes, no /dev/mem writes, no PCI writes.

Usage:
  python3 gpe_sampler.py --label A-inserted --seconds 120 --outdir <LINUX_OUT>
"""

import argparse
import csv
import os
import re
import sys
import time
from datetime import datetime, timezone

GPE_DIR = "/sys/firmware/acpi/interrupts"


def read_text(path):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def parse_gpe(path):
    """Return (count, flags) from a gpeN file.

    Linux prints two lines:
      <count>  STS  <enabled|disabled>  <masked|unmasked>
      <count>  EN   <enabled|disabled>  <masked|unmasked>
    The dispatch count is the first number on the first line.
    """
    txt = read_text(path)
    if not txt:
        return None, ""
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    if not lines:
        return None, ""
    parts = lines[0].split()
    try:
        count = int(parts[0], 0)
    except (IndexError, ValueError):
        count = None
    flags = " ".join(parts[1:]) if len(parts) > 1 else ""
    return count, flags


def parse_sci():
    p = os.path.join(GPE_DIR, "sci")
    if os.path.exists(p):
        v, _ = parse_gpe(p)
        if v is not None:
            return v
    # Fallback: sum the CPU columns of the SCI line in /proc/interrupts.
    txt = read_text("/proc/interrupts") or ""
    for line in txt.splitlines():
        if "sci" not in line.lower():
            continue
        fields = line.replace(":", " ").split()
        nums = []
        for x in fields[1:]:
            if x.isdigit():
                nums.append(int(x))
            elif nums:
                break
        if nums:
            return sum(nums)
    return None


def parse_gpe_all():
    p = os.path.join(GPE_DIR, "gpe_all")
    if os.path.exists(p):
        v, _ = parse_gpe(p)
        return v
    return None


def delta_rate(rows, key):
    vals = [(r["elapsed"], r[key]) for r in rows if r.get(key) is not None]
    if len(vals) < 2:
        return None
    (t0, v0), (t1, v1) = vals[0], vals[-1]
    if t1 <= t0:
        return None
    return {
        "t0": t0,
        "t1": t1,
        "v0": v0,
        "v1": v1,
        "delta": v1 - v0,
        "dt": t1 - t0,
        "rate": (v1 - v0) / (t1 - t0),
    }


def bin_rates(rows, key, width=10.0):
    bins = {}
    for r in rows:
        if r.get(key) is None:
            continue
        b = int(r["elapsed"] // width)
        bins.setdefault(b, []).append(r)
    out = []
    for b in sorted(bins):
        rs = bins[b]
        if len(rs) < 2:
            continue
        t0, v0 = rs[0]["elapsed"], rs[0][key]
        t1, v1 = rs[-1]["elapsed"], rs[-1][key]
        if t1 <= t0:
            continue
        out.append((b * width, (v1 - v0) / (t1 - t0), v1 - v0))
    return out


def main():
    ap = argparse.ArgumentParser(description="Read-only GPE sampler")
    ap.add_argument("--label", required=True, help="phase label, e.g. A-inserted")
    ap.add_argument("--seconds", type=int, default=120)
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--outdir", default="./gpe-results")
    args = ap.parse_args()

    if args.seconds < 1:
        ap.error("--seconds must be >= 1")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.label):
        ap.error("--label must match [A-Za-z0-9._-]+")

    outdir = os.path.join(args.outdir, args.label)
    os.makedirs(outdir, exist_ok=True)
    csv_path = os.path.join(outdir, "samples.csv")
    summary_path = os.path.join(outdir, "summary.txt")

    paths = {
        "gpe6F": os.path.join(GPE_DIR, "gpe6F"),
        "gpe6E": os.path.join(GPE_DIR, "gpe6E"),
    }

    print(f"[sampler] label={args.label} seconds={args.seconds} outdir={outdir}", flush=True)
    for name, p in paths.items():
        print(f"[sampler] {name}: {'present' if os.path.exists(p) else 'MISSING'} {p}", flush=True)

    rows = []
    t0 = time.monotonic()
    next_progress = 0.0
    for i in range(args.seconds + 1):
        elapsed = time.monotonic() - t0
        f_count, f_flags = parse_gpe(paths["gpe6F"])
        e_count, e_flags = parse_gpe(paths["gpe6E"])
        sci = parse_sci()
        all_count = parse_gpe_all()
        row = {
            "elapsed": round(elapsed, 3),
            "gpe6F": f_count,
            "gpe6E": e_count,
            "sci": sci,
            "gpe_all": all_count,
            "gpe6F_flags": f_flags,
            "gpe6E_flags": e_flags,
        }
        rows.append(row)

        if elapsed >= next_progress:
            print(
                f"[{elapsed:7.1f}s] gpe6F={f_count!s:>12}  gpe6E={e_count!s:>10}  sci={sci!s:>12}",
                flush=True,
            )
            next_progress += 10.0

        if i < args.seconds:
            time.sleep(max(0.0, args.interval))

    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # Raw views for the record.
    for name in ("gpe6F", "gpe6E"):
        txt = read_text(paths[name])
        if txt is not None:
            with open(os.path.join(outdir, f"{name}_raw_start.txt"), "w") as f:
                f.write(txt)

    summary = []
    summary.append(f"label: {args.label}")
    summary.append(f"start_local: {datetime.now().astimezone().isoformat()}")
    summary.append(f"kernel: {os.uname().release}")
    summary.append(f"samples: {len(rows)}  interval: {args.interval}s")
    summary.append("")

    for key in ("gpe6F", "gpe6E", "sci", "gpe_all"):
        d = delta_rate(rows, key)
        if d is None:
            summary.append(f"{key}: no data")
            continue
        summary.append(
            f"{key}: {d['v0']} -> {d['v1']}  delta={d['delta']}  "
            f"dt={d['dt']:.3f}s  rate={d['rate']:.2f}/s"
        )
        for start, rate, delta in bin_rates(rows, key, 10.0):
            summary.append(f"  {start:7.0f}s..{start+10:7.0f}s  {rate:9.2f}/s  delta={delta}")

    summary.append("")
    summary.append("flags_start:")
    for key in ("gpe6F", "gpe6E"):
        summary.append(f"  {key}: {rows[0].get(key+'_flags','')}")
    summary.append("flags_end:")
    for key in ("gpe6F", "gpe6E"):
        summary.append(f"  {key}: {rows[-1].get(key+'_flags','')}")

    text = "\n".join(summary) + "\n"
    with open(summary_path, "w") as f:
        f.write(text)
    print("\n" + text, flush=True)
    print(f"[sampler] wrote {csv_path}", flush=True)
    print(f"[sampler] wrote {summary_path}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[sampler] interrupted", file=sys.stderr)
        sys.exit(130)
