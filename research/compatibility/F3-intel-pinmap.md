# F3 — Intel TGL-LP GPP_E_4 引脚映射与 GPE 语义

> **ERRATA:** `GEI2=5 = GPP_S` in this report is **not supported**
> (`GPCL[5]=0x006C0000`, 17 pads; LP GPP_S is `GPCL[6]=0x006D0000`, 8 pads).
> See `errata/ERRATA-20261129.md` E-2 before citing.

> 只读报告。未写任何寄存器、未改 EFI/ACPI/BIOS、未重启、未进入 Linux、未安装 SSDT。
> 本机：Dynabook G83/HR，i7-1165G7，BIOS 8.60。
> 公开资料访问日期：**2026-11-28**。本机数据来自 `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`
> 与 `Captures/SysReport-20261127-0451/ACPI/`。原始数据 12/12 SHA256 OK（13 号审计 §1）。
> 行号绑定到本地文件；URL 绑定到当日抓取的公开版本。
>
> 本文只回答“Intel 定义了什么、寄存器怎么解、GPE 怎么汇到 0x6F”。
> 板级物理网络仍是 **L3/未知**；本文**不把任何 pin mux 名当作板级网名**，包括 `SATA_DEVSLP_0`。
> 命名：Intel Vol2 的寄存器名写作 `GPPC_E_4`，本文统一写 `GPP_E4` / `GPP_E_4`；同一 pad。

## 0. 结论（先看这里）

1. **封装/球/引脚**：本机是 i7-1165G7，Tiger Lake UP3，**FCBGA1449**（45.5×25 mm）。
   `GPP_E_4` 是封装内 PCH-LP 的 GPIO pad/信号 **GPP_E4**；它由封装球引出，但精确 BGA
   网格坐标（厂商 ballmap 中的行列坐标）不在公开 PDF 中，见 §2 的 L3 限制。
2. **引脚编号**：ACPI group/pin **14/4**，ACPI GPIO **324**，Linux pin **230**
   （GPP_E base 226 + 4），EDK2 `GPIO_PAD=0x090E0004`，coreboot global pad **247**。
3. **Intel 原生功能**：GPP_E4 的默认 native function 是 **SATA Port 0 Device Sleep
   （DEVSLP0）**，在 PCH 侧是 **open-drain 输出**（tri-state 让设备进入低功耗，驱动低表示退出）。
   公开 PDF 没有给该 pad 的 NF 编号；Linux 的 `SATA_DEVSLP_0` 只是这个默认功能的引脚名，
   **不是板级网络名**。下文按惯例称它为 NF1，但“NF1”不是公开 PDF 的原文标签。
4. **板级实际用法**：`PMODE=0`（GPIO）、`TXDIS=1`（输出关闭）、`RXDIS=0`（输入开启）、
   `RXEVCFG=0`（level）、`RXINV=0`、`ROUTE_SCI=1`、`HOSTSW_OWN bit4=0`（ACPI mode）。
   即：**GPIO 输入、level-active-high、SCI、ACPI 事件模式**；不是 native SATA DEVSLP 输出。
5. **PADCFG1=0x30**：`TERM[13:10]=0`（无内部 pull）、`INTSEL[7:0]=0x30`（IRQ 48，
   且是 GPP_E4 的 **RO 复位默认值**）。它不是 pull 设置，也不是 ownership。
6. **GPE 0x6F**：GPP_E（MISCCFG 编码 0xC / ACPI group 14）不在 DSDT 声明的 direct GPE 窗口
   `GEI=[2,3,5]` 中，`GGPE()` 返回 **0x6F**。Intel 定义 0x6F（=111=96+15）为
   **GPIO Tier2 SCI**：`GPE0_STS[127:96].bit15` 是所有 tier-2 GPIO `sci_wake` 的逻辑 OR。
   本机地址：STS `0x186D.bit7`，EN `0x187D.bit7`。
7. **STS/EN/latch**：GPIO `GPI_GPE_STS` 与 PCH `GPE0_STS` 都是 **sticky W1C**；
   “signal high 时置位”不等于“低电平会自动清零”。因此 **STS=1 不能证明 pad 当前为高**：
   持续高（模型 A）、一次性锁存（模型 B）以及 idle-high active-low IRQ 在 ACPI/PCH 层
   都可能同构。现有单次 `RX=1` 只能偏 A，不能排除 B 或极性错误；这是 L3。
8. **关键更正**（相对 A2/13 号审计）：
   - `PAD_OWN` 在 TGL-LP Vol2 中是 **2 bit/pad**（bits[1:0]，bits[3:2] reserved），
     不是“4 bit 字段”；Linux `PADOWN_BITS=4` 是 **nibble 步长**，不是字段宽度。
   - TGL-LP 的 `TERM` 只定义 `0/4/C/F`（none/20k PD/20k PU/native）；coreboot 的
     1k/5k/2k/667 码是跨 SoC 超集，不能拿来解释本机 `0x30`。
   - `INTSEL` 在 Vol2 是 **8 bit（7:0）RO**；EDK2 `B_GPIO_PCR_INTSEL=0x7F` 是较窄的
     代码掩码，不是字段宽度的最终依据。`0x30` 两种宽度都得 48。
   - `PADCFG1=0x30` 是 **硬件复位默认值**（Vol2 §27.4.147 明写 Default: 30h），
     不是 BIOS 写的 pull/ownership。
   - DSDT `GEI=[2,3,5]` 与 Intel `GPIO_CFG/MISCCFG` 复位默认 `[2,3,4]` 不完全一致；
     运行时两个寄存器都未读。E4→0x6F 只要求 0xC 不在三个 direct 值里，两种取值都成立。

---

## 1. 证据等级与来源分层

| 级别 | 本文用法 |
|---|---|
| **L1 observed** | 本地原始值/本地 AML 行；官方寄存器字段定义；公开源码的明确常量/代码路径；ARK 封装规格 |
| **L2 high-confidence** | 由 L1 值 + 官方字段 + 多源一致推出的功能结论（如“GPIO 输入/level/SCI/ACPI mode”） |
| **L3 hypothesis** | 未读寄存器、未测行为、物理网络、精确球坐标、持续高 vs 锁存、macOS 行为 |
| **L4 excluded** | 已被字段定义/方向/地址/官方语义否定的说法 |

### 1.1 来源作用域（TGL-LP 专用 vs 跨 SoC 超集）

| 来源 | 作用域 | 本文用途 | 必须注意 |
|---|---|---|---|
| Intel 500 Series On-Package PCH Datasheet **Vol 1**，631119-007，2021-09 | **TGL-LP/UP3/UP4 专用** | GPIO 特性、pull 默认、SATA DEVSLP0 原生功能 | §16.1 说 pin mux 在 `631119-001-GPIO.xlsx`；该表未在公开页直接提供 |
| Intel 500 Series On-Package PCH Datasheet **Vol 2**，631120-002，2023-02 | **TGL-LP/UP3/UP4 专用** | PADCFG0/1、PAD_OWN、HOSTSW_OWN、GPI_GPE_STS/EN、MISCCFG、GPIO_CFG、GPE0 tier2 | 多处以 “Same description as GPP_F_0” 引用；字段宽度以本卷为准 |
| Intel EDC GPIO 章节（HTML, v006） | **TGL-LP 专用** | GPIO ownership、SCI/SMI、pull 默认、IRQ 脉冲要求 | 页面是 Vol1 的网页版；pin 表仍指向 xlsx；PDF 为 Rev 007 |
| EDK2 `TigerlakeSiliconPkg`（2021-02-04 patch） | **TGL 专用** | 组偏移、3-bit PMODE、2-tier 0x6F、GPP_E 寄存器偏移 | `GpioPinsVer2Lp.h` 是**部分**引脚列表，未列 E4；`INTSEL` 掩码 0x7F 窄于 Vol2 |
| coreboot `src/soc/intel/tigerlake/*` | **TGL 专用** | community/group、GPP_E4_IRQ=0x30、PAD_CFG_GPI_SCI、GPE_EN 只在 SCI route 时置位 | TGL 目录还含 PCH-H 的 ASL 分支；本文只取 LP 的 group/offset；common block 宏是跨 SoC |
| Linux `pinctrl-tigerlake.c` v6.18 | **TGL 专用** | pin 230、GPP_E 226–250、base 320、LP/H 分组 | 引脚名是默认功能名；不包含完整 mux 表 |
| Linux `pinctrl-intel.c` v6.18 | **跨 SoC 超集** | PAD_OWN/HOSTSW 语义、request/IRQ 路径 | `PMODE_MASK GENMASK(13,10)` 是 4-bit 超集；`PADOWN_BITS=4` 是步长 |
| coreboot `intelblocks/gpio_defs.h` / `gpio.c` | **跨 SoC 公共块** | PADCFG 位宏、SCI 宏、MISCCFG 双写 | pull 码表、IOSSTATE/IOSTERM/TOL 是超集；`PAD_CFG_OWN_GPIO_DRIVER` 是软件表位，不写硬件 bit4 |
| Linux ACPICA `evgpe.c` / `hwgpe.c` | **通用 OS** | GPE detect/dispatch/finish、STS/EN 门控 | 不是硬件规格；macOS 行为不能直接套用 |
| 本机 DSDT/SSDT/FACP | **板级固件** | `GPCL[14]`、`GGPE`、`CAGS`、`ISME`、`_L6F/AL6F` | AML 是 OEM 实现，不等于 Intel 参考代码 |

