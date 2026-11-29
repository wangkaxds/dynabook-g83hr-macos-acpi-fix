# H — Independent red team (Phase 7)

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> **Phase 8 update (2026-11-28):** the candidate was executed on the
> maintainer's unit (Layer 1: `E4RS=0x00`; Layer 2a: no 0x6F storm). The
> "NOT DEPLOYED" verdict below is the historical Phase 7 snapshot, not the
> current test-unit state. See `evidence/phase8/`.

> **Post-audit fix:** H1/H2 and the M1–M4 fail-open issues were fixed after this
> review. The `0x0A` restore write was removed (no retry; bit4 may be 0 or 1
> depending on the readback); the checker now
> enforces exactly one `E4ER = Local1`; MISCCFG/PADCFGLOCK/HOSTSW/readback
> `0`/`0xFFFFFFFF` are rejected (`0x10`/`0x11`/`0x12`/`0x0B`). Current:
> 768 B, 41/41, 23/23. See `PUBLICATION-MANIFEST.md`.

> **Read-only audit.** No register/MMIO/PCI/EC write, no AML load/execute, no SSDT/kext
> install, no EFI/config/NVRAM/BIOS/EC change, no reboot/Linux/sleep test.
> E and G are **PENDING**: both exist but were written against the older 681 B/16-case candidate.
>
> **Snapshot:** `src/acpi/SSDT-G83HR-E4INI.dsl` `60052ab7…`; `build/SSDT-G83HR-E4INI.aml`
> `699f268d…` (674 B); `build/static-check.json` `0dac9619…`; `build/logic-sim.json`
> `89ba6fa4…`; `build/namespace-check.json` `c8ab9cc5…`.

## 0. Verdict

- The candidate is correctly labelled **EXPERIMENTAL — NOT DEPLOYED**, and the recovery gap is
  prominent. But **one safety invariant is false**: there is a path that writes
  `GPI_GPE_EN.bit4=1`, and the static check that claims to exclude it reports PASS.
- Current build: **674 B, iasl 0/0/6, 39/39 static, 19/19 logic, 0 conflicts within 14 `.dsl`
  files**. The brief's 16/16 is stale; the model now has 19 cases.
- **Publish as EXPERIMENTAL: NO-GO as-is** (fix H1/H2 + manifest hash). **Install: NO-GO. Layer 2: NO-GO.**

## 1. Candidate ASL/disasm correctness and safety

### H1. `0x0A` failure path writes bit4=1 and re-arms E4

`src/acpi/SSDT-G83HR-E4INI.dsl:177-181`:

```asl
If (LNotEqual (Local2, And (Local0, 0xFFFFFFEF)))
{
    /* Any change outside bit4 (including bit16): restore. */
    Store (Local0, E4ER)      // line 180: Local0 passed bit4==1 at line 160
    Return (0x0A)
}
```

This writes bit4=1 (and the original bit16) after an unexpected readback. The project's own
model proves it: `build/logic-sim.json` cases `bit16_glitch_restore`, `other_bit_glitch_restore`,
`readback_zero_restore` each have `"writes": ["0x10000","0x10010"]`;
`tests/simulate_guard.py:109-111` expects that. `build/disasm.dsl` has the second `E4ER = Local0`.

Why H: it contradicts `README.md:123`, `README.zh-CN.md:116`,
`docs/architecture/LAYER1.md:53`, `docs/architecture/OVERVIEW.md:83`, `UPSTREAM.md:56`, and
`src/acpi/README.md:29` (“no path writes bit4=1” / “no automatic restore/enable path”);
`docs/recovery/ROLLBACK.md:7` (“must never re-enable … automatically”) and `:46`
(“Never write `E4EN=1`”); and `agents/C-HARDWARE-COMPATIBILITY.md:181` (“若 bit16 变了：
**不要自动恢复** … STS16=1 时恢复会立即制造 storm”). Under baseline C the PCH channel is
gated (`EN7=0`), so no storm; under Layer 2 the same write can immediately re-arm 0x6F.
The restore is also unverified: no readback after `Store (Local0, E4ER)` (E report `:87`).
**Fix:** remove the restore; leave `Local0 & ~0x10`, return `0x0A`, stop. If ever wanted, make
it a separate authorized action with readback. Update DSL, model, docs and static check.

