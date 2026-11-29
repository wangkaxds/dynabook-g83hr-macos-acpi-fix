# Recovery-media gap

> **An archive is not a generic recovery medium.** The maintainer's test unit
> has a user-confirmed phone-C boot and a full internal-ESP backup. This repository
> does **not** ship a bootable C USB/SD for another unit.

## Current facts (2026-11-28)

| Medium | `config.plist` SHA256 | Is it C? | Status |
|---|---|---|---|
| Internal ESP backup | **`469ccc87…`** | **Yes (C)** | 492 files; SHA256 verified before Phase 8 |
| Internal ESP current | `78ed7bda…` | No (Layer 2a) | Rollback to C from `config.plist.pre-p8probe-20261128-201342` |
| Phone C | **`469ccc87…`** | **Yes (C)** | Boot-tested on the unit; not modified |
| SD `<SD_VOLUME>/EFI` | `92ce1a52…` | No (pre-C) | Not used for Phase 8 |

- The phone C was **user-confirmed** booted on this unit (F12 → phone UEFI). The OS
  cannot independently distinguish it from the internal ESP because both use
  config `469ccc87…`; the phone file set is not byte-identical; sleep was not tested.
- The internal ESP was mounted read-write for the test; `diskutil mount` can
  fail until the `msdosfs` kext is loaded. `mount -t msdos` works as root.
- There is no separate USB test ESP, no NVRAM/boot-order snapshot, and no
  second-medium drill for another unit.
- The internal ESP backup includes `EFI/BOOT` and `EFI/OC`; the C config is
  preserved separately.

## What a general recovery medium would require

1. A complete C ESP: `EFI/BOOT/BOOTx64.efi` +
   `EFI/OC/{config.plist,ACPI,Kexts,Drivers,Resources}`.
2. Two independent media; both hash-verified; at least one boot-tested on the
   target unit.
3. A drill: boot from the medium, verify config `469ccc87…`, verify `_L6F` is
   absent, verify no 0x6F storm, then return to the internal disk unchanged.
4. An NVRAM/boot-order snapshot and a written restore procedure.
5. Pass/fail recorded, with the date and the tester.

## Known hashes for assembling a C medium

From the frozen archive (verify before use):

- `EFI/BOOT/BOOTx64.efi` `d0163dfb…` (OpenCore bootstrap used with this build)
- `EFI/OC/OpenCore.efi` `9ef21f9d…`
- `EFI/OC/config.plist` **`469ccc87…`**

Do not use the SD's pre-C config as a C rollback.

## Rollback for the test unit

See `docs/recovery/ROLLBACK.md` for the exact Layer 2a → Layer 1 and
Layer 2a → C paths, including the phone-C boot route.
