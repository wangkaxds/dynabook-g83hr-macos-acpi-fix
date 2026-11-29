# Contributing

Thanks for helping. This project is **research-first** and **safety-gated**.

## What is welcome

- Redacted hardware reports from other Dynabook G83/HR (or G83/HS) units:
  model, BIOS, DSDT SHA256, `PADCFG0/1`, `GPI_GPE_STS/EN`, `HOSTSW_OWN`,
  `PAD_OWN`, locks, `GGPE` result, `gpe6F` rate, sleep mode.
- Independent review of the ASL, guards, RMW, and failure paths.
- Reproductions of the offline build/tests.
- Documentation fixes, translations, and evidence-level corrections.
- Negative results (they are valuable).

## What is not accepted

- Any change that writes hardware registers, installs an SSDT/kext, modifies
  EFI/config/NVRAM/BIOS/EC, masks E16, restores `_L6F`, or re-enables the shared
  GPE without a separate, explicit safety review.
- Unredacted serials, UUIDs, MLB/ROM/MAC, USB serials, paths, emails, IPs,
  Wi-Fi SSIDs, MSDM/Windows keys, full EFI/config, or BIOS binaries.
- Claims that the candidate is "stable", "verified", or "safe to install".
  It is **EXPERIMENTAL — single-unit hardware-validated; not for other units**.
- Copying third-party code without its license and attribution.

## Hardware report template

Use `.github/ISSUE_TEMPLATE/hardware_report.yml`. Include only redacted data.
Do not attach a full SysReport/ioreg dump; extract the relevant lines.

## Code changes

1. Edit `src/acpi/SSDT-G83HR-E4INI.dsl` (or add a new, clearly named variant).
2. Run `./scripts/build.sh` (iasl + static checks + logic simulation).
3. Update `build/SHA256SUMS` (the build script does it).
4. Explain the change, the evidence level, and the failure behaviour in the PR.
5. Keep the diff minimal; one logical change per commit.

## Evidence levels

Use the project's L1–L4 convention:

- **L1** observed in a raw file/register/line;
- **L2** public source/spec + multi-source agreement;
- **L3** local inference, not directly observed;
- **L4** excluded/unsupported.

Do not upgrade a claim without new evidence.

## License

By contributing code you agree to license it under MIT. By contributing
documentation you agree to CC BY 4.0. Do not contribute third-party material
unless its license permits it and the attribution is included.
