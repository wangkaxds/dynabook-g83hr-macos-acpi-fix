# B — Phase 8 candidate / register final audit

**Status:** read-only static audit. No AML execution, no hardware access, no SSDT/kext/EFI change.
**Verdict:** **NO-GO** for loading the SSDT as Layer 1. The one-write path is implemented as
designed and no code-level write bypass was found, but the recovery, readback, backup and
authorization gates are unmet, and four documentation/guard-completeness defects must be fixed
before any deployment. See §8.

## 1. Inputs and integrity

| File | SHA-256 | Notes |
|---|---|---|
| `src/acpi/SSDT-G83HR-E4INI.dsl` | `dc9ed211…a31fb3` | 8191 B, 241 lines |
| `build/SSDT-G83HR-E4INI.aml` | `423a1dba8d89a3583f4700155b34538a46751e8111bc41ad662f88ba03486a4e` | 768 B, checksum `0xD4` |
| `build/disasm.dsl` | `88f75b8a…c3931` | iasl 20260930 |
| `build/static-check.json` | `4f35ffd7…393002` | 41/41 PASS |
| `build/logic-sim.json` | `e47af3b6…b4bcc` | 23/23 PASS |
| `build/namespace-check.json` | `c8ab9cc5…e91a` | 14 `.dsl`, 0 candidate-name conflicts |

AML header: Signature `SSDT`, Length `0x300` (768), Revision `0x02`, OEM ID `G83HR`,
OEM Table ID `E4INI`, OEM Revision `1`, Compiler `INTL 0x20260930`.

Re-run on a clean copy (`iasl 20260930`): **0 errors, 0 warnings, 6 remarks** (all Remark 2173,
method-local named objects at DSL 88/94/100/106/112/118); static **41/41**; logic **23/23**;
namespace **0** conflicts. The recompiled AML, disassembly and all three JSON files are
byte-identical to the committed build, so the audited AML is the one the source produces.

Opcode-level confirmation (independent of the rendered disassembly): the AML contains exactly
one store into `E4ER` at offset `0x270`: `70 61 45 34 45 52` = `Store (Local1, E4ER)`. Reads are
at `0x242` (`Store (E4ER, Local0)`) and `0x276` (`Store (E4ER, Local2)`). `E4RS` is written only
at `0x2E6` (`Store (\_SB.E4G0(0x000E0004), \_SB.E4RS)`). No other Store in the table targets
`E4ER` or an alias of it.

## 2. Guard order and fail-closed behaviour

Actual execution order in `E4G0` (DSL lines in parentheses), which matches the order requested:

| # | Code | Guard | # | Code | Guard |
|---:|---:|---|---:|---:|---|
| 1 | `0x0F` | `_OSI("Darwin")` false (62–65) | 11 | `0x07` | `PADCFGLOCK.bit4 == 1` (166–169) |
| 2 | `0x02` | `Arg0 != 0x000E0004` (68–71) | 12 | `0x12` | `HOSTSW_OWN` 0/`0xFFFFFFFF` (172–175) |
| 3 | `0x03` | `LPCB` 0/`0xFFFFFFFF` (74–77) | 13 | `0x0C` | `HOSTSW_OWN.bit4 != 0` (178–181) |
| 4 | `0x04` | `LPCB != 0xFD000000` (78–81) | 14 | `0x0B` | `GEN` read 0/`0xFFFFFFFF` (183–187) |
| 5 | `0x0D` | `PCHS != PCHL` (82–85) | 15 | `0x08` | `GEN.bit4` already 0 (188–191) |
| 6 | `0x05` | `PADBAR & 0xFFFF != 0x700` (127–130) | 16 | — | write (197–198) |
| 7 | `0x10` | `MISCCFG` 0/`0xFFFFFFFF` (133–136) | 17 | `0x0B` | readback 0/`0xFFFFFFFF` (199–204) |
| 8 | `0x0E` | `MISCCFG` DW0/1/2 == `0xC` (142–147) | 18 | `0x09` | readback bit4 still 1 (205–208) |
| 9 | `0x06` | `PADCFG0 & 0x06BE3F00 != 0x00080100` (154–157) | 19 | `0x0A` | full-dword mismatch (209–213) |
| 10 | `0x11` | `PADCFGLOCK` 0/`0xFFFFFFFF` (160–163) | 20 | `0x00` | success (215) |

