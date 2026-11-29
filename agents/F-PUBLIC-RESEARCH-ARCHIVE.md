# F — Public research archive (Phase 7)

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> **Result:** a redacted, publishable selection of the frozen Phase 1–6 material is now under
> `research/`, `experiments/`, `evidence/`, `audits/`, `errata/` and `manifests/`.
> The source archive was read-only. No hardware, EFI, ACPI, BIOS, EC or NVRAM operation was
> performed. No third-party source or binary is redistributed.
>
> **Status:** 183 files in the six public trees (2.61 MB) plus this report; 183 manifest entries. Baseline **C** remains the only
> deployable configuration; **B1 / Layer 1 / 2 / 3 are NO-GO**. C's cost is not proven zero.
>
> Machine-readable list: `manifests/PUBLIC-FILES.tsv`. Full mapping and the not-published
> table: `research/INDEX.md`. Redaction detail: `research/REDACTION.md`.

## 1. What was delivered

| Tree | Files | Purpose |
|---|---:|---|
| `research/` | 58 | Phase 1–6 synthesis, architecture, compatibility, recovery, index |
| `experiments/` | 98 | E2/E3, E3b, E3b-2, E3b-3 CSV/JSON/TXT, plans and our scripts |
| `evidence/` | 8 | Evidence levels, ACPI method excerpts, table hashes, USB descriptors |
| `audits/` | 12 | Red teams, data-integrity audit, script audits |
| `errata/` | 3 | Freeze-time errata and reading note |
| `manifests/` | 4 | Public file list, redaction helper, verifier |
| **Total** | **183** | 2,614,001 bytes |

Every directory has a `SOURCE.md` mapping each public file to its archive path, action,
source SHA256, public SHA256, evidence level and a one-line note. Files marked `copy` differ
from the archive only by the redaction substitutions; `excerpt`/`rewrite` are new syntheses
and say so.

### 1.1 Experiment bundles

| Bundle | Files | Status | What is public |
|---|---:|---|---|
| `experiments/e2-e3/` | 39 | Executed 2026-11-28 | SD three-phase CSV/JSON, summaries, four read-only scripts |
| `experiments/e3b/` | 3 | Design; **NOT EXECUTED** | Handoff and GNVS probe script |
| `experiments/e3b2/` | 19 | Executed once 10:21 | GNVS/PAD/plan JSON/TXT, iomem/lsblk, stdout log |
| `experiments/e3b3/` | 35 | Executed once 23:33 | Run + formal/VOID fingerprint CSV/JSON, plans, probe |
| `experiments/` root | 2 | n/a | Status README and MIT license |

`experiments/e3b3/` includes both the formal fingerprint run and the manually labelled
**VOID** run. The VOID JSON still points at the formal outdir; it is retained for
completeness, not used as evidence. `PIN-IDENTITY.md` is preserved with its known errors,
next to `PIN-IDENTITY.ERRATA.md`.

### 1.2 Key documents

- `research/phase6/13-E3B-COMPREHENSIVE-AUDIT.md` — final synthesis.
- `research/phase5/DECISION-MATRIX.md` — C GO; B1/Layer 1/2/3/kext/BIOS/EC NO-GO.
- `research/phase5/PHASE5-REPORT.md` — 5.499 s pause and causal closure.
- `research/compatibility/A3-board-identity.md` — board identity, serials redacted.
- `research/recovery/NEXT-ACTION.md` — the single next action (bootable C USB).
- `errata/ERRATA-20261129.md` — corrections; read before citing historical claims.

## 2. Selection criteria

### 2.1 Included

1. **Phase 1–6 synthesis and reports:** `00`, `01`, `06`, `11`, `13`, `14`, `17`;
   `phase3/PHASE3-REPORT`, `phase4/PHASE4-REPORT`, `phase5/PHASE5-REPORT`; candidate tables,
   decision matrix and evidence indexes.
2. **Phase 3/4/5 agent reports A–H (and A3–J3)** — selected and distributed by topic:
   architecture, compatibility, audits, recovery. `research/INDEX.md` maps every one.
3. **Raw experimental data:** E2/E3 (`e2e3-20261128-082059`), E3b-2
   (`e3b-20261128-102154`), E3b-3 (`e3b3-…-20261128T233316Z`) CSV/JSON/TXT, with `boot_id`,
   USB serial, machine serial/UUID, MAC and local paths redacted. Counter and register
   values are unchanged.
4. **Our probe and sampler code** (Python/shell) with an MIT license. These are project
   artifacts, not third-party tools.
5. **Errata and freeze/resume records:** `ERRATA-20261129.md`, `PROJECT-FROZEN.md`,
   `RESUME-HERE.md`, `ARCHIVE-INFO.txt` and `14-NEXT-EXPERIMENT-PLAN.md` (NOT EXECUTED).
