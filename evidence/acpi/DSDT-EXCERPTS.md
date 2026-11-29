# ACPI method excerpts (targeted; not a full table)

> Source: `<ARCHIVE>/snapshot/SD-gpe-diag/thunder-research/acpi/DSDT.dsl` and `SSDT5.dsl`
> (text disassembly used for analysis only). No AML/DSDT binary is published.
>
> DSDT SHA256: `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`
> SSDT5 SHA256: `0f2fbcb535d9abc9aeaa408e45f446c60f7bc2d8d518973478bcf4334a97c3ae`
>
> Excerpts are verbatim from the disassembly, with surrounding indentation preserved.
> `AL6F` is defined in SSDT5, not DSDT; the DSDT only declares it `External`.


## DSDT — `Method (GGPE, 1)` (lines 10431–10464)

```asl
        Method (GGPE, 1, NotSerialized)
        {
            Local0 = GGRP (Arg0)
            Local1 = GNMB (Arg0)
            Local2 = (Local1 >> 0x05)
            If (!((((GEI0 == Local0) && (GED0 == Local2)) | (
                (GEI1 == Local0) && (GED1 == Local2))) | ((GEI2 == Local0) && (GED2 == 
                Local2))))
            {
                Return (0x6F)
            }
            Else
            {
                If (((GEI0 == Local0) && (GED0 == Local2)))
                {
                    Local3 = Zero
                }
                ElseIf (((GEI1 == Local0) && (GED1 == Local2)))
                {
                    Local3 = One
                }
                ElseIf (((GEI2 == Local0) && (GED2 == Local2)))
                {
                    Local3 = 0x02
                }
                Else
                {
                    BreakPoint
                    Return (Zero)
                }

                Return ((((Local3 - Local2) * 0x20) + Local1))
            }
        }
```


## DSDT — `Method (_L6F, 0)` (lines 28728–28769)

```asl
        Method (_L6F, 0, NotSerialized)  // _Lxx: Level-Triggered GPE, xx=0x00-0xFF
        {
            If (CondRefOf (\_GPE.AL6F))
            {
                AL6F ()
            }

            If ((CPRT == One))
            {
                If ((SGGP == One))
                {
                    If (CondRefOf (\_GPE.P0L6))
                    {
                        P0L6 ()
                    }
                }

                If ((P1GP == One))
                {
                    If (CondRefOf (\_GPE.P1L6))
                    {
                        P1L6 ()
                    }
                }

                If ((P2GP == One))
                {
                    If (CondRefOf (\_GPE.P2L6))
                    {
                        P2L6 ()
                    }
                }

                If ((P3GP == One))
                {
                    If (CondRefOf (\_GPE.P3L6))
                    {
                        P3L6 ()
                    }
                }
            }
        }
```


## DSDT — `Method (GPCL, 0)` (lines 7919–7934)

```asl
        Method (GPCL, 0, Serialized)
        {
            If ((PC_L == Zero))
            {
                If ((PXSZ < 0x03))
                {
                    PC_L = (0x10000000 >> PXSZ) /* \_SB_.PC00.PXSZ */
                }
                Else
                {
                    PC_L = 0x10000000
                }
            }

            Return (PC_L) /* \_SB_.PC00.PC_L */
        }
```


## DSDT — `Name (GPCL, Package (0x12))` (lines 9941–9997; first two packages, truncated)

```asl
        Name (GPCL, Package (0x12)
        {
            Package (0x07)
            {
                0x006E0000, 
                0x1A, 
                0x0700, 
                0xB0, 
                0x20, 
                0x0140, 
                Zero
            }, 

            Package (0x07)
            {
                0x006E0000, 
                0x10, 
                0x08A0, 
                0xB4, 
                0x30, 
                0x0144, 
                0x20
            }, 

            Package (0x07)
            {
                0x006E0000, 
                0x19, 
                0x09A0, 
                0xB8, 
                0x38, 
                0x0148, 
                0x40
            }, 

            Package (0x07)
            {
                0x00690000, 
                0x08, 
                0x0700, 
                0xB0, 
                0x20, 
                0x0140, 
                0x0160
            }, 

            Package (0x07)
            {
                0x00690000, 
                0x09, 
                0x0780, 
                0xB4, 
                0x24, 
                0xFFFF, 
                0xFFFF
            }, 

```


## DSDT — `OperationRegion (PNVA, ...)` and `Field (PNVA, ...)` (lines 9464–9484; field list truncated)

```asl
    OperationRegion (PNVA, SystemMemory, PNVB, PNVL)
    Field (PNVA, AnyAcc, Lock, Preserve)
    {
        PCHS,   16, 
        PCHG,   16, 
        PSTP,   16, 
        RPA1,   32, 
        RPA2,   32, 
        RPA3,   32, 
        RPA4,   32, 
        RPA5,   32, 
        RPA6,   32, 
        RPA7,   32, 
        RPA8,   32, 
        RPA9,   32, 
        RPAA,   32, 
        RPAB,   32, 
        RPAC,   32, 
        RPAD,   32, 
        RPAE,   32, 
        RPAF,   32, 
```


## SSDT5 — `Method (AL6F, 0)` (lines 2905–2946; six `_GPE` pads)

```asl
        Method (AL6F, 0, NotSerialized)
        {
            If ((HGMD != 0x02))
            {
                If (\_SB.ISME (PSWP))
                {
                    \_SB.SHPO (PSWP, One)
                    If ((\_SB.PC00.PEG0.VDID != 0xFFFFFFFF))
                    {
                        Notify (\_SB.PC00.PEG0, 0x02) // Device Wake
                    }

                    If ((\_SB.PC00.RP05.VDID != 0xFFFFFFFF))
                    {
                        Notify (\_SB.PC00.RP05, 0x02) // Device Wake
                    }

                    \_SB.CAGS (PSWP)
                }
            }

            If (\_SB.ISME (WLWK))
            {
                \_SB.SHPO (WLWK, One)
                Notify (\_SB.PC00.RP03, 0x02) // Device Wake
                \_SB.CAGS (WLWK)
            }

            If (\_SB.ISME (WWKP))
            {
                \_SB.SHPO (WWKP, One)
                Notify (\_SB.PC00.RP04, 0x02) // Device Wake
                \_SB.CAGS (WWKP)
            }

            If (\_SB.ISME (PSW2))
            {
                \_SB.SHPO (PSW2, One)
                Notify (\_SB.PC00.RP08, 0x02) // Device Wake
                \_SB.CAGS (PSW2)
            }
        }
```
