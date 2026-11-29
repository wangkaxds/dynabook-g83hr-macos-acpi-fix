# Dynabook G83/HR — ACPI GPE 0x6F 中断风暴根治计划书

> 用途：交给另一个 AI/工程师独立审阅。文档自包含，包含实测数据、证据等级、已失败实验、当前稳定配置、Linux Live 诊断方案、根因决策树和验收标准。
> 证据标签：**[实测]** 本机运行数据；**[源码/固件]** ACPICA/Linux/DSDT 源码或反汇编支持但未在本机直接读回；**[推测]** 逻辑推断；**[已排除]** 有直接反证。

---

## 0. 一句话结论

0x6F 风暴的“执行链”已被切断（当前用硬屏蔽：`_L6F` 改名后不再定义），但**真实硬件事件源尚未定位**。要根治，必须用 Linux Live 只读采集 GPE 计数、GNVS/GPIO、PCIe PME 和 ACPI 错误，确认是 GPIO pin、PCIe PME、EC 还是固件 handler abort，然后针对源修 `_L6F`/`AL6F`/设备配置，最终移除硬屏蔽。

---

## 1. 机器与系统

- 机型：Dynabook G83/HR
- CPU：Intel Core i7-1165G7（Tiger Lake-U，4C/8T）
- GPU：Intel Iris Xe 96 EU，PCI ID `8086:9A49`
- 内存：12GB DDR4-3200
- SSD：Samsung PM991 256GB（`MZVLQ256HAJD-00000`，FW `FXV7101Q`）
- 无线：Intel AX201（macOS 用 `itlwm`/`AirportItlwm` 2.4.0）
- 声卡：Realtek ALC257（`10EC:0257`）
- 触摸板：TOSB1000 I2C HID（VoodooI2C）
- 系统：macOS Tahoe 26.7.3（25G342）
- 引导：OpenCore 1.0.8 RELEASE，SMBIOS MacBookPro16,2
- 图形：WhateverXe 0.8.6 + 本机 SHP1562 速率表补丁（内屏 1920×1080@60、30-bit、Metal 2、1536MB 正常）
- 固件：Dynabook G83 系列共用 BIOS 模块 `bios_v890.exe`（V8.90，2025-02-20，覆盖 G83/HR、HS、HU、HV、GCX83/P、GCX83/U）**[源码/外部资料]**

### 外部同型证据

- Volumio 社区 2024：Dynabook **G83/HU**（i5-1145G7）Linux 下 CPU#0 98.3% sy，`gpe6F` 高；`echo disable > /sys/firmware/acpi/interrupts/gpe6F` 后 CPU#0 99.7% id。
- ThinkPad T14p Gen4：`_L6F → AL6F → \_SB.PC00.RP05.WAKG` 缺符号 → AE_NOT_FOUND → handler abort → GPE 0x6F 风暴。
- ASUS ExpertBook P3605CVA：`_FST/CFSP` 缺符号 → 0x6F 风暴。
- HP OMEN：Windows + Linux 均 0x6F 风暴，`_L6F` 相关。
- Dynabook RZ/EX：GPE 0x6E 风暴（EC `_Q01/CHRG` 缺符号）。

---

## 2. 症状与量化

### 2.1 风暴期 **[实测]**

- `kernel_task` 108–130%
- `ACPI Statistics`：SciCount ~300–345/s，`GpeLastDispatched=111`（GPE 0x6F），`MethodCount` ~1.2–1.3 万/s
- `GpeCount/SciCount ≈ 1.006`（0x6F 绝对主导，不是“最后标记”）
- spindump：`thread call high #14/#15` 在 `AppleACPIPlatform` 内 **0.786–0.796s/s**
- 整机 14–15W，64–87°C，风扇持续高
- 跨重启持续；与 OpenCode、clang、`duetexpertd`、Wi-Fi、SD 卡无关

### 2.2 硬屏蔽后 **[实测]**

