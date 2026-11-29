# C3 — G83/HR 与兄弟机型配置对比（Phase 3 Agent C）

> **只读**。未写任何寄存器/sysfs/EFI/ACPI/BIOS/EC，未重启，未进入 Linux，未拆机，未购买/登录任何付费资料。
> **Stage 0/A 更正（2026-11-28）：** 本机 ClickPad **确有指纹传感器**，且已识别为
> **Synaptics USB WBDI `06CB:00D4`**（HS07/port 7），不是 SPI/I2C 指纹。本文中
> “`FPTT=0` = 本机没有指纹”的表述只对 **ACPI SPI `FPNT` 设备**成立。**F 红队修正：
> 物理存在 ≠ E4 连通性；`FPNT` 的 IRQ 是 E3，`GFPS` 是 output，E4 不是 USB 指纹的
> IRQ/reset/power；不要因此把指纹排 #1。** 候选排序以 `CANDIDATE-TABLE.md` 和
> `PHASE3-REPORT.md` 的 F 修正版为准，本文的 C1/C2 排序仍作为原始形态分析保留。
> 对象：**dynabook G83/HR，PCR10N，板 A010D/0001（A0），BIOS 8.60（2023-07-19），i7-1165G7**。
> 本地数据：`Captures/SysReport-20261127-0451/`、`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`、
> `13-E3B-COMPREHENSIVE-AUDIT.md`、`agents/D2-physical-identity.md`、`agents/F2-bios-root-cause.md`、
> `phase3/B3-schematic-boardview.md`。公开 URL 访问日期均为 **2026-11-28**，见 §9。
>
> 本文把“**已在本机验证**”“**同型机/官方规格有、但未在本 SKU 验证**”“**纯假设**”分开写。
> 不把兄弟板当 identical board；不从 SoC 默认 pin 名推断板级 net。

---

## 0. 结论（先看这里）

1. **兄弟矩阵是真实的，但不是“同一块板无差别”。**
   G83/HR、HS、HU 都上报 baseboard `A010D/0001`；G83/HV 未验证；GCX83/P 与 G83/HS 有第三方
   主板互换/拆机证据；Portégé X30L-J（PCR10）是海外同型，服务板代码 `FCRYSY2`。
   这些证据支持“同一 13.3" TGL-U 平台/同一板族”，**不支持**“所有 SKU 的 PCB 贴装完全相同”。
2. **G83/HR–HV 的选件集合几乎相同**：触摸屏、指纹、LTE、隐私滤镜、TB4×2 都在官方规格里；
   差别主要是 CPU/vPro、BT 5.1/5.2、电池 S/L（1× USB4 vs 2× TB4）和存储容量。
   所以“某个 G83 兄弟有触摸/指纹/LTE”本身不能解释 E4；**能解释的是“同一固件表覆盖了
   本 SKU 没有的选件，而表没有按 presence 裁剪”**。
3. **本机 DSDT 直接证明了“不裁剪”机制**：`FPTT=0` 但 `GFPI=GPP_E_3`；`TPLT=0` 但
   `GPLI=GPP_E_17`（`GPLR=GPP_E_6`，L2）；`SDS9=1` 但 `GBTK=GPP_B_4`；无 WWAN 但 `WBBR=GPP_C_10`。
   同一份 DSDT 还包含 4 组 `TPD0/TPL1`（I2C0–3）、2 组 `FPNT`（SPI1/2）、7 种触摸面板
   controller、6 种指纹 vendor。**这是一个多配置固件，不是单 SKU 固件。**
4. **E4 是 input/level-high/SCI，不是 output。** 因此候选必须是 **input 类**信号：
   detect / presence / wake / strap / 第二 IRQ。电源使能、reset 输出（如 `GFPS`、`TPP1`、
   `TPR1`）在**当前配置**下与 E4 不相容（L4 for current config）。
5. **最有解释力的候选（按“配置差异 + 信号形态”排序）**：
   - **C1 触摸屏 detect/辅助输入**：GPP_E 是显示/触摸组；触摸屏 IRQ=E17、reset=E6；
     X30L-J 的 LCD harness `CN5390` 有明确的 **`TPNLDT-P3N`（touch panel detect，低有效）**；
     本机 `TPLT=0`（无触摸屏），detect 高，E4 是 level-high SCI → 形态完全吻合。
   - **C2 指纹辅助/检测输入**：GPP_E 是指纹 SPI1 组；E4 紧邻 `GFPI=E3`；本机 `FPTT=0`；
     但 FPC 接口没有独立 detect，且 E4 不在 `FPNT._CRS`，所以比 C1 弱一档。
   - **C3 智能卡 detect / 未装 CN2170**：X30L-J 有 `CN2170 SmartCard slot`，信号
     **`SCRMDL-P3N`（低有效 detect）**；G83/HR 无 smartcard；但 CN2170 是否在 PCR10N 上贴装未知。
   - **C6 Board ID / 存储配置 strap**：E4 input/no-pull/high、ACPI-owned、SCI/GEN，符合
     boot strap 读取；同型号有电池 S/L（1/2 USB-C）两种配置，固件包覆盖 GCX83/G83 多机型；
     但没有任何 strap 电阻/BIOS 表证据。
6. **SATA_DEVSLP_0 只是 SoC 默认名，不是板级 net。** 11 代 G83/GCX83 全是 NVMe-only；
   `PMODE=0`、无 `00:17.0` SATA controller；GCX83/P 拆机只有单 M.2 NVMe、无 2.5" 位。
   “SATA 残留”作为**名字线索**保留（C7），但不能当结论。
7. **不能命名 E4 的板级 net。** 公开 schematic/boardview 不存在（B3 独立检索）；官方手册只有
   连接器级 pinout；BIOS 8.60/8.90 CAB 加密；没有 SPI dump。**本文的候选排序是“配置/信号
   形态”排序，不是 net 命名。**
8. **最高价值的下一步不是再 boot Linux，而是跨 SKU 对比**：找一台带触摸屏/指纹/LTE 的
   G83/HR、HS、HU、HV 或 GCX83/P，读 `TPLT/FPTT`、`GPLI/GPLR/TPP1/TPR1`、`GFPS/GFPI`
   和 E4 的 `PADCFG0/1/STS/GEN`。如果触摸机 E4 低、非触摸机 E4 高，C1 就从 L3 升到 L2；
   如果所有 SKU 都高，则支持“共同 strap/NC”，而不是某个选件。

---

## 1. 范围、方法与证据等级

### 1.1 做了什么

- 读取本机 SMBIOS/PCI/ACPI/DSDT/SSDT、E3b GNVS/pad 原始数据；
- 读取 D2（物理身份）、F2（BIOS 根因）、13（综合审计）、B3（schematic/boardview 检索）；
- 读取 dynabook 官方 G83/HR、HS、HU、HV 规格页、GCX 2020-winter 页、BIOS 8.90 页；
- 读取 Portégé X30L-J 官方 BTO 规格页、X30L-J 维护手册的 connector/pin assignment 页；
- 读取 dynabook.biz 的 G83/HS + GCX83/P 拆机文、主板互换文、Geekbench/dospara 的
  `A010D/0001` 记录；
- 只做离线文本/网页比对；**没有**运行任何下载的可执行文件，**没有**刷 BIOS，**没有**拆机。

### 1.2 证据等级

| 级别 | 含义 |
|---|---|
| **L1** | 直接读到：本机文件/行号/raw 值、官方页面原文、源码行。 |
| **L2** | 高置信：≥2 个独立来源一致，或官方但非本机、结构可复核。 |
| **L3** | 假设：合理但未直接证明；写明支持、反证、缺失证据、判别测试。 |
| **L4** | 已排除/不支持：有明确测试或互斥证据。 |

### 1.3 重要 caveat

- 本机 E3b 的 pad 读是**单次采样**；`RXSTATE=1` 只证明采样瞬间为高，不证明长期静态。
- `A010D/0001` 是 SMBIOS baseboard product / DSDT OEM Table ID；`FCRYSY2` 是服务/PCBA 代码。
  两者**不是已证明的同一标识层**（B3 §2.1）。本文不把 `FCRYSY2` 当成本机 PCB 的已证编号。
- 兄弟机型的“同一块板”只在 **baseboard string / 拆机互换 / 同 chassis** 层面成立；
  **PCB revision、贴装、连接器 population 未验证**。
- 官方 G83 规格页写的是**机型可选配置**，不等于本 SKU 的实际配置。本 SKU 的实际配置以
  SMBIOS/DSDT/E3b 为准。

