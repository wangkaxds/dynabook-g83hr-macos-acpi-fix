# Data directory

Derived machine-readable tables from the Linux read-only captures:

| File | Rows | What |
|---|---:|---|
| `linux/gpe-snapshot.csv` | 137 | `item,count,flags` for GPE/fixed-event snapshot |
| `linux/gpe-samples.csv` | 5 | gpe6F/gpe6E samples during the initial capture |
| `linux/storm-timeline.csv` | 240 | 1 Hz storm timeline (gpe6F/gpe6E/SCI) |
| `linux/long-timeline.csv` | 176 | Longer post-storm timeline |

Source: `research/thunder/raw/linux/` (redacted). The private archive retains
the original per-GPE files. See `docs/DATA-INDEX.md` for conditions/caveats.