---

## 2. 封装 / 球 / 引脚身份

### 2.1 封装与 die

| 项目 | 值 | 依据 | 级别 |
|---|---|---|---|
| CPU | Intel Core **i7-1165G7**，Tiger Lake，4C/8T | 本机 SMBIOS/审计；ARK | L1 |
| 封装 | **FCBGA1449**，45.5×25 mm | Intel ARK i7-1165G7 “Package Specifications” | L1 |
| PCH | **500 Series On-Package PCH-LP**（与 CPU 同封装） | Intel Vol1 标题/§16.0；本机 `PCHS=2` | L1 |
| GPIO community | PCR port **0x6A**；coreboot 称 `COMM_4`，Linux community index **2** | coreboot TGL `gpio.c:70-76,167-192`；Linux `pinctrl-tigerlake.c:355-371` | L1 |
| Ball/pad | **GPP_E4**（PCH-LP GPIO pad；封装球坐标未公开） | Intel Vol1 §24.1 写作 `GGPP_E4 / DEVSLP0`（原文疑为 `GPP_E4` 的笔误） | L1（名称）/ L3（精确网格坐标） |

> **精确球坐标的限制**：Intel Vol1 §16.1 明确写“GPIO pin implementation including
> multiplexed native functions … refer the spreadsheet, **631119-001-GPIO.xlsx**”。
> 该 xlsx 在公开 EDC 页面上被引用，但截至 2026-11-28 未作为可直接下载的附件暴露；
> 直接构造的 `cdrdv2-public.intel.com/631119/631119-001-GPIO.xlsx` 返回 403。
> 因此本文只能给出“FCBGA1449 封装 + GPP_E4 球/焊盘”，**不能**给出具体网格坐标。
> 若后续拿到该 xlsx 或板级 ballmap，可直接补成 L1。

### 2.2 五套编号交叉表

| 命名空间 | GPP_E_4 的值 | 依据 | 级别 |
|---|---|---|---|
| Intel 信号名 | **GPP_E4** / `DEVSLP0`（默认 native function；NF 编号未公开） | Intel Vol1 §24.1, p.159 | L1 |
| coreboot/MISCCFG group/pin | group **0x0C (12)**, pin **4** | coreboot `gpio_soc_defs.h:313-317`；Vol2 §27.4.3 `0xC = GPP_E` | L1 |
| ACPI group/pin | **14 / 4**（descriptor `0x000E0004`） | DSDT `GPCL[14]` `10097-10106`；ACPI 编码为 group<<16 加 pin | L1 |
| ACPI GPIO number | **324**（GPCL[14][6]=`0x0140`=320 + 4） | DSDT `GNUM` `10408-10413`；raw `e3b.txt:41` | L1 |
| Linux pinctrl pin | **230**（GPP_E 226–250，base 320） | Linux v6.18 `pinctrl-tigerlake.c:289,355` | L1 |
| Linux GPIO offset | **324**（gpio_base 320） | 同上 `TGL_GPP(3,226,250,320)` | L1 |
| EDK2 `GPIO_PAD` | **`0x090E0004`** = `0x09` chipset<<24 + `0x0E` group<<16 + pad 4 | EDK2 patch `GpioPinsVer2Lp.h:769`（group 定义；E4 由 group+pad 组合） | L1/L2 |
| coreboot global pad | **247**（GPP_E0=243 + 4） | coreboot `gpio_soc_defs.h:313-317` | L1 |
| MMIO PADCFG0 | **`0xFD6A0AB0`** = LPCB `0xFD000000` + `0x6A0000` + `0xA70` + 4×`0x10` | DSDT `GPCL[14]`；EDK2 `GPP_E_PADCFG_OFFSET 0xA70`；raw `e3b.txt:78` | L1/L2（`PADBAR` 运行时未读） |
| MMIO PADCFG1 | **`0xFD6A0AB4`** | PADCFG0 + 4；raw `e3b.txt:79` | L1/L2（同上） |
| GPIO GPE STS | **`0xFD6A014C`**（ACPI group 14, dword 0） | DSDT `GPCL[14][5]=0x014C`；EDK2 `GPP_E_GPI_GPE_STS 0x014C` | L1 |
| GPIO GPE EN | **`0xFD6A016C`**（STS + 0x20） | DSDT `ISME` `+0x20`；EDK2 `GPP_E_GPI_GPE_EN 0x016C` | L1 |
| HOSTSW_OWN | **`0xFD6A00BC`**（group E, reg 3） | DSDT `GPCL[14][3]=0xBC`；EDK2 `GPP_E_HOSTSW_OWN 0xBC` | L1 |
| PAD_OWN | **`0xFD6A0040`**（group E, dword 0） | DSDT `GPCL[14][4]=0x40`；EDK2 `GPP_E_PAD_OWN 0x40` | L1 |

> 注意 1：`0xA70` 是 **GPP_E group 的 PADCFG 偏移**（`GPCL[14][2]`），不是 `PADBAR`。
> `PADBAR` 本身（community +0x00C）预期为 `0x700`；不要把两者混写。
>
> 注意 2：`0x090E0004` 与 `0x000E0004` 不是同一编码空间。前者是 EDK2 的
> chipset/group/pad 编码，后者是 ACPI 的 group/pin 编码；二者都指向 GPP_E4，不冲突。
>
> 注意 3：**GPP_E 有三套 group 数字，不要混用**：
> - coreboot 内部 group ID / `MISCCFG` 编码：**0x0C**（0xC = GPP_E，见 Vol2 §27.4.3）。
> - ACPI `GPCL` 索引 / `GGRP` 值：**14 (0x0E)**（见 DSDT `GPCL[14]`）。
> - EDK2 `GPIO_PAD` 的 group nibble：**0x0E**（`0x090E`）。
> 因此“ACPI group 14”不等于“MISCCFG 0x0C”；读 `MISCCFG` 时应找 **0xC**，不是 14。

---

## 3. Intel 定义的原生功能 vs 板级实际使用

### 3.1 Intel 定义的 PMODE / NF

Vol2 §27.4.90（p.1142）对 `PAD_CFG_DW0.PMODE[12:10]` 的定义：

| PMODE | Intel 定义 | 本机 | 说明 |
|---:|---|---|---|
| `0h` | **GPIO controls the Pad** | **是** | 当前就是 GPIO 模式 |
| `1h` | Function 1（若该 pad 有） | 否 | 按默认名/惯例，GPP_E4 的 NF1 = **SATA DEVSLP0**；公开 PDF 未给 NF 编号 |
| `2h`–`7h` | Function 2–7（若该 pad 有） | 否 | 公开 PDF **未**逐 pad 列出 E4 的 NF2–NF7；完整表在 631119-001-GPIO.xlsx |
| `8h`–`Fh` | 仅 4-bit PMODE 的 SoC 才有 | 不适用 | TGL-LP 的 bit13 是 reserved，PMODE 只有 3 bit |

**该默认 native function 的官方描述**（Vol1 §24.1, p.159）：

```
GGPP_E4 / DEVSLP0            OD
Serial ATA Port [0] Device Sleep: This is an open-drain pin on the PCH side.
PCH will tri-state this pin to signal to the SATA device that it may enter a
lower power state ... PCH will drive pin low to signal an exit from DEVSLP state.
Note: This pin can be mapped to SATA Port 0.
```

要点：

- 这是 **PCH → SATA device 的输出**（open-drain，外部/设备侧上拉），不是输入。
- `DEVSLP0` 是 SATA Port 0 的 device sleep；`GPP_E5/DEVSLP1` 是 Port 1。
- Linux `pinctrl-tigerlake.c:289` 的 `PINCTRL_PIN(230, "SATA_DEVSLP_0")` 只是把该 pad
  的默认 native function 名印在 pin 230 上；**不是**说本机板级网络叫 `SATA_DEVSLP_0`。

### 3.2 板级实际使用（观测）

