# A3 — 主板身份与制造编号（Dynabook G83/HR，PCR10N）

> 只读调查。未写硬件寄存器、未重启、未进入 Linux、未改 EFI/ACPI/BIOS/EC。
> 未购买文档、未绕过访问控制、未下载付费 BIOS dump、未运行未知可执行文件。
> 只读取本地文件与公开网页；只写本报告。
>
> 证据级别：**L1** 直接观察（本地字节/行号/URL 原文）；**L2** 高置信（≥2 个独立来源）；
> **L3** 假设（写明证伪方法）；**L4** 已排除（写明测试/证据）。
> 所有网页访问日期：**2026-11-28**。本地文件读取日期：**2026-11-28**。
>
> 注：本文的 L1/L2/L3 是证据级别，不是 CPU 缓存层级；SMBIOS Type 7 的 L1/L2/L3 cache
> 与主板身份无关。

---

## 0. 结论（先看这里）

| # | 结论 | 级别 |
|---:|---|---|
| 1 | 本机销售型号/型番是 **`A6G9HREAD521`**，位于 SMBIOS Type 1 的 **Version** 字段（offset `0x47`，string 3）。 | L1 |
| 2 | SMBIOS Type 1 的 **SKU** 字段（offset `0x5A`，string 5）是 **`PCR10N`**。 | L1 |
| 3 | **Phase-3 brief 的“board string `PCR10N`; SKU `A6G9HREAD521`”把两个 SMBIOS 字段名对调了**：`A6G9HREAD521` 是 Version/型番，`PCR10N` 是 SKU/法规 Part No。 | L1 |
| 4 | `PCR10N` 是 **VCCI/平台 Part No（PCR1\*\* 家族）**，不是 PCB 板号，也不是主板 FRU 料号。 | L2 |
| 5 | Baseboard product **`A010D/0001`** 是 DMI/ACPI 的**共享基板族字符串**，在 G83/HR、G83/HS、G83/HU、G83/HV、Portégé X30L-J 上都出现；不是唯一主板料号。 | L2 |
| 6 | 11 代“二代目” G83/X30L-J 的 PCB 家族是 **`FCRYSY*`**（公开服务手册/parts list）。HR 的具体 PCB revision **未公开确认**；不能把 `FCRYSY2` 写成 HR 的既成事实。 | L1 家族 / L3 具体 |
| 7 | 日本 GCODE 列表给出 3 个 `MOTHER BOARD ASSY` 候选（`A5A0048128K0`、`A5A0048126L0`、`A5A0048126M0`）；EMEA X30L-J 列表给出多个 `P000...` FRU。**HR 与这些料号的精确对应关系未公开**。 | L1 列表 / L3 映射 |
| 8 | OEM 是 **Dynabook Inc.**；设计/制造基地是 **Dynabook Technology (Hangzhou) Inc.（DBH，玳能科技杭州，原东芝信息机器杭州）**，不是外部 ODM。 | L2 |
| 9 | G83/HR、HS、HU、HV、GCX83 共享二代模具、BIOS 8.90 包、同平台/同板族；**但这不证明 PCB 相同**（HR/GCX83 的 `FCRYSY*` 未逐板确认）。CPU/vPro、LTE、指纹/人脸、触摸、区域配置和板 revision 都可能不同。 | L2 / L3 |

**一句话：** `PCR10N` 是平台/法规型号，`A010D/0001` 是共享基板字符串，`FCRYSY*` 才是 PCB 家族；这台机器的精确 PCB revision 与日本 FRU 料号仍未公开。

---

## 1. 本机 SMBIOS 逐字段解码

### 1.1 数据文件与完整性

| 项 | 值 | 来源 |
|---|---|---|
| 表文件 | `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin` | 本地 |
| 大小 | 3,956 B = `0x0F74` | 本地 |
| V1/V3 关系 | `DataV1.bin` 与 `DataV3.bin` **逐字节相同**（`cmp` 无输出） | 本地 |
| Entry point | `EntryV3.bin`：`_SM3_`，SMBIOS **3.3**，docrev 0，table max `0x0F74`，table address `0x5A3A4000` | `SMBIOS/EntryV3.bin` offset `0x00`–`0x17` |
| 结构枚举 | 脚本遍历全部结构；本文只解码 Type 0/1/2/3/11/12 | 本报告脚本解析 |

> `EntryV1.bin` 也是 `_SM_` + `_DMI_`，指向同一 `0x5A3A4000`、长度 `0x0F74`。V1/V3 表内容相同，不是两次独立采样。

### 1.2 Type 0 — BIOS Information（offset `0x0000`，len `0x1A`）

| 字段 | 值 | 证据 |
|---|---|---|
| Vendor | `Dynabook Inc.` | string 1 @ `0x001A` |
| BIOS Version | `Version 8.60` | string 2 @ `0x0028`；field `0x05` = index 2 |
| BIOS Release Date | `07/19/2023` | string 3 @ `0x0035`；field `0x08` = index 3 |
| System BIOS Major/Minor | `0x08` / `0x3C` → **8.60** | raw bytes @ `0x14`/`0x15` |
| EC Firmware Major/Minor | `0x05` / `0x14` → **5.20** | raw bytes @ `0x16`/`0x17` |
| Extended ROM Size | `0x0010` → 16 MB | raw @ `0x18`–`0x19` |

> 注意：官方 BIOS 8.60 更新包的发布日期是 **2023-08-24**，本机 BIOS 构建日期是 **2023-07-19**；两者不矛盾，前者是发布日，后者是镜像构建日。
> SMBIOS 报 16 MB ROM；公开的 G83/HS dump 元数据有 32 MB SPI 的说法。**ROM 大小不能当板号用**。

### 1.3 Type 1 — System Information（offset `0x0041`，len `0x1B`）

| 字段 | SMBIOS 字段 offset | 值 | 字符串位置 | 含义 |
|---|---:|---|---:|---|
| Manufacturer | `0x45` = 1 | `Dynabook Inc.` | `0x005C` | 品牌/制造者 |
| Product Name | `0x46` = 2 | **`dynabook G83/HR`** | `0x006A` | 销售系列名 |
| Version | `0x47` = 3 | **`A6G9HREAD521`** | `0x007A` | 本机销售配置型番（不是“版本号”） |
| Serial Number | `0x48` = 4 | **`<SERIAL>`** | `0x0087` | 系统序列号 |
| UUID | `0x08`–`0x17` | raw `<UUID_BYTES>` | — | canonical `<UUID>`（SMBIOS little-endian 解释；node 字节 `<UUID_NODE>`，来源未验证） |
| Wake-up Type | `0x59` = 1 | `0x01` | — | Other |
| **SKU Number** | `0x5A` = 5 | **`PCR10N`** | `0x0091` | VCCI/平台 Part No |
| Family | `0x5B` = 6 | `dynabook` | `0x0098` | 家族名 |

