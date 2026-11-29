# A — Archive recovery: Phase 1–6 fact base

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> 只读恢复。归档根：`20261129T004558Z/`（下称 `ARCH`）。
> 证据级别：**L1** 原始文件/寄存器/行；**L2** 源码/规格 + 多源；**L3** 本机推断；**L4** 已排除/不支持。
> 路径简写（展开即精确的 archive-relative 路径）：
> `R/` = `ARCH/snapshot/Hackintosh-Diagnostics/`；
> `RAW/` = `R/E3B-INVESTIGATION/phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/`；
> `SD/` = `ARCH/snapshot/SD-gpe-diag/`。
> `ERRATA` = `R/E3B-INVESTIGATION/ERRATA-20261129.md`；未加前缀的 `PHASE5-REPORT.md`/`DECISION-MATRIX.md`/`CANDIDATE-TABLE.md`/`H-independent-redteam.md` 均在 `R/E3B-INVESTIGATION/phase5/`；`PHASE3-REPORT.md`/`PHASE4-REPORT.md` 分别在 `phase3/`/`phase4/`。
> 归档本体：v3，7595 文件；`SHA256SUMS` `b5a3d6ac…`；tar.gz `0d345e99…`；7595/7595 OK（`ARCHIVE-INFO.txt:37-49`）。
> **不存在 Phase-6 技术报告**；Phase 6 只做归档/冻结。冻结规则见 `PROJECT-FROZEN.md:87-90`、`RESUME-HERE.md:309-321`。

## 0. 结论（先给）

1. 归档完整、可校验；E3b-3 数据干净（66/66 + 嵌套清单），不需要重采样或重算哈希。
2. **C 是唯一可部署基线**，config 哈希已在本机档案中直接复核为 `469ccc87…`；B1/Layer 1/2/3 全部 NO-GO。
3. 真正的阻塞是**恢复介质**：没有“可启动且等于 C”的 USB/SD；C 备份只有 `OC/`、无 `EFI/BOOT`。
4. E4 板级网络仍是 **L3/unknown**；E16 是第二个潜在源；5.499 s 暂停的 M1/M2 仍未判定。
5. **不得声称**：板级网络已命名、GEN 可写、C 成本为零。三者分别仍是 L3、L3、L4/不支持。

## 1. 已验证事实表

### 1.1 机器 / 固件

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| 机型/board/BIOS | Dynabook G83/HR；board `A010D/0001` A0；BIOS `Version 8.60` 2023-07-19；SKU `PCR10N`；Type1 Version `A6G9HREAD521` | L1 | `RAW/run/e3b3.txt:29`；`R/RESUME-HERE.md:41-53` |
| EC firmware | `5.20`（SMBIOS Type 0 offset `0x16/0x17` = `05/14`） | L1 | `R/Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin`；`R/E3B-INVESTIGATION/phase3/A3-board-identity.md:56,142` |
| macOS/OC | macOS 26.7.3 (25G342)，Darwin 25.6.0，x86_64；OpenCore 1.0.8；SIP `0x803` | L1（项目记录） | `R/RESUME-HERE.md:49-51` |
| DSDT | SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`；OEM rev `0x20230620` | L1 | `RAW/run/acpi/DSDT`；`RAW/SHA256SUMS.txt`；`R/RESUME-HERE.md:52` |
| BIOS 8.90 | 更新器是 Delphi `CabExecutorEx.exe`，不是固件镜像；无 8.90 DSDT；G83/HS 8.90 仍受影响 | L1 工件 / L2 分析 | `R/E3B-INVESTIGATION/phase3/E3-bios-init.md`；`R/E3B-INVESTIGATION/phase3/PHASE3-REPORT.md:149-166,179-186` |
| 兄弟机型 | G83/HS `soimy/dynabook-g83hs-acpi-fix` @ `60c2af9909e46d0d44caf79f14fbec770bb59c2f`；BIOS 8.90 + Linux；E4 原始值相同，但 DSDT `0x20240103`、BIOS/macOS 不同 | L2 自报 | `R/E3B-INVESTIGATION/phase4/B-soimy-audit.md:87-123`；`R/E3B-INVESTIGATION/phase4/PHASE4-REPORT.md:87-123` |

> EC 注：`RESUME-HERE.md:48` 写“未读取”，E3b-3 probe 也记 `ec_firmware_revision:null`（`RAW/run/e3b3.txt:70`）；但同 BIOS 的 SMBIOS Type 0 原始字节明确是 `5.20`，A3 也如此记录。**以 SMBIOS 原始字节为准，不要把“未读取”当成 EC 未知。**

### 1.2 E4 — GPP_E_4 / GPIO 324

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| 身份 | GPP_E_4；ACPI group 14 / pin 4；GPIO 324；Linux pin 230；native NF1 `SATA_DEVSLP_0`（Intel mux 名，**不是板级网名**） | L1/L2 | `RAW/run/e3b3.txt:53`；`R/E3B-INVESTIGATION/02-GPIO-MAPPING.md:8-19`；`R/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md:9-18` |
| `PADCFG0` | `0x00080102`：`PMODE=0`(GPIO)，`TXDIS=1`，`RXDIS=0`，`RXEVCFG=level`，`RXINV=0`，`ROUTE_SCI=1`，`IOAPIC=0`，`RXSTATE=1` | L1 | `RAW/run/e3b3.txt:53,60`；`R/E3B-INVESTIGATION/phase5/C-gpio-routing-audit.md:100-112` |
| `PADCFG1/2` | `PADCFG1=0x00000030`（`INTSEL=48`，`TERM=0`，RO 默认；**不是 pull**）；`PADCFG2=0` | L1 | `RAW/run/e3b3.txt:53`；`R/RESUME-HERE.md:70` |
| 归属 / 锁 | `HOSTSW_OWN=0x00002080`，bit4=0 → ACPI；`PAD_OWN=0` → host domain（不是 ACPI ownership）；`PADCFGLOCK=0x00C2FF6F`，bit4=0；`PADCFGLOCKTX=0x0003F3F4`，bit4=1（只锁 `GPIOTxState`） | L1 | `RAW/run/e3b3.txt:50,60`；`R/RESUME-HERE.md:72-75` |
| GPE 子门 | `GPI_GPE_STS=0x00000014`（bit4=1；bit2 也=1，status-only）；`GPI_GPE_EN=0x00010010`（bit4=1，bit16=E16=1） | L1 | `RAW/run/e3b3.txt:54,60`；`R/E3B-INVESTIGATION/phase5/C-gpio-routing-audit.md:108-109` |
| 电平 | 20 Hz × 30 s，599/599 `RX=1`，零变化；**只能说“采样高”，不是 DC 证明**；STS 是 RW/1C 粘滞位 | L1（限定） | `RAW/run/samples/sample-baseline.csv:2-600`；`R/E3B-INVESTIGATION/ERRATA-20261129.md:17` |
| AML 清除范围 | `_L6F`（`DSDT.dsl:28729`）→ `AL6F`（`SSDT-5.dsl:2905`），只处理 `PSWP/WLWK/WWKP/PSW2`；`CPRT=0`；无 E4 分支；`CAGS` 不处理 group 14。**只覆盖捕获的静态 AML，不排除 runtime/SMM/EC** | L1/L2（scope-limited） | `R/Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:28729-28745`；`SSDT-5.dsl:2905-2946`；`R/E3B-INVESTIGATION/phase5/B-gpe-pause-analysis.md:166` |
| GEN 可写性 | `PADCFGLOCK.bit4=0` → **未被该锁锁定**；但无写/读回测试，SMM 可能 trap/重锁 → **GEN 可写仍是 L3** | L1 + L3 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:189-194`；`DECISION-MATRIX.md:27` |

