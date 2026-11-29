# PUBLICATION-MANIFEST

> **Repository:** `dynabook-g83hr-macos-acpi-fix`
> **Snapshot:** 2026-11-28 (Phase 8 single-unit hardware validation)
> **Status:** research archive + **EXPERIMENTAL — single-unit hardware-validated**
> candidate. Not an installer, not a general fix, no general recovery medium.
> **Do not deploy the SSDT on another unit without a new authorization.**
>
> Companion audits: `agents/G-PUBLICATION-AUDIT.md` (snapshot; defects fixed
> here) and `agents/H-INDEPENDENT-REDTEAM.md` (H1/H2 fixed here).


## 0. Publication record

- **URL:** https://github.com/wangkaxds/dynabook-g83hr-macos-acpi-fix
- **Visibility:** **PUBLIC** (verified with `gh api`: `isPrivate=false`, `visibility=PUBLIC`)
- **Default branch:** `main`
- **Release tag:** `v0.1.0-alpha.2` (annotated; Phase 8)
- **Research releases:** `research-20261128` (initial Phase 9 snapshot) and `research-20261128.1` (adds the 04:52 negative capture), and `research-20261128.2` (final-review doc corrections); all include the soimy exchange pack; no version semantics
- **Published:** 2026-11-29 (Phase 7); Phase 8 pre-release 2026-11-28; Phase 9 research release 2026-11-28
- **Warning:** the candidate is **EXPERIMENTAL — single-unit hardware-validated**.
  No installer, no binary release asset, no general recovery medium. Do not
  deploy the SSDT on another unit.

## 1. Published inventory

Counts exclude `.git/`, `.upstream/` and `_internal/`. Total: **417 files,
≈5.17 MiB** (Phase 9).

| Path | Files | What | License |
|---|---:|---|---|
| root (`README*`, `RESUME-HERE`, `CHANGELOG`, `UPSTREAM`, `NOTICE`, `SECURITY`, `CONTRIBUTING`, `LICENSE*`, `PUBLICATION-MANIFEST`, `RELEASE-NOTES-ERRATA`, `.gitignore`, `.gitattributes`) | 14 | entry points, policy, attribution | MIT (code) / CC BY 4.0 (docs) |
| `.github/` | 4 | 3 issue templates + PR template | CC BY 4.0 |
| `docs/` | 22 | architecture (3), compatibility (2), installation gate (2), recovery (2), navigation/timeline/reproduce/coverage/data/tools/ACPI/exchange | CC BY 4.0 |
| `src/` | 3 | candidate ASL, ACPI README, tools README | MIT |
| `scripts/` | 5 | build, static check, namespace check, normalize, publish | MIT |
| `tests/` | 2 | logic model + README | MIT |
| `build/` | 6 | **1071-byte** AML (with oracle readers), disassembly, static/logic/namespace JSON, SHA256SUMS | MIT |
| `agents/` | **9** | A–H reports + status map (D is the main implementation record; H independent red team) | CC BY 4.0 |
| `research/` | 145 | Phase 1–9 synthesis, architecture, compatibility, recovery, THUNDER, raw agents, prompts, history, Phase 8 agents, failed ASL, index, REDACTION | CC BY 4.0; quoted third-party material keeps its own license |
| `experiments/` | 104 | E2/E3, E3b, E3b-2, E3b-3, Phase 8 zero-write probe, LICENSE | MIT (code) / CC BY 4.0 (docs) |
| `evidence/` | 49 | evidence levels, ACPI excerpts, table hashes, USB descriptors, Phase 8 results, macOS/GPIO captures, 04:52 negative capture | CC BY 4.0 |
| `data/` | 5 | Derived Linux GPE snapshot/samples/timelines | CC BY 4.0 |
| `tools/` | 16 | Read-only probes, sanitizer, ACPI helpers, ESP template, safety/audit docs | MIT (code) / CC BY 4.0 (docs) |
| `exchange/` | 13 | Chinese sibling-model exchange pack | CC BY 4.0 / MIT |
| `audits/` | 12 | red-team, data-integrity, script audits | CC BY 4.0 |
| `errata/` | 3 | freeze-time errata + reading note | CC BY 4.0 |
| `manifests/` | 5 | PUBLIC-FILES.tsv, README, redact.py, verify_manifest.py, verify_sources.py | MIT |

## 2. Redacted / not published

`manifests/PUBLIC-FILES.tsv` lists **183** public archive-derived files:
**129 `copy`**, **52 `rewrite`**, **2 `excerpt`**. The Phase 7/8/9 material
(README, docs, src, scripts, tests, build, agents, Phase 8/9 evidence/probe,
data, tools, exchange) is published but not part of that TSV (it has no private
archive source).

Not published, with reasons:

- Full EFI trees, `config.plist` (including sibling copies), ioreg/SysReport
  dumps, BIOS binaries, full ACPI table dumps (`run/acpi/*`, MSDM),
  `pkg-inspect` binaries, third-party source/tools (OpenCore, Lilu, WhateverXe,
  ACPICA, sibling repo EFI/source), service-manual PDF, root-only plist, and
  early superseded drafts. The source-built 1071 B candidate AML and 489 B
  probe AML are published with their ASL.
- See `research/INDEX.md` §Not published for the full table.

Redaction substitutions (categories): full boot UUID, SMBIOS/volume UUIDs,
serials, USB serials, personal email, home paths, volume labels, live-Linux
paths. Details: `research/REDACTION.md`.

**Boot id exception:** only the **8-hex bundle prefix** (`e3b3-600969b7-…`) is
retained in `PUBLIC-FILES.tsv` source paths, so they resolve against the
archive. The full boot UUID is redacted; the prefix is an ephemeral boot label,
not a machine serial or SMBIOS identifier.