### 1.4 Type 2 — Baseboard Information（offset `0x00A2`，len `0x0F`）

| 字段 | SMBIOS 字段 offset | 值 | 字符串位置 | 含义 |
|---|---:|---|---:|---|
| Manufacturer | `0xA6` = 1 | `Dynabook Inc.` | `0x00B1` | 基板制造者 |
| Product | `0xA7` = 2 | **`A010D/0001`** | `0x00BF` | DMI 基板产品字符串 |
| Version | `0xA8` = 3 | **`Version A0`** | `0x00CA` | DMI 基板版本，**不等于** PCB silkscreen revision |
| Serial Number | `0xA9` = 4 | **`<SERIAL>`** | `0x00D5` | 基板序列号 |
| Asset Tag | `0xAA` = 5 | `0000000000` | `0x00E6` | 空资产标签 |
| Feature Flags | `0xAB` | `0x01` | — | Hosting board |
| Location in Chassis | `0xAC` = 6 | `Center` | `0x00F1` | 机箱内位置 |
| Chassis Handle | `0xAD`–`0xAE` | `0x0003` | — | 指向 Type 3 |
| **Board Type** | `0xAF` | **`0x0A`** | — | **Motherboard** |
| Contained Object Handles | `0xB0` | `0x00` | — | 无子板 |

> 这里使用的是 SMBIOS 3.x 的 Type 2 布局（`0x0A` location、`0x0B` chassis handle、`0x0D` board type）。
> 若按旧版 2.x 布局读，会把 `0x06` 误读成 board type；本报告已按 3.x 校正。
> 因此“Baseboard = Motherboard”是 L1，不是“System/Management Module”。

### 1.5 Type 3 — Chassis（offset `0x00F9`，len `0x16`）

| 字段 | 值 | 证据 |
|---|---|---|
| Manufacturer | `Dynabook Inc.` | string 1 @ `0x010F` |
| Chassis Type | `0x0A` → Notebook | raw @ `0xFE` |
| Version | `Version 1.0` | string 2 @ `0x011D` |
| Serial Number | `<SERIAL>` | string 3 @ `0x0129`；与 Type 1 系统序列号相同 |
| Asset Tag | `0000000000` | string 4 @ `0x0133` |

### 1.6 Type 11 / Type 12 — OEM / 配置字符串

| Type | offset | 值 | 证据 |
|---|---:|---|---|
| 11 OEM Strings | `0x019D` | **`PCR10N-0X300R,PCR10N-0X300R111/TIH05019Z0B#B@00`** | string 1 @ `0x01A2` |
| 12 System Configuration Options | `0x01D3` | `GSW:2000000000` | string 1 @ `0x01D8` |

> Type 11 的第一段 `PCR10N-0X300R` 与 Type 1 SKU `PCR10N` 一致，说明它是平台/配置族字符串，不是主板序列号。
> `TIH05019Z0B` 等后缀的语义未公开；不要把它当主板料号。

### 1.7 字段名纠正（重要）

Phase-3 brief 第 16 行写的是：

> `board string PCR10N; SKU A6G9HREAD521`

按本机 SMBIOS 实际字段：

| Brief 的说法 | 实际 SMBIOS | 应该怎么读 |
|---|---|---|
| “board string `PCR10N`” | Type 1 **SKU Number** = `PCR10N` | `PCR10N` 是 VCCI/平台 Part No；不是 PCB 板号 |
| “SKU `A6G9HREAD521`” | Type 1 **Version** = `A6G9HREAD521` | `A6G9HREAD521` 是销售配置型番；不是 SMBIOS SKU 字段 |

**结论：** 如果报告里要写“SKU”，请明确是“销售 SKU/型番”（`A6G9HREAD521`）还是“SMBIOS SKU 字段”（`PCR10N`）。两者不能混用。L1。

---

## 2. 身份层级：型号 / 型番 / SKU / 序列号

| 概念 | 本机值 | 权威来源 | 说明 | 级别 |
|---|---|---|---|---|
| 销售系列 | **`dynabook G83/HR`** | SMBIOS Type 1 Product；官方 G83/HR 页面 | 2020-11-10 发布的 11 代机型 | L1 |
| 销售配置型番（型番） | **`A6G9HREAD521`** | SMBIOS Type 1 Version；官方型号模式 `A6G9HR******` | 本机具体配置；公开 2020  lineup 未列 `EAD521`，可能是后期/定制配置 | L1 本机 / L2 模式 |
| VCCI/平台 Part No | **`PCR10N`** | SMBIOS Type 1 SKU；二手 listing “製品型番 PCR10N” | `PCR1**` 家族；不是 PCB 号 | L2 |
| 系统序列号 | **`<SERIAL>`** | SMBIOS Type 1 Serial + Type 3 Serial | 整机序列号；不是主板序列号 | L1 |
| 基板产品 | **`A010D/0001`** | SMBIOS Type 2 Product | 共享基板/项目字符串；不是唯一料号 | L1 字符串 / L2 共享 |
| 基板版本 | **`Version A0`** | SMBIOS Type 2 Version | DMI 版本；不等于 PCB revision | L1 |
| 基板序列号 | **`<SERIAL>`** | SMBIOS Type 2 Serial | 主板 DMI 序列号；换板需重写 | L1 |
| BIOS / EC | **8.60 / 5.20** | SMBIOS Type 0；官方 8.60 更新页 | 构建 2023-07-19；发布 2023-08-24 | L1 |
| OEM 字符串 | `PCR10N-0X300R,...` | SMBIOS Type 11 | 平台/配置族 | L1 |
| 配置字符串 | `GSW:2000000000` | SMBIOS Type 12 | 语义未公开 | L1 |
| ACPI OEM ID / Table ID | **`TOSHIB` / `A010D`** | `DSDT.dsl:16,21`；`FACP-1.dsl:18` | BIOS/ACPI 项目 ID | L1 |
| PCI Subsystem Vendor | **`0x3100`** | `PCI/PCIInfo.txt:2` 等；PCI ID 库 | `0x3100` = Dynabook Inc. | L1 本地 / L2 映射 |

**关键区分：**

