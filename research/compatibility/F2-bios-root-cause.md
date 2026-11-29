# F2 — BIOS/固件根因调查：GPP_E_4 GPIO GPE 已使能但无 AML handler

> **只读调查声明**：本轮未写任何寄存器/sysfs/EFI/ACPI/BIOS，未重启，未执行任何 updater。
> `bios_v860.exe` / `bios_v890.exe` 只作为 PE 文件做静态解析，未运行；8.60 包仅只读下载到
> `agents/scratch/F2/`。未刷 BIOS、未改 EC、未动 `<SD_VOLUME>/EFI/`。
>
> 机器：Dynabook G83/HR，board string `PCR10N`，BIOS 8.60（SMBIOS 日期 07/19/2023），
> TGL-LP i7-1165G7。DSDT SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`。
>
> 证据等级：**L1 直接观察**（文件/寄存器/URL 行号）；**L2 高置信推断**（多源一致）；
> **L3 假设**（说明如何证实/证伪）；**L4 已排除/不支持**（说明测试）。

---

## 0. 结论（先看这里）

1. **L1 — 直接原因不是“AML 处理了但没清干净”，而是 AML 根本没有 g14/pin4 分支。**
   `_L6F`（DSDT 28729）调用 `AL6F`（SSDT-5 2905），`AL6F` 只处理
   `PSWP / WLWK / WWKP / PSW2` 四个 RVP wake pin，并用 `CAGS` 清这四个 pad 的 STS；
   没有任何 `ISME/CAGS(0x000E0004)` 或 group14 循环。`CPRT=0` 使 `P0L6/P1L6/P2L6/P3L6`
   分支也不执行。因此 g14p4 的 `GPI_GPE_STS` bit4 永远无人清。

2. **L2 — g14p4 是“ACPI/firmware 所有、SCI 路由”的输入 pad，不是普通 host GPIO。**
   `PADCFG0=0x00080102` 解码为：GPIO 模式、RX 使能、TX 关闭、**level 触发**、
   `RXINV=0`、**`GPIROUTSCI=1`**、`GPIROUTSMI=0`、`RXSTATE=1`。
   `HOSTSW_OWN` bit4=0、`PAD_OWN` pin4=0；Linux `intel_gpio_request_enable()` 对非 host-owned
   pad 直接返回 `-EBUSY`。所以正常 Windows/Linux GPIO 驱动都不会/不能把它当普通 GPIO 中断。
   预期 handler 只能是 AML/ACPI，但 AML 没有。

3. **L1/L2 — GNVS 的 7 个 GPIO 字段是固件静态写入，AML 只读不写。**
   `GNVS` 只有 DSDT 668 行的 `OperationRegion`；字段在 1055–1061 行；全 DSDT/11 个 SSDT
   中没有任何 `Store(..., GFPI/GFPS/GPLI/GPLR/...)`，SSDT 里也没有 `GNVS` 引用。
   因此 E3b 读到的 `GFPI=0x090E0003`、`GPLI=0x090E0011`、`GPLR=0x090E0006` 等是
   **固件初始化值**，不是 OS/AML 运行时生成。

4. **L1/L2 — `FPTT=0` 但 `GFPI=GPP_E_3` 确实支持“未安装指纹的 SKU 残留”这一大类机制。**
   `FPTT=0`（无指纹）却仍把指纹 IRQ 指到 GPP_E_3；`TPLT=0`（无 TrackPoint）却仍保留
   `GPLI=GPP_E_17`、`GPLR=GPP_E_6`。这证明固件的 GPIO/GNVS 表**不按设备是否存在裁剪**。
   **但 g14p4 不是指纹 IRQ**（指纹 IRQ 是 gE3，不是 g14p4）；`GFPS=0`，且 g14p4 是
   input/SCI、不是 output，所以也不是指纹 power/reset。

5. **L2 — GNVS/GPIO 表的一部分直接继承自 Intel TGL-U RVP 参考设计。**
   `SSDT-5` 的 OEM Table ID 就是 **`TglU_Rvp`**；公开的 Intel
   `GpioTableTigerlakeUDdr4Rvp.h` 里：
   - `GPP_E3` = `FPS_INT`（指纹 IRQ）↔ 本机 `GFPI=GPP_E_3`
   - `GPP_C23` = `WIFI_WAKE_N` ↔ 本机 `WLWK=GPP_C_23`
   - `GPP_F5` = `ONBOARD_X4_PCIE_SLOT1_WAKE_N` ↔ 本机 `PSWP=GPP_F_5`
   - `GPP_F4` = `X1 Slot WAKE` ↔ 本机 `PSW2=GPP_F_4`
   这解释了大量“absent device 仍有 GPIO 赋值”的现象。**该公开 RVP 表没有 GPP_E_4 条目**
   （`grep GPP_E4` = 0 命中），所以 g14p4 不是简单的 RVP 表复制，而是 OEM 板级表、
   另一 SKU 表或 FSP/默认 pad 配置。

6. **L3 — g14p4 的具体板级归属仍未确定。** 最可能的三类：
   (a) OEM 板级 GPIO 表为某个可选设备/别的 SKU 配的 SCI 输入，本 SKU 未装该设备；
   (b) 板级 strap/启动信号，BIOS 忘了在 boot 后关 SCI；
   (c) 极性/触发配置错误（`RXINV=0` + `RXSTATE=1` + level，若板级信号是 active-low，
       则 idle high 会被当成持续有效）。
   没有 schematic/boardview、没有 8.90 ACPI/SPI dump、没有 8.60 firmware code，
   无法在三者间定案。

7. **L4 — 已排除的候选**：触控板 IRQ（`GPDI=GPP_B_20`，且 TPD0 确实在 gB20）、
   TrackPoint IRQ/reset（`GPLI=gE17`、`GPLR=gE6`）、指纹 IRQ（`GFPI=gE3`）、
   指纹 power/reset（`GFPS=0`，且 pad 是 input）、蓝牙 IRQ/kill（`GBTI=0`、`GBTK=gB4`，
   `SDS9=1` 使 BTH0 `_STA=0`）、WWAN/WLAN wake（`WWKP=gC9`、`WLWK=gC23`）、
   SD reader（`PSW2=gF4`）。也排除“OS 识别分支导致 pad 配置”（pad 配置在 OS 之前，
   `OSYS` 只影响 AML `_CRS` 的 GpioInt/Interrupt 选择）。正常 Windows GPIO 驱动
   也不能认领（host-owned=0、SCI 路由），见 §5。

8. **BIOS 8.90 是否可能修复：无法从现有材料判定。** 8.90 包是加密/不透明 CAB；
   没有 8.90 DSDT/SSDT/SPI dump。官方 release notes 只提 USB-C 有线 LAN 启动稳定性、
   关机功耗、EC 5.30，没有 GPIO/GPE/ACPI。**不能声称 8.90 会修，也不能声称不会修。**
   可验证判据见 §9。

9. **8.60 镜像可得性**：官方 `g83/xxp` 页面现在只挂 8.90；但直接 URL
   `bios_v860.exe` 仍返回 200（12,037,696 字节，Last-Modified 2023-08-11）。
   已只读下载到 scratch，SHA256 `4d9d768a…`；包内 `CAB` 9,310,208 字节、熵 8.0、
   无 `MSCF/_FVH/DSDT/SSDT/MZ`，即 **8.60 updater 有，8.60 firmware/SPI image 没有**。
   本机运行中的 8.60 ACPI 表是完整可用的（DSDT/SSDT 已 dump），这已足够做 8.60 ACPI 基线。

---

## 1. 本机身份与 BIOS 版本

### 1.1 真实 SMBIOS（L1）

静态 SMBIOS 捕获：`Captures/SysReport-20261127-0451/SMBIOS/DataV1.bin`
（SHA256 `455bd8120660c8e61c57f85b24d651fda96a91a3f93436d218c2745431bdb8ef`）。
按 SMBIOS 结构解析：

| 类型 | 字段 | 值 |
|---|---|---|
| Type 0 BIOS | Vendor | `Dynabook Inc.` |
| Type 0 BIOS | Version | **`Version 8.60`** |
| Type 0 BIOS | Release Date | **`07/19/2023`** |
| Type 1 System | Manufacturer | `Dynabook Inc.` |
| Type 1 System | Product | **`dynabook G83/HR`** |
| Type 1 System | Version | `A6G9HREAD521` |
| Type 1 System | Serial | `<SERIAL>` |
| Type 1 System | **SKU** | **`PCR10N`** |
| Type 1 System | Family | `dynabook` |
| Type 2 Baseboard | Product | **`A010D/0001`** |
| Type 2 Baseboard | Version | `Version A0` |
| Type 2 Baseboard | Serial | `<SERIAL>` |
| Type 11 OEM Strings | — | `PCR10N-0X300R,PCR10N-0X300R111/TIH05019Z0B#B@00` |
| Type 12 System Config | — | `GSW:2000000000` |
| Type 221 OEM (AMI) | — | `BIOS Guard`、`Reference Code - CPU/ME/PCH/SA`、`FSP Binary Version`、`EC FW Version` 等 |

