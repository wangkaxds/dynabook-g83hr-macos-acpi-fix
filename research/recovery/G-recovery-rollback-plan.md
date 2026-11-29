# G — 恢复与回滚计划（Phase 5）

> **只读设计。** 本文件不创建/修改 test ESP，不格式化任何介质，不修改 NVRAM，不运行 `bless`，不修改当前 EFI/config，不重启。文中的命令是**未来**执行步骤，不是本次已执行操作。
>
> 结论先行：**当前 C 是稳定基线，但“C 可恢复”尚未被验证。** 现有 `stable-hardmask-20261127-1938` 只有 `OC/`、没有 `EFI/BOOT`；完整 ESP 备份（`Baseline-Working-Display/20261127-0213`、SD `PHONE_EFI`/`SD_<SD_LABEL>_EFI`）都是 **pre-C 或 partial-C**；没有 USB test ESP，没有回滚演练，当前内部 ESP 在本 session 无法以只读方式挂载。任何内部干预前，必须先补齐“完整 C ESP + 双介质 + USB test ESP + 回滚演练”。

- 日期：2026-11-28
- 范围：Dynabook G83/HR，macOS 26.7.3 (25G342)，OpenCore 1.0.8 `REL-108-2026-09-27`
- 基线：C（`config.plist` SHA256 `469ccc87…`）
- 证据等级：L1 直接观测 / L2 高置信推导 / L3 机制推断 / L4 未验证或已排除
- 恢复等级：R0 仅文件存在 / R1 哈希与配置验证 / R2 本机启动验证 / R3 回滚演练通过
- 主要来源：`phase5/PHASE5-BRIEF.md:3-6,66-75`；`phase3/PHASE3-REPORT.md:11-22,403-406`；`13-E3B-COMPREHENSIVE-AUDIT.md:342-344,370-373,480-487`；`08-SAFETY-AND-ROLLBACK.md:61-66,70-74`；`07-REPAIR-OPTIONS.md:85-93`；`11-NEXT-ACTION.md:64-69`

---

## 0. 结论（TL;DR）

1. **C 的可恢复性目前是 R0，不是 R2/R3。** `Backups/stable-hardmask-20261127-1938/` 有完整 C 的 `OC/`（config `469ccc87…`，`ocvalidate` 无问题，175/176 哈希 OK），但**没有 `EFI/BOOT/BOOTx64.efi`**，因此不是可直接写回并启动的完整 ESP。
2. **现有的完整 ESP 备份都不是 C。** `Baseline-Working-Display/20261127-0213/EFI` 有 `BOOT`+`OC`、837/837 哈希 OK，但 config 是 `a1913441…`，缺少 C 的 `_L6F→XL6F`（#21）与 `GGPE 0x6F→0x69`（#20），WhateverXe 仍是 0.8.5 SHP14B8，`boot-args` 没有 `-s0ixecwake`；SD 上的 `PHONE_EFI`/`SD_<SD_LABEL>_EFI` 同样是 pre-C。
3. **当前挂载的 SD `<SD_LABEL>/EFI` 不是 C。** config `92ce1a52…`：只有 RP03/04/05/08 `_PRW→XPRW`（#16–#19），没有 #20/#21；`PC711ProbeForce` 被启用；WhateverXe 是**混合包**（Info `36b93b…` 与 C 相同，但 binary `e6d482…` ≠ C `7616eb…`；config 注释仍写 0.8.5）；`boot-args` 含 `-vi2c-force-polling`，不含 `-s0ixecwake`。它是 **pre-C rescue**，只能用于“把机器救回来”，不能作为 C 的回滚目标。
4. **内部 ESP 当前不可只读挂载。** `disk0s1` 是 209.7 MB EFI；`diskutil verifyVolume`（内部调用 `fsck_msdos -n`）报 675 files、132,707 KiB free、exit 0；但 `diskutil mount readOnly disk0s1` 失败，直接 `fsck_msdos -n /dev/rdisk0s1` 以非 root 运行被拒绝。当前内部 EFI 的逐文件哈希**未被本 session 验证**；最后完整副本是 02:13（pre-C），最后 C 的 OC-only 副本是 19:38。
5. **没有 USB test ESP，也没有回滚演练。** `diskutil list` 只有内部 `disk0` 和 SD `disk2`；没有独立的 `OCTEST` 介质；所有“备份”都是文件复制，没有“从该介质启动并恢复”的记录。
6. **NVRAM 依赖比“EFI 文件”更脆弱。** 当前没有 `BootOrder`/`Boot####`（0 个 Boot 变量）；`LauncherOption=Disabled`；`efi-boot-device` 指向 macOS `boot.efi`；`boot-args` 与 `csr-active-config` 由 config 的 `NVRAM:Add/Delete` 在每次启动时写入（`NVRAM.WriteFlash=true`）。C 的 `UEFI:Drivers` 还加载 `ResetNvramEntry.efi`，`HideAuxiliary=false`，picker 可能显示 `Reset NVRAM`；测试时不要选。一个“只改 ACPI”的测试如果用了不同的 NVRAM 段，仍会改 NVRAM。
7. **最低可接受的前置条件：** 完整 C ESP（含 `EFI/BOOT`）在**两个独立介质**上均为 R1；至少一个 USB test ESP 为 R2（本机启动验证）；回滚演练 D1–D6、D8 为 R3；内部 ESP 可只读挂载并产出完整 SHA256 清单。任一不满足 → **NO-GO**。

---

## 1. 范围、约束与等级

### 1.1 硬约束

- 不创建/修改 test ESP，不格式化，不分区，不写 EFI/config/ACPI/SSDT。
- 不修改 NVRAM，不运行 `bless`，不设置 Startup Disk，不写 `Boot####`/`BootOrder`。
- 不重启，不进入 Linux，不做睡眠实验，不做硬件寄存器写。
- 只读检查允许：`diskutil list/info/verifyVolume`、`fsck_msdos -n`、`shasum`、`plutil`、`ocvalidate`、`nvram -xp`、`csrutil status`、`pmset -g`、`ioreg`、`log show`。
- 本文件只设计；不授权任何写操作。B1/GEN 写仍需单独授权。

### 1.2 L1–L4

| 等级 | 含义 | 本例 |
|---|---|---|
| **L1** | 本机直接观测/哈希/命令输出 | 文件哈希、`diskutil`、`nvram -xp`、`fsck`、`ocvalidate` |
| **L2** | 两个独立工件/配置+文档支持的高置信推导 | C patch 集、备份内容、版本匹配 |
| **L3** | 机制推断/跨模型类比，未在本机闭环 | “当前内部是 C”、`WriteFlash=false` 是否零 NVRAM 写、picker 是否显示 Recovery |
| **L4** | 未验证、无法验证或已排除 | 固件菜单键、当前 boot ESP、USB test ESP 能否启动、`bless` 重建路径 |

> 类型对应：L1 = raw observation；L2 = source/doc + artifact support；L3 = mechanism inference / cross-model analogy；L4 = unverified hypothesis 或已排除项。文中未标注的配置/hash 陈述默认 L1/L2；机制性解释默认 L3。

### 1.3 R0–R3：`file exists` ≠ `verified recoverable`

| 等级 | 定义 | 判定 |
|---|---|---|
| **R0** | 文件存在，未哈希/未验证 | 不能称为备份 |
| **R1** | 哈希清单通过、config `ocvalidate` 通过、所有 enabled 引用存在 | 可复制，但未证明能启动 |
| **R2** | 从该介质在本机启动到 picker 并启动 macOS，NVRAM diff 为零，内部 ESP 未被写 | 可称为“可启动恢复介质” |
| **R3** | 完成 D1–D6、D8 全流程（构建、启动、config 损坏、BOOT 缺失、恢复到 scratch、NVRAM diff、C 回滚） | 可称为“已验证可恢复” |

**本报告的所有现有备份最高为 R1；完整 C ESP 不存在（N/A，不是 R0）。**

> `R1-` = 文件层达到 R1，但缺 `EFI/BOOT` 或无独立 manifest，不能独立作为完整 ESP；不得当作 R2/R3。

---

## 2. 恢复系统需求

| ID | 要求 | 通过标准 | 当前 |
|---|---|---|---|
| **R-01** | 完整 C ESP：`EFI/BOOT/BOOTx64.efi` + `EFI/OC`（config `469ccc87…`） | 单目录可整体复制；`BOOT` hash `d0163dfb…`；`OpenCore.efi` `9ef21f9d…`；`ocvalidate` 无问题；所有 enabled ACPI/kext/driver 路径存在 | **FAIL**（只有 OC） |
| **R-02** | 两个独立介质 + 数据卷副本 | USB-A、USB-B、macOS 数据卷各一份；至少一份离线 | **FAIL**（C 只在 workspace；SD 只有 pre-C） |
| **R-03** | test ESP 物理隔离 | 独立 USB；测试期间不挂载内部 ESP 读写；不改内部 config | **FAIL**（未创建） |
| **R-04** | NVRAM 写隔离 | test config：`WriteFlash=false`、移除 `ResetNvramEntry.efi`、不加载 `ToggleSipEntry.efi`、`AllowSetDefault=false`、`LauncherOption=Disabled`、`RequestBootVarRouting=true` | **FAIL**（未创建） |
| **R-05** | 不改 boot order | 不运行 `bless`/Startup Disk/`efibootmgr` 写；只用固件一次性菜单 | **未演练** |
| **R-06** | 每个恢复工件本机启动验证 | R2；picker + macOS + NVRAM diff=0 + 内部 ESP 未写 | **FAIL** |
| **R-07** | 回滚演练 | D1–D6、D8 全 PASS；见 §9 | **FAIL** |
| **R-08** | 内部 ESP 只读验证 | `mount readOnly` 成功；完整 SHA256 清单；前后一致 | **FAIL**（mount 失败） |
| **R-09** | NVRAM 快照与恢复流程 | `nvram -xp` 快照；已知键恢复；不盲目整包恢复 | **FAIL**（无快照文件） |
| **R-10** | 恢复介质 | macOS Recovery、Linux USB、OpenShell、第二 USB 至少各一条路径 | **部分**（Recovery 存在未启动） |
| **R-11** | 停止条件与 abort 权 | 见 §11；任何人可叫停 | **待签署** |
| **R-12** | 证据日志 | 每步记录命令、时间、hash、结果 | **待建立** |
| **R-13** | `file exists` ≠ recoverable | 所有备份标 R0–R3；只有 R2/R3 可用于干预 | **本文件执行** |
| **R-14** | 禁止项 | 不刷 BIOS/EC，不写 PADCFG，不 `nvram -c` 内部，不启用旧 GEN0 | **待签署** |
| **R-15** | 内部安装门槛 | 先 USB test 通过；内部安装需第二次授权 | **未满足** |