---

## 2. 本机配置（L1/L2）

### 2.1 身份

| 项 | 值 | 来源 |
|---|---|---|
| System | dynabook G83/HR，SKU `A6G9HREAD521`，SN `<SERIAL>` | `SMBIOS/DataV3.bin`，Type 1 |
| Board | `A010D/0001`，Version `A0` | 同上，Type 2 |
| BIOS | `Version 8.60`，`07/19/2023` | 同上，Type 0 |
| DSDT OEM | `TOSHIB` / `A010D` / `0x20230620` | `ACPI/DSDT.dsl:15-21` |
| 平台 | TGL-LP，i7-1165G7 | `PCI/PCIInfo.txt`，`8086:9A14` |
| 端口表 | SD CARD / VIDEO / ETHERNET / SOUND / WIRELESS LAN / BLUETOOTH | SMBIOS 端口表 strings |

SMBIOS 端口表**没有 WWAN、没有 smart card**。这是本 SKU 的配置证据，不是“板没有 footprint”的证据。

### 2.2 设备/总线（本机实际）

| 设备 | 状态 | 证据 |
|---|---|---|
| NVMe SSD | `58:00.0` `144D:A809` | `PCI/PCIInfo.txt` |
| SATA controller | **无 `00:17.0`** | 同上 |
| SD reader | `57:00.0` `10EC:522A` RTS522A | 同上 |
| Wi-Fi/BT | `00:14.3` `8086:A0F0` AX201；BT 是 USB `hci0` | 同上；D2 §2.3 |
| TB4 | `00:07.0/.1`、`00:0d.0/.2` | 同上 |
| Touchpad | `I2C0.TPD0` present；Linux `06CB:CE46` | DSDT 63660；D2 §2.3 |
| `TPL1`（C3：触摸面板） | absent（`TPLT=0`） | DSDT 63843；E3b |
| Fingerprint (`FPNT`) | absent（`FPTT=0`；`SPIP` 未采样，`_STA` 已由 `FPTT=0` 决定） | DSDT 64936；E3b |
| UART BT (`BTH0`) | absent（`SDS9=1`） | DSDT 56079 |
| WWAN | 无 | PCI/USB/SMBIOS |
| EC | eSPI，`_GPE=0x6E` | DSDT 93322 |
| USB-C PD | UCSI `USBC000`，EC-backed（SSDT-10） | D2 §5.9 |

### 2.3 ACPI/GNVS presence 字段（L1）

| 字段 | 偏移 | 本机值 | 含义 | 设备是否存在 |
|---|---:|---:|---|---|
| `SDS9` | 0x404 | `0x01` | BT 模块类型；`BTH0._STA` 要求 `==2` | 否 |
| `TPLT` | 0x406 | `0x00` | 触摸面板类型；0 = absent | 否 |
| `TPLM` | 0x407 | `0x01` | 触摸面板模式 | — |
| `TPDT` | 0x40C | `0x01` | 触摸板类型；非 0 = present | 是 |
| `TPDM` | 0x40D | `0x01` | 触摸板模式 | — |
| `FPTT` | 0x412 | `0x00` | 指纹类型；0 = absent | 否 |
| `FPTM` | 0x413 | `0x01` | 指纹模式 | — |
| `GFPS` | 0x465 | `0x00000000` | 指纹 power/reset GPIO | unset |
| `GFPI` | 0x469 | `0x090E0003` | 指纹 IRQ = **GPP_E_3** | 赋值（设备 absent） |
| `WBBR` | 0x46D | `0x090B000A` | GPP_C_10 | 赋值（无 WWAN） |
| `GBTK` | 0x471 | `0x09000004` | BT kill = **GPP_B_4** | 赋值（BTH0 absent） |
| `GBTI` | 0x475 | `0x00000000` | BT IRQ | unset |
| `GPDI` | 0x479 | `0x09000014` | 触摸板 IRQ = **GPP_B_20** | 赋值（TPD0 present） |
| `GPLI` | 0x47D | `0x090E0011` | **GPP_E_17**（C3：触摸面板 IRQ） | 赋值（触摸 absent） |

> **`GPLR`/`TPP1`/`TPR1` 的证据级别**：`GPLR` 在 GNVS 0x978，`GPLP/GPI1` 在 0x974/0x97C，
> `TPP1/TPR1` 在 0x980/0x984；E3b 的打印窗口只到 0x4c0，**这些值不在本轮 raw 文本里**。
> 本文引用的 `GPLR=GPP_E_6` 来自 D2/F2（L2），`TPP1/TPR1` 的值未知（只有偏移）。
> 若后续 Linux 读取，需按 T-C1 补读 0x974–0x988。
>
> **C3 更正（重要，L2/L3）**：D2 把 `TPL1` 称为 TrackPoint。C3 认为 **`TPL1` 更像触摸面板**：
> `TPL1` 由 `TPLT` 门控，`_HID` 取值是 `ATML3432` / `ATML2952` / `ELAN2097` / `NTRG0001` /
> `NTRG0002` / `WCOM5113`（Atmel / Elan / N-trig / Wacom 触摸 controller 家族），
> 不是典型 TrackPoint；`TPD0` 的 `_INI` 另有 “Click Pad, W/ Accupoint / W/O Accupoint” 分支，
> 说明 AccuPoint 是 clickpad 的变体，不是 `TPL1`。若 C3 的解释成立：
> `GPLI=GPP_E_17` 是**触摸面板 IRQ**，`GPLR=GPP_E_6` 是**触摸面板 reset**，
> `TPLT=0` 是**触摸面板 absent**。这与 G83/HR 的触摸屏选项、X30L-J 的触摸屏选项一致。
> **仍需**：同型触摸机的 DSDT 或 Windows 设备 trace 来确认。

`TPLT` 的 7 个取值（DSDT 63730–63820）：
`1=ATML3432`，`2=ATML2952`，`3=ELAN2097`，`4=NTRG0001`，`5=NTRG0002`，`6=WCOM5113`，`7=CUST0000`。
这是一组触摸 controller 的 HID，不是 TrackPoint 的 `PNP0C50` 泛型。

`FPTT` 的取值（DSDT 64900–64930）：`2=FPC1020`，`3=VFSI6101`，`4=VFSI7500`，`5=EGIS0300`，
`6=FPC1021`。这证明同一 DSDT 支持多种指纹 vendor。

### 2.4 E4 的寄存器约束（L1/L2）

| 寄存器 | 值 | 约束 |
|---|---:|---|
| `PADCFG0` | `0x00080102` | GPIO input，TXDIS=1，RXDIS=0，**level**，`RXINV=0`，**SCI=1**，no pull |
| `PADCFG1` | `0x30` | INTSEL=48，no pull |
| `STS` | `0x14` | bit4=1（E4），bit2=1 |
| `GEN` | `0x10010` | bit4=1（E4），bit16=1（E16） |
| `HOSTSW_OWN` | `0x2080` | bit4=0 → ACPI/firmware owns |
| `PAD_OWN` | `0` | pin4 nibble=0 → host domain（不是 CSME） |

**关键约束**：E4 是 **input + level-high + SCI + no internal pull**。
因此：
- 它可以是 **IRQ / wake / detect / presence / strap**；
- 它**不能**是当前配置下的 power enable / reset 输出（`GFPS`、`TPP1`、`TPR1` 等）；
- 高电平来自**板级**（外部上拉、模块 absent、或悬空），不是 SoC 内部上拉。

---

## 3. 兄弟机型与配置矩阵

### 3.1 机型关系与 board identity

| 机型（代） | baseboard / 服务板证据 | 证据强度 | 备注 |
|---|---|---|---|
| **G83/HR**（2020-11，本机） | `A010D/0001`，A0 | **L1**（本机 SMBIOS） | DSDT OEM `A010D` |
| **G83/HS**（2021-03） | `A010D/0001` | **L2**（Geekbench 第三方） | 同 13.3" TGL-U；`FCRYSY2` 服务板（B3） |
| **G83/HU**（2022-03） | `A010D/0001` | **L2**（dospara 中古品 MB 型番） | 同 chassis；BT5.2 |
| **G83/HV**（2022-11） | 未验证 | **L3/unknown** | 官方规格同 HU；未找到 baseboard 记录 |
| **GCX83/P/U**（11 代 academic） | 与 G83/HS 同 chassis/board（拆机 + 主板互换） | **L2**（第三方维修文/视频） | 28W TGL-U；同 8.90 包 |
| **Portégé X30L-J**（PCR10，海外同型） | PCR10；服务板 `FCRYSY2` | **L2**（官方支持/手册） | `A010D/0001` ↔ `FCRYSY2` 未证明（B3） |
| **G83/FP**（10 代，2020-01） | 不同代/不同板 | **L4**（对本 pin） | 不要混用 |
| **GZ/HP–HU、P\*-G6、P1-G8、GS4/5** | 同 8.90 包，但不同 chassis/board | **L4**（对本 pin） | 只说明 BIOS 包覆盖面，不作板级证据 |