1. **`A6G9HREAD521` 是“这台机器怎么配”的型番**，不是平台代码。
2. **`PCR10N` 是“这个平台按 VCCI 怎么报”的 Part No**，不是“这块 PCB 怎么画”的板号。
3. **`A010D/0001` 是“BIOS/DMI 认这个基板族”的字符串**，不是“这块主板的 FRU 料号”。
4. **`FCRYSY*` 才是“PCB 怎么画”的板族**（见 §4）。
5. **`<SERIAL>` 是整机序列号；`<SERIAL>` 是基板序列号**；两者不能互换。

---

## 3. `PCR10N` 是什么？——平台/法规型号，不是板号

### 3.1 证据链

| # | 证据 | 说明 | 级别 |
|---:|---|---|---|
| 1 | 本机 SMBIOS Type 1 SKU = `PCR10N`（`DataV3.bin` offset `0x5A`，string @ `0x0091`） | 机器自己报的平台/法规字段 | L1 |
| 2 | 日本二手 listing 把 G83/HR 的“製品型番”写成 `PCR10N` | 销售/流通领域也把它当产品型号 | L1（第三方） |
| 3 | 官方 G83/MA 规格 PDF 脚注：“Part No（VCCI適合確認届出に使用）は **PCR5\*N**” | 证明 `PCRxxN` 是 VCCI 申报用 Part No 的命名法 | L1 |
| 4 | 官方 G83/NA 规格 PDF 脚注：“Part No（VCCI適合確認届出に使用）は **PCR6\*N**” | 同上，跨代继续使用 | L1 |
| 5 | Dynabook Europe DoC：Portégé X30L-J = **`PCR1**`**；X30L-K = **`PCR3**`** | `PCR1**` 覆盖 11 代 X30L-J/G83 平台 | L1 |
| 6 | dynabook G83 服务手册把机型分组为 **`PCR1*~PCR5* model`** 与 **`PCR6* model`** | 服务文档也按 PCR 族分组 | L1 |
| 7 | `biosvip` 的 X30L-J BIOS 帖标题为 “Dynabook x30lj **pcr10n** 55h06q / 0ll1r” | `PCR10N` 也出现在 X30L-J 的 BIOS 标识中，支持“平台码”而非“G83/HR 专属板号” | L1（第三方元数据） |

### 3.2 PCR 族对照

| PCR 码 | 对应平台/机型 | 来源 | 备注 |
|---|---|---|---|
| `PCR1**` | 11 代 G83 / Portégé X30L-J | Dynabook Europe DoC；服务手册 | `PCR10N` 属于这一族 |
| `PCR3**` | Portégé X30L-K（12 代） | Dynabook Europe DoC | 下一代 |
| `PCR5*N` | G83/MA（Core Ultra 1） | G83/MA 规格 PDF | VCCI Part No |
| `PCR6*N` | G83/NA（Core Ultra 2） | G83/NA 规格 PDF | VCCI Part No |
| `PCR10N` | **本机 G83/HR** | SMBIOS；二手 listing | 日本市场变体 |
| `PCR10E` / `PCR12E` | Portégé X30L-J（EMEA） | X30L-J parts list | 欧洲市场变体 |
| `PCR10A` / `PCR12A` | Portégé X30L-J（dmidecode `product_version` / `part-nu`） | Linux Mint/7rocks 公开 probe | 同族不同配置 |

### 3.3 结论

- **`PCR10N` 是平台/法规 Part No，属于 `PCR1**` 家族。** 它标识“11 代 G83/X30L-J 平台 + 日本市场/配置变体”，不是 PCB 板号。L2。
- 它**不是**主板 FRU 料号：日本 GCODE 的主板料号是 `A5A...`，EMEA 的是 `P000...`（见 §5）。
- 它**不是** PCB silkscreen 板号：PCB 家族是 `FCRYSY*`（见 §4）。
- `PCR10N` 末尾 `N` 与 `PCR10E` 末尾 `E` 的差异，最合理的解释是市场/渠道/配置后缀；**具体编码规则未公开**，不要展开猜测。L3。

---

## 4. `A010D/0001` 与 `FCRYSY*`：共享字符串 vs PCB 家族

### 4.1 `A010D/0001` 是什么

- 本机 SMBIOS Type 2 Product = `A010D/0001`（§1.4）。
- 本机 DSDT OEM Table ID = `A010D`（`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:16`，
  `DefinitionBlock ... "TOSHIB", "A010D", 0x20230620` 在同文件 `:21`）。
- 本机 FACP OEM Table ID = `A010D`（`ACPI/FACP-1.dsl:18`）。
- 因此 `A010D` 同时是 **BIOS/ACPI 项目 ID** 和 **DMI 基板产品字符串的前缀**；`/0001` 是 DMI 变体后缀。L1/L2。

### 4.2 它是共享的，不是本机唯一的

| 机型 | DMI 主板字符串 | 来源 | 级别 |
|---|---|---|---|
| **本机 G83/HR** | `A010D/0001` | 本地 `DataV3.bin` Type 2 | L1 |
| G83/HS | `A010D/0001` | linux-hardware probe `df87d8cd42`；gbOS86 日志 | L1（第三方） |
| G83/HU | `A010D/0001` | Geekbench G83/HU 结果 | L1（第三方） |
| G83/HV | `A010D/0001` | Geekbench G83/HV 结果 | L1（第三方） |
| Portégé X30L-J（PCR10A-02P003） | `A010D/0001`，`Version A0` | 7rocks / Linux Mint 工程师手册 | L1（第三方） |
| Portégé X30L-J（PCR12A-0CP001WP） | `A010D/0001`，`Version A0`，`part-nu: PCR12A` | Linux Mint 论坛 `t=466033` | L1（第三方） |
| CPU-Z i5-1135G7 / BIOS 8.60 | `Dynabook Inc. A010D/0001` | CPU-Z validator `hk6jiz8n` | L1（第三方） |

**结论：** `A010D/0001` 是 11 代 G83/X30L-J 平台广泛共用的 DMI 基板字符串，**不能**用它区分 HR/HS/HU/HV，也不是“本机主板料号”。L2。

### 4.3 `FCRYSY*` 才是 PCB 家族

