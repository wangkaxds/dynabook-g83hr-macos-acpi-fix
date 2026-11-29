# RESUME-HERE — Dynabook G83/HR GPE 0x6F 研究恢复入口

> **项目状态：PAUSED / FROZEN（2026-11-29 00:45 UTC）**
> 本文件写给**完全没有参与过本项目**的新代理。目标：让你在 30 分钟内恢复上下文，
> **不要从头重复已完成的调查**。
> 只读优先。除明确授权，禁止任何硬件写、EFI/ACPI/BIOS/EC/NVRAM 变更、启动介质创建、重启。
> 完整快照与校验：见 §12 与 `PROJECT-FROZEN.md`。

---

## 0. 先看这 8 条（TL;DR）

1. 机器是 **Dynabook G83/HR**，macOS 26.7.3，OpenCore 1.0.8；内屏黑屏问题已修复（WhateverXe SHP1562 补丁）。
2. 当前研究主题是 **孤儿 ACPI GPIO GPE 0x6F 风暴**：SCI ~324–363/s，`kernel_task` ~96–100%，~15W/64°C。
3. 机制（L2）：**GPP_E_4（GPIO324）持续高 → GPIO 2-tier → PCH GPE0 0x6F → SCI → `_L6F` 无清除路径 → 循环**。
   `gpe6F` 的“352–363/s”是 **OS/ACPICA 派发环速率**，不是信号频率。
4. **方案 C 是唯一可部署基线**：`_L6F→XL6F`（不定义 handler）+ `_PRW→XPRW` + `GGPE 0x6F→0x69`，
   config **`469ccc87…`**。它把风暴压掉了，但**代价没有证明为零**。
5. **B1（GEN0）、T4a、CAGS、Layer 1/2/3 部署：全部 NO-GO。** 设计有，写实验没有。
6. **E4 的板级网络仍未命名（L3）**；指纹已确认是 **USB WBDI `06CB:00D4`**，E4 不是它的 IRQ/reset/power。
7. **E16（GPIO336 / `ISH_GP_7`）是第二个潜在源**：edge + 粘滞 STS + GEN=1 + 无 handler；`STS=0` 不是安全。
8. **当前最大的实际缺口不是数据，是恢复介质**：没有任何“可启动且等于 C”的 USB/SD。
   **恢复研究后的第一优先级是建立并演练它，不是再采样。**

---

## 1. 项目背景

- 目标：让 Dynabook G83/HR 稳定运行 macOS（Tahoe 26.x），并解决两类问题：
  (a) 内屏黑屏/显示链路；(b) 诊断中发现的 GPE 0x6F 风暴（高 CPU/发热）。
- 时间线（2026-11-27）：
  - 01:58 内屏点亮（Sharp **SHP1562**，WhateverXe 0.8.5 补丁，`WEXSharpOptionalRateIndex=3`）。
  - 04:28 发现 GPE 0x6F 风暴（SCI ~324–328/s，`kernel_task` 96%，14.7W/64°C）。
  - 04:55 曾误判为“GGPE fallback → PCIe PME 风暴”，加 #20（`0x6F→0x69`）——**风暴不变**。
  - 18:07 v2 `_L6F=XL6F+HPME` 失败；18:36 **硬屏蔽成功**：不定义任何 `_L6F` → 0x6F 不被使能。
  - 11-28：E2/E3/E3b/E3b-2/E3b-3 只读实验；Phase 1–5 审计与设计。
- 研究在 Phase 5 后**暂停**（用户决定），本文件用于未来恢复。

## 2. 机器与固件

