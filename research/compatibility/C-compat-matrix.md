# C — G83/HR vs G83/HS 兼容矩阵（GPP_E4 精准掩码）

> **只读**。未写任何寄存器/sysfs/EFI/ACPI/SSDT/BIOS/EC，未重启，未进入 Linux，未拆机，
> 未执行 soimy 仓库的任何硬件代码或安装脚本。只读取本机文件、已克隆的公开仓库和公开网页。
> 对象：**dynabook G83/HR**，SMBIOS SKU `PCR10N`，Type 1 Version `A6G9HREAD521`，
> 基板 `A010D/0001`（A0），BIOS **8.60**（构建 2023-07-19，EC 5.20），i7-1165G7。
> 兄弟：**dynabook G83/HS**，基板 `A010D/0001`，BIOS **8.90**，Linux 7.2.15-1-omarchy，
> 仓库 `soimy/dynabook-g83hs-acpi-fix`，commit **`60c2af9909e46d0d44caf79f14fbec770bb59c2f`**
> （2026-11-18，`Fix awake GPP_E4 ACPI interrupt storm`）。
>
> 证据级别：**L1** 本机文件/行号/raw 值或公开仓库源码行；**L2** 多源一致、或带原始数据的
> 公开自报记录；**L3** 推断/假设；**L4** 已排除。兄弟仓库是**单人自报、公开可复核**的记录，
> 不是独立第三方复现；其 raw JSON/AML/测试代码可读，但“实机验证”按 L1（公开记录）+
> L2（可复核原始数据）处理。

---

## 0. 结论（先看这里）

1. **兄弟结果能证明“机制”，不能证明“本机可移植”。**
   G83/HS 的 `129.29→0→130.55/s` 证明：在同一 PCH 家族、同一 pad、同一寄存器形态下，
   只清 `GPP_E_GPI_GPE_EN` bit4 可以停掉该机的 6F 风暴，并可读回/恢复。这是**机制存在性**
   证明，不是 G83/HR 8.60、macOS、S0ix/S3 或本机板级 net 的证明。

2. **可直接继承的只有芯片侧/已双端观测的事实**：
   `GPP_E4` 的 ACPI group14/pin4、GPIO 324、Linux pin 230、EDK2 `0x090E0004`、
   community `0x6A0000` / `INT34C5` 的 `fd6a0000-fd6affff`、`STS=0x14`、`GEN=0x10010`、
   `PADCFG0 & 0x06BE3F00 == 0x00080100`、`GGPE(0x090E0004)==0x6F`、`ISME=1`，
   以及“`_L6F` 存在但不服务该 pad”的软件机制。

3. **不能继承的**：板级 net / 物理源、BIOS/ACPI 表（本机 `0x20230620` vs 兄弟 `0x20240103`）、
   E16 的完整状态、PCH GPE0 0x6F 的 raw STS/EN、S3、sleep wake 集、macOS/OpenCore 配置、
   本机 GEN 写语义/锁/失败回滚。上述每一项都必须本机证据（§5）。

4. **“同 GPP_E4 寄存器值”不等于“同板级 net / 同因果源 / 同 BIOS 表”。**
   兄弟自己也写 `board_signal_identified: false`；它同样没有命名 E4 连到哪。
   两台机器可以都读到 `STS=0x14`、`GEN=0x10010`，但 E4 可能由不同 absent 选件/strap 拉高。

5. **C 仍是基线；精准掩码（B1/GEN0）不是默认下一步。**
   在 §5 的 M1–M9 完成前，不应写 `GEN`；M10–M11 是写入/回滚门槛，另需单独授权。
   兄弟仓库自己的 `verify_machine()` 也拒绝 G83/HR、BIOS 8.60 和非 `0x20240103` 的 DSDT，
   并明确写“different model or BIOS is outside this workaround's verified scope”。

---

## 1. 证据基线

