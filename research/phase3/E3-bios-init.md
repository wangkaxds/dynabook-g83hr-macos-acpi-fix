# E3 — BIOS 8.60/8.90 GPIO 初始化与 GPE 使能来源调查

> **ERRATA:** `SGWP` writes `PADCFG1[13:10]` (TERM), **not** PMODE; `SPMV`
> writes PMODE. See `errata/ERRATA-20261129.md` E-2 before citing.

> **只读调查声明**：本轮未写任何寄存器/sysfs/EFI/ACPI/BIOS/EC，未重启，未执行任何
> updater。`bios_v860.exe` / `bios_v890.exe` 只作为 PE 文件静态解析；`CAB` 未解密、
> 未运行、未刷写。没有 Linux 启动、没有硬件写入。
>
> 机器：Dynabook G83/HR，board string `PCR10N`，SKU `A6G9HREAD521`，BIOS 8.60
> （SMBIOS 日期 07/19/2023），TGL-LP i7-1165G7；DSDT SHA256
> `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`。
>
> 证据等级：**L1** 直接观察（文件/行号/字节/URL）；**L2** 高置信（多源一致或
> 位级精确匹配）；**L3** 假设（给出证伪条件）；**L4** 已排除/不支持（给出测试）。

---

## 0. 结论（先看这里）

1. **L2 — GPP_E_4 的 `PADCFG0` 与 `GEN` 是 Intel EDK2 GPIO 库
   `GpioIntSci` 表项的标准输出；`PADCFG1` 的 TERM=0 与 `GpioTermNone`
   一致，INTSEL/IOSSTATE 是保留位。不是随机/未初始化值。**
   `PADCFG0=0x00080102` 位级等于 `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)`
   的 DW0（`0x00080100`）加上只读的 `RXSTATE=1`；同一表项还会让
   `GpioSetPadConfig()` 写 `GPI_GPE_EN` bit4=1。EDK2 `GpioConfig.h` 原文：
   “If GPIO is set to cause an SCI then also GPI_GPE_EN is enabled for this pad.”

2. **L2 — 在 EDK2 的代码路径上，Pad 配置与 GPE 使能不是两个独立决定，而是
   同一个 `GPIO_INIT_CONFIG` 表项的两个输出。**
   `GpioSetPadConfig()` 先写 `PADCFG0/1`，再写 `HOSTSW_OWN`，然后按
   `InterruptConfig & GpioIntSci` 写 `GPI_GPE_EN`。因此“谁把 E4 配成 SCI”与
   “谁打开 E4 的 GEN”最可能是同一处板级 GPIO 表/同一轮 GPIO 初始化。

3. **L2 — 目标值与该路径逐位吻合。**
   `HOSTSW_OWN` bit4=0 与 `GpioHostOwnAcpi` 一致；`PAD_OWN=0` 是 host domain
   （不是 CSME/ISH），所以 `GpioSetPadConfig()` 的 `GpioIsPadHostOwned()` 检查
   会通过。`GpioIntSci`（0x9）同时给出 `ROUTE_SCI=1` 与 `GEN=1`；
   `GpioIntApic`（0x11）则只会给 `ROUTE_IOAPIC=1`、`GEN=0`。目标不是 APIC 路由。

