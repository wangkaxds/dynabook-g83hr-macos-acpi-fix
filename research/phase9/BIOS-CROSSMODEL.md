# BIOS 逆向、G83/HR ↔ G83/HS 跨机型对照与物理网络证据

> **English abstract.** This note consolidates the BIOS/firmware reverse-engineering,
> the G83/HR-vs-G83/HS comparison, and the E4/E16 physical-net evidence. The
> available BIOS packages are Delphi `CabExecutorEx` updaters with an opaque,
> high-entropy `/10/CAB` payload — not firmware images. No 8.90 SPI/ACPI dump
> exists, so “8.90 fixes it” is unproven; a G83/HS unit on 8.90 is still
> affected. The local E4 configuration matches a standard EDK2 `GpioIntSci`
> board-table output (pad + `GPI_GPE_EN` written by the same function), and
> GPP_E is not in a direct GPE window, so it aggregates under the shared
> 2-tier GPE `0x6F`. E4 and E16 are both orphan ACPI-mode inputs (HOSTSW_OWN=0; PAD_OWN=0 host domain); E16 is
> armed but unasserted. The physical board nets remain unknown. All statements
> are labelled **O**bserved / **D**erived / **I**nferred / **U**nknown; no BIOS
> binary, OEM firmware or full ACPI table is published here.
>
> 只读整理；未执行 updater，未刷 BIOS，未写寄存器。文中不复制 BIOS 二进制、
> OEM 固件或完整 ACPI 表，只保留哈希、版本、位级解码与方法。

## 0. 结论（先看）

1. **现有 “BIOS 逆向” 的对象是 updater，不是固件。** 8.60/8.90 都是 PE32 i386
   的 Delphi `CabExecutorEx.exe`；`/10/CAB` 熵 8.0，无 `MSCF/_FVH/DSDT/SSDT/有效 MZ`，
   updater 只导入签名校验 API，没有 `CryptDecrypt`/`BCrypt*`，也没有 AES S-box /
   SHA-256 K 常量。静态解密没有可行路径；`candidate_15mb.bin` 是失败变换，不是证据。
   【O + D】
2. **8.90 是否修复 0x6F/E4 无法从现有材料判定。** 没有 8.90 DSDT/SSDT/SPI dump；
   官方 release notes 无 GPIO/GPE/ACPI/SCI 字样；8.60→8.90 的 `.text` 只差
   72,509/2,317,312 字节（3.129%），增量几乎全在 CAB。**G83/HS 在 8.90 上仍受影响**，
   所以 “升 8.90 就好” 已被公开反例削弱；G83/HR 8.90 仍未测。【O + I】
3. **E4 的 pad 配置是标准 EDK2 `GpioIntSci` 表项的输出。** `PADCFG0=0x00080102`
   位级等于 `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)` + 只读 `RXSTATE=1`；
   同一 `GpioSetPadConfig()` 调用还会写 `HOSTSW_OWN` 和 `GPI_GPE_EN.bit4`。
   因此 “谁把 E4 配成 SCI” 与 “谁打开 E4 的 GEN” 最可能是同一张板级 GPIO 表。
   【D】
4. **GPP_E 不在 1-tier 窗口，E4 走共享 2-tier master GPE `0x6F`。** 本机
   `MISCCFG.GPE0_DW0/1/2 = 2/3/4`，不含 GPP_E 的编码 `0xC`；AML `GGPE()` 对
   group 14 返回 `0x6F`。硬件 `0x6F` 是 `GPE0_STS[127:96].bit15` 的 tier-2 OR；
   AML 的 `0x6F` 是 fallback 常量。二者相等只是固件约定，不是 “AML 路由 E4” 的证据。
   【O + D】
5. **本机 `_L6F/AL6F` 没有 E4/E16 consumer。** `_L6F` 调 `AL6F`；`AL6F` 只处理
   `PSWP/WLWK/WWKP/PSW2`，用 `ISME` 读、`SHPO` 改 owner、`CAGS` 清这四个 pad 的
   `GPI_GPE_STS`。`CPRT=0`，`P0L6..P3L6` 不执行。静态 AML 中没有 E4/E16 的
   `CAGS/ISME` 调用者，也没有 GEN 写者。H3 用正确 tag `0x8C` 解析到 25 个 GPIO
   descriptor（13 `GpioIo`/12 `GpioInt`），没有 324；但静态阴性**不排除**
   runtime/SMM/EC consumer（L3）。【O + D + I】
6. **固件表不按本 SKU 的存在性裁剪。** `FPTT=0`（ACPI SPI 指纹路径关闭）但
   `GFPI=GPP_E_3`；`TPLT=0`（无 TrackPoint/触摸面板）但 `GPLI=GPP_E_17`、
   `GPLR=GPP_E_6`；`GBTI=0` 但 `GBTK=GPP_B_4`。这说明 GNVS/GPIO 初值来自固件的
   多配置表，而不是 OS/AML 运行时写入；E4 可能是为另一个 SKU/选件保留的 entry，
   也可能是一个 strap/NC；**但不能从默认 pin 名命名板级 net**。【O + D + I】
7. **E4 与 E16 都是 orphan，但形态不同。** E4 是 level-high SCI，`STS=1`、
   `GEN=1`，当前已断言；E16 是 single rising-edge SCI，`STS=0`、`GEN=1`，
   “armed but unasserted”。E16 的 `STS` 是 sticky W1C，一次 edge 就可能锁存，
   而 `_L6F/AL6F` 没有 E16 分支，所以它是第二个潜在风暴源，**不能 mask**。
   【O + D + I】
8. **G83/HR 与 G83/HS 只共享芯片侧状态，不共享固件/OS/因果。** 两端公开的
   `STS=0x14`、`GEN=0x10010`、`PADCFG0` mask、`GGPE=0x6F`、`ISME=1` 相同；
   但 BIOS 8.60 vs 8.90、DSDT `0x20230620` vs `0x20240103`、macOS vs Linux、
   `PADCFG1/HOSTSW/PAD_OWN/E16` 兄弟未公开、速率 360/s vs 129/s。**不能把
   soimy 的 Linux GEN0 安装器直接移植到本机。**【O/D/I，详见 §5】
9. **本机 macOS 已有单机、短窗口的 Layer 1 / Layer 2a 证据。** Phase 8 在
   测试机上观测到 `E4RS=0x00`（清 bit4、整 dword 读回匹配）、无 0x6F 风暴、
   30 s 与 67 s resume 通过、10 分钟 386 点无 burst。但 PCH `GPE0_EN/STS` 未直接读、
   `_STA` oracle 是缓存的、E16 未表征、长期稳定性未测。**这是单机观察，不是通用修复。**
   【O（单机）/ I（外推）】
