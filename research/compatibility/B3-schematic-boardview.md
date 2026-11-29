# B3 — 原理图 / 点位图 / 维修文档检索（Phase 3 Agent B）

> **只读**。未购买任何文档，未注册/登录/绕过付费墙，未运行任何第三方可执行文件，未修改其他报告。
> 访问日期：**2026-11-28**（所有 URL 除非另注）。对象：**dynabook G83/HR，PCR10N，板 A010D/0001（A0），BIOS 8.60**。
> 目标：找 schematic / boardview / 维修文档，并判断是否有任何来源**点名 GPP_E_4** 的板级网络。

## 0. 结论（先看这里）

| # | 结论 | 等级 |
|---|---|---|
| 1 | 没有找到任何公开、可核实、与 PCR10N/A010D/FCRYSY2 对得上的 schematic 或 boardview | L1（检索结果）；“不存在”只能算 L3 |
| 2 | 没有任何公开文档点名 GPP_E_4 的板级网络 | L1（未命中）；“不存在”只能算 L3 |
| 3 | 唯一可核实的“名字”是 SoC 默认功能名 `SATA_DEVSLP_0`（TGL-LP，Linux pin 230）；它不是板级网络名 | L1 |
| 4 | 官方维修手册只有连接器级 Board Layout / Pin Assignments，没有 net name | L2（目录+抽样页） |
| 5 | 日本 G83 手册把系统基板标为“交换不可”，进一步降低板级图纸的公开可能 | L1（手册目录） |
| 6 | Badcaps 的 “specification for upgrade or repair” 页是自动生成空壳；VinaFix/BiosVip 的是 BIOS dump，不是图纸 | L1 |
| 7 | 因此 D2/H2 的“板级网络 L3 未知”结论得到独立支持；不能用默认 pin 名或相似板推断 | L2 |

**一句话：没有可靠的公开原理图/点位图；没有任何来源能命名 GPP_E_4 的板级网络。**

---

## 1. 判定标准与证据等级

### 1.1 什么才算“命中”

本报告把“命中”定义为同时满足：

1. 能对上本机身份：`PCR10N` / `A010D/0001` / `G83/HR`，或至少 `FCRYSY2` 且能证明是同一 PCB 修订；并且
2. 含 **net name、测试点、连接器 pin 级连通性**，或**明确写出 GPP_E_4 / GPIO 324**。

只写“boardview / schematic 即将上传”的目录页、只含 BIOS dump 的帖子、只到连接器级的服务手册，都不算命中。

### 1.2 证据等级

- **L1**：直接观测（本地文件字段/行号、源码行、页面原文、实际搜索结果）。
- **L2**：高置信（多源一致、官方但非本机、结构可复核）。
- **L3**：假设/未证明（给反证方法）。
- **L4**：已排除/不支持（给测试或反例）。

### 1.3 可靠度标签

- **A**：厂商官方文档/源码，型号或芯片级可核。
- **B**：独立来源，型号/板号明确匹配。
- **C**：索引、论坛摘要、目录页；正文未验证或不可访问。
- **D**：假命中/空壳/不适用。

### 1.4 边界

- 没有购买任何 schematic/boardview；没有登录任何付费论坛；没有下载 BIOS dump。
- 只下载了 Dynabook 官方公开的维修手册 PDF 和 parts list PDF（只读、公开）。
- 没有打开/运行下载文件中的任何可执行内容。
- 没有修改其他 agent 的报告。

---

## 2. 本机身份锚点（用于判断“型号/板号匹配”）

