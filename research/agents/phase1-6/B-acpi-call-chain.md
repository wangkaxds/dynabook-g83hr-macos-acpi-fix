# Agent B — `_L6F` → `AL6F` / `P0L6..P3L6` 调用链与 GPE 0x6F 根因

> **只读调查。** 未写任何寄存器/sysfs/EFI/ACPI/磁盘，未重启，未运行 V8.90，未执行 Ghidra/REA 重分析。
> 证据基线：DSDT SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`（BIOS 8.60），
> 本地 `Captures/SysReport-20261127-0451/ACPI/`、手机端 `thunder-research/acpi/`、E2/E3 只读副本
> `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/`。本地与手机端 AML 哈希一致。

---

## 0. 结论（先看这里）

1. **GPE 0x6F 是 Intel PCH 的 2-tier（共享）GPIO GPE，不是某个设备的专属 GPE。**（L1/L2；EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER=0x6F` + Intel 参考 AML + 本机 `GGPE`/`GEI/GED` 结构）
   `GEI0..2/GED0..2 = [2,3,5]/[0,0,0]` 只把 group 2/3/5 的 dword0 映射为 1-tier GPE `0x00–0x5F`；
   其余 group 的所有 pad，只要 `GPI_GPE_EN & GPI_GPE_STS` 同时为 1，就汇聚到 **GPE 0x6F**。
   Intel 参考 AML 的注释原文：*"Pads mapped to 2-tier GPE will all generate GPE_111"*（111 = 0x6F）；
   EDK2 TGL 头文件也定义 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER = 0x6F`（Agent A 已核实）。
   因此 `_L6F` 必须**逐个 pad** 用 `ISME` 判断，再用 `CAGS` 清 GPIO STS；它不能依赖“一个 pad 一个 GPE 号”。

2. **本机实际断言的是 GPP_E_4（group 14 / pin 4 / gpio 324）：**
   `GPI_GPE_STS @0xFD6A014C = 0x00000014`（bit4=1）、`GPI_GPE_EN @0xFD6A016C = 0x00010010`（bit4=1，bit16=1）。
   用 OEM 的 `ISME(0x000E0004)` 计算会返回 **1**。

3. **当前调用链对 gpio324 完全无感：**
   `_L6F` → `AL6F` 只检查 `PSWP/WLWK/WWKP/PSW2`（group 0x0B/0x0C）；
   `P0L6..P3L6` 被 `CPRT=0` 整块跳过，且 `SGGP/P1GP/P2GP/P3GP=0`、`P0WK..P3WK=0`，双重不可达。
   所有表中没有**字面**引用 `0x000E0004` / `0x090E0004` / 324（可能间接引用它的 `GPDI/GBTI/GFPI/GFPS` 运行时值见 §6）；`CAGS` 只被 8 个硬编码 pad 调用，因此永远不会清 bit4。

4. **GEN 位不是 ACPI 写的：** 全表没有任何 AML 写 `GPI_GPE_EN`（`GENX` 只在 `ISME` 里被读）；
   Linux `pinctrl-intel`（当前上游；6.18 同一设计）也不写 `GPI_GPE_EN`。这两个 GEN 位（bit4、bit16）是**固件侧（BIOS/FSP/ME/SMM）的 GPIO 配置**在 boot 时置的（L2；无 AML/驱动写者，但未证明具体是哪个固件组件）。

5. **`GGPE` 0x6F→0x69 补丁与风暴正交：** 它只改 `_PRW`/`PPRW` 的返回值，不改硬件 GPE、不改 GPIO STS/GEN、不改 `_L6F`；
   而 RP03/04/05/08 的 `_PRW` 已被 #16–#19 改名为 `XPRW`，所以 #20 在 macOS 基线里是**死代码**。

6. **现有 `GEN0(PSW2)` 设计打错目标：** `PSW2 = GPP_F_4`，其 `STS=0、GEN=0、ISME=0`；清它没有任何效果。
   正确目标应为 `GEN0(0x000E0004)`，并且建议在同一 `_L6F` 包装器里追加 `CAGS(0x000E0004)`。

---

## 1. 已核位置（本地 / 手机端）

| 对象 | 本地文件:行 | 手机端文件:行 | 作用 |
|---|---|---|---|
| `_L6F` | `DSDT.dsl:28729` | `DSDT.dsl:28728` | GPE 0x6F 的 level handler |
| `AL6F` | `SSDT-5.dsl:2905` | `SSDT5.dsl:2905` | 2-tier GPIO pad 的实际处理 |
| `P0L6` | `SSDT-2.dsl:1517` | `SSDT2.dsl:1517` | PEG0 的 GPIO wake |
| `P1L6` | `SSDT-2.dsl:1527` | `SSDT2.dsl:1527` | PEG1 |
| `P2L6` | `SSDT-2.dsl:1537` | `SSDT2.dsl:1537` | PEG2 |
| `P3L6` | `SSDT-2.dsl:1549` | `SSDT2.dsl:1549` | PEG3（外层 `CondRefOf(\_SB.PC00.PEG3)`） |
| `CAGS` | `DSDT.dsl:10791` | `DSDT.dsl:10791` | 清单个 2-tier pad 的 GPIO GPE STS（RW1C） |
| `ISME` | `DSDT.dsl:10820` | `DSDT.dsl:10820` | 读 `STS & GEN` 的对应 bit |
| `GADR` | `DSDT.dsl:10401` | `DSDT.dsl:10401` | `LPCB + GINF(group,0) + GINF(group,idx)` |
| `GINF` | `DSDT.dsl:10377` | `DSDT.dsl:10377` | `PCHS==PCHL` 选 `GPCL`，否则 `GPCH` |
| `GGPE` | `DSDT.dsl:10431` | `DSDT.dsl:10431` | 2-tier → `0x6F`；1-tier → 计算 GPE 号 |
| `GPCL` package | `DSDT.dsl:9941` | `DSDT.dsl:9941` | PCH-LP 的 18 组 GPIO 表（**注意：不是 `_SB.PC00.GPCL` 方法 7919**） |
| `GPCH` package | `DSDT.dsl:10141` | `DSDT.dsl:10141` | PCH-H 的 19 组表（本机不用） |
| `SHPO` | `DSDT.dsl:10705` | `DSDT.dsl:10705` | 写 `HOSTSW_OWN`（不是 GEN） |
| `GEN0` | 仅 `Sources/ACPI/SSDT-G83-GEN0.dsl:59` | — | **提议的 helper，不在任何 OEM 表中** |

`GPCL[14]`（GPP_E）在 `DSDT.dsl:10097-10106`：

```
{ 0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140 }
  community   pins  PADBAR  HOSTSW PAD_OWN GPE_STS  GPIO base
