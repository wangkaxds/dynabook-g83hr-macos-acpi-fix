/* PHASE 9 ARCHIVE — historical design; DO NOT INSTALL. See README.md. */
/*
 * SSDT-G83-L6FMASK v3: runtime mask of GPE 0x6F.
 *
 * External evidence (Volumio / Dynabook G83/HU, ASUS ExpertBook, HP OMEN)
 * shows that disabling/masking GPE 0x6F stops the storm.  The firmware's
 * _L6F handler never disables its own GPE, so it re-fires forever.
 *
 * The original _L6F is renamed to XL6F by an ACPI patch.  This handler runs
 * the original logic, then clears the GPE0 enable bit for GPE 0x6F:
 *   GPE0 block = 0x1860, length 0x20 (FADT, SystemIO, byte access)
 *   enable registers at 0x1870..0x187F; GPE 0x6F -> 0x187D, bit 7.
 *
 * This is a diagnostic/runtime mask, not a firmware root fix: the physical
 * event source still exists and can be investigated separately.
 */
DefinitionBlock ("", "SSDT", 2, "G83FIX", "L6FMASK", 0x00000003)
{
    External (\_GPE, DeviceObj)
    External (\_GPE.XL6F, MethodObj)

    Scope (\_GPE)
    {
        OperationRegion (GPEK, SystemIO, 0x1860, 0x20)
        Field (GPEK, ByteAcc, NoLock, Preserve)
        {
            Offset (0x1D),
            G6FK,   8
        }

        Method (_L6F, 0, NotSerialized)
        {
            /* Mask the GPE before running the firmware handler: if XL6F
             * aborts on a missing object, the enable bit is already clear. */
            And (G6FK, 0x7F, G6FK)
            XL6F ()
        }
    }
}
