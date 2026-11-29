# D2 — GPP_E_4 物理设备身份调查（Dynabook G83/HR，PCR10N）

> 只读调查。未执行任何硬件寄存器写、未改 EFI/ACPI/BIOS、未重启、未运行任何会改变设备状态的命令。
> 数据：`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`（12/12 verified）、
> `Captures/SysReport-20261127-0451/`、公开网页/源码（URL 与访问日期见 §8）。
> 本文把所有“芯片侧事实”和“板级网络猜测”分开写；没有板级 schematic/boardview 的地方明确写“未知”。

---

## 0. 结论（先看这里）

### 0.1 一句话

**GPP_E_4 的芯片侧身份是确定的；板级网络名未知。**
E3b 的 GNVS 读取已经排除第一轮最主要的“触摸板 `GPDI=g14p4`”假设。当前证据最支持：

> 这是一个**在本 SKU 上不存在/未连接的可选设备网络**（指纹辅助信号、触摸屏 IRQ、SATA DEVSLP 残留、或纯 board strap/NC），
> 被板级上拉（或悬空）保持高电平；BIOS 又把该 pad 配成 **GPIO 输入、无内部上下拉、level-high SCI/GPE**，
> 于是这个**静态高电平**被 2-tier master GPE `0x6F` 以 OS 派发率（~352/s）反复处理。

**不能**从现有公开资料判定它具体是哪一个网络。**不能**把默认 pin 名 `SATA_DEVSLP_0` 当成板级网络名；
**也不能**把 GNVS 零命中当成“没有设备”。

### 0.2 关键新事实（L1，除注明外）

| 事实 | 值 | 来源 |
|---|---|---|
| 机器 | dynabook G83/HR，board `PCR10N`，BIOS 8.60（2023-07-19），SKU `A6G9HREAD521` | `SMBIOS/DataV3.bin` strings |
| GNVS `GFPS @0x465` | `0x00000000`（unset） | `e3b-gnvs/e3b.txt` |
| GNVS `GFPI @0x469` | `0x090E0003` → **GPP_E_3**（指纹 IRQ 字段） | 同上 |
| GNVS `WBBR @0x46D` | `0x090B000A` → GPP_C_10 | 同上 |
| GNVS `GBTK @0x471` | `0x09000004` → GPP_B_4 | 同上 |
| GNVS `GBTI @0x475` | `0x00000000`（unset） | 同上 |
| GNVS `GPDI @0x479` | `0x09000014` → **GPP_B_20**（触摸板 IRQ 字段） | 同上 |
| GNVS `GPLI @0x47D` | `0x090E0011` → **GPP_E_17**（TrackPoint IRQ 字段） | 同上 |
| GNVS 全区 24-bit 扫描 `0x000E0004` | **0 hit** | 同上 |
| `PINR()` 30 对 group/pin | **0 对** g14/pin4 | 同上 |
| `PADCFG0 @0xFD6A0AB0` | `0x00080102` | `e3b-pad/e3b.txt` |
| `PADCFG1 @0xFD6A0AB4` | `0x00000030` | 同上 |
| `GPI_GPE_STS @0xFD6A014C` | `0x00000014`（bit4=1；bit2=1） | 同上 |
| `GPI_GPE_EN @0xFD6A016C` | `0x00010010`（bit4=1；bit16=1） | 同上 |
| `HOSTSW_OWN @0xFD6A00BC` | `0x00002080`（bit4=0 → ACPI/firmware owns） | 同上 |
| `PAD_OWN @0xFD6A0040` | `0x00000000`（2-bit/4-bit 均为 0 → ACPI） | 同上 |
| 平台设备 | 无 SATA `00:17.0`；NVMe `58:00.0`；RTS522A SD `57:00.0`；AX201 Wi-Fi `00:14.3`；TB4 `00:07.0/.1`、`00:0d.2` | `PCI/PCIInfo.txt` |
| ACPI 设备状态 | `TPD0` present；`TPL1` absent（`TPLT=0`）；`BTH0` absent（`SDS9=1`）；`FPNT` absent（`FPTT=0`） | DSDT `_STA`；E3b status |
| 指纹选项 | G83/HR 可选指纹（+5,000 円），指纹在 clickpad 上；本机 `FPTT=0` | dynabook G83/HR spec；G83 service manual p.33 |

### 0.3 最重要的机制澄清

1. **352/s 不是信号频率**，是 ACPICA/OS 的派发循环率。只要 E_4 是**静态高**且 `GEN bit4=1`，0x6F 就会以这个速率重复。
2. **不需要设备正在中断**。一个未连接/被上拉的输入、一个 presence strap、一个 NC pad，都可以产生同样的风暴。
3. `PADCFG0` 显示 **level-high、`RXINV=0`**：
   - 如果板级网络是“空闲高、低有效”的 IRQ（大多数设备 IRQ），这个配置本身就是**极性错误**，空闲高就会触发 GPE；
   - 如果板级网络是“高有效”的 presence/strap，这个配置才与极性一致，但 absent 状态下仍可能为高。
4. 因此“设备在主动拉低/拉高”不是必要条件；**静态电平 + 错误的 GPE 极性/使能** 就够了。
5. `PADCFG0` 的 input/no-pull/high 说明高电平来自**板级**（外部上拉、模块空闲态、或悬空），不是 SoC 内部上拉。

### 0.4 候选排序（简短版）

| 排名 | 候选 | 级别 | 一句话 |
|---:|---|---|---|
| 1 | **指纹模块辅助网络**（GFPS / detect / 第二 wake） | **L3** | GPP_E 是指纹 SPI1 组；E_4 紧邻 `GFPI=E_3`；指纹是可选件且本机 `FPTT=0`；GFPS 未赋值。拓扑证据最强，但 E_4 没有任何 ACPI 字段直接指向它。 |
| 2 | **SATA_DEVSLP_0 残留 / board strap / NC** | **L3** | 默认 NF1 名是 `SATA_DEVSLP_0`；本机无 SATA 控制器、只有 NVMe；`PMODE=0` 证明 native 功能未启用。名字证据最强，但 SCI/GPE 使能无法用 SATA 功能解释。 |
| 3 | **触摸屏 IRQ / wake** | **L3** | 触摸屏是可选件、可能是 I2C HID、天然 wake source；本机无触摸屏。功能解释最顺，但本机 DSDT/SSDT 没有触摸设备，GPP_E 也不是 I2C 组。 |
| 4 | 其他未文档化 wake / strap（传感器、hall、smart card 等） | **L3** | 不能用现有资料排除，但没有正面证据。 |
| 5 | 触摸板 IRQ、TrackPoint、BT、WWAN、SD、EC、USB-C PD、lid/AC、指纹 IRQ、SATA native | **L4** | 已被 GNVS/DSDT/PCI/实验排除，详见 §5。 |

> 如果必须选一个“最可能”的板级网络：**“未被 ACPI 描述的可选设备网络/strap”** 比任何单个具名设备都更稳。
> 在具名候选里，**指纹辅助网络**的拓扑证据最强，**SATA_DEVSLP 残留**的名字证据最强；两者都不能被现有资料判定。

---

## 1. 范围、方法与证据等级

### 1.1 做了什么

- 读取本地 ACPI 表（`DSDT.dsl`、`SSDT-*.dsl`）、PCI/SMBIOS 抓取、E3b raw JSON/TXT；
- 读取 E3b 的 GNVS/pad 读数；
- 读取 Linux `pinctrl-tigerlake.c` / `pinctrl-intel.c`（内核 master，2026-11-28）；
- 读取 coreboot Starbook TGL/RPL 的 GPIO 表（2026-11-28）；
- 读取 dynabook G83/HR 规格页、G83 服务手册、G83/HS 目录、Intel 500 系列 PCH 文档；
- 只做离线分析和文本比对；**没有**运行 E3b 脚本，**没有**打开 `/dev/mem`，**没有**写任何寄存器/sysfs/EFI/磁盘，**没有**重启。

### 1.2 证据等级

| 级别 | 含义 |
|---|---|
| **L1** | 直接读到：本地文件行号、raw 值、URL 原文/源码行。 |
| **L2** | 高置信推断：≥2 个独立来源一致（例如 Linux pin 表 + DSDT + EDK2 编号）。 |
| **L3** | 假设：合理但未被直接证明；写明“什么能证明/否证”。 |
| **L4** | 已排除：有明确测试或互斥证据；写明测试/证据。 |

### 1.3 重要 caveat