| 项 | 值 | 来源 | 等级 |
|---|---|---|---|
| System | Dynabook Inc. / **dynabook G83/HR** / SKU **A6G9HREAD521** / SN <SERIAL> / **PCR10N** | `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin`，SMBIOS Type 1 | L1 |
| Baseboard | Dynabook Inc. / **A010D/0001** / Version **A0** / SN <SERIAL> | 同上，Type 2 | L1 |
| BIOS | Dynabook Inc. / **Version 8.60** | 同上，Type 0 | L1 |
| Chassis | Dynabook Inc. / Version 1.0 / <SERIAL> | 同上，Type 3 | L1 |
| DSDT OEM | OEM ID `TOSHIB`，OEM Table ID **`A010D`**，OEM Rev `0x20230620` | `ACPI/DSDT.dsl:15-21` | L1 |
| 服务板代码 | `System Board (FCRYSY*)` | Dynabook Portege X30L-J 维修手册 Appendix B（960-943） | L1/L2 |
| 服务板组件 | `PCBA SYSTEM FCRYSY2/WITH CPU`，P000830320 / P000825310 | Westcoast 零件页 | B |
| 海外同型 | G83/HR = **Portege X30L-J** | ダイナショップ G83  lineup 注 | B |
| OEM 字符串 | `PCR10N-0X300R,PCR10N-0X300R111/TIH05019Z0B#B@00` | `DataV3.bin` OEM strings | L1 |

### 2.1 关键提醒：`A010D/0001` ≠ 已证明的 `FCRYSY2`

- `A010D/0001` 是 SMBIOS baseboard product / DSDT OEM Table ID；`FCRYSY2` 是 X30L-J/G83-HS 世代的**服务/PCBA 代码**。
- 两者**不是已证明的同一标识层**。没有本机主板丝印照片，或 Dynabook 按序列号的 parts lookup，不能把 `A010D/0001` 与 `FCRYSY2` 等同（**L3**）。
- 因此：即使未来拿到一份 `FCRYSY2` 图纸，也必须先证明它对应 `A010D/0001` 这一修订；否则仍只是**兄弟板**文档。
- `G83/HR`（2020-11）与 `G83/HS`（2021-03）同为 X30L-J 世代，可能共用板，但**未证明**；`G83/M`（初代，FAUZSY1）是不同板，不能混用。

---

## 3. 命中表

### 3.1 官方 / 服务文档

| ID | 来源（URL） | 类型 | 访问日 | 型号/板号匹配 | 可靠度 | 点名 GPP_E_4？ | 有 net name？ | 说明 |
|---|---|---|---|---|---|---|---|---|
| H1 | `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01.htm`；PDF `..._MM_X30L-J_Rev01.pdf`；`https://www.manualslib.com/manual/2183421/Dynabook-Portege-X30l-J-Series.html` | 官方维修手册 960-943，Rev 01（2021-07-07），158 页 | 2026-11-28 | **X30L-J**（海外同型；列 TGL-UP3 i7-1165G7），非 PCR10N | A | **否** | **否** | Appendix B 只有 “System Board (FCRYSY*) Front View” + “Table B-1 … Connectors”（J4050 LAN、CN4850 USB、IS2142 microSD、CN2610 LTE、CN3380 fan、CN2170 smartcard、CN3270 KB backlight、CN9510 clickpad、CN8021…）；Appendix C 是连接器 pin assignment（如 CN1410 SO-DIMM）。无元件级 net。 |
| H2 | `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/MM_G83_Jp_r01.pdf` | 日本 G83 系列维修手册，Rev 01（2026-06-25） | 2026-11-28 | G83 系列；未逐型号列出 PCR10N | A | **否** | **否** | 目录 1.18 “システム基板 (**交換不可**)”；内容为 FRU 更换，不是板级图纸。Rev 01 追加 PCR6*，覆盖面是系列级。 |
| H3 | `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01_PartsList_X30L-J.pdf` | 官方 parts list / BOM（标题 `BOM_X30L-J.xlsx`） | 2026-11-28 | X30L-J | A | **否** | **否** | 只验证到 PDF 标题；正文为 CID/图像，本机无可靠文本提取，未用于 net 结论。 |
| H4 | `https://www.westcoast.co.uk/Spares/Dynabook/P000830320PCBASYSTEMFCRYSY2WITHCPU.html`；`https://www.westcoast.co.uk/Brands/FULL_BRAND_LIST/Dynabook/P000825310PCBASYSTEMFCRYSY2WITHCPU.html` | 零件商页面 | 2026-11-28 | Dynabook/Toshiba，**FCRYSY2**；未列具体机型 | B | **否** | **否** | 证实 `FCRYSY2` 是可售 system board 组件（P000830320 / P000825310）；无图纸、无 net。 |
| H5 | `https://vinafix.com/threads/dynabook-g83-m-fauzsy1.48832/page-2`（该页 “Similar threads” 列出 “BIOS dynabook G83-HS **FCRYSY2**”，2025-10-27，4 回复） | 论坛索引/BIOS 帖 | 2026-11-28 | FCRYSY2（G83/HS），非 HR | C | **否** | **否** | 是 BIOS dump 帖，不是 schematic/boardview；下载需付费会员，未访问正文、未下载。 |
| H6 | `https://www.badcaps.net/forum/specifications/laptop-tablet-notebook-specifications/3427260-dynabook-portege-x30l-j-13w-notebook-specification-for-upgrade-or-repair` | 自动生成 “specification” 页 | 2026-11-28 | X30L-J-13W（PCR10E 变体，i7-1165G7） | **D** | **否** | **否** | 正文是模板句：“we are working through our specifications to add valuable data like the X30L-J-13W boardview and X30L-J-13W schematic”。**没有实际文件**，不是可用来源。 |
| H7 | `https://www.badcaps.net/forum/specifications/laptop-tablet-notebook-specifications/3407283-dynabook-portege-portege-x30l-g-10h-notebook-specification-for-upgrade-or-repair` | 同上 | 2026-11-28 | X30L-G-10H（上一代 Comet Lake） | **D** | **否** | **否** | 同一模板；且型号不是本机。 |