10. **物理网络仍是 L3/unknown。** 没有公开 schematic/boardview；服务手册只有连接器级；
   E4 的候选（触摸屏 detect、指纹 FFC sideband、智能卡 detect、strap/NC 等）都预测
   同一个 “稳定高”，没有 continuity/FFC pinout/同 SKU 对比就无法打破观测等价类。
    E16 连候选分析都还没有。【I/U】
11. **B1 仍 NO-GO。** Phase 8 的 Layer 1/2a 是单机、短窗口测试，不是通用授权；
   E16、live GEN、PCH EN/STS、回滚介质、长期稳定性未闭合前，不应把 GEN0 当默认修复。
   C 仍是唯一可部署基线。【O/I】

---

## 1. 证据标签

| 标签 | 含义 | 对应旧级别 |
|---|---|---|
| **O** observed | 本机 raw 寄存器/文件/行号/哈希；公开仓库源码行；官方字段定义原文 | L1 |
| **D** derived | 由 O + 官方规格/公开源码多位一致推出的机制（如 EDK2 `GpioIntSci`、tier-2 OR） | L2 |
| **I** inferred | 有支持但未闭合的假设（板级 net、E16 未来行为、8.90 修复） | L3 |
| **U** unknown / not executed | 没有数据，或明确未执行（SPI dump、Windows trace、S3、8.90 ACPI） | L3/L4 + not executed |

“未执行”不是 “已排除”。本文明示哪些结论只是没有数据。

---

## 2. BIOS 工件、方法与结果

### 2.1 工件清单（只哈希，不发布字节）

存档根：`<ARCHIVE>/`
（下称 `<AR>`）。路径相对 `<AR>`。

| 工件 | 版本/角色 | 大小 (B) | SHA256 | 判定 |
|---|---|---:|---|---|
| `snapshot/Hackintosh-Diagnostics/BIOS/v890/bios_v890.exe` | 8.90 updater, PE32 i386 | 17,798,112 | `0da776453a852d0b…` | OEM 二进制；只分析，不发布 |
| `snapshot/Hackintosh-Diagnostics/BIOS/v890/res_1_1_15070384.bin` | 8.90 `/10/CAB` 原始资源 | 15,070,384 | `98a64e80ca16f4a0…` | 同上；与 EXE 内资源逐字节相同 |
| `snapshot/Hackintosh-Diagnostics/BIOS/v890/res_1_1_236291.bin` | 8.90 `.text` 切片，非资源/驱动 | 236,291 | `e7596c04e6a9cd51…` | 同上 |
| `snapshot/Hackintosh-Diagnostics/BIOS/v890/candidate_15mb.bin` | 旧失败变换输出 | 15,070,384 | `fb40f7172b7a4eb5…` | **不是证据**；不发布 |
| `snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/scratch/F2/bios_v860.exe` | 8.60 updater, PE32 i386 | 12,037,696 | `4d9d768add6891c5…` | OEM 二进制；只分析，不发布 |
| `snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/scratch/F2/cab_v860.bin` | 8.60 `/10/CAB` 原始资源 | 9,310,208 | `3c697103282941f6…` | 同上 |

完整哈希/大小表见 `bios-artifacts.csv`。**注意：** `candidate_15mb.bin` 与 raw CAB
有 15,011,404 字节不同（99.6%），`MZ` 命中都不是有效 PE，无 `_FVH/DSDT/SSDT/MSCF`；
它不是 “解密后的固件”。【O】

> 字段标签更正：E3 报告头部把 `PCR10N` 写成 “board string”、把 `A6G9HREAD521`
> 写成 “SKU”；A3 已更正为 **`PCR10N` = SMBIOS Type 1 SKU/platform Part No**，
> **`A6G9HREAD521` = Type 1 Version/sales configuration**。`A010D/0001` 是共享
> baseboard 字符串，不是唯一 PCB 料号。本文按 A3 使用。

### 2.2 方法

1. **PE 静态解析**：DOS/NT 头、section 表、资源树、导入表、VERSIONINFO、
   Delphi 编译器版本；**不执行** updater。
2. **资源提取与结构统计**：`/10/CAB`、`/10/OPT` 的 RVA/大小/熵/16 字节重复块/
   已知容器 magic/压缩头尝试；standalone CAB 与 EXE 内资源逐字节比对。
3. **`.text` 差分**：8.60 vs 8.90 的同大小代码段逐字节比较、差异段长度分布。
4. **发布说明核对**：官方 8.60/8.70/8.90 release notes。
5. **ACPI/AML 静态分析**：`iasl -d` 后的 DSDT/SSDT；`GPCL[14]`、`GNVS`、`PNVA`、
   `GGPE`、`CAGS/ISME/SHPO/SGRA/SGWP`、`_L6F/AL6F`；不把完整表复制进公开输出。
6. **运行时只读**：E3b/E3b-2/E3b-3 的 `/dev/mem`、`/dev/port`、ACPI sysfs、
   pinctrl/gpioinfo 采样；单 boot/单快照的限制保留。
7. **公开源码交叉**：Intel TGL-LP Vol1/Vol2 字段、EDK2 `GpioLib.c/GpioConfig.h`、
   coreboot `gpio.c/gpio_defs.h`、Linux `pinctrl-tigerlake.c`/ACPICA `evgpe.c`。
8. **跨机型审计**：`soimy/dynabook-g83hs-acpi-fix`（G83/HS, 8.90, Linux, MIT）、
   `kdjsf049/dynabook-gpe6f-fix`（G83/HU, 8.60，派生）、`xiananliu` G83/HS macOS EFI
   （无明确许可，仅分析）。

### 2.3 包结构与 “不是固件” 的证据

| 项 | 8.60 | 8.90 | 证据 |
|---|---|---|---|
| 文件大小 | 12,037,696 | 17,798,112 | O |
| `FileVersion` | `8.60.0.0` | `0.8.9.0` | O |
| `OriginalFilename` | `P010Dv860.exe` | `P010Dv890.exe` | O |
| `InternalName` 后缀 | `08600520` | `08900530` | O；EC 5.20/5.30 为 D |
| `ProductVersion` | `5.1.1` | `5.2.1` | O |
| PE 类型 | PE32 GUI i386, 11 sections | 同 | O |
| Delphi 编译器 | 29.0 (`22.0.19027.8951`) | 同 | O |
| `.text` 大小 | 2,317,312 | 2,317,312 | O |
| `/10/CAB` | 9,310,208 | 15,070,384 | O |
| `/10/OPT` | 224 | 224 | O |
| CAB 熵 | 8.0000 | 8.0000 | O |
| `MSCF/_FVH/DSDT/SSDT/有效 MZ` | 无 | 无 | O |

