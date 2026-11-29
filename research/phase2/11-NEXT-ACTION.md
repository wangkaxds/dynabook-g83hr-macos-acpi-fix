# 11 — Next Action (phase 5)

> **Phase 5 supersedes the phase-3 order below.** Full synthesis: `phase5/PHASE5-REPORT.md`;
> single action: `phase5/NEXT-ACTION.md`.
>
> **Current:** C remains the only deployable baseline; B1/Layer 1/2/3 are NO-GO.
> **Next single action (needs authorization):** build a **bootable, hash-verified C USB**
> (`EFI/BOOT/BOOTx64.efi` `d0163dfb…` + `EFI/OC/` from `Backups/stable-hardmask-20261127-1938`,
> config **`469ccc87…`**) and perform one boot/rollback drill. Zero register risk; it is the
> prerequisite for every experiment and for C disaster recovery.
> **Do not** start with more sampling, T4a, GEN0, or Layer 1. The SD boot EFI is **pre-C**
> (`92ce1a52…`); the C backup has no `EFI/BOOT`; the internal ESP cannot be mounted read-only.
>
> Phase-5 L1 facts: E3b-3 66/66; `gpe6F` 360.805/s; the 5 s pause is PCH `EN7=0` while E4 is
> high (5.499 s, state B); E16 is a potential single-edge source; press is inconclusive
> (no marker). See `phase5/PHASE5-REPORT.md`.
>
> ---
>
> Phase-3 report: `phase3/PHASE3-REPORT.md`; agent reports in `phase3/`.

> Read-only. No hardware write, EFI/ACPI/BIOS change, SSDT install, or reboot.
> Full report: `13-E3B-COMPREHENSIVE-AUDIT.md`; executive: `00-EXECUTIVE-SUMMARY.md`.

## Current state

- E3b raw data: `raw-data/e3b-20261128-102154/`; **12/12 SHA256 OK**.
- DSDT `b97a49fa…b44c`; PCHS=2; LPCB=`0xFD000000`; INT34C5 covers the target.
- GPP_E_4: `PADCFG0=0x00080102` (GPIO input, level, SCI, RX=1, no pull),
  `PADCFG1=0x30` (INTSEL=48, no pull), `STS=0x14`, `GEN=0x10010`,
  `HOSTSW_OWN=0x2080` (bit4=0 ACPI), `PAD_OWN=0` (host domain, not ACPI).
- GNVS: `GFPS=0`, `GFPI=GPP_E_3`, `WBBR=GPP_C_10`, `GBTK=GPP_B_4`, `GBTI=0`,
  `GPDI=GPP_B_20`, `GPLI=GPP_E_17`; whole-region `0x000E0004` scan 0 hit;
  `PINR` 30 pairs 0 target.
- ACPI: no DSL/literal AML reference to E4; C2's AML GPIO-descriptor parser has a tag
  error (`0x8E` is SerialBus; correct tag `0x8C`). H3's correct parse found **25
  descriptors (13 Io/12 Int)**, no static 324; runtime/driver consumers are not fully
  excluded. `_L6F/AL6F` never clears E4; no AML writes GEN.
- Causal chain: E4 → GPIO GPE → 2-tier 0x6F → SCI → `_L6F` → 352/s loop (L2).
- Level vs latch: **not distinguished** (single RX sample); E16 (`GEN` bit16=1,
  `STS`=0) is a second orphan; B1 is **NO-GO** until T1/T2/T3/T4.
- Current C (`_L6F→XL6F`) remains the baseline.

## Reports / agent status

- 8 round-2 reports landed (A2–H2). A2–G2 were written before a provider quota error at
  completion; H2 completed on restart (`9ef1cb71…`); use as drafts, not authority.
- **Phase 3: 10/10 reports landed (A3–J3)**, final hashes in `phase3/SHA256SUMS.txt`.
- F v2 script audit: **completed** `agents/F-e3b2-script-audit-v2.md` (SHA256 `efb19da7…`);
  current script `e9271d38…` is **YES** for one read-only run; exact-`/dev` outdir caveat.
- No hardware writes; no EFI/ACPI/BIOS/SSDT changes.

## Next action

**Do not make E3b-2 the default.**

1. **Stage 0 (zero cost):** user answers received: fingerprint present; no SIM slot (WWAN
   unconfirmed); no Windows install; BT/USB/SD read-write normal; manual wake works; no
   black screen; C + manual sleep + SD insert → no auto-wake, **not attributed to C**.
   `pmset` shows `hibernatemode 3` safe sleep, 59 s **S0ix Deep Idle** (not hibernate), no
   DarkWake, SD enumerated after wake, wake reason `PWRB/UserActivity`. 113 RTC/Maintenance
   + 3 PWRB wakes, **0 GPE lines**, **0 hibernate/standby transitions**. **C cost is not
   proven zero:** TB4 hotplug/wake, Wi-Fi/WWAN wake, sleep power, and Wi-Fi stability are
   **untested** (`_L6F` is a TB-hotplug path; `L6FHPME` disabled). `/dev/mem` command/time
   is **unknown** after searching workspace/DSH/shell/opencode records; no Windows driver
   set. Still missing: a control with RP08 `_PRW` restored, a no-insert control, exact SD
   insertion time, and whether SD/RP/TB4/WiFi/WWAN wake is needed.
2. **Stage 1 (public): complete.** A3–J3 landed; no public source names the net; the
   G83/HS GEN0 case is a sibling on Linux; BIOS 8.90 is not a fix.
3. **Stage 2 (conditional, separate authorization):** only if the user still wants B1/
   precise repair, run **one** consolidated read-only Tier A Linux boot:
   `scripts/e3b2_readonly_probe.py` `e9271d38…` with `--plan-only` first, then 30 s
   baseline + optional read-only `devmem` controls (REVID/PADBAR/MISCCFG/PADCFGLOCK/
   GPI_IS/IE) + optional 4×10 s interaction. No S3, no 6 phases, no 10 kHz, no writes.
   Save to SD `gpe-diag/e3b2-<time>/`; record `boot_id`.
4. **Stage 3 (NO-GO):** B1 write, BIOS flash, disassembly, SSDT install need separate
   authorization and closure of E16/wake/S0ix-resume (S3 if available)/macOS/failure-rollback.
5. Do **not** install old `SSDT-G83-GEN0.dsl` / `GEN0(PSW2)`; it also defines `_L6F` and
   can re-enable 0x6F (regression risk).

## Stop conditions

- DSDT/INT34C mismatch; `0xFFFFFFFF` on a target read without a second method.
- ACPI/driver consumer found for E4; E16 is a live wake; GEN write is locked/no-op;
  S0ix resume (or S3 if used) cannot be re-cleared; storm persists with GEN bit4=0.
- Any unexpected bit change during a write test.

## Safety

- Keep stable config `469ccc87…`; no EFI/ACPI/BIOS changes now.
- No B1 install; no register writes; no reboot without explicit approval.
- EC `_GPE=0x6E` (0x6E residual) is separate from 0x6F; do not mix.