### 3.2 维修生态 / 索引 / 其他

| ID | 来源（URL） | 类型 | 访问日 | 型号/板号匹配 | 可靠度 | 点名 GPP_E_4？ | 有 net name？ | 说明 |
|---|---|---|---|---|---|---|---|---|
| H8 | `https://awesomeheader.com/`；`https://awesomeheader.com/sitemaps/en-1.xml`、`en-2.xml` | 公开文件索引（标称 47,667 files；6,701 boardviews） | 2026-11-28 | 无 | C | **否** | **否** | en-1+en-2 共 65,001 条 URL 中，`dynabook` / `PCR10N` / `FCRYSY` = **0**；`x30l` 仅误命中 `MX30LF…` flash；`g83` 仅误命中 `EM-G8316`。对本目录是强负证据，不是全球不存在证明。 |
| H9 | `https://enginerys.com/brands/toshiba/boardviews/`；`https://enginerys.com/brands/toshiba/schematics/` | 公开 boardview/schematic 目录 | 2026-11-28 | 无 | C | **否** | **否** | Toshiba 分类标称 187 个 boardview；公开列表可见的板号全是旧型号（6050A…、DA0…、LA-…）；schematics 侧只见 Portege M200、Qosmio F40 等旧机。无 X30L/G83/FCRYSY。 |
| H10 | `https://realschematic.com/shop/schematics/toshiba` | 付费图纸目录（249 项） | 2026-11-28 | 未确认 | C | **否** | **否** | 公开分类页抽查/搜索无 FCRYSY/X30L；该站是 request-based，未逐项枚举 249 项，**不能证明不存在**；未购买。 |
| H11 | `https://biosvip.com/forums/laptop-bios-support.14/page-2`；`https://biosvip.com/threads/dynabook-x30lj-pcr10n-0ll1r.6495/`；`https://biosvip.com/threads/dynabook-x30lj-pcr10n-55h06q.6494/` | 论坛 BIOS 帖（2026-04-23，0 回复） | 2026-11-28 | **PCR10N**（标题明确） | C | **否** | **否** | 证实 PCR10N 是实际机型代码；内容是 BIOS dump 请求，不是 schematic/boardview。 |
| H12 | `https://shop.dynalabo.com/apps/note/dynabook_pc/38504` | 日本零件商机型对照 | 2026-11-28 | G83/HR = Portege X30L-J；G83/HS/HU/HV 同；KV/KW/MY/LY = X30L-K | B | **否** | **否** | 用于分代/分支，不提供图纸。 |
| H13 | `https://laptopmedia.com/highlights/inside-dynabook-portege-x30l-j-disassembly-and-upgrade-options` | 拆机图文 | 2026-11-28 | X30L-J | C | **否** | **否** | 有主板照片/拆解步骤，无 net name；未用于推断网络。 |
| H14 | `https://post.smzdm.com/p/a5x7g48l` | 中文拆机教程 | 2026-11-28 | **G83/M（初代）**，非本机 | **D**（对本板） | **否** | **否** | 明确是初代 G83，板不同；只作“不要混用兄弟板”的反例。 |
| H15 | `https://fccid.io/search?q=dynabook%20G83`；`https://fccid.io/giteki/201-200914` | 法规认证库 | 2026-11-28 | 仅电池 G83C000JDA10/JEA10；`PCR10N` 查询 = 0 结果 | C | **否** | **否** | 没有主板 schematic/内部照片级 net；FCC 查询不到不等于该机没有其他 grantee/型号。 |
| H16 | `https://edc.intel.com/content/www/us/en/design/ipla/software-development-platforms/client/platforms/tiger-lake-mobile-y/intel-500-series-chipset-family-on-package-platform-controller-hub-datasheet-v/003/native-function-and-term-bit-setting` | Intel 500 系列 PCH 数据手册 “Native Function and TERM Bit Setting” | 2026-11-28 | TGL-LP 芯片级，非板级 | A（芯片） | **否**（未取得表格正文） | **否** | 页面是目录壳；D2 已引用该节。本报告只把它当 **L2 线索**：Intel 文档定义 NF/TERM，不定义 OEM 板级网络。 |
| H17 | `https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c` | Linux 内核源码 | 2026-11-28 | TGL-LP | A | **部分**：见 §4.1 | **否**（芯片默认名，不是板级 net） | 第 230 pin = `SATA_DEVSLP_0`；`INTEL_GPP(3, 226, 250, 320)` 证明 226+4=E4。 |
| H18 | `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_defs.h` | coreboot 源码 | 2026-11-28 | TGL | A | **否** | **否** | `#define GPP_E4_IRQ 0x30`（第 262 行）；只是 IRQ 号，不是 net。 |
| H19 | `https://repair.dynalabo.com/dynabook_pc/30278` | 日本维修博客 | 2026-11-28 | G83/HS 等，非本机 | C | **否** | **否** | 主板更换/绝缘片事故，机械级，无板级 net。 |