### H2. `static-check.json` “no restore-to-1 path” is a false PASS

`scripts/check_candidate.py:62` only tests `"Store (One, E4ER)" not in text`; it does not see
`Store (Local0, E4ER)` or the disassembly write target. `build/static-check.json` reports
`"ok": true` for the exact path in H1. The adjacent check
“two E4ER writes (mask + restore)” (`scripts/check_candidate.py:91-92`) explicitly acknowledges
the restore, so the test output contradicts the claim. Add a known-bad fixture that mutates
the restore and requires FAIL.

### M1. MISCCFG guard is fail-open for 0/0xFFFFFFFF and is only text-checked

`src/...:126-131` rejects only `0xC` in DW0/DW1/DW2. `MCC=0` or `0xFFFFFFFF` passes (0xF != 0xC),
so an unreadable MISCCFG is treated as “not direct”. Known-good is 2/3/4 (`0x0E0432FB`); require
those or reject 0/all-ones. E report `:82-83` notes it. `scripts/check_candidate.py:57` only
checks the substring `"And (MCC, 0x00000F00)"` and `"Return (0x0E)"`: it does not check DW1/DW2,
values, ordering or reachability. E report `:67` recorded a snapshot where this check passed with
no MISCCFG read at all. “PASS” means “text present”, not “guard correct”.

### M2. Other guards accept zero reads