- 导出名 `CabExecutorEx.exe`，字符串 `Cabinet Executor`、`msctls_progress32`，
  导入 `FindResourceW/LoadResource/LockResource/CreateProcessW/ShellExecuteExW`
  以及 `WinVerifyTrust/CryptQueryObject/CryptMsgGetParam`；**没有**
  `CryptDecrypt/CryptEncrypt/CryptImportKey/CryptAcquireContext/BCrypt*`。
  `.text` 中也没有 AES S-box 或 SHA-256 K 常量。这更像 “解包/启动器 + 签名校验”，
  不是固件解密器。【O；BIOS Guard 关联为 D/I】
- 8.60/8.90 的 CAB 都是 16 字节对齐、熵 8.0、16 字节块重复数为 0；头 256 字节没有
  标准容器/固件签名；单字节 XOR、zlib/raw-deflate/gzip、常见压缩头均失败。
  “16 字节 IV + AES-CBC” 只是长度上成立的假设，没有密钥/算法证据。【O + I】
- 两个 updater 都没有 `PCR10N`、`A6G9H`、`G83/HR`、`A010D` 的 ASCII/UTF-16 明文；
  8.60/8.90 各只有一个 `/10/CAB`。如果存在 SKU/board 分支，它在 CAB/固件内部，
  不在外层 updater。公开 TGL-U RVP 表也没有 E4，所以 E4 的具体 entry 仍不可见。
  【O（无明文）/ I（分支在固件内）】
- 官方页面：8.90 (2025-02-20) 只提 USB-C 端口扩展/RGB LAN 网络启动稳定性、
  关机功耗；8.70 (2024-03-21) 只提 Intel SA-00828；8.60 (2023-08-24) 只提动作/供电/
  充电稳定性和 SA-00688/SA-00717。**没有任何 GPIO/GPE/SCI/ACPI/SD 字样。**【O】
- **版本歧义：** `g83/xxv`、`g83/xxw` 页面另有一个 2026-03-19 的 “BIOS V8.60”
  （约 20.8 MB，覆盖 G83/KU/KV/KW/KY、GCX83/V 等），不是本机 `g83/xxp` 的 8.60 分支。
  不要把两者混用。【O】

### 2.4 `.text` 差分与 “8.90 是否修” 的边界

- `.text` 差异 72,509 / 2,317,312 字节（3.129%），最大连续差异 307 字节；
  ≥64 字节的差异段 258 个。没有大块新增函数/资源，更像重建/版本变化，而不是
  单点 GPIO 补丁。【O】
- `.rsrc` VirtualSize +5,760,088；CAB +5,760,176，差 88 字节。增量几乎全在 CAB
  负载，不在外层代码。【O】
- **能说的：** 外层 updater 没有可见的 GPIO/GPE 修复证据；8.90 的变更主要在
  CAB/机型负载。【O/D】
- **不能说的：** 8.90 会修或不会修 0x6F/E4。没有 8.90 ACPI/SPI；CAB 不透明；
  G83/HS 8.90 仍受影响只能说明 “8.90 不是通用修复”，不能说明 G83/HR 8.90 的具体
  `_L6F`/GNVS/pad 值。【U + I】

---

## 3. 固件如何把 E4/E16 配成 orphan

### 3.1 EDK2 路径（D）

目标平台是 AMI Aptio + Intel FSP（SMBIOS Type 221 有 `BIOS Guard`、
`Reference Code - CPU/ME/PCH/SA`、`FSP Binary Version`）。具体 AMI 模块名不可见，
但寄存器语义不依赖模块名：

| 层 | 公开参考 | 作用 |
|---|---|---|
| Board GPIO table | `TigerlakeOpenBoardPkg/.../PeiPlatformHooklib.c`：`GpioInitPreMem()`/`GpioInit()`/`ConfigureGpio()`，`PcdBoardGpioTable*` | 选表并调用 `GpioConfigurePads()` |
| PCH GPIO library | `TigerlakeSiliconPkg/.../GpioLib.c`：`GpioSetPadConfig()` | 写 `PADCFG0/1`、`HOSTSW_OWN`、`GPI_GPE_EN`/`GPI_NMI_EN` |
| GPE routing | `GpioSetGroupToGpeDwX()`/`MISCCFG`，`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F` | 非 direct group → 2-tier 0x6F |
| GPE status | `GpioClearGpiGpeSts()`/`GpioGetGpiGpeSts()`；AML `CAGS/ISME` | 清/读 `GPI_GPE_STS` |
| FSP | TGL FSP-M/U GPIO 表 | pre-mem pad 配置的另一可能写者 |

`GpioLib.c` 的关键逻辑：

```c
GpiGpeEnRegMask = (GpioData->InterruptConfig & 0x1) << PadBitPosition;
GpiGpeEnReg     = ((GpioData->InterruptConfig & GpioIntSci) >> 3) << PadBitPosition;
Status = GpioWriteReg(GpioGpeEnableRegister, Group, DwNum,
                      ~GpiGpeEnRegMask, GpiGpeEnReg);
```

`GpioConfig.h`：`GpioHostOwnAcpi = 0x1`、`GpioIntSci = 0x9`、`GpioIntApic = 0x11`；
文档写明 “If GPIO is set to cause an SCI then also GPI_GPE_EN is enabled for this pad.”
`GpioIsPadHostOwned()` 检查的是 `PAD_OWN`（CSME/ISH 域），不是 `HOSTSW_OWN`；
所以 `PAD_OWN=0`（host domain）+ `HOSTSW_OWN.bit4=0`（ACPI mode）是合法组合。
【D】

### 3.2 本机值逐位对照（O + D）

`PADCFG0=0x00080102`：

| 位 | 字段 | 值 | 含义 |
|---|---|---:|---|
| 31:30 | `PADRSTCFG` | 00 | PWROK/global reset |
| 28 | `RXRAW1` | 0 | 不强制 RX=1 |
| 26:25 | `RXEVCFG` | 00 | **level** |
| 24 | `PREGFRXSEL` | 0 | 非滤波 |
| 23 | `RXINV` | 0 | 不反相，active-high |
| 22:21 | `RXTXENCFG` | 00 | 由 RXDIS/TXDIS 控制 |
| 20 | `GPIROUTIOXAPIC` | 0 | 不路由 IOAPIC |
| **19** | **`GPIROUTSCI`** | **1** | **路由 SCI** |
| 18 | `GPIROUTSMI` | 0 | 不路由 SMI |
| 17 | `GPIROUTNMI` | 0 | 不路由 NMI |
| 12:10 | `PMODE` | 000 | **GPIO** |
| 9 | `GPIORXDIS` | 0 | RX 使能 |
| 8 | `GPIOTXDIS` | 1 | TX 关闭 |
| 1 | `GPIORXSTATE` | 1 | 采样高 |
| 0 | `GPIOTXSTATE` | 0 | TX 低 |

`PADCFG1=0x30`：`INTSEL[7:0]=48`（RO 默认）、`TERM=0`（无内部 pull）、
`IOSTERM=0`。**不是 pull，也不是 ownership**；`INTSEL` 不在 `GpioSetPadConfig()`
的 DW1 mask 内。【O + D】