| 类别 | 来源 | 关键值 | 级别 |
|---|---|---|---|
| 本机 SMBIOS | `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin`；A3 §1 | G83/HR；`A6G9HREAD521`；`PCR10N`；`A010D/0001`；BIOS 8.60；EC 5.20 | L1 |
| 本机 DSDT | `ACPI/DSDT.dsl:15-21`；SHA256 `b97a49fa…` | OEM `TOSHIB/A010D/0x20230620`；compiler `INTL/0x20191018` | L1 |
| 本机 SSDT | `ACPI/SSDT-5.dsl:21`、`:2905-2946` | OEM `TOSHIB/TglU_Rvp/0x00001000`；`AL6F` 只处理 PSWP/WLWK/WWKP/PSW2 | L1 |
| 本机 E3b GNVS | `raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt:41-71` | `LPCB=0xFD000000`；`GEI=[2,3,5]`；`CPRT=0`；`GFPI/GPLI` 等 | L1 |
| 本机 E3b pad | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:78-83` | `PADCFG0=0x00080102`；`PADCFG1=0x30`；`STS=0x14`；`GEN=0x10010`；`HOSTSW_OWN=0x2080`；`PAD_OWN=0` | L1 |
| 本机 PCH 窗口 | `raw-data/e3b-20261128-102154/int34c5-resources.txt:2-3`；`iomem.txt:43` | `fd6a0000-fd6affff : INT34C5:00` | L1 |
| 本机 CPU/PCI | `CPU/CPUInfo.txt:1`；`PCI/PCIInfo.txt:2,62` | i7-1165G7；host bridge `8086:9A14`；LPC `8086:A082` | L1 |
| 本机 macOS | `phase3/sources/macos-runtime-note.md:17-25,61-71` | `GpeCount=345289`；`Last wake source` 含 0x6F；0 GPE wake lines；S0ix 59 s | L1/L2 |
| 兄弟仓库 | `phase4/sources/soimy-dynabook-g83hs-acpi-fix` @ `60c2af9…` | G83/HS；`A010D/0001`；BIOS 8.90；DSDT `0x20240103`；`STS=0x14`；`GEN=0x10010`；`GGPE=0x6F`；`ISME=1` | L1/L2 |
| 兄弟 macOS EFI | `phase3/sources/g83hs-efi` @ `0457d1c…`（xiananliu） | `_PRW→XPRW`（RP03/04/05/08）；无 `_L6F` rename；无 GEN0 | L1/L2 |
| Phase-3 综合 | `phase3/PHASE3-REPORT.md`、`G3-public-cases.md`、`C3-sibling-configs.md`、`A3-board-identity.md`、`13-E3B-COMPREHENSIVE-AUDIT.md` | 机制、板身份、公开案例、B1 阻断项 | L1–L3 |

**兄弟仓库的关键文件与行：**

- `README.md:5`：G83/HS（A010D）、BIOS 8.90、kernel 7.2.15、s2idle。
- `README.md:13`：6F 来自固件 PCIe/PEG GPIO wake 路径；`_L6F` 分派到这些路径。
- `README.md:91`：`GPP_E4` 是 level-high GPIO input→SCI；`_L6F` 漏掉该 pad；129–131/s→0。
- `README.md:93`：服务只拥有 `GPP_E_GPI_GPE_EN` bit4；sleep 前恢复，wake 后重新应用。
- `acpi/manifest.json:7`：native DSDT OEM revision `0x20240103`。
- `fix/gpp_e4_fix.py:35-38`：`verify_machine()` 固定 `dynabook G83/HS`、`A010D/0001`、`Version 8.90`。
- `fix/gpp_e4_fix.py:40-43`：DSDT 必须是 `TOSHIB/A010D/0x20240103/INTL/0x20191018`。
- `acpi/SSDT-GPPE4.dsl:9-27`：`E4GR = LPCB+0x006A014C`；`E4PR = LPCB+0x006A0AB0`。
- `acpi/SSDT-GPPE4.dsl:36-50`：`LPCB==0xFD000000`、`GGPE(0x090E0004)==0x6F`、
  `(E4CF & 0x06BE3F00)==0x00080100` 的 guard；只清/恢复 `E4EN` bit4。
- `validation/awake-gpp-e4.json:9-17`：`native_ggpe=0x6F`；`group_status=0x14`；
  `native_group_enable=0x10010`；`awake_repair_group_enable=0x10000`；
  `board_signal_identified=false`。
- `validation/awake-gpp-e4.json:19-28`：129.29→0.0→130.55/s；C3 0.23→50.47→0.35%；
  `original_enable_restored=true`。
- `validation/verified.json:110`：`s3_power_comparison_performed=false`。

---

## 2. 兼容矩阵

**判定图例：**

- **✔ 直接继承**：兄弟的数值/事实可直接用于本机判断；通常是 SoC/芯片侧事实，或本机已独立读到同值。
- **△ 需本机确认**：兄弟的值/结论只能作为预期；端口前必须做指定的本机只读检查或行为测试。
- **✘ 不能继承**：兄弟没有该数据，或该数据是型号/BIOS/OS/板级特定的；必须本机新证据。

> 表中“本机精确检查”指向 §5 的 M1–M12；M 项给出命令/寄存器/通过标准。

### 2.1 身份与平台

| # | 项 | G83/HR 本机 | G83/HS 兄弟 | 判定 | 理由 | 本机精确检查 | 级别 |
|---:|---|---|---|---|---|---|---|
| 1 | 销售型号 | `dynabook G83/HR` | `dynabook G83/HS` | ✘ | 型号不同；兄弟 `verify_machine()` 固定 product_name，并拒绝其他型号 | M1（SMBIOS Type 1 Product） | L1 |
| 2 | 基板 DMI 字符串 | `A010D/0001`，`Version A0` | `A010D/0001` | ✔（仅“板族字符串”） | `A010D/0001` 是共享 DMI 字符串，不是唯一 PCB 料号；不能据此声称同 PCB revision/贴装 | M1（SMBIOS Type 2 Product/Version） | L1 |
| 3 | Type 1 Version（销售型番） | `A6G9HREAD521` | 仓库未发布 | ✘ | 兄弟没有该字段；即使同板族，选件/市场配置也可能不同 | M1（SMBIOS Type 1 Version） | L1 |
| 4 | Type 1 SKU（VCCI/平台 Part No） | `PCR10N` | 仓库未发布 | ✘ | `PCR10N` 是平台/法规号，不是 PCB 号；兄弟没有可比值 | M1（SMBIOS Type 1 SKU） | L1 |
| 5 | PCB 家族 | `FCRYSY*`（精确 revision 未知） | 公开第三方元数据见 `FCRYSY2`/`FCRYSY4`；仓库本身只写 `A010D` | ✘ | `A010D/0001` ≠ `FCRYSY*`；同型号也有 `FCRYSY2`/`FCRYSY4` 两版，未证明本机是哪一版 | M12（底盖丝印/主板照片；可选） | L3 |
| 6 | BIOS / EC | 8.60（2023-07-19）/ EC 5.20 | 8.90 / EC 5.30（`InternalName` 推断，L2） | ✘ | 版本不同；兄弟 8.90 仍受 E4 影响，不能把 8.90 当修复；本机无 8.90 ACPI/SPI | M1（SMBIOS Type 0；DSDT header） | L1 |
| 7 | DSDT OEM revision / compiler | `0x20230620` / `0x20191018` | `0x20240103` / `0x20191018` | ✘（精确表） | ACPI 表构建不同；兄弟 `verify_machine()` 明确只接受 `0x20240103`。同 compiler 不代表同 AML | M1（DSDT header；`iasl -d`） | L1 |
| 8 | CPU | i7-1165G7（TGL-U，4C/8T） | G83/HS 11 代；仓库未写具体 SKU | △ | 平台族同（TGL-U/PCH-LP），GPIO 映射可继承；兄弟没有精确 CPU SKU，功耗/电源管理结论不能继承 | M1（`CPUInfo.txt` 或 `sysctl machdep.cpu.brand_string`） | L1/L3 |
| 9 | PCH / GPIO 控制器 | 500-series on-package PCH-LP；`INT34C5` | 同 `INT34C5`，`LPCB=0xFD000000`（guard 通过） | ✔ | 同 PCH-LP GPIO 控制器；兄弟 guard 要求并实际使用同一 `INT34C5` 窗口 | M2（`/proc/iomem` / `int34c5-resources.txt`） | L1/L2 |
| 10 | GPIO community base | `0x6A0000`；`0xFD6A0000`；`fd6a0000-fd6affff : INT34C5:00` | `LPCB + 0x006A014C`、`LPCB + 0x006A0AB0`；guard `LPCB==0xFD000000` | ✔ | 同一 community 4 地址映射；兄弟 AML 的硬编码偏移与本机 DSDT 一致 | M2（REVID/PADBAR/INT34C5） | L1 |
| 11 | GPP_E group 映射 | ACPI group14/pin4；GPIO 324；Linux pin 230；EDK2 `0x090E0004` | `GGPE(0x090E0004)==0x6F` guard 通过 | ✔ | Intel TGL-LP pin map + 本机 `GPCL[14]` + 兄弟 guard 三方一致 | M2/M3（`GPCL[14]`、`GNUM`、`GGPE`） | L1 |

### 2.2 Pad 与寄存器

| # | 项 | G83/HR 本机 | G83/HS 兄弟 | 判定 | 理由 | 本机精确检查 | 级别 |
|---:|---|---|---|---|---|---|---|
| 12 | PADBAR / GPCL 偏移 | `PADBAR` E3b-3 raw `0xFD6A000C = 0x700`；`GPCL[14][2]=0xA70`，`[3]=0xBC`，`[4]=0x40`，`[5]=0x014C`，`[6]=0x0140` | AML 硬编码 `0x6A014C`、`0x6A0AB0`；guard 通过 | △ | 地址算术一致，但 `REVID` 本机未读；`PADBAR` 已由 E3b-3 raw 确认 `0x700`；`0xA70` 是 `GPCL[14][2]`，不是 PADBAR 本身 | M2（`0xFD6A0000` REVID；`0xFD6A000C` PADBAR & 0xFFFF==0x700） | L1 DSL / L3 运行时 |
| 13 | `PADCFG0` raw | `0x00080102` | 只公开 `(E4CF & 0x06BE3F00)==0x00080100`；未公开完整 raw | △ | 字段级一致；兄弟 raw 未发布，且本机是单次快照；写入前必须重读 | M3（`0xFD6A0AB0`；掩码 `0x06BE3F00`） | L1 本机 / L2 兄弟 |
| 14 | `PADCFG0` 解码 | PMODE=0（GPIO）、TXDIS=1、RXDIS=0、RXEVCFG=level、RXINV=0、GPIROUTSCI=1、RXSTATE=1 | “level-high GPIO input routed to SCI” | ✔ | 两端都描述为 GPIO input/level/SCI；本机 raw 可逐位复核 | M3（按 §2.2 位表解码） | L1/L2 |
| 15 | `PADCFG1` raw / 解码 | `0x00000030`：INTSEL=48、TERM=0（无 pull）、IOSTERM=0 | 仓库未发布 | ✘ | 兄弟没有 `PADCFG1` 数据；不能假设同 pull/INTSEL；本机已有 L1，但端口前仍需重读 | M3（`0xFD6A0AB4`） | L1 |
| 16 | `GPI_GPE_STS` | `0x00000014`：bit4=1（E4）、bit2=1 | `group_status=0x00000014` | ✔ | 同一 raw 值；bit2 只是 status-only，GEN bit2=0 | M3（`0xFD6A014C`） | L1 |
| 17 | `GPI_GPE_EN` / GEN | `0x00010010`：bit4=1（E4）、bit16=1（E16） | `native_group_enable=0x00010010`；修复后 `0x00010000` | ✔（raw 值） | 同一 raw 值；但“bit16 归属/风险”兄弟未表征（见 #20） | M3（`0xFD6A016C`） | L1 |
| 18 | `HOSTSW_OWN` | `0x00002080`：bit4=0（ACPI/firmware owns） | 仓库未发布 | ✘ | 兄弟没有该值；ACPI 归属是写入 guard 的必要条件，不能由兄弟代替 | M3（`0xFD6A00BC`） | L1 |
| 19 | `PAD_OWN` | `0x00000000`；pin4=0（host domain）；2-bit/4-bit 宽度仍有争议 | 仓库未发布 | ✘ | 兄弟没有该值；本机需读 `0x40/0x44/0x48` 并记录宽度解释 | M3（`0xFD6A0040/44/48`） | L1 |
| 20 | E16（`GPP_E_16`） | `GEN` bit16=1、`STS` bit16=0、`HOSTSW_OWN` bit16=0；`PADCFG0/1`、`PAD_OWN`、`PADCFGLOCK` 未读 | `GEN=0x10010` 同样 bit16=1；未做 E16 表征 | ✘ | E16 是第二个“已使能、未断言”的 pad；兄弟只清 bit4，未证明 E16 不会成为下一源 | M4（E16 pad config/owner/STS/GEN） | L1/L3 |
| 21 | 板级 net | 未知；B3 无 schematic/boardview；`board_signal_identified` 不适用 | 明确 `board_signal_identified=false` | ✘ | 两端都没有 net 名；“同 pad”只是同芯片 ball，不是同板级走线 | M12（boardview/照片/连通性；可选） | L3 |
| 22 | 物理极性/电平 | 配置为 level/active-high/RXINV=0；实际电气极性未证 | 描述为 level-high；实际极性未证 | ✘ | 配置相同不等于板级信号真的高有效；可能是 idle-high 低有效 detect | M6/M12（高频采样 + 连通性） | L3 |

### 2.3 ACPI / GPE

| # | 项 | G83/HR 本机 | G83/HS 兄弟 | 判定 | 理由 | 本机精确检查 | 级别 |
|---:|---|---|---|---|---|---|---|
| 23 | `_L6F` 是否存在 | 存在：`DSDT.dsl:28729-28735` | 存在（README/SSDT 前提） | ✔ | 两端都有 OEM `_L6F`；这是“orphan GPE”机制的前提 | M5（`iasl -d` 本地 DSDT；`grep _L6F`） | L1 |
| 24 | `_L6F` / `AL6F` 方法体 | `_L6F` 调 `AL6F`；`AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2`；`CPRT=0`，`P0L6..P3L6` 不执行；无 E4 | README 说 `_L6F` 分派到 PCIe/PEG GPIO wake 路径；完整 body 未公开 | △ | 同“handler 漏 E4”机制；但兄弟没有公开 DSDT，不能假设字节级相同；本机 wrapper 必须按本机 `AL6F` 构建 | M5（`DSDT.dsl:28729-28735`；`SSDT-5.dsl:2905-2946`） | L1 本机 / L2 兄弟 |
| 25 | `_PRW` / `GPRW` / `PPRW` / `GGPE`（任务称 `GPPR`） | 8 个 `GPRW(GGPE(...),4)`：`PSWP/PSW2/WLWK/WWKP`；`GGPE` 对非 direct group 返回 `0x6F`；C 把 RP03/04/05/08 `_PRW→XPRW`，并把 fallback 改成 `0x69`（#20 仅对这四个改名 `_PRW` 死；其他 `PPRW` 消费者仍可能生效） | 只公开 `GGPE(0x090E0004)==0x6F`；`_PRW`/`GPRW`/`PPRW` 表未公开 | △ | 本机拓扑已 L1；兄弟没有 `_PRW` 数据，不能继承。任何 port 必须重新评估 #20 与 `_PRW` rename 的交互 | M5（`DSDT.dsl:8513-8597,10431-10464,25750-25768`） | L1 本机 / L3 兄弟 |
| 26 | `0x6F` 是共享 2-tier master | 是：`GEI=[2,3,5]`；E 组不在 direct set；`GGPE` fallback `0x6F` | 同一 guard/返回值 | ✔ | Intel EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`；两端一致 | M5（`GGPE`/`GEI`/`GED`） | L1/L2 |
| 27 | `0x6F` 当前 enable/status | `gpe6F` 有计数（Linux ~352/s 派发）；PCH GPE0 raw 未读 | `gpe6F` 129.29/s 派发；PCH GPE0 raw 未读 | △ | 两端都观察到“0x6F 在派发”；但 PCH GPE0 `STS/EN bit7` 没有直接 raw，不能把计数当 register 证明 | M5（`/dev/port` 0x186D/0x187D；或记录不可读） | L2/L3 |
| 28 | PCH GPE0 raw `STS/EN 0x6F` | 未读；F3 推 `0x186D.bit7`/`0x187D.bit7`（FADT `GPE0_BLK=0x1860`） | 未读 | ✘ | 两端都没有直接 raw；兄弟的计数只证明 detect 时 `STS&EN` | M5（`/dev/port` 只读；不要写） | L3 |
| 29 | 风暴速率 | ~352/s（E2/E3；`irq/9-acpi`/`kworker`） | 129.29/s（before）；恢复后 130.55/s | ✘ | 速率是 OS/ACPICA 派发环，不是硬件频率；129 不能外推为 352，反之亦然 | M6（1 kHz 采样 + `gpe6F` 计数） | L1/L2 |
| 30 | E16 作为第二 orphan | `GEN` bit16=1、`STS` bit16=0、`HOSTSW` bit16=0；PADCFG/OWN 未读 | `GEN` 同样 bit16=1；未测试 | ✘ | 兄弟只拥有 bit4，保留 bit16；它没有排除 E16 未来断言；本机必须定性 | M4 | L1/L3 |