```

- community `0x6A0000` 与 `GPI0._CRS` 的 `CML4 = LPCB + 0x006A0000`（`DSDT.dsl:22288-22289`）一致。
- `GPIO base = 0x140 = 320`，pin 4 → **324 = GPP_E_4**；Linux `pinctrl-tigerlake` 的 pin 230 名为 `SATA_DEVSLP_0`（默认名，不是板级网络名）。
- `GINF(14,5) = 0x014C` → `GADR(14,5) = 0xFD000000 + 0x6A0000 + 0x14C = 0xFD6A014C`；`+0x20 = 0xFD6A016C`（GEN）。
- `GINF(14,2) = 0x0A70` → pin4 的 `PADCFG0 = 0xFD6A0A70 + 4*0x10 = 0xFD6A0AB0`。
- `GINF(14,3) = 0xBC` → GPP_E 的 `HOSTSW_OWN = 0xFD6A00BC`。

---

## 2. 调用图（实测值）

```
_GPE._L6F (DSDT:28729, level)
├─ if CondRefOf(\_GPE.AL6F)                        [true]
│  └─ AL6F (SSDT-5:2905)
│     ├─ if (HGMD != 0x02)                          [0 != 2 → true]
│     │  └─ if (ISME(PSWP))                         [0 → false]
│     │       SHPO(PSWP,1); Notify(PEG0,2); Notify(RP05,2); CAGS(PSWP)
│     ├─ if (ISME(WLWK))                            [0 → false]
│     │       SHPO(WLWK,1); Notify(RP03,2); CAGS(WLWK)
│     ├─ if (ISME(WWKP))                            [0 → false]
│     │       SHPO(WWKP,1); Notify(RP04,2); CAGS(WWKP)
│     └─ if (ISME(PSW2))                            [0 → false]
│             SHPO(PSW2,1); Notify(RP08,2); CAGS(PSW2)
│
└─ if (CPRT == 1)                                   [0 → 整块跳过]
   ├─ if (SGGP == 1)  → P0L6 → ISME(P0WK) → SHPO/Notify(PEG0)/CAGS   [SGGP=0]
   ├─ if (P1GP == 1)  → P1L6 → ISME(P1WK) → SHPO/Notify(PEG1)/CAGS   [P1GP=0]
   ├─ if (P2GP == 1)  → P2L6 → ISME(P2WK) → SHPO/Notify(PEG2)/CAGS   [P2GP=0]
   └─ if (P3GP == 1)  → P3L6 → ISME(P3WK) → SHPO/Notify(PEG3)/CAGS   [P3GP=0]