> `Type 221` 的 `BIOS Guard` 字符串是 L1；它是否就是 8.90 CAB 的加密机制是 L2 推断
> （见 §3.5），不能仅凭字符串证明具体加密算法。

### 1.2 DSDT/FACP 头（L1）

`DSDT.dsl` 头部：

- OEM ID `TOSHIB`，OEM Table ID `A010D`，OEM Revision `0x20230620`（2023-06-20），
  Compiler `INTL 0x20191018`（`DSDT.dsl:12-21`）。
- `FACP-1.dsl` 也是 OEM ID `TOSHIB`、OEM Table ID `A010D`、ASL Compiler `AMI `。

这与 SMBIOS 的 8.60 / 07/19/2023 时间线一致：DSDT 构建于 2023-06-20，BIOS 发布
2023-08-24（官方页面，见 §3.1）。**本机 ACPI 是 8.60 分支，不是 2026 年的另一个
“G83 8.60”分支**（见 §3.1 的版本歧义）。

### 1.3 活的 macOS SMBIOS 是 OpenCore 伪造的（L1）

- `system_profiler SPHardwareDataType`：`MacBookPro16,2`，`System Firmware Version 2094.80.5.0.0`。
- `ioreg -rc AppleSMBIOS` 的 SMBIOS blob 里是 `Acidanthera`、`MacBookPro16,2`、
  `Mac-5F9802EFE386AA28`，BIOS 日期 `01/21/2026`。
- `ioreg -l -w0 | grep -oE "PCR10N|G83/HR|A6G9HREAD521|A010D"`：**0 命中**。
- `nvram -p`：19 个变量（`boot-args`、`csr-active-config`、`efi-boot-device` 等），
  没有 BIOS/GPIO 相关变量。

**结论（L1）**：活的 macOS `ioreg`/`nvram` 不能用来确认真实 Dynabook BIOS/SKU；
真实值必须用 `Captures/.../SMBIOS/DataV1.bin` 这份静态 SMBIOS。
macOS 侧可只读看到的设备存在信息只有：`VoodooGPIOTigerLakeLP`（匹配 `INT34C5`）、
`VoodooI2C` 下的 `TPD0`、`IntelBluetoothFirmware`/`AirportItlwm`、Realtek card reader；
**没有指纹、没有 TrackPoint 的 IOService 节点**（`IOKitDiagnostics` 的 class 计数
不算设备存在）。这与 §4.2 的 ACPI `_STA` 结论一致。

---

## 2. 本地 BIOS/v890 文件与格式识别（不重复解密）

目录：`BIOS/v890/`

| 文件 | 大小 | SHA256 | 识别 |
|---|---:|---|---|
| `bios_v890.exe` | 17,798,112 | `0da776453a852d0bc6a0c50bf2adeb766cc4b1daecdf44972b37de1b9918725b` | PE32 GUI i386，11 sections，资源树完整 |
| `res_1_1_15070384.bin` | 15,070,384 | `98a64e80ca16f4a08e73fe9319a70df754907fbcc9a94541f39e8e37370951af` | `RT_RCDATA "CAB"` 原始字节，熵 8.0 |
| `candidate_15mb.bin` | 15,070,384 | `fb40f7172b7a4eb506b6c1ca5fc07ba0e86818280d0e24416681900eeb588802` | 之前的失败变换输出；与 raw 资源 15,011,404/15,070,384 字节不同；无 `_FVH/DSDT/SSDT`、无有效 PE |
| `res_1_1_236291.bin` | 236,291 | `e7596c04e6a9cd51ab1edd6cff4968febfaf1ef10e50f185e33e3d0cc9319595` | `.text` 代码切片，不是资源/驱动（与 `MERGE-GPE-AUDIT.md` 的更正一致） |

`bios_v890.exe` PE 资源（自定义 Python PE 资源解析，非反编译）：

| 资源 | RVA | 大小 |
|---|---:|---:|
| `/10/CAB/1033` | `0x2A2330` | **15,070,384** |
| `/10/OPT/1033` | `0x11017F0` | 224 |
| `/16/1/1033` (VERSION) | `0x11024D8` | 904 |

VERSIONINFO（L1）：

- `FileVersion` = `0.8.9.0`
- `OriginalFilename` = `P010Dv890.exe`
- `ProductName` = `dynabook BIOS Package`
- `InternalName` = `<BIOS_PACKAGE_ID>:08900530`
- `ProductVersion` = `5.2.1`
- `LegalCopyright` = `Copyright (C) 2019-2026 Dynabook Inc.`

`P010D` 与 DSDT 的 OEM Table ID `A010D` 只差一个字母，说明这是同一 BIOS 项目族的
包名（L2，不是强证明）。

### 2.1 `candidate_15mb.bin` 不是可用证据

- 熵 8.000，与 raw `CAB` 有 15,011,404 字节不同（99.6%）。
- `MZ` 命中都不是有效 PE（`e_lfanew` 检查均失败）；无 `_FVH/DSDT/SSDT/MSCF`。
- 开头几十字节偶尔可解出 UTF-16 日文（`.NET` 异常字符串风格），但文件没有
  `BSJB/#Strings/#GUID/#Blob` 等 .NET 元数据签名，不能据此说它是 .NET 程序。
- **结论（L1）**：这是此前失败变换的产物，不能作为“CAB 已解密”或“固件内容”的证据。
  本轮不重复 15MB CAB 解密/Ghidra 路线。

### 2.2 阻塞记录

- `/10/CAB` 是加密/不透明容器：无 `MSCF`、无 `_FVH`、无 `DSDT/SSDT`、无有效 `MZ`，
  熵 8.0；标准 CAB/ZIP/GZIP/BZ2/LZMA 头均不匹配。
- `OPT` 224 字节的 PRNG-XOR 只服务配置（前一轮已复现），不能解 15MB。
- 没有 Dynabook/AMI 的签名密钥、没有 SPI 只读 dump、没有已装 8.90 的
  `%COMMONAPPDATA%\dynabook\BIOS_Package` 残留。
- 因此 **8.90 DSDT/SSDT 未取得**；不能做 8.60 vs 8.90 ACPI 对比。

---

## 3. 官方 BIOS 页面、8.60/8.90 包与 release notes

### 3.1 官方页面与版本线（L1）