`HOSTSW_OWN=0x2080`：bit4=0（E4 ACPI mode），bit7=1、bit13=1；
`PAD_OWN=0`：pin4 的 2-bit 字段为 `00`（host domain）。【O】
`PADCFGLOCK.bit4=0` 表示 GEN **没有被该锁锁住**（Intel 说 `PADCFGLOCK=1` 会把
`GPI_GPE_EN` 一并锁成 RO）；`PADCFGLOCKTX.bit4=1` 只锁 `GPIOTxState`。
“未锁” ≠ “已证明可写”；本机 8.60 的 SMM/部分写语义仍未见公开数据。【O + D + U】

### 3.3 GNVS / 板级表：不按 SKU 裁剪（O + D）

`GNVS` 在 `DSDT.dsl:668`，GPIO 字段在 `1054-1061`；全 DSDT/11 个 SSDT 没有
`Store(..., GFPI/GFPS/GPLI/GPLR/GPDI/GBTK/GBTI/WBBR)`，SSDT 也没有 `GNVS` 引用。
因此这些值是固件在 OS 启动前写入的。【O】

| 字段 | 本机值 | 设备存在性 | 说明 |
|---|---|---|---|
| `GFPS` | 0 | 指纹 SPI 路径关闭 | 未设置 |
| `GFPI` | `GPP_E_3` | `FPTT=0` | 指纹 IRQ 仍赋值 |
| `GBTK` | `GPP_B_4` | `SDS9=1` → BTH0 `_STA=0` | BT kill 仍赋值 |
| `GBTI` | 0 | 无 BT IRQ | 未设置 |
| `GPDI` | `GPP_B_20` | TPD0 存在 | 触摸板 IRQ |
| `GPLI` | `GPP_E_17` | `TPLT=0` | 触摸面板 IRQ 仍赋值 |
| `GPLR` | `GPP_E_6`（E3 raw `0x978`） | 触摸面板 reset | 仍赋值 |
| `WBBR` | `GPP_C_10` | 无 WWAN | DSDT 无引用 |

这说明固件表是多配置/多 SKU 的，E4 可能是 “另一个 SKU 的 entry” 或 “未裁剪的
absent/strap”。**但不能据此命名 E4 的板级 net。**【O + D + I】

### 3.4 公开 RVP 表没有 E4（O）

`GpioTableTigerlakeUDdr4Rvp.h` 有 `GPP_E3=FPS_INT`、`GPP_E7=EC_SMI_N`、
`GPP_E8=EC_SLP_S0_CS_N`、`GPP_E22/E23=DISP_AUX_*_BIAS_GPIO`，**没有 GPP_E4**。
本机 `GFPI=GPP_E_3`、`WLWK=GPP_C_23`、`PSWP=GPP_F_5`、`PSW2=GPP_F_4` 与 RVP 表
pin 号精确对应，说明 GNVS 的 wake/IRQ 默认值大量继承 RVP；但 E4 不是 RVP 原样条目，
更像 OEM 板级表、另一 SKU 表或 FSP 默认。【O/D；具体分支 I】

### 3.5 E4 与 E16 的配置差异（O）

| 项 | E4 / GPP_E_4 | E16 / GPP_E_16 |
|---|---|---|
| ACPI GPIO / Linux pin | 324 / 230 | 336 / 242 |
| Intel native 名 | `SATA_DEVSLP_0` | `ISH_GP_7` |
| `PADCFG0` | `0x00080102` | `0x02080100` |
| `PADCFG1` | `0x30`（INTSEL 48） | `0x3C`（INTSEL 60） |
| `PMODE` | 0 GPIO | 0 GPIO |
| 方向 | input (`RXDIS=0`,`TXDIS=1`) | input |
| `RXEVCFG` | level | **single edge** |
| `RXINV` | 0 | 0 |
| `ROUTE_SCI` | 1 | 1 |
| `GPI_GPE_STS` | bit4=1 | bit16=**0** |
| `GPI_GPE_EN` | bit4=1 | bit16=**1** |
| `HOSTSW_OWN` | bit4=0 | bit16=0 |
| `PAD_OWN` | 0 (host) | 0 (host) |
| `PADCFGLOCK` | bit4=0 | bit16=0 |
| `PADCFGLOCKTX` | bit4=1 | bit16=1 |
| AML consumer | none static | none static |

E4 是 “已断言源”；E16 是 “armed but unasserted”。两者都不是 native function
（PMODE=0），且 `RXDIS=0/SCI=1/GEN=1` 偏离 Intel 复位默认（RXDIS=1、SCI=0、GEN=0），
所以是固件编程，不是上电默认。【O + D】 E4 的 `GpioIntSci` 表项只写 bit4、保留 bit16；
bit16 的 `GEN` 置位来自另一个表项/更早的固件写者（具体 entry 未见，I）。

### 3.6 GPE 路径（O + D）

```text
E4: PMODE=0, input, level, active-high, SCI, no pull, RX=1
  -> GPI_GPE_STS.bit4=1 (sticky RW/1C)
  -> GPI_GPE_EN.bit4=1
  -> GPP_E group 14 / MISCCFG 0xC not in direct {2,3,4}
  -> GPIO tier-2 OR
  -> PCH GPE0_STS[127:96].bit15 = 0x6F (I/O 0x186D.bit7)
  -> SCI -> _L6F -> AL6F (no E4 branch)
  -> ACPICA clears PCH STS and conditionally re-enables
  -> GPIO OR still 1 -> repeat (~360/s OS dispatch rate)

E16: PMODE=0, input, single edge, SCI, GEN16=1, STS16=0
  -> same tier-2 OR; a single rising edge can latch STS16 and hold 0x6F
```

`STS` 是 sticky W1C；`GEN` 不是清位，`GEN=0` 也照样能置 STS；SCI 需要
`GPI_GPE_EN=1` **且** `GPIROUTSCI=1`。`GPI_GPE_STS.bit2=1 & GEN.bit2=0` 与
`GEN.bit16=1 & STS.bit16=0` 都是这条规则的实例。【O + D】

`MISCCFG @0xFD6A0010 = 0x0E0432FB` 的 `GPE0_DW0/1/2 = 2/3/4`；`GEI=[2,3,5]`
来自另一个 boot 的 PNVA，是 ACPI group index，不是同一个编号空间。`GPIO_CFG.DW2`
（PMC `0x1920`）未读；这不影响 “group 14 不在任何 direct 集合” 的结论，但
“第三个 direct group 是 4 还是 5” 仍未同 boot 闭合。【O + D + U】

### 3.7 8.90 可验证判据（未执行）

如果拿到已装 8.90 的同型 G83/HR 的只读 SPI dump 或 `BIOS_Package` 残留：