---

## 3. 当前 EFI 与备份盘点

### 3.1 机器 / OS / 分区 [L1]

| 项 | 值 |
|---|---|
| 机型 | Dynabook G83/HR；SMBIOS `MacBookPro16,2`；4 cores / 12 GB |
| macOS | 26.7.3 (25G342) |
| SIP | `Custom Configuration`：Kext Signing disabled、Filesystem Protections disabled、Debugging Restrictions enabled、**NVRAM Protections enabled**、BaseSystem Verification enabled |
| 内部磁盘 | `disk0` 256.1 GB；`disk0s1` EFI 209.7 MB；`disk0s2` APFS |
| 内部 ESP | `disk0s1`，卷名 `EFI`，Volume UUID `<UUID>`，Partition UUID `<UUID>`，**未挂载** |
| SD | `disk2` 31.3 GB，`disk2s1` `Windows_FAT_32`，卷名 `<SD_LABEL>`，Volume UUID `<UUID>`，**已挂载** |
| 当前 boot 变量 | `BootOrder` 不存在；`Boot####` 数量 = 0；`efi-boot-device`/`efi-boot-device-data` 指向 macOS `boot.efi` |

### 3.2 当前可挂载 EFI（SD rescue）[L1]

`<SD_VOLUME>/EFI`：172 files，66 MB。

```
EFI/BOOT/BOOTx64.efi                 24,576 B  d0163dfb…  (OpenCore 1.0.8 bootstrap)
EFI/OC/OpenCore.efi                 626,688 B  9ef21f9d…  (1.0.8)
EFI/OC/config.plist                 53,876 B   92ce1a52…  (pre-C)
EFI/OC/ACPI/                        10 files
EFI/OC/Drivers/                     4 files
EFI/OC/Kexts/                       33 top-level kexts / 40 bundles
EFI/OC/Resources/                   4.1 MB
```

`EFI/BOOT/BOOTx64.efi` 是 OpenCore bootstrap：24,576 B，hash `d0163dfb…`；当前 SD、02:13 baseline、PHONE、SD_<SD_LABEL>、`Tools/OC108` 都有；**stable C OC 没有**；内部 ESP 未验证。

**它不是 C：**

| 项 | C `469ccc87…` | SD `92ce1a52…` | 影响 |
|---|---|---|---|
| ACPI Add | 12 entries（8 enabled，4 disabled） | 9 entries（8 enabled，1 disabled） | SD 缺 `GPEMASK`/`L6FHPME`/`L6FMASK`（本应 disabled） |
| ACPI Patch #16–#19 | enabled | enabled | RP03/04/05/08 `_PRW→XPRW` 相同 |
| ACPI Patch #20 `GGPE 0x6F→0x69` | **enabled** | **缺失** | SD 不能把 RP PME fallback 移到 0x69 |
| ACPI Patch #21 `_L6F→XL6F` | **enabled** | **缺失** | SD 仍有 `_L6F` handler，macOS 仍可能进 0x6F 风暴 |
| `PC711ProbeForce` | disabled | **enabled** | `MaxKernel=24.99.99`；当前 25.x 可能不加载，但仍不是 C |
| WhateverXe | 0.8.6 SHP1562（binary `7616eb…`） | 0.8.6 混合包（Info `36b93b…` 同 C，binary `e6d482…` 不同；config 注释写 0.8.5） | 二进制/行为不同；config 注释不可作为版本证据 |
| `boot-args` | 含 `-wex-shp14b8-rate -s0ixecwake`，无 `-vi2c-force-polling` | 含 `-vi2c-force-polling`，无 `-s0ixecwake` | 图形/睡眠行为不同 |

> `[L2]` SD 可以 boot macOS，但“不会重现 C 的抑制效果”；它是 rescue，不是 rollback target。

### 3.3 内部 ESP 状态 [L1]

| 检查 | 结果 |
|---|---|
| `diskutil info disk0s1` | EFI，FAT32，209.7 MB，未挂载 |
| `diskutil verifyVolume disk0s1` | `fsck_msdos -n`，675 files，132,707 KiB free，**exit 0**，恢复为 unmounted |
| `diskutil mount readOnly disk0s1` | **失败**：`Volume on disk0s1 failed to mount` |
| 逐文件 SHA256 | **未获得**（不能挂载；无 root） |
| 最后完整 ESP 副本 | `Baseline-Working-Display/20261127-0213/EFI`（02:13，pre-C） |
| 最后 C 的 OC-only 副本 | `Backups/stable-hardmask-20261127-1938/OC`（19:38，C） |
| 当前内部 config | **未知**；`[L2]` 推断为 `469ccc87…`（因为 phase3/phase5 说 C 已安装，且 19:38 备份是 C） |

> `MANIFEST.txt`（2026-11-26 23:47）也记录 `disk0s1 = internal SSD EFI (mount FAILED - needs attention)`；说明这不是本 session 独有的一次性现象。[L1]
>
> **这是干预前必须解决的 blocker：** 不能在“当前内部 ESP 未逐文件验证”的状态下写内部 ESP。

### 3.4 OpenCore 版本与关键哈希 [L1]

| 对象 | 值 | 证据 |
|---|---|---|
| `opencore-version` NVRAM | `REL-108-2026-09-27` | `nvram 4D1FDA02-…:opencore-version` |
| `OpenCore.efi` | 626,688 B，`9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4` | stable/SD/Tools 一致 |
| `BOOTx64.efi` | 24,576 B，`d0163dfbe5d2ea46aececd7d7349acfa5b75dfed2993e8489816f3dda71914c8` | stable? 否；SD/baseline/Tools 有 |
| 官方 `Tools/OC108/X64/EFI` | 上述两个 hash 均匹配 | `Tools/OC108` |
| `ocvalidate` | 1.0.8；stable config “No issues found” | `Tools/OC108/Utilities/ocvalidate/ocvalidate` |

### 3.5 Config 三态对比 [L1/L2]

| 配置 | SHA256 | 位置 | 状态 |
|---|---|---|---|
| **C** | `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893` | `Backups/stable-hardmask-20261127-1938/OC/config.plist` | 当前基线 |
| SD rescue | `92ce1a524f12eb9d5dfaadda9612a7f4b4e187b80f40621513c58f9aa8814105` | `<SD_VOLUME>/EFI/OC/config.plist`；也是 stable 的 `config.before-tahoe.plist` | pre-C |
| 02:13 baseline | `a19134412dcf0363467b4a28ad7a07b38086fc39786d278a4b1351411b69ac72` | `Baseline-Working-Display/20261127-0213/EFI/EFI/OC/config.plist` | pre-C |
| 00:16 internal | `81770ca83847f29a35d0299a57001a7550b504349bd94900823df6a290f857f8` | `Backups/20261126-2345/PHONE_EFI/OC/config.plist`；`internal-efi-sha256-…:./OC/config.plist` | 更早，pre-C |

**C 的关键 patch（必须在回滚后逐项确认）：**

| # | Comment | Find → Replace | Count | 作用 |
|---|---|---|---|---|
| #16–#19 | G83 RP03/04/05/08 `_PRW`→`XPRW` | `14 2C 5F 50 52 57 00 …` → `14 2C 58 50 52 57 00 …`（DSDT，`A010D`） | 1 each | Darwin 上移除 RP `_PRW`；SSDT-RPWAKE 在非 Darwin 恢复 |
| #20 | G83 GGPE fallback `0x6F→0x69` | `60 93 47 45 44 32 62 00 A4 0A 6F A1` → `… 69 A1` | 1 | RP PME fallback 改到 0x69 |
| #21 | G83 `_L6F→XL6F` | `14 4F 08 5F 4C 36 46 00` → `14 4F 08 58 4C 36 46 00` | 1 | 移除 OEM 0x6F handler |

### 3.6 ACPI 文件 [L1]

`OC/ACPI` 13 files；config Add 12 entries（8 enabled，4 disabled）；`SSDT-G83-Brightness-v4-backup.aml` 不在 Add。

| 文件 | SHA256 | Add | 作用 |
|---|---|---|---|
| `SSDT-PLUG-DRTNIA.aml` | `514aa061…` | enabled | CPU power management |
| `SSDT-EC-USBX-Laptop.aml` | `dbe6692a…` | enabled | EC/USB power |
| `SSDT-PNLF-TGL.aml` | `880a346a…` | disabled | alternate PNLF |
| `SSDT-I2C0ADR.aml` | `7f9e1d49…` | enabled | I2C0 `_ADR` for VoodooI2C |
| `SSDT-PNLF-XSPNLF.aml` | `841e2649…` | enabled | internal backlight `APP0002` |
| `SSDT-G83-Brightness.aml` | `96bdb0aa…` | enabled | Fn+F6/F7 brightness |
| `SSDT-DEEPIDLE.aml` | `477c92c6…` | enabled | macOS Deep Idle / S0ix |
| `SSDT-G83-RPWAKE.aml` | `7a9927e7…` | enabled | RP `_PRW` only on non-Darwin |
| `SSDT-G83-PWRWAKE.aml` | `31d3e520…` | enabled | PWRB EC GPE 0x6E on Darwin |
| `SSDT-G83-GPEMASK.aml` | `9e972c24…` | disabled | legacy 0x6F mask |
| `SSDT-G83-L6FHPME.aml` | `92bb3abb…` | disabled | `_L6F` chain to `_L69` HPME |
| `SSDT-G83-L6FMASK.aml` | `77f36bd7…` | disabled | runtime mask (`XL6F` + clear 0x187D bit7) |
| `SSDT-G83-Brightness-v4-backup.aml` | `2d336eea…` | — | backup artifact |