页面：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm`
（访问日期 2026-11-28；`Last-Modified: Mon, 31 Aug 2026 09:00:05 GMT`）。

该页面覆盖 G83/HR、HS、HU、HV、GCX83/P/U、P*-G6/P/U、P1-G8/P/U、GS4/U、GS5/U、
GZ/HP/HR/HS/HU 等。列出的 release notes：

- **BIOS V8.90 (2025.2.20)**：可选 USB Type-C 端口扩展单元 / RGB LAN 适配器的
  有线 LAN 网络启动稳定性；关机功耗控制改善。
- **BIOS V8.70 (2024.3.21)**：Intel SA-00828。
- **BIOS V8.60 (2023.8.24)**：动作稳定性、供电控制、充电控制改善；
  Intel SA-00688、SA-00717。
- **BIOS V8.40 (2023.3.9)**：动作稳定性；SA-00615。

**没有任何一条提到 GPIO/GPE/SCI/ACPI/SD/0x6F。**

**版本歧义（重要，L1）**：`g83/xxv` 与 `g83/xxw` 页面也列了一个“BIOS V8.60”，
日期是 **2026.3.19**，文件 `bios_v860.exe` 20.8MB，覆盖 G83/KU/KV/KW/KY、GCX83/V、
G83/LW/LY/LA 等，**不是 G83/HR 的 8.60 分支**。不能把这个 2026 年的 8.60 当作本机 8.60。
本机 8.60 是 `xxp` 分支（2023.8.24，SMBIOS 07/19/2023）。

### 3.2 8.90 包（L1）

- URL：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v890.exe`
- HEAD：`HTTP/1.1 200`，`Content-Length: 17798112`，
  `Last-Modified: Wed, 25 Feb 2026 07:50:04 GMT`。
- 本地 `BIOS/v890/bios_v890.exe` 大小 17,798,112，SHA256
  `0da776453a852d0bc6a0c50bf2adeb766cc4b1daecdf44972b37de1b9918725b`，与 HEAD 一致。
- 页面标称“22.6MB”，但 HTTP 实际 `Content-Length` 是 17,798,112 字节；
  本地文件与官方当前 HEAD 一致，**不是下载损坏/旧文件**。页面数字可能是旧值或
  含解压后大小的标称值（L3，不影响文件身份）。
- VERSIONINFO 见 §2；`InternalName` 末尾 `08900530` 很可能是 BIOS 8.90 / EC 5.30
  的编码（L2；与 8.90 更新包含 EC 5.30 的既有记录一致）。
- `/10/CAB` 15,070,384 字节，熵 8.0；无明文固件签名。

### 3.3 8.60 包（L1）

虽然 `xxp` 页面现在只挂 8.90，但直接文件仍在：

- URL：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v860.exe`
- HEAD：`HTTP/1.1 200`，`Content-Length: 12037696`，
  `Last-Modified: Fri, 11 Aug 2023 05:25:03 GMT`。
- 已只读下载到 `E3B-INVESTIGATION/agents/scratch/F2/bios_v860.exe`，
  SHA256 `4d9d768add6891c56c48cbdaa34e1f69d78904943fc8b19836307cbdfe83f89f`。
- PE32 GUI i386；VERSIONINFO：
  - `FileVersion` = `8.60.0.0`
  - `OriginalFilename` = `P010Dv860.exe`
  - `InternalName` = `<BIOS_PACKAGE_ID>:08600520`
  - `ProductVersion` = `5.1.1`
  - `LegalCopyright` = `Copyright (C) 2019-2023 Dynabook Inc.`
- `/10/CAB` 9,310,208 字节，熵 8.0；无 `MSCF/_FVH/DSDT/SSDT/MZ`。
- `InternalName` 末尾 `08600520` 很可能是 BIOS 8.60 / EC 5.20 的编码（L2）。

> 8.60 包是 **updater**，不是 SPI/firmware image。它的 CAB 同样是加密/不透明的；
> 不能从它直接取 8.60 DSDT。**本机运行中的 8.60 ACPI 表**才是可用的 8.60 ACPI 基线。

### 3.4 8.60 vs 8.90 包结构对比（L1/L2）

| 项 | 8.60 | 8.90 |
|---|---|---|
| 文件大小 | 12,037,696 | 17,798,112 |
| `P010Dv8x0.exe` | `P010Dv860.exe` | `P010Dv890.exe` |
| `FileVersion` | `8.60.0.0` | `0.8.9.0` |
| `InternalName` 后缀 | `08600520` | `08900530` |
| `ProductVersion` | `5.1.1` | `5.2.1` |
| PE `TimeDateStamp` | 2021-06-01 | 2023-03-11 |
| `/10/CAB` | 9,310,208 | 15,070,384 |
| CAB 熵 | 8.0 | 8.0 |
| 明文 `_FVH/DSDT/SSDT/MSCF` | 无 | 无 |
| `.text` 差异 | — | 72,509 / 2,316,932 字节（3.13%） |

解读（L2）：两者是同一 Delphi/C++Builder updater 框架（资源树、图标、对话框、
`P010D` 命名一致，`.text` 只有 3.13% 差异）；8.90 的增量主要在资源/CAB 负载，
而不是 updater 逻辑。8.90 CAB 大 5.75MB，可能是更多机型/EC 负载，**不能据此推断
ACPI 有改动**（L3）。

### 3.5 加密/BIOS Guard 线索与阻塞（L1/L2）

- SMBIOS Type 221 有字符串 `BIOS Guard`（`DataV1.bin`，Type 221，offset 1799）。
- 8.60/8.90 的 `CAB` 资源都是熵 8.0、无标准容器头、无固件签名。
- **L2 推断**：这与 AMI BIOS Guard/签名 capsule 的行为一致；具体算法/密钥未证实。
- **阻塞**：没有厂商密钥/签名工具，不能合法解包；没有 SPI dump，不能从硬件读 8.90；
  没有已装 8.90 的 `BIOS_Package` 残留。**8.90 ACPI 对比无法执行。**

---

## 4. ACPI/GNVS 初始化线索

### 4.1 GNVS 字段与“谁写入”

- `DSDT.dsl:668`：`OperationRegion (GNVS, SystemMemory, 0x59AED000, 0x0ABD)`。
- `DSDT.dsl:1054-1061`：`Offset (0x465)`，然后 `GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI`
  各 32 bit。
- 全 DSDT 搜索 `Store (..., GFPI/GFPS/GPLI/GPLR/GPLP/GPDI/GBTK/GBTI/WBBR)`：**0 处**。
- 11 个 SSDT 中搜索 `GNVS`：**0 处**（`grep -l "GNVS" SSDT-*.dsl` 无输出）。
- `GPLP/GPLR/GPI1/TPP1/TPR1` 在 SSDT-5 中只作为参数传给 `SGOV/SGRA/GGOV`（DSDT 里的
  pad 寄存器助手），**没有写 GNVS 字段**。

**L1 结论**：这 7 个 32-bit 字段没有 AML writer；它们的值只能来自固件在 OS 启动前
对 ACPI NVS 的初始化（BIOS/FSP/EC 之一）。AML 只负责用这些值构造 `_CRS`。

### 4.2 E3b 实测值与设备存在（L1）

来源：`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt` 第 45–69 行；
`e3b-pad/e3b.txt` 第 45–70 行。

| 字段 | GNVS off | 值 | group/pin | ACPI GPIO | 消费者 | 本机设备存在？ |
|---|---:|---|---|---:|---|---|
| `GFPS` | 0x465 | `0x00000000` | unset | — | SPI1/2.FPNT `GpioIo` output | 指纹 `FPTT=0` → 不存在 |
| `GFPI` | 0x469 | `0x090E0003` | g14/p3 (GPP_E_3) | 323 | FPNT `GpioInt` | **不存在（但字段仍赋值）** |
| `WBBR` | 0x46D | `0x090B000A` | g11/p10 (GPP_C_10) | 266 | DSDT 无引用 | — |
| `GBTK` | 0x471 | `0x09000004` | g0/p4 (GPP_B_4) | 4 | BTH0 `GpioIo` output | 蓝牙 `SDS9=1` → `_STA=0` |
| `GBTI` | 0x475 | `0x00000000` | unset | — | BTH0 `GpioInt` | 不存在 |
| `GPDI` | 0x479 | `0x09000014` | g0/p20 (GPP_B_20) | 20 | TPD0 `GpioInt` | **存在（TPD0）** |
| `GPLI` | 0x47D | `0x090E0011` | g14/p17 (GPP_E_17) | 337 | TPL1 `GpioInt` | TrackPoint `TPLT=0` → 不存在 |

设备存在性（L1）：

- `TPDT=1`、`TPDM=1`：`I2C0.TPD0._STA`（DSDT 63660）要求 `TPDT!=0 && I2CN&1`；
  `SDS0=1` → 返回 `0x0F`，**TPD0 存在**，IRQ 是 `GPDI=GPP_B_20`。
- `TPLT=0`：`I2C0.TPL1._STA`（DSDT 63843）要求 `TPLT!=0 && I2CN&2`；**TrackPoint 不存在**。
- `FPTT=0`：`SPI1.FPNT._STA`（DSDT 64936）要求 `FPTT!=0 && SPIP==1`；**指纹不存在**。
- `SDS9=1`：`UA00.BTH0._STA`（DSDT 56079）要求 `SDS9==2`；**蓝牙不存在**。
- E3b 的 ACPI 设备扫描：status 15 的只有 `I2C0.TPD0` 和 `GPI0`；没有 FPNT/TPL1/BTH0。
- macOS `ioreg` 也只见 `TPD0`、Wi-Fi/BT、card reader；没有指纹/TrackPoint。

### 4.3 与 Intel TGL-U RVP GPIO 表的对应（L1/L2）

`SSDT-5` 头（`SSDT-5.dsl:1-25`）：OEM ID `TOSHIB`，OEM Table ID **`TglU_Rvp`**，
OEM Revision `0x00001000`。`SSDT-6` 是 `Ther_Rvp`；其余 SSDT 也是 `CpuSsdt`、
`SaSsdt`、`IgfxSsdt`、`TcssSsdt`、`TbtTypeC` 等 Intel 参考表。

公开 Intel `GpioTableTigerlakeUDdr4Rvp.h`
（edk2-devel Patch V3 4/8，`https://www.mail-archive.com/devel@edk2.groups.io/msg27601.html`，
访问日期 2026-11-28）中的对应关系：

