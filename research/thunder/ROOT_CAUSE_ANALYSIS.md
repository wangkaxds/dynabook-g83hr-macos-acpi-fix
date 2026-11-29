> **SUPERSEDED (2026-11-28):** this early summary was corrected by later phases.
> The final result is a GPP_E_4 orphan GPIO GPE, not the early PCIe WAKE# /
> firmware-defect hypothesis. Read `CORRECTIONS.md` and `errata/ERRATA-20261129.md`.

# 根因分析

## 结论（分层可信度）

| 层 | 结论 | 可信度 |
|---|---|---|
| 机制 | GPE 0x6F 是电平触发 GPE，其固件处理链从不清除事件源，导致无限重入 | **高**（有 AML 与运行时计数双重证据） |
| 定位 | 事件源是经 GPIO 路由的 PCIe 唤醒（WAKE#）类事件，非传统 _PRW | **中高** |
| 具体 pad | 尚未确定（pad 号存 GNVS，运行时填充） | **未确定** |
| 硬件侧原因 | 某个 pad 持续断言（读卡器/无线/PD 控制器之一） | **中**（待只读寄存器验证） |

## 证据链

### 1. 风暴客观存在
- `gpe6F` 120 秒时间序列：1,007,187 → 1,251,263，≈ **360 次/秒**
- 另一窗口 60 s：1,341,333 → 1,363,351（367/s）
- `/proc/interrupts` 的 `9: ... acpi` 与之同步（SCI 计数 = 各 GPE 之和）

> 早前"10 秒增量 +0 / NOT REPRODUCED"的结论**不成立**：
> 那一窗口恰好落在一次 `disabled` 期间。全程 240 点采样只有 1 点 disabled，
> 5 分钟长采样未见禁用 → **禁用是偶发瞬态，不是系统抑制**。

### 2. 处理链是空转
`_L6F`（DSDT, Scope \_GPE）：
```
If (CondRefOf(\_GPE.AL6F)) AL6F()
If (CPRT == 1) { SGGP→AL6F; P0GP→P0L6; ... P3GP→P3L6 }
```
- `AL6F`（SSDT5）：对 PSWP/WLWK/WWKP/PSW2 四个 pad，若 `ISME(pad)` 为真则
  `SHPO` 上电 + `Notify(PEG0/RP03/RP04/RP05/RP08, 0x02)` + `CAGS`
- `P0L6..P3L6`（SSDT2）：若 `ISME(PxWK)` 为真则 `Notify(PEG0..PEG3, 0x02)`
- **全部只做通知，没有任何一处写 GPIO STS（无 RW1C 清零）**

### 3. 为什么"清不掉"
`ISME(pad)` 的实现（DSDT）：
```
Local0=GGRP(pad); Local1=GNMB(pad); ... OperationRegion(GPPX, SystemMemory, ...)
Field(GPPX){ STSX,32, Offset(0x20), GENX,32 }
Return ((STSX & GENX) >> bit) & 1
```
即：**读 GPIO 社区的 STS（事件状态）与 GEN（使能）**。
STS 是硬件锁存位，只有写 1 才能清。AML 从不写 → STS 永真 → GPE 永真。

### 4. 为什么 macOS 改 _L6F 名字能止住
重命名为 `XL6F` 后，ACPI 命名空间里不再有 `_L6F` 方法 →
OS 不给该 GPE 装 AML 处理程序 → 该 GPE 不被运行期使能 → SCI 不再因它触发。
**这是"不使能"而非"修好"**：STS 依然是脏的，只是没人去应答。

## 尚未解释

1. 具体哪个 pad 停在高电平（需读 GPIO 社区 STS）。
2. 该 pad 为何持续断言（硬件/BIOS 侧配置问题，例如未使用的 WAKE# 未上拉、读卡器插卡检测常闭）。
3. `disabled` 瞬态的准确触发点（ACPICA 具体路径待核，源码研究交给电脑端）。