| 维度 | 观测 | 含义 | 级别 |
|---|---|---|---|
| PMODE | `0` | GPIO 模式，不是 native | L1 |
| TXDIS | `1` | 输出缓冲关闭/Hi-Z | L1 |
| RXDIS | `0` | 输入缓冲开启 | L1 |
| RXSTATE | `1` | 当前采样为高 | L1（单次快照） |
| RXEVCFG | `0` | level 触发 | L1 |
| RXINV | `0` | 不反相，active-high | L1 |
| ROUTE | SCI=1, IOAPIC/SMI/NMI=0 | 只路由 SCI/GPE | L1 |
| HOSTSW_OWN | bit4=0 | ACPI mode | L1 |
| PAD_OWN | 00 | host domain | L1 |

**结论（L2）**：板级把 GPP_E4 当作 **GPIO 输入 + ACPI SCI** 使用，而不是 SATA DEVSLP 输出。
即使板上曾有 SATA DEVSLP 网络，当前方向（输入）也与 DEVSLP 的 PCH 输出语义相反；
`PMODE=0` 更直接排除了 native function 正在生效。

> **不要从引脚名推网名**：`SATA_DEVSLP_0` 是 Intel/Linux 的 mux 名；板级网络仍是 L3。
> 13 号审计把“SATA_DEVSLP_0 residual”列为候选之一，但该候选若指“native DEVSLP 功能”
> 应降为 **L4**；若指“同一个 ball 被板厂当 GPIO/strap 用”，那只是“ball 复用”假设，
> 不能由名字本身支持。见 §8 的更正。

---

## 4. PADCFG0 / PADCFG1 逐位表

### 4.1 PADCFG0 `0xFD6A0AB0` = `0x00080102`

二进制：`0000 0000 0000 1000 0000 0001 0000 0010`

| Bits | 字段（Vol2 名称） | 本值 | 解码 | 官方依据 | 级别 |
|---:|---|---:|---|---|---|
| 31:30 | `PADRSTCFG` | 0 | `00` = Global Reset 或 RSMRST# | Vol2 §27.4.90 p.1142 | L1 |
| 29 | `RXPADSTSEL` | 0 | raw RX pad state | 同上 | L1 |
| 28 | `RXRAW1` | 0 | 不强制 RX=1 | 同上 | L1 |
| 27 | Reserved（coreboot 公共块名 `NAFVWE`） | 0 | Vol2 标 reserved；coreboot 名称是跨 SoC 遗留 | Vol2；coreboot `gpio_defs.h:33` | L1/L2 |
| 26:25 | **`RXEVCFG`** | 0 | **level** | Vol2：0=Level,1=Edge,2=Disable,3=Either | L1 |
| 24 | `PREGFRXSEL` | 0 | 非滤波 RX | Vol2 | L1 |
| 23 | **`RXINV`** | 0 | 不反相；且**不影响 `GPIORXSTATE`** | Vol2 p.1142 | L1 |
| 22:21 | `RXTXENCFG` | 0 | GPIO 模式下由 RXDIS/TXDIS 控制 | Vol2 | L1 |
| 20 | `GPIROUTIOXAPIC` | 0 | 不路由 IOAPIC | Vol2 | L1 |
| 19 | **`GPIROUTSCI`** | 1 | **可产生 SCI** | Vol2 p.1143 | L1 |
| 18 | `GPIROUTSMI` | 0 | 不路由 SMI（TGL-LP 该字段 RO） | Vol2 | L1 |
| 17 | `GPIROUTNMI` | 0 | 不路由 NMI（RO） | Vol2 | L1 |
| 16:13 | Reserved | 0 | — | Vol2 p.1143 | L1 |
| 12:10 | **`PMODE`** | 0 | **GPIO**（TGL-LP 3 bit） | Vol2；EDK2 `B_GPIO_PCR_PAD_MODE` = BIT12 或 BIT11 或 BIT10 | L1 |
| 9 | **`GPIORXDIS`** | 0 | 输入使能 | Vol2 p.1143 | L1 |
| 8 | **`GPIOTXDIS`** | 1 | **输出关闭/Hi-Z** | Vol2 p.1143 | L1 |
| 7:2 | Reserved | 0 | — | Vol2 | L1 |
| 1 | **`GPIORXSTATE`** | 1 | **当前 RX 为高**（RXDIS=0 时才有效） | Vol2 p.1143 | L1（快照） |
| 0 | `GPIOTXSTATE` | 0 | TX 驱动 0（但 TXDIS=1，不驱动） | Vol2 | L1 |

**一致性检查（L2）**：`0x00080102` 正好等于 coreboot
`PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)` 的 **DW0** `0x00080100`
（GPIO + TX_DISABLE + SCI + level + no invert + PWROK/RSMRST 编码）再加只读的
`RXSTATE=1`。这说明观测值与“固件把该 pad 配成 GPIO SCI 输入”的常规写法在 DW0 级一致；
但**不能**据此证明 BIOS 用了哪一段代码/表项。注意 DW1 并不完全等同该宏：
本机 `PADCFG1=0x30` 中 coreboot 所称的 `IOSSTATE` 位（Vol2 在 TGL-LP 标为 reserved）
为 0，而 coreboot 的 `PAD_IOSSTATE(TxDRxE)` 在启用 IOSTANDBY 时是 `0x9<<14`；
因此这里只是 DW0 级吻合，不能反推完整宏。

### 4.2 PADCFG1 `0xFD6A0AB4` = `0x00000030`

| Bits | 字段 | 本值 | 解码 | 官方依据 | 级别 |
|---:|---|---:|---|---|---|
| 31:14 | Reserved | 0 | — | Vol2 §27.4.147 p.1162 | L1 |
| 13:10 | **`TERM`** | 0 | **`0000` = none（无内部 pull）** | Vol2 §27.4.43 p.1127；§27.4.147 | L1 |
| 9:8 | Reserved | 0 | — | Vol2 | L1 |
| 7:0 | **`INTSEL`** | `0x30` | **IRQ 48**；GPP_E4 的 **RO 默认值 `30h`** | Vol2 §27.4.147：Default `30h`，RO | L1 |

**关键更正**：

- `0x30` 的 bit4/bit5 都在 `INTSEL[7:0]` 内，不是 pull，也不是 ownership。
- Vol2 §27.4.147 明写 `PAD_CFG_DW1_GPPC_E_4` 的 **Default: 30h**，且 `INTSEL` 是 **RO**。
  因此 `0x30` 是硬件复位默认值，不是 BIOS 编程的“中断号”或“pull 配置”。
- `PADCFG0.GPIROUTIOXAPIC=0`，所以 IRQ48 当前**未路由**；`INTSEL=0x30` 只是该 pad 的
  固定 IRQ 号/默认值，不代表 IRQ 正在工作。
- EDK2 `B_GPIO_PCR_INTSEL 0x7F` 是 7-bit 掩码；Vol2 定义 `7:0` 8-bit。两者对 `0x30`
  都得 48。**以 Vol2 为准**：字段是 8 bit；EDK2 掩码是代码约束，不是字段宽度。
- TGL-LP 的 `TERM` 只有 `0000 none / 0100 20k PD / 1100 20k PU / 1111 native`
  （Vol2 §27.4.43）。coreboot 公共块里的 `1k/5k/2k/667` 码是跨 SoC 超集，
  在本平台是 reserved，不能用于解释 `0x30`。
- coreboot 的 `PAD_CFG_OWN_GPIO_DRIVER (1<<4)` 是 **`pad_config[1]` 的软件表位**；
  `gpio_configure_owner()` 用它决定写 `HOSTSW_OWN`，不会把 bit4 写进硬件 `PADCFG1`。
  硬件 `PADCFG1` 的 bit4 属于 `INTSEL`。不要把两者混为“PADCFG1 bit4 = ownership”。
- Vol2 的 TGL-LP `PADCFG1` 只定义 `TERM[13:10]` 和 `INTSEL[7:0]`；`31:14` 与 `9:8`
  都是 reserved。coreboot 公共块的 `IOSSTATE[17:14]`、`IOSTERM[9:8]`、`TOL[25]`
  是跨 SoC 字段；本机这些位为 0，不能据此推断 TGL-LP 有这些字段。

---

## 5. 所有权、SCI、level/edge、RX/TX

### 5.1 三层“所有权”必须分开

| 层 | 寄存器/字段 | 本值 | 含义 | 不能证明什么 |
|---|---|---|---|---|
| Pad 归属 | `PAD_OWN`，2 bit/pad | `00` | **Host**（ACPI mode 或 GPIO driver mode） | 不是“ACPI 所有”；00 只排除 CSME/ISH |
| Host 软件角色 | `HOSTSW_OWN`，1 bit/pad | `0` | **ACPI mode**：输入事件更新 `GPI_GPE_STS`/NMI/SMI，`GPI_STS` 被屏蔽 | 不证明 AML 有 consumer |
| 事件消费者 | AML `_L6F/AL6F`、驱动、SMM | 静态 0 个 E4 consumer | 当前是 **orphan GPE** | 不能排除运行时/SMM/EC 消费者 |

