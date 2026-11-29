# D3 — Windows 驱动 / INF / ACPI ID 与 GPP_E_4（G83/HR）

> **只读**。没有执行安装器/更新器，没有接受 EULA，没有启动 Windows/Linux，没有重启，
> 没有写任何硬件寄存器，没有改 EFI/config/SSDT/BIOS/EC，没有修改其他报告。
> **访问日期**：2026-11-28（所有 URL）。本地文件按路径/行号引用。
> **证据等级**：**L1** 直接观测（文件/行/URL/字节）；**L2** 高置信（多源闭合）；
> **L3** 假设（给出反证方法）；**L4** 已排除/不支持（给出测试或反例）。
> **机器基线**：dynabook G83/HR，Type 1 Version `A6G9HREAD521`，baseboard `A010D/0001`，
> BIOS 8.60；DSDT SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`。
> A3 已更正：`PCR10N` 是 SMBIOS SKU/platform Part No，不是 PCB 号；本文不再把它当板号。
> **A Phase-4 更正：** 本机 `FPNT` 实际**没有 `_PRW`/`_DSM`**；文中“E4 不在 `_PRW`/`_DSM`”
> 应理解为“这些对象不存在”。物理指纹是 Synaptics USB WBDI `06CB:00D4`，不是 SPI `FPNT`。

**方法**：只读检查本机 `Captures/SysReport-20261127-0451/ACPI/` 的 DSDT/SSDT、
`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/` 的 pad/GNVS、`13-E3B-COMPREHENSIVE-AUDIT.md`
与 `agents/H2-redteam.md`；只读访问 Dynabook 官方页面/KB、DriverIdentifier G83/HS 扫描、
Treexy 驱动数据库、Intel 社区公开系统清单 XML、Microsoft Learn GPIO/ACPI 文档。
没有执行任何安装器/更新器，没有接受 EULA。

---

## 0. 结论（先看这里）

1. **没有找到任何公开的 G83/HR Windows 包、INF、ACPI ID 或厂商接口，声明、请求或消费
   GPIO 324 / GPP_E_4，或为 GPE 0x6F 注册驱动级 handler。**
2. **“驱动存在” ≠ “这个 pin 被用”。** G83/HR 官方包确实有 Intel Serial IO（GPIO 控制器）
   和 dynabook System Driver；G83/HS 的第三方 Windows 11 扫描也看到 `ACPI\INT34C5`、
   `TOSB1000` I2C HID、Synaptics WBDI、UCSI、Dynabook Hotkey/Service Control。
   但它们的 ACPI 资源分别是 **控制器 MMIO/IRQ14、GPP_B_20、USB、EC、HID**，没有一个是 324。
3. **Intel GPIO 控制器驱动拥有包含 E4 寄存器的 64 KB MMIO 窗口，但这不是“消费 E4”。**
   控制器驱动管理整个 GPIO community；pin 的使用需要 ACPI 给某个 client 分配
   `GpioIo`/`GpioInt` 资源，或 `_AEI` 事件。本机两者都没有 324。
4. **本机 OEM ACPI 中没有 324 的消费者证据**：`_AEI` 0 命中；`_CRS`/`PINR`/GNVS 无 324；
   `_L6F/AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2`，不处理 E4；`CPRT=0`，`P0L6..P3L6` 不执行。
   `CAGS` 只清 STS，`ISME` 只读；没有 AML 写 E4 的 GEN。
5. **GPE 0x6F 的 handler 是 OEM AML，不是 Windows 驱动。** Windows 的 `Acpi.sys` 解释 AML
   并派发 GPE；没有公开文档记载“厂商驱动注册任意 GPE handler”的 WDM 接口。`_L6F` 本身
   不消费 E4，所以“某个 Windows-only 驱动处理了 0x6F”既无证据，也不是正常 Windows 驱动模型。
6. **解释 storm 不需要假设一个 Windows-only 驱动。** 若 Windows 使能 0x6F，它继承同一个
   orphan GPE；Windows 是否 auto-enable 0x6F 未在 Windows 上验证（**L3**）。不能把
   “Linux 有 storm”或“Windows 有某个驱动”直接推成“Windows 驱动负责”。
7. **证据等级**：
   - **L2**：本机 ACPI/INF 层没有 324 的声明消费者；Intel GPIO 是控制器驱动；
     dynabook System Driver 是 ACPI function driver，不绑定 GPI0。
   - **L3**：某个未文档化的内核驱动直接 MMIO 写 E4；TVALZ/DVALZ 的 IOCTL 暴露通用
     ACPI/内存访问；Windows 的 0x6F auto-enable 行为；SMM/EC 侧直接访问/驱动。
   - **L4**：指纹/触摸板/UCSI/Thunderbolt/读卡器/蓝牙/WLAN 的 ACPI 路径使用 E4；
     “Intel GPIO 驱动认领所有 pin”；“Dynabook System Driver 处理 0x6F”；
     “驱动存在就能解释 storm”。

---

## 1. 本机基线（L1）

### 1.1 GPIO 控制器与 E4

**引脚身份**：GPP_E_4 = group 14 / pin 4 = ACPI GPIO **324** = Linux pin 230；SoC 默认
NF1 名 `SATA_DEVSLP_0`（这不是板级网名；F3/CANDIDATE-TABLE）。

| 项 | 值 | 证据 |
|---|---|---|
| GPIO 控制器 `\_SB.GPI0` | `_HID` 返回 `INT34C5`（`PCHS=2`，非 `PCHH`） | `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:22192-22209` |
| `GPI0._CRS` | IRQ14（Shared, Level, ActiveLow）+ 4 个 64 KB MMIO 窗口（`0x6E/0x6D/0x6A/0x69` 社区） | `DSDT.dsl:22257-22293` |
| `GPI0` 的 ACPI 状态 | `INT34C5:00`，status 15 | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:86-88` |
| E4 寄存器 | `PADCFG0=0x00080102`，`PADCFG1=0x30`，`STS=0x14`，`GEN=0x10010`，`HOSTSW_OWN=0x2080`，`PAD_OWN=0` | `e3b-pad/e3b.txt:77-84` |
| E4 语义 | GPIO input、TX off、RX=1、level、active-high、SCI=1、SMI=0、IOAPIC=0、no pull | 同上；`e3b-pad/e3b.json` `padcfg` |
| E4 所有权 | `HOSTSW_OWN` bit4=0（ACPI-owned）；`PAD_OWN` pin4=0（host 域，不是 CSME） | `e3b-pad/e3b.txt:82-83`；H2 §2.4 |
| GPCL[14] | community `0x006A0000`，PADCFG offset `0x0A70`，HOSTSW `0xBC`，PAD_OWN `0x40`，STS `0x014C`，EN `0x0140` | `DSDT.dsl:10097-10106` |

**数据限制**：pad 值是 E3b **单 boot、单方法、单次快照**。文件里记录了这些值是 L1；
“当前硬件仍相同”是 L3（H2）。GNVS/PINR 也是该 boot 的快照。