| 指标 | 风暴期 | 硬屏蔽后 |
|---|---|---|
| SciCount | ~300–345/s | **~24–29/s** |
| `GpeLastDispatched` | 111（0x6F） | **110（0x6E）** |
| MethodCount | ~1.2 万/s | ~27/s |
| `kernel_task` | 108–130% | 3.5%（空闲）/ 16%（开机维护） |
| spindump 最大线程 | 0.796s/8s | 0.054s |
| Package power | 14–15W | **5.75–6.06W** |
| 温度 | 64–87°C | **49–52°C** |

### 2.3 当前未解决

- **S3 系统睡眠被阻塞**：`pmset -g log` 显示 `Total Sleep/Wakes since boot: 0`；`PMRD: System sleep prevented by kPMCPUAssertion`；`IOPMrootDomain.DriverPMAssertionsDetailed` 显示 `Owner=com.apple.pci.hostBridge.preventSleep`。`pmset sleepnow` 只进入 dark wake/显示休眠。
- 剩余 GPE 0x6E ~24–29/s（EC 事件），功耗/温度正常，不导致风扇高。
- 真实 0x6F 事件源未定位。

---

## 3. 已确认/高置信机理

### 3.1 ACPICA 自动使能 `_Lxx` GPE **[源码/固件]**

- `AcpiEvInitializeGpeBlock()` 在启动时对每个有 `_Lxx`/`_Exx` 方法、且非 `CAN_WAKE` 的 GPE 调 `AcpiEvAddGpeReference()`，**自动 enable**，不需要 `_PRW`。
- 这解释了：
  - 为什么删掉 RP03/04/05/08 的 `_PRW` 后风暴仍在；
  - 为什么 `GGPE 0x6F→0x69` 只改唤醒描述、无效；
  - 为什么 `GPEMASK` 在 `_INI` 清 `0x187D` bit7 后仍被写回。

### 3.2 ACPICA 的 GPE 掩码状态 **[源码/固件]**

- `AcpiEvFinishGpe()`：level GPE 在 handler 返回后清 status，再按影子 `EnableMask` 调 `AcpiHwLowSetGpe(CONDITIONAL_ENABLE)` 重写 enable。
- `AcpiMaskGpe()`：置 `MaskForRun`，`AcpiHwLowSetGpe()` 在 `MaskForRun` 置位时**跳过 enable 写**；`_PRW`/wake/`AcpiEnableGpe` 都无法把它重新打开。
- `AcpiDisableGpe()` 只减引用，不能防后续 enable；Linux sysfs `mask` 比 `disable` 更适合永久压制。
- macOS `BootKernelExtensions.kc` 导出 `_AcpiMaskGpe` 等符号；但 `AppleACPIPlatformUserClient` 只有 addressSpaceRead/Write/debuggerCommand，**没有 GPE 用户态接口**。

### 3.3 DSDT 处理链 **[源码/固件]**

```
_GPE._L6F (DSDT:28729)
├─ AL6F()                     (SSDT-5:2905)
│  ├─ ISME(PSWP/WLWK/WWKP/PSW2)
│  └─ SHPO/CAGS（只清 4 个 GNVS GPIO）
└─ If (CPRT) → P0L6/P1L6/P2L6  (SSDT-2)
```

- `_L69`（GPE 0x69，DSDT:27837）才遍历 RP01–RP24 调 `HPME()`，清 PCIe config 0xDC 的 `PMSX`（PME status）。
- `_L6F` **没有 PCIe PME 清除路径**；`AL6F` 只对 4 个 GNVS GPIO 做 `ISME → SHPO → CAGS`。
- `GGPE()`（DSDT:10431）在 GPE 组/位不匹配时**兜底返回 0x6F**；`_PRW` 用 `GPRW(GGPE(...),4)`。
- FADT：GPE0 = `0x1860`，len `0x20`，SystemIO，Byte Access；GPE 0x6F = status `0x186D` bit7 / enable `0x187D` bit7；0x6E = 同字节 bit6（S0ixStandby 独立佐证）。

### 3.4 本机日志 **[实测]**