| # | 判据 | 方法 | 若成立 | 若不成立 |
|---:|---|---|---|---|
| 1 | 8.90 `_L6F/AL6F` 是否新增 E4/E16 分支 | `acpidump`/`iasl -d`，grep `AL6F/ISME/CAGS/0x000E0004/0x000E0010` | 新增 consumer → ACPI 层修复 | 仍只四 pad → 未修 |
| 2 | 8.90 是否清 GEN bit4 或改 E4 pad | 只读 E3b 脚本读 `0xFD6A0AB0/0xFD6A016C` | GEN4=0 或 RXEVCFG=disabled/SCI=0 | 值不变 |
| 3 | 8.90 GNVS 是否裁剪 | 读 `0x465..0x47D` | absent 字段清零 | 仍 `FPTT=0/GFPI=gE3` |
| 4 | 8.90 ACPI 是否重建 | 比较 DSDT OEM rev/date/hash | 重建且 E4 相关变化 | ACPI 未变 |
| 5 | 8.90 EC 5.30 是否改变板级信号 | 对比 EC 版本/行为，观察 STS 是否再置位 | EC 停止驱动 E4 | EC 无关 |
| 6 | release notes 是否提到 GPIO/GPE/ACPI/SCI | 官方页面 | 直接证据 | 当前没有（弱阴性） |

**最可靠：** 已装 8.90 的同型机只读 SPI dump/`BIOS_Package` + `acpidump` +
只读 E3b 脚本；**不要刷 BIOS**。【I/U】

---

## 4. 跨机型对照：G83/HR vs G83/HS（以及 G83/HU）

### 4.1 对照表

| 维度 | G83/HR（本机） | G83/HS（soimy） | 判定 | 证据 |
|---|---|---|---|---|
| 销售型号 | `dynabook G83/HR`, Type 1 Version `A6G9HREAD521`, SKU `PCR10N` | `dynabook G83/HS` | 不同 | O/L1 |
| 基板 DMI | `A010D/0001`, A0 | `A010D/0001` | 仅共享字符串 | O/L1 |
| PCB 家族 | `FCRYSY*`（精确 rev 未知） | 公开元数据见 `FCRYSY2/4`；仓库只写 `A010D` | 不能等同 | I |
| BIOS | 8.60 (2023-07-19) | 8.90 | 不同 | O/L1 |
| EC | 5.20（SMBIOS；E3b 未读出） | 5.30（`InternalName` 推断） | 不同（D） | O/D |
| DSDT OEM rev | `0x20230620` | `0x20240103` | **不同表** | O/L1 |
| DSDT compiler | `INTL 0x20191018` | 同 | 同编译器≠同 AML | O/L1 |
| GPIO 控制器 | `INT34C5`, `LPCB+0x6A0000`, `PADBAR=0x700` | 同 guard/window | 可直接继承 | O/D |
| E4 身份 | g14/p4, GPIO324, Linux230, EDK2 `0x090E0004` | 同 | 可直接继承 | O/D |
| E4 `PADCFG0` | `0x00080102` | 只公开 mask `0x00080100` | 字段级同；raw 未公开 | O/D |
| E4 `PADCFG1` | `0x30` | 未公开 | **不可假设** | O/U |
| E4 `HOSTSW_OWN` | `0x2080` | 未公开 | **不可假设** | O/U |
| E4 `PAD_OWN` | `0` | 未公开 | **不可假设** | O/U |
| E4 locks | `PADCFGLOCK.bit4=0`, `TX.bit4=1` | 未公开 | **不可假设** | O/U |
| E4 `STS` / `GEN` | `0x14` / `0x10010` | `0x14` / `0x10010` | 同 raw 值 | O/D |
| E16 | `PADCFG0=0x02080100`, edge, `GEN16=1`,`STS16=0` | 只知 bit16=1 | 兄弟未表征 | O/U |
| `GGPE(0x090E0004)` | `0x6F`（C 的 #20 后 AML fallback `0x69`） | `0x6F` | 机制同；#20 不同 | O/D |
| `_L6F` | 存在；无 E4/E16；`CPRT=0` | 作者说同样缺口；body 未公开 | 机制同，字节未证 | O/D/I |
| `_PRW`/GPRW | 8 个 `GPRW(GGPE(...))`；C 改 RP03/04/05/08 | 未公开 | **不可继承** | O/U |
| 已验证睡眠 | S0ix `Deep Idle`/`S0ixStandby`；59 s | s2idle | 同族，非 S3 | O/D |
| OS | macOS 26.x / OpenCore 1.0.8 | Linux 7.2.15 / Omarchy | 不同 | O/L1 |
| 事件速率 | ~350–363/s（macOS/Linux） | ~129–131/s | 不同 OS/派发环 | O/D |
| 修复路线 | C baseline；Layer 1/2a 单机测试 | Linux configfs `GEN0` + sleep mask | 不可直接移植 | O/D/I |
| 公开许可 | 本仓库 CC-BY-4.0/MIT | MIT (© 2026 Shen Yiming) | 可引用/需署名 | O |

### 4.2 G83/HU、G83/HS macOS EFI 与 “无 G83/HR 公开案例”

- `soimy/dynabook-g83hs-acpi-fix` @ `60c2af9909e46d0d44caf79f14fbec770bb59c2f`
  （2026-11-18，MIT，© 2026 Shen Yiming）：G83/HS，BIOS 8.90，Linux 7.2.15；
  `GPI_GPE_EN.bit4` 可写、129.29→0→130.55/s；单作者自报摘要，无 raw 日志。
  【O（公开记录）+ D（代码/AML 可复核）；不是独立 L1】

- `kdjsf049/dynabook-gpe6f-fix`：G83/HU, **BIOS 8.60 实测**，`gpe6F` 约 300/s，
  sleep 后约 2 s 自动唤醒；只在睡眠期 mask 6F，醒来 unmask；明确致谢 soimy，
  **派生，不是独立验证**；无原始寄存器（`G3-public-cases.md` §6.2）。它证明 8.60
  分支在另一型号也受影响，但不是同一块板。【O（公开记录）/I】
- `xiananliu/g83-11gen-hackintosh-tahoe-efi`：G83/HS macOS，RP03/04/05/08
  `_PRW→XPRW` + S0ixStandby/SSDT-DEEPIDLE；**没有** GPP_E4 GEN0，**没有**
  `_L6F` rename；issue 仍报睡眠/唤醒问题；无 `gpe6F` 计数。它是 macOS `_PRW`
  路线的参考，不是 E4 修复的验证。GitHub API 显示 license `NOASSERTION`，
  因此只分析、不复制。【O/I】
- 公开的 **G83/HR** GPE 0x6F/GPP_E4 案例：**未发现**（只有 G83/HS、G83/HU、
  G82/HU 型号冲突帖）。所以本机仍是唯一有完整 E4 寄存器 + macOS Layer 1/2a
  数据的 G83/HR 记录。【O（检索阴性）/I】

