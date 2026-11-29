# Layer 2 / Layer 3 — future design (not implemented)

**Status: DESIGN ONLY. NO-GO. Do not implement or install without a new
authorization and the gates below.**

## Layer 2 — precise mask with normal shared-GPE processing

Goal: restore the OEM `_L6F`/`_PRW` path (so other 0x6F events work) while E4's
GPIO GPE enable bit is cleared.

Required pieces:

1. **E16 first.** E16 is `edge`, `GEN16=1`, `STS16=0`, no AML clear path.
   A single edge can latch the sticky `GPI_GPE_STS.bit16` and drive the shared
   0x6F once it is dispatchable. Layer 2 must either characterise E16 or have a
   written acceptance of the risk. Do **not** mask E16.
2. **`_L6F`/`AL6F`.** Restoring `_L6F` re-enables 0x6F dispatch. `AL6F` does not
   clear E4 or E16. Any wrapper must be `Serialized` and must not clear
   unrelated status.
3. **`_PRW` / `PPRW` / `#20`.** `#20` changes the `GGPE` fallback literal to
   `0x69`; it is not per-call. Removing it changes every `PPRW` consumer. If
   `#20` stays, `_PRW`-driven GPE numbers are 0x69; if it is removed, they are
   0x6F. Trace every consumer before changing it.
4. **Initialization order.** `_INI` must run before `AcpiUpdateAllGpes`;
   ACPICA 20160930 source supports this (L2), Apple's call site is L3.
5. **Resume.** `_INI` does not re-run after S0ix/S3. If firmware rewrites
   `GPI_GPE_EN`, a Layer-3 wrapper or a re-mask is needed. Measure first.
6. **Failure.** A failed Layer 2 is worse than C: 0x6F is enabled and E4 may be
   unmasked. There is no in-band fail-safe; recovery is "remove SSDT + reboot".

## Layer 3 — event wrapper

Only if Layer 2 proves that resume rewrites GEN (or that `_L6F` must be
reinstalled). A wrapper must:

- be `Serialized`, with a Mutex if it shares state;
- preserve OEM `AL6F` behaviour;
- clear only E4/E16 status if it owns them (and only with evidence);
- not loop, poll, or sleep in the GPE path;
- fail to "storm continues", never to "unknown handler".

Layer 3 is not a substitute for the missing recovery medium.

## Decision gate

Layer 2/3 require, in order:

1. Layer 1 offline + macOS `_INI` reachability evidence (`E4RS`).
2. GEN write/readback evidence on this firmware.
3. E16 characterisation or written acceptance.
4. `#20`/`PPRW` trace.
5. S0ix resume measurement.
6. Full ESP + USB test ESP + rollback drill.
7. A new, explicit hardware-write authorization.

Until then: **C remains the only deployable baseline.**