4. **L2 — GPP_E 组不在 1-tier GPE 映射中，因此走 2-tier master GPE 0x6F。**
   E3b 读到 `PNVA: GEI=[2,3,5] GED=[0,0,0]`；group 14 不在 GEI，AML `GGPE()`
   返回 `0x6F`；TGL 头文件明确 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`，并说明
   `_L6F` 必须检查所有非 1-tier 组的 `GPI_GPE_STS/GPI_GPE_EN`。本机 `_L6F→AL6F`
   只处理 `PSWP/WLWK/WWKP/PSW2`，`CPRT=0` 跳过 `P0L6..P3L6`，没有 E4。

5. **L1/L2 — OSYS/_OSI 不是 pad 配置的原因。**
   `OSYS` 在 `_SB.PC00._INI`（DSDT 25503–25555）由 `_OSI("Windows …")` 写入；
   本机 `OSYS=0x07DF`。它只影响 AML `_CRS` 的资源类型（`Interrupt` vs `GpioInt`）
   和其他 AML 分支，不写 `PADCFG0` 的 SCI/TX/RX 位，也不写 `GPI_GPE_EN`。
   AML 的 `CAGS` 只写 `STS`，`ISME` 只读 `STS/GEN`，`SHPO` 写 `HOSTSW_OWN`，
   `SGRA` 写 `PADCFG0` bit20，`SGWP` 写 PMODE 位；没有 E4 调用者，也没有 GEN 写者。
   `_PTS/_WAK` 也不碰 GPIO/GPE。Pad 配置发生在 OS 之前。

6. **L1 — 8.60/8.90 的 updater 是 Delphi `CabExecutorEx.exe`，不是固件镜像。**
   两者都是 PE32 i386、11 个 section、Delphi compiler 29.0
   （`22.0.19027.8951`）；资源 `/10/CAB` 分别是 9,310,208 / 15,070,384 字节，
   熵 8.000，无 `MSCF/PK/_FVH/DSDT/SSDT/有效 MZ`，16 字节对齐，无重复
   16 字节块。`/10/OPT` 224 字节也不透明。

7. **L1 — updater 只做签名校验，没有可见的解密 API/表。**
   动态加载 `WINTRUST.DLL`/`CRYPT32.DLL`，只出现 `WinVerifyTrust`、
   `CryptQueryObject`、`CryptMsgGetParam`、`CryptMsgClose`；没有
   `CryptDecrypt`/`CryptImportKey`/`BCrypt*`；EXE 内没有 AES S-box 或 SHA-256
   K 常量。外层 stub 很可能把 CAB 交给驱动/BIOS Guard/ME，或 CAB 本身是签名
   capsule；**静态解密不可行**。

8. **L3 — 8.90 是否修复 0x6F/g14p4：无法判定。**
   没有 8.90 DSDT/SSDT/SPI dump；8.90 与 8.60 的 `.text` 只差 3.129%
   （72,509/2,317,312 字节，最大连续差异 307 字节），`.rsrc` 的增长几乎全部是
   CAB（+5,760,088 vs CAB +5,760,176）。官方 release notes 没有 GPIO/GPE/ACPI/
   SCI 字样。不能声称 8.90 会修，也不能声称不会修。

9. **L3 — 具体 SKU/板级分支仍未知。**
   两个 updater 都没有 `PCR10N`/`A6G9H`/`G83/HR`/`A010D` 明文，只有一个 CAB；
   8.90 的 CAB 大 5,760,176 字节。公开 TGL-U RVP GPIO 表有 E3/E7/E8/E22/E23，没有 E4。
   E4 是 OEM 板级表、另一 SKU 表或 FSP 默认，而不是公开 RVP 表的原样条目。
   具体板级 net 仍是 L3；不要从默认 pin 名或 GNVS 零命中直接命名。

### 0.1 相对 F2 的增量

- F2 说“`GPI_GPE_EN` 最可能由固件写”；本轮把它落到 EDK2
  `GpioSetPadConfig()` 的具体代码/位编码：`GpioIntSci` 同时写
  `RX_SCI_ROUTE` 和 `GPI_GPE_EN`，不是两个独立写者。
- F2 对 `PADCFG1=0x30` 只作保留；本轮确认是 `INTSEL=48`、`TERM=0`，
  并说明 `INTSEL` 不在 `GpioSetPadConfig()` 的 DW1 mask 内（参考实现），
  所以它是默认/残留，不是 pull。
- F2 说 `HOSTSW_OWN=0` 是 ACPI owned；本轮补充 `GpioIsPadHostOwned()` 只看
  `PAD_OWN`，所以 `PAD_OWN=0`（host domain）允许 `GpioSetPadConfig()` 配置。
- F2 说 8.90 CAB 不透明；本轮补充 PE/资源/导入/`.text` diff/CAB 结构，
  并确认 standalone CAB 与 EXE 内 `/10/CAB` 资源逐字节相同。
- 新增 sibling G83/HS EFI 的本地观察（§5.6）：同一个 `A010D` 家族，
  但没有 `_L6F`/0x6F/GPP_E4 patch；作为 SKU 分支的 L3 线索，不是结论。

---

## 1. 工件、哈希与基线

### 1.1 本地文件（本轮独立复算 SHA256）

| 文件 | 大小 | SHA256 |
|---|---:|---|
| `BIOS/v890/bios_v890.exe` | 17,798,112 | `0da776453a852d0bc6a0c50bf2adeb766cc4b1daecdf44972b37de1b9918725b` |
| `BIOS/v890/res_1_1_15070384.bin`（`/10/CAB` 原始字节） | 15,070,384 | `98a64e80ca16f4a08e73fe9319a70df754907fbcc9a94541f39e8e37370951af` |
| `BIOS/v890/candidate_15mb.bin`（旧失败变换，非证据） | 15,070,384 | `fb40f7172b7a4eb506b6c1ca5fc07ba0e86818280d0e24416681900eeb588802` |
| `E3B-INVESTIGATION/agents/scratch/F2/bios_v860.exe` | 12,037,696 | `4d9d768add6891c56c48cbdaa34e1f69d78904943fc8b19836307cbdfe83f89f` |
| `E3B-INVESTIGATION/agents/scratch/F2/cab_v860.bin` | 9,310,208 | `3c697103282941f64edce8ade9926b6d8415a7df0ccf88c712273d8926aa2306` |

已复核：`res_1_1_15070384.bin` 和 `cab_v860.bin` 分别与各自 EXE 的
`/10/CAB` 资源**逐字节相同**（两者的 CAB 资源都从 RVA `0x2A2330` / 文件偏移
`0x295D30` 开始，长度分别为 15,070,384 / 9,310,208）。这说明 standalone
CAB 不是另一次下载/变换，而是 EXE 内的原始资源。

`bios_v890.exe` 与官方 HEAD 一致（17,798,112 字节，`Last-Modified: 2026-02-25`，
访问日期 2026-11-28）。`bios_v860.exe` 的直接 URL 仍返回 200（12,037,696 字节，
`Last-Modified: 2023-08-11`）。本机运行中的 8.60 ACPI 表是完整的 8.60 基线；
8.60/8.90 的 CAB 都不是可读的 firmware/SPI image。

> **版本歧义（重要）**：`g83/xxv`、`g83/xxw` 页面也列了一个 2026 年的
> “BIOS V8.60”（约 20.8 MB，覆盖 G83/KU/KV/KW/KY、GCX83/V 等），**不是**
> 本机 `g83/xxp` 的 8.60 分支。本报告只用 `xxp` 的 `bios_v860.exe`
> （12,037,696 字节，SHA256 `4d9d768a…`）和本机运行的 8.60 ACPI。
> 不要把 2026 年的 xxv/xxw “8.60” 与本机 8.60 混用。

### 1.2 ACPI/SMBIOS 基线

- DSDT：`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`，SHA256 `b97a49fa…`。
- SSDT：同目录 11 个静态表；`SSDT-5.dsl` OEM Table ID `TglU_Rvp`。
- GNVS：`DSDT.dsl:668`，`OperationRegion (GNVS, SystemMemory, 0x59AED000, 0x0ABD)`；
  GPIO 字段在 `DSDT.dsl:1054-1061`。
- PNVA：`DSDT.dsl:9464`，`OperationRegion (PNVA, SystemMemory, PNVB, PNVL)`；
  `LPCB/GEI0..2/GED0..2` 在 `DSDT.dsl:9520-9526`。
- E3b raw：`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`（12/12 SHA256 OK）。

---

## 2. 8.60/8.90 包的身份与结构

### 2.1 PE 身份（L1）

| 项 | 8.60 | 8.90 |
|---|---|---|
| 文件大小 | 12,037,696 | 17,798,112 |
| `FileVersion` | `8.60.0.0` | `0.8.9.0` |
| `OriginalFilename` | `P010Dv860.exe` | `P010Dv890.exe` |
| `InternalName` 后缀 | `08600520` | `08900530` |
| `ProductVersion` | `5.1.1` | `5.2.1` |
| PE 类型 | PE32 GUI i386 | PE32 GUI i386 |
| Sections | 11 | 11 |
| Delphi 编译器 | 29.0 (`22.0.19027.8951`) | 29.0 (`22.0.19027.8951`) |
| `.text` 大小 | 2,317,312 | 2,317,312 |
| `/10/CAB` | 9,310,208 | 15,070,384 |
| `/10/OPT` | 224 | 224 |

关键字符串/结构（L1）：

- 文件偏移 `0x24a032` 的导出 DLL 名是 **`CabExecutorEx.exe`**；唯一导出名是
  `TMethodImplementationIntercept`（Delphi 运行时符号，不是 updater 的功能导出）。
- 文件偏移 `0x292826` 的 UTF-16 字符串是 **`Cabinet Executor`**；附近还有
  `MS UI Gothic`、`msctls_progress32`、`Progress1`，说明这是一个带进度条的
  Delphi GUI 解包/执行器。
- 导入（节选）：`FindResourceW`、`LoadResource`、`LockResource`、
  `SizeofResource`、`CreateProcessW`、`ShellExecuteExW`、`GetTempPathW`、
  `WinVerifyTrust`、`CryptQueryObject`、`CryptMsgGetParam`、`CryptMsgClose`。
- **没有** `CryptDecrypt`、`CryptEncrypt`、`CryptImportKey`、`CryptAcquireContext`、
  `BCrypt*` 导入；`.text` 内也没有 AES S-box（`63 7c 77 7b …`）或 SHA-256 K
  常量（`42 8a 2f 98 …`）。

这与外层是通用的 “Cabinet Executor” 解包/启动器一致，不是 BIOS 固件本身；
它可能把 `/10/CAB` 落盘后交给另一个组件/驱动/BIOS Guard 路径。

### 2.2 资源树（L1）

8.90 的关键资源：

| 资源 | RVA | 大小 |
|---|---:|---:|
| `/10/CAB/1033` | `0x2A2330` | **15,070,384** |
| `/10/OPT/1033` | `0x11017F0` | **224** |
| `/10/TINPUTBOX/0` | `0x11018D0` | 1,116 |
| `/10/TMSGBOXFORM/0` | `0x1101D2C` | 1,718 |
| `/16/1/1033` (VERSION) | `0x11024D8` | 904 |
| `/24/1/1033` (manifest) | `0x1102860` | 1,614 |

`TINPUTBOX`/`TMSGBOXFORM` 是明文 Delphi DFM；`/16/1` 是明文 VERSIONINFO；
`/24/1` 是明文 manifest（`requireAdministrator`）。只有 `CAB` 与 `OPT` 不透明。

### 2.3 CAB/OPT 格式（L1 观察，L3 解释）

`/10/CAB`：

- 8.90：15,070,384 字节；8.60：9,310,208 字节；两者都是 16 的整数倍。
- 整体熵 **8.0000**；每 64 KB 熵也都是 8.0。
- 16 字节块重复数 **0**（不是 AES-ECB 的重复块特征）。
- 头 256 字节无任何已知容器/固件签名：无 `MSCF`、`PK\x03\x04`、`_FVH`、
  `DSDT`、`SSDT`、有效 `MZ`；无有效的 zstd/lz4/xz/bzip2/gzip 头
  （整段内有个别 gzip magic 随机命中，但不构成有效流）。
- 8.60 大小 `9,310,208 = 2273 × 4096`（页对齐）；8.90 大小
  `15,070,384 = 1,200 + 3679 × 4096`（不是页对齐）。这只是结构线索，不是结论。
- 首 16 字节随机；若假设“16 字节 IV + AES-CBC 密文”，长度正好成立
  （8.90 密文 15,070,368 = 941,898 块；8.60 密文 9,310,192 = 581,887 块）。
  但没有密钥/算法证据，**这只是 L3 假设**，不能当事实。

`/10/OPT`：224 字节，熵 7.14，首 2 字节 `81 05`；单字节 XOR、常见 key XOR、
zlib/raw-deflate/gzip 解压均失败。它可能是配置/选项 blob，也可能是密钥/签名
材料，但本轮无法解码。

### 2.4 静态提取的阻塞（明确）

1. **没有厂商密钥/BIOS Guard 解析器。** `CAB` 不是标准 Cabinet/ZIP，也不是
   明文 firmware volume；没有 `MSCF/_FVH/DSDT/SSDT`。
2. **外层 updater 没有可见的解密路径。** 只有 WinTrust/Crypt32 的签名校验
   API；没有 `CryptDecrypt`/`BCrypt*`，没有 AES/SHA 表。
3. **没有 SPI dump。** 不能从硬件读 8.60/8.90 的 firmware volume；也不能从
   已装 8.90 的机器取 `%COMMONAPPDATA%\dynabook\BIOS_Package` 残留。
4. **没有 8.90 ACPI。** 因此不能做 8.60 vs 8.90 的 `_L6F/AL6F`、GNVS、pad
   配置对比。

**结论（L2）**：在现有材料下，8.60/8.90 的固件/ACPI 静态提取不可行；
不要重复 15 MB CAB 的变换/解密路线。能做的低成本、可验证工作已经做完：
PE/资源/版本/字符串/熵/块结构/导入表/差异统计。

---

## 3. GPIO 初始化 / Pad 配置 / GPE 使能的固件路径

> 说明：目标 BIOS 是 AMI Aptio + Intel FSP 体系（SMBIOS Type 221 有
> `BIOS Guard`、`Reference Code - CPU/ME/PCH/SA`、`FSP Binary Version`；
> 见 F2 §1.1 与 `Captures/SysReport-20261127-0451/SMBIOS/DataV1.bin`）。
> 下面先给公开 Intel EDK2 参考实现的模块/函数链，再把目标寄存器值逐位对上。
> **目标固件的具体 AMI 模块名无法从 updater 看到；但寄存器语义与位级结果不依赖
> 模块名。** 目标模块身份标 L3，寄存器/代码语义标 L2。

### 3.1 参考模块地图

| 层 | 公开参考模块/函数 | 作用 | 与本机的关系 |
|---|---|---|---|
| Board GPIO table | `TigerlakeOpenBoardPkg/TigerlakeURvp/Library/PeiPlatformHookLib/PeiPlatformHooklib.c`：`GpioInitPreMem()`、`GpioInit()`、`ConfigureGpio()`；使用 `PcdBoardGpioTablePreMem`/`PcdBoardGpioTable` | 选择板级 pad 列表并调用 `GpioConfigurePads()` | 目标表项的最可能来源；具体表不可见 |
| PCH GPIO library | `TigerlakeSiliconPkg/Pch/Library/PeiDxeSmmGpioLib/GpioLib.c`：`GpioConfigurePads()` → `GpioSetPadConfig()` | 写 `PADCFG0/1`、`HOSTSW_OWN`、`GPI_GPE_EN`/NMI_EN | 目标值与该函数输出逐位吻合 |
| GPE routing | `GpioSetGroupToGpeDwX()`、`MISCCFG`；`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F` | 把 GPIO group 映射到 1-tier 或 2-tier master 0x6F | `GEI=[2,3,5]` 不含 group14 → 0x6F |
| GPE status/clear | `GpioClearGpiGpeSts()`/`GpioGetGpiGpeSts()`；AML `CAGS`/`ISME` | 清/读 `GPI_GPE_STS` | AML 没有 E4 调用者 |
| PCH GPE0 | `PchGpe`/`PchSmiDispatcher`；`GPE0_EN` bit 0x6F | 2-tier master 的 PCH 级使能 | 未直接读；`gpe6F` 计数只证明 `STS&EN` |
| FSP | TGL FSP-M/U 的 GPIO 配置表（`GpioConfigPtr` 等） | pre-mem pad 配置的可能写者 | 具体表不可见；与 EDK2 路径不互斥 |

> AMI Aptio 项目里常见的模块名还有 `PchGpio`/`BoardGpio`/`GpioPolicy` 等，
> 但命名因 OEM/项目而异；本轮**没有**目标固件 image，不能把这些通用名称
> 当作本机实际模块名。上表的函数/寄存器语义是公开可验证的；模块名是 L3。

### 3.2 `GpioSetPadConfig()` 到底写了什么（L2）

公开 EDK2 实现（Kabylake 代；`GPIO_CONFIG`/`GpioIntSci` 的语义在 Intel GPIO
库中稳定，TGL 头文件使用同一组定义）在 `GpioSetPadConfig()` 中依次做：

1. `GpioPadCfgRegValueFromGpioConfig()` 把 `GPIO_CONFIG` 转成 `PADCFG DW0/DW1`
   的 value/mask；
2. 写 `PADCFG0`、`PADCFG1`；
3. 写 `HOSTSW_OWN`；
4. 按 `InterruptConfig` 写 `GPI_GPE_EN`；
5. 按 `InterruptConfig` 写 `GPI_NMI_EN`；
6. 按 `LockConfig` 写 `PADCFGLOCK/TX`。

关键代码（`GpioLib.c:996-1006`）：

```c
GpiGpeEnRegMask = (GpioData->InterruptConfig & 0x1) << PadBitPosition;
GpiGpeEnReg     = ((GpioData->InterruptConfig & GpioIntSci) >> 3) << PadBitPosition;

