# Tests

Two offline layers; neither touches hardware or executes AML.

## 1. Static safety checks

`scripts/check_candidate.py` — 39 checks on the ASL, AML header, and
disassembly:

- no `_L6F`, `_PRW`, `_WAK`, `_PTS`, `XPRW`;
- no PCH GPE0 constants (`0x187D`, `0x186D`, …);
- `_OSI("Darwin")` gate present;
- only the expected externals (`\LPCB`, `\PCHS`, `\PCHL`);
- only `0x000E0004` accepted;
- bit4 mask `0xFFFFFFEF`, bit16 check `0x10000`;
- `LPCB`, `PCHS/PCHL`, `PADBAR`, `MISCCFG`, `PADCFG0`, `PADCFGLOCK`, `HOSTSW` guards;
- no unconditional `Store(One, E4ER)`;
- AML signature/length/checksum/OEM ID;
- two `E4ER` writes in the disassembly (mask + restore).

Output: `build/static-check.json`.

## 2. Logic model

`tests/simulate_guard.py` — 20 cases of the guard + RMW decision table:

- nominal: `0x10010 → 0x10000`, bit16 preserved;
- wrong pad, bad LPCB, bad PADBAR, PCH mismatch, MISCCFG direct, E16 identity,
  locked, host-owned, already masked;
- write did not take (`0x09`, no change);
- other-bit/bit16/readback glitch (`0x0A`, original restored);
- all-ones/zero reads (`0x0B`), readback all-ones (`0x09`);
- other bits preserved (`0xFFFF0010 → 0xFFFF0000`).

Output: `build/logic-sim.json`.

## 3. Namespace precheck

`scripts/check_namespace.py` scans OEM ACPI disassembly for definitions of
`E4MK`/`E4G0`/`E4RS`/… and reports collisions (0 expected). It needs the OEM
`.dsl` tables:

```bash
python3 scripts/check_namespace.py --acpi-dir /path/to/ACPI
```

`build/namespace-check.json` in this repo is the result against the research
unit's DSDT/SSDTs. A clean clone can verify the committed file's hash but
cannot regenerate the check without those tables. This is a **private-ACPI
supplement**, not a substitute for the static checks.

## What is not tested

- AML execution (no interpreter is run; SystemMemory reads could touch real
  MMIO, so this is deliberate).
- macOS `_INI` reachability or ACPICA order.
- Hardware writability, SMM/trap behaviour, S0ix resume.
- Storm suppression (C already suppresses 0x6F).

These must be validated only after the recovery medium and a separate hardware
authorization exist.