- **没有** `AL6F`/`WAKG`/`_L6F`/`P0L6` abort；AE_NOT_FOUND 54–74 条为基线（`SSDT:SYSTEM-1`、`HDAS.VDID`、`EC.GBGR`、`_Q01` 等）。
- `SSDT:SYSTEM-1` 加载失败（`UBTC` 表序），与 GPE 无关。
- `GPE _L73 has no implementation`（空方法），不是当前源。
- `SSDT-I2C0ADR` 的 `_ADR` AE_ALREADY_EXISTS（重复对象），触摸板正常，属良性。

---

## 4. 已做实验（含失败）

| # | 实验 | 结果 | 解释 |
|---|---|---|---|
| 1 | 移除 `-vi2c-force-polling` | 触摸板 APIC 正常，风暴仍在 | 只影响 I2C 轮询 |
| 2 | 禁用 `SSDT-DEEPIDLE` | 风暴改为开机即现 | DEEPIDLE 不是根因 |
| 3 | `GGPE 0x6F→0x69` | 日志 `replaced 1 of 1`，风暴不变 | Darwin 下 RP03/04/05/08 `_PRW` 被移除，`GGPE` 是死代码 |
| 4 | `GPEMASK` 清 `0x187D` bit7 | SSDT 加载、设备注册，风暴不变 | ACPICA 重新写 enable |
| 5 | `_L6F` 调 `_L69` | AE_NOT_FOUND 刷屏、开机极慢 | `_L69` 引用不存在的 `PC01/TRP0` |
| 6 | v2 `_L6F=XL6F()+HPME(RP01–08)` | 无刷屏，风暴不变 | 仍定义 `_L6F` → auto-enable；HPME 只覆盖 RP01–08 |
| 7 | `-s0ixoff` / `-s0ixecwake` | 均无效 | S0ixStandby/EC 0x6E 不是 0x6F 源 |
| 8 | Wi-Fi 关射频 / SD 弹出 | SCI 不变 | 源锁存后与设备无关 |
| 9 | **`_L6F` 只改名、不补定义** | **风暴消失** | **当前硬屏蔽** |
| 10 | 恢复原始 `_PRW` + `_L6F` | **风暴回来 ~316/s** | `_PRW`/CAN_WAKE 假设不成立 |
| 11 | 移除 `-s0ixecwake` + 禁用 S0ixStandby + 禁用 `_PRW` | 伴随 WindowServer watchdog/GPU restart，已回退 | 多变量叠加，不能归因；不再重复 |

### 事故记录

- 18:58–19:00 出现 `Kernel_*.gpuRestart` ×3、`WindowServer-*.userspace_watchdog_timeout.spin` ×2、`shutdown_stall`；**没有 kernel panic**。
- 发生在电源/睡眠多变量实验期间；回退到 18:43 稳定配置后，新启动无新报告。
- 当前稳定性：5.75W/49°C，风暴消失，显示/触摸板正常。

---

## 5. 当前稳定配置与回退

- 当前 config SHA：`469ccc87…`
- boot-args：`-allow3d -disablegfxfirmware -igfxdvmt alcid=11 -wex-cdclk-sanitize -wex-blfix -wex-hdmi-clock600 -wex-hdmi-scdc-write -tgldmic -v keepsyms=1 debug=0x100 -wex-shp14b8-rate -s0ixecwake`
- ACPI Add：PLUG、EC-USBX、I2C0ADR、PNLF-XSPNLF、G83-Brightness、DEEPIDLE、RPWAKE、PWRWAKE 启用；GPEMASK/L6FHPME/L6FMASK 禁用
- ACPI Patch：OSYS→Darwin、I2CN、TPD0 _STA、HDAS→HDEF、EC _Q84/_Q86/_REG、RP03/04/05/08 `_PRW→XPRW`、`_L6F→XL6F` 启用
- Kernel：S0ixStandby 0.5.9 启用
- 备份：
  - `Backups/stable-hardmask-20261127-1938/`（完整 OC + SHA256SUMS，config SHA `469ccc87…`）
  - `Backups/internal-pre-l6f-hardmask-*.plist`
  - `Backups/internal-pre-remove-s0ixecwake-*.plist`
  - `Backups/internal-pre-rootprw-*.plist`
  - 手机救援：`<PHONE_UEFI>`（未动）
  - SD 卡：`OPENCORE`（EFI 未动；新增 `gpe-diag/`）
