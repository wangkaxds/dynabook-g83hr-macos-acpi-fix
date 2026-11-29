# Phase 5 — 证据索引

> 只读。本文件只索引已有 raw data 与 A–H 报告；不修改任何 raw 文件。
> 所有路径相对 `E3B-INVESTIGATION/phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/`，
> 除非另注。哈希来自该目录的 `SHA256SUMS.txt`（66 条）与内层清单。

## 1. 采集身份

| 项 | 值 | 证据 |
|---|---|---|
| boot_id | `<BOOT_ID>` | `boot_id.txt`（`229efc97…`）；`run/e3b3.json` |
| 脚本 | `faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01` | `script-sha256.txt`（`6bba2096…`） |
| DSDT | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` | `run/acpi/DSDT`（`b97a49fa…`） |
| 机器 | dynabook G83/HR，SKU `PCR10N`，board `A010D/0001` A0，BIOS 8.60（07/19/2023） | `run/e3b3.txt:29` |
| 内核 | Linux 6.18.60-1-lts（SysRescCD） | `run/e3b3.json`；`B` §0 |
| 模式 | 单 boot、全程只读（`hardware_writes=0`，`/dev/mem`/`/dev/port` 均 `O_RDONLY`） | `run/e3b3.txt`；A §9 |
| 清单 | 主 66/66、`run` 44/44、`fingerprint` 3/3、VOID 3/3、`plan` 2/2 全通过 | A §2 |

## 2. 关键 raw 文件

| 文件 | SHA256 | 支持什么 | 级别 |
|---|---|---|---|
| `run/samples/sample-baseline.csv` | `f024a8e3…` | E4 30 s：599 样本、`rx/sts4/gen4` 全 1、`gpe6F` 360.805/s、末 3 样本冻结 | L1 |
| `run/samples/sample-pch.csv` | `7a5bcf9b…` | PCH 5 s：`sts_6f=1`、`en_6f=0`、`en_byte=0x62`、`gpe6F` Δ0、`gpe6E/sci` +105 | L1 |
| `fingerprint/samples/sample-fingerprint.csv` | `4059d531…` | 正式指纹窗：300 样本、**无 marker 列**、E4 状态零变化、`gpe6F` 363.297/s | L1 |
| `fingerprint-VOID-markers-not-visible/samples/sample-fingerprint.csv` | `2fcdfbeb…` | VOID 窗：363.006/s；与正式统计等价 | L1（不用于结论） |
| `run/e3b3.json` | `a5084aa0…` | 主结果对象：target、sweep、methods、controls、pch、e16、comparison | L1 |
| `run/e3b3.txt` | `6d2d752b…` | 人读全量日志；含脚本自己的 interpretation（L3，不是证据） | L1 |
| `run/capture/usb-06cb_00d4.txt` | `f231e240…` | 指纹 USB 描述符：`06CB:00D4`、FS、Remote Wakeup 能力、interface driver 无 | L1 |
| `capture/pinctrl-INT34C5-00-pins.txt` | `15b656d0…` | pin 230/242 的 `PADCFG0/1/2`、`[LOCKED tx, ACPI]` | L1（补充） |
| `capture/pinctrl-INT34C5-00-pinmux-pins.txt` | `ae69b514…` | MUX/GPIO UNCLAIMED | L1（补充） |
| `capture/pins-E4-E16-neighborhood.txt` | `e3b0c442…`（空） | 原始为空；不是采集失败 | L1 |
| `PIN-IDENTITY.md` | `22f17bcd…` | DSH 报告；**含 4 处措辞错误**（见 PHASE5-REPORT Q1） | L4 |
| `run/acpi/FACP` | `f82a6df6…` | `GPE0_BLK=0x1860`、`LEN=0x20` → 0x6F 的 STS/EN 字节 | L1 |
| `run/acpi/DSDT` | `b97a49fa…` | `GPCL[14]`、`GGPE`、`_L6F`/`AL6F`、`_PRW` | L1 |

## 3. 本地 ACPI（非 E3b-3 采集，但同 BIOS/同 DSDT）

| 文件 | 用途 |
|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `GGPE` `:10431-10464`；`PNVA` `:9464-9526`；`GPCL` `:10097-10106`；`_L6F` `:28729-…` |
| `SSDT-5.dsl` | `AL6F` `:2905-…`（只处理 PSWP/WLWK/WWKP/PSW2） |
| `FACP-1.dsl` | GPE0 block 基址/长度 |

## 4. 派生报告（A–H）

| 文件 | SHA256（最终） | 主题 |
|---|---|---|
| `A-data-audit.md` | `2427e9a8…` | 清单/时间线/速率/VOID/10 s 复测/授权范围 |
| `B-gpe-pause-analysis.md` | `a022d42f…` | 5.5 s 暂停、M1/M2、地址映射、`0x62` |
| `C-gpio-routing-audit.md` | `9584feb5…` | PADCFG/锁/MISCCFG/GGPE/E16 |
| `D-physical-net-review.md` | `0b6f9f33…` | 物理候选复核（全 L3） |
| `E-causal-experiment-design.md` | `46f00dd2…` | 因果实验设计（设计 GO / 执行 NO-GO） |
| `F-macos-layered-design-v2.md` | `43fde420…` | Layer 1 v2 / `_INI` / `E4G0` |
| `G-recovery-rollback-plan.md` | `d0f62db1…` | 回滚/恢复（R1-） |
| `H-independent-redteam.md` | `1277ee1c…` | 红队（C GO，其余 NO-GO） |

> B、C、F 在提交后各有一次修订；以 `SHA256SUMS.txt` 为准。

## 5. 本阶段新增的独立复算（main agent）

| 复算 | 结果 | 用途 |
|---|---|---|
| baseline/PCH/fp 速率 | 360.805 / 0 / 363.297 /s | 与 A/B 一致 |
| 冻结时长 | `23:35:31.671654 → 23:35:37.171075` = **5.499421 s** | 更正 "≥7.3 s" |
| 跨阶段均值 | PCH 末→VOID 首 309.6/s；VOID 末→正式首 237.5/s | 风暴非恒定 |
| `EN byte=0x62` | `{0x69,0x6D,0x6E}` | 两种解释并存 |
| `MISCCFG=0x0E0432FB` | `DW0/1/2=2/3/4` | C §4.3 |
| 4 个 config 哈希 | SD `92ce1a52…`；本地 C `469ccc87…` | 恢复介质缺口 |
| E2 状态 | `STS.bit2=1`、`GEN.bit2=0` | "STS=1 ≠ 当前有效"的本地样本 |

## 6. 这份证据**不能**说明什么

- 不能命名 E4 的板级网络（无 boardview/FFC/continuity）。
- 不能证明"E4 是唯一源"（无同 boot clear-source 测试）。
- 不能证明 GEN 可写、S0ix 后不重写、macOS 会执行。
- 不能证明"按压响应"（无 marker）或"DC 高"（20 Hz 欠采样）。
- 不能证明 5.5 s 暂停是 M1 还是 M2（无 flags/dmesg）。
- 不能证明 C 的成本为零（TB4/Wi-Fi/WWAN/sleep power 未测）。
