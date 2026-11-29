#!/usr/bin/env python3
"""Logic model of SSDT-G83HR-E4INI's guard + 32-bit RMW.

This is NOT an AML interpreter and NOT a hardware test. It mirrors the ASL
decision table to catch logic regressions (bit masks, ordering, fail-closed
behaviour) during offline development.

Exit code 0 = all cases matched; 1 = mismatch.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIT4 = 0x10
BIT16 = 0x10000
CLEAR_BIT4 = 0xFFFFFFEF


@dataclass
class Hw:
    lpcb: int = 0xFD000000
    padbar: int = 0x700
    padcfg0: int = 0x00080102
    padlock: int = 0x00C2FF6F
    hostsw: int = 0x2080
    pchs: int = 2
    pchl: int = 2
    misccfg: int = 0x0E0432FB
    gen: int = 0x10010
    sts: int = 0x14
    write_takes: bool = True
    bit16_glitch: bool = False
    other_bit_glitch: bool = False
    readback_zero: bool = False
    readback_ones: bool = False
    partial_glitch: bool = False
    darwin: bool = True
    all_ones_read: bool = False
    writes: list[int] = field(default_factory=list)


def e4g0(hw: Hw, arg: int) -> int:
    if not hw.darwin:
        return 0x0F
    if arg != 0x000E0004:
        return 0x02
    if hw.lpcb in (0, 0xFFFFFFFF):
        return 0x03
    if hw.lpcb != 0xFD000000:
        return 0x04
    if hw.pchs != hw.pchl:
        return 0x0D
    if (hw.padbar & 0xFFFF) != 0x0700:
        return 0x05
    if hw.misccfg in (0, 0xFFFFFFFF):
        return 0x10
    if any(((hw.misccfg >> s) & 0xF) == 0xC for s in (8, 12, 16)):
        return 0x0E
    if hw.misccfg != 0x0E0432FB:
        return 0x10
    if (hw.padcfg0 & 0x06BE3F00) != 0x00080100:
        return 0x06
    if hw.padlock in (0, 0xFFFFFFFF):
        return 0x11
    if (hw.padlock & BIT4) != 0:
        return 0x07
    if hw.hostsw in (0, 0xFFFFFFFF):
        return 0x12
    if (hw.hostsw & BIT4) != 0:
        return 0x0C
    if hw.all_ones_read:
        return 0x0B
    original = hw.gen
    if original in (0, 0xFFFFFFFF):
        return 0x0B
    if (original & BIT4) != BIT4:
        return 0x08

    if not hw.write_takes:
        return 0x09

    new = original & CLEAR_BIT4
    hw.writes.append(new)
    if hw.bit16_glitch:
        new &= ~BIT16
    if hw.other_bit_glitch:
        new |= 0x4
    if hw.readback_zero:
        new = 0
    if hw.readback_ones:
        new = 0xFFFFFFFF
    if hw.partial_glitch:
        new = (original | BIT4) & ~BIT16
    hw.gen = new

    if hw.gen in (0, 0xFFFFFFFF):
        return 0x0B
    if hw.gen == (original & CLEAR_BIT4):
        return 0x00
    if hw.gen == original:
        return 0x09
    return 0x0A


CASES = [
    ("nominal", Hw(), 0x000E0004, 0x00, 0x10000),
    ("not_darwin", Hw(darwin=False), 0x000E0004, 0x0F, 0x10010),
    ("wrong_pad", Hw(), 0x000E0010, 0x02, 0x10010),
    ("lpcb_zero", Hw(lpcb=0), 0x000E0004, 0x03, 0x10010),
    ("lpcb_bad", Hw(lpcb=0xFD000001), 0x000E0004, 0x04, 0x10010),
    ("padbar_bad", Hw(padbar=0x600), 0x000E0004, 0x05, 0x10010),
    ("e16_identity", Hw(padcfg0=0x02080100), 0x000E0004, 0x06, 0x10010),
    ("locked", Hw(padlock=0x10), 0x000E0004, 0x07, 0x10010),
    ("host_owned", Hw(hostsw=0x2090), 0x000E0004, 0x0C, 0x10010),
    ("pch_mismatch", Hw(pchs=2, pchl=1), 0x000E0004, 0x0D, 0x10010),
    ("misccfg_direct", Hw(misccfg=0x000C32FB), 0x000E0004, 0x0E, 0x10010),
    ("misccfg_zero", Hw(misccfg=0), 0x000E0004, 0x10, 0x10010),
    ("padlock_zero", Hw(padlock=0), 0x000E0004, 0x11, 0x10010),
    ("hostsw_zero", Hw(hostsw=0), 0x000E0004, 0x12, 0x10010),
    ("already_masked", Hw(gen=0x10000), 0x000E0004, 0x08, 0x10000),
    ("write_no_take", Hw(write_takes=False), 0x000E0004, 0x09, 0x10010),
    ("bit16_glitch_stop", Hw(gen=0x10011, bit16_glitch=True), 0x000E0004, 0x0A, 0x0001),
    ("other_bit_glitch_stop", Hw(other_bit_glitch=True), 0x000E0004, 0x0A, 0x10004),
    ("readback_zero_invalid", Hw(readback_zero=True), 0x000E0004, 0x0B, 0x0),
    ("readback_ones_invalid", Hw(readback_ones=True), 0x000E0004, 0x0B, 0xFFFFFFFF),
    ("partial_bit16_stop", Hw(gen=0x10010, partial_glitch=True), 0x000E0004, 0x0A, 0x10),
    ("misccfg_other", Hw(misccfg=0x0E0432FD), 0x000E0004, 0x10, 0x10010),
    ("all_ones", Hw(all_ones_read=True), 0x000E0004, 0x0B, 0x10010),
    ("gen_zero", Hw(gen=0), 0x000E0004, 0x0B, 0),
    ("preserve_others", Hw(gen=0xFFFF0010), 0x000E0004, 0x00, 0xFFFF0000),
]

# Cases where a failure must not touch the register.
NO_WRITE_CODES = {0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12}


def main() -> int:
    rows = []
    bad = 0
    for name, hw, arg, want_code, want_gen in CASES:
        before = hw.gen
        code = e4g0(hw, arg)
        ok = code == want_code and hw.gen == want_gen
        if code in NO_WRITE_CODES and hw.writes:
            ok = False
        if not ok:
            bad += 1
        rows.append({
            "case": name,
            "arg": hex(arg),
            "code": hex(code),
            "expected_code": hex(want_code),
            "gen_before": hex(before),
            "gen_after": hex(hw.gen),
            "expected_gen": hex(want_gen),
            "writes": [hex(w) for w in hw.writes],
            "ok": ok,
        })
    report = {
        "candidate": "SSDT-G83HR-E4INI",
        "model": "guard + 32-bit RMW (logic only; not AML execution)",
        "cases": rows,
        "passed": len(rows) - bad,
        "failed": bad,
        "status": "PASS" if bad == 0 else "FAIL",
    }
    out = ROOT / "build/logic-sim.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    for r in rows:
        print(f"[{'PASS' if r['ok'] else 'FAIL'}] {r['case']}: code={r['code']} gen={r['gen_before']}->{r['gen_after']}")
    print(f"\n{len(rows) - bad}/{len(rows)} cases passed -> {out}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
