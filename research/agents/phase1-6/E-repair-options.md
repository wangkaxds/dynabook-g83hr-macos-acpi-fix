# E3B Agent E — GPE 0x6F 修复方案设计（GPP_E_4 / GEN bit4）

> **只读设计报告。** 未写任何寄存器、未改 EFI/ACPI/BIOS、未重启、未运行 V8.90。
> 证据级别（与 `STATUS.md` 一致）：**L1** = 观测/实测（E2/E3、直接读数）；**L2** = 高置信推断（DSDT/AML + 上游源码交叉验证）；**L3** = 假设/未验证（板级网络、PMODE、写语义等）；**L4** = 已排除/不支持（TGL-H 映射、strict devmem 导致 `0xffffffff`、PSW2/RP08 作为当前源、SD 插入作为稳态源）。
> 来源根：E2/E3 = `<SD_VOLUME>/gpe-diag/e2e3-20261128-082059`；本地 ACPI = `Captures/SysReport-20261127-0451/ACPI/`；稳定 config = `Backups/stable-hardmask-20261127-1938/OC/config.plist`。

## 0. 结论（先看这里）

1. **E3 已否定现有 PSW2 设计。** PSW2（group `0x0C` / pin 4）`STS=0`、`GEN=0`、`ISME=0`；`SSDT-G83-GEN0.dsl:126` 的 `GEN0(\PSW2)` 不会产生任何效果。该文件不能安装。
2. **风暴源是 GPP_E_4 / gpio324。** group 14、dword 0、bit 4；`STS @0xFD6A014C = 0x00000014`，`GEN @0xFD6A016C = 0x00010010`。Linux pinctrl 同一 pin 的默认名为 **SATA_DEVSLP_0**；macOS PCI 列表无 `0:17.0` SATA 控制器（`Captures/SysReport-20261127-0451/PCI/PCIInfo.txt`），SATA 很可能在 BIOS 中被禁用。`[L1][L2]`
3. **推荐 B1（条件式精确修复）：** 保留 `_L6F`→`XL6F`，新增 `_L6F` 包装器复刻 OEM 链，最后 `GEN0(0x000E0004)` 只清 GEN bit4（`0x00010010`→`0x00010000`），保留 bit16。必须先做 **T1 的 GNVS/PADCFG 只读检查**：若 `GPDI/GBTI/GFPI` 等设备 IRQ 字段匹配 g14p4，B1 只抑制该设备的 GPE/wake，不一定破坏正常 GPIO 中断（`GPI_IS/GPI_IE`）；需验证驱动路径，再决定是否可接受。然后再做 T2 控制实验，T2 不复现风暴则停止。
4. **C 是当前安全基线。** `_L6F`→`XL6F` + `GGPE` 0x6F→0x69 已稳定；若目标只是稳定使用，C 已足够，不需要写寄存器。B1 的额外价值是消除固件误配置、恢复 0x6F 对其它 pad 的处理，而不是额外功耗收益。
5. **A 不作为写方案。** GPP_E_4 的板级网络/BIOS 初始化没有厂商文档；PADCFG/trigger 改写风险高、可能被锁、可能破坏 SATA DEVSLP。A 只做只读调查（GNVS/PADCFG/route/SATA presence），用于确认 B 的功能影响。

---

## 1. 证据基线

### 1.1 风暴与 SD 卡无关

| 事实 | 值 | 来源 | 级别 |
|---|---|---|---|
| E2 三相稳态 `gpe6F` | 352.4/s（插入/拔出/插回 完全相同） | `E2E3_SUMMARY.md:12-21`；`gpe-results/A-inserted/summary.txt:6-18` | L1 |
| 拔 SD 卡后 | 风暴无变化 | `E2E3_SUMMARY.md:20` | L1 |
| SCI 总量 | 372.1/s；0x6F 占 ~94.6% | `summary.txt:32-44` | L1 |
| macOS 硬屏蔽基线 | SCI ~24–29/s（0x6E） | `FIX-DESIGN-GPE-0X6F.md:143` | L1（历史实测） |

E2 拔卡后风暴无变化；E3 `PSW2` STS/GEN=0/ISME=0。两者一起排除 PSW2 作为当前断言源；但 E2 单独不能排除读卡器控制器的 GPE enable 引用（Agent G 的保留）。E3 进一步排除了 `AL6F` 的 4 个 pad（PSWP/WLWK/WWKP/PSW2），它们的 `ISME=0`（`e3.txt:47-50`），且 `CPRT=0`（`e3.txt:39`）。

### 1.2 pad 身份：GPP_E_4 = gpio324 = SATA_DEVSLP_0

- E3：`group=14 dword=0 bit=4 pin=4 gpio=324`；`STS@0xfd6a014c=0x14`、`GEN@0xfd6a016c=0x10010`（`gpe-results/A-inserted/e3.txt:73,126-127`）。
- DSDT `GNUM(pad) = GINF(group,6) + pin`（`DSDT.dsl:10408-10413`）。GPCL[14][6] = `0x0140` = 320（`DSDT.dsl:10097-10106`），+4 = **324**。
- Linux pinctrl TGL-LP：GPP_E pins 226–250，`gpio_base=320`；pin 230 = GPP_E_4 = `SATA_DEVSLP_0`；320+4 = **324**（`drivers/pinctrl/intel/pinctrl-tigerlake.c`，GPP_E 段与 `INTEL_GPP(3, 226, 250, 320)`）。
- 两条独立路径（ACPI `GNUM` 与 Linux `gpio_base`）都得到 324，`gpio324` 不是任意编号，而是 **GPP_E_4** 的 ACPI/Linux GPIO 编号。`[L1][L2]`

### 1.3 地址与位（三路交叉验证）

| 项 | 值 | 依据 |
|---|---|---|
| pad 编码 | `0x000E0004` | (14 << 16) + 4 |
| `GADR(14,5)` | `0xFD6A014C` | LPCB + GPCL[14][0] + GPCL[14][5] = `0xFD000000` + `0x006A0000` + `0x014C` |
| `GPI_GPE_STS` | `0xFD6A014C` | DSDT `GADR(group,5)+dword*4`（`DSDT.dsl:10401-10406`） |
| `GPI_GPE_EN` | `0xFD6A016C` | STS + `0x20`（`DSDT.dsl:10837-10847`） |
| bit / mask | 4 / `0x10` | `pin & 0x1F` |
| 观测 pre | `0x00010010` | bit4（gpio324）+ bit16（gpio336） |
| 期望 post | `0x00010000` | 只清 bit4，保留 bit16 |

Coreboot TGL-LP 的寄存器偏移独立印证：`GPI_GPE_STS_0=0x140`、`GPI_GPE_EN_0=0x160`；GPP_E 是 community 2 的第 4 个 group（index 3），所以 `0x140+3*4=0x14C`、`0x160+3*4=0x16C`。`[L2]`