- E3b 的 pad 读是**单次采样**；`RXSTATE=1` 只证明采样瞬间为高，不证明长期静态。§7 的高频采样矩阵就是为此设计。
- 第一轮记录的“手动 `/dev/mem` 读返回 `0xFFFFFFFF`”与脚本读数矛盾；该矛盾由 B2/A2 审计。本文使用 E3b 的 plausible 值，但把 PADCFG 结论标为“依赖 E3b pad 读有效”。
- PADCFG0/1 的 bit 定义由我独立对照 Linux `pinctrl-intel.c` 复核；A2 仍在做正式 decode 审计。若 A2 的结论不同，以 A2 为准。
- `PADCFG1=0x30` 的 bits 4–5 不在 Linux 的 TERM 字段内；本文只使用 bits 12:10（TERM）和 bit13（TERM_UP），不解释 bits 4–5。

---

## 2. 平台与设备拓扑（L1）

### 2.1 机器身份

`SMBIOS/DataV3.bin` 的 strings：

```
Dynabook Inc.
Version 8.60
07/19/2023
Dynabook Inc.
dynabook G83/HR
A6G9HREAD521
PCR10N
...
SD CARD
VIDEO
ETHERNET
SOUND
WIRELESS LAN
BLUETOOTH
PCR10N-0X300R,PCR10N-0X300R111/TIH05019Z0B#B@00
```

结论（L1）：这是 G83/HR，board `PCR10N`，BIOS 8.60，SKU `A6G9HREAD521`。SMBIOS 端口列表有 SD CARD / VIDEO / ETHERNET / SOUND / WIRELESS LAN / BLUETOOTH；**没有 WWAN、没有 smart card**。

### 2.2 PCI 拓扑（`PCI/PCIInfo.txt`）

| BDF | 设备 | 意义 |
|---|---|---|
| `00:00.0` | `8086:9A14` TGL-UP3 host bridge | TGL-LP |
| `00:02.0` | `8086:9A49` Iris Xe | iGPU |
| `00:07.0/.1` | `8086:9A23/9A25` TB4 root ports | 2× Thunderbolt 4 |
| `00:0d.0/.2` | `8086:9A13/9A1B` TB4 USB/NHI | TB4 |
| `00:14.0` | `8086:A0ED` xHCI | USB |
| `00:14.3` | `8086:A0F0` Wi-Fi 6 AX201 | Wi-Fi/BT |
| `00:15.0` | `8086:A0E8` I2C0 | touchpad |
| `00:16.0` | `8086:A0E0` CSME HECI | ME |
| `00:1c.0` | `8086:A0BF` RP#8 | SD reader |
| `00:1d.0` | `8086:A0B0` RP#9 | NVMe |
| `00:1f.0` | `8086:A082` eSPI | EC |
| `00:1f.4` | `8086:A0A3` SMBus | — |
| `00:1f.5` | `8086:A0A4` SPI flash | BIOS |
| `00:1f.6` | `8086:15FC` I219-V | LAN |
| `57:00.0` | `10EC:522A` RTS522A | SD card reader |
| `58:00.0` | `144D:A809` NVMe | SSD |

**关键负证据（L1）**：没有 `00:17.0` SATA controller。DSDT 里虽然有 `SAT0` 容器（`DSDT.dsl:20333`），但 PCI 上没有对应 function；本机只有 NVMe。G83/HR 规格页的 SSD 也只列 PCIe/NVMe（见 §8 S5）。

### 2.3 ACPI 设备状态（L1/L2）

| 设备 | `_STA` 条件 | 本机值 | 结果 |
|---|---|---|---|
| `\_SB.PC00.I2C0.TPD0` | `TPDT != 0 && (I2CN & 1)`（DSDT 63660–63672） | `TPDT=1`，`SDS0=1` | **present**；Linux 绑定 Synaptics `06CB:CE46` |
| `\_SB.PC00.I2C1.TPL1` | `TPLT != 0 && (I2CN & 2)`（DSDT 63843–63855） | `TPLT=0`，`SDS1=2` | **absent** |
| `\_SB.PC00.UA00.BTH0` | `SDS9 == 2`（DSDT 56079–56090） | `SDS9=1` | **absent** |
| `\_SB.PC00.SPI1.FPNT` | `FPTT != 0 && SPIP==1`（DSDT 64936–64950） | `FPTT=0`，`SDS7=1` | **absent** |
| `\_SB.UBTC`（UCSI） | `USTC==1 && UCMS==1`；`_DEP` 指向 EC（SSDT-10） | — | USB-C PD 由 EC 管理 |

补充（L1）：Linux dmesg 显示 `i2c-3030303142534F54:00 06CB:CE46 Touchpad`，说明触摸板是 I2C HID；BT 是 AX201 的 USB `hci0`，不是 `BTH0` UART 节点。`LID` 走 `PC00.GFX0.CLID`/`LIDO`（DSDT 74139–74152），`ADP1` 走 EC `_PSR`（DSDT 87057+），EC `_GPE=0x6E`（DSDT 93322）。这些都不是 GPP_E_4。

### 2.4 GNVS 字段与值（L1）

`DSDT.dsl:1055–1061`：

```asl
GFPS, 32,
GFPI, 32,
WBBR, 32,
GBTK, 32,
GBTI, 32,
GPDI, 32,
GPLI, 32,
```

E3b 值（`e3b-gnvs/e3b.txt`）：

| 字段 | 偏移 | 值 | group/pin | ACPI GPIO | Linux pin | DSDT 消费者 |
|---|---:|---:|---|---:|---:|---|
| `GFPS` | 0x465 | `0x00000000` | — | — | — | `SPI1/SPI2.FPNT._CRS` 的 `GpioIo` 输出（power/reset） |
| `GFPI` | 0x469 | `0x090E0003` | g14 p3 | 323 | 229 | `FPNT._CRS` 的 `GpioInt`（fingerprint IRQ） |
| `WBBR` | 0x46D | `0x090B000A` | g11 p10 | 266 | 181 | DSDT 中未被引用 |
| `GBTK` | 0x471 | `0x09000004` | g0 p4 | 4 | 4 | `BTH0._CRS` 的 `GpioIo` 输出（BT kill） |
| `GBTI` | 0x475 | `0x00000000` | — | — | — | `BTH0._CRS` 的 `GpioInt`（BT IRQ） |
| `GPDI` | 0x479 | `0x09000014` | g0 p20 | 20 | 20 | `TPD0._CRS` 的 `GpioInt`（touchpad IRQ） |
| `GPLI` | 0x47D | `0x090E0011` | g14 p17 | 337 | 243 | `TPL1._CRS` 的 `GpioInt`（TrackPoint IRQ） |

**六字段 + `WBBR` 没有任何一个等于 `0x000E0004`/`0x090E0004`。** 全区 24-bit 扫描 0 hit；`PINR()` 30 对 0 命中。

### 2.5 GNVS 不是 presence 表（L2）

本机有三个“设备 absent 但 pin 字段仍有值”的例子：

| 设备 | presence 标志 | 设备状态 | 对应 pin 字段 | 值 |
|---|---|---|---|---|
| `TPL1`（TrackPoint） | `TPLT=0` | `_STA=0` | `GPLI` / `GPLR` | `0x090E0011` / `0x090E0006` |
| `BTH0`（UART BT） | `SDS9=1` | `_STA=0` | `GBTK` | `0x09000004` |
| `FPNT`（指纹） | `FPTT=0` | `_STA=0` | `GFPI` | `0x090E0003` |

结论（L2）：**GNVS 的 GPIO 字段是板级 pin-map 默认值，不是“设备是否存在”的位图。**
因此：
- 某个字段有值 ≠ 设备一定存在；
- **某个字段没有值 / 全区零命中 ≠ 没有设备使用这个 pad**；
- 只能排除“这六个已知 ACPI 字段直接指向 E_4”。

### 2.6 G83/HR 的配置与“可选件”事实（L1）

dynabook G83/HR 2020-11 规格页（S5）确认：

- CPU：i7-1165G7 / i5-1135G7 / i3-1115G4 / Celeron 6305；
- 显示：触摸屏 FHD / 非触摸 FHD / HD / 隐私滤镜 FHD；
- 无线：Wi-Fi 6 + BT 5.1；
- 无线 WAN：**なし** 或 LTE（2021-01 release）；
- 传感器：**指纹传感器 +5,000 円**（可选）、顔認証 +15,000 円、两者 +20,000 円；
- pointing device：clickpad（没有列 AccuPoint）；
- 接口：HDMI×1、LAN×1、USB3.1 Gen1×2、TB4/USB4 Type-C×2（电池 L 机型）。

G83 服务手册（S7）p.27/p.33 确认：

