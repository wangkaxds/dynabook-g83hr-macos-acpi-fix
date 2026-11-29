#!/usr/bin/env python3
"""Static safety checks for the G83/HR E4 SSDT candidate.

Checks the ASL source and the compiled AML. This is a *static* check:
it does not execute AML and does not touch hardware.

Exit code 0 = all checks pass; 1 = at least one failure.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DSL = ROOT / "src/acpi/SSDT-G83HR-E4INI.dsl"
AML = ROOT / "build/SSDT-G83HR-E4INI.aml"
DISASM = ROOT / "build/disasm.dsl"

FORBIDDEN_NAMES = ["_L6F", "_PRW", "_WAK", "_PTS", "XPRW"]
FORBIDDEN_CONSTANTS = ["0x187D", "0x186D", "0x187C", "0x186C"]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def check_dsl() -> list[dict]:
    text = read(DSL)
    # Strip ASL comments: a comment must not count as a definition/reference.
    code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    code = re.sub(r"//.*", "", code)
    results = []

    def add(name: str, ok: bool, detail: str) -> None:
        results.append({"check": name, "ok": ok, "detail": detail})

    for name in FORBIDDEN_NAMES:
        add(f"no {name}", name not in code, "no definition/reference" if name not in code else "found")

    for const in FORBIDDEN_CONSTANTS:
        add(f"no {const}", const not in code, "no PCH GPE0 register constant")

    add("darwin gate", text.count('_OSI ("Darwin")') >= 2, "both _INI and E4G0 are Darwin-gated")
    add("only expected externals", text.count("External (") == 3
        and "External (\\LPCB" in text and "External (\\PCHS" in text and "External (\\PCHL" in text,
        f"{text.count('External (')} External declaration(s)")
    add("E4-only argument", "0x000E0004" in text, "only group 14 / pin 4 accepted")
    add("bit4 mask", "0xFFFFFFEF" in text, "clear bit4 only")
    add("full-dword readback", "LEqual (Local2, And (Local0, 0xFFFFFFEF))" in text
        and "LEqual (Local2, Local0)" in text,
        "success by full-dword equality; no-take only if readback == original")
    add("PADCFGLOCK guard", "0x006A0098" in text and "Return (0x11)" in text, "GEN lock checked")
    add("HOSTSW guard", "0x006A00BC" in text and "Return (0x12)" in text, "ACPI ownership checked")
    add("PCH table guard", "PCHS" in text and "PCHL" in text and "0x0D" in text, "LP table selection")
    add("MISCCFG identity", "0x0E0432FB" in text and "Return (0x0E)" in text
        and "Return (0x10)" in text, "known-good 0x0E0432FB; 0xC/unknown rejected")
    add("PADBAR guard", "0x006A000C" in text and "0x0700" in text, "community window checked")
    add("PADCFG0 guard", "0x06BE3F00" in text and "0x00080100" in text, "E4 identity mask checked")
    add("LPCB guard", "0xFD000000" in text, "PM base checked")
    add("no restore-to-1 path", "Store (One, E4ER)" not in text
        and "Store (Local0, E4ER)" not in text, "no re-enable / no restore write")
    add("single E4ER write", text.count("Store (Local1, E4ER)") == 1
        and text.count("E4ER)") == 1, "only the masked value is written")
    add("serialized", "Method (E4G0, 1, Serialized)" in text, "AML serialization")
    return results


def check_aml() -> list[dict]:
    results = []
    if not AML.exists():
        return [{"check": "aml exists", "ok": False, "detail": str(AML)}]
    data = AML.read_bytes()
    results.append({"check": "aml header", "ok": data[:4] == b"SSDT", "detail": data[:4].decode("latin1")})
    length = int.from_bytes(data[4:8], "little")
    results.append({"check": "aml length", "ok": length == len(data), "detail": f"{length}/{len(data)}"})
    results.append({"check": "aml checksum", "ok": sum(data) % 256 == 0, "detail": f"{sum(data) % 256}"})
    oem = data[10:16].rstrip(b" \0")
    results.append({"check": "oem id", "ok": oem == b"G83HR", "detail": repr(oem)})
    for name in FORBIDDEN_NAMES:
        raw = name.encode("ascii")
        results.append({"check": f"aml no {name}", "ok": raw not in data, "detail": "4-char name scan"})
    return results


def check_disasm() -> list[dict]:
    if not DISASM.exists():
        return [{"check": "disasm exists", "ok": False, "detail": str(DISASM)}]
    text = read(DISASM)
    results = []
    for name in FORBIDDEN_NAMES:
        results.append({"check": f"disasm no {name}", "ok": name not in text, "detail": "symbol scan"})
    writes = len(re.findall(r"^\s*E4ER = ", text, re.M))
    results.append({"check": "exactly one E4ER write", "ok": writes == 1, "detail": f"{writes}"})
    results.append({"check": "write target is Local1", "ok": "E4ER = Local1" in text
        and "E4ER = Local0" not in text and "E4ER = One" not in text,
        "detail": "masked value only; no restore/re-enable"})
    results.append({"check": "E4RS present", "ok": "Name (E4RS" in text, "detail": "readback name"})
    return results


def main() -> int:
    results = check_dsl() + check_aml() + check_disasm()
    failed = [r for r in results if not r["ok"]]
    report = {
        "candidate": "SSDT-G83HR-E4INI",
        "status": "PASS" if not failed else "FAIL",
        "checks": results,
        "note": "Static checks only. No AML execution, no hardware access.",
    }
    out = ROOT / "build/static-check.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    for r in results:
        print(f"[{'PASS' if r['ok'] else 'FAIL'}] {r['check']}: {r['detail']}")
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed -> {out}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
