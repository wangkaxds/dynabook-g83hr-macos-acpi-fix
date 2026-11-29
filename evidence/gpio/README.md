# GPIO/pinctrl raw captures (Linux, read-only)

From the E3b-3 one-boot read-only capture (`2026-11-28`, SystemRescue Linux):

- `pinctrl-INT34C5-00-pins.txt` — 277-pin dump, including pad configuration;
- `pinctrl-INT34C5-00-pinmux-pins.txt` — pinmux/ownership;
- `debugfs-gpio.txt` — debugfs GPIO summary (empty/limited on this boot).

The captures are read-only sysfs/debugfs output. They cover the Intel
`INT34C5` GPIO controller; the E4/E16 neighborhood is identified in
`research/phase5/C-gpio-routing-audit.md` and the consolidated
`research/phase9/ACPI-GPIO-CONSOLIDATED.md`.

They do **not** contain `GPI_GPE_STS`/`GPI_GPE_EN`; those were read through the
E3b/E3b-2 probe and are recorded in `experiments/` and `research/`.

Identifiers/paths were redacted. The raw files remain in the private archive.
