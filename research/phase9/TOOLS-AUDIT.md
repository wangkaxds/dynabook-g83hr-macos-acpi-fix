# Phase 9 — Tool and script audit

**Agent D.** Read-only audit of every self-developed tool/script with research value in
the SD GPE research corpus, the public repository, the live research directory, and the
Phase 8 backup. Nothing was executed against hardware; no EFI/config was touched.

Roots used below:

| Root | Path |
|---|---|
| `REPO` | `<HOME>/Documents/dynabook-g83hr-macos-acpi-fix` |
| `SD` | `<ARCHIVE>/snapshot/SD-gpe-diag` (archive `20261129T004558Z`) |
| `LIVE` | `<HOME>/Documents/Hackintosh-Diagnostics` |
| `BACKUP` | `LIVE/Backups/phase8-final-20261128` |

Machine-readable inventory: `tools-index.csv` (31 rows). Per-tool
inputs/outputs/quality/portability/readiness: `tools-matrix.csv`. Hashes:
`tool-hashes.txt`. Paths proposed for publication: `candidates.txt`.

---

## 0. Verdict

| Action | Count | What |
|---|---:|---|
| PUBLISH | 19 | 18 already public + `linux-gpe-diag.sh` (new) |
| REDACT | 2 | `verify_gpe_fix.sh` (credential), `phase8_install_probe.sh` (parameterize) |
| EXCLUDE | 10 | duplicates, out-of-scope, or unsafe |

The Linux probe family is genuinely reusable and mostly well engineered: explicit safety
headers, fail-closed DSDT gates in E3b/E3b-2/E3b-3, `--plan-only` modes, zero third-party
Python imports. The weak points are (a) the older E3/E2/sampler tools have **no**
hardware-identity gate and no output-path guard, (b) publication redaction replaced
executable defaults with a placeholder, and (c) one live script contains a literal sudo
password.

Three statements should not be made publicly without qualification:

1. "These probes are read-only" — true for the register writes, but `/dev/mem` and
   `/dev/port` reads of MMIO can still have side effects, and E3 can read arbitrary
   physical addresses on non-target firmware.
2. "E3b-3 is unaudited" — its header says so, but `phase4/F-redteam.md` records
   **FINAL: PASS** for the one-boot read-only scope. The label is a hash-preservation
   artefact.
3. "The tools are a generic GPE diagnostic kit" — they are hardcoded to one board,
   BIOS 8.60, DSDT `b97a49fa…`, LPCB `0xFD000000`, and Linux x86.

---

## 1. Method and evidence labels

Observed:

- Every file in `tools-index.csv` was opened and read; all 15 Python files parse with
  `ast.parse`; every Bash script in the inventory passes `bash -n` (the Phase 8 backup
  installer is a byte-identical duplicate of the checked `_internal` copy).
  `blackbootdump.sh` is zsh and was not syntax-checked.
- Published copies were diffed against archive originals:
  - `experiments/e2-e3/scripts/*` differ from SD originals **only** by
    `/root/gpe-results` → `<LINUX_OUT>` (4 files);
  - `experiments/e3b/e3b_gnvs_probe.py` is byte-identical (`97caf41e…`);
  - `experiments/e3b2/e3b2_readonly_probe.py` and
    `experiments/e3b3/e3b3_readonly_probe.py` differ **only** in the default outdir line.
- `SD/phase4/scripts/e3b3_readonly_probe.py` is byte-identical to
  `SD/e3b3_readonly_probe.py` (`faf81fd7…`).
- `REPO/_internal/phase8_install_probe.sh` is byte-identical to
  `BACKUP/scripts/phase8_install_probe.sh` (`8b72e90c…`).
- `LIVE/Tools/verify_gpe_fix.sh:39` pipes a literal string to `sudo -S`
  (masked in this report as `10…`). The same file is in the frozen archive
  (`Hackintosh-Diagnostics/Tools/verify_gpe_fix.sh`, SHA256 `91713e8d…`).
  `LIVE/Tools/apply_l6fmask.sh:4` contains a `PASSWORD` placeholder in a comment.

Not executed (by brief): no `/dev/mem` read, no `/dev/port` read, no EFI mount, no
`iasl` build, no probe run, no network service start. Runtime claims below are either
from prior audit reports/logs (cited) or marked `[INFERENCE]`.

