# 17 — Main-agent red team (supplementary; H2 is the primary red team)

> **Status update:** H2 completed on restart: `agents/H2-redteam.md` (1016 lines, SHA256
> `9ef1cb71…`). This file is the **main agent's supplementary** red-team pass, not H2. Do not
> cite it as “Agent H2”; use H2 for the primary independent red-team record.
> Read-only: no hardware write, no EFI/ACPI/BIOS/SSDT change, no reboot.

## 0. Verdict

**No B1 write is justified now. Keep C (global `_L6F→XL6F`) as the baseline.**

The mechanism is strong enough for L2, but three facts are not closed:

1. **GPP_E_4 persistent high vs stale latch** — E3b is a single `RX=1` sample; the 374×1 Hz
   samples only prove the 2-tier OR never deasserted.
2. **GPP_E_16** — `GEN` bit16=1, `STS` bit16=0, ACPI-owned, no handler. B1 re-enables `_L6F`
   and 0x6F; if E16 later asserts, the storm can return while B1 only clears E4.
3. **GEN write semantics / S3 rewrite / wake ownership** — unproven. A write could be a no-op,
   locked, or lost on resume; a live wake could be lost.

## 1. Claims challenged

| # | Main claim | Red-team result | Why |
|---:|---|---|---|
| 1 | Only GPP_E_4 is `STS&GEN=1` non-direct | **PASS (L2)** for the sampled boot | E3 scan + E3b; **13 GPCL groups scanned, 5 skipped (`sts_off=0xFFFF`)**; bit2 GEN=0; bit16 STS=0. Still a single boot. |
| 2 | Address chain `0xFD6A0AB0/AB4/14C/16C/BC/40` | **PASS (L1/L2)** | DSDT `GPCL[14]`, `GADR/GINF/ISME/CAGS/SHPO/GGPO`; A2/B2 independent; all inside `INT34C5`. |
| 3 | `PADCFG0` decode | **PASS (L1)** | RX=bit1, TX=bit0, PMODE=bits12:10=0, level, SCI, RXINV=0, TXDIS=1, RX=1. Coreboot/Linux/EDK2 agree. |
| 4 | `PADCFG1=0x30` is pull | **REJECTED** | `0x30` is INTSEL=48; `PULL=0` (none), `IOSTERM=0`, `IOSSTATE=0`. Old script decoder is wrong; A2/B2 agree. |
| 5 | `PAD_OWN=0` means ACPI | **REJECTED** | `HOSTSW_OWN` bit4=0 is the ACPI ownership proof; `PAD_OWN` 0 is **host domain (not CSME)**. D2's table is imprecise; A2/B2 are authoritative. |
| 6 | No ACPI consumer | **PASS (L2) / UNCERTAIN (L3 runtime)** | C2: 0 DSL/AML/GPIO-resource hits; 30 PINR pairs 0. Runtime SMM/EC/direct MMIO and dynamic overlay not fully excluded. |
| 7 | 352/s is the signal frequency | **REJECTED** | E2b: it is the ACPICA/workqueue dispatch loop (~2.84 ms/event); `EN=0` window 91.2%. |
| 8 | `STS disabled` means source gone | **REJECTED** | E2b: `STS` token means hardware STS=1; `EN` missing means EN=0; the OR remains high. |
| 9 | `RX=1` proves continuous high | **NOT PROVEN** | Single sample. Level and latch models both fit; active-low idle-high is also possible. |
| 10 | B1 `GEN0(0x000E0004)` is precise/safe | **NO-GO now** | G2: E16 risk, wake loss, GEN lock/write semantics, S3 rewrite, #20 confounder. |
| 11 | Physical identity is fingerprint/SATA | **L3 only** | D2: no boardview; known devices (touchpad/BT/WWAN/SD/EC/PD/fingerprint IRQ) are L4. |
| 12 | Manual `0xFFFFFFFF` means script is wrong | **NOT SUPPORTED** | B2: full-1 is typical of wrong address/no response; strict devmem returns -EPERM, not all-1. A second read is still required. |

## 2. Strongest alternative explanations

1. **Active-low device IRQ, idle high, wrong polarity.** `RXINV=0`, level, `RX=1`; if the board
   signal is an idle-high active-low IRQ, the firmware polarity is wrong. Then `CAGS` alone
   would clear once and re-latch; only a pad-config fix (A) or GEN0 (B1) would stop it.