### 1.3 E16 — GPP_E_16 / GPIO 336

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| 身份 | GPP_E_16；pin 16；GPIO 336；Linux pin 242；native `ISH_GP_7`（Intel 名，**不是板级网名**） | L1/L2 | `RAW/run/e3b3.txt:53`；`R/E3B-INVESTIGATION/ERRATA-20261129.md:14` |
| `PADCFG0` | `0x02080100`：`PMODE=0`，`TXDIS=1`，`RXDIS=0`，`RXEVCFG=edge`，`RXINV=0`，`ROUTE_SCI=1`，`RXSTATE=0` | L1 | `RAW/run/e3b3.txt:53,60` |
| `PADCFG1/归属/锁` | `PADCFG1=0x3C`（IRQ 60，RO）；`HOSTSW_OWN.bit16=0`；`PAD_OWN=0`；`PADCFGLOCK.bit16=0`；`PADCFGLOCKTX.bit16=1` | L1 | `RAW/run/e3b3.txt:53,60`；`R/E3B-INVESTIGATION/phase5/C-gpio-routing-audit.md:180-181` |
| STS / GEN / handler | `GPI_GPE_STS.bit16=0`；`GPI_GPE_EN.bit16=1`；`_L6F/AL6F` 不处理它 | L1 | `RAW/run/e3b3.txt:53,54` |
| 风险 | edge + RW/1C 粘滞 + `GEN16=1` → 一旦 0x6F 可派发，**一个边沿就能锁存并持续拉高共享 0x6F**；`STS=0` 只说明“这次 boot 还没边沿” | L2 机制 / L3 本地 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:149-165` |
| 处置 | **不要 mask E16**；它是控制量（“E16 有没有边沿”是实验判据）。B1/Layer 2 前必须定性或书面接受 | L2 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:159-165`；`R/RESUME-HERE.md:149-150` |

### 1.4 GPIO / PCH 地址与路由

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| 基址链 | `LPCB=0xFD000000`；GPIO community `LPCB+0x6A0000`；`PADBAR=0x700`；GPP_E PADCFG `0xA70` | L1/L2 | `R/E3B-INVESTIGATION/02-GPIO-MAPPING.md:13,48-60`；`R/Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10097-10106` |
| 精确地址 | E4 `PADCFG0=0xFD6A0AB0`；`GPI_GPE_STS=0xFD6A014C`；`GPI_GPE_EN=0xFD6A016C`；`PADCFGLOCK=0xFD6A0098`；`MISCCFG=0xFD6A0010` | L1 | `RAW/run/e3b3.txt:50`；`R/E3B-INVESTIGATION/02-GPIO-MAPPING.md:51-55` |
| `MISCCFG` | `0x0E0432FB`：`GPE0_DW0/1/2=2/3/4`；`contains_0xC=false` | L1/L2 | `RAW/run/e3b3.txt:50`；`R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:113-126` |
| PCH GPE0 | `FACP.GPE0_BLK=0x1860`、`LEN=0x20`；GPE `0x6F` = offset `0x0D` bit7 → **STS `0x186D` / EN `0x187D`** | L1/L2 | `R/Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl:39,45`；`R/E3B-INVESTIGATION/phase5/B-gpe-pause-analysis.md:90-109` |
| 2-tier | `0x6F` 是 Intel **2-tier master GPE**；GPP_E（group 14）不在 direct `(GEI,GED)` 集合 → 走 GPIO 2-tier OR；E4 是共享 0x6F 的一个输入，不自动等于“唯一源” | L2 | `R/E3B-INVESTIGATION/02-GPIO-MAPPING.md:64-69`；`R/E3B-INVESTIGATION/phase5/B-gpe-pause-analysis.md:132` |
| AML vs 硬件 | `GGPE` 的 `Return(0x6F)` 是 **AML fallback 常量**（`DSDT.dsl:10440`），只用于 `_PRW` 的 GPE number，**不是硬件路由证据**；两者相等只是固件约定 | L1 | `R/Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10431-10464`；`R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:135-143` |

> `MISCCFG DW2=4` vs `GEI2=5` **不是已证矛盾**：跨 boot、跨编号空间、PMC `GPIO_CFG.DW2` 未读；E4/E16 对两个集合都走 tier-2 0x6F（`PHASE5-REPORT.md:111-143`）。