> **Guard:** `GPEMASK`/`L6FHPME`/`L6FMASK` 必须保持 disabled。回滚验证时要检查这 4 个 disabled 项，不能只看“文件存在”。

### 3.7 Kexts / Drivers / Resources [L1]

| 组 | 内容 |
|---|---|
| 核心 | `Lilu`、`VirtualSMC`、`SMCBatteryManager`、`SMCProcessor`、`SMCSuperIO`、`SMCLightSensor` |
| 图形/音频 | `WhateverXe` 0.8.6 SHP1562、`AppleALC`、`SimpleHDA`、`TGLDmic`、`BrightnessKeys` |
| 输入 | `VoodooPS2Controller`（Keyboard/Mouse/Trackpad）、`VoodooInput`、`VoodooI2C`(+`HID`/`Services`)、`VoodooRMI`、`VoodooSMBus`、`VoodooGPIO` |
| 网络 | `AirportItlwm-Tahoe`/`Sequoia`、`IntelBluetoothFirmware`、`IntelBTPatcher`、`BlueToolFixup`、`IntelMausi` |
| 存储/SD | `RealtekCardReader`、`RealtekCardReaderFriend`、`PC711ProbeForce`（disabled） |
| USB | `USBToolBox`、`UTBMap` |
| 睡眠 | `S0ixStandby` |
| 安全 | `AMFIAnchor`、`AMFIAnchorInjector` |

计数：33 top-level kexts，40 bundles，58 MB；Kernel Add 39 entries（35 enabled，4 disabled）。关键 hash：

- `WhateverXe.kext/Contents/MacOS/WhateverXe`：C `7616eb6699f4cf073c19de7e18c29473f77aa2d4a8dacba3e9576fc03fd4763a`；当前 SD `e6d482a577ca8f37fc8ad78557303d893cd35bd35248e83fb90ae7b26b4c5d26`；PHONE/SD_<SD_LABEL> `ed014413…`；02:13 baseline `09b34d88…`
- `S0ixStandby.kext/Contents/MacOS/S0ixStandby`：`8ed68a478499ea8be2035e30b36b7ddbc5b9ca7aa333392a893cf1565fb633e5`
- `VoodooGPIO.kext/Contents/MacOS/VoodooGPIO`：`55e9ef2935406d807ec29584b9672577f2b0073c2902fd3730945276613c3458`
- `Lilu.kext/Contents/MacOS/Lilu`：`ff98508b40a1eb5fb477029db8886412520f8e39965279ea331c99e3d2e3b274`
- `VirtualSMC.kext/Contents/MacOS/VirtualSMC`：`b55cd581b0127fe1a0ac050a69129ba5012b4547f6a9d1abfa3ad41849a2a246`
- `AirportItlwm-Tahoe.kext/Contents/MacOS/AirportItlwm`：`34e757cd087673e341f070a7af801db947d8607269b2862f5933bbf81836b06c`
- `RealtekCardReader.kext/Contents/MacOS/RealtekCardReader`：`f3ea642bfc5483b94b6a2ee97fc14a922969a127e9a180fc8f06af19e21eed0c`
- `PC711Probe`：`91c99f665b8fdeba4ee55ab098d0e5936bddb806aa5e07e43c57ff09eff07aae`（disabled）

Drivers（4，全部 enabled）：

| Driver | SHA256 |
|---|---|
| `HfsPlus.efi` | `a55b5fff36578864ba6792c4c6369c71f6f35b61dd5a853ddf8583cd36c31d8f` |
| `OpenCanopy.efi` | `a92af4a7f6bbafb30abe0605a02d8746cafd7aa3006cf5fbc0b0ee9e795da879` |
| `OpenRuntime.efi` | `c67be56660047237360df5eb7f080a2b13129d68e829bee9ad0230e45d516be8` |
| `ResetNvramEntry.efi` | `3c34cd3a6cdfbbaf9c548c59058e9537dbd527f8e9b82261153386e49329879d` |

Resources：57 files，3.5 MB（`Font/`、`Image/Acidanthera/GoldenGate/`、`Label/`）。完整 hash 见 `Backups/stable-hardmask-20261127-1938/SHA256SUMS`。

### 3.8 启动项与 NVRAM 依赖 [L1]

| 项 | 当前值 | 恢复含义 |
|---|---|---|
| `BootOrder` / `Boot####` | **不存在 / 0 个** | 没有 OpenCore 专用 boot entry；固件默认路径决定启动介质 |
| `efi-boot-device` | `<array>…UUID <UUID>… Path \40484E33…\System\Library\CoreServices\boot.efi</array>` | macOS booter；可由 `bless`/Startup Disk 重建 |
| `efi-boot-device-data` | 存在，指向同一 macOS booter | 同上 |
| `boot-path` / `boot-efi-device` | 不存在 | 无 OpenCore 路径记录 |
| `auto-boot` | `true` | OpenCore 行为；非关键 |
| `opencore-version` | `REL-108-2026-09-27` | 诊断；丢失不影响启动 |
| `boot-args` | `-allow3d -disablegfxfirmware -igfxdvmt alcid=11 -wex-cdclk-sanitize -wex-blfix -wex-hdmi-clock600 -wex-hdmi-scdc-write -tgldmic -v keepsyms=1 debug=0x100 -wex-shp14b8-rate -s0ixecwake` | **关键**：图形/睡眠/调试；丢失可能改变行为（L3） |
| `csr-active-config` | `03080000`（0x803） | **关键**：SIP custom；unsigned kexts；丢失可能影响 WhateverXe/AMFIAnchor |
| `previous-system-uuid` | `40484E33-…` | macOS 更新状态；非关键 |
| `run-efi-updater` | `No` | 阻止固件更新；建议保留 |
| `ForceDisplayRotationInEFI` | `0` | 用户状态 |
| `SystemAudioVolume` / `backlight-level` | `54` / `7bff` | 用户状态 |
| `bluetoothExternalDongleFailed` / `bluetoothInternalControllerInfo` | `00` / 14×`00` | 蓝牙状态 |
| `prev-lang:kbd` | `zh-Hans:15` | 用户状态 |

Config 的 NVRAM 写入行为（C）：

- `NVRAM:WriteFlash=true`
- `NVRAM:LegacyOverwrite=false`；`LegacyEnable` absent
- `NVRAM:Add`：`boot-args`、`csr-active-config`、`ForceDisplayRotationInEFI`、`SystemAudioVolume`、`bluetoothExternalDongleFailed`、`bluetoothInternalControllerInfo`、`prev-lang:kbd`、`run-efi-updater`
- `NVRAM:Delete`：`boot-args`、`ForceDisplayRotationInEFI`、`csr-active-config`、`bluetoothExternalDongleFailed`、`bluetoothInternalControllerInfo`

> **关键：** 任何 test ESP 如果 `WriteFlash=true` 且 NVRAM 段不同，就会在启动时覆盖 `boot-args`/`csr-active-config`。test ESP 必须 `WriteFlash=false`，或逐字节克隆 NVRAM 段。

启动/安全相关 config：

| 键 | C 值 | test ESP 应为 |
|---|---|---|
| `Misc.Boot.Timeout` | `5` | `0`（等待用户）或 `30` |
| `Misc.Boot.ShowPicker` | `true` | `true` |
| `Misc.Boot.PickerMode` | `External` | `External` |
| `Misc.Boot.PickerAttributes` | `17` | `17` |
| `Misc.Boot.HideAuxiliary` | `false` | `false` |
| `Misc.Boot.LauncherOption` | `Disabled` | `Disabled` |
| `Misc.Boot.BlessOverride` | absent | `[]` |
| `Misc.Security.AllowSetDefault` | **`true`** | **`false`** |
| `Misc.Security.AllowNvramReset` | 1.0.8 的 Sample/Schema 不含此键；由 `ResetNvramEntry.efi` 控制 | **移除该 driver** |
| `Misc.Security.AllowToggleSip` | 1.0.8 的 Sample/Schema 不含此键；由 `ToggleSipEntry.efi` 控制 | **不加载该 driver** |
| `Misc.Security.ScanPolicy` | `0` | `0` |
| `Misc.Security.SecureBootModel` | `Disabled` | `Disabled` |
| `Misc.Security.Vault` | `Optional` | `Optional` |
| `Misc.Security.DmgLoading` | `Signed` | `Signed` |
| `UEFI.Quirks.RequestBootVarRouting` | `true` | `true` |
| `UEFI.Quirks.ResizeGpuBars` | `-1` | `-1` |
| `UEFI.Drivers` | HfsPlus, OpenRuntime, OpenCanopy, ResetNvramEntry | 前 3 个；移除 ResetNvramEntry |
| `Misc.Tools` / `Misc.Entries` | `[]` / `[]` | 增加 `OpenShell.efi`；不增加 reset |
| `Misc.Debug.Target` | `0` | `67`（仅 test USB 写日志） |

### 3.9 备份实际内容与 R 级 [L1]

| 工件 | 路径 | 内容 | Config | 哈希 | R 级 |
|---|---|---|---|---|---|
| **stable C OC** | `Backups/stable-hardmask-20261127-1938/` | **仅 `OC/`**；无 `EFI/BOOT`；176 files，62 MB | `469ccc87…` | 175/176 OK；`./SHA256SUMS: FAILED`（自条目）；`ocvalidate` PASS | **R1-**（不完整） |
| **02:13 完整 ESP** | `Baseline-Working-Display/20261127-0213/EFI/` | `EFI/BOOT`+`EFI/OC`+`.Spotlight`/`.Trashes`/`.fseventsd`；64 MB；总备份 95 MB | `a1913441…`（pre-C） | 837/837 OK | **R1**（完整但非 C；未启动测试） |
| **PHONE_EFI** | `<SD_VOLUME>/Backups/20261126-2345/PHONE_EFI/` | `BOOT`+`OC` | `81770ca8…`（更早） | MANIFEST 347 OK + 1 self FAILED（348 files；其余 11 行为头部/说明） | **R1**（pre-C） |
| **SD_<SD_LABEL>_EFI** | `.../20261126-2345/SD_<SD_LABEL>_EFI/` | `BOOT`+`OC` | `92ce1a52…`（pre-C） | MANIFEST 347 OK + 1 self FAILED（同上） | **R1**（pre-C） |
| **当前 SD EFI** | `<SD_VOLUME>/EFI/` | `BOOT`+`OC`；172 files，66 MB | `92ce1a52…`（pre-C） | 文件可读；无独立完整 manifest；WhateverXe binary 与 `SD_<SD_LABEL>_EFI` 不同 | **R1-**（pre-C；混合 WhateverXe） |
| **内部 ESP** | `disk0s1` | 675 files（fsck）；未挂载 | 未知（`[L2]` 推断 C） | **无逐文件清单** | **R0** |
| **完整 C ESP** | — | **不存在** | — | — | **N/A** |