---

## 4. Net-name 证据

### 4.1 芯片侧默认名（L1，唯一可核实的“名字”）

Linux `pinctrl-tigerlake.c` TGL-LP 表，第 275–282 行：

```c
/* GPP_E */
PINCTRL_PIN(226, "SATAXPCIE_0"),
PINCTRL_PIN(227, "SPI1_IO_2"),
PINCTRL_PIN(228, "SPI1_IO_3"),
PINCTRL_PIN(229, "CPU_GP_0"),
PINCTRL_PIN(230, "SATA_DEVSLP_0"),
PINCTRL_PIN(231, "SATA_DEVSLP_1"),
PINCTRL_PIN(232, "GPPC_E_6"),
```

同文件第 378 行：`INTEL_GPP(3, 226, 250, 320)` — GPP_E 的 pin 范围 226–250，GPIO base 320。因此：

- **GPP_E_4 = pin 230 = GPIO 324**；
- **SoC NF1 默认名 = `SATA_DEVSLP_0`**。

注意：同一文件第 649 行还有 TGL-H 表，pin 230 = `SML2ALERTB`。本机是 TGL-UP3/LP（i7-1165G7），应使用 LP 表；不要把 TGL-H 的名字混进来。

**这是芯片侧默认功能名，不是板级网络名。** 同一个 pad 在不同板上可以被完全改作他用（D2 已用 Starbook TGL 的 `PAD_NC(GPP_E4)` 与 Starbook RPL 的 USB4 retimer power 作例），所以不能把 `SATA_DEVSLP_0` 当成 G83/HR 的网络名。

### 4.2 本机 ACPI/SMBIOS 中没有 net name（L1 负证据）

在 `Captures/SysReport-20261127-0451/ACPI/` 全目录：