6. **Text-only investigations:** BIOS init/root-cause notes, sibling repository audit,
   Windows driver inventory, public cases, board identity, physical-net review.
7. **Recovery gap:** `G-recovery-rollback-plan.md`, `NEXT-ACTION.md` and a short README.
8. **Targeted ACPI excerpts only:** `GGPE`, `_L6F`, `AL6F` (SSDT5), `GPCL`, `PNVA` with
   DSDT/SSDT5 hashes. No full DSDT/AML and no `run/acpi/*` binary table.

### 2.2 Excluded

- Full EFI trees, any `config.plist` (including the sibling plist), ioreg/SysReport dumps,
  BIOS binaries, ACPI binary tables, pkg-inspect binaries, third-party source/tools
  (OpenCore, Lilu, WhateverXe/WhateverGreen, ACPICA, vendor drivers), USB serial captures,
  machine serials/UUIDs/MLB/ROM/MAC, emails, local paths, IPs/SSIDs.
- Anything ambiguous was excluded rather than guessed. The full category list with reasons
  is the “Not published” table in `research/INDEX.md`.

## 3. What was excluded and why

| Category | Reason |
|---|---|
| `Backups/`, `Builds/`, `Baseline-Working-Display/`, `Sources/`, `Downloads/` | Full EFI/kext/driver trees; binaries and machine identity |
| `cfg-*.plist`, `Backups/**/config.plist`, `phase3/sources/g83hs-config.plist`, cloned sibling | PlatformInfo, serials, MLB/ROM; third-party plist |
| `Captures/`, `phase3/sources/macos-*`, `thunder-research/raw/linux/*` | ioreg/SysReport/dmesg dumps; serials, UUIDs, USB serials, paths |
| `BIOS/`, `*.bin`, DMI `DataV*.bin` | Firmware binaries; not redistributable |
| `run/acpi/*`, `thunder-research/raw/acpi/tables/*` | Binary ACPI tables; MSDM contains activation material |
| `pkg-inspect/` | Third-party/pkg binaries |
| `Tools/`, `.upstream/`, `phase3/sources/g83hs-efi/`, `phase4/sources/soimy-*` | Third-party source/tools; license and redistribution |
| `phase3/sources/PL_G83_Jp_r01.pdf` | Third-party service document |
| `thunder-research/` (whole early E1 tree) | Superseded hypothesis set plus raw identity dumps |
| `agents/scratch/` | Scratch scripts with absolute home paths |
| Early agent drafts not selected (A/B/C/D/E/A2/B2/C2/D2/E3b/G2, `STATUS.md`, round briefs) | Superseded by numbered reports/phase syntheses; avoids duplicate claims |
| `DSH-GO-PROMPT*`, `E3B-DSH-GO-PROMPT.md`, unselected handoffs | Operational prompts, not research records |
| `FIX-DESIGN-GPE-0X6F.md`, `SSDT-G83-GEN0.dsl`, `MERGE-GPE-AUDIT.md`, `PLAN-GPE-ROOT-FIX.md`, `PROGRESS.md`, `HANDOFF.md` | Obsolete/operational; design is marked SUPERSEDED/do-not-install |
| `gpe-diag-20261128-045218.tar.gz` | Compressed bundle containing ACPI binaries and raw dumps |
| `phase5/raw-data/` | Duplicate of the SD E3b/E3b-3 bundles, already published selectively |
| `gpeA.log`, `bc.log`, pinctrl dumps | Console/sysfs dumps; redundant with CSV/JSON or too raw |
| `Backups/internal-pre-l6fmask-20261127-1827.plist` | Root-only (`root:staff`, 700); unreadable at archive time |

## 4. Redaction rules applied

Explicit substitutions only; a broad UUID regex was **not** used so public protocol IDs and
source URLs survive.

| Pattern class | Replacement |
|---|---|
| boot id (UUID v4) and its short prefix | `<BOOT_ID>` |
| SMBIOS UUID raw bytes / canonical / node | `<UUID_BYTES>` / `<UUID>` / `<UUID_NODE>` |
| internal ESP / SD / booter volume and partition UUIDs | `<UUID>` |
| system and board serials | `<SERIAL>` |
| fingerprint USB serial | `<USB_SERIAL>` |
| RNDIS MAC seen in dmesg | `<MAC>` (generic MAC regex also applied) |
| upstream author personal email | `<EMAIL>` (name retained for MIT attribution) |
| local user home paths | `<HOME>` |
| local SD/EFI volume paths | `<SD_VOLUME>`, `<EFI_VOLUME>` |
| SD/phone volume labels | `<SD_LABEL>`, `<PHONE_LABEL>` |
| live-Linux mount/tool paths | `<SD_MOUNT>`, `<LINUX_OUT>`, `<LINUX_TOOLS>` |