- `指紋センサー(Fingerprint)FFC` 和 `クリックパッドFFC` 都从 system board 上拆下；
- `指紋センサーFFC` 和 `アキュポイントFPC` 都从 **clickpad** 的 connector 上拆下。

也就是说：**指纹 FFC 是从 clickpad 走到主板的独立 FFC**，与 clickpad FFC 并列；指纹信号落在主板 clickpad 连接器附近。GPP_E 组的 SPI1 正是指纹的 SPI 总线，`GFPI=GPP_E_3` 是它的 IRQ。**这是“指纹辅助网络”假设的拓扑基础**。

> **重要 nuance**：`FPTT=0` 只证明固件没有启用指纹，**不等于硬件一定不存在**。G83/HR 的指纹是硬件选项；这台机器可能“没装指纹模块”，也可能“装了但 BIOS 禁用”。两者对 E_4 的解释不同。**物理检查 clickpad 上是否有指纹 sensor 区域**是零风险、必须先做的一步。

---

## 3. GPP_E_4 的寄存器事实（L1）

### 3.1 地址与编号

| 层 | 值 | 依据 |
|---|---|---|
| ACPI/EDK2 `GpioPad` | `0x090E0004` | group `0x0E`=14，pin 4；DSDT `GGRP`/`GNMB` |
| ACPI GPIO number | 324 | `GPCL[14][6]=0x140=320` + 4 |
| Intel community | 4（PCR port `0x6A`） | `GPCL[14][0]=0x006A0000` |
| Linux pinctrl pin | 230 | `tgllp_pins[230]`；GPP_E base 226 |
| Linux GPIO base | 320 | `INTEL_GPP(3, 226, 250, 320)` |
| Pad 名 | `GPP_E_4` | — |
| SoC 默认 NF1 名 | `SATA_DEVSLP_0` | `PINCTRL_PIN(230, "SATA_DEVSLP_0")`（S1） |

寄存器地址（`LPCB=0xFD000000`）：

```
PADCFG0      = LPCB + 0x6A0000 + 0x0A70 + 4*0x10 = 0xFD6A0AB0
PADCFG1      = PADCFG0 + 4                        = 0xFD6A0AB4
GPI_GPE_STS  = LPCB + 0x6A0000 + 0x014C           = 0xFD6A014C
GPI_GPE_EN   = STS + 0x20                         = 0xFD6A016C
HOSTSW_OWN   = LPCB + 0x6A0000 + 0x00BC           = 0xFD6A00BC
PAD_OWN      = LPCB + 0x6A0000 + 0x0040           = 0xFD6A0040
```

### 3.2 PADCFG0 = `0x00080102` 的 decode

对照 Linux `drivers/pinctrl/intel/pinctrl-intel.c`（S2）的宏（行号见 §8）：

| 字段 | 位 | 值 | 含义 |
|---|---:|---:|---|
| `GPIOTXSTATE` | 0 | 0 | TX state = 0（但 TX 被 disabled，见下） |
| `GPIORXSTATE` | 1 | **1** | 采样瞬间 RX = **high** |
| `GPIODIS` | 9:8 | `0b01` | `PADCFG0_GPIODIS_OUTPUT` = TX buffer disabled、RX enabled → **input** |
| `GPIOTXDIS` | 8 | 1 | TX disabled |
| `GPIORXDIS` | 9 | 0 | RX not disabled |
| `PMODE` | 13:10 | 0 | **GPIO**（不是 native function） |
| `GPIROUTNMI` | 17 | 0 | — |
| `GPIROUTSMI` | 18 | 0 | — |
| `GPIROUTSCI` | 19 | **1** | 路由到 **SCI/GPE** |
| `GPIROUTIOXAPIC` | 20 | 0 | 不走 IOAPIC |
| `RXINV` | 23 | **0** | 不反相 → **high 有效** |
| `PREGFRXSEL` | 24 | 0 | — |
| `RXEVCFG` | 26:25 | `0b00` | **level** |

### 3.3 PADCFG1 = `0x00000030`

| 字段 | 位 | 值 | 含义 |
|---|---:|---:|---|
| `TERM` | 12:10 | 0 | 无终端匹配 |
| `TERM_UP` | 13 | 0 | 不是 pull-up |
| bits 4–5 | — | `0b11` | 不在 Linux TERM 字段内；本文不解释（A2 审计） |

按 Linux 的 `intel_config_get_pull()` 语义：`term=0`、`up=0` → **no internal pull**（bias disable）。

### 3.4 其它状态

| 寄存器 | 值 | 解读 |
|---|---|---|
| `GPI_GPE_STS` | `0x14` | bit4=1（E_4），bit2=1（E_2）；bit3=0（E_3，`GFPI`） |
| `GPI_GPE_EN` | `0x10010` | bit4=1（E_4），bit16=1（E_16）；bit3=0 |
| `HOSTSW_OWN` | `0x2080` | bit4=0 → ACPI/firmware owns；bit7/bit13=1 host |
| `PAD_OWN` | 0 | pin4 的 2-bit/4-bit 字段都是 0 → ACPI |

### 3.5 这组配置说明什么（L1/L2）

1. **E_4 是 GPIO 输入，不是 native SATA_DEVSLP0**：`PMODE=0`、`TXDIS=1`、`RXDIS=0`。所以“SATA DEVSLP native 功能正在工作”可以直接排除（L4）。
2. **没有内部上下拉**：高电平来自板级（外部 pull-up、模块空闲态、或悬空）。
3. **level-high、不反相、SCI=1**：GPE 在 pad 为高时断言。这不是典型“低有效设备 IRQ”的配置；如果板级网络是低有效 IRQ，这个配置本身就是极性错误。
4. **ACPI/firmware owns**：Linux pinctrl 不会碰它；它不是 OS 驱动申请的 GPIO。
5. **`GEN bit4=1` + `STS bit4=1`**：这是 GPP_E 组里唯一 `STS&GEN` 的 bit4；E_16 有 `GEN=1` 但 `STS=0`。这解释了为什么只有 E_4 持续把 0x6F 拉起。
6. **`GFPI=E_3` 的 `GEN bit3=0`、`STS bit3=0`**：固件没有把 absent 的指纹 IRQ 使能为 GPE。这是“E_4 ≠ 指纹 IRQ”的直接对照。

> Caveat：以上依赖 E3b pad 读有效。若 B2/A2 判定该读无效，则 §3.2–3.5 的“输入/no-pull/high/level”结论需要重做；但 `PMODE=0`、`SCI=1`、`GEN/STS bit4` 的结构性结论仍来自 raw 值，可作为待复核的 L1。

---

## 4. GPP_E 组与板级拓扑

### 4.1 Linux TGL-LP pin 表（L1，S1）

`pinctrl-tigerlake.c` 的 GPP_E 段（pin 226–250，GPIO base 320）：

| Linux pin | GPIO | 名称 | 备注 |
|---:|---:|---|---|
| 226 | 320 | `SATAXPCIE_0` | SATA |
| 227 | 321 | `SPI1_IO_2` | **指纹 SPI1** |
| 228 | 322 | `SPI1_IO_3` | **指纹 SPI1** |
| 229 | 323 | `CPU_GP_0` | `GFPI` = 指纹 IRQ |
| **230** | **324** | **`SATA_DEVSLP_0`** | **目标 pad** |
| 231 | 325 | `SATA_DEVSLP_1` | SATA |
| 232 | 326 | `GPPC_E_6` | `GPLR` = TrackPoint reset |
| 233 | 327 | `CPU_GP_1` | — |
| 234 | 328 | `SPI1_CS1B` | 指纹 SPI1 |
| 235 | 329 | `USB2_OCB_0` | USB OC |
| 236 | 330 | `SPI1_CSB` | 指纹 SPI1 |
| 237 | 331 | `SPI1_CLK` | 指纹 SPI1 |
| 238 | 332 | `SPI1_MISO_IO_1` | 指纹 SPI1 |
| 239 | 333 | `SPI1_MOSI_IO_0` | 指纹 SPI1 |
| 240 | 334 | `DDSP_HPD_A` | display HPD |
| 241 | 335 | `ISH_GP_6` | ISH |
| 242 | 336 | `ISH_GP_7` | ISH（`GEN=1, STS=0`） |
| 243 | 337 | `GPPC_E_17` | `GPLI` = TrackPoint IRQ |
| 244–249 | 338–343 | `DDP1/2/A_CTRLCLK/DATA` | display |
| 250 | 344 | `SPI1_CLK_LOOPBK` | — |

**拓扑事实（L1/L2）**：