| 项 | 值 |
|---|---|
| 机型 | Dynabook G83/HR，`A6G9HREAD521`，SKU `PCR10N` |
| 主板 | `A010D/0001`，Version A0 |
| CPU/GPU | i7-1165G7 / Iris Xe 96EU `8086:9A49`，12 GB |
| 面板 | Sharp **SHP1562**（EDID `4d10-1562`），1920×1080@60 |
| BIOS | **Version 8.60**，2023-07-19（**不是** G83/HS 的 8.90） |
| EC firmware | 未读取（unknown） |
| macOS | **26.7.3 (25G342)**，Darwin 25.6.0，x86_64 |
| OpenCore | **1.0.8**（REL-108-2026-09-27） |
| SIP | `0x803`（WhateverXe 要求） |
| DSDT | SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`；OEM rev `0x20230620` |
| 稳定 config | **`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`** |

## 3. 最初故障表现

1. **内屏黑屏**（已解决）：eDP 链路速率表不匹配；`SHP1562` 只有 4 项速率，补丁按 SHP14B8 的 8 项写死，
   `memcmp` 失败 → 补丁不执行。修正后点亮。详见 `PROGRESS.md` 2026-11-27 01:53/01:58。
2. **GPE 0x6F 风暴**（当前主题）：`kernel_task` ~96–100%，SCI ~324–363/s，
   `GpeLastDispatched=111`（0x6F），整机 ~15W / 64°C，重启后仍在；睡眠不会停止。
   用户可见症状是**高 CPU/发热/耗电**，不是黑屏。

## 4. 已验证的硬件状态（L1）

**E4 — GPP_E_4 / group 14 / pin 4 / GPIO 324 / Linux pin 230**

| 项 | 值 |
|---|---|
| `PADCFG0` | `0x00080102`：`PMODE=0`（GPIO，**不是** native）、`TXDIS=1`、`RXDIS=0`、`RXEVCFG=level`、`RXINV=0`、`ROUTE_SCI=1`、`IOAPIC=0`、`GPIORXSTATE=1` |
| `PADCFG1` | `0x00000030`（`INTSEL=48`，**RO 默认**，不是 pull） |
| `PADCFG2` | `0` |
| `HOSTSW_OWN` | `0x00002080`，bit4=0 → **ACPI 持有** |
| `PAD_OWN` | `0` → host domain（**不是** ACPI ownership） |
| `PADCFGLOCK` | `0x00C2FF6F`，bit4=0 → PADCFG/`GPI_GPE_EN` **未被该锁锁定** |
| `PADCFGLOCKTX` | `0x0003F3F4`，bit4=1 → 只锁 `GPIOTxState` |
| `GPI_GPE_STS` | `0x00000014`（bit4=1；bit2 也=1，status-only） |
| `GPI_GPE_EN` | `0x00010010`（bit4=1，bit16=E16） |
| 电平 | `RXSTATE=1`，20 Hz × 599/599（**“采样高”，不是 DC 证明**） |

**E16 — GPP_E_16 / pin 16 / GPIO 336 / Linux pin 242**

| 项 | 值 |
|---|---|
| `PADCFG0` | `0x02080100`：`PMODE=0`、`TXDIS=1`、`RXDIS=0`、**`RXEVCFG=edge`**、`RXINV=0`、`ROUTE_SCI=1`、`RXSTATE=0` |
| `PADCFG1` | `0x0000003C`（IRQ 60，RO 默认） |
| `HOSTSW_OWN` bit16 | 0（ACPI） |
| `PADCFGLOCK` bit16 / `PADCFGLOCKTX` bit16 | 0 / 1 |
| `GPI_GPE_STS` bit16 / `GPI_GPE_EN` bit16 | **0** / **1** |

**PCH / GPIO 控制**

- `FACP.GPE0_BLK=0x1860`、`LEN=0x20` → GPE 0x6F = offset `0x0D` bit7 → **STS `0x186D` / EN `0x187D`**。
- `GPI_GPE_STS=0xFD6A014C`、`GPI_GPE_EN=0xFD6A016C`、`MISCCFG=0xFD6A0010`。
- `MISCCFG=0x0E0432FB`：`GPE0_DW0/1/2=2/3/4`（Intel Vol2 §27.4.3），`contains_0xC=false`。
- 地址链：`LPCB=0xFD000000` + `COMM=0x6A0000` + `PADBAR=0x700` + `GPP_E=0xA70` + `4×0x10` → E4 `0xFD6A0AB0`。

## 5. 当前高可信度故障机制（L2）

```text
GPP_E4: GPIO input, level, active-high, SCI, TXDIS=1, RXSTATE=1
  -> GPI_GPE_STS.bit4=1 (RW/1C sticky), GPI_GPE_EN.bit4=1
  -> GPIO 2-tier OR -> PCH GPE0 0x6F (GPE0_STS[127:96].bit15)
  -> SCI -> _L6F -> AL6F (只处理 PSWP/WLWK/WWKP/PSW2，不处理 E4)
  -> ACPICA 清 PCH STS、条件重开
  -> GPIO OR 仍为 1 -> 再触发
  -> 观测 360.8/s = OS/ACPICA 派发环速率（不是信号频率）