**官方语义**：

- Vol2 §27.4.20（p.1112-1113）`HOSTSW_OWN` bit：
  - `0 = ACPI Mode`：GPIO input event 只更新 `GPI_GPE_STS`、`GPI_NMI_STS` 和/或
    `GPI_SMI_STS`；`GPI_STS` update 被屏蔽。
  - `1 = GPIO Driver Mode`：只更新 `GPI_STS`；GPE/NMI/SMI update 被屏蔽。
- Vol2 §27.4.7（p.1107-1108）`PAD_OWN`：
  - `00 = Host GPIO ACPI Mode or GPIO Driver Mode`；host 拥有；host ownership 期间
    **对 Pad Configuration 寄存器组没有读写限制**。
  - `01 = ME`，`10 = ISH`（原文该行误写 “ME has ownership”，按上下文应为 ISH），
    `11 = Reserved`。
  - DSDT `GGPO` 的 `& 0x03` 正好读这 2-bit 字段；它不是“2-bit packing”，也不是
    4-bit 字段的全部。Linux `PADOWN_BITS=4` 的 nibble 步长包含 2 个 reserved bit。
- Vol1 §16.2.9（p.90）：“Any PCH GPIO can be owned either by the host, ISH, or the
  Intel CSME. When selected and controlled by CSME or ISH, those GPIOs can no longer
  be used by the host.”

**组合结论（L2）**：本机是 **host domain + ACPI mode**。这解释了为什么
`GPI_GPE_STS.bit4=1` 而 `GPI_STS` 不更新；但它**不**证明 ACPI AML 里有一个 E4 的
`_L6F`/`_PRW`/`_AEI` consumer。13 号审计的“orphan GPE”结论仍然成立。

### 5.2 Linux 能不能 claim？

- `intel_gpio_request_enable()` 只检查 `intel_pad_owned_by_host()`，即 `PAD_OWN`；
  本机 `PAD_OWN=00` → **可以通过 raw GPIO request**（H2 的更正正确）。
- `intel_gpio_irq_type()` 另外检查 `intel_pad_acpi_mode()`；`HOSTSW_OWN=0` → 返回
  `-EPERM`，并打印 “pin N cannot be used as IRQ”。所以 **GPIO IRQ 路径被拒**，
  但“任何驱动都不能 claim”是假的。
- 官方还说 host ownership 期间 PADCFG 没有读写限制；真正阻止写的是
  `PADCFGLOCK/TX`，不是 `HOSTSW_OWN`。这影响未来 B1 的写前提，但不改变当前结论。

### 5.3 SCI / SMI / NMI / IOAPIC

- Vol1 §16.0（p.87）：**SCI (GPE) 和 IOAPIC interrupt capable on all GPIOs**；
  NMI/SMI 只在选定 GPIO 上可用。
- Vol1 §16.2.6（p.89，EDC “SCI / SMI# and NMI”）列出可路由 SMI/NMI 的 GPIO：
  `GPP_B14, GPP_B20, GPP_B23; GPP_C[23:22]; GPP_D[4:0]; GPP_E[8:0]; GPP_E[16:13]`。
  所以 GPP_E4 **也在 SMI/NMI 可选集合内**，但本机 `GPIROUTSMI/NMI=0`，未使用。
- Vol2 `GPIROUTSCI` bit19：`1 = Routing can cause SCI`；“does not affect any interrupt
  status bit within GPIO, but is used as the last qualifier for the GPE indication to
  the intended recipient(s), e.g. PMU.”
- `GPI_GPE_EN` 的 note：pad 还必须被路由为 GPE，即 `GPIRoutSCI=1`，才会产生 GPE。
  本机 `SCI=1`、`GEN.bit4=1`，两条件都满足。

### 5.4 Level / edge

- `RXEVCFG[26:25]` 决定的是“内部 RX pad state 如何送给下一级逻辑/中断触发”：
  `0=Level, 1=Edge, 2=Disable, 3=Either`（Vol2 p.1142）。
- 它**不**决定 `GPI_GPE_STS` 是否 sticky。STS 是独立的 W1C sticky 位；见 §7。
- 本机 `RXEVCFG=0` + `RXINV=0` + `RXSTATE=1` → **level-active-high** 的当前配置。
  但“当前配置是 level”不等于“pad 从过去到未来一直高”；见 §7 的 A/B 模型。

### 5.5 RX / TX

- `GPIORXDIS=0` → 输入缓冲使能；`GPIOTXDIS=1` → 输出缓冲关闭/Hi-Z。
  所以本机是**纯输入**。`TXSTATE=0` 只是“若输出使能会驱动 0”，当前不驱动。
- `GPIORXSTATE` 是“after Glitch Filter logic stage”的当前内部 RX 状态，
  **不受 PMODE 和 RXINV 影响**；`RXDIS=1` 时读回 0（Vol2 p.1143）。
  因此 `RX=1` 是 pin 高（post-glitch-filter、pre-RXINV），不是 `RXINV` 反相后的逻辑值。
- `RXRAW1=0` → 没有内部强制 RX=1；`TERM=0`（coreboot 名 `PULL=0`）→ 没有内部上拉。
  所以快照中的高电平来自**外部**（板级上拉/驱动/strap），不是 SoC 内部拉高。

---

## 6. GPIO group → 2-tier GPE 0x6F

### 6.1 GPE0 的 128 位布局

Intel Vol2 把 PCH GPE0 分成四段：

| GPE0 位段 | 归属 | 说明 |
|---|---|---|
| `[31:0]` | GPIO direct window 0 | 由 `GPIO_CFG.DW0` + `MISCCFG.DW0` 选一个 GPIO group |
| `[63:32]` | GPIO direct window 1 | 由 `GPIO_CFG.DW1` + `MISCCFG.DW1` 选一个 group |
| `[95:64]` | GPIO direct window 2 | 由 `GPIO_CFG.DW2` + `MISCCFG.DW2` 选一个 group |
| `[127:96]` | PMC / tier-2 | bit15 = **GPIO_TIER2_SCI_STS**，所有 tier-2 GPIO `sci_wake` 的 OR |

Vol2 §4.2.13 还明确写：**GPE0_STS bits 95:0 are claimed by the GPIO register block**。
所以 0x6F（111）不在 GPIO direct 窗口内，它是 PMC 侧的 tier-2 汇总位。

官方原文（Vol2 §4.2.13, p.68-69）：

```
15  RW/1C/V  GPIO Tier2 SCI Status (GPIO_TIER2_SCI_STS):
             This bit is a logical OR of sci_wake from tier 2 GPIO's.
```

对应 EN（Vol2 §4.2.14, p.71-72）：

```
15  RW/V  GPIO Tier2 SCI EN (GPIO_TIER2_SCI_EN):
          Used to enable the setting of GPIO_TIER2_SCI_STS to generate wake/SCI#.
```

`0x6F = 111 = 96 + 15`，所以 **0x6F 就是 tier-2 master GPE**。
EDK2 也直接写：

```
/// Groups mapped to 2-tier General Purpose Event will all be under
/// one master GPE_111 (0x6F)
#define PCH_GPIO_2_TIER_MASTER_GPE_NUMBER  0x6F
```

（EDK2 patch `GpioRegs.h`，本地抓取 `edk2_tgl_patch.txt:1070-1076`。）

### 6.2 本机地址

FACP：`GPE0_BLK=0x1860`，长度 `0x20`（字节访问），见
`Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl:39-45,147-152`。

GPE0 块内布局：STS 16 字节 `0x1860-0x186F`，EN 16 字节 `0x1870-0x187F`。
因此：

```
GPE 0x6F: 111/8 = 13 = 0x0D; 111%8 = 7
PCH GPE0_STS 0x6F = 0x1860 + 0x0D = 0x186D, bit7
PCH GPE0_EN  0x6F = 0x1870 + 0x0D = 0x187D, bit7
```

等价地，Vol2 的 PMC 偏移 `6Ch/7Ch` 相对 PMC I/O base `0x1800`
（由 `GPE0_BLK=0x1860` 与 STS offset `60h` 反推）：
`0x1800+0x6C=0x186C` dword bit15 → `0x186D` bit7；
`0x1800+0x7C=0x187C` dword bit15 → `0x187D` bit7。