> **不要假设兄弟板 identical**：`A010D/0001` 是 SMBIOS/DSDT 的板族标识，不是 PCB revision；
> `FCRYSY2` 是服务/PCBA 代码；GCX83/P 与 G83/HS 的主板互换是第三方维修观察，证明的是
> 连接器/供电/机械兼容，不是 net-level 相同。

### 3.2 功能矩阵

图例：**✔** 本机已确认；**○** 机型官方规格提供该选件（不等于本 SKU 有）；**—** 官方规格未提供/本机无；
**?** 未验证；**n/a** 不适用。

| 机型 | 存储 | 指纹 | 触摸屏 | 指点 | WLAN/BT | LTE/WWAN | USB-C/PD | EC | 可选/未装件（板级） | BIOS 包 |
|---|---|---|---|---|---|---|---|---|---|---|
| **G83/HR 本机** | NVMe 256GB；无 SATA；单 M.2 | **—**（`FPTT=0`） | **—**（`TPLT=0`） | ClickPad（Synaptics） | AX201 + BT5.1 | **—** | **本机 PCI 有 2× TB4**；电池 L/S 未由 SKU 解码确认 | EC `_GPE=0x6E` | 选件：指纹 FFC、触摸 panel、LTE、face、webcam；本机 presence 见 §2.3 | 8.60/8.90 `xxp` |
| **G83/HR 其他配置** | NVMe 128/256/512 | ○ +5,000 | ○ FHD touch | ClickPad | 同上 | ○ LTE（2021-01） | 同上 | 同上 | 同上 | 同上 |
| **G83/HS** | NVMe 128/256/512 | ○ +5,500 | ○ FHD touch | ClickPad | AX201 + BT5.1 | ○ LTE | TB4×2 | 同上 | 同上 | 同上 |
| **G83/HU** | NVMe 128/256/512 | ○ +5,500 | ○ FHD touch / privacy | ClickPad | Wi-Fi6 + BT5.2 | ○ LTE | TB4×2 | 同上 | 同上 | 同上 |
| **G83/HV** | NVMe 128/256/512 | ○ +5,500 | ○ FHD touch / privacy | ClickPad | Wi-Fi6 + BT5.2 | ○ LTE | TB4×2 | 同上 | 同上 | 同上 |
| **GCX83/P/U（11 代）** | NVMe PCIe 256 | **?** 未列 | ○ | ClickPad | Wi-Fi6 | **?** 未列 | TB4×2 | ? 同族 | 可能与 G83/HS 共用板；smartcard? | 同 8.90 包 |
| **Portégé X30L-J** | NVMe | **✔ standard**（BTO） | ○ available | ClickPad + **AccuPoint II** | AX201 | ○ LTE（CN2610） | 2× USB4 | ? | smartcard CN2170、LTE CN2610、指纹 | 海外 BIOS（未验证） |

**矩阵读法**：
- G83/HR–HV 的选件集合几乎相同；**不能用“G83/HS 有触摸”来解释本机 E4**，因为本机也可以有触摸。
- 真正的差异在 **本 SKU 的实际配置**（`TPLT=0`、`FPTT=0`、无 LTE、NVMe）和 **板级 population**。
- GCX83/P/U 与 X30L-J 是“同平台但不同市场/选件”的兄弟；它们的连接器/信号名比 G83 规格页更接近板级。

### 3.3 可选件/未装件清单（与本机相关）

| 选件 | 本机状态 | 证据 | 板级含义（未验证） |
|---|---|---|---|
| 指纹模块 | absent（`FPTT=0`） | E3b/DSDT | 指纹 FFC 可能空置；SPI1/IRQ 仍在 GPP_E |
| 触摸面板 | absent（`TPLT=0`） | E3b/DSDT | LCD harness 可能空置；`TPNLDT` 可能高 |
| LTE 模块 | absent（无 WWAN） | PCI/USB/SMBIOS | M.2 (3G) connector 可能空置（X30L-J CN2610） |
| Smartcard | absent（SMBIOS 无） | SMBIOS | X30L-J 有 CN2170；PCR10N 是否贴装未知 |
| 摄像头/IR | 本机可能有 webcam | 官方规格可选 | `CAMDET-P3N` 可能低（若摄像头存在） |
| 电池 S/L | 本机是电池 L（TB4×2）？ | 官方规格；本机 PCI 有 2× TB4 | 电池 S 变体是 1× USB4；板级可能不同 |
| 隐私滤镜/面板 | 本机非触摸 FHD？ | SMBIOS/DSDT | 面板类型可能由 `TPLT`/eDP 配置区分 |

> **注意**：上表“板级含义”列全部是 **L3**。本机没有拆机照片/boardview，不能证明 FFC/connector 是否贴装。

### 3.4 BIOS/EC 共享

**官方 8.90 页面（L1）** 明确列出同一包覆盖：
`GCX83/P`、`GCX83/U`、`G83/HR`、`G83/HS`、`G83/HU`、`G83/HV`、`P*-G6/P/U`、`P1-G8/P/U`、
`GS4/U`、`GS5/U`、`GZ/HP/HR/HS/HU`。
- 8.90 release notes：USB-C 端口扩展单元/RGB LAN 适配器的有线 LAN 启动稳定性、关机功耗；
  **没有 GPIO/GPE/SCI/ACPI 字样**。EC 5.30 是 `InternalName` `08900530` 的 L2 推断（F2 §3.3），
  不是官方 release note 的明文。
- 8.60 release notes：动作稳定性、供电/充电控制、Intel SA-00688/00717；**没有 GPIO/GPE**。
- 8.60 包 `InternalName` 末尾 `08600520`、8.90 包 `08900530`，分别提示 BIOS 8.60/EC 5.20、
  BIOS 8.90/EC 5.30（L2，F2 §3.3–3.4）。

**但这不等于“所有机型共用一张 ACPI/GPIO 表”**：
- 本机 DSDT OEM Table ID 是 `A010D`，是板族级标识；不同 chassis（GZ/GS/P）必然有不同 DSDT。
- 8.90 包可能包含多个 per-board image；包级覆盖 ≠ 单张表共享。**这一点 F2 的“同一 BIOS 镜像
  不可能为每个 SKU 生成完全不同的 AML/GPIO 表”是推断，不是 L1。**
- **真正支持“多配置固件”的证据在 DSDT 本身**：4 组 `TPD0/TPL1`、2 组 `FPNT`、7 种触摸 panel
  controller、6 种指纹 vendor、多个 presence 字段。这是一份**为多 BOM/多选件写的 DSDT**。
- EC 5.30 是否改变 E4 的板级信号：**未知**。如果 E4 是 EC 驱动的 detect/strap，EC 更新可能
  间接改变 storm；如果 E4 是纯 PCH 侧 strap/NC，EC 不会修。**不能声称 8.90 会/不会修。**

---

## 4. 固件为什么给 absent device 保留 GPIO/GPE

### 4.1 DSDT 的多配置设计（L1/L2）

| 证据 | 内容 |
|---|---|
| 4× `TPD0` / `TPL1` | I2C0–I2C3 各一套；`_STA` 由 `TPDT`/`TPLT` 和 `I2CN` 位决定 |
| 2× `FPNT` | SPI1/SPI2 各一套；`_STA` 由 `FPTT` 和 `SPIP` 决定 |
| 7 种 `TPLT` | ATML3432/ATML2952/ELAN2097/NTRG0001/NTRG0002/WCOM5113/CUST0000 |
| 6 种 `FPTT` | FPC1020/VFSI6101/VFSI7500/EGIS0300/FPC1021 等 |
| 多 I2C/SPI 总线 | 同一 DSDT 支持不同板级的 bus 分配 |
| 多 presence 字段 | `SDS0..SDS9`、`TPDT`、`TPLT`、`FPTT`、`CPRT` 等 |