**No ordering error and no fail-open path found.** Every guard is an `If` with an immediate
`Return`; there is no `Else`, `Break`, `Continue`, `Goto`, `Switch`, `Notify` or store before the
single write. The 0/all-ones checks precede the bit tests, and each bit test is an independent
`Return`. If any read faults (e.g. `PNVA` at `0x59B26B18` unmapped, or the GPIO MMIO unmapped),
the method aborts before the write; that is fail-closed, not fail-open.

**F1 (documentation order, medium).** `docs/architecture/LAYER1.md:25–45` is titled “ordered,
fail-closed” but lists the codes in a different order: it puts `0x0F` near the end (actually
first), `0x0D` last (actually fifth), `0x05` before `0x0D`, and `0x0C` after `0x0A`. The code is
correct; the table is not. This matters when diagnosing which code wins on a multi-fault boot.

**F3 (PADCFGLOCK rationale, medium).** DSL header line 31 and line 165 say a set
`PADCFGLOCK.bit4` makes `GPI_GPE_EN` read-only. The repository’s own research does not establish
that; it says `PADCFGLOCK` covers `PADCFG0/1`, and “PADCFGLOCK bit4=1 → PADCFG locked; not
necessarily GEN” (`research/phase3/I3-experiment-value.md:277`; also
`research/compatibility/F3-intel-pinmap.md:290,525`). The `0x07` refusal is conservative and safe,
but it is not proof that GEN is unlocked; `0x09` is the only write-result test. Do not document
`0x07` as “GEN is read-only”.

**F4 (MISCCFG is necessary, not sufficient, medium).** Intel requires both `GPIO_CFG.DWx`
(PMC `BAR+0x1920`) and `MISCCFG.DWx` (GPIO community `0x10`) to select the same group; a mismatch
makes the routing unreliable (`research/compatibility/F3-intel-pinmap.md:416–430`). The candidate
reads only `MISCCFG`. If `GPIO_CFG` contained `0xC` while `MISCCFG` did not, `0x0E` would not fire
and the write could target a pad that is not the 0x6F tier-2 gate. On this machine neither register
has been read at runtime, so the tier-2 premise is still L2, not L1. `0x0E` is a useful
conservative check, not proof of “not direct”.

**F5 (PAD_OWN not checked, low/medium).** `HOSTSW_OWN.bit4 == 0` proves ACPI mode
(`F3-intel-pinmap.md:257,572`), but the code does not check `PAD_OWN` (`0x6A0040`). On this machine
`PAD_OWN=0` (host) from the E3b snapshot, so the guard would pass today; on another unit with
`PAD_OWN` = CSME/ISH the guard could still pass while the pad is not host-owned. This is a
completeness gap for a general candidate, not a defect on this exact unit.

## 3. Write path

- Exactly one write: `Store (Local1, E4ER)` — DSL 198, disasm 148, AML `0x270`.
  No `Store (Local0, E4ER)`, no `Store (One, E4ER)`, no `CopyObject`/`Increment`/`Index` write.
- `Local0 = E4ER` (32-bit field read); `Local1 = Local0 & 0xFFFFFFEF`; `Store (Local1, E4ER)`.
  The written value has bit4 = 0 and every other bit copied from the pre-read.
- `Field (E4GR, DWordAcc, NoLock, Preserve)` at `LPCB + 0x006A014C`, length `0x24`;
  `Offset (0x20)` → `E4ER` at `0x6A016C`, 32-bit aligned. One aligned 32-bit access; no partial
  field merge. `Preserve` does not create a bit4=1 path here because the field covers the whole
  dword.
- Readback is the full dword: `Local2 = E4ER`; `0x09` if bit4 is still 1; `0x0A` if
  `Local2 != (Local0 & 0xFFFFFFEF)`. `0x0A` performs no second write and no restore.