- 回退：把对应 plist 复制回 `<ESP>/EFI/OC/config.plist`，重启。

---

## 6. 根因候选（按证据强度）

| 排名 | 候选 | 支持 | 反证/待查 |
|---|---|---|---|
| 1 | **GPIO GPE 源不在 AL6F 的 4 个 GNVS GPIO 内**（或 GNVS 值无效） | 0x6F 是共享 GPIO GPE；`_L6F` 只清 4 个；每次 dispatch ~43 方法，像跑完未命中；G83/HU Linux 同类 | 需 Linux GPIO/`acpidbg` 实测 |
| 2 | **PCIe PME 映射到 0x6F**（RP09 NVMe / RP08 SD / TDM0） | P1 Gen9 同机制；v2 只覆盖 RP01–08，漏 RP09 | 需 `lspci` Root Status/PME、`setpci` 读回 |
| 3 | **隐藏的 AE_NOT_FOUND/AML index abort** | T14p/ASUS 同型；本机表有 `H_EC`/`GPDI`/`HS09` 缺失 | 本机日志目前无 `_L6F` abort；需 Linux dmesg |
| 4 | EC GPE 0x6E / S0ixStandby | 0x6E 同字节 bit6；S0ixStandby 管理 | `GpeLast=0x6F`；`-s0ixoff`/`-s0ixecwake` 无效 |
| 5 | `_L73` 空 handler | 空方法；固件可能 enable | 无 0x73 计数证据 |
| 6 | OSYS/`_OSI` 分支 | 无 GPE 相关分支 | **[已排除]** 仅 TCSS `_DSM` 使用 OSYS≥0x07DF |

---

## 7. Linux Live 诊断计划（离线脚本）

### 7.1 为什么 Linux

- Volumio G83/HU 已证明 Linux 下可复现 `gpe6F` 风暴；
- Linux 有 `/sys/firmware/acpi/interrupts/*`、`acpidbg`、GPIO/EC debugfs、`lspci -vv`/`setpci`；
- macOS 用户态没有这些接口。

### 7.2 介质与工具

- **SystemRescue 13.03**（约 1.34GB，4GB U 盘足够；Arch 内核，诊断工具齐全；有线网可用）。
- 目标 U 盘：`disk7`，4.0GB，UDisk（**不是** `disk8` <PHONE_UEFI>，**不是** `disk2` SD）。
- SD 卡 `OPENCORE` 作为数据盘：脚本和输出放 `gpe-diag/`，不动 `EFI/`。
- 小米9 <PHONE_UEFI> 是 macOS 救援盘，**绝对不动**。

### 7.3 脚本

`Tools/linux-gpe-diag.sh`（已放到 SD 卡 `gpe-diag/linux-gpe-diag.sh`），自包含 bash + awk：

- 系统：`uname`、`dmidecode -t bios/system`、`lspci -nn/-t/-vv`、`lsusb`、`lsblk`、`/proc/interrupts`、`lsmod`、`/sys/power/*`
- ACPI 表：复制 `/sys/firmware/acpi/tables/*`（DSDT/SSDT/FACP）
- 错误：`dmesg` + `Aborting method|AE_NOT_FOUND|AE_AML|_L6F|AL6F|GPE|ACPI Error`
- GPE：两次快照（10s），算 `gpe6F/6E/69/73/all` 每秒速率
- `acpidbg`：`PSWP/WLWK/WWKP/PSW2/P0WK..P3WK/GEI0..2/GED0..2/CPRT/SGGP/P1GP..P3GP/PCHS/PCHL/WLRP/WWRP/RPNB/RPN2`（若内核支持）
- GPIO/pinctrl debugfs、`ec_sys`（EC IO/GPE）、PCIe Root Status/PMCSR（只读 `setpci`）
- 输出打包到 SD 卡 `gpe-diag-<时间>/` + `.tar.gz`
- 可选、手动、可逆：`echo mask/unmask > gpe6F` 对照；脚本只打印命令，不自动执行

