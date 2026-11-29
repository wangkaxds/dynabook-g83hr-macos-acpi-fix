/*
 * Intel ACPI Component Architecture
 * AML/ASL+ Disassembler version 20260930 (64-bit version)
 * Copyright (c) 2000 - 2026 Intel Corporation
 * 
 * Disassembling to symbolic ASL+ operators
 *
 * Disassembly of build/SSDT-G83HR-E4INI.aml
 *
 * Original Table Header:
 *     Signature        "SSDT"
 *     Length           0x00000300 (768)
 *     Revision         0x02
 *     Checksum         0xD4
 *     OEM ID           "G83HR"
 *     OEM Table ID     "E4INI"
 *     OEM Revision     0x00000001 (1)
 *     Compiler ID      "INTL"
 *     Compiler Version 0x20260930 (539363632)
 */
DefinitionBlock ("", "SSDT", 2, "G83HR", "E4INI", 0x00000001)
{
    External (LPCB, FieldUnitObj)
    External (PCHL, IntObj)
    External (PCHS, FieldUnitObj)

    Scope (\_SB)
    {
        Name (E4RS, 0xFFFF)
        Method (E4G0, 1, Serialized)
        {
            If (!_OSI ("Darwin"))
            {
                Return (0x0F)
            }

            If ((Arg0 != 0x000E0004))
            {
                Return (0x02)
            }

            If (((\LPCB == Zero) || (\LPCB == 0xFFFFFFFF)))
            {
                Return (0x03)
            }

            If ((\LPCB != 0xFD000000))
            {
                Return (0x04)
            }

            If ((\PCHS != \PCHL))
            {
                Return (0x0D)
            }

            OperationRegion (E4PB, SystemMemory, (\LPCB + 0x006A000C), 0x04)
            Field (E4PB, DWordAcc, NoLock, Preserve)
            {
                PBR,    32
            }

            OperationRegion (E4LK, SystemMemory, (\LPCB + 0x006A0098), 0x04)
            Field (E4LK, DWordAcc, NoLock, Preserve)
            {
                LOK,    32
            }

            OperationRegion (E4MC, SystemMemory, (\LPCB + 0x006A0010), 0x04)
            Field (E4MC, DWordAcc, NoLock, Preserve)
            {
                MCC,    32
            }

            OperationRegion (E4HS, SystemMemory, (\LPCB + 0x006A00BC), 0x04)
            Field (E4HS, DWordAcc, NoLock, Preserve)
            {
                HSW,    32
            }

            OperationRegion (E4CF, SystemMemory, (\LPCB + 0x006A0AB0), 0x04)
            Field (E4CF, DWordAcc, NoLock, Preserve)
            {
                CFG0,   32
            }

            OperationRegion (E4GR, SystemMemory, (\LPCB + 0x006A014C), 0x24)
            Field (E4GR, DWordAcc, NoLock, Preserve)
            {
                E4ST,   32, 
                Offset (0x20), 
                E4ER,   32
            }

            If (((PBR & 0xFFFF) != 0x0700))
            {
                Return (0x05)
            }

            If (((MCC == Zero) || (MCC == 0xFFFFFFFF)))
            {
                Return (0x10)
            }

            If ((((MCC & 0x0F00) == 0x0C00) || (((MCC & 
                0xF000) == 0xC000) || ((MCC & 0x000F0000) == 0x000C0000))))
            {
                Return (0x0E)
            }

            If (((CFG0 & 0x06BE3F00) != 0x00080100))
            {
                Return (0x06)
            }

            If (((LOK == Zero) || (LOK == 0xFFFFFFFF)))
            {
                Return (0x11)
            }

            If (((LOK & 0x10) != Zero))
            {
                Return (0x07)
            }

            If (((HSW == Zero) || (HSW == 0xFFFFFFFF)))
            {
                Return (0x12)
            }

            If (((HSW & 0x10) != Zero))
            {
                Return (0x0C)
            }

            Local0 = E4ER /* \_SB_.E4G0.E4ER */
            If (((Local0 == Zero) || (Local0 == 0xFFFFFFFF)))
            {
                Return (0x0B)
            }

            If (((Local0 & 0x10) != 0x10))
            {
                Return (0x08)
            }

            Local1 = (Local0 & 0xFFFFFFEF)
            E4ER = Local1
            Local2 = E4ER /* \_SB_.E4G0.E4ER */
            If (((Local2 == Zero) || (Local2 == 0xFFFFFFFF)))
            {
                Return (0x0B)
            }

            If (((Local2 & 0x10) != Zero))
            {
                Return (0x09)
            }

            If ((Local2 != (Local0 & 0xFFFFFFEF)))
            {
                Return (0x0A)
            }

            Return (Zero)
        }

        Device (E4MK)
        {
            Name (_HID, "GABF001")  // _HID: Hardware ID
            Name (_UID, Zero)  // _UID: Unique ID
            Method (_STA, 0, NotSerialized)  // _STA: Status
            {
                Return (0x0F)
            }

            Method (_INI, 0, Serialized)  // _INI: Initialize
            {
                If (_OSI ("Darwin"))
                {
                    \_SB.E4RS = \_SB.E4G0 (0x000E0004)
                }
            }
        }
    }
}