- GPP_E 组在**这块板的 pin map**里确实被设备使用：指纹 SPI1（E_1/E_2/E_8/E_10–E_13）、指纹 IRQ（E_3）、TrackPoint reset（E_6）、TrackPoint IRQ（E_17）。本机这两个设备都 absent，但 pin map 仍然保留。
- E_4 是这组里**唯一一个 `STS=1 & GEN=1` 的未被引用 pad**；E_16（`ISH_GP_7`）也 `GEN=1`，但 `STS=0`，而且同样没有 ACPI 消费者。
- E_4 的默认 NF1 名是 `SATA_DEVSLP_0`，但 **`PMODE=0`**，所以它不是 SATA 功能；名字只是 SoC 默认功能名。

### 4.2 为什么“默认 pin 名”不能当板级网络名（L2，S3/S4）

coreboot Starbook 的例子：

- **TGL 版本**：`PAD_NC(GPP_E4, NONE)` —— 同一个 TGL-LP pad 在一台 NVMe-only 的 TGL 主板上是 **NC**（S3）。
- **RPL 版本**：`PAD_CFG_GPO(GPP_E4, 0, DEEP)`，并在 devicetree 里作为 `dfp[0].power_gpio`（USB4 retimer power）使用（S4）。
- 同一个文件里 `GPP_E6` 在 Starbook 是 `JTAG ODT`，在 Dynabook 是 TrackPoint reset；`GPP_E3` 在 Starbook 是 Wi-Fi enable，在 Dynabook 是指纹 IRQ。

结论：**TGL-LP 的默认功能名只是 SoC 复用表的 NF1 标签；板级网络可以完全不同，也可以是 NC。**
因此 `SATA_DEVSLP_0` 只能作为“这个 pad 的 SoC 默认功能”，不能作为“这块板的网络名”。

### 4.3 GNVS 消费者的 DSDT 事实（L1）

| 字段 | 消费者 | DSDT 行 | 资源类型 | 备注 |
|---|---|---|---:|---|
| `GPDI` | `I2C0..I2C3.TPD0` | 63569 / 63908 / 64247 / 64586 | `GpioInt` Level/ActiveLow/ExclusiveAndWake | 触摸板 IRQ；本机 `TPDM=1`，`_CRS` 走 `Interrupt()` 而非 `GpioInt` |
| `GPLI` | `I2C0..I2C3.TPL1` | 63723 / 64062 / 64401 / 64740 | `GpioInt` Level/ActiveLow/Exclusive | TrackPoint IRQ；本机 `TPLT=0`，absent |
| `GBTK` | `UA00.BTH0` | 56045–56046 | `GpioIo` OutputOnly | BT kill；本机 `SDS9=1`，absent |
| `GBTI` | `UA00.BTH0` | 56045–56068 | `GpioInt` Edge/ActiveLow/ExclusiveAndWake | BT IRQ；本机 0 |
| `GFPS` | `SPI1/SPI2.FPNT` | 64990 / 65178 | `GpioIo` OutputOnly | 指纹 power/reset；本机 0 |
| `GFPI` | `SPI1/SPI2.FPNT` | 64991 / 64993 / 65179 / 65181 | `GpioInt` Level/ActiveLow/ExclusiveAndWake | 指纹 IRQ；本机 E_3 |

**没有任何 DSDT/SSDT 的 `GpioInt`/`GpioIo` 引用 group14/pin4。** 这条 L1 事实与 E3b 的 GNVS 零命中一致：E_4 不是任何**已知 ACPI 设备资源**。

### 4.4 “零命中”能说明什么、不能说明什么（L2）

能说明：
- E_4 不是 `GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI` 之一；
- E_4 不是任何 `GpioInt/GpioIo` 的 pin list 值；
- E_4 不是任何 `PINR()` 的 group/pin 对。

不能说明：
- E_4 没有连接任何设备。因为 GNVS 是 pin-map 默认值，可能对 absent/可选设备仍赋值；也可能某个设备的 ACPI 描述不在这份 DSDT/SSDT 里（例如触摸屏的独立 SSDT、BIOS 运行时的 GPIO 表）。
- E_4 是 NC/strap。它也可能是某个设备的辅助信号，只是 ACPI 没有描述。

---

## 5. 候选逐项分析

> 每个候选给：支持证据、反证、级别、只读区分方法。
> “L4”只排除**该设备在 ACPI/GNVS 中描述的那一个信号**；不排除该设备还有另一个未描述的板级信号落在 E_4（那种情况会标 L3）。

### 5.1 指纹 IRQ（`GFPI`）— **L4**

| 项 | 内容 |
|---|---|
| 支持 | GPP_E 是指纹 SPI1 组；E_4 紧邻 E_3；指纹是可选件。 |
| 反证（L1） | `GFPI=0x090E0003` → **E_3**，不是 E_4；`FPNT._CRS` 的 `GpioInt` 用 `GNUM(GFPI)`；E_3 的 `GEN=0`、`STS=0`；E_4 没有任何 ACPI 字段。 |
| 结论 | **E_4 不是指纹 IRQ。** 如果它是，带指纹的 G83/HR 在 Windows 下指纹不可能工作（GNVS/ACPI 全指向 E_3）。 |
| 只读区分 | 已在 E3b 完成：GNVS + DSDT + GEN/STS 三者一致。无需新实验。 |

### 5.2 指纹 power/reset（`GFPS`）— **L3**

| 项 | 内容 |
|---|---|
| 支持 | `FPNT._CRS` 的 `BBUF` 是 `GpioIo OutputOnly`，pin = `GNUM(GFPS)`；FPC/SPI 指纹通常有 `RST_N`/power enable；GPP_E 是指纹组；本机 `FPTT=0`，`GFPS=0`。如果 BIOS 只在 `FPTT!=0` 时填 `GFPS`，那么“带指纹的同一块板”很可能把 `GFPS` 指到 E_4。E_4 是 input-high，符合“无指纹时 reset 网络被板级上拉、BIOS 不驱动”的状态。 |
| 反证 | `GFPS=0` 本身不指向 E_4；如果 E_4 是 GFPS，为什么 BIOS 在 `GFPI` 仍填 E_3 的情况下不填 GFPS？可能因为 GFPS 是“按传感器类型/存在性条件填充”，也可能因为 E_4 不是 GFPS。E_4 的 `SCI=1/GEN=1` 对一个 reset/power 输出是**不合理**的（reset 不是 wake source），需要额外的 BIOS bug。 |
| 级别 | **L3**（拓扑合理，但没有直接字段/boardview）。 |
| 只读区分 | 找一台**带指纹的 G83/HR（同 PCR10N）**，读 GNVS `GFPS`：<br>• 若 `GFPS == 0x090E0004`（或 `0x000E0004`）→ 强支持；<br>• 若 `GFPS` 是别的 pin（如 GPP_E_0/E_5）→ 否证 E_4=GFPS；<br>• 若仍为 0 → GFPS 字段不可靠，改看 E_4 的 PADCFG/level。 |
| 额外检查 | 目视 clickpad 是否有指纹 sensor；若本机其实有指纹但 `FPTT=0`（禁用），则“absent 上拉”前提不成立，需重新解释。 |

### 5.3 指纹 detect / 第二 wake — **L3**

| 项 | 内容 |
|---|---|
| 支持 | 指纹 FFC 是从 clickpad 到主板的独立 FFC（服务手册 p.27/p.33）；clickpad 模块可能带“fingerprint present”strap；无指纹的 clickpad 可能把该 pin 留空/上拉 → E_4 高。BIOS 可能把该 pin 作为“指纹模块事件/wake”使能 GPE。E_4 是 input、无内部 pull、外部高，符合“模块 absent + 板级 pull-up”。 |
| 反证 | FPC1020 这类 sensor 的接口只有 SPI + IRQ + `RST_N`，没有独立 detect/wake pin（S20）；如果 G83/HR 用的是 FPC，第二 wake 线不存在。没有 ACPI/GNVS 字段指向 E_4；没有 boardview 证明 FFC 有 detect 脚。 |
| 级别 | **L3**（比 5.2 更弱，因为需要“未文档化的第二信号”）。 |
| 只读区分 | 对比**带指纹 vs 不带指纹**的同型 clickpad FFC：<br>• 若带指纹时 E_4 低、absent 时高 → detect/second wake 支持；<br>• 若带指纹时 E_4 仍是高/GEN=1 → 否证；<br>• 用万用表/boardview 查 FFC 的 detect 脚（非软件只读，需另行授权）。 |

### 5.4 触摸板 IRQ / wake（`GPDI`）— **L4**