**关键区分**：`GPI0._CRS` 的 `0x6A0000` 窗口覆盖 E4 的寄存器地址，但 `_CRS` 没有给任何
client 分配 E4 这个 pin。控制器驱动“能碰到寄存器”不等于“把 E4 当信号使用”。

**附注**：`GEN=0x10010` 同时置了 bit16（GPP_E_16），而 `STS` bit16=0；E16 是第二个
ACPI-owned `GEN=1/STS=0` orphan（H2/G2）。它不改变本文对 E4 的结论，但任何“只清 E4”
的修复都要考虑 E16；这不是 Windows 驱动问题。

### 1.2 本机 ACPI 设备与 Windows 绑定候选

| ACPI 设备 | HID/CID | 本机存在性 | Windows 驱动族 | GPIO/IRQ 资源 | E4？ |
|---|---|---|---|---|---|
| `GPI0` | `INT34C5` | 是（status 15） | Intel Serial IO GPIO（`iaLPSS2_GPIO2_TGL`） | IRQ14 + 4×64 KB MMIO；无 `GpioInt/GpioIo` | 控制器，不是 pin consumer |
| `TPD0` | `TOSB1000` / `PNP0C50` | 是（`TPDT=1`,`TPDM=1`） | Microsoft I2C HID + HID class | `GpioInt`，`GNUM(GPDI)` = **GPP_B_20** | 否 |
| `TPL1` | `ATML3432` 等（`TPLT` 选择） | 否（`TPLT=0`） | I2C HID（可选触摸/笔） | `GpioInt`，`GNUM(GPLI)` = **GPP_E_17** | 否 |
| `FPNT` | `FPC1011/FPC1020/VFSI/EGIS/...`（`FPTT` 选择） | 否（`FPTT=0`，`_STA=0`） | Synaptics WBF（USB）/ FPC（FPNT） | `GpioIo` pin 8；`GpioInt` `GNUM(GFPI)` = **GPP_E_3** | 否 |
| `BTH0` | `INT33E1` | 否（`SDS9=1`，`_STA` 要求 2） | Bluetooth UART | `GpioIo` `GNUM(GBTK)` = **GPP_B_4**；`GpioInt` `GNUM(GBTI)` = 0 | 否 |
| `EC` | `PNP0C09` | 是 | Microsoft ACPI EC | `_GPE=0x6E` | 否 |
| `VALZ` | `TOS6208` | 是（`_STA=0x0B`） | dynabook System Driver（TVALZ/DVALZ） | 无 `_CRS`；EC/SMBus/ACPI methods | 否 |
| `BT` | `TOS6205` | 否（`_STA=0`） | Bluetooth ACPI（TOSRFEC/DRFEC） | 无 | 否 |
| `HAPS` | `TOS620A` | 条件（`HAPE`） | HDD protection / shock sensor | 无 | 否 |
| `FBDT` | `TOS620D` | 条件（`NOSM/RTEG`） | function button | 无 | 否 |
| `AMW0` | `PNP0C14` | 是 | Microsoft WMI + dynabook provider | 无 | 否 |
| `HIDD` | `INTC1051` | 条件（`HEFE`） | Intel HID event filter | 无 `_CRS` | 否 |
| `CIND` / `DIND` | `INT33D3` / `INT33D4` | 条件（`IUCE/IUDE`；本机 status scan 未见） | Intel GPIO Buttons | 无 `_CRS` | 否 |
| `USBC000` | `USBC000` / `PNP0CA0` | 条件（`USTC/UCMS`） | Microsoft `UcmUcsiAcpiClient` | memory + `_DEP` EC；无 GPIO | 否 |
| `SPFD` | `INTC1058` | 条件（`CVFS`） | Intel SPI OED | `GpioIo/GpioInt` pins `0x8F/0x8D/0x165`；无 324 | 否 |
| `MCHP1930`×7 | `MCHP1930` | 条件（`POME/PLID`） | I2C 设备 | 仅 `I2cSerialBus`；无 GPIO | 否 |

行号：
- `TPD0`：`DSDT.dsl:63537-63685`（`_STA` 在 63660）；
- `TPL1`：`DSDT.dsl:63686-63860`（`_STA` 在 63843）；
- `FPNT`：`DSDT.dsl:64893-64980`；
- `BTH0`：`DSDT.dsl:56006-56087`（`_STA` 在 56079-56087）；
- `EC`：`DSDT.dsl:93286-93322`；
- `VALZ`：`DSDT.dsl:74189-74204`；
- `BT/HAPS/FBDT`：`DSDT.dsl:86725-86731`、`:87146-87193`；
- `AMW0`：`DSDT.dsl:87198-87210`；
- `HIDD`：`DSDT.dsl:95691-95710`；
- `CIND/DIND`：`DSDT.dsl:95661-95690`；
- `USBC000`：`SSDT-10.dsl:97-142`；
- `SPFD`：`DSDT.dsl:72995-73070`；
- `MCHP1930`：`DSDT.dsl:25867-25930`（其余实例同型）。

### 1.3 ACPI 消费者搜索（L1/L2）

| 检查 | 结果 | 证据 |
|---|---|---|
| `_AEI` | **0**（14 个 DSL、32 个 AML） | H2 §2.3.2；本机 `grep -n '_AEI' *.dsl` 0 |
| `GpioIo/GpioInt` 宏 | 25 处；静态 pin 只有 `0x0000`（占位）、`0x0001`、`0x0008`、`0x008D`、`0x008F`、`0x0165`、`0xFFFF`（sentinel/无效）；**无 324/0x0144** | `DSDT.dsl` 全文；H2 正确 `0x8C` AML parse：17 descriptors（11 Int/6 Io），无 324 |
| `PINR()` | 30 对，`(14,4)` **0**（E3b boot 快照） | `e3b-gnvs/e3b.txt:75`；`e3b-gnvs/e3b.json` `pinr_pairs` |
| GNVS 7 字段 | `GFPS=0`、`GFPI=E3`、`WBBR=C10`、`GBTK=B4`、`GBTI=0`、`GPDI=B20`、`GPLI=E17`；**无 E4** | `e3b-gnvs/e3b.txt:44-51` |
| GNVS whole-region 24-bit scan `0x000E0004` | **0 hit**（E3b boot 快照） | `e3b-gnvs/e3b.txt:73` |
| `_L6F` | 只调用 `AL6F`；`CPRT=0` 时跳过 `P0L6..P3L6` | `DSDT.dsl:28729-28770`；`e3b-pad/e3b.txt:42` |
| `AL6F` | 只处理 `PSWP/WLWK/WWKP/PSW2`；每个 `ISME→SHPO→Notify→CAGS` | `SSDT-5.dsl:2905-2946` |
| `CAGS` | 只写传入 pad 的 `GPI_GPE_STS`；不写 GEN | `DSDT.dsl:10791-10818` |
| `ISME` | 只读 `(STS & GEN)`；不写 | `DSDT.dsl:10820-10848` |
| `SHPO` 调用 | `GBTI/GBTK`、`GPDI`、`GPLI`、`GFPI/GFPS`；**无 E4** | `DSDT.dsl:56017-56018,63573,63727,64932-64933` |
| `GGPE(E4)` | `GGPE` 对 g14/d0 返回 0x6F，但**没有 AML 调用 `GGPE(0x000E0004)`** | `DSDT.dsl:10431-10464`；C2/H2 |
| `_PRW` | 固定 GPRW 值为 `0x69/0x6D/0x72`；另有 `GGPE(...)` 运行时值；GNVS 无 E4 | `DSDT.dsl:14048-14051` 等；`grep GPRW` 统计 |
| `GeneralPurposeIO` OpRegion | **0** | `grep -n 'GeneralPurposeIO' *.dsl` 0 |
| `_DSM` on `GPI0` | 无 | `GPI0` 块只有 `_HID/_CRS/_STA` |