> **未直接读**：E3/E3b 没有直接读 `0x186D/0x187D`；`gpe6F` 计数和 flags 只证明
> detect 时 `STS & EN`。所以“0x6F 的硬件来源是 g14p4 的 tier-2 OR”是 **L2**，
> 不是 L1。13 号审计已明确这一点（`13-E3B-COMPREHENSIVE-AUDIT.md:39,232-233`）。

### 6.3 为什么 GPP_E 是 tier-2

DSDT 的 `GGPE()`（`DSDT.dsl:10431-10464`）：

```
Local0 = GGRP(pad)        // group
Local1 = GNMB(pad)        // pin
Local2 = pin >> 5         // dword
if (group,dword) 不在 {(GEI0,GED0),(GEI1,GED1),(GEI2,GED2)}:
    return 0x6F
else:
    return (index - dword)*0x20 + pin
```

本机 `PNVA`（raw `e3b.txt:41`）：

```
PCHS=2  LPCB=0xfd000000  GEI=[2, 3, 5]  GED=[0, 0, 0]
```

对 GPP_E4：`group=14 (0x0E)`、`dword=0`；14 不在 `{2,3,5}` → `GGPE()` 返回
**0x6F**（`DSDT.dsl:10436-10441`）。所以 GPP_E 不是 direct window，走 tier-2 OR。

**Direct 值的一个来源差异（必须标注）**：

- Intel Vol2 `GPIO_CFG`（PMC MMIO，PMC BAR + `0x1920`，§4.3.72）复位默认 `432h`：
  `DW0=2 (GPP_A), DW1=3 (GPP_R), DW2=4 (GPD)`。
- Intel Vol2 `MISCCFG`（GPIO community `0x10`，§27.4.3）复位默认 `36043200h`：
  同样是 `DW0=2, DW1=3, DW2=4`。
- DSDT `GEI` 是 `GGRP`/`GPCL` 的 **group index**（2=GPP_A, 3=GPP_R, 5=GPP_S）；
  `MISCCFG` 的 DW 编码值 0–0xC 恰好与这些 group index 同序。因此 `GEI=[2,3,5]`
  表示 direct groups 是 **A/R/S**；如果 BIOS 把它同步到 `MISCCFG`，`DW2=5` 就是 GPP_S。
  但 Intel `GPIO_CFG/MISCCFG` 的复位默认是 **2/3/4（A/R/GPD）**，两者不完全一致。
  **运行时 `GPIO_CFG`/`MISCCFG` 都没有读**，所以不能断言硬件里到底是 4 还是 5。
- 对本文结论而言，只要 `0xC (GPP_E)` 不等于 `DW0/DW1/DW2`，GPP_E 就是 tier-2。
  `{2,3,5}` 和 `{2,3,4}` 都不含 0xC，所以 **E4→0x6F 的结论不受这个差异影响**；
  但“0x6F 的完整硬件路由”仍是 L2，反证方法是读这两个寄存器（见 §10）。

**双写要求**：Vol2 对每个 direct window 都写 “Both `GPIO_CFG.DWx` and
`MISCCFG.DWx` must be programmed to the same GPIO group.” coreboot 的
`pmc_gpe_init()` 也同时写 PMC `GPIO_GPE_CFG (0x1920)` 和 GPIO community
`MISCCFG`（`coreboot_common_pmclib.c:683-697`；`gpio.c:887-902`）。
如果两者不一致，硬件路由不可靠；这是未来只读检查的重点。

### 6.4 0x6F 不是 EC / PCIe 的直接位

- EC 的 dmesg 是 `GPE=0x6E`，与 0x6F 相邻但不同位。
- 0x6F 在 Vol2 的位名就是 `GPIO_TIER2_SCI_STS`，是 tier-2 GPIO OR；PCIe 热插拔/PME
  的**直接**事件走 `HOT_PLUG`/`PCI_EXP`/`PME` 等其它位。若某个 PCIe WAKE# 被路由到
  tier-2 GPIO pad，它仍会以 GPIO tier-2 的身份出现在 0x6F；本机四个 wake pad
  （PSWP/WLWK/WWKP/PSW2）当前 `ISME=0`，所以不是它们。
- 这支持“0x6F 的源是某个 tier-2 GPIO group”，但不单独证明是 GPP_E4；GPP_E4 的
  特殊性来自 DSDT 的非 direct 判定 + `GPI_GPE_STS/GEN bit4` 的观测。
- 13 号审计在已采样的 18 个 `GPCL` 组里只看到 g14p4 的 `STS&GEN=1`；这是
  **scope-limited L2**，不是“绝对唯一源”（未声明组、SMM、未来热插拔未排除）。

---

## 7. STS / EN / latch 语义

### 7.1 GPIO 层

Vol2 §27.4.29（p.1117-1118）`GPI_GPE_STS_GPP_F_0` 的 bit0 描述：

```
These bits are set any time the corresponding GPIO pad is set up as an input,
under host ownership and the corresponding GPIO signal is high (or low if the
corresponding RXINV bit is set).
If the corresponding enable bit is set in the GPI_GPE_EN register, then when the
GPI_GPE_STS bit is set:
- If the system is in an S3-S5 state, the event will also wake the system.
- If the system is in an S0 state (or upon waking back to an S0 state), an SCI
  will be generated, depending on the GPIRoutSCI bit for the corresponding pad.
These bits are sticky bits and are cleared by writing a 1 back to this bit position.
The state of GPI_GPE_EN does not prevent the setting of GPI_GPE_STS.
```

拆开看：

1. **置位条件**：pad 是 input、host ownership、信号 high（或 RXINV 后 low）。
2. **sticky**：写 1 才清；信号变低**不会**自动清。
3. **GEN 不是清位**：`GPI_GPE_EN` 只决定该 STS 是否参与 OR；GEN=0 也照样能置 STS。
   本机 `STS bit2=1 & GEN bit2=0` 就是这条规则的直接实例；反过来
   `GEN bit16=1 & STS bit16=0` 证明 GEN=1 也不会强制 STS=1。
4. **SCI 需要两个条件**：`GPI_GPE_EN=1` **且** `GPIRoutSCI=1`。
   本机两者都满足（bit4）。

Vol2 §27.4.32（p.1119-1120）`GPI_GPE_EN`：

```
This bit is used to enable/disable the generation of GPE to cause SCI and/or wake
when the corresponding GPI_GPE_STS bit is set.
0 = disable GPE generation
1 = enable GPE generation
Note: The pad must also be routed for GPE functionality ... GPIRoutSCI must be set to '1'.
```

### 7.2 PCH 层

Vol2 §4.2.13（GPE0_STS[127:96], p.68-69）与 §4.2.10-4.2.12 的 STS 描述同样是：
“set any time the corresponding GPIO is setup as an input and the corresponding GPIO
signal is high (or low if RXINV)”；“sticky bits and are cleared by writing a 1 back”。
`GPE0_EN` 只 gate wake/SCI，不清 STS。

### 7.3 ACPICA 的行为

Linux v6.18 `drivers/acpi/acpica/evgpe.c`：

- `acpi_ev_detect_gpe()`：读 enable 和 status，只有
  `(status_reg & enable_reg) & register_bit` 才 dispatch（`evgpe.c:621-690`）。
- `acpi_ev_gpe_dispatch()`：先 `ACPI_GPE_DISABLE` 清 EN；level GPE 不在此时清 STS；
  然后 queue method（`evgpe.c:764-813`）。
- `acpi_ev_finish_gpe()`：level GPE 调 `acpi_hw_clear_gpe()` 写 1 清 PCH STS；
  然后 `ACPI_GPE_CONDITIONAL_ENABLE` 条件恢复 EN（`evgpe.c:578-599`）。
- `acpi_hw_clear_gpe()` 只写 GPE0 block 的 status 位（`hwgpe.c:200-232`），
  **不会**写 GPIO community 的 `0xFD6A014C`。
- 如果 GPE 没有 handler 也没有 `_Lxx/_Exx` method，dispatch 会“disable the GPE and
  leave it disabled permanently”（`evgpe.c:770-780`）。本机有 `_L6F`（AML 注释
  “Level-Triggered GPE”，`DSDT.dsl:28729`），所以走 method 路径；但 `_L6F/AL6F`
  不处理 E4，所以没有**已知的 AML/Linux 路径**清 E4 的 GPIO STS
  （SMM/固件直接 MMIO 未排除）。

### 7.4 为什么“清 PCH STS”无效

```
GPIO 侧 (STS & GEN) 仍为 1
  → tier-2 OR 仍为 1
  → PCH GPE0_STS 0x6F 在 finish 清掉后立刻被硬件重新置 1
  → SCI 再次有效
  → 下一次 detect/dispatch
```

所以 ACPICA 清 PCH STS 只是清了“结果”，没有清“源”。要停 loop，必须让
`(GPI_GPE_STS & GPI_GPE_EN)` 变 0：

