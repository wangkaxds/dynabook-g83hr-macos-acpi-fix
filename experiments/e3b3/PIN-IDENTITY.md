# GPP_E_4 / GPP_E_16 板级身份（E3b-3 只读采集）

## GPP_E_4 — GPE 0x6F 候选源

| 项 | 值 |
|---|---|
| pinctrl 索引 | pin 230 |
| GPIO 编号 | 324 |
| **平台信号名** | **SATA_DEVSLP_0** |
| PADCFG0 | 0x00080102 |
| PADCFG1 | 0x00000030 (IRQ 48) |
| PMODE | 0 (GPIO 模式，非 native) |
| 路由 | SCI=1, IOAPIC=0 |
| 触发 | RXEVCFG=level, RXINV=0 |
| 缓冲 | TXDIS=1（输入）, RXDIS=0 |
| 电平 | RX=1（持续高，30s×599 样本全为 1，零翻转） |
| HOSTSW_OWN | bit4=0（ACPI 持有，非 OS） |
| PAD_OWN | 0（无 owner 指定） |
| PADCFGLOCK | bit4=0（未锁定配置） |
| PADCFGLOCKTX | bit4=1 |
| GPE STS | 0x6F bit=1（持续置位，零回落） |
| GPE EN | 0x6F bit=1 |
| 同 dword 其它位 | STS bits=[2,4], GEN bits=[4,16]，同时置位的只有 bit4 |

## GPP_E_16 — 已使能但未触发

| 项 | 值 |
|---|---|
| GPIO 编号 | 336 |
| 平台信号名 | 见上（pin 242） |
| PADCFG0 | 0x02080100 |
| PADCFG1 | 0x0000003C (IRQ 60) |
| PMODE | 0 (GPIO) |
| 触发 | RXEVCFG=**edge**（与 E4 的 level 不同） |
| STS | bit16 = **0**（未触发） |
| GEN | bit16 = **1**（已使能） |
| 分类 | gpio-input-sci |

## 意义

- GPP_E_4 的板级功能名是 **SATA_DEVSLP_0**（SATA 设备睡眠状态输入）。
- 本机内置存储为 NVMe（nvme0n1），**没有 SATA 盘**。
- 该引脚当前被固件当作 **GPIO 输入 + 电平触发 + SCI** 使用，持续读到高电平。
- 若该板级网络上没有 SATA 设备驱动 DEVSLP 信号（悬空或被上拉），
  引脚会保持高 → 电平触发 GPE 无法撤销 → 与观测到的 352–363/s 风暴一致。
- 固件 `_L6F`/`AL6F` 不处理该 pad（GNVS/PINR 双零命中），因此没有任何代码清除其状态。

## 证据等级

- **已确认（高）**：pad 编号、平台信号名、PMODE、触发方式、RX 恒定高、STS/GEN 置位。
- **高置信推断**：持续高电平是风暴的直接机制。
- **待验证**：该板级网络是否真的无 SATA 设备；DEVSLP 是否被上拉/悬空；GEN0 是否可行且安全。
