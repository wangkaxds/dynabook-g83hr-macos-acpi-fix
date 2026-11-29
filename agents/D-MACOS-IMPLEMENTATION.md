# D — macOS/OpenCore implementation (Layer 1)

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> **Author:** main agent (Phase 7 implementation). This is the implementation
> record; it is **not** an independent subagent report. Independent review is
> in `agents/E-TEST-AND-RECOVERY.md` and `agents/H-INDEPENDENT-REDTEAM.md`.
>
> **Status (Phase 7 record):** offline build and review. **Update 2026-11-28:**
> the maintainer's unit executed the candidate (Layer 1, then Layer 2a); see
> `evidence/phase8/` and `docs/architecture/LAYER1.md`. The build and tests in
> this document remain offline.

## 1. Goal

A minimal, reviewable, Darwin-only SSDT that clears **only** `GPI_GPE_EN` bit 4
for **GPP_E_4**, while:

- keeping the full C baseline (`_L6F` absent, `#16–#21` untouched);
- not touching PCH `GPE0_EN` (0x187D) or the shared GPE 0x6F;
- preserving E16 (`GEN` bit 16) and every other bit;
- failing closed with a readable result code.

## 2. Files

| File | Role |
|---|---|
| `src/acpi/SSDT-G83HR-E4INI.dsl` | ASL source (`ee526751…`, with oracle readers) |
| `build/SSDT-G83HR-E4INI.aml` | compiled AML, 1071 bytes (`d3529f01…`) |
| `build/disasm.dsl` | iasl disassembly for review |
| `scripts/build.sh` | compile + disassemble + checks + hashes |
| `scripts/check_candidate.py` | 41 static checks |
| `scripts/check_namespace.py` | OEM namespace collision precheck |
| `tests/simulate_guard.py` | 25-case guard/RMW logic model |

## 3. ASL structure

```
DefinitionBlock ("", "SSDT", 2, "G83HR", "E4INI", 1)
  External (\LPCB, FieldUnitObj)
  External (\PCHS, FieldUnitObj)
  External (\PCHL, IntObj)
  Scope (\_SB)
    Name (E4RS, 0xFFFF)
    Method (E4G0, 1, Serialized)   // the only register writer
    Device (E4MK)                  // fake node for _INI
      _HID "GABF001", _UID 0, _STA 0x0F
      _INI: If (_OSI("Darwin")) E4RS = E4G0(0x000E0004)
    Device (E4R0..E4R4)            // read-only oracle readers
      _STA: If (E4RS & bit) Return(0x0F) Else Return(0x0B)
```

No `_L6F`, `_PRW`, `_WAK`, `_PTS`, no PCH `GPE0_EN`, no E16 mask.

## 4. Guards (ordered, fail-closed)

| Code | Condition |
|---:|---|
| `0x02` | `Arg0 != 0x000E0004` |
| `0x03` | `\LPCB == 0` or `0xFFFFFFFF` |
| `0x04` | `\LPCB != 0xFD000000` |
| `0x0D` | `\PCHS != \PCHL` |
| `0x05` | `PADBAR & 0xFFFF != 0x700` |
| `0x0E` | `MISCCFG` has `0xC` in `GPE0_DW0/1/2` (GPP_E direct) |
| `0x10` | `MISCCFG` read is `0`/`0xFFFFFFFF` |
| `0x11` | `PADCFGLOCK` read is `0`/`0xFFFFFFFF` |
| `0x12` | `HOSTSW_OWN` read is `0`/`0xFFFFFFFF` |
| `0x0F` | `_OSI("Darwin")` false (refuse to touch hardware on another OS) |
| `0x06` | `(PADCFG0 & 0x06BE3F00) != 0x00080100` (E4 identity; E16 fails) |
| `0x07` | `PADCFGLOCK.bit4 == 1` |
| `0x0C` | `HOSTSW_OWN.bit4 != 0` |
| `0x0B` | `GEN` read is `0`/`0xFFFFFFFF` |
| `0x08` | `GEN.bit4` already 0 |
| `0x09` | write did not take (readback bit4 still 1) |
| `0x0A` | any other dword change (bit4 may be 0 or 1); no restore, no retry |

## 5. The only write

```text
GPI_GPE_EN (LPCB + 0x006A016C, dword)
  new = old & 0xFFFFFFEF        // clear bit 4
  readback: new == old & 0xFFFFFFEF
```

- 32-bit `DWordAcc` field; `Serialized` method.
- Readback is **full-dword equality**, not just bit16; a partial write or a
  changed neighbour bit triggers `0x0A`; the method stops without restoring (bit4 may be 0 or 1 depending on the readback).
- No path writes bit4=1; no retry; no in-band re-enable.
- The race with firmware/OS writers is real and is documented, not solved by
  `Serialized` (AML serialization does not lock hardware).

## 6. Build and test results (offline)

| Check | Result |
|---|---|
| `iasl` 20260930 | 0 errors, 0 warnings, 6 remarks |
| AML | 1071 bytes, header/length/checksum/OEM ID OK |
| static checks | 41/41 |
| logic model | 25/25 |
| namespace precheck | 0 candidate-name conflicts (private OEM ACPI) |
| forbidden names/constants | none |
| `E4ER` writes | exactly 1 (masked value only; no restore) |

E's independent review caught a real defect: the earlier `MISCCFG` check was a
text-only match and the AML did not contain the guard. It is now in the AML and
verified by the disassembly; the readback was also strengthened to full-dword.

## 7. What the 2026-11-28 run did and did not prove

Proved on the test unit: macOS loads the table, executes `_INI` before the
oracle readers, `E4G0` returns `0x00`, and the full-dword readback matches the
masked value. Layer 2a (OEM `_L6F` restored) produced no 0x6F storm at boot or
after a 67 s resume.

Still not proved: live GEN persistence after `_INI`/resume, long-term
stability, E16 future behaviour, and any result on another unit.

## 8. Deployment

Executed on the maintainer's unit only, under a one-off authorization. **Do not
install on another unit.** See
`docs/installation/CANDIDATE-NOT-FOR-INSTALL.md`,
`docs/recovery/RECOVERY-MEDIA-GAP.md`, and
`agents/E-TEST-AND-RECOVERY.md` for the gates.
