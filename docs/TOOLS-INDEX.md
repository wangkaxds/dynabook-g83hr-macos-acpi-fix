# Tools index

Safety classes: **R** read-only, **R+** read-only with kernel side effects,
**C** config/device write, **W** hardware register write (not published as a
runner). Read [`../tools/SAFETY.md`](../tools/SAFETY.md) before use.

| Tool | Path | Class | Audit | Notes |
|---|---|---|---|---|
| GPE sampler | `experiments/e2-e3/scripts/gpe_sampler.py` | R | not independently audited | 1 Hz sysfs sampler; `--label` validated |
| E3 GNVS/GPIO probe | `experiments/e2-e3/scripts/gpe_e3_probe.py` | R | not independently audited | **Hardcoded BIOS 8.60**; no enforced DSDT gate |
| E3 compare | `experiments/e2-e3/scripts/gpe_e3_compare.py` | R | not audited | A/B/C comparison |
| E2/E3 driver | `experiments/e2-e3/scripts/gpe_e2_three_phase.sh` | R | not audited | Wrapper; read the handoff |
| E3b GNVS probe | `experiments/e3b/e3b_gnvs_probe.py` | R | PASS (F v2) | DSDT hash + `iomem=relaxed` gate |
| E3b-2 probe | `experiments/e3b2/e3b2_readonly_probe.py` | R | PASS with narrow gap | `/dev` fixed in public copy |
| E3b-3 probe | `experiments/e3b3/e3b3_readonly_probe.py` | R | FINAL PASS (one-boot) | Header `UNAUDITED` is provenance |
| One-boot bundle | `tools/linux/linux-gpe-diag.sh` | R+ | not audited | `modprobe`/debugfs/`acpidbg`; output must be sanitized |
| Bundle sanitizer | `tools/linux/sanitize-gpe-bundle.py` | R | new | Removes PII/full ACPI; review output |
| C2 AML helpers | `tools/acpi/c2/` | R | offline | Scan a decompiled DSDT/SSDT tree |
| HID typing helper | not published | C | — | Security/risk review; archive only |
| Phone job bridge | not published | C | — | Opens TCP 4600/4601; archive only |
| ESP install template | `tools/macos/phase8-install-probe.example.sh` | C | new | Backs up config, copies AML; **does not edit plist** |
| Build | `scripts/build.sh` | R | reproducible | iasl 20260930; output hash checked |
| Static checks | `scripts/check_candidate.py` | R | 41/41 | Offline |
| Logic model | `tests/simulate_guard.py` | R | 25/25 | Offline |
| Namespace precheck | `scripts/check_namespace.py` | R | needs OEM tables | Offline |

## Excluded

- `Tools/verify_gpe_fix.sh` — contains a literal sudo password; not published.
  Remove/rotate the credential.
- Third-party ACPICA/OpenCore/kext tools — use upstream; not redistributed.
- Any generic register writer — only reviewed SSDT source/AML is published.

See [`tools/AUDIT-STATUS.md`](tools/AUDIT-STATUS.md) for the detailed audit
status and public-copy changes.