### 1.5 方案 C：组成、哈希、效果、代价

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| config SHA256 | **`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`**（本机档案直接复核） | L1 | `R/Backups/stable-hardmask-20261127-1938/OC/config.plist`；`.../SHA256SUMS:175` |
| Patch #16–#19 | **0-based Patch 数组索引 16–19**（1-based 列表为 #17–#20）：RP03/04/05/08 `_PRW→XPRW`；配对 `SSDT-G83-RPWAKE.aml` Enabled | L1 | `R/Backups/stable-hardmask-20261127-1938/OC/config.plist:730,772,814,856`；`R/RESUME-HERE.md:170` |
| Patch #20 | 0-based 索引 20：`GGPE` fallback `Return(0x6F)→Return(0x69)`；Enabled；**不是 per-call**，仍影响其它调用 `GGPE` 的 `PPRW` | L1 | `R/Backups/stable-hardmask-20261127-1938/OC/config.plist:898-905`；`R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:289` |
| Patch #21 | 0-based 索引 21：`_L6F→XL6F`；Enabled；**不定义任何 `_L6F` handler**；`SSDT-G83-L6FHPME/L6FMASK/GPEMASK` 均 Disabled | L1 | `R/Backups/stable-hardmask-20261127-1938/OC/config.plist:937-944`；同文件 ACPI/Add 条目 |
| Boot-arg / S0ix | `-s0ixecwake` 在 boot-args；S0ixStandby 相关配置 | L1 | `R/Backups/stable-hardmask-20261127-1938/OC/config.plist:2092` |
| 效果 | 0x6F 风暴消失（用户观测）；`GpeLastDispatched=110`=0x6E；`acpi-wake-gpe` 无 0x6F | L1 观测 | `R/PROJECT-FROZEN.md:19`；`R/RESUME-HERE.md:179`；`R/E3B-INVESTIGATION/phase3/sources/macos-gpe-runtime.txt:1` |
| 机制 | ACPICA 只 auto-enable 带 `_Lxx/_Exx` 的 GPE；无 `_L6F` → 0x6F 不被使能。**这是移除派发，不是修好源** | L2 | `R/RESUME-HERE.md:180`；`R/E3B-INVESTIGATION/phase4/D-macos-precise-mask.md` |
| 代价 | RP03/04/05/08 失去 `_PRW` 唤醒；`_L6F` 是社区 TB4 热插拔路径；TB4/Wi-Fi/WWAN 唤醒、睡眠功耗、Wi-Fi 稳定性**未测**；“C 成本为零”是 **L4/不支持** | L2/L3；零成本 L4 | `R/RESUME-HERE.md:182-189`；`R/E3B-INVESTIGATION/phase4/PHASE4-REPORT.md:16-23,240-254`；`R/PROJECT-FROZEN.md:20-21` |

> 编号陷阱：项目里的 `#16–#21` 是 **0-based Patch 数组索引**；在 XML/`plutil` 的 1-based 列表里它们是 **#17–#22**。引用时写清“0-based”，否则会数错一位。

### 1.6 5.499 s 暂停（E3b-3）

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| 冻结区间 | 最后一次递增 `t=29.843` / `23:35:31.671654`（177214→177227）；之后到 PCH 结束 `23:35:37.171075` 恒为 177227；**5.499421 s**（报告括号 5.449–5.550 s） | L1 | `RAW/run/samples/sample-baseline.csv:596-600`；`RAW/run/samples/sample-pch.csv:101` |
| 同一窗口 | E4 `rx=1`、`sts4=1`、`gen4=1`、`padcfg0=0x00080102` 不变（100/100）；PCH `STS=1`、`EN=0`；`sts_byte=0x80`、`en_byte=0x62`；`gpe6E`/`sci` 各 +105（21.1/s） | L1 | `RAW/run/samples/sample-pch.csv:2-101`；`R/E3B-INVESTIGATION/phase5/B-gpe-pause-analysis.md:68-79` |
| 判定 | **状态 B：E4 仍 asserted、community `EN4=1`、PCH `EN7=0`、count=0**；A（源停止）与 C（采样伪影）排除 | L1/L2 | `R/E3B-INVESTIGATION/phase5/B-gpe-pause-analysis.md:15,31-35` |
| 机制 | **M2（首选）**：GPE runtime enable reference 降到 0；**M1（备选）**：`kacpid_wq` 单线程派发延迟。E3b-3 CSV **没有存 sysfs flags** → 未判定 | L2 源码 / L3 本机 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:86-91` |
| SD 混杂 | CSV 写在 `/mnt/sd`；SD 读卡器 RTL522A @ RP08，其 `_PRW` 经 `GGPE` fallback 正好到 0x6F。E2E3 已证明 SD **不是源**；但“SD 写→runtime PM→`disable_gpe(0x6F)`”仍是 **L3 enabler 候选**，不能排除 | L3 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:93-103`；`SD/e2e3-20261128-082059/E2E3_SUMMARY.md:20` |
| 不是正常窗 | 正常 dispatch 窗口 **2.6–2.8 ms**；5.5 s ≈ **2000×**，量级上排除“正常 ACPICA window” | L2 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:82-84` |
| 实验判据 | 未来必须同 boot 记 `gpe6F` flags、dmesg、`rtsx` runtime PM；日志写 **tmpfs/内盘，不写 SD**；成功必须是 **community `EN4=0` 且 PCH `EN7=1`** | L2 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:105-107,201-205` |

### 1.7 指纹身份

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| USB 设备 | Synaptics `06CB:00D4`；USB 2.0 Full-Speed 12 Mb/s；Vendor Specific Class；1 interface / 3 endpoints / no HID；macOS 可枚举但无 driver | L1 | `RAW/run/capture/usb-06cb_00d4.txt:2-39`；`R/E3B-INVESTIGATION/phase4/A-fingerprint.md:16-25` |
| 端口 | xHCI `00:14.0`（`8086:A0ED`）HS07 / port 7；`IOUSBHostDevice@14700000` | L1 | `R/E3B-INVESTIGATION/phase4/A-fingerprint.md:16-17,109-120` |
| ACPI 路径 | `FPNT` 是另一条 **SPI1** 指纹路径；`FPTT=0` / `FPNT._STA=0` 只关闭 SPI 路径；`GFPI=GPP_E_3`，`GFPS` 是 output，`FPNT` 无 `_PRW/_DSM` | L1/L2 | `R/E3B-INVESTIGATION/phase4/A-fingerprint.md:497`；`R/E3B-INVESTIGATION/phase3/PHASE3-REPORT.md:265-272` |
| 与 E4 的关系 | E4 **不是**指纹 data IRQ/reset/power（L4）；“指纹 FFC detect/wake sideband”只是 **L3 weak**，且 E4 持续高与低有效 detect 方向矛盾 | L3/L4 | `R/E3B-INVESTIGATION/phase4/PHASE4-REPORT.md:20-23,74-81`；`R/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md:25` |

> “WBDI”是 L2/L3 标签；USB descriptor 本身只证明 vendor-specific fingerprint device，不证明 WBDI 协议（`H-independent-redteam.md:446`）。

