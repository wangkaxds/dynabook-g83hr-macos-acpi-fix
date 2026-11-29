# Rollback (future, after an authorized test)

**This document is a plan, not an instruction to deploy anything.**

## Principles

- A failed mask must never re-enable the shared GPE automatically.
- Rollback is "remove the candidate SSDT + reboot", not a register write.
- The internal ESP must not be the first place the candidate is tried.
- Without a bootable C medium, there is no rollback. Stop here.

## Preconditions (all required)

- [ ] Bootable C USB (two media) verified by a real boot.
- [ ] USB test ESP (separate from the internal ESP) prepared.
- [ ] NVRAM/boot-order snapshot.
- [ ] Written authorization for the SSDT load.
- [ ] A readback path for `E4RS`.
- [ ] A same-boot baseline and a pause detector.

## If a test is authorized later

1. Boot the USB test ESP, not the internal ESP.
2. Record baseline: `gpe6F` rate, PCH `EN7`, `GPI_GPE_EN`, `PADCFG0`, `E4RS`.
3. Load the candidate SSDT only on the test ESP.
4. Observe: `E4RS` code, `GPI_GPE_EN.bit4`, bit16 unchanged, `gpe6F`, PCH `EN7`,
   SCI, `gpe6E`.
5. Stop immediately if: bit16 changes, the storm persists with bit4=0, the
   machine panics, or `E4RS` is not a known code.
6. Rollback: remove the SSDT from the test ESP, reboot the internal ESP, verify
   C is unchanged.

## Pass / fail

| Result | Meaning |
|---|---|
| `E4RS=0x00`, `GEN.bit4=0`, `GEN.bit16=1`, no regression, PCH `EN7=0` | Layer 1 executed under C; efficacy **not** proven (C gates 0x6F) |
| `E4RS=0x00`, `GEN.bit4=0`, `GEN.bit16=1`, storm absent, PCH `EN7=1` | Layer 2 efficacy signal (requires Layer 2) |
| `E4RS=0x09` | write did not take; no change; stop |
| `E4RS=0x0A` | bit16 changed and was restored; stop, do not retry |
| `E4RS=0x07` | locked; no write; stop |
| storm absent but PCH `EN7=0` in a **Layer 2** test | **false positive** (channel gated); discard the window |
| panic / no boot | boot the C USB; do not retry the candidate |

## Never

- Never write `E4EN=1` to "recover" inside the same test.
- Never mask E16.
- Never restore `_L6F` to "see the storm" without Layer-2 gates.
- Never change `#20` and `#21` in the same step.
