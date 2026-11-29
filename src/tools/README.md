# Tools

## Reading `E4RS` on macOS

`E4RS` is published through the `E4R0..E4R4` `_STA` oracle and read from
`IOACPIPlane` (Phase 8). It is **cached at enumeration**, not a live MMIO read;
it cannot show a later rewrite. See `evidence/phase8/PROBE-RESULT.md`,
`evidence/phase8/LAYER1-RESULT.md`, and `docs/architecture/LAYER1.md`.

## Build/check tools

The offline tools live in `scripts/`:

- `build.sh` — iasl compile, disassemble, static checks, logic model, hashes;
- `check_candidate.py` — ASL/AML static safety checks;
- `check_namespace.py` — OEM namespace collision precheck;
- `normalize_build.py` — remove absolute home paths from build artifacts;
- `simulate_guard.py` — logic model (in `tests/`).

Nothing here touches hardware. The research/diagnostic tools are indexed in
`docs/TOOLS-INDEX.md`.