```

`AL6F` 的 `HGMD` 门只包住 **PSWP** 块（`SSDT-5.dsl:2907-2924`）；`WLWK/WWKP/PSW2` 三个块在门**外**（`2926-2945`），所以 `HGMD` 不影响后三者。PSWP 块的两个 `Notify` 还各带 `VDID != 0xFFFFFFFF` 条件（`SSDT-5.dsl:2912/2917`）；`P*L6` 的 `Notify` 无此条件。

---

## 3. 分支表（本机实测）

| 条件 | 实测值（来源） | 结果 |
|---|---|---|
| `CondRefOf(\_GPE.AL6F)` | 存在（SSDT-5 已加载） | 调用 `AL6F` |
| `HGMD` | `0`（`compare_A_vs_B.txt`） | `!=2`，进入 PSWP 块 |
| `ISME(PSWP)` | `0`；STS `0xFD6A0144=0`，GEN `0xFD6A0164=0` | 不 SHPO/Notify/CAGS |
| `ISME(WLWK)` | `0`；STS `0xFD6A0140=0x3000`（bit12/13），GEN `0xFD6A0160=0` | 目标 bit23=0，不处理 |
| `ISME(WWKP)` | `0`；同组 STS `0x3000`，GEN `0` | 目标 bit9=0，不处理 |
| `ISME(PSW2)` | `0`；STS `0xFD6A0144=0`，GEN `0` | 不处理 |
| `CPRT` | `0`（SANV `0x59B26224`） | **跳过全部 P*L6** |
| `SGGP/P1GP/P2GP/P3GP` | `0/0/0/0` | 即使 `CPRT=1` 也全部跳过 |
| `P0WK..P3WK` | `0/0/0/0` | 即使被调用，`ISME=0` |
| `ISME(0x000E0004)` | 由 E3 值计算为 **1**（`(0x14 & 0x10010)>>4`） | **从未被调用** |
| `CAGS(0x000E0004)` | — | **从未被调用**，STS bit4 保持 1 |

---

## 4. 为什么 gpio324 完全没被碰（逐步）

1. GPE 0x6F 是 **2-tier 共享 GPE**。`GGPE(0x000E0004)` 因 group14 不在 `{GEI0..2}` 中而返回 `0x6F`（`DSDT.dsl:10436-10440`）——它本来就应该走 0x6F 这条链。
2. `_L6F` 没有“按 GPE 号找设备”的能力（`_Lxx` 无参数），只能靠 `AL6F`/`P*L6` **硬编码**检查已知 pad。
3. `AL6F` 硬编码的 4 个描述符是 `PSWP=0x090C0005`（GPP_F_5）、`WLWK=0x090B0017`（GPP_C_23）、`WWKP=0x090B0009`（GPP_C_9）、`PSW2=0x090C0004`（GPP_F_4）。**没有 group14**。
4. `P0L6..P3L6` 的 4 个描述符 `P0WK..P3WK` 全为 0，且 `CPRT=0` 使整块不可达；即便可达，也没有 324。
5. 全表（含动态表、手机端）没有任何 `0x000E0004`/`0x090E0004`/`0x144`/`324` 的字面引用；唯一可能间接引用它的是 `GPDI/GPLI/GBTI/GBTK/GFPI/GFPS` 这些 **运行时 GNVS 值**（见 §6）。
6. 因此 `CAGS` 从未对 group14 执行；`GPI_GPE_STS` bit4 保持 1 → 2-tier 硬件持续把 `(STS & GEN)` 汇聚到 GPE 0x6F。ACPICA 在 `acpi_ev_finish_gpe()` 清掉 PCH GPE0 STS 后，GPIO 侧的 `(STS & GEN)` 仍为 1，STS 立刻重新锁存 → `_L6F` 被反复派发（Linux 352/s，macOS 硬屏蔽前 ~324/s）。

> 注意：即使 `GPDI=0x000E0004`（触控板 IRQ 正好是 324），`TPD0._INI` 也只会 `SHPO(GPDI,1)`（写 `HOSTSW_OWN`）和配置 PADCFG；**它不会清 `GPI_GPE_STS`**。GPIO 中断的 ack 走 `GPI_IS (0x100)`，不是 `GPI_GPE_STS (0x140)`（Linux `pinctrl-intel.c` 的 `intel_gpio_irq_ack`）。所以“设备 IRQ 工作正常”与“GPE STS 仍锁存”可以同时成立。

---

## 5. 寄存器/方法语义（逐条核对）

### 5.1 `GGPE`（`DSDT.dsl:10431-10464`）

- `GGRP = (Arg0>>16)&0xFF`，`GNMB = Arg0&0xFFFF`，`Local2 = GNMB>>5`（dword 号）。
- 若 `(GEI0,GED0)||(GEI1,GED1)||(GEI2,GED2)` 都不匹配 → `Return(0x6F)`。
- 否则 `Local3 = 匹配项索引`，返回 `(Local3 - Local2)*0x20 + GNMB`。
- 本机 `[2,3,5]/[0,0,0]`：group2→GPE `0x00–0x1F`，group3→`0x20–0x3F`，group5→`0x40–0x5F`；group14 → `0x6F`。
- **结论：`GGPE` 的 `0x6F` 是 2-tier 的“正确”映射，不是异常兜底。** EDK2 TGL 头文件同样定义 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER = 0x6F`（Agent A 核实）。异常在于 AML 没有清这个 2-tier pad。

### 5.2 `ISME`（`DSDT.dsl:10820-10848`）

- 若 `(group,dword)` 命中 `GEI/GED` → `Return(0)`（1-tier，交给 ACPI GPE 核心处理）。
- 若 `GADR(group,5) & 0xFFFF == 0xFFFF` → `Return(0)`（该组没有 GPE 寄存器）。
- 否则在 `GADR(group,5)+dword*4` 建 0x24 的 OpRegion：`STSX` 在 `+0`，`GENX` 在 `+0x20`；
  返回 `((STS & GEN) >> (pin & 0x1F)) & 1`。
- **语义：2-tier 事件的有效条件是 `STS & GEN`**（与 Intel 参考 AML 的 `GPES = STS & GEN` 一致）。
- 对 `0x000E0004`：`(0x14 & 0x00010010)>>4 = 1`。

### 5.3 `CAGS`（`DSDT.dsl:10791-10818`）

- 同样的 `GEI/GED` 1-tier 跳过；同样的 `0xFFFF` 有效性检查。
- 在 `GADR(group,5)+dword*4` 建 4 字节 OpRegion，写 `1 << (pin % 32)` 到 `STSX`。
- **这是 RW1C**：写 1 清对应 status bit，写 0 不影响其他位；OEM 直接写 mask（不是先读后改），Intel 参考实现是先读再 OR，两者等价。
- **只清 STS，不清 GEN；不直接写 GPE0 0x6F 的 STS。**
- 对 `0x000E0004`：`STS @0xFD6A014C ← 0x00000010`，bit4 清 0，bit2 保持（写 0 不清）。

### 5.4 `SHPO`（`DSDT.dsl:10705-10730`）——**不是 GEN**

- 目标是 `GADR(group,3)+dword*4`，对 TGL-LP 即 **`HOSTSW_OWN`**（`0xB0 + 4*(community 内 group 下标)`；GPP_E 在 `0x6A0000` community（Linux 数组下标 2 / Intel PCR port 0x6A）里是第 4 个 group，下标 3 → `0xBC`；Linux `TGL_LP_HOSTSW_OWN=0x0b0`）。
- 读-改-写该 dword 的 `pin & 0x1F` 位：`Arg1=1` 表示 host 拥有，`0` 表示 ACPI 拥有。
- `AL6F` 在 Notify 前调 `SHPO(pad,1)`，是把 pad 交给 host 软件；**与 `GPI_GPE_EN (0x160)` 无关**。
- 对本机 GPP_E：`HOSTSW_OWN @0xFD6A00BC`（尚未读取）。

