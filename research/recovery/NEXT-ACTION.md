# Phase 5 — 下一步（单一动作）

> 只读设计；本文件不授权执行。执行需要用户明确同意（写 USB、只读挂载内盘 ESP）。
> **不写任何寄存器，不改 ACPI/BIOS/EC/NVRAM，不重启进入 Linux。**

## 0. 一句话

**先做一个"可启动、哈希可验证、经演练"的 C 备份 USB，再谈任何 B1/Layer 1。**

## 1. 为什么是它

- 现在**没有**任何一个"可启动且等于 C"的介质：
  - SD `<SD_VOLUME>/EFI/OC/config.plist` = `92ce1a52…`（**pre-C**）；
  - 本地 `Backups/stable-hardmask-20261127-1938/OC/` 有 C（`469ccc87…`），但**没有 `EFI/BOOT`**；
  - 内盘 ESP `disk0s1` 当前不能只读挂载；
  - 没有 USB test ESP，没有回滚演练。
- 它是**所有**后续实验（T4a、GEN0、Layer 1/2/3）的前置，且**零寄存器风险**。
- 它同时是 **C 的灾难恢复**：现在内盘 ESP 若起不来，现场只能回到 pre-C（风暴回来，
  WhateverXe 版本也不同）。

## 2. 组装清单（版本已核对）

| 目标路径 | 来源 | SHA256 |
|---|---|---|
| `EFI/BOOT/BOOTx64.efi` | `Backups/20261126-2345/PHONE_EFI/BOOT/BOOTx64.efi`（或 SD 同文件） | `d0163dfbe5d2ea46aececd7d7349acfa5b75dfed2993e8489816f3dda71914c8` |
| `EFI/OC/OpenCore.efi` | `Backups/stable-hardmask-20261127-1938/OC/OpenCore.efi` | `9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4` |
| `EFI/OC/config.plist` | 同上 | **`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`** |
| `EFI/OC/ACPI/`、`Kexts/`、`Drivers/`、`Resources/` | 同上 | 以该目录 `SHA256SUMS` 为准 |

**版本一致性**：`BOOTx64.efi`（24 KB bootstrap）与 `OpenCore.efi`（626 KB）在 SD 上本来就是配对
使用的（SD 的 `OpenCore.efi` 与 C 备份**同一个哈希** `9ef21f9d…`，只是 config/ACPI/kexts 是 pre-C）。
所以这不是"拼版本"，而是"用同一套 OC 二进制 + C 的配置"。

**注意**：C 备份里还有 `config.before-tahoe.plist`。**活动配置必须是 `config.plist` = `469ccc87…`**；
不要误用另一个。

## 3. 步骤

1. **准备介质**：一个独立 USB（≥ 1 GB，FAT32，GPT 或 MBR 均可；不要用 SD 诊断盘）。
2. **复制**：按 §2 组装 `EFI/`；保留目录大小写（`EFI/BOOT/BOOTx64.efi`、`EFI/OC/...`）。
3. **静态校验**（不启动）：
   - `shasum -a 256 EFI/OC/config.plist` == `469ccc87…`；
   - `EFI/OC/ACPI/` 里 **没有** `_L6F` 定义；config 的 #16–#19（`_PRW→XPRW`）与 #21（`_L6F→XL6F`）
     仍在；#20 未被改回；
   - `EFI/BOOT/BOOTx64.efi` == `d0163dfb…`；`EFI/OC/OpenCore.efi` == `9ef21f9d…`；
   - 生成 `SHA256SUMS` 并复核。
4. **启动演练**（关键）：
   - 用固件启动菜单**一次性**选 USB（**不要** `bless`、不要永久改 boot order、不要写 NVRAM）；
   - 确认 OpenCore picker 出现、macOS 能启动；
   - 在启动后的系统里确认：config 是 `469ccc87…`、`_L6F` 不存在、没有 0x6F 风暴
     （`gpe6F` 不存在/为 0、`acpi-wake-gpe` 无 0x6F）；
   - 关机、拔 USB、从内盘正常启动，确认内盘行为未变。
5. **记录**：USB 的 `SHA256SUMS`、启动项名称、picker 版本、config 哈希、`_L6F` 缺失、
   风暴状态、演练时间。**失败也是结果**——失败就说明 C 目前不可恢复，必须继续修，不能进入实验。

## 4. 第二介质

- 至少两份：USB-A + 另一支 USB（或一张**独立** SD，不要覆盖诊断盘）。
- 两份都做 §3 的静态校验；至少一份做启动演练（另一份可只做静态校验 + 同一镜像哈希）。

## 5. 明确不做

- 不写寄存器；不装 SSDT/kext；不改 config；不删 #20；不 mask E16。
- 不 `bless` USB、不改 NVRAM boot order、不格式化内盘 ESP。
- 不把"文件存在"当成"可恢复"——**必须有一次真实启动演练**。

## 6. 完成标准

| # | 标准 | 通过条件 |
|---|---|---|
| N1 | 可启动 C USB | 能从 USB 启动 macOS，config `469ccc87…` |
| N2 | `_L6F` 不存在 | ACPI 目录与运行时一致 |
| N3 | 无风暴 | 启动后无 0x6F 派发 |
| N4 | 内盘未变 | 拔 USB 后内盘正常启动，行为同前 |
| N5 | 双介质 | 两份独立介质，哈希清单一致 |
| N6 | 可重复 | 第二人按文档能复现 |

N1–N6 全过，才谈 T4a / GEN0 / Layer 1。

## 7. 之后的条件顺序

1. （可选）一次重新设计的 5–10 min 只读 run：`gpe6F` flags、dmesg、同 boot `GEI/GED` +
   `GPIO_CFG.DW2`、SANV、`rtsx` runtime PM；**日志写 tmpfs，不写 SD**；可选 1–2 kHz burst。
2. T4a no-op（写，单独授权）。
3. `GEN4=0` / restore（写，单独授权；判据见 `E-causal-experiment-design.md` + 本阶段补充）。
4. Layer 1 → Layer 2（macOS，单独授权）。
