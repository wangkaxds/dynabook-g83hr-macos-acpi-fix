# 固件方法分析

## 命名空间位置
- `\_GPE._L6F`  — DSDT（唯一一处定义）
- `\_GPE.AL6F`  — **SSDT5（TglU_Rvp）**
- `\_GPE.P0L6..P3L6` — **SSDT2（SaSsdt）**

> ⚠️ 更正：早期仅在 DSDT 内检索得出"AL6F/P*L6 不存在"的结论是**错的**，
> 它们定义在 SSDT 里。本目录结论以此为准。

## `_L6F` 反编译（DSDT）
```asl
Method (_L6F, 0, NotSerialized)
{
    If (CondRefOf (\_GPE.AL6F)) { AL6F () }
    If ((CPRT == One))
    {
        If ((SGGP == One)) { If (CondRefOf (\_GPE.P0L6)) { P0L6 () } }
        If ((P1GP == One)) { P1L6 () }
        If ((P2GP == One)) { P2L6 () }
        If ((P3GP == One)) { P3L6 () }
    }
}
```

## `AL6F` 反编译（SSDT5）
```asl
Method (AL6F, 0, NotSerialized)
{
    If ((HGMD != 0x02))
    {
        If (\_SB.ISME (PSWP)) { \_SB.SHPO(PSWP,1); Notify(PEG0,0x02); Notify(RP05,0x02); \_SB.CAGS(PSWP) }
    }
    If (\_SB.ISME (WLWK)) { SHPO; Notify(\_SB.PC00.RP03,0x02); CAGS(WLWK) }
    If (\_SB.ISME (WWKP)) { SHPO; Notify(\_SB.PC00.RP04,0x02); CAGS(WWKP) }
    If (\_SB.ISME (PSW2)) { SHPO; Notify(\_SB.PC00.RP08,0x02); CAGS(PSW2) }
}
```

## `P0L6`..`P3L6`（SSDT2）
```asl
Method (P0L6) { If (\_SB.ISME(P0WK)) { SHPO(P0WK,1); Notify(\_SB.PC00.PEG0,0x02); CAGS(P0WK) } }
Method (P1L6) { ... PEG1 ... }
Method (P2L6) { ... PEG2 ... }
If (CondRefOf(\_SB.PC00.PEG3)) { Method (P3L6) { ... PEG3 ... } }
```

## 十个关键问题的回答

1. **触发类型**：`_Lxx` = 电平触发（Level）→ 不清源就立即重入。
2. **读什么**：GPIO 社区 STS/GEN（经 `ISME`），以及 GNVS 标志位。
3. **想清什么**：`CAGS`（清 GPIO 唤醒配置）与 `SHPO`（上电），但**都不清 STS**。
4. **依赖设备初始化**：是，依赖 PEG/RP 设备存在与 GNVS 字段有效。
5. **依赖 OS 判断**：`HGMD`（混合显卡模式）参与门控。
6. **有 _OSI/OSYS 分支**：`_L6F` 本身无；`AL6F` 用 `HGMD` 门控。
7. **前置条件未满足**：`CondRefOf` 守住了缺失方法；GNVS 标志 CPRT/SGGP/P*GP 由固件填。
8. **无法清除的事件状态**：**GPIO STS**（本报告核心）。
9. **重复通知可能**：若 STS 常真，每次 SCI 都会重复 Notify → 上层反复唤醒。
10. **0x6E 与 0x6F 是否共享资源**：不共享。0x6E 是 EC GPE（dmesg 明确），
    其 ~21/s 是 EC 正常轮询/事件业务；无证据表明二者有因果关系。