> `Baseline-Working-Display/20261127-0213` 另有一份 SD 副本：`<SD_VOLUME>/Backups/Baseline-Working-Display-20261127-0213`。它仍是 pre-C；只能作为“完整 ESP 的第二份”，不能作为 C 的第二介质。

**stable 备份的两个细节：**

1. `SHA256SUMS` 自条目不可避免会 mismatch（文件包含自身）；175/176 OK 是正常现象，不是损坏。但必须在恢复流程中明确“忽略 `./SHA256SUMS` 这一行”，否则会误判。
2. 四个 config（C、02:13、SD、PHONE）的 **enabled** ACPI/Kext/Driver 引用均存在；唯一缺失是 `OC/Kexts/VoodooI2C.kext/Contents/PlugIns/VoodooInput.kext`，它在 Kernel Add 中存在但 **disabled**（四个工件均如此）。因 disabled，不影响启动；但若有人启用该条目，会缺文件。回滚验证时应确认它仍 disabled。

### 3.10 “当前 EFI”结论

- **唯一挂载的 EFI 是 SD rescue**，config `92ce1a52…`，**不是 C**。
- **唯一已哈希验证的 C config 是 `469ccc87…`**，位于 stable 的 `OC/config.plist`；同目录还有 `config.before-tahoe.plist`（`92ce1a52…`，pre-C），**恢复时只能选 `config.plist`**。
- **内部 ESP 当前内容未知**；`[L2]` 推断为 C（phase3/phase5 明确 C 已安装；19:38 备份是 C；SD 是 pre-C；若当前跑 C，只能来自内部 ESP）。`[L4]` 无法确认当前 boot ESP。
- 因此：**“C 已安装”是 L2；“C 可恢复”是 R0。** 两者不能混为一谈。

---

## 4. 差距（G）

| ID | 差距 | 证据 | 严重度 | 修复 |
|---|---|---|---|---|
| **G-01** | stable 备份只有 `OC/`，无 `EFI/BOOT` | `find Backups/stable-hardmask-20261127-1938 -maxdepth 2` 只有 `OC`；无 `BOOTx64.efi` | **Critical** | 创建完整 C ESP（OC+BOOT） |
| **G-02** | 没有“完整 C ESP”单一工件 | C OC 无 BOOT；完整 ESP 是 pre-C `a1913441…` | **Critical** | 同上；用 `d0163dfb…` BOOT |
| **G-03** | 当前 SD rescue 不是 C | `92ce1a52…`；缺 #20/#21；WhateverXe binary `e6d482…` ≠ C；`PC711ProbeForce` enabled | **Critical** | 标为 rescue-only；不用于回滚 |
| **G-04** | 没有 USB test ESP | `diskutil list` 只有 `disk0`/`disk2`；无 `OCTEST` | **Critical** | 建 GPT ESP + 独立 USB |
| **G-05** | 没有回滚演练/启动测试 | 无 `opencore-*.log`；`Misc.Debug.Target=0`；无 boot 记录 | **Critical** | D1–D6、D8 演练 |
| **G-06** | 内部 ESP 不可只读挂载 | `diskutil mount readOnly disk0s1` 失败；fsck 675 files | **Critical** | 重启/Linux/OpenShell 验证；或修复挂载 |
| **G-07** | 没有 NVRAM 快照文件 | 备份集无 `nvram -xp` 输出；当前仅命令读取 | **High** | 预干预时保存 `nvram-before.plist` |
| **G-08** | C 没有第二介质/离线副本 | stable C OC 只在 workspace；SD 只有 pre-C 完整 ESP | **High** | 两个 USB + 数据卷 + 离线 |
| **G-09** | C 的 `AllowSetDefault=true` | config L1 | **High** | test ESP 设 false；禁止 Ctrl+Enter |
| **G-10** | C 的 `WriteFlash=true` | config L1 | **High** | test ESP 设 false；或逐字节克隆 NVRAM |
| **G-11** | 无 OpenShell / `Misc.Tools` | `Misc.Tools=[]`，`Misc.Entries=[]` | **High** | test ESP 加 `OpenShell.efi` |
| **G-12** | 无 OpenCore 日志 | `Misc.Debug.Target=0` | **Medium** | test ESP `Target=67` |
| **G-13** | C 的 `UEFI:Drivers` 加载 `ResetNvramEntry.efi`；`HideAuxiliary=false`，picker 可能显示 `Reset NVRAM` | config L1；driver 存在；是否显示未实测 `[L2]` | **High** | test ESP 移除 driver；禁止选 Reset NVRAM；单独授权 |
| **G-14** | `config.before-tahoe.plist` 与 C 同目录 | stable `OC/` 同时有 `469ccc87` 与 `92ce1a52` | **Medium** | 恢复只认 `config.plist` hash |
| **G-15** | 3 个 legacy SSDT 仍在 `OC/ACPI` | `GPEMASK`/`L6FHPME`/`L6FMASK`，disabled | **Medium** | 回滚验证 disabled 集 |
| **G-16** | 旧 `SSDT-G83-GEN0.dsl` 仍在 `Sources/ACPI` | 13-AUDIT §8.4；targets `PSW2` 且定义 `_L6F` | **Medium** | 禁止复制进 OC |
| **G-17** | 当前 boot ESP 未知 | 无 `Boot####`/无 log；`[L2]` 推断内部 | **Medium** | 预干预时用固件菜单/日志确认 |
| **G-18** | 固件 boot menu 键未验证 | 无本机记录 | **Medium** | 干预前实测（只读） |
| **G-19** | `bless`/Startup Disk 重建未验证 | 未运行；`[L4]` | **Medium** | 在 scratch 上演练，不在内部 |
| **G-20** | `NVRAM Protections: enabled` | `csrutil status` | **Medium** | 恢复用 OpenCore/Recovery，不依赖 `nvram` 写 |
| **G-21** | 02:13 完整 ESP 含 `.Spotlight`/`.Trashes` | 目录列表 | **Low** | 恢复时只复制 `EFI/`，不复制垃圾 |
| **G-22** | 内部 ESP 仅 129.6 MiB free | `fsck` 132,707 KiB free | **Low** | 备份到外部；不往 ESP 塞大文件 |

---

## 5. 隔离 USB test ESP 设计（现在不创建）

### 5.1 物理与分区

- **介质：** 独立 USB 闪存盘（16–32 GB），不要用当前 31.3 GB SD；SD 保留为 rescue/data，不作为 test ESP。
- **分区：** GPT；ESP 512 MB，FAT32，卷标 `OCTEST`；剩余 exFAT `OCDATA` 用于日志/备份。记录 `Disk / Partition UUID` 和物理外观（标签/胶带），写入恢复记录。
- **为什么 GPT ESP：** 当前 SD 是 MBR `Windows_FAT_32`，不是标准 ESP；test ESP 用 GPT EFI System Partition，行为更接近内部 ESP，减少“能启动但不是 ESP”的假阳性。
- **不触碰内部：** 创建/写入前 `diskutil list` 确认目标为 `Removable Media: Removable` 的 USB，绝不是 `disk0`。命令模板（未来执行，且需单独授权）：

```sh
diskutil list
diskutil info /dev/diskN          # 确认 Removable / 容量 / 不是 disk0
sudo gpt destroy /dev/diskN
sudo gpt create /dev/diskN
sudo gpt add -t efi -s 1048576 /dev/diskN   # 512 MiB / 512B sectors
sudo newfs_msdos -F 32 -v OCTEST /dev/diskNs1
diskutil mount /dev/diskNs1
```

> `gpt add` 的 `-s` 单位是 512-byte sectors；512 MiB = 1,048,576 sectors。执行前用 `diskutil info` 核对，不要照抄设备号。

### 5.2 内容克隆规则

1. 从 **stable C** 复制 `EFI/OC`（config `469ccc87…`）到 `OCTEST/EFI/OC`。
2. 从 **任意已知 1.0.8 源**复制 `EFI/BOOT/BOOTx64.efi`（hash `d0163dfb…`）；stable 没有 BOOT，必须显式补。
3. `OpenCore.efi` 必须 `9ef21f9d…`；不要混用 1.0.7/1.0.9。
4. Kexts/ACPI/Resources 与 C 完全一致；Drivers 先克隆，再按 §5.3 移除 `ResetNvramEntry.efi`。**先克隆，再只改 test 需要的键。**
5. `OCDATA` 保存：`config.good.plist`（C 副本）、`SHA256SUMS`、`nvram-before.plist`、测试日志；不要把 `config.good.plist` 放在 `OC/` 里，避免被 OpenCore 误读。`OpenShell.efi` 可取自 `Tools/OC108/X64/EFI/OC/Tools/OpenShell.efi`。
6. 实验 SSDT 只放 `OC/ACPI/`，名字带 `EXP-` 前缀；config 中对应 Add 项 `Enabled=false` 为默认，测试时才 true；`OCDATA` 保留一份未启用版本。

### 5.3 Config 加固（test ESP 与 C 的差异）