### 5.5 `GEN0`（提议的 helper，`Sources/ACPI/SSDT-G83-GEN0.dsl:59-86`）——**不是 OEM**

- 目标：`GADR(group,5)+dword*4+0x20`，即 `GPI_GPE_EN`。
- 操作：`And(GENX, Not(1 << (pin%32)), GENX)` —— **读-改-写，只清目标位，保留同 dword 的其他位**。
- 没有 `GEI/GED` 1-tier 跳过；建议加与 `CAGS` 相同的 guard，或把参数限死为 `0x000E0004`。
- **不清 STS**。按 Intel 2-tier 语义（GPE = `STS & GEN`），清 GEN 后 GPE 应立即去断言；STS 仍是 1，需要 `CAGS` 清掉陈旧锁存。
- **推荐顺序：`GEN0` → `CAGS`**。若先 `CAGS` 而 GEN 仍为 1、pin 仍持续拉低，STS 会立刻重新锁存，风暴不变。
- 现有设计 `SSDT-G83-GEN0.dsl:126` 调的是 `GEN0(\PSW2)`；PSW2 的 GEN 本来就是 0，属 no-op。正确调用：

```asl
\_SB.GEN0 (0x000E0004)   // GPP_E_4, GEN 0xFD6A016C, clear bit4
\_SB.CAGS (0x000E0004)   // STS 0xFD6A014C, RW1C bit4
```

预期结果：`GEN 0x00010010 → 0x00010000`（保留 GPP_E_16 的 bit16），`STS 0x14 → 0x04`（bit2 是 GEN=0 的 status-only，不再贡献 2-tier 事件）。

### 5.6 地址/位速查

| 项 | 值 |
|---|---|
| GPP_E `GPI_GPE_STS` | `0xFD6A014C`（bit4=1，bit2=1） |
| GPP_E `GPI_GPE_EN` | `0xFD6A016C`（bit4=1，bit16=1） |
| GPP_E `HOSTSW_OWN` | `0xFD6A00BC` |
| GPP_E_4 `PADCFG0` | `0xFD6A0AB0` |
| GPP_E_16 `PADCFG0` | `0xFD6A0B70` |
| GPE0 0x6F STS / EN | `0x186D` bit7 / `0x187D` bit7（FACP：GPE0_BLK=0x1860，len 0x20，Byte） |
| 2-tier 有效条件 | `(STS & GEN)` 的对应 bit |

---

## 6. 全表搜索结果（本地 DSDT/SSDT-1..11 + 动态表 + 手机端 DSDT/SSDT2/SSDT5）

| 搜索项 | 命中 | 结论 |
|---|---|---|
| `_L6F` / `_E6F` | `_L6F` 仅 `DSDT.dsl:28729`；`_E6F` **0** | 唯一 0x6F handler；没有 edge 版本 |
| `AL6F` | 仅 `SSDT-5.dsl:2905`（OEM Table ID `TglU_Rvp`） | Intel RVP 参考代码 |
| `P0L6..P3L6` | 仅 `SSDT-2.dsl:1517/1527/1537/1549`（OEM Table ID `SaSsdt`） | 也是 Intel 参考代码 |
| `_L69` | `DSDT.dsl:27837` | 只做 RP01–RP24/PEG0–3 的 `HPME()`；**不碰 GPIO/CAGS** |
| `_L6D` | `DSDT.dsl:27705` | XHCI/HDAS/GLAN/CNVW/XDCI/TBT；**不碰 GPIO/CAGS** |
| `GpioInt` / `GpioIo` | 全部在 DSDT（SSDT 中 0 处） | 字面 pin：`0x008F`、`0x008D`、`0x0165`、`0x0008`、`0xFFFF`、`0x0000`；**没有 0x144/324** |
| 运行时填充的 GpioInt | `TPD0`←`GPDI`（`63569` 等）、`TPL1`←`GPLI`（`63723` 等）、`BTH0`←`GBTI`（`56045`）、`FPNT`←`GFPI`（`64966`/`65154`） | 唯一可能间接引用 324 的路径；值在 GNVS，E3 未读 |
| `_PRW` | DSDT 54 处、SSDT-2 11 处、SSDT-4 20 处 | 返回值只有 `GPRW(0x69/0x6D/0x72/DUWS)`、`PPRW()`、`GPRW(GGPE(PSWP/PSW2/WLWK/WWKP))`；**没有 group14** |
| `_DSW` | DSDT 5、SSDT-2 4、SSDT-4 12、SSDT-5 5（共 26） | 只对 `WKEN`/已知 pad 做 `SHPO/SGOV`；**没有 gpio324** |
| `_S0W` | 多处 | 返回 `0x04`/设备唤醒态；**不碰 GPIO** |
| `Notify` | `AL6F`/`P*L6` 只对 PEG0/PEG1/PEG2/PEG3、RP03/RP04/RP05/RP08；其余是电池/热/USB-C | **没有 group14 设备可 Notify** |
| `SSDT-1..11` 的 GPE/GPIO 方法 | 只有 SSDT-5 的 `AL6F`、SSDT-2 的 `P*L6`/`_PRW`/`_DSW`；其余表是 CPU/IGFX/TCSS/THERM/TBT/USB-C/ADeb | 没有第二个 0x6F 路径 |
| `_Qxx` | 82 个（`DSDT.dsl:94550` 起） | 只做电池/热/Notify；**没有 SHPO/CAGS/ISME/GNUM** |
| `CAGS` / `ISME` 调用点 | 仅 `SSDT-5` 的 `AL6F`、`SSDT-2` 的 `P0L6..P3L6` | 没有第五个调用者 |
| `SHPO` 调用点 | `DSDT.dsl:56017/56018`（BT）、`63573` 等（TPD0）、`64932/64933`（FPNT）、`SSDT-2` 的 `P*WK` | 都是 `HOSTSW_OWN`，不是 GEN |
| `GEN0` | 仅 `Sources/ACPI/SSDT-G83-GEN0.dsl`（未安装） | OEM 表中不存在 |
| `0x000E0004` / `0x090E0004` / `0x144` / `324` | **0 处**（SSDT-11 的 `Length 0x00000144` 只是表长） | 没有字面引用 |
| 动态表 | Linux dump 的 `SSDT12..SSDT19` | 全部是 `PmRef` 的 `Cpu0Cst/Cpu0Ist/Cpu0Psd/Cpu0Hwp/ApIst/ApHwp/ApPsd/ApCst`；**没有 _L6F/_E6F/_PRW/Gpio/GPE** |
| 手机端三表 | `thunder-research/acpi/DSDT.dsl`、`SSDT2.dsl`、`SSDT5.dsl` | 与本地同 AML；方法体/行号一致，无额外引用 |