### 7.4 操作步骤（用户只需 4 步）

1. 4GB U 盘写入 SystemRescue；重启 F12 → UEFI UDisk（不选 <PHONE_UEFI>）。
2. 挂载 SD 卡：`lsblk` 找 31.3GB OPENCORE → `mount /dev/sdX1 /mnt/sd`。
3. `sudo bash /mnt/sd/gpe-diag/linux-gpe-diag.sh`。
4. 跑完重启回 macOS，把 `gpe-diag-*.tar.gz` 路径告诉主代理。

### 7.5 离线限制

- 进 Linux 后主代理（OpenCode）不可用；脚本必须一次性采集完整。
- 后续实验需**预写脚本**，每轮重启回来分析，不能实时调整。
- 如果脚本缺工具（如 `acpidbg`/`ec_sys`），会在输出里记录；第二轮用 `pacman -S` 或替代路径。

---

## 8. 分析决策树

| Linux 观察 | 结论 | 修复方向 |
|---|---|---|
| `gpe6F` ~300/s，`gpe6E/69/73` 低 | 0x6F 主源 | 继续 GPIO/PME |
| dmesg 有 `Aborting method \_GPE._L6F/AL6F`、`AE_NOT_FOUND` | 固件 handler abort | 补定义缺失对象（WAKG 等）或加 `CondRefOf` |
| `gpe6F` 高，GPIO debugfs 某 pin STS 置位 | GPIO 源 | 在 `_L6F`/`AL6F` 对实际 pin 调 `SHPO/CAGS`；或修 GNVS/`GGPE` |
| `lspci` Root Status PME_Status=1，Requester ID 指向某 RP | PCIe PME 源 | 对该 RP 调 `HPME()`/清 PME enable；或只禁用该设备 wake |
| `gpe6E`/`ec0/gpe` 高，`_Qxx` AE_NOT_FOUND | EC 源 | 修 `_Qxx`/EC，不禁用 EC |
| Linux 不复现 | OS 处理差异 | 对照 Linux `acpi_mask_gpe`/GPE 初始化顺序 |
| `PSWP/WLWK/...` 为 0 或 `GGPE` 返回 0x6F | GNVS/映射错误 | 修 `AL6F` GPIO 表或 `GGPE` 兜底 |

---

## 9. 根治修复设计（按分支）

- **缺符号/abort**：SSDT 定义缺失对象（如 `WAKG`）或给 `AL6F` 引用加 `CondRefOf` 保护；恢复 `_L6F`，不加硬屏蔽。
- **GPIO 源**：在 `_L6F`/`AL6F` 中对实际 pin 调 `ISME/SHPO/CAGS`；修正 GNVS 值或 `GGPE` 映射；保留唤醒。
- **PCIe PME 源**：对具体 RP 调 `HPME()`/清 PME enable；只禁用不需要的设备 wake，不禁用整条根端口/正常功能。
- **EC 源**：修 `_Qxx`/EC 事件，不禁用 EC。
- **禁止**：硬屏蔽作为最终方案、禁用整个 ACPI/EC、刷 BIOS、写未验证寄存器。

---

## 10. 验收标准

1. 空闲 SCI 相对风暴基线下降 ≥99%（目标 <3/s，至少 <10/s），接近正常平台基线。
2. `kernel_task` 空闲 <10%。
3. `AppleACPIPlatform` 不再持续消耗 CPU。
4. 无持续 ACPI 错误刷屏。
5. 功耗/温度/风扇正常（目标 ~5–6W / 50°C 空闲）。
6. 至少 3 次 S3 睡眠/唤醒。
7. 冷启动 + 正常重启。
8. 内屏/Metal/触摸板/电池/存储/USB/音频/网络无回归。
9. 最终补丁、原理、实验数据、回退方法齐全。
10. **不依赖 GPE 0x6F 硬屏蔽。**

---

## 11. 风险与回退