> **0x6F 是 2-tier 主 GPE，不只属于 GPP_E。** EDK2 TGL 定义 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER = 0x6F`：所有不在 3 个 direct `(GEI,GED)` 表里的 group 都共享 0x6F。GPP_E 是其中之一。因此 B1 只清 GPP_E_4 的 GEN，**前提是其它 2-tier pad 没有 `STS&GEN=1`**。E3 的 18 组扫描只发现 GPP_E_4（见 §1.4），但 T1 仍要复核这一点。`[L2]`

### 1.4 固件处理链的缺口

- `_L6F` 调用 `AL6F`，并在 `CPRT=1` 时调用 `P0L6..P3L6`（`DSDT.dsl:28729-28770`）。
- `AL6F` 只处理 PSWP/WLWK/WWKP/PSW2（`SSDT-5.dsl:2905-2946`）。
- E3：`CPRT=0`；8 个 pad 全部 `ISME=0`（`e3.txt:47-54,39`）。`_L6F` 对 group14 **完全无感**。
- `GGPE` 对非 direct pad 返回 `0x6F`（`DSDT.dsl:10431-10464`）；group14 不命中 `GEI/GED = [2,3,5]/[0,0,0]`，所以走 0x6F。
- `ISME` 要求 `STS & GEN` 同时为 1；`CAGS` 只清 `STS`（RW1C），**OEM 链（AL6F/P*L6/CAGS/ISME）没有写 GEN**（`DSDT.dsl:10791-10848`；本报告未发现其它 AML 写 GEN）。pad 是持续电平，`STS` 清完立刻重置 → 352/s。Agent C 的 374 样本里 `EN=1/STS=0` 为 **0%**（`STS=1` 占 96.3%），支持持续电平而非脉冲串。`[L1]`
- 没有 `_PRW` 使用者引用 GPP_E_4；`GGPE` 的使用者只有 RP01/03/04/05/08/09/21，经 4 个 GNVS pad（`DSDT.dsl:8513-8597`）；`MERGE-GPE-AUDIT.md:47` 也记录了 0x6F 无静态 `_PRW` 使用者。`[L2]`

### 1.5 现有 PSW2 设计为何失效

- `SSDT-G83-GEN0.dsl:126`：`\_SB.GEN0 (\PSW2)`。
- PSW2 = `0x090C0004` → group `0x0C` / pin 4；E3 `STS=0`、`GEN=0`、`ISME=0`（`e3.txt` 的 PSW2 段）。
- `compare_A_vs_B.txt` 的 verdict：**“PSW2 is not asserting in A”**。
- 对已经为 0 的 GEN 位做清位是 no-op；风暴继续。必须把目标改成 `0x000E0004`，旧 AML 不得安装。

### 1.6 已排除（L4）

- **TGL-H 映射**：`PCHS=2` 选 `GPCL`（18 groups），不是 `GPCH`（PCH-H 19 groups）；`0x006A0000`/GPP_E 的映射是 LP 分支（Agent A）。
- **strict devmem 导致 `0xffffffff`**：Linux `read_mem()`/`mmap_mem()` 返回 `-EPERM`，不会返回全 1（Agent A）。
- **PSW2/RP08 是当前源**：E3 `ISME=0`、STS=GEN=0；E2 拔 SD 卡无变化。
- **SD 插入是稳态源**：E2 插入/拔出/插回三相 352/s 相同。
- **GPP_E_4 有 ACPI `_PRW` 消费者**：`GGPE` 使用者只有 4 个 GNVS pad；`MERGE-GPE-AUDIT.md:47` 记录 0x6F 无静态 `_PRW` 使用者。

---

## 2. 方案 A：真根因修复

### 2.1 需要回答的 6 个子问题

| 子问题 | 现状 | 需要的证据 | 可行性 |
|---|---|---|---|
| **A1 错误初始化**：BIOS 为什么把 GPP_E_4 的 GEN 置 1？ | 未知；GEN=`0x10010` | BIOS setup 变量、SPI dump、SATA DEVSLP policy | 低（无 BIOS 源/SPI dump） |
| **A2 pad 功能/方向/上下拉** | 未知 | `PADCFG_DW0 @0xFD6A0AB0`（PMODE、RX/TX disable、pull） | 高（只读） |
| **A3 trigger/polarity** | 未知 | PADCFG_DW0 bit23（RX invert）、bits25-26（trigger）、bit1（RX state） | 高（只读） |
| **A4 中断路由** | 非 direct → 0x6F | PMC `GPIO_GPE_CFG @0xFE001920` | 中（只读） |
| **A5 缺失 AML 分支** | `_L6F` 不处理 group14 | 已确认；加 `CAGS(0x000E0004)` 是否足够？ | 高（但 steady level 不够） |
| **A6 SATA DEVSLP/strap/board device** | Linux pin 名 `SATA_DEVSLP_0`；静态 DSDT 未见 pin324 引用；GNVS `GPDI/GBTI/GFPI/GFPS/GBTK/GPLI/WBBR` 未读 | GNVS `0x465..0x480`、PADCFG、`SPPR`/lspci、schematic | 中（GNVS 只读可判设备 IRQ） |

### 2.2 各子问题的判断

**A1 — 错误初始化。** BIOS 很可能为 SATA port 0 的 DEVSLP 保留了 GEN 使能；本机内部盘是 NVMe（E2 summary:7），macOS PCI 列表没有 `0:17.0` SATA 控制器（`Captures/SysReport-20261127-0451/PCI/PCIInfo.txt`），SATA 很可能在 BIOS 中被禁用；一个被禁用的 SATA 控制器不会主动驱动 `SATA_DEVSLP0`。若 pad 浮空/被 strap 到高电平，level GPE 就会持续断言。E3 全表只有 group14 的 GEN 非零（bit4/bit16），其余 17 组全 0；这种精确配置只能来自固件侧 wake 表（BIOS/FSP/ME/SMM），不是随机默认值（Agent B）。没有 BIOS 源，无法在固件层修正；只能在 ACPI 层关掉这个 GPE（B）。`[L2][L3]`

**A2 — pad 配置。** `PADCFG_DW0` 在 `GADR(14,2) + pin*0x10` = `0xFD6A0A70 + 0x40` = **`0xFD6A0AB0`**（DW1=`0xAB4`）。Coreboot 的位定义（`src/soc/intel/common/block/include/intelblocks/gpio_defs.h`）：
- bit0 TX state、bit1 RX state；
- bit8 TX disable、bit9 RX disable；
- bits10+ PMODE（0=GPIO，1..=native function）；
- bits17-20 route（bit17 NMI、bit18 SMI、bit19 SCI、bit20 IOAPIC）；
- bit23 RX polarity invert；
- bits25-26 trigger（level/edge）。

读回可以回答：pad 是 native SATA_DEVSLP 还是 GPIO；RX 是否启用；pull 是什么；route 是否是 SCI；trigger 是 level 还是 edge；RX state 是高/低/翻转。`[L2]`（位定义来自 coreboot 公开头文件；实际读数尚未取得。）

**A3 — trigger/polarity。** `_L6F` 是 `_Lxx`（level-triggered）命名，PCH GPE 0x6F 是 level。若 PADCFG 也是 level + active-high，且 RX state 恒为 1，则持续高电平就是风暴的直接原因；此时**只加 AML handler 清 STS 不够**，因为 level 会立刻重新置位。若 trigger 是 edge，持续电平不会产生 352/s（除非源在快速翻转），所以当前更像 level/静态高。`[L2][L3]`

**A4 — 路由。** `GPIO_GPE_CFG`（PMC offset `0x1920`，base `0xFE000000`）用 4-bit 字段把 GPE DW 映射到 GPIO group；LP 的 `PMC_GPP_E=0xC`（coreboot `tigerlake/include/soc/pmc.h`）。读 `0xFE001920` 可以确认 GPP_E 被分配到哪个 GPE DW，并与观测到的 0x6F 交叉核对。精确的 bit→GPE 映射需要 datasheet；E3 的 352/s `gpe6F` 是当前最强证据。`[L2][L3]`

**A5 — 缺失 AML 分支。** 在 `_L6F` 里加 `CAGS(0x000E0004)` 会清 GPIO STS bit4，但 pad 是持续电平，清完立刻重新置位 → 仍然是 352/s。只有 edge/瞬态源才适合“handler 清 STS”。所以 A5 单独不是修复；它必须和“改 pad 配置/trigger”或“清 GEN”配合。

**A6 — SATA DEVSLP/strap/board device（含 GNVS 设备映射）。** `SATA_DEVSLP_0` 是 Intel 的默认 pin function 名，不等于本机 board net。DSDT 的静态 `GpioInt/GpioIo` 资源列表没有出现 pin324（但很多模板的 pin list 是 `0x0000`，运行时才填充，所以这不是绝对证明）；也没有 `_PRW` 使用 `GGPE(0x000E0004)`（`GGPE` 使用者只有 4 个 GNVS pad）。ACPI 侧没有**字面**消费者，但**运行时 GNVS 可能间接引用**：

- **GNVS 设备候选（Agent D）**：`GPDI`（触控板 IRQ，Level/ActiveLow/ExclusiveAndWake）、`GFPI`（指纹 IRQ，Level/ActiveLow/ExclusiveAndWake）、`GFPS`（指纹 power/reset，输出）、`GBTI`（蓝牙 IRQ/wake，Edge/ActiveLow/ExclusiveAndWake）、`GBTK`（蓝牙 kill，输出）、`GPLI`（TrackPoint IRQ）、`WBBR`（未被引用）。这些字段在 GNVS `0x465..0x480`（`DSDT.dsl:1055-1060,2036`），均为 32-bit LE，**E3 没有读**。ACPI 资源用 `GNUM(GPDI)` 等，不是字面 `0x000E0004`；运行时值可能带 `0x09` tag，比较时用 `(v & 0x00FFFFFF) == 0x000E0004`。
- **为什么重要**：E3 的 GNVS `0x97A` 是 `GPLR=0x090E0006`（g14p6，GPP_E_6；`e3.txt:90`），SSDT-5 把它用作 TrackPoint 的 reset/power GPIO（Agent D/B），说明 **GPP_E 本来就是本机设备 GPIO 在用的一组 pad**；`GPDI=g14p4` 是合理候选。若 `GPDI/GBTI/GFPI` 匹配，g14p4 就是设备 IRQ，而不是未使用的 SATA strap；清 GEN 关闭该设备的 **GPE/wake**，正常 GPIO 中断（`GPI_IS/GPI_IE`）通常不受影响，但若驱动依赖 GPE 则可能功能回归（Agent B）。
- **判定顺序（Agent D）**：GPDI（首要）→ GBTI（次要）→ GFPI（中等）→ GPLI（非 wake，次要）→ 若都不匹配，SATA DEVSLP/strap 升级为首选。
- **即使匹配设备 IRQ，GPE STS 仍可能锁存**：设备的 `_INI` 只做 `SHPO`/PADCFG 配置，不清 `GPI_GPE_STS`；正常 GPIO 中断 ack 走 `GPI_IS`（0x100），不是 `GPI_GPE_STS`（0x140）（Agent B）。所以“设备 IRQ 正常”与“GPE STS 持续置位”可以同时成立，这正是风暴的机制。
- 其他可能：未使用的 SATA port 0 DEVSLP strap；SATA controller 在运行时驱动的 DEVSLP（若 port 存在）；板级其他信号（需要 schematic）。

**结论**：A6 的身份未定；B1 的功能影响完全取决于 GNVS/PADCFG 读数。**在 T1 读出 GNVS 之前，不能把 B1 当作“只丢 wake”的低风险修复**。若匹配活动设备 IRQ，B1 只是抑制该设备的 **GPE/wake**；正常 GPIO 中断（`GPI_IS/GPI_IE`）可能不受影响（Agent B）。是否可接受取决于该设备的 wake 需求；若驱动依赖 GPE，回到 A。`[L2][L3]`

### 2.3 A 的可行性结论

- **诊断**：可做到中等置信度（GNVS 设备归属 + PADCFG/route/SATA presence）；GNVS 读数可以把“设备 IRQ”与“未用 SATA strap”分开，但仍不能证明板级网络。
- **安全修复**：**不可行**。PADCFG/trigger 写入可能被 `PADCFGLOCK`/P2SB 锁；改错 PMODE/pull 可能破坏 SATA DEVSLP 或板级信号；改 trigger 可能引入误唤醒。没有 schematic/BIOS 源，无法保证。
- **固件修复**：不可行（无 BIOS 源、无 SPI dump；V8.90 未取得 DSDT，`FIX-DESIGN-GPE-0X6F.md:197-202`）。
- **可执行子集**：把“被错误使能的 GPE”关掉，即 **B**。A 的只读调查用于确认 B 的功能影响，不进入写阶段。

---

## 3. 方案 B：精确 GEN 屏蔽

### 3.1 B1：wrapper + `GEN0(0x000E0004)`

保留 patch #21 `_L6F`→`XL6F`；新增 `_L6F` 包装器（复刻 `AL6F` + `CPRT` 门控的 `P0L6..P3L6`），最后调用 `GEN0(0x000E0004)`。**B1 的最小部署保留 patch #20（`GGPE` 0x6F→0x69）不变**，把它当控制变量；B1 稳定后，若要恢复 OEM `_PRW` 路由，再单独测试移除 #20。与现有 `Sources/ACPI/SSDT-G83-GEN0.dsl` 的差异：

1. `:126` 的 `\_SB.GEN0 (\PSW2)` → `\_SB.GEN0 (0x000E0004)`。
2. `GEN0` 增加目标 pad 断言、`0xFFFFFFFF`/0 保护、严格 pre/post 值、32-bit `DWordAcc`、读回/恢复。
3. 不新增 `AL6F` 重命名；`CondRefOf` 保留。

**建议的 `GEN0`（比现有设计更严格，不盲写）：**

```asl
Method (GEN0, 1, Serialized)
{
    /* Only the E3-confirmed pad; refuse any other call. */
    If (LNotEqual (Arg0, 0x000E0004)) { Return (Zero) }

    Store (\_SB.GGRP (Arg0), Local0)            // 14
    Store (\_SB.GNMB (Arg0), Local1)            // 4
    Store (ShiftRight (Local1, 0x05), Local4)   // 0
    Store (\_SB.GADR (Local0, 0x05), Local3)    // 0xFD6A014C

    If (LNotEqual (And (Local3, 0xFFFF), 0xFFFF))
    {
        OperationRegion (GPPX, SystemMemory,
            Add (Local3, Multiply (Local4, 0x04)), 0x24)
        Field (GPPX, DWordAcc, NoLock, Preserve)
        {
            STSX,   32,
            Offset (0x20),
            GENX,   32
        }

        Store (GENX, Local5)
        /* Already fixed: nothing to do. */
        If (LEqual (Local5, 0x00010000)) { Return (Zero) }
        /* Unexpected state (0xFFFFFFFF, 0, or other bits): do not blind-write. */
        If (LNotEqual (Local5, 0x00010010)) { Return (Zero) }

        Store (And (Local5, 0xFFFFFFEF), Local6)  // clear bit4, keep bit16
        Store (Local6, GENX)
        If (LNotEqual (GENX, Local6))
        {
            Store (Local5, GENX)                  // restore if the write did not take
        }
    }
    Return (Zero)
}
```

> 关键：**只接受 E3 观测到的 `0x00010010`**。任何其它值（包括 `0xFFFFFFFF`、`0`、多了别的 GEN 位）都直接返回，不写。这是对“读回 bogus 导致误写”的硬保护。
>
> 注：`Store (Local5, GENX)` 的恢复路径假设 `GPI_GPE_EN` 是普通 RW。若实测读回表明它是 RW1C，“写回原值”会再次清位，不能恢复；此时不要用 AML 恢复，直接重启让 BIOS 恢复默认值。Coreboot 的 `pcr_or32` 强烈指向 RW，但在首次写之前仍要用 no-op write/readback 或 datasheet 确认。
>
> 可选：在 `GEN0` 后追加一次 `\_SB.CAGS(0x000E0004)`，清 GPIO STS bit4（W1C）。它不是 B1 的核心（GEN 已经 gate 住转发），只在 T3 显示 GEN=0 但 PMC STS 粘滞时加；`CAGS` 是另一笔 GPIO STS 写，需单独授权。

### 3.2 GEN 的语义：只关 GPE/SCI，不改 pad 功能

- Coreboot TGL-LP：`GPI_GPE_STS_0=0x140`、`GPI_GPE_EN_0=0x160`、`GPI_SMI_EN_0=0x1A0`、`PAD_CFG_BASE=0x700`（`tigerlake/include/soc/gpio_defs.h:287-296`）。`GPI_GPE_EN` 是 GPE enable；`PADCFG` 管功能/pull/route/trigger；`GPI_SMI_EN` 是独立 SMI 路径；正常 GPIO 中断走 `GPI_IS=0x100`/`GPI_IE=0x120`，又是另一套寄存器（Agent B）。
- Coreboot `gpi_enable_gpe()` 只在 `PAD_CFG0_ROUTE_SCI` 置位时写 `GPE_EN`，并用 `pcr_or32` 置位（1=enable）。这强烈表明 `GPI_GPE_EN` 是普通 RW 位，而不是 RW1C；最终仍以实测读回为准。`[L2]`
- 因此清 GEN bit4 **只关闭该 pad 对 GPE 0x6F/SCI 的贡献**；不改变 PMODE、pull、RX/TX，也不改变 SATA controller 的 DEVSLP 信号。换句话说：**PMODE 决定 pad 是 SATA_DEVSLP 还是 GPIO；GEN 只决定这个 pad 的 GPE 是否向 PMC 报告**。清 GEN 不会把 pad 从 SATA 模式切到 GPIO，也不会关掉 SATA controller 的 DEVSLP 驱动。`[L2][L3]`
- 它**不清** `GPI_GPE_STS`；STS 可能仍为 `0x14`。若 PMC GPE STS（`0x186D` bit7）是粘滞的，可能仍为 1；T3 要测 `gpe6F` 是否真的停。若不停，才考虑一次性 RW1C `0x186D` bit7（诊断，不是首选）。

### 3.3 会失去什么

- **该 pad 的 GPE/wake 事件。** 若 GPP_E_4 是未使用的 SATA DEVSLP strap，无功能损失；若是 wake 源，失去该 wake。
- **若 g14p4 是设备 IRQ（`GPDI`/`GBTI`/`GFPI`）**：清 GEN 关闭的是 **GPE/wake** 路径；正常 GPIO 中断走 `GPI_IS/GPI_IE`（`0x100/0x120`），与 `GPI_GPE_EN`（`0x160`）是两套寄存器（Agent B），**通常不受 GEN 影响**。若 OS 驱动依赖 GPE 而不是 GPIO IRQ，则可能功能回归；需在 T1 后验证驱动路径。
- **数据路径不变**：SATA/SD 读写、DEVSLP 控制由 PADCFG/SATA controller 决定，不由 GEN 决定。但“数据路径不变”不等于“设备功能不变”——若驱动依赖 GPE 而不是 GPIO IRQ，设备中断/唤醒仍可能受影响。
- **bit16 = GPP_E_16 = gpio336 = ISH_GP_7**：`GEN=1`、`STS=0`，保留。若它是 ISH wake 源，清掉会丢 wake；本设计不动它。
- **bit2 = GPP_E_2 = gpio322 = SPI1_IO_3**：`STS=1`、`GEN=0`，status-only；不影响。
- 相对 C：B1 **范围更窄**（只丢 GPP_E_4 的 GPE，而不是整个 0x6F）；并且 wrapper 恢复 `AL6F` 对 PSWP/WLWK/WWKP/PSW2 的处理（如果它们以后断言）。但 OS 层 `_PRW` 补丁（#20/RPWAKE）仍可能抑制实际 wake，所以这是“恢复硬件 GPE 处理”，不等于“恢复所有 wake”。
- **务实角度**：C 已经在稳定使用，说明当前 macOS 配置下 0x6F wake（包括 GPP_E_4 的 GPE/wake）不是必需的；B1 的 wake 损失是 C 的子集，且保留了其它 0x6F pad 的处理。这是 B1 相对 C 的主要优势。

### 3.4 持久性、风险、守卫

- **持久性**：SSDT/rename patch 跨重启持久；GEN 是运行时寄存器，S3 可能被 BIOS 恢复。wrapper 在第一次 `_L6F` 时重新清；若恢复后 0x6F 未被 enable，则不会触发，需 `_WAK` hook（不在 B1 最小范围）。
- **风险**：
  1. GEN 写被锁/写失败 → 读回仍是 `0x00010010`，wrapper 每次 `_L6F` 重试，风暴继续；
  2. `0xFFFFFFFF` 读回导致误写（本设计严格拒绝）；
  3. 重新启用 0x6F 后若 GEN 清失败 → 风暴至少和裸固件一样；
  4. PADCFG/GPIO ownership 冲突（macOS AppleGPIO / Linux pinctrl）。
- **守卫**：只接受 `0x00010010`（pre）或 `0x00010000`（post）；0/`0xFFFFFFFF`/其它值一律不动；32-bit `DWordAcc`；写后读回；失败时**仅在确认 RW 时**恢复原值（若为 RW1C 则重启）；T2 控制实验先行。

### 3.5 B2 变体（低风险预检）

保留硬屏蔽 C；新增一个 `_INI`（或 `_WAK`）方法，调用 `GEN0(0x000E0004)` 一次；**不定义 `_L6F`**。目的：在 0x6F 仍被硬屏蔽的情况下验证 GEN 写入/读回，不引入风暴风险。局限：不能证明“去掉硬屏蔽后风暴消失”；它是 T3 之前的写路径 gate，不是最终功能修复。

---

## 4. 方案 C：全局硬屏蔽

- **当前基线**：`_L6F`→`XL6F`（patch #21）+ `GGPE` 0x6F→0x69（patch #20）；config SHA `469ccc87…`；SCI ~24–29/s。
- **机制**：移除 `_L6F` handler，ACPICA 不再有 OEM `_L6F` 可调用；观测上 0x6F 不再产生 SCI（具体是 disable 还是 default handler 由 ACPICA 决定）。0x6F 的 GPIO GEN/STS 仍在硬件中（`GEN=0x10010`、`STS=0x14`）。`[L1][L2]`
- **持久性**：ACPI patch 跨重启/S3 持久；无运行时状态。若任何代码重新 enable 0x6F，风暴可回来——C 不是源头修复。
- **功能影响**：**所有** 0x6F 事件丢失（PSWP/WLWK/WWKP/PSW2 + 未来设备）；SD wake 已丢失；RP03/04/05/08 的 `_PRW` 被 #20 改到 0x69，`_L69` 处理 TRP，不处理这些 RP，依赖现有 RPWAKE/PWRWAKE SSDT 的补偿（本报告未展开）。
- **兼容性**：macOS/OpenCore 配置 only；裸 Linux（E2/E3）仍 352/s；用 OpenCore 打补丁启动 Linux 理论可行但未测试；BIOS 更新可能使 byte patch 失效。
- **维护**：代码少，概念债高；每次 BIOS 更新要复核 patch 字节和 GGPE 语义。
- **历史**：`SSDT-G83-GPEMASK`（`_INI` 清 `0x187D` bit7）、`SSDT-G83-L6FMASK`（清 `0x187D` bit7）和 `SSDT-G83-L6FHPME`（清 HPME）都是早期尝试，稳定 config 已禁用；它们没有针对 GPIO group14。C 是“整体静音”，B1 是“只关错的那一位”。

---

## 5. 对比表

| 维度 | A. 真根因修复 | B. 精确 GEN 屏蔽（B1） | C. 全局硬屏蔽 |
|---|---|---|---|
| **核心动作** | 改 PADCFG/trigger/polarity/route 或固件初始化 | 保留 rename，wrapper + `GEN0(0x000E0004)` 清 bit4 | 保留 `_L6F`→XL6F + `GGPE` 0x6F→0x69 |
| **针对已证实源** | 是 | 是 | 否（整个 0x6F） |
| **无厂商文档可行性** | 低 | 中–高（需一次寄存器写） | 高（已稳定） |
| **数据功能影响** | 不确定（可能改 SATA/板级信号） | 若未用 SATA strap：无；若设备 IRQ：可能丢 GPE/wake，正常 GPIO IRQ 通常不受影响（需 T1 验证） | 所有 0x6F 事件丢失 |
| **睡眠/唤醒影响** | 不确定 | 若未用 SATA strap：只丢该 pad wake；若设备 IRQ：可能丢该设备 GPE/wake，正常中断可能不变（需 T1）；4 个 OEM pad 的处理恢复（OS `_PRW` 补丁仍可能抑制实际 wake） | 失去所有 0x6F wake |
| **CPU/功耗收益** | 与 B/C 同（风暴停止；pad 漏电/误唤醒的额外影响未知） | 与 C 同；无额外收益 | 已实现（SCI 24–29/s） |
| **重启持久** | 取决于实现 | SSDT 持久；GEN 运行时 | 持久 |
| **S3 持久** | 不确定 | 可能被 BIOS 恢复；wrapper 自愈 | 持久 |
| **兼容性** | 板/BIOS 特定 | macOS + ACPI overlay；Linux 同 overlay 未测试；BIOS 更新需复核 | macOS/OpenCore only；裸 Linux 仍风暴 |
| **可逆性** | 低–中 | 高（删 SSDT + reboot） | 高 |
| **风险** | 高（改错 pad/锁） | 中–高（写失败/锁定/风暴；若设备 IRQ 且依赖 GPE 则功能回归） | 低（但隐藏问题） |
| **维护成本** | 高 | 中 | 低代码/高概念债 |
| **推荐** | 仅只读调查 | **推荐（条件满足）** | **保底/当前基线** |

> 不要用 352/s 直接推算 CPU% 或瓦数；352/s 是 ACPICA 异步电平 GPE 循环的调度速率，不是硬件周期。功耗收益要用 mask/unmask A/B 或 dispatch µs/cycles 实测（Agent F）。

---

## 6. 地址区域 caveat

### 6.1 两个 region 不是同一个

- **LPCB PNP0C02**：`0xFD000000–0xFD68FFFF`（`PRRE._CRS` 的 `SBR0`，length `0x00690000`；`DSDT.dsl:11731-11739`）。这是 LPC/eSPI/P2SB 侧保留区。
- **GPI0 `_CRS` LP 分支**：`0xFD6E0000`、`0xFD6D0000`、`0xFD6A0000`、`0xFD690000` 各 64KB（`DSDT.dsl:22259-22292`）。目标 `0xFD6A014C` 在 **GPI0 的 `0xFD6A0000–0xFD6AFFFF`** 内，不在 LPCB 区内。
- 所以“`0xFD6A0000` 在 PNP region 之外”**不等于**“没有 ACPI region”；GPI0 自己声明了它。`[L1][L2]`
- `/proc/iomem` 显示 `INT34C5:00 [0xfd6a0000-0xfd6affff]`，Linux pinctrl 已认领；这是运行时所有权证据（`e3.json` 的 `region` 字段）。`[L1]`

### 6.2 `0xFFFFFFFF` 的含义

- E3 的 mmap 读路径（`tools/gpe_e3_probe.py:139-201`，`/dev/mem` `O_RDONLY` + `PROT_READ`）在 `0x14C/0x16C` 返回 `0x14/0x10010`；早期“直接 `/dev/mem` 读该窗口返回 `0xffffffff`”不能作为寄存器值。
- `0xFFFFFFFF` 更可能是：地址算错（重复加 community base/漏加 `LPCB`/offset 错）、读到了被 hide 的 P2SB PCI config space（`0:31.1`，config 读返回全 1）、或读了另一个地址空间/未初始化缓冲。**strict devmem 不是原因**：Linux `read_mem()`/`mmap_mem()` 在权限失败时返回 `-EPERM`，不会返回全 1（Agent A 已列为 L4 排除）。它是“无效读”哨兵，不是“全 1 寄存器”。`[L3]`
- **写前要求**：同一地址至少 3 次、间隔 1s、两条独立路径（E3 mmap + ACPI OperationRegion/OS GPIO）；任何一次 `0xFFFFFFFF` → 停止。`[L1]`

### 6.3 P2SB/GPIO lock 与写语义

- P2SB 在 `0xFD000000`；GPIO community 是独立 MMIO。`PADCFGLOCK` 在 community+`0x080`+group*8（GPP_E group index 3 → **`0xFD6A0098`**），`PADCFGLOCKTX` +4（`0xFD6A009C`）；`HOSTSW_OWN` 在 +`0xB0`+group*4（→ **`0xFD6A00BC`**）。`[L2]`
- `GPI_GPE_EN` 的 coreboot 用法指向 **RW、1=enable**（`pcr_or32` 置位，清位用 RMW），不要假设它是 RW1C；最终以 no-op write/readback 或 datasheet 为准。`[L2]`
- 写宽度：32-bit `DWordAcc`；byte/word 访问可能不被支持或有不同语义。
- E3 的 `check_addr()` 只校验**起始地址**，不能原样用于写路径；写路径必须校验完整范围/`GPI0._CRS`（Agent F）。
- 读回：写后立即读 + 1s 后读；期望 `0x00010000`；若仍是 `0x00010010`，写被锁/未生效 → 回退 C。

### 6.4 ACPI 路径

- OEM `CAGS` 已经通过 `OperationRegion(SystemMemory, GADR(group,5)+...)` 写 GPIO STS；在没有硬屏蔽的 OEM 路径下，macOS 会在 `AL6F` 处理 4 个 pad 时执行它。这说明 ACPI SystemMemory 路径到 `0xFD6Axxxx` 在架构上可行。`[L2]`（稳定 config 把 `_L6F` 改名后不执行 `AL6F`，所以这不是当前配置的运行时证据，而是 OEM 路径先例。）
- 但 OEM **从不写 GEN**；GEN 的写语义没有固件先例，必须用 no-op write/readback 验证。`[L3]`
- **写路径必须是 ACPI OperationRegion**（macOS 实际执行的路径）；`/dev/mem` 读数只能做旁证，不能作为唯一依据（Agent F）。

---

## 7. 最小可逆因果测试计划（设计，不执行）

### T0 — 基线（C）

- 配置：当前稳定 config（#20/#21），无 GEN0 SSDT。
- 测量 3×10s：`gpe6F`、`sci`、GPIO STS/GEN、PMC `0x186D/0x187D`、CPU idle/power。
- 期望：`gpe6F` ≤1/s；SCI 20–35/s；GEN=`0x10010`；STS=`0x14`。
- 目的：确认基线，记录回退点。

### T1 — 预检（默认只读；B2 是可选写）

- macOS 侧读数：建议在同一个 SSDT 里加一个**只读** `RGEN(0x000E0004)` 方法（返回 STS/GEN，不写），或用现有 E3 Linux 探针做交叉验证；不要用写操作读数。
- **读 GNVS `0x465..0x480`**（E3 base `0x59AED000` → 绝对 `0x59AED465..0x59AED480`；boot 后基址可能不同，先复核）：`GFPS/GFPI/GBTK/GBTI/GPDI/GPLI/WBBR`；用 `(v & 0x00FFFFFF) == 0x000E0004` 比较（值可能带 `0x09` tag）。若 `GPDI`（触控）/`GBTI`（蓝牙）/`GFPI`（指纹）匹配 → g14p4 是**设备 IRQ**；先评估该设备的正常功能与 wake 需求（正常 GPIO IRQ 可能不受影响），若不能接受丢 GPE/wake 则停止 B 回 A；若可接受再进入 T2。若全不匹配，SATA DEVSLP/strap 升级为首选。
- 读 `PADCFG_DW0/DW1`（`0xFD6A0AB0/0xAB4`）、`PADCFGLOCK`（`0xFD6A0098`）、`HOSTSW_OWN`（`0xFD6A00BC`）、PMC `GPIO_GPE_CFG`（`0xFE001920`）、`SPPR`/`lspci`。
- Linux 只读旁证：`/sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins` 看 **pin 230**、`gpioinfo` 看 **line 324** 的 owner。被 i2c-hid/spi/BT 驱动持有 → 设备 IRQ；无 owner → strap/native。
- 可选只读相关采样（1–2s，≥10kHz）：同时读 GPE0 STS `0x186D` bit7、GPIO GPE STS `0xFD6A014C` bit4、`PADCFG0.GPIORXSTATE`；若 pad 电平恒定而 GPE0 仍跳，源不是该 pad（Agent G 的 H3）。
- 可选 **B2 预检（更保守）**：保留硬屏蔽 C，先用 `_INI` 只清 GEN 并读回（见 §3.5）；确认写入/读回成功后，**重启让 BIOS 恢复 GEN**，再进入 T2/T3。这样即使写失败，0x6F 仍被 C 屏蔽。
- 目的：确认 pad 是 native SATA/GPIO/floating、设备 IRQ 还是 SATA strap、trigger/polarity、route、锁、SATA presence。
- 判据：若 GNVS 匹配活动设备 IRQ **且不能接受其 GPE/wake 损失**、PADCFG 读回 `0xFFFFFFFF`、或 route 不是 SCI → 停止/回 A；若可接受设备 IRQ 的 GPE/wake 损失，可进入 T2。

### T2 — 控制（wrapper **without** GEN0）

- 配置：保留 #20/#21；新增 `SSDT-G83-L6F-CTRL.aml`（与 B1 相同 wrapper，删除 `GEN0` 行）。
- 测量 3×10s；**时间盒 30s**；监控 CPU/温度。
- 期望：`gpe6F` ≥300/s，SCI ≥350/s，GEN=`0x10010`，STS=`0x14`。
- 判据：不复现 → **停止**；检查 `gpe69`/GGPE #20；不要进入 T3。

### T3 — 测试（wrapper **with** GEN0）

- 配置：T2 的 SSDT 换成含 `GEN0(0x000E0004)` 的版本。
- 测量：写后 0.1s/1s/10s 读 GEN；3×10s `gpe6F`/`sci`；读 STS/PMC STS。
- 期望：GEN=`0x00010000`；`gpe6F` ≤1/s；SCI 20–35/s；无 ACPI error。**STS bit4 只记录，不要求为 0**——GEN 只关 GPE 转发，不清 GPIO STS；STS 可能仍是 `0x14`。
- 判据：GEN 不是 `0x00010000` → 写失败/锁定 → 回退 C；`gpe6F` 仍高 → 先看 GPIO STS bit4/PMC STS；若 GPIO STS=1 且 GEN=0，可做一次性 `CAGS(0x000E0004)`（W1C）诊断；仍高 → 检查其它 GEN 位/其它 2-tier 源，回退 C。

### T4 — S3/重启

> 前提：系统当前能进入/退出 S3。若 `hostBridge.preventSleep`/`kPMCPUAssertion` 仍未解决，先记录“S3 不可用”，不要把 S3 失败归因于 B1（见 `FIX-DESIGN-GPE-0X6F.md` §4 Step 4）。

- S3 ×3，冷启动 ×3；每次 resume/boot 后 3×10s。
- 期望：GEN bit4=0（或第一次 `_L6F` 后 0）；无风暴；SCI 20–35/s。
- 若 BIOS 恢复 GEN=1 且 wrapper 未及时清 → 记录恢复窗口；考虑 `_WAK` hook（单独设计）。
- 若 GEN=1 但无风暴（0x6F 被 OS disable），**视为潜在风险，不是通过**；下一次 enable 0x6F 可能复现风暴，需 `_WAK` hook 或回退 C。

### T5 — 功能回归

- SD 插拔/读写；Wi-Fi、触摸板、蓝牙、指纹、电池、亮度、音频、USB、显示/Metal；SATA（若有）；lid/power/keyboard/USB/AC wake。
- 期望：无回归；**SD 数据路径必须工作**；SD wake 记录并与基线对比（B1 可能恢复 PSW2 的 0x6F 处理，但 #20/RPWAKE 补丁可能仍抑制 OS wake）；无新 wake 失败。
- **不要沿用“SD wake 可丢”的旧授权**：GPP_E_4 的身份未定；若 T1 显示它是触控/蓝牙/指纹 IRQ，重点测该设备的正常功能与 wake。清 GEN 主要影响 GPE/wake；正常 GPIO 中断可能不受影响，但 GPE/wake 损失需重新授权（Agent F/B）。

### 接受标准（硬数字）

| 阶段 | `gpe6F` | SCI | GEN | 其它 |
|---|---|---|---|---|
| T0 | ≤1/s | 20–35/s | `0x10010` | 无 ACPI error |
| T2 | ≥300/s | ≥350/s | `0x10010` | 30s 内可回退 |
| T3 | ≤1/s | 20–35/s | `0x00010000` | STS bit4 记录（0/1 均可）；无 error |
| T4 | ≤1/s | 20–35/s | bit4=0 | 每次 S3/reboot |
| T5 | — | — | — | 功能全过 |

### 回退

- 任何失败：恢复**完整 ESP 备份**（含 `EFI/BOOT`）；`Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，不足以单独回退（Agent F）。然后重启。
- 不刷 BIOS、不改内部 SSD；GEN 是 volatile，重启恢复。