> **关于任务里的 `GPPR`：** 本机 DSDT 中没有名为 `GPPR` 的方法/对象。实际链路是
> `_PRW → PPRW → GPRW(GGPE(pad), 4)`；`GGPE` 负责把 group/pin 映射到 GPE 号。
> 兄弟仓库只公开 `GGPE` guard，未公开 `_PRW/PPRW/GPRW` 表。因此本矩阵用
> `_PRW/GPRW/PPRW/GGPE` 行覆盖任务中的 `GPPR`，不把它当作独立寄存器。

### 2.4 电源、唤醒与 macOS

| # | 项 | G83/HR 本机 | G83/HS 兄弟 | 判定 | 理由 | 本机精确检查 | 级别 |
|---:|---|---|---|---|---|---|---|
| 31 | 已验证睡眠模式 | S0ix “Deep Idle” / `S0ixStandby`；`hibernatemode 3`；59 s 测试 | s2idle（`/sys/power/mem_sleep` 选 `[s2idle]`） | ✔（仅“S0ix 已测”） | 两端都只在 S0ix 上验证；这不等于 S3 | M8（`pmset`/`mem_sleep`；S0ix 采样） | L1/L2 |
| 32 | S3 / hibernate | 未测；无 `Wake from Hibernate`；无实际 Standby/Hibernate | 明确 `s3_power_comparison_performed=false` | ✘ | 两端都没有 S3 数据；兄弟的 sleep 结果是 S0ix，不是 S3 | M8（S3 需单独授权） | L4/unknown |
| 33 | Sleep 期间的 6F 策略 | C 全局抑制（`_L6F→XL6F`）；没有启用 mask SSDT | sleep 前 mask 6F，wake 后恢复原 mask；6E 不动 | ✘ | 策略不同；兄弟的“sleep-only mask”不是本机 C 的等价物；不能把它的成功率当 C 的对照 | M8 | L1/L2 |
| 34 | Wake 集 / wake 源 | macOS `Last wake source` 含 0x6F；halt-armed 0x69/0x6D/0x6E；C 去掉 RP03/04/05/08 `_PRW` | 只说明 main EC 0x6E 不动；6F mask 在 sleep 期间；无完整 wake 列表 | ✘ | OS/配置不同；本机 wake 集必须实测，不能从兄弟的 Linux 配置继承 | M8（sleep 后 `pmset -g log`/`gpe6F`/`gpe6E`） | L2/L3 |
| 35 | EC GPE | `_GPE=0x6E` | main EC `0x6E`；`gpe6E` 保持 unmasked | ✔ | 两端 EC GPE 相同；任何修复都不应碰 6E | M8（`gpe6E`/EC `_GPE`） | L1 |
| 36 | macOS / OpenCore | C：`_L6F→XL6F`、RP `_PRW→XPRW`、GGPE fallback 0x6F→0x69、无 GEN0 | 仓库是 Linux-only；无 OpenCore 配置。另有的 G83/HS macOS EFI 只做 `_PRW→XPRW`，无 `_L6F` rename、无 GEN0 | ✘ | 兄弟没有 macOS 实现/验证；其 Linux 用户态 MMIO 服务在 macOS 不可用；GEN0 在 macOS 无公开先例 | M9（test ESP + OpenCore 对照） | L3/L4 |
| 37 | GEN 写语义 / 锁 | 本机未测；`PADCFGLOCK/TX`、REVID 未读 | bit4 在 G83/HS 8.90 Linux 上可写、读回、恢复；只影响 bit4 | △ | 这是“同 PCH 家族可写”的存在性证明，不是本机 8.60/macOS 证明；RW1C/锁未排除 | M10（no-op RMW → 清 bit4 → 读回） | L2 兄弟 / L3 本机 |
| 38 | 失败回滚 | 未测；无 GEN 写失败/锁/部分写演练 | service 有 restore/readback；但没有“写失败/被锁”场景 | ✘ | 兄弟的 restore 不是失败模式证明；失败 B1 可能比 C 更差（有 handler、E4 仍 enabled） | M11（模拟锁/无操作/部分写 + 回滚） | L3 |