- U 盘写入破坏性：只写 `disk7` 4GB UDisk；不写 `disk8` <PHONE_UEFI>、不写 `disk2` SD 的 EFI。
- Linux Live 只读：脚本不写硬件寄存器；唯一写入是 SD 卡输出、debugfs 挂载、`modprobe ec_sys`。
- GPE mask 对照仅手动、可逆；不自动执行。
- 不刷 BIOS、不写 PCI/MMIO/IO 寄存器。
- 所有 EFI 改动先备份；失败回退 `Backups/stable-hardmask-20261127-1938`。

---

## 12. 请另一个 AI 重点审查的问题

1. `_L6F`/`AL6F`/`_L69`/`GGPE` 的调用图与寄存器分析是否有遗漏？特别是 GPIO `GADR/GINF/GPCL/GPCH` 与 `GEI0..2/GED0..2` 的匹配逻辑。
2. 为什么 `_PRW` 恢复 + `_L6F` 恢复后风暴仍回来（~316/s）？是 `_PRW` 在 GPE 初始化之后才评估，还是固件/`GGPE` 仍返回 0x6F？
3. 0x6F 的真实源最可能是哪个 GPIO pad 或 PCIe RP？本机拓扑：RP08=Realtek SD（87:00.0）、RP09=Samsung NVMe（88:00.0）、RP03/04/05 无 PCI 功能、PEG0 无设备、TDM0=USB4 NHI 无驱动。
4. `com.apple.pci.hostBridge.preventSleep` 与 S3 阻塞是否可能由同一个未清的 PME/GPIO 源导致？硬屏蔽后 S3 被阻塞，是否说明源仍处于 pending？
5. Linux 诊断脚本还缺哪些关键数据？`acpidbg`/`ec_sys`/GPIO debugfs 是否足够区分 GPIO/PME/EC？
6. 有没有比 Linux Live 更安全的 macOS 只读方案（如只读 kext dump GNVS/GPIO/PME），风险如何？
7. 最终修复是否可以用 `AcpiMaskGpe` kext 作为过渡，同时继续找源？这是否违背“不依赖硬屏蔽”的最终要求？
8. 是否有已知的 Tiger Lake/Dynabook G83 V8.90 BIOS GPE quirk/补丁可以参考？

---

## 13. 关键文件与路径

- 进度：`PROGRESS.md`、`HANDOFF.md`
- 当前 EFI 备份：`Backups/stable-hardmask-20261127-1938/`
- ACPI 采集：`Captures/SysReport-20261127-0451/ACPI/`（DSDT.aml/dsl、SSDT-*.aml/dsl、FACP-1.dsl）
- 自定义 SSDT 源码：`Sources/ACPI/`
- 诊断脚本：`Tools/linux-gpe-diag.sh`、`Tools/LINUX-GPE-DIAG.txt`
- SD 卡脚本：`<SD_VOLUME>/gpe-diag/linux-gpe-diag.sh`
- iasl：`Tools/acpica/acpica-unix-20260930/generate/unix/bin/iasl`
- 手机救援：`<PHONE_UEFI>`（未动）
- Linux ISO：`Downloads/LinuxISO/systemrescue-13.03-amd64.iso`（下载中，校验 `b71b98ba6b92145524cb1a72206b9888a59861ad6fb05d127faf618ca0136891`）

---

# 附录 A：前因后果（叙事版）

## A1. 最初的误判：以为是软件负载

机器最初的表现是风扇持续高、`kernel_task` 100%+。第一反应是 OpenCode/clang/`duetexpertd`、Metal 编译、Spotlight 索引等软件负载。实测后发现：

- OpenCode/clang 只是短暂峰值，退出后 `kernel_task` 仍然 100%+；
- `duetexpertd` 会自行回落；
- `MTLCompilerService`/`mediaanalysisd` 曾有问题，但停用后风暴仍在。

真正的证据来自 `ACPI Statistics`：SciCount ~300–345/s、`GpeLastDispatched=111`（GPE 0x6F）、MethodCount ~1.2 万/s；spindump 里 `thread call high #14/#15` 在 `AppleACPIPlatform` 内消耗 0.796s/s。这不是普通软件负载，而是 **ACPI GPE 中断风暴**。

