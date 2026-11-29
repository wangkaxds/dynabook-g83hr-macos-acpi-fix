# D — Phase 8 independent deployment red team

> **Read-only.** No hardware write, no AML load/execute, no SSDT/kext install,
> no EFI/config/NVRAM/BIOS/EC change, no reboot, no format. Only temp copies for
> `plutil`/`ocvalidate` (removed). Snapshot: 2026-11-28 19:1x PST.
> Evidence levels: observed (L1), source/spec (L2), inference (L3), unknown.
> Target: Dynabook G83/HR, BIOS 8.60, macOS 26.7.3, OpenCore 1.0.8.

## 0. Verdict

| Decision | Verdict | Reason |
|---|---|---|
| **(a) Touch the internal ESP** | **NO-GO** | No full current-ESP backup; no boot-tested C-equivalent external medium; `E4RS` unreadable; no NVRAM/boot-order snapshot; no rollback drill. |
| **(b) Load Layer 1** | **NO-GO** as specified | Gate 5 (full ESP) and gate 7 (`E4RS`) are unmet. A phone-only blind bootability probe is a different experiment and still cannot claim Layer 1 success. |
| **(c) Claim success after one boot** | **NO-GO** | Under C, 0x6F never dispatches: “no storm” is guaranteed by C, not by the mask. Under the current no-reader plan, one boot cannot prove execution; even with a reader, it cannot prove durability, efficacy, E16 safety, or resume. |

Top blockers: **H1 recovery**, **H2 backup**, **H3 observability**, **H4 `0x09` hides changes**, **H5 false “restored” claim**, **H6 wrong rescue selection**, **H7 stale inventory**.

## 1. Current-state corrections (the brief is stale)

`_internal/PHASE8-BRIEF.md:19-20` says the phone is not attached. It **is** attached now:

- `disk7` = `<PHONE_UEFI>`, 34.4 GB, USB, FAT32 **superfloppy** (no partition table), mounted at `/Volumes/<PHONE_UEFI>`; `EFI/OC/config.plist` = `81770ca8…` (**pre-C**); `EFI-ORIGINAL-20261128-1917/EFI` is byte-identical to the live `EFI` (diff empty).
- `disk2` = SDXC 31.3 GB, **MBR/FDisk**, `Windows_FAT_32`, mounted at `<SD_VOLUME>`; `EFI/OC/config.plist` = `92ce1a52…` (**pre-C**); full EFI has 33 kexts, `Drivers`, `Resources`; `com.apple.recovery.boot` 843 MB.
- `disk8` = `UDisk` 4.0 GB, MBR, only a 1.5 MB `0xEF` partition, no filesystem: **not** a rescue medium. Do not confuse it with the phone.
- `disk0s1` (internal ESP, 209.7 MB) is **not mounted**; `sudo -n` is unavailable. Full backup is still blocked.
- `ocvalidate` 1.0.8: C config, SD config, phone config, and a `/tmp` copy with one `ACPI/Add` entry all pass. `plutil -lint` passes all three.
- Candidate: `build/SSDT-G83HR-E4INI.aml` = `423a1dba…` (768 B); DSL = `dc9ed211…`; static 41/41; logic 23/23; namespace 14 `.dsl`, 0 conflicts.

`_internal/PHASE8-BRIEF.md:44` gate 1 is now satisfied; gate 2 is **not** (phone/SD are pre-C); gate 4 is **not** (no boot test evidence). `RECOVERY-MEDIA-GAP.md:10` still labels the SD “bootable” without a boot test.

## 2. Defects

### High (blocking)