| 键 | C | test ESP | 原因 |
|---|---|---|---|
| `Misc.Boot.Timeout` | 5 | **0** | 等待用户，避免自动进默认 |
| `Misc.Boot.ShowPicker` | true | true | 必须看到 picker |
| `Misc.Boot.HideAuxiliary` | false | false | 显示 Recovery/Tools |
| `Misc.Boot.LauncherOption` | Disabled | **Disabled** | 不创建 `Boot####` |
| `Misc.Boot.BlessOverride` | absent | `[]` | 不覆盖 bless |
| `Misc.Security.AllowSetDefault` | true | **false** | 禁止 Ctrl+Enter 写默认 |
| `NVRAM.WriteFlash` | true | **false** | 不持久写 NVRAM |
| `NVRAM.LegacyOverwrite` | false | false | 不写 legacy |
| `UEFI.Quirks.RequestBootVarRouting` | true | true | 保护 boot var |
| `UEFI.Drivers` | 4（含 ResetNvramEntry） | **3**（HfsPlus/OpenRuntime/OpenCanopy） | 去掉 reset driver |
| `Misc.Tools` | `[]` | `OpenShell.efi`，`FullNvramAccess=false` | 恢复 shell，不写 NVRAM |
| `Misc.Debug.Target` | 0 | **67** | 文件日志写到 test USB |
| `Misc.Debug.DisplayLevel` | 0 | 0 | 不刷屏 |
| `PlatformInfo` | MacBookPro16,2 | **逐字节克隆** | 避免 SMBIOS 变化 |
| `Kernel.Add` / `ACPI.Add` | C | **逐字节克隆**；实验项例外 | 只改实验变量 |
| `NVRAM.Add/Delete` | C | **逐字节克隆**（但 WriteFlash=false） | 内存注入，不落盘 |
| `boot-args` | C | C；如需 `-v` 仅 test 加 | 不改变基线行为 |

> OpenCore 1.0.8 的 Sample/Schema **不含** `AllowNvramReset`/`AllowToggleSip` 这两个 config 键；`Reset NVRAM` / `Toggle SIP` 由 `ResetNvramEntry.efi` / `ToggleSipEntry.efi` **driver** 提供。C 只加载 `ResetNvramEntry.efi`；test ESP 不加载这两个 driver。
>
> `[L3]` `WriteFlash=false` 是否能让所有 `NVRAM:Add/Delete` 都只停留在内存，需要 D2 的 `nvram -xp` diff 验证；在验证前不要把“零 NVRAM 写”当作事实。

### 5.4 启动流程（不运行 bless）

1. 完全关机（不是重启），插入 `OCTEST`。
2. 开机时按固件 boot menu 键（本机键未验证；常见 F12/F2，**不要假设**），选择 `UEFI: OCTEST` 或 `Boot from file → \EFI\BOOT\BOOTx64.efi`。
3. 如果固件把 USB 加入永久 boot order：记录并立即在固件 setup 中恢复原顺序；不要用 `bless`/Startup Disk 修改。
4. OpenCore picker（`Timeout=0`）出现后，选择内部 macOS 或 `Recovery`；不要按 Ctrl+Enter / Set Default。
5. 测试结束：关机，拔 USB，开机，确认内部 C 正常。**不要从 test ESP 重启进内部 ESP 的默认项**；先拔介质，避免下一次启动仍走 USB。
6. 如果 picker 没出现：不要反复热重启；关机，拔 USB，先恢复内部启动，再排查 test config。

### 5.5 NVRAM / boot-order 防护

**启动前：**

```sh
nvram -xp > /Volumes/OCDATA/nvram-before.plist
nvram -p | grep '^Boot' || echo "no Boot#### / BootOrder"
```

**启动后：**

```sh
nvram -xp > /Volumes/OCDATA/nvram-after.plist
diff -u /Volumes/OCDATA/nvram-before.plist /Volumes/OCDATA/nvram-after.plist
```

- 期望 **零 diff**。任何 diff（尤其 `boot-args`、`csr-active-config`、`efi-boot-device`、`Boot####`）→ **FAIL**，停止测试，先恢复。
- 不在 test ESP 上运行 `bless`、`systemsetup -setstartupdisk`、Startup Disk、`nvram -c`、`nvram -d`。
- 不把 `ResetNvramEntry.efi` / `ToggleSipEntry.efi` 放进 test Drivers。C 已加载 `ResetNvramEntry.efi`；`HideAuxiliary=false` 时 picker 可能显示 `Reset NVRAM`，测试时**不要选**。
- 不把 `LauncherOption` 改为 `Full`/`Short`；保持 `Disabled`。
- `RequestBootVarRouting=true` 必须保留；它降低 macOS 改 boot var 的风险。
- 如果固件自身写 boot order（某些机型会），记录为“固件行为”，不要用 `bless` 去“修”；用固件 setup 恢复。

### 5.6 日志与诊断

- test ESP 的 `Misc.Debug.Target=67`，日志写到 `OCTEST/EFI/OC/opencore-YYYY-MM-DD-*.log`；关机前复制到 `OCDATA`。
- `Misc.Debug.AppleDebug=false`、`SysReport=false`、`DisplayLevel=0`；避免额外写盘/刷屏。
- 记录每次启动的：日期时间、介质、picker 选择、NVRAM diff、内部 ESP 是否被写、macOS 行为。
- 不在内部 ESP 开启 debug logging；避免无谓写内部 FAT。

### 5.7 禁止事项（test ESP 也不例外）

- 不运行 `diskutil eraseDisk`/`gpt` 指向 `disk0`。
- 不挂载内部 ESP 读写；只允许 `diskutil mount readOnly` 做校验（且当前失败，需先解决）。
- 不启用 `SSDT-G83-GPEMASK`/`L6FHPME`/`L6FMASK`，除非实验明确需要且已单独授权。
- 不复制 `Sources/ACPI/SSDT-G83-GEN0.dsl`；它 target `PSW2` 且定义 `_L6F`，是回归风险。
- 不刷 BIOS/EC，不写 PADCFG/GEN，不做 B1，除非另有授权。
- 不改 `PlatformInfo`/`SystemSerialNumber`/`MLB`；测试 ESP 必须与 C 相同 SMBIOS。

---

## 6. 恢复路径

### 6.1 决策树

```
启动失败 / 异常
├─ OpenCore picker 可见？
│  ├─ 是 → 选内部 macOS；失败 → Safe Mode (-x) / Verbose (-v)；仍失败 → Recovery
│  └─ 否 → 关机，拔 USB，先启内部；仍无 → 固件 boot menu → 内部 ESP / USB
│           → 仍无 → Linux USB / OpenShell → 恢复 ESP
├─ macOS 起但 panic/黑屏？
│  ├─ test ESP 的 known-good config 能起 → 实验 config 问题；回退 test config
│  ├─ 内部 C 能起 → test ESP 问题；丢弃 test config
│  └─ 两者都不行 → Recovery/Linux → 恢复 C → 再查硬件
└─ NVRAM 丢？
   ├─ 内部 C 能起 → config 重新 Add boot-args/csr；检查 nvram
   ├─ boot entry 丢 → OpenCore 扫描 / AllowSetDefault / bless（仅恢复时）
   └─ NVRAM 损坏 → ResetNvramEntry / nvram -c（Recovery）→ 再启 C
```

### 6.2 路径 A：OpenCore picker 可用

1. 拔掉 test USB，重启；让内部 ESP 的 C config 接管。
2. 如果 picker 仍显示 test ESP 条目（USB 未拔），选择内部 macOS 的条目；不要选 “Reset NVRAM”。
3. 进入 macOS 后立即验证 config hash `469ccc87…`、`boot-args`、`csr-active-config`、`pmset` 无 0x6F storm。
4. 如果 picker 只显示 test ESP 且内部 macOS 条目缺失：关机拔 USB，再启动；不要用 test ESP 的 “Set Default”。

**通过：** 内部 C 启动；NVRAM 与测试前一致；无 storm。

### 6.3 路径 B：启动失败，picker 不出现

1. 长按电源 10 s 关机；拔 USB；再开机。
2. 仍无 OpenCore：进固件 boot menu，选内部 ESP 的 `\EFI\BOOT\BOOTx64.efi`；或选 USB rescue。
3. 仍无：用 Linux USB 挂载内部 ESP，检查 `EFI/BOOT/BOOTx64.efi` 与 `EFI/OC/OpenCore.efi` 是否存在；缺则从 C 备份恢复。
4. 不在固件 setup 里改 boot order 作为“修复”；先记录当前顺序。

**通过：** 至少一个已知介质能到 picker；内部 ESP 文件未变。

### 6.4 路径 C：macOS 不可达（panic/黑屏/卡进度）

1. 先试 `-v`/`-x`（仅在 test ESP 或 C config 的临时启动项；不改内部 config）。
2. 用 picker 的 `Recovery`（`HideAuxiliary=false`、`ScanPolicy=0` 应显示；`[L3]` 未实测）。SD 上还有 `<SD_VOLUME>/com.apple.recovery.boot`，可作为备用 Recovery；能否启动未实测（`[L4]`）。
3. Recovery Terminal：
   ```sh
   diskutil list
   diskutil mount disk0s1
   # 只替换 EFI/OC 与 EFI/BOOT；先比对 hash
   ```
4. 如果 Recovery 也起不来：Linux USB 挂载 FAT32 ESP，复制 C 的 `EFI/OC` + `EFI/BOOT`；不要先重装 macOS。
5. 如果实验是 ACPI SSDT：先从 test ESP 移除该 SSDT/config 项；GEN 是 volatile，重启应恢复 OEM 值。

**通过：** macOS 起；C config/hash 恢复；无 panic；无 storm。

### 6.5 路径 D：USB 介质不可用

1. 内部 C 完好 → 直接启动，不需要 USB。
2. 内部 C 损坏但 macOS 数据卷可读 → Recovery 挂载内部 ESP，从数据卷的 C 副本恢复。
3. 内部 ESP + 数据卷都不可用 → 只能靠第二 USB / Linux USB / 另一台机器写 USB；**这就是 R-02 要求两个独立介质的原因。**
4. SD `<SD_LABEL>` 是 rescue，不是 C：可用来把 macOS 启起来，但不要把它当回滚目标；进入系统后立即恢复 C。

**通过：** 至少一个 C 副本可读；恢复后 hash 匹配。

### 6.6 路径 E：config 损坏

1. 现象：OpenCore 报 config/vault 错误、picker 不出现、或自动重启。
2. 用第二介质启动；把损坏的 `config.plist` 重命名为 `config.plist.bad-<time>`（只在 test/恢复介质上）。
3. 从 `OCDATA/config.good.plist`（C `469ccc87…`）复制回 `OC/config.plist`；`ocvalidate`；`shasum`。
4. 如果只有 config 损坏，不需要替换 kexts/ACPI；如果 config 与 ACPI 同时被改，恢复整个 `OC/`。
5. **不要**用 `config.before-tahoe.plist` 顶替；它是 `92ce1a52…`，pre-C。