| 证据 | 内容 | 来源 | 级别 |
|---|---|---|---|
| X30L-J 官方 parts list | “Model Number [Short]: **PCR10E, PCR12E**”；“`P000824330` PCB **PCBA,SYSTEM,FCRYSY2/PET NAME**, WITH CPU, WITH BIOS” | `MAN0C03ZK0002R01_PartsList_X30L-J.pdf` | L1 |
| X30L-J 官方维护手册 | 附录 B “**System Board (FCRYSY\*) Front View**”；附录 C “**SYSTEM board (FCRYSY\*)**” | `MAN0C03ZK0002R01.htm` / MM 960-943 | L1 |
| G83/HS BIOS 元数据 | “dynabook G83-HS **FCRYSY2**” | vinafix 公开帖标题（未购买 dump） | L1（第三方元数据） |
| G83/HS / X30L-J BIOS 元数据 | “G83/HS Portégé X30L-J **FCRYSY4** A4797A G4797A” | pkbiosfix 公开帖标题（未购买 dump） | L1（第三方元数据） |
| eBay X30L-J 主板 | “PORTEGE X30L-J MOTHERBOARD i5 1135G7 CPU 16GB **FCRYSY2 A4675A**”，Country of Origin: China | eBay UK listing 226022708562 | L1（第三方） |
| G83/M（初代） | 主板 code **`FAUZSY1`** | badcaps/vinafix 公开帖 | L1（第三方元数据） |
| G83/FU（初代；CPU 代数未在该帖确认） | 主板 code **`FAUZCN2`** | badcaps 公开帖 | L1（第三方元数据） |

**解释：**

- `FCRYSY*` 是 11 代“二代目” G83/X30L-J 的 PCB 家族名；`FAUZ*` 是更早的 1 代 G83 板族。两者不同代，不能混。L2。
- `FCRYSY2` 与 `FCRYSY4` 是同一家族下的不同 revision/变体；公开资料里 **G83/HS 同时出现 FCRYSY2 和 FCRYSY4**，说明“同一型号也可能有多块板”。L1。
- `A4675A` / `A4797A` 是板卡上的另一组代码（可能是 assembly/revision code）；**语义未公开**，不能直接等同于 DMI 的 `Version A0`。L3。
- **本机 G83/HR 的具体板 code 没有在公开资料中找到。** 它很可能属于 `FCRYSY*`（因为 HR 是 11 代二代目、与 X30L-J/HS 同平台），但**不能把 `FCRYSY2` 写成 HR 的既成事实**。L3。
  - 证伪方法：拆底盖读取 PCB silkscreen；或找到一台 G83/HR 的主板照片/维修帖，显示 `FCRYSY?`。
  - 目前未做任何拆机（只读边界）。

### 4.4 `Version A0` 不是 PCB revision

- SMBIOS Type 2 Version = `Version A0`（§1.4）。这是 DMI 字符串，很多 Dynabook 机型都报同一值（X30L-J 也报 `Version A0`）。
- PCB revision 可能对应 `A4675A` / `A4797A` 这类板载代码，也可能是 `FCRYSY2` / `FCRYSY4` 的后缀；**没有公开映射**。
- 因此：**`Version A0` 只能说明 DMI 版本，不足以判定 PCB revision。** L1/L3。

---

## 5. 主板料号 / FRU

### 5.1 日本 GCODE 列表（官方，公开）

来源：`https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/PL_G83_Jp_r01.pdf`（3 页，GCODE Category Description）。

| P/N | Category | Description | 对应机型 |
|---|---|---|---|
| `A5A0048128K0` | PCB | **MOTHER BOARD ASSY** | **未公开映射** |
| `A5A0048126L0` | PCB | **MOTHER BOARD ASSY** | **未公开映射** |
| `A5A0048126M0` | PCB | **MOTHER BOARD ASSY** | **未公开映射** |

- 这 3 个是日本服务体系的 `MOTHER BOARD ASSY` 料号；PDF 只有 flat list，没有“P/N → PCR 组/机型”的对照表。L1 列表 / L3 映射。
- 服务手册把机型分为 `PCR1*~PCR5*` 与 `PCR6*` 两组；3 个主板料号很可能对应不同代/不同配置，但**不能凭数量猜对应关系**。
- 本机 `PCR10N` 属于 `PCR1*` 组；具体是 128K0 / 126L0 / 126M0 中的哪一个，**未知**。

### 5.2 EMEA X30L-J parts list（官方，公开）

来源：`https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01_PartsList_X30L-J.pdf`。
Model Name: Portégé X30L-J；Model Number [Short]: **PCR10E, PCR12E**。

| P/N | Description | 备注 |
|---|---|---|
| `P000824330` | PCB **PCBA,SYSTEM,FCRYSY2/PET NAME**, WITH CPU, WITH BIOS | X30L-J 主板 PCBA |
| `P000835700` | PCB **PCBA,SYSTEM,FCRYSY2/PET NAME**, WITH CPU, WITH BIOS | 同上，另一配置/批次 |
| `P000824770` | PCB SET - X30L-J | 被 `P000835710` 替代；alternatives: `P000843950`, `P000843960`, `P000860020` |
| `P000835710` | PCB SET - X30L-J | `P000824770` 的替代 |
| `P000843930` | PCB SET - X30L-J | alternatives: `P000824330`, `P000835700`, `P000843940`, `P000860010` |
| `P000843950` / `P000843960` / `P000860020` | PCB SET - X30L-J alternatives | EMPR 页面列出 |
| `P000843940` / `P000860010` | PCB SET - X30L-J alternatives | EMPR 页面列出 |

- 这些是 **EMEA X30L-J（PCR10E/PCR12E）** 的 FRU，不是日本 G83/HR 的 GCODE。两者编号体系不同（`P000...` vs `A5A...`），**没有公开 crosswalk**。L1 列表 / L3 等价性。
- 同一 `FCRYSY2` 板族对应多个 `P000...` PCBA（不同 CPU/内存/配置），说明 **板 code 不等于 FRU 料号**。L1/L2。

### 5.3 日本二手/维修店的编号不是 OEM 料号

| 店铺编号 | 描述 | 性质 |
|---|---|---|
| `MD260531-1` / `MB260531-2` / `MD260531-3` | 二代目 G83/HR 主板（CPU 付） | 店铺库存码，不是 Dynabook P/N |
| `MD260627-2` / `MS230404-3` / `MS230831-3` / `M220515-1` | G83/HS 主板 | 店铺库存码 |
| `MB251008-4` / `MS240714-6` | G83/HU 主板 | 店铺库存码 |
| `MS250114-3` / `MB250328-1` | G83/HV 主板 | 店铺库存码 |

- 这些 listing 证明 **HR/HS/HU/HV 在维修市场是分开卖的**，不支持“一块板通吃所有兄弟机型”。L1（第三方）。
- 但店铺库存码不能当 OEM 料号，也不能用来 cross-check GCODE。L1/L3。

### 5.4 结论

- **日本 GCODE 有 3 个候选主板 P/N；本机 `PCR10N` 的精确对应未公开。**
- **EMEA X30L-J 有多个 `P000...` FRU；它们属于同一 `FCRYSY*` 板族，但不是日本 G83/HR 的料号。**
- **不要**把 `P000824330` 或 `A5A0048126M0` 直接写成“本机主板料号”；目前只能列为候选/同族参考。
- 若必须拿到精确料号：需要 Dynabook 服务系统按本机 `A6G9HREAD521` / 序列号查询，或读主板标签；公开网页不够。L3。

