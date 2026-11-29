# Security policy

## Scope

This repository contains **research material and an experimental ACPI candidate**.
It is not a supported installer and does not include a bootable recovery medium.

## Do not deploy

The candidate `src/acpi/SSDT-G83HR-E4INI.dsl` is **EXPERIMENTAL — single-unit
hardware-validated (2026-11-28); not for other units.** It was executed once on
the maintainer's G83/HR. Do not add it to another unit's EFI, load it, or
distribute it as a general fix.

## Hardware safety rules

- No register/MMIO/PCI/EC writes outside a separately authorized experiment.
- No SSDT/kext installation, no EFI/config/NVRAM/BIOS/EC change.
- Do not mask E16; preserve `GPI_GPE_EN` bit 16 in any RMW.
- Do not restore `_L6F` or re-enable the shared GPE 0x6F.
- Do not create or format boot media in a PR.
- For another unit, a bootable, hash-verified C-equivalent recovery medium is a
  prerequisite; it is not shipped. The maintainer's phone-C boot was
  user-confirmed, not machine-verified.

## Reporting a vulnerability

Open a **private** security advisory on GitHub (Security → Report a
vulnerability) or contact the maintainers listed in the repository profile.
Do not open a public issue for:

- a credential/secret leak;
- a path that could brick a machine;
- a way to bypass the guards.

Please include the file/commit, a minimal reproduction, and the affected
firmware/OS. Do not include personal data.

## Credentials

Never commit API keys, tokens, passwords, SSH keys, cookies, or machine
identifiers. The repository's CI (if any) must not print secrets.