---

## 3. 四个“同一”的区分

### 3.1 同 GPP_E4 寄存器值：**是**（有限范围）

| 项 | G83/HR | G83/HS | 是否同 |
|---|---|---|---|
| `GPI_GPE_STS` | `0x14`（bit4+bit2） | `0x14` | ✔ |
| `GPI_GPE_EN` | `0x10010`（bit4+bit16） | `0x10010` | ✔ |
| `PADCFG0` 配置掩码 | `0x00080102 & 0x06BE3F00 = 0x00080100` | 同一 guard 值 `0x00080100` | ✔ |
| `GGPE(0x090E0004)` | `0x6F` | `0x6F` | ✔ |
| `ISME(0x090E0004)` | 1 | 1 | ✔ |
| `PADCFG1` | `0x30` | 未发布 | ? |
| `HOSTSW_OWN` | `0x2080`（bit4=0） | 未发布 | ? |
| `PAD_OWN` | `0` | 未发布 | ? |
| E16 的 PADCFG/OWN | 未读 | 未读 | ? |

**结论：** “同寄存器值”只在 STS/GEN/PADCFG0 掩码/GGPE/ISME 上成立；它是
**芯片侧状态相同**，不是板级相同。`PADCFG1/HOSTSW/PAD_OWN` 兄弟没有公开，不能写成“全同”。