`src/...:143-153`: `LOK==0` passes as “not locked”, `HSW==0` passes as “ACPI-owned”. PADCFG0/
PADBAR make this unlikely, but “ordered, fail-closed” is stronger than the code. Add non-zero/
all-ones sanity checks (as C's guard table suggests).

### M3. Readback `0xFFFFFFFF` leaves all-ones

`src/...:171-176` checks bit4 first; post-write `0xFFFFFFFF` returns `0x09` and leaves
`0xFFFFFFFF`. `tests/simulate_guard.py:112` codifies it (`readback_ones_no_take`, expected
`gen_after=0xFFFFFFFF`). That is not fail-closed. Treat all-ones as invalid; do not leave it.

### M4. `0x0A` restore has no readback

`src/...:180-181` writes but never reads back; a failed restore is invisible. E report `:87`.
If H1 removes the restore this disappears; otherwise add readback and a result code.

### Resolved / correct

- `0xFFFFFFEF` is correct; bit16 is preserved in the nominal path; the current readback compares
  the **full dword** to `original & 0xFFFFFFEF` (`src/...:169-177`), stronger than bit16-only.
  Nominal `0x10010 → 0x10000`.
- `(PADCFG0 & 0x06BE3F00)==0x00080100` is correct for E4 (`0x00080102`); E16 `0x02080100`
  (bit25 edge) fails. Verified against E3b-3 raw and DSDT.
- `\LPCB` is a 32-bit `PNVA` field; `\PCHS` a 16-bit `PNVA` field; `\PCHL` is `Name (PCHL, 0x02)`.
  `External` types are correct. Method-local regions are legal (OEM AML uses them); `Serialized`
  and 32-bit `Store` are legal. `_OSI("Darwin")` is genuine (config patch #6 `_OSI`→`XOSI` is
  disabled; patch #0 changes `OSYS`, not `_OSI`).
- No PCH `0x187D`/`0x186D` write; no `_L6F/_PRW/_WAK/_PTS/XPRW`; no `GGPE`; no `0x69` dependency.
- `PADCFGLOCK.bit4=0` is **not** overstated: README `:165-166` says it does not prove GEN
  writable. `PADCFGLOCKTX.bit4=1` is TX-only. `PADCFGLOCK=1` locking `GPI_GPE_EN` is supported
  by errata `:38` (Intel p.1110), so the guard wording is acceptable.
- `0x01 bad argument` is dead code (documented `:25`; all bad args return `0x02` at `:58-61`).
  L only.

## 2. Claims / overclaims

- **Board net:** no overclaim. README `:79-80`, `docs/architecture/OVERVIEW.md:25` say unknown L3.
- **GEN writable:** no local claim. README `:165-166`, C report `:223` say not proven.
- **C cost zero:** no. README `:156-157`, `C-BASELINE.md:31` say not proven zero.
- **E16 safe:** no. README `:167-168`, `REGISTERS.md:41-43` say `STS=0` is not safety; do not mask.
- **“stable fix”:** README `:169` says not stable. But `README.md:151` “Current stable baseline C”
  is ambiguous (L; “deployable baseline C” is better).
- **5.499 s pause:** correct. Raw `sample-baseline.csv` last increment `23:35:31.671654`
  (177214→177227), frozen to `23:35:37.171075`; E4 unchanged; PCH `STS=1/EN=0` 100/100;
  state B (channel gated), not source stop; M1/M2 unresolved. README `:163-164` is accurate.
- **`GGPE`:** correctly separated from hardware routing; candidate does not use it; README §8,
  `UPSTREAM.md:52`, `REGISTERS.md:72-74`, C/B handle the `0x69` incompatibility.
- **“one 32-bit RMW”:** false in the `0x0A` path (two writes). `README.md:119`,
  `LAYER1.md:17-23`; documentation side of H1.
- **Research contradictions:** six public files still say “#20 dead code”:
  `research/architecture/03-ACPI-CALL-CHAIN.md:66,93`,
  `research/architecture/D-macos-precise-mask.md:137,938`,
  `research/phase1/06-ROOT-CAUSE-AUDIT.md:17`, `research/phase2/07-REPAIR-OPTIONS.md:34`,
  `research/phase2/09-VALIDATION-PLAN.md:55`, `research/phase3/I3-experiment-value.md:70`.
  `errata/ERRATA-20261129.md:40` says this is inaccurate; A/B and F v2 `:139,:142` correct it,
  but the public copies have no in-file superseded marker.
- **Stale `E4RS` oracle:** `research/architecture/F-macos-layered-design-v2.md:51,645,692-694`
  and `research/phase6/RESUME-HERE.md:208` use `0x40` / `0x30+code`; current code returns
  `0x00-0x0E`. Freeze one oracle before any test (E report `:101`).
- **`README.zh-CN.md:124` says “4 remark”; iasl emits 6** (English `README.md:131`,
  `LAYER1.md:72`). L.
- **`ROLLBACK.md:37` success says PCH `EN7=1`; under Layer 1 + C it is 0**
  (`C-BASELINE.md:22-24`, README `:163-164`, E report `:148`); `:41` calls `EN7=0` a false
  positive. The row is ambiguous between Layer 1 and Layer 2. M.

## 3. E16 handling

Nominal RMW preserves bit16; full-dword readback catches changes. But the `0x0A` restore writes
the original bit16 (H1), and under Layer 2 an E16 edge is a second storm source. Docs correctly
say: `GEN16=1`, `STS16=0`, edge, no AML clear; `STS=0` is not safety; **do not mask E16**;
characterise or accept in writing (`README:167-168`, `REGISTERS:41-43`, C `:146-185`).
E16 is **not closed**. The candidate's guard rejects `Arg0=E16`, but E4's write lands in the same
GEN dword; bit16 preservation is mandatory and is correct only outside the `0x0A` path.

## 4. Recovery gap

Prominent and correct: no bootable C-equivalent medium; `README.md:161-162`,
`CANDIDATE-NOT-FOR-INSTALL.md:23`, `ROLLBACK.md:10`, `RECOVERY-MEDIA-GAP.md`. `E4RS` has no
macOS read path (`E report:103-120`); a normal user cannot read success. The recovery gap alone
blocks install, independent of H1.

## 5. Publication / privacy / attribution

- **Attribution:** upstream commit `60c2af9909e46d0d44caf79f14fbec770bb59c2f` (2026-11-18,
  Shen Yiming, MIT) verified in `.upstream`; `NOTICE.md` includes the full MIT text and says no
  upstream code; `UPSTREAM.md:52` explains `GGPE 0x69`. No `SYMFIX`/`GPPE4FIX`/`E4LG` code found
  in `src/`. Good.
- **Privacy:** no serial/MAC/email/real `/Users/<name>` found; USB serial is `<USB_SERIAL>`;
  MSDM/full DSDT/EFI/config excluded; E4/E16 excerpts preserved (no over-redaction found).
  **Residual boot-ID leak:** `manifests/verify_manifest.py:24` contains the full UUID
  `<BOOT_ID>` in `ALLOWED_UUIDS`; `research/phase5/EVIDENCE-INDEX.md:11`
  contains `229efc97…`. Brief requires `<BOOT_ID>`. Temporary IDs, not machine identity, but fix.
- **Manifest:** `python3 manifests/verify_manifest.py` **exits 1**: `manifests/PUBLIC-FILES.tsv:128`
  hashes `research/REDACTION.md` as `21cef3b3…`, current file is `36458325…`. Publication blocker;
  re-generate the row after the final edit. `build/SHA256SUMS -c` passes.
- **Namespace:** `build/namespace-check.json` is 14 `.dsl` files, 0 conflicts; no AML-only tables,
  no `Scope/Alias`, no external resolution (E report `:63,273`). The claim is only “scanned set”.
- **Build script:** `scripts/build.sh:7,25` hardcodes private iasl/archive paths; clean clone fails
  (G M7). M.
- **E/G reports stale:** E says 681 B/16 cases/`bd92f1d0…`; G says 681/39/16. Do not publish their
  gate tables as current; mark PENDING.
- **Committed AML:** `git show HEAD:build/SSDT-G83HR-E4INI.aml` is `699f268d…`, identical to the
  working tree and `build/SHA256SUMS`. Verified. (Working tree still has unrelated uncommitted
  root files.)

## 6. GO / NO-GO

| Decision | Verdict | Reason |
|---|---|---|
| **(a) Publish as EXPERIMENTAL** | **NO-GO as-is; conditional GO after H1/H2 + M7** | The framing is good (NOT DEPLOYED, recovery gap, E16/resume/`E4RS` stated). H1's false “no bit4=1 path” and H2's false PASS must be fixed; manifest hash must verify. |
| **(b) Install** | **NO-GO** | No bootable C medium; no `E4RS`; E16 unresolved; resume untested; no written authorization; H1. |
| **(c) Layer 2** | **NO-GO** | Layer 1 never ran on macOS/hardware; E16 is a second source; resume may rewrite GEN; recovery absent; H1 is worse with an enabled `_L6F`. |

## 7. NOT CHECKED

- E/G full re-audit (PENDING/stale); D implementation report.
- Full 7595-file archive; only 12 claims sampled; no full legal/licence review.
- Full privacy token map; only regex/manual scan.
- AML execution, macOS `_INI`/S3/S0ix, hardware write semantics.
- Full loaded ACPI namespace (only 14 `.dsl`); AML-only tables.
- GitHub remote/tag/CI; clean-clone build; `PUBLICATION-MANIFEST` completeness.

## 8. Reproduce

```bash
cd <HOME>/Documents/dynabook-g83hr-macos-acpi-fix
./scripts/build.sh
shasum -a 256 -c build/SHA256SUMS
python3 manifests/verify_manifest.py     # currently exits 1 (M7)
```