| 项 | 内容 |
|---|---|
| 支持 | 触摸板是 wake source，E_4 是 input-high；如果触摸板 IRQ 落在 E_4，风暴可解释。 |
| 反证（L1） | `GPDI=0x09000014` → **GPP_B_20**；`TPD0._CRS` 用 `GNUM(GPDI)`；本机 `TPDM=1`，`_CRS` 走 `Interrupt()` 而非 `GpioInt`；触摸板在 I2C0，电源/reset 在 GPP_C（`GPI1`/`TPP1`/`TPR1`）。E_4 与触摸板无任何 ACPI 关联。 |
| 结论 | **E_4 不是触摸板 IRQ/wake/power/reset。** 第一轮 D 的“`GPDI=g14p4` 首要待测”假设被 E3b **直接否证**。 |
| 只读区分 | 已在 E3b 完成；触摸板动作不会改变 E_4（§7 可复核）。 |

### 5.5 TrackPoint IRQ / reset（`GPLI`/`GPLR`）— **L4**

| 项 | 内容 |
|---|---|
| 支持 | TrackPoint 在 GPP_E 组（E_17/E_6），E_4 同组；如果 E_4 是第三个 TrackPoint 信号，可能。 |
| 反证（L1） | `GPLI=0x090E0011` → **E_17**；`GPLR=0x090E0006` → **E_6**；本机 `TPLT=0`，`TPL1._STA=0`（absent）；规格页 pointing device 只列 clickpad，没有 AccuPoint。 |
| 结论 | **E_4 不是 TrackPoint IRQ/reset。** |
| 只读区分 | 已在 E3b 完成；TrackPoint 动作（如果硬件存在）不会改变 E_4。 |

### 5.6 蓝牙（`GBTK`/`GBTI`）— **L4**

| 项 | 内容 |
|---|---|
| 支持 | BT 是 wake source；如果 `GBTI` 落在 E_4，风暴可解释。 |
| 反证（L1/L2） | `GBTK=0x09000004` → **GPP_B_4**；`GBTI=0`；`BTH0._STA` 要求 `SDS9==2`，本机 `SDS9=1` → BTH0 absent。实际 BT 是 AX201 的 **USB** `hci0`（dmesg），不是 BTH0 UART。 |
| 结论 | **E_4 不是 BT IRQ/kill。** |
| 只读区分 | 已在 E3b + dmesg 完成；BT 开关（rfkill，需另行授权）不应改变 E_4。 |

### 5.7 WWAN（`WWKP`/`WBBR`）— **L4（ACPI 信号）；L3（未文档化 strap，低优先级）**

| 项 | 内容 |
|---|---|
| 支持 | G83/HR 有 LTE 选项；WWAN 是 wake source；absent 时 presence strap 可能为高。 |
| 反证（L1） | `WBBR=0x090B000A` → **GPP_C_10**；`WWKP=0x090B0009` → **GPP_C_9**（Agent D）；本机 PCI/USB 没有 WWAN 模块；SMBIOS 端口表没有 WWAN。E_4 与 ACPI 描述的 WWAN 信号无关。 |
| 结论 | **E_4 不是 ACPI 描述的 WWAN wake/control。** 一个未文档化的 WWAN presence strap 仍属 L3，但没有正面证据；优先级低。 |
| 只读区分 | 找一台带 LTE 的同型机，读 E_4；若 LTE 机型 E_4 低、非 LTE 高 → strap 支持；若不变 → 否证。 |

### 5.8 EC — **L4**

| 项 | 内容 |
|---|---|
| 支持 | EC 是低功耗设备，可能用 GPIO wake。 |
| 反证（L1） | EC `_GPE=0x6E`（DSDT 93322）；EC 走 eSPI；LID/AC/power button 都通过 EC/GFX0；GPP_E_4 不是 EC 的 ACPI 资源。 |
| 结论 | **E_4 不是 EC SCI/wake。** |
| 只读区分 | 已在 DSDT 完成；EC 事件（lid/AC/power）不应改变 E_4。 |

### 5.9 USB-C PD / UCSI — **L4**

| 项 | 内容 |
|---|---|
| 支持 | USB-C PD alert 是常见 wake source；G83/HR 有 2× TB4。 |
| 反证（L1） | `\_SB.UBTC`（USBC000/PNP0CA0）`_DEP` 指向 EC；UCSI 由 EC 管理（SSDT-10）；DSDT 没有 TCPC GPIO 资源；PD alert 不走 PCH GPIO。 |
| 结论 | **E_4 不是 USB-C PD alert/UCSI。** |
| 只读区分 | 插拔 USB-C 充电器/设备，观察 E_4 与 `gpe6F`（§7）；预期不变。 |

### 5.10 SATA DEVSLP native function — **L4**

| 项 | 内容 |
|---|---|
| 支持 | 默认 NF1 名是 `SATA_DEVSLP_0`；GPP_E_4/E_5 是 DEVSLP 对。 |
| 反证（L1/L2） | `PADCFG0.PMODE=0` → **GPIO**，不是 native function；PCI 没有 `00:17.0` SATA controller；G83/HR 只提供 PCIe/NVMe SSD；`SAT0` 只是 DSDT 容器，没有 PCI function。 |
| 结论 | **SATA DEVSLP native 功能在本机没有启用/没有设备。** 不能把 `SATA_DEVSLP_0` 当成“正在工作的 SATA 信号”。 |
| 只读区分 | 已在 PCI + PADCFG 完成。若要排除“board net 仍是 DEVSLP trace”，需要 boardview 或 SATA 机型对比（§5.11）。 |

### 5.11 SATA_DEVSLP_0 网络 / board strap / NC — **L3**

| 项 | 内容 |
|---|---|
| 支持 | 默认名是 `SATA_DEVSLP_0`；本机无 SATA；E_4 是 input、no-pull、high；如果 board 把未使用的 DEVSLP trace 上拉/悬空，E_4 就是高。TGL Starbook 参考设计把 `GPP_E4` 标为 `PAD_NC`（S3），证明“TGL + NVMe-only → E_4 NC”是现实存在的设计。 |
| 反证 | `SCI=1/GEN=1` 对一根静态 SATA/strap 线是不合理的；SATA DEVSLP 不是 wake source。若 BIOS 只是“把 GPIO 表原样搬过来”，可能解释，但需要 BIOS 表证据。`PMODE=0` 说明它不是 SATA 功能，只是同一根 trace 上的 GPIO/strap。 |
| 级别 | **L3**（“SATA 相关网络或 NC/strap”是合理的，但不能确认是 DEVSLP 本身）。 |
| 只读区分 | • boardview/主板照片查 E_4 到 M.2/连接器的走线；<br>• 读 M.2 socket keying（B+M vs M）和 SATA 机型对比；<br>• 若某台同板机有 SATA SSD，读 E_4 是否被 SATA controller 驱动（PMODE 是否变 1）。 |

### 5.12 SD 读卡器 — **L4**

| 项 | 内容 |
|---|---|
| 支持 | SD 插拔是 wake source；G83/HR 有 microSD。 |
| 反证（L1/L2） | RTS522A 是 PCIe `57:00.0`；ACPI SD wake 是 `PSW2=GPP_C_4`；E2 的插卡/拔卡/再插卡实验 `gpe6F` 稳态 352.4/352.4/352.3/s，无变化；RTS522A 作为 PCIe reader 自带 SD card detect，通常不走 PCH GPIO `[INFERENCE]`。 |
| 结论 | **E_4 不是 SD card detect/wake。** |
| 只读区分 | 已在 E2 完成；§7 可复核。 |

### 5.13 触摸屏 IRQ / wake — **L3**

| 项 | 内容 |
|---|---|
| 支持 | G83/HR 有触摸屏选项；Windows driver scan（G83/HS，同一 2nd-gen 平台）出现 `HID-compliant touch screen` + `I2C HID Device`（触摸屏**可能**是 I2C HID，但不是该 scan 的直接证明）；触摸屏是天然 wake source；本机非触摸，触摸 IRQ 网络可能 absent 高。BIOS 可能共享 GPIO 表，给触摸 IRQ 使能 GPE。 |
| 反证 | 本机 DSDT/SSDT **没有触摸设备**（没有 `PNP0C50` 之外的 touchscreen HID；没有 touch 的 `_CRS`）；GPP_E 组不是 I2C 组（I2C0 在 GPP_C，触摸板 IRQ 在 GPP_B_20）；触摸屏的 I2C/IRQ 更可能在别的 group。没有证据表明 touch IRQ = E_4。 |
| 级别 | **L3（偏低）**。功能解释好，拓扑证据弱。 |
| 只读区分 | 找一台**带触摸屏的 G83/HR**，读它的 DSDT/SSDT 中 touch device 的 `_CRS` GpioInt pin：<br>• 若 pin = g14/pin4 → 强支持；<br>• 若 pin 是别的 → 否证；<br>• 若 touch 机型 E_4 低/不变 → 否证。 |