### 3.2 同板级 net：**未知，不能声称**

- 兄弟：`validation/awake-gpp-e4.json:17` 明确 `board_signal_identified: false`。
- 本机：B3 无 schematic/boardview；`13-E3B-COMPREHENSIVE-AUDIT.md` 结论为 physical board net L3/unknown。
- `A010D/0001` 是共享 DMI 字符串，不是 PCB revision；`FCRYSY2`/`FCRYSY4` 也未证明本机是哪一版。
- **同 pad（GPP_E4 球）只证明同芯片引脚，不证明同板级走线、同 absent 选件、同上拉/strap。**

### 3.3 同因果源：**软件机制同，物理源未知**

| 层次 | 结论 | 证据 |
|---|---|---|
| 软件机制 | 同：level-high GPIO input→SCI；`_L6F` 存在但不服务 E4；ACPICA 清 PCH status 后重触发 | 本机 `DSDT.dsl:28729-28735`、`SSDT-5.dsl:2905-2946`；兄弟 `README.md:91` |
| 物理源 | 未知，且两端都未命名 | 本机 B3/13 §5；兄弟 `board_signal_identified:false` |
| 因果强度 | 兄弟的 129→0 证明“清 E4 GEN 足以停该机风暴”；不证明“E4 就是该机风暴的唯一物理源” | `awake-gpp-e4.json:19-28`；兄弟未做 CAGS/源识别 |

**结论：** 可以把“orphan `_L6F` + E4 level SCI”当作同机制；不能把“同一个 absent 设备/strap”
当作同源。A4 的 352/s 与 A1 的 129/s 也不能互推。

### 3.4 同 BIOS/ACPI 表：**否**