**通过：** `ocvalidate` 无问题；hash `469ccc87…`；启动正常。

### 6.7 路径 F：NVRAM 丢失

**症状：** `boot-args` 空/缺 `-s0ixecwake`、`csr-active-config` 变默认、`efi-boot-device` 缺失、`opencore-version` 缺失、`BootOrder` 缺失。

1. 先启动内部 C（如果还能启动）。C 的 `NVRAM:Add` + `WriteFlash=true` 会重新写入 `boot-args`/`csr-active-config`。
2. 检查：
   ```sh
   nvram -p | grep -E 'boot-args|csr-active-config|efi-boot-device|opencore-version'
   csrutil status
   ```
3. 如果 boot entry 丢失：OpenCore picker 仍可扫描 macOS（`ScanPolicy=0`）；可用 `AllowSetDefault`（C 是 true）或 Recovery 的 `bless` 重建；不要在正常系统里用 `nvram` 硬写（`NVRAM Protections: enabled` 可能拒绝）。
4. 如果 NVRAM 损坏/无法启动：用 `ResetNvramEntry` 或 Recovery `nvram -c` 清空；再启动 C，让 config 重建必要变量。
5. **不要整包恢复旧 NVRAM dump**：可能带回旧 boot order、旧 SIP、旧蓝牙状态。只恢复已知必要键，且优先让 C config 重建。

**通过：** `boot-args` 含 `-s0ixecwake`；`csr-active-config=03080000`；能启动；无 storm。

### 6.8 路径 G：部分 ACPI 实验（半安装/半生效）

**现象：** 只启用了 `L6FMASK` 但 `_L6F` rename 没生效；或 B1 wrapper 已装但 `GEN0` 失败；表现为 `AE_ALREADY_EXISTS`、boot loop、picker 不出现、设备丢失、storm 仍在。

1. 不要在失败状态里继续“补另一个 SSDT”；先把实验全部撤掉。
2. 如果实验只在 test ESP：拔 USB，启内部 C；或把 test `OC/ACPI` 里的 `EXP-*` 移除、config Add 设 false，重启 test ESP。
3. 如果实验已写入内部 ESP：用 test ESP/Linux 挂载内部 ESP，恢复 C 的 `OC/ACPI` 与 `config.plist`；不要只删一个文件而留下 config 引用。
4. 如果做过 GEN 写：重启/冷启动；在 Linux 读回 `GEN 0xFD6A016C`，确认 bit4 回到 1、bit16 不变；如果 lock/no-op，停止，不要再写。
5. 如果 storm 仍在：确认 `_L6F` 是否真的不存在（config #21）与 `GGPE` 是否 0x69；不要用 `pmset` 的 “Last wake source” 单独判定。

**通过：** C config/hash 恢复；`_L6F` 不存在；`GGPE` 0x69；storm 消失；设备恢复。

### 6.9 路径 H：内部 ESP 损坏/丢失

1. 用 test ESP / Linux USB 启动。
2. 挂载内部 ESP（FAT32）；先备份当前损坏内容到 `OCDATA/broken-<time>/`（只读复制，便于取证）。
3. 恢复 `EFI/BOOT` + `EFI/OC` 从 C 完整备份；不要恢复 `.Spotlight`/`.Trashes`。
4. `shasum` 校验；`ocvalidate`；重启。
5. 如果内部 ESP 分区本身损坏：不要在现场 `newfs`；先用另一台机器/备份重建 USB，再考虑恢复分区；这属于更高风险操作，需单独授权。

**通过：** 内部 ESP 文件 hash 与 C 清单一致；能启动；NVRAM 正常。

### 6.10 每条路径的通过标准

| 路径 | 通过 | 失败即停止 |
|---|---|---|
| A picker | 内部 C 启动；NVRAM diff=0 | 只能进 test ESP；NVRAM 变 |
| B 无 picker | 固件菜单能选内部/ rescue | 任何介质都不到 picker |
| C macOS 不可达 | Recovery/Linux 能挂 ESP 并恢复 | Recovery 也不可用且无第二介质 |
| D USB 不可用 | 内部 C 或数据卷副本可用 | 只有 SD pre-C 且内部损坏 |
| E config 损坏 | `ocvalidate` + hash 恢复 | 只能找到 pre-C config |
| F NVRAM 丢失 | `boot-args`/csr 恢复；能启动 | 需要整包恢复/无法启动 |
| G 部分 ACPI | 撤掉实验后 C 行为恢复 | GEN 写坏/设备不恢复 |
| H 内部 ESP 损坏 | C 完整恢复；启动 | 分区级损坏/无备份 |

---

## 7. 回滚验证

### 7.1 文件/配置验证（R1）

在恢复后的 ESP 上执行（只读）：

```sh
shasum -a 256 <EFI_VOLUME>/EFI/OC/config.plist
# 期望 469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893

shasum -a 256 <EFI_VOLUME>/EFI/OC/OpenCore.efi
# 期望 9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4

shasum -a 256 <EFI_VOLUME>/EFI/BOOT/BOOTx64.efi
# 期望 d0163dfbe5d2ea46aececd7d7349acfa5b75dfed2993e8489816f3dda71914c8

<HOME>/Tools/OC108/Utilities/ocvalidate/ocvalidate <EFI_VOLUME>/EFI/OC/config.plist
# 期望 No issues found
```

Config 断言（`plutil`/Python 读取）：

| 断言 | 期望 |
|---|---|
| `ACPI:Add` 总数 | 12 |
| enabled ACPI | 8：PLUG、EC-USBX、I2C0ADR、PNLF-XSPNLF、Brightness、DEEPIDLE、RPWAKE、PWRWAKE |
| disabled ACPI | 4：PNLF-TGL、GPEMASK、L6FHPME、L6FMASK |
| `ACPI:Patch` #16–#19 | 4 个 RP `_PRW→XPRW`，`Enabled=true`，`Count=1` |
| `ACPI:Patch` #20 | `GGPE` find/replace `…6F A1`→`…69 A1`，`Enabled=true` |
| `ACPI:Patch` #21 | `_L6F` find/replace `14 4F 08 5F 4C 36 46 00`→`14 4F 08 58 4C 36 46 00`，`Enabled=true` |
| `Kernel:Add` | 39 entries；`PC711ProbeForce`、`VoodooRMI/VoodooInput`、`VoodooRMI/RMII2C`、`VoodooI2C/VoodooInput` 为 disabled |
| `UEFI:Drivers` | 4（HfsPlus、OpenRuntime、OpenCanopy、ResetNvramEntry） |
| `NVRAM.WriteFlash` | `true`（C） |
| `Misc.Boot.LauncherOption` | `Disabled` |
| `Misc.Security.AllowSetDefault` | `true`（C；test 必须 false） |
| `PlatformInfo.Generic.SystemProductName` | `MacBookPro16,2` |

文件集：

- `EFI/BOOT/BOOTx64.efi` 存在且 hash 正确。
- `EFI/OC/OpenCore.efi`、`config.plist`、`ACPI` 13 files、`Drivers` 4、`Kexts` 33 top-level/40 bundles、`Resources` 57 files。
- 所有 enabled ACPI/Kernel/Driver 引用存在；唯一允许缺失的是 disabled 的 `VoodooI2C/.../VoodooInput.kext`，且必须仍 disabled。
- `SHA256SUMS` 175/176 OK（忽略 `./SHA256SUMS` 自条目）；`ocvalidate` 无问题。

### 7.2 C 运行时验证（R2）

| 检查 | 方法 | 通过 | 失败 |
|---|---|---|---|
| 启动 | 冷启动 + 重启 | 到 picker；macOS 起；无黑屏 | boot loop/panic/黑屏 |
| `_L6F` 不存在 | config #21 + `pmset` 无 0x6F；Linux 读 DSDT 可复核 | 无 `_L6F` handler；无 storm | `_L6F` 仍在；`gpe6F` 持续 |
| `GGPE 0x69` | config #20；Linux ACPI 可复核 | RP PME fallback 0x69 | 仍 0x6F |
| RP `_PRW` | config #16–#19 + `SSDT-G83-RPWAKE` | Darwin 上 RP03/04/05/08 无 `_PRW`；非 Darwin 有 | Darwin 仍 arm |
| GPE 速率 | macOS `pmset -g log`/`log show`；Linux `gpe6F` | 无 0x6F 风暴；接近 0x6E 基线 | 持续高 |
| 睡眠/唤醒 | 手动 sleep + 按键唤醒 | 能睡/能醒；无 panic；无 storm | 不能醒/黑屏/风暴 |
| 设备 | 触摸板、键盘、Wi-Fi、BT、音频、显示/Metal、电池、SD 读写、USB、内置存储、指纹枚举 | 与 C 基线一致 | 任一丢失/异常 |
| NVRAM | `nvram -p` | `boot-args` 含 `-s0ixecwake`；`csr-active-config=03080000`；无多余 Boot 变量 | 丢失/被改 |

> `Last wake source` 在 C 下仍可能显示 `GPE 0x6e (EC), GPE 0x6f`（phase3 §1/§7b）；不要用这一行单独判 FAIL。以 `gpe6F` 速率、`pmset` 0 GPE 行、`_L6F`/`GGPE` 配置为准。

### 7.3 Pass/Fail 矩阵

| ID | 检查 | PASS | FAIL |
|---|---|---|---|
| P1 | 完整 C ESP 文件集 | BOOT+OC+config 469ccc87；`ocvalidate` | 缺 BOOT/config/hash 不符 |
| P2 | 介质启动 | picker + macOS | 不启动/黑屏/panic |
| P3 | NVRAM 隔离 | test ESP 前后 `nvram -xp` 零 diff | 任意 diff |
| P4 | 内部 ESP 未写 | 前后 hash 一致 | 任一文件变 |
| P5 | C 运行时 | 无 storm；`_L6F` 不在；`GGPE` 0x69 | storm/0x6F/`_L6F` |
| P6 | 功能 | 设备矩阵通过 | 任一设备丢失 |
| P7 | 睡眠/唤醒 | 手动 sleep/wake 正常 | 不能醒/黑屏 |
| P8 | 回滚演练 | D1–D6、D8 全 PASS | 任一 FAIL |