**H1 — No C-equivalent, boot-tested external medium.**
`docs/recovery/RECOVERY-MEDIA-GAP.md:4-19`; phone `81770ca8…`, SD root `92ce1a52…`, C backup `469ccc87…`. A full C **file tree** exists at `<SD_VOLUME>/Backups/phase8-recovery-EFI/` (`BOOT` + `OC`, 176 files, config `469ccc87…`, `ocvalidate` pass), but it is **not** the SD’s boot `EFI` and has never been booted; it is a source, not a rescue. The only bootable C configuration is the **internal ESP**; touching it removes the only proven-C boot path. The SD is MBR with partition type `Windows_FAT_32`, not an ESP; the phone is a superfloppy. Firmware recognition is unproven for both. A hash-verified file set is not a boot test.
**Stop:** no internal ESP write until an external C medium boots and can mount/repair the internal ESP.

**H2 — “We have a C OC backup” is not a full current-ESP backup.**
`<HOME>/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC` has `config.plist` `469ccc87…`, `OpenCore.efi` `9ef21f9d…`, 33 kexts, ACPI, Drivers, Resources — but **no `EFI/BOOT/BOOTx64.efi`**. A full C tree (`BOOT` + `OC`, config `469ccc87…`, 176 files) now exists at `<SD_VOLUME>/Backups/phase8-recovery-EFI/`, which closes the missing-BOOT gap for assembling a medium. It is **on the SD**, not boot-tested, and is not a copy of the current `disk0s1`. Still missing: exact current internal config, full ESP tree, block-level image, NVRAM/boot-order, and a restore drill. The C tree can restore C **only if** the internal ESP’s other files are intact and an external C boots; it cannot restore a corrupted FAT32 or a different internal BOOT. `RECOVERY-MEDIA-GAP.md:15` still describes the older OC-only backup.
**Stop:** user-run read-only mount + full hash inventory, then full copy, before any ESP write. If admin is refused, gate 5 remains failed.

**H3 — `E4RS` is unobservable.**
`src/tools/README.md:3-12`; `agents/E-TEST-AND-RECOVERY.md:107-124`; `docs/architecture/LAYER1.md:67`. `E4RS` is an AML `Name` under `\_SB`, not a device property; `ioreg -p IOACPIPlane` does not expose it. A proxy `_UID` is a proposal only; `_INI` order and `_UID` update timing are unproven. A clean boot without a reader cannot distinguish `0x00` success, `0x08` already-masked, `0x09` no-take, `0x0D` PCH mismatch, or `_OSI("Darwin")` false. “No storm” is expected under C.
**Stop:** no success/failure claim without a validated reader (or an explicitly accepted blind test that claims nothing).

**H4 — `0x09` can hide a changed bit16/other bits.**
`src/acpi/SSDT-G83HR-E4INI.dsl:201-213`: after the write, the code checks `0`/all-ones (`0x0B`), then **bit4 still 1 (`0x09`)**, then full-dword equality (`0x0A`). If a partial/SMM write leaves bit4=1 but changes bit16 or another bit, the result is `0x09` (“write did not take; no change”), not `0x0A`. `docs/recovery/ROLLBACK.md:39` states “no change”; `tests/simulate_guard.py` has no `write_no_take + bit16_glitch` case. This defeats the stated full-dword invariant on that path.
**Fix:** compare the full dword **before** returning `0x09`, or return a distinct code for “bit4 still 1 and other bits changed”. Add the missing logic case.

**H5 — `0x0A` is documented as “bit16 changed and was restored”; it is not restored.**
`docs/recovery/ROLLBACK.md:40` is false after the H1 fix. `src/acpi/SSDT-G83HR-E4INI.dsl:209-213` leaves the changed value and bit4=0; no second write. `docs/architecture/LAYER1.md:38` correctly says “no restore”, but `ROLLBACK.md:40` and `tests/README.md:31` still say restored. An operator could believe E16 is back to normal when it is not.
**Stop:** any `0x0A` is an E16-unknown stop; cold boot to C; do not retry.