| 本机 GNVS | 值 | RVP 表条目 | RVP 注释/属性 |
|---|---|---|---|
| `GFPI` | GPP_E_3 | `GPIO_VER2_LP_GPP_E3` | **`FPS_INT`**，`GpioHostOwnGpio`、`GpioDirIn`、`GpioIntLevel|GpioIntApic` |
| `WLWK` | GPP_C_23 | `GPIO_VER2_LP_GPP_C23` | **`WIFI_WAKE_N`**，`GpioHostOwnAcpi`、`GpioDirInInv`、`GpioIntLevel|GpioIntSci` |
| `PSWP` | GPP_F_5 | `GPIO_VER2_LP_GPP_F5` | **`ONBOARD_X4_PCIE_SLOT1_WAKE_N`**，SCI |
| `PSW2` | GPP_F_4 | `GPIO_VER2_LP_GPP_F4` | **`X1 Slot WAKE`**，SCI |

这是一组**pin 编号的精确匹配**：本机的 `GFPI/WLWK/PSWP/PSW2` 与 RVP 表的指纹 IRQ、
Wi-Fi wake、X4/X1 slot wake 一一对应（该公开表是 `TigerlakeUDdr4Rvp`；本机 SMBIOS
Type 17 是 Samsung `M471A5244BB0-CRC` DDR4 SODIMM，平台代际相符）。它说明：
- GNVS 的 wake/IRQ 默认值大量继承自 RVP 参考设计（L2）。
- `AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2`，正好是 RVP 表的 wake 集合；它不是为 OEM 的
  GPP_E 扩展设备写的（L2）。
- **匹配的是 pin 编号，不是完整 pad 属性。** 本机 `HOSTSW_OWN` bit3=0，而 RVP 的
  `FPS_INT` 是 `GpioHostOwnGpio`；这说明 OEM 没有完全照搬 RVP 的 ownership，或者
  依赖 `FPNT._INI` 在指纹存在时才 `SHPO(GFPI,1)`（`FPTT=0` 时 `_INI` 不执行）。
- 但 **公开 RVP 表没有 `GPP_E4` 条目**（在该邮件页 `grep -c "GPP_E4\|GPP_E_4"` = 0）。
  所以 g14p4 不是“RVP 表原样复制”，更可能是 OEM 板级表/另一 SKU 表/FSP 默认（L3）。

同一张 RVP 表还显示若干 OEM 改动，说明 Dynabook 不是纯 RVP 复制：

- `GBTK=GPP_B_4`：RVP 表里 `GPP_B4` 是 `SATA_DIRECT_PWREN`，OEM 拿来当 BT kill。
- `GPDI=GPP_B_20`：RVP 表没有 B20 条目，OEM 用来做 TPD0 IRQ。
- `GPLI=GPP_E_17`、`GPLR=GPP_E_6`：RVP 表没有 E17/E6 条目，OEM 用来做 TrackPoint。
- `WBBR=GPP_C_10`：DSDT 无引用，RVP 表也没有 C10 条目。

### 4.4 `FPTT=0` 但 `GFPI=GPP_E_3` 的含义

**支持的结论（L1/L2）**：
- 固件确实会在“设备不存在”时仍写入该设备的 GPIO 字段。`FPTT=0` 但 `GFPI=GPP_E_3`
  是直接证据；`TPLT=0` 但 `GPLI/GPLR` 仍赋值是第二个独立例子。
- 因此“未安装设备的 SKU 残留”作为**机制大类**是成立的：GPIO/GNVS 表不按设备存在性裁剪。

**不支持的结论（L4）**：
- g14p4 **不是**指纹 IRQ：指纹 IRQ 是 `GFPI=GPP_E_3`，不是 g14p4。
- g14p4 **不是**指纹 power/reset：`GFPS=0`；且 `FPNT._CRS` 的 `GFPS` 是
  `GpioIo OutputOnly`，而 g14p4 是 input/SCI、TX disabled，不可能是 GFPS。
- 所以“g14p4 = 指纹残留”这个具体说法不成立；成立的只是“固件会保留 absent device
  的 GPIO 赋值”这一更一般的行为。

---

## 5. GPP_E_4 pad/GPE 解码

### 5.1 寄存器值（L1）

来源：`e3b-pad/e3b.txt` 第 45–70 行。地址基于 `LPCB=0xFD000000`，
`GPCL[14]` = `{0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140}`
（`DSDT.dsl:10099-10105`）。

| 寄存器 | 地址 | 值 |
|---|---:|---:|
| `PADCFG0` | `0xFD6A0AB0` | `0x00080102` |
| `PADCFG1` | `0xFD6A0AB4` | `0x00000030` |
| `GPI_GPE_STS` (group14 dword0) | `0xFD6A014C` | `0x00000014` |
| `GPI_GPE_EN` (group14 dword0) | `0xFD6A016C` | `0x00010010` |
| `HOSTSW_OWN` (group14) | `0xFD6A00BC` | `0x00002080` |
| `PAD_OWN` (group14 dword0) | `0xFD6A0040` | `0x00000000` |

### 5.2 `PADCFG0=0x00080102` 的位解码（L1）

