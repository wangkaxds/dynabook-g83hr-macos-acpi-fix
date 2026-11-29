# 07 — Repair Options (final; E + F audit)

> **ERRATA (2026-11-29):** statements below that call patch #20 "dead code" are
> **superseded**. #20 is dead only for the four `_PRW` renamed by #16–#19; other
> `PPRW` consumers still call `GGPE`, so #20 still affects them. See
> `errata/ERRATA-20261129.md` E-4.

> **Round-2 update (2026-11-28):** E3b and G2 changed the B1 verdict. The mechanism is valid,
> but B1 is **NO-GO** until GPP_E_16 is characterized, E4 level-vs-latch is resolved, GEN
> write/lock and S3 persistence are tested, and the #20 confounder is controlled. Current C
> remains the baseline. See `13-E3B-COMPREHENSIVE-AUDIT.md` §8 and `agents/G2-repair-design.md`.
>
> Sources: Agent E (`agents/E-repair-options.md`, SHA256 `757660e2…`), Agent B/C/F/G, local DSDT/SSDT, stable config `469ccc87…`.
> Design only. No register write, EFI/ACPI/BIOS change, or reboot.

## 1. Options

### A — True root fix

- Identify GPP_E_4's board signal/pin configuration and correct PMODE/pull/trigger/routing, or fix the device/handler.
- **Read-only investigation is viable** (GNVS/PADCFG/route/SATA presence); **no safe write path** without vendor schematic/BIOS source.
- Do not write PADCFG/trigger/polarity: risk of lock, wrong mux, SATA DEVSLP damage, false wake.
- A remains the preferred direction only if the board signal is identified and a reversible pin-config fix is proven.

### B — Precise GEN suppression (B1, conditional)

- Keep the stable `_L6F→XL6F` rename; add a new `_L6F` wrapper that replicates the OEM chain (`AL6F` + `CPRT`-gated `P0L6..P3L6`) and finally calls `GEN0(0x000E0004)`.
- Target: `GPI_GPE_EN bit4` at `0xFD6A016C`; observed `0x00010010` → expected `0x00010000` (preserve bit16); bit4 corresponds to GPP_E_4; bit16 is GPP_E_16.
- The wrapper must accept only `0x000E0004`, reject `0`/`0xFFFFFFFF`/other values, use 32-bit `DWordAcc`, read back, and abort on unexpected values.
- `GEN` only gates the GPE/SCI contribution; it does not change PMODE/pull/RX/TX or the SATA DEVSLP function. If GPP_E_4 is a device IRQ/wake, its GPE/wake may be lost; normal GPIO interrupt (`GPI_IS/GPI_IE`) is a separate path and may remain functional (needs verification).
- Optional `CAGS(0x000E0004)` after `GEN0` clears stale `GPI_GPE_STS` bit4 (`0x14→0x04`, preserve bit2). It is a second write and needs separate authorization; `GEN0` alone may suffice if the 2-tier contribution is gated.
- Persistence: the SSDT/rename is persistent; GEN is a runtime register and may be re-set by firmware on S3/reboot. The wrapper re-clears on the next `_L6F`; a `_WAK` hook is outside the minimal B1.
- **Do not install the existing `SSDT-G83-GEN0.dsl`**: it calls `GEN0(\PSW2)`, which is a no-op.

### C — Global hardmask (current baseline)