**H6 — The rescue selection can silently load the candidate again.**
If the candidate is on the internal ESP and panics, selecting the phone’s **macOS volume** in the internal OpenCore picker still uses the internal `config.plist` and SSDT. The user must use the **firmware boot menu** to select the phone’s `EFI/BOOT/BOOTx64.efi` (or the phone’s UEFI entry), not the internal picker’s macOS entry. `docs/recovery/ROLLBACK.md:30` says “reboot the internal ESP” but does not spell this out. A panic loop can result.
**Fix:** written user card with the exact firmware key and the two different selections.

**H7 — Stale inventory / wrong-disk risk.**
`_internal/PHASE8-BRIEF.md:19-20` says the phone is absent; my snapshot shows `disk7`/`<PHONE_UEFI>` mounted, while `agents/A-PHASE8-RECOVERY.md` (19:20) says no <PHONE> device. The conflict itself is a stop sign: re-run `diskutil list`/`info` immediately before any write and never rely on a stale inventory. `disk2` (31.3 GB), `disk7` (34.4 GB), `disk8` (4 GB) are all removable; a `dd`/`eraseDisk`/`newfs` against the wrong identifier could destroy macOS, the phone’s Android data, or the only backup. Use explicit `diskutil` identifiers, volume labels, and a read-only preflight; never raw `dd` to a device.

### Medium

**M1 — SD “bootable” is unverified; MBR/type may not boot.** `RECOVERY-MEDIA-GAP.md:10`. Boot-test the exact medium, not the file set.

**M2 — Phone C-equivalence is more than a config copy.** C backup vs phone differs in `config.plist`, `Kernel.Add[1] PC711ProbeForce` (C disabled), `WhateverXe.kext/Contents/Info.plist` and `Contents/MacOS/WhateverXe` (C `7616eb…` 1,890,560 B; phone `ed0144…` 1,765,160 B), and three disabled AML files (`SSDT-G83-GPEMASK/L6FHPME/L6FMASK`). Copying only `469ccc87…` is not C-equivalent; the C boot-arg includes `-wex-shp14b8-rate` and omits `-vi2c-force-polling`. Use the full C tree at `<SD_VOLUME>/Backups/phase8-recovery-EFI/` (which includes C `WhateverXe` and the three AMLs) or explicitly accept a non-identical kext.

**M3 — `MISCCFG` still does not require the known 2/3/4.** `src/acpi/SSDT-G83HR-E4INI.dsl:142-147` rejects only `0xC`; `0`/all-ones are rejected at `:133`, but `0x0E0432FD` (DW2=0xD, reserved) passes. The premise “GPP_E is not direct” is then unproven. Require exact `0x0E0432FB` (2/3/4) or reject unknown values. The H report’s M1 is only partly fixed.

**M4 — No same-boot pre-write baseline.** `_INI` runs before user space (`agents/E-TEST-AND-RECOVERY.md:147`). A user-space “before” sample is impossible; a pre-snapshot SSDT or a matched C control boot is required. The current plan has neither.

**M5 — No PCH `EN7` reader.** `REGISTERS.md:62-67`; `ROLLBACK.md:37-42` uses `EN7` for classification, but macOS exposes only `ACPI Statistics` (`GpeCount/SciCount/GpeLastDispatched`), not `GPE0_EN`. Without `EN7`, a 5.499 s pause cannot be classified as gating vs source stop.

**M6 — E16 STS is not recorded.** `E4ST` is declared at `src/acpi/SSDT-G83HR-E4INI.dsl:121` but never read. The candidate preserves `GEN.bit16` in the nominal path, but does not record `GPI_GPE_STS.bit16` before/after. A concurrent E16 edge can occur without being attributed; H4 can hide a bit16 change.

**M7 — No resume check.** `_INI` does not rerun; `E4RS` is stale after wake (`agents/E-TEST-AND-RECOVERY.md:249`). If firmware rewrites `GEN`, the mask is lost. Under C there may be no storm, so a one-boot “success” can be false. Post-wake `GEN4/16`, `STS4/16`, `EN7`, `GpeCount` are required before any durability claim.