- `GEN0`：清 `GPI_GPE_EN.bit4`（对 E4 的源级屏蔽，模型 A/B 都有效；前提是该位可写/
  未被 `PADCFGLOCK` 锁住，未测；E16 等其它源另计）；
- `CAGS`：写 1 清 `GPI_GPE_STS.bit4`（只在 pad 已低、STS 是 stale latch 时有效；
  pad 仍高时会立刻重设）。

### 7.5 模型 A vs 模型 B

| | 模型 A：pad 持续高 | 模型 B：一次性锁存，pad 已低 |
|---|---|---|
| pad 当前电平 | 高 | 低 |
| `GPI_GPE_STS.bit4` | 1；W1C 后 µs 内重设 | 1；W1C 后保持 0，直到下一次高事件 |
| `GPI_GPE_EN.bit4` | 1 | 1 |
| `PCH GPE0_STS 0x6F` | 1；清后立刻重锁 | 1；只要 GPIO STS 仍 1，也会重锁 |
| `gpe6F` 速率 | 352/s | 352/s（完全一样） |
| 374 个 1 Hz 样本 | 91.2/5.1/3.7/0 | 完全一样 |
| 唯一可观测差异 | `RX=1` 持续；W1C 后立即回 1 | `RX=0` 多数；W1C 后保持 0 |
| `CAGS` 效果 | 清后立刻重设，风暴继续 | 清后 OR 变低，风暴停止 |
| `GEN0` 效果 | 停 | 停 |

**结论（L3）**：现有数据（单次 `RX=1`、374/374 `STS=1`、0% `EN=1/STS=0`）只能证明
“2-tier OR 在观测期内从未低”，**不能**区分 A 和 B。官方 STS 语义明确允许 B（sticky latch），
所以不能把 `STS=1` 当作“pad 当前高”的证据。要闭合，必须做高频 `RX` 采样或
（授权后）W1C `GPI_GPE_STS`；这两项都不在本轮执行。

第三种可能是 **idle-high 的 active-low IRQ**：板级器件空闲时把线拉高，固件却用
`RXINV=0` + level-high，于是 idle 高被当成“断言”。它在寄存器层与模型 A 同构
（`RX=1`、`STS=1`），区别只在设备活动时 `RX` 是否短暂变 0。要区分 A 与这种极性
错误，需要设备交互矩阵或原理图；本文不把它写成事实。

### 7.6 352/s 是什么

E2b 的 374 样本与 04:52 boot 数据表明：周期约 **2.84 ms**，`EN=0` 的 dispatch 窗口
约 2.59 ms（91.2%），`EN=1/STS=1` 的等待窗口约 0.145 ms（5.1%）。这是
**ACPICA/OS 的软件往返速率**，不是 352 Hz 的硬件信号。物理源可以是一个 DC 高电平，
也可以是一次性锁存；两者都不需要 352 Hz 输入。本文采纳 E2b 的 L2 结论，不重新推导。

---

## 8. 与 A2 / E2b / 13 号审计的差异与更正

| 旧说法 | 本文更正 | 依据 |
|---|---|---|
| A2：`PAD_OWN` 是 **4 bit/pad** | TGL-LP Vol2 定义 **2 bit/pad**（bits[1:0]），bits[3:2] reserved；Linux `PADOWN_BITS=4` 是 **nibble 步长**，不是字段宽度。pin4 的 nibble 为 0，结论“host”不变 | Vol2 §27.4.7 p.1107-1108；Linux `pinctrl-intel.c:51-53` |
| A2：TGL `INTSEL` 是 **7 bit（0x7F）** | Vol2 定义 `INTSEL[7:0]` **8 bit RO**；EDK2 `0x7F` 是较窄的代码掩码。`0x30` 两种宽度都得 48 | Vol2 §27.4.147 p.1162；EDK2 `edk2_tgl_patch.txt:1062` |
| A2：`PADCFG1=0x30` 是 `INTSEL=48` | 正确；但更强：`PAD_CFG_DW1_GPPC_E_4` 的 **Default 就是 30h**，且 INTSEL **RO**。它不是 BIOS 写的 pull/ownership | Vol2 §27.4.147 p.1162 |
| A2：`PADCFG1` bit4 的 ownership 语义未决 | 硬件 bit4 是 `INTSEL[4]`；coreboot 的 `PAD_CFG_OWN_GPIO_DRIVER (1<<4)` 是 `pad_config[1]` 的软件表位，`gpio_configure_owner()` 用它写 `HOSTSW_OWN`，不写硬件 bit4 | Vol2 §27.4.147；coreboot `gpio_defs.h:76`；`gpio.c:141-175` |
| A2/13 引用 coreboot 的 `IOSTERM`/`IOSSTATE`/`TOL`/pull 码表 | TGL-LP Vol2 只定义 `TERM=0/4/C/F`（none/20k PD/20k PU/native），`31:14` 与 `9:8` 是 reserved；coreboot 的 `IOSSTATE[17:14]`、`IOSTERM[9:8]`、`TOL[25]`、1k/5k/2k/667 码是跨 SoC 超集。`0x30` 的 TERM=0 仍是 none | Vol2 §27.4.43 p.1127；§27.4.147 p.1162；coreboot `gpio_defs.h:80-95` |
| E2b：`MISCCFG` 期望 `2/3/5` | `GEI=[2,3,5]` 是 `GGRP`/GPCL 的 group index（A/R/S），不是已读的 `MISCCFG` 镜像；若 BIOS 同步过去，`DW2=5` 才是 GPP_S。Intel `GPIO_CFG/MISCCFG` 复位默认是 `2/3/4`（A/R/GPD）。运行时两者都未读；E4→0x6F 只要求 0xC 不在三个 direct 值中，两种都成立 | Vol2 §4.3.72 p.121-122；§27.4.3 p.1105-1106；raw `e3b.txt:41` |
| 13：`PAD_OWN=0` 是“host domain, not CSME” | 正确；官方值是 `00 = Host ACPI or GPIO Driver Mode`。它不是“ACPI ownership”的证明；ACPI mode 由 `HOSTSW_OWN=0` 证明 | Vol2 §27.4.7 p.1107-1108；§27.4.20 p.1112-1113 |
| 13：`HOSTSW_OWN bit4=0` 是 ACPI-owned | 正确，但应写成“**ACPI mode**”：输入事件只更新 GPE/NMI/SMI，`GPI_STS` 被屏蔽；它不证明 AML consumer | Vol2 §27.4.20 p.1112-1113 |
| 13 候选 2：`SATA_DEVSLP_0` residual | 作为“native SATA DEVSLP 仍在用”是 **L4**：PMODE=0、TXDIS=1、RXDIS=0，且 DEVSLP 是 PCH **输出**；本机是输入。作为“同一个 ball 被板厂复用为 GPIO/strap”才是 L3，且不能由名字支持 | Vol1 §24.1 p.159；PADCFG0 |
| “No driver can claim” | 假。Linux `intel_gpio_request_enable()` 只查 `PAD_OWN`；`PAD_OWN=0` 允许 raw GPIO request；只有 GPIO IRQ 路径因 ACPI mode 被拒 | Linux `pinctrl-intel.c:540-556,1213-1216` |
| `STS=1` 说明 pad 当前高 | 不成立。STS 是 sticky W1C；“signal high 时置位”不等于“低电平自动清零”。STS=1 可能是 stale latch | Vol2 §27.4.29 p.1117-1118；§4.2.13 p.68-69 |
| `0x6F` 是 EC/PCIe 共享位 | 0x6F 的官方位名是 `GPIO_TIER2_SCI_STS`，是 tier-2 GPIO OR；EC 是 0x6E，PCIe 热插拔/PME 的**直接**事件是其它位。经 tier-2 GPIO 的 PCIe WAKE# 仍可能出现在 0x6F | Vol2 §4.2.13 p.68-69；E2b §3.6 |

---

## 9. L1 / L2 / L3 / L4 限制（明确版）

### L1 — 直接观测或官方字段定义

- 封装：i7-1165G7 **FCBGA1449**，45.5×25 mm（ARK）。
- 引脚身份：GPP_E4 = ACPI group 14/pin 4 = GPIO 324 = Linux pin 230 = EDK2
  `0x090E0004` = coreboot global 247。
- 本地原始值（单次快照）：`PADCFG0=0x00080102`、`PADCFG1=0x00000030`、
  `GPI_GPE_STS=0x00000014`、`GPI_GPE_EN=0x00010010`、
  `HOSTSW_OWN=0x00002080`、`PAD_OWN=0x00000000`。