| 项 | G83/HR | G83/HS | 含义 |
|---|---|---|---|
| BIOS | 8.60（2023-07-19） | 8.90 | 不同版本 |
| DSDT OEM revision | `0x20230620` | `0x20240103` | 不同构建 |
| Compiler | `INTL 0x20191018` | `INTL 0x20191018` | 同编译器，不代表同 AML |
| `_L6F`/`AL6F` | 本机 L1：只处理 PSWP/WLWK/WWKP/PSW2；`CPRT=0` | 只公开“分派 PCIe/PEG wake”；完整 body 未公开 | 同族，未证明字节级相同 |
| `GPCL[14]` | 本机 `{0x006A0000,0x19,0x0A70,0xBC,0x40,0x014C,0x0140}` | 兄弟 AML 硬编码同一偏移；guard 通过 | 偏移同，表体未公开 |
| `_PRW`/`GGPE` | 本机 8 个 `GPRW(GGPE(...))`；fallback 0x6F；C 改 0x69 | 只公开 `GGPE` guard | 拓扑未证明同 |

**结论：** 兄弟的 `verify_machine()` 把 DSDT revision 固定为 `0x20240103`，这本身就是
“表是版本特定”的强证据；不能用 8.90 的 sibling 结果替代本机 8.60 表。

---

## 4. 兄弟结果 `129.29→0/s` 的迁移边界

### 4.1 可以迁移的部分

| # | 可迁移结论 | 依据 | 迁移后的强度 |
|---:|---|---|---|
| T1 | `GPP_E4` 是 level-high GPIO input→SCI，`STS=0x14`、`GEN=0x10010` | 兄弟 JSON + 本机 raw 同值 | L2（同 PCH/同 pad/同状态） |
| T2 | `_L6F` 存在但不服务 E4，是“orphan GPE” | 兄弟 README + 本机 `_L6F/AL6F` | L2（机制） |
| T3 | 只清 `GPI_GPE_EN` bit4 就能停 6F，且可读回/恢复 | 兄弟 10 s 对照 129.29→0→130.55 | L2（兄弟 Linux） |
| T4 | `GEN` bit4 的 guard（`GGPE==0x6F` + `PADCFG0` 掩码）是可工作的最小 guard | 兄弟 SSDT + 实机 | L2（可作为本机设计参考） |
| T5 | 保留 bit16、只拥有 bit4 的 RMW 模式可执行 | 兄弟 `E4ER` before/after + `awake_repair_group_enable=0x10000` | L2（兄弟） |
| T6 | 6E 应保持 enabled；6F 是共享 master | 兄弟 README + 本机 DSDT/Intel | L1/L2 |

### 4.2 不能迁移的部分

| # | 不能迁移的结论 | 原因 | 本机需要 |
|---:|---|---|---|
| N1 | “G83/HR 也会 129→0/s” | 速率是 OS 环；本机是 352/s；E16/其它源未排除 | M6/M3 |
| N2 | “E4 的物理源就是指纹/触摸/strap” | 兄弟也 `board_signal_identified:false`；本机候选仍是 L3 | M7/M12 |
| N3 | “同 BIOS 表/同 `_L6F` body” | 本机 8.60 `0x20230620` vs 兄弟 8.90 `0x20240103` | M1/M5 |
| N4 | “GEN 在本机 8.60 可写/未锁” | 兄弟只证明 8.90 Linux；本机 `PADCFGLOCK/TX`/RW1C 未测 | M10 |
| N5 | “清 bit4 足够，E16 无害” | 兄弟 `GEN` 也 bit16=1，但未表征 E16；本机 E16 PADCFG/OWN 未读 | M4 |
| N6 | “sleep 安全/不丢 wake” | 兄弟是 sleep 前恢复 bit4、wake 后重贴；不是永久 GEN0；无 S3 | M8/M11 |
| N7 | “macOS 可以执行同样的 AML/维护 enable mask” | 兄弟 Linux-only；无 OpenCore；macOS 无公开 GEN0 | M9 |
| N8 | “失败可回滚” | 兄弟有 restore，但没有锁/无操作/部分写场景 | M11 |
| N9 | “C 可以去掉/换成 GEN0” | 兄弟没有 C；其 sleep-only mask 与 C 不同 | M8/M9 |
| N10 | “8.90 是修复” | 兄弟 8.90 仍受影响；本机无 8.90 ACPI/SPI | M1（仅观测） |

### 4.3 数值本身不可迁移

- 兄弟 `129.29/s`、本机 `352/s` 都是 **OS/ACPICA 派发环速率**，不是硬件信号频率；
  两者相差约 2.7 倍，说明速率由 OS/配置/窗口决定，不能当硬件指标。
- 兄弟的 `C3_ACPI 0.23→50.47%` 是 **该机该 10 s 窗口**的 CPU 空闲改善；不能预测本机
  的功耗/温度收益，也不能证明 Package C10 会改善（兄弟 Package C10 仍为 0%）。
- 兄弟的 S0ix **96.1–99.95%**（物理合盖 96.1%、开盖 idle 99.7%、过夜 99.95%）是
  **sleep-only mask** 的结果，不是 awake GEN0 的结果；不能拿来证明 GEN0 的睡眠行为。

---

## 5. 端口前最低本机证据（M1–M12）

> M1–M5 只读；M6–M8 只读/物理动作；M9–M11 需要配置/写入/重启，**当前不做**，仅列出授权门槛；
> M12 需要拆机/照片/万用表，属可选的根因命名，不是精准掩码的前置条件。

