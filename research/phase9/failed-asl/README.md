# Failed/abandoned ASL designs

These four SSDTs are kept to show **why** the project ended at the E4-only
Layer 1 mask. They are historical designs, **not deployed**, and **must not be
installed**:

| File | Idea | Why it was not used |
|---|---|---|
| `SSDT-G83-GEN0.dsl` | clear `PSW2` GEN as a “precise” fix | PSW2 is not E4; old design was a no-op/regression risk |
| `SSDT-G83-GPEMASK.dsl` | mask the whole shared GPE 0x6F | broad mask; loses other 0x6F events |
| `SSDT-G83-L6FMASK.dsl` | runtime mask of 0x6F via `_L6F` | defines `_L6F`; conflicts with OEM; PCH EN is re-enabled by ACPICA |
| `SSDT-G83-L6FHPME.dsl` | chain `_L6F` to HPME clearing | defines `_L6F`; changes shared handling; disabled |

Why keep them: the negative results are part of the research record. The
current conservative baseline is C; the experimental Layer 1/2a is in
`src/acpi/` and `docs/architecture/`. Do not deploy any file from this folder.