### 1.8 物理网络状态

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| 总结 | **没有命名任何 E4 板级网络**；无公开可验证 schematic/boardview for `PCR10N/A010D/FCRYSY`；官方手册只到 connector/FRU 级 | L3/unknown | `R/E3B-INVESTIGATION/phase3/B3-schematic-boardview.md:12-19`；`R/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md:34-35` |
| 候选排序 | 触摸屏 detect `TPNLDT-P3N`（形态最强；`TPLT=0` 无触摸屏）≈ 指纹 FFC detect/wake（弱）> 智能卡 detect `SCRMDL-P3N`/CN2170 > SATA 残留/strap > board strap/NC > 摄像头 > LTE/WWAN > TB4 sideband | 全 L3 | `R/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md:24-32` |
| 观测等价类 | D1/D2/D3/D5/D6 都预测“稳定高”；继续 20 Hz 采样只会重复“高”；打破等价类只能靠 boardview/FFC pinout/continuity/同 SKU presence-absence | L2/L3 | `R/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md:34-35`；`R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:173-177` |
| 已排除（L4） | 触摸板 IRQ `GPDI=GPP_B_20`；TPL1 IRQ `GPLI=GPP_E_17` / reset `GPLR=GPP_E_6`；BT/WWAN/SD/EC/lid/AC/ USB-C PD；ACPI 指纹 IRQ `GFPI=GPP_E_3`；native SATA DEVSLP0 正在使用 | L4 | `R/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md:39-45`；`R/E3B-INVESTIGATION/phase3/PHASE3-REPORT.md:284-300` |

> **不要**把 `SATA_DEVSLP_0` 或 `ISH_GP_7` 当成板级网名；它们是 Intel native mux 名。E4 当前 `PMODE=0` GPIO 输入，native DEVSLP0 是 PCH 输出、方向相反（`ERRATA-20261129.md:15`）。

### 1.9 恢复介质状态