### 4.3 配置/补丁差异（不是寄存器）

| 项 | G83/HR（C baseline） | G83/HS（soimy，Linux） | G83/HS macOS EFI（xiananliu） |
|---|---|---|---|
| `_L6F` | `_L6F→XL6F`（不定义 handler） | OEM `_L6F` 保留；用户态 GEN0 + sleep mask | 无 `_L6F` rename |
| `_PRW` | RP03/04/05/08 `_PRW→XPRW` | 未公开 | RP03/04/05/08 `_PRW→XPRW` |
| `GGPE` fallback | #20 `0x6F→0x69`（仅对已改名 `_PRW` 死；其他 `PPRW` 仍生效） | guard 要求 `0x6F` | 未见 |
| E4 处理 | Layer 1 `_INI` + `E4G0`（单机测试） | configfs SSDT 清 `GPI_GPE_EN.bit4` | 无 GPP_E4 GEN0 |
| 6F 处理 | C 全局不使能 | sleep 前 mask、wake 后 restore | 无 |
| 发布 | 本仓库（C/CC-BY-4.0/MIT） | MIT；无 config.plist 公开 | `NOASSERTION`；不复制 |

**注意：** `config.plist`/EFI 备份含 PlatformInfo/serial，**不发布**；上表只是配置语义，
不是文件副本。C 的 `#20` 与 soimy guard 的 `0x6F` 冲突，是本机不能直接套用其 AML guard
的原因之一。【O/D】

### 4.4 可以继承 / 不能继承

**可以继承（芯片侧或双端已观测）：**
- GPP_E4 的 ACPI group14/pin4、GPIO 324、Linux pin 230、EDK2 `0x090E0004`。
- `PADCFG0` 的字段语义与 identity mask `0x06BE3F00 == 0x00080100`。
- `GPI_GPE_STS/GEN` 的 bit 位置、sticky W1C、tier-2 0x6F 机制。
- “`_L6F` 存在但不服务 E4”的软件机制。
- E4 是 level-high GPIO input→SCI，E16 是 edge SCI 的芯片侧解码。
- `PADCFG1=0x30` 是 INTSEL 48 的 RO 默认值（不是 pull）。

**不能继承：**

- 板级 net / 物理源；兄弟也 `board_signal_identified=false`。
- BIOS/ACPI 表、`_L6F/AL6F` 字节、`_PRW/GPRW/GGPE` 拓扑、#20 行为。
- `PADCFG1/HOSTSW/PAD_OWN/locks/E16` 的兄弟值（未公开）。
- GEN 在本机 8.60 的写语义、SMM/锁、S0ix resume 重写（兄弟只证 8.90 Linux）。
- macOS/OpenCore 执行、wake 集、C 的成本、失败回滚。
- 事件速率（129 vs 352/360 是 OS 派发环，不能互推）。
- “8.90 是修复”（8.90 兄弟仍受影响）。

---

## 5. E4/E16 物理网络证据

### 5.1 已确定的芯片侧事实（O/D）

| 项 | 值 |
|---|---|
| E4 pad | `GPP_E_4` / group 14 / pin 4 / GPIO 324 / Linux pin 230 |
| E4 native 名 | `SATA_DEVSLP_0`（Intel mux 名，**不是**板级网名） |
| E4 当前模式 | `PMODE=0` GPIO input (`TXDIS=1`,`RXDIS=0`) |
| E4 触发/路由 | `RXEVCFG=level`, `RXINV=0`, `ROUTE_SCI=1`, `IOAPIC=0` |
| E4 电平 | `RXSTATE=1`（20 Hz 599/599；**不是 DC 证明**） |
| E4 归属/锁 | `HOSTSW_OWN.bit4=0`（ACPI）；`PAD_OWN=0`（host）；`PADCFGLOCK.bit4=0`；`PADCFGLOCKTX.bit4=1` |
| E4 GPE | `GPI_GPE_STS.bit4=1`, `GPI_GPE_EN.bit4=1` → tier-2 → PCH `GPE0.0x6F` |
| E16 pad | `GPP_E_16` / GPIO 336 / Linux pin 242 |
| E16 native 名 | `ISH_GP_7`（mux 名，不是板级网名） |
| E16 当前模式 | GPIO input, single edge, SCI, `GEN16=1`, `STS16=0` |
| E16 归属/锁 | ACPI mode, host domain, `PADCFGLOCK.bit16=0`, `TX.bit16=1` |

### 5.2 候选表（全部 L3/I，不是概率排序）

> 这些候选都预测同一个可观测状态 “稳定高”；没有连续性/FFC/同 SKU 对比就无法
> 打破观测等价类。级别是证据等级，不是可能性。

| ID | 候选 | 支持 | 反对/缺口 | 判别 |
|---|---|---|---|---|
| D1 | 触摸屏 detect（`TPNLDT-P3N` 类） | X30L-J `CN5390` 有命名低有效 detect；本机 `TPLT=0`；GPP_E 是显示/触摸组；E4 input/level-high 与 “无面板→低有效 detect 高” 形态一致 | E4 不在 `TPL1._CRS`；`TPNLDT` 可能只到 EC；PCR10N 连通性未证 | E4↔CN5390 continuity；触摸/非触摸同 SKU E4 |
| D2 | 指纹 FFC sideband（detect/wake） | 指纹物理存在（Synaptics USB WBDI `06CB:00D4`）；G83 服务手册有独立 fingerprint FFC；USB Remote Wakeup 能力 | E4 不是 USB 指纹 IRQ/reset/power；模块 presence detect 低有效与 E4 高矛盾；按压无变化（inconclusive）；`GFPI=E3`,`GFPS=0` | FFC pinout；E4↔FFC continuity；有/无指纹同 SKU |
| D3 | 智能卡 detect（`SCRMDL-P3N`/CN2170） | X30L-J 有 CN2170 与命名低有效 detect；本机无 smart card | CN2170 population 未知；可能走 EC/USB；E4 不在 ACPI smart-card 路径 | boardview/照片；CN2170 population；continuity |
| D4 | `SATA_DEVSLP_0` 残留 / SATA strap | native 名；本机 NVMe-only、无 SATA controller；固件表可能保留 | `PMODE=0` 排除 native 生效；E4 是 input；名字不是 net | M.2 DEVSLP continuity；BIOS GPIO 表 |
| D5 | Board ID / 存储/端口 strap | E4 input/no-pull/high；同型号有电池 S/L 等配置；多机型固件 | `GPI_SCI` 不是 strap 宏；SCI/GEN 常开更像事件；无电阻/BIOS 表 | board ID 电阻图；BIOS 表；配置对比 |
| D6 | NC / 未用 | 无 ACPI consumer；pinctrl `UNCLAIMED`；无 pull；稳定 high 可由外部上拉解释 | 显式 SCI/level/GEN 不像随机 NC；`PAD_OWN=0` 不能证明 NC | boardview/BOM；continuity |
| D7 | 摄像头 detect（`CAMDET-P3N`） | X30L-J `CN5390` 有命名信号；摄像头是选件 | 本机摄像头 presence 未验证；若存在则低有效 detect 与 E4 高矛盾 | 摄像头 presence；continuity |
| D8 | LTE/WWAN detect（CN2610） | G83 有 LTE 选件；X30L-J 有 CN2610；无模块→低有效 detect 高 | 无 SIM slot；E4 不在 `WWKP/WBBR` 路径 | CN2610 population；LTE SKU 对比 |
| D9 | USB4/TB retimer alert/control | 同型号有 1/2 USB-C 配置；retimer alert 可为 input；有不同 OEM 板先例 | 先例是不同板；E4 是 input/SCI；TB4 全系都有；无 retainer population 证据 | retimer population；1 口 vs 2 口 E4 |