---

## 6. ODM / OEM / 制造

### 6.1 品牌/OEM

| 项 | 值 | 证据 |
|---|---|---|
| 品牌/OEM | **Dynabook Inc.** | SMBIOS Type 0/1/2/3 manufacturer；ACPI OEM ID `TOSHIB` |
| PCI Subsystem Vendor | **`0x3100` = Dynabook Inc.** | `PCI/PCIInfo.txt:2` 等；PCI ID 库 |
| 前身 | Toshiba Client Solutions / Toshiba 的 PC 业务 | 公开公司沿革；DBH 官网 |
| 集团 | Sharp 集团（2018-10 起 dynabook 品牌归属 Sharp） | DBH 官网“公司概况” |

### 6.2 设计/制造基地：DBH

- **DBH = 玳能科技（杭州）有限公司 / Dynabook Technology (Hangzhou) Inc.**
  - 官网：`https://www.dynabook-dbh.com/about.html`
  - 前身：东芝信息机器（杭州）有限公司。
  - 官网原文要点：是东芝 dynabook 品牌**全球唯一笔记本电脑设计、生产基地**；拥有数百人的设计中心，承担笔记本及周边设备的研发/检测；2003 年投产，2019 年 4 月更名。
  - 地址：浙江省杭州市钱塘区综合保税区。
- G83 服务手册修订栏出现 **`(DBH) [DT] [SYD]`**（`MM_G83_Jp_r01.pdf` 修订历史；X30L-J MM 960-943 同）。这与 DBH 作为设计/制造基地一致。L1/L2。
- eBay X30L-J 主板 listing 的 “Country of Origin: China” 与杭州制造一致。L1（第三方）。

### 6.3 有没有外部 ODM？

- 公开资料中没有找到 Compal / Quanta / Wistron / Inventec 等外部 ODM 为 G83/HR 代工的明确证据。
- 现有证据支持 **Dynabook 自有设计/制造体系（DBH）**：板 code `FCRYSY*` / `FAUZ*` 是 Dynabook/Toshiba 内部 code；服务手册由 DBH 设计团队维护；DMI/ACPI 项目 ID `A010D` 是 Dynabook BIOS 项目。
- 因此：**“OEM = Dynabook Inc.；设计/制造 = Dynabook Technology (Hangzhou)（DBH）”是 L2；不要在没有证据的情况下写某个外部 ODM 的名字。**
- 证伪方法：FCC internal photos 的工厂标签、主板 PCB 上的厂标、DBH 的 BOM/供应商披露。目前没有。

### 6.4 为什么换主板要“更新制造信息”

- G83 服务手册 1.18 明确写：**系统基板“製造情報の更新が必要なため、お客様は交換できません”**（因需更新制造信息，客户不可更换；请服务中心处理）。
- 这与 DMI 中的 `A010D/0001`、基板序列号 `<SERIAL>`、UUID、MAC 等相关：换板后必须重新编程，否则身份/网络/激活信息不对。
- 这也解释了为什么二手主板 listing 常写“CPU 付/需要写 DMI”。L1/L2。

---

## 7. 兄弟机型矩阵：HR / HS / HU / HV / GCX83

### 7.1 代际与模具

| 代际 | 代表机型 | 外观/结构 | 板族 | 备注 |
|---|---|---|---|---|
| 初代 G83 | G83/M、G83/DN、G83/FR 等 | logo 左下、右侧电源键、圆口 DC + Type-C | `FAUZ*`（如 `FAUZSY1`、`FAUZCN2`） | 与二代目零件基本不通用 |
| **二代目 G83（11 代）** | **G83/HR、HS、HU、HV、HW**；GCX83/P、GCX83/U | 电源键在左、logo 居中、仅 Type-C 充电、17.9 mm | **`FCRYSY*`**（`FCRYSY2`/`FCRYSY4` 公开可见） | 本机 HR 属于这一代 |
| 二代目 G83（12 代） | G83/KU、KV、KW；G9/V、G8/V、G6/V | 同上，但内存改为板载 LPDDR、无 SO-DIMM | 新一代板族（未在本报告展开） | 与 11 代不通用 |
| 二代目 G83（13 代 / Core Ultra） | G83/LW、LA、LY、MY、NA | 同上，继续演化 | 新一代板族 | 与 11 代不通用 |

来源：dynalabo 二代目零件/液晶线文章；dynabook.biz 初代 vs 二代目对比；中国 smzdm 四板拆解；官方 BIOS 8.90 覆盖列表。
级别：L1/L2（外观/代际），L3（板族跨代对应）。

### 7.2 11 代二代目机型对照

| 机型 | 发布时间 | CPU（官方可见） | 内存 | 板族（公开可见） | BIOS 8.90 | 备注 |
|---|---|---|---|---|---|---|
| **G83/HR** | **2020-11-10** | i7-1165G7 / i5-1135G7 / i3-1115G4 / Celeron 6305 | 4+4 / 8 / 8+8 GB；custom 页写最大 20/24 GB | `FCRYSY*`（推断，具体未知） | 是 | 本机；2× TB4（L 电池）/ 1× USB4 Type-C（S 电池）；LTE 2021-01 可选；指纹/人脸可选；FHD/HD/触摸 |
| G83/HS | 2021-03 | 11 代 Core i5/i7（SKU 多） | 板载 + SO-DIMM（拆机可见） | **`FCRYSY2` / `FCRYSY4`** 公开 | 是 | 与 X30L-J 同板族；型号前缀 A6G9/A6GA/.../A8GF |
| G83/HU | 2022-03 | 11 代 Core i5/i7 | 板载 + SO-DIMM | `FCRYSY*`（未逐板确认） | 是 | Windows 11 时代；型号前缀 A6G9/A6GA/... |
| G83/HV | 2022-11 | **i7-1185G7 vPro / i5-1145G7 vPro**，以及非 vPro 11 代 | 4+4 / 8 / 8+8 GB；custom 页写最大 20/24 GB | `FCRYSY*`（未逐板确认） | 是 | vPro/AMT 配置是 HV 的显著差异 |
| GCX83/P、GCX83/U | 11 代文教系列 | 11 代 Core i5/i7（SKU 多） | 依 SKU | `FCRYSY*`（推断，未逐板确认） | 是 | **文教（教育）系列**，白色、常见触摸配置；型号前缀 A69A/A69E；不是 G83 后缀 |