| 事实 | 值 | 级别 | 出处 |
|---|---|---|---|
| C 备份 | `R/Backups/stable-hardmask-20261127-1938/`：只有 `OC/`，**没有 `EFI/BOOT/BOOTx64.efi`**；`config.plist` = `469ccc87…`；另有 `config.before-tahoe.plist`（**不是**活动配置） | L1（本机档案复核） | `R/Backups/stable-hardmask-20261127-1938/OC/`；`R/Backups/stable-hardmask-20261127-1938/SHA256SUMS:175` |
| pre-C 备份 | `SD_OPENCORE_EFI/OC/config.plist` = `92ce1a52…`；`PHONE_EFI/OC/config.plist` = `81770ca8…`；均非 C | L1（本机档案复核） | `R/Backups/20261126-2345/SD_OPENCORE_EFI/OC/config.plist`；`.../PHONE_EFI/OC/config.plist` |
| SD 启动 EFI | 报告为 pre-C `92ce1a52…`；只有 #16–#19，无 #20/#21；`PC711ProbeForce` 启用；WhateverXe 混合包；boot-args 无 `-s0ixecwake` | L1 报告（SD EFI 未入档，不能在本档案内复核） | `R/RESUME-HERE.md:221-229`；`R/E3B-INVESTIGATION/phase5/G-recovery-rollback-plan.md:20,161` |
| 内盘 ESP | `disk0s1` 当时不能只读挂载 → “内盘跑 C”只有历史哈希记录，没有当前可复核镜像 | L1 报告 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:250-252` |
| 缺口 | 没有 USB test ESP、没有 NVRAM/boot-order 快照、没有回滚演练；**C 可恢复性最高 R1-** | L1/L2 | `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:249-256`；`R/RESUME-HERE.md:228-229` |
| 归档本体 | **不是可启动 C 介质**；只是研究材料 | L1 | `ARCHIVE-INFO.txt:62`；`PROJECT-FROZEN.md:67-69` |
| P0 组装 | `BOOTx64.efi` `d0163dfbe5d2ea46aececd7d7349acfa5b75dfed2993e8489816f3dda71914c8` + `OpenCore.efi` `9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4` + config `469ccc87…`；双介质 + N1–N6 演练 | L2 计划 | `R/E3B-INVESTIGATION/phase5/NEXT-ACTION.md:23-35,69-78` |

## 2. 历史错误 / 更正（ERRATA + RESUME §13 全覆盖）

> 状态取自原文；`PIN-IDENTITY.md` 原文保留以维持 66/66 清单，引用时必须同时引用 ERRATA。

| # | 错误/过时结论 | 状态 | 更正 | 出处 |
|---|---|---|---|---|
| 1 | “根因 = GGPE fallback → PCIe PME 风暴” | **错** | #20 打了但风暴不变；真正是 E4 orphan GPIO GPE | `R/RESUME-HERE.md:277`；`ERRATA:26` |
| 2 | `GPDI=g14p4`（触摸板 IRQ 猜成 E4） | **错** | `GPDI=GPP_B_20` | `R/RESUME-HERE.md:278`；`ERRATA:27` |
| 3 | C2 用 tag `0x8E` 解析 AML GPIO 描述符 | **错** | 正确 tag `0x8C`；H3 重解析 25 个描述符，无静态 324 | `R/RESUME-HERE.md:279`；`ERRATA:28` |
| 4 | `PADCFG1=0x30` 当成 pull | **错** | 是 `INTSEL=48`（RO 默认） | `R/RESUME-HERE.md:280`；`ERRATA:29` |
| 5 | `PAD_OWN=0` 当成 ACPI ownership | **错** | host domain；ACPI ownership 看 `HOSTSW_OWN.bit4=0` | `R/RESUME-HERE.md:281`；`ERRATA:30` |
| 6 | `usb_candidate_bound=true` 当成指纹驱动已绑定 | **错** | 通用 `usb` 设备驱动；接口 `driver=null`、`lsusb -t` `[none]` | `R/RESUME-HERE.md:282`；`ERRATA:31` |
| 7 | `SATA_DEVSLP_0` 当成板级功能名 | **错** | Intel native mux 名；E4 当前 `PMODE=0` GPIO；板级网仍 L3 | `R/RESUME-HERE.md:283`；`ERRATA:15` |
| 8 | E16 的“平台信号名 见上” | **措辞错** | 应为 `ISH_GP_7`（仍是 native 名，不是板级网名） | `R/RESUME-HERE.md:284`；`ERRATA:14` |
| 9 | `PIN-IDENTITY` 的 “GPE EN 0x6F bit=1” | **混用** | 那是 GPIO `GPI_GPE_EN.bit4`；PCH `GPE0_EN.0x6F` 在暂停窗是 0 | `R/RESUME-HERE.md:285`；`ERRATA:16` |
| 10 | “599/599 RX=1 = 持续高/DC” | **过强** | 20 Hz 对 2.77 ms 派发周期是 18× 欠采样；只能说“采样高” | `R/RESUME-HERE.md:286`；`ERRATA:17` |
| 11 | “5 s 是正常 ACPICA dispatch window” | **错** | 正常窗 2.6–2.8 ms；5.5 s ≈ 2000× | `R/RESUME-HERE.md:287`；`ERRATA:33` |
| 12 | “≥7.3 s” / “2.2 s gap” | **算错** | 5.499421 s；gap 0.377158 s | `R/RESUME-HERE.md:288`；`ERRATA:34` |
| 13 | “10 s 复测 Δ3632” | **无原始文件** | 只在 DSH 口述；probe 无该阶段 | `R/RESUME-HERE.md:289`；`ERRATA:35` |
| 14 | “MISCCFG dw2=4 vs GEI2=5 是矛盾” | **不成立** | 字段真实（Vol2 p.1106）；但跨 boot、跨编号、`GPIO_CFG.DW2` 未读 | `R/RESUME-HERE.md:290`；`ERRATA:36` |
| 15 | “MISCCFG 是脚本伪解码” | **也错** | 字段布局是 Intel 定义；错的是比较 | `R/RESUME-HERE.md:291` |
| 16 | `GEI2=5 = GPP_S`（F3） | **不成立** | `GPCL[5]=0x006C0000` 17 pads；LP GPP_S 是 `GPCL[6]=0x006D0000` 8 pads | `R/RESUME-HERE.md:292`；`ERRATA:37` |
| 17 | “PADCFGLOCK 不锁 GEN” | **不准确** | Intel p.1110 明说 `PADCFGLOCK=1` 会锁 `GPI_GPE_EN`；本机 bit4=0 只是“没锁” | `R/RESUME-HERE.md:293`；`ERRATA:38` |
| 18 | “VOID 指纹 run 是机器状态” | **人工标签** | VOID JSON 的 `outdir` 仍指向 `fingerprint/`；两运行统计等价 | `R/RESUME-HERE.md:294`；`ERRATA:41` |
| 19 | “正式 300 样本按压” | **无 marker** | `--markers` 只打印到 stdout；结论应为 inconclusive | `R/RESUME-HERE.md:295` |
| 20 | `SSDT-G83-GEN0.dsl`（PSW2） | **过时/回归风险** | 目标错（PSW2），且会重新定义 `_L6F`；禁止安装 | `R/RESUME-HERE.md:296`；`ERRATA:39` |
| 21 | #20 “dead code” | **不准确** | 对四个改名 `_PRW` 是死的；其它 `PPRW` 仍调用 `GGPE`，#20 仍影响它们 | `R/RESUME-HERE.md:297`；`ERRATA:40` |
| 22 | 2×15 s 指纹按压 | **超授权** | 授权是可选 1 次；无写操作，但已记录 | `R/RESUME-HERE.md:298`；`ERRATA:42` |
| 23 | `run/acpi/acpi-tables.sha256` 8 条路径失效 | **清单问题** | 哈希逐条相同，数据完好 | `R/RESUME-HERE.md:299` |
| 24 | SANV 解析失败仍作 GNVS 断言 | **需限定** | E3b-3 `SANV: SKIP`；`GEI` 值来自 E3b-2 另一 boot | `R/RESUME-HERE.md:300` |
| 25 | “352–363/s” 当成信号频率 | **措辞过强（L4）** | 它是 OS/ACPICA **派发环速率**，不是信号频率 | `ERRATA:18`；`R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md:345-360` |
| 26 | “没有任何代码清除其状态” | **措辞过强（L4）** | 只覆盖捕获的静态 AML；不排除 runtime/SMM/EC consumer | `ERRATA:18`；`R/E3B-INVESTIGATION/06-ROOT-CAUSE-AUDIT.md:1` |

> E-1 另标记 `PIN-IDENTITY.md` 的具体行：`30`（E16“见上”）、`41/52`（SATA_DEVSLP 板级名）、`22`（GEN/EN 混用）、`16`（599/599 持续高）、`45/46`（352–363/s / 没有代码清除）。原文未改，见 `ERRATA-20261129.md:8-20`。

## 3. 安全门（G1–G11 + 冻结/Phase-6 规则）

### 3.1 G1–G11（`DECISION-MATRIX.md:21-34`）

| 门 | 要求 | 冻结时状态 | 写/部署前必须为真 |
|---|---|---|---|
| G1 | E3b-3 数据完整、可复算 | **PASS**（66/66、44/44、3/3、2/2、VOID 3/3） | 保持；任何新数据另立清单 |
| G2 | 因果链 L2（E4→tier-2→0x6F→SCI→`_L6F`） | **PASS（机制）**；本地“唯一源”仍 L3 | 机制可引用；不得升级为“唯一物理源” |
| G3 | 5.5 s 暂停机制闭合（M1/M2） | **FAIL**（无 flags/dmesg；SD 写混杂） | 同 boot `gpe6F` flags、dmesg、`rtsx` PM；tmpfs 输出 |
| G4 | GEN 写语义/锁（本机 8.60） | **FAIL**（未锁但未写测；SMM 未知） | T4a no-op + readback；证明无 trap/部分写 |
| G5 | 32-bit RMW 保留 E16 | **FAIL**（`EN=0x10010`；无非原子窗口分析） | 证明 bit16 保留、无竞态窗口 |
| G6 | 0x6F 源清单完整 | **FAIL**（只扫 GPP_E dword0；E16/其它 group 未扫） | 全 group 扫描 + E16 + 同 boot 路由 |
| G7 | E16 定性或书面接受 | **FAIL**（edge + sticky + `GEN=1` + 无 handler） | owner/用途/边沿行为；或书面接受；**不要 mask** |
| G8 | 可启动、哈希可验证的 C 介质 | **FAIL**（SD pre-C；C 备份无 BOOT；内盘 ESP 不可只读挂载） | 双介质完整 C ESP；config `469ccc87…`；静态校验 |
| G9 | USB test ESP + 回滚演练 | **FAIL**（不存在；D1–D8 未执行） | N1–N6 全过；NVRAM/boot-order 快照 |
| G10 | macOS 执行/S0ix 重写 | **FAIL**（`_INI` 顺序 L2/Apple 调用点 L3；S0ix 未测） | macOS 只读 `_INI` 证据；S0ix resume GEN 读回 |
| G11 | C 成本（TB4/Wi-Fi/WWAN/sleep power） | **FAIL（未测）** | 功能测试或用户书面接受；不得写“零成本” |

### 3.2 任何写/部署前的硬规则

1. **书面、逐项重新授权**；冻结状态不构成授权（`PROJECT-FROZEN.md:87-90`；`RESUME-HERE.md:309-321`）。
2. **G8/G9 先行**：先做可启动 C USB（双介质）+ USB test ESP + 一次回滚演练；N1–N6 全过才谈 T4a/GEN0/Layer（`NEXT-ACTION.md:69-78`）。
3. **G3–G7、G10–G11 全过**才允许任何 GEN0/T4a/Layer 写；G1/G2 只是事实基础，不授权写（`DECISION-MATRIX.md:38-47`）。
4. **Layer 1 专项**：config 仍 `469ccc87…`；#16–#21 未漂移；`_L6F` 不存在；命名空间无 `E4MK/E4G0/E4RS` 冲突；`iasl` 编译/反汇编 diff 只多预期节点；`PADCFG0` 身份 guard；失败只写 `E4RS`、不重试、不碰 PCH EN；完整 ESP + test ESP + 回滚（`PHASE5-REPORT.md:222-232`）。
5. **Layer 2 前置**：Layer 1 实测通过；E16 定性；#20 对每个 `PPRW` 逐项追踪；S0ix 测试；用户书面接受 E4（及可能 E16）wake 损失（`PHASE5-REPORT.md:213-215`；`RESUME-HERE.md:212-215`）。
6. **否决条件（出现即停）**：DSDT/INT34C5 不匹配；目标读 `0xFFFFFFFF` 且无第二方法；发现 E4 的 ACPI/驱动 consumer；E16 成为 live wake；GEN 写被锁/无效/部分写；S0ix resume 重写且无法重清；GEN4=0 后风暴仍继续；E16/其它位写后变化；回滚介质未验证（`DECISION_MATRIX.md:49-55`）。
7. **冻结/归档规则**：不改 archive 或 frozen live project；不写 EFI/ACPI/BIOS/EC/NVRAM；不装 SSDT/kext；不创建/格式化启动介质；不重启/进 Linux/睡眠测试；不 mask E16；不恢复 `_L6F`；不删 #20 而不追踪 `PPRW`；不绕过 sibling Python guard；不上传凭据（`RESUME-HERE.md:309-321`；`ARCHIVE-INFO.txt:58-63`）。

## 4. 文件索引（25–40 个最有用的文件）

| 路径（archive-relative；前缀见文首） | 内容 | 证据/级别 |
|---|---|---|
| `RAW/run/e3b3.txt` + `RAW/run/e3b3.json` | E3b-3 人读全文 + 机器对象：identity、E4/E16、sweep、baseline/PCH、fingerprint | L1 原始 |
| `RAW/run/samples/sample-baseline.csv` | 599×20 Hz：E4 `rx/sts4/gen4`、`gpe6F`；冻结 onset 在 `:597` | L1 原始 |
| `RAW/run/samples/sample-pch.csv` | 100×50 ms：`0x186D/0x187D`；`STS=1/EN=0`、`en_byte=0x62` | L1 原始 |
| `RAW/fingerprint/samples/sample-fingerprint.csv` + `RAW/fingerprint-VOID-markers-not-visible/…` | 正式 300 样本（无 marker）+ VOID run；统计等价，不用于按压结论 | L1 数据；结论 L4 |
| `RAW/PIN-IDENTITY.md` | DSH 的 E4/E16 身份摘要；含 5 处错误 + 2 处措辞 | L4 历史（必须配 ERRATA） |
| `RAW/run/capture/usb-06cb_00d4.txt` | 指纹 USB descriptor：`06CB:00D4`、FS、3 endpoints、interface 无 driver | L1 原始 |
| `RAW/capture/pinctrl-INT34C5-00-pins.txt` | pin 230/242 的 PADCFG、`[LOCKED tx, ACPI]` | L1 补充 |
| `RAW/run/acpi/FACP` + `RAW/run/acpi/DSDT` | GPE0 block `0x1860/0x20`；DSDT 原始（hash `b97a49fa…`） | L1 原始 |
| `RAW/SHA256SUMS.txt` | E3b-3 66 文件主清单 | L1 完整性 |
| `R/Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `GGPE:10431-10464`、`GPCL[14]:10097-10106`、`_L6F:28729` | L1 源 |
| `R/Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl` | `AL6F:2905-2946`：只处理 PSWP/WLWK/WWKP/PSW2 | L1 源 |
| `R/Captures/SysReport-20261127-0451/SMBIOS/DataV3.bin` | SMBIOS Type 0：EC 5.20；BIOS 8.60 | L1 原始 |
| `R/Backups/stable-hardmask-20261127-1938/OC/config.plist` + `.../SHA256SUMS` + `.../OC/OpenCore.efi` | C 的活动 config（`469ccc87…`）、清单、OC 1.0.8 binary（`9ef21f9d…`） | L1 工件 |
| `R/Backups/20261126-2345/PHONE_EFI/BOOT/BOOTx64.efi` | P0 所需 BOOTx64（`d0163dfb…`） | L1 工件 |
| `R/BIOS/v890/bios_v890.exe` + `R/BIOS/v890/res_1_1_15070384.bin` | 8.90 Delphi 更新器 + CAB 载荷；不是固件镜像 | L1 工件 / L2 分析 |
| `R/E3B-INVESTIGATION/phase4/scripts/e3b3_readonly_probe.py` | 1885 行只读探针；F PASS，作者标 UNAUDITED；**未授权执行** | L2 设计 |
| `R/E3B-INVESTIGATION/scripts/e3b2_readonly_probe.py` + `SD/gpe_sampler.py` + `SD/gpe_e2_three_phase.sh` | 早期 E3b-2 / 采样 / E2E3 三阶段脚本 | L2 设计 |
| `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md` | **最终合成**：十问、A–H 裁定、因果链、决定 | L2 合成（底层 L1） |
| `R/E3B-INVESTIGATION/phase5/DECISION-MATRIX.md` | 路线×能力、G1–G11、否决条件 | L2 |
| `R/E3B-INVESTIGATION/phase5/CANDIDATE-TABLE.md` | 物理候选 D1–D9、排除项、修复路线 | L3 候选 |
| `R/E3B-INVESTIGATION/phase5/NEXT-ACTION.md` | P0 可启动 C USB 的组装/步骤/N1–N6 | L2 计划 |
| `R/E3B-INVESTIGATION/phase4/PHASE4-REPORT.md` | 指纹、G83/HS 审计、兼容矩阵、macOS 分层、红队合成 | L2 合成 |
| `R/E3B-INVESTIGATION/phase3/PHASE3-REPORT.md` | 板型、BIOS 8.90、public cases、Stage 0、候选 | L2 合成 |
| `R/E3B-INVESTIGATION/00-EXECUTIVE-SUMMARY.md` + `01-EVIDENCE-INVENTORY.md` | 一页结论 + 证据/行号地图 | L2 索引 |
| `R/E3B-INVESTIGATION/phase5/B-gpe-pause-analysis.md` | 5.499 s、M1/M2、地址/`0x62`、状态 A/B/C | L1/L2 |
| `R/E3B-INVESTIGATION/phase5/C-gpio-routing-audit.md` | PADCFG/锁/MISCCFG/GGPE/E16 逐项审计 | L1/L2 |
| `R/E3B-INVESTIGATION/phase5/E-causal-experiment-design.md` | T4a/GEN4 相位、随机化、判据 A–D | L2 设计 |
| `R/E3B-INVESTIGATION/phase5/F-macos-layered-design-v2.md` | Layer 1/2/3、`_INI`、自包含 `E4G0`、`E4RS` | L2 设计 |
| `R/E3B-INVESTIGATION/phase5/G-recovery-rollback-plan.md` | R-01..R-15、R1-、USB test ESP、D1–D8 | L1/L2 |
| `R/E3B-INVESTIGATION/phase5/H-independent-redteam.md` | Phase 5 红队：反例、欠采样、SD 混杂、安全门 | L2 红队 |
| `R/E3B-INVESTIGATION/phase4/F-redteam.md` + `phase3/J3-redteam.md` + `17-MAIN-REDTEAM.md` + `10-INDEPENDENT-REDTEAM.md` | 多轮独立红队/证据审计 | L2 红队 |
| `R/E3B-INVESTIGATION/phase4/B-soimy-audit.md` + `R/E3B-INVESTIGATION/phase3/G3-public-cases.md` | G83/HS sibling 代码审计 + G83/HS/HU public cases | L2 兄弟/公开 |
| `R/E3B-INVESTIGATION/phase3/E3-bios-init.md` | 8.60/8.90 更新器、EDK2 `GpioIntSci`、BIOS 根因审计 | L2 |
| `R/E3B-INVESTIGATION/phase3/A3-board-identity.md` + `B3-schematic-boardview.md` | 板型字段、PCR10N/SKU 语义、无公开 boardview | L1/L2 |
| `R/E3B-INVESTIGATION/phase5/D-physical-net-review.md` | 物理候选逐项复核（全 L3） | L3 |
| `SD/e2e3-20261128-082059/E2E3_SUMMARY.md` | E2 三阶段 SD 拔插：稳态 352.4/352.4/352.3/s → SD 不是源 | L1 |
| `R/E3B-INVESTIGATION/ERRATA-20261129.md` | 冻结前更正标记；`PIN-IDENTITY` 5 错 + 2 措辞 | L1 更正 |
| `R/PROJECT-FROZEN.md` + `ARCHIVE-INFO.txt` | 冻结报告、归档 v3 清单/哈希/排除项/缺口 | L1 记录 |
| `R/RESUME-HERE.md` | 30 分钟恢复入口：事实、错误、禁止操作、P0–P4 | L2 导航 |