Labels: **[observed]** file content/line; **[derived]** follows from code reading;
**[inferred]** plausible consequence not tested; **[not executed]**.

---

## 2. What the tool set is

Two families plus support:

- **Linux read-only GPE/NVS/GPIO probes** — `gpe_sampler.py`, `gpe_e3_probe.py`,
  `gpe_e3_compare.py`, `gpe_e2_three_phase.sh`, `linux-gpe-diag.sh`,
  `e3b_gnvs_probe.py`, `e3b2_readonly_probe.py`, `e3b3_readonly_probe.py`.
  The `/dev/mem` and `/dev/port` probes are root-only; the sampler reads sysfs and the
  comparator reads JSON, so neither needs root by itself.
- **Offline ACPI candidate pipeline** — `scripts/build.sh`, `check_candidate.py`,
  `check_namespace.py`, `normalize_build.py`, `tests/simulate_guard.py`, plus the two
  SSDTs. No hardware access at build time; the candidate itself writes hardware at boot.
- **Support** — `publish.sh`, `manifests/redact.py`, `verify_manifest.py`,
  `_internal/phase8_install_probe.sh`, and live `Tools/*` helpers.

Only one macOS-side **GPE** tool exists (`verify_gpe_fix.sh`), and it is the
credential-tainted one. (`blackbootdump.sh` is macOS but belongs to the display work.)
There is no macOS ACPI namespace reader (documented as an open problem in
`src/tools/README.md`).

---

## 3. Per-tool assessment

### 3.1 Linux GPE probes

| Tool | Public path | Readiness | Headline |
|---|---|---|---|
| `gpe_sampler.py` | `experiments/e2-e3/scripts/` | ready with warnings | No label/path validation; placeholder default |
| `gpe_e2_three_phase.sh` | `experiments/e2-e3/scripts/` | ready with warnings | Root + physical removal; `/dev/mmcblk0` only |
| `gpe_e3_probe.py` | `experiments/e2-e3/scripts/` | **needs a gate before reuse** | Hardcoded BIOS 8.60 bases, no DSDT hash check |
| `gpe_e3_compare.py` | `experiments/e2-e3/scripts/` | ready | Pure JSON comparison |
| `linux-gpe-diag.sh` | not public | publish after docs | Output contains serials + full OEM ACPI tables |
| `e3b_gnvs_probe.py` | `experiments/e3b/` | ready (design artefact) | DSDT-gated; never executed |
| `e3b2_readonly_probe.py` | `experiments/e3b2/` | ready with warnings | Narrow `--outdir /dev` gap |
| `e3b3_readonly_probe.py` | `experiments/e3b3/` | ready with warnings | `UNAUDITED` header vs external PASS; 1885 lines |

Quality notes:

- Good: every E3b-class script states its read-only contract, binds to the DSDT SHA256,
  refuses on mismatch, validates `LPCB`/`PCHS`, and writes a machine-readable JSON with
  a `safety` block (`hardware_writes: 0`).
- Good: `e3b2`/`e3b3` use `os.pread` fallbacks and explicit `check_mmio` coverage checks
  against `/proc/iomem`, including a System-RAM refusal.
- Weak: `gpe_e3_probe.py` trusts `PNVA.LPCB` and the hardcoded GNVS/PNVA/SANV bases.
  `check_addr()` only rejects System RAM; a non-System-RAM MMIO address is accepted
  (`gpe_e3_probe.py:232-243`). On another board this can read device registers.
- Weak: `gpe_sampler.py` and `gpe_e3_probe.py` join `--label` directly into the output
  path (`gpe_sampler.py:140`, `gpe_e3_probe.py:341`) with no `[A-Za-z0-9._-]+` check.
  As root, `--label ../../..` escapes `--outdir`.
- Weak: no schema version in the older `e3.json`; E3b scripts do carry `schema` strings.

### 3.2 Offline build and manifest tools