2. **One-time boot latch.** A pulse at boot set `GPI_GPE_STS`; no handler clears it; the pad is
   now low. Then `CAGS` (D) would stop the storm and preserve GEN/wake. E3b's single `RX=1`
   argues against but does not exclude it.
3. **Floating input.** No internal pull; external net absent; the pad may float/toggle. Then
   GEN0 stops the storm, but a pad pull/BIOS fix (A2/A7) is the real fix.
4. **Second orphan: GPP_E_16.** `GEN` bit16=1, no handler. B1 re-enables 0x6F; a future E16
   assertion can recreate the storm. B1a is not sufficient unless E16 is characterized.
5. **SMM/EC direct MMIO.** No AML writes GEN, but firmware/SMM could rewrite GEN or force STS.
   ACPI tables cannot exclude this; T1/T3 must sample before/after S3.

## 3. Falsification experiments

### R1 — Full GPP_E scan + E16 characterization (read-only)

- Read all 25 pads' `PADCFG0/1`, `HOSTSW_OWN`, `PAD_OWN`, `PADCFGLOCK/TX`, `STS`, `GEN`.
- Expected: only E4 `STS&GEN=1`; E16 `GEN=1/STS=0`; no third source.
- Falsifies: another `STS&GEN=1` → B1a insufficient; E16 is a live source.
- Risk: none (read-only); rollback: none.

### R2 — High-frequency RX/STS/GEN/0x6F sampling (read-only)

- ≥1 kHz for 10 s; `PADCFG0.RXSTATE` bit1, `STS` bit4, `GEN` bit4, PCH GPE0 STS/EN 0x6F,
  `gpe6F` counter.
- Expected if persistent: RX=1, STS=1, GEN=1; `gpe6F` ~352/s.
- Falsifies: RX mostly 0 or toggling → latch/floating/edge; `CAGS`-only may be viable.
- Risk: read-only; `/dev/mem` SIGBUS on bad address; use verified INT34C5 window.

### R3 — Method comparison (read-only)

- Same boot: mmap, pread, `devmem`, `dd`; target + neighbor + known NVS.
- Expected: all methods agree on a live register; manual `0xFFFFFFFF` reproduced only at a
  wrong address/PCI config or after a different boot/power state.
- Falsifies: if mmap differs from pread/devmem at the same address, the script's provenance
  is suspect; stop.
- Risk: none; no write.

### R4 — Device interaction matrix (read-only)

- Baseline, touchpad, fingerprint (if present), USB-C plug, AC plug, idle.
- Expected: no RX/STS change for an absent/strap net; a change identifies the candidate.
- Falsifies: a live device wake → B1 may lose wake; do not GEN0 without a handler.
- Risk: physical actions only; no S3/lid close.

### R5 — S3/reboot persistence (read-only except the suspend itself)

- Before/after S3: `PADCFG0`, `STS`, `GEN`, `gpe6F`; 3 cycles.
- Expected: firmware may rewrite GEN; wrapper (future) must re-clear on first `_L6F`.
- Falsifies: if GEN returns and no `_L6F` runs, B1 needs `_WAK`/`_PTS` hook or C.
- Risk: suspend may fail on this hackintosh; separate authorization.

### R6 — Write semantics (only after separate authorization)

- No-op RMW to GEN (write same value), read back; then clear bit4, read back.
- Expected: `0x10010` unchanged; then `0x10000`; bit16 preserved.
- Falsifies: no change → GEN read-only/locked; B1 impossible. Any other bit change → stop.
- Risk: hardware write; full backup/USB test; rollback by reboot (GEN volatile).

### R7 — Control: wrapper without GEN0 (config change; separate authorization)

- Restore OEM `_PRW`, disable #20, keep #21, add wrapper without `GEN0`.
- Expected: storm reproduces (~352/s); `_L6F` runs but does not clear E4.
- Falsifies: no storm → B1 causal chain/test cell invalid; stop.
- Risk: EFI/config change; test on USB ESP only.

## 4. GO/NO-GO

**NO-GO for B1.** Minimum evidence before any write:

1. R1 confirms only E4; E16 characterized (live wake vs unused).
2. R2 distinguishes persistent vs latch/floating.
3. R4 shows no live device/wake dependency, or the user accepts the loss.
4. R6 shows GEN is RW and bit4 clears with bit16 preserved.
5. R5 shows persistence/rewrite behavior; wrapper can re-clear or a `_WAK` hook is designed.
6. R7 control reproduces the storm in the exact B1 test cell.
7. Full ESP backup + USB test ESP + stable config backup.

If any fails: keep C. C is a suppression, not a root fix, but it is the only deployable
baseline until the above is closed.

## 5. Notes on agent evidence quality

- 7/8 round-2 reports landed before the provider quota error; they are structurally complete
  (final conclusions, even code fences), but the agent processes may not have returned a
  normal final message. Treat them as **drafts**, not authority.
- H2 did not land; this file is the main-agent substitute.
- F's script audit is for `ce221ba6…`; F v2 (`F-e3b2-script-audit-v2.md`, `efb19da7…`)
  re-audited the current `e9271d38…` and says YES for one read-only run, with only an
  exact-`/dev` outdir name-guard caveat. Use `<LINUX_OUT>/...`, never `--outdir /dev`.
- Cross-audit conflicts found: D2 `PAD_OWN` wording; old C `STS disabled` wording; old B1
  “preserve bit16 is enough” claim. Resolved in favor of A2/B2, E2b, G2 respectively.

---

## 6. Phase-5 addendum (independent H + main adjudication)

Full H report: `phase5/H-independent-redteam.md` (SHA256 `1277ee1c…`); synthesis:
`phase5/PHASE5-REPORT.md`.

**Adopted from H:**

- **20 Hz is not DC.** 599/599 `RX=1` at 50 ms sampling vs a 2.77 ms dispatch period is 18×
  undersampled; a narrow-low pulse train would also give 599/599. Say "sampled high", not
  "always high". It does not change the level-GPE mechanism (the level is high at each
  dispatch), but it forbids "DC" claims.
- **The formal press run has no marker → inconclusive**, not "negative correlation". D's
  "weakens" must be softened.
- **E16 is a potential single-edge storm source** (edge + sticky `GPI_GPE_STS` + `GEN16=1`
  + no AML clear). `STS=0` is "no edge this boot", not safety.
- **`pinmux` UNCLAIMED ≠ no firmware/hardware consumer**; the same line says
  `[LOCKED tx, ACPI]`, and `gpioinfo` was absent from the run.
- **`usb_candidate_bound` is a device-level `usb` driver**, interface `driver=null`.
- **Recovery capability is zero** (R-01..R-09/R-15 not PASS; only `OC/`, no `EFI/BOOT`; no
  USB test ESP; no drill). C ≤ R1-.
- **SD logging is a confounder**: the CSV is on the RP08 reader whose `_PRW` falls back to
  0x6F; a future experiment must log to tmpfs, not the SD.

**Not adopted / stale:**

- H's "E 的 2.377 s 间隙 / 1 s 全局停顿" targeted a pre-final E. The final
  `E-causal-experiment-design.md` has **0.377158 s** and explicitly says "not a global
  pause" (E §1.3.1). The remaining wording issue is minor: the 0.151 s three-counter static
  tail is the EC ~1 s burst gap + the 0x6F stop, not evidence of a "global pause".
- H's MISCCFG line ("P0 `dw2=4` hard gate → `contains_0xC=false`") reaches the right
  operational conclusion, but the reason is C's: the field is real, the **comparison** is
  invalid (cross-boot, different encoding, `GPIO_CFG.DW2` unread).
- H could not audit F v2 (it landed later). F v2 addresses the "Layer 1 only `External`s
  GEN0" defect with a self-contained `E4G0`, method-local `OperationRegion`, RMW, guards and
  `E4RS` readback. The valid residual point is **observability**: under C, 0x6F never
  dispatches, so Layer 1 cannot prove efficacy — only Layer 2 can.

**Phase-5 verdict (unchanged from H):** C **GO**; B1a/b/c, Layer 1/2/3 install, any
GEN0/CAGS write, any internal-ESP change **NO-GO**; "keep C" (B1d) **GO**. New: the first
action is not a write or a sample, it is **making C bootable/restorable** (`NEXT-ACTION.md`).
