# PUBLICATION-MANIFEST

> **Repository:** `dynabook-g83hr-macos-acpi-fix`
> **Snapshot:** 2026-11-28 18:36 local (workspace was still being written by other agents).
> **Companion audit:** `agents/G-PUBLICATION-AUDIT.md` (defects, severities, must-fix list).
> **Status:** research archive + **EXPERIMENTAL — NOT DEPLOYED** candidate. Not an installer,
> not a supported fix, no bootable recovery medium. Do not deploy the SSDT.

## 1. Published

Everything below is intended for the public repository. Counts exclude `.git/`,
`_internal/` and `.upstream/`; total ≈ **232 files, 3.8 MB**.

| Path | Files | What | License |
|---|---:|---|---|
| Root: `README.md`, `README.zh-CN.md`, `RESUME-HERE.md`, `CHANGELOG.md`, `UPSTREAM.md`, `SECURITY.md`, `CONTRIBUTING.md`, `NOTICE.md`, `LICENSE`, `LICENSE-DOCS.md`, `.gitignore`, `.gitattributes`, `PUBLICATION-MANIFEST.md` | 13 | Entry points, policy, attribution, manifest | MIT (code) / CC BY 4.0 (docs) |
| `.github/` | 4 | 3 issue templates + PR template; all carry redaction/safety checks | CC BY 4.0 |
| `docs/` | 9 | architecture (3), compatibility (2), installation gate (2), recovery (2) | CC BY 4.0 |
| `src/` | 3 | `acpi/SSDT-G83HR-E4INI.dsl` + README, `tools/README.md` | MIT |
| `scripts/` | 5 | build, static check, namespace check, normalize, publish | MIT |
| `tests/` | 2 | logic model + README | MIT |
| `build/` | 6 | 681-byte AML, disasm, static/logic/namespace JSON, SHA256SUMS | MIT |
| `agents/` | 6 | A archive recovery, B upstream porting, C hardware compatibility, E test/recovery, F public archive, **G this audit**; D/H pending | CC BY 4.0 |
| `research/` | 59 | Phase 1–6 synthesis, architecture, compatibility, recovery, index, `SUMMARY.en.md`, `REDACTION.md` | CC BY 4.0; quoted third-party material keeps its own license |
| `experiments/` | 98 | E2/E3, E3b, E3b-2, E3b-3 raw data, plans, probe scripts, LICENSE | MIT (scripts) / CC BY 4.0 (docs) |
| `evidence/` | 8 | evidence levels, ACPI excerpts (258 lines), table hashes, USB descriptors | CC BY 4.0 |
| `audits/` | 12 | red-team, data-integrity, script audits | CC BY 4.0 |
| `errata/` | 3 | freeze-time errata + reading note | CC BY 4.0 |
| `manifests/` | 4 | `PUBLIC-FILES.tsv`, README, `redact.py`, `verify_manifest.py` | MIT |

**Scope note:** `manifests/PUBLIC-FILES.tsv` covers the **archive extraction subset**
(183 rows) plus F/manifests; it does **not** list every file in this table (M3). This
`PUBLICATION-MANIFEST.md` is the repo-wide index.

## 2. Redacted

`manifests/PUBLIC-FILES.tsv` has **183 rows, 183 unique**: 129 `copy`, 52 `rewrite`,
2 `excerpt`. Of the 129 `copy` rows:

- **57** are byte-identical to the archive source;
- **52** contain token substitutions (line counts unchanged; changed lines carry placeholders;
  spot-checked, not a full byte-level proof);
- **20** have an unresolvable source path and are not reproducible from the public TSV (M1).

Token categories replaced (full literal map is **private** and deliberately not published):

| Category | Placeholder | Example locations |
|---|---|---|
| Linux boot id / short prefix | `<BOOT_ID>` | `experiments/e3b3/**`, `research/**` |
| SMBIOS UUID bytes / canonical / node | `<UUID_BYTES>` / `<UUID>` / `<UUID_NODE>` | `research/compatibility/A3-board-identity.md` |
| System / board serial | `<SERIAL>` | `A3-board-identity.md`, `A-fingerprint.md` |
| Fingerprint USB serial | `<USB_SERIAL>` | `evidence/usb/06CB-00D4-descriptors.txt`, `A-fingerprint.md` |
| RNDIS / Wi-Fi MAC | `<MAC>` | E3b-2/E3b-3 dmesg excerpts |
| Personal email | `<EMAIL>` | upstream attribution (name retained) |
| Local user path | `<HOME>` | scripts/reports |
| Volume / phone / SD labels | `<SD_VOLUME>`, `<EFI_VOLUME>`, `<SD_LABEL>`, `<PHONE_LABEL>`, `<SD_MOUNT>` | recovery plans, lsblk |
| Linux output/tool paths | `<LINUX_OUT>`, `<LINUX_TOOLS>` | E3b handoffs |
| BIOS package internal GUID | `<BIOS_PACKAGE_ID>` | `research/compatibility/F2-bios-root-cause.md` |