```

- GPP_E 不是 `(GEI,GED)` direct 组 → 走 2-tier 0x6F，这是 **PCH 硬件路径**，不是 AML `GGPE`。
- AML `GGPE` 对任何非 direct 组返回 **0x6F fallback**；它只影响 `_PRW` 的 GPE number，
  **不能标识 E4**。0x6F 在 AML 与硬件里相等只是固件约定。
- 无 OEM AML 写 `GPI_GPE_EN`：`ISME` 只读 `STS&GEN`，`CAGS` 只写 STS，`SHPO` 写 `HOSTSW_OWN`。

## 6. 尚未证明的因果关系（不要当成事实）

| 未证明 | 级别 | 说明 |
|---|---|---|
| E4 是**唯一/当前**物理源 | L3 | 没有同 boot 的 clear-source 写测试 |
| E4 的板级网络 | L3/unknown | 无 boardview/FFC/continuity；候选见 §7 |
| `GEN` 可写（本机 8.60） | L3 | 未被 `PADCFGLOCK` 锁，但无写测；SMM 未知 |
| S0ix/S3 resume 会重写 GEN | L3 | 未测 |
| macOS 会执行 Layer 1 的 `_INI` | L3 | ACPICA 20160930 顺序 L2；Apple 调用点 L3 |
| C 的成本为零 | L4/不支持 | TB4/Wi-Fi/WWAN/sleep power 未测 |
| 5.499 s 暂停是 M1 还是 M2 | L2/L3 | E3b-3 没存 sysfs flags |
| E16 的未来行为 | L3 | 只有单次 sweep，`STS=0` |

## 7. E4 / E16 的完整调查结论

### E4

- **芯片侧确定（L1/L2）**：GPP_E_4、GPIO324、Linux pin230；当前 GPIO 输入、level、SCI。
- **native 名是 `SATA_DEVSLP_0`（L1），但这是 Intel 复用功能名，不是 Dynabook 板级网名。**
  native DEVSLP0 本身是 PCH **输出**，与 E4 的输入方向相反 → "SATA 正在用"是 **L4**。
- **板级候选（全部 L3，按形态）**：
  1. 触摸屏 detect（`TPNLDT-P3N`；`TPLT=0` 无触摸屏，形态匹配）
  2. 指纹 FFC detect/wake sideband（**弱**；E4 不是指纹 IRQ/reset/power；持续高与低有效 detect 矛盾）
  3. 智能卡 detect（`SCRMDL-P3N` / CN2170）
  4. SATA 残留/strap；5. board strap；6. NC/上拉；7. 摄像头；8. LTE；9. TB4 sideband
- **为什么不再收敛**：所有候选都预测“稳定高”；没有 boardview/FFC pinout/continuity/同 SKU 对比，
  观测等价类打不破。**继续采样只会重复“高”。**
- **已排除（L4）**：触摸板 IRQ（`GPDI=GPP_B_20`）、TPL1 触摸屏 IRQ/reset（`GPLI=GPP_E_17`/`GPLR=GPP_E_6`）、
  蓝牙/WWAN/SD/EC/USB-C PD、ACPI 描述的指纹 IRQ（`GFPI=GPP_E_3`）、native SATA 正在用。

### E16

- edge、`GEN16=1`、`STS16=0`、无 AML handler（`AL6F` 不处理它）、`PADCFG1` 无 pull。
- **风险（L2 机制 / L3 本地）**：`GPI_GPE_STS` 是 RW/1C 粘滞位；一旦 0x6F 可派发，**一个边沿**
  就能锁存 bit16 并持续拉高共享 0x6F → 第二个风暴源。`STS=0` 只说明“这次 boot 还没边沿”。
- **结论**：C 下被一起压住；B1/Layer 2 下是活风险；**不要 mask E16**（它是控制量）；
  要么定性，要么书面接受。

## 8. GPE 0x6F 暂停 5.499 秒（E3b-3）

- 冻结：`23:35:31.671654 → 23:35:37.171075` = **5.499421 s**（括号 5.449–5.550）。
  "5 s" 只是 PCH 相位长度；"≥7.3 s" 是把 elapsed `t` 当 wall 的错算；"2.2 s gap" 不存在（真实 0.377158 s）。
- 同一窗口：`rx=1`、`sts4=1`、`gen4=1`、`padcfg0` 不变；PCH `STS=1`、`EN=0`；`gpe6E`/`sci` 各 +105（21.1/s）。
- 判定：**状态 B（通道被关）**，不是 A（源停止），不是 C（采样伪影）。
- 这是**天然对照**：PCH `EN7=0` → `gpe6F` 0 次，而 pad 仍高、GPIO `GEN4=1`。证明“关通道能停派发”，
  也证明“暂停 ≠ 源停止”。
- 机制：正常 dispatch 窗 **2.6–2.8 ms**（360.8/s 的 2.77 ms），5.5 s ≈ 2000×。
  **M2**（GPE runtime enable reference 降到 0，`acpi_setup_gpe_for_wake` 会 drop auto-enable 引用）
  证据更强；**M1**（`kacpid_wq` 单线程派发延迟）也活着。E3b-3 CSV **没存 flags** → 未判定。
- 新混杂：日志写在 **SD**（读卡器 RTL522A @ **RP08**，其 `_PRW` 经 `GGPE` fallback 正好到 0x6F）。
  但 0.5 s 一次 flush 使“5 s runtime-suspend”不必然成立。**未来实验日志写 tmpfs/内盘，不写 SD。**

## 9. 方案 C：实现、效果、潜在代价

**组成（config `469ccc87…`）**

- ACPI Patch #16–#19：RP03/RP04/RP05/RP08 的 `_PRW` → `XPRW`，配对 `SSDT-G83-RPWAKE`。
- ACPI Patch #20：`GGPE` 的 `Return(0x6F)` → `Return(0x69)`（把 fallback 导向 `_L69`/HPME）。
  **不是 per-call**；影响所有仍调用 `GGPE` 的 `PPRW`。
- ACPI Patch #21：`_L6F` → `XL6F`，**不再定义任何 `_L6F` handler**。
- Boot-arg `-s0ixecwake`；S0ixStandby 相关配置。
- 禁用的旧方案：`SSDT-G83-GPEMASK`、`L6FHPME`、`L6FMASK`。

**效果**

- 0x6F 风暴消失（用户观测；`GpeLastDispatched=110`=0x6E，`acpi-wake-gpe` 无 0x6F）。
- 原理：ACPICA 只 auto-enable 带 `_Lxx` 的 GPE；无 `_L6F` → 0x6F 不被使能。**不是修好了源，是移除了派发。**

**潜在代价（未证零）**

- RP03/04/05/08 的 `_PRW` 被改名 → 这些设备**失去唤醒**；SD 读卡器就是 RP08，
  "SD 插入不唤醒"与 C 一致，但**未证明是 C 造成**（macOS 可能本来就不支持 SD 唤醒；缺 `_PRW` 对照）。
- `_L6F` 是社区 **TB4 热插拔**路径；C 移除了它（`L6FHPME` 也已禁用）。
- **未测**：TB4 热插拔/唤醒、Wi-Fi/WWAN 唤醒、睡眠功耗、Wi-Fi 稳定性。
- 已知历史：14:20 手动睡眠 59 s S0ix Deep Idle（非 hibernate），无 DarkWake，SD 在唤醒后枚举，
  唤醒原因 `PWRB/UserActivity`；113 RTC/Maintenance + 3 PWRB，0 GPE 行，0 hibernate/standby。

## 10. B1 与 Layer 1/2/3 的设计状态

**B1（`GEN0`：清 `GPI_GPE_EN.bit4`，保留 bit16）**

- 机制 L2（G83/HS sibling 在 Linux 上 129.29→0 自报）；本机 **NO-GO**。
- 阻塞：GEN 写语义 L3；32-bit RMW 可能清 E16；5.5 s 暂停假阳性；0x6F 源清单只扫 GPP_E dword0；
  **无回滚介质**；macOS/S0ix 未测；E16 未定性。
- 设计/审计：`E3B-INVESTIGATION/phase4/E-linux-plan-v2.md`、`phase5/E-causal-experiment-design.md`。
- **旧 `Sources/ACPI/SSDT-G83-GEN0.dsl` 目标 PSW2，且会重新定义 `_L6F` → 回归风险，禁止安装。**

**Layer 1（推荐的第一块 macOS 测试，仍 NO-GO）**

- 保持完整 C；只加 **Darwin-only** `E4MK._INI` + **自包含** `E4G0`（method-local `OperationRegion`、
  1-bit `E4EN`/`E4E16`、`Serialized`、dword RMW、`PADCFG0` 身份 guard、`E4RS` readback）。
- **不定义 `_L6F`，不碰 PCH `GPE0_EN`，不碰共享 0x6F。**
- 失败模式：**没 mask**，不会制造风暴。`_INI` 在 GPE 使能前（ACPICA 20160930，L2；Apple 调用点 L3）。
- **关键**：C 下 0x6F 本就不派发 → **Layer 1 不能证明“风暴被抑制”**，只能证明“SSDT 加载 + guard 通过 +
  `E4RS=0x40` + 无回归”。效力证明必须靠 **Layer 2**。
- 设计：`phase5/F-macos-layered-design-v2.md`。

**Layer 2/3**

- Layer 2：OEM `_L6F`/`_PRW` + `_INI`，保留其它 0x6F 事件；前置是 Layer 1 实测通过、E16 定性、
  `#20`/`PPRW` 逐项核对、完整回滚、用户书面接受 E4（及可能 E16）wake 损失。