| 搜索 | 结果 |
|---|---|
| `grep -ril "devslp"` | **0** |
| `grep -ril "GPP_E"` | **0** |
| `strings DSDT.aml \| grep -i "PCR10\|A010D\|FCRYSY\|G83"` | 仅 `TOSHIBA010D`（OEM ID + Table ID） |
| DSDT 中 `SATA` | 6 处，均为 UUID/BIOS setup 字符串（`e4db149b-… SATA Controller`、`eSATA`、`SATAInterfaceSetting`、`SATAControllerMode`、`DeviceESATA`、`BootESATA`），**不是 SATA 设备或 net** |
| `PCIInfo.txt` mass storage | 只有 NVMe（144D:A809），无 SATA 控制器 |

这只能证明“捕获的 ACPI/PCI 数据里没有板级 net 名”，**不能证明板上没有网络**——ACPI 不是 netlist。这个负证据与 D2/H2 的“板级网络未知”一致。

### 4.3 板级网络：没有命中

没有任何 H1–H19 给出：

- GPP_E_4 连到哪个连接器/器件；
- 该网络的板级 label；
- 该网络的测试点/探针位置；
- 该网络与指纹、SATA、触摸屏、strap 中任何一个的连通性。

因此本报告不能给 GPP_E_4 命名，也不能给候选排序增加新证据。

---

## 5. 为什么公开资料没有 net name

1. **服务模型是 FRU 级**：官方手册把 system board 当整块更换件；Appendix B 只画连接器位置，Appendix C 只给连接器 pinout。没有元件级 schematic 章节。
2. **日本 G83 手册明确写“システム基板 (交換不可)”**：连整板更换都不支持，更不会有板级图纸。
3. **Toshiba/Dynabook 的板级文件在公开维修生态中很少**：awesomeheader、enginerys 的 Toshiba 分类以旧机为主；X30L/G83 世代基本没有。
4. **付费站的目录页不等于有文件**：Badcaps 的 “specification” 页是自动生成模板；VinaFix 的 “BIOS … FCRYSY2” 是 BIOS dump。
5. **BIOS dump ≠ schematic**：即使拿到 FCRYSY2 的 BIOS，也只能看 GPIO 配置表（Agent E 的路线），不能得到板级 net name。

---

## 6. 假命中与负面证据（避免后人重复踩坑）

| 现象 | 为什么不是命中 |
|---|---|
| Badcaps “Dynabook Portege X30L-J-13W Notebook Specification for Upgrade or Repair” | 模板句“we are working through … to add … boardview and schematic”；页面没有附件、没有 net。 |
| Badcaps “X30L-G-10H …” | 同上，且是上一代平台。 |
| VinaFix “BIOS dynabook G83-HS FCRYSY2” | 标题就写 BIOS；下载是付费会员；没有 boardview/schematic 证据。 |
| BiosVip “Dynabook x30lj pcr10n 0ll1r / 55h06q” | BIOS dump 请求；只证明 PCR10N 型号存在。 |
| awesomeheader / enginerys 搜不到 | 是**目录覆盖负证据**，不是全球不存在证明。 |
| 任何 “Toshiba dynabook schematic” 泛搜结果 | 多为旧机（R63、L300、Satellite 系列）或别的品牌；不能迁移到 FCRYSY。 |
| G83/M（FAUZSY1）或 G83/HS 的 BIOS/拆机 | 不同代/不同板；G83/M 明确是初代，G83/HS 与 HR 是否同板未证明。 |

---

## 7. 仍可走的路线（不绕过、不买、不登录）

1. **Dynabook 授权服务/NDA 渠道**：只有厂商/授权维修体系可能持有 FCRYSY2 的板级资料；公开网络基本没有。需要用户自行联系，不属于本报告范围。
2. **本机主板正反面高清照片**（需用户另行授权拆底盖）：可读丝印 `FCRYSY2`/`A010D`、连接器位号、未装件位置；仍**不会**给出 net name，但能证明板号映射。
3. **万用表/飞线连通性**（需拆机、需单独授权）：从 SoC 的 GPP_E_4 ball/测试点到候选连接器逐点测；这是唯一能**物理命名**网络的方法。不是只读软件操作。
4. **跨 SKU 功能对比**（D2 的方案）：带指纹/不带指纹、SATA/纯 NVMe 机型读 `GFPS`/E4；只能缩小候选，不能给 net 名。
5. **付费图纸**：只有在用户明确决定购买、且卖方能先证明是 `FCRYSY2` 对应修订时才值得；本报告未购买，无法确认其内容。

