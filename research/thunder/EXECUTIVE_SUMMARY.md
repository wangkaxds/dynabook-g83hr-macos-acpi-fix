> **SUPERSEDED (2026-11-28):** this early summary was corrected by later phases.
> The final result is a GPP_E_4 orphan GPIO GPE, not the early PCIe WAKE# /
> firmware-defect hypothesis. Read `CORRECTIONS.md` and `errata/ERRATA-20261129.md`.

# Project THUNDER — dynabook G83/HR ACPI GPE 0x6F 根因调查

> 本轮目标：补充 **只有在 Linux 现场才能取得** 的硬件/固件证据。
> 深度源码研究、macOS 补丁设计留给电脑端 OpenCode。
> 生成时间：2026-11-28（UTC），由手机端 DSH 通过 HID+TCP 通道在目标机上采集。

## 设备实测参数

| 项 | 值 | 来源 |
|---|---|---|
| 机型 | dynabook G83/HR | `/sys/class/dmi/id/product_name` |
| BIOS | **Version 8.60**，2023-07-19 | `bios_version` / `bios_date` |
| 主板 | A010D/0001 | `board_name` |
| 内核 | Linux 6.18.60-1-lts (Arch LTS) | `uname -a` |
| Live 环境 | SystemRescue，`iomem=relaxed` | `/proc/cmdline` |
| DSDT | v02 TOSHIB A010D **20230620** INTL 20191018，467 KB | dmesg |
| 启动时长 | 2943 s（采集时） | `/proc/uptime` |

## 一句话结论

GPE 0x6F 是固件里由 **GPIO 事件（PCIe 唤醒 WAKE# 一类）** 驱动的电平触发 GPE。
`_L6F` 的处理链 **只做 Notify，从不清除 GPIO 事件状态位（无 RW1C 写）**，
因此源一直保持断言 → 电平触发立即重入 → **持续 ~360 次/秒风暴**。
Linux 上同样复现，macOS 上现象一致，**这不是 OS 差异，是固件缺陷**。

## 关键证据（全部可在 raw/ 复核）

1. `gpe6F` 计数 1,007,187 → 1,404,494（约 18 分钟，多次窗口交叉），稳定 ≈ **360 次/秒**；`/proc/interrupts` 的 `acpi` 行同步增长（SCI = 该 GPE 计数 + 其他）。
2. `gpe6E` 66,451 → 81,297（≈21~25/s），dmesg `ACPI: EC: GPE=0x6e` → **0x6E 是 EC，正常业务**。
3. dmesg **没有任何** ACPI Error / AE_NOT_FOUND / storm 字样 → 方法执行成功，只是"什么也没做"。
4. `_L6F`（DSDT）→ `AL6F`（SSDT5）+ `P0L6`–`P3L6`（SSDT2）；后者全部**只 Notify 设备唤醒**。
5. `ISME()` 读 GPIO 的 **STS/GEN** 寄存器判断事件是否就绪；**全链路没有任何一处写 STS 清零**。
6. 全表 `_PRW` 扫描：**没有设备把 GPE 0x6F 当唤醒源**（0x69/0x6D/0x72 才是），说明 0x6F 走的是 GPIO 事件路由而非传统 _PRW。
7. `00:1c.0`（RP#8）与 `57:00.0`（Realtek RTS522A 读卡器）处于 **D3 + PME-Enable+**，是当前最可疑的唤醒源。

## 尚未解决

- GPIO 事件到底停在 **哪个 pad**（pad 号存于 GNVS 运行时字段，需读 GPIO 社区寄存器）。
- 为什么源持续断言（硬件侧原因：卡片检测线？WAKE# 悬空？）。
- `disabled` 状态的**完整触发条件**（实测为偶发、可维持 ≥10 s，与 ACPICA 具体路径待核）。

## 下一步（最低风险、最高价值）

读取 Intel GPIO 社区的 **STS/GEN 寄存器（只读）**，定位置位的 pad，
再回到 macOS 侧验证"清 STS 即可止住"。

## 是否具备返回 macOS 的条件

**具备。** Linux 端能提供的独立证据已经采集完成并落盘（见本目录），
剩余工作全部可在电脑端离线完成，或需要一次只读 GPIO 采样（可选）。