Status = GpioWriteReg (
           GpioGpeEnableRegister,
           Group,
           DwNum,
           ~GpiGpeEnRegMask,
           GpiGpeEnReg
           );
```

`GpioConfig.h` 的枚举/文档（`GpioConfig.h:130-133,174,191`）：

- `GpioHostOwnAcpi = 0x1`，文档：“If GPIO is configured to generate SCI/SMI/NMI
  then this setting must be used for interrupts to work.”
- `GpioIntSci = 0x9`。
- “If GPIO is set to cause an SCI then also GPI_GPE_EN is enabled for this pad.”

`GpioIsPadHostOwned()`（`GpioLib.c:25-46`）检查的是 **`PAD_OWN`**（CSME/ISH 域），
不是 `HOSTSW_OWN`：

```c
GpioGetPadOwnership (GpioPad, &PadOwnVal);
if (PadOwnVal != GpioPadOwnHost) {
  return FALSE;
}
```

所以“`PAD_OWN=0`（host domain）+ `HOSTSW_OWN` bit4=0（ACPI owned）”是允许的：
`GpioSetPadConfig()` 通过 `PAD_OWN` 检查，然后把 `HOSTSW_OWN` 写成 ACPI。

### 3.3 由目标值反推 GPP_E_4 的 `GPIO_INIT_CONFIG`

| 字段 | 反推值 | 目标证据 |
|---|---|---|
| `GpioPad` | `0x090E0004`（`GPIO_VER2_LP` 编码：chipset `0x09`、group `0x0E`=14、pin 4） | g14/p4；TGL LP GPP_E base `0x090E`；公开 pins 头文件未列 E4（RVP 表不用它） |
| `PadMode` | `GpioPadModeGpio` | `PADCFG0.PMODE=0000` |
| `HostSoftPadOwn` | `GpioHostOwnAcpi`（SCI 要求；若默认已为 0，`Default` 也可给出相同位值） | `HOSTSW_OWN` bit4=0 |
| `Direction` | `GpioDirIn` | `TXDIS=1`、`RXDIS=0`、`RXSTATE=1` |
| `OutputState` | `GpioOutDefault` 或 `GpioOutLow`（两者都给出 TXSTATE=0） | `TXSTATE=0` |
| `InterruptConfig` | `GpioIntLevel \| GpioIntSci` | `RXEVCFG=00`（level）、`ROUTE_SCI=1`、`GEN=1` |
| `PowerConfig` | `GpioResetPwrGood` 或 `GpioResetDefault`（两者都可给 RST=00） | `PADCFG0[31:30]=00` |
| `ElectricalConfig` | `GpioTermNone` 或 `GpioTermDefault`（两者都可给 TERM=0） | `PADCFG1` TERM 位=0 |
| `LockConfig` | 未读 | `PADCFGLOCK/TX` 未在本轮采样 |

> 上表是“等效字段”反推：当寄存器默认值已经为 0 时，`Default` 枚举也会给出
> 相同位值。关键不是枚举名，而是最终 `PADCFG0/1/HOSTSW_OWN/GEN` 的位值。

`PADCFG0=0x00080102` 的位解码（TGL `GpioRegs.h` 的位定义）：

| 位 | 字段 | 值 | 含义 |
|---|---|---:|---|
| 31:30 | `RST_CONF` | `00` | PWROK |
| 28 | `RX_RAW1` | 0 | 不强制 RX=1 |
| 26:25 | `RX_LVL_EDG` | `00` | **level** |
| 23 | `RXINV` | 0 | 不反相 |
| 20 | `RX_APIC_ROUTE` | 0 | 不路由 IOxAPIC |
| **19** | **`RX_SCI_ROUTE`** | **1** | **路由 SCI** |
| 18 | `RX_SMI_ROUTE` | 0 | 不路由 SMI |
| 17 | `RX_NMI_ROUTE` | 0 | 不路由 NMI |
| 12:10 | `PAD_MODE` | `0000` | **GPIO** |
| 9 | `RXDIS` | 0 | RX 使能 |
| 8 | `TXDIS` | 1 | TX 关闭 |
| 1 | `RX_STATE` | 1 | 当前 RX 高 |
| 0 | `TX_STATE` | 0 | 当前 TX 低 |

`PADCFG1=0x00000030`：

- `INTSEL[6:0] = 0x30 = 48`；`IOSTERM=0`；`TERM=0`（等效 `GpioTermNone`）；
  `IOSSTATE=0`。
- **注意**：在该公开参考实现中，`GpioSetPadConfig()` 的 DW1 mask 只覆盖
  TERM/PADTOL，不写 INTSEL；所以 `INTSEL=48` 是保留值/默认值/之前配置的残留，
  不是 pull，也不是本轮 `GpioIntSci` 表项设置的。不要把 `0x30` 误读成上拉/下拉。
  （TGL 的具体 DW1 mask 未从目标固件取得；但 `PADCFG1` 的 TERM 位为 0 与
  `GpioTermNone` 一致，足以支持本结论。）

`HOSTSW_OWN=0x00002080`：bit4=0（E4 ACPI owned），bit7=1、bit13=1；
`PAD_OWN=0`（E4 的 2-bit/4-bit 字段都是 0，host domain，不是 CSME）。

### 3.4 Pad 配置 vs GPE 使能：分层表

| 层 | 寄存器 | 位 | 谁写 | 本机值 |
|---|---|---|---|---|
| Pad 功能 | `PADCFG0.PAD_MODE` | 12:10 | `GpioSetPadConfig` | 0 = GPIO |
| Pad 方向 | `PADCFG0.TXDIS/RXDIS` | 8/9 | `GpioSetPadConfig` | TX off, RX on |
| 触发/极性 | `PADCFG0.RX_LVL_EDG/RXINV` | 26:25/23 | `GpioSetPadConfig` | level, no invert |
| **SCI 路由** | **`PADCFG0.RX_SCI_ROUTE`** | **19** | **`GpioSetPadConfig`（`GpioIntSci`）** | **1** |
| 上拉/终端 | `PADCFG1.TERM` | 13:10 | `GpioSetPadConfig` | 0 = none |
| APIC 向量 | `PADCFG1.INTSEL` | 6:0 | 不由 `GpioSetPadConfig` 写 | 48（保留） |
| Host 归属 | `HOSTSW_OWN` | 4 | `GpioSetPadConfig`（`GpioHostOwnAcpi`） | 0 = ACPI |
| Pad 域 | `PAD_OWN` | pin 字段 | FSP/ME/strap | 0 = host domain |
| **GPIO GPE 使能** | **`GPI_GPE_EN`** | **4** | **`GpioSetPadConfig`（`GpioIntSci`）** | **1** |
| GPIO GPE 状态 | `GPI_GPE_STS` | 4 | 硬件置位；RW1C | 1 |
| 2-tier 主 GPE | `GPE0_EN` 0x6F | 7 | PCH GPE/ACPI 初始化或 OS | 未直接读；`gpe6F` 只证明 `STS&EN` |

**关键区分**：

- `PADCFG0.RX_SCI_ROUTE=1` 只表示“这个 pad 的输入事件路由到 SCI”，**不等于**
  GPE 已使能；`GPI_GPE_EN` 是独立寄存器的独立 bit。
- `GPI_GPE_EN` 也不等于 PCH 的 `GPE0_EN` 0x6F；后者是 2-tier master，第三层。
- 但在 EDK2 的 `GpioSetPadConfig()` 里，`GpioIntSci` 会**同时**写
  `RX_SCI_ROUTE` 和 `GPI_GPE_EN`；所以本机两个 bit 同时为 1 是预期结果，
  不是两个独立 bug。
- 反过来，`GpioIntApic`（0x11）会写 `RX_APIC_ROUTE=1` 而 `GEN=0`；
  `GpioIntSmi/Nmi` 也只写各自 route、`GEN=0`。本机 `SCI=1 + GEN=1` 唯一对应
  `GpioIntSci`（在标准 `GPIO_INT_CONFIG` 枚举中）。

### 3.5 为什么是 0x6F（2-tier master）

- E3b `PNVA`：`PCHS=2`、`LPCB=0xFD000000`、`GEI=[2,3,5]`、`GED=[0,0,0]`。
- `GGPE(group,pin)`（DSDT 10431–10460）：若 group 不在 `GEI/GED` 三元组中，
  直接 `Return (0x6F)`；group 14 不在，故 E4 走 0x6F。
- TGL 头文件：`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`；`GpioGetGpeNumber()`
  文档明确：“All GPIO pads which are not mapped to 1-tier GPE will be under one
  master GPE_111 which is linked to `_L6F`. … `_L6F` should check `GPI_GPE_STS`
  and `GPI_GPE_EN` registers for all GPIO groups not mapped to 1-tier GPE.”
- 本机 `_L6F`（DSDT 28729）只调用 `AL6F`，并在 `CPRT==1` 时调用
  `P0L6..P3L6`；`CPRT=0`，所以只剩 `AL6F`。`AL6F`（SSDT-5 2905–2946）只处理
  `PSWP/WLWK/WWKP/PSW2`，没有 E4，也没有 group14 循环。
- `CAGS`（DSDT 10791–10818）只对传入的单个 pad 写 `GPI_GPE_STS`；
  `ISME`（10820–10847）只读 `STS & GEN`。两者是通用助手，但**没有 E4 调用者**。
- `SHPO` 写 `HOSTSW_OWN`；`SGRA` 写 `PADCFG0` bit20（IOxAPIC route）；
  `SGWP` 写 PMODE 位。`SGRA` 的调用者是 `GPDI/GPI1/GPLI`，不是 E4；
  `SGWP` 没有调用者。它们都不写 `RX_SCI_ROUTE` 或 `GPI_GPE_EN`。
- `GEN=0x00010010` 同时有 bit4（E4）和 bit16（GPP_E_16）。E4 的
  `GpioSetPadConfig()` 只写 bit4、保留 bit16；bit16 是另一个表项/更早的
  firmware 写者打开的（L3）。既有审计称 E16 是 Linux `ISH_GP_7`、`GEN=1/STS=0`
  的第二个 ACPI-owned 孤儿；本轮未独立复核 E16 的 PADCFG/ownership。
  这也是 B1（只清 E4 GEN）的阻塞之一：E16 以后若 assert，0x6F 仍可能再触发。

因此：**固件把一个合法的 `GpioIntSci` 表项应用到了 g14p4，打开了
`GEN`；但 8.60 的 AML 没有对应的 consumer。** 这是“孤儿 GPE”的完整
固件/ACPI 解释。

---

## 4. OSYS/_OSI/OS 分支：不是 pad 配置的原因

### 4.1 OSYS 的来源（L1）

`DSDT.dsl:25503-25555`：

```asl
Method (_INI, 0, Serialized)
{
    Store (0x03E8, OSYS)
    If (CondRefOf (\_OSI, Local0))
    {
        If (_OSI ("Windows 2001")) { Store (0x07D1, OSYS) }
        ...
        If (_OSI ("Windows 2015")) { Store (0x07DF, OSYS) }
    }
    ...
}
```

本机 `OSYS=0x07DF`（E3b `e3b-gnvs/e3b.txt:71`），即 `_OSI("Windows 2015")`
为真。这个值只影响 AML 行为，不改变固件已经写好的 pad/GEN。

### 4.2 OSYS 影响什么（L1）

`OSYS` 的分支主要是 `_CRS` 资源类型选择。例如：

- `DSDT.dsl:63672, 63718, 63855, ...`：`If (LLess (OSYS, 0x07DC))` 时用
  `Interrupt`，否则用 `GpioInt`；涉及 `TPD0/TPL1/FPNT` 等。
- `DSDT.dsl:54119, 54288, 54689`：其他 AML 行为/PCIe 设备 `_STA` 分支。
- 没有任何 `_OSI`/`OSYS` 分支引用 g14p4，也没有写 `PADCFG0/GPI_GPE_EN`。

### 4.3 AML 对 GPIO 寄存器的写能力（L1）

| 方法 | 行号 | 写什么 | 是否可能写 E4 |
|---|---:|---|---|
| `CAGS` | 10791–10818 | `GPI_GPE_STS` 的单个 bit（RW1C） | 没有 E4 调用者 |
| `ISME` | 10820–10847 | 只读 `STS/GEN` | 只读 |
| `SHPO` | 10705–10746 | `HOSTSW_OWN` | 调用者是 AL6F 四 pad |
| `SGRA` | 10748–10767 | `PADCFG0` bit20（IOxAPIC route） | 调用者 GPDI/GPI1/GPLI |
| `SGWP` | 10769–10789 | `PADCFG0` PMODE 位 | 无调用者 |
| `GGPE` | 10431–10460 | 只读/返回 GPE 号 | 不写 |

`_PTS`（DSDT 7637）调用 EC/TPM/PCIe/SPTS；`_WAK`（7650）调用 SWAK/RWAK/NWAK/
TOAK/EWAK；都不碰 GPIO/GPE。

### 4.4 结论（L2/L4）

- **L4**：“OS 识别分支导致 pad 配置”不成立。Pad/GEN 是 pre-OS 固件写的；
  `OSYS` 只影响 AML `_CRS`/行为。
- **L4**：“AML 写了 E4 的 `GPI_GPE_EN`”不成立。全 DSDT/SSDT 没有 GEN 写者；
  `CAGS` 只写 STS，`SGRA` 只写 bit20，`SGWP` 只写 PMODE。
- **L3**：macOS/OpenCore 的 `_OSI` spoofing/SSDT-XOSI 可以改变 `OSYS` 和
  `_CRS` 的呈现，但不能改变固件已经写好的 `PADCFG0/GEN`。当前 #21
  `_L6F→XL6F` 是运行时 AML 屏蔽，不是固件修复。

---

## 5. SKU / Board GPIO Policy 分支

### 5.1 参考实现的板级选择机制（L2）

`TigerlakeOpenBoardPkg` 的 `PeiPlatformHooklib.c` 显示：

- `GpioInitPreMem()`：若 `PcdBoardGpioTablePreMem` 非 0，调用
  `ConfigureGpio((VOID *)PcdGet32(PcdBoardGpioTablePreMem), PcdGet16(...Size))`。
- `GpioInit()`：调用
  `ConfigureGpio((VOID *)PcdGet32(PcdBoardGpioTable), PcdGet16(...Size))`。
- `ConfigureGpio()`：`CreateGpioCheckConflictHob()` + `GpioConfigurePads()`。

也就是说，**板级 GPIO 表是 PCD/板级策略选择的**；多机型 BIOS 可以在不同
board ID/EC ID 下选不同表，也可以共用一张表。目标的具体选择逻辑在固件里，
updater 看不到。

### 5.2 本机的“表不按设备存在性裁剪”证据（L1/L2）

- `FPTT=0`（无指纹）但 `GFPI=0x090E0003`（GPP_E_3，指纹 IRQ）仍被赋值。
- `TPLT=0`（无 TrackPoint）但 `GPLI=0x090E0011`（GPP_E_17）、
  `GPLR=0x090E0006`（GPP_E_6）仍被赋值。
- `GBTI=0`（无 BT IRQ）但 `GBTK=GPP_B_4` 仍被赋值。
- 这些字段没有 AML writer（F2 §4.1），只能是固件静态初始化；说明固件的
  GPIO/GNVS 表**不按本 SKU 的设备存在性裁剪**。

### 5.3 公开 TGL-U RVP 表没有 E4（L1）

`GpioTableTigerlakeUDdr4Rvp.h`（edk2-devel Patch V3 4/8，
`https://www.mail-archive.com/devel@edk2.groups.io/msg27601.html`，访问
2026-11-28）中与本机相关的条目：