| ID | 证据 | 精确检查 | 通过标准 | 授权 |
|---|---|---|---|---|
| **M1** | 本机身份/BIOS/ACPI 表 | SMBIOS Type 0/1/2；`ACPI/DSDT.dsl:15-21`；DSDT SHA256；`iasl -d` 头 | G83/HR；`A010D/0001`；BIOS 8.60；DSDT `0x20230620`/`0x20191018`；hash `b97a49fa…` | 只读 |
| **M2** | 运行时 GPIO 地址 | `devmem 0xFD6A0000`（REVID）；`0xFD6A000C`（PADBAR）；`GPCL[14]`；`/proc/iomem` 的 `fd6a0000-fd6affff : INT34C5:00` | `PADBAR & 0xFFFF == 0x700`；`GPCL[14][2]=0xA70`、`[5]=0x14C`、`[6]=0x140`；INT34C5 窗口存在 | 只读 |
| **M3** | E4 全寄存器重读 | `0xFD6A0AB0/AB4`；`0xFD6A014C`；`0xFD6A016C`；`0xFD6A00BC`；`0xFD6A0040/44/48`；`0xFD6A0098/9C`；`0xFD6A010C/12C` | `PADCFG0 & 0x06BE3F00 == 0x00080100`；STS bit4=1；GEN bit4=1；HOSTSW bit4=0；PAD_OWN pin4=0；记录 lock/IS/IE | 只读 |
| **M4** | E16 定性 | `0xFD6A0B70/0B74`（E16 PADCFG0/1）；`0xFD6A0044/48`；`0xFD6A00BC` bit16；`0xFD6A014C/16C` bit16；`0xFD6A0098/9C` bit16 | E16 的 PADCFG/owner/STS/GEN；判断它是 ISH_GP_7 还是活 wake；决定 B1a/b/c | 只读 |
| **M5** | PCH GPE0 / GGPE / MISCCFG | `/dev/port` 只读 `0x186D/0x187D`（若允许）；`GGPE(0x090E0004)`；`MISCCFG @0xFD6A0010` | 0x6F STS/EN bit7 与 `gpe6F` 一致；`GGPE=0x6F`；MISCCFG direct 集不含 0xC | 只读 |
| **M6** | level vs latch | ≥1 kHz、10 s 采样 `PADCFG0.RXSTATE`（bit1）、STS bit4、GEN bit4、`gpe6F` | RX 持续 1 → continuous；RX 0/翻转 → latch/edge；与 STS 同步 | 只读 |
| **M7** | 设备交互矩阵 | baseline / 触摸板 / 指纹按压 / SD 插拔 / AC 插拔 / USB-C / lid；观察 E4/`gpe6F` | 无变化 → 静态/strap/absent；有变化 → 该设备是候选源 | 物理动作 |
| **M8** | S0ix/唤醒行为 | 记录 `pmset`/`mem_sleep`、halt-armed GPE；sleep 60 s；醒后读 GEN/STS/`gpe6F`/`gpe6E` | 固件是否重写 GEN；wake 源是否包含 0x6F；6E 是否仍工作；S3 需单独授权 | 只读 + sleep |
| **M9** | macOS 解释器 | test ESP：C vs no-op `_L6F` wrapper；检查 0x6F 是否 enable/dispatch；AML 是否能读写 GEN/读回 | AppleACPIPlatform 行为可复现；wrapper 执行；readback 正确 | 配置/重启，需授权 |
| **M10** | GEN 写语义 | no-op RMW → 读回；清 bit4 → 读回；核对 bit16/其它位；PADCFGLOCK/TX | `0x10010→0x10000`；无锁/RW1C；bit16 保留；其它位不变 | 硬件写，需授权 |
| **M11** | 失败回滚 | 模拟锁/无操作/部分写；确认不会留下“有 handler、E4 仍 enabled” | 可检测失败；可恢复原 GEN；不使系统比 C 更差 | 写入，需授权 |
| **M12** | 板级 net / PCB | 底盖丝印 `FCRYSY?`；主板照片；boardview；万用表 E4↔候选 | 仅用于命名根因；不是掩码的前置条件 | 拆机，需授权 |

### 5.1 推荐顺序

1. **M1–M5（只读）**：先确认“这还是同一台 8.60、同一地址、同一 E4/E16”。
2. **M6–M7（只读/物理）**：确认 level vs latch、是否存在 live device source。
3. **M8（sleep）**：确认 S0ix 下 GEN 不被固件重写、wake 集不丢。
4. **M9（macOS）**：确认 AppleACPIPlatform 是否执行 wrapper、是否维护 enable mask。
5. **M10–M11（写入）**：只有前四步全过、且用户单独授权后才做；先 no-op RMW，再清 bit4。
6. **M12（可选）**：用于回答“E4 到底连什么”，不是精准掩码的必要条件。

> **最小可部署门槛（macOS）**：M1–M9 全部通过 + M10 no-op 读回 + M11 回滚演练。
> 只做 M1–M5 不足以证明 GEN0 在 macOS 可执行；只做 Linux M10 也不足以证明 macOS。

---

## 6. 对精准掩码方案的具体含义

1. **如果目标是 Linux**：兄弟的 guard 模式（`\LPCB`、`GGPE(0x090E0004)==0x6F`、
   `PADCFG0` 掩码、只清 bit4、before/after 读回）可以复用；但地址不要硬编码
   `0xFD6A...`，应使用本机 `\LPCB` 和 `GADR/GGRP/GNMB`，并在 M2/M5 通过后再写。
2. **如果目标是 macOS/OpenCore**：没有公开先例。当前 C 已把 `_L6F` 改名，
   若再加一个 `_L6F` wrapper，等于重新引入 handler/自动 enable 路径；这与 C 的抑制逻辑冲突。
   必须先做 M9 的 C vs wrapper 对照，且用 test ESP，不改内置 ESP。
3. **如果目标是 S3**：兄弟和本机都没有 S3 数据；不要把 S0ix 的 96.1–99.95% 当 S3 证据。
4. **如果目标是“根修复”**：还需要 M12 命名 net；仅 GEN0 是“精准抑制”，不是“根因修复”。
   当前候选（指纹辅助/触摸 detect/智能卡/LTE/strap）仍是 L3。

---

## 7. 来源与行号

### 7.1 本地

