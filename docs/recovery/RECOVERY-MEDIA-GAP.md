# Recovery-media gap

> **An archive is not a recovery medium.** This project has extensive research
> data but **no bootable, hash-verified, C-equivalent USB/SD**.

## Current facts (L1)

| Medium | `config.plist` SHA256 | Is it C? |
|---|---|---|
| SD `/Volumes/OPENCORE/EFI` (bootable) | `92ce1a52…` | **No** (pre-C) |
| Local `Backups/20261126-2345/SD_OPENCORE_EFI` | `92ce1a52…` | No |
| Local `Backups/20261126-2345/PHONE_EFI` | `81770ca8…` | No |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist` | **`469ccc87…`** | **Yes (C)** |

- The C backup has `OC/` but **no `EFI/BOOT/BOOTx64.efi`**.
- The internal ESP (`disk0s1`) could not be mounted read-only at the last check,
  so the running config was not re-verified byte-for-byte.
- There is no USB test ESP, no NVRAM/boot-order snapshot, and no rollback drill.
- Therefore C recoverability is at most **R1-** ("files exist"), not R2/R3.

## What "recovered" would require

1. A complete C ESP: `EFI/BOOT/BOOTx64.efi` +
   `EFI/OC/{config.plist,ACPI,Kexts,Drivers,Resources}`.
2. Two independent media; both hash-verified; at least one boot-tested.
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

## What this repository does not do

It does **not** create, format, or bless a boot medium. That requires a separate
authorization and a physical USB. The research archive documents the gap; it
does not close it.