| RVP 条目 | 属性/注释 | 本机 GNVS |
|---|---|---|
| `GPIO_VER2_LP_GPP_E3` | `FPS_INT`，`GpioHostOwnGpio`、`GpioDirIn`、`GpioIntLevel\|GpioIntApic` | `GFPI=GPP_E_3` |
| `GPIO_VER2_LP_GPP_E7` | `EC_SMI_N`，`GpioHostOwnAcpi`、`GpioDirInInv`、`GpioIntLevel\|GpioIntSmi` | — |
| `GPIO_VER2_LP_GPP_E8` | `EC_SLP_S0_CS_N`，输出 | — |
| `GPIO_VER2_LP_GPP_E22` | `DISP_AUX_P_BIAS_GPIO`，输出 | — |
| `GPIO_VER2_LP_GPP_E23` | `DISP_AUX_N_BIAS_GPIO`，输出 | — |

该公开表**没有 `GPP_E4`**。所以 g14p4 不是 RVP 表的原样条目；它是 OEM 板级
表、另一 SKU 表或 FSP 默认 pad 配置。这与 F2 §4.3 的结论一致。

### 5.4 updater 里有没有 SKU 分支？（L1）

- 两个 updater 都没有 `PCR10N`、`A6G9H`、`G83/HR`、`A010D` 的 ASCII/UTF-16
  明文；`G83`/`PCR`/`SKU` 的少数命中是随机的代码字节，不是字符串。