Deliberate exceptions: public mailing-list URLs (`devel@edk2.groups.io`,
`tech@openbsd.org`), the OpenCore NVRAM protocol GUID `4D1FDA02-…`, LOLDrivers URL UUIDs,
and model/SKU strings (`A6G9HREAD521`, `PCR10N`, `A010D/0001`). A Dynabook BIOS-package
internal GUID was replaced with `<BIOS_PACKAGE_ID>` to avoid a UUID-shaped identifier.

Verification: `python3 manifests/verify_manifest.py` re-hashes every row and scans for
generic path/MAC/email/UUID-shaped leftovers. The exact serial/UUID token map is withheld,
so the public verifier cannot reverse the redaction. Current result: **183/183 hashes OK**.
The private exact-token scan was run before publication. Residual risk is discussed in §8.

## 5. How to reproduce the extraction

```bash
ARCHIVE="$HOME/Documents/Hackintosh-Diagnostics-ARCHIVE/20261129T004558Z"
cd "$HOME/Documents/dynabook-g83hr-macos-acpi-fix"

# 1. Re-copy rows whose action is "copy"
tail -n +2 manifests/PUBLIC-FILES.tsv | while IFS=$'\t' read -r pub src action sha; do
  [ "$action" = "copy" ] || continue
  mkdir -p "$(dirname "$pub")"
  cp "$ARCHIVE/$src" "$pub"
done

# 2. Re-apply generic path/MAC/email redaction (exact serial/UUID map withheld)
python3 manifests/redact.py .

# 3. Re-hash and scan
python3 manifests/verify_manifest.py
```

`excerpt` rows are regenerated from the line ranges and hashes recorded in
`evidence/acpi/DSDT-EXCERPTS.md` and `evidence/acpi/TABLE-HASHES.txt`. `rewrite` rows are
the generated index/source/notes; their content is visible in place. Exact re-extraction
from the source archive also needs the private serial/UUID token map, which is not
published; the public files are already redacted, and the TSV lets a reviewer audit every
inclusion and hash without the full tree.

## 6. Evidence levels and non-overclaim rules

- **L1** observed raw file/register/line; **L2** source/spec + multi-source; **L3** local
  inference; **L4** excluded/not verified. Definitions: `evidence/EVIDENCE-LEVELS.md`.
- The 0x6F mechanism is **L2**; the board-level identity of GPP_E_4 remains **L3**.
- The 5.499 s pause is L1 (channel gating, PCH `GPE0_EN.0x6F=0`); **M1 vs M2 is unresolved**.
- E16 (`ISH_GP_7`) is a second potential source; `STS=0` is **not** safety.
- C suppresses the storm but its cost is **not proven zero** (TB4/Wi-Fi/WWAN wake, sleep
  power, Wi-Fi stability untested).
- No bootable C-equivalent recovery medium existed at freeze; C recoverability ≤ **R1-**.
- VOID and NOT EXECUTED labels are preserved. `PIN-IDENTITY.md` is retained with its known
  errors; always read it with `errata/ERRATA-20261129.md` (E-1).

## 7. Gaps carried forward

1. `Backups/internal-pre-l6fmask-20261127-1827.plist` is root-only and was not archived.
2. Intel TGL-LP Vol1/Vol2 PDFs are not present; the archive keeps exact citations and
   decoded values, not the PDFs.
3. One absolute symlink (`Sources/LiluDev/Lilu.kext/Contents/Resources` → live project)
   means the original archive is not fully self-contained for that link.
4. No bootable medium equal to C; no USB test ESP; no rollback drill.
5. No boardview/FFC pinout/continuity or same-SKU presence/absence comparison.
6. MSDM is omitted from the public table-hash list; the source archive keeps the full
   66/66 raw manifest.
7. E3b-1 `e3b_gnvs_probe.py` is **NOT EXECUTED**; `14-NEXT-EXPERIMENT-PLAN.md` and
   `PLAN-causal-experiment.md` are **NOT EXECUTED**.
8. The E2E3 summary's early “root cause (high confidence)” wording is retained as history;
   its mechanism is L2 and its pad identity is L3, not high-confidence naming.

## 8. Residual risk / review notes

- Redaction is token-based, not semantic. A future reviewer should run
  `manifests/verify_manifest.py` and spot-check `e3b3/run/e3b3.json` (dmesg/identity
  sections) and `research/phase6/RESUME-HERE.md` before public release.
- Public list addresses and protocol GUIDs are retained deliberately as citations; they
  are not personal identifiers.
- `PIN-IDENTITY.md`, `E2E3_SUMMARY.md` and other historical files may contain over-strong
  wording. The errata and `SOURCE.md` notes mark this; the raw text was not rewritten, to
  preserve provenance and hash-verifiability.
- No claim in this archive should be read as authorization for a register write or a
  deployment. The correct next action remains the recovery medium in
  `research/recovery/NEXT-ACTION.md`.
