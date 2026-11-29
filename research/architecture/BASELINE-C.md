# Baseline C — technical description (no config.plist)

> Derived only from published project records: `research/phase6/PROJECT-FROZEN.md` §1 and
> `snapshot/Hackintosh-Diagnostics/FIX-DESIGN-GPE-0X6F.md` §1 (the latter is marked SUPERSEDED
> as a repair design, but its baseline-C table is a factual record). No plist is included.
> Evidence level: L1 for the patch list/hash, L3 for the cost statement.

## Machine

- Dynabook G83/HR, baseboard `A010D/0001`, SKU `PCR10N`, BIOS 8.60 (2023-07-19).
- macOS 26.7.3, OpenCore 1.0.8 (per freeze record).
- Upstream sibling used only as comparison: G83/HS, BIOS 8.90, Linux.

## C — deployable baseline at freeze

| Item | Value |
|---|---|
| Config SHA256 | `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893` |
| ACPI patches #16–#19 | `_PRW` → `XPRW` for RP03/04/05/08, paired with `SSDT-G83-RPWAKE` |
| ACPI patch #20 | `GGPE` fallback `0x6F` → `0x69` (global, not per-call) |
| ACPI patch #21 | `_L6F` → `XL6F`; no `_L6F` handler is defined |
| Boot argument | `-s0ixecwake` |
| Power | S0ixStandby-related settings |

## Effect and limits

- Observed effect: the 0x6F storm disappears; `GpeLastDispatched=110` (0x6E) and no 0x6F
  in `acpi-wake-gpe`.
- Not a source fix: it removes the `_L6F` handler/auto-enable path. ACPICA does not
  auto-enable 0x6F without a handler in this configuration.
- Cost is **not proven zero**: RP03/04/05/08 wake, TB4 hotplug, Wi-Fi/WWAN wake, sleep
  power and Wi-Fi stability were not tested. SD non-wake was observed but is not attributed
  to C.
- Patch #20 is not the active suppressor for the four renamed `_PRW` consumers; patch #21 is.
  #20 still applies to other `PPRW` consumers.

## Recovery gap

No bootable medium equal to C existed at freeze: the SD EFI was pre-C
(`92ce1a52…`), the local C backup had `OC/` but no `EFI/BOOT`, and there was no USB test ESP
or rollback drill. C recoverability was rated at most R1-.