**写者区分**：`SHPO` 写 `HOSTSW_OWN`（ownership）；`CAGS` 写 `GPI_GPE_STS`；
`ISME` 只读；**没有 AML 写 E4 的 `GPI_GPE_EN`**。这决定了“清 STS”不能停一个持续高的
level GPE；但这是修复设计问题，不是 Windows 驱动消费者问题。

**关于 `0x0144` 的假阳性**：`DSDT.dsl:9961/10027/10082/10161/10205/10271/10304` 的
`0x0144` 是 `GPCL` 包的 **GPE STS 寄存器偏移**（例如 GPP_B 组的 `0x0144`），不是 GPIO
pin list；`DSDT.dsl:90743` 的 `0x0144` 是功能键 key code。它们都不是 324 的 ACPI
`GpioInt/GpioIo` 描述符。H2 用正确的 `0x8C`/`ConnectionType` 解析 AML，静态 pin table
没有 324；这与 DSL 数据流一致。

**DSL 25 处 vs AML 17 个 descriptor**：DSL 里同一个 `ResourceTemplate` 可能在多个
`If` 分支/多个 TPD0/TPL1 变体里重复出现；H2 解析的是 AML 中实际的 0x8C descriptor。
两者不矛盾，且都没有 324。

---

## 2. 官方 G83/HR Windows 包清单（L1）

> 这些是 Dynabook 为 G83/HR 发布的 **Windows** 包；本机当前是 macOS 研究环境，未安装、
> 未执行它们。下面的“存在”是“公开包存在/兄弟机 Windows 装过”，不是“本机已加载”。

官方页面（Windows 10 Pro 64-bit，G83/HR `A6G9HR******`）列出的相关模块：

| 包 | 版本 | 文件 | 大小 | 与 E4 的关系 |
|---|---|---|---|---|
| Intel Serial IO Driver | `30.100.2031.2` | `TCH0813000A.exe` | 1.77 MB | GPIO/I2C/SPI/UART 控制器；GPIO 是 `INT34C5` 控制器，不是 pin consumer |
| dynabook System Driver | `6.00.0010.02` | `TCH0787800B.exe` | 12.4 MB | `TOS6208` VALZ、TVALZ/DVALZ、Hotkey、Bluetooth ACPI；无 GPIO |
| Synaptics WBF FP Reader | `6.0.8.1125` | `TCH0813700A.exe` | 2.28 MB | USB WBDI 指纹；无 GPIO |
| Intel Thunderbolt Software | `1.41.1030.0` | `TCH0831100A.exe` | 2.67 MB | PCIe/Thunderbolt；无 GPIO |
| Intel Wireless LAN Driver | `22.10.0.7` | `TCH0827300B.exe` | 48.7 MB | PCIe WLAN；无 GPIO |
| Intel Bluetooth Filter Driver | `22.10.0.2` | `TCH0827500B.exe` | 14.7 MB | USB BT；无 GPIO |
| Realtek Card Reader | `10.0.300.273` | `TCH0830000A.exe` | 3.96 MB | PCIe 读卡器；SD wake 是 `PSW2=GPP_F_4` |
| Intel LAN Driver | `12.19.0.10` | `TCH0801200A.exe` | 1.79 MB | PCIe LAN；无 GPIO |

**官方页面没有列出**：独立的触摸板驱动（Windows I2C HID inbox）、独立的 USB-C PD/UCSI
驱动（Windows `UcmUcsiAcpiClient` inbox）、独立的 Dynabook GPIO 驱动包（GPIO 控制器
驱动在 Intel Serial IO 中）。这很重要：不能假设存在一个“Dynabook GPIO 驱动”去认领 E4。

来源：`https://dynabook.com/assistpc/download/windows10/navigate/dynabook/g83hr/2004/64bit/g83hrread1064.htm`
（访问 2026-11-28）。Enterprise 页面同版本清单：
`https://dynabook.com/assistpc/download/windows10/navigate/dynabook/g83hr/2004/64bit/g83hrread102004ep64.htm`。

> 这些是 **Windows 10 2004** 的官方包；机器可能跑 Windows 11，Windows Update 会装更新版本
> （见 §3 的 G83/HS 扫描）。版本会变，INF 家族/ACPI ID 不变。

---

## 3. 驱动 / ID 表（L1/L2）

### 3.1 第三方 Windows 11 设备清单（G83/HS 兄弟机，UEFI `REV_8600520`，即 8.60）

来源：DriverIdentifier 的 G83/HS Windows 11 Pro 扫描
`https://www.driveridentifier.com/scan/dynabook-g83hs-driver/desktop/A946D46799A8487A8095C39E408878C3`
（访问 2026-11-28）。这是第三方用户扫描，不是 Dynabook 官方文档；用作“Windows 实际装了什么”
的旁证，**不能**用来证明 pin 使用。

| 设备/描述 | Hardware ID | 驱动/版本 | 与 E4 的关系 |
|---|---|---|---|
| Intel Serial IO GPIO Host Controller - INT34C5 | `ACPI\VEN_INT&DEV_34C5` | Intel `30.100.2129.8` | 控制器；不是 pin consumer |
| Intel Serial IO I2C Host Controller - A0E8 | `PCI\VEN_8086&DEV_A0E8` | Intel `30.100.2129.8` | I2C 控制器；TPD0 在其上 |
| I2C HID Device | `ACPI\VEN_TOSB&DEV_1000` | Microsoft `10.0.28000.1251` | TPD0；GpioInt=`GPDI`=B20 |
| HID-compliant touch pad / mouse | `HID\VEN_TOSB&DEV_1000&Col*` | Microsoft | HID 子设备；无 GPIO |
| Synaptics UWP WBDI | `USB\VID_06CB&PID_00D4` | Synaptics `6.0.23.1125` | USB 指纹；无 GPIO |
| UCM-UCSI ACPI Device | `ACPI\VEN_USB&DEV_C000` | Microsoft `10.0.28000.1` | EC-backed UCSI；无 GPIO |
| dynabook Hotkey Driver | `DVALZ\dsyshid` | Dynabook `9.8.7.0` | HID；无 GPIO |
| dynabook Service Control Driver | `DVALZ\dsrvctl` | Dynabook `1.6.2.0` | 服务控制；无 GPIO |
| Intel Thunderbolt Controller - 9A1B | `PCI\VEN_8086&DEV_9A1B` | Intel `1.41.1353.0` | PCIe；无 GPIO |
| Intel Wi-Fi 6 AX201 | `PCI\VEN_8086&DEV_A0F0` | Intel `24.10.0.4` | PCIe；无 GPIO |
| Intel Bluetooth | `USB\VID_8087&PID_0026` | Intel `24.10.0.4` | USB；无 GPIO |
| Intel Ethernet I219-V | `PCI\VEN_8086&DEV_15FC` | Intel `12.19.2.64` | PCIe；无 GPIO |
| Realtek PCIE CardReader | `PCI\VEN_10EC&DEV_522A` | Realtek `10.0.26200.21385` | PCIe；SD wake=F4 |
| Intel Management Engine Interface | `PCI\VEN_8086&DEV_A0E0` | Intel `2540.8.7.0` | MEI；`PAD_OWN=0` 说明 E4 不是 CSME |