### 5.14 其他 board strap / 未文档化 wake（传感器、hall、smart card 等）— **L3**

| 项 | 内容 |
|---|---|
| 支持 | E_4 是 input、no-pull、high、firmware-owned、SCI/GPE；这可以是任意一个板级 strap 或未描述 wake。 |
| 反证 | 没有正面证据；SMBIOS 没有 smart card/NFC；ALS/NFC 设备不在 DSDT；LID/AC/power 已由 EC 处理。 |
| 级别 | **L3**（“未知 strap”是排除法剩下的桶，不是具名结论）。 |
| 只读区分 | 需要 boardview 或跨 SKU 对比；软件侧只能通过“所有被动动作都不改变 E_4”来支持“静态/未连接”，但不能命名。 |

### 5.15 Lid / AC / power button — **L4**

| 项 | 内容 |
|---|---|
| 支持 | 都是 wake source；如果 E_4 是 lid/AC，风暴会随开合盖/插拔 AC 变化。 |
| 反证（L1） | `LID` 用 `PC00.GFX0.CLID`/`LIDO`（74139–74152）；`ADP1` 用 EC `_PSR`；power button 走 EC `_Q10`/GPE 0x6E；都不是 GPP_E_4。 |
| 结论 | **E_4 不是 lid/AC/power button。** |
| 只读区分 | §7 的开合盖/插拔 AC 实验；预期 E_4 不变。 |

---

## 6. 特别分析：“指纹设备不存在但 GPP_E_4 被拉高”

### 6.1 先把“设备不存在”拆成三种情况

| 情况 | 含义 | 对 E_4 的预期 |
|---|---|---|
| **A. 硬件真的没有**（SKU 没选指纹） | clickpad 是无指纹版本；指纹 FFC 不存在或空置 | 指纹相关网络在主板侧 open；若有板级 pull-up → 高；若 NC → 悬空/不定 |
| **B. 硬件有，但 BIOS 禁用**（`FPTT=0` 只是策略） | clickpad 有指纹 sensor，FFC 已接；BIOS setup 关闭指纹 | 指纹网络可能被模块驱动/上拉；E_4 可能是 reset 高/ idle 高，也可能是模块驱动的低 |
| **C. 硬件有，BIOS 也启用，但 OS 没驱动** | `FPTT!=0`，`FPNT._STA=15` | 指纹 IRQ 应在 E_3；E_4 若是辅助网络，可能被驱动重配 |

本机 `FPTT=0` 只能区分“BIOS 没启用”，**不能区分 A 和 B**。因此第一步是**目视 clickpad**：G83/HR 的指纹在 clickpad 上（S6/S7），有指纹的 clickpad 在左上角有一个 sensor 区域/开孔。若目视有 sensor，则本机是 B/C，不是 A；若没有，则是 A。

### 6.2 如果 E_4 是“指纹 IRQ” — 已被否证（L4）

- `GFPI=GPP_E_3`，`FPNT._CRS` 用 `GNUM(GFPI)`；
- E_3 的 `GEN=0`、`STS=0`；
- 如果 E_4 是 IRQ，带指纹的机器在 Windows 下不会工作。

**所以“指纹设备不存在但 E_4 高”不能解释为“指纹 IRQ 被拉高”。**

### 6.3 如果 E_4 是“指纹 power/reset” — 可能（L3）

FPC1020 的 `RST_N` 是低有效 reset；无指纹/禁用时，主板可能用 pull-up 把 `RST_N` 保持高（deasserted）。如果 E_4 就是 `RST_N`/power enable 网络：
- 无指纹 → 板级 pull-up → 高；
- 有指纹 → PCH/驱动把它配成 output，按 `GFPS` 时序驱动；
- BIOS 默认把该 pad 配成 input + SCI/GPE（不合理，但是可能的 GPIO 表默认）→ 风暴。

支持点：
- GPP_E 是指纹组；E_4 紧邻 `GFPI=E_3`；
- `GFPS=0` 可能是因为 `FPTT=0`（按存在性条件填充）；
- E_4 是 input-high，符合“无指纹时 reset 网络被上拉”的状态。

反证/缺口：
- `GFPS=0` 没有指向 E_4；
- 一个 reset/power 输出被配成 SCI/GPE 是明显的 firmware bug，需要额外解释；
- 没有 boardview 证明 E_4 连到指纹 FFC 的 `RST_N`/power 脚。

**判别**：读一台带指纹的 G83/HR 的 `GFPS`：
- `GFPS=E_4` → 强支持；
- `GFPS=其他 pin` → 否证 E_4=GFPS；
- `GFPS=0` → 字段不可靠，改看 E_4 的 PADCFG/level。

### 6.4 如果 E_4 是“指纹 detect / 第二 wake” — 可能（L3）

- 指纹 FFC 是从 clickpad 到主板的独立 FFC；clickpad 模块可能带“fingerprint present”strap；
- 无指纹 clickpad → strap open/pull-up → 高；
- BIOS 可能把该 pin 当作“指纹模块事件/wake”使能 GPE。

支持点：拓扑最自然；input-high 与 absent pull-up 一致。
反证：FPC1020 只有 SPI+IRQ+RST，没有独立 detect/wake（S20）；没有 ACPI 字段；没有 FFC pinout。
**判别**：带指纹 vs 不带指纹的同型 clickpad，E_4 是否从高变低；FFC 是否有 detect 脚。

### 6.5 如果 E_4 与指纹无关 — 也可能（L3）

- SATA DEVSLP 残留/board strap/NC（§5.11）；
- 触摸屏 IRQ（§5.13）；
- 其他未文档化 wake/strap（§5.14）。

这些情况下，“指纹不存在”只是**巧合**：E_4 的高电平与指纹无关，指纹只是同一 GPP_E 组里另一个 absent 设备。

### 6.6 结论

**“指纹设备不存在但 GPP_E_4 被拉高”是可能的，但最合理的版本不是“指纹 IRQ”，而是：**
1. 指纹模块的**辅助网络**（power/reset/detect/第二 wake）在 absent 时被板级上拉为高；或
2. E_4 与指纹无关，是 SATA/strap/NC/触摸屏等其他未描述网络。

现有数据不能在这两者之间判定。**决定性实验是跨设备对比**：带指纹/不带指纹、带触摸/不带触摸、带 LTE/不带 LTE 的同型机，读 `GFPS`、E_4 的 PADCFG/level/STS/EN。单机上的开合盖/触摸板/插拔实验只能排除 L4 候选，不能命名 E_4。

---

## 7. 只读实验矩阵（设计，不执行）

> 目标：在不写任何寄存器/不重启/不改 EFI/BIOS 的前提下，区分“静态高/strap/NC”与“某个设备网络”，并尽量缩小候选。
> 所有命令均为读取；不执行 `devmem` 写、不写 sysfs、不 `gpioset`、不 `i2cdetect -y`、不 `rfkill`、不 `modprobe -r`、不重启。

### 7.1 E0 — 前置检查（fail closed）

