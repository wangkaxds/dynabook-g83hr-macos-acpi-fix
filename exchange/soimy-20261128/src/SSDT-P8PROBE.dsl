/*
 * SSDT-P8PROBE — Phase 8 zero-hardware-write _STA oracle probe
 *
 * Purpose: prove that (a) an OpenCore-added SSDT loads, (b) ACPI _INI executes,
 * and (c) _STA values are published to macOS IOACPIPlane.
 *
 * This table performs NO MMIO/port access. The only write is to the ACPI
 * namespace name \_SB.P8RS.
 *
 * Expected if _INI runs before the _STA evaluations:
 *   P8B0=15 P8B1=11 P8B2=15 P8B3=11 P8B4=15   (P8RS = 0x15)
 * If _INI does not run before _STA: all P8B*=11.
 * P8C0/P8C1 test whether arbitrary _STA values 0x09/0x0A are published.
 */
DefinitionBlock ("", "SSDT", 2, "P8PRB", "P8PROBE", 0x00000001)
{
    Scope (\_SB)
    {
        Name (P8RS, Zero)

        Device (P8A0)
        {
            Name (_HID, "PBT00F0")
            Name (_UID, Zero)

            Method (_STA, 0, NotSerialized)
            {
                Return (0x0F)
            }

            Method (_INI, 0, Serialized)
            {
                If (_OSI ("Darwin"))
                {
                    Store (0x15, \_SB.P8RS)
                }
            }
        }

        Device (P8B0)
        {
            Name (_HID, "PBT0000")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.P8RS, 0x01), 0x01)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (P8B1)
        {
            Name (_HID, "PBT0001")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.P8RS, 0x02), 0x02)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (P8B2)
        {
            Name (_HID, "PBT0002")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.P8RS, 0x04), 0x04)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (P8B3)
        {
            Name (_HID, "PBT0003")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.P8RS, 0x08), 0x08)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (P8B4)
        {
            Name (_HID, "PBT0004")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.P8RS, 0x10), 0x10)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (P8C0)
        {
            Name (_HID, "PBT00C0")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized) { Return (0x09) }
        }

        Device (P8C1)
        {
            Name (_HID, "PBT00C1")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized) { Return (0x0A) }
        }
    }
}