**注意**：这个扫描没有出现 `ACPI\TOS6208` 行。可能是设备被隐藏（`_STA=0x0B` 的 bit2=0）、
G83/HS 没装旧 System Driver、或扫描器省略。**不能**把“扫描没列”当成“设备不存在/驱动不绑定”；
本机 DSDT 的 `TOS6208` 是 `0x0B`，Windows 仍会枚举。

### 3.2 驱动/INF/ACPI ID 总表

| 组件 | 官方版本/文件 | INF / service | Hardware / ACPI ID | 绑定对象/角色 | GPIO/IRQ 消费者？ | E4？ |
|---|---|---|---|---|---|---|
| Intel Serial IO GPIO (TGL) | `30.100.2031.2` / `TCH0813000A.exe`；兄弟机 `30.100.2129.8` | `iaLPSS2_GPIO2_TGL.inf` / `iaLPSS2_GPIO2_TGL`（driver `iaLPSS2_GPIO2_TGL.sys`） | `ACPI\VEN_INT&DEV_34C5`（`ACPI\INT34C5`），也支持 `INT34C6` | `\_SB.GPI0` GPIO 控制器；拥有 MMIO/IRQ14 | **控制器**；不按 pin 声明资源 | 否（寄存器窗口包含 E4，但不是 pin 使用） |
| Intel Serial IO I2C | 同上 | `iaLPSS2_I2C_TGL.inf` | `PCI\VEN_8086&DEV_A0E8/A0E9/A0EA/A0EB/...` | I2C 控制器；TPD0/TPL1 | 控制器；无 E4 | 否 |
| Intel Serial IO SPI/UART | 同上 | `iaLPSS2_SPI_TGL.inf` / `iaLPSS2_UART_TGL.inf` | PCI Serial IO IDs | SPI1（指纹 flash）/UART | 控制器；无 E4 | 否 |
| dynabook System Driver（旧 TVALZ） | `6.00.0010.02` / `TCH0787800B.exe` | `tvalz.inf` / `TVALZ`；新 `dvalz.inf` / `DVALZ` | `ACPI\TOS6208`（INF token `%TOS6208`、`%DNBK0001`、`%TOS1900`） | `\_SB.VALZ` ACPI function driver；ENAB/INFO/GHCI；package 也含 Hotkey/BT ACPI | **无** | 否 |
| dynabook Service Control | System Driver 组件 / Windows Update（兄弟机 `1.6.2.0`） | `dsrvctldrv.inf` | `DVALZ\DSRVCTL`、`TVALZ\TOSSRVCTL`、`DVALZ\DNBK0001SRVCTL` | 服务控制；无 GPIO | 无 | 否 |
| dynabook Hotkey | `9.8.7.0`（兄弟机） | `dhotkey.inf` / `thotkey.inf` | `DVALZ\DSYSHID`、`TVALZ\TOSSYSHID` | HID hotkey；EC 事件 | 无 | 否 |
| dynabook ACPI General Purpose Device | `1.0.3.0`（2025） | `dagpd.inf` | `%DNBK1005` | ACPI general purpose；本机 DSDT 无 `DNBK1005` | 无 | 否 |
| Synaptics WBF FP Reader | `6.0.8.1125` / `TCH0813700A.exe`；兄弟机 `6.0.23.1125` | WBDI（USB） | `USB\VID_06CB&PID_00D4`（兄弟机） | USB 指纹；Windows Hello | 无 | 否 |
| 触摸板（I2C HID） | Windows inbox | `hidi2c`/HID class | `ACPI\TOSB1000` / `PNP0C50` | TPD0；`GpioInt`=`GPDI`=**GPP_B_20** | 用 B20，不用 E4 | 否 |
| USB-C PD/UCSI | Windows inbox | `UcmUcsiAcpiClient.sys` | `ACPI\USBC000` / `PNP0CA0` | `\_SB.UBTC`；`_DEP` EC；memory resource | 无 GPIO | 否 |
| Intel Thunderbolt | `1.41.1030.0` | Thunderbolt stack | `PCI\VEN_8086&DEV_9A1B` 等 | PCIe/Thunderbolt | 无 | 否 |
| Intel WLAN/BT | `22.10.0.7` / `22.10.0.2` | `Netwtw`/`ibt` 等 | `PCI\VEN_8086&DEV_A0F0`、`USB\VID_8087&PID_0026` | PCIe/USB | BT kill=`GBTK`=B4；WLAN wake=`WLWK`=C23 | 否 |
| Realtek Card Reader | `10.0.300.273` | `RtsPer.inf` | `PCI\VEN_10EC&DEV_522A` | PCIe 读卡器 | SD wake=`PSW2`=F4 | 否 |
| Intel HID Event Filter | Windows inbox | `IntelHIDEventFilter` | `ACPI\INTC1051` | `\_SB.HIDD`；ACPI notify | 无 `_CRS` | 否 |
| Intel GPIO Buttons | Windows inbox | `GpioButtons` | `ACPI\INT33D3` / `INT33D4` | `CIND/DIND`；`_STA=0` | 无 `_CRS` | 否 |
| QIOMEM（legacy，负对照） | 2009–2016 Password Utility | `QIOMem.sys` | `ACPI\QCI0701` | 通用 IO/memory 访问；**本机无此 ACPI ID，G83/HR 不在影响列表** | 理论可 raw MMIO；无 G83/HR 证据 | 否（负对照） |

> 版本注意：`6.00.0010.02` 是 dynabook System Driver 的**包/安装器版本**；Treexy 记录的
> `tvalz.inf`/`dvalz.inf` 是 4.x 驱动版本。两者不能等同；本文只用它们证明“INF/ID 家族/
> 组件角色”，不把包版本当驱动版本。

