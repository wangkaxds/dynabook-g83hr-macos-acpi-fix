/* PHASE 9 ARCHIVE — historical design; DO NOT INSTALL. See README.md. */
/*
 * SSDT-G83-GEN0 — DESIGN ONLY, NOT INSTALLED.
 *
 * Target: Dynabook G83/HR, BIOS 8.60, DSDT b97a49fa...
 *
 * Purpose:
 *   If E2/E3 prove that the 0x6F storm is caused by the PSW2 GPIO pad
 *   (RP08 / RTS522A card reader WAKE#), clear that pad's GPIO GPE enable
 *   (GEN) bit so the level source can no longer re-assert the PCH GPE 0x6F.
 *   The reader's normal data path is not touched; only its GPE/wake event
 *   is disabled.
 *
 * Approach:
 *   The stable config already renames the OEM DSDT _L6F -> XL6F and defines
 *   no _L6F.  This SSDT defines a new \_GPE._L6F that replicates the OEM
 *   _L6F chain (AL6F + P0L6..P3L6) and then clears PSW2's GEN bit.
 *
 *   Control experiment:
 *     - Build/install the same wrapper WITHOUT the final \_SB.GEN0(\PSW2)
 *       line first: it should reproduce the 0x6F storm.
 *     - Then add the GEN0 line: the storm should stop.
 *
 * Safety:
 *   The GEN0 call writes one 32-bit GPIO GEN register (read-modify-write,
 *   only the PSW2 bit is cleared).  Do NOT install or execute until:
 *     1. E3 has confirmed PSW2's group/pin, STS=1, GEN=1, ISME=1;
 *     2. the exact GEN address/bit has been verified;
 *     3. the user has separately authorized the register write.
 *
 * Build (syntax check only):
 *   iasl -p /tmp/SSDT-G83-GEN0.aml SSDT-G83-GEN0.dsl
 */

DefinitionBlock ("", "SSDT", 2, "G83FIX", "GEN0", 0x00000001)
{
    External (\PSW2, FieldUnitObj)
    External (\CPRT, FieldUnitObj)
    External (\SGGP, FieldUnitObj)
    External (\P1GP, FieldUnitObj)
    External (\P2GP, FieldUnitObj)
    External (\P3GP, FieldUnitObj)
    External (\_SB.GADR, MethodObj)
    External (\_SB.GGRP, MethodObj)
    External (\_SB.GNMB, MethodObj)
    External (\_GPE.AL6F, MethodObj)
    External (\_GPE.P0L6, MethodObj)
    External (\_GPE.P1L6, MethodObj)
    External (\_GPE.P2L6, MethodObj)
    External (\_GPE.P3L6, MethodObj)

    Scope (\_SB)
    {
        /*
         * GEN0(pad):
         *   pad = 0x00GGRRRR (GGRP in bits 16..23, GNMB in bits 0..15)
         *   GEN address = GADR(group, 5) + (pin >> 5) * 4 + 0x20
         *   clear bit (pin & 0x1F)
         */
        Method (GEN0, 1, Serialized)
        {
            If (LOr (LEqual (Arg0, Zero), LEqual (Arg0, 0xFFFFFFFF)))
            {
                Return (Zero)
            }

            Store (\_SB.GGRP (Arg0), Local0)
            Store (\_SB.GNMB (Arg0), Local1)
            Store (ShiftRight (Local1, 0x05), Local4)
            Store (\_SB.GADR (Local0, 0x05), Local3)

            If (LNotEqual (And (Local3, 0xFFFF), 0xFFFF))
            {
                OperationRegion (GPPX, SystemMemory,
                    Add (Local3, Multiply (Local4, 0x04)), 0x24)
                Field (GPPX, AnyAcc, NoLock, Preserve)
                {
                    STSX,   32,
                    Offset (0x20),
                    GENX,   32
                }

                /* Preserve all other GEN bits in this 32-bit word. */
                And (GENX, Not (ShiftLeft (One, Mod (Local1, 0x20))), GENX)
            }

            Return (Zero)
        }
    }

    Scope (\_GPE)
    {
        /*
         * Replacement _L6F.  The OEM _L6F is renamed to XL6F by the
         * existing hardmask patch, so this is the only _L6F in the
         * namespace.  It replicates the OEM chain and then disables
         * PSW2's GEN bit.
         */
        Method (_L6F, 0, NotSerialized)
        {
            If (CondRefOf (\_GPE.AL6F))
            {
                \_GPE.AL6F ()
            }

            If (LEqual (\CPRT, One))
            {
                If (LAnd (LEqual (\SGGP, One), CondRefOf (\_GPE.P0L6)))
                {
                    \_GPE.P0L6 ()
                }
                If (LAnd (LEqual (\P1GP, One), CondRefOf (\_GPE.P1L6)))
                {
                    \_GPE.P1L6 ()
                }
                If (LAnd (LEqual (\P2GP, One), CondRefOf (\_GPE.P2L6)))
                {
                    \_GPE.P2L6 ()
                }
                If (LAnd (LEqual (\P3GP, One), CondRefOf (\_GPE.P3L6)))
                {
                    \_GPE.P3L6 ()
                }
            }

            /* DESIGN: remove/comment this line for the Step-1 control. */
            \_SB.GEN0 (\PSW2)
        }
    }
}