| Tool | Readiness | Notes |
|---|---|---|
| `scripts/build.sh` | ready with local-path fix | Default `iasl` and `ACPI_DIR` are private paths |
| `scripts/check_candidate.py` | ready | Static string/regex checks; tied to this candidate |
| `scripts/check_namespace.py` | ready with local-path fix | `DEFAULT_DIR` is the private archive path |
| `scripts/normalize_build.py` | ready | Mutates `build/disasm.dsl` |
| `scripts/publish.sh` | maintainer-only | No dry-run; can create a public repo |
| `tests/simulate_guard.py` | ready | Hand-written model, can drift from ASL |
| `manifests/redact.py` | ready | Regex-based; token map withheld |
| `manifests/verify_manifest.py` | ready | Allowlist-based UUID/email checks |

All of these are offline and safe to run, except `publish.sh` (remote state) and
`build.sh` (writes `build/`). None have SPDX headers; the root `LICENSE` covers them.

### 3.3 Deployable ACPI artefacts

| Artefact | Safety | Public status |
|---|---|---|
| `src/acpi/SSDT-G83HR-E4INI.dsl` | **writes hardware at boot** (32-bit RMW of `GPI_GPE_EN` bit 4, `SSDT-G83HR-E4INI.dsl:198-214`) | public, labelled EXPERIMENTAL |
| `experiments/phase8-zero-write-probe/SSDT-P8PROBE.dsl` | writes ACPI namespace only (`\_SB.P8RS`) | public |
| `experiments/phase8-zero-write-probe/SSDT-P8PROBE.aml` | same, compiled | public |

The Layer-1 candidate is the only tool in the repository that writes a hardware register.
It has real guards (Darwin gate, exact pad, LPCB/PADBAR/MISCCFG/PADCFGLOCK/HOSTSW checks)
and a 32-bit readback. It is still single-unit, experimental, and not a general fix.
The zero-write probe is the correct model for observability: no MMIO, namespace only.

The compiled `build/SSDT-G83HR-E4INI.aml` (1071 B) is the generated artefact of the same
source. It is covered by the DSL row and is not counted as a separate tool; `build/` is a
build output, not a second source of truth.

---

## 4. Recommended public layout and package names

### 4.1 Do not move the already-published files

`experiments/*/SOURCE.md`, `manifests/PUBLIC-FILES.tsv`, and the audit reports reference
current paths and SHA256 values. Moving or renaming published probes would break
provenance and force a hash re-baseline for no user benefit. Keep them where they are and
add an entry layer:

```text
tools/
  README.md                 # index: tool -> path, safety class, status
  SAFETY.md                 # shared warnings; the text in §11
  linux/
    gpe-diag.sh             # NEW: sanitized copy/rename of linux-gpe-diag.sh
  macos/
    gpe-verify.sh           # NEW: sanitized rewrite of verify_gpe_fix.sh, no secret
  efi/
    install-probe.sh        # OPTIONAL: parameterized rewrite of phase8_install_probe.sh
  maintainer/
    publish.sh              # move from scripts/ (or keep + document as maintainer-only)
  schemas/
    e3.schema.json          # NEW
    e3b.schema.json         # NEW
    e3b2.schema.json        # NEW
    e3b3.schema.json        # NEW

docs/tools/
  README.md                 # per-tool usage and preconditions
  HARDWARE-MATRIX.md        # board/BIOS/DSDT/kernel/pinctrl requirements
  OUTPUT-SCHEMAS.md         # JSON field meanings and versions
  AUDIT-STATUS.md           # e3b PASS; e3b2 residual; e3b3 F PASS vs UNAUDITED header
  SANITIZE-OUTPUT.md        # serials, UUIDs, USB serials, full ACPI tables
```

`tools/` is an index/entry layer. Each page points at the canonical script under
`experiments/`; it does not duplicate code.

### 4.2 Names

| Concept | Recommended public name | Alias / current name |
|---|---|---|
| Live Linux bundle | `gpe-diag` (output dir `gpe-diag-<UTC>`) | `linux-gpe-diag.sh` |
| Sampler | `gpediag-sample` (if packaged) | `gpe_sampler.py` |
| E3 snapshot | `gpediag-snapshot` | `gpe_e3_probe.py` |
| E3 diff | `gpediag-compare` | `gpe_e3_compare.py` |
| E3b-1 GNVS probe | `gpediag-probe-gnvs` | `e3b_gnvs_probe.py` |
| E3b-2 GPIO probe | `gpediag-probe-gpio` | `e3b2_readonly_probe.py` |
| E3b-3 consolidated | `gpediag-probe-all` | `e3b3_readonly_probe.py` |
| macOS verifier | `gpe-verify` | `verify_gpe_fix.sh` |
| Layer-1 candidate | `SSDT-G83HR-E4INI` | unchanged |