- Layer 3：wrapper，仅在 T4 证明 resume 重写 GEN 时需要；失败不是带内 fail-safe（删 SSDT/回 C + 重启）。

## 11. 当前恢复介质缺口（最高优先级）

| 介质 | config SHA256 | 是否 C |
|---|---|---|
| `<SD_VOLUME>/EFI/OC/config.plist`（SD，可启动） | `92ce1a52…` | **否（pre-C）** |
| `Backups/20261126-2345/SD_<SD_LABEL>_EFI` | `92ce1a52…` | 否 |
| `Backups/20261126-2345/PHONE_EFI` | `81770ca8…` | 否 |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist` | **`469ccc87…`** | **是（C）** |

- C 备份只有 `OC/`，**没有 `EFI/BOOT/BOOTx64.efi`**；SD 启动 EFI 是 pre-C。
- 内盘 ESP `disk0s1` 当前**不能只读挂载**（`diskutil mount readOnly` 失败）→ 内盘"C"只有历史哈希记录。
- 没有 USB test ESP、没有 NVRAM/boot-order 快照、没有回滚演练。**C 可恢复性 ≤ R1-。**
- **若内盘 ESP 起不来，现场只能回到 pre-C（风暴回来，WhateverXe 版本不同）。**

## 12. 全部关键文件的位置

### 项目根 `<PROJECT>/`

| 路径 | 内容 |
|---|---|
| `PROGRESS.md` | 完整变更史（黑屏/GPU/GPE/C 的逐日记录） |
| `PROJECT-FROZEN.md` | 冻结报告（状态、归档路径、校验） |
| `RESUME-HERE.md` | 本文件 |
| `E3B-INVESTIGATION/` | **主研究目录**：`00`、`01`、`06`、`11`、`13`、`17`；`phase3/`、`phase4/`、`phase5/`；`agents/`；`scripts/`；`raw-data/`；`SHA256SUMS.txt` |
| `E3B-INVESTIGATION/phase5/PHASE5-REPORT.md` | 最新综合（十问、8 份报告裁定、决定） |
| `E3B-INVESTIGATION/phase5/DECISION-MATRIX.md` | G1–G11 门禁、路线×能力 |
| `E3B-INVESTIGATION/phase5/NEXT-ACTION.md` | 恢复后第一动作（可启动 C USB） |
| `Captures/SysReport-20261127-0451/ACPI/` | `DSDT.dsl`、`SSDT-5.dsl`、`FACP-1.dsl` 等（同 BIOS 8.60） |
| `Backups/stable-hardmask-20261127-1938/` | **C 的配置备份**（`OC/`，config `469ccc87…`） |
| `Backups/20261126-2345/` | pre-C ESP 备份（SD/PHONE） |
| `Baseline-Working-Display/20261127-0213/` | 早期完整 ESP（pre-C） |
| `Sources/ACPI/` | 自建 SSDT（含旧的 `SSDT-G83-GEN0.dsl`，**禁止安装**） |
| `Tools/acpica/` | `iasl` 20260930 等 |
| `Tools/OC108/` | OpenCore 1.0.8 工具（ocvalidate 等） |
| `FIX-DESIGN-GPE-0X6F.md`、`MERGE-GPE-AUDIT.md` | 早期设计与合并审计（部分结论已被 Phase 5 更正） |
| `Downloads/LinuxISO/systemrescue-13.03-amd64.iso` | 只读实验用 SysRescCD |

### SD `<SD_VOLUME>/`

| 路径 | 内容 |
|---|---|
| `gpe-diag/` | E2/E3/E3b/E3b-2/E3b-3 raw、handoff、脚本、`thunder-research/`、`phase5/` |
| `gpe-diag/e2e3-20261128-082059/` | 三阶段 SD 控制实验（`A-inserted`/`B-removed`/`C-returned`） |
| `gpe-diag/e3b-20261128-102154/` | E3b（GNVS/PADCFG 只读） |
| `gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/` | E3b-3（基线/PCH/指纹/VOID） |
| `gpe-diag/archive/20261129T004558Z/` | **本轮 Phase 6 归档**（快照 + 清单 + tar.gz） |
| `EFI/`、`Backups/` | **既有启动/备份，不要覆盖** |

### 归档（两份）

- 本地：`<ARCHIVE>/`
- SD：`<SD_VOLUME>/gpe-diag/archive/20261129T004558Z/`
- 内容：`snapshot/Hackintosh-Diagnostics/…`（项目树）、`snapshot/SD-gpe-diag/…`（SD 研究树，
  含 `thunder-research/` 与交接/交付文档）、`SHA256SUMS.txt`、`SYMLINKS.txt`、
  `ARCHIVE-INFO.txt`、`Hackintosh-Diagnostics-snapshot-20261129T004558Z.tar.gz`。

## 13. 此前实验中的错误及更正（不要重犯）

| # | 错误/过时结论 | 状态 | 更正 |
|---|---|---|---|
| 1 | "根因 = GGPE fallback → PCIe PME 风暴"（11-27 04:55） | **错** | #20 打了但风暴不变；真正是 E4/GPP_E_4 的 orphan GPIO GPE |
| 2 | `GPDI=g14p4`（触摸板 IRQ 猜成 E4） | **错** | `GPDI=GPP_B_20` |
| 3 | C2 的 AML GPIO 描述符解析用错 tag `0x8E` | **错** | 正确 tag 是 `0x8C`；H3 重解析 25 个描述符，无静态 324 |
| 4 | `PADCFG1=0x30` 当成 pull | **错** | 是 `INTSEL=48`（RO 默认） |
| 5 | `PAD_OWN=0` 当成 ACPI ownership | **错** | host domain；ACPI ownership 看 `HOSTSW_OWN.bit4=0` |
| 6 | `usb_candidate_bound=true` 当成指纹驱动已绑定 | **错** | 通用 `usb` 设备驱动；接口 `driver=null`、`lsusb -t` `[none]` |
| 7 | `SATA_DEVSLP_0` 当成板级功能名 | **错** | Intel native mux 名；E4 当前 PMODE=0 GPIO |
| 8 | E16 的"平台信号名 见上" | **措辞错** | 应为 `ISH_GP_7`（仍是 native 名，不是板级网名） |
| 9 | `PIN-IDENTITY` 的 "GPE EN 0x6F bit=1" | **混用** | 那是 GPIO `GEN`；PCH `GPE0_EN.0x6F` 在暂停窗是 0 |
| 10 | "599/599 RX=1 = 持续高/DC" | **过强** | 20 Hz 对 2.77 ms 派发周期是 18× 欠采样；只能说"采样高" |
| 11 | "5 s 是正常 ACPICA dispatch window" | **错** | 正常窗 2.6–2.8 ms；5.5 s ≈ 2000× |
| 12 | "≥7.3 s" / "2.2 s gap" | **算错** | 5.499 s；gap 0.377158 s |
| 13 | "10 s 复测 Δ3632" | **无原始文件** | 只在 DSH 口述；probe 无该阶段 |
| 14 | "MISCCFG dw2=4 vs GEI2=5 是矛盾" | **不成立** | 字段真实（Vol2 p.1106）；但跨 boot、跨编号、`GPIO_CFG.DW2` 未读 |
| 15 | "MISCCFG 是脚本伪解码"（Phase 5 早期我的说法） | **也错** | 字段布局是 Intel 定义；错的是比较 |
| 16 | `GEI2=5 = GPP_S`（F3） | **不成立** | `GPCL[5]=0x006C0000` 17 pads；LP GPP_S 是 `GPCL[6]=0x006D0000` 8 pads |
| 17 | "PADCFGLOCK 不锁 GEN" | **不准确** | Intel p.1110 明说 `PADCFGLOCK=1` 会锁 `GPI_GPE_EN`；本机 bit4=0 只是"没锁" |
| 18 | "VOID 指纹 run 是机器状态" | **人工标签** | VOID JSON 的 `outdir` 仍指向 `fingerprint/`；两运行统计等价 |
| 19 | "正式 300 样本按压" | **无 marker** | `--markers` 只打印到 stdout；结论应为 inconclusive |
| 20 | `SSDT-G83-GEN0.dsl`（PSW2） | **过时/回归风险** | 目标错（PSW2），且会重新定义 `_L6F`；禁止安装 |
| 21 | #20 "dead code"（06 文档） | **不准确** | 对四个改名 `_PRW` 是死的；其它 `PPRW` 仍调用 `GGPE`，#20 仍影响它们 |
| 22 | 2×15 s 指纹按压 | **超授权** | 授权是可选 1 次；无写操作，但已记录 |
| 23 | `run/acpi/acpi-tables.sha256` 8 条路径失效 | **清单问题** | 哈希逐条相同，数据完好 |
| 24 | SANV 解析失败仍作 GNVS 断言 | **需限定** | E3b-3 `SANV: SKIP`；`GEI` 值来自 E3b-2 另一 boot |

**作废数据（保留，不删除）**：`fingerprint-VOID-markers-not-visible/`（VOID 指纹 run）；
`Backups/internal-pre-*` 的历史实验配置；`Sources/ACPI/SSDT-G83-GEN0.dsl`（过时设计）。

**完整作废/更正标记**：`E3B-INVESTIGATION/ERRATA-20261129.md`。它明确标记 `PIN-IDENTITY.md`
的关键错误（板级网名、E16"见上"、GEN/EN 混用、20 Hz"持续高"、"没有代码清除"）以及上表各项；
**原始 raw 文件不修改**，以保持 E3b-3 的 66/66 清单可校验。

## 14. 明确禁止的操作

除非用户**书面、逐项**重新授权，以下全部禁止：

- 任何寄存器/MMIO/PCI/EC 写；`GEN0`、`CAGS`、T4a、B1 的写测试。
- 修改 EFI、`config.plist`、ACPI/SSDT、BIOS、EC、NVRAM；删/改 #16–#21。
- 安装/加载 SSDT、kext、驱动；安装旧 `SSDT-G83-GEN0`、`L6FMASK`、`GPEMASK`。
- 创建/格式化启动介质、test ESP、`bless`、改 boot order。
- 重启、关机、进入 Linux、睡眠实验（除非另行授权）。
- Mask E16；恢复 `_L6F`；删 #20 而不逐项追踪 `PPRW`。
- 绕过 G83/HS sibling 的 Python guard 载入裸 AML。
- 新的硬件采样/大规模网络检索（恢复研究时先读档案，不要重跑已完成调查）。
- 归档/上传任何 API Key、token、密码、凭据。

## 15. 恢复研究后优先执行的任务

1. **P0（最高，零寄存器风险）**：建立并验证**可启动、等价于 C 的 USB**，并演练一次回滚。
   - 组装：`EFI/BOOT/BOOTx64.efi` `d0163dfb…` + `EFI/OC/`（`OpenCore.efi` `9ef21f9d…`，config `469ccc87…`）。
   - 通过标准：从 USB 启动 macOS、config 哈希一致、`_L6F` 不存在、无 0x6F 风暴、拔盘后内盘正常。
   - 只有 P0 通过，才谈后续。
2. **P1（可选，只读）**：一次 5–10 min 的暂停/路由调查：`gpe6F` flags、dmesg、
   同 boot `GEI/GED` + `GPIO_CFG.DW2`、SANV、`rtsx` runtime PM；**日志写 tmpfs，不写 SD**；
   可选 1–2 kHz burst。目的：判定 M1 vs M2，而不是再证明"高"。
3. **P2（写，单独授权）**：T4a no-op → `GEN4=0`/restore；判据见 `phase5/E-causal-experiment-design.md`
   + `PHASE5-REPORT.md` Q6 的三条补充（flags、日志离开 SD、`EN4=0 且 PCH EN7=1`）。
4. **P3（macOS，单独授权）**：Layer 1 →（效力证明）Layer 2 →（必要时）Layer 3。
5. **P4（物理）**：boardview / FFC continuity / 同 SKU presence-absence —— 只有用户能做。

**不要重做**：E2/E3/E3b/E3b-2/E3b-3 的只读采集、Phase 1–5 的审计、G83/HS sibling 审计、
BIOS 8.90 调查、Intel pin map 解码。它们已在档案里。

---

*本文件是研究恢复入口，不是部署指南。方案 C 是唯一可部署基线；B1/Layer 1/2/3 仅设计。*