- `E4ST` (STS, offset 0) is declared but never read; no write to STS, so no W1C side effect.
- **Race/lost-update:** the read-compute-write is not atomic against firmware/SMM/OS writers.
  If a non-target bit changes between the `Local0` read and the `Store`, the store writes the old
  value back; the full-dword readback then compares against the same stale `Local0` and can return
  `0x00`, hiding the fact that the RMW reverted a concurrent change. Conversely, the RMW can
  re-assert bit16=1 from a stale read. This is a real limitation, not solved by `Serialized`
  (AML serialization does not lock MMIO).

**Verdict on the write path:** PASS as a code property (one write, 32-bit RMW, bit4 clear,
bit16/others masked, full-dword readback, no restore). It is not execution evidence.

## 4. ACPI semantics and interpreter risk

- **Externals resolve correctly.** In the OEM DSDT, `PCHL` is a root `Name (PCHL, 0x02)` at
  `DSDT.dsl:9461`; `PCHS` is a 16-bit field of root `PNVA` at `:9467`; `LPCB` is a 32-bit field
  of the same root `PNVA` at `:9520`. All three are at root scope (4-space indent, immediately
  after the `Scope (\_SB)` closes), so `External (\LPCB, FieldUnitObj)`,
  `External (\PCHS, FieldUnitObj)` and `External (\PCHL, IntObj)` are type- and path-correct.
- **`_OSI("Darwin")` is present twice**: `_INI` (DSL 234–237) and `E4G0` (62–65). Non-Darwin
  therefore creates the namespace objects but performs no write; `_INI` leaves `E4RS=0xFFFF`.
- **Serialization**: both `E4G0` and `_INI` are `Serialized`. `_INI` calls `E4G0` once; no
  recursion, no shared method mutex. This prevents concurrent AML calls only, not firmware.
- **32-bit store to a `DWordAcc` field**: aligned full-dword field, so the store is a single
  32-bit access. iasl emits `Store(Local1, E4ER)`; no byte/word split.
- **Method-local named `OperationRegion`/`Field`**: six regions are created inside `E4G0`.
  iasl Remark 2173 warns this is inefficient but legal. The OEM DSDT uses the same pattern in
  `GPC0`/`SPC0` (`DSDT.dsl:10466–10497`, `OperationRegion (PDW0, ...)` + `Field` inside a
  Serialized method), and those methods are called repeatedly, so the pattern is proven on this
  firmware. ACPICA deletes method-local nodes at method exit; if an interpreter does not, a second
  call could fail with `AE_ALREADY_EXISTS`. `_INI` calls once, so the risk is low and fail-closed.
- **Interpreter risks (all `[UNKNOWN]` on macOS):** (i) whether AppleACPIPlatform executes
  `_INI` for a device with `_HID "GABF001"`, no `_ADR`, `_STA=0x0F`; (ii) whether `_INI` runs
  before ACPICA enables GPE 0x6F; (iii) whether `_OSI("Darwin")` is true in this context;
  (iv) whether the `Lock` attribute on `PNVA` (`PCHS` read) is usable during early `_INI`;
  (v) whether the `SystemMemory` access at `0xFD6A....` is permitted before the OS claims the
  GPIO PCI device. Each guard read failure aborts before the write; a fault during the
  write/readback may abort without setting a code. The codes cover returned values, not an
  interpreter-level abort.
- **`_INI` order vs. GPE enable:** the candidate’s premise is “mask before 0x6F is enabled”.
  Under baseline C, `_L6F` is absent and 0x6F is gated (`EN7=0`), so Layer 1 cannot prove
  efficacy; it can only prove load + `_INI` + one RMW state. Do not describe Layer 1 as a fix.