## A2. 什么是 GPE，为什么会风暴

GPE（General Purpose Event）是平台共享的中断线，GPIO、PCIe PME、EC 等事件都可能汇到同一个 GPE。固件 DSDT 为 GPE 0x6F 定义了处理程序 `_L6F`：

```
_L6F
├─ AL6F()：只检查 PSWP/WLWK/WWKP/PSW2 四个 GNVS GPIO，
│          命中才 SHPO/CAGS 清 GPIO per-pad 状态
└─ CPRT 分支：P0L6/P1L6/P2L6（PEG/雷电）
```

如果真正的事件源**不在这四个 GPIO 里**（或 GNVS 值为 0/无效），`AL6F` 就不会执行 `CAGS` 清源；`_L6F` 也没有 PCIe PME 清除路径。0x6F 是 level 触发：handler 返回后，PCH 的 GPE status 被 ACPICA 清掉，但硬件源仍然拉着，status 立刻重新置位 → SCI 再次触发 → 300/s 风暴。

## A3. 为什么 ACPICA 让风暴“自持”

两个关键机制：

1. **自动使能**：`AcpiEvInitializeGpeBlock()` 在启动时，只要发现某个 GPE 有 `_Lxx`/`_Exx` 方法，就会自动 enable 它，**不需要 `_PRW`**。所以只要 `_L6F` 存在，0x6F 就会被打开。
2. **按影子状态重写 enable**：`AcpiEvFinishGpe()` 在 level handler 返回后清 status，再按内部 `EnableMask` 调 `AcpiHwLowSetGpe(CONDITIONAL_ENABLE)` 重新写 enable。AML 里裸清 `0x187D` bit7 会被 ACPICA 写回；只有 `AcpiMaskGpe()` 的 `MaskForRun` 才能阻止重写。

这解释了三件事：

- 为什么删掉 RP03/04/05/08 的 `_PRW` 后风暴仍在：0x6F 由 `_L6F` 自动使能，不依赖 `_PRW`；
- 为什么 `GGPE 0x6F→0x69` 只改唤醒描述、无效；
- 为什么 `GPEMASK` 在 `_INI` 清 enable 位后仍被写回。

## A4. 为什么之前的补丁都失败了

| 补丁 | 失败原因 |
|---|---|
| 移除 `-vi2c-force-polling` | 只影响 I2C 轮询，不触及 0x6F |
| 禁用 `SSDT-DEEPIDLE` | 针对 S0ix/EC 0x6E，不触及 0x6F；反而改变时序 |
| `GGPE 0x6F→0x69` | Darwin 下 RP03/04/05/08 的 `_PRW` 已被移除，`GGPE` 是死代码；即使执行，也只改唤醒描述 |
| `GPEMASK` 清 `0x187D` bit7 | ACPICA 重新写 enable；`_INI` 时机也可能早于 auto-enable |
| `_L6F` 调 `_L69` | `_L69` 引用不存在的 `PC01/TRP0` → AE_NOT_FOUND 刷屏；且 `_L69` 不清 GPIO |
| v2 `_L6F=XL6F()+HPME(RP01–08)` | 仍然定义了 `_L6F` → ACPICA 仍 auto-enable；HPME 只覆盖 RP01–08，漏 RP09（NVMe）；HPME 只清 PME，不清 GPIO |
| `-s0ixoff`/`-s0ixecwake` | S0ixStandby/EC 0x6E 不是 0x6F 源 |
| Wi-Fi 关射频 / SD 弹出 | 源一旦锁存，移除“点火设备”不会让风暴停止 |
| 恢复 `_PRW` + `_L6F` | 实测风暴回来 ~316/s；`_PRW`/CAN_WAKE 假设不成立 |

## A5. 为什么硬屏蔽有效，但为什么不是根治

**有效原因**：把 `_L6F` 改名为 `XL6F`，并且**不再定义任何 `_L6F`**。ACPICA 找不到 `_L6F`，就不会把 0x6F 加入 `EnableMask`；没有 handler，0x6F 不会被 dispatch。效果等价于 Linux `echo mask > gpe6F`：