**结论：** 除 `GPDI/GPLI/GBTI/GBTK/GFPI/GFPS` 的运行时 GNVS 值外，ACPI 命名空间里没有第二条路径能碰 group14/pin4。动态表已排除；没有第二个 `_L6F`/`_E6F`。

> GNVS 已读到的相关值（E3 dump `0x950–0x9E0`）：`GPLP=0x0907000E`（g7p14）、**`GPLR=0x090E0006`（g14p6，GPP_E_6，I2C1.TPL1 reset）**、`GPI1=0x090C0012`、`TPP1=0x090C0007`、`TPR1=0x090C0011`。这说明 **GPP_E 本来就是本机设备 GPIO 在用的一组 pad**（Agent D 已展开）；`GPDI/GBTI/GFPI/GFPS` 在 `0x465–0x47D`，E3 未读，仍是最大缺口。

---

## 7. 固件为什么启用 GPP_E_4 的 GPIO GPE，却没有可见 handler

按可能性排序：

### 7.1 BIOS GPIO 配置直接置 GEN（**首选，Level 2/3**）

- 全表没有 AML 写 `GEN`；`CAGS` 只写 STS，`SHPO` 只写 `HOSTSW_OWN`；Linux `pinctrl-intel` 也不写 `GPI_GPE_EN`（`intel_gpio_irq_wake` 只对父 IRQ 做 `enable_irq_wake`）。
- E3 全表扫描中，**只有 group14 的 GEN 非零**（bit4、bit16），其余 17 个组的 GEN 全 0。这种“精确到两个 pad”的配置只能来自固件侧（BIOS/FSP/ME/SMM）的 GPIO 配置表（wake-capable pad），不可能是随机默认值。
- BIOS 只负责“把 pad 标成 GPE 源”，不负责保证 ACPI AML 有对应的清位分支；两者是两套配置。

### 7.2 Intel RVP AML 与 Dynabook 板级 GPIO 配置不一致（**首选解释，Level 2**）

- `AL6F`/`P*L6` 所在表的 OEM Table ID 是 **`TglU_Rvp`**（SSDT-5）和 **`SaSsdt`**（SSDT-2）——Intel 参考验证平台代码。
- 这套 AML 的 4 个 2-tier pad 是 RVP 的 wake pin；Dynabook 板级 GPIO 配置**很可能**把 GPP_E_4/GPP_E_16 配成了自己的 wake 源，但 AML 仍是 RVP 的静态列表。
- 结果：BIOS 的 GPIO 配置与 AML 的 handler 列表“各说各话”，GPP_E_4 成为 orphan 2-tier pad。

### 7.3 缺失 OEM SSDT / 动态表（**已排除，Level 4**）

- Linux 已 dump 全部静态表（DSDT + SSDT1–11）和 8 个动态表；动态表全是 CPU PM，没有任何 GPE/GPIO/`_PRW`。
- ACPI 命名空间不允许第二个 `\_GPE._L6F`；即使有动态 SSDT，也只能新增设备/方法，不能替换 0x6F handler。捕获到的表里也没有任何设备在 `_DSW/_PRW` 里调 `CAGS`。
- 因此“缺一张 OEM SSDT 就有 handler”在本 boot 不成立。

### 7.4 EC / BIOS SMI（**可能是“源”，但不是“缺清位”的解释**）

- EC 的 GPE 是 **0x6E**（Linux dmesg：`ACPI: EC: GPE=0x6e`，~21/s），与 0x6F 是两条线；0x6E 正常。
- 若 EC 或 BIOS SMI 把 GPP_E_4 拉低，它可以是**事件源**；但 SMI handler 不会替 ACPI 清 `GPI_GPE_STS`。GEN=1 + STS=1 + GPE0 0x6F STS=1 证明 SCI/GPE 路径是通的。
- 需要读 `PADCFG0` 的 `GPIROUTSMI (bit18)`/`GPIROUTSCI (bit19)` 才能判断该 pad 是否同时路由到 SMI；这不影响“AML 没有清位分支”的结论。

### 7.5 PCH 内部 2-tier 路由（**by design，不是 bug**）