- 官方字段定义：Vol2 的 `PADCFG0/1`、`PAD_OWN`、`HOSTSW_OWN`、`GPI_GPE_STS/EN`、
  `MISCCFG`、`GPIO_CFG`、`GPE0_STS/EN[127:96]`；Vol1 的 SATA DEVSLP0、GPIO 特性、
  pull 默认。
- 本地 AML：`GPCL[14]` `10097-10106`；`GGPE` `10431-10464`；`CAGS` `10791-10818`；
  `ISME` `10820-10848`；`_L6F` `28729-28770`；`AL6F` `SSDT-5.dsl:2905-2946`。
- FACP：GPE0 block `0x1860`，长度 `0x20`（`FACP-1.dsl:39-45,147-152`）。
- Linux：`SATA_DEVSLP_0` pin 230（v6.18 `pinctrl-tigerlake.c:289`）；
  `PAD_OWN/HOSTSW` 语义与 request/IRQ 路径（`pinctrl-intel.c`）。
- ACPICA：detect/dispatch/finish 的代码路径（v6.18 `evgpe.c`/`hwgpe.c`）。

### L2 — 多源高置信推断

- PADCFG0/1 解码：GPIO 输入、RX 高、TX 关闭、level、active-high、SCI only、ACPI mode、
  host domain、无内部 pull。
- `PMODE=0` 排除 native SATA DEVSLP0 正在生效；板级把该 pad 当 GPIO SCI 输入。
- `PADCFG1=0x30` 是 INTSEL=48 的 RO 默认值，不是 pull/ownership。
- `GPI_GPE_STS/GEN bit4` 共同贡献 tier-2 OR；`GGPE()` 对 g14p4 返回 0x6F；
  0x6F 是 `GPE0_STS[127:96].bit15` 的 tier-2 master。
- 352/s 是 ACPICA/OS 软件往返速率，不是硬件频率。
- `HOSTSW_OWN=0` + `PAD_OWN=0` = host + ACPI mode；不是“AML 有 consumer”。

### L3 — 假设/未闭合

- **pad 当前持续高 vs 一次性锁存 vs idle-high active-low IRQ**：单次 `RX=1` +
  374/374 `STS=1` 不能区分；官方 sticky 语义允许 B，极性错误则表现为 A。
- **PADCFG/STS/GEN 的第二次独立读取**：当前只有一次脚本快照；手动全 1 读
  （`0xFFFFFFFF`）未被解释为有效寄存器值，需 T1 的 mmap/pread 方法对照。
- **`PADBAR` 运行时值**：`PADCFG0/1` 地址依赖 `PADBAR=0x700`；`0xFD6A000C` 未读，
  地址的运行时确认是 L3（`GPI_GPE_STS/EN/HOSTSW/PAD_OWN` 不依赖 PADBAR）。
- **精确 BGA 网格坐标**：公开 PDF 未给；需要 `631119-001-GPIO.xlsx` 或板级 ballmap。
- **运行时 `GPIO_CFG`/`MISCCFG` 值**：未读；0x6F 的完整硬件路由未 L1 闭合。
- **PCH GPE0 STS/EN 0x6F 的直接值**：未读；只有 `gpe6F` 计数/flags。
- **物理板级网络**：未知；`SATA_DEVSLP_0` 不是网名。
- **运行时 ACPI/AML/SMM/EC consumer**：静态搜索 0 命中，但不是“证明不存在”。
- **macOS 的 `_L6F→XL6F` 抑制机制**：Linux ACPICA 行为不能直接套 macOS。
- **`PADCFGLOCK/TX` 与 GEN 写语义**：未读/未测；影响未来 B1，不影响当前只读结论。
- **E16 的未来行为**：`GEN bit16=1/STS bit16=0`，是第二个潜在 orphan；尚未表征。

### L4 — 已排除/不支持

- **native SATA DEVSLP0 正在使用**：`PMODE=0`、`TXDIS=1`、`RXDIS=0`，方向与
  open-drain 输出相反。
- **`SATA_DEVSLP_0` 是板级网络名**：它只是 Linux 默认 native function 名 / Intel 功能名。
- **`PADCFG1=0x30` 是 pull 设置**：TERM=0，0x30 在 INTSEL 字段内。
- **`PAD_OWN=0` 等于 ACPI ownership**：00=host（ACPI 或 GPIO driver mode）；
  ACPI mode 要看 `HOSTSW_OWN`。
- **`HOSTSW_OWN=0` 证明有 AML consumer**：它只定义事件状态路由。
- **`STS=1` 证明 pad 当前高**：STS 是 sticky W1C。
- **0x6F 是 EC/PCIe 的直接共享位**：官方位名是 GPIO tier-2 SCI；EC 是 0x6E，
  PCIe 直接事件是其它位；经 tier-2 GPIO 的 WAKE# 另计。
- **TGL-H 的 pin 185/编号适用于本机**：TGL-H 的 GPP_E4 是 pin 185；本机 TGL-LP 是 230。
- **“任何驱动都不能 claim”**：Linux raw GPIO request 可以，只有 IRQ 路径被拒。

---

## 10. 反证与下一步只读检查

| # | 检查 | 会推翻什么 | 风险 |
|---:|---|---|---|
| 1 | 读 `REVID @0xFD6A0000`、`PADBAR @0xFD6A000C`，确认 `PADBAR & 0xFFFF == 0x700`；再读 `0xFD6A0AB0` | 地址/`PADBAR` 错误；`PADCFG0` 解码失效 | 只读；SIGBUS 风险，需 INT34C5 窗口 |
| 2 | 读 `GPIO_CFG`（PMC BAR + `0x1920`）和 `MISCCFG @0xFD6A0010`，比较 DW0/DW1/DW2 是否都不等于 `0xC` | 若 `0xC` 出现在某个 DW，GPP_E 是 direct，0x6F 结论被推翻 | 只读 |
| 3 | 读 PCH `GPE0_STS/EN 0x186D/0x187D` bit7，观察风暴时是否翻转 | 0x6F 的 tier-2 来源/门控 | 只读；I/O 端口访问 |
| 4 | ≥1 kHz 采样 `PADCFG0.RX` + `GPI_GPE_STS.bit4` + `GEN.bit4` + PCH STS/EN | 若 `RX` 大多为 0 → 模型 B；若恒 1 → 模型 A | 只读 |
| 5 | 对照 pad：对 `STS=1 & GEN=0` 的 GPP_E2 等读 `PADCFG0/1` | 若某个对照 pad `RX=0`，直接证明 stale latch 在硬件上成立 | 只读 |
| 6 | 读 `PADCFGLOCK/TX @0xFD6A0098/0x9C` bit4；E16 的 PADCFG/STS/GEN | 未来 GEN0 是否被锁；E16 是否第二个活源 | 只读 |
| 7 | 通过官方渠道获取 `631119-001-GPIO.xlsx` 或板级 ballmap | 精确球坐标/完整 NF 表；当前 L3 | 公开只读；不要买/绕过访问控制 |
| 8 | 原理图/boardview 或设备交互矩阵 | 物理网络；当前 L3 | 只读/物理操作；避免 S3/电源键 |

**W1C / GEN0 不在本轮范围**：它们需要单独授权，且会消费事件/关闭 wake；
本文不执行、不建议现在执行。

---

## 11. 来源与本地行号

### 11.1 官方 Intel（TGL-LP 专用）

| 来源 | URL / 标识 | 访问日期 | 用途 |
|---|---|---|---|
| Intel 500 Series On-Package PCH Datasheet **Vol 1**，Rev 007，2021-09 | https://cdrdv2-public.intel.com/631119/631119-007.pdf | 2026-11-28 | §16.0-16.2.10（p.87-90）GPIO 特性/pull/ownership/TERM；§24.1（p.159）`GGPP_E4 / DEVSLP0` |
| Intel 500 Series On-Package PCH Datasheet **Vol 2**，Rev 002，2023-02 | https://cdrdv2-public.intel.com/631120/631120-002.pdf | 2026-11-28 | §4.2.10-4.2.14（p.66-72）GPE0；§4.3.72（p.121-122）GPIO_CFG；§27.4.3（p.1105-1106）MISCCFG；§27.4.7（p.1107-1108）PAD_OWN；§27.4.20（p.1112-1113）HOSTSW_OWN；§27.4.29（p.1117-1118）GPI_GPE_STS；§27.4.32（p.1119-1120）GPI_GPE_EN；§27.4.90（p.1141-1143）PAD_CFG_DW0；§27.4.147（p.1161-1162）PAD_CFG_DW1 GPP_E4 |
| Intel EDC — GPIO Ownership | https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/006/gpio-ownership/ | 2026-11-28 | host/ISH/CSME ownership |
| Intel EDC — SCI / SMI# and NMI | https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/006/sci-smi-and-nmi/ | 2026-11-28 | SCI 全 GPIO；SMI/NMI 选定 GPIO；`GPP_E[8:0]` |
| Intel EDC — Integrated Pull-ups and Pull-downs | https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/006/integrated-pull-ups-and-pull-downs_17/ | 2026-11-28 | 内部 pull 默认关闭，BIOS 写 `PAD_CFG_DW1` |
| Intel EDC — Interrupt / IRQ via GPIO Requirement | https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/006/interrupt-irq-via-gpio-requirement/ | 2026-11-28 | GPIO 中断脉宽 ≥100 µs |
| Intel EDC — Native Function and TERM Bit Setting | https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/006/native-function-and-term-bit-setting/ | 2026-11-28 | native function 的 TERM=1111 动态终止 |
| Intel EDC — Signal Description (GPIO) | https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/006/signal-description_10/ | 2026-11-28 | 明确 pin mux 表在 `631119-001-GPIO.xlsx` |
| Intel ARK — i7-1165G7 | https://www.intel.com/content/www/us/en/products/sku/208662/intel-core-i71165g7-processor-12m-cache-up-to-4-70-ghz/specifications.html | 2026-11-28 | FCBGA1449，45.5×25 mm |

