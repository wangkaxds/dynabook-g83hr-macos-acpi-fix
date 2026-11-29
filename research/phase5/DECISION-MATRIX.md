# Phase 5 — 决策矩阵

> 只读。**C 是唯一可部署基线。** 本表不授权任何写。
> 能力维度：**D** 设计可行；**C** 离线编译可行；**M** macOS 实际执行可行；**W** 硬件写有效；
> **S** 睡眠/恢复可靠；**L** 长期部署安全；**R** 可回滚。每格只写证据等级或"未测"。

## 1. 路线 × 能力

| 路线 | D 设计 | C 编译 | M 执行 | W 写有效 | S 睡眠 | L 长期 | R 回滚 | 判定 |
|---|---|---|---|---|---|---|---|---|
| **C**（现状） | L1 | n/a | **L1 已运行** | n/a | L3（S0ix 未测） | L3（成本未证零） | L1（删配置文件即可，但**当前无 C 介质**） | **GO（唯一基线）** |
| **B1** `GEN0` | L2 | L2 | L3 | L3 | L3 | L3 | L3 | **NO-GO** |
| **Layer 1** `_INI`+`E4G0` | L2 | 未验证 | L3 | L3 | L3（`_INI` 不重跑） | L2 | 未演练 | **NO-GO（未来候选）** |
| **Layer 2** `_L6F`+`_INI` | L2 | 未验证 | L3 | L3 | L3 | L2 | 未演练 | **NO-GO（条件）** |
| **Layer 3** wrapper | L2 | 未验证 | L3 | L3 | L3 | L2 | 失败非带内 | **NO-GO（条件）** |
| kext GPE/MMIO | L3 | 未验证 | L3 | L3 | L3 | **L4**（SIP/安全/共享 GPE） | L3 | **NO-GO** |
| pad 重配置 | L3 | n/a | L3 | L3 | L3 | L4 | L4 | **NO-GO** |
| BIOS / EC | L3 | n/a | L3 | L3 | L3 | L4 | L4 | **NO-GO** |

## 2. 门禁（Gate）

| # | 门禁 | 状态 | 说明 |
|---|---|---|---|
| G1 | E3b-3 数据完整、可复算 | **PASS** | 66/66、44/44、3/3、2/2、VOID 3/3；A §2 |
| G2 | 因果链 L2（E4 → tier-2 → 0x6F → SCI → `_L6F`） | **PASS（机制）** | 本地"唯一源"仍 L3 |
| G3 | 5.5 s 暂停机制闭合（M1/M2） | **FAIL** | 无 flags/dmesg；SD 写混杂 |
| G4 | GEN 写语义/锁（本机 8.60） | **FAIL** | 未锁（PADCFGLOCK.bit4=0），但未写测；SMM 未知 |
| G5 | 32-bit RMW 保留 E16 | **FAIL** | `EN=0x10010`；无非原子窗口分析 |
| G6 | 0x6F 源清单完整 | **FAIL** | 只扫 GPP_E dword0；E16/其它 group 未扫 |
| G7 | E16 定性或书面接受 | **FAIL** | edge + sticky + `GEN=1` + 无 handler |
| G8 | 可启动、哈希可验证的 C 介质 | **FAIL** | SD pre-C；本地备份无 BOOT；内盘 ESP 不可只读挂载 |
| G9 | USB test ESP + 回滚演练 | **FAIL** | 不存在；D1–D8 未执行 |
| G10 | macOS 执行/S0ix 重写 | **FAIL** | 未测；Apple 调用点 L3 |
| G11 | C 成本（TB4/Wi-Fi/WWAN/sleep power） | **FAIL（未测）** | 只有 SD 非唤醒一条观测，且不归因于 C |

## 3. 决策

**当前：C 继续；B1/Layer 1/2/3 全部 NO-GO。**

允许的下一步（按顺序，均需单独授权）：

1. **G8/G9 先行**：可启动 C 备份（双介质）+ USB test ESP + 回滚演练。**零寄存器风险。**
2. 若仍追求 B1：一次重新设计的只读 run 收 G3/G6（+ 同 boot GEI/GPIO_CFG/SANV、`rtsx` PM、
   flags/dmesg；**日志写 tmpfs，不写 SD**）。
3. 再谈 G4/G5：T4a no-op → GEN4=0/restore（写，单独授权）。
4. 再谈 G10/G11：Layer 1 → Layer 2（macOS，单独授权）。
5. G7 的物理部分（boardview/FFC/continuity）只有用户能做；不做就只能保持 L3。

**否决条件（出现即停）**：

- DSDT/INT34C5 不匹配；目标读出现 `0xFFFFFFFF` 且无第二方法；
- 发现 E4 的 ACPI/驱动 consumer；E16 成为 live wake；
- GEN 写被锁/无效/部分写；S0ix resume 重写且无法重清；
- GEN4=0 后风暴仍继续；或 E16/其它位在写后变化；
- 回滚介质未验证。