- 8.60/8.90 都只有一个 `/10/CAB`；8.90 的 CAB 大 5,760,176 字节，可能是更多
  机型/EC 负载，但没有明文证据。
- 因此：**SKU 选择（如果存在）在 CAB/固件内部，不在外层 updater。** 具体
  哪个 SKU/可选设备对应 E4，仍是 L3。

### 5.5 候选机制（L3，不命名板级 net）

结合既有审计（`13-E3B-COMPREHENSIVE-AUDIT.md` §5）和本轮：

1. OEM 板级 GPIO 表为某个可选设备/另一 SKU 配的 SCI 输入，本 SKU 未装该设备；
2. 板级 strap/启动信号，BIOS 忘了在 boot 后关闭 SCI；
3. FSP 默认 pad 配置/极性配置错误（`RXINV=0` + `RXSTATE=1` + level，若板级
   信号是 active-low，idle high 会被当成持续有效）。

已知设备（触摸板、TrackPoint、指纹 IRQ/power、BT、WWAN/WLAN、SD、EC、
USB-C PD）已由既有审计排除；未知可选设备/strap 仍是 L3。**不要**从默认
pin 名（如 SATA_DEVSLP）或 GNVS 零命中直接命名 net。

### 5.6 本地 G83/HS sibling EFI（L1 观察，L3 解释）