---

## 8. 对 B1/E16 的影响

- 因为没有任何文档能命名 E4，**“E4 是否是某个设备的 wake”仍然是 L3**；原理图缺失本身不是“无设备”的证据。
- 即使拿到 boardview，也要区分“连通性”与“功能”：boardview 能告诉你 E4 连到哪个器件/连接器，但不一定告诉你该信号是否 wake。
- `SATA_DEVSLP_0` 只能说明 SoC 的 NF1 默认分配；`PADCFG0.PMODE=0` + 无 SATA 控制器已经排除 **native SATA 功能**（L4），但这与“板级网络叫什么”是两件事。
- 因此 B1 的 wake-loss 阻断项不能靠公开文档关闭；只能靠物理测量、跨 SKU 对比，或用户明确接受风险。

---

## 9. 阻塞项

1. **没有公开 schematic/boardview**：官方只有连接器级；公开索引无 FCRYSY/X30L/G83 条目。
2. **修订映射未证明**：`A010D/0001` ↔ `FCRYSY2` 没有丝印照片/parts lookup 证据；任何未来图纸都要先过这一关。
3. **付费/登录墙**：VinaFix、realschematic 等要么付费、要么 request-based；未绕过，无法确认内容。
4. **官方文档不含 net name**：即使拿到完整 960-943，也只有连接器 pinout。
5. **检索覆盖有限**：私有网盘、邀请制论坛、未索引的 Telegram/微信群不在覆盖内；“没找到”不等于“不存在”。
6. **ACPI/SMBIOS 不是 netlist**：本机捕获数据里没有 net 名是正常的，不能反推板级连接。

---

## 10. 引用

### 10.1 本地（L1）