- SCI 从 ~300/s 降到 ~24–29/s（剩下的是 GPE 0x6E/EC）；
- `kernel_task` 从 108–130% 降到 3.5–16%；
- 功耗 14–15W → 5.75W；温度 64–87°C → 49°C。

**为什么不是根治**：

- 真实事件源仍然存在，只是没人处理它；
- `_L6F` 承载的 WLAN/WWAN/PEG GPIO 唤醒被一并去掉；
- S3 被 `com.apple.pci.hostBridge.preventSleep` / `kPMCPUAssertion` 阻塞（只进入 dark wake/显示休眠），很可能与未清的源/PME pending 有关。

## A6. 为什么 S3 被卡

`pmset -g log` 显示 `Total Sleep/Wakes since boot: 0`，`PMRD: System sleep prevented by kPMCPUAssertion`；`IOPMrootDomain.DriverPMAssertionsDetailed` 的 owner 是 `com.apple.pci.hostBridge.preventSleep`。

可能因果：

- 0x6F 的源（GPIO/PME）在硬屏蔽后仍然 pending；
- PCIe 主机桥检测到 pending 的 PME/设备状态，持有 preventSleep；
- 之前同时移除 `-s0ixecwake` + 禁用 S0ixStandby + 禁用 `_PRW` 的多变量实验还触发了 WindowServer watchdog/GPU restart（无 kernel panic），已回退；现在不再重复这种叠加实验。

S3 暂缓，但它和 0x6F 源很可能是同一个根因的两个表现。

## A7. 为什么必须去 Linux

macOS 用户态读不到：

- `/sys/firmware/acpi/interrupts/gpe6F` 这类 per-GPE 计数；
- GNVS 的 `PSWP/WLWK/WWKP/PSW2/P0WK..P3WK/GEI0..2/GED0..2` 实际值；
- GPIO per-pad STS、EC GPE、PCIe Root Status/PME Requester ID；
- 固件 handler 是否 abort 的完整 dmesg。

Linux 有这些接口，而且 Volumio 的 G83/HU 已经证明同平台 Linux 下 `gpe6F` 可复现、disable 后 CPU 恢复。Linux Live 是只读诊断，不修改 macOS。

## A8. Linux 数据如何导向根治

| Linux 数据 | 结论 | 修复 |
|---|---|---|
| `gpe6F` ~300/s，`gpe6E/69/73` 低 | 0x6F 主源 | 继续 GPIO/PME |
| dmesg `Aborting method _L6F/AL6F`、AE_NOT_FOUND | 固件 handler abort | 补 WAKG 等缺失对象/加 CondRefOf |
| GPIO debugfs 某 pin STS 置位 | GPIO 源 | 对实际 pin 调 SHPO/CAGS，或修 GNVS/GGPE |
| `lspci` Root Status PME=1，Requester ID 指向某 RP | PCIe PME 源 | 对该 RP 调 HPME/清 PME enable，或只禁用该设备 wake |
| `gpe6E`/`ec0/gpe` 高，`_Qxx` AE_NOT_FOUND | EC 源 | 修 `_Qxx`/EC，不禁用 EC |
| Linux 不复现 | OS 处理差异 | 对照 `acpi_mask_gpe`/GPE 初始化顺序 |

拿到数据后，移除硬屏蔽、恢复 `_L6F`，针对源做最小补丁，再按验收标准（SCI、kernel_task、功耗/温度、3 次 S3、冷启动/重启、全功能）验证。

## A9. 当前状态与下一步

- 当前：硬屏蔽稳定，风暴消失，5.75W/49°C，无新 GPU/WindowServer 报告；S3 阻塞，真实源未知。
- 下一步：Linux Live 离线脚本采集（SystemRescue 13.03，4GB U 盘；SD 卡存脚本/输出；不碰 <PHONE_UEFI>），回 macOS 分析，按决策树做根治补丁。
- 关键原则：不把硬屏蔽当最终修复；不为掩盖问题禁用正常硬件；每步单变量、可回退、有量化数据。