### 7.4 “存在”≠“可恢复”

- **R0：** `disk0s1` 内部 ESP、任何未哈希的 `config`/`OC` 副本。不能用于恢复。
- **R1：** stable OC（缺 BOOT）、02:13 完整 ESP（pre-C）、SD/PHONE/SD_<SD_LABEL>（pre-C）。可复制，但不能称为“已验证可恢复”。
- **R2：** 从介质启动到 picker + macOS，NVRAM 零 diff。当前**没有**。
- **R3：** D1–D6、D8 通过。当前**没有**。
- 结论：**在 R2/R3 出现之前，任何“C 可回滚”的说法都是 L4。**

---

## 8. 各实验阶段的可逆性

| 阶段 | 改动 | 回滚动作 | 恢复时间 | 剩余风险 | 停止条件 |
|---|---|---|---|---|---|
| **S0 当前只读** | 无 | 无 | 0 | 无 | 任何写请求 |
| **S1 公开研究** | 无 | 无 | 0 | 无 | 无 |
| **S2 Linux 只读 Tier A** | 从 USB 启动；只读 `devmem`/sysfs | 重启回 macOS | < 2 min | Linux 可能改 boot order（若运行 `efibootmgr`） | 任何写；boot order 变 |
| **S3a USB config-only** | test ESP 的 config 改（Timeout/日志/无害项） | 拔 USB；或恢复 `config.good.plist` | < 2 min | 若 `WriteFlash=true` 会写 NVRAM | NVRAM diff |
| **S3b USB ACPI SSDT（无寄存器写）** | test ESP 加 `EXP-*.aml` + Add enabled | 移除 SSDT/设 false；重启 | < 2 min | ACPI 表只影响该次启动；若 panic 需拔 USB | panic/设备丢失/storm |
| **S3c B1 GEN 写（USB 启动 macOS）** | `GEN0(0x000E0004)`（volatile） | 重启/冷启动；移除 wrapper；C fallback | < 5 min | 写 lock/no-op、错 bit、E16、wake 丢失、S0ix resume | readback 异常/其他 bit 变/storm 仍在 |
| **S3d 内部 ESP 安装** | 内部 `OC/ACPI`+config | 用 C 完整 ESP 恢复；USB/OpenShell/Linux | 15–30 min | 内部 ESP 损坏时需外部介质 | 无 R3/无第二介质 |
| **S4 BIOS/EC flash** | 固件 | **不可逆** | — | 变砖 | **NO-GO** |

> S3c 的“可逆”只指 GEN 是 volatile、重启可恢复；**不**保证写失败后系统行为立即恢复。若 GEN 被 lock 或写错 bit，必须先回 C，不能继续。

---

## 9. 演练计划（D0–D8，当前不执行）

> 以下 D1–D8 都是**未来**动作；本文件只定义步骤和通过标准。D0 的只读部分已在本报告完成。

### D0 — 工件验证（只读，已完成一部分）

| 步骤 | 结果 |
|---|---|
| stable `SHA256SUMS` | 175/176 OK；`./SHA256SUMS` self FAILED（预期） |
| stable `ocvalidate` | No issues found |
| 四个 config 的 `ocvalidate` | `469ccc87`、`a1913441`、`92ce1a52`、`81770ca8` 全部 No issues found（schema 层；不代表可启动） |
| 四个 config 的 enabled 引用 | 全部存在；唯一缺失是 disabled 的 `VoodooI2C/.../VoodooInput.kext` |
| 02:13 baseline `SHA256SUMS` | 837/837 OK |
| `SD_<SD_LABEL>_EFI` manifest | 347 OK + 1 self FAILED（348 files；其余 11 行为头部/说明） |
| OpenCore 1.0.8 hash | `9ef21f9d…` / `d0163dfb…` 与 `Tools/OC108` 一致 |
| 内部 ESP | `fsck` 675 files / exit 0；`mount readOnly` FAIL |
| **D0 结论** | **文件层 R1；启动层未验证；完整 C ESP 不存在** |

### D1 — 构建完整 C ESP（未来，需授权）

1. 从 stable `OC/` 复制到 scratch；从 `Tools/OC108/X64/EFI/BOOT/BOOTx64.efi` 补 `BOOT`。
2. 生成 `SHA256SUMS`（包含 BOOT/OC，不包含自身）；`ocvalidate`。
3. 复制到 USB-A、USB-B、数据卷；三份 hash 一致。
4. **PASS：** 三份均为 R1；`ocvalidate` 无问题；BOOT hash 正确；所有 enabled 路径存在。
5. **FAIL：** 任一 hash 不符/缺文件/`ocvalidate` 报错 → 不进入 D2。

### D2 — USB test ESP 首次启动（R2）

1. 建 `OCTEST` GPT ESP（512 MB），克隆 D1 的 C，按 §5.3 加固。
2. `nvram -xp` 快照；固件菜单选 USB；picker 出现；选内部 macOS。
3. 进入 macOS 后立即 `nvram -xp` 对比；挂载内部 ESP 只读比对 hash。**如果内部 ESP 不能只读挂载，P4 无法验证，D2 不能算 PASS；先解决 G-06。**
4. **PASS：** picker 出现；macOS 起；NVRAM diff=0；内部 ESP 未写（有 hash 证据）；C 行为正常。
5. **FAIL：** 不启动/自动进默认/NVRAM diff/内部 ESP 变/无法证明内部未写 → 停止，回内部 C。

### D3 — Config 损坏演练（在 test ESP 上）

1. 备份 `OCTEST/EFI/OC/config.plist` 为 `OCDATA/config.good.plist`。
2. 在 test ESP 上把 `config.plist` 改坏（例如空文件/非法 plist）；重启选 USB。
3. 预期：OpenCore 报错/不进 picker；内部 C 不受影响。
4. 关机拔 USB，启内部 C；恢复 test config；`ocvalidate`；再启动 test ESP。
5. **PASS：** 内部 C 始终可启动；test config 可恢复；hash 正确。
6. **FAIL：** 内部 C 受影响；无法恢复 test config。

### D4 — `EFI/BOOT` 缺失演练（在 test ESP 上）

1. 在 test ESP 上把 `EFI/BOOT` 改名为 `EFI/BOOT.off`；重启选 USB。
2. 预期：固件找不到 `\EFI\BOOT\BOOTx64.efi`，USB 不可启动；内部 C 不受影响。
3. 恢复 `EFI/BOOT`；验证 BOOT hash；再启动。
4. **PASS：** 证明 BOOT 是必需项；恢复后能启动；内部未变。
5. **FAIL：** 无法恢复/内部受影响。

### D5 — 恢复到 scratch（不碰内部）

1. 用第二 USB 作为“假内部 ESP”；复制 C；模拟损坏（删 `config.plist`/改 ACPI）。
2. 从 C 完整备份恢复到假 ESP；`shasum`/`ocvalidate`；从假 ESP 启动。
3. **PASS：** 恢复后 hash 一致；能启动；NVRAM 零 diff。
4. **FAIL：** 恢复不完整/不能启动。

### D6 — NVRAM diff 演练（只读）

1. 在 test ESP 上启动前/后 `nvram -xp`；比较。
2. **PASS：** 零 diff（或仅明确允许的 transient；默认要求零）。
3. **FAIL：** `boot-args`/`csr-active-config`/`efi-boot-device`/`Boot####` 任一变 → 先修 test config（`WriteFlash=false`/`AllowSetDefault=false`），再重试。

### D7 — NVRAM 丢失桌面演练（不执行 reset）

1. 不运行 `nvram -c`；只走流程：识别症状 → 启动 C → config 重建 → 检查 `boot-args`/csr → 重建 boot entry。
2. **PASS：** 流程可执行、每步有命令/预期；知道 `NVRAM Protections` 会阻止普通 `nvram` 写。
3. **FAIL：** 流程依赖整包恢复/依赖 `bless` 但未验证。

### D8 — C 回滚演练（最终）

1. 在 test ESP 上做一个无害改动（如 `Timeout` 5→10）；启动确认改动生效。
2. 用 `OCDATA/config.good.plist` 恢复 C；`ocvalidate`；启动。
3. 验证 §7.1/§7.2 的 C 断言；确认内部 ESP 未写。
4. **PASS：** C hash/行为恢复；NVRAM 零 diff；内部未变。
5. **FAIL：** 任一 C 断言失败 → 不进入任何内部实验。

---

## 10. 预干预检查清单（Go/No-Go）

> 全部 PASS 才允许“USB-only 实验”；任何一项 FAIL → **NO-GO**。内部 ESP 写入需要在此之上再取得**单独授权**。

| # | 检查 | 证据/命令 | PASS 标准 | 状态 |
|---|---|---|---|---|
| **C-01** | 授权与范围 | 书面实验名、目标、停止条件、abort 权 | 明确签字 | ☐ |
| **C-02** | 冻结与供电 | 时间、AC 电源、电量 | 无人在改；AC 连接 | ☐ |
| **C-03** | 当前状态快照 | `diskutil list`、`diskutil info`、`nvram -xp`、`csrutil status`、`pmset -g`、`sw_vers` | 文件保存；hash 记录 | ☐ |
| **C-04** | 内部 ESP 只读验证 | `diskutil mount readOnly disk0s1`；完整 `shasum` 清单 | 挂载成功；清单生成；与 19:38 比较有解释 | ☐ |
| **C-05** | 完整 C ESP 备份 | `EFI/BOOT`+`EFI/OC`；config 469ccc87；`ocvalidate`；所有 enabled 路径 | R1；双介质；hash 清单 | ☐ |
| **C-06** | USB test ESP | GPT 512 MB `OCTEST`；C clone；§5.3 加固；`ocvalidate` | R1；`WriteFlash=false` 等逐项确认 | ☐ |
| **C-07** | 首次 USB 启动 | 固件菜单；picker；内部 macOS；`nvram -xp` diff | R2；零 diff；内部未写 | ☐ |
| **C-08** | 回滚演练 | D3–D6、D8 | 全 PASS；记录时间 | ☐ |
| **C-09** | 恢复介质 | macOS Recovery、Linux USB、OpenShell、第二 USB | 至少 3 条可用；启动测试 | ☐ |
| **C-10** | NVRAM 恢复流程 | `nvram-before.plist`；已知键；`bless`/Startup Disk 备选 | 文档化；不依赖整包 | ☐ |
| **C-11** | 固件 boot menu | 本机键/路径实测 | 能选 USB 与内部 ESP；不改永久顺序 | ☐ |
| **C-12** | 停止条件签署 | §11 | 所有参与者知道何时停 | ☐ |
| **C-13** | 单独写授权 | 若涉及内部 ESP/GEN/PADCFG | 第二次明确授权 | ☐ |