本轮读到的 `sources/g83hs-efi/` 是一台 **G83/HS（i5-1135G7，TGL-LP）** 的
OpenCore EFI，不是 firmware dump（C3 引 I3 确认该 repo 没有 OEM ACPI dump）。
它的 config 里 DSDT patch 的 OEM Table ID 也是 `A010D`，说明与 G83/HR 同一
BIOS/ACPI 家族（C3 把 G83/HS 的 baseboard `A010D/0001` 标为 L2 第三方证据）；
但它的 ACPI 工作是：

- `SSDT-G83-RPWAKE.dsl`：把 `RP03/RP04/RP05/RP08` 的 `_PRW` 改名为 `XPRW`，
  在 Darwin 下不 arm 这些 GPIO wake source；注释说 RP03/04/05 是空端口、
  RP08 是 Realtek SD reader。
- `SSDT-G83-PWRWAKE.dsl`：给 `\_SB.PWRB` 补 `_PRW`，使用 EC GPE **0x6E**；
  注释说“EC _GPE was verified as 0x6E on this machine”。
- config 的 OS patch 是 `Windows 2013 -> Darwin`（`_OSI` 字符串替换），
  不是 `_OSI` 改名；这是典型的 OS 分支/`_CRS` 调整。
- **没有** `_L6F`/`0x6F`/`GPP_E4`/`GEN` 相关 patch。

**解释（L3）**：这与“0x6F/E4 孤儿是 SKU/板级特定，或该 sibling 没观察到”
一致；但 **不能** 用“EFI 里没有 patch”证明 sibling 没有该问题——它不是
firmware dump，用户也可能没遇到/没处理。它只说明：同一 `A010D` 家族的
G83/HS 的 macOS 方案**没有出现** `_L6F→XL6F` patch，和本机 C 基线不同；
这不证明 sibling firmware 没有 E4 孤儿。这为 Agent C（sibling configs）
提供了一个可对照的本地样本。

官方 8.90 包同时覆盖 G83/HR 与 G83/HS（F2/C3），所以若两者的 GPIO 表不同，
差异只能在同一个 CAB 的固件内部按 board ID 选择，不能从 updater 的明文看出。
这也是为什么 §5.4 的“updater 里没有 SKU 分支”不等于“固件里没有 SKU 分支”。

另：`sources/PL_G83_Jp_r01.pdf` 是 G83 的 parts list，含
`A5A0048128K0/A5A0048126L0/A5A0048126M0` 等 `PCB MOTHER BOARD ASSY` 料号，
但**没有** GPIO/net 名；它不能用来命名 GPP_E_4 的板级信号。

---

## 6. 8.60 vs 8.90：能说什么、不能说什么

### 6.1 能说的（L1）

- 8.60 本机 ACPI 基线完整；DSDT/SSDT 可读，`_L6F/AL6F`、GNVS、pad 值都可核对。
- 8.60/8.90 updater 的 `.text` 同为 2,317,312 字节；差异 72,509 字节
  （3.129%），最大连续差异 307 字节，≥64 字节的差异段 258 个；没有大块新增
  函数/资源，像是重建/版本变化，而不是单点 GPIO 补丁。
- `.rsrc` VirtualSize 从 9,415,256 增到 15,175,344（+5,760,088）；CAB 从
  9,310,208 增到 15,070,384（+5,760,176）；差 88 字节。增量几乎全在 CAB
  负载，不在外层代码。
- 官方 release notes（8.90/8.70/8.60）没有 GPIO/GPE/ACPI/SCI 字样：
  - 8.90：USB-C 端口扩展/RGB LAN 有线 LAN 网络启动稳定性；关机功耗控制。
  - 8.70：Intel SA-00828。
  - 8.60：动作稳定性、供电控制、充电控制；Intel SA-00688/SA-00717。

### 6.2 不能说的（L3/阻塞）

- **不能**说 8.90 会修 0x6F/g14p4；也**不能**说不会修。没有 8.90 DSDT/SSDT/
  SPI dump，CAB 不透明。
- **不能**从 CAB 大小、`08900530` 后缀（疑似 EC 5.30）或 release notes
  推断 ACPI/GPIO 改动。
- **不能**用刷 BIOS 的方式验证；本轮禁止刷写。

### 6.3 可验证判据（拿到 8.90 数据后）

