# Release-notes errata

Do not rewrite published tags or git history. This page corrects the changelog
text against the tagged artifacts.

## `v0.1.0-alpha.1` (Phase 7)

| Item | Changelog said | Tag artifact |
|---|---:|---:|
| Candidate AML | 778 B | **768 B** |
| Static checks | 39 | **41** |
| Logic model | 25 | **23** |

The alpha.1 tag is the source of truth for that release.

## `v0.1.0-alpha.2` (Phase 8)

| Item | Changelog said | Tag artifact |
|---|---:|---:|
| Candidate AML | 1071 B | **1071 B** |
| Static checks | 41 | **41** |
| Logic model | 25 | **25** |

The model changed from **23 to 25 cases** between alpha.1 and alpha.2; alpha.2
should not be described as “25/25 unchanged”. The alpha.2 tag is the source of
truth for that release.

## Current `main` / Phase 9

Phase 9 adds research data/tools/docs; it does **not** change the alpha.2
hardware result or its limits. The current build remains 1071 B, 41/41, 25/25.
