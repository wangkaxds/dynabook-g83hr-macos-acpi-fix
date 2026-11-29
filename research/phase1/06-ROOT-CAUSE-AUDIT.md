# 06 — Root-Cause Audit (final; all agents complete)

> **ERRATA (Phase 6):** the claim that patch #20 (`GGPE 0x6F→0x69`) is
> “dead code” is superseded. It is dead only for the four `_PRW` renamed by
> `#16–#19`; other `PPRW` consumers still call `GGPE`. See
> `errata/ERRATA-20261129.md` E-4.

> Evidence base: E2/E3 bundle (34/34 verified), DSDT `b97a49fa…`, Agent A/B/C/F/G reports, local DSDT/SSDT, Linux 6.18 sources.
> Status: mechanism **Level 2**; source-pad identity **Level 3**. No hardware write.

## 1. The four-level answer

### Level 1 — observed facts

1. E2: SD card inserted/removed/reinserted gives steady `gpe6F` **352.4 / 352.4 / 352.3/s**; `gpe6E` ~21/s. B/C first windows (0–4 s / 0–8 s) show `gpe6F` frozen and `STS disabled`, then resume at 352/s.
2. E3: `PCHS=2`, `LPCB=0xFD000000`; direct `(GEI,GED)` = `(2,0),(3,0),(5,0)`; the only `STS=1 & GEN=1 & non-direct` word is group 14/dword 0/bit 4, GPIO 324.
3. `GPI_GPE_STS @0xFD6A014C = 0x14`; `GPI_GPE_EN @0xFD6A016C = 0x10010`; bit4 target mask `0x10`; bit2 status-only; bit16 GEN-enabled but STS=0.
4. `AL6F` pads `PSWP/WLWK/WWKP/PSW2` = GPP_F_5/GPP_C_23/GPP_C_9/GPP_F_4; all `ISME=0`; `CPRT=0`; `P0WK..P3WK=0`.
5. No literal `0x000E0004/0x090E0004/324` in DSDT/SSDT-1..11/dynamic tables; no second 0x6F handler; `_L69`/`_L6D` do not touch GPIO/CAGS.
6. No OEM AML writes `GPI_GPE_EN`; `ISME` reads `STS & GEN`, `CAGS` writes STS only, `SHPO` writes `HOSTSW_OWN`.
7. Linux `RPN2=8`, `PSW2=0x090C0004`; RP08 `_PRW` returns `GPRW(GGPE(PSW2),4)` → `GGPE` returns 0x6F. B/C pauses align with the reader driver's `_PRW` reference drops/re-adds.
8. macOS current config has no `_L6F` (#21) and no RP03/04/05/08 `_PRW` (#16–#19 + `SSDT-G83-RPWAKE` only non-Darwin). Patch #20 is dead code.
9. `SSDT-G83-GEN0.dsl` and `FIX-DESIGN-GPE-0X6F.md` still target `PSW2`; they are obsolete and must not be installed.

### Level 2 — high-confidence inference

- 0x6F is the Intel **2-tier master GPE**. GPP_E is not a direct `(GEI,GED)` group; its pad events aggregate under 0x6F by design.
- A **persistent level** on GPP_E_4 (or a stale latch that re-asserts) with `GEN bit4=1` is the only observed `STS&GEN` source. `_L6F` has no path to clear it, so the 2-tier GPE repeats at the scheduler/workqueue rate (~352/s).
- The RP08 `_PRW`/`PSW2` reference is the **enabler** of 0x6F on Linux; the source pad is independent. E2 only excludes the card's insertion state, not the reader controller's GPE reference. `PSW2=0` is the stronger evidence that the reader pad is not the source.
- The macOS hardmask works by removing the `_L6F` handler/auto-enable, not by fixing the GPIO source.

### Level 3 — hypotheses / unknowns

- **Board-level signal of GPP_E_4**: default NF1 `SATA_DEVSLP_0`, but could be a touchpad/fingerprint/Bluetooth IRQ or a strap. GNVS `GFPS/GFPI/GBTK/GBTI/GPDI/GPLI` were not read. Agent D found `GPLR=0x090E0006` (GPP_E_6) at GNVS `0x978`, used by `I2C1.TPL1` power/reset: GPP_E is a board-used group, so `GPDI=g14p4` is plausible but still unproven.
- **Actual PMODE** (GPIO vs SATA_DEVSLP0), input direction, RX state, RXEVCFG, RXINV, route-SCI, edge-latch state were not read.
- **Who sets GEN bit4**: no AML/driver writer; likely BIOS/FSP/ME/SMM. Exact component and whether it re-writes after S3/reboot are unknown.
- **Exact hardware OR relation** between GPP_E_4 and 0x6F: 2-tier design is documented, but “clear this pad → 0x6F stops” is not directly observed (would require a write experiment).
- **macOS reproduction**: because macOS currently has neither `_L6F` nor `_PRW`, restoring `_L6F` alone may not reproduce the storm. A valid control must restore OEM `_PRW` as well.

### Level 4 — excluded/not supported

- SD-card insertion state as the steady source.
- `PSW2`/RP08 as the active `AL6F` source pad (STS/GEN=0).
- `AL6F` four pads as the source.
- “`EN=0` means the GPE is disabled” (count growth proves EN=1 at detection).
- “352/s is the hardware signal frequency” (it is the OS/workqueue loop rate).
- TGL-H mapping.
- “`GEN0(PSW2)` is a fix” (no-op; wrong pad).

## 2. Direct answers to the nine questions

1. **Is GPP_E_4 the source?** It is the strongest and only observed `STS=1 & GEN=1 & non-direct` candidate. The mechanism is Level 2; the exact board identity is Level 3. It is not yet a Level 1 “proven physical source”.
2. **What board function?** Unknown. Default pin name `SATA_DEVSLP_0`; candidates include SATA DEVSLP/strap, touchpad (`GPDI`), fingerprint (`GFPI`), Bluetooth (`GBTI/GBTK`). Agent D's `GPLR=0x090E0006` (GPP_E_6, `I2C1.TPL1` power/reset) proves the GPP_E group is board-used, making `GPDI=g14p4` plausible; GNVS + PADCFG0 + pin 230 ownership are still needed.
3. **Why is STS persistent?** A level source or a stale latch re-asserts while `GEN=1`; no AML clears it. PADCFG0.RXSTATE and high-frequency correlation will distinguish a device pulling the line, an output/high-Z strap, and a true periodic signal.
4. **Why did firmware enable the GPE?** Firmware-side GPIO configuration sets GEN; no AML/driver writer was found. This is likely a BIOS/FSP default for a pad the Dynabook AML does not handle. The exact component is unknown.
5. **Why does the ACPI chain miss it?** `_L6F` only calls `AL6F` (4 hard-coded pads) and `P*L6` (disabled by `CPRT=0`); no literal group14 reference exists; `CAGS` is never called for group14.
6. **Why both OSes?** Same firmware GPIO/GPE and same incomplete AML. Linux uses the unpatched `_L6F`/`_PRW`; macOS before the hardmask used the same handler. The OSes differ only in the suppression patches.
7. **Why does the global shield work?** Removing `_L6F` prevents handler installation/auto-enable; the 0x6F SCI is no longer serviced. It does not clear or fix GPP_E_4.
8. **Is there a true fix?** Potentially: identify the board signal and correct the pin configuration/interrupt routing, or handle/clear the actual source. If it is an unused SATA/strap, correcting PMODE/pull or disabling its GPE may be the root fix. Without board docs, `GEN0(0x000E0004)` is a precise suppression, not a proven root fix. `CAGS`-only is insufficient.
9. **Is precise shielding safe?** Conditionally: `GEN` gates the GPE/SCI path, not the pad's native function; RMW preserves bit16/bit2; but if GPP_E_4 is a device wake, its wake is lost. Address/readback/firmware-rewrite/persistence must be verified. Not authorized.

## 3. Current causal chain (Level 2)

```
Firmware GPIO config: GPP_E_4 GEN bit4 = 1
        +
GPP_E_4 persistent level / latched source
        ↓
GPIO GPE (STS & GEN) = 1
        ↓
2-tier master GPE 0x6F asserts
        ↓
_L6F → AL6F (4 other pads, all ISME=0) / P*L6 (CPRT=0)
        ↓
no CAGS for group14; GPIO STS bit4 remains
        ↓
ACPICA finish clears PCH GPE0 level, re-enables; source re-asserts
        ↓
~352/s loop (OS/workqueue-limited)
```

Linux additionally has the RP08 `_PRW`/0x6F enable reference; macOS currently removes both `_PRW` and `_L6F`, so the macOS control needs both restored to reproduce.

## 4. What would change the conclusion

- GNVS `0x465..0x479` matching `0x090E0004` → identifies touchpad/fingerprint/Bluetooth; changes the fix from “unused strap” to “device wake/handler”.
- PADCFG0 showing native SATA DEVSLP/output/high-Z → supports the unused-strap/configuration-bug hypothesis; `GEN0` risk lower.
- PADCFG0 showing GPIO input + RXEVCFG level + a device owner → supports device IRQ; `GEN0` only suppresses wake.
- High-frequency correlation showing a constant pad with GPE0 re-asserting → supports level/latch; if the pad toggles at 352 Hz → a real periodic source (different fix).
- A causal write test (clear GEN bit4) would directly test the 0x6F link; **not authorized**.

## 5. Current recommendation

1. Do **not** install any `GEN0` artifact yet.
2. Complete E3b read-only: GNVS `0x465..0x47D`; PADCFG0 `0xFD6A0AB0`; pin 230/GPIO 324 ownership; optional high-frequency correlation. Script `97caf41e…` is ready but not executed; F v2 audit PASS.
3. Agent E recommends **B1 conditionally**, after T1 (GNVS/PADCFG/ownership) and T2 (reproduce without GEN0). C is the current baseline; A is read-only only.
4. T2 on macOS must restore OEM `_PRW` **and** `_L6F`; restoring `_L6F` alone may not reproduce the storm.
5. If the board signal is identified:
   - unused SATA/strap → consider correcting PMODE/pull or `GEN0` as a low-risk precise fix;
   - device IRQ/wake → fix the device/handler or accept `GEN0` with the wake trade-off.
6. Any write requires a separate pre-write checklist and explicit authorization; the stable config/EFI and hardmask remain the rollback.