来源：
- 官方 G83/HR 页面（§2 URL）。
- `https://support.dynabook.com/support/viewContentDetail?contentId=4006108`（TOSHIBA System Driver：TVALZ 包含 Bluetooth ACPI 与 Hot Key；访问 2026-11-28）。
- `https://aps2.support.emea.dynabook.com/kb0/TSB6203XR0000R01.htm`（TOSRFEC.SYS/DRFEC.SYS 属 Dynabook System Driver；访问 2026-11-28）。
- `https://treexy.com/products/driver-fusion/database/system/dynabook/acpi-compliant-value-added-logical-and-general-purpose-device`（TOS6208/DNBK0001、`tvalz.inf`/`dvalz.inf`；访问 2026-11-28）。
- `https://treexy.com/products/driver-fusion/database/system/dynabook/service-control`（`DVALZ\DSRVCTL`/`TVALZ\TOSSRVCTL`、`dsrvctldrv.inf`；访问 2026-11-28）。
- `https://treexy.com/products/driver-fusion/database/human-interface-devices/dynabook/hotkey`（`DVALZ\DSYSHID`；访问 2026-11-28）。
- `https://treexy.com/products/driver-fusion/database/system/dynabook/acpi-general-purpose-device`（`%DNBK1005`、`dagpd.inf`；访问 2026-11-28）。
- Intel 社区公开系统清单 XML：`https://community.intel.com/uploads/short-url/baaMg46solrW5k1xgkYa77TWXck.xml`
  （Lenovo TGL 机器，非 G83；用于 `iaLPSS2_GPIO2_TGL.inf`、`30.100.2031.2`、
  `ACPI\VEN_INT&DEV_34C5`、service/driver 的家族证据；本地只读副本 SHA256
  `c42dd520986b949661ec95cda5b0d4f7154492f273e691fd7052d74e20f46dcd`；访问 2026-11-28）。
- QIOMEM：`https://support.dynabook.com/support/viewContentDetail?contentId=4019186`、`https://www.loldrivers.io/drivers/6eca187c-8fb2-4eae-9c80-fd9ef9d8c91e`（访问 2026-11-28）。

---

## 4. Windows 里“消费一个 GPIO pin”到底需要什么

Microsoft 的 GPIO 模型（L1 文档）：

1. **peripheral 的 `_CRS` 必须包含 `GpioIo`/`GpioInt` descriptor**，写明 controller 和 pin。
   “Peripherals include GPIO connection descriptors in their `_CRS` for all GPIO I/O and
   interrupt pins connected.”（Microsoft Learn, *General-Purpose I/O (GPIO)*）
   INF 文件只负责匹配 hardware ID、安装 service/AddReg；它本身不提供 `_CRS` 的 GPIO pin
   资源。**“INF 里没有 324”不是证据；“ACPI `_CRS` 里没有 324”才是。**
2. Windows PnP 把这些资源分配给设备驱动；驱动在 `EvtDevicePrepareHardware` 里收到
   GPIO I/O 资源/中断资源，才能打开连接、读写 pin 或连 ISR。
   （Microsoft Learn, *GPIO-Based Hardware Resources*）
3. **GPIO-signaled ACPI event** 需要 controller 的 `_AEI` 列出 `GpioInt`，并且有
   `_Exx/_Lxx/_EVT` 方法；ACPI driver 处理该中断并执行方法。
   （Microsoft Learn, *General-Purpose I/O (GPIO)*；*GPIO Controller Requirements Checklist*）
4. **GeneralPurposeIO OpRegion** 是给 ASL 用的；driver 不应被分配与 OpRegion 相同的 pin。
   （同上）
5. **GPE** 是另一套机制：`Acpi.sys` 解释 AML，GPE 由 ACPI firmware 的 `_Lxx/_Exx`
   处理；`Acpi.sys` 是 OS 与 ACPI BIOS 的接口。ACPI 负责使能 wake signal 对应的 GPE
   寄存器；驱动只请求/转发 wait/wake IRP，不注册 GPE handler。没有公开文档记载“任意厂商
   驱动注册 GPE handler”的 WDM 接口；厂商的 ACPI function driver 通过
   `IRP_MJ_DEVICE_CONTROL` 评估 control method，而不是接管 GPE。
   （Microsoft Learn, *Acpi.sys (Windows ACPI Driver)*；*Understanding the Path of
   Wait/Wake IRPs Through a Device Tree*）

因此，**一个 Windows-only 驱动要“消费 E4”，必须满足以下之一**：

- ACPI 给它分配了 324 的 `GpioIo/GpioInt`（本机：没有）；
- 它在 `_AEI` 里注册了 324（本机：没有 `_AEI`）；
- 它是 GPIO 控制器驱动，并且直接按 pin 配置/使用 E4（本机：控制器驱动只拥有
  community MMIO；没有 client）；
- 它绕过 GPIO 子系统，直接 MMIO 写 `PADCFG0/HOSTSW_OWN/GPI_GPE_*`（理论可能；
  没有公开包/二进制证据）。

**“驱动存在”只满足“它可能碰到寄存器”，不满足“它使用了这个 pin”。**

---

## 5. 对 E4 的逐项排除（L2–L4）

| 候选 Windows 路径 | 它实际绑定的 ID/资源 | 为什么不是 E4 | 等级 |
|---|---|---|---|
| Intel Serial IO GPIO 控制器 | `ACPI\INT34C5`；`GPI0._CRS` IRQ14 + MMIO | 控制器驱动；没有 client 资源；E4 是 ACPI-owned SCI，不是 GPIO IRQ client | L2（控制器角色）/ L3（驱动内部是否读 E4 寄存器） |
| Intel Serial IO I2C | `PCI\VEN_8086&DEV_A0E8/...` | I2C 控制器；TPD0 的 GpioInt 是 B20 | L4 |
| dynabook System Driver（TOS6208/VALZ） | `ACPI\TOS6208`；`tvalz.inf`/`dvalz.inf` | ACPI function driver；ENAB/INFO/GHCI 走 EC/SMBus；`VALZ` 无 `_CRS`；DSDT 全文无 E4 的 `SHPO/SGOV/CAGS` 调用 | L2（ACPI 方法层）/ L3（二进制 IOCTL 未审计） |
| Bluetooth ACPI（TOSRFEC/DRFEC） | 属 System Driver；BT 设备 `TOS6205` `_STA=0` | BT 是 USB/EC；`GBTK=B4`、`GBTI=0`；无 E4 | L4 |
| Fingerprint（Synaptics WBF） | `USB\VID_06CB&PID_00D4` | USB WBDI；本机 `FPTT=0`；若走 FPNT，`GFPI=E3`、`GFPS=0` | L4（USB 路径）/ L4（FPNT 路径） |
| 触摸板（I2C HID） | `ACPI\TOSB1000`/`PNP0C50` | `GpioInt` = `GPDI` = **B20** | L4 |
| 触摸/笔（TPL1） | `ATML3432` 等；`GPLI` = **E17** | `TPLT=0` 本机不存在；IRQ 是 E17 | L4 |
| USB-C PD/UCSI | `ACPI\USBC000`/`PNP0CA0` | EC-backed；`_DEP` EC；无 GPIO | L4（ACPI 路径） |
| Thunderbolt | `PCI\VEN_8086&DEV_9A1B` | PCIe；无 GPIO | L4 |
| WLAN/BT | `PCI\VEN_8086&DEV_A0F0` / `USB\VID_8087&PID_0026` | PCIe/USB；WLAN wake=C23，BT kill=B4 | L4 |
| 读卡器 | `PCI\VEN_10EC&DEV_522A` | PCIe；SD wake=F4 | L4 |
| Intel HID event filter | `ACPI\INTC1051` | 无 `_CRS`；只处理 ACPI notify | L4 |
| Intel GPIO Buttons | `ACPI\INT33D3/INT33D4` | `_STA=0`；无 `_CRS` | L4 |
| QIOMEM（legacy） | `ACPI\QCI0701` | 本机无此 ID；G83/HR 不在 2009–2016 影响列表；官方 G83/HR 包不含 | L4（作为 G83/HR 候选） |