If a Python distribution is ever created, use `gpediag` and keep the scripts importable
without side effects. Do not package now: the value is the protocol and the data, and
packaging would invite `pip install` use on the wrong hardware.

### 4.3 What a public `tools/README.md` must say first

> These tools were written for one Dynabook G83/HR (A010D/0001, BIOS 8.60, DSDT
> `b97a49fa…b44c`). They are not a generic GPE diagnostic kit. Read `tools/SAFETY.md`
> and `docs/tools/HARDWARE-MATRIX.md` before running anything. Several tools read
> physical memory as root; one writes a hardware register at boot.

---

## 5. Missing documentation

Priority: **P0** = needed before any new tool is published; **P1** = needed for correct
use; **P2** = quality.

| Pri | Document | Why it is missing / what it must contain |
|---|---|---|
| P0 | `tools/SAFETY.md` | No single place states read-only vs writes-hardware, root, `iomem=relaxed`, `/dev/mem` caveats, "do not run on another board". |
| P0 | `docs/tools/SANITIZE-OUTPUT.md` | `linux-gpe-diag.sh` collects serials, UUIDs, USB serials, and full OEM ACPI tables; users will otherwise publish the bundle. |
| P0 | `docs/tools/AUDIT-STATUS.md` | E3b PASS, E3b-2 residual, E3b-3 F PASS vs `UNAUDITED` header are only in `audits/` and `phase4/`; tool readers will not find them. |
| P1 | `docs/tools/README.md` | No per-tool argument reference; `--help` exists but defaults are wrong (`<LINUX_OUT>`). |
| P1 | `docs/tools/HARDWARE-MATRIX.md` | Board, BIOS, DSDT hash, `LPCB`, `INT34C5`, kernel, pinctrl driver, `iomem=relaxed`. E3 silently assumes all of them. |
| P1 | `docs/tools/OUTPUT-SCHEMAS.md` | `e3.json` has no schema string; `e3b*.json` have `schema` but no field docs. |
| P1 | `experiments/e3b2/README.md` | e3b2 has no README (`e3b3` has one but it does not mention the audit status); only the parent `experiments/README.md` gives an overview. |
| P1 | `scripts/README.md` | Build/check tools are only described in `src/tools/README.md`. |
| P2 | SPDX headers in every script | Root `LICENSE`/`LICENSE-DOCS.md` cover the repo, but files do not state their license or safety class. |
| P2 | `docs/tools/FAILURE-MODES.md` | What happens on DSDT mismatch, missing `/dev/mem`, Secure Boot lockdown, `iomem=relaxed` absent, wrong pinctrl driver. Some are in code messages only. |
| P2 | `docs/tools/GLOSSARY.md` | GNVS/PNVA/SANV, PSW2, GPP_E_4, ISME, GEN/STS, LPCB, PADBAR, MISCCFG. |

---

## 6. Risky tools (ranked)

| # | Tool | Class | Why | Required public warning |
|---|---|---|---|---|
| 1 | `LIVE/Tools/verify_gpe_fix.sh` | credential | Literal sudo password at line 39 | **Do not publish until the secret is removed and rotated.** Then: "prompts for sudo; read-only telemetry". |
| 2 | `REPO/_internal/phase8_install_probe.sh` | writes config | Modifies ESP `config.plist`, copies AML, mounts ESP read-write | "Modifies your boot configuration. Back up the ESP. Single-use experiment." |
| 3 | `LIVE/Tools/apply_l6fmask.sh` + `revert_l6fmask.sh` | writes config + hardware | Enables `_L6F`→`XL6F` patch and a GPE0_EN-writing SSDT | "Superseded failed experiment. Do not run." (best: exclude) |
| 4 | `LIVE/Tools/install_internal_efi.sh` | writes ESP | Full EFI tree copy onto internal disk | "Destructive; can make the machine unbootable." (exclude) |
| 5 | `src/acpi/SSDT-G83HR-E4INI.dsl` | writes hardware | MMIO RMW at boot | "EXPERIMENTAL, single unit; do not deploy on another unit." |
| 6 | `SD/gpe_e3_probe.py` | privileged reads | Hardcoded bases, no DSDT gate, MMIO reads possible | "BIOS 8.60 only; verify DSDT hash first; may read device registers on other hardware." |
| 7 | `SD/linux-gpe-diag.sh` | privacy + kernel state | Full ACPI tables and serials in output; `modprobe`; debugfs | "Sanitize the bundle before sharing; contains OEM firmware tables and device identifiers." |
| 8 | `e3b2` / `e3b3` | privileged reads | `/dev/mem`, `/dev/port`, root | "Read-only, but root-only; use a disposable Linux medium; do not run on a production install." |
| 9 | `gpe_sampler.py` / `gpe_e3_probe.py` | path traversal as root | Unvalidated `--label` | "Use fixed labels; do not pass untrusted `--label`." |
| 10 | `SD/thunder-research/scripts/ctl.py` | network service | Unauthenticated job server on `0.0.0.0` | Do not publish (excluded). |
| 11 | `scripts/publish.sh` | remote state | Creates a public GitHub repo, pushes tags | "Maintainer-only; no dry-run." |
| 12 | `LIVE/Tools/enable_wex_internal.sh` | third-party kext | Installs WhateverXe into the ESP | Exclude (scope + redistribution). |

