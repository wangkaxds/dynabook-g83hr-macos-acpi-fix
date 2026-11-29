/* PHASE 9 ARCHIVE — historical design; DO NOT INSTALL. See README.md. */
/*
 * SSDT-G83-GPEMASK: mask ACPI GPE 0x6F at boot on this Dynabook G83.
 *
 * FADT: GPE0 block = 0x1860, length 0x20.
 * GPE 0x6F (111) -> byte 13, bit 7 -> enable register at 0x1860 + 0x10 + 13 = 0x187D.
 *
 * The firmware leaves GPE 0x6F enabled for a PCIe/GPIO wake source that macOS
 * cannot clear (_L6F has no HPME path), causing a ~300 SCI/s storm.  Clearing
 * the enable bit during ACPI device initialisation stops the storm; the power
 * button and RTC wake paths are unaffected.
 */
DefinitionBlock ("", "SSDT", 2, "G83FIX", "GPEMASK", 0x00000001)
{
    Scope (\_SB)
    {
        Device (GPMK)
        {
            Name (_HID, "GABF001")
            Name (_UID, Zero)

            Method (_STA, 0, NotSerialized)
            {
                Return (0x0F)
            }

            OperationRegion (GPE0, SystemIO, 0x1860, 0x20)
            Field (GPE0, ByteAcc, NoLock, Preserve)
            {
                Offset (0x1D),
                GP6F,   8
            }

            Method (_INI, 0, NotSerialized)
            {
                And (GP6F, 0x7F, GP6F)
            }
        }
    }
}