## 5. 已关闭 vs 仍开放

### 5.1 不要重做（已关闭）

- **E2/E3/E3b/E3b-2/E3b-3 的只读采集与完整性**：66/66、44/44、3/3、2/2、VOID 3/3；SD↔工作区 67/67（`PHASE5-REPORT.md:301`；`H-independent-redteam.md:346`）。
- **E4/E16 的芯片侧身份、PADCFG、STS/GEN、锁、地址**（`H-independent-redteam.md:347-349`；`CANDIDATE-TABLE.md:9-18`）。
- **PCH GPE0 0x6F 的地址/位映射**：`0x1860/0x20` → `0x186D/0x187D` bit7（`B-gpe-pause-analysis.md:90-109`）。
- **`_L6F` 不服务 E4；静态 AML 无 E4 清除路径**（`06-ROOT-CAUSE-AUDIT.md:10-18`；`PHASE5-REPORT.md:135-140`）。这是“静态 AML 范围”，不是“无 SMM/EC consumer”。
- **指纹身份**：USB `06CB:00D4` / HS07 port 7；E4 不是其 IRQ/reset/power（`phase4/A-fingerprint.md:16-25`；`PHASE4-REPORT.md:20-23`）。
- **板型字段语义**：`PCR10N` 是 SKU/VCCI，`A6G9HREAD521` 是 Type1 Version，`A010D/0001` 是共享 baseboard；无公开 boardview（`PHASE3-REPORT.md:53-78`）。
- **BIOS 8.90**：Delphi CabExecutorEx，不是固件镜像；无 8.90 DSDT；G83/HS 8.90 仍受影响 → 不是修复（`PHASE3-REPORT.md:149-166,179-186`）。
- **公开案例**：无确认的 G83/HR case；只有 G83/HS、G83/HU 等 sibling（`PHASE3-REPORT.md:179-188`）。
- **Windows 驱动**：没有公开 INF/ACPI consumer 声明/消费 GPIO 324 或注册 0x6F handler（`PHASE3-REPORT.md:132-145`）。
- **C 的组成与效果**：config `469ccc87…`；风暴消失；不是根因修复（`PROJECT-FROZEN.md:12-21`）。
- **5.499 s 暂停的观测**：状态 B；不是正常 ACPICA 窗；M1/M2 未判定（`PHASE5-REPORT.md:68-107`）。
- **SD 不是 0x6F 的源**：拔卡稳态不变（`SD/E2E3_SUMMARY.md:20`）。但 SD 作为 enabler 的混杂仍开放。
- **MISCCFG 4 vs 5 不是矛盾**：跨 boot/编号，`GPIO_CFG.DW2` 未读（`PHASE5-REPORT.md:111-143`）。
- **数据质量旧账**：10 s 复测无原始文件、VOID 是人工标签、按压无 marker、tag `0x8E` 错误——读 ERRATA 即可，不要重跑（`ERRATA-20261129.md:8-42`）。
- **“再采一次 20 Hz”不能命名板级网、不能把 B1 变 GO**：停止例行采样；只在追求 B1 时做一次重新设计的 5–10 min 只读 run（`PHASE5-REPORT.md:171-181`）。
- **Phase 6 没有技术报告**：只有归档/冻结元数据；不要找“Phase 6 报告”（`ARCHIVE-INFO.txt`；`PROJECT-FROZEN.md`）。
- **归档 v3 已完整**：7595/7595；v1/v2 是严格子集；不要重建（`ARCHIVE-INFO.txt:13-16,37-49`）。