**M8 — Stale docs/claims.** `tests/README.md:7,19,31` (39 checks, two writes, restore); `CHANGELOG.md:19` (39); `agents/D-MACOS-IMPLEMENTATION.md:28,30` (39/19-case); `README.zh-CN.md:124` (4 remarks vs 6); `docs/architecture/OVERVIEW.md:50-51` (“proves SSDT loads/guards/readback” without a reader); `docs/architecture/LAYER1.md:22` and `README.md:120` (full-dword universal, but `0x09`/`0x0B` paths return earlier).

**M9 — `ACPI/Add` order is unproven.** Adding the SSDT at the end may place `E4MK._INI` after other `_INI`s; under C this does not matter, but a future Layer 2 test cannot assume “mask before 0x6F enable”. Do not generalize Layer 1 ordering evidence.

**M10 — Namespace check is not the loaded table set.** `build/namespace-check.json` covers 14 `.dsl`; AML-only OEM SSDTs and `Scope/Alias` forms are not covered (`agents/E-TEST-AND-RECOVERY.md:67`). The risk is low for `E4MK/E4G0/E4RS`, but the claim should be “scanned set”, not “runtime namespace”.

**M11 — `ocvalidate` is necessary, not sufficient.** It passes the C/SD/phone configs and a `/tmp` candidate config, but does not validate AML semantics, file presence, kext compatibility, namespace, or boot. It also only supports OpenCore 1.0.8; a mismatched version invalidates the result.

**M12 — Guard completeness: `GPIO_CFG`/`PAD_OWN`/`PADCFGLOCK` wording.** `MISCCFG` alone is not sufficient; Intel also requires `GPIO_CFG` (PMC `0x1920`) to select the same group (`research/compatibility/F3-intel-pinmap.md:416-430`); the candidate reads only `MISCCFG`. `PAD_OWN` (`0x6A0040`) is not checked; `HOSTSW_OWN` alone cannot exclude CSME/ISH (`F3-intel-pinmap.md:257,572`). `PADCFGLOCK` is described as a GEN lock at `src/acpi/SSDT-G83HR-E4INI.dsl:31,165`, but the research says it locks `PADCFG0/1`, not necessarily GEN (`research/phase3/I3-experiment-value.md:277`; `F3-intel-pinmap.md:290,525`). The refusals are conservative, but the docs overclaim; add exact `GPIO_CFG`/`PAD_OWN` reads or mark the tier-2 premise UNKNOWN.

### Low

- `0x01` is dead code (`src/acpi/SSDT-G83HR-E4INI.dsl:25`; all bad args return `0x02`).
- `scripts/check_candidate.py:52` “full-dword readback” is a text match, not an AST proof; it does not catch H4.
- `check_namespace.py` scans `.dsl` only.
- `README.md:105` “upstream-proven” is HS/Linux evidence, not HR/macOS.

## 3. The nine checks

### 3.1 Recovery medium
The phone is attached (`disk7`), so gate 1 is met, but it is **pre-C** and a **superfloppy**. Making it C-equivalent is safe only if staged: keep the SD pre-C until the phone C boots; keep an off-phone copy of the phone’s `EFI-ORIGINAL` and the SD `Backups/`; never format; never write both media at once; verify the phone’s volume label and disk identifier before any write. What can destroy the “only rescue”: formatting; overwriting the SD/phone EFI before a boot test; phone disconnect/power loss mid-write; a wrong `dd` to `disk0`/`disk2`/`disk7`; a FAT32 corruption that also takes `EFI-ORIGINAL`/`Backups`; using `fsck`/`repair` as a first step. **A boot test of the exact C medium is mandatory before the internal ESP.** Hash verification is not a boot test; the SD is MBR and the phone is a superfloppy, so firmware recognition is the first unknown.

