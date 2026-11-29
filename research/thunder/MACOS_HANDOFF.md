# 交接：给电脑端 OpenCode

## 本轮已经把什么做实了

1. **风暴在 Linux 上同样存在**（~360/s），且与 macOS 的 300–345/s 同源。
2. **`_L6F` 处理链完整还原**：`_L6F`(DSDT) → `AL6F`(SSDT5) + `P0L6..P3L6`(SSDT2)。
3. **链路只 Notify、不清源**：`ISME()` 读 GPIO STS/GEN，全链无 RW1C 写。
4. **GPE 0x6F 无 `_PRW` 使用者** → 事件来自 GPIO 路由，不是标准 PCIe PME 唤醒源。
5. **候选硬件**：`00:1c.0` (RP#8) 与 `57:00.0` (RTS522A SD 读卡器) 均 D3 + PME 武装。
6. **`0x6E` 是 EC**，与 0x6F 无关，其 21/s 属正常。

## 你不需要重做的事

- 不需要再猜 `_L6F` 做了什么（见 ACPI_METHOD_ANALYSIS.md）。
- 不需要再怀疑"Linux 是否干净"（不干净，见 LINUX_ACPICA_ANALYSIS.md）。

## 建议你接着做的（离线即可）

1. **源码级**：核对 ACPICA `acpi_ev_gpe_dispatch()` 对电平触发 GPE 的
   "处理器返回后 STS 仍置位"的处理路径，解释 Linux 偶发 `disabled` 的来源
   （是否 `ACPI_GPE_DISABLE` / 引用计数）。
2. **固件级**：把本目录 `acpi/` 的 ASL 与原始表纳入你的分析；
   我可提供 DSDT/SSDT2/SSDT5 的 `.aml` 与 `.dsl`。
3. **补丁设计**（按优先级）：
   - P1：在 `_L6F` 内对 `AL6F` 涉及的 pad 追加 STS 清零（RW1C）。
   - P2：若无法定位 pad，改为"精确禁用该 GPE 的使能"而非重命名方法（可回退、可观测）。
   - P3：维持现有重命名屏蔽，但明确记录为临时抑制。
4. **验证**：macOS 下观察 SCI 速率是否随补丁变化（目标 <30/s 且 GPE 6F 计数静止）。

## 仍需现场确认的一件事

GPIO pad 号（PSWP/WLWK/WWKP/PSW2/P0WK..P3WK）存放在 **GNVS 运行时字段**，
静态表里是偏移量而非数值。要拿到实际 pad 号，需要：
- 在本机读取 GNVS（`\_SB.PC00.GNVS` 指向的内存），或
- 读取 GPIO community 的 STS/GEN 寄存器反推置位 pad。

这需要一次**只读** MMIO 采样（见 EXPERIMENT_PLAN.md E1），需用户授权。
