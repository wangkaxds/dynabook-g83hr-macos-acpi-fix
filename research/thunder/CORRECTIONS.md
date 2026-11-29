# THUNDER early-report corrections

The 11 `thunder-research/*.md` files are **early field notes** from the first
read-only Linux boot. Several claims were later corrected. Read them with this
page and `errata/ERRATA-20261129.md`; do not cite the early text alone.

| Early claim | Status | Correction |
|---|---|---|
| “SD reader is the source” / SD insert drives 0x6F | **Superseded** | RP08/SD is not the steady source; E4 is the orphan GPIO GPE. See `research/phase5/PHASE5-REPORT.md`, `C-gpio-routing-audit.md` |
| “No `_PRW` uses 0x6F” | **Superseded** | It ignores the `GGPE` fallback; `#20` still affects other `PPRW` consumers. See ERRATA E-4 |
| “No RW1C anywhere” | **Superseded** | `AL6F` uses `CAGS` on the four RVP pads; the statement only covered a narrower static set |
| “352–363/s storm” | **Wording too strong** | This is the OS/ACPICA dispatch-loop rate, not the signal frequency |
| “RX=1 for 599/599 samples = DC high” | **Too strong** | 20 Hz sampling is ~18× undersampled vs a 2.77 ms dispatch; say “sampled high”, not DC proof |
| “E4 board net is SATA_DEVSLP_0 / named” | **Wrong** | That is an Intel native mux name, not a board net; E4 is PMODE=0 GPIO and the net remains L3/unknown |
| E16 “see above” | **Wrong** | E16 is `ISH_GP_7` (native name), not a board net |

## Time-to-storm is not captured

The 04:52 UTC diagnostic bundle on the same boot reported `gpe6F +0/10s`,
`STS disabled` (“NOT REPRODUCED”). By 05:35 UTC the same boot showed
~352–359/s and `STS enabled`. The enable event between 04:52 and 05:35 was
**not captured**. A reproduction must log from early boot and record the first
transition, not only a post-storm steady state.

The raw Linux logs are kept for provenance. The corrected synthesis is in
`research/phase5/PHASE5-REPORT.md`, `research/compatibility/`, and
`research/phase9/`.