依据 Linux v6.12 `drivers/pinctrl/intel/pinctrl-intel.c:58-82`
（`https://cdn.jsdelivr.net/gh/torvalds/linux@v6.12/drivers/pinctrl/intel/pinctrl-intel.c`）：

| 位 | 字段 | 值 | 含义 |
|---|---|---:|---|
| 26:25 | `RXEVCFG` | `00` | **LEVEL**（不是 edge） |
| 24 | `PREGFRXSEL` | 0 | — |
| 23 | `RXINV` | 0 | 不反相 |
| 20 | `GPIROUTIOXAPIC` | 0 | 不路由 IOxAPIC |
| **19** | **`GPIROUTSCI`** | **1** | **路由 SCI** |
| 18 | `GPIROUTSMI` | 0 | 不路由 SMI |
| 17 | `GPIROUTNMI` | 0 | 不路由 NMI |
| 13:10 | `PMODE` | `0000` | **GPIO 模式** |
| 9 | `GPIORXDIS` | 0 | RX 使能 |
| 8 | `GPIOTXDIS` | 1 | TX 关闭 |
| 1 | `GPIORXSTATE` | 1 | RX 当前为高 |
| 0 | `GPIOTXSTATE` | 0 | TX 当前为低 |

> 这同时复核了 E3b 脚本的 `PMODE=0, RXEVCFG=level, RXINV=0, RXDIS=0, TXDIS=1,
> RX=1, TX=0, SCI=1` 解码；与 Linux v6.12 的位定义一致。`PADCFG1=0x30` 的 bit4/5
> 在 mainline `pinctrl-intel.c` 中没有命名（只定义 TERM 位），本轮不解释，避免过度推断。

### 5.3 `STS/EN/HOSTSW/PAD_OWN`

- `STS=0x00000014`：bit4=1（g14p4），bit2=1（另一个 pad）。bit4 是当前 0x6F 的
  非 direct 来源候选。
- `EN=0x00010010`：bit4=1，bit16=1。bit16 是 GPP_E_16（Linux `ISH_GP_7`），
  `STS=0`，不是当前源。
- `HOSTSW_OWN=0x00002080`：bit7=1、bit13=1；**bit4=0**。即 group14 只有 pad7/pad13
  是 host/OS owned；g14p4 是 ACPI/firmware owned。
- `PAD_OWN=0`：pin4 的 2-bit/4-bit 字段都是 0 → ACPI owned。

### 5.4 这些位组合意味着什么（L2）

1. **它是 ACPI SCI，不是普通 GPIO 中断。** `GPIROUTSCI=1`、`GPIROUTIOXAPIC=0`、
   `GPIROUTSMI=0`。如果它是给 Windows/Linux 驱动用的普通 GPIO IRQ，应该是
   `GPIROUTIOXAPIC=1`、SCI=0；如果给 SMM，应该是 `GPIROUTSMI=1`。现在两条都不是。
2. **正常 GPIO 驱动不能认领它。** `HOSTSW_OWN` bit4=0；Linux `intel_gpio_request_enable()`
   在 `!intel_pad_owned_by_host()` 时返回 `-EBUSY`（`pinctrl-intel.c:540-550`）。
   Windows 的 GPIO/pinctrl 驱动也没有证据表明会绕过 ACPI ownership；该 pad 没有对应的
   ACPI GPIO 资源，正常驱动没有入口。因此“Windows 专用 GPIO 驱动把它当普通中断处理”
   这个假说被强烈削弱（L4 for normal driver）。
3. **它是 level 触发，且 RX 当前为高。** `RXEVCFG=LEVEL`、`RXINV=0`、`RXSTATE=1`。
   若 GPE 的 level 极性按 RX 高=有效，则这是一个**持续断言的高电平**；这与持续
   352/s 的 0x6F storm 一致（L2）。
4. **但也可能是“一次性 latch + 无人清 STS”。** level GPE 的 STS 是 RW1C；如果 boot
   时 pin 曾短暂有效，STS 会保持 1，即使 pin 后来回到无效。E3b 只采样到一个时刻，
   不能区分“持续高”与“曾经高、STS 未清”（L3）。需要一次 `CAGS` 写入或连续采样
   才能区分；本轮禁止写寄存器。

> **证据质量注意**：brief 提到手工 `/dev/mem` 读同一窗口曾返回 `0xFFFFFFFF`，
> 但确切命令/boot 不在 raw data。本轮没有解决这个矛盾。E3b 脚本的位解码已独立
> 复核，且 STS/EN/HOSTSW/PADCFG 数值内部一致；手工读可能是地址/宽度/映射错误。
> 这不影响“AML 没有 g14p4 handler”这一独立结论。

---

## 6. `_L6F` / `AL6F` 的覆盖范围

### 6.1 DSDT `_L6F`（L1）

`DSDT.dsl:28729-28734`：

```
Method (_L6F, 0, NotSerialized)
{
    If (CondRefOf (\_GPE.AL6F)) { AL6F () }
    If (LEqual (CPRT, One)) { ... P0L6/P1L6/P2L6/P3L6 ... }
}
```

- `CPRT=0`（E3b `SANV: CPRT=0`），所以 `P0L6/P1L6/P2L6/P3L6` 分支不执行。
- 真正执行的是 `AL6F()`。

### 6.2 SSDT-5 `AL6F`（L1）

`SSDT-5.dsl:2905-2946`，只做四件事：

```
If (ISME(PSWP)) { SHPO(PSWP,1); Notify(...); CAGS(PSWP) }
If (ISME(WLWK)) { SHPO(WLWK,1); Notify(...); CAGS(WLWK) }
If (ISME(WWKP)) { SHPO(WWKP,1); Notify(...); CAGS(WWKP) }
If (ISME(PSW2)) { SHPO(PSW2,1); Notify(...); CAGS(PSW2) }
```

- `PSWP` = GPP_F_5，`WLWK` = GPP_C_23，`WWKP` = GPP_C_9，`PSW2` = GPP_F_4。
- **没有 `ISME/CAGS(0x000E0004)`，没有 group14 循环，没有“清所有 STS”的兜底。**
- `CAGS`（DSDT 10791-10818）只对传入的单个 pad 写 `GPI_GPE_STS` 的对应 bit；
  `ISME`（DSDT 10820-10845）只读 `STS & GEN`。两者本身是通用的，但**没有调用者**
  用 g14p4 调用它们。
- `SHPO`（DSDT 10705）写的是 `HOSTSW_OWN`，不是 GPE STS/EN；`SGRA`（DSDT 10748）
  写的是 `PADCFG0` bit20（IOxAPIC route），也不是 GPE enable。

**L1 结论**：g14p4 的 `STS` bit4=1 没有任何 AML 路径去清；`_L6F` 每次 dispatch
都会执行 `AL6F`，但四个分支都不匹配，于是原样返回。0x6F 继续触发，形成 storm。

### 6.3 谁写 `GPI_GPE_EN`？

- AML：`CAGS` 只写 STS；`ISME` 只读 `STS/GEN`；没有 `GENX` 写操作。
- Linux `pinctrl-intel.c`：没有 `GPI_GPE_EN` 写；`intel_gpio_set_gpio_mode()` 只清
  `GPIROUTSCI/SMI/NMI` 和设方向（lines 510-522），不碰 `GPI_GPE_EN`。
- 因此 `GPI_GPE_EN` bit4=1 的写入者最可能是固件（BIOS/FSP/ME）在 boot 时设置的（L2）。
  Linux/AML 没有写它的路径；Windows 正常 GPIO 驱动也没有入口/证据能认领这个 pad。

---

## 7. 六类可能性的逐项判定

### 7.1 固件初始化错误

**判定：L2（机制成立）/ L3（是否“bug”）。**

