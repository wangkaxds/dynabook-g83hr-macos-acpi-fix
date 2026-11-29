# NOTICE

## Upstream project

This work adapts the technical approach of:

- **soimy/dynabook-g83hs-acpi-fix**
- https://github.com/soimy/dynabook-g83hs-acpi-fix
- Commit audited: `60c2af9909e46d0d44caf79f14fbec770bb59c2f` (2026-11-18)
- Author: **Shen Yiming**
- License: **MIT** (see the upstream `LICENSE`)

The upstream project demonstrates, on a Dynabook G83/HS (BIOS 8.90, Linux),
that clearing `GPI_GPE_EN` bit 4 for GPP_E_4 stops the GPE 0x6F event storm.
This repository reuses the **register-level method and layout**
(`LPCB + 0x6A014C`, `E4ST`/`E4ER`, bit 4, 32-bit RMW, readback) and the
identity-mask idea, but the macOS/OpenCore implementation, guards, tests, and
documentation here are independently written for the G83/HR.

Upstream code is **not** relicensed by this project. MIT notices are retained
where required. The upstream repository is not modified or redistributed here.

## ACPI / firmware excerpts

Short ACPI disassembly excerpts (for example `GGPE`, `_L6F`, `AL6F`, `GPCL`,
`PNVA`) are included for interoperability research and identification. The full
DSDT/SSDT binaries and the BIOS image are not redistributed. DSDT SHA256 is
recorded so others can verify their own dump.

## Tools and third-party components

This repository does **not** redistribute OpenCore, Lilu, WhateverXe, iasl,
SysRescCD, or any third-party kext/binary. Build instructions reference tools
that users obtain from their own sources and licenses.

## Intel documentation

Intel Tiger Lake-LP datasheets are cited by section/page (for example
*Intel 500 Series On-Package PCH Datasheet Vol. 2*, §27.4.3, §27.4.90,
§27.4.147). The PDFs are not redistributed.

## Trademarks

Dynabook, Intel, Tiger Lake, macOS, OpenCore, and other names are trademarks of
their respective owners. This project is not affiliated with or endorsed by any
of them.