**L4（已排除的功能路径，不等于排除未文档化 sideband）：** 触摸板 IRQ
（`GPDI=GPP_B_20`）、触摸面板 IRQ/reset（`GPLI=E17`,`GPLR=E6`）、蓝牙 IRQ/kill
（`GBTI=0`,`GBTK=B4`）、WWAN/WLAN wake（`WWKP=C9`,`WLWK=C23`）、SD reader
（`PSW2=F4`）、ACPI 指纹 IRQ（`GFPI=E3`）、native SATA DEVSLP0 正在使用
（`PMODE=0`、方向相反）。【O/D】

### 5.3 为什么现有证据不能进一步收敛（D/I）

- E4 只是一个稳定 high 输入；D1/D2/D3/D5/D6 都预测 “高”。20 Hz 采样对 2.77 ms
  派发周期是 18× 欠采样，不能证明 DC 高，也不能区分 level-high、sticky latch、
  idle-high active-low。
- 指纹 300 样本按压窗没有 marker、没有 USB traffic 列、没有 function driver；
  只能 “削弱 press-driven 变体”，不能排除 wake-only sideband。
- E16 没有候选分析；`ISH_GP_7` 只是 mux 名。
- 需要 boardview/continuity/FFC pinout 或同 SKU presence/absence 对比；继续采样
  只会重复 “高”。

---

## 6. 失败/不应重复的路线

| 路线 | 结果 | 为什么不应重复 | 证据 |
|---|---|---|---|
| 15 MB CAB 解密/Ghidra | 失败 | 熵 8.0、无标准容器/固件签名；updater 无解密 API/AES/SHA 表；`candidate_15mb.bin` 不是有效固件 | E3 §2.3/§2.4；F2 §2.1 |
| 刷 8.90 验证 | 未做，不应做 | 无 8.90 ACPI/SPI；G83/HS 8.90 仍受影响；刷写风险高 | E3 §6; G3 |
| 找公开 boardview/schematic | 未命中 | 服务手册连接器级；Badcaps 空壳；VinaFix/BiosVip 是 BIOS dump；`A010D/0001` ↔ `FCRYSY2` 未证 | B3 §0/§3 |
| Windows 驱动/INF consumer | 未命中 | Intel GPIO 驱动拥有控制器窗口，但 E4 无 `GpioIo/GpioInt/_AEI` client；0x6F handler 是 OEM AML | D3 §0 |
| 指纹 = E4 | 已降级 | 物理指纹是 USB WBDI，E4 不是其 IRQ/reset/power；presence detect 与 E4 高矛盾 | A-fingerprint; D-physical |
| `SATA_DEVSLP_0` = 正在使用 | L4 | `PMODE=0`、TXDIS=1、input；native DEVSLP0 是 PCH 输出 | F3 §3.2 |
| “GGPE fallback 0x6F 是根因”/#20 修复 | 错 | #20 未修复风暴；真正是 E4 orphan；#20 只改 AML fallback，不是硬件路由 | ERRATA E-2; PHASE3 §9 |
| `_L6F→XL6F` 当 “修好” | 仅抑制 | 不使能 0x6F，不是清 E4/修固件；C 的成本未证零 | PHASE4/5 |
| 直接移植 soimy 安装器 | 禁止 | Python guard 拒绝本机（G83/HR/8.60/`0x20230620`）；AML guard 会通过本地静态值——“guard 分裂”是最危险移植点 | B-soimy §0/§2.2 |
| 再采样命名 net | 不够 | 候选观测等价类；需要 continuity/FFC/同 SKU | D-physical §4 |
| 旧 `SSDT-G83-GEN0.dsl` / `L6FMASK` / `GPEMASK` | 过时/回归风险 | 旧 SSDT 定义 `_L6F`（PSW2）；mask 不持久 | ERRATA; PHASE5 Q10 |
| BIOS 8.90 当通用修复 | 不成立 | 兄弟 8.90 仍受影响；G83/HR 8.90 未测 | G3 §0.3 |

### 6.1 THUNDER 早期结论的更正（发布时必须带）

| 早期说法 | 现状 | 证据 |
|---|---|---|
| H2：SD reader/RP08 是风暴源 | E2/E3 拔卡后风暴不变；SD 不是源；但 RP08 `_PRW` 经 `GGPE` fallback 到 0x6F，可能是 5.5 s 暂停的 enabler | `phase3/PHASE3-REPORT.md` §7b；`phase5/PHASE5-REPORT.md` Q2 |
| “全表 `_PRW` 没有设备使用 0x6F” | 不准确：8 个 `GPRW(GGPE(...))` 对非 direct group 返回 0x6F；0x6F 有 AML fallback 消费者 | `phase4/C-compat-matrix.md:125-141`；`DSDT.dsl:10431-10464` |
| “`_L6F` 全链没有一处写 STS” | 不准确：`AL6F` 对 `PSWP/WLWK/WWKP/PSW2` 调 `CAGS` 清 STS；只是没有 E4/E16 分支 | `phase3/E3-bios-init.md:370-395`；`SSDT-5.dsl:2905-2946` |
| 用 legacy I/O 0x1860 读 GPE 作为证据 | E1 400 次读全同值；该 I/O 窗口不是活 GPE 寄存器；必须读 GPIO community | `thunder-research/E1_RESULTS.md`；phase5 后续 |
| “清 PCH STS 即可止暴” | 清 PCH STS 只清结果；GPIO `STS&GEN` 仍 1 会立刻重锁；需 GEN0 或源消失 | `phase3/F3-intel-pinmap.md:511-528` |

这些更正不否定 THUNDER 的现场价值（360/s、`_L6F` 调用链、EC 0x6E、PCIe PME 状态），
但**不能原样发布**；必须作为 “historical + corrected” 处理。

---

## 7. 与 soimy 的交换议题（技术）

### 7.1 我们可提供