---

## 8. 写前检查清单（全部通过才允许 GEN 写）

1. [ ] **目标 pad**：group14/pin4/gpio324/GPP_E_4；E3 A/B/C 快照一致（插入/拔出/插回）。
2. [ ] **地址**：`GPCL[14][0]=0x006A0000`、`[5]=0x014C`；`LPCB=0xFD000000`；`GADR=0xFD6A014C`；`GEN=0xFD6A016C`；bit4。
3. [ ] **Region**：GPI0 `_CRS` LP 分支含 `0xFD6A0000–0xFD6AFFFF`；`/proc/iomem` `INT34C5:00`；macOS IORegistry GPIO controller。
4. [ ] **读回**：STS=`0x14`、GEN=`0x10010`，3 次/1s 稳定；无 `0xFFFFFFFF`。
5. [ ] **PADCFG**：`0xFD6A0AB0`；PMODE/RX/TX/route/invert/trigger；`ROUTE_SCI=1`；记录 RX state。
6. [ ] **锁/所有权**：`PADCFGLOCK 0xFD6A0098`、`PADCFGLOCKTX 0x9C`、`HOSTSW_OWN 0xFD6A00BC`；记录但不写。
7. [ ] **路由**：PMC `GPIO_GPE_CFG 0xFE001920`；确认 `PMC_GPP_E=0xC` 的字段；与 0x6F 交叉核对。
8. [ ] **唯一候选**：同 register 只有 bit4/bit16；全 18 组扫描无其它 `STS=1/GEN=1`；bit2 是 status-only。
9. [ ] **设备确认（关键 gate）**：读 GNVS `0x465..0x480`；`GPDI/GBTI/GFPI` 是否匹配 `0x000E0004`（24-bit 比较）。若匹配活动设备 IRQ → 先评估该设备正常功能/wake 需求；若不能接受丢 GPE/wake → **停止 B 回 A**；可接受则继续并记录授权。另读 `SPPR`/lspci/lsblk、PADCFG PMODE，确认 SATA port 0 是否存在、pad 是否 native/GPIO。
10. [ ] **写语义**：no-op write `0x00010010` + readback（单独授权）；确认 RW 而非 RW1C。若值变 → 可能是 RW1C：**不要**再写 `0x00010010`“恢复”（会再次清位）；重启让 BIOS 恢复，停止并重新评估。Coreboot `pcr_or32` 指向 RW，但仍需实测确认。
11. [ ] **ACPI 路径/命名空间**：只读 OperationRegion 读回与 E3 一致；OEM `CAGS` 先例；SSDT 编译/`ocvalidate` 通过；确认 patch #21 的 Find 在 DSDT 中恰好匹配一次（否则 wrapper 与 OEM `_L6F` 冲突）。
12. [ ] **回退**：完整 ESP 备份（含 `EFI/BOOT`）可恢复；`Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，不足以单独作为完整 ESP 回退（Agent F）。不刷 BIOS/不改 SSD；用户**单独授权** GEN 写。

---

## 9. 未解决问题

1. **GPP_E_4 的板级网络/设备归属**：GNVS `GPDI/GBTI/GFPI/GFPS/GBTK/GPLI/WBBR`（`0x465..0x480`）未读；若匹配，它是触控/蓝牙/指纹 IRQ，而不是 SATA strap。需要 GNVS 读数 + PADCFG + schematic 才能定。
2. **SATA port 0 是否存在**：`SPPR`/`lspci`/`lsblk`；若不存在，pad 大概率未使用；若存在，DEVSLP 行为需要功能测试。
3. **PADCFG 实际值**：PMODE、pull、RX/TX disable、route、invert、trigger、RX state 都未读；这是 A 和 B 功能影响的关键。
4. **`GPIO_GPE_CFG` 的精确 decode**：`0xFE001920` 未读；gpe6F 是经验证据，不是路由表的直接读数。
5. **GEN 写是否被锁**：`PADCFGLOCK`/P2SB/BIOS SMM 是否保护 `GPI_GPE_EN`；只有 no-op write/readback 能回答。
6. **PMC STS 是否粘滞**：清 GEN 后 `0x186D` bit7 是否自动清；若否，是否需要一次性 RW1C。
7. **S3 是否恢复 GEN**：BIOS 是否在 resume 时把 `0x10010` 写回；wrapper 是否能在第一个事件内清掉。
8. **bit16/GPP_E_16/ISH_GP_7 的用途**：为什么 `GEN=1`、`STS=0`；是否是 ISH wake；保留是否足够。
9. **其它 0x6F 共享者**：E3 扫了 18 个 DSDT group；是否有 DSDT 未列出的 pad/community 也映射到 0x6F。
10. **`0xFFFFFFFF` 的真正原因**：保留偏移、地址算错、被 hide 的 P2SB config（`0:31.1`）、还是读错地址；strict devmem 已排除（L4）。需要多路径复现。
11. **macOS ACPI 写路径**：`CAGS` 先例说明 STS 可写；GEN 写没有先例，必须读回验证。
12. **`GGPE` #20 的干扰**：控制实验必须把 #20 当常量；若 T2 不复现，先查 0x69。

---

## 10. 给 Agent G 的 5 个判别性检查

> 以下都是**只读**或“需单独授权的单次写”；按顺序做，前一个不通过就不要做下一个。

1. **GNVS 设备归属 + PADCFG/SATA presence（判别 A2/A3/A6）**
   - **先读 GNVS `0x465..0x480`**：`GFPS/GFPI/GBTK/GBTI/GPDI/GPLI/WBBR`，用 `(v & 0x00FFFFFF) == 0x000E0004` 比较。`GPDI` 匹配 → 触控 IRQ；`GBTI` → 蓝牙 IRQ/wake；`GFPI` → 指纹 IRQ；全不匹配 → 倾向 SATA/strap。
   - 读 `0xFD6A0AB0`（DW0）、`0xFD6A0AB4`（DW1）、`0xFD6A00BC`（HOSTSW_OWN）、`0xFD6A0098`（PADCFGLOCK）。
   - Linux 旁证：`pinmux-pins` 的 **pin 230**、`gpioinfo` 的 **line 324** 的 owner；i2c-hid/spi/BT → 设备 IRQ；无 owner → strap/native。
   - 解码：PMODE（GPIO vs native SATA）、RX/TX disable、route（SCI?）、RX invert、trigger（level/edge）、RX state（bit1）。
   - 同时读 `SPPR`/`lspci`/`lsblk`，确认 SATA port 0 是否存在（`SPPR` 是 PNVA 字段，`DSDT.dsl:9777`；也可用 `lspci`/`lsblk` 直接判断）。
   - **判别**：GNVS 匹配活动设备 IRQ → g14p4 是设备 IRQ；B1 只抑制 GPE/wake，正常 GPIO IRQ（GPI_IS/IE）可能不受影响，需验证驱动路径。native SATA + port 不存在/禁用 → 未用 strap，B1 风险低；RX state 恒 1 + level → handler 单独无效，必须 GEN 清。

2. **GPE 路由（判别 A4）**
   - 读 PMC `GPIO_GPE_CFG @0xFE001920`（`PRRE._CRS` 覆盖 `0xFE000000–0xFE01FFFF`）。
   - 找 4-bit 字段 = `PMC_GPP_E=0xC` 的 DW；与观测到的 0x6F 交叉核对。
   - **判别**：若 GPP_E 不在 0x6F 的 DW，E3 的归因需要重做；若在，B 的目标地址正确。

3. **GEN 写语义/锁（判别 B 的物理可行性）**
   - 在**单独授权**下：写回当前值 `0x00010010`（no-op），读回；再写 `0x00010000`，读回。
   - **判别**：no-op 后值不变 → RW；no-op 后值变 → 语义不是普通 RW，停止；bit4 清后读回 `0x00010000` → 可写；仍是 `0x00010010` → 锁/失败，回退 C。

4. **PMC STS 依赖（判别 GEN 是否是唯一 gate）**
   - 在 GEN 成功清 0 后，读 `0x186D` bit7、`0x187D` bit7、GPIO STS `0xFD6A014C` bit4、`gpe6F` 3×10s。
   - **判别**：`gpe6F` 停 + PMC STS=0/1 都行 → GEN 是足够 gate；`gpe6F` 仍高 + GPIO STS bit4=1 → 先 `CAGS(0x000E0004)`（W1C）诊断；`gpe6F` 仍高 + GPIO STS=0 + PMC STS=1 → PMC STS 粘滞，考虑一次性 RW1C `0x186D`（或回退 C）；`gpe6F` 仍高 + 两者都 0 → 另有源/另有 GEN 位。

5. **控制 + S3 持久性（判别因果链和部署方式）**
   - T2：wrapper without GEN0，30s；期望 `gpe6F` ≥300/s。若不复现，检查 `gpe69`/#20，停止。
   - T3：wrapper with GEN0；期望 `gpe6F` ≤1/s、GEN=`0x00010000`。
   - T4：S3 ×3，resume 后立即读 GEN bit4；若 BIOS 恢复 1，测 wrapper 在多长时间内清掉。
   - **判别**：T2 复现 + T3 停止 + T1 已评估设备 IRQ/wake → 因果链成立，B1 可作为最终配置；T2 不复现 → 源被 #20 导向 0x69，B1 的因果未证明；S3 恢复且 wrapper 不能及时清 → 需要 `_WAK` hook 或回退 C。

---

**报告结束。** 本文件只包含设计与证据；没有执行任何寄存器写、EFI/ACPI/BIOS 修改或重启。
