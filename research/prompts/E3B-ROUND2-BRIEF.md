# E3b Round-2 — Shared Brief (facts, paths, rules)

> This brief is shared context, not a conclusion. Each agent must independently verify every fact it uses.
> Read-only investigation. No hardware register writes, no RW1C/GEN0/CAGS, no EFI/ACPI/BIOS changes,
> no SSDT installation, no reboot, no BIOS flash. Server-side shell/python and web research are allowed.

## 0. Deliverables

Write one report per agent under `E3B-INVESTIGATION/agents/` using the assigned filename.
Use Chinese with English technical terms. Every claim must carry an evidence level:

- **L1 observed**: directly read from a file/register/URL, with path/line/URL.
- **L2 high-confidence inference**: multiple independent sources agree; state the sources.
- **L3 hypothesis**: plausible but not proven; state what would prove/falsify it.
- **L4 excluded**: tested and contradicted; state the test.

Include: what you ran/read, exact line numbers/URLs, confidence, disagreements with prior reports,
and “what would falsify this”. Do not use majority vote. Do not fabricate commands or outputs.
Do not modify files outside your own report (scratch files only under
`E3B-INVESTIGATION/agents/scratch/<agent>/`).

## 1. Raw E3b data (verified)

Directory: `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`

- `SHA256SUMS.txt` — 12 entries; `shasum -a 256 -c` = 12/12 OK on the SD and on the local copy.
- `cmdline.txt` — `iomem=relaxed` present.
- `script-sha256.txt` — `97caf41efa2395f05ccd274127602209255fd0b0c8b60c6835d926e089cfef13`.
- `e3b-plan/e3b.{txt,json}` — plan-only run, no `/dev/mem`.
- `e3b-gnvs/e3b.{txt,json}` — default GNVS run, no MMIO.
- `e3b-pad/e3b.{txt,json}` — `--read-pad` run, six MMIO reads.
- `t3-full-stdout.log` — same content as `e3b-gnvs/e3b.txt` plus write lines.
- `iomem.txt`, `int34c5-resources.txt`, `lsblk.txt`.

SD source: `<SD_VOLUME>/gpe-diag/e3b-20261128-102154/`.

## 2. Fixed platform facts (verify before use)

- Machine: Dynabook G83/HR, board string `PCR10N`, BIOS 8.60 (2023-07-19), TGL-LP i7-1165G7.
- DSDT SHA256: `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`.
- Local ACPI: `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`, `SSDT-*.dsl`, `DSDT.aml`.
- GNVS base `0x59AED000` len `0x0ABD`; PNVA `0x59B26B18`; SANV `0x59B26098`; all in ACPI NVS
  `0x59AAF000-0x59B6AFFF`.
- `PNVA`: `PCHS=2`, `LPCB=0xFD000000`, `GEI=[2,3,5]`, `GED=[0,0,0]`.
- `SANV`: `CPRT=0`, `HGMD=0`.
- EC device `\_SB.PC00.LPCB.EC` has `_GPE=0x6E`; the 0x6E residual is EC-related and separate from 0x6F.
  This makes the EC/lid/battery path a weak candidate for GPP_E_4, though verify independently.
- Target: `GPP_E_4` — ACPI group 14, pin 4, community offset `0x6A0000`, GPIO 324,
  Linux pin 230, EDK2 pad `0x090E0004`, ACPI descriptor `0x000E0004`.
- `GPCL[14]`: community `0x006A0000`, 25 pads, PADCFG `0x0A70`, HOSTSW_OWN `0xBC`,
  PAD_OWN `0x40`, GPE STS `0x014C`, GPIO base 320.
- `PAD_OWN` note: DSDT `GGPO` uses `GADR(group,4) + (pin>>3)*4` and reads 2 bits at
  `(pin&7)*4`; the block is 4 bits/pad (8 pads per dword). Pin4 → offset `0x40`, field 0.
  Do not assume Linux's `TGL_LP_PAD_OWN 0x020` is the same group-relative offset.

## 3. E3b observations (L1 unless marked)

### GNVS fields

| Field | GNVS off | Value | Decode |
|---|---:|---:|---|
| GFPS | 0x465 | `0x00000000` | unset |
| GFPI | 0x469 | `0x090E0003` | GPP_E_3, GPIO 323, Linux 229 |
| WBBR | 0x46D | `0x090B000A` | GPP_C_10, GPIO 266, Linux 181 |
| GBTK | 0x471 | `0x09000004` | GPP_B_4, GPIO 4, Linux 4 |
| GBTI | 0x475 | `0x00000000` | unset |
| GPDI | 0x479 | `0x09000014` | GPP_B_20, GPIO 20, Linux 20 |
| GPLI | 0x47D | `0x090E0011` | GPP_E_17, GPIO 337, Linux 243 |

