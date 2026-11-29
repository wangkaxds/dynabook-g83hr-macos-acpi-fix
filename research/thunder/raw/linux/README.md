# THUNDER Linux raw captures (redacted)

The original `raw/linux/` tree contained 154 files, including 128 per-GPE
`04_acpi_int/gpeXX` files of ~39 bytes each. To avoid duplicating the same
numbers in 128 files, the per-GPE snapshot is published as one machine-readable
table:

- `../../../data/linux/gpe-snapshot.csv` — `item,count,flags` (137 rows).

The other captures are kept as text: identity, `/proc/interrupts`, dmesg,
journal, wakeup, ACPI params, modules, PCI, GPE samples, SD, package list,
storm timeline, long timeline, lspci, PME/root-port.

The private archive retains the original per-GPE files and the unredacted
captures. MACs/UUIDs/emails/serials/home paths in these public copies were
replaced with placeholders.

Read `../CORRECTIONS.md` before citing the early notes.