- `GEI/GED` 只声明 3 个 1-tier 窗口；GPP_E（group14）不在其中，硬件按 2-tier 把所有 `(STS & GEN)` 汇聚到 GPE 0x6F。
- 这是 PCH 的正常行为；问题在于软件没有清这个 pad 的 STS。

### 7.6 `GGPE` fallback（**症状，不是原因**）

- `GGPE` 对 2-tier 返回 0x6F，是固件自己的映射规则；它只影响 `_PRW` 的描述，不产生硬件事件。
- 把 fallback 改成 0x69（macOS #20）不会改变 GPP_E_4 的 GEN/STS，也不会让 `_L69` 去清它。

---

## 8. Linux 未打补丁 vs macOS 已打补丁（config `469ccc87…`）

| 项目 | Linux（原始 DSDT） | macOS（OpenCore 补丁后） |
|---|---|---|
| DSDT | `b97a49fa…b44c` | 同一 AML + 原地等长补丁 |
| `_L6F` | 存在并安装 handler | **改名 `XL6F`**（Patch #21），命名空间里没有 `_L6F` |
| GPE 0x6F 使能 | ACPICA 因 `_L6F` 存在而启用 | 无 `_L6F` → 不 auto-enable（硬屏蔽原理） |
| `GGPE` 2-tier 返回 | `0x6F` | `0x69`（Patch #20，Find `A4 0A 6F A1` → `A4 0A 69 A1`） |
| RP03/04/05/08 `_PRW` | `PPRW()` → `GPRW(GGPE(...),4)` → 0x6F | Patch #16–#19 改名 `XPRW`；macOS 看不到这些 `_PRW` |
| 结果 | `gpe6F` ~352/s | 无 0x6F handler；SCI ~24–29/s（仅 0x6E 等） |

**关键区分：**

- Linux 的 352/s 是**未打补丁固件 + `_L6F` handler** 的真实行为；E3 的 pad/地址是 OS 无关的硬件事实。
- macOS 的“风暴消失”是**抑制**：没有 `_L6F` → 0x6F 不被使能/派发；不是清掉了 GPP_E_4 的 GEN/STS。硬件 STS 仍然是 1，换回未打补丁的 DSDT 或加回 `_L6F` **预期**会复现（需 T2 控制实验确认）。
- **Patch #20 对风暴没有影响**：
  - 它只改 `GGPE` 的返回值，即 `_PRW` 里的 GPE 号；不改 `_L6F`、不改 `GPI_GPE_EN/STS`。
  - 本机 `GGPE` 的调用者只有 `PPRW`（`DSDT.dsl:8513-8597`）；`PPRW` 只被 RP03/04/05/08 的 `_PRW` 引用，而这些 `_PRW` 已被 #16–#19 改名 → **#20 在基线里是死代码**。
  - 即使某个 `_PRW` 真的引用 `0x000E0004`，#20 也只会把它导向 `_L69`（HPME）；`_L69` 不碰 GPIO STS，风暴仍会继续，只是 wake 通知走错 handler。
- 因此，**“Linux 有 0x6F、macOS 改 0x69”不是根因差异**；根因差异是 **macOS 把 `_L6F` 删了**。

---

## 9. 证据等级

| 级别 | 内容 |
|---|---|
| **Level 1 — 直接观察** | 所有 DSDT/SSDT 行号与字段；AML 哈希一致；E3 的 `PCHS/LPCB/GEI/GED/CPRT/HGMD`；8 个 AL6F/P*L6 pad 的 STS/GEN/ISME；`g=14 d=0 bit=4 gpio=324`、`STS=0x14`、`GEN=0x10010`；GPE0 `0x186D` bit7=1 / `0x187D` bit7=0（采样窗口）；动态表 SSDT12–19 全为 CPU PM；macOS config #16–#21 的 Find/Replace/Enabled；Linux dmesg 的 EC GPE 0x6E、触控板 06CB:CE46、BT AX201。 |
| **Level 2 — 高置信推断** | 0x6F 是 2-tier 共享 GPIO GPE（Intel 参考 AML + 本机 `GGPE`/`GEI/GED` 结构）；GPP_E_4 是唯一 `STS&GEN=1` 的 2-tier pad；当前链不覆盖它；GEN 由固件置位（无 AML/驱动写者）；`GGPE #20` 在基线中是死代码；`CAGS` 只清 STS、`GEN0` 清 GEN 的语义。 |
| **Level 3 — 假设** | GPP_E_4 的板级网络/设备（触控 IRQ、指纹 IRQ、BT IRQ、SATA DEVSLP、strap 等）；STS 是“陈旧锁存”还是“pin 仍持续拉低”；GPP_E_16 的用途；BIOS 是否有意把 GPP_E_4 作为 wake 源。 |
| **Level 4 — 已排除/不支持** | PSW2/RP08 作为当前 AL6F 源（STS/GEN=0）；SD 卡插入状态作为稳态必要条件（E2，但见下方 caveat）；动态 SSDT 作为缺失 handler；第二个 `_L6F`/`_E6F`；`GGPE #20` 作为风暴原因或修复；`SHPO` 作为 GEN 写者。 |

**E2 的 caveat（重要）：** 拔卡后 `gpe6F` 不变，只证明“SD 卡插入状态不是稳态的必要条件”。如果 STS bit4 是 boot 时一次事件留下的**陈旧锁存**，拔卡当然不会清它；因此 E2 不能单独排除“读卡器曾是原始触发者”。不过 PSW2（读卡器的 ACPI wake pad）的 STS/GEN=0，且全表只有 GPP_E_4 一个 `STS&GEN` 候选，所以读卡器作为**当前锁存源**仍不支持。

