# macOS/OpenCore helpers

## `phase8-install-probe.example.sh`

A **template** that backs up `config.plist` and copies the reviewed Layer 1 AML
into an ESP. It deliberately does **not** edit the plist: you must add the
`ACPI/Add` entry and run `ocvalidate` yourself.

- Safety class: **C** (config/ESP write). No register write.
- Requires root and an already-mounted ESP.
- Use only on a machine you own, with a verified recovery medium.
- Do not run on another unit based on this repository.

The candidate build itself is in `scripts/build.sh`; static checks and the
logic model are in `scripts/` and `tests/`. The SSDT source/AML is in
`src/acpi/` and `build/`.
