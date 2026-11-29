## Summary

<!-- One or two sentences. -->

## Type

- [ ] Documentation / research
- [ ] Offline build/test
- [ ] Candidate ASL change (must not be deployed)
- [ ] Publication/privacy fix

## Safety

- [ ] No hardware register/MMIO/PCI/EC write
- [ ] No AML load/execute, no SSDT/kext install
- [ ] No EFI/config/NVRAM/BIOS/EC change
- [ ] No E16 mask; bit16 preserved in any RMW
- [ ] No `_L6F` restore / shared-GPE re-enable
- [ ] No serials, UUIDs, keys, tokens, full EFI/config, or BIOS binaries

## Evidence

- [ ] I ran `./scripts/build.sh` and pasted the result
- [ ] Claims are marked L1–L4; no unverified "stable/fixed" language
- [ ] Negative/VOID/NOT EXECUTED results are preserved, not hidden