这说明：**BIOS/ACPI 不是为单一 SKU 生成的；它用运行时 presence 字段选择设备，但 GPIO/GNVS
默认值不随 presence 清零。** 这正是“absent device 仍有 GPIO/GPE 设置”的机制。

### 4.2 本机的 absent-device 例子（L1）

| 设备 | presence | 仍被赋值的 GPIO | 结果 |
|---|---|---|---|
| 指纹 | `FPTT=0`，`FPNT._STA=0` | `GFPI=GPP_E_3` | 指纹 IRQ 的 GPE/IRQ 仍配置 |
| 触摸面板 | `TPLT=0`，`TPL1._STA=0` | `GPLI=GPP_E_17`、`GPLR=GPP_E_6` | 触摸 IRQ/reset 仍配置 |
| UART BT | `SDS9=1`，`BTH0._STA=0` | `GBTK=GPP_B_4` | BT kill 仍配置 |
| WWAN | 无设备 | `WBBR=GPP_C_10` | WWAN 字段仍配置 |
| 指纹 power | `FPTT=0` | `GFPS=0` | **这个字段被清零了** |

**结论（L2）**：表是**部分裁剪**，不是完全不裁剪。`GFPS` 被清零，但 `GFPI/GPLI/GPLR/GBTK/WBBR`
保留。E4 的 entry 可能属于“保留”那一类，也可能属于“清零/NC”那一类；现有数据不能判定。

### 4.3 对 E4 的含义（L2/L3）

- E4 **不在**任何 GNVS 字段、`PINR`、`_CRS`、`_PRW`、`_DSM` 中；它不是某个**已描述 ACPI 设备**
  的资源。
- E4 的 `PADCFG0` 是标准的 `PAD_CFG_GPI_SCI` 形态（input、level、SCI、no pull），
  说明它是**固件 GPIO 表**里的一条 entry，而不是随机上电值。
- 这条 entry 的“设备名”不在 DSDT/GNVS 里；它只能是：
  - 一个**未在 ACPI 描述**的板级信号（detect/strap/wake）；
  - 一个**EC/SMM 消费**的信号；
  - 一个**别的 SKU** 的 ACPI 设备信号，本 SKU 没有该设备；
  - 一个 **NC/测试** pad，BIOS 忘了关 SCI。
- **因此“哪个兄弟配置需要 E4”比“哪个 ACPI 设备用 E4”更可能回答根因。** 本文的候选表按这个
  思路组织。

---

## 5. GPP_E_4 候选表

### 5.1 候选总表

> 级别是**证据等级**，不是概率。排序按“配置差异 + 信号形态 + 命名证据”综合，不按概率。
> 每个候选的“判别测试”都是只读/零写入；需要拆机/万用表的项已标注。

| # | 候选（信号类别） | 需要它的兄弟配置 | 支持 | 反证 | 缺失证据 | 判别测试（只读） | 等级 |
|---:|---|---|---|---|---|---|---|
| **C1** | **触摸屏 detect / 辅助 input**（`TPNLDT-P3N` 类） | 带触摸屏的 G83/HR–HV、GCX83、X30L-J | GPP_E 是显示/触摸组（`DDSP_HPD_A`、`DDP1/2/A`）；触摸 IRQ=E17、reset=E6（C3 解释，见 §2.3）；触摸屏可选，本机 `TPLT=0`；X30L-J 手册 `CN5390` 有 **`TPNLDT-P3N`**（低有效 detect）；E4 input/no-pull/high/SCI 与“无面板→detect 高”一致；固件表不裁剪（`GPLI/GPLR` 仍赋值） | E4 不在 `TPL1._CRS`；触摸屏还有 `GPLI/GPLR/TPP1/TPR1` 专用字段；`TPNLDT` 可能只到 EC，不到 PCH；GPP_E 无 I2C 功能；`TPLT=0` 是 EC/固件字段，不是 GPIO | E4 与 `TPNLDT`/`CN5390` 的连通性；EC 还是 PCH 接收 detect；触摸机 E4 电平 | 触摸机 vs 非触摸机读 `TPLT/GPLI/GPLR/TPP1/TPR1` + E4；若触摸机 E4 低/`TPLT!=0`、本机高/`TPLT=0` → 强支持；若触摸机仍高 → 否证。万用表测 E4↔CN5390 `TPNLDT`（需拆机授权） | **L3（命名+形态最强）** |
| **C2** | **指纹辅助/检测 input** | 带指纹的 G83/HR–HV、X30L-J（指纹标准） | GPP_E 是指纹 SPI1 组；E4 紧邻 `GFPI=E3`；**Stage 0 用户确认 ClickPad 指纹物理存在**，`FPTT=0` 只表示 ACPI SPI `FPNT` 禁用（可能 USB/I2C sideband）；`GFPI=E3` 仍赋值；E4 input/high/SCI 与“指纹辅助/检测线”一致 | E4 不在 `FPNT._CRS/_PRW/_DSM`；`GFPS=0`；FPC1020 只有 SPI+IRQ+RST，无独立 detect；E4 是 input，不能是 `GFPS` 输出 | 指纹 FFC pinout；E4 是否连 FFC detect/reset；指纹机 E4 电平 | 指纹机 vs 无指纹机读 `GFPS/GFPI` + E4；若 `GFPS=E4` 或 E4 随模块变低 → 支持；若 `GFPS` 其他 pin、E4 不变 → 否证；目视 clickpad 指纹 sensor | **L3** |
| **C3** | **智能卡 detect / 未装 CN2170** | X30L-J 带 smartcard；G83/HR 无 smartcard | X30L-J 手册 `CN2170` 有 **`SCRMDL-P3N`**（低有效 detect）；G83/HR SMBIOS 无 smartcard；E4 input/high/SCI 与“无卡→detect 高”一致；同板可能有未装连接器 | G83/HR 是否保留 CN2170 footprint 未证；smartcard 可能走 EC/USB，不到 PCH；E4 在 GPP_E 设备簇，不像 smartcard | PCR10N 主板照片/丝印；CN2170 是否贴装；`SCRMDL` 到 PCH 的走线 | 目视主板是否有 CN2170/10-pin smartcard 连接器；X30L-J 带/不带 smartcard 读 E4；若 E4 随 smartcard 变低 → 支持 | **L3（中弱）** |
| **C4** | **LTE/WWAN detect / CN2610** | 带 LTE 的 G83/HR–HV；X30L-J LTE | LTE 是 G83 全系选件；本机无 WWAN；X30L-J 手册有 `CN2610 M.2 (3G)`；E4 input/high/SCI 与“无模块→detect 高”一致；GNVS `WBBR/WWKP` 仍赋值 | WWAN wake 是 C9/C10；E4 不在 WWAN ACPI 路径；LTE 模块 power/reset 是输出；本机无 SIM/模块；GCX83 未列 LTE | CN2610 detect pin；E4 连通性；LTE 机 E4 电平 | LTE 机 vs 非 LTE 机读 E4；若 LTE 机低/不同 → 支持；若相同 → 否证；目视 CN2610 | **L3（弱）** |
| **C5** | **摄像头 detect**（`CAMDET-P3N`） | 带/不带摄像头的配置 | X30L-J `CN5390` 有 `CAMDET-P3N`（低有效）；摄像头可选；E4 input/high/SCI 形态匹配 | 本机很可能有 webcam；若摄像头存在，`CAMDET` 应低，和 E4 高矛盾；摄像头是 USB，detect 多到 EC | 本机摄像头是否存在；CAMDET 到 PCH 的走线 | 目视/设备管理器确认摄像头；读 E4；若摄像头存在且 E4 高 → 否证 | **L3（弱，先排除）** |
| **C6** | **Board ID / 存储配置 strap**（SATA vs NVMe、电池 S vs L、G83 vs GCX83） | 电池 S（1× USB4）vs L（2× TB4）；GCX83/P vs G83/HS；G83 vs X30L-J | E4 input/no-pull/high、ACPI-owned、SCI/GEN；boot strap 读取形态；同一 8.90 包覆盖多机型；G83/HR 本型号有 1/2 USB-C 两种配置；默认名 `SATA_DEVSLP_0` 暗示存储配置 | 没有 strap 电阻/BIOS 表证据；E4 在 GPP_E 设备簇；标准 `PAD_CFG_GPI_SCI` 更像事件输入，不像 strap；SCI 常开是 bug（正是假设） | 主板 ID 电阻图；BIOS GPIO 表；跨配置 E4 电平 | 电池 S vs L、GCX83 vs G83/HS、触摸 vs 非触摸 读 E4；若随配置变 → 支持；若全高 → 共同 strap/NC，不是选件专属 | **L3（结构最合理）** |
| **C7** | **SATA_DEVSLP_0 残留 / M.2 DEVSLP** | 理论上的 SATA 机型；M.2 socket DEVSLP 走线 | 默认 NF1 名；GPP_E 是 SATA sideband 簇（`SATAXPCIE_0`/`DEVSLP_0/1`）；E4 input/high；NVMe-only 板可能把 DEVSLP 上拉/悬空 | 无 SATA controller；`PMODE=0`；11 代 G83/GCX83 全 NVMe；GCX83 拆机单 M.2、无 2.5" 位；SATA DEVSLP 不是 wake | E4↔M.2 DEVSLP 连通性；BIOS 表；同族 SATA 机 | 拆机测 E4↔M.2 DEVSLP pin（需授权）；拔 SSD 后读 E4（需 Linux boot）；找同族 SATA 机对比 | **L3（弱中）** |
| **C8** | **USB4/TB retimer alert/控制** | 电池 S（1× USB4）vs L（2× TB4）；不同 retimer 贴装 | 同型号有 1/2 口差异；Starbook RPL 用 GPP_E4 做 USB4 retimer power（不同 OEM 板，仅先例）；retimer alert 可为 input | E4 是 input/SCI，不是 output；Starbook 是 output、不同板；TB4 全系都有，不像 absent 设备 | retimer 型号/贴装；E4 走线；1/2 口 E4 电平 | 1 口 vs 2 口读 E4；目视 retimer 区域；不要用 Starbook 当同板证据 | **L3（弱）** |
| **C9** | **其他未文档化 optional/NC**（NFC、ALS、hall、pen、debug） | 未知 | E4 是通用 input/SCI；固件表不裁剪；任何 optional detect 都可能 | 无 SMBIOS/DSDT/规格证据 | 主板 population；boardview | 目视未装连接器/器件；跨 SKU E4；DSDT 对比 | **L3（兜底）** |
| **C10** | **已知设备**（触摸板 IRQ、指纹 IRQ、BT、WLAN、SD、EC SCI、PD/UCSI、native SATA） | — | — | 见 §5.3 逐项 | — | 已由 GNVS/DSDT/PCI 排除 | **L4** |

