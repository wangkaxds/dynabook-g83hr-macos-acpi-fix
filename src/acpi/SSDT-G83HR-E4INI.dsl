/*
 * SSDT-G83HR-E4INI — Darwin-only, E4-only GPI_GPE_EN mask (Layer 1 candidate)
 *
 * Target: Dynabook G83/HR, A010D/0001, BIOS 8.60, Tiger Lake-LP.
 * Purpose: clear GPI_GPE_EN bit4 (GPP_E_4) before ACPICA enables GPE 0x6F,
 *          while preserving bit16 (GPP_E_16) and every other bit.
 *
 * STATUS: EXPERIMENTAL — single-unit hardware-validated (2026-11-28).
 *         Not for other units; not long-term validated.
 *
 * Observation: E4MK._INI stores E4G0's return code in \_SB.E4RS.
 * E4R0..E4R4 are present (0x0F) when the matching bit of E4RS is set,
 * 0x0B (present/enabled/functioning/not shown) otherwise. Code = sum(1<<n) over readers returning 0x0F.
 * All five present (0x1F) means E4RS is still 0xFFFF: E4MK._INI did
 * not run before the readers, so the oracle is invalid.
 *
 * Design constraints:
 *  - Does NOT define _L6F, _PRW, _WAK or _PTS.
 *  - Does NOT write PCH GPE0_EN (0x187D) or any shared-GPE register.
 *  - Does NOT touch E16 (bit16 must be read back unchanged).
 *  - Fails closed: any guard failure returns a code and performs no write.
 *  - The only write is a 32-bit RMW of GPI_GPE_EN at LPCB+0x6A016C.
 *
 * Inherited facts (see research/phase5):
 *  - E4: PADCFG0=0x00080102, PADCFG1=0x30, PMODE=0, level, SCI, RX=1.
 *  - E16: PADCFG0=0x02080100, edge, SCI, STS16=0, GEN16=1.
 *  - GPI_GPE_STS=0x14 (bit4=1), GPI_GPE_EN=0x10010 (bit4=1, bit16=1).
 *  - LPCB=0xFD000000, PADBAR=0x700, GPIO community at LPCB+0x6A0000.
 *
 * Return codes (E4RS):
 *  0x00 success (bit4 cleared, bit16 preserved, readback verified)
 *  0x01 bad argument
 *  0x02 wrong pad (only 0x000E0004 accepted)
 *  0x03 LPCB zero / 0xFFFFFFFF
 *  0x04 LPCB != 0xFD000000
 *  0x05 PADBAR low16 != 0x700
 *  0x06 PADCFG0 identity mask mismatch
 *  0x07 PADCFGLOCK bit4 set (GEN is read-only)
 *  0x08 GEN bit4 already 0
 *  0x09 GEN bit4 readback still 1 (write did not take)
 *  0x0A any other dword change (bit4 may be 0 or 1); no retry, no restore
 *  0x0B GEN read invalid (0 or 0xFFFFFFFF)
 *  0x0C HOSTSW_OWN bit4 != 0 (pad no longer ACPI-owned)
 *  0x0D PCHS != PCHL (unexpected PCH table selection)
 *  0x0E MISCCFG routes GPP_E direct (0xC in DW0/1/2); GEN.bit4 is not the 0x6F gate
 *  0x0F _OSI("Darwin") false (refuse to touch hardware on another OS)
 *  0x10 MISCCFG read is 0/0xFFFFFFFF (cannot prove the pad is not direct)
 *  0x11 PADCFGLOCK read is 0/0xFFFFFFFF (cannot prove GEN is unlocked)
 *  0x12 HOSTSW_OWN read is 0/0xFFFFFFFF (cannot prove ACPI ownership)
 */