- `_L6F→XL6F` (#21) + `GGPE 0x6F→0x69` (#20) + RP `_PRW` removal (#16–#19 + RPWAKE non-Darwin).
- Stable: SCI ~24–29/s; suppression, not a root fix.
- On macOS, #20 is dead code and there is no RP `_PRW`; the active suppressor is #21. Bare Linux still storms.
- Keep as the fallback and current production state.

## 2. Comparison

| Dimension | A root fix | B1 precise GEN | C hardmask |
|---|---|---|---|
| Targets proven source | yes | yes (GPP_E_4) | no (whole 0x6F) |
| Feasible without vendor docs | low | medium–high (one write) | high (already stable) |
| Data/function impact | uncertain | if unused SATA/strap: none; if device IRQ: may lose GPE/wake, GPIO IRQ likely separate | all 0x6F events lost |
| Sleep/wake | uncertain | may lose the pad's wake; other 0x6F pads recover | all 0x6F wake lost |
| Persistence | depends | SSDT persistent; GEN may be re-set by firmware | persistent |
| Reversibility | low–medium | high (remove SSDT + reboot) | high |
| Risk | high | medium–high (write/lock/functional) | low (hides problem) |
| Recommendation | read-only only | **conditional, after T1/T2** | **current baseline** |

## 3. Required sequence (design only)

### T0 — current baseline

Stable config `469ccc87…`; SCI ~24–29/s; no `_L6F`, no OEM `_PRW`.

### T1 — read-only pre-check

- GNVS `0x465..0x47D`: `GFPS/GFPI/GBTK/GBTI/GPDI/GPLI`; compare `(v & 0x00FFFFFF) == 0x000E0004`.
- PADCFG0 `0xFD6A0AB0`: PMODE, RX/TX disable, RXSTATE, RXEVCFG, RXINV, route SCI.
- Pin 230/GPIO 324 ownership; `HOSTSW_OWN`, `PAD_OWN`, `PADCFGLOCK`.
- All 2-tier pads: confirm no other `STS&GEN=1`.
- If a device IRQ matches, determine whether it depends on GPE or GPIO IRQ.

### T2 — control (no GEN0) with macOS caveat

- Restore `_L6F` **and OEM `_PRW`** on macOS; the current config removes both. `SSDT-G83-RPWAKE` only defines `_PRW` on non-Darwin, so #16–#19 must be disabled to restore OEM `_PRW`.
- Restoring `_L6F` alone may not reproduce the storm; do not use that as a fix test.
- Expected: storm returns (~300–345/s macOS, ~352/s Linux).
- If T2 does not reproduce, stop; do not proceed to T3.

### T3 — B1

- Add the wrapper + `GEN0(0x000E0004)`; keep `CAGS` optional/second write.
- Expected: `GEN 0x10010→0x10000`, `gpe6F` ≥99% reduction; SCI near 0x6E baseline.
- Readback and abort on unexpected values.

### T4 — persistence

- Cold boot, S3/reboot, repeat. If firmware re-sets GEN, record; consider a `_WAK` hook only if needed.

### T5 — functional regression

Touchpad, Bluetooth, Wi-Fi, fingerprint, SD reader, internal storage, USB, audio, display/Metal, battery, sleep/wake, cold boot.

## 4. Pre-write checklist (all required)

1. Explicit authorization for `GPI_GPE_EN @0xFD6A016C` bit4.
2. DSDT `b97a49fa…`, BIOS 8.60, `PCHS=2`, `LPCB=0xFD000000`.
3. GPP_E_4 identity/ownership/PMODE/PADCFG/lock confirmed; no other 2-tier `STS&GEN=1`.
4. E3 mmap, `/dev/mem` pread, ACPI OperationRegion agree; abort on `0xffffffff`.
5. Read original, mask only bit4, preserve bit16, read back; abort on unexpected.
6. Complete ESP backup including `EFI/BOOT`; USB test ESP; stable config/hardmask rollback.
7. T2 control reproduced the storm; T1 identified the board signal or explicitly accepts the unknown.

## 5. Recommendation

- **Short term:** keep C (stable) and complete T1 read-only.
- **If T1 shows an unused SATA/strap and T2 reproduces:** B1 is the best precise suppression.
- **If T1 shows a critical device IRQ/wake:** do not deploy B1 blindly; either accept the wake trade-off explicitly or pursue A.
- **Never** install the old `GEN0(PSW2)` artifact.
- Any write is a separate authorization; this document does not authorize it.