### 11.2 EDK2 / coreboot / Linux（公开源码）

> 下表的 `file:line` 是 2026-11-28 从 URL 抓取版本的本地行号；`edk2_tgl_patch.txt`
> 是从 mail-archive 页面提取的纯文本。URL 可复现同一版本；行号可能随 upstream 变化。

| 来源 | URL / 本地抓取 | 访问日期 | 用途 |
|---|---|---|---|
| EDK2 TigerlakeSiliconPkg patch（2021-02-04） | https://www.mail-archive.com/devel@edk2.groups.io/msg27240.html | 2026-11-28 | `GpioRegs.h`、`GpioRegsVer2.h`、`GpioPinsVer2Lp.h` |
| EDK2 `B_GPIO_PCR_PAD_MODE` / `TERM` / `INTSEL` / 2-tier 0x6F | 本地 `edk2_tgl_patch.txt:1039,1058,1062,1070-1076` | 2026-11-28 | 3-bit PMODE；INTSEL 0x7F；0x6F master |
| EDK2 GPP_E offsets | 本地 `edk2_tgl_patch.txt:1138,1249,1260,1272,1276,1292` | 2026-11-28 | PAD_MAX 25；PAD_OWN 0x40；HOSTSW 0xBC；STS 0x14C；EN 0x16C；PADCFG 0xA70 |
| coreboot TGL `gpio_defs.h` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_defs.h | 2026-11-28 | `GPP_E4_IRQ 0x30`（line 262）；`HOSTSW_OWN_REG_0 0xb0`；`GPI_GPE_STS_0 0x140`；`GPI_GPE_EN_0 0x160`；`PAD_CFG_BASE 0x700` |
| coreboot TGL `gpio_soc_defs.h` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_soc_defs.h | 2026-11-28 | GPP_E=0xC；GPP_E0=243…E4=247；`GPIO_MAX_NUM_PER_GROUP=27` |
| coreboot TGL `gpio.c` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/gpio.c | 2026-11-28 | COMM_4；GPP_E group 320；`soc_pmc_gpio_routes()` |
| coreboot common `gpio_defs.h` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/include/intelblocks/gpio_defs.h | 2026-11-28 | PADCFG 位宏；`PAD_CFG_GPI_SCI`（line 483-489）；pull 码表（跨 SoC 超集） |
| coreboot common `gpio.c` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/gpio/gpio.c | 2026-11-28 | `gpio_configure_owner()`（141-175）；`gpi_enable_gpe()`（178-205）；MISCCFG（860-902） |
| coreboot common `pmclib.c` / TGL `pmc.h` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/pmc/pmclib.c；https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/pmc.h | 2026-11-28 | `GPIO_GPE_CFG 0x1920`；双写 GPIO_CFG + MISCCFG |
| Linux v6.18 `pinctrl-tigerlake.c` | https://raw.githubusercontent.com/torvalds/linux/v6.18/drivers/pinctrl/intel/pinctrl-tigerlake.c | 2026-11-28 | TGL-LP pin 230 `SATA_DEVSLP_0`（289）；GPP_E 226-250（355）；TGL-H pin 185（579） |
| Linux v6.18 `pinctrl-intel.c` | https://raw.githubusercontent.com/torvalds/linux/v6.18/drivers/pinctrl/intel/pinctrl-intel.c | 2026-11-28 | `PADOWN_BITS 4`（51）；`intel_pad_owned_by_host()`（198）；`intel_pad_acpi_mode()`（223）；request（540-556）；IRQ（1213-1216） |
| Linux v6.18 ACPICA `evgpe.c` | https://raw.githubusercontent.com/torvalds/linux/v6.18/drivers/acpi/acpica/evgpe.c | 2026-11-28 | detect（621-690）；dispatch（764-813）；finish（578-599） |
| Linux v6.18 ACPICA `hwgpe.c` | https://raw.githubusercontent.com/torvalds/linux/v6.18/drivers/acpi/acpica/hwgpe.c | 2026-11-28 | `acpi_hw_low_set_gpe()`（134-199）；`acpi_hw_clear_gpe()`（200-232） |

### 11.3 本机文件（行号）

> DSDT `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`
> （13 号审计 §1）；以下行号绑定到 `Captures/SysReport-20261127-0451/ACPI/`。

| 文件 | 行号 | 用途 |
|---|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `10097-10106` | `GPCL[14]` = `{0x006A0000,0x19,0x0A70,0xBC,0x40,0x014C,0x0140}` |
| 同上 | `10431-10464` | `GGPE()`：非 direct 返回 `0x6F` |
| 同上 | `10791-10818` | `CAGS()`：只写 `1<<pin` 到 STS（W1C），不清 GEN |
| 同上 | `10820-10848` | `ISME()`：读 `(STS & GEN) >> pin & 1` |
| 同上 | `28729-28770` | `_L6F()`：调 `AL6F`；`CPRT=0` 跳过 P0L6..P3L6 |
| 同上 | `22289` | `GPI0._CRS` `CML4 = LPCB + 0x006A0000` |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl` | `2905-2946` | `AL6F()`：只处理 PSWP/WLWK/WWKP/PSW2，无 E4 |
| `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl` | `39-45,147-152` | GPE0 block `0x1860`，长度 `0x20`，byte access |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | `41-42` | `PCHS=2 LPCB=0xfd000000 GEI=[2,3,5] GED=[0,0,0]`；`CPRT=0` |
| 同上 | `78-83` | PADCFG0/1、STS、GEN、HOSTSW、PAD_OWN 原始值 |
| `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/gpe-results/A-inserted/samples.csv` | `1-5` | `gpe6F` / `gpe6F_flags`（`STS enabled` = STS=1/EN=0 dispatch 窗口） |
| `13-E3B-COMPREHENSIVE-AUDIT.md` | `12-33,66-100,138-153,155-175,217-250,284-307,331-355` | 综合审计：机制 L2、物理网络 L3、0x6F 未直读、`0xFFFFFFFF` 数据可靠性、B1 NO-GO |
| `agents/A2-register-decode-audit.md` | `12-21,46-75,103-123,137-205` | 旧解码；本文更正 PAD_OWN 宽度/INTSEL 宽度/默认值 |
| `agents/E3b-causal-chain-audit.md` | `16-58,91-122,124-193,197-353,408-437` | 因果链、0x6F、374 样本、A/B 模型 |
| `agents/H2-redteam.md` | `31,286-317,439,846-865` | Linux `PAD_OWN` 检查、`HOSTSW_OWN` 更正、B1 NO-GO |

---

## 12. 一句话给主会话

**GPP_E4 的芯片侧 pad 身份和寄存器语义已按公开 TGL-LP 文档闭合（精确球坐标与
`GPIO_CFG`/`MISCCFG` 仍未 L1）：它是 TGL-LP PCH-LP 的 GPP_E group pin 4，
Intel 默认 native function 是 SATA DEVSLP0（open-drain 输出），但本机 PMODE=0、TXDIS=1、RXDIS=0、
level/SCI/ACPI mode，实际是 GPIO 输入而不是 native SATA；GPP_E 不在 direct GPE 窗口，
经 tier-2 OR 汇到 GPE 0x6F（GPE0_STS[127:96].bit15，本机 0x186D/0x187D bit7）。
STS 是 sticky W1C，`STS=1` 不能证明 pad 当前高；持续高 vs 一次性锁存 vs 极性错误仍是 L3。
`SATA_DEVSLP_0` 只是 mux 名，不是板级网名；物理网络仍未知。**
