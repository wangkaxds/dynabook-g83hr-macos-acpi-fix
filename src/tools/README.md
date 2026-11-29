# Tools

No user-space macOS ACPI namespace reader is included yet.

The candidate writes its result code to `\_SB.E4RS`. Reading that from macOS is
an open problem (see `agents/E-TEST-AND-RECOVERY.md` and
`docs/architecture/LAYER1.md`). Options under consideration:

- a signed helper that evaluates an ACPI method (not implemented);
- an OpenCore debug log path;
- an agreed proxy (e.g. a later readback tool after a separately authorized
  boot).

The build/check tools live in `scripts/`:

- `build.sh` — iasl compile, disassemble, static checks, logic model, hashes;
- `check_candidate.py` — ASL/AML static safety checks;
- `check_namespace.py` — OEM namespace collision precheck;
- `normalize_build.py` — remove absolute home paths from build artifacts;
- `simulate_guard.py` — logic model (in `tests/`).

Nothing here touches hardware.