Deliberate exceptions (documented in `research/REDACTION.md`): public mailing-list addresses
(`devel@edk2.groups.io`, `tech@openbsd.org`), public protocol GUIDs (OpenCore NVRAM
`4D1FDA02-38C7-4A6A-9CC6-4BCCA8B30102`, LOLDrivers URL UUIDs), and model/SKU/board strings
(`A6G9HREAD521`, `PCR10N`, `A010D/0001`).

**MSDM is not published at all:** `evidence/acpi/TABLE-HASHES.txt` omits the MSDM line and
contains no MSDM bytes, hash, or Windows key.

**Known redaction defect (M1):** 20 TSV rows put the **full boot UUID** into `source_path`
instead of `<BOOT_ID>`, and the path does not match the archive directory name
(`e3b3-<prefix>-20261128T233316Z`). The UUID value is not repeated here. Fix before push.

## 3. Not published

| Category / source path | Reason |
|---|---|
| Full EFI trees (`Backups/`, `Builds/`, `Baseline-Working-Display/`, `Sources/`, `Downloads/`) | Full EFI, kexts/drivers, machine identity, third-party binaries |
| Every `config.plist` (`cfg-*.plist`, `Backups/**/config.plist`, sibling `g83hs-config.plist`, phase4 clone) | PlatformInfo, serials, MLB/ROM, third-party plist |
| `Backups/internal-pre-l6fmask-20261127-1827.plist` | **Root-only** (`root:staff`, mode 700); unreadable at archive time; not faked |
| ioreg / SysReport / macOS runtime dumps (`Captures/`, `phase3/sources/macos-*`, `thunder-research/raw/linux/*`) | Machine serials/UUIDs, USB serials, local paths |
| BIOS binaries/dumps (`BIOS/`, `*.bin`, DMI `DataV*.bin`) | Binary firmware; not redistributable |
| ACPI binary tables (`run/acpi/*`, `thunder-research/raw/acpi/tables/*`, dynamic SSDTs) | Binary tables; MSDM contains activation material |
| `pkg-inspect/` binaries | Third-party/pkg binaries |
| Third-party source/tools (`Tools/`, `.upstream/`, `phase3/sources/g83hs-efi/`, `phase4/sources/soimy-*`) | License/redistribution; no third-party source is copied |
| Intel TGL-LP Vol1/Vol2 PDFs | **Not redistributed**; exact section/page citations kept |
| `phase3/sources/PL_G83_Jp_r01.pdf` | Third-party service document |
| `thunder-research/` (whole early E1 tree) | Superseded hypotheses + raw identity dumps |
| `agents/scratch/`, early drafts, `STATUS.md`, round briefs | Scratch paths / superseded / duplicates |
| `DSH-GO-PROMPT*`, unselected handoffs, `PROGRESS.md`, `HANDOFF.md`, obsolete designs | Operational prompts / SUPERSEDED / do-not-install |
| `gpe-diag-20261128-045218.tar.gz`, `phase5/raw-data/` | Compressed bundles with ACPI binaries/raw dumps; duplicate of selective publication |
| `gpeA.log`, `bc.log`, pinctrl dumps | Console/sysfs dumps; redundant or too raw |
| `_internal/`, `.upstream/` | Internal brief / upstream clone; gitignored |
| Archive tree and `Hackintosh-Diagnostics-snapshot-*.tar.gz` | 2.3 GB private archive; not a recovery medium |
| Absolute symlink target `Sources/LiluDev/Lilu.kext/Contents/Resources` | Link points into the live project; **not followed or published** |

## 4. Archive → public mapping

Machine-readable mapping: **`manifests/PUBLIC-FILES.tsv`**

```
public_path <TAB> source_path <TAB> action <TAB> sha256
```

- `source_path` is relative to the private archive root
  `<HOME>/Documents/Hackintosh-Diagnostics-ARCHIVE/20261129T004558Z/`.
- `action`: `copy` (129), `rewrite` (52), `excerpt` (2); 183 rows, 183 unique.
- **All 183 `source_path` values resolve** against the archive. The 20 `e3b3` rows use
  the 8-hex bundle prefix (`e3b3-600969b7-20261128T233316Z`); the full boot UUID is not
  published. `cp "$ARCHIVE/$src"` works for every row.
- `excerpt` rows (`evidence/acpi/DSDT-EXCERPTS.md`, `TABLE-HASHES.txt`) are generated from
  cited line ranges/hashes, not byte copies.
- `rewrite` rows are new Phase 7 synthesis (index/README/SOURCE/notes), not archive bytes.
- Per-directory `SOURCE.md` files repeat the mapping with evidence level and one-line notes.