> 板族证据强度不同：**X30L-J 与 G83/HS 有公开的 `FCRYSY2`/`FCRYSY4` 板号证据**；
> **G83/HR、HU、HV、GCX83 的 `FCRYSY*` 是“同平台”推断，未逐板确认**。
> 不要把这四个机型的板族写成 L1。

### 7.3 共享什么、不共享什么

**有证据的共享（L2）：**

- 二代目 11 代模具/外观结构（电源键左、logo 居中、Type-C 充电、17.9 mm）。
- BIOS 8.90 **同一个更新包**覆盖 G83/HR、HS、HU、HV、GCX83/P、GCX83/U 等。
- G83 服务手册同一 `PCR1*~PCR5*` 拆解章节。
- `FCRYSY*` PCB 家族：**X30L-J 与 G83/HS 已确认**；HR/HU/HV/GCX83 属于同平台，但未逐板确认。
- `A010D/0001` DMI 基板字符串（HR/HS/HU/HV/X30L-J 都出现）。
- Dynabook/DBH 设计与制造体系。

**不能证明的共享（L3）：**

- **PCB revision 完全相同**：公开可见 `FCRYSY2` 与 `FCRYSY4` 两个版本，甚至同一 G83/HS 型号都有两种。
- **PCB population 完全相同**：CPU/vPro、LTE、指纹、人脸、触摸、smart card、区域 SKU 都会改变贴装/连接器。
- **FRU 可互换**：日本 GCODE 3 个主板、EMEA 多个 `P000...`、维修店按 HR/HS/HU/HV 分开卖，均不支持“一块板通吃”。
- **BIOS 相同 = 板相同**：同一 BIOS 包支持多机型，只证明固件平台共用，不证明 PCB 相同。

> **红线：** 不能因为 `A010D/0001` 或 `FCRYSY*` 相同，就把 HR/HS/HU/HV/GCX83 当成同一块板。
> 本报告只支持“同平台/同板族”，不支持“同 PCB/同 FRU”。

---

## 8. FCC / 法规 / 认证

### 8.1 VCCI

- 日本 EMI 法规走 VCCI；`PCRxxN` 是 VCCI 申报用 Part No（官方 G83/MA、G83/NA 规格 PDF 脚注）。
- 本机 `PCR10N` 即该平台在 VCCI 侧的型号。L2。
- VCCI 的申报信息不是完全公开可检索（VCCI FAQ 说明申报信息仅申报者/管理者可见），因此**不能**用 VCCI 数据库直接查主板料号。

### 8.2 Giteki / FCC

| 项 | 结果 | 说明 |
|---|---|---|
| 日本 Giteki 201-230457 | 覆盖 “PORTEGE X30L-K dynabook G dynabook GZ dynabook GX dynabook GCX” | 是无线/电波认证的家族记录，**不专门列 G83/HR** |
| G83/HR 专属 Giteki 记录 | 未找到 | 不能证明不存在，只是本次公开检索未命中 |
| 整机 FCC ID | 未找到 G83/HR 整机 FCC ID | 笔记本通常用无线模块的 FCC ID；本机 Wi-Fi 是 Intel AX201（PCI `8086:A0F0`） |
| 无线模块 | Intel AX201 | 模块级认证；不是主板身份 |

**结论：** 法规文档能确认 `PCR10N` 是 VCCI 平台型号，但**不能**给出 PCB revision 或 FRU 料号。L2 / L3（负结果）。

---

## 9. 证据级别表（L1 / L2 / L3 / L4）

| 级别 | 定义 | 本文中的例子 |
|---|---|---|
| **L1 观察** | 本地字节/行号，或 URL 原文 | SMBIOS Type 1/2 字段与 offset；DSDT/FACP `A010D`；PCI `0x3100`；官方 G83/HR 型号/日期；GCODE 3 个主板 P/N；X30L-J parts list `FCRYSY2`；G83/HS `FCRYSY2`/`FCRYSY4` 公开元数据 |
| **L2 高置信** | ≥2 个独立来源一致，或官方文档直接支持 | `PCR10N` = VCCI/平台 Part No；`A010D/0001` = 共享基板字符串；HR 属于二代目 11 代；`FCRYSY*` = 该平台 PCB 家族；DBH = 设计/制造基地；BIOS 8.90 共用 |
| **L3 假设** | 合理但未被直接证明；必须写证伪方法 | HR 具体是 `FCRYSY2` 还是别的 revision；HR 的日本 FRU 是 128K0/126L0/126M0 中的哪一个；HR/HS/HU/HV PCB population 完全相同（未证明）；外部 ODM 存在/不存在；`A4675A`/`A4797A` 的确切语义；GPP_E_4 的板级网络 |
| **L4 排除** | 有明确证据/测试排除 | `PCR10N` 是 PCB 板号；`A010D/0001` 是本机唯一主板料号；`FCRYSY2` 已被证明就是 HR 的板；`Version A0` 就是 PCB revision |

> 再次说明：这里的 L1/L2/L3/L4 是**证据级别**，不是 CPU 缓存 L1/L2/L3。SMBIOS Type 7 里的 L1/L2/L3 Cache 是 CPU 缓存信息，与本报告的主板身份无关。

---

## 10. 仍然未知 / 如何证伪

1. **本机 PCB 的具体 silkscreen code / revision。**
   - 现状：只知道同平台是 `FCRYSY*`；HR 的具体 code 未公开。
   - 证伪/证实：拆底盖读取主板 silkscreen（未授权，未做）；或找到一台 G83/HR 的主板照片/维修帖，显示 `FCRYSY?`；或读主板标签。
   - 级别：L3。

2. **本机（`PCR10N` / `A6G9HREAD521`）对应的日本 GCODE 主板 P/N。**
   - 现状：3 个候选 `A5A0048128K0` / `A5A0048126L0` / `A5A0048126M0`，无映射。
   - 证伪/证实：Dynabook 服务系统按型番/序列号查询；或读换下来的主板标签；或找到带机型标注的 GCODE 服务 parts list。
   - 级别：L3。

3. **3 个 GCODE 主板分别对应哪些 PCR/机型。**
   - 现状：PDF 只有 flat list。
   - 证伪/证实：dynabook 服务手册的“部品表”章节、或按机型查询的 parts catalog。公开 parts catalog 对 `A6G9HR` 只返回空壳（“There is no Image file to display”），没有料号。
   - 级别：L3。

