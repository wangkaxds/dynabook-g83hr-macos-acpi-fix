# Tools index

All tools are research artifacts. Read [`SAFETY.md`](SAFETY.md) first. The
candidate build/test scripts live in `scripts/`, `tests/`, and `src/acpi/`;
this directory indexes the research/diagnostic tools and adds the tools that
were not previously public.

## Linux read-only probes

| Tool | Location | Safety | Notes |
|---|---|---|---|
| GPE sampler | `experiments/e2-e3/scripts/gpe_sampler.py` | R | 1 Hz `gpe6F`/`gpe6E`/SCI sampler |
| E3 GNVS/GPIO probe | `experiments/e2-e3/scripts/gpe_e3_probe.py` | R | **Hardcoded BIOS 8.60**; no enforced DSDT gate |
| E3 compare | `experiments/e2-e3/scripts/gpe_e3_compare.py` | R | A/B/C comparison |
| E3 three-phase driver | `experiments/e2-e3/scripts/gpe_e2_three_phase.sh` | R | Wrapper for E2/E3 |
| E3b GNVS probe | `experiments/e3b/e3b_gnvs_probe.py` | R | DSDT hash + `iomem=relaxed` gate |
| E3b-2 probe | `experiments/e3b2/e3b2_readonly_probe.py` | R | GNVS/PADCFG; `/dev` gap fixed in public copy |
| E3b-3 probe | `experiments/e3b3/e3b3_readonly_probe.py` | R | Consolidated one-boot probe; header label is provenance |
| One-boot diagnostic bundle | [`linux/linux-gpe-diag.sh`](linux/linux-gpe-diag.sh) | R+ | `modprobe` debugfs; output must be sanitized |
| Bundle sanitizer | [`linux/sanitize-gpe-bundle.py`](linux/sanitize-gpe-bundle.py) | R | Removes PII/full ACPI; review output |

## Research/phone helpers

| Tool | Location | Safety | Notes |
|---|---|---|---|
| HID typing helper | not published | C | Writes `/dev/hidg0`; archive only |
| Phone job/result bridge | not published | C | Opens TCP 4600/4601; archive only |

## ACPI/AML analysis

| Tool | Location | Safety | Notes |
|---|---|---|---|
| C2 AML helpers | [`acpi/c2/`](acpi/c2/) | R | Scan a decompiled DSDT/SSDT tree; no hardware access |

## macOS/OpenCore

| Tool | Location | Safety | Notes |
|---|---|---|---|
| Candidate build/static checks | `scripts/`, `tests/` | R | Offline only |
| Probe/SSDT install template | [`macos/phase8-install-probe.example.sh`](macos/phase8-install-probe.example.sh) | C | Parameterized; modifies an ESP; not for another unit |

## Not published

- `Tools/verify_gpe_fix.sh` — contains a literal sudo password; excluded.
  Remove/rotate the password in the private copy.
- Third-party ACPICA/OpenCore/kext tools — not redistributed; use upstream.
- Any tool that writes a register — only the reviewed SSDT source/AML is
  published, not a generic runner.