### 5.2 仍开放（L3/L4）

- **E4 板级网络**：所有候选 L3；需 boardview / FFC pinout / continuity / 同 SKU presence-absence（`CANDIDATE-TABLE.md:20-35`）。
- **E4 DC 高 vs 高占空比脉冲/latch**：20 Hz 不够；需 1–2 kHz RX/STS/GEN（`H-independent-redteam.md:361`）。
- **5.499 s 的 M1 vs M2**：需同 boot `gpe6F` flags、dmesg、`rtsx` runtime PM；日志 tmpfs（`H-independent-redteam.md:360`）。
- **GEN 写语义/锁/SMM**：本机 8.60 未写测；sibling 8.90 不能外推（`H-independent-redteam.md:367`）。
- **32-bit RMW 的 E16 保留**：`EN=0x10010`；无非原子窗口分析（`DECISION-MATRIX.md:28`）。
- **E16 owner/未来行为**：只有单次 sweep；`STS=0` 不是安全（`H-independent-redteam.md:366`）。
- **0x6F 源清单完整**：只扫 GPP_E dword0；其它 group/E16 未扫（`DECISION-MATRIX.md:29`）。
- **macOS `_INI` 执行/顺序、`_L6F` auto-enable**：ACPICA 20160930 是 L2，Apple 调用点 L3（`PHASE5-REPORT.md:216-220`）。
- **S0ix/S3 resume 是否重写 GEN**：未测（`H-independent-redteam.md:369`）。
- **C 的成本**：TB4 热插拔/唤醒、Wi-Fi/WWAN 唤醒、睡眠功耗、Wi-Fi 稳定性未测（`H-independent-redteam.md:371`）。
- **恢复能力**：完整 C ESP 双介质、USB test ESP、NVRAM/boot-order 快照、回滚演练（`PHASE5-REPORT.md:249-256`）。
- **同 boot 路由**：`GEI/GED` + `MISCCFG` + PMC `GPIO_CFG.DW2` + SANV/`CPRT`/`P0WK..P3WK`（`H-independent-redteam.md:364-365`）。
- **`/dev/mem 0xFFFFFFFF` 手动读**：原始命令/地址/宽度/boot 未找回；不是证据（`PHASE4-REPORT.md:57-59`；`E2E3_SUMMARY.md:65`）。
- **#20 的完整 `PPRW` 追踪**：它影响所有仍调用 `GGPE` 的 `PPRW`，不只是四个改名项（`PHASE5-REPORT.md:289`）。
- **BIOS 8.90 在本机**：未测；不能声称“修复”或“不修复”（`PHASE3-REPORT.md:156-157`）。
- **Windows 行为**：可能继承 orphan GPE，但未测（`PHASE3-REPORT.md:143-145`）。
- **归档缺口**：Intel TGL-LP Vol1/Vol2 PDF 不在本机；1 个 root-only plist 不可读；boardview/FFC/continuity/同 SKU 仍外部（`ARCHIVE-INFO.txt:69-75`）。