4. **HR/HS/HU/HV/GCX83 的 PCB population 是否相同。**
   - 现状：共享板族/BIOS/模具；但 CPU/vPro、LTE、指纹、人脸、触摸、smart card、区域 SKU 都可能改变贴装。
   - 证伪/证实：逐机型主板高清照片/BOM/连续性对比；比较 `FCRYSY2` 与 `FCRYSY4` 的贴装差异。
   - 级别：L3。

5. **是否存在外部 ODM（Compal/Quanta/Wistron/Inventec 等）。**
   - 现状：公开证据指向 Dynabook 自有 DBH 设计/制造；没有外部 ODM 的明确证据。
   - 证伪/证实：FCC internal photos 的工厂标签、主板 PCB 厂标、DBH 供应商披露。
   - 级别：L3（负结果）。

6. **`A4675A` / `A4797A` 等板载代码的语义。**
   - 现状：在 X30L-J/G83/HS 主板上出现；可能是 assembly/revision code。
   - 证伪/证实：Dynabook 内部 BOM/维修文档；或多块同型号主板的代码对比。
   - 级别：L3。

7. **`Version A0` 与 PCB revision 的对应关系。**
   - 现状：DMI 字符串，X30L-J 也报 `Version A0`；不足以判定 PCB revision。
   - 证伪/证实：同一 DMI `Version A0` 的多块板，读 silkscreen revision 对比。
   - 级别：L3。

8. **GCX83 是否使用与 G83/HR 相同的 PCB revision。**
   - 现状：同二代目平台、同 BIOS 包；但 GCX83 是文教系列，触摸/配置不同。
   - 证伪/证实：GCX83 主板照片/parts list；与 G83/HR 对比 `FCRYSY?`。
   - 级别：L3。

9. **G83/HR 是否有整机 FCC ID。**
   - 现状：本次公开检索未找到；无线是模块级认证。
   - 证伪/证实：FCC grantee 数据库按 Dynabook/Toshiba 检索；或看机身底部标签。
   - 级别：L3（负结果）。

10. **BIOS 8.90 是否改变 GPIO/GPE/板级配置。**
    - 现状：官方 release notes 只提 USB-C LAN boot、shutdown power 等；没有 GPIO/GPE 说明。
    - 证伪/证实：拿一台已装 8.90 的同型 G83/HR 做只读 SPI/ACPI dump，对比 8.60 的 DSDT/SSDT 和 GPIO 表。
    - 级别：L3（与 F2 的结论一致：不能声称 8.90 修/不修）。

11. **GPP_E_4 的板级网络。**
    - 现状：本报告只缩小到“11 代二代目 G83/X30L-J 平台、`FCRYSY*` 板族”；没有 schematic/boardview，不能命名网络。
    - 证伪/证实：公开 schematic/boardview（未找到免费公开件；不购买）、主板连续性测试、带指纹/触摸/LTE 的兄弟机对比。
    - 级别：L3（与 13-E3B 审计的“physical board net unknown”一致）。

---

## 11. 来源（URL + 访问日期）

### 11.1 本地文件（读取日期 2026-11-28）

| 路径 | 用途 |
|---|---|
| `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin` | Type 0/1/2/3/11/12 原始字节；offset 见 §1 |
| `Captures/SysReport-20261127-0451/SMBIOS/DataV1.bin` | 与 V3 逐字节相同 |
| `Captures/SysReport-20261127-0451/SMBIOS/EntryV3.bin` | SMBIOS 3.3 entry point；table `0x5A3A4000` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `:16` OEM Table ID `A010D`；`:21` DefinitionBlock `TOSHIB/A010D/0x20230620` |
| `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl` | `:18` Oem Table ID `A010D` |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl` | `:21` OEM Table ID `TglU_Rvp`（Intel RVP 派生线索） |
| `Captures/SysReport-20261127-0451/PCI/PCIInfo.txt` | `:2` 等，SubsystemVendorID `0x3100` |
| `Captures/SysReport-20261127-0451/CPU/CPUInfo.txt` | `:1` i7-1165G7；`:2` microcode `0xA6` |
| `13-E3B-COMPREHENSIVE-AUDIT.md` | `:177`–`:211` 物理身份；`:209`–`:211` 板级网络未知的结论 |
| `01-EVIDENCE-INVENTORY.md` | `:16`–`:18` BIOS/DSDT 哈希 |
| `E3B-INVESTIGATION/phase3/PHASE3-BRIEF.md` | `:16` brief 的 PCR10N/SKU 说法（本文 §1.7 纠正） |

### 11.2 官方 dynabook / Dynabook 文档（访问 2026-11-28）

| URL | 支持什么 |
|---|---|
| `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch.html` | G83/HR 产品页；2020-11-10 发布；11 代；2× TB4（L）/ 1× USB4 Type-C（S）；LTE 2021-01 |
| `https://dynabook.com/press-release/20201110-2.html` | 2020-11-10 官方新闻稿：G83/HR 发布、CPU/内存/屏幕/LTE/指纹/人脸选项 |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/spec.html` | G83/HR 型号 `A6G9HR******`；CPU/内存/屏幕/接口/传感器配置 |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/custom/a6g9hre5dm11.html` | G83/HR custom 页：内存最大 20/24 GB（说明有扩展槽；官方 spec 的“交換・増設不可”是服务政策） |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hs-mar-2021-13-3-inch.html` | G83/HS 2021-03；11 代；型号前缀 |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hu-mar-2022-13-3-inch.html` | G83/HU 2022-03；11 代；型号前缀 |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hv-nov-2022-13-3-inch/spec.html` | G83/HV 2022-11；i7-1185G7 vPro / i5-1145G7 vPro；内存配置 |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hv-nov-2022-13-3-inch/custom/a6gahva5d91a.html` | G83/HV custom 页：内存最大 20/24 GB |
| `https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm` | BIOS 8.90 覆盖 G83/HR、HS、HU、HV、GCX83/P、GCX83/U 等；8.90/8.70/8.60 日期 |
| `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/MM_G83_Jp_r01.pdf` | G83 服务手册：`PCR1*~PCR5*`/`PCR6*`；系统基板“交换不可/需更新制造信息” |
| `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/PL_G83_Jp_r01.pdf` | GCODE 列表：3 个 `MOTHER BOARD ASSY` P/N |
| `https://dynabook.com/b/spec/g83ma_feb_2026_spec.pdf` | G83/MA：“Part No（VCCI）は PCR5*N” |
| `https://dynabook.com/b/spec/g83na_jun_2026_spec.pdf` | G83/NA：“Part No（VCCI）は PCR6*N” |
| `https://emea.dynabook.com/declarationsofconformity` | Portégé X30L-J `PCR1**`；X30L-K `PCR3**` |
| `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01.htm` | X30L-J 维护手册索引；MM 960-943；附录 B/C `FCRYSY*` |
| `https://aps2.support.emea.dynabook.com/kb0/MAN0C03ZK0002R01_PartsList_X30L-J.pdf` | X30L-J parts list：`PCR10E/PCR12E`；`PCBA,SYSTEM,FCRYSY2`；`P000...` |
| `https://www.dynabook-dbh.com/about.html` | DBH = 玳能科技（杭州）/ Dynabook Technology (Hangzhou)；全球设计/生产基地 |

