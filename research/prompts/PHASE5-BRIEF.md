# Phase 5 — E3b-3 evidence audit, causal closure, macOS precise-fix design

> Read-only. C remains installed and is the only deployable baseline. No hardware register
> write, no B1/T4a/GEN0/CAGS, no EFI/config/SSDT/ACPI/BIOS/EC/NVRAM change, no kext, no
> test ESP creation, no reboot/Linux, no sleep experiment. Analysis, public research,
> offline code reading, existing-system read-only checks, and design only.

## 1. Imported E3b-3 data

- SD source: `<SD_VOLUME>/gpe-diag/e3b3-600969b7-20261128T233316Z/`
- Workspace copy: `phase5/raw-data/e3b3-600969b7-20261128T233316Z/`
- boot_id: `<UUID>`
- script SHA256: `faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01`
- DSDT SHA256: `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`
- Total manifest 66 entries; run 44; fingerprint 3; all verified OK. Plan and VOID
  fingerprint manifests also OK. Do not regenerate raw-data hashes.
- `fingerprint-VOID-markers-not-visible/` is a **void run** and must not be used as a
  formal result.
- `capture/pins-E4-E16-neighborhood.txt` is empty; `capture/pinctrl-INT34C5-00-*` exist.
  The `run/capture/` directory has only `usb-06cb_00d4.txt`; the script's GPIO capture
  failed due the VFAT colon filename. Supplementary pinctrl/GPIO files exist at the
  top-level `capture/`; classify them as **supplementary**, not the original run capture.
- The reported independent 10 s `gpe6F` recheck (delta 3632) is **not present as a raw
  file** in this directory; treat it as DSH-report context unless another raw file is found.

## 2. DSH/Report claims to re-check (not accepted as verified)

- E4: GPIO324, PADCFG0 `0x00080102`, PADCFG1 `0x30`, PMODE0, level, SCI, TXDIS1,
  599/599 RX=1, STS4=1, GEN4=1, baseline `gpe6F` 360.8/s, HOSTSW bit4=0, PAD_OWN=0,
  PADCFGLOCK bit4=0, pinmux MUX/GPIO UNCLAIMED.
- E16: GPIO336, PADCFG0 `0x02080100`, PADCFG1 `0x3C`, GPIO input + SCI, **edge**, STS16=0,
  GEN16=1, enabled but not observed.
- PCH 5 s: 100/100 STS=1, EN bit7=0, STS byte `0x80`, EN byte `0x62`, `gpe6F` delta 0,
  SCI delta 105, `gpe6E` ~21/s; later 10 s recheck `gpe6F` delta 3632.
- Methods: mmap/pread/dd agree; BusyBox `devmem` applet missing; manual `0xFFFFFFFF`
  command still unknown.
- Fingerprint: Synaptics USB WBDI `06CB:00D4`, USB Remote Wakeup capability,
  `usb_candidate_present=true`, `usb_candidate_bound=true`; SPI1/SPI2 `FPNT._STA=0`;
  formal 300-sample press: RX/STS/GEN unchanged, `gpe6F` ~363.3/s; first press VOID.
- MISCCFG raw `235156219` = `0x0E0432FB`, dw0=2, dw1=3, dw2=4, contains_0xC=false.
- SANV parse failed/skipped. VFAT colon filename caused partial pinctrl capture failure.

## 3. Known overclaims / traps to correct

1. `PIN-IDENTITY.md` calls `SATA_DEVSLP_0` the “板级功能名”. It is the **Intel native
   multiplexed function name**, not a Dynabook board net. E4 currently `PMODE=0` GPIO.
2. `ISH_GP_7` is the native name for E16, not a proven board function.
3. `usb_candidate_bound=true` is computed from the USB **device** driver (`usb` generic
   host driver), not a fingerprint function driver. `lsusb -t` shows interface 0
   `Driver=[none]`. Do not call the fingerprint “driver-bound/functional”.
4. 599/599 RX=1 over 30 s is a **30 s observation**, not “forever high”.
5. `pinmux`/`gpioinfo` UNCLAIMED proves no Linux pinctrl/gpiolib consumer at sample time;
   it does not exclude ACPI/SMM/EC/firmware.
6. mmap/pread/dd agreement is one access-method cross-check, not three independent
   hardware evidence sources.
7. USB Remote Wakeup capability does not prove E4 participates in wake.
8. Fingerprint press showing no E4 change weakens the sideband hypothesis but does not
   prove no auxiliary detect/wake line.
9. E16 `STS=0` does not prove future safety; edge-triggered, GEN=1, ACPI-owned.
10. The PCH 5 s `STS=1/EN=0/gpe6F=0` is **not automatically** “normal ACPICA dispatch
    window”; a 5 s continuous pause needs a mechanism.
11. MISCCFG dw2=4 vs DSDT `GEI=[2,3,5]` is a potential routing contradiction; do not
    hand-wave it because the sibling matches.
12. The 10 s recheck is not in the raw files; if used, label it as DSH-report context.

## 4. Agent outputs

- `A-data-audit.md`
- `B-gpe-pause-analysis.md`
- `C-gpio-routing-audit.md`
- `D-physical-net-review.md`
- `E-causal-experiment-design.md`
- `F-macos-layered-design-v2.md`
- `G-recovery-rollback-plan.md`
- `H-independent-redteam.md`

Each agent writes only its own file under `phase5/`. Use L1–L4 levels, exact file/line/
offset references, and distinguish raw observation, source/doc support, mechanism
inference, cross-model analogy, and unverified hypothesis. No majority vote; conflicts
go to raw data/source. No new hardware sampling.