**E3 的静态性：** A/B/C 三份 `e3.json` 除 `label`/`time` 外逐字段相同（G 红队核实）。因此 E3 是同一 boot 的同一静态观测重复三次，**不是三次独立验证**；动态证据来自 E2 的采样速率和 B/C 首窗的 `STS disabled` 过渡。不要把 A/B/C 的“一致”当作三次独立确认。

---

## 10. 未解决问题

1. `GPDI/GPLI/GBTI/GBTK/GFPI/GFPS` 的运行时值（GNVS `0x59AED465–0x59AED481`）未知；这是唯一能把 gpio324 映射到具体设备（触控/蓝牙/指纹）的 ACPI 数据。
2. GPP_E_4 的 `PADCFG0`（`0xFD6A0AB0`）、`HOSTSW_OWN`（`0xFD6A00BC`）、`PADCFG1/2` 未读；无法判断 PMODE/路由（SCI/SMI）/上下拉/实时 RX 电平。
3. GPP_E_16（gpio336，GEN bit16=1、STS=0）的用途未知；它是同一类“固件启用但 AML 不处理”的潜在第二个 orphan。
4. STS bit4 是陈旧锁存还是 pin 仍被拉低；这决定 `CAGS`-only 是否足够、`GEN0` 是否是必须的。
5. BIOS 为什么选 GPP_E_4/16（板级 wake 表、SATA DEVSLP policy、EC wake、fingerprint/BT/touchpad wake）——没有 schematic/SPI dump 无法定案。
6. macOS 上恢复 `_L6F` 包装器（保留 #20）是否一定复现 352/s；需要用 T2 控制实验确认（历史 v2 实验只证明“加 HPME 不清 GPIO”无效）。
7. GEN bit4 是否在 S3/重启/驱动 bind 时被固件或 OS 重写；目前只证明当前 boot 的 GEN=1 没有 AML/驱动写者。

---

## 11. 给 Agent G 的 5 个判别性检查（全部只读优先）

1. **读 GNVS 七个描述符（最高优先级，只读）**
   `0x59AED465..0x59AED481`（先按 DSDT `OperationRegion (GNVS, SystemMemory, 0x59AED000, 0xABD)` 复核；若 boot 后基址不同则重新推导）：`GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI`（32-bit LE）。
   用 `(v & 0x00FFFFFF)` 比较：
   - `== 0x000E0004` → 该设备就是 GPP_E_4（触控 IRQ / 指纹 IRQ / BT IRQ）；
   - `== 0x000E0010` → GPP_E_16（gpio336）；
   - 若这些字段都不匹配 → GPP_E_4 是纯板级/固件信号，AML 完全不引用它。
   预期：Agent D 认为 `GPDI` 是首要候选（`GPLR=g14p6` 已证明 GPP_E 被设备 GPIO 使用）。

2. **读 GPP_E_4 的 PADCFG0 / HOSTSW_OWN（只读 MMIO）**
   - `PADCFG0 @0xFD6A0AB0`：`PMODE[13:10]`、`GPIROUTSCI[19]`、`GPIROUTSMI[18]`、`GPIROUTIOXAPIC[20]`、`RXEVCFG[26:25]`、`RXINV[23]`、`GPIORXDIS[9]`、`GPIOTXDIS[8]`、`GPIORXSTATE[1]`、`GPIOTXSTATE[0]`。
   - `HOSTSW_OWN @0xFD6A00BC`：bit4 / bit16。
   - 判读：
     - `PMODE=0`（GPIO）+ `RXEVCFG=level` + `HOSTSW_OWN bit4=1` → 支持触控/指纹等 GpioInt；
     - `PMODE!=0`（native，如 SATA DEVSLP）+ `HOSTSW_OWN bit4=0` → 支持“固件自用/无 ACPI 消费者”；
     - `GPIROUTSMI=1` → 该 pad 还路由到 SMI，EC/BIOS 可能是源；
     - `GPIORXSTATE` 与 STS bit4 对比（仅在 `PMODE=0` 且 RX 未 disable 时有意义）：RXSTATE=1（active-low 时表示未断言）但 STS=1 → **陈旧锁存**；RXSTATE=0 → pin 仍在断言。

3. **对 Linux 的 GPIO 所有权/IRQ 做交叉核对（只读 sysfs/debugfs）**
   - `gpioinfo` / `/sys/kernel/debug/gpio` 中 324、336 是否被 `i2c-hid`（06CB:CE46）、`hci_uart`/`btusb`、指纹驱动 request；
   - `/sys/kernel/debug/pinctrl/*/pinmux-pins` 中 pin 230（GPP_E_4）/242（GPP_E_16）的 owner；
   - `IRQ 44`（触控板）与 GPIO 控制器的 IRQ 14 的计数。
   若 324 被触控板 request，则 `GPDI=g14p4` 基本成立；若无人 request 且 `HOSTSW_OWN=0`，更像指纹/固件自用。

4. **比较“实时 pin 电平”与“锁存 STS”（只读、可重复）**
   连续采样 `PADCFG0.GPIORXSTATE`（0xFD6A0AB0 bit1）与 `GPI_GPE_STS` bit4（0xFD6A014C），至少 10 s：
   - RXSTATE 恒定 1、STS 恒定 1 → 陈旧锁存（一次事件后无人清）；
   - RXSTATE 在 0/1 间变化、STS 恒 1 → pin 仍在活动/持续断言；
   - 两者都恒定 0/1 但 STS 偶发清零 → 有别的清位路径（目前未发现）。
   这一步决定 `CAGS`-only 是否可能足够，还是必须 `GEN0`。