| 路径 | 用途 |
|---|---|
| `Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin` | Type 0/1/2：BIOS 8.60、`A6G9HREAD521`、`PCR10N`、`A010D/0001` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:15-21` | OEM `TOSHIB/A010D/0x20230620`；compiler `0x20191018` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:9941,10097-10106` | `GPCL` / `GPCL[14]` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10377-10464` | `GINF/GADR/GNUM/GGPE`；fallback `0x6F` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10791-10850` | `CAGS/ISME` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:28729-28735` | OEM `_L6F` → `AL6F` |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl:2905-2946` | `AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:8513-8597` | `_PRW`/`PPRW`/`GPRW(GGPE(...))` |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:25750-25768` | `GPRW` 方法 |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:78-83` | E4 六个寄存器 raw |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt:41-71` | `LPCB/GEI/CPRT/OSYS/GNVS` |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/int34c5-resources.txt:2-3` | `INT34C5` 窗口 |
| `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/E2E3_SUMMARY.md:14-16,57` | 352/s 三次采样 |
| `E3B-INVESTIGATION/phase3/sources/macos-runtime-note.md:17-25,61-71` | macOS GPE/wake/S0ix |
| `E3B-INVESTIGATION/phase3/A3-board-identity.md` | 身份字段/`PCR10N`/`A010D`/`FCRYSY*` |
| `E3B-INVESTIGATION/13-E3B-COMPREHENSIVE-AUDIT.md` | 机制、E16、B1 阻断项 |
| `E3B-INVESTIGATION/phase3/G3-public-cases.md` | 公开案例与 129.29→0/s |
| `E3B-INVESTIGATION/phase3/C3-sibling-configs.md` | 兄弟配置/候选 |
| `E3B-INVESTIGATION/phase3/F3-intel-pinmap.md` | TGL-LP 寄存器偏移/字段 |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist:730,856,898,937` | C 的 `_PRW`/GGPE/`_L6F` patch |
| `E3B-INVESTIGATION/phase3/sources/g83hs-efi/EFI/OC/config.plist:706,832` | 兄弟 macOS EFI 的 `_PRW` patch（无 `_L6F`/GEN0） |

### 7.2 兄弟仓库（本地克隆）

| 路径 | 用途 |
|---|---|
| `phase4/sources/soimy-dynabook-g83hs-acpi-fix` @ `60c2af9909e46d0d44caf79f14fbec770bb59c2f` | 仓库快照 |
| `.../README.md:5,13,40,91,93` | 机型/BIOS、`_L6F`、GPP_E4、GEN0、sleep |
| `.../acpi/manifest.json:3-10` | product/board/BIOS/DSDT rev/EC GPE |
| `.../fix/gpp_e4_fix.py:35-43` | 机器/DSDT/INT34C5 guard |
| `.../acpi/SSDT-GPPE4.dsl:1,9-27,36-50` | `E4GR/E4PR`、guard、`E4EN` |
| `.../validation/awake-gpp-e4.json:9-28` | STS/GEN/GGPE、129.29→0→130.55、C3 |
| `.../validation/verified.json:110` | `s3_power_comparison_performed=false` |
| `.../prompts/repair.md:13,26` | “different model/BIOS is outside scope”；不要放宽 guard |

### 7.3 公开 URL（访问日期 2026-11-28）

| URL | 用途 |
|---|---|
| `https://github.com/soimy/dynabook-g83hs-acpi-fix` | 兄弟仓库主页 |
| `https://github.com/soimy/dynabook-g83hs-acpi-fix/blob/main/validation/awake-gpp-e4.json` | 原始验证 JSON |
| `https://github.com/soimy/dynabook-g83hs-acpi-fix/blob/main/acpi/SSDT-GPPE4.dsl` | guard/AML |
| `https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi` | G83/HS macOS EFI（仅 `_PRW` 路线） |
| `https://www.mail-archive.com/devel%40edk2.groups.io/msg27348.html` | EDK2 TGL GPIO 定义（兄弟 README 引用） |
| `https://cdrdv2-public.intel.com/631121/631121_TGL%20Datasheet%20Volume1of2%20rev012_PUBLIC.pdf` | TGL 数据手册（兄弟 README 引用） |

---

## 8. 附录：逐项并排 raw

| 寄存器/字段 | G83/HR（L1） | G83/HS（L1/L2） | 备注 |
|---|---|---|---|
| `PADCFG0` | `0x00080102` | `& 0x06BE3F00 == 0x00080100` | 本机多 `RXSTATE=1`；兄弟未公开完整 raw |
| `PADCFG1` | `0x00000030` | 未公开 | INTSEL=48；no pull |
| `GPI_GPE_STS` | `0x00000014` | `0x00000014` | bit4+bit2 |
| `GPI_GPE_EN` | `0x00010010` | `0x00010010` | bit4+bit16 |
| `HOSTSW_OWN` | `0x00002080` | 未公开 | bit4=0 ACPI-owned |
| `PAD_OWN` | `0x00000000` | 未公开 | pin4=0 host domain |
| `GGPE(0x090E0004)` | `0x6F` | `0x6F` | 2-tier master |
| `ISME(0x090E0004)` | 1 | 1 | `STS&GEN` |
| E16 `GEN` | bit16=1 | bit16=1 | 兄弟未表征 |
| E16 `STS` | bit16=0 | 未公开 | 未断言 |
| `LPCB` | `0xFD000000` | `0xFD000000`（guard） | 同 |
| `GEI/GED` | `[2,3,5]/[0,0,0]` | 未公开 | E 组非 direct |
| `CPRT` | 0 | 未公开 | `P0L6..P3L6` 不执行 |
| DSDT OEM rev | `0x20230620` | `0x20240103` | 不同表 |

---

*End of C. Read-only; no hardware/EFI/ACPI/SSDT/BIOS/EC change; no reboot; no execution of the sibling hardware code.*
