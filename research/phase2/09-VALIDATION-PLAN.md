# 09 — Validation Plan (final; E/F design)

> **ERRATA (2026-11-29):** statements below that call patch #20 "dead code" are
> **superseded**. #20 is dead only for the four `_PRW` renamed by #16–#19; other
> `PPRW` consumers still call `GGPE`, so #20 still affects them. See
> `errata/ERRATA-20261129.md` E-4.

> **Round-2 update (2026-11-28):** B1 validation must include GPP_E_16, level-vs-latch,
> GEN write/lock, S3 persistence, and the #20 confounder. Full plan: `13-E3B-COMPREHENSIVE-AUDIT.md`
> §11; design details: `agents/G2-repair-design.md`.
>
> Design only. No write, EFI/ACPI/BIOS change, or reboot is authorized by this document.
> Basis: Agent F safety/performance plan, Agent C interrupt model, Agent A/B mapping, Agent G red-team.

## 1. Test states

| State | `_L6F` | RP `_PRW` | `GEN0(GPP_E_4)` | Purpose |
|---|---|---|---|---|
| S0 — current stable | removed (#21) | removed (#16–#19 + RPWAKE non-Darwin) | none | baseline, no storm |
| S1 — original unshielded | restored | restored | none | reproduce the storm |
| S2 — enabler-only control | removed | restored | none | test whether `_PRW` alone enables 0x6F |
| S3 — precise suppression | restored | restored | yes | stop the source, preserve other functions |
| S4 — true root fix | restored | restored | none (or pin-config fix) | only if the board signal is identified |

> macOS caution: restoring `_L6F` alone (S1 without `_PRW`) may **not** reproduce the storm, because the current config has no `_PRW`. S1 must restore OEM `_PRW` as well. Do not treat a negative S1-only test as evidence that `GEN0` works.

## 2. Measurement protocol

- Environment: same macOS/Linux version, power state, background processes, external devices, sample duration.
- `gpe6F`, `gpe6E`, `sci`, `gpe_all`: 3 × 60 s; report first/last, 10 s bins, steady rate.
- CPU: `kernel_task`, idle %, per-CPU; package power; C-state residency; temperature/fan; battery.
- Handler cost: `schedstat`/`perf`/`bpftrace` per dispatch (ns/cycles); do **not** equate GPE count to CPU%.
- Latency/behavior: input latency, audio, display, network.
- Logs: `dmesg`/`journal`/`pmset -g log`/`ioreg` assertions.

## 3. Acceptance criteria

### Precise suppression (S3)

- `gpe6F` steady rate reduced by **≥99%** vs S1; SCI near the 0x6E-only baseline.
- `GEN @0xFD6A016C` readback: bit4=0, bit16 preserved (`0x10010 → 0x10000` expected).
- `STS @0xFD6A014C` bit4 cleared (`0x14 → 0x04` expected), bit2 preserved.
- No new ACPI errors; no unexpected device loss.
- Persistence: test after cold boot and S3; if firmware rewrites GEN, record it and re-evaluate.

### Functional regression (all states)

Touchpad; Bluetooth; Wi-Fi; fingerprint; SD reader; internal storage; USB; audio; display/Metal; battery/charging; sleep/wake; cold boot/reboot. Any regression fails the state.

### True root fix (S4)

Must both stop the storm and preserve the pad's normal function/wake. If it only disables a wake, it is suppression, not a root fix.

## 4. macOS control details

- Current: no `_L6F`, no RP `_PRW`. If S1 restores only `_L6F`, 0x6F may not be enabled; the test is inconclusive.
- Restore OEM `_PRW`: disable patches #16–#19; `SSDT-G83-RPWAKE` only defines `_PRW` on non-Darwin, so it will not override.
- Restore `_L6F`: disable #21.
- Then add `GEN0(0x000E0004)`/`CAGS(0x000E0004)` only under separate authorization.
- Keep `#20` as-is; it is dead code.

## 5. Rollback

- Complete ESP backup including `EFI/BOOT`; test on a USB ESP first.
- Stable config `469ccc87…` and `Backups/stable-hardmask-20261127-1938/` remain the rollback.
- If boot fails, use <PHONE_LABEL> rescue; do not modify its EFI.
- Re-enable #21 hardmask if the precise fix fails.

## 6. Pre-write gates

1. Explicit authorization for the named register/bit/experiment.
2. DSDT hash `b97a49fa…`, BIOS 8.60, `PCHS=2`, `LPCB=0xFD000000`.
3. GPP_E_4 identity/ownership/PMODE/PADCFG/PADCFGLOCK confirmed.
4. E3 mmap, `/dev/mem` pread, and ACPI OperationRegion read agree; abort on `0xffffffff`.
5. Read original, compute mask, write only bit4, read back, preserve bit16/bit2; abort on unexpected value.
6. Full ESP backup + USB test ESP + rollback ready.

## 7. Explicit non-goals

- No global GPE 0x6F enable/disable write as the first experiment.
- No `CAGS`-only as a “fix” (level source will re-latch).
- No BIOS flash; no V8.90 resumption.
- No claim of success from interrupt count alone.
