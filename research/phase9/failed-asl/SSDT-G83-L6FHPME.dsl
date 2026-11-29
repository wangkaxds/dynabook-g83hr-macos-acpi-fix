/* PHASE 9 ARCHIVE — historical design; DO NOT INSTALL. See README.md. */
/*
 * SSDT-G83-L6FHPME v2: clear PCIe root-port PME on GPE 0x6F.
 *
 * The firmware _L6F handler services GPIO/Thunderbolt sources but never calls
 * the root-port HPME() methods, so a PCIe PME routed to GPE 0x6F stays
 * asserted and storms.  The original _L6F is renamed to XL6F by an ACPI patch;
 * this handler chains it and then walks the root ports with HPME(), which
 * clears PMSX in the port's PCIe config space.  Only HPME() is called: _L69 is
 * avoided because it references PC01/TRP* objects that do not exist on this
 * firmware and floods AE_NOT_FOUND.
 */
DefinitionBlock ("", "SSDT", 2, "G83FIX", "L6FHPME", 0x00000002)
{
    External (\_GPE, DeviceObj)
    External (\_GPE.XL6F, MethodObj)

    External (\_SB.PC00.RP01, DeviceObj)
    External (\_SB.PC00.RP01.HPME, MethodObj)
    External (\_SB.PC00.RP02, DeviceObj)
    External (\_SB.PC00.RP02.HPME, MethodObj)
    External (\_SB.PC00.RP03, DeviceObj)
    External (\_SB.PC00.RP03.HPME, MethodObj)
    External (\_SB.PC00.RP04, DeviceObj)
    External (\_SB.PC00.RP04.HPME, MethodObj)
    External (\_SB.PC00.RP05, DeviceObj)
    External (\_SB.PC00.RP05.HPME, MethodObj)
    External (\_SB.PC00.RP06, DeviceObj)
    External (\_SB.PC00.RP06.HPME, MethodObj)
    External (\_SB.PC00.RP07, DeviceObj)
    External (\_SB.PC00.RP07.HPME, MethodObj)
    External (\_SB.PC00.RP08, DeviceObj)
    External (\_SB.PC00.RP08.HPME, MethodObj)

    Scope (\_GPE)
    {
        Method (_L6F, 0, NotSerialized)
        {
            XL6F ()

            If (CondRefOf (\_SB.PC00.RP01.HPME)) { \_SB.PC00.RP01.HPME () }
            If (CondRefOf (\_SB.PC00.RP02.HPME)) { \_SB.PC00.RP02.HPME () }
            If (CondRefOf (\_SB.PC00.RP03.HPME)) { \_SB.PC00.RP03.HPME () }
            If (CondRefOf (\_SB.PC00.RP04.HPME)) { \_SB.PC00.RP04.HPME () }
            If (CondRefOf (\_SB.PC00.RP05.HPME)) { \_SB.PC00.RP05.HPME () }
            If (CondRefOf (\_SB.PC00.RP06.HPME)) { \_SB.PC00.RP06.HPME () }
            If (CondRefOf (\_SB.PC00.RP07.HPME)) { \_SB.PC00.RP07.HPME () }
            If (CondRefOf (\_SB.PC00.RP08.HPME)) { \_SB.PC00.RP08.HPME () }
        }
    }
}