### 5.2 重点候选详述

#### C1 — 触摸屏 detect / 辅助 input（最强的“配置差异”故事）

**故事**：
- 触摸屏是 G83/HR–HV 的官方选件；本机 `TPLT=0`，没有触摸屏。
- X30L-J 的 LCD harness `CN5390`（LCD+Camera+Mic）里有一根 **`TPNLDT-P3N`**：
  “touch panel detect”，`-P3N` 表示 3.3V、低有效。
- 无触摸屏 → detect 线被板级上拉/悬空 → 高。
- BIOS 把 E4 配成 **GPIO input、level、active-high、SCI、no pull**；如果 E4 就是 `TPNLDT`，
  高电平 = 持续断言 → GPE 0x6F storm。
- 这能解释为什么 storm 出现在**非触摸** SKU：触摸机 detect 低，不触发；非触摸机 detect 高，触发。

**支持**：
- GPP_E 是显示/触摸组（`DDSP_HPD_A`、`DDP1/2/A`）；触摸 IRQ=E17、reset=E6 都在 GPP_E
  （**C3 解释**，见 §2.3；若该解释不成立，C1 的拓扑支持会减弱）。
- `TPLT=0` 是 L1 的本机 absent 证据；`GPLI` 仍赋值是 L1 的不裁剪证据（`GPLR` 为 L2，见 §2.3）。
- `TPNLDT-P3N` 是 L1 的官方连接器信号名（X30L-J 手册 Table C-9）。
- E4 的 input/no-pull/level-high/SCI 与“低有效 detect 未反相”的形态一致。

**反证/缺口**：
- E4 不在 `TPL1._CRS`；`TPL1` 的 IRQ/reset 是 E17/E6，不是 E4。
- 触摸屏还有 `GPLI/GPLR/TPP1/TPR1` 四个 GNVS 字段；如果 E4 是触摸 detect，为什么没有字段？
  可能是 detect 只到 EC，EC 用它设置 `TPLT`，PCH 侧不需要字段。
- `TPNLDT` 可能只到 EC，不到 PCH；X30L-J 手册只给 connector pin，不给 PCH pin。
- GPP_E 没有 I2C 功能，触摸屏 I2C 在别的组；但 detect 是 GPIO，不是 I2C，仍可在 GPP_E。

**判别**：
1. 找一台**带触摸屏的 G83/HR（同 PCR10N）**，读 `TPLT`、`GPLI/GPLR/TPP1/TPR1` 和 E4。
   - 触摸机 E4 低、`TPLT!=0`；本机 E4 高、`TPLT=0` → **强支持**。
   - 触摸机 E4 仍高 → **否证**（E4 不是触摸 detect）。
2. 万用表（拆机授权）测 E4 测试点 ↔ `CN5390` 的 `TPNLDT` pin。
3. 如果 E4 是 `TPNLDT`，`PADCFG0.RXINV=0` 就是极性错误；`RXINV=1` 或 `TPLT=0` 时禁用 SCI
   才是正确配置。这是“根因”层面的解释，但**不能现在写寄存器**。

**级别**：L3。命名信号 + 形态最强，但缺 E4↔`TPNLDT` 的连通性。

#### C2 — 指纹辅助/检测 input

**故事**：
- 指纹是 G83/HR–HV 的官方选件；**Stage 0 用户确认本机 ClickPad 指纹物理存在**，但
  ACPI SPI `FPNT` 被禁用（`FPTT=0`/`_STA=0`），传感器可能走 USB/I2C sideband。
- GPP_E 是指纹 SPI1 组；E4 紧邻指纹 IRQ `GFPI=GPP_E_3`。
- 指纹 FFC 是从 clickpad 到主板的独立 FFC；辅助 detect/reset/wake 线可能存在，未初始化
  或未上电时可能被板级上拉为高。
- BIOS 把 E4 配成 level-high SCI；如果 E4 是辅助 detect，idle-high → storm 可能成立。

**支持**：
- 拓扑最强：E4 与 `GFPI=E3` 同簇，指纹 SPI1 的 E1/E2/E8/E10–E13 都在同一组。
- `FPTT=0` 但 `GFPI=E3` 仍赋值 → 固件不裁剪。
- E4 input/high/SCI 与“指纹辅助/检测线 idle-high”一致；物理传感器确认后比 C3 原排名更强。

**反证**：
- E4 不在 `FPNT._CRS`/`_PRW`/`_DSM`；`GFPS=0`；FPC1020 只有 SPI+IRQ+RST，没有独立 detect。
- E4 是 input，不能是 `GFPS`（`GpioIo OutputOnly`）的当前配置。
- 指纹 IRQ 已明确是 E3；如果 E4 是“第二 IRQ”，为什么 ACPI 没有字段？

**判别**：
1. 指纹机 vs 无指纹机读 `GFPS/GFPI` + E4。
   - `GFPS=E4`（或 `0x090E0004`）→ 强支持（但当前 E4 是 input，指纹机的 `_CRS` 可能把它改成 output）。
   - `GFPS` 是别的 pin、E4 不变 → 否证。
2. 目视 clickpad 是否有指纹 sensor 区域/开孔；检查指纹 FFC 是否连接。
3. 万用表测 E4 ↔ 指纹 FFC 的 detect/reset pin（需 FFC pinout/拆机授权）。

**级别**：L3。

#### C3 — 智能卡 detect / 未装 CN2170

**故事**：
- X30L-J 手册有 `CN2170 SmartCard slot (10-pin)`，信号 `SCRMDL-P3N`（低有效 detect）。
- G83/HR 的 SMBIOS 没有 smartcard；本机可能没有 smartcard slot。
- 如果 PCR10N 保留了 CN2170 footprint 但未贴装，`SCRMDL` 可能被上拉为高。
- E4 作为 level-high SCI → storm。

**支持**：
- `SCRMDL-P3N` 是明确的低有效 detect；absent → 高。
- G83/HR 无 smartcard；X30L-J 有 smartcard 选件；同平台不同市场。
- E4 input/high/SCI 形态匹配。