5. **macOS 控制实验阶梯（需用户授权；T2 不写寄存器，T3/T4 需写授权）**
   - **T2（控制）**：保留 #20/#21，新增只复刻 OEM 链的 `_L6F` 包装器（`AL6F` + `CPRT` 门控的 `P0L6..P3L6`），**不加 GEN0/CAGS**。预期 `gpe6F` 回到 ~300+/s；若不复现，说明源不走 0x6F handler，停止。
   - **T3（CAGS-only）**：包装器末尾加 `CAGS(0x000E0004)`。若风暴停止 → STS 是陈旧锁存、pin 已空闲；若仍 352/s → pin 仍在断言，进入 T4。
   - **T4（GEN0+CAGS）**：末尾改为 `GEN0(0x000E0004)` → `CAGS(0x000E0004)`。预期 `GEN 0x00010010→0x00010000`、`STS 0x14→0x04`、`gpe6F` ≤1/s。
   - 这样能把“handler 缺失”“陈旧锁存”“持续源”三种情况分开，而不是一次性归因。

---

## 12. 引用与交叉核对

- 本地 ACPI：`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`、`SSDT-2.dsl`、`SSDT-5.dsl`、`SSDT-1..11.dsl`、`FACP-1.dsl`。
- 手机端：`<SD_VOLUME>/gpe-diag/thunder-research/acpi/DSDT.dsl`、`SSDT2.dsl`、`SSDT5.dsl`（同 AML；`_L6F` 在 28728，`GGPE/CAGS/ISME` 在 10431/10791/10820）。
- E2/E3：`E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/gpeA.log:100`、`gpe-results/A-inserted/e3.json`、`compare_A_vs_B.txt`、`E2E3_SUMMARY.md:36-50`。
- 动态表：`<SD_VOLUME>/gpe-diag/thunder-research/raw/acpi/tables/dynamic/SSDT12..SSDT19`（`PmRef` CPU PM；已用 `iasl` 反编译核对，无 GPE/GPIO）。
- macOS config：`Backups/stable-hardmask-20261127-1938/OC/config.plist`（SHA256 `469ccc87…`），Patch #16–#21。
- 语义参考（公开 Intel 参考 AML）：`Silicon/Intel/LewisburgPkg/AcpiTables/Dsdt/GpioLib.asl`
  （`GGPE`：2-tier → 0x6F；`GPES = STS & GEN`；`CAGS` 清 2-tier STS；`SHPO` 写 `HOSTSW_OWN`；`UGP1` 的 `GENX` 在 `+0x20`）。
  URL: `https://raw.githubusercontent.com/andreiw/lampone-edk2-platforms/master/Silicon/Intel/LewisburgPkg/AcpiTables/Dsdt/GpioLib.asl`
- EDK2 TGL-LP GPIO 头文件（`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER = 0x6F`、`GPP_E` 偏移）：
  见 `A-gpio-mapping.md` §0/§2 的引用（`GpioPinsVer2Lp.h`/`GpioRegs.h`）。
- Linux 寄存器/pin 名：`drivers/pinctrl/intel/pinctrl-tigerlake.c`、`pinctrl-intel.h`/`.c`
  （`TGL_LP_HOSTSW_OWN=0x0b0`、`GPI_IS=0x100`、`GPI_IE=0x120`、`GPI_GPE_STS=0x140`、`GPI_GPE_EN=0x160`；`intel_gpio_irq_ack` 只写 `GPI_IS`）。
- ACPICA 派发/EN/STS 窗口：见 `C-interrupt-mechanism.md`（`acpi_ev_detect_gpe` → `acpi_ev_gpe_dispatch` → `acpi_ev_finish_gpe`；level GPE 的 PCH STS 清位与条件性 re-enable）。
- 同项目交叉核对：`E3B-INVESTIGATION/agents/A-gpio-mapping.md`（GPIO/2-tier 映射）、`D-gnvs-device-mapping.md`（GNVS/设备映射）、`E-repair-options.md`（B1/GEN0 设计）、`F-safety-validation.md`（写路径安全）。

---

*Agent B，2026-11-28。只读报告；未安装/未执行任何 GEN0/CAGS 写入。*

---

## 13. 结尾：给 Agent G 的 5 个判别性检查（摘要）

1. **GNVS 描述符**：读 `0x59AED465..0x59AED481`（先复核 GNVS base），把 `GFPS/GFPI/GBTK/GBTI/GPDI/GPLI` 与 `0x000E0004` / `0x000E0010` 比对；这一步区分 H1（触控/指纹/BT）与 H2（SATA/strap）。
2. **pad 配置**：读 `PADCFG0 @0xFD6A0AB0`（PMODE/RXEVCFG/GPIROUTSCI/SMI/RXSTATE）与 `HOSTSW_OWN @0xFD6A00BC`（bit4/bit16）；区分 GPIO IRQ、native SATA DEVSLP、ACPI-owned、SMI 路由。
3. **Linux 所有权**：`gpioinfo` 看 **line 324**、`pinmux-pins` 看 **pin 230**（不是 324）的 owner/consumer；确认是否被 i2c-hid / SPI / BT 驱动 request。
4. **锁存 vs 实时**：高频只读采样 `PADCFG0.GPIORXSTATE` 与 `GPI_GPE_STS` bit4，至少 10 s；恒定 1/1 → 陈旧锁存；0/1 变化 → pin 仍在断言。
5. **macOS 阶梯**：T2（仅 `AL6F` 包装器，预期复现）→ T3（+`CAGS(0x000E0004)`）→ T4（+`GEN0(0x000E0004)`）；T2 不需寄存器写，T3/T4 需单独授权与读回/回滚。
