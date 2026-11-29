# Historical agent prompts and briefs

These are the shared briefs/prompts used to coordinate the project's research
agents. They are published for method transparency: they show what was asked,
what constraints were imposed, and how the read-only/write boundary was
enforced.

**They are historical context, not instructions to run on hardware.** Several
of them explicitly forbid writes, reboots, EFI/config changes, or third-party
code execution. Do not "execute" a prompt by deploying anything.

Files:

| File | Use |
|---|---|
| `PHASE3-BRIEF.md` | Phase 3 shared brief (A–J), read-only macOS research |
| `PHASE4-BRIEF.md` | Phase 4 Stage-0 closeout / precise-fix research |
| `PHASE5-BRIEF.md` | Phase 5 evidence audit, causal closure, design |
| `E3B-ROUND2-BRIEF.md` | E3b round-2 shared brief |
| `E3B-DSH-GO-PROMPT.md` | phone-side read-only Linux experiment prompt |
| `DSH-GO-PROMPT-STAGE2.md` | Stage-2 one-boot read-only Linux prompt |

Paths and device names were redacted; the raw archive retains the originals.
For the current safety rules, read `docs/RESEARCH-METHOD.md` and
`docs/recovery/ROLLBACK.md`.