## 5. Original vs public hash caveat

- `manifests/PUBLIC-FILES.tsv` records **public-file SHA256 only**. It is not an archive
  manifest and cannot prove the original bytes.
- For the **57 identical** `copy` rows, the public hash equals the archive-source hash and can
  be checked against the archive's own `SHA256SUMS.txt`.
- For the **52 redacted** rows, the original hash is intentionally **not published**; the
  original bytes remain only in the private archive. Re-running a different substitution set
  produces a different public hash.
- Archive integrity anchor (private): `SHA256SUMS.txt` = 7595 entries, 7595/7595 OK,
  SHA256 `b5a3d6ac7cab38fcfe5b3980648c47fc76488b2f9b85f409b0a41a35dc8947fd`
  (see `research/phase6/ARCHIVE-INFO.md`). The archive and its tarball are not published.
- `build/SHA256SUMS` covers source + build artifacts only. It currently verifies
  (`shasum -a 256 -c build/SHA256SUMS` → all OK). `build/namespace-check.json` derives from
  the private ACPI dump; a clean clone cannot regenerate it (L1).
- `manifests/verify_manifest.py` now scans `research/ experiments/ evidence/ audits/ errata/
  agents/ docs/ src/ build/` plus root docs. Current result: `OK: 183 files verified`.
  UUID hits are printed masked (first 8 chars), not in full.
- Editing any file listed in the TSV (including `manifests/verify_manifest.py` and
  `redact.py`) invalidates its hash; regenerate the TSV after edits (L3).

## 6. Remaining gaps

1. **Root-only plist:** `Backups/internal-pre-l6fmask-20261127-1827.plist` (`root:staff`, 700)
   could not be read or archived; not faked.
2. **Intel PDFs:** TGL-LP Vol1/Vol2 and the service manual are cited by section/page but not
   present or redistributed.
3. **Absolute symlink:** `Sources/LiluDev/Lilu.kext/Contents/Resources` points into the live
   project; the archive is not fully self-contained for that link.
4. **No bootable C-equivalent recovery medium:** no USB test ESP, no NVRAM/boot-order snapshot,
   no rollback drill. C recoverability ≤ R1-. This blocks any real deployment/test.
5. **MSDM omitted:** no MSDM bytes/hash/key are published; the private archive keeps the full
   66/66 raw table manifest.
6. **Board net unknown:** no boardview/FFC pinout/continuity/same-SKU comparison; GPP_E_4 and
   E16 board nets remain L3. E16 is an armed orphan; `STS=0` is not safety.
7. **Manifest repro gaps:** 20 unresolvable source paths with full boot UUID (M1); F report
   still says 184 entries/184 hashes (M2); TSV covers 183 of 232 repo files (M3).
8. **Pending agent reports:** D (implementation) and H (independent red-team) are not present
   at this snapshot; `RESUME-HERE.md:26` and
   `docs/installation/CANDIDATE-NOT-FOR-INSTALL.md:36` already link H.

## 7. Publish checklist

| Item | Status | Note |
|---|---|---|
| README (EN + zh-CN) with status block | PASS | EXPERIMENTAL — NOT DEPLOYED |
| LICENSE (MIT) + LICENSE-DOCS (CC BY 4.0) | PASS | `experiments/LICENSE` now scoped to scripts |
| NOTICE / upstream attribution | PASS | includes upstream MIT text |
| SECURITY.md | PASS | private advisory route; no email |
| CONTRIBUTING.md | PASS | rejects unstable/verified/safe claims |
| Issue + PR templates | PASS | all require redaction/safety checks |
| PUBLICATION-MANIFEST.md | PASS | this file |
| No secrets/PII | PASS* | *20 TSV source rows expose boot UUID (M1) |
| Size limit (>5 MB) | PASS | max 212 KB; repo 3.8 MB |
| `.gitignore` / `.gitattributes` / exec bits | PASS | log exception, binary AML, LF |
| initial commit + `v0.1.0-alpha.1` tag | **PENDING** | repo has no commits or tags |
| CI secret/link/hash check | PENDING | no `.github/workflows`; optional |
| Re-run verifier + build hashes | REQUIRED | after M1–M3 fixes |

## 8. Verification

```bash
cd "$HOME/Documents/dynabook-g83hr-macos-acpi-fix"
python3 manifests/verify_manifest.py          # current: OK: 183 files
shasum -a 256 -c build/SHA256SUMS              # current: all OK
git status --ignored --porcelain               # only _internal/, .upstream/
git ls-files --others --exclude-standard | wc -l
```

Do **not** push until the M-items in `agents/G-PUBLICATION-AUDIT.md` §3 are fixed or explicitly
accepted. The candidate remains **EXPERIMENTAL — NOT DEPLOYED** regardless of publication state.
