# Recovery gap

The project froze with a research record, not a deployable recovery medium.

- No bootable medium equal to baseline C existed: the SD EFI was pre-C (`92ce1a52…`),
  the local C backup contained `OC/` but no `EFI/BOOT/BOOTx64.EFI`, the internal ESP could
  not be mounted read-only, and no USB test ESP or rollback drill existed.
- C recoverability was rated at most **R1-**.
- `G-recovery-rollback-plan.md` is a design/plan; **it was not executed**.
- `NEXT-ACTION.md` names the single highest-value action: build a bootable, hash-verified C
  USB on two media and drill one rollback, before any register-write experiment.

Do not read this directory as evidence that a recovery medium was built or tested.
