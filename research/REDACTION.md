# Redaction rules applied to the public archive

The archive was copied read-only. Files marked `copy` are byte-identical to the archive
**except** for the token substitutions below; `excerpt`/`rewrite` files are new. No archive
file was modified.

## Substitutions

| Pattern class | Replacement | Applies to |
|---|---|---|
| boot id (UUID v4) and its short prefix | `<BOOT_ID>` | JSON/TXT/report prose and directory names |
| SMBIOS UUID raw bytes / canonical / node | `<UUID_BYTES>` / `<UUID>` / `<UUID_NODE>` | board identity report |
| internal ESP/SD/booter volume & partition UUIDs | `<UUID>` | recovery plan |
| system and board serials | `<SERIAL>` | SMBIOS/board reports |
| fingerprint USB serial | `<USB_SERIAL>` | USB descriptor capture |
| upstream author personal email | `<EMAIL>` | sibling audit (name retained for MIT attribution) |
| local user home paths | `<HOME>` | any absolute home path |
| local SD/EFI volume paths | `<SD_VOLUME>`, `<EFI_VOLUME>` | recovery/volume references |
| SD/phone volume labels | `<SD_LABEL>`, `<PHONE_LABEL>` | `lsblk` output |
| live-Linux mount/tool paths | `<SD_MOUNT>`, `<LINUX_OUT>`, `<LINUX_TOOLS>` | experiment logs |

## Deliberate exceptions

- Public mailing-list archive URLs (`devel@edk2.groups.io`, `tech@openbsd.org`) are retained:
  they are source citations, not personal contact details.
- Public protocol UUIDs are retained: OpenCore NVRAM GUID
  `4D1FDA02-38C7-4A6A-9CC6-4BCCA8B30102`, firmware setup UUID strings, and LOLDrivers URL
  UUIDs. They are not machine identifiers.
- `A6G9HREAD521`, `PCR10N`, `A010D/0001` are model/SKU/board strings, not serials.
- Public DNS `1.1.1.1` in test commands is not a user address.
- The **8-hex bundle prefix** (`e3b3-600969b7-…`) is retained in
  `manifests/PUBLIC-FILES.tsv` source paths so they resolve against the archive.
  The full boot UUID is not published; the prefix is an ephemeral boot label, not
  a machine serial or SMBIOS identifier.
- `PIN-IDENTITY.md` is preserved unedited apart from the substitutions above, with an
  adjacent errata note; VOID and error labels are intentionally kept.

## Not redacted because not present

No Wi-Fi SSID, private IP, MAC address, MLB, ROM, Windows product key, MSDM bytes, ioreg
dump, SysReport dump, full EFI, config.plist or BIOS binary is published. The public verifier checks hashes and generic path/MAC/email/UUID-shaped patterns;
the exact serial/UUID token map is withheld so the redaction cannot be trivially reversed.