**Go/No-Go 规则：**

- C-01…C-12 全 PASS → 可做 **USB-only** 实验（S3a/S3b）。
- C-05/C-07/C-08 任一 FAIL → **NO-GO**；不得写内部 ESP。
- C-13 未签 → 不得做 S3c/S3d。
- 任何“先试试看”的捷径 → **NO-GO**。

---

## 11. 停止条件

1. 任一 C/BOOT/OpenCore hash 不符，或 `ocvalidate` 报错。
2. 完整 C ESP 缺 `EFI/BOOT`，或只有 `OC/`。
3. 内部 ESP 不能只读挂载/无完整 hash 清单。
4. 没有第二介质，或第二介质未 R2。
5. USB test ESP 启动后 `nvram -xp` 出现任何 diff。
6. 测试期间内部 ESP 任一文件 hash 变化。
7. picker 不可达，或固件菜单找不到 USB/内部 ESP。
8. macOS panic/boot loop/黑屏，Recovery 也起不来。
9. `gpe6F` 仍风暴；`_L6F` 仍存在；`GGPE` 仍 0x6F；`_PRW` 仍 arm。
10. 任一设备丢失（触摸板/键盘/Wi-Fi/BT/音频/显示/SD/USB/电池）。
11. 睡眠/唤醒失败、黑屏、S0ix resume 后风暴回归。
12. B1：GEN readback 不是 `0x00010010`→`0x00010000`；其他 bit 变；写 lock/no-op；E16 `STS` 变 1；wake 丢失。
13. 任何未授权的 BIOS/EC/PADCFG/NVRAM 写。
14. 任何人提出“先写内部再验证”。

---

## 12. 未验证/开放问题

| # | 问题 | 当前等级 | 需要什么 |
|---|---|---|---|
| Q-01 | 当前 boot ESP 是内部还是 SD？ | L4 | 固件菜单/OpenCore 日志/启动盘标识 |
| Q-02 | 内部 ESP 当前是否 C `469ccc87…`？ | L2 | 只读挂载 + hash |
| Q-03 | 本机固件 boot menu 键与 USB 条目名？ | L4 | 实测（只读） |
| Q-04 | `diskutil mount readOnly disk0s1` 为何失败？ | L1 现象 | 重启/Linux/OpenShell 复核 |
| Q-05 | `WriteFlash=false` 是否零 NVRAM 写？ | L3 | D6 |
| Q-06 | C picker 是否显示 `Reset NVRAM`？ | L2 | `ResetNvramEntry.efi` loaded；D2 实测 |
| Q-07 | picker 是否显示 `Recovery`？ | L3 | D2 |
| Q-08 | `openCore` 1.0.8 是否在 USB 上稳定启动？ | L4 | D2 |
| Q-09 | `bless`/Startup Disk 能否重建 boot entry？ | L4 | D7/Recovery 演练 |
| Q-10 | `NVRAM Protections` 是否阻止 `nvram` 写？ | L2 | 只在 scratch 测试，不在内部 |
| Q-11 | `SSDT-G83-RPWAKE` 在 Darwin 上是否真的不提供 `_PRW`？ | L2 | config+strings；运行时可 `acpidump` 复核 |
| Q-12 | C 的 `_L6F` 移除在 macOS 运行时的可观测替代？ | L2 | `pmset`/`gpe6F`；Linux DSDT |
| Q-13 | 当前 `pmset` 是否仍有 0x6F storm？ | L2 | phase3 已示 0 GPE；复测需授权 |
| Q-14 | 是否存在第二台可用机器写 USB？ | L4 | 用户确认 |
| Q-15 | 数据卷是否有 C 副本？ | L4 | 检查 `<HOME>/Backups` |

---

## 13. 参考与证据

### 13.1 文档

- `E3B-INVESTIGATION/phase5/PHASE5-BRIEF.md:3-6`（只读约束）、`:66-75`（agent 输出）。
- `E3B-INVESTIGATION/phase3/PHASE3-REPORT.md:11-22`（C 基线/成本）、`:403-406`（Stage 3 备份要求）。
- `E3B-INVESTIGATION/13-E3B-COMPREHENSIVE-AUDIT.md:342-344`（无 failure rollback）、`:370-373`（C patch 集）、`:480-487`（安全/回滚）。
- `E3B-INVESTIGATION/08-SAFETY-AND-ROLLBACK.md:61-66`（备份缺口）、`:70-74`（回滚步骤）。
- `E3B-INVESTIGATION/07-REPAIR-OPTIONS.md:85-93`（pre-write checklist）。
- `E3B-INVESTIGATION/11-NEXT-ACTION.md:64-69`（stop conditions）。

### 13.2 工件

- `Backups/stable-hardmask-20261127-1938/OC/config.plist`（`469ccc87…`）、`OC/config.before-tahoe.plist`（`92ce1a52…`）、`SHA256SUMS`（176 lines；175 OK + self FAILED）。
- `Baseline-Working-Display/20261127-0213/EFI/EFI/OC/config.plist`（`a1913441…`）、`SHA256SUMS`（837/837 OK）。
- `<SD_VOLUME>/EFI/OC/config.plist`（`92ce1a52…`）。
- `<SD_VOLUME>/Backups/20261126-2345/PHONE_EFI/`（`81770ca8…`）、`SD_<SD_LABEL>_EFI/`（`92ce1a52…`）、`MANIFEST.txt`（347 OK + self FAILED）。
- `internal-efi-sha256-20261127-0016.txt`（00:16 内部清单；`config.plist 81770ca8…`）。
- `Tools/OC108/X64/EFI/OC/OpenCore.efi`（`9ef21f9d…`）、`Tools/OC108/X64/EFI/BOOT/BOOTx64.efi`（`d0163dfb…`）、`Tools/OC108/Utilities/ocvalidate/ocvalidate`。
- `boot-source-20261126-2345.txt`（旧 NVRAM 选择变量；当时 `opencore-version` absent）。
- `<SD_VOLUME>/Backups/20261126-2345/Recovery-Assets/`（WhateverXe 0.8.6 RELEASE、uninstall、config 备份）。

### 13.3 本次只读命令（摘要）

```sh
diskutil list
diskutil info disk0s1
diskutil info disk2s1
diskutil verifyVolume disk0s1
diskutil mount readOnly disk0s1        # FAILED
fsck_msdos -n /dev/rdisk0s1            # Permission denied (non-root)
shasum -a 256 -c .../SHA256SUMS
plutil -p .../config.plist
<HOME>/Tools/OC108/Utilities/ocvalidate/ocvalidate .../config.plist
nvram -xp
nvram 4D1FDA02-38C7-4A6A-9CC6-4BCCA8B30102:opencore-version
csrutil status
pmset -g custom
sw_vers
system_profiler SPHardwareDataType
ioreg -p IODeviceTree -r -n chosen -l
```

### 13.4 关键结论的证据等级

| 结论 | 等级 | 依据 |
|---|---|---|
| C = `469ccc87…` | **L1** | 文件 hash + config patch |
| stable 备份缺 `EFI/BOOT` | **L1** | 目录列表 |
| 02:13 完整 ESP 是 pre-C | **L1** | `a1913441…` + patch diff |
| SD 是 pre-C | **L1** | `92ce1a52…` + patch diff |
| 内部 ESP 当前是 C | **L2** | phase3/phase5 + 19:38 备份；未挂载 |
| 当前 boot ESP | **L4** | 无 `Boot####`/无日志 |
| `WriteFlash=false` 零 NVRAM 写 | **L3** | 设计意图；未演练 |
| picker 显示 Recovery | **L3** | config `HideAuxiliary=false`/`ScanPolicy=0`；未实测 |
| 固件菜单键 | **L4** | 未实测 |
| `ResetNvramEntry` 显示/不显示 | **L2** | C 加载 driver；`HideAuxiliary=false`；未实测 |
| C 的 `_L6F` 移除 | **L2** | config #21 + `pmset` 0 GPE；运行时未用 DSDT 直接复核 |

---

## 14. 最终建议（按顺序）

1. **现在不要做任何内部写。** 先解决 G-01/G-02/G-04/G-06：完整 C ESP、USB test ESP、内部只读验证。
2. **第一步（只读）：** 让内部 ESP 可只读挂载；产出完整 SHA256 清单；确认当前 config 是否 `469ccc87…`。若做不到，先重启到可挂载状态/Linux，不要写。
3. **第二步（授权后）：** 创建完整 C ESP（OC+BOOT），复制到 USB-A/USB-B/数据卷；三份 hash 一致；`ocvalidate`。
4. **第三步（授权后）：** 建 `OCTEST`，按 §5.3 加固；D2 首次启动；NVRAM 零 diff；内部 ESP 未写。
5. **第四步：** D3–D6、D8 回滚演练；全 PASS 后，才把“C 可恢复”从 N/A/R0 提升到 R3。
6. **第五步：** 只有 R3 之后，才讨论 USB-only ACPI 实验；内部 ESP 安装与 B1 GEN 写仍需**单独授权**，且必须再次满足 §10。
7. **永久禁止：** 用 SD pre-C 当 C 回滚；用 `config.before-tahoe.plist` 当 C；启用 `GPEMASK`/`L6FHPME`/`L6FMASK`；复制 `SSDT-G83-GEN0.dsl`；刷 BIOS/EC；在未验证的介质上写内部 ESP。
8. **本计划不改变 B1 的 NO-GO 结论。** 它只建立“能回来”的前提；任何 `GEN0` 写仍需 E16/level/wake/S0ix/macOS/rollback 闭环 + 单独授权。

> **一句话：** C 现在是“能跑”，还不是“能回来”。先把“能回来”做成 R3，再谈任何实验。