- Whole-GNVS scan `(v & 0x00FFFFFF) == 0x000E0004`: **0 hits**.
- `PINR()` pairs checked: 30; `group=14, pin=4` matches: **0**.
- Presence/policy: `SDS0=1, SDS1=2, SDS2=0, SDS3=0, SDS7=1, SDS8=0, SDS9=1,
  TPDT=1, TPDM=1, TPLT=0, TPLM=1, FPTT=0, FPTM=1, SDM9=0`.
- `OSYS=0x07DF`.

### GPP_E_4 MMIO

| Register | Address | Value |
|---|---:|---:|
| PADCFG0 | `0xFD6A0AB0` | `0x00080102` |
| PADCFG1 | `0xFD6A0AB4` | `0x00000030` |
| GPI_GPE_STS (group 14, dword 0) | `0xFD6A014C` | `0x00000014` |
| GPI_GPE_EN (group 14, dword 0) | `0xFD6A016C` | `0x00010010` |
| HOSTSW_OWN (group 14) | `0xFD6A00BC` | `0x00002080` |
| PAD_OWN (group 14, dword 0) | `0xFD6A0040` | `0x00000000` |

- `STS` bit4=1; `STS` also bit2=1. `GEN` bit4=1; `GEN` also bit16=1.
- `HOSTSW_OWN` bit4=0 → ACPI/firmware owns; `PAD_OWN` 2-bit field for pin4 = 0 → ACPI owns.
- Script decode printed: `PMODE=0, RXEVCFG=level, RXINV=0, RXDIS=0, TXDIS=1, RX=1, TX=0, SCI=1`.
  This decode is **not independently verified**. In particular verify RX/TX state bit order,
  PMODE width, PADCFG1 fields, and the HOSTSW/PAD_OWN bit packing.

### Manual-read discrepancy

- A manual `/dev/mem` read of the target window reportedly returned `0xFFFFFFFF`, while the
  script returned valid, plausible values. The exact manual command/boot is not in the raw data.
- Do not assume the script is correct or the manual read is correct. Audit both; design a
  controlled read-only method comparison if needed.

## 4. Prior round-1 conclusions (treat as claims to re-check)

Reports: `E3B-INVESTIGATION/agents/A-gpio-mapping.md` … `G-redteam.md`, `F-e3b-script-audit-v2.md`.

- A: 0x6F is Intel 2-tier master GPE; GPP_E group non-direct; TGL-H excluded.
- B: `_L6F→AL6F` only handles `PSWP/WLWK/WWKP/PSW2` (GPP_F_5/GPP_C_23/GPP_C_9/GPP_F_4);
  no OEM AML writes GEN; `CAGS` clears STS only; `SHPO` writes HOSTSW_OWN; `GEN0` must be
  `GEN0(0x000E0004)` and then optional `CAGS(0x000E0004)`.
- C: E3 storm ~352/s; `STS enabled` 91.2%, `EN/STS enabled` 5.1%, `STS disabled` 3.7%,
  `EN=1/STS=0` 0. B/C pauses are reader `_PRW` reference drops/re-adds.
- D: GNVS consumers; `GPLR=0x090E0006` (GPP_E_6) used by `I2C1.TPL1` power/reset.
- E: B1 conditional; C baseline; T1/T2 needed; T2 must restore OEM `_PRW` + `_L6F`.
- F: E2/E3 scripts hardware-read-only; old `GEN0(PSW2)` obsolete; full ESP backup gap.
- G: mechanism Level 2, pad identity Level 3; strongest alternative is board device IRQ/wake.

## 5. Safety / scope

- This round: data reading, offline analysis, document writing, script development, repair design only.
- Forbidden: hardware register writes, `GEN0`/`CAGS` execution, EFI/config.plist edits, new SSDT
  installation, BIOS/EC modification, B1 implementation, rebooting the machine.
- Keep the current stable global-mask config and `Backups/stable-hardmask-20261127-1938/`.
- Do not touch `<SD_VOLUME>/EFI/` or the internal SSD.
- Web research is allowed; cite URL and access date. Do not download/execute BIOS updaters.
