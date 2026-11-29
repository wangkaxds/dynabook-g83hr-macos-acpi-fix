# Evidence levels used in this archive

Inherited from the Phase 1-6 briefs; do not upgrade a claim without new evidence.

| Level | Meaning in this project | Examples |
|---|---|---|
| **L1** | Directly observed in a raw file, register read, log line, or verified hash | `GPI_GPE_STS=0x14`, `PADCFG0=0x00080102`, CSV counters |
| **L2** | Source/spec + multi-source agreement, or a mechanism supported by several independent observations | 0x6F as Intel 2-tier master GPE; ACPICA dispatch loop |
| **L3** | Local inference or hypothesis without a direct trace/write test | GPP_E_4 board net identity; M1 vs M2; GEN write semantics |
| **L4** | Excluded, unsupported, or explicitly not verified | SD insertion as steady source; "PADCFGLOCK does not lock GEN" |

Additional status labels preserved from the source material:

- **VOID** — a manual label, not a machine state. The VOID fingerprint run is retained but
  is not used for conclusions.
- **NOT EXECUTED** — a design/plan that was never run. Execution of any write experiment was
  not authorized.
- **NO-GO** — a design or route that must not be deployed with the evidence available.