- 支持：pad 被配成 GPIO input + level + SCI + ACPI-owned，`EN` bit4=1；AML 没有
  任何 g14p4 分支。这是典型的“固件把 SCI 打开了，但 AML 没有对应 consumer”。
- 不支持“随机/未初始化”：配置很刻意（PMODE=0、RX 使能、TX 关闭、SCI=1、
  HOSTSW_OWN=0），不像上电随机值。
- 不能确定是“写错了 pad”还是“pad 是对的、AML 漏了 handler”。两者都属固件/ACPI
  集成错误；需要 board table/SPI dump 才能区分。

### 7.2 不同 SKU 共用 GPIO 表

**判定：L2/L3（最有力的“为什么”之一）。**

- 支持：
  - 官方 8.90 包覆盖 G83/HR、HS、HU、HV、GCX83/P/U 等多个机型；同一 BIOS 镜像
    不可能为每个 SKU 生成完全不同的 AML/GPIO 表。
  - `FPTT=0` 仍写 `GFPI`、`TPLT=0` 仍写 `GPLI/GPLR`，证明表不按设备存在性裁剪。
  - SSDT-5 是 `TglU_Rvp`，GNVS 多个值与 RVP 表精确匹配；这是“参考设计共用”的
    直接痕迹。
  - 公开 RVP 表没有 GPP_E4，说明 g14p4 是 OEM/其他 SKU 表新增的条目，而不是
    本 SKU 的 ACPI consumer。
- 反证/缺口：没有 8.60 firmware 的 board table，也没有 sibling SKU 的 SPI dump；
  不能证明 g14p4 具体属于哪个 SKU。
- 证伪方法：拿 G83/HR 与 G83/HS/HU/HV 的 SPI dump 对比 GPP_E_4 的 pad 配置；
  或从 8.60 firmware 中提取 GPIO table（当前被加密阻塞）。

### 7.3 未安装设备残留（指纹/触摸板/蓝牙/WWAN）

**判定：机制 L1/L2 支持；具体到 g14p4 的已知设备全部 L4 排除；未知可选设备 L3。**

| 候选 | 判定 | 证据 |
|---|---|---|
| 指纹 IRQ | **L4 排除** | `GFPI=GPP_E_3`，不是 g14p4；`FPTT=0` |
| 指纹 power/reset | **L4 排除** | `GFPS=0`；pad 是 input/SCI，不是 output |
| 触摸板 IRQ | **L4 排除** | `GPDI=GPP_B_20`；TPD0 确实存在并使用 gB20 |
| TrackPoint IRQ | **L4 排除** | `GPLI=GPP_E_17` |
| TrackPoint reset | **L4 排除** | `GPLR=GPP_E_6` |
| 蓝牙 IRQ | **L4 排除** | `GBTI=0`，BTH0 `_STA=0`（`SDS9=1`） |
| 蓝牙 kill | **L4 排除** | `GBTK=GPP_B_4` |
| WWAN wake | **L4 排除** | `WWKP=GPP_C_9` |
| WLAN wake | **L4 排除** | `WLWK=GPP_C_23` |
| SD reader | **L4 排除** | `PSW2=GPP_F_4`；E2 拔卡无变化 |
| 未知可选设备（NFC/智能卡/WWAN reset/camera 等） | **L3** | 没有 ACPI 字段/描述；无法从现有表证明 |

**关键区分**：`FPTT=0/GFPI=gE3` 支持“固件保留 absent device 的 GPIO 赋值”这一
**一般机制**，但不支持“g14p4 是指纹”。这是本轮对 prior D 报告“g14p4 可能是触控/
指纹”的最重要修正。

### 7.4 OS 识别分支

**判定：L4（不是 pad 配置的原因）。**

- `OSYS=0x07DF`；`TPD0/TPL1/FPNT._CRS` 中 `If (LLess (OSYS, 0x07DC))` 才切换到
  `Interrupt` 而不是 `GpioInt`（DSDT 63672、63855、64959 附近）。
- 这是 AML `_CRS` 的资源类型选择，不写 `PADCFG0/GPI_GPE_EN`，也不创建 g14p4 的
  handler。
- 固件 pad 配置发生在 OS 启动前；OS 识别不会改变 `GPIROUTSCI`/`EN`。
- 没有发现任何 `_OSI`/`OSYS` 分支引用 g14p4。

### 7.5 Windows 专用驱动/固件接口

**判定：L4（普通 Windows GPIO 驱动）；L3（Windows-only firmware/EC 路径）。**

- `HOSTSW_OWN` bit4=0、`PAD_OWN`=0：ACPI/firmware owned。
- `GPIROUTSCI=1`、`GPIROUTIOXAPIC=0`、`GPIROUTSMI=0`：预期是 ACPI SCI，不是
  GPIO 驱动 IRQ，也不是 SMI。
- Linux `intel_gpio_request_enable()` 对非 host-owned pad 返回 `-EBUSY`
  （`pinctrl-intel.c:540-550`）。Windows 的 GPIO/pinctrl 驱动也没有证据表明会绕过
  ACPI ownership；更关键的是，这个 pad 没有对应的 ACPI GPIO 资源，正常 GPIO 驱动
  没有入口。
- 因此“Windows 专用 GPIO 驱动把它当普通 GPIO 处理”不成立（L4）。
- 仍不能排除“Windows-only 的 EC/SMM/firmware 路径在更底层处理这个 SCI”；但没有
  证据，且 `GPIROUTSMI=0` 削弱 SMM 路径（L3）。

### 7.6 BIOS 版本差异

**判定：L3/未知；没有证据表明 8.90 是针对性修复。**

- 8.60/8.90 包结构几乎相同；8.90 的 release notes 没有 GPIO/GPE/ACPI。
- 8.90 的 `CAB` 大 5.75MB，可能是更多机型/EC 负载，不是 ACPI 改动的证据。
- 8.90 `InternalName` 末尾 `08900530` 提示 EC 5.30；如果 g14p4 是 EC 驱动的信号，
  EC 更新可能间接改变 storm；如果它是静态 strap/pad 配置，EC 不会修。
- **不能从现有材料判断 8.90 是否改了 DSDT/SSDT 或 pad 配置。**

---

## 8. 根因结论（按证据等级）

### L1 — 直接观察

1. 本机 BIOS 8.60（07/19/2023），G83/HR，SKU `PCR10N`，board `A010D/0001`。
2. DSDT OEM `TOSHIB/A010D/0x20230620`；SSDT-5 OEM Table ID `TglU_Rvp`。
3. `GNVS` 7 个 GPIO 字段在 0x465–0x47D；AML 只读不写；SSDT 无 `GNVS`。
4. `FPTT=0` 但 `GFPI=GPP_E_3`；`TPLT=0` 但 `GPLI=GPP_E_17`、`GPLR=GPP_E_6`。
5. 只有 `TPD0` 和 `GPI0` 的 ACPI status 是 15；FPNT/TPL1/BTH0 不存在。
6. g14p4：`PADCFG0=0x00080102`（GPIO、RX、TX off、level、SCI=1、SMI=0）、
   `PADCFG1=0x30`、`STS` bit4=1、`EN` bit4=1、`HOSTSW_OWN` bit4=0、`PAD_OWN`=0。
7. `_L6F` 调用 `AL6F`；`AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2`；没有 g14p4 分支。
8. `CAGS` 只写传入 pad 的 STS；`ISME` 只读 STS/GEN；没有 AML 写 `GPI_GPE_EN`。
9. 公开 RVP 表：`GPP_E3=FPS_INT`、`C23=WIFI_WAKE_N`、`F5/F4=X4/X1 slot wake`；
   **没有 GPP_E4**。
10. 8.90 包 17,798,112 字节、CAB 15,070,384、熵 8.0、无明文固件签名；
    8.60 包 12,037,696 字节、CAB 9,310,208、熵 8.0、无明文固件签名。