Not risky: `gpe_e3_compare.py`, `check_candidate.py`, `normalize_build.py`,
`simulate_guard.py`, `redact.py`, `verify_manifest.py` (offline/file-only).

---

## 7. Tools that must not be published as-is

1. `LIVE/Tools/verify_gpe_fix.sh` — credential in source. **Block.**
2. `REPO/_internal/phase8_install_probe.sh` — hardcoded home/device/backup; publish only
   as a parameterized template with a mount trap.
3. `LIVE/Tools/apply_l6fmask.sh`, `revert_l6fmask.sh` — failed experiment that writes the
   ESP and enables a hardware-write SSDT. A write-up is enough.
4. `LIVE/Tools/install_internal_efi.sh` — full EFI copy; boot-brick risk.
5. `LIVE/Tools/enable_wex_internal.sh` — third-party kext; out of scope.
6. `SD/thunder-research/scripts/ctl.py` — unauthenticated remote job execution.
7. `SD/thunder-research/scripts/gen_type.py` — `/dev/hidg0` input injection; out of scope.
8. `SD/e2e3-20261128-082059/tools/run_bc.sh` — hardcoded `/root` paths; superseded.
9. `SD/phase4/scripts/e3b3_readonly_probe.py` — duplicate; publish one canonical copy.
10. `BACKUP/scripts/phase8_install_probe.sh` — duplicate of (2); backup README says do not
    publish the directory.

`gpe_e3_probe.py` is already public, so it is not in this list; it needs a DSDT gate and
a model-specific banner, not withdrawal. Withdrawing it would lose the E3 method that
produced the accepted evidence.

---

## 8. Defects in already-published copies

### 8.1 `<LINUX_OUT>` is an executable default, not just a redaction (P1)

Publication replaced `/root/gpe-results` with the literal string `<LINUX_OUT>` in four
files:

- `experiments/e2-e3/scripts/gpe_sampler.py:134`
- `experiments/e2-e3/scripts/gpe_e3_probe.py:335`
- `experiments/e3b2/e3b2_readonly_probe.py:440`
- `experiments/e3b3/e3b3_readonly_probe.py:1554`

If `--outdir` is omitted, the script creates a directory literally named `<LINUX_OUT>`
under the current directory (POSIX allows `<` and `>`). It does not fail; it silently
writes to a surprising place. Fix: make `--outdir` required, or default to
`./gpe-results`, and keep `<LINUX_OUT>` only in prose/examples.

### 8.2 Unvalidated `--label` path traversal (P1)

`gpe_sampler.py:131,140-141` and `gpe_e3_probe.py:334,341-342` accept any `--label` and
join it into the output path. Run as root, `--label ../..<ESP>/EFI/OC` writes
`samples.csv`/`e3.json` into the ESP. `e3b2` already validates `--phase` with
`[A-Za-z0-9._-]+` (`e3b2_readonly_probe.py:435-436`); apply the same rule.

### 8.3 E3 has no hardware-identity gate (P1)

