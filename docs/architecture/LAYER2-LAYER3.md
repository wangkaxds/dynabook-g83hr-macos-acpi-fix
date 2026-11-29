# Layer 2 / Layer 3 — design and Layer 2a result

**Status: Layer 2a executed on the maintainer's G83/HR on 2026-11-28.
Layer 2b / Layer 3: DESIGN ONLY. Do not implement or install without a new
authorization and the gates below.**

## Layer 2a — executed result (2026-11-28)

**Change:** in the C config, disable only the DSDT patch
`G83 _L6F -> XL6F (pair with SSDT-G83-L6FHPME)`. Everything else stays:
Layer 1 SSDT, `GGPE 0x6F -> 0x69`, RP03/04/05/08 `_PRW -> XPRW`, and the
`L6FHPME`/`L6FMASK`/`GPEMASK` SSDTs disabled. This restores the OEM `_L6F`
while E4 is already masked by `_INI`.

Config hash: `78ed7bda…` (Layer 1 was `00edee32…`).

| Check | Result |
|---|---|
| `E4RS` at boot | **0x00** (`E4MK`=15, `E4R0..E4R4` all 11) |
| `GpeLastDispatched` | 110 (0x6E) at 0/10/20 s; not 111 (0x6F) |
| `GpeCount` rate | ~24.6/s, same as C and Layer 1 |
| `acpi-wake-gpe` | 50×0x69, 7×0x6D, 1×0x6E, **0×0x6F** |
| Boot log | no `_L6F`/`AL6F`/`AE_NOT_FOUND`/ACPI error |
| T4 resume | 67 s clamshell sleep; wake; `GpeLastDispatched` still 110, rate ~24.8/s |
| 10-minute sample | 386 points; 110 only; average 21.3 GPE/s; max 1-sample delta 45 |
| Functions | Wi-Fi/BT/SDXC/USB normal |

Interpretation: restoring OEM `_L6F` did **not** reproduce the 0x6F storm in
this window. The E4 mask is the likely reason; this is a first **consistency observation**, not a causal test (PCH `EN7`/
`GPE0_STS` not read). It is single-unit and short-window. A 10-minute 1 Hz sample is kept
in `evidence/phase8/`.

### Limits (explicit)

- **GPE 0x6F enable state is not independently confirmed.** No PCH `GPE0_EN`
  bit 7 or `GPE0_STS` bit 7 read was performed. The "no storm" result is
  inferred from `GpeLastDispatched=110`, `acpi-wake-gpe` (0×0x6F), and the
  counter rate. It does not prove that 0x6F was enabled and silent.
- **E16 is uncharacterised.** `GEN16=1`, `STS16=0` is prior Linux data; no E16
  GEN/STS read or edge test was made in this session. Do not mask E16.
- **Long-term sleep stability is not verified.** Layer 2a has one 67 s
  clamshell resume (Layer 1: one 30 s resume) and a 10-minute sample. There is
  no multi-day or repeated sleep/wake data.
- **The `_STA` oracle is cached.** It proves the `_INI` result, not live
  `GPI_GPE_EN` persistence after `_INI` or resume.
- **Single unit, short window.** Not a general fix; do not transfer the result.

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
   ACPICA 20160930 source supports this (L2). On the test unit, `E4RS=0x00`
   plus the L2a no-storm boot is consistent with this order; it is not a
   generic guarantee for other firmware/OS combinations.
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

1. Layer 1 offline + macOS `_INI` reachability evidence (`E4RS`). — **done on
   the test unit.**
2. GEN write/readback evidence on this firmware. — **done once (`E4RS=0x00`);
   independent live read still missing.**
3. E16 characterisation or written acceptance. — **written acceptance only for
   the 2026-11-28 test; still uncharacterised.**
4. `#20`/`PPRW` trace. — **research-level trace; runtime definitions unread.**
5. S0ix resume measurement. — **one 67 s clamshell resume; long-term open.**
6. Full ESP + USB test ESP + rollback drill. — **internal ESP backup + phone C;
   no separate USB test ESP.**
7. A new, explicit hardware-write authorization. — **given for L2a only.**

Until the remaining items are closed on another unit: **C remains the
conservative deployable baseline.** The test unit currently runs L2a; see
`docs/recovery/ROLLBACK.md` for how to return it to Layer 1 or C.