DefinitionBlock ("", "SSDT", 2, "G83HR", "E4INI", 0x00000001)
{
    External (\LPCB, FieldUnitObj)
    External (\PCHS, FieldUnitObj)
    External (\PCHL, IntObj)

    Scope (\_SB)
    {
        Name (E4RS, 0xFFFF)

        /*
         * E4G0: clear GPI_GPE_EN bit4 for GPP_E_4 only.
         * Serialized: prevents concurrent AML calls; does NOT protect against
         * firmware/OS writers (documented race).
         */
        Method (E4G0, 1, Serialized)
        {
            /* Defense in depth: refuse to write if the SSDT is loaded on a non-Darwin OS. */
            If (LNot (_OSI ("Darwin")))
            {
                Return (0x0F)
            }

            /* Only GPP_E_4 (group 14, pin 4) is accepted. */
            If (LNotEqual (Arg0, 0x000E0004))
            {
                Return (0x02)
            }

            /* Firmware-populated ACPI PM base; must be the expected TGL-LP value. */
            If (LOr (LEqual (\LPCB, Zero), LEqual (\LPCB, 0xFFFFFFFF)))
            {
                Return (0x03)
            }
            If (LNotEqual (\LPCB, 0xFD000000))
            {
                Return (0x04)
            }
            If (LNotEqual (\PCHS, \PCHL))
            {
                Return (0x0D)
            }

            /* Method-local regions: no load-time address evaluation. */
            OperationRegion (E4PB, SystemMemory, Add (\LPCB, 0x006A000C), 0x04)
            Field (E4PB, DWordAcc, NoLock, Preserve)
            {
                PBR,    32
            }

            OperationRegion (E4LK, SystemMemory, Add (\LPCB, 0x006A0098), 0x04)
            Field (E4LK, DWordAcc, NoLock, Preserve)
            {
                LOK,    32
            }

            OperationRegion (E4MC, SystemMemory, Add (\LPCB, 0x006A0010), 0x04)
            Field (E4MC, DWordAcc, NoLock, Preserve)
            {
                MCC,    32
            }

            OperationRegion (E4HS, SystemMemory, Add (\LPCB, 0x006A00BC), 0x04)
            Field (E4HS, DWordAcc, NoLock, Preserve)
            {
                HSW,    32
            }

            OperationRegion (E4CF, SystemMemory, Add (\LPCB, 0x006A0AB0), 0x04)
            Field (E4CF, DWordAcc, NoLock, Preserve)
            {
                CFG0,   32
            }

            OperationRegion (E4GR, SystemMemory, Add (\LPCB, 0x006A014C), 0x24)
            Field (E4GR, DWordAcc, NoLock, Preserve)
            {
                E4ST,   32,
                Offset (0x20),
                E4ER,   32
            }

            /* PADBAR must be 0x700 (community register window). */
            If (LNotEqual (And (PBR, 0xFFFF), 0x0700))
            {
                Return (0x05)
            }

            /* An unreadable MISCCFG cannot prove the pad is not direct-routed. */
            If (LOr (LEqual (MCC, Zero), LEqual (MCC, 0xFFFFFFFF)))
            {
                Return (0x10)
            }

            /*
             * If MISCCFG routes GPP_E as a direct GPE0_DW group (0xC), the
             * 2-tier 0x6F premise is gone; GEN.bit4 no longer means "0x6F gate".
             */
            If (LOr (LEqual (And (MCC, 0x00000F00), 0x00000C00),
                LOr (LEqual (And (MCC, 0x0000F000), 0x0000C000),
                     LEqual (And (MCC, 0x000F0000), 0x000C0000))))
            {
                Return (0x0E)
            }

            /*
             * This unit's known-good MISCCFG is 0x0E0432FB (GPE0_DW0/1/2=2/3/4).
             * Any other value (e.g. 2/3/5 or 2/3/0xD) fails closed.
             */
            If (LNotEqual (MCC, 0x0E0432FB))
            {
                Return (0x10)
            }

            /*
             * E4 identity: PMODE=0, TXDIS=1, RXEVCFG=level, RXINV=0,
             * ROUTE_SCI=1. Same mask as the G83/HS sibling.
             * E16 (0x02080100) does not match this mask.
             */
            If (LNotEqual (And (CFG0, 0x06BE3F00), 0x00080100))
            {
                Return (0x06)
            }

            /* An unreadable PADCFGLOCK cannot prove GEN is unlocked. */
            If (LOr (LEqual (LOK, Zero), LEqual (LOK, 0xFFFFFFFF)))
            {
                Return (0x11)
            }

            /* Intel Vol2: PADCFGLOCK=1 would make GPI_GPE_EN read-only. */
            If (LNotEqual (And (LOK, 0x10), Zero))
            {
                Return (0x07)
            }

            /* An unreadable HOSTSW_OWN cannot prove ACPI ownership. */
            If (LOr (LEqual (HSW, Zero), LEqual (HSW, 0xFFFFFFFF)))
            {
                Return (0x12)
            }

            /* HOSTSW_OWN bit4=0 means ACPI/firmware owns the pad. */
            If (LNotEqual (And (HSW, 0x10), Zero))
            {
                Return (0x0C)
            }

            Store (E4ER, Local0)
            If (LOr (LEqual (Local0, Zero), LEqual (Local0, 0xFFFFFFFF)))
            {
                Return (0x0B)
            }
            If (LNotEqual (And (Local0, 0x10), 0x10))
            {
                Return (0x08)
            }

            /*
             * 32-bit RMW: clear bit4 only. Bit16 (E16) and all other bits
             * are preserved by construction, then verified by readback.
             */
            Store (And (Local0, 0xFFFFFFEF), Local1)
            Store (Local1, E4ER)
            Store (E4ER, Local2)

            If (LOr (LEqual (Local2, Zero), LEqual (Local2, 0xFFFFFFFF)))
            {
                Return (0x0B)
            }

            /* Success: the whole dword matches the intended masked value. */
            If (LEqual (Local2, And (Local0, 0xFFFFFFEF)))
            {
                Return (Zero)
            }

            /* Bit4 still 1 and every other bit unchanged: the write did not take. */
            If (LEqual (Local2, Local0))
            {
                Return (0x09)
            }

            /* Anything else (bit4 still 1 with another change, or bit4=0 with
             * another change): never write bit4=1; leave the mask applied and stop. */
            Return (0x0A)
        }

        /*
         * Fake device whose only purpose is a walkable _INI node.
         * _HID/_STA are not the _INI condition; they make the node explicit.
         */
        Device (E4MK)
        {
            Name (_HID, "GABF001")
            Name (_UID, Zero)

            Method (_STA, 0, NotSerialized)
            {
                Return (0x0F)
            }

            Method (_INI, 0, Serialized)
            {
                If (_OSI ("Darwin"))
                {
                    Store (\_SB.E4G0 (0x000E0004), \_SB.E4RS)
                }
            }
        }

        /*
         * Oracle readers.  Defined after E4MK (name order E4MK < E4R0) so
         * ACPICA initializes the setter first; the probe proved this
         * cross-device _INI -> _STA ordering works on this firmware.
         */
        Device (E4R0)
        {
            Name (_HID, "GABF010")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.E4RS, 0x01), 0x01)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (E4R1)
        {
            Name (_HID, "GABF011")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.E4RS, 0x02), 0x02)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (E4R2)
        {
            Name (_HID, "GABF012")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.E4RS, 0x04), 0x04)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (E4R3)
        {
            Name (_HID, "GABF013")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.E4RS, 0x08), 0x08)) { Return (0x0F) }
                Return (0x0B)
            }
        }

        Device (E4R4)
        {
            Name (_HID, "GABF014")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized)
            {
                If (LEqual (And (\_SB.E4RS, 0x10), 0x10)) { Return (0x0F) }
                Return (0x0B)
            }
        }
    }
}