| # | 判据 | 方法 | 若成立 | 若不成立 |
|---|---|---|---|---|
| 1 | 8.90 `_L6F/AL6F` 是否新增 E4 处理 | 8.90 SPI dump/`BIOS_Package` → `iasl -d` → grep `AL6F/ISME/CAGS/0x000E0004` | 新增 `ISME/CAGS(0x000E0004)` 或 group14 循环 → 针对性修复 | 仍只有四 pad → ACPI 未修 |
| 2 | 8.90 是否清 `GEN` bit4 或改 E4 pad | 8.90 启动后 E3b 只读脚本读 `0xFD6A0AB0/0xFD6A016C/0xFD6A00BC` | `GEN` bit4=0 或 `RXEVCFG=disabled` 或 `SCI=0` → pad 层修复 | 值不变 → pad 层未修 |
| 3 | 8.90 GNVS 是否裁剪 | 读 0x465–0x47D；对比 `GFPI/GPLI/GPLR/FPTT` | absent-device 字段被清零 → 表被裁剪 | 仍 `FPTT=0/GFPI=gE3` → 静态残留仍在 |
| 4 | 8.90 ACPI 是否重建 | `acpidump`/`iasl` 头（OEM revision/date） | ACPI 重建且 E4 相关变化 → 可能修 | ACPI 未变 → 不是 ACPI 修复 |
| 5 | 8.90 疑似 EC 5.30 是否改变板级信号 | 对比 EC 版本/行为；观察 `STS` 是否再置位 | EC 停止驱动 E4 → storm 可能停止（非 ACPI 修复） | EC 无关 → 不修 |
| 6 | release notes 是否提到 GPIO/GPE/ACPI/SCI | 官方页面 | 直接证据 | 当前没有（弱阴性） |

**最可靠**：拿一台已装 8.90 的同型 G83/HR，做只读 SPI dump 或取
`%COMMONAPPDATA%\dynabook\BIOS_Package` 残留；`acpidump`/`iasl` 对比
DSDT/SSDT，并用 E3b 只读脚本读 pad/GEN。**不要刷 BIOS。**

---

## 7. 证据等级与证伪条件

### L1 — 直接观察

1. 本机 BIOS 8.60 / G83/HR / `PCR10N` / `A6G9HREAD521` / DSDT `b97a49fa…`。
2. g14p4：`PADCFG0=0x00080102`、`PADCFG1=0x30`、`STS=0x14`、`GEN=0x10010`、
   `HOSTSW_OWN=0x2080`、`PAD_OWN=0`（`e3b-pad/e3b.txt:78-83`）。
3. `PNVA`：`PCHS=2`、`LPCB=0xFD000000`、`GEI=[2,3,5]`、`GED=[0,0,0]`
   （`e3b-pad/e3b.txt:41`）。
4. `_L6F→AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2`；`CPRT=0`；无 E4/group14。
5. `CAGS` 只写 STS；`ISME` 只读 STS/GEN；`SHPO` 写 HOSTSW；`SGRA` 写
   PADCFG0 bit20；`SGWP` 写 PMODE；无 E4 调用者。
6. `OSYS` 在 `_SB.PC00._INI` 由 `_OSI` 写入；本机 0x07DF；`OSYS` 分支只影响
   `_CRS`/AML。
7. 8.60/8.90 updater 的 PE/资源/版本/字符串/导入；CAB 9,310,208 / 15,070,384，
   熵 8.000，无标准容器/固件签名；`OPT` 224 字节不透明。
8. `.text` diff 72,509/2,317,312（3.129%），最大连续 307 字节；`.rsrc` 增长
   5,760,088，CAB 增长 5,760,176。
9. 官方 release notes 无 GPIO/GPE/ACPI/SCI。

### L2 — 高置信推断

1. **目标 pad/GEN 组合是 EDK2 `GpioIntSci` 表项的标准输出**；`PADCFG0` 位级
   等于 `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)` + RXSTATE；
   `GEN=1` 是 `GpioIntSci` 的伴随结果。
2. **`GpioSetPadConfig()` 同时写 PADCFG0/1、HOSTSW_OWN、GEN**；因此
   “pad 配置”和“GPE 使能”在该路径上由同一表项决定。
3. **`HOSTSW_OWN=0` 是 `GpioHostOwnAcpi`；`PAD_OWN=0` 是 host domain**，
   两者不矛盾；`GpioIsPadHostOwned()` 只看 `PAD_OWN`。
4. **GPP_E 不在 1-tier，走 2-tier 0x6F**；`_L6F` 应检查所有非 1-tier 组的
   `STS/GEN`，但本机 AML 只覆盖四个 RVP wake pad。
5. **8.60 的 ACPI 没有 g14p4 consumer**；`GEN` 是固件开的，AML 只清 STS
   （且没有 E4 调用者）。
6. **8.90 是否修复未知**；updater 外层没有可见的 GPIO 补丁或解密路径。

### L3 — 假设（需外部数据）

1. E4 是 OEM 板级表为某个可选设备/另一 SKU 配的 SCI 输入；本 SKU 未装该设备。
2. E4 是板级 strap/启动信号，BIOS 忘了在 boot 后关闭 SCI；STS 可能是一次性 latch。
3. `RXINV=0` + `RXSTATE=1` + level 是极性错误；若板级信号 active-low，idle high
   会被当成持续有效。
4. `PADCFG1.INTSEL=48` 是默认/残留值；不影响 SCI 功能，但来源未定。
5. CAB 是 16 字节 IV + AES-CBC/CTR 或 BIOS Guard capsule；无密钥/格式证据。
6. 8.90 EC 5.30 可能间接改变 E4 的板级信号；ACPI handler 缺失仍存在。

### L4 — 已排除/不支持

1. “OSYS/_OSI 分支导致 pad 配置”：pad/GEN 是 pre-OS；OSYS 只影响 `_CRS`。
2. “AML 写了 E4 的 GEN”：全 DSDT/SSDT 没有 GEN 写者；`CAGS` 只写 STS。
3. “随机/未初始化 pad”：值精确匹配标准 `GpioIntSci` 表项。
4. “CAB 是标准 CAB/ZIP”：无 `MSCF/PK` 头；zlib/raw-deflate/gzip 和单字节
   XOR 失败。
5. “updater 外层有 GPIO/GPE 修复证据”：无 GPIO/GPE/ACPI 字符串；`.text`
   差异无大块新增。
6. “`GpioIntApic` 也能解释 `SCI=1+GEN=1`”：`GpioIntApic` 给 APIC route、
   `GEN=0`；只有 `GpioIntSci` 同时给 SCI+GEN。

---

## 8. 阻塞清单与下一步

### 8.1 阻塞（明确）

1. **8.60/8.90 firmware/SPI image 没有。** 只有 opaque updater；CAB 无标准
   容器/固件签名；没有厂商密钥/BIOS Guard 解析器。
2. **8.90 ACPI/SSDT 没有。** 不能对比 `_L6F/AL6F`、GNVS、pad。
3. **没有 boardview/schematic。** GPP_E_4 的板级 net 仍是 L3。
4. **没有动态 SSDT dump。** `/sys/firmware/acpi/tables/dynamic/` 可能有隐藏
   handler；本轮未取。
5. **没有 Windows ACPI/GPIO trace。** 不能观察 Windows 下的 GPE 行为。
6. **没有直接读 PCH GPE0 STS/EN 0x6F。** `gpe6F` 计数只证明 `STS&EN`；不能
   区分“持续高”与“一次性 latch”。
7. **没有 `PADCFGLOCK/TX`、`REVID`、`PADBAR`、E16 PADCFG/ownership。** T1
   只读扫描可补。
8. **8.90 机器没有。** 不能验证 8.90 是否修；不能刷 BIOS 做实验。

### 8.2 下一步（只读）

1. **拿 8.90 ACPI/SPI**：已装 8.90 的同型 G83/HR 只读 SPI dump，或
   `%COMMONAPPDATA%\dynabook\BIOS_Package` 残留；`acpidump` + `iasl`；按 §6.3
   判据对比。**不要刷 BIOS。**
2. **E3b-2 T1/T2**：全 GPP_E 扫描、E16、`PADCFGLOCK/TX`、`PADBAR/REVID`、
   PCH GPE0 0x6F、方法对比、高频 RX/STS/GEN 采样。区分持续高 vs latch。