- **独立的 G83/HR 8.60 数据集**：E4/E16 全寄存器、`PADCFG1/HOSTSW/PAD_OWN/locks`、
  PCH `GPE0 0x6F` 5 s 直读、`gpe6F` 360.8/s、E3b-3 66/66 完整性。
- **E16 的完整表征**：`PADCFG0=0x02080100`（edge）、`GEN16=1/STS16=0`、
  ACPI mode（`HOSTSW_OWN=0`；`PAD_OWN=0` host domain）、无 AML consumer；提示 “只清 E4 bit4 可能留下第二个源”。
- **macOS Layer 1 / Layer 2a 单机结果**：`E4RS=0x00`、整 dword 读回、30 s/67 s
  resume、10 分钟 386 点无 burst；同时明确 PCH EN/STS 未直读、oracle 缓存、
  长期未测。
- **C 成本清单**：TB4 hotplug/wake、Wi-Fi/WWAN wake、sleep power、Wi-Fi stability
  未测；SD 非唤醒未归因于 C。
- **哈希/方法**：BIOS updater 只哈希、不发布；E3b 只读脚本/方法可复用。

### 7.2 我们希望对方提供/确认

1. **8.90 ACPI 事实**：G83/HS 的 DSDT OEM rev/hash、`_L6F/AL6F` 是否处理 E4/E16、
   GNVS `GFPI/GPLI/GPLR/FPTT/TPLT` 是否裁剪；**不要发完整 OEM 表**，给 hash/行号/
   方法/短 excerpt 即可。
2. **E4/E16 兄弟值**：`PADCFG1`、`HOSTSW_OWN`、`PAD_OWN`、`PADCFGLOCK/TX`、
   E16 `PADCFG0/1`、`STS16/GEN16`。
3. **PCH GPE0 0x6F 直读**：`0x186D/0x187D` bit7 与 `gpe6F` flags 同 boot。
4. **原始 `gpe6F` 日志**：129.29→0→130.55 的 raw counter/dmesg，而不是摘要 JSON。
5. **睡眠/唤醒**：`pause`/`resume` 与 6F mask 的先后、S3/S0ix、wake loss、
   `GEN4` resume 后是否被重写；32-bit RMW 的原子性与 “只恢复 bit4=1、不保存完整
   EN 快照” 的失败路径。
6. **独立复现**：是否有第三方 G83/HS 复现；8.90 是否仍受影响的最新状态。
7. **许可/署名**：MIT 已明确；如引用代码/AML，保留版权与许可文本；不复制完整
   EFI/config。

### 7.3 不建议的交换

- 不交换/不发布完整 BIOS 二进制、SPI dump、完整 OEM ACPI 表、EFI/config 备份。
- 不请求对方绕过 guard 或运行未审计的写脚本。
- 不把 G83/HS 的 129/s 当作 G83/HR 的预期值；不把 “同 `A010D/0001`” 当作同 PCB。

---

## 8. 置信度总表

| 主张 | 标签 | 说明 |
|---|---|---|
| 8.60/8.90 updater 是 Delphi CabExecutor，不是固件镜像 | **O** | PE/资源/导入/熵/哈希 |
| CAB 是加密/不透明，静态解密不可行 | **O + I** | 熵 8.0、无容器/固件签名、无解密 API；BIOS Guard 关联为 I |
| 8.90 是否修 E4：未知 | **U** | 无 8.90 ACPI/SPI；release notes 无相关字样 |
| G83/HS 8.90 仍受影响，8.90 非通用修复 | **O/D** | 公开仓库 + G3 |
| E4 配置 = EDK2 `GpioIntSci` 表项输出 | **D** | 位级 + `GpioSetPadConfig` 源码 |
| GEN bit4 与 PADCFG 同一表项 | **D** | `GpioIntSci` 同时写 SCI/GEN |
| GPP_E 非 direct → 0x6F | **O/D** | MISCCFG 2/3/4 + `GGPE` fallback |
| `_L6F/AL6F` 无 E4/E16 | **O** | 本地 AML 行号 |
| GNVS 表不按 SKU 裁剪 | **O/D** | 无 AML writer + absent 字段仍赋值 |
| E4 物理 net 未知 | **I/U** | 候选全 L3；无 boardview/FFC/continuity |
| E16 armed/unasserted，第二潜在源 | **O + I** | 寄存器 O；未来行为 I |
| G83/HR 与 G83/HS 同芯片侧状态 | **O/D** | STS/GEN/mask/GGPE/ISME |
| 兄弟结果可移植到本机 8.60/macOS | **I/U** | 无本机 8.60 Linux T4a/独立复现 |
| Layer 1/2a 在本机 short-window 有效 | **O（单机）** | Phase 8；非通用 |
| 长期稳定性 / live GEN 持久性 | **U** | 未测 |
| C 成本为零 | **I/U（不支持）** | TB4/Wi-Fi/WWAN/sleep power 未测 |

---

## 9. 引用（精确路径/行号）

- BIOS/ACPI 方法：`snapshot/SD-gpe-diag/phase3/E3-bios-init.md:18-30,52-75,147-166,
  246-269,281-395,555-592`；`snapshot/Hackintosh-Diagnostics/E3B-INVESTIGATION/agents/F2-bios-root-cause.md:17-78,141-278,321-356,588-669`。
- Pin/GPE 语义：`snapshot/SD-gpe-diag/phase3/F3-intel-pinmap.md:15-47,96-125,
  184-250,447-558`；`snapshot/SD-gpe-diag/phase5/C-gpio-routing-audit.md:15-38,
  119-205,330-470`。
- 静态 GPIO descriptor：`snapshot/SD-gpe-diag/phase3/H3-runtime-consumers.md`
  （正确 tag `0x8C`，25 descriptors，无 324）。
- 兄弟审计：`snapshot/SD-gpe-diag/phase4/B-soimy-audit.md:19-37,144-175,545-634`；
  `snapshot/SD-gpe-diag/phase4/C-compat-matrix.md:20-42,93-207`。
- 物理网络：`snapshot/SD-gpe-diag/phase5/D-physical-net-review.md:10-41,202-379`；
  `snapshot/SD-gpe-diag/phase5/CANDIDATE-TABLE.md:1-68`。
- 公开案例：`snapshot/SD-gpe-diag/phase3/G3-public-cases.md:10-56,153-170,428-429`。
- 早期现场记录（需带 errata 阅读）：`snapshot/SD-gpe-diag/thunder-research/*.md`；
  原始日志/表不发布。
- 本机 macOS 单机结果：`evidence/phase8/LAYER1-RESULT.md`,
  `evidence/phase8/LAYER2A-RESULT.md`, `evidence/phase8/README.md`。
- 冻结更正：`errata/ERRATA-20261129.md`（E-1..E-4）。

> **不再重复：** 15 MB CAB 解密/Ghidra、BIOS 8.90 刷写、boardview 购买/绕过、
> soimy 安装器直接移植、旧 `SSDT-G83-GEN0.dsl`。
