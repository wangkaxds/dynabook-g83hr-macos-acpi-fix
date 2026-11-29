# Errata

`ERRATA-20261129.md` is the freeze-time correction record. It marks superseded or
over-strong claims without editing the raw files (so the original 66/66 manifest remains
valid).

Key items: `PIN-IDENTITY.md` (5 errors + 2 wording issues), the early "GGPE fallback → PCIe
PME storm" root cause, `GPDI=g14p4`, the `0x8E` AML descriptor tag error, "599/599 RX=1 = DC",
the "10 s retest Δ3632" without a raw file, and the obsolete `SSDT-G83-GEN0.dsl`.

Where a published file contains one of these claims, its `SOURCE.md` note and
`research/INDEX.md` point back here. The claim is not silently repaired.
