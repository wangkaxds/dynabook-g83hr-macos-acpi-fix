# Layer 2a (OEM `_L6F`) — result

Boot: 2026-11-28 20:39 local, internal SSD. Config `78ed7bda…` (Layer 1 config
with only the DSDT patch `G83 _L6F -> XL6F` disabled). AML unchanged
(`d3529f01…`).

## Change

| Patch | Before | After |
|---|---|---|
| `G83 _L6F -> XL6F (pair with SSDT-G83-L6FHPME)` | Enabled | **Disabled** |

Everything else stays: Layer 1 SSDT, `GGPE 0x6F -> 0x69`, RP03/04/05/08
`_PRW -> XPRW`, and the `L6FHPME`/`L6FMASK`/`GPEMASK` SSDTs disabled.

## Boot

The L2a oracle/counter/histogram below is a terminal observation; the only raw
continuous log is `layer2a-gpe-sample.csv` (10 minutes). A raw `ioreg` dump for
this boot was not retained.

| Device | `_STA` | Meaning |
|---|---:|---|
| `E4MK` | 15 | setter present; the all-0x0B readers prove `_INI` ran and `E4RS=0` |
| `E4R0..E4R4` | 11/11/11/11/11 | **`E4RS = 0x00`** |

| Sample | `GpeLastDispatched` | `GpeCount` |
|---|---:|---:|
| 1 | 110 | 3386 |
| 2 | 110 | 3627 |
| 3 | 110 | 3879 |

Rate ~24.6 GPE/s. `acpi-wake-gpe` histogram: 50×0x69, 7×0x6D, 1×0x6E,
**0×0x6F**. No `_L6F`/`AL6F`/`AE_NOT_FOUND`/ACPI error lines.

## T4 resume

67 s clamshell sleep (20:43:08 → 20:44:15), wake by PWRB/user activity.

| Sample | `GpeLastDispatched` | `GpeCount` |
|---|---:|---:|
| 1 | 110 | 6382 |
| 2 | 110 | 6590 |
| 3 | 110 | 6779 |

Rate ~24.8 GPE/s. `acpi-wake-gpe` = 110. No storm.

## 10-minute sample

`layer2a-gpe-sample.csv` — 386 samples, 20:45:36–20:56:25 (649 s):

- `GpeLastDispatched` = 110 in **all 386** samples (no 111);
- `GpeCount` 7492 → 21314, average **21.3 GPE/s**;
- per-sample delta 26–45, median 37 — no burst;
- `FixedEventCount` = 0 throughout.

## Interpretation and limits

Restoring OEM `_L6F` did not reproduce the 0x6F storm in this window. This is a first **consistency observation**, not a causal test: PCH `GPE0_EN`/
`GPE0_STS` was not read.

**Explicit limits:**

- **GPE 0x6F enable state is not independently confirmed.** No PCH `GPE0_EN`
  bit 7 or `GPE0_STS` bit 7 read was performed; "no storm" is inferred from
  `GpeLastDispatched=110`, `acpi-wake-gpe` (0×0x6F), and the counter rate.
- **E16 is uncharacterised.** `GEN16=1`, `STS16=0` is prior Linux data; no E16
  read or edge test was made here. Do not mask E16.
- **Long-term sleep stability is not verified.** One 67 s clamshell resume
  (plus one 30 s Layer 1 resume) and a 10-minute sample only.
- **The `_STA` oracle is cached.** Live `GPI_GPE_EN.bit4` persistence after
  `_INI` or resume is not proven.
- **Single unit, short window.** Not a general fix.
