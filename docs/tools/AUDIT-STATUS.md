# Tool audit status

This page records what was independently audited, what changed in the public
copy, and what remains a risk. It is not a “safe to run anywhere” statement.

## Script audit status

| Script | Audit | Status | Notes |
|---|---|---|---|
| `experiments/e3b/e3b_gnvs_probe.py` | `audits/SCRIPT-AUDIT-e3b-Fv2.md` | PASS (read-only scope) | DSDT hash + `iomem=relaxed` gate |
| `experiments/e3b2/e3b2_readonly_probe.py` | `audits/SCRIPT-AUDIT-e3b2-Fv2.md` | PASS with one narrow gap | `/dev` exact path fixed in the public copy |
| `experiments/e3b3/e3b3_readonly_probe.py` | `phase4/F-redteam.md` | **FINAL: PASS** for one-boot read-only | Header still says `UNAUDITED`; frozen to keep the approved SHA256 |
| `experiments/e2-e3/scripts/gpe_e3_probe.py` | no independent script audit | **not audited** | Hardcoded BIOS 8.60 addresses; DSDT hash only in docstring |
| `experiments/e2-e3/scripts/gpe_sampler.py` | no independent script audit | **not audited** | Read-only sysfs sampler |
| `tools/linux/linux-gpe-diag.sh` | no independent script audit | **read-only by design, with side effects** | `modprobe`/debugfs/`acpidbg`; output contains PII/full ACPI |

## Public-copy changes (Phase 9)

The public copies were changed for safety/reproducibility; the archive
originals are untouched:

- `gpe_sampler.py`, `gpe_e3_probe.py`: `--outdir` default `./gpe-results`
  instead of the literal `<LINUX_OUT>`; `--label` is validated as
  `[A-Za-z0-9._-]+`.
- `e3b2_readonly_probe.py`: fallback `./gpe-results`; exact `--outdir /dev`
  rejected.
- `e3b3_readonly_probe.py`: fallback `./gpe-results`.
- `linux-gpe-diag.sh`: phone label is configurable (`PHONE_LABEL`); a warning
  header and a sanitizer were added.

## Excluded

- `Tools/verify_gpe_fix.sh` — contains a literal sudo password. It is not
  published. The owner must remove and rotate the credential.
- Third-party ACPICA/OpenCore/kext tools — not redistributed.

## Still open

- E3 has no enforced DSDT hash gate; do not run it on another board/BIOS.
- The E3b-2 guard is a name blocklist, not mount-aware.
- `linux-gpe-diag.sh` evaluates AML names via `acpidbg`; a control method could
  have side effects. Use only on a machine you own and after reviewing the list.
