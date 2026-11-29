# 04 — Interrupt / Register Mechanism (final synthesis; C/B cross-checked)

> Sources: Agent C (`agents/C-interrupt-mechanism.md`, SHA256 `4a423fbb…`), Linux 6.18 `drivers/acpi/sysfs.c`, `drivers/acpi/acpica/evgpe.c`, `hwgpe.c`; raw `B-removed`/`C-returned` CSV.
> Status: mechanism Level 2; source pad identity Level 3.

## 1. Count semantics

`gpe_show` prints one line per GPE:

- `EN` = hardware enable-register bit (`ACPI_EVENT_FLAG_ENABLE_SET`);
- `STS` = hardware status bit (`ACPI_EVENT_FLAG_STATUS_SET`);
- `enabled/disabled` = software `enable_for_run`;
- `masked/unmasked` = `mask_for_run`.

`acpi_ev_detect_gpe()` increments the count **only after** `(status_reg & enable_reg)` is non-zero. Therefore **count growth itself proves the EN bit was 1 at the detection instant**. A 1 Hz userspace sample catching `EN=0` is not evidence that the GPE is disabled.

## 2. Why `EN=0` is sampled so often

`acpi_ev_gpe_dispatch()` disables the GPE before dispatch; `acpi_ev_finish_gpe()` clears the level status and conditionally re-enables it after the AML method completes. 0x6F uses an AML method, so the disable window includes the `kacpid_wq`/`kacpi_notify_wq` round trips (~2.6 ms). At 352/s, the loop period is ~2.84 ms; most 1 Hz samples therefore land in the EN=0 window.

## 3. Raw-sample distribution (374 samples, recomputed)

| State | Share |
|---|---:|
| `STS enabled` (EN=0, STS=1) | 91.2% |
| `EN STS enabled` (EN=1, STS=1) | 5.1% |
| `STS disabled` (software disabled) | 3.7% |
| `EN=1 / STS=0` | 0 |

`EN=1/STS=0` never occurs: the source is a **persistent level**, not a pulse train.

## 4. Correction to the earlier interpretation

The earlier statement "`STS disabled` samples still show count growth" is **false**. The 14 `STS disabled` samples are all pause windows:

- B-removed 0–4 s: `gpe6F = 432151` frozen; `gpe6E` +21/s; flags `STS disabled`; at 5 s `STS enabled`, `gpe6F = 432393` then 352/s.
- C-returned 0–8 s: `gpe6F = 536155` frozen; `gpe6E` +21/s; flags `STS disabled`; at 9 s `STS enabled`, `gpe6F = 536310` then 352/s.

These pauses are **reader-driver `_PRW` reference drops/re-adds**, not measurement noise. During the pause, `gpe6F` is genuinely not dispatched; `gpe6E` continues.

## 5. Runtime enabler: RP08 `_PRW`

- E3 `RPN2=8`, `PSW2=0x090C0004` (group 12 / GPP_F_4).
- DSDT RP08 `_PRW` → `GPRW(GGPE(PSW2), 4)`; `GGPE` returns `0x6F` because group 12 is not one of the direct `(GEI,GED)` entries.
- ACPICA `acpi_setup_gpe_for_wake()` sets up the 0x6F wake reference; the reader driver holds/releases it during card removal/reinsert. `PSW2` itself has STS/GEN=0: it is the **enabler**, not the source.
- The source pad is the separate `GPP_E_4` candidate.

## 6. Causal chain (current, Level 2)

1. RP08 `_PRW` (and possibly other non-direct `_PRW` devices) holds the 2-tier master GPE 0x6F enable reference.
2. A separate 2-tier pad, `GPP_E_4`, is asserted and its GPIO GPE `GEN` bit4 is enabled.
3. 0x6F dispatches; `_L6F` processes `AL6F`'s four pads, all `ISME=0`, and `CPRT=0` skips `P*L6`; no AML path clears GPP_E_4's STS.
4. The level source re-asserts immediately; `acpi_ev_finish_gpe()` clears the level status and re-enables; the loop repeats at the scheduler/workqueue rate (~352/s).
5. The hardmask `_L6F→XL6F` removes the handler/auto-enable; the 0x6F SCI disappears. That is suppression, not a source fix.

## 7. CPU cost

Agent C's independent boot sample: 96,031 events / 4:14 CPU on one CPU-0 kworker → ≈2.64 ms/event, consistent with the 2.84 ms loop. Attribution to the ACPI/SCI path is Level 2/3; worker name `-events` is not definitive. Use `schedstat`/`perf` to confirm; do not convert GPE count directly to CPU%.

## 8. Evidence status

| Claim | Level |
|---|---|
| Count increments only when EN=1 at detection | **L1** (source + data) |
| EN=0 samples are dispatch-disable windows | **L1/L2** |
| Source is persistent level, not pulse train | **L2** (EN=1/STS=0 never observed) |
| RP08 `_PRW` holds the 0x6F enable reference | **L2** (RPN2=8, pause correlation) |
| GPP_E_4 is the source pad | **L3** (identity/board signal unknown) |
| 352/s is the hardware signal frequency | **L4 — not supported**; it is the OS/workqueue loop rate |

## 9. Next read-only checks

1. High-frequency (≥2 kHz) correlation of `0x186D/0x187D`, `0xFD6A014C/0xFD6A016C`, `PADCFG0.RXSTATE`, and `gpe6F`.
2. `PADCFG0` PMODE/RXEVCFG/RXINV/route-SCI.
3. GNVS `0x465..0x479` and pin 230/GPIO 324.
4. `schedstat`/perf for handler cost; trace the reader driver's `_PRW` reference.

The only causal write test (clear GPP_E_4 GEN bit4) is **not authorized** and must wait for the source-device identification and a separate pre-write checklist.