### 11.3 维修/二手/第三方（访问 2026-11-28）

| URL | 支持什么 | 备注 |
|---|---|---|
| `https://shop.dynalabo.com/?pid=185694909` | 二代目 G83/HR 主板， donor `A6G9HRF8D631` | 店铺库存码，不是 OEM P/N |
| `https://shop.dynalabo.com/?gid=2882310&mode=grp&sort=p` | HR/HS/HU/HV 主板分开卖 | 店铺库存码 |
| `https://dynabook.biz/model_parts_compare/29508/` | 初代 vs 二代目：电源键、logo、充电、零件不通用 | 第三方维修博客 |
| `https://dynalabo.com/apps/note/dynabook_pc/40429/` | 二代目 11 代列表：G83/HR、HS、HU、HV、HW、GCX83 | 第三方维修店 |
| `https://dynabook.biz/fan/29383/` | GCX83/P 拆机；文教白色；同二代目 | 第三方 |
| `https://shiire-pc.com/blogs/tips/dynabook-g83-disassembly` | G83/HS 拆机；电池/风扇/内存槽 | 第三方 |
| `https://post.smzdm.com/p/a82p0vg0/` | 四块 G83 主板拆解；10/11/12 代差异；两代模具 | 中文第三方 |
| `https://www.theedgesusu.co.uk/F085036223` | 二手 G83/HR “製品型番 PCR10N” | 第三方 |
| `https://vinafix.com/threads/dynabook-g83-hs-fcrysy2.53881/` | G83/HS `FCRYSY2` BIOS 元数据 | 只读标题；未购买 dump |
| `https://pkbiosfix.com/threads/dynabook-g83-hs-portege-x30l-j-fcrysy4-a4797a-g4797a.14708/` | G83/HS/X30L-J `FCRYSY4 A4797A` 元数据 | 只读标题；未购买 dump |
| `https://www.ebay.co.uk/itm/226022708562` | X30L-J 主板 `FCRYSY2 A4675A`，i5-1135G7，16GB，China | 第三方 |
| `https://www.badcaps.net/forum/.../3820819-help-dynabook-g83-fu-password-removal-board-fauzcn2` | G83/FU 板 `FAUZCN2` | 第三方 |
| `https://vinafix.com/threads/dynabook-g83-m-fauzsy1.48832/` | G83/M 板 `FAUZSY1` | 第三方 |
| `https://store.emprgroup.com.au/p-612533-p000824770-dynabook-pcb-set-x30l-j.aspx` | `P000824770` PCB SET X30L-J；替代关系 | 授权配件商 |
| `https://store.emprgroup.com.au/p-612722-p000843930-dynabook-pcb-set-x30l-j.aspx` | `P000843930`；alternatives | 授权配件商 |
| `https://www.westcoast.co.uk/...P000830380PCBASYSTEMFCRYSY2WITHCPU.html` | `P000830380` PCBA SYSTEM FCRYSY2 | 第三方配件商 |
| `https://linux-hardware.ru/?probe=df87d8cd42` | G83/HS `A010D/0001`，BIOS 8.70 | 公开 probe |
| `https://valid.cpuid.com/hk6jiz8n` | `A010D/0001`，i5-1135G7，BIOS 8.60 | 公开 CPU-Z |
| `https://browser.geekbench.com/v6/cpu/1659620` | G83/HV `A010D/0001` | 公开 Geekbench |
| `https://browser.geekbench.com/v7/gpu/361397` | G83/HU `A010D/0001` | 公开 Geekbench |
| `https://7rocks.com/downloads/manual_toshiba_dynabook_portege_X30L_J/...` | X30L-J `PCR10A-02P003`，`A010D/0001` | 第三方工程师手册 |
| `https://forums.linuxmint.com/viewtopic.php?t=466033` | X30L-J `PCR12A`，`A010D/0001`，`part-nu: PCR12A` | 公开论坛 |
| `https://fccid.io/giteki/201-230457` | Giteki 201-230457 覆盖 X30L-K/G/GZ/GX/GCX | 法规数据库 |
| `https://devicehunt.com/vendors/pci?page=8` | PCI Vendor `0x3100` = Dynabook Inc. | PCI ID 库 |

---

## 12. 附录：关键原始字节

### 12.1 Type 1（offset `0x0041`，len `0x1B`）

```
01 1b 01 00 01 02 03 04
<UUID_BYTES>
01 05 06
```

- `01` type，`1b` len，`01 00` handle `0x0001`
- `01` manufacturer=1，`02` product=2，`03` version=3，`04` serial=4
- 16 B UUID
- `01` wake-up，`05` SKU=5，`06` family=6
- strings：`0x5C "Dynabook Inc."`、`0x6A "dynabook G83/HR"`、`0x7A "A6G9HREAD521"`、
  `0x87 "<SERIAL>"`、`0x91 "PCR10N"`、`0x98 "dynabook"`

### 12.2 Type 2（offset `0x00A2`，len `0x0F`）

```
02 0f 02 00 01 02 03 04 05 01 06 03 00 0a 00
```

- `02` type，`0f` len，`02 00` handle `0x0002`
- `01` manufacturer=1，`02` product=2，`03` version=3，`04` serial=4，`05` asset=5
- `01` feature flags（hosting board）
- `06` location in chassis = string 6（`"Center"`）
- `03 00` chassis handle `0x0003`
- `0a` board type = **Motherboard**
- `00` contained object handles

### 12.3 Type 11 / Type 12

```
Type 11 @0x019D: 0b 05 06 00 01
  string @0x01A2: "PCR10N-0X300R,PCR10N-0X300R111/TIH05019Z0B#B@00"

Type 12 @0x01D3: 0c 05 07 00 01
  string @0x01D8: "GSW:2000000000"
```

### 12.4 EntryV3

```
5f 53 4d 33 5f f9 18 03 03 00 01 00 74 0f 00 00 00 40 3a 5a 00 00 00 00
```

- `_SM3_`，checksum `0xF9`，len `0x18`，SMBIOS 3.3，docrev 0，entry rev 1
- table max `0x0F74`，table address `0x5A3A4000`

---

*End of A3. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no paid docs or dumps.*