11. 官方 release notes（8.60/8.70/8.90）没有 GPIO/GPE/ACPI 字样。
12. macOS live SMBIOS 是 `MacBookPro16,2`/`Acidanthera`；真实 SMBIOS 只在
    `DataV1.bin`；`nvram` 19 项，无 BIOS/GPIO。

### L2 — 高置信推断

1. **0x6F storm 的直接机制**：g14p4 的 level SCI 被使能，`AL6F` 不覆盖它，
   `STS` bit4 无人清 → 0x6F 持续 dispatch。
2. **g14p4 是 ACPI/firmware-owned 的 SCI 输入**，不是 host GPIO；正常 Windows/Linux
   GPIO 驱动不能认领。预期 handler 是 AML，但 AML 没有。
3. **GNVS/GPIO 表是固件静态初始化，不按设备存在性裁剪**；部分值精确继承
   TGL-U RVP 参考设计（GFPI/WLWK/PSWP/PSW2）。
4. **`GPI_GPE_EN` bit4 的写入者最可能是固件**（BIOS/FSP/ME）；AML/Linux pinctrl
   都没有写它。
5. **8.90 CAB 是加密/不透明负载**，与 SMBIOS `BIOS Guard` 字符串一致；静态解包
   不可行。
6. **`FPTT=0/GFPI=gE3` 是 absent-device GPIO 残留的直接例证**，但它不是 g14p4。

### L3 — 假设（需要外部数据证实/证伪）

1. g14p4 是 OEM 板级 GPIO 表为某个可选设备/另一个 SKU 配置的 SCI 输入；本 SKU 未装
   该设备，AML 也没有该设备的 handler。
2. g14p4 是板级 strap/启动信号，BIOS 忘了在 boot 后关闭 SCI；STS 可能是一次性 latch。
3. g14p4 的极性配置错误：`RXINV=0` + `RXSTATE=1` + level，若板级信号是 active-low，
   idle high 会被当成持续有效。
4. 8.90 的 EC 5.30 可能改变 g14p4 的板级信号，从而“偶然”缓解 storm；ACPI handler
   缺失仍然存在。
5. 可能存在未捕获的动态 SSDT（`/sys/firmware/acpi/tables/dynamic/`）包含 g14p4 handler；
   当前 11 个静态 SSDT 中没有。

### L4 — 已排除/不支持

1. “某个存在的 ACPI 设备请求 g14p4”：全 DSDT/SSDT、GNVS、PINR 扫描均无；
   存在的设备只有 TPD0/GPI0，TPD0 用 gB20。
2. 指纹 IRQ / 指纹 power/reset / 触摸板 / TrackPoint / 蓝牙 / WWAN / WLAN / SD
   作为 g14p4 的 ACPI pin：见 §7.3 表，全部排除。
3. “OS 识别分支导致 pad 配置”：pad 配置在 OS 前；`OSYS` 只影响 `_CRS` 资源类型。
4. “普通 Windows GPIO 驱动认领 g14p4”：host-owned=0、SCI 路由、Linux `-EBUSY`。
5. “g14p4 是公开 RVP 表的原样条目”：公开 RVP 表没有 GPP_E4（`grep` 0 命中）。

---

## 9. BIOS 8.90 是否可能修复：可验证判据

> 前提：**当前没有 8.90 DSDT/SSDT/SPI dump**。以下判据不是结论，而是“拿到 8.90
> 数据后如何判定”的清单。不能凭 release notes 或包大小声称会/不会修。

| # | 判据 | 验证方法 | 若成立 | 若不成立 |
|---|---|---|---|---|
| 1 | 8.90 `AL6F`/`_L6F` 是否新增 g14p4 处理 | 从 8.90 SPI dump 或 `BIOS_Package` 残留取 DSDT/SSDT；`iasl -d`；grep `AL6F`、`ISME`、`CAGS`、`0x000E0004` | 若新增 `ISME/CAGS(0x000E0004)` 或 group14 循环 → 针对性修复，更新很可能解决 | 若仍只有 PSWP/WLWK/WWKP/PSW2 → ACPI 未修 |
| 2 | 8.90 是否清 `GPI_GPE_EN` bit4 或改 g14p4 pad | 在 8.90 启动后用 E3b 只读脚本读 `0xFD6A0AB0/0xFD6A016C/0xFD6A00BC` | 若 `EN` bit4=0、`RXEVCFG=disabled` 或 `SCI=0` → pad 层修复 | 若值不变 → pad 层未修 |
| 3 | 8.90 GNVS 默认值是否变化 | 读 0x465–0x47D；对比 `GFPI/GPLI/GPLR/FPTT` | 若 `GFPI` 不再是 gE3 或 absent-device 字段被清零 → 表被裁剪 | 若仍 `FPTT=0/GFPI=gE3` → 静态残留仍在 |
| 4 | 8.90 ACPI OEM revision/date 是否变化 | `acpidump` 头；`iasl` 头 | 若 ACPI 重新构建且 g14p4 相关变化 → 可能修 | 若 ACPI 未变 → 不是 ACPI 修复 |
| 5 | 8.90 EC 5.30 是否改变板级信号 | 对比 EC 版本/行为；观察 `STS` 是否再置位 | 若 EC 停止驱动 g14p4 → storm 可能停止（但不是 ACPI 修复） | 若 EC 无关 → 不修 |
| 6 | 官方 release notes 是否提到 GPIO/GPE/ACPI | 官方页面 | 直接证据 | 当前没有提到（弱阴性，不是证明） |

**最可靠的验证**：拿一台已装 8.90 的同型 G83/HR，做只读 SPI dump 或
`%COMMONAPPDATA%\dynabook\BIOS_Package` 残留；用 `acpidump`/`iasl` 对比 DSDT/SSDT，
并用 E3b 只读脚本读 pad/GPE 寄存器。**不要用刷 BIOS 的方式做验证**；本轮也不刷。

**当前判断（L3）**：8.90 的官方变更点（USB-C 有线 LAN 启动、关机功耗、EC 5.30）
与 GPE/GPIO 无直接关系；它**不太可能是针对 0x6F/g14p4 的修复**。但“不太可能”不是
“不会”；如果 8.90 的 EC 5.30 改变了 g14p4 的板级信号，storm 可能间接消失。

---

## 10. 8.60 镜像与 8.90 数据的可得性

### 10.1 已取得

- **8.60 ACPI**：本机运行中的 DSDT/SSDT 已 dump；DSDT SHA256 `b97a49fa…`；
  OEM revision 2023-06-20；SMBIOS 8.60/07/19/2023。**这是完整的 8.60 ACPI 基线。**
