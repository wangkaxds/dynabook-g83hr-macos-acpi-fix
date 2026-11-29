# 硬件映射

## GPE 基础
- 启动日志：`ACPI: Enabled 8 GPEs in block 00 to 7F`
- 本机只有 **两个** 非零 GPE：

| GPE | 计数(采集时) | 速率 | 用途 | 依据 |
|---|---|---|---|---|
| 0x6E | 66,451 → 81,297 | ~21–25/s | **EC 嵌入式控制器** | dmesg `ACPI: EC: GPE=0x6e` |
| 0x6F | 1,007,187 → 1,363,351 | **~360/s** | GPIO 路由的 PCIe 唤醒聚合 | `_L6F`→`AL6F`/`P*L6` |

## 编号层次（勿混用）
```
GPE 编号 0x6F            ← ACPI 事件号
  └ GPE block 0 的 bit 0x6F
      └ 由 PCH GPIO 事件路由而来（非 _PRW）
          └ GPIO pad (GNVS 运行时值: PSWP/WLWK/WWKP/PSW2/P0WK..P3WK)
              └ GPIO Community + Group + bit  ← ISME() 读取
                  └ 实际引脚（对应某 PCIe 设备 WAKE#）
```
**注意**：`_PRW` 全表扫描显示 **无任何设备** 使用 GPE 0x6F
（现有 _PRW 使用 0x69 / 0x6D / 0x72），进一步证明 0x6F 是 GPIO 事件路由。

## 受 `_L6F` 影响的设备（来自 AL6F / P*L6 的 Notify 目标）

| pad 变量 | 目标设备 | ACPI 路径 | PCI |
|---|---|---|---|
| PSWP | PEG0 / RP05 | `\_SB.PC00.PEG0`、`\_SB.PC00.RP05` | 00:07.0 / 00:1c.0 一带 |
| WLWK | RP03 | `\_SB.PC00.RP03` | 无线网卡所在端口 |
| WWKP | RP04 | `\_SB.PC00.RP04` | WWAN 端口 |
| PSW2 | RP08 | `\_SB.PC00.RP08` | **00:1c.0** |
| P0WK–P3WK | PEG0–PEG3 | `\_SB.PC00.PEG0..PEG3` | 雷电/独显端口 |

## 当前 PQ 状态（lspci -vv）

| 设备 | 状态 | PME_En | 备注 |
|---|---|---|---|
| 00:1c.0 RP#8 | **D3** | **PME-Enable+** | ⚠️ 已武装待唤醒 |
| 57:00.0 RTS522A 读卡器 | **D3** | **PME-Enable+** | ⚠️ 已武装待唤醒 |
| 00:07.0/.1 TB4 RP | D0 | PME-Enable- | 未武装 |
| 00:1d.0 RP#9 | D0 | PME-Enable- | 未武装 |
| 58:00.0 NVMe | D0 | PME-Enable- | 未武装 |

所有设备的 `PME` 状态位当前为 **`PME-`（未断言）**，
而 PCIe PME MSI 中断计数几乎为 0 → **PME 事件没有走 PCIe 原生路径**，
符合"经 GPIO/SCI 路由到 GPE 0x6F"的判断。

## 重点怀疑对象
`00:1c.0 (RP#8) + 57:00.0 (RTS522A SD 读卡器)`：
两者都在 D3 且 PME 已武装；读卡器槽位当前插有 OPENCORE SD 卡。
若卡片检测/WAKE# 线常闭或抖动，就会持续把 GPE 0x6F 拉高。