| 检查 | 命令/读取 | 通过条件 |
|---|---|---|
| DSDT 哈希 | `sha256sum /sys/firmware/acpi/tables/DSDT` | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` |
| ACPI NVS | `cat /proc/iomem` | GNVS/PNVA/SANV 在 `ACPI Non-volatile Storage`，不是 `System RAM` |
| GPI0 窗口 | `cat /proc/iomem` / `int34c5-resources.txt` | `LPCB+0x6A0000` 窗口存在且属于 `INT34C5` |
| pinctrl 驱动 | `ls /sys/bus/acpi/devices/INT34C5:00` | 存在；`pinctrl_tigerlake` 已加载 |
| GNVS 基址 | 解析 DSDT `OperationRegion (GNVS, SystemMemory, ...)` | 与 E3b 已知值一致，否则拒绝 |
| pad 读 plausibility | 读 `0xFD6A0AB0` | 不是 `0xFFFFFFFF`；否则标记 invalid |
| 安全 | `cmdline` 含 `iomem=relaxed`；`/dev/mem` 只读打开 | 是 |

### 7.2 E1 — 静态清单（read-only）

| 项 | 读取 | 目的 |
|---|---|---|
| GPE 计数 | `/sys/firmware/acpi/interrupts/gpe6F`、`gpe6E` | 基线速率/flags |
| ACPI 设备 | `/sys/bus/acpi/devices/*/{hid,status,path}` | TPD0/BTH0/FPNT/TPL1/UBTC/EC 状态 |
| PCI | `lspci -nn` | 确认无 `00:17.0` SATA；RTS522A/AX201/NVMe |
| USB | `lsusb` | BT/摄像头/指纹（若有） |
| I2C | `ls /sys/bus/i2c/devices` | touchpad/touchscreen |
| SPI | `ls /sys/bus/spi/devices` | 指纹（若有） |
| pinmux | `/sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins` | pin 230 的 owner（driver/UNCLAIMED） |
| pinconf | `/sys/kernel/debug/pinctrl/INT34C5:00/pinconf-pins` | pin 230 的 pull/direction/mode（人可读） |
| gpio | `/sys/kernel/debug/gpio`；`gpioinfo` | line 230 的 consumer/direction/level |
| 电源 | `/sys/class/power_supply/*/online` | AC 状态 |

### 7.3 E2 — pad 采样器（只读）

对以下 pad 读 `PADCFG0`、`PADCFG1`、`GPI_GPE_STS`、`GPI_GPE_EN`、`HOSTSW_OWN`、`PAD_OWN`：

| 组 | pad | 用途 |
|---|---|---|
| 目标 | GPP_E_4（pin 230 / 0xFD6A0AB0） | 主对象 |
| 同组对照 | GPP_E_0/E_2/E_3/E_5/E_6/E_7/E_10–E_13/E_16/E_17 | 已知/未知/absent 设备、SPI1、TrackPoint、ISH |
| 已知设备 | GPP_B_20（touchpad IRQ）、GPP_C_18/C_7/C_17（touchpad power/reset）、GPP_C_4（SD wake）、GPP_C_9/C_10（WWAN）、GPP_C_23（WLAN） | 与 E_4 的 PADCFG 形态对比 |
| 其它 | GPP_E_14/E_18–E_24（display）、GPP_E_15/E_16（ISH） | 判断 E_4 是否像 display/ISH 配置 |

采样方式：
- `O_RDONLY` + `mmap(PROT_READ)`；4 字节对齐读；
- 每个 pad 1 kHz × 2 s × 5 次；记录 min/max/last、unique values、transition count；
- 同时读 `gpe6F` 计数，计算 delta/2s；
- 若任何读为 `0xFFFFFFFF`，标记 invalid 并停止该 pad。

### 7.4 E3 — 被动物理动作矩阵

每个动作：2 s baseline → 动作 → 2 s 采样 → 恢复；记录 E_4 level/transitions、`gpe6F`/`gpe6E` delta、dmesg（只读）。

| # | 动作 | 预期若 E_4 属于该设备 | 预期若 E_4 是静态/其它 |
|---:|---|---|---|
| 1 | 合盖 3 s，开盖 | E_4 变低/计数停（lid） | 不变 |
| 2 | 手指在触摸板滑动/点击 | E_4 翻转（touchpad） | 不变 |
| 3 | 手指按指纹区域（若有） | E_4 翻转/变低（fingerprint） | 不变 |
| 4 | 手指按 TrackPoint（若有） | E_4 翻转（trackpoint） | 不变 |
| 5 | 插/拔 AC | E_4 翻转（AC） | 不变 |
| 6 | 插/拔 microSD | E_4 翻转（SD） | 不变 |
| 7 | 插/拔 USB-A 设备 | E_4 翻转（USB OC/设备） | 不变 |
| 8 | 插/拔 USB-C 充电器（两个口） | E_4 翻转（PD/UCSI） | 不变 |
| 9 | 插/拔 USB-C 设备（两个口） | E_4 翻转（USB4/TBT） | 不变 |
| 10 | 插/拔 Ethernet | E_4 翻转（LAN） | 不变 |
| 11 | 静置 30 s | 不变（漂移对照） | 不变 |

> 这些都是**用户级物理动作**，不是寄存器/sysfs 写。仍然不执行；只设计。

### 7.5 E4 — 跨机/跨 SKU 对比（只读，最有判别力）

| 对比机 | 读取 | 判定 |
|---|---|---|
| **带指纹的 G83/HR（同 PCR10N）** | GNVS `GFPS`、`GFPI`；E_4 PADCFG0/1、STS/EN、level | `GFPS=E_4` → 5.2 支持；`GFPS=其他` → 5.2 否证；E_4 低/STS=0 → 指纹相关 |
| **带触摸屏的 G83/HR** | touch device `_CRS` 的 GpioInt pin；E_4 | touch IRQ = g14/pin4 → 5.13 支持；否则否证 |
| **带 LTE 的 G83/HR** | E_4 | LTE 机型 E_4 低/不变 → WWAN strap 支持/否证 |
| **不同 BIOS 版本的 G83/HR** | E_4 PADCFG/STS/EN | 若新 BIOS 改了 E_4 配置，说明是 BIOS 表问题 |
| **同代 X30L-J / PCR10U（若可）** | `GFPS`/E_4 | 兄弟板对比，帮助判断 PCR10N 的 pin map |

### 7.6 E5 — 离线 BIOS/ACPI 对比（不刷写）

- 收集不同 G83/HR BIOS 版本的 DSDT/SSDT/BIOS GPIO 表（如果有 dump）；
- 在 BIOS 组件的 GPIO 表里搜 `GPP_E_4`/`0x090E0004`/`SATA_DEVSLP`；
- 对比 `FPTT`/`TPLT`/`SDS9` 不同 SKU 的 GNVS 值；
- 不下载/执行 BIOS updater（遵守 brief）。

### 7.7 E6 — 物理目视（非软件）

- clickpad 是否有指纹 sensor 区域（区分“没装” vs “禁用”）；
- 指纹 FFC / clickpad FFC 是否存在、连接器是否空置；
- 主板照片/boardview 上 E_4 的走线（如果有）；
- M.2 socket keying（B+M vs M）和 SATA 支持。

### 7.8 解释规则

| 观察 | 解释 |
|---|---|
| E_4 静态 1、无翻转、`gpe6F` ~352/s 不随任何动作变 | 静态高源：strap/NC/absent pull-up；不能命名 |
| E_4 随某动作翻转，`gpe6F` 速率变化 | 该设备是源/使能；用该设备的 ACPI/GNVS pin 交叉核对 |
| 某设备 present 时 E_4 低，absent 时高 | presence strap（指纹/触摸/LTE 等） |
| 所有 SKU 的 E_4 都高/GEN=1 | 板级 strap/NC，与选项无关 |
| `pinmux-pins` 显示 driver owner | 设备 IRQ；否则 firmware/ACPI/strap |
| `pinconf-pins` 显示 pull-up | 内部上拉；否则外部/悬空 |
| `gpe6F` 速率降为 0 但 E_4 仍高 | GPE 使能/dispatch 被其它因素关闭，不是 pad 变低 |

---

## 8. 来源表

> 访问日期均为 **2026-11-28**（本地文件除外）。URL 是调查时实际读取的地址。

| ID | 来源 | URL/路径 | 支持的内容 |
|---|---|---|---|
| S1 | Linux `pinctrl-tigerlake.c`（torvalds/linux master） | https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c | TGL-LP pin 226–250；pin 230 = `SATA_DEVSLP_0`；GPP_E GPIO base 320；community 映射 |
| S2 | Linux `pinctrl-intel.c`（torvalds/linux master） | https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-intel.c | PADCFG0/1 位定义（RXEVCFG/PMODE/GPIODIS/RXSTATE/TERM） |
| S3 | coreboot Starbook TGL `gpio.c` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/mainboard/starlabs/starbook/variants/tgl/gpio.c | `PAD_NC(GPP_E4, NONE)`；GPP_E6 用作 JTAG ODT；默认名 ≠ 板级网络 |
| S4 | coreboot Starbook RPL `gpio.c` + `devicetree.cb` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/mainboard/starlabs/starbook/variants/rpl/gpio.c ; https://raw.githubusercontent.com/coreboot/coreboot/main/src/mainboard/starlabs/starbook/variants/rpl/devicetree.cb | `GPP_E4` 用作 USB4 retimer power GPIO；同一 pad 可完全改用途 |
| S5 | dynabook G83/HR 2020-11 规格页 | https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/spec.html | i7-1165G7；指纹可选；触摸屏可选；LTE 可选；TB4×2；clickpad |
| S6 | dynabook G83/HS 目录 PDF | https://dynabook.com/b/catalog/dbi-269-g83hs.pdf | 指纹在 clickpad 上；microSD；TB4；NVMe；指纹/触摸选项 |
| S7 | dynabook G83 服务手册 PDF | https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/MM_G83_Jp_r01.pdf | p.27/p.33：fingerprint FFC 与 clickpad FFC 都从 system board/clickpad 拆下；指纹 FFC 连接 clickpad |
| S8 | Intel 500 Series PCH Datasheet — Native Function and TERM Bit Setting | https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/003/native-function-and-term-bit-setting | PADCFG1 DW1 的 TERM 字段/native function 动态终端 |
| S9 | 本地 DSDT | `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | GNVS 字段 1055–1061；TPD0 63660；TPL1 63843；BTH0 56079；FPNT 64936；LID 74139；EC 93322；SAT0 20333 |
| S10 | 本地 PCI 信息 | `Captures/SysReport-20261127-0451/PCI/PCIInfo.txt` | 无 `00:17.0` SATA；RTS522A；AX201；NVMe；TB4 |
| S11 | 本地 SMBIOS | `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin`（strings） | G83/HR、PCR10N、BIOS 8.60、SKU、端口列表 |
| S12 | E3b GNVS 输出 | `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt` | GNVS 六字段值；FPTT/TPLT/SDS；全区扫描 0 hit |
| S13 | E3b pad 输出 | `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | PADCFG0/1、STS/EN/HOSTSW/PAD_OWN |
| S14 | Agent A 报告 | `E3B-INVESTIGATION/agents/A-gpio-mapping.md` | GPCL[14]、community 4、0x6F 2-tier、GPIO 324/Linux 230 |
| S15 | Agent D 报告 | `E3B-INVESTIGATION/agents/D-gnvs-device-mapping.md` | GNVS 偏移/消费者；第一轮 `GPDI=g14p4` 待测假设 |
| S16 | Agent C 报告 | `E3B-INVESTIGATION/agents/C-interrupt-mechanism.md` | ACPICA EN 窗口；352/s 是 dispatch 率 |
| S17 | Goodix SPI fingerprint hardware doc（MateBook） | https://github.com/szlukabence/goodix-fingerprint-spi-linux/blob/main/docs/HARDWARE.md | Intel SPI1 指纹；`GpioInt, level, active high`；SPI1 指纹的 ACPI `_INI`/`SHPO` 模式 |
| S18 | G83/HS Hackintosh repo（同 2nd-gen 平台） | https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi | G83/HS 同代平台；RP03/04/05/08 `_PRW` wake；无 0x6F 修复；确认 G83 系列 EC GPE 0x6E |
| S19 | G83/HS Windows driver scan | https://www.driveridentifier.com/scan/dynabook-g83hs-driver/desktop/A946D46799A8487A8095C39E408878C3 | Windows 看到 `I2C HID Device` + `HID-compliant touch screen/pad`；BIOS 860.520.0.0（8.60） |
| S20 | FPC1020 product specification | http://www.shenzhen2u.com/doc/Module/Fingerprint/710-FPC1020_PB3_Product-Specification.pdf | FPC SPI 指纹的 pin：SPI、IRQ、`RST_N`；没有独立 detect/wake |

---

## 9. 与第一轮/其他 Agent 的差异

| 第一轮说法 | 本轮结论 | 级别变化 |
|---|---|---|
| D：“`GPDI` 可能 = g14p4，首要待测” | `GPDI=GPP_B_20`；E_4 不是触摸板 IRQ | **L3 → L4** |
| D：“`GFPS/GFPI/GBTK/GBTI/GPDI/GPLI` 未知” | 全部已知；只有 `GFPI=E_3`、`GPLI=E_17`、`GPLR=E_6` 在 GPP_E | **L3 → L1** |
| A/G：“pad identity Level 3” | **芯片侧 pad identity 是 L1/L2**；**板级网络仍是 L3** | 分开表述 |
| G：“最强替代是 board device IRQ/wake” | 仍然是有效方向，但“设备正在中断”不是必要条件；静态高 + 错误 GPE 极性/使能就够了 | 机制更精确 |
| 第一轮“GNVS 零命中 ⇒ 无设备” | **不能这样推**；GNVS 是 pin-map 默认值，absent 设备字段仍有值（TPL1/BTH0/FPNT 三例） | **明确纠正** |
| “`SATA_DEVSLP_0` 是 pad 名” | 是 SoC 默认 NF1 名，不是板级网络名；`PMODE=0` 证明 native 功能未启用 | **L4 for native；L3 for net** |
| “指纹 IRQ 可能是 E_4” | `GFPI=E_3`；E_3 GEN=0/STS=0；E_4 不是指纹 IRQ | **L4** |
| “指纹不存在但 E_4 高” | 可能是指纹辅助网络（power/reset/detect/第二 wake），也可能与指纹无关；需跨机对比 | **L3** |

---

## 10. 未解决项与下一步

1. **板级网络名未知**：没有 PCR10N schematic/boardview；公开维修资料只有服务手册（连接器级别），没有 net 名。
2. **E_4 的静态/动态未定**：E3b 是单次采样；需要 §7 的高频采样确认“静态高”还是“有翻转”。
3. **`PADCFG1=0x30` 的 bits 4–5 未解释**：不影响 TERM/no-pull 结论，但 A2 的正式 decode 可能给出更多信息。
4. **指纹硬件到底在不在**：`FPTT=0` 只说明禁用；目视 clickpad 是零风险的第一步。
5. **跨机数据缺失**：带指纹/触摸/LTE 的同型机 GNVS/E_4 读数是最有判别力的下一步。
6. **BIOS GPIO 表不可得**：如果能拿到 BIOS 组件里的 GPIO 表，可能直接看到 `GPP_E_4` 的配置宏（GPI_SCI vs GPI vs GPO）。
7. **不要**把 `GEN0(0x000E0004)` 当成“已找到物理设备”；它只是精确屏蔽 GPE，不改变板级网络。

### 下一步优先级

| 优先级 | 动作 | 风险 |
|---:|---|---|
| 1 | 目视 clickpad 是否有指纹 sensor；确认 FFC 是否连接 | 零（仅目视） |
| 2 | 下一次 Linux 只读启动跑 §7 的 E0/E1/E2（静态清单 + 高频采样） | 只读 |
| 3 | 找一台带指纹的 G83/HR 读 `GFPS` + E_4 | 只读 |
| 4 | 找一台带触摸屏的 G83/HR 读 touch `_CRS` + E_4 | 只读 |
| 5 | 查 PCR10N boardview/主板照片 | 零/低 |
| 6 | 对比不同 BIOS 版本的 GPIO 表 | 离线 |

---

## 11. 反证条件汇总（一句话版）

| 假设 | 什么能否证 |
|---|---|
| E_4 是静态高/strap/NC | 高频采样看到 E_4 随某设备动作翻转；或 boardview 显示 E_4 连到具名设备 |
| E_4 是指纹辅助网络 | 带指纹机型 `GFPS` 不是 E_4，且 E_4 仍高/GEN=1；或 E_4 与指纹 FFC 无 continuity |
| E_4 是触摸屏 IRQ | 触摸机型的 touch `_CRS` pin 不是 g14/pin4；或触摸机 E_4 不变 |
| E_4 是 SATA DEVSLP 网络 | boardview 显示 E_4 不连 M.2/DEVSLP；或同板 SATA 机型 E_4 不被 SATA controller 驱动 |
| E_4 是 board strap | boardview 显示 E_4 连到具名设备；或跨 SKU E_4 随选项变化 |
| 352/s 是硬件信号频率 | 高频采样看到 pad 以 ~352 Hz 翻转（而不是静态高）；目前没有证据 |
| `GEN0` 是根因修复 | 它只关 GPE，不改板级网络；如果设备 wake 需要保留，GEN0 会丢失 wake |
| 指纹 IRQ = E_4 | 已被 GNVS `GFPI=E_3` + DSDT `GNUM(GFPI)` + E_3 GEN/STS=0 否证（L4） |
| 触摸板 IRQ = E_4 | 已被 `GPDI=GPP_B_20` + TPD0 `_CRS` 否证（L4） |

---

## 12. 一句话总结

**GPP_E_4 是 TGL-LP 的 GPP_E_4 pad（SoC 默认 NF1 名 `SATA_DEVSLP_0`），但在这台 G83/HR 上它既不是 SATA 功能，也不是任何已描述的触摸板/指纹/TrackPoint/BT/WWAN/SD/EC/PD 信号；它是一个 firmware-owned、GPIO 输入、无内部上拉、外部为高、level-high SCI/GPE 的“未描述网络”。最合理的解释是某个在本 SKU 上不存在/未连接的可选设备网络（指纹辅助、触摸屏 IRQ、SATA 残留或 board strap/NC）被板级上拉为高，而 BIOS 的 GPE 使能把这个静态电平变成了 0x6F 风暴。具体网络名，公开资料无法确认——必须靠跨机对比或 boardview，不能靠默认 pin 名或 GNVS 零命中猜测。**
