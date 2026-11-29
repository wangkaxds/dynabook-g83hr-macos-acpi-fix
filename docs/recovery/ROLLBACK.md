# Rollback — current test unit and future tests

**The maintainer's test unit currently runs Layer 2a and is frozen.** This
document records the exact rollback paths used for that state, and the rules
for any future test. It is not an instruction to deploy anything on another
unit. Do not change the config unless a rollback is needed.

## Current deployed state (2026-11-28)

| Item | Value |
|---|---|
| Test-unit config | `78ed7bda…` (Layer 1 + patch `_L6F→XL6F` disabled) |
| Layer 1 config backup (ESP) | `EFI/OC/config.plist.pre-layer2-20261128-203757` (`00edee32…`) |
| C config backup (ESP) | `EFI/OC/config.plist.pre-p8probe-20261128-201342` (`469ccc87…`) |
| Candidate AML | `EFI/OC/ACPI/SSDT-G83HR-E4INI.aml` (`d3529f01…`, 1071 B) |
| Recovery boot | phone C: F12 → `<PHONE_UEFI>` (user-confirmed; not machine-verified) |
| Internal ESP backup | `Backups/phase8-internal-efi-20261128-2004/ESP` (492 files, SHA256 verified) |

### L2a → Layer 1 (keep the E4 mask, disable OEM `_L6F`)

Boot the internal SSD, mount the internal ESP, then:

```sh
cp <ESP>/EFI/OC/config.plist.pre-layer2-20261128-203757 \
   <ESP>/EFI/OC/config.plist
# unmount, reboot internal SSD
```

Expected: `config` `00edee32…`; `E4RS=0x00`; 0x6F not dispatched.

### L2a → C (remove the candidate entirely)

Boot the internal SSD (or phone C if the internal is unstable), mount the
internal ESP, then:

```sh
cp <ESP>/EFI/OC/config.plist.pre-p8probe-20261128-201342 \
   <ESP>/EFI/OC/config.plist
rm -f <ESP>/EFI/OC/ACPI/SSDT-G83HR-E4INI.aml
# unmount, reboot internal SSD
```

Expected: `config` `469ccc87…`; C behavior; no E4INI table.

### If the internal SSD cannot boot

1. Power off (long press).
2. Boot with F12 → `<PHONE_UEFI>` (phone C, user-confirmed; not machine-verified).
3. Mount the internal ESP read-write:
   `sudo mount -t msdos -o rw /dev/disk0s1 <ESP>`
   (or `diskutil mount /dev/disk0s1` after the msdosfs kext is loaded).
4. Apply one of the two rollback paths above.
5. Reboot the internal SSD.

## Principles

- A failed mask must never re-enable the shared GPE automatically.
- Rollback is "restore the config / remove the SSDT + reboot", not a register
  write.
- The internal ESP is not the first place to try a new candidate on another
  unit.
- Without a bootable recovery medium, there is no rollback. Stop.

## For a future, separately authorized test

- [ ] Bootable, hash-verified recovery medium (two media) and a real boot drill.
- [ ] Separate USB test ESP, not the internal ESP.
- [ ] NVRAM/boot-order snapshot.
- [ ] Written authorization for the SSDT load.
- [ ] A read path for `E4RS` (the `_STA` oracle is one option).
- [ ] A same-boot baseline and a pause detector.

## Pass / fail

| Result | Meaning |
|---|---|
| `E4RS=0x00`, readback matches, no regression, 0x6F not dispatched | Layer 1 executed; efficacy not proven |
| `E4RS=0x00`, readback matches, no storm, 0x6F dispatchable (L2a) | Layer 2a consistency observation (not causal; PCH EN7 not read) |
| `E4RS=0x09` | write did not take; no change; stop |
| `E4RS=0x0A` | a non-target bit changed; **no restore**; bit4 may be 0 or 1 depending on the readback; stop, do not retry |
| `E4RS=0x07` | locked; no write; stop |
| storm absent but PCH `EN7=0` | **false positive** (channel gated); discard the window |
| panic / no boot | boot the recovery medium; do not retry the candidate |

## Never

- Never write `E4EN=1` to "recover" inside the same test.
- Never mask E16.
- Never restore `_L6F` to "see the storm" without the Layer 2 gates.
- Never change the `GGPE` fallback and the `_L6F` rename in the same step.