### 3.2 Internal ESP backup
“We have a C OC backup” is **not enough** as a full backup. It is a known-good C `OC` tree, not the current `disk0s1`: no `EFI/BOOT/BOOTx64.efi`, no proof the internal config is `469ccc87…`, no block-level image, no NVRAM/boot-order, no restore drill. It is enough for a **targeted C rollback** (remove one AML + restore `config.plist`) only if an external C boots and the rest of the internal ESP is intact. Failure mode: candidate boot fails → external C must boot to mount/repair; if it does not, the C backup cannot be applied; if the ESP is corrupted, file copy may not fix it. **Full backup or a proven targeted rollback + external C is a hard gate.**

### 3.3 Candidate safety (H report H1/H2 re-check)
The H report’s H1/H2 are fixed: `build/disasm.dsl` has exactly one `E4ER = Local1`; no `E4ER = Local0`/`One`; the static check strips comments and checks one write. **No SSDT path writes bit4=1, PCH `GPE0_EN`, or masks E16.** The only write is `old & 0xFFFFFFEF` at `GPI_GPE_EN`. But: this report’s H4 (`0x09` hides other-bit changes), M3 (`MISCCFG` not exact), M6 (`STS16` not recorded), and `0x0B` returns before the full-dword check; `0x08` returns before any write. `E4RS` is unreadable. `0x00` only proves the code reached a matching readback; it does not prove bit16 was 1 before, that the write caused the change, or that the state persists (B report F9). `0x09`/`0x0A` are **in-window** outcomes, not later firmware rewrites; a later rewrite leaves `E4RS=0x00` and is invisible without a post-boot read. So `0x09` = “write did not take (or was immediately reverted)”; `0x0A` = “other bit changed in the window”; neither detects a post-`_INI` rewrite.

### 3.4 False positives
C gates 0x6F. The team must not claim causal success from “no storm”. Missing controls: `E4RS` reader; PCH `EN7`; post-boot `GEN.bit4/16`; `STS16`; same-boot pre-snapshot; matched C control boot (candidate disabled); no-op SSDT control (read-only `E4G0` returning `0x08`); pause detector with `EN7`; `GpeLastDispatched`/SCI baseline; boot ID/config/AML hash; NVRAM/boot-order. Without them, a clean boot proves only “no panic”; `E4RS=0x00` (if readable) proves only “in-window RMW passed”; neither proves efficacy. `GpeLastDispatched=110` (0x6E) today is the C baseline, not evidence.

### 3.5 E16
The RMW cannot set bit16 by construction (AND with `~0x10`); it writes the same bit16 value in a 32-bit dword. It does not mask E16. But a torn/SMM write or a post-`_INI` firmware rewrite can change it; H4 can report `0x09` and hide it. A post-wake rewrite that sets bit16 would arm E16. **Stop condition:** any `0x0A`; any `0x09` with unknown bit16; post-boot/post-wake `GEN.bit16 != 1` or `STS16=1` with `GEN16=1`; any storm/SCI. Cold boot to C; no retry; no E16 mask; no PCH EN write.

### 3.6 Sleep/resume
`_INI` runs once; resume does not rerun it; `E4RS` stays the boot value. If firmware rewrites `GEN` after wake, the mask is lost; under C there may be no storm, so a “success” claim is false. **A post-wake check is mandatory before declaring durable success:** `GEN4/16`, `STS4/16`, `EN7`, `GpeCount`, `GpeLastDispatched`, `pmset -g log`. If `GEN4=1`, mask lost; if `GEN16` changed or `STS16=1`, E16 risk; stop. No reader → mark UNKNOWN; do not proceed to Layer 2.