## 5. Findings

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| F1 | medium | LAYER1 guard table is not in execution order despite “ordered” | `docs/architecture/LAYER1.md:25–45` vs DSL |
| F2 | **high (doc safety)** | `ROLLBACK.md` says `0x0A` means “bit16 changed and was restored”; the AML does **not** restore it | `docs/recovery/ROLLBACK.md:40` vs DSL 209–213 |
| F3 | medium | `PADCFGLOCK` is described as a GEN lock; it only provably locks PADCFG | DSL 31,165; research `I3:277`, `F3:290,525` |
| F4 | medium | MISCCFG guard omits the required `GPIO_CFG` (PMC `0x1920`) cross-check; tier-2 premise still unproven | `F3-intel-pinmap.md:416–430` |
| F5 | low/medium | `PAD_OWN` (`0x6A0040`) not checked; `HOSTSW` alone cannot exclude CSME/ISH | `F3-intel-pinmap.md:257,572` |
| F6 | low (process) | `build.sh` uses `iasl -ve`, which “reports only errors (ignores warnings/remarks)”; a future warning would not fail the build | `scripts/build.sh:21`; `iasl -h` |
| F7 | low (doc drift) | `agents/D-MACOS-IMPLEMENTATION.md:18–20` still says 39 checks / 19 cases / DSL `3be4f87c…`; current is 41 / 23 / `dc9ed211…` | file vs build |
| F8 | low (checker) | `check_candidate.py` is largely source-text based; it does not verify guard order or full-dword readback in the AML. The disassembly check does enforce one `E4ER = Local1` write, and this audit independently confirmed the opcode. | `scripts/check_candidate.py:62–66,94–99` |
| F9 | **high (evidence)** | `0x00` proves that this code path reached a matching readback; it does not prove bit16 was 1 before, that the write caused the change, or that the state persists. | §6 |

No code-level blocker was found in the guard chain or the single write. F2/F9 are the dangerous
ones if an operator reads the docs as a guarantee.

## 6. Corrected wording (must appear)

These four statements are the correct claims and supersede the stronger wording in
`docs/architecture/LAYER1.md:57`, `README.md:123`, `README.zh-CN.md:116`,
`src/acpi/README.md:29` and `docs/recovery/ROLLBACK.md:40`:

1. **“No path writes bit4=1” does not prove bit4 was cleared.** It is a property of the AML’s
   store value, not evidence that the store was accepted, applied to the intended address, or
   not trapped. A readback/execution result is required.
2. **Firmware may re-set the bit.** The one-shot `_INI` write is not persistent; firmware, SMM
   or the OS may rewrite `GPI_GPE_EN` at boot, on resume, or later. A `bit4=0` observation is
   point-in-time only.
3. **Whole-dword readback detects changes but cannot prove non-target bits were never affected.**
   It compares one post-write sample with the pre-read value; it cannot exclude a transient
   change, a change that was reverted before the read, or a concurrent change the RMW itself
   overwrote. It also cannot prove bit16 was 1 before the write.
4. **Only execution evidence counts.** Compilation, disassembly, static checks and the Python
   logic model prove syntax/masks/ordering, not that macOS loads the table, runs `_INI`, accepts
   the store, preserves bit16, or keeps the state across sleep.

## 7. What must be observed on the real machine

| Question | Required observation | Today |
|---|---|---|
| SSDT loaded | OpenCore debug log entry/table list + hash, or `ioreg` ACPI-plane/table evidence | **Not enabled / not proven.** OC debug requires an ESP/config change (forbidden now). Absence of an ACPI error is not proof. |
| `_INI` ran | `E4RS != 0xFFFF` (or an `_INI` side-effect marker) | **Unobservable today.** The candidate exposes only a namespace integer; no known stock macOS reader. |
| `E4RS` code | Read `E4RS` itself or a proxy (`_UID` of a second marker device, per `agents/E-TEST-AND-RECOVERY.md:120–123`) | **Unobservable today.** No proxy in this table; adding one is an unaudited change. `0xFFFF` is ambiguous (not loaded / not run / non-Darwin / no reader). |
| `GEN.bit4` actually 0 | Physical read of `0xFD6A016C` bit4, independent of the AML | **Unobservable today.** No user-space physical-memory access; `E4RS=0x00` is an AML readback, not independent. |
| bit16 / other bits unchanged | Pre- and post-write physical reads of the full dword, or a same-boot pre-snapshot SSDT | **Unobservable today.** `E4RS=0x00` is one post-write sample; it cannot prove “never affected”; if bit16 was 0 at baseline, `0x00` still passes. |
| Firmware rewrite after boot / sleep | Repeated physical reads after boot and after S0ix/S3; `_INI` does not re-run on resume, so `E4RS` is stale | **Unobservable today.** No read path; sleep test is itself a risk. |
| PCH `EN7` (0x187D bit7) | I/O-port read or an equivalent authorized path | **Unobservable today.** Needed to know whether 0x6F is gated; otherwise “no storm” is confounded by C. |
| 0x6F storm / `gpe6F` rate | Same-boot counters with a pre-snapshot and a control boot | **Confounded.** C gates 0x6F; the 5.499 s pause can create false positives. |