> **L4 的范围**：上表的 L4 是针对 **ACPI/USB/PCIe 描述的信号路径**。`CANDIDATE-TABLE` 的
> “指纹辅助网 / 触摸屏 IRQ / EC sideband / board strap”仍是 **L3**；不能因为 Windows
> 驱动不消费 ACPI 资源，就排除板级 sideband。Windows 驱动问题与物理网问题是两个维度：
> 前者回答“有没有软件消费者”，后者回答“这个 pad 连到哪个器件”。

### 5.1 “驱动存在” vs “pin 被用” 对照

| 驱动/包 | 存在性 | 它绑定什么 | E4 被用？ |
|---|---|---|---|
| Intel Serial IO GPIO | 官方 G83/HR 包 + G83/HS 扫描 | `ACPI\INT34C5` 控制器；MMIO/IRQ14 | **否**：控制器，不是 pin client |
| dynabook System Driver | 官方 G83/HR 包 | `ACPI\TOS6208` VALZ；EC/SMBus/ACPI methods | **否**：无 `_CRS`/GPIO |
| Synaptics WBF FP Reader | 官方包；兄弟机 USB WBDI | `USB\VID_06CB&PID_00D4` | **否**：USB；本机 FPNT 不存在 |
| 触摸板 I2C HID | Windows inbox；本机 TPD0 存在 | `ACPI\TOSB1000`；`GpioInt`=B20 | **否**：用 B20 |
| USB-C UCSI | Windows inbox；兄弟机存在 | `ACPI\USBC000`；EC-backed | **否**：无 GPIO |
| Thunderbolt / WLAN / BT / LAN / 读卡器 | 官方包/兄弟机 | PCIe/USB；B4/C23/F4 | **否**：无 E4 |
| Intel HID event filter / GPIO Buttons | Windows inbox/条件 | `INTC1051` / `INT33D3/4` | **否**：无 `_CRS` |

**结论**：这些驱动“存在”只说明 Windows 会绑定它们的设备；它们的资源/ID 都不指向 324。
把“驱动存在”当成“E4 被用”是 category error。上表的“否”是 **ACPI/INF 层**结论；
二进制 IOCTL/raw MMIO 的残余见 §6/§7。

### 5.2 支持“有消费者”的证据

没有找到。具体地说：

- 没有一个 `_CRS` 的 `GpioInt/GpioIo` pin list 出现 324；
- 没有 `_AEI`；
- 没有 `PINR` 的 `(14,4)`；
- 没有 GNVS 字段等于 `0x090E0004`/`0x000E0004`（E3b 快照）；
- 没有 `_L6F` 分支调用 `ISME/CAGS(0x000E0004)`；
- 没有 `SHPO/SGOV` 调用带 E4；
- 没有一个 ACPI 设备带 324 的 `_CRS`（因此没有 INF 可匹配这样的设备）；
- 没有一个公开的 G83/HR Windows 设备/资源转储显示 324。

### 5.3 支持“无消费者”的证据（反向）

- `GPI0` 的 `_CRS` 只有 IRQ14 + memory；没有 `GpioInt/GpioIo`。
- `_AEI` 0；`GeneralPurposeIO` OpRegion 0。
- `_L6F/AL6F` 只处理四个别的 pad；`CPRT=0`。
- `CAGS` 只清 STS；`ISME` 只读；没有 AML 写 E4 GEN。
- `SHPO` 调用覆盖 `GBTI/GBTK`、`GPDI`、`GPLI`、`GFPI/GFPS`，以及 `AL6F` 的
  `PSWP/WLWK/WWKP/PSW2`。`GBTI/GBTK/GPDI/GPLI/GFPI/GFPS` = 0/B4/B20/E17/E3/0；
  `WLWK/WWKP/PSW2` = C23/C9/F4；`PSWP` 未单独解码，但 GNVS whole scan 无 E4。
- `_PRW` 的固定值是 0x69/0x6D/0x72；`GGPE(PSWP/PSW2/WLWK/WWKP)` 是运行时值，未完全解码。
  GNVS whole-region 无 E4（E3b 快照 0 hit），但“别的 GPP_E pad 共享 0x6F”仍不能推出
  E4 被消费。
- Windows GPIO client 需要 ACPI 资源；本机没有 324 资源。
- `OSYS`/`_OSI` 分支只改变 TPD0/TPL1/FPNT 的 `_CRS` 资源类型（`GpioInt` vs
  `Interrupt`）；它们用的还是 `GPDI`/`GPLI`/`GFPI`，不是 E4。

---

## 6. 仍然可能的路径（L3，未证明）

1. **厂商内核驱动直接 MMIO。** 一个驱动可以映射 `0xFD6A0000` 并写
   `PADCFG0/HOSTSW_OWN/GPI_GPE_STS/EN`。公开的 G83/HR 包清单/驱动数据库中没有这样的
   通用 IO/memory 驱动；未解包的隐藏组件不能 100% 排除（见 §7.1）。
   `QIOMEM` 是 Toshiba 旧平台的通用 IO/memory 驱动（2009–2016，`ACPI\QCI0701`），
   本机没有该 ACPI ID，也不在 G83/HR 官方包。它只证明“Toshiba 历史上存在这种驱动”，
   不证明 G83/HR 有。
2. **TVALZ/DVALZ 的 IOCTL 面。** TVALZ/DVALZ 是 ACPI function driver；其 IOCTL 是否
   包含通用 ACPI method 评估或物理内存访问，**没有**公开文档/二进制审计。没有证据指向
   E4；这是一个残余未知。包内的用户态服务不是内核 GPE handler；它们没有 ACPI GPIO 资源。
3. **Windows 的 0x6F auto-enable。** 本机 `_L6F` 存在；Linux ACPICA 会自动使能并派发；
   Windows 是否同样使能 0x6F 未验证。若使能，Windows 也会进入同一个 orphan 循环；
   若不使能，storm 可能不出现。这是 OS ACPI 策略，不是驱动 consumer。