### 3.7 Deployment diff
Minimal diff: add `EFI/OC/ACPI/SSDT-G83HR-E4INI.aml` (`423a1dba…`, 768 B) and one `ACPI/Add` entry (`Comment`, `Enabled=true`, `Path=SSDT-G83HR-E4INI.aml`); nothing else. Do not touch `#16–#21`, `boot-args`, `SecureBootModel`, `csr-active-config`, `Kernel/Add`, or `Booter/Quirks`. `ocvalidate` 1.0.8 and `plutil -lint` pass on a `/tmp` copy. Secure Boot is `Disabled`, SIP `0x03080000`; this diff does not change either. Existing C patches do not conflict (`#21` `_L6F`→`XL6F`, candidate has no `_L6F`; `#20` `GGPE`, candidate has no `GGPE`; `#16–#19` `_PRW`, candidate has no `_PRW`). `ocvalidate` cannot validate the AML, file presence, namespace, or boot; keep a `config.plist.c-baseline` (`469ccc87…`) off-ESP. The config hash changes by design; do not assert `469ccc87` after deployment. Rollback: boot external C → mount internal ESP → remove the AML → restore the hash-verified C config → `plutil`/`ocvalidate`/hash → unmount → reboot. If the internal ESP is unbootable, “remove SSDT + reboot” is impossible; this is why H1/H2 block.

### 3.8 Operational
Reboot only with user approval. The agent cannot sudo; the user must run the mount/backup/restore commands. Exact user card:
1. Save work; attach phone (`<PHONE_UEFI>`) and SD (`OPENCORE`); confirm `disk7`/`disk2` by label and size; never format.
2. Off-medium backup: `mkdir -p <HOME>/Documents/phase8-backup-$(date +%Y%m%d-%H%M)`; `cp -R /Volumes/<PHONE_UEFI>/EFI ...`; `cp -R <SD_VOLUME>/EFI ...`; `cp -R <SD_VOLUME>/gpe-diag ...`; `shasum -a 256 -r ... > SHA256SUMS`; verify.
3. `sudo diskutil mount readOnly disk0s1`; `shasum -a 256 -r <ESP>/EFI > internal-EFI.sha256`; `plutil -lint`; `shasum -a 256` must be `469ccc87…`; if not, stop.
4. Full copy: `sudo diskutil mount disk0s1`; `sudo cp -R <ESP>/EFI <off-ESP-backup>`; hash; `sudo diskutil unmount`.
5. Phone C: stage `config.plist` `469ccc87…`, `WhateverXe` `7616eb…`, three disabled AMLs; `plutil`/`ocvalidate`; copy; `sync`; unmount; remount; hash every file.
6. Boot test phone C: reboot (approval); firmware boot menu (F12/ESC; confirm the Dynabook key); select the **phone UEFI entry**, not the internal OpenCore picker’s macOS volume; boot macOS; verify phone config hash and internal ESP unchanged; reboot internal C.
7. Only after that: candidate on the phone test ESP; boot; read `E4RS` if available; if panic, boot internal C and remove.
8. Internal ESP only after full backup + boot-tested external C + `E4RS` reader + NVRAM snapshot + user approval.

If panic/no-boot: hold power 10 s; wait 5 s; attach phone/SD; power on; firmware boot menu; select phone `<PHONE_UEFI>` (or SD `OPENCORE`) EFI; if it boots, mount internal ESP, remove `SSDT-G83HR-E4INI.aml`, restore C `config.plist`, `plutil`/`ocvalidate`/hash, unmount, reboot. If phone C fails, try SD pre-C; if neither, use another PC/USB-NVMe adapter. Do not reset NVRAM; do not retry the candidate; do not enable Layer 2; do not remove `#21`.