3. **动态 SSDT**：Linux 下 dump `/sys/firmware/acpi/tables/dynamic/`；确认没有
   g14p4 handler。
4. **EC 版本/行为**：读 SMBIOS Type 221 的 `EC FW Version`；对比 8.90
   `InternalName` `08900530`；确认疑似 EC 5.30 是否可能影响 E4。
5. **不要**重复 15 MB CAB 解密/Ghidra；没有密钥/SPI dump 时该路线没有新信息。

---

## 9. 附录：文件、行号、URL、命令

### 9.1 本地文件/行号

| 内容 | 位置 |
|---|---|
| GNVS OperationRegion | `Captures/.../ACPI/DSDT.dsl:668` |
| GNVS GPIO 字段 | `DSDT.dsl:1054-1061` |
| PNVA OperationRegion | `DSDT.dsl:9464` |
| `LPCB/GEI0..2/GED0..2` | `DSDT.dsl:9520-9526` |
| `_PTS` / `_WAK` | `DSDT.dsl:7637` / `7650` |
| `GGPE` | `DSDT.dsl:10431-10460` |
| `SHPO` | `DSDT.dsl:10705-10746` |
| `SGRA` | `DSDT.dsl:10748-10767` |
| `SGWP` | `DSDT.dsl:10769-10789` |
| `CAGS` | `DSDT.dsl:10791-10818` |
| `ISME` | `DSDT.dsl:10820-10847` |
| `_SB.PC00._INI`/OSYS | `DSDT.dsl:25503-25555` |
| `_L6F` | `DSDT.dsl:28729-28771` |
| `AL6F` | `SSDT-5.dsl:2905-2946` |
| E3b pad 值 | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:78-83` |
| E3b PNVA | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:41` |
| E3b GNVS OSYS | `raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt:71` |

### 9.2 公开 URL（访问日期 2026-11-28）

- TGL `GpioPinsVer2Lp.h`/`GpioRegs.h`（含 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`、
  GPP_E `GPI_GPE_STS=0x14C`/`GPI_GPE_EN=0x16C`/`PADCFG_OFFSET=0xA70`）：
  `https://www.mail-archive.com/devel@edk2.groups.io/msg27348.html`
- TGL `TigerlakeOpenBoardPkg` 板级 GPIO hook（`PcdBoardGpioTable`/
  `PcdBoardGpioTablePreMem`/`GpioConfigurePads`）：
  `https://www.mail-archive.com/devel@edk2.groups.io/msg27432.html`
- TGL-U RVP GPIO 表（无 GPP_E4）：
  `https://www.mail-archive.com/devel@edk2.groups.io/msg27601.html`
- EDK2 `GpioLib.c`（`GpioSetPadConfig`/`GPI_GPE_EN`；Kabylake 代参考实现）：
  `https://raw.githubusercontent.com/tianocore/edk2-platforms/devel-MinPlatform/Silicon/Intel/KabylakeSiliconPkg/Pch/Library/PeiDxeSmmGpioLib/GpioLib.c`
- EDK2 `GpioConfig.h`（`GpioIntSci`/`GpioHostOwnAcpi`/`GPI_GPE_EN` 文档）：
  `https://raw.githubusercontent.com/tianocore/edk2-platforms/devel-MinPlatform/Silicon/Intel/KabylakeSiliconPkg/Pch/Include/GpioConfig.h`
- EDK2 `GpioLib.h`（`GpioGetGpeNumber` 2-tier 0x6F 文档）：
  `https://raw.githubusercontent.com/tianocore/edk2-platforms/devel-MinPlatform/Silicon/Intel/KabylakeSiliconPkg/Pch/Include/Library/GpioLib.h`
- Coreboot `gpio.c`（`gpi_enable_gpe` 只在 `ROUTE_SCI` 时写 GEN）：
  `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/gpio/gpio.c`
- Coreboot `gpio_defs.h`（`PAD_CFG_GPI_SCI` 位定义）：
  `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/include/intelblocks/gpio_defs.h`
- Coreboot TGL community（GPP_E base 320，E4=324）：
  `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/gpio.c`
- Linux v6.12 `pinctrl-tigerlake.c`（GPP_E pin 226–250，pad base 320）：
  `https://raw.githubusercontent.com/torvalds/linux/v6.12/drivers/pinctrl/intel/pinctrl-tigerlake.c`
- 官方 BIOS 页面：
  `https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm`
- 8.90 updater：
  `https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v890.exe`
- 8.60 updater：
  `https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v860.exe`

### 9.3 本轮只读命令/方法（节选）

```bash
# 本地哈希/大小
shasum -a 256 BIOS/v890/* E3B-INVESTIGATION/agents/scratch/F2/*

# PE 头/资源/导入（自定义 Python 解析，非反编译）
python3 - <<'PY'
# PE section/resource/import parsing; CAB/OPT entropy; AES/SHA table scan
PY

# CAB/OPT 熵/块/签名
python3 - <<'PY'
# entropy, 16-byte duplicate blocks, known magic scan
PY

# ACPI OSYS/_OSI/AML GPIO 写者
grep -n "OSYS\|_OSI" DSDT.dsl
grep -nE "CAGS|ISME|SHPO|SGRA|SGWP|GPI_GPE" DSDT.dsl SSDT-*.dsl

# 公开源码（只读 curl）
curl -s https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/gpio/gpio.c
curl -s https://raw.githubusercontent.com/tianocore/edk2-platforms/devel-MinPlatform/Silicon/Intel/KabylakeSiliconPkg/Pch/Library/PeiDxeSmmGpioLib/GpioLib.c
```

### 9.4 关键代码引用（公开 EDK2，L2 依据）

`GpioLib.c`（`GpioSetPadConfig`，行号见文件）：

```c
GpiGpeEnRegMask = (GpioData->InterruptConfig & 0x1) << PadBitPosition;
GpiGpeEnReg     = ((GpioData->InterruptConfig & GpioIntSci) >> 3) << PadBitPosition;
Status = GpioWriteReg (GpioGpeEnableRegister, Group, DwNum,
                       ~GpiGpeEnRegMask, GpiGpeEnReg);
```

`GpioConfig.h`：

```c
GpioHostOwnAcpi = 0x1,   // SCI/SMI/NMI 必须用 ACPI ownership
GpioIntSci      = 0x9,   // SCI
GpioIntApic     = 0x11,  // IOxAPIC
GpioIntLevel    = (0x1 << 5),
```

> 注：本轮在 `edk2-platforms` master/devel-MinPlatform 未找到 TGL
> `GpioLib.c`；本轮用 Kabylake 代的 `GpioLib.c` 作为同一 EDK2 GPIO 库语义的
> 公开参考。TGL 的位定义/寄存器偏移来自 `msg27348.html`；目标寄存器值与
> 两套定义逐位一致。**目标固件的具体 AMI 模块名仍是 L3**，但
> “`GpioIntSci` 表项同时写 SCI+GEN”这一语义不依赖模块名。

---

**最终一句话（L2）**：8.60 的 GPP_E_4 不是“某个驱动/OS 分支配错了”，而是固件用
一个标准 EDK2 `GpioIntSci` 板级表项把 pad 配成 ACPI-owned、level、SCI 输入，
并在同一函数里打开了 `GPI_GPE_EN` bit4；8.60 的 AML 没有 g14p4 的 consumer，
所以 STS 无人清，形成 0x6F 孤儿 GPE storm。8.90 是否修复仍无法从现有 opaque
updater 判定；需要只读 SPI dump/`BIOS_Package`，而不是刷 BIOS 或重复解密。