**反证**：
- G83/HR 是否保留 CN2170 footprint 未知；如果板上去掉整个 slot，E4 不可能连它。
- Smartcard 可能走 EC/USB，不到 PCH；`SCRMDL` 可能只到 EC。
- E4 在 GPP_E 设备簇，和 smartcard（通常在侧面/EC）拓扑不符。

**判别**：
1. 目视主板是否有 CN2170/10-pin smartcard 连接器（需拆底盖/照片）。
2. X30L-J 带/不带 smartcard 读 E4；若 E4 随 smartcard 变低 → 支持。
3. 检查 G83/HR 的 SMBIOS/端口表是否完全没有 smartcard（已确认无）。

**级别**：L3（中弱）。

#### C6 — Board ID / 存储配置 strap

**故事**：
- G83/HR 本型号有**电池 L（2× TB4）**和**电池 S（1× USB4）**两种配置；同一固件包覆盖
  GCX83/G83 多机型。
- 主板/EC 需要一个 board ID 或 port-count strap 来区分 1 口/2 口、触摸/非触摸、G83/GCX83。
- E4 input/no-pull/high、ACPI-owned、SCI/GEN，符合 boot 时读取 strap 的形态。
- 如果 BIOS 读完 strap 后忘了关 SCI，strap 高 → storm。

**支持**：
- 同型号 1/2 USB-C 差异是官方规格（L1）。
- 同一 8.90 包覆盖 GCX83/G83（L1）。
- E4 是 input/no-pull，适合 strap；高电平来自板级。
- 默认名 `SATA_DEVSLP_0` 暗示“存储配置”关联（SATA vs NVMe）。

**反证**：
- 没有 board ID 电阻/strap 的板级证据。
- `PADCFG0` 是标准 `GPI_SCI`，不是 `GPI` strap 宏；SCI 常开更像“事件输入”而不是“读完就关”。
- E4 在 GPP_E 设备簇，不像专用 board ID pin。

**判别**：
1. 电池 S vs L、GCX83 vs G83/HS、触摸 vs 非触摸 读 E4；若随配置变 → 支持。
2. 目视主板 board ID 电阻（靠近 EC/SoC）；查 BIOS GPIO 表（加密，难）。
3. 如果所有配置 E4 都高，则是共同 strap/NC，不是某个选件专属。

**级别**：L3（结构最合理，但证据最少）。

### 5.3 已知/排除（L4）

| 设备/信号 | 为什么不是 E4 | 证据 |
|---|---|---|
| 触摸板 IRQ (`GPDI`) | `GPDI=GPP_B_20`；`TPD0._CRS` 用 `GNUM(GPDI)`；TPD0 present | DSDT 63569/63660；E3b |
| 触摸面板/触摸板 power/reset | `TPP1/TPR1`/`GPI1`/`GPLP`/`GPLR` 等是 GNVS GPIO 输出；E4 是 input，不能是这些输出 | DSDT/SSDT-5；D2 §5.4 |
| 指纹 IRQ (`GFPI`) | `GFPI=GPP_E_3`；`FPNT._CRS` 用 `GNUM(GFPI)`；E3 GEN/STS=0 | DSDT 64991；E3b |
| 指纹 power/reset (`GFPS`) | `GFPS=0`；`GFPS` 是 `GpioIo OutputOnly`；E4 input | DSDT 64990；F2 §4.4 |
| BT IRQ/kill (`GBTI/GBTK`) | `GBTI=0`、`GBTK=GPP_B_4`；BTH0 absent；BT 是 USB | DSDT 56045；E3b |
| WLAN wake (`WLWK`) | `WLWK=GPP_C_23`；无 E4 引用 | D2/F2 |
| WWAN wake (`WWKP/WBBR`) | `WWKP=GPP_C_9`、`WBBR=GPP_C_10`；无 WWAN | E3b；D2 §5.7 |
| SD reader (`PSW2`) | `PSW2=GPP_F_4`；RTS522A PCIe；插拔卡无变化 | D2 §5.12 |
| EC SCI | EC `_GPE=0x6E`；0x6E 与 0x6F 分离 | DSDT 93322 |
| USB-C PD/UCSI | UCSI `USBC000` 是 EC-backed；无 E4 GPIO | SSDT-10；D2 §5.9 |
| Native SATA | `PMODE=0`；无 `00:17.0`；NVMe only | PADCFG；PCI |
| AccuPoint/TrackPoint | G83/HR 规格只有 ClickPad；X30L-J 的 AccuPoint II 是 clickpad 变体（`TPD1/TPD2` 分支），不是 E4 | 官方规格；DSDT 63600 |

> **注意**：L4 只排除**该设备在 ACPI/GNVS 中描述的那个信号**；不排除该设备还有另一个未描述的
> 板级信号落在 E4（那种情况归 C1/C2/C9）。

---

## 6. 哪些兄弟配置能解释 E4

### 6.1 按配置分类

| 兄弟配置 | 如果 E4 是它的信号 | 能解释“absent 高”吗 | 判别 |
|---|---|---|---|
| **带触摸屏的 G83/HR–HV / GCX83 / X30L-J** | 触摸 detect / 辅助 input | **能**：触摸机 detect 低，非触摸机高 | 触摸机 vs 非触摸机 E4 |
| **带指纹的 G83/HR–HV / X30L-J** | 指纹 detect / 辅助 input | **能**：指纹机 detect 低/驱动，非指纹机高 | 指纹机 vs 非指纹机 E4/GFPS |
| **带 smartcard 的 X30L-J** | 智能卡 detect | **能**：有卡槽 detect 低，无卡槽高 | X30L-J 带/不带 smartcard |
| **带 LTE 的 G83/HR–HV / X30L-J** | LTE detect | **能**：有模块 detect 低，无模块高 | LTE 机 vs 非 LTE 机 |
| **电池 S（1× USB4）vs 电池 L（2× TB4）** | board ID / port strap | **能**：不同配置 strap 不同 | 1 口 vs 2 口 E4 |
| **GCX83/P vs G83/HS** | board ID / 市场配置 strap | **能**：不同板/不同配置 | GCX83 vs G83/HS E4 |
| **带摄像头/IR 的配置** | 摄像头 detect | **可能**，但本机很可能有摄像头 | 目视/设备管理器 |
| **SATA 机型（同族不存在）** | SATA DEVSLP / 存储 strap | **理论能**，但 11 代 G83/GCX83 全 NVMe | 找 SATA 机 |
| **1 口 vs 2 口 USB4 retimer** | retimer alert | **弱**：E4 是 input，TB4 全系都有 | 1/2 口 E4 |

### 6.2 最可能的三个故事（按证据强度）

1. **触摸屏 detect 故事（C1）**：
   非触摸 SKU 的 `TPNLDT` 高 → E4 level-high SCI → storm；触摸 SKU 的 `TPNLDT` 低 → 不 storm。
   这最符合“同一固件、不同选件、absent 设备”的机制，也有官方信号名支持。
2. **指纹辅助故事（C2）**：
   非指纹 SKU 的指纹辅助线高 → storm；指纹 SKU 低/驱动 → 不 storm。
   拓扑最强，但缺少 fingerprint detect 的命名/FFC pinout。
3. **Board ID/storage strap 故事（C6）**：
   1 口/2 口、G83/GCX83 的 strap 高 → storm；另一配置低 → 不 storm。
   结构最合理，但没有任何 strap 电阻/BIOS 表证据。

> **诚实结论**：这三个故事都能解释“为什么本 SKU 有 storm”，但**没有一个被板级连通性证明**。
> 现有数据只能把“触摸屏 detect”和“指纹辅助”排在前面，不能命名 E4。

### 6.3 什么能否证

| 假设 | 否证 |
|---|---|
| E4 是触摸屏 detect | 触摸机 E4 仍高；或 E4↔`TPNLDT` 不连通；或触摸机 `TPLT!=0` 但 E4 不变 |
| E4 是指纹辅助 | 指纹机 E4 仍高；或 `GFPS` 是别的 pin 且 E4 不变；或 E4↔指纹 FFC 不连通 |
| E4 是 smartcard detect | G83/HR 主板无 CN2170；或 X30L-J 带/不带 smartcard E4 不变 |
| E4 是 LTE detect | LTE 机 E4 不变；或 E4↔CN2610 不连通 |
| E4 是 board ID/strap | 所有配置 E4 都高；或 E4 是 NC/无电阻 |
| E4 是 SATA DEVSLP | E4↔M.2 DEVSLP 不连通；或拔 SSD 后 E4 不变 |
| “固件表不裁剪”是根因 | 同板同固件的另一 SKU E4 低/被正确禁用；或 BIOS 表按 presence 裁剪 |