**Explicitly unobservable with current tooling:** SSDT load without debug, `_INI` execution,
`E4RS` value, `GEN.bit4`, bit16/non-target bits, post-resume state, `PADCFG0/STS/HOSTSW_OWN`,
and PCH `EN7`. Any claim of success without one of these is not execution evidence.

## 8. GO/NO-GO

**NO-GO.** Do not add the AML to any ESP, do not load it with `acpi_configfs`/a kext/OpenCore,
and do not reboot to “see if it works”.

The candidate’s code is suitable for a **future authorized test**, subject to the fixes above.
The exact remaining blockers are:

1. **Recovery medium (gates 1–4).** `<PHONE_UEFI>` (~34.4 GB UMS) is not attached; `disk2` is the
   SDXC diagnostic card, FAT32 `OPENCORE`, pre-C `92ce1a52…`, not C-equivalent. No independent
   boot verification, no rollback drill. The SD’s original content must not be the only rescue
   config.
2. **Internal ESP backup (gate 5).** `disk0s1` is not mounted; `diskutil mount readOnly` fails
   and full backup is blocked by the admin password. Without a hash-verified full EFI backup and
   a tested restore, there is no rollback.
3. **`E4RS` readback (gate 7).** No known stock macOS reader; the candidate has no marker/proxy.
   Without it, `0x00` (success), `0x08` (already masked), `0x09` (write ignored), `0x0A`
   (non-target bit changed), `0x0B` (invalid read), `0x0F` (non-Darwin), `0x10–0x12`
   (unreadable guard) and `0xFFFF` (`_INI` not run) are indistinguishable.
4. **Independent `GEN`/bit16 observation.** No physical MMIO read path. `E4RS` alone cannot prove
   the write took, that bit16 was preserved, or that the mask survives boot/resume.
5. **Authorization (gate 8).** No separate written authorization for loading an SSDT, no approval
   of the exact ESP/config diff, and no approval of the reboot. The Phase 8 brief authorizes
   preparation and checks, not an unconditional load.
6. **Config validation (gate 6).** `ocvalidate` has not been run against the exact modified
   `config.plist`, because no diff exists yet. It must be run on the final config, not on the
   current C baseline alone.
7. **Documentation corrections.** F1, F2, F3 and the §6 wording must be fixed first; otherwise an
   operator may misread `0x0A` as “bit16 was restored” or “no path writes bit4=1” as proof.

Even after 1–7, Layer 1 under baseline C cannot prove efficacy: C already gates 0x6F. It can at
most prove “loaded + `_INI` ran + one RMW state” **if** `E4RS` and an independent `GEN` read
exist. A future GO should require a C-equivalent bootable medium (two media), a full internal EFI
backup, a same-boot pre-snapshot or control boot, an agreed `E4RS`/`GEN` readback, `ocvalidate`,
a written stop condition, and explicit user approval of the exact diff and reboot.

## 9. Re-run and limits

- Re-ran `scripts/build.sh` on a clean copy with `iasl 20260930`; it wrote only that copy’s
  `build/`. Results: 41/41 static, 23/23 logic, 14 `.dsl` / 0 namespace conflicts, identical AML
  and artifact hashes. The original `build/` and all docs were not modified.
- `iasl -ve` suppresses warnings/remarks by design; a separate verbose compile reports
  0 errors / 0 warnings / 6 Remark 2173. The 6 remarks are the method-local named objects, not
  correctness failures.
- This audit did not execute AML, did not load the SSDT, did not read or write hardware, did not
  mount/alter any ESP, and did not reboot. All macOS `_INI`/`_OSI`/MMIO statements above are
  `[UNKNOWN]` or `[INFERENCE]` unless they cite a static artifact.