| 文件/位置 | 用途 |
|---|---|
| `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin`，Type 0/1/2/3 | G83/HR、PCR10N、A010D/0001、A0、BIOS 8.60 |
| `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin` OEM strings | `PCR10N-0X300R,…` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:15-21` | OEM ID `TOSHIB`、Table ID `A010D`、Rev `0x20230620` |
| `.../ACPI/` 全目录 grep | `devslp`=0、`GPP_E`=0；AML 仅 `TOSHIBA010D` |
| `.../ACPI/DSDT.dsl:20350,90127,90142,90682,91749,91893` | `SATA` 仅为 UUID/setup 字符串 |
| `.../PCI/PCIInfo.txt` | 只有 NVMe（144D:A809），无 SATA 控制器 |

### 10.2 公开来源（访问日 2026-11-28）

| 来源 | 用途 |
|---|---|
| `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01.htm` | X30L-J 维修手册 KB 页；Appendix 列表 |
| `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01_MM_X30L-J_Rev01.pdf` | 960-943 Rev 01；TGL-UP3 i7-1165G7；Appendix B/C |
| `https://www.manualslib.com/manual/2183421/Dynabook-Portege-X30l-J-Series.html` | 页 127–129：Board Layout = connectors；Pin Assignments = connector pinout |
| `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/MM_G83_Jp_r01.pdf` | 日本 G83 手册；1.18 システム基板（交換不可） |
| `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01_PartsList_X30L-J.pdf` | BOM（标题 `BOM_X30L-J.xlsx`） |
| `https://www.westcoast.co.uk/Spares/Dynabook/P000830320PCBASYSTEMFCRYSY2WITHCPU.html` | `PCBA SYSTEM FCRYSY2/WITH CPU`，P000830320 |
| `https://www.westcoast.co.uk/Brands/FULL_BRAND_LIST/Dynabook/P000825310PCBASYSTEMFCRYSY2WITHCPU.html` | 同上，P000825310 |
| `https://vinafix.com/threads/dynabook-g83-m-fauzsy1.48832/page-2` | “Similar threads” 列出 “BIOS dynabook G83-HS FCRYSY2” |
| `https://www.badcaps.net/forum/specifications/laptop-tablet-notebook-specifications/3427260-dynabook-portege-x30l-j-13w-notebook-specification-for-upgrade-or-repair` | 自动生成空壳页（反例） |
| `https://www.badcaps.net/forum/specifications/laptop-tablet-notebook-specifications/3407283-dynabook-portege-portege-x30l-g-10h-notebook-specification-for-upgrade-or-repair` | 同上（反例） |
| `https://awesomeheader.com/`；`.../sitemaps/en-1.xml`、`en-2.xml` | 47,667 文件索引；65,001 URL；0 相关 |
| `https://enginerys.com/brands/toshiba/boardviews/`；`.../schematics/` | Toshiba 187 boardviews / 38 schematics；无 X30L/G83/FCRYSY |
| `https://realschematic.com/shop/schematics/toshiba` | 249 项付费目录；未购买 |
| `https://biosvip.com/forums/laptop-bios-support.14/page-2` | PCR10N BIOS 帖索引 |
| `https://biosvip.com/threads/dynabook-x30lj-pcr10n-0ll1r.6495/` | PCR10N BIOS 帖 |
| `https://biosvip.com/threads/dynabook-x30lj-pcr10n-55h06q.6494/` | PCR10N BIOS 帖 |
| `https://shop.dynalabo.com/apps/note/dynabook_pc/38504` | G83/HR = Portege X30L-J；分代 |
| `https://laptopmedia.com/highlights/inside-dynabook-portege-x30l-j-disassembly-and-upgrade-options` | X30L-J 拆机照片 |
| `https://post.smzdm.com/p/a5x7g48l` | 初代 G83/M 拆机（反例） |
| `https://fccid.io/search?q=dynabook%20G83`；`https://fccid.io/giteki/201-200914` | 仅电池 Giteki；PCR10N 无结果 |
| `https://edc.intel.com/.../003/native-function-and-term-bit-setting` | Intel NF/TERM 节（目录壳；L2 线索） |
| `https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c` | pin 230 `SATA_DEVSLP_0`（L1） |
| `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_defs.h` | `GPP_E4_IRQ 0x30`（L1） |

### 10.3 搜索面（实际执行）

| 语言 | 代表查询 | 结果 |
|---|---|---|
| EN | `"PCR10N" schematic OR boardview`；`"G83/HR" dynabook schematic motherboard boardview`；`"Portege X30L-J" schematic boardview`；`Toshiba "A010D" boardview`；`"FCRYSY" boardview`；`"FCRYSY2"`；`"X30L-J" boardview`；`"GPP_E4" "SATA_DEVSLP_0" schematic net` | 无命中 |
| EN | `site:badcaps.net OR site:vinafix.com OR site:dr-bios.com dynabook X30L OR "G83/HR"`；`site:realschematic.com OR site:alisaler.com dynabook …` | 仅 BIOS/空壳/目录 |
| JP | `"FCRYSY" OR "FCRYSY1" dynabook 基板 回路図`；`"G83/HR" マザーボード 修理`；`"X30L-J" 電源 入らない 修理`；`"G83/HU" OR "G83/HV" OR "GCX83" boardview OR schematic OR 回路図` | 仅维修博客/型号页/官方手册 |
| ZH | `"FCRYSY2" OR "FCRYSY" 图纸 OR 点位图 OR 主板`；`dynabook G83 主板 点位图 图纸 维修`；`"X30L-J" 点位图 OR 图纸`；`东芝 dynabook G83 主板 图纸 电路图`；`"GCX83" 主板 OR 图纸 OR 点位图` | 仅通用图纸站/台式机图纸，无 FCRYSY |
| RU | `"FCRYSY" схема OR boardview dynabook`；`dynabook G83 схема boardview ремонт` | 无命中 |

---

*End of B3. Read-only; no purchase, no login bypass, no hardware/EFI/BIOS change.*