---

## 7. 只读判别实验

> 全部只读；需要拆机/万用表的项单独标注。**不做寄存器写、不 reboot、不改 EFI/BIOS。**

### 7.1 T-C1 — 跨 SKU 寄存器/GNVS 对比（最高价值）

**对象**：一台带触摸屏/指纹/LTE 的 G83/HR、HS、HU、HV 或 GCX83/P；最好同 PCR10N/A010D。
**读**：
- `TPLT/TPLM/TPDT/TPDM/FPTT/FPTM/SDS9`；
- `GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI`；
- `GPLP/GPLR/GPI1/TPP1/TPR1`（GNVS 0x974–0x988，C3 计算）；
- E4 `PADCFG0/PADCFG1/STS/GEN/HOSTSW_OWN/PAD_OWN`；
- 触摸/指纹/LTE 设备是否在 ACPI/PCI/USB 中 present。

**判读**：

| 观察 | 解释 |
|---|---|
| 触摸机 E4 低、`TPLT!=0`；本机高、`TPLT=0` | C1 强支持 |
| 指纹机 E4 低、`FPTT!=0`；本机高、`FPTT=0` | C2 强支持；**注意本机物理有指纹但 ACPI SPI 禁用，不能当“无指纹对照”** |
| LTE 机 E4 低/不同；本机高 | C4 支持 |
| 所有 G83 SKU E4 都高/GEN=1 | 共同 strap/NC，不是选件专属（C6/C9） |
| 某 SKU E4 配置完全不同（非 SCI/非 GEN） | 固件表按 SKU 条件化，不是“未裁剪”；需要该 SKU 的 BIOS 表 |
| `GFPS=0x090E0004` | C2 强支持（但注意当前 E4 是 input；指纹机可能改成 output） |
| `TPP1/TPR1=0x090E0004` | C1 强支持（但 E4 是 input，`TPP1/TPR1` 是 output；需要解释） |

### 7.2 T-C2 — 目视/连通性（零风险到低风险）

1. **目视 clickpad**：是否有指纹 sensor 区域/开孔；指纹 FFC 是否连接。
2. **目视 LCD harness**：`CN5390` 是否有 `TPNLDT`/触摸相关 pin；触摸 panel 是否连接。
3. **目视主板**：是否有 CN2170 smartcard 连接器、CN2610 M.2 (3G) 连接器、未装指纹 FFC、
   未装 LTE 模块、board ID 电阻。
4. **万用表（需拆机授权，断电）**：E4 测试点 ↔ `TPNLDT` / 指纹 FFC detect / CN2170 `SCRMDL` /
   CN2610 detect / M.2 DEVSLP 的连通性。
5. **主板照片/丝印**：确认 `A010D`/`FCRYSY2` 的对应关系（B3 的未决项）。

### 7.3 T-C3 — DSDT/BIOS 对比（离线）

1. 找一台同型机的 DSDT/SSDT dump（G83/HS/HU/HV/GCX83/P/X30L-J），搜索：
   - `GPP_E_4`、`0x000E0004`、`0x090E0004`、`SATA_DEVSLP`、`TPNLDT`、`SCRMDL`、`CAMDET`；
   - `TPLT`/`FPTT`/`GFPS`/`GPLI`/`GPLR`/`TPP1`/`TPR1` 的值；
   - `_CRS`/`_PRW`/`_DSM`/`PINR` 中的 g14/pin4。
2. 对比 8.60 vs 8.90 的 DSDT/SSDT（需要 8.90 dump；目前没有）。
3. 对比 BIOS 包的模型列表/EC 版本；不要执行 updater。

### 7.4 T-C4 — 设备交互（只读）

- 触摸屏（若有）：手指触摸，观察 E4/`gpe6F` 是否变化。
- 指纹（若有）：手指按压，观察 E4/`gpe6F`。
- LTE（若有）：插拔 SIM/开关 WWAN，观察 E4。
- 摄像头：开关/遮挡，观察 E4。
- 这些只能**相关**，不能命名 net；如果没有设备，不能做。

### 7.5 判读表

| 观察 | 解释 |
|---|---|
| E4 静态 1、无翻转、`gpe6F` ~352/s 不随动作变 | 静态高源：strap/NC/absent pull-up；不能命名 |
| E4 随触摸/指纹/LTE 动作翻转 | 该设备是源/使能；用该设备的 ACPI/GNVS pin 交叉核对 |
| 某设备 present 时 E4 低，absent 时高 | presence detect（触摸/指纹/smartcard/LTE 等） |
| 所有 SKU 的 E4 都高/GEN=1 | 板级共同 strap/NC，与选件无关 |
| `pinmux-pins` 显示 driver owner | 设备 IRQ；否则 firmware/ACPI/strap |
| `pinconf-pins` 显示 pull-up | 内部上拉；否则外部/悬空 |
| `gpe6F` 速率降为 0 但 E4 仍高 | GPE 使能/dispatch 被其它因素关闭，不是 pad 变低 |

---

## 8. 未验证的型号/规格声明（必须标注）

以下内容**没有**在本机（PCR10N / A010D/0001 / SKU A6G9HREAD521）上验证，不能当事实使用：

| # | 声明 | 状态 | 需要什么才能验证 |
|---:|---|---|---|
| U1 | G83/HS/HU/HV 与 G83/HR 是**同一块 PCB** | **未验证**；只有 baseboard string/拆机/互换证据 | 主板丝印照片、PCB revision、parts lookup |
| U2 | `A010D/0001` = `FCRYSY2` | **未验证**（B3 §2.1） | 主板丝印照片/官方 parts lookup |
| U3 | G83/HV 的 baseboard 是 `A010D/0001` | **未验证** | Geekbench/SMBIOS/拆机 |
| U4 | GCX83/P 与 G83/HS 是同一块板（不只是兼容） | **未验证**；第三方主板互换只证明兼容 | 丝印/PCB revision/官方 BOM |
| U5 | X30L-J 的 `CN2170`/`CN2610`/`CN5390` 信号在 PCR10N 上同样存在 | **未验证**；海外同型手册 | PCR10N boardview/照片/连通性 |
| U6 | G83/HR 本机是否贴装指纹 FFC/LTE 连接器/CN2170 | **未验证** | 拆机照片/目视 |
| U7 | G83/HR 本机是否有摄像头/IR | **未验证** | 目视/设备管理器 |
| U8 | G83/HR 本机是电池 L 还是 S（1/2 USB-C） | 本机 PCI 有 2× TB4 → 倾向 L；**未用官方 SKU 解码验证** | SKU 配置表/官方规格 |
| U9 | GCX83/P 是否有指纹/LTE 选项 | **未验证**；academic 页面未列 | GCX83 详细 spec/parts list |
| U10 | X30L-J 的 LTE/smartcard 选件是否适用于 G83/HR | **未验证**；海外配置不同 | 日本 G83 规格/parts list |
| U11 | 8.90 是否修改 E4/GPIO/GPE | **未验证**；无 8.90 ACPI/SPI dump | 8.90 DSDT/SPI dump |
| U12 | BIOS 8.90 包是一张共享表还是多张 per-board 表 | **未验证**；包级覆盖 ≠ 单表 | 解包/多机型 dump |
| U13 | `TPL1` 是触摸面板（C3 解释）而非 TrackPoint | **L2/L3**；HID 集合支持，但无同型触摸机 DSDT 确认 | 同型触摸机 DSDT/Windows trace |
| U14 | `TPNLDT-P3N` 连到 PCH E4 而非只到 EC | **未验证** | boardview/连通性 |
| U15 | 任何 G83 11 代有 SATA | **未发现证据**；NVMe-only | SATA 机型/boardview |
| U16 | E4 的板级 net 名 | **未知（L3）** | boardview/连通性/BIOS GPIO 表 |

---

## 9. 来源与访问日期

> 本地文件为 L1；公开 URL 访问日期均为 **2026-11-28**。公开页面可能变动；引用的是访问时内容。

### 9.1 本地