`gpe_e3_probe.py` documents the expected DSDT hash in its docstring (line 15) but never
reads or verifies it. The physical bases are constants (lines 33-38) and `check_addr()`
accepts any non-System-RAM address (lines 232-243). E3b/E3b-2/E3b-3 all refuse on a hash
mismatch; E3 does not. Add the same gate, or fail unless `--i-know-this-is-bios-8.60` is
passed.

### 8.4 E3b-2 exact `/dev` gap (P2, known)

`e3b2_readonly_probe.py:444-451` checks `"/dev/" in low`, so the exact path `/dev` is not
rejected. It is a narrow name-based gap: it requires the operator to pass `--outdir /dev`.
The published copy still has it. Fix: compare `low == "/dev"` or use an allowlist. The
guard is also mount-unaware (an ESP at `/mnt/esp` is not detected); document
"use a new absolute directory, not a mount point".

### 8.5 E3b-3 status contradiction (P2)

`e3b3_readonly_probe.py:5-9` says `STATUS: UNAUDITED DESIGN ARTIFACT` and "do not run".
`phase4/F-redteam.md` ends with **FINAL: PASS** for the read-only one-boot scope;
`audits/SCRIPT-AUDIT-STATUS-phase4.md` explains that the header was intentionally frozen
to preserve the approved SHA256 `faf81fd7…`. A public reader sees only the header.
Fix: add `docs/tools/AUDIT-STATUS.md` and a note in `experiments/e3b3/README.md`; do not
edit the script.

### 8.6 Private default paths (P2)

- `scripts/build.sh:7-10` — `$HOME/Documents/Hackintosh-Diagnostics/Tools/acpica/...`
- `scripts/check_namespace.py:20-24` — `Path.home()/Documents/Hackintosh-Diagnostics-ARCHIVE/...`

Both fail on any other machine. Replace with “not found; set IASL/--acpi-dir” only
(the error text already exists), or default to `PATH`/`None`.

### 8.7 `publish.sh` has no dry-run (P2)

`scripts/publish.sh:1-12` creates a **public** repository and pushes all tags. It refuses
an existing repo and a mismatched owner, which is good. Add `--dry-run` and a typed
confirmation; document it as maintainer-only.

### 8.8 Duplicate artefacts (P3)

- `SD/phase4/scripts/e3b3_readonly_probe.py` = `SD/e3b3_readonly_probe.py`.
- `SD/e2e3-20261128-082059/tools/` holds byte-identical copies of the four root E2/E3
  probes (verified by SHA256) plus `run_bc.sh`; publish the root/`experiments` copies only.
- `LIVE/Tools/` holds byte-identical working copies of the four E2/E3 probes and
  `linux-gpe-diag.sh`; it also holds the credential-bearing `verify_gpe_fix.sh`, so never
  publish `Tools/` wholesale.
- `BACKUP/scripts/phase8_install_probe.sh` = `REPO/_internal/phase8_install_probe.sh`.
Publish one of each; the duplicates add drift risk.

---

## 9. License and header status

| Group | License evidence | Gap |
|---|---|---|
| Repo code (`scripts/`, `tests/`, `src/acpi/`, `manifests/`) | `REPO/LICENSE` (MIT); `LICENSE-DOCS.md` for docs | No SPDX/copyright line in files |
| `experiments/**` code | `REPO/experiments/LICENSE` (MIT, scoped to probe/sampler scripts) + root `LICENSE` | No per-file header |
| SD archive tools | No license file in `SD-gpe-diag/` | None declared; MIT is only proposed by the repo when republished |
| SSDTs | `REPO/LICENSE` (MIT) | Header comment exists but no SPDX |
| Live `Tools/*` | No license file | Not published; do not publish |
| Third-party invoked | iasl/ACPICA, OpenCore/ocvalidate, WhateverXe, pciutils, dmidecode | Not bundled; `NOTICE.md` covers OpenCore/ACPICA references only |

Recommendation: add one line to each public script:

```text
SPDX-License-Identifier: MIT
Copyright (c) 2026 Dynabook G83/HR ACPI Fix contributors
```

For `linux-gpe-diag.sh`, add the same before publishing. For any excerpt of upstream
method, keep the `NOTICE.md` attribution; do not relicense upstream code.

---

## 10. Portability