4. **`GPI_IE/GPI_IS` 未读。** E3b 只读 `GPI_GPE_STS/EN`；如果 E4 的 `GPI_IE` bit4=1，
   Intel GPIO 驱动的 GPIO 中断路径可能也“看到”这个 pin。但没有 `_AEI`/client；
   这不等于消费，也不处理 0x6F GPE。T1 应补读。
5. **Windows 加载的 ACPI overlay。** 如果 Windows 侧有额外的 SSDT/overlay 增加了 324 的
   `_AEI`/`_CRS`，结论会变。本机捕获的 OEM DSDT/SSDT 没有；没有证据 Windows 侧有。
6. **G83/HS 不是 G83/HR。** 兄弟机扫描只能证明“同平台 Windows 会装哪些驱动族”，
   不能证明本机 SKU 的资源/存在性完全相同；本机 `FPTT=0`、`TPLT=0`、无 WWAN 是 L1。
7. **`0x6F` 的共享性。** `_L6F` 可能同时服务 `PSWP/WLWK/WWKP/PSW2`；其中是否有
   GPP_E pad、`GGPE` 是否返回 0x6F，取决于运行时 GNVS；但 GNVS 无 E4（0 hit），
   所以“某个别的 pad 共享 0x6F”不能推出“E4 被消费”。
8. **控制器驱动的 `HOSTSW_OWN` 初始化策略。** 没有对 `iaLPSS2_GPIO2_TGL.sys` 做二进制
   审计；不能排除它在 `StartController` 时改写 ACPI-owned pad 的 `HOSTSW_OWN`。正常
   GpioClx 驱动只在 client request 时改 ownership；即使改写，也不等于有 client 消费 E4。
9. **SMM/EC 侧。** `GPIROUTSMI=0` 只说明 E4 没有路由到 SMI；SMM 仍可直接读写 GPIO MMIO，
   EC 可以通过板级信号驱动 E4。这条路径不需要 Windows 驱动，也不在 INF/ACPI 资源层；
   没有 SMM/EC trace，不能排除（L3）。

---

## 7. 阻断项

1. **官方包在 EULA 门后。** 日本 Dynabook 的 `TCH0787800B.exe`、`TCH0813000A.exe`、
   `TCH0813700A.exe` 下载链接经过 `makeula/eura_paf_jva.htm` 许可页；我没有接受 EULA、
   没有下载/执行安装器。因此**没有**对 G83/HR 精确版本的 INF/二进制做字节级审计。
2. **没有 G83/HR 的 Windows 资源转储。** 没有 `pnputil /enum-devices /resources`、
   `!acpikd`、GpioClx ETW、`powercfg /energy`、Windows 设备管理器导出。
   兄弟机 G83/HS 扫描只有 device ID/version，没有 `_CRS`/GPIO 资源。
3. **没有 Windows ACPI 表转储。** 本机 DSDT 是 OEM 8.60（与 Linux E3b 同 hash），
   但没有 Windows 侧 `acpidump`/`AcpiTableView` 来确认 Windows 实际加载的表集
   （尤其是否有额外 SSDT/overlay）。
4. **没有板级网络。** B3 已确认无公开 schematic/boardview；E4 的物理 net 仍是 L3。
   即使有 Windows 驱动，也不能从“驱动存在”命名它连接的器件。
5. **没有二进制审计。** 不能排除 TVALZ/DVALZ/Intel GPIO 驱动内部有硬编码 MMIO 或
   通用 IOCTL；只能证明 ACPI/INF 层没有 324 的声明消费者。
6. **没有 Windows storm 观测。** 不知道 Windows 是否使能 0x6F、是否 352/s、
   是否被某个驱动 mask；这是 OS 行为，不是驱动存在性。
7. **没有同 SKU 的 Windows 指纹/触摸配置。** 本机 `FPTT=0`/`TPLT=0`；不能拿带指纹/
   触摸的兄弟机 Windows 扫描来证明本机 E4。
8. **没有 SMM/EC trace。** `GPIROUTSMI=0` 不排除 SMM 直接 MMIO 或 EC 驱动板级信号；
   这不是 Windows 驱动，但属于厂商/firmware 接口，无法从 INF/ACPI 排除。

---

## 8. 判定与下一步

### 8.1 判定

> **“某个 Windows-only 驱动/厂商接口 claim/consume GPP_E_4 或处理 GPE 0x6F”这一命题，
> 在公开 G83/HR Windows 包、INF、ACPI ID 和本机 OEM ACPI 表层面：没有证据支持。**
>
> - **L2**：没有 ACPI/INF 声明的 324 消费者；Intel GPIO 是控制器；dynabook System Driver
>   是 ACPI function driver；指纹/触摸板/UCSI/Thunderbolt/读卡器/蓝牙/WLAN 的资源都不是 E4。
> - **L3**：某个未文档化内核驱动直接 MMIO 写 E4；TVALZ/DVALZ 的 IOCTL 通用访问；
>   Windows 的 0x6F auto-enable；SMM/EC 侧直接访问/驱动。
> - **L4**：把“驱动存在”当成“pin 被用”；把指纹/触摸板/UCSI/Thunderbolt/读卡器/蓝牙/WLAN
>   说成 E4 消费者；把 Dynabook System Driver 说成 0x6F handler。
>
> **不能把“没有找到驱动消费者”当成“Windows 安全”的证明。** `_L6F` 是 OEM AML，仍不处理
> E4；如果 Windows 使能 0x6F，orphan 条件相同。解释 storm 不需要假设一个 Windows-only
> 驱动；也没有证据支持它。

### 8.2 只读下一步（按价值排序）

1. **如果有一台 Windows G83/HR（或同 SKU）**：只读导出
   `pnputil /enum-devices /connected /resources`、`Get-PnpDevice`、
   `!acpikd` 的 GPE 列表、`powercfg /energy`；检查 `ACPI\INT34C5`、`TOS6208`、
   `DVALZ\*` 的资源里是否有 324。**不要**装驱动/改注册表。
2. **静态审计精确 INF**：在用户自行接受 EULA 的前提下，解包
   `TCH0787800B.exe`/`TCH0813000A.exe`，只读检查 `tvalz.inf`/`dvalz.inf`、
   `iaLPSS2_GPIO2_TGL.inf` 的 `[Manufacturer]`/`[DDInstall]`/`AddReg`/`ServiceBinary`；
   确认没有 GPIO pin 资源/通用 IO 端口。当前未做。
3. **Windows ACPI 表对比**：在 Windows 侧 `acpidump`，与本机 OEM DSDT
   `b97a49fa...` 对比；确认没有额外 SSDT/overlay 给 324 加 `_AEI`/`_CRS`。
4. **T1 补读 `GPI_IS/GPI_IE`**：确认 E4 是否同时使能 GPIO 中断；若 `GPI_IE` bit4=1，
   重新评估 Intel GPIO 驱动的 IRQ 路径（但仍不等于 GPE handler/消费者）。
5. **不要**从“官方包列表有 Intel Serial IO / dynabook System Driver”推出“它们用 E4”；
   必须找到 324 的 ACPI 资源或驱动二进制常量。

---

## 9. 引用（URL 访问日期均为 2026-11-28）