## 3. Manifest format

```
public_path <TAB> source_path <TAB> action <TAB> sha256
```

- `source_path` is relative to the private archive root
  `<HOME>/Documents/Hackintosh-Diagnostics-ARCHIVE/20261129T004558Z/`.
- `action`: `copy` (129), `rewrite` (52), `excerpt` (2); **183 rows, 183 unique**.
- **All 183 `source_path` values resolve** against the archive. The 20 `e3b3`
  rows use the 8-hex bundle prefix (`e3b3-600969b7-20261128T233316Z`); the full
  boot UUID is not published.
- `excerpt` rows (`evidence/acpi/DSDT-EXCERPTS.md`, `TABLE-HASHES.txt`) are
  generated from cited line ranges/hashes, not byte copies.
- `rewrite` rows are new Phase 7 synthesis (index/README/SOURCE/notes), not
  archive bytes.
- Per-directory `SOURCE.md` files repeat the mapping with evidence level and
  one-line notes.

## 4. Original vs public hash caveat

- `copy` rows differ from the archive source only by the redaction tokens; the
  archive source SHA256 is in each per-directory `SOURCE.md`.
- The public SHA256 is in the TSV; it is **not** the archive SHA256.
- `rewrite`/`excerpt` rows have no archive byte hash; their sources/ranges are
  cited.
- The private archive remains the source of truth: manifest `b5a3d6ac…`,
  tar `0d345e99…`, 7595/7595 verified.

## 5. Gaps (not closed)

1. **No general recovery medium**: the maintainer's phone C was
   **user-confirmed** booted (F12); the OS cannot independently distinguish it
   from the internal ESP because both use config `469ccc87…`, and the phone file
   set is not byte-identical. No separate USB test ESP, NVRAM/boot-order
   snapshot, or rollback drill is published for another unit.
2. **Board net unknown**: GPP_E_4/E16 nets remain L3; no boardview/FFC/continuity.
3. **E16** is an armed orphan; `STS=0` is not safety; do not mask. The
   2026-11-28 test used a written risk acceptance.
4. **GEN writability/SMM**, **live GEN persistence after `_INI`/resume** are not
   verified. macOS `_INI` order is now **observed** on the test unit.
5. **Intel TGL-LP Vol1/Vol2 PDFs** are not redistributed; citations are kept.
6. **Root-only plist** `Backups/internal-pre-l6fmask-…plist` was unreadable at
   archive time; not published, not faked.
7. **`E4RS` observability** on macOS is solved for the test unit via the
   `_STA` oracle; it is cached, not a live MMIO read.
8. **H1/H2** were fixed: no restore write, one masked write, fail-open reads
   rejected; the H report carries a post-audit banner.
9. **Single unit, short window**: Layer 1 and Layer 2a results are not a
   general fix; see `evidence/phase8/`.
10. **Credential-bearing local script**: `Tools/verify_gpe_fix.sh` contained a
    literal sudo password and is **not published**. The owner must remove and
    rotate it. The public agent report has the value redacted.
11. **THUNDER early notes** contain superseded claims; read
    `research/thunder/CORRECTIONS.md` and `errata/ERRATA-20261129.md`.
12. **GPE 0x6F enable state is not independently confirmed**: no PCH
    `GPE0_EN`/`GPE0_STS` read; "no storm" is inferred from
    `GpeLastDispatched`, `acpi-wake-gpe`, and counter rates.
11. **Long-term sleep stability is not verified**: one 30 s (Layer 1) and one
    67 s (Layer 2a) resume, plus a 10-minute sample.

## 6. Pre-push checklist

| Item | Status |
|---|---|
| README (EN/zh), LICENSE/NOTICE, SECURITY, CONTRIBUTING | PASS |
| Issue/PR templates | PASS |
| `.gitignore` (t3 log unignored; defensive patterns) | PASS |
| `.gitattributes` (LF, AML binary) | PASS |
| `publish.sh` executable | PASS |
| `build.sh` works from a clean clone (iasl in PATH or `IASL=`) | PASS |
| `scripts/check_candidate.py` 41/41 | PASS |
| `tests/simulate_guard.py` 25/25 | PASS |
| namespace precheck 0 conflicts (14 OEM `.dsl`) | PASS |
| `manifests/verify_manifest.py` 183/183 | PASS |
| `manifests/verify_sources.py` 133/133 | PASS |
| Status string unified (single-unit, not for other units) | PASS |
| Phone-C wording (user-confirmed, not machine-verified) | PASS |
| Credential-bearing script excluded | PASS (owner must rotate) |
| Privacy pattern scan (`/Users`, `~/`, `/Volumes`, serials, HID_UNIQ) | PASS |
| No serials/UUIDs/USB serials/home paths/tokens | PASS (8-hex prefix only) |
| No full EFI/config/BIOS/ACPI table dumps (source-built candidate/probe AMLs are published) | PASS |
| Candidate marked EXPERIMENTAL — single-unit hardware-validated | PASS |
| Phase 8 evidence published (`evidence/phase8/`, probe) | PASS |
| Initial commit + `v0.1.0-alpha.1` tag (Phase 7) | PASS |
| Phase 8 tag `v0.1.0-alpha.2` + pre-release | PASS |
| Test unit frozen on Layer 2a (no further config changes) | PASS |
| GitHub repo created/public | **PASS** — https://github.com/wangkaxds/dynabook-g83hr-macos-acpi-fix |

## 7. Verification commands

```bash
./scripts/build.sh
python3 manifests/verify_manifest.py
shasum -a 256 -c build/SHA256SUMS
git status --ignored --porcelain
```