| 文件 | 用途 |
|---|---|
| `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin` | G83/HR、PCR10N、A010D/0001、A0、BIOS 8.60、端口表 |
| `Captures/SysReport-20261127-0451/PCI/PCIInfo.txt` | 无 SATA；NVMe；RTS522A；AX201；TB4 |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | GNVS 字段、TPL1/TPD0/FPNT、GPLI/GPLR/GFPI |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt` | GNVS 值、presence 字段 |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | E4 PADCFG/STS/GEN/HOSTSW/PAD_OWN |
| `E3B-INVESTIGATION/agents/D2-physical-identity.md` | 物理身份、候选分析、服务手册 p.27/p.33 |
| `E3B-INVESTIGATION/agents/F2-bios-root-cause.md` | BIOS/GNVS 静态初始化、RVP 表、8.90 阻塞 |
| `E3B-INVESTIGATION/13-E3B-COMPREHENSIVE-AUDIT.md` | 综合审计、L1–L4 |
| `E3B-INVESTIGATION/phase3/B3-schematic-boardview.md` | 无 schematic/boardview；X30L-J 手册 connector 列表；A010D↔FCRYSY2 未证 |
| `E3B-INVESTIGATION/phase3/I3-experiment-value.md` | 实验价值/同型机 ACPI 路线 |

### 9.2 公开来源

| ID | 来源 | URL | 用途 |
|---|---|---|---|
| C-S1 | dynabook G83/HR 2020-11 规格页 | `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/spec.html` | 触摸/指纹/LTE/电池 S-L/TB4 选项 |
| C-S2 | dynabook G83/HS 2021-03 规格页 | `https://dynabook.com/business-mobile-notebook-g-series/g83hs-mar-2021-13-3-inch/spec.html` | 同上；vPro CPU |
| C-S3 | dynabook G83/HU 2022-03 规格页 | `https://dynabook.com/business-mobile-notebook-g-series/g83hu-mar-2022-13-3-inch/spec.html` | 同上；BT5.2 |
| C-S4 | dynabook G83/HV 2022-11 规格页 | `https://dynabook.com/business-mobile-notebook-g-series/g83hv-nov-2022-13-3-inch/spec.html` | 同上 |
| C-S5 | dynabook GCX 2020-winter（11 代） | `https://dynabook.com/academic-mobile-notebook-tablet/gcx-series/2020-winter-model/index.html` | 28W、TB4×2、microSD、PCIe SSD |
| C-S6 | dynabook BIOS 8.90 页面（GCX83/G83/GZ/GS/P） | `https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm` | 8.90 覆盖机型、release notes |
| C-S7 | Portégé X30L-J BTO 规格页 | `http://us.dynabook.com/computers/laptops/portege/X30L/X30L-J-BTO/` | 指纹 standard、AccuPoint II、触摸可选、2× USB4 |
| C-S8 | Portégé X30L-J 维护手册（manualslib 页 138/140/142） | `https://www.manualslib.com/manual/2183421/Dynabook-Portege-X30l-J-Series.html?page=138`（同 140/142） | `CN5390 TPNLDT-P3N`、`CN2170 SCRMDL-P3N`、`CN2610 M.2 (3G)` |
| C-S9 | dynabook.biz G83/HS + GCX83/P 拆机 | `https://dynabook.biz/fan/29383/` | 单主板、单 M.2 NVMe、单 SO-DIMM、无独立 USB 板 |
| C-S10 | dynabook.biz G83/HS/HU/HV/GCX83/P 主板互换 | `https://dynabook.biz/integration_self_repair/33300/`；视频 `https://www.youtube.com/watch?v=rr7fhUC-UtY` | GCX83/P ↔ G83/HS 主板互换（第三方） |
| C-S11 | Geekbench dynabook G83/HS | `https://browser.geekbench.com/v6/cpu/18697587` | G83/HS baseboard `A010D/0001`（第三方） |
| C-S12 | dospara 中古 G83/HU | `https://www.dospara.co.jp/SBR1392/IC674806.html` | G83/HU MB 型番 `A010D/0001`（第三方） |
| C-S13 | Linux `pinctrl-tigerlake.c` | `https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c` | GPP_E pin 226–250；pin 230 `SATA_DEVSLP_0` |
| C-S14 | dynabook G83 服务手册 | `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/MM_G83_Jp_r01.pdf` | 系统基板“交换不可”；FRU 级 |
| C-S15 | dynabook X30L-J 手册 KB 页 | `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01.htm` | 官方维护手册入口 |
| C-S16 | dynabook X30L-J 支持页（PCR10） | `https://support.dynabook.com/support/modelHome?freeText=1200018382` | PCR10 型号对应 |
| C-S17 | dynabook G83/HS 目录 PDF | `https://dynabook.com/b/catalog/dbi-269-g83hs.pdf` | 指纹在 clickpad、LTE、TB4（D2 已引） |
| C-S18 | dynabook G83/HR 详细规格 PDF | `https://dynabook.com/b/spec/g83hr_nov_2020_spec.pdf` | 详细配置表（未逐页 OCR） |

### 9.3 关键源码/文档行号

| 内容 | 位置 |
|---|---|
| GNVS 字段 `GFPS…GPLI` | `DSDT.dsl:1054-1061` |
| `TPLT/TPLM/TPDT/TPDM/FPTT` | `DSDT.dsl:1007-1037` |
| `TPL1` 的 `_HID` 7 种取值 | `DSDT.dsl:63730-63820` |
| `TPD0` 的 “W/ Accupoint” 分支 | `DSDT.dsl:63590-63640` |
| `FPNT` 的 `FPTT`/`GFPS`/`GFPI` | `DSDT.dsl:64900-65020` |
| `TPP1/TPR1` 字段 | `DSDT.dsl:2038-2039`；C3 计算 off 0x980/0x984 |
| GPP_E pin 表 | `pinctrl-tigerlake.c:275-282`、`:378` |
| E4 寄存器 | `e3b-pad/e3b.txt:45-70` |
| GNVS 值 | `e3b-gnvs/e3b.txt:45-69` |

---

## 10. 阻塞项与下一步

### 10.1 阻塞项

1. **没有 PCR10N/A010D 的 schematic/boardview**（B3 独立检索）；官方只有连接器级 pinout。
2. **`A010D/0001` ↔ `FCRYSY2` 未证明**；任何 X30L-J 手册的 connector 信号都只是兄弟板证据。
3. **没有同型机 DSDT/GNVS/pad dump**；I3 已确认 G83/HS Hackintosh repo 没有 OEM ACPI dump。
4. **没有 8.60/8.90 SPI/firmware image**；CAB 加密/不透明；无法看 OEM GPIO 表。
5. **没有本机主板照片/拆机**；无法确认 FFC/connector population。
6. **没有触摸/指纹/LTE 同型机**；无法做最有判别力的跨 SKU 对比。
7. **不能写寄存器/不能 reboot**；不能做 CAGS/GEN0/M.2 拔插测试。

### 10.2 下一步（按价值/风险）

| 优先级 | 动作 | 风险 |
|---:|---|---|
| 1 | 找一台带触摸屏的 G83/HR/HS/HU/HV 或 GCX83/P，按 T-C1 读 `TPLT/GPLI/GPLR/TPP1/TPR1` + E4 | 只读 |
| 2 | 找一台带指纹的 G83，读 `GFPS/GFPI` + E4 | 只读 |
| 3 | 目视本机 clickpad/LCD harness/主板，确认指纹 FFC、触摸 panel、CN2170/CN2610 footprint | 零/低 |
| 4 | 找 X30L-J 带/不带 smartcard/LTE 的 E4 读数（海外同型） | 只读 |
| 5 | 找同型机 DSDT/SSDT dump，搜索 E4/`TPNLDT`/`SCRMDL`/`TPLT`/`FPTT` | 零 |
| 6 | 主板照片/丝印确认 `A010D`/`FCRYSY2`；board ID 电阻 | 零/低 |
| 7 | 万用表连通性（E4↔`TPNLDT`/指纹 FFC/CN2170/CN2610/M.2 DEVSLP） | 需拆机授权 |
| 8 | 8.90 ACPI/SPI dump（从已装 8.90 的同型机） | 只读；不刷 BIOS |

### 10.3 一句话总结

> **G83/HR–HV 是同一 13.3" TGL-U 平台的多选件家族；本机 DSDT 明确证明固件表不按
> presence 完全裁剪。E4 是 input/level-high/SCI，最像某个 absent 选件的 detect/辅助 input。
> 目前最值得验证的三个故事是：触摸屏 `TPNLDT` detect、指纹辅助 input、board ID/storage strap。
> 在拿到 E4↔候选信号的连通性或跨 SKU E4 读数之前，不能命名板级 net，也不能把任何候选
> 当成事实。C 仍是安全基线；B1 仍 NO-GO。**

---

*End of C3. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no reboot; no disassembly.*