- **8.60 updater**：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v860.exe`
  （12,037,696 字节，2023-08-11，SHA256 `4d9d768a…`）；已只读下载到 scratch；
  CAB 不透明（熵 8.0、无容器/固件签名，疑似加密），不能取 firmware image。
- **8.90 updater**：本地 `BIOS/v890/bios_v890.exe`（17,798,112 字节，SHA256 `0da77645…`），
  与官方 HEAD 一致；CAB 不透明（疑似加密），不能取 DSDT。

### 10.2 未取得

- **8.60 SPI/firmware image**：没有；只有 encrypted updater。若需要 8.60 firmware code/
  board table，必须从运行 8.60 的机器做只读 SPI dump，或厂商服务。
- **8.90 DSDT/SSDT/SPI image**：没有；这是“8.90 是否修复”无法判定的唯一硬阻塞。
- **8.90 `BIOS_Package` 残留**：没有已装 8.90 的 Windows 机器。
- **GPP_E_4 板级 net/schematic**：没有；无法确定具体信号。
- **动态 SSDT**：未 dump；可能有未捕获的 handler。

### 10.3 版本歧义记录

- `g83/xxp` 的 8.60 = 2023.8.24（G83/HR 本机）。
- `g83/xxv`、`g83/xxw` 的 “8.60” = 2026.3.19（G83/KU/KV/KW/KY、GCX83/V 等），
  文件 20.8MB；**不是本机 8.60**。不要把这两个 8.60 混用。
- `g83/xxp` 页面现在只挂 8.90；8.60 的直接文件仍 200，但页面不再链接（L1）。

---

## 11. 建议的下一步（只读）

1. **拿 8.90 ACPI**：从已装 8.90 的同型 G83/HR 做只读 SPI dump，或取
   `%COMMONAPPDATA%\dynabook\BIOS_Package` 残留；`acpidump` + `iasl`；按 §9 判据
   对比 `_L6F/AL6F`、GNVS、pad 配置。**不要刷 BIOS。**
2. **扩展 E3b 只读采样**（若 Linux 机可用）：读 GPP_E_3/E_6/E_17 的
   `PADCFG0/HOSTSW_OWN/STS/EN`，与 g14p4 对比。若这些 absent-device pad 也都是
   SCI-enabled，则“静态表不裁剪”得到直接证实；若只有 g14p4 是 SCI，则更像
   g14p4 专属板级信号。
3. **动态 SSDT 检查**：在 Linux 下 dump `/sys/firmware/acpi/tables/dynamic/`，
   确认没有隐藏的 g14p4 handler。
4. **EC 版本/行为**：读 SMBIOS Type 221 的 `EC FW Version`（AMI 私有格式，需谨慎解码）
   或 8.90 包 `InternalName` `08900530`；确认 EC 5.30 是否可能影响 g14p4。
5. **区分“持续高”与“一次性 latch”**：在另行批准的修复/测试计划中，做一次
   `CAGS(0x000E0004)` 或临时 `GEN0` 测试；本轮禁止写寄存器，不能做。
6. **不要**重复 15MB CAB 解密/Ghidra；没有密钥/SPI dump 时该路线没有新信息。

---

## 12. 附录：命令、URL、文件

### 12.1 关键命令（只读）

```bash
# SMBIOS 真实值
python3 - <<'PY'  # 解析 Captures/.../SMBIOS/DataV1.bin
# Type 0/1/2/11/221 ...
PY

# ACPI 字段/写入者
grep -n "OperationRegion (GNVS" DSDT.dsl
grep -n "GFPS\|GFPI\|GPLI\|GPLR" DSDT.dsl
grep -rnE "Store \([^,]+, *(GFPI|GFPS|GPLI|GPLR|GPLP|GPDI|GBTK|GBTI|WBBR)\)" DSDT.dsl SSDT-*.dsl
grep -l "GNVS" SSDT-*.dsl

# _L6F/AL6F
sed -n '28729,28745p' DSDT.dsl
sed -n '2905,2946p' SSDT-5.dsl

# PE 资源/版本（自定义 Python 解析，非反编译）
# /10/CAB、/10/OPT、/16/1 ...

# 官方 HEAD
curl -sIL "https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v890.exe"
curl -sIL "https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v860.exe"

# 8.60 包只读下载（未执行）
curl -sL -o agents/scratch/F2/bios_v860.exe \
  "https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v860.exe"

# macOS 只读
system_profiler SPHardwareDataType
nvram -p
ioreg -rc AppleSMBIOS -l -w0
ioreg -rc VoodooGPIOTigerLakeLP -l -w0
```

### 12.2 URL（访问日期 2026-11-28）

- 官方 8.90 页面：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm`
- 8.90 文件：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v890.exe`
- 8.60 文件：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/bios_v860.exe`
- 另一个 8.60（不同分支，勿混用）：`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxv/bios/index_j.htm`
- Intel TGL-U RVP GPIO 表（edk2-devel Patch V3 4/8）：
  `https://www.mail-archive.com/devel@edk2.groups.io/msg27601.html`
- Linux v6.12 `pinctrl-intel.c`：
  `https://cdn.jsdelivr.net/gh/torvalds/linux@v6.12/drivers/pinctrl/intel/pinctrl-intel.c`
- Linux v6.12 `pinctrl-tigerlake.c`：
  `https://cdn.jsdelivr.net/gh/torvalds/linux@v6.12/drivers/pinctrl/intel/pinctrl-tigerlake.c`

### 12.3 文件/SHA256

| 文件 | SHA256 |
|---|---|
| `Captures/.../ACPI/DSDT.aml` | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` |
| `Captures/.../SMBIOS/DataV1.bin` | `455bd8120660c8e61c57f85b24d651fda96a91a3f93436d218c2745431bdb8ef` |
| `BIOS/v890/bios_v890.exe` | `0da776453a852d0bc6a0c50bf2adeb766cc4b1daecdf44972b37de1b9918725b` |
| `BIOS/v890/res_1_1_15070384.bin` | `98a64e80ca16f4a08e73fe9319a70df754907fbcc9a94541f39e8e37370951af` |
| `agents/scratch/F2/bios_v860.exe` | `4d9d768add6891c56c48cbdaa34e1f69d78904943fc8b19836307cbdfe83f89f` |
| `agents/scratch/F2/cab_v860.bin` | `3c697103282941f64edce8ade9926b6d8415a7df0ccf88c712273d8926aa2306` |

### 12.4 与既有报告的关系/修正

- **D 报告**：曾把 `GPDI=g14p4` 列为“首要待测”；E3b 实测 `GPDI=GPP_B_20`，
  g14p4 不是触控板。D 报告“GPP_E 是设备 GPIO 组”的观察仍成立（GPLR=gE6、GPLI=gE17）。
- **B 报告**：`_L6F` 只覆盖 4 个 pad 的结论，本轮用行号复核成立。
- **F 脚本审计**：`RXEVCFG/SCI/RX/TX` 位解码当时未独立核实；本轮用 Linux v6.12
  定义复核，脚本解码正确（`PADCFG1` 除外，mainline 未命名 bit4/5）。
- **MERGE 报告**：`res_1_1_236291.bin` 是 `.text` 切片，不是资源；本轮确认。
- **V8.90**：本轮新增“8.60 直接 URL 仍可用”和“xxv/xxw 的 8.60 是另一分支”两个
  事实；8.90 ACPI 仍未取得，结论未变。

### 12.5 阻塞清单（明确）

1. 8.90 DSDT/SSDT/SPI dump **未取得** → 无法判定 8.90 是否修。
2. 8.60/8.90 `CAB` 加密，无厂商密钥/签名工具 → 不能静态解包。
3. 无 GPP_E_4 板级 schematic/boardview → 不能命名具体信号。
4. 无动态 SSDT dump → 不能 100% 排除隐藏 handler。
5. 无 Windows ACPI/GPIO trace → 不能观察 Windows 下 GPE 行为。
6. 本轮禁止写寄存器 → 不能区分“持续高”与“一次性 latch”。
7. macOS live SMBIOS 被 OpenCore 伪造 → 只能用静态 SMBIOS 确认 BIOS/SKU。
8. 8.60 firmware/SPI image 没有；只有 8.60 ACPI + encrypted updater。

---

**最终一句话**：8.60 的 ACPI 侧确实没有 g14p4 的 handler；固件侧把 g14p4 配成了
ACPI-owned、level、SCI 输入并使能了 GPE。最合理的根因是“固件 GPIO/GNVS 表按
参考设计/多 SKU 静态配置，未按本 SKU 设备存在性裁剪，AML 也没有对应 consumer”，
而不是某个已知设备、OS 分支或 Windows GPIO 驱动。g14p4 的具体板级信号仍需
8.90/SPI/boardview 才能定案；8.90 是否修复目前无法判定。
