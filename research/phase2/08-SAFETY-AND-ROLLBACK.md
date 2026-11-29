# 08 — Safety, Rollback, Performance & Functional Validation (final; F audit)

> Sources: Agent F (`agents/F-safety-validation.md`, SHA256 `494e89ce…`), Agent G (`agents/G-redteam.md`), Agent A/C.
> Status: audit complete for the existing read-only scripts; no hardware write, EFI/ACPI/BIOS change, or reboot performed.

## 1. Read-only script audit

| Script | Hardware read-only | Notes |
|---|---|---|
| `gpe_sampler.py` | **PASS** | reads sysfs/proc; writes only result files |
| `gpe_e3_probe.py` | **PASS** | `/dev/mem` `O_RDONLY`; `mmap` `PROT_READ`; no `pwrite`/`ioctl` |
| `gpe_e3_compare.py` | **PASS** | reads JSON only |
| `gpe_e2_three_phase.sh` | **PASS** | unmounts SD, copies results; no `/dev/mem`/PCI/sysfs write |
| `run_bc.sh` | **PASS** | calls the above |
| `linux-gpe-diag.sh`, `verify_gpe_fix.sh` | not E3 path | reviewed separately; do not use as E3 evidence |

No `O_RDWR`, `PROT_WRITE`, `pwrite`, `ioctl`, `setpci` write, `devmem` write, `outb`, `reboot`, EFI/disk write found.

## 2. Non-blocking defects (must not reuse for a write path)

| ID | Defect | Impact |
|---|---|---|
| F-1 | `check_addr()` checks only the start address | read can cross into System RAM; use `check_range()` per page |
| F-2 | Any `addr >= 0x80000000` not in iomem is allowed | too broad for writes; require `GPI0._CRS`/`INT34C5:00` |
| F-3 | `pad == 0` is treated as group0/pin0 | P0WK..P3WK display group0 STS (`0x220408`), not the real pad |
| F-4 | `PCHS` read failure silently selects GPCH | wrong community/offset; write path must hard-fail unless `PCHS==2` |
| F-5 | Full scan includes GPCL groups `0x6B/0x6C` outside `GPI0._CRS` | read-only tolerated; write path must iterate `_CRS` only |
| F-6 | `mmap` invalid MMIO can SIGBUS | prefer `pread` or ACPI OperationRegion for writes |
| F-7 | `--label` path traversal | low risk; validate `[A-Za-z0-9._-]+` |
| F-8 | `int(parts[0], 0)` may reject leading zero | use base 10 |

**E3b script audit (F v2, `5a38ff8a…`)**: hardware read-only **PASS**; patched script `97caf41e…`; `--plan-only`/default GNVS safe; `--read-pad` **approved for one read-only run** after plan-only checks. The three prior defects are fixed (`check_mmio` requires `INT34C5/6`; `decode_target` checks `valid`; `rxpadstsel` bit29; `PMODE` 3-bit; `LPCB==0xFD000000`). Remaining non-blocking caveats: `plausible` only rejects all-0xFFFFFFFF; `write_outputs` failure does not change exit code; `PAD_OWN` is 2-bit in this DSDT; check output files exist.

## 3. Address chain and read-path caveat

```
LPCB = 0xFD000000
GPCL[14] community = 0x6A0000
STS = 0xFD6A014C
GEN = 0xFD6A016C
bit = 4, mask = 0x00000010
observed STS = 0x14, GEN = 0x10010
```

- `0xFD6A0000` is outside PNP0C02 `0xFD000000–0xFD68FFFF` but inside `\_SB.GPI0._CRS` `Memory32Fixed(LPCB+0x6A0000, 0x10000)`; `GPI0._HID` returns `INT34C5` for this boot.
- PNP0C02 is the PCHRESV region, not the GPIO validator.
- `0xffffffff` vs mmap remains unresolved. F/A suggest it was a different read path/address (strict devmem would return `-EPERM`, not all ones). **Any future write must read back through the same ACPI OperationRegion path.**
- Do not use `/dev/mem` write to bypass the discrepancy.

## 4. Pre-write gates (separate authorization required)

| Gate | Requirement |
|---|---|
| 0 | Explicit user authorization for a named register/bit/experiment |
| 1 | Firmware identity: DSDT hash `b97a49fa…`, BIOS 8.60, `PCHS=2`, `LPCB=0xFD000000` |
| 2 | Pad identity/ownership: GPCL[14]=GPP_E, `PADCFG0` PMODE, `PAD_OWN`, `HOSTSW_OWN`, `PADCFGLOCK`; provenance of GEN bit4 |
| 3 | Read-path consistency: E3 mmap, `/dev/mem` pread, and ACPI OperationRegion read agree; if not, stop |
| 4 | Write sequence: read original, compute mask, write only target bit, read back, preserve bit16/bit2; abort on `0xffffffff`/unexpected value |
| 5 | Rollback: complete ESP backup including `EFI/BOOT`, USB test ESP, stable config `469ccc87…`, hardmask restore |

### Backup gap

F found the stable backup has `OC/` but **no `BOOT/`**, and its `SHA256SUMS` has one self-entry mismatch (175/176 OK). Before any write:
- make a complete ESP backup (both `BOOT/` and `OC/`), verify with SHA256;
- test on a USB ESP first, not the internal ESP;
- keep the hardmask config and a no-write baseline.

## 5. Rollback

1. Keep `Backups/stable-hardmask-20261127-1938/` (config `469ccc87…`) untouched.
2. If a test SSDT is installed, revert to the stable config/EFI; do not edit the hardmask in place.
3. If the machine fails to boot, use the <PHONE_LABEL> rescue EFI; do not modify its EFI.
4. Restore `_L6F→XL6F` hardmask if the precise fix fails.
5. Re-verify config SHA and `ocvalidate`.

## 6. Performance measurement (design only)

Do **not** equate GPE count to CPU%. Measure:

- GPE 0x6F / SCI rate (1 s and 10 s windows);
- `kernel_task`/CPU idle, package power, C-state residency, temperature/fan, battery;
- handler cost: `perf`/`schedstat`/`bpftrace` per dispatch (ns/cycles), A/B against the hardmask;
- functional matrix: touchpad, Bluetooth, Wi-Fi, fingerprint, SD reader, internal storage, USB, audio, display/Metal, sleep/wake, cold boot/reboot.

GPE count is a trigger rate, not a CPU percentage. A 352/s storm can be cheap or expensive; only handler cost + power/C-state data can quantify it.

## 7. Current safety state

- Stable macOS config `469ccc87…` untouched.
- EFI/SSD/SD `EFI/` untouched.
- No register write, no ACPI/BIOS change, no reboot.
- The existing `SSDT-G83-GEN0.dsl` targets `PSW2` and is obsolete; do not install.