### 9.1 官方 Dynabook

| 来源 | 用途 |
|---|---|
| `https://dynabook.com/assistpc/download/windows10/navigate/dynabook/g83hr/2004/64bit/g83hrread1064.htm` | G83/HR Windows 10 Pro 64-bit 模块清单：Intel Serial IO `30.100.2031.2`、dynabook System Driver `6.00.0010.02`、Synaptics WBF `6.0.8.1125`、Thunderbolt 等 |
| `https://dynabook.com/assistpc/download/windows10/navigate/dynabook/g83hr/2004/64bit/g83hrread102004ep64.htm` | 同机型 Enterprise 清单（交叉核对） |
| `https://support.dynabook.com/support/viewContentDetail?contentId=4006108` | TOSHIBA System Driver：TVALZ 包含 Bluetooth ACPI 与 Hot Key |
| `https://aps2.support.emea.dynabook.com/kb0/TSB6203XR0000R01.htm` | TOSRFEC.SYS/DRFEC.SYS 属 Dynabook System Driver；Bluetooth ACPI |
| `https://support.dynabook.com/support/viewContentDetail?contentId=4019186` | QIOMEM 影响 2009–2016 旧平台；G83/HR 不在列表 |

### 9.2 驱动数据库 / 公开扫描（旁证，非官方）

| 来源 | 用途 |
|---|---|
| `https://www.driveridentifier.com/scan/dynabook-g83hs-driver/desktop/A946D46799A8487A8095C39E408878C3` | G83/HS Windows 11 实际设备/驱动清单；BIOS `8600520`；`INT34C5`、`TOSB1000`、Synaptics WBDI、UCSI、Dynabook Hotkey/Service Control |
| `https://treexy.com/products/driver-fusion/database/system/dynabook/acpi-compliant-value-added-logical-and-general-purpose-device` | `TOS6208`/`DNBK0001`、`tvalz.inf`/`dvalz.inf`、驱动版本 |
| `https://treexy.com/products/driver-fusion/database/system/dynabook/service-control` | `DVALZ\DSRVCTL`/`TVALZ\TOSSRVCTL`、`dsrvctldrv.inf` |
| `https://treexy.com/products/driver-fusion/database/human-interface-devices/dynabook/hotkey` | `DVALZ\DSYSHID`、`dhotkey.inf` |
| `https://treexy.com/products/driver-fusion/database/system/dynabook/acpi-general-purpose-device` | `%DNBK1005`、`dagpd.inf` |
| `https://www.catalog.update.microsoft.com/Search.aspx?q=TVALZ%5CTOSSRVCTL` | Microsoft Update Catalog 的 `Dynabook Inc. - System - 1.6.2.0` 条目（Service Control） |
| `https://community.intel.com/uploads/short-url/baaMg46solrW5k1xgkYa77TWXck.xml` | Windows 系统清单：`iaLPSS2_GPIO2_TGL.inf`、`30.100.2031.2`、`ACPI\VEN_INT&DEV_34C5`、service/driver |
| `https://www.loldrivers.io/drivers/6eca187c-8fb2-4eae-9c80-fd9ef9d8c91e` | QIOMEM 负对照：通用 IO/memory、`ACPI\QCI0701`、2009–2016 |

### 9.3 Microsoft 文档

| 来源 | 用途 |
|---|---|
| `https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/general-purpose-i-o--gpio-` | GPIO controller、`_CRS` connection descriptors、`_AEI`、GPIO-signaled ACPI events、GeneralPurposeIO OpRegion |
| `https://learn.microsoft.com/en-us/windows-hardware/drivers/bringup/gpio-controller-requirements-checklist` | `_AEI` + `_Exx/_Lxx/_EVT` 要求；GPIO controller `_CRS` 包含所有 bank 资源 |
| `https://learn.microsoft.com/en-us/windows-hardware/drivers/gpio/gpio-based-hardware-resources` | peripheral 驱动通过 `_CRS` 资源获得 GPIO I/O/中断；`EvtDevicePrepareHardware` |
| `https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/acpi-driver` | `Acpi.sys` 解释 AML、是 OS 与 ACPI BIOS 的接口；厂商 function driver 用 control method |
| `https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/understanding-the-path-of-wait-wake-irps-through-a-device-tree` | ACPI 负责使能 wake signal 对应的 GPE 寄存器；驱动只发 wait/wake IRP |

### 9.4 本地文件

| 文件 | 用途/行号 |
|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `GPI0` 22192-22293；`GPCL[14]` 10097-10106；`CAGS` 10791-10818；`ISME` 10820-10848；`_L6F` 28729-28770；`TPD0` 63537-63685；`TPL1` 63686-63860；`FPNT` 64893-64980；`BTH0` 56006-56087；`EC` 93286-93322；`VALZ` 74189-74204；`HIDD` 95691-95710；`CIND/DIND` 95661-95690 |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl` | `AL6F` 2905-2946 |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-10.dsl` | `USBC000` 97-142 |
| `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl` | SCI 9；GPE0 `0x1860/0x20`；GPE0 GAS 147-152 |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | 41-51：PNVA/GNVS；69-75：0 hit/PINR；77-84：六个 pad 值；86-88：TPD0/GPI0 active |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt` | 44-51：GNVS 7 字段；73/75：0 hit/PINR |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.json` | `padcfg`、`addresses`、`target` |
| `E3B-INVESTIGATION/13-E3B-COMPREHENSIVE-AUDIT.md` | 机制/GNVS/ACPI trace/A2-D2/F2 结论 |
| `E3B-INVESTIGATION/agents/H2-redteam.md` | 0x8C parse、`PAD_OWN`/`HOSTSW`、B1 no-go、ACPI/SMM/EC/driver 残余 |
| `E3B-INVESTIGATION/phase3/A3-board-identity.md` | 板号/`PCR10N` 更正 |
| `E3B-INVESTIGATION/phase3/C3-sibling-configs.md` | 兄弟机选件/Windows 触摸/指纹背景 |
| `E3B-INVESTIGATION/phase3/F3-intel-pinmap.md` | E4 pin 身份、0x6F 2-tier 语义 |
| `E3B-INVESTIGATION/phase3/CANDIDATE-TABLE.md` | 候选物理身份表 |

---

## 10. 一句话给主会话

**G83/HR 的公开 Windows 包覆盖 Intel Serial IO GPIO 控制器、dynabook System Driver
以及 ACPI/EC/HID/USB/PCIe 驱动；没有证据表明任何一个 claim/consume GPIO 324 或处理
GPE 0x6F。控制器拥有包含 E4 的 MMIO 窗口不等于使用 E4；`_AEI`/`_CRS`/`PINR`/GNVS/
`_L6F` 都没有 E4。Windows-only 驱动既不是已证实的 storm 解释，也不是已证实的修复；
残余的 L3 是未文档化内核驱动 raw MMIO、TVALZ/DVALZ IOCTL、SMM/EC 等理论路径，未被任何
公开包/INF/ACPI 证据支持。**