| Dimension | Reality |
|---|---|
| OS | Linux for all GPE probes; macOS for `verify_gpe_fix.sh` |
| Arch | x86_64 (`/dev/port`, `INT34C5`, PCH GPE0); ARM Linux will not work |
| Kernel | Tested on SystemRescue 6.18.60-1-lts; needs `iomem=relaxed` for `/dev/mem` |
| Firmware | BIOS 8.60, DSDT `b97a49fa…b44c`, LPCB `0xFD000000`, `PCHS=2` |
| Reader device | `gpe_e2_three_phase.sh` assumes `/dev/mmcblk0`; USB readers differ |
| Python | 3.6+ (f-strings, `datetime.timezone`); stdlib only |
| Shell | Bash for most (`local`, `<<<`, arrays); `run_bc.sh` is POSIX sh |
| macOS verifier | Needs `AppleACPIPlatformExpert` statistics and `spindump`; not portable to Linux |
| Packaging | None; scripts are standalone files with sibling dependencies |

---

## 11. Required warning text (copy-paste)

Put this at the top of `tools/SAFETY.md` and link it from every tool page:

```text
WARNING — PRIVILEGED HARDWARE DIAGNOSTICS

These tools were written for one Dynabook G83/HR (A010D/0001, BIOS 8.60,
DSDT b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c).
They are not a general fix and not a generic GPE kit.

- Most probes run as root and read physical memory (/dev/mem) or I/O ports
  (/dev/port). Reads of MMIO can have side effects even without a write.
- Do not run them on a machine you cannot afford to lose. Use a disposable
  Linux medium, not a production install.
- Do not run E3/E3b on different firmware: the physical addresses and GPIO
  tables are board-specific. E3 has no DSDT hash gate.
- Do not publish a raw output bundle. It can contain system/board/disk/USB
  serials, UUIDs, and full OEM ACPI tables. Sanitize first.
- The Layer-1 SSDT writes GPI_GPE_EN at boot. It is EXPERIMENTAL and was
  validated on one unit only. Do not deploy it on another unit.
- Tools that modify the ESP or config.plist are not part of the read-only set.
  Back up the ESP and know how to mount it read-only before starting.
```

Per-tool one-liners for `tools/README.md`:

| Tool | One-line warning |
|---|---|
| `gpe_sampler.py` | Reads sysfs counters only; fixed labels; root not required for the counters but the E2 wrapper needs root. |
| `gpe_e2_three_phase.sh` | Unmounts and physically removes the SD card; `/dev/mmcblk0` only. |
| `gpe_e3_probe.py` | BIOS 8.60 only; root `/dev/mem`; no DSDT gate; can read MMIO on other hardware. |
| `gpe_e3_compare.py` | Offline JSON only; verdict is heuristic. |
| `linux-gpe-diag.sh` | Loads `acpi_debugger`/`ec_sys`, mounts debugfs, and collects serials + full OEM ACPI tables. |
| `e3b_gnvs_probe.py` | Design artefact, never executed; DSDT-gated; `--plan-only` avoids `/dev/mem`. |
| `e3b2_readonly_probe.py` | DSDT-gated; do not use `--outdir /dev`; one read-only run only. |
| `e3b3_readonly_probe.py` | DSDT-gated; header says UNAUDITED but F audit says PASS; one boot only. |
| `SSDT-G83HR-E4INI` | Writes hardware at boot; single unit; do not deploy elsewhere. |
| `SSDT-P8PROBE` | Namespace-only probe; remove after the experiment. |

---

## 12. Limitations of this audit

- No hardware execution and no `/dev/mem`/`/dev/port` read. All safety claims are from
  code reading plus cited prior audits.
- `e3b3_readonly_probe.py` is 1885 lines; I read the header, safety model, readers,
  outdir guard, plan-only path, and the cited audit, not every decoder branch.
- `iasl` was not run; build reproducibility of the AML was not re-verified. The committed
  `build/` artefacts and their hashes were not re-derived.
- The credential finding is limited to `Tools/*.sh` in the live tree and the archive
  snapshot; I did not scan every archive file for secrets (other agents cover archive-wide
  secret scanning).
- Runtime claims about macOS `_INI` ordering and IOACPIPlane come from
  `experiments/phase8-zero-write-probe/README.md` and are single-unit observations.
- `linux-gpe-diag.sh` has never been executed in this audit; its `acpidbg` object list
  and `setpci` reads are inferred from the code, not observed.