## 6. 如果只读 5 个文件

1. `R/RESUME-HERE.md` — 30 分钟恢复全部上下文、§13 错误表、§14 禁止操作、§15 P0–P4。
2. `R/E3B-INVESTIGATION/phase5/PHASE5-REPORT.md` — 最终合成：十问、5.499 s、E16、C、恢复缺口。
3. `R/E3B-INVESTIGATION/phase5/DECISION-MATRIX.md` — G1–G11 与路线判定；任何写/部署前先看它。
4. `R/E3B-INVESTIGATION/ERRATA-20261129.md` — 所有已作废结论；避免重复历史错误。
5. `RAW/run/e3b3.txt` + `RAW/run/samples/sample-baseline.csv` + `sample-pch.csv` — 原始事实三件套（identity、E4/E16、5.499 s 冻结）。

## 7. 归档阅读陷阱（Agent A 复核）

- `H-independent-redteam.md:536-540` 的“B/C/F 不存在”是写入时的旧状态；实际 `phase5/B-gpe-pause-analysis.md`、`C-gpio-routing-audit.md`、`F-macos-layered-design-v2.md` 已落盘。以文件系统为准。
- `PHASE5-REPORT.md:303` 的 onset 括号 `(31.621432, 31.721878]` 与 raw 不一致：raw 最后一次递增在 `23:35:31.671654`（`sample-baseline.csv:597`），之后恒为 177227。**引用 raw 的时刻，不要引用那个括号的上界。**
- `RESUME-HERE.md:48` 的 “EC 未读取” 被同 BIOS 的 SMBIOS Type 0 原始字节推翻：`05/14` = 5.20。E3b-3 probe 的 `ec_firmware_revision:null` 只表示“该 probe 没读”，不是“EC 未知”。
- `06-ROOT-CAUSE-AUDIT.md:17,29-30` 的 “#20 dead code / PMODE 未读” 已被 Phase 5 更正：#20 对其它 `PPRW` 仍生效；E3b-3 已读 `PMODE=0`。引用时以 `PHASE5-REPORT.md` 为准。
- `PIN-IDENTITY.md` 任何引用都必须同时引用 `ERRATA-20261129.md`；raw 原文保留是为了 66/66 清单可校验，不是因为它仍正确。
