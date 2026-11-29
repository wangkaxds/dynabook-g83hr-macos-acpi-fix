# 01 — Evidence Inventory (E3b investigation)

> Status: factual inventory compiled by the main agent before the seven independent reports.
> Safety: read-only investigation. No hardware register write, no EFI/ACPI/BIOS change, no reboot, V8.90 analysis remains paused.

## 1. Data provenance

| Item | Value |
|---|---|
| Original E2/E3 bundle | `<SD_VOLUME>/gpe-diag/e2e3-20261128-082059` |
| Read-only working copy | `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/` |
| Integrity file | `SHA256SUMS`, 34 entries |
| Verification | `shasum -a 256 -c SHA256SUMS` → **34/34 OK** (both original and copy) |
| Copy file count | 35 files (34 listed + the checksum file itself) |
| Copy size | 252 KB |
| BIOS | Dynabook G83/HR, `Version 8.60` (2023-07-19) |
| Kernel | `6.18.60-1-lts`, cmdline contains `iomem=relaxed` |
| DSDT SHA256 | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` |
| SSDT2 SHA256 | `af5492179a2282baae1a09bda58fd787cad9ecbd55d25f2a843b23c8b4a7deb2` |
| SSDT5 SHA256 | `0f2fbcb535d9abc9aeaa408e45f446c60f7bc2d8d518973478bcf4334a97c3ae` |
| FACP SHA256 | `f82a6df64a29bdd75120c7c245ddc39d9eb1800b183ee3513a409d0fb8d06672` |

The local and phone-side DSDT/SSDT2/SSDT5/FACP raw AML hashes match. E3 addresses are therefore based on the same firmware tables.

## 2. E2 — SD-card three-phase control

| Phase | Card | Total rate | Steady rate | `gpe6E` |
|---|---|---|---|---|
| A | inserted | 352.06/s | 352.4/s | ~20.9/s |
| B | **removed** | 339.63/s | **352.4/s** | ~21.0/s |
| C | reinserted | 327.02/s | 352.3/s | ~20.9/s |

- B's first 10 s is 183.47/s; it returns to 352.44/s from 10–20 s onward.
- C's first 10 s is 17.21/s; it returns to 352.10/s from 10–20 s onward.
- `gpe6F` count continued rising during B; steady rate did not change.
- `sci` ≈ `gpe6F + gpe6E` (≈372–373/s in A).
- **Level 1 observation:** removing the SD card does not reduce the steady 0x6F storm.
- **Level 2 inference:** the SD card's presence/insertion state is not a necessary condition for the steady storm.
- **Scope caveat:** this does not by itself exclude the reader controller's own power/wake path or a shared signal that remains asserted with the card removed. It does exclude the card-detect/insertion state as the steady source.

## 3. E3 — register-level candidate

### 3.1 Selectors and direct mappings

| Field | Value |
|---|---|
| `PCHS` | `2` (`PCHL=2` → GPCL) |
| `LPCB` | `0xFD000000` |
| `GEI0..2` | `2, 3, 5` |
| `GED0..2` | `0, 0, 0` |
| Direct dwords | `(2,0), (3,0), (5,0)` |

### 3.2 The eight `AL6F`/`P*L6` pads

| Pad | ACPI value | group | pin | STS | GEN | ISME | Target |
|---|---:|---:|---:|---:|---:|---:|---|
| PSWP | `0x090C0005` | 0x0C | 5 | 0 | 0 | 0 | PEG0/RP05 |
| WLWK | `0x090B0017` | 0x0B | 0x17 | `0x3000` | 0 | 0 (bit23=0) | RP03 |
| WWKP | `0x090B0009` | 0x0B | 9 | `0x3000` | 0 | 0 (bit9=0) | RP04 |
| PSW2 | `0x090C0004` | 0x0C | 4 | 0 | 0 | 0 | RP08/RTS522A |
| P0WK | 0 | 0 | 0 | `0x220408` | 0 | 0 | PEG0 |
| P1WK | 0 | 0 | 0 | `0x220408` | 0 | 0 | PEG1 |
| P2WK | 0 | 0 | 0 | `0x220408` | 0 | 0 | PEG2 |
| P3WK | 0 | 0 | 0 | `0x220408` | 0 | 0 | PEG3 |

- `CPRT=0`, so `_L6F` does not call `P0L6..P3L6`.
- All `AL6F` pads have `ISME=0`; `CAGS` is not called for them.
- ACPI pad names: `PSWP=GPP_F_5`, `WLWK=GPP_C_23`, `WWKP=GPP_C_9`, `PSW2=GPP_F_4`.
- `PSW2` is nonzero (`0x090C0004`) but its STS/GEN are both zero; it is the **RP08 `_PRW` enabler**, not the source. The earlier "PSW2 is the source" hypothesis is unsupported; see §3.5.

### 3.3 Actual E3 candidate

```
community = 0x6A0000
group     = 14
dword     = 0
bit       = 4
gpio      = 324
STS @0xFD6A014C = 0x00000014   (bit2=1, bit4=1)
GEN @0xFD6A016C = 0x00010010   (bit4=1, bit16=1)
target mask      = 0x00000010
```

- The same candidate appears in A (card inserted) and B (card removed).
- The E3 all-group scan reports only this `STS=1 & GEN=1 & not direct` word.
- Other non-zero words are status-only (GEN=0): group 0 bits 3/10/17/21, group 7 bits 12/14, group 11 bits 12/13; group 14 also has bit2 status-only.
- `GEN` bit16 is enabled but its STS bit16 is 0; any future read-modify-write must preserve bit16.

### 3.4 GPIO mapping (Agent A + local DSDT/pinctrl source; red-team pending)

| Layer | Value |
|---|---|
| GPCL[14] | community `0x6A0000`, 25 pads, GPIO base `0x140` (320), PADCFG `0xA70`, HOSTSW_OWN `0xBC`, PAD_OWN `0x40`, GPE STS `0x14C` |
| Intel community | TGL-LP **community 4** (PCR port `0x6A`); DSDT `GPI0._CRS` `CML4` |
| Linux community | `tgllp_communities[2]`; padgroup `GPP_E = INTEL_GPP(3, 226, 250, 320)` |
| Pad | **GPP_E_4**; Linux pin 230; GPIO 324; ACPI group/pin `0x000E0004`; full EDK2 `GpioPad 0x090E0004` |
| Mux | GPIO (PMODE 0) or `SATA_DEVSLP0` (NF1); **actual PMODE unread** |
| 0x6F | Intel **2-tier master GPE** (`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER=0x6F`); GPP_E is not one of the direct `GEI/GED` entries (2/3/5) |

- Agent A independently cross-checked pad count, PADCFG/PAD_OWN/HOSTSW_OWN offsets, EDK2 `GpioPinsVer2Lp.h`, inteltool, Linux `pinctrl-tigerlake.c`, and DSDT `GPI0._CRS`. TGL-H is excluded by `PCHS=2` / `INT34C5` / LPC `A082` / i7-1165G7.
- **Probe comment correction**: `gpe_e3_probe.py` labels GPCL `[3]/[4]` as `gpi_sts/gpi_en`; DSDT `GPC1/SPC1/GHPO/SHPO` semantics show `[3]` is **HOSTSW_OWN** and `[4]` is **PAD_OWN**. The GPE logic uses `[5]` and `+0x20`; the E3 candidate is unaffected.
- `SATA_DEVSLP_0` is the default NF1 pin name, not a board netlist proof. The actual PMODE/level/edge-latch state is still unknown.

### 3.5 Runtime enabler: RP08 `_PRW` holds the 0x6F reference (Agent C + raw CSV)

- E3 `RPN2 = 8`, `PSW2 = 0x090C0004` (group 12 / GPP_F_4). DSDT RP08 `_PRW` calls `GPRW(GGPE(PSW2), 4)`; `GGPE` returns **0x6F** because group 12 is not one of the direct `(GEI,GED)` entries.
- `PSW2`'s own STS/GEN are both 0. It is the RP08 **wake pad / enabler**, not the source of the storm.
- Raw CSV verification:
  - B-removed 0–4 s: `gpe6F` frozen at `432151`, `gpe6E` continues +21/s, flags `STS disabled`; at 5 s `STS enabled`, `gpe6F` jumps to `432393` then resumes 352/s.
  - C-returned 0–8 s: `gpe6F` frozen at `536155`, `gpe6E` continues +21/s, flags `STS disabled`; at 9 s `STS enabled`, `gpe6F` jumps to `536310` then resumes 352/s.
  - These are reader-driver `_PRW` reference drops/re-adds, not measurement noise.
- Linux 6.18 `gpe6F` count increments only after the `(status_reg & enable_reg)` check; **count growth itself proves EN=1 at the detection instant**. The common `EN=0` samples are the `acpi_ev_gpe_dispatch` disable window (~2.6 ms), not "GPE disabled".
- Agent C's 374-sample distribution: `STS enabled` 91.2%, `EN STS enabled` 5.1%, `STS disabled` 3.7%, `EN=1/STS=0` 0 → persistent level, not a pulse train.
- **Agent B: no OEM AML writes `GPI_GPE_EN`.** `ISME` reads `STS & GEN`; `CAGS` writes only STS (RW1C); `SHPO` writes `HOSTSW_OWN` (`0xB0` region), not GEN. The GEN bits (bit4/bit16) are set by firmware-side GPIO configuration (Level 2/3).
- **Agent D: GNVS/board clue.** GNVS offsets are confirmed (`GFPS 0x465`, `GFPI 0x469`, `GBTK 0x471`, `GBTI 0x475`, `GPDI 0x479`, `GPLI 0x47D`). E3b values: `GPDI=GPP_B_20` (touchpad IRQ), `GFPI=GPP_E_3` (fingerprint IRQ), `GPLI=GPP_E_17` (touch-panel IRQ, TPL1), `GPLR=GPP_E_6` (touch-panel reset). **GPP_E_4 is not in GNVS/PINR.** The old `GPDI=g14p4` guess is wrong. The E3b script (`97caf41e…`) was executed; F v2 PASS.
- **Correct future sequence (not authorized):** `GEN0(0x000E0004)` first, then `CAGS(0x000E0004)`; expected `GEN 0x00010010 → 0x00010000` (preserve bit16), `STS 0x00000014 → 0x00000004` (preserve bit2).
- **`GGPE 0x6F→0x69` patch #20 is dead only for the four renamed `_PRW`**: RP03/04/05/08 `_PRW` were renamed to `XPRW` by #16–#19, so those four no longer consume `GGPE`. Other `PPRW` consumers (RP01/RP09/RP21/PXSX) can still call `GGPE`; #20 may still affect them. The active macOS suppressor is #21 `_L6F→XL6F`, not #20. A control experiment that restores `_L6F`/`_PRW` must explicitly disable #20 and trace every `PPRW` consumer.
- **SSDT-G83-RPWAKE disassembly (main verification)**: its `_PRW` methods are inside `If (!_OSI("Darwin"))`; on Darwin they are not defined. Combined with #16–#19 (`_PRW`→`XPRW`), **macOS currently has no `_PRW` for RP03/04/05/08**. The Linux RP08 `_PRW`→0x6F enabler chain is therefore **not active on macOS**. A valid macOS reproduction/control must restore OEM `_PRW` (disable #16–#19) **and** `_L6F` (disable #21); restoring `_L6F` alone may not reproduce the storm. This is a control-variable requirement, not an installation plan.

### 3.6 E3b — GNVS/PADCFG read-only run (2026-11-28)

- Raw bundle: `raw-data/e3b-20261128-102154/`; `SHA256SUMS.txt` 12 entries; local copy **12/12 OK**.
- Script `97caf41e…`; F v2 audit PASS; `iomem=relaxed`; DSDT `b97a49fa…` match.
- GNVS fields: `GFPS=0`, `GFPI=GPP_E_3 (0x090E0003)`, `WBBR=GPP_C_10 (0x090B000A)`,
  `GBTK=GPP_B_4 (0x09000004)`, `GBTI=0`, `GPDI=GPP_B_20 (0x09000014)`,
  `GPLI=GPP_E_17 (0x090E0011)`.
- Whole-GNVS 24-bit scan `0x000E0004`: **0 hits**; `PINR` group14/pin4: **0/30**.
- Presence: `FPTT=0` (ACPI SPI fingerprint disabled; **physical clickpad sensor present**),
  `FPTM=1`, `TPDT=1`, `TPDM=1`, `TPLT=0`, `TPLM=1`,
  `SDS0=1`, `SDS1=2`, `SDS7=1`, `SDS8=0`, `SDS9=1`.
- GPP_E_4: `PADCFG0=0x00080102` (GPIO input, TX disabled, RX=1, level, SCI, RXINV=0,
  no pull), `PADCFG1=0x00000030` (`IRQ=0x30`, `IOSTERM=0`, `PULL=NONE`, `IOSSTATE=0`),
  `GPI_GPE_STS=0x00000014` (bit2+bit4), `GPI_GPE_EN=0x00010010` (bit4+bit16),
  `HOSTSW_OWN=0x00002080` (bit4=0 → ACPI), `PAD_OWN=0x00000000` (pin4 nibble=0 →
  host domain, not CSME; not an ACPI-ownership proof).
- `HOSTSW_OWN` bit4=0 is the primary ownership evidence: **ACPI/firmware owns** the pad
  (host software does not). `PAD_OWN` pin4 nibble=0 means **host domain, not CSME**; it is
  not an ACPI-ownership proof. The combination is **host domain + ACPI-owned**.
  `PADCFG0.ROUTE_SCI=1` and `RXEVCFG=level` mean it is an ACPI level SCI input.
- No ACPI `_AEI`; no static `GpioInt`/`GpioIo` pin list with 324 in the DSL; no
  `_CRS`/`_PRW`/`_DSM` reference to GPP_E_4 in the DSL; AML byte search for
  `04 00 0E 09` / `04 00 0E 00` found no target hit. **C2's AML GPIO-descriptor parser has
  a tag error** (`0x8E` is SerialBus; correct tag `0x8C`); H2's correct `0x8C` parse has no
  static 324. Runtime consumers are not fully excluded.
- Manual `/dev/mem` read reported `0xFFFFFFFF`; exact command/boot not recorded. The script's
  mmap read is valid and plausible; do not treat either as authoritative until the method
  comparison is done.
- EC device `\_SB.PC00.LPCB.EC` has `_GPE=0x6E`; the 0x6E residual is separate from 0x6F.
- **Generic-table clue**: `GFPI=GPP_E_3` is set even though `FPTT=0` (FPNT `_STA=0`), and
  `GPLI=GPP_E_17` is set even though `TPLT=0` (touch panel absent). The firmware's GNVS/GPIO
  defaults are not fully device-conditional; this supports the "generic SKU table leaves an
  orphan GPE" hypothesis (L2 for the pattern, L3 for the exact device).
- **Working interpretation (not final):** firmware configured GPP_E_4 as an ACPI level SCI
  input and enabled its GEN bit; no static ACPI consumer is known, but runtime consumers are
  not fully excluded. The pad is high. The 2-tier master GPE 0x6F therefore re-asserts after
  each ACPICA clear. The physical signal is still L3; the orphan-GPE software status is L2.

## 4. Current macOS baseline (do not change)

- Stable config SHA256: `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`.
- Active 0x6F-related ACPI patches:
  - `GGPE` fallback `0x6F` → `0x69`;
  - `_L6F` → `XL6F` (no `_L6F` handler);
  - RP03/RP04/RP05/RP08 `_PRW` → `XPRW`.
- `SSDT-G83-GPEMASK`, `L6FHPME`, `L6FMASK` disabled; `DEEPIDLE`, `RPWAKE`, `PWRWAKE` enabled.
- **Agent B correction**: patch #20 (`GGPE 0x6F→0x69`) is dead only for the four `_PRW` renamed to `XPRW` (#16–#19). Other `PPRW` consumers (RP01/RP09/RP21/PXSX) can still see `GGPE`; #20 is not globally dead. The active macOS suppressor is #21 (`_L6F→XL6F`), not #20.
- **macOS `_PRW` absence**: `SSDT-G83-RPWAKE` defines `_PRW` only under `If (!_OSI("Darwin"))`; on Darwin there is no RP03/04/05/08 `_PRW`. The Linux `_PRW`→0x6F enabler chain is not active on macOS. A macOS reproduction must restore OEM `_PRW` as well as `_L6F`.
- `_L6F→XL6F` is a suppression, not a root fix.
- No `GEN0` / register write is installed.
- **Existing design artifacts are outdated**: `Sources/ACPI/SSDT-G83-GEN0.dsl` and `FIX-DESIGN-GPE-0X6F.md` still call `GEN0(\PSW2)`, but E3 shows PSW2 STS/GEN=0. **Do not install.** The target must become GPP_E_4 (`0x090E0004` full EDK2 pad, `0x000E0004` group/pin), and only after GNVS/PADCFG cross-checks.

## 5. Evidence levels

| Level | Statement |
|---|---|
| **1 — observed** | E2 A/B/C rates; E3 candidate register/address values; DSDT field values; DSDT hash; pinctrl source mapping. |
| **2 — high-confidence inference** | 0x6F is a 2-tier master GPE; RP08 `_PRW` (`RPN2=8`, `PSW2=0x090C0004`) holds the runtime enable reference; GPP_E_4 is the only `STS=1 & GEN=1 & non-direct` pad; `_L6F` does not clear it; a persistent level explains the stable 352/s loop. |
| **3 — hypothesis** | The board-level signal and device behind `GPP_E_4`; persistent high vs one-time latch vs floating; exact firmware GPIO table entry; E16 future behavior; the exact hardware OR timing. |
| **4 — excluded/not supported** | SD-card insertion state as the steady source; PSW2/RP08 as the active `AL6F` source pad; `AL6F` pads as the source; "EN=0 means GPE disabled"; "352/s is the hardware signal frequency"; TGL-H mapping. |

## 6. Known gaps / must not be overclaimed

1. **Board signal unknown**: E3b read `PADCFG0=0x00080102` (PMODE=0 GPIO, input, level, SCI, RX=1, no pull) and `PADCFG1=0x30` (INTSEL=48, no pull). The **physical board net is still unknown**; the chip-side config is not native SATA. Agent D confirmed `GPDI=GPP_B_20`, `GFPI=GPP_E_3`, `GPLI=GPP_E_17`, `GPLR=GPP_E_6`; C3 corrects TPL1 to a touch-panel controller, not TrackPoint; the old `GPDI=g14p4` guess is **wrong**. GNVS `0x465..0x47D` was read by E3b; whole-region `0x000E0004` scan 0 hit. `SATA_DEVSLP_0` is a default pin name, not a board netlist proof. The E3b script (`97caf41e…`) was executed; raw data 12/12 verified; F v2 (E3b script) PASS. The **next** script `e3b2_readonly_probe.py` (`e9271d38…`) has F v2 audit `efb19da7…`: YES for one read-only run, with an exact-`/dev` outdir caveat.
2. **Address-region clarification (Level 1, local DSDT rechecked)**: PNP0C02 `0xFD000000–0xFD68FFFF` is the PCHRESV region, not the GPIO validator. DSDT `\_SB.GPI0._HID` returns `INT34C5` for this boot (`PCHS=2`, `PCHH=1`, `GPHD=0`). `\_SB.GPI0._CRS` (RBFL branch) declares four `Memory32Fixed` windows: `LPCB+0x6E0000`, `+0x6D0000`, `+0x6A0000`, `+0x690000`, each `0x10000` (local DSDT 22192–22300). Therefore `0xFD6A0000–0xFD6AFFFF` is a valid GPIO community window, and `0xFD6A014C/0xFD6A016C` are inside it. Agent A also notes strict devmem returns `-EPERM`, not `0xffffffff`; the reported `0xffffffff` is more likely an address/P2SB-config read error, but the original command was not preserved. The discrepancy is still unresolved; any future write must use the same ACPI OperationRegion path for readback.
3. **Other sources**: E3 scanned the DSDT-defined GPIO GPE words; a source outside that table is not proven absent.
4. **E2 scope**: the SD card's insertion state is excluded as the steady source, but the reader's `_PRW` reference is confirmed as the **0x6F enabler**. B/C's `STS disabled` pauses are `_PRW` reference drops/re-adds, not card state. The actual source pad is independent.
5. **0x6E / S3**: EC GPE 0x6E (~21/s) and `hostBridge.preventSleep` are separate; not part of this root-cause claim.
6. **macOS vs Linux**: macOS has the `GGPE 0x6F→0x69` patch; Linux is unpatched. The hardware pad is OS-independent, but the macOS routing differs.

## 7. Rule for the final report

Do not promote the GPP_E_4 hypothesis to Level 1 until the GPIO mapping, ACPI call chain, register semantics, GNVS/device mapping, and red-team audit have been cross-checked. A majority of agents repeating the same source is not independent evidence.

## 8. Independent agent reports (completed so far)

| Agent | File | SHA256 | Key role |
|---|---|---|---|
| A | `agents/A-gpio-mapping.md` | `00aacc02d7738eb852df9255b66f10554facb1b426ece32a43653ca09a02cd75` | TGL-LP mapping, GPP_E_4, 2-tier 0x6F |
| B | `agents/B-acpi-call-chain.md` | `047f5449974ca8410a5945c76f7b3421a962e6d121d0e139660b15516a407633` | call chain, no AML GEN write, #20 partial (not global), GEN0+CAGS |
| C | `agents/C-interrupt-mechanism.md` | `4a423fbb5e9cb9e4af42a366ed8b99f02c1707bda3543fb435ffe9c7164906db` | count/enable semantics, pause windows, RP08 enabler |
| D | `agents/D-gnvs-device-mapping.md` | `a8e7d5d7a79bdf5cfa5d9df8225a63956777aa504e4850e32f2d2a6c3535fc73` | GNVS offsets/consumers, GPLR=GPP_E_6, E3b script `97caf41e…` |
| E | `agents/E-repair-options.md` | `757660e2a4574d475ff8f86f4ed9f95ef6a55b5b6b4d75694ee6264f9eb6df3a` | A/B/C comparison, B1 conditional, T1/T2/T3 |
| F | `agents/F-safety-validation.md` | `494e89ce170aecd6a99d7dc60cb631e629873b961e8947d587c66e3e85e8bd85` | read-only audit, address chain, rollback |
| G | `agents/G-redteam.md` | `8f36d7e21d6a0d2945654008bb15a367dc27f88500b03d4befe0cc0f758e4e15` | independent falsification, L2 vs L3 |

Pending: none from round 1 (A–G all landed). Round-2 status is in §9.

## 9. Round-2 reports (E3b integration)

| Role | File | Status |
|---|---|---|
| A2 register decode | `agents/A2-register-decode-audit.md` | landed; structurally complete |
| B2 data reliability | `agents/B2-data-reliability-audit.md` | landed; structurally complete |
| C2 ACPI trace | `agents/C2-acpi-reference-trace.md` | landed; ends “报告结束” |
| D2 physical identity | `agents/D2-physical-identity.md` | landed; structurally complete |
| E2b causal chain | `agents/E3b-causal-chain-audit.md` | landed; structurally complete |
| F2 BIOS | `agents/F2-bios-root-cause.md` | landed; structurally complete |
| G2 repair design | `agents/G2-repair-design.md` | landed; structurally complete |
| H2 red team | `agents/H2-redteam.md` | **completed (restart)** (SHA256 `9ef1cb71…`, 1016 lines); B1 NO-GO; main-agent `17-MAIN-REDTEAM.md` is supplementary |
| F v2 script audit | `agents/F-e3b2-script-audit-v2.md` | **completed** (SHA256 `efb19da7940090d7302d26a5e1503b199c2b6fce5c7700e11c6e6c9fabc6be86`); YES for one read-only run; exact-`/dev` outdir caveat |

The 7 A2–G2 reports have final conclusions and even code fences; the provider also reported
a quota error at completion. They are **drafts for cross-audit**, not “all agents completed
normally.” H2 and F v2 completed on restart and are counted as complete.

## 10. Phase-3 reports (final)

**10/10 landed:** A3 board identity, B3 schematic, C3 sibling configs, D3 Windows drivers,
E3 BIOS init, F3 Intel pin map, G3 public cases, H3 runtime consumers, I3 experiment value,
J3 independent red team. Files: `phase3/*.md`; per-file hashes: `phase3/SHA256SUMS.txt`.
Main synthesis: `phase3/PHASE3-REPORT.md`. Key outcomes: no public boardview/net name; no
Windows 324/0x6F consumer; BIOS CAB opaque and 8.90 not a fix; G83/HS GEN0 sibling case;
25 `0x8C` descriptors/no static 324; E3b-2 not the default; C baseline, B1 NO-GO.
Stage-0 follow-up: `phase3/sources/pmset-custom-20261128.txt`,
`pmset-sleep-sd-20261128.txt`, `macos-disk-sd-20261128.txt`,
`macos-pm-kernel-20261128.txt`, `sd-rp08-ioreg-20261128.txt`. The 14:20 manual sleep was
59 s S0ix Deep Idle, not hibernate; no DarkWake; SD enumerated after wake; the reader is
Realtek RTS522A at `RP08@1c0000/PXSX@0`; C's RP08 `_PRW` removal is consistent with the
non-wake but not proven causal. Stage-0 functional status: BT/USB/SD read-write normal,
manual wake works, no black screen; TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power, and
Wi-Fi stability are **untested**. The manual `/dev/mem` `0xFFFFFFFF` command/time was
searched for and **not recovered**; only the E2E3 summary note remains, and “strict
devmem” is unproven (H2: strict `/dev/mem` normally returns `-EPERM`, not all-ones).
Mark it unknown.

## 11. Phase 5 — E3b-3 audit (2026-11-28)

**Bundle:** `phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/` (copy of
`<SD_VOLUME>/gpe-diag/e3b3-…/`), boot_id `<BOOT_ID>…`, script `faf81fd7…`,
DSDT `b97a49fa…`. Manifests: main **66/66**, `run` **44/44**, `fingerprint` **3/3**,
VOID **3/3**, `plan` **2/2**; SD↔workspace **67/67** byte-identical. No data corruption.

**New L1 facts:**

- Baseline 599/29.994 s → `gpe6F` **360.805/s**; PCH 100/4.972 s → **Δ0** with
  `sts_6f=1`, `en_6f=0`, `en_byte=0x62`; fingerprint 300/14.996 s → **363.297/s**;
  VOID 363.006/s. Cross-stage means are **not** constant (309.6/s, 237.5/s) → the rate is
  an OS dispatch rate, not a signal frequency.
- **The 5.5 s pause is channel gating, not source stop.** `gpe6F` last changes at
  `23:35:31.671654`; frozen through `23:35:37.171075` = **5.499 s** (bracket 5.449–5.550).
  In the same window `rx=1`, `sts4=1`, `gen4=1`, `padcfg0=0x00080102` are unchanged; only
  PCH `GPE0_EN.0x6F=0`. State **B**. "≥7.3 s" was a `t`/wall mix-up; "2.2 s gap" does not
  exist (real gap 0.377158 s).
- Normal ACPICA dispatch disable window is **2.6–2.8 ms** (360.8/s); 5.5 s ≈ 2000×.
  Mechanisms: **M2** GPE runtime enable reference (first; `acpi_setup_gpe_for_wake()` drops
  the auto-enable reference, `evxfgpe.c:423-431`) vs **M1** `kacpid_wq` dispatch delay
  (source-closed, no 5.5 s natural cause). E3b-3 does not store sysfs flags → **unresolved**.
  New confounder: the CSV is written to the SD reader at **RP08**, whose `_PRW` falls back
  to 0x6F; but 0.5 s flushes make a 5 s runtime-suspend unlikely — eliminate it anyway.
- **MISCCFG correction:** `0x0E0432FB` bits `11:8/15:12/19:16` are the real Intel
  `GPE0_DW0/1/2` (Vol2 §27.4.3 p.1106) → `2/3/4`; **not** a script pseudo-decode.
  But "`dw2=4` vs `GEI2=5`" is **not** a contradiction: `GEI=[2,3,5]` is from the E3b-2
  boot, a different encoding space (4 = GPD), and PMC `GPIO_CFG.DW2` was not read.
  Group 14 (`0xC`) is in neither set → tier-2 0x6F unaffected.
- **E16** remains an armed orphan: edge + sticky `GPI_GPE_STS` + `GEN16=1` + no AML clear
  (AL6F only PSWP/WLWK/WWKP/PSW2) → one edge can latch and drive 0x6F once 0x6F is
  dispatchable. `STS=0` only means "no edge this boot". Do not mask it.
- **Fingerprint press is inconclusive:** the formal CSV has **no marker column**; VOID and
  formal are data-identical in kind. `usb_candidate_bound=true` is the generic `usb` device
  driver (interface `3-7:1.0` `driver=null`; `lsusb -t` `[none]`), not a function driver.
- **10 s recheck Δ3632 has no raw file** (and the probe has no such stage). Only DSH-report
  context; 363.2/s fits the fingerprint phase, not "right after PCH" (where rate was 0).
- Authorization: **2×15 s** press (VOID + formal) vs the authorized optional 1 → record.

**Recovery gap (L1):** the SD boot EFI config is **pre-C** (`92ce1a52…`); the C backup
`Backups/stable-hardmask-20261127-1938/OC/config.plist` is `469ccc87…` but has **no
`EFI/BOOT`**; the internal ESP cannot be mounted read-only now; no USB test ESP, no drill.
C recoverability is at most **R1-**.

**Reports:** `phase5/A…H-*.md`; synthesis `phase5/PHASE5-REPORT.md`; hashes
`phase5/SHA256SUMS.txt`.
