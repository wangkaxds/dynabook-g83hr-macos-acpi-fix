#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Compare two E3 JSON snapshots (read-only output from gpe_e3_probe.py).

Usage:
  python3 gpe_e3_compare.py --a <LINUX_OUT>/A-inserted/e3.json \
                            --b <LINUX_OUT>/B-removed/e3.json

It prints:
  - GNVS/PNVA key values (PSW2, PCHS, LPCB, GEI/GED)
  - the 8 AL6F/P*L6 pads, A vs B
  - 0x6F candidates, A vs B
  - changed STS/GEN words from the all-group scan
  - a short verdict for the PSW2/RP08 hypothesis

No device access; it only reads JSON files.
"""

import argparse
import json
import sys


def load(path):
    with open(path, "r") as f:
        return json.load(f)


def fmt(v, width=0):
    if v is None:
        return "--"
    if isinstance(v, int):
        s = f"{v:#x}"
        return s.rjust(width) if width else s
    return str(v)


def pad_line(label, a, b):
    def one(p):
        if not p:
            return "missing"
        if not p.get("available", False):
            return f"unavailable({p.get('error','?')})"
        return (
            f"pad={fmt(p.get('pad'))} g={fmt(p.get('group'))} pin={fmt(p.get('pin'))} "
            f"STS={fmt(p.get('sts'))} GEN={fmt(p.get('gen'))} "
            f"STSbit={p.get('sts_bit')} GENbit={p.get('gen_bit')} ISME={p.get('isme')}"
        )
    return f"{label:5s} A: {one(a)}\n      B: {one(b)}"


def candidate_set(j):
    out = set()
    for c in j.get("candidates", []):
        out.add((c.get("group"), c.get("dword"), c.get("bit"), c.get("pin"), c.get("gpio")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="first e3.json (e.g. A-inserted)")
    ap.add_argument("--b", required=True, help="second e3.json (e.g. B-removed)")
    ap.add_argument("--label-a", default="A")
    ap.add_argument("--label-b", default="B")
    args = ap.parse_args()
    try:
        a = load(args.a)
        b = load(args.b)
    except (OSError, ValueError) as exc:
        print(f"cannot read JSON: {exc}", file=sys.stderr)
        return 2

    print("=" * 78)
    print(f"E3 compare: {args.label_a} vs {args.label_b}")
    print("=" * 78)

    print("\n--- Key values --------------------------------------------------------")
    for key in ("PCHS", "LPCB", "GEI0", "GEI1", "GEI2", "GED0", "GED1", "GED2",
                "PSWP", "PSW2", "WLWK", "WWKP", "CPRT", "HGMD"):
        va = a.get("values", {}).get(key)
        vb = b.get("values", {}).get(key)
        mark = "" if va == vb else "  <-- changed"
        print(f"{key:5s} A={fmt(va):>12}  B={fmt(vb):>12}{mark}")
    print(f"package A={a.get('pkg')} B={b.get('pkg')}")

    print("\n--- The 8 pads --------------------------------------------------------")
    labels = ["PSWP", "WLWK", "WWKP", "PSW2", "P0WK", "P1WK", "P2WK", "P3WK"]
    for label in labels:
        print(pad_line(label, a.get("pads", {}).get(label), b.get("pads", {}).get(label)))

    ca = candidate_set(a)
    cb = candidate_set(b)
    print("\n--- 0x6F candidates ---------------------------------------------------")
    print(f"{args.label_a}: {sorted(ca) if ca else 'none'}")
    print(f"{args.label_b}: {sorted(cb) if cb else 'none'}")
    only_a = ca - cb
    only_b = cb - ca
    if only_a:
        print(f"disappeared in {args.label_b}: {sorted(only_a)}")
    if only_b:
        print(f"appeared in {args.label_b}: {sorted(only_b)}")

    print("\n--- Changed STS/GEN words --------------------------------------------")
    sa = {(r.get("group"), r.get("dword")): r for r in a.get("scan", [])}
    sb = {(r.get("group"), r.get("dword")): r for r in b.get("scan", [])}
    changed = 0
    for key in sorted(set(sa) | set(sb)):
        ra = sa.get(key, {})
        rb = sb.get(key, {})
        va = (ra.get("sts"), ra.get("gen"))
        vb = (rb.get("sts"), rb.get("gen"))
        if va != vb:
            changed += 1
            print(
                f"g={key[0]:02d} d={key[1]} "
                f"A STS={fmt(va[0])} GEN={fmt(va[1])} -> "
                f"B STS={fmt(vb[0])} GEN={fmt(vb[1])}"
            )
    if not changed:
        print("no STS/GEN word changes (or both snapshots have no scan data)")

    print("\n--- Verdict -----------------------------------------------------------")
    psw2a = a.get("pads", {}).get("PSW2", {})
    psw2b = b.get("pads", {}).get("PSW2", {})
    # Important: PSW2==0 means the RP08/PSW2 branch is not armed, even if
    # ISME(0) happens to be 1 because pad 0's STS/GEN bit is set.
    if psw2a.get("pad", 0) == 0:
        print("PSW2 is zero in A: the RP08/PSW2 branch is not armed on this boot.")
    elif psw2a.get("isme") == 1 and psw2b.get("isme") != 1:
        print("PSW2 ISME 1 -> not 1: strong support for RP08/RTS522A/PSW2.")
    elif psw2a.get("isme") == 1 and psw2b.get("isme") == 1:
        print("PSW2 ISME stays 1: SD card removal did not clear PSW2; look at other candidates.")
    else:
        print("PSW2 is not asserting in A: it is not the 0x6F source in this phase.")
    if only_a:
        print(f"Candidate(s) disappeared in {args.label_b}: {sorted(only_a)}")
    print("\nNote: this script only compares JSON files; it does not touch hardware.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