### 3.9 Claims that overstate Phase 8
| Claim | Path | Why |
|---|---|---|
| `0x0A` “bit16 changed and was restored” | `docs/recovery/ROLLBACK.md:40` | False; no restore write. |
| `0x09` “no change” | `docs/recovery/ROLLBACK.md:39` | False if other bits changed (H4). |
| 39 checks / two writes / restore | `tests/README.md:7,19,31` | Current 41/41, one write, no restore. |
| 39 checks / 19 cases | `CHANGELOG.md:19`; `agents/D-MACOS-IMPLEMENTATION.md:28,30` | Current 41/23. |
| SD “(bootable)” | `docs/recovery/RECOVERY-MEDIA-GAP.md:10` | No boot test; MBR/type. |
| “proves SSDT loads, guards pass, readback sane” | `docs/architecture/OVERVIEW.md:50-51` | Without `E4RS`, a clean boot does not prove this. |
| `0x00` “success” | `README.md:121` | In-window only; not durable/efficacy. |
| “no path writes bit4=1; rollback remove SSDT + reboot” | `README.md:123`; `docs/architecture/LAYER1.md:57`; `src/acpi/README.md:29` | Code-level true; it does not prove bit4 was cleared or prevent firmware re-set; operational rollback false if internal unbootable. |
| Full-dword readback universal | `docs/architecture/LAYER1.md:22`; `README.md:120` | `0x09`/`0x0B` return before full compare. |
| `EN7=0` success row | `docs/recovery/ROLLBACK.md:37` | Not observable; no reader. |
| `EN7=1` “Layer 2 efficacy” | `docs/recovery/ROLLBACK.md:38` | Layer 1 candidate does not enable 0x6F; ambiguous. |
| Phone not attached | `_internal/PHASE8-BRIEF.md:19-20` | Current `disk7` `<PHONE_UEFI>` mounted. |
| 4 remarks | `README.zh-CN.md:124` | iasl emits 6. |

## 4. GO/NO-GO detail

- **(a) Internal ESP: NO-GO.** Required before re-review: full user-run ESP backup (or proven targeted rollback), boot-tested external C, `E4RS` reader, NVRAM/boot-order snapshot, restore drill, user approval.
- **(b) Layer 1: NO-GO.** The candidate itself is code-safe on the nominal path, but the test cannot observe `E4RS`; gate 7 is unmet. Do not load it on the internal ESP. A phone-only blind bootability probe is **not** Layer 1 verification; it may be considered only as a separate, no-success-claim experiment after H1/H2 are closed, and it still must not touch the internal ESP.
- **(c) Success after one boot: NO-GO.** Minimum evidence for a *Layer 1 execution* claim: `E4RS=0x00` read back, post-boot `GEN.bit4=0`/`bit16=1`, full-dword unchanged, `EN7=0`, no `0x6F`, no panic, matched C control, no-op control. Even that does **not** prove efficacy (C gates 0x6F) or durability (resume). Layer 2 is required for efficacy.

## 5. What this report does not prove

No AML execution, no `GEN` write, no `_INI` reachability, no `E4RS` read, no boot test, no resume test, no E16 characterisation, no firmware/SMM semantics, no board net. `ocvalidate`/`plutil` are config checks only.

## 6. Evidence commands (read-only; no writes to ESP)

```bash
diskutil list; diskutil info disk7; diskutil info disk2s1; diskutil info disk0s1
shasum -a 256 /Volumes/<PHONE_UEFI>/EFI/OC/config.plist \
  <SD_VOLUME>/EFI/OC/config.plist \
  <HOME>/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC/config.plist
diff -rq <HOME>/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC \
  /Volumes/<PHONE_UEFI>/EFI/OC
<HOME>/Documents/Hackintosh-Diagnostics/Tools/OC108/Utilities/ocvalidate/ocvalidate \
  <HOME>/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC/config.plist
shasum -a 256 build/SSDT-G83HR-E4INI.aml src/acpi/SSDT-G83HR-E4INI.dsl
```

Observed: phone `81770ca8…` pre-C, `EFI-ORIGINAL` identical; SD root `92ce1a52…` pre-C; OC-only C backup `469ccc87…` has no `BOOT`; full C tree `phase8-recovery-EFI` has `BOOT` `d0163dfb…` and is byte-identical to the C `OC`; candidate `423a1dba…`; `ocvalidate` passes C/SD/phone/C-tree; `disk0s1` unmounted.

## 7. Report metadata

- Path: `agents/D-PHASE8-REDTEAM.md`
- SHA256: reported in the agent response after write (a file cannot contain its own hash).
- Scope: Phase 8 Layer 1 only; Layer 2/3 remain NO-GO.
