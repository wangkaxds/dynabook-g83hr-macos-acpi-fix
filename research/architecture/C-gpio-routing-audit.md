# C — E4 / E16 GPIO 配置与路由审计（Phase 5 / Agent C）

> **只读**。本审计没有写任何寄存器、EFI/ACPI/BIOS/EC/NVRAM；没有 reboot、没有进入 Linux、没有执行修复代码。
> **数据**：E3b-3 `e3b3-<BOOT_ID>-20261128T233316Z`（boot_id `<BOOT_ID>`；
> script SHA256 `faf81fd7…c49d01`；DSDT SHA256 `b97a49fa…78b44c`），本地 `Captures/SysReport-20261127-0451/ACPI/`，
> phase-3/4 报告与原始数据。Intel TGL-LP Vol1 `631119-007.pdf`、Vol2 `631120-002.pdf` 于 2026-11-28 只读抓取；
> Linux v6.18 `pinctrl-intel.c` / `pinctrl-tigerlake.c`；coreboot `intelblocks/gpio.c` / `gpio_defs.h`。
> **级别**：L1 = 原始寄存器/文本/官方字段定义；L2 = 多源一致的机制推断；L3 = 未闭合假设；
> L4 = 已被字段定义/方向/地址/官方语义排除。冲突以原始数据/官方字段为准，不投票。

---

## 0. 结论（先看这里）

1. **E4 与 E16 当前都是 GPIO 模式（PMODE=0），不是 native function。**
   E4 = GPIO 输入 + **level** + SCI；E16 = GPIO 输入 + **single-edge** + SCI。两者的 `RXDIS=0`、
   `GPIROUTSCI=1`、`GEN=1` 都偏离 Intel 复位默认（`RXDIS=1`、`SCI=0`、`GEN=0`），因此是**固件编程**，
   不是上电默认（L2；原始值见 §2）。
2. **E4 当前是已断言源**：`RX=1`（30 s 599/599）、`GPI_GPE_STS.bit4=1`、`GPI_GPE_EN.bit4=1`、
   PCH `GPE0_STS 0x6F` bit7=1（5 s 100/100）；30 s `gpe6F` 计数 360.8/s。E4→0x6F 是 **PCH GPIO
   tier-2 OR 的硬件路径**，不是 AML `GGPE` 路由（L1/L2；§4）。
3. **E16 是“armed but unasserted”**：`GEN.bit16=1`、`STS.bit16=0`、edge/SCI/ACPI mode、host owner。
   它**不是安全**：STS 是粘滞 W1C，一次 edge 就会锁存；没有 AML consumer 清它，0x6F 会被持续拉高。
   **不要 mask 它**；本轮也不建议任何写操作（§5）。
4. **`SATA_DEVSLP_0` / `ISH_GP_7` 是 Intel native mux 名，不是已证明的 Dynabook 板级网名。**
   E4 当前是 GPIO 输入；native DEVSLP0 本身是 PCH **open-drain 输出**（Intel Vol1 p.159），方向相反。
   E16 的 ISH 也不是 owner（`PAD_OWN=0`、`HOSTSW_OWN=0`）。PIN-IDENTITY 的“平台信号名/板级功能名”必须降级（§3、§7）。
5. **`PADCFGLOCK` bit4/16=0、`PADCFGLOCKTX` bit4/16=1**：锁的只是 **GPIOTxState**。
   Intel 明说 `PADCFGLOCK=1` 会把 **`GPI_GPE_EN`** 一并锁成 RO（Vol2 p.1110）；本机该位为 0，
   所以 GEN **没有被 PADCFGLOCK 锁**。但“未锁”不等于“已证明可写”：没有写测试，SMM/其它运行时策略未知。
   **GEN 可写仍是 L3**（§2.6）。
6. **MISCCFG `dw0/dw1/dw2` 是脚本对“一个 dword 内三个 4-bit 字段”的命名**，不是三个寄存器、不是 PADCFG DW0/1/2。
   Intel Vol2 §27.4.3 p.1106 确认 bits `11:8/15:12/19:16` = `GPE0_DW0/1/2`，本机读出 `2/3/4`。
   第三个字段是 **4（GPD）**；AML `GEI2=5` 是另一套编号、另一 boot 的 PNVA 值；`GPIO_CFG.DW2`
   （PMC `0x1920` bits `11:8`）未读，而 Intel 要求两者一致。因此 **“4 vs 5”不是已证实的硬件/ACPI 矛盾**，
   不能升级为路由危机。对 E4/E16：group 14 不在任何 direct 字段（2/3/4 或 2/3/5），`GGPE` fallback 0x6F
   与硬件 tier-2 0x6F 都不受影响（§4.3）。
7. **`GGPE` 对任何非 direct (group,dword) 都返回 0x6F**；0x6F in AML 不能标识 E4，也不是硬件路由。
   硬件 0x6F 是 `GPE0_STS[127:96].bit15`（tier-2 master）；AML 0x6F 是 fallback 常量。二者相等只是固件约定，
   不是“AML 路由 E4”的证据（§4.4）。

---

## 1. 数据、地址链与限制

### 1.1 数据来源

| 内容 | 文件/位置 | 级别 |
|---|---|---|
| control/组寄存器原始值 | `phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/run/e3b3.txt:49-50`；`run/e3b3.json:4696-4752` | L1 |
| E4/E16 PADCFG、STS/GEN sweep | `run/e3b3.txt:52-54`；`run/e3b3.json:4754…`（sweep rows）、`:5693-5725`（E16） | L1 |
| E4 30 s 基线 | `run/e3b3.txt:62-63`；`run/samples/sample-baseline.csv:1,600` | L1 |
| PCH GPE0 0x6F 5 s 直读 | `run/e3b3.txt:66-68`；`run/samples/sample-pch.csv:1,101` | L1 |
| pinctrl/pins、pinmux | `capture/pinctrl-INT34C5-00-pins.txt:232,244`；`capture/pinctrl-INT34C5-00-pinmux-pins.txt:233,245` | L1（补充捕获） |
| pin 名称 | Linux v6.18 `pinctrl-tigerlake.c:289`（pin 230）、`:301`（pin 242）、`:359`（GPP_E 226–250, GPIO base 320） | L1 |
| DSDT/SSDT/FACP | `DSDT.dsl`、`SSDT-5.dsl`、`FACP-1.dsl`（行号见正文） | L1 |
| native 名/方向 | Intel TGL-LP Vol1 `631119-007.pdf` p.105（GPP_E16/ISH_GP7）、p.159（GGPP_E4/DEVSLP0）、p.161（DEVSLP0 默认 GPIO） | L1 |
| 字段定义 | Intel TGL-LP Vol2 `631120-002.pdf` p.68/71/72（GPE0/tier-2）、p.1099（GPP_E offset 汇总）、p.1103-1104（DW1 默认）、p.1106（MISCCFG）、p.1107-1108（PAD_OWN）、p.1110-1112（lock）、p.1113（HOSTSW）、p.1115/1116（GPI_IS/IE）、p.1118/1120（GPI_GPE_STS/EN）、p.1142-1143（PAD_CFG_DW0） | L1 |
| Linux 字段/锁 | `pinctrl-intel.c:35-37,48-53,58-88,178-195,250-300,344-397,1606-1612` | L1 |
| coreboot MISCCFG | `intelblocks/gpio.c:50-55,860-902`；`tigerlake/gpio_defs.h:8`（4 DW/pad） | L1（实现交叉核对） |

### 1.2 地址链

```
LPCB              = 0xFD000000          (DSDT PNVA.LPCB；raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:41)
COMM (GPP_E)      = 0x6A0000            (DSDT GPCL[14][0] = 0x006A0000；DSDT.dsl:10099)
PADBAR            = 0x00000700          (raw 0xFD6A000C = 0x700；e3b3.txt:46,50)
PADCFG group base = 0x00000A70          (DSDT GPCL[14][2] = 0x0A70；DSDT.dsl:10101)
pad stride        = 0x10                (TGL 4×DW；coreboot gpio_defs.h:8；Linux pinctrl-intel.c:195)
E4  PADCFG0       = 0xFD6A0AB0          (0xA70 + 4*0x10；raw e3b3.txt:42)
E16 PADCFG0       = 0xFD6A0B70          (0xA70 + 16*0x10；sweep row pin16 + pinctrl:244)
E4/E16 PADCFG1    = +0x04；PADCFG2 = +0x08
```

交叉核对：`REVID @0xFD6A0000 = 0x00960000`、`PADBAR = 0x700`、邻居 `E0 PADCFG0 @0xFD6A0A70 = 0x04000100`
（`e3b3.txt:42-47,50`），与 `0xA70 + 4×0x10` 的算术一致；`pinctrl` 的 pin 230/242 行给出相同的
`PADCFG0/1/2`（`:232,244`）。这证明地址链没有错位（L1/L2）。

### 1.3 限制

- **单 boot、单次快照**：E16 的 `PADCFG/STS/GEN` 只有一次 sweep；30 s/15 s 采样只记录 E4 的 bit4，
  没有 E16 时间序列（L3）。
- **补充捕获**：`capture/pinctrl-*` 是 top-level 补充文件，不是原 run 的 `run/capture/`；它与 run 的
  sweep 数值一致，但不应称为“独立硬件来源”（phase5 brief §1）。
- **没有 GPIO_CFG**：PMC `0x1920` 未读；第三 direct 窗口的“双写一致性”未闭合（§4.3）。
- **没有同 boot PNVA**：E3b-3 的 SANV 解析失败；`GEI/GED=[2,3,5]/[0,0,0]` 来自 phase-3 的另一 boot
  （`raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:41`），不是 E3b-3 raw（L3）。
- **没有 schematic/boardview/连通性**：物理网络仍是 L3（§3.6）。
- **mmap/pread/dd 一致**只是访问方法交叉检查，不是三个独立硬件证据（phase5 brief §3.6）。

---

## 2. 寄存器逐位解码（L1）

### 2.1 control / 组寄存器原始值

| 寄存器 | offset | 地址 | 原始值 | 关键 bit | 来源 |
|---|---:|---|---:|---|---|
| `REVID` | `0x000` | `0xFD6A0000` | `0x00960000` | `[31:16]=0x0096` | `e3b3.txt:50`；`e3b3.json:4698-4701` |
| `PADBAR` | `0x00C` | `0xFD6A000C` | `0x00000700` | `[15:0]=0x700` | `e3b3.txt:46,50` |
| `MISCCFG` | `0x010` | `0xFD6A0010` | `0x0E0432FB` | `DW0/1/2=2/3/4` | `e3b3.txt:47,50` |
| `PAD_OWN` dwords | `0x040/44/48/4C` | `0xFD6A0040…4C` | `0/0/0/0` | E4 nibble4=0；E16 nibble0=0 | `e3b3.txt:50`；`e3b3.json:4728-4733` |
| `PADCFGLOCK` | `0x098` | `0xFD6A0098` | `0x00C2FF6F` | bit4=0；bit16=0 | `e3b3.txt:50`；`e3b3.json:4710-4713` |
| `PADCFGLOCKTX` | `0x09C` | `0xFD6A009C` | `0x0003F3F4` | bit4=1；bit16=1 | `e3b3.txt:50`；`e3b3.json:4714-4717` |
| `HOSTSW_OWN` | `0x0BC` | `0xFD6A00BC` | `0x00002080` | bit4=0；bit16=0 | `e3b3.txt:50`；`e3b3.json:4722` |
| `GPI_IS` | `0x10C` | `0xFD6A010C` | `0x00000000` | bit4=0；bit16=0 | `e3b3.txt:50`；`e3b3.json:4718-4721` |
| `GPI_IE` | `0x12C` | `0xFD6A012C` | `0x00000000` | bit4=0；bit16=0 | 同上 |
| `GPI_GPE_STS` | `0x14C` | `0xFD6A014C` | `0x00000014` | bit4=1；bit2=1；bit16=0 | `e3b3.txt:54` |
| `GPI_GPE_EN` | `0x16C` | `0xFD6A016C` | `0x00010010` | bit4=1；bit16=1 | `e3b3.txt:54` |
| E4 `PADCFG0/1/2` | `0xAB0/4/8` | `0xFD6A0AB0…B8` | `0x00080102` / `0x30` / `0` | 见 §2.3 | `e3b3.txt:42,53`；`pinctrl:232` |
| E16 `PADCFG0/1/2` | `0xB70/4/8` | `0xFD6A0B70…B8` | `0x02080100` / `0x3C` / `0` | 见 §2.4 | `e3b3.txt:53`；`pinctrl:244` |

> `PADCFG1` 的原始值 `0x30/0x3C` 与 Intel p.1103-1104 的 `PAD_CFG_DW1_GPPC_E_4` Default `30h`、
> `PAD_CFG_DW1_GPPC_E_16` Default `3Ch` 相同；`INTSEL[7:0]` 是 RO（Vol2 p.980/1103-1104）。
> 所以 48/60 是**硬件固定 IRQ 号/复位默认**，不是 BIOS 写的 pull/ownership（L1/L2）。

### 2.2 PADCFG0 / PADCFG1 字段定义

| PADCFG0 bits | 字段 | 本机 E4 | 本机 E16 | 官方/源码 |
|---|---|---:|---:|---|
| `31:30` | `PADRSTCFG` | 0 | 0 | Vol2 p.1142；coreboot `PAD_CFG0_RESET_MASK` |
| `29` | `RXPADSTSEL` | 0 | 0 | Vol2 p.1142 |
| `28` | `RXRAW1` | 0 | 0 | Vol2 p.1142 |
| `27` | reserved（coreboot `NAFVWE`） | 0 | 0 | Vol2 p.1142；coreboot `PAD_CFG0_NAFVWE_ENABLE` |
| `26:25` | **`RXEVCFG`** | **0 = level** | **1 = edge** | Vol2 p.1142；Linux `PADCFG0_RXEVCFG_*` |
| `24` | `PREGFRXSEL` | 0 | 0 | Vol2 p.1142 |
| `23` | **`RXINV`** | **0 = no inversion** | **0 = no inversion** | Vol2 p.1142；Linux `PADCFG0_RXINV` |
| `22:21` | `RXTXENCFG` | 0 | 0 | Vol2 p.1142 |
| `20` | `GPIROUTIOXAPIC` | 0 | 0 | Vol2 p.1143 |
| `19` | **`GPIROUTSCI`** | **1** | **1** | Vol2 p.1143 |
| `18` | `GPIROUTSMI`（RO） | 0 | 0 | Vol2 p.1143 |
| `17` | `GPIROUTNMI`（RO） | 0 | 0 | Vol2 p.1143 |
| `16:13` | reserved | 0 | 0 | Vol2 p.1143 |
| `12:10` | **`PMODE`** | **0 = GPIO** | **0 = GPIO** | Vol2 p.1143；Linux `PADCFG0_PMODE_MASK`（4-bit 超集） |
| `9` | **`GPIORXDIS`** | **0 = input enabled** | **0** | Vol2 p.1143；默认 1 |
| `8` | **`GPIOTXDIS`** | **1 = TX Hi-Z** | **1** | Vol2 p.1143；默认 1 |
| `7:2` | reserved | 0 | 0 | Vol2 p.1143 |
| `1` | **`GPIORXSTATE`**（RO/V） | **1 = high** | **0 = low** | Vol2 p.1143；不受 PMODE/RXINV 影响 |
| `0` | `GPIOTXSTATE` | 0 | 0 | Vol2 p.1143；TXDIS=1，不驱动 |

`PADCFG1`：`INTSEL[7:0]`（RO）、`TERM[13:10]`（`0=none,4=20k PD,C=20k PU,F=native`）；`9:8`/`31:14` reserved
（Vol2 p.980, p.1103-1104）。E4 `0x30` → `INTSEL=48`、`TERM=0`；E16 `0x3C` → `INTSEL=60`、`TERM=0`。

### 2.3 E4 解码

`PADCFG0 = 0x00080102` = bits `[1,8,19]`：

| 字段 | 值 | 含义 | 级别 |
|---|---:|---|---|
| PMODE | 0 | GPIO controls the pad（不是 native DEVSLP） | L1 |
| GPIORXDIS | 0 | 输入缓冲使能 | L1 |
| GPIOTXDIS | 1 | 输出缓冲关闭/Hi-Z | L1 |
| GPIORXSTATE | 1 | 采样瞬间内部 RX 为高（post-glitch, pre-RXINV） | L1（单/双快照） |
| RXEVCFG | 0 | level | L1 |
| RXINV | 0 | 不反相；active-high 配置 | L1 |
| GPIROUTSCI | 1 | 可产生 SCI | L1 |
| GPIROUTIOXAPIC/SMI/NMI | 0 | 不走 IOAPIC/SMI/NMI | L1 |
| PADRSTCFG/RXRAW1/RXPADSTSEL | 0 | 无强制 RX=1、无特殊 reset | L1 |

`PADCFG1 = 0x30`：`INTSEL=48`、`TERM=0`（无内部 pull）。`PADCFG2 = 0`（无 debounce 配置）。
`GPI_IS/IE.bit4=0`：没有 GPIO IRQ（GPI_STS/GPI_IE 路径）在用。`GPI_GPE_STS.bit4=1`、`GPI_GPE_EN.bit4=1`：
GPE 路径已置位并使能。

### 2.4 E16 解码

`PADCFG0 = 0x02080100` = bits `[8,19,25]`：

| 字段 | 值 | 含义 | 级别 |
|---|---:|---|---|
| PMODE | 0 | GPIO controls the pad（不是 native ISH_GP7） | L1 |
| GPIORXDIS | 0 | 输入缓冲使能 | L1 |
| GPIOTXDIS | 1 | 输出关闭/Hi-Z | L1 |
| GPIORXSTATE | 0 | 采样瞬间内部 RX 为低 | L1（单次 sweep + pinctrl） |
| RXEVCFG | 1 | **single edge**（3h 才是 either edge） | L1/L2 |
| RXINV | 0 | 不反相；edge 极性 = rising（low→high） | L2（Vol2 p.1142 + coreboot `TRIG_EDGE_SINGLE`） |
| GPIROUTSCI | 1 | 可产生 SCI | L1 |
| GPIROUTIOXAPIC/SMI/NMI | 0 | 不走 IOAPIC/SMI/NMI | L1 |
| PADRSTCFG/RXRAW1/RXPADSTSEL | 0 | 无特殊 reset/override | L1 |

`PADCFG1 = 0x3C`：`INTSEL=60`、`TERM=0`。`PADCFG2 = 0`。`GPI_IS/IE.bit16=0`；
`GPI_GPE_STS.bit16=0`、`GPI_GPE_EN.bit16=1`。

> **edge 方向**：Intel `RXEVCFG=1h` 是“Edge”，`3h` 才是“Either rising or falling edge”；
> `RXINV=0` 表示不反相。因此寄存器层是 **single rising edge**（L2）。板级电气极性仍是 L3：
> 如果板上是 active-low/idle-high，这个极性就是错的；本轮无法从寄存器判断。

### 2.5 PAD_OWN：2-bit 字段在 4-bit nibble 里（纠正 2 vs 4 之争）

Intel Vol2 p.1107-1108 明确：`PAD_OWN_GPP_F_0` 的每个 pad 占 **4-bit nibble**，
其中 `[1:0]` 是 ownership（`00=Host ACPI/GPIO Driver`、`01=ME`、`10=ISH`、`11=Reserved`），
`[3:2]` reserved；`PAD_OWN_GPP_E_0`（`0x40`）= `GPP_E[7:0]`、
`PAD_OWN_GPP_E_1`（`0x44`）= `GPP_E[15:8]`、`PAD_OWN_GPP_E_2`（`0x48`）= `GPP_E[23:16]`。
Linux `PADOWN_BITS=4`（`pinctrl-intel.c:48-53`）正是这个 nibble 步长。

| pad | 寄存器 | nibble | 原始 dword | 字段值 | 结论 |
|---|---|---|---:|---:|---|
| E4 | `0x40`（E0–E7） | 4（bits 17:16） | 0 | 0 | `00` Host |
| E16 | `0x48`（E16–E23） | 0（bits 1:0） | 0 | 0 | `00` Host |

**纠正**：脚本的 `e4_padown_2bit = (0x40 >> 8) & 3` 读到的是 **E2** 的字段；
`e16_padown_2bit = (0x44 >> 0) & 3` 读到的是 **E8** 的字段（`0x44` 是 E8–E15）。
它们不是 E4/E16，只是整个 dword 为 0 才碰巧得 0。**4-bit nibble decode 才是正确的**；
“2-bit 字段”与“4-bit nibble 步长”两者都对，不矛盾。E16 在 `0x48`，不是 `0x44`
（纠正 J3 redteam 的 0x44/0x48 未定项）。

### 2.6 PADCFGLOCK / PADCFGLOCKTX：到底锁了什么

Intel Vol2 p.1110（`PADCFGLOCK_GPP_F_0` bit0）原文：

```
1 = Lock the following register fields as read-only (RO):
- Pad Configuration registers (exclude GPIOTXState)
- GPI_NMI_EN Register (if implemented)
- GPI_SMI_EN Register (if implemented)
- GPI_GPE_EN Register (if implemented)
```

p.1111（`PADCFGLOCKTX_GPP_F_0` bit0）原文：

```
PadCfgLockTx locks the GPIOTxState bit from being configured.
```

本机：

| 寄存器 | E4 | E16 | 含义 |
|---|---:|---:|---|
| `PADCFGLOCK` bit | 0 | 0 | 不锁 PADCFG0/1、不锁 `GPI_GPE_EN`/NMI_EN/SMI_EN |
| `PADCFGLOCKTX` bit | 1 | 1 | 只锁 `GPIOTxState`（bit0） |
| pinctrl 文本 | `[LOCKED tx, ACPI]` | `[LOCKED tx, ACPI]` | 与 raw 完全一致（`pinctrl:232,244`） |

**精确表述**：

1. E4/E16 被锁的是 **GPIOTxState**，不是 PADCFG，也不是 `GPI_GPE_EN`。
2. `PADCFGLOCK=0` 意味着 Intel 文档中会锁 `GPI_GPE_EN` 的 `PADCFGLOCK` 机制**没有**作用在这两个 pad 上；
   因此 **GEN 不是 RO（至少不是被 PADCFGLOCK 置为 RO）**。
3. 但 **“未锁”不等于“已证明可写”**。没有写/读回测试；SMM 可能在运行时重锁或 trap；
   寄存器可能有 RW1C/部分写语义；本机 8.60 的 SMM 策略未知。**GEN 可写仍是 L3**。
4. **纠正 prior docs**：`phase3/I3-experiment-value.md:610` 的“PADCFGLOCK 不必然锁 GPI_GPE_EN”、
   `phase4/E-linux-plan-v2.md:497` 的“PADCFGLOCK 不等于 GEN 锁”作为“只锁 PADCFG”的表述是**不准确的**：
   Intel 明确把 `GPI_GPE_EN` 列入 PADCFGLOCK 的锁集。正确说法是“PADCFGLOCK 会锁 GEN，但本机 bit=0，
   所以当前没有这把锁；写语义仍未测”。

### 2.7 HOSTSW_OWN、GPI_IS/IE、GPI_GPE_STS/EN

| 寄存器 | E4 | E16 | 含义 |
|---|---:|---:|---|
| `HOSTSW_OWN` bit | 0 | 0 | **ACPI Mode**：输入事件更新 `GPI_GPE_STS`/NMI/SMI，`GPI_STS` 被屏蔽（Vol2 p.1113） |
| `GPI_IS` bit | 0 | 0 | 无 GPIO interrupt status（GPIO Driver Mode 路径） |
| `GPI_IE` bit | 0 | 0 | 无 GPIO interrupt enable |
| `GPI_GPE_STS` bit | **1** | **0** | E4 已置位；E16 未置位（单次 sweep） |
| `GPI_GPE_EN` bit | **1** | **1** | 两者都已使能 GPE 生成 |

`GPI_GPE_STS` 是 `RW/1C` 粘滞位：pad 为 input、host ownership、信号 high（或 RXINV 后 low）时置位；
写 1 才清，信号变低不会自动清（Vol2 p.1118）。`GPI_GPE_EN` 只 gate SCI/wake，不阻止 STS 置位；
且要求 `GPIROUTSCI=1`（Vol2 p.1120）。本机两者都满足。

### 2.8 MISCCFG 完整解码

`MISCCFG @0xFD6A0010 = 0x0E0432FB`（`e3b3.txt:47,50`；`e3b3.json:4706-4708`）。
Intel Vol2 §27.4.3 p.1106：

| bits | 字段 | 本机值 | 含义 |
|---|---|---:|---|
| `31:24` | `GPDMINTSEL` | `0x0E` | GPIO Driver Mode 全局 IRQ line 14（默认 `0x36`） |
| `23:20` | reserved | 0 | — |
| `19:16` | **`GPE0_DW2`** | **4** | **GPD**（`GPD[11:0]`→GPE[75:64]） |
| `15:12` | **`GPE0_DW1`** | **3** | **GPP_R**（`GPP_R[7:0]`→GPE[39:32]） |
| `11:8` | **`GPE0_DW0`** | **2** | **GPP_A**（`GPP_A[23:0]`→GPE[23:0]） |
| `7:2` | reserved | `0x3E` | 读出非 0（不是 reset 默认） |
| `1` | `GPDPCGEN` | 1 | dynamic partition clock gating enable |
| `0` | `GPDLCGEN` | 1 | dynamic local clock gating enable |

复位默认是 `0x36043200h`（同一页）。本机 `GPE0_DW0/1/2` 恰好是默认 `2/3/4`，但
`GPDMINTSEL=0x0E`（默认 `0x36`）、clock-gating bits=1、reserved bits `7:2=0x3E` 都**不是**默认，
说明 MISCCFG 整寄存器被碰过；**不能**从“direct 字段等于默认”推断 BIOS 按自己的 GEI 表编过程。

> `contains_0xC=false` 的脚本含义是：**三个 `GPE0_DW` 字段**都不等于 `0xC`（GPP_E 的 MISCCFG 编码），
> 不是“整个 dword 任意 nibble 都没有 0xC”。脚本的 shift `(8,12,16)` 与 Intel 字段位置一致
> （`phase4/scripts/e3b3_readonly_probe.py:1041-1044`；`run/e3b3.json:4734-4738`）。
> 注意 GPP_E 的 **ACPI group 是 14 (0x0E)**，MISCCFG 编码才是 **0xC**；不要拿 0x0E 去查。

### 2.9 REVID / PADBAR

- `REVID = 0x00960000`：Linux `pinctrl-intel.c:35-37` 定义 `REVID @0x000`、`REVID_SHIFT=16`、
  `REVID_MASK=GENMASK(31,16)`；`:1606-1612` 用 `(value & mask) >> 16 >= 0x94` 判断 debounce/1K PD 能力，
  且全 1 表示设备不存在。本机 `0x0096`（150）≥ `0x94`，设备存在且启用 debounce/1K PD 特性（L2）。
- `PADBAR = 0x700`：`pad_regs = 0xFD6A0700`；E4/E16 的地址由 `padno*16` 得到，已由 E0/E4 的 raw 交叉核对（§1.2）。

### 2.10 pinctrl / pinmux 文本交叉核对

| 文本 | 内容 | 对应 raw | 级别 |
|---|---|---|---|
| `pinctrl-INT34C5-00-pins.txt:232` | `pin 230 (SATA_DEVSLP_0) 324:INT34C5:00 GPIO 0x00080102 0x00000030 0x00000000 [LOCKED tx, ACPI]` | E4 PADCFG0/1/2、TX lock、ACPI mode | L1 |
| `:244` | `pin 242 (ISH_GP_7) 336:INT34C5:00 GPIO 0x02080100 0x0000003c 0x00000000 [LOCKED tx, ACPI]` | E16 PADCFG0/1/2、TX lock、ACPI mode | L1 |
| `pinctrl-INT34C5-00-pinmux-pins.txt:233,245` | `(MUX UNCLAIMED) (GPIO UNCLAIMED)` | 采样时没有 Linux pinctrl/gpiolib consumer | L1（限定） |
| `capture/debugfs-gpio.txt:1` | `gpiochip0: 360 GPIOs, parent: platform/INT34C5:00` | 控制器视图；GPIO 324/336 在其中 | L1 |

**限定**：`UNCLAIMED` 只证明“采样时没有 Linux pinctrl/gpiolib consumer”，**不排除** ACPI/SMM/EC/固件
直接 MMIO（phase5 brief §3.5）。`[LOCKED tx, ACPI]` 与 raw 的 `PADCFGLOCKTX bit=1`、`HOSTSW_OWN bit=0`
完全一致，是独立文本交叉核对（同一 boot 状态，不是独立硬件来源）。

---

## 3. 六个层次：E4 与 E16

| 层 | E4（GPP_E4） | E16（GPP_E16） |
|---|---|---|
| **1. 芯片 pad 身份** | GPP_E4；ACPI group/pin 14/4（`0x000E0004`）；ACPI GPIO **324**；Linux pin **230**；PADCFG0 `0xFD6A0AB0` | GPP_E16；ACPI 14/16（`0x000E0010`）；ACPI GPIO **336**；Linux pin **242**；PADCFG0 `0xFD6A0B70` |
| **2. native mux 名** | Intel `GGPP_E4 / DEVSLP0`（OD output）；Linux pin 名 `SATA_DEVSLP_0` | Intel `GPP_E16 / ISH_GP7`（I/O）；Linux pin 名 `ISH_GP_7` |
| **3. 当前模式** | **PMODE=0 GPIO**；input（RXDIS=0/TXDIS=1） | **PMODE=0 GPIO**；input（RXDIS=0/TXDIS=1） |
| **4. 当前中断配置** | **level**、RXINV=0、SCI=1、ACPI mode、GEN=1、STS=1 | **single edge**、RXINV=0、SCI=1、ACPI mode、GEN=1、STS=0 |
| **5. 固件/AML 逻辑引用** | 无 GNVS/PINR/`_CRS`/`_PRW`/`_AEI` 引用；`GGPE` fallback 0x6F；`_L6F/AL6F` 不处理 | 无任何静态 AML 引用；`GGPE` fallback 0x6F；`_L6F/AL6F` 不处理 |
| **6. 实际板级物理连接** | **未知（L3）**；无 schematic/boardview/连通性；名字不是网名 | **未知（L3）**；没有候选分析；可能是 NC/strap/ISH 信号/器件 IRQ |

### 3.1 层 1：芯片 pad 身份（L1）

- E4：`GPCL[14]` 覆盖 GPP_E 25 pads（`DSDT.dsl:10097-10106`）；`GNUM` = `GINF(group,6)+pin`，
  其中 `GPCL[14][6]=0x0140=320` 正是 GPIO base（与 Linux `TGL_GPP(3,226,250,320)` 一致），
  所以 E4 = 320+4 = 324（`GNUM` 10408-10413）。Linux 给出 pin 226-250 / GPIO base 320
  （`pinctrl-tigerlake.c:359`），pin 230 = E4（`:289`）。
- E16：同组 pin 16 → GPIO 320+16 = 336；Linux pin 242（`:301`）。PADCFG0 地址 = `0xA70 + 16*0x10`
  = `0xFD6A0B70`（§1.2）。
- ACPI/EDK2 编码：E4 `0x090E0004`、E16 `0x090E0010`（EDK2 `0x09` chipset + `0x0E` group + pad；
  phase3 F3 §2.2）。这些编码与 Linux pin/GPIO number 是不同命名空间，不能混用。

### 3.2 层 2：native mux 名（纠正 overclaim）

**E4**：Intel Vol1 p.159 原文：

```
GGPP_E4 / DEVSLP0            OD
Serial ATA Port [0] Device Sleep: ... open-drain pin on the PCH side.
PCH will tri-state ... PCH will drive pin low to signal an exit from DEVSLP state.
```

- 这是 **PCH → SATA device 的输出**（open-drain），不是输入。
- Linux `PINCTRL_PIN(230, "SATA_DEVSLP_0")` 只是把这个默认 native function 名印在 pin 230 上
  （`pinctrl-tigerlake.c:289`）。
- Vol1 p.161 还写：**DEVSLP0 pin defaults to GPIO mode**。所以 `PMODE=0` 本身不能证明“BIOS 故意选 GPIO”；
  但 `RXDIS=0`、`GPIROUTSCI=1`、`GEN=1` 是**非默认**（Vol2 p.1143/p.1119 默认 RXDIS=1、SCI=0、GEN=0），
  所以当前 input+SCI 配置确实是固件写的（L2）。
- **结论**：`SATA_DEVSLP_0` 不是板级网名；把它写成“板级功能名”或“SATA 设备睡眠状态输入”都是
  **L4**（名字是 mux 名；方向相反）。

**E16**：Intel Vol1 p.105 原文：

```
GPP_E16 / ISH_GP7            I/O
ISH GPIO 7
```

- 这是 ISH 的**通用 GPIO 7** native function，不是具体板级信号名。
- Linux pin 242 名 `ISH_GP_7`（`pinctrl-tigerlake.c:301`）。
- 本机 `PMODE=0`（native 未选）、`PAD_OWN=0`（host，不是 ISH）、`HOSTSW_OWN bit16=0`（ACPI mode）。
  所以 ISH 既不是 owner，也不是当前 function；名字只是 mux 标签（L2）。
- **结论**：`ISH_GP_7` 不是板级网名；把它当“板级功能”是 **L4**。

### 3.3 层 3：当前模式（L1/L2）

- 两者 `PMODE[12:10]=0`：GPIO controls the pad（Vol2 p.1143）。
- 两者 `GPIORXDIS=0`（input enabled）、`GPIOTXDIS=1`（output Hi-Z）。所以是**纯输入**。
- E4 `RXSTATE=1`（采样高）；E16 `RXSTATE=0`（采样低）。`RXSTATE` 是 post-glitch、pre-RXINV 的内部状态，
  不受 PMODE/RXINV 影响；RXDIS=1 时读回 0（Vol2 p.1143）。
- `TERM=0`（无内部 pull）：高/低来自板级外部，不是 SoC 内部拉。E4 的 `RX=1` 不能由内部 pull 解释（L2）。

### 3.4 层 4：当前中断配置（L1/L2）

| 项 | E4 | E16 |
|---|---|---|
| `RXEVCFG` | 0 = level | 1 = edge（single） |
| `RXINV` | 0 = active-high | 0 = active-high（rising edge） |
| `GPIROUTSCI` | 1 | 1 |
| `GPIROUTIOXAPIC/SMI/NMI` | 0/0/0 | 0/0/0 |
| `GPI_GPE_STS` | bit4=1 | bit16=0 |
| `GPI_GPE_EN` | bit4=1 | bit16=1 |
| `GPI_IS/IE` | 0/0 | 0/0 |
| `HOSTSW_OWN` | bit4=0（ACPI） | bit16=0（ACPI） |
| `PAD_OWN` | 00 Host | 00 Host |
| `PADCFGLOCK/TX` | 0 / 1 | 0 / 1 |

**结论**：两者都是 **ACPI-owned GPIO 输入 → SCI/GPE**，不是 GPIO IRQ（`GPI_IS/IE=0`），
也不是 native function。E4 是 level-high；E16 是 single rising edge。L1/L2。

### 3.5 层 5：固件/AML 逻辑引用

| 引用类型 | E4 | E16 |
|---|---|---|
| GNVS 字段（GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI） | 无（这些字段指向别的 pad；`e3b_gnvs_probe.py:122-140`） | 无 |
| `PINR`/`GpioIo`/`GpioInt`/`_CRS`/`_PRW`/`_AEI`/`_DSM` | 无直接引用（DSDT `0x000E0004`/`0x090E0004` 0 命中；`e3b3.json:389-401` pattern 全 0） | 无任何引用（`0x000E0010`/`0x090E0010`/`GPP_E_16` 0 命中） |
| `GGPE(E4/E16)` | 若调用，group 14 不在 `{2,3,5}` → **0x6F fallback** | 同样 → 0x6F fallback |
| `CAGS`/`ISME` | 通用方法；若传入 E4 描述符会走 non-direct 分支写/读 GPIO STS/EN；**无 caller** | 同样；无 caller |
| `_L6F`/`AL6F` | `_L6F` 调 `AL6F`；`AL6F` 只处理 PSWP/WLWK/WWKP/PSW2；无 E4 | 无 E16 |

**关键区分**：`GPCL[14]` 让整个 GPP_E 组可被 AML 通用方法寻址（`GADR/GPC0/SPC0/CAGS/ISME`），
但“控制器可寻址”不等于“E4/E16 是某个 ACPI 设备的资源”。静态引用为 0，`_L6F/AL6F` 也没有
E4/E16 分支；所以两者在 AML 层都是 **orphan**（L2；不排除 SMM/EC/固件直接 MMIO，L3）。

### 3.6 层 6：实际板级物理连接（L3，未知）

- 没有公开 schematic/boardview；B3 §7/§9/§10 已独立检索，`A010D/0001` ↔ `FCRYSY2` 也未证明。
- ACPI/SMBIOS 不含 net 名；`SATA_DEVSLP_0`/`ISH_GP_7` 是 mux 名（§3.2）。
- E4 的候选故事（触摸 detect、指纹 sideband、board strap、smartcard/LTE/camera detect、SATA residual、
  USB4 retimer 等）仍是 L3；本审计不重新排序，D 负责 physical net review。
  - 指纹 formal 300-sample press（15 s）期间 E4 `RX/STS/GEN` 无变化，`gpe6F` 363.3/s
    （`fingerprint/e3b3.txt:34-35`）。这**削弱**“E4 是 USB 指纹 sideband”假设，但**不能排除**辅助 detect/wake 线；
    且 15 s 只是 15 s（phase5 brief §3.7-3.8）。
- E16 没有候选分析；可能是 NC、strap、ISH 侧未用信号、或某个器件的 IRQ/wake。完全没有证据。
- 唯一能闭合物理网络的方法是 boardview/万用表连通性（需拆机授权，非只读软件操作）或跨 SKU 对比；
  本轮不做。

---

## 4. 路由：E4/E16 → PCH GPE 0x6F

### 4.1 硬件路径图

```
                 PCH GPIO community INT34C5:00 (0xFD6A0000)
                 ┌────────────────────────────────────────────────────────────┐
 GPP_E4 (pin230) │ PADCFG0 0x00080102: PMODE=0, RXDIS=0, TXDIS=1             │
   RX=1 ─────────►│ RXEVCFG=level, RXINV=0, GPIROUTSCI=1                      │
                 │        │                                                   │
                 │        ▼                                                   │
                 │ GPI_GPE_STS.bit4 = 1   (sticky RW/1C)                     │
                 │ GPI_GPE_EN .bit4 = 1                                      │
                 │        │                                                   │
 GPP_E16 (pin242)│        │                                                   │
   RX=0 ─────────►│ PADCFG0 0x02080100: PMODE=0, RXDIS=0, TXDIS=1             │
                 │ RXEVCFG=edge, RXINV=0, GPIROUTSCI=1                       │
                 │        │                                                   │
                 │ GPI_GPE_STS.bit16 = 0  (sticky RW/1C)                     │
                 │ GPI_GPE_EN .bit16 = 1                                     │
                 │        │                                                   │
                 │        ▼                                                   │
                 │ GPP_E (group 14 / MISCCFG 0xC) 不在 GPE0_DW0/1/2           │
                 │ （MISCCFG = 2=GPP_A, 3=GPP_R, 4=GPD；no 0xC）              │
                 │        │                                                   │
                 │        ▼                                                   │
                 │ GPIO tier-2 OR = logical OR of sci_wake                   │
                 └────────┬───────────────────────────────────────────────────┘
                          ▼
        PCH GPE0_STS[127:96].bit15 = GPE 0x6F  (I/O 0x186D bit7)
        PCH GPE0_EN [127:96].bit15 = GPE 0x6F  (I/O 0x187D bit7)
                          │
                          ▼
                         SCI
                          │
                          ▼
        AML _L6F (DSDT.dsl:28729) ──► AL6F (SSDT-5.dsl:2905)
        只处理 PSWP/WLWK/WWKP/PSW2；不处理 E4/E16
```

### 4.2 证据链（L1/L2/L3）

| 环节 | 证据 | 级别 |
|---|---|---|
| E4 GPIO 输入高 | `PADCFG0.RXDIS=0/RXSTATE=1`；30 s 599/599；`e3b3.txt:53,63` | L1（30 s 窗口） |
| E4 GPE 状态/使能 | `GPI_GPE_STS=0x14` bit4=1；`GPI_GPE_EN=0x10010` bit4=1；`e3b3.txt:54` | L1 |
| GPP_E 非 direct | `MISCCFG.DW0/1/2=2/3/4`，无 `0xC`；Intel p.1106 + p.71（bits 95:0 由 GPIO block 认领） | L1/L2 |
| tier-2 OR → 0x6F | Intel p.68（bit15 是 tier-2 sci_wake OR）、p.72（EN bit15）、p.71（0x6F = 96+15） | L2 |
| PCH STS 0x6F=1 | 5 s `/dev/port` 直读 `0x186D` bit7=1（100/100），`0x187D` bit7=0（100/100）；`e3b3.txt:67`；`sample-pch.csv:2-101` | L1（5 s 窗口） |
| 0x6F 在活动 | 30 s `gpe6F` +10822（360.8/s）；`e3b3.txt:63` | L1（30 s 窗口） |
| E4 是充分源？ | `(GPI_GPE_STS & GPI_GPE_EN).bit4=1` + `GPIROUTSCI=1` → 贡献 tier-2 OR；但 0x6F 是共享 GPE，其他 tier-2 源未枚举 | L2/L3 |
| 精确 EN 状态/时序 | 5 s 窗口 `EN=0` 可能是 ACPICA dispatch/暂停窗口，但 5 s 连续 EN=0 需要机制（5 s 暂停机制不在本文范围）；30 s 期间 EN 未采样；10 s recheck 不在 raw | L3 |

> **PCH STS 的粘滞性**：`GPE0_STS` 是 `RW/1C/V` sticky；`STS=1` 可能是旧锁存。真正支持“当前源”的是
> GPIO 侧 `(STS & GEN).bit4=1` + `RX=1`，不是 PCH STS=1 本身（L2）。5 s 窗口里 `gpe6F` delta=0
> 与 EN=0 一致（可能是 dispatch/暂停窗口，但 5 s 连续 EN=0 需要机制，不在本文范围），不能反推
> “0x6F 不活动”；30 s 的 360.8/s 才是活动证据。
> DSH 的“10 s recheck delta 3632”不在 raw 文件中，本文不把它当 L1（phase5 brief §1、§3.12）。

### 4.3 MISCCFG：脚本 heuristic、官方字段、第三个 direct group 4 vs 5

**(a) 脚本 heuristic 是什么。** `phase4/scripts/e3b3_readonly_probe.py:1041-1044`：

```python
"dw0": (misccfg >> 8) & 0xF,
"dw1": (misccfg >> 12) & 0xF,
"dw2": (misccfg >> 16) & 0xF,
"contains_0xC": any(((misccfg >> s) & 0xF) == 0xC for s in (8,12,16)),
```

这三项是**同一个 32-bit MISCCFG dword 的三个 4-bit slice**；`dw0/dw1/dw2` 是脚本缩写，
**不是**三个寄存器，也不是 PADCFG 的 DW0/1/2。`E3B-INVESTIGATION/agents/A-gpio-mapping.md:357` 当初把它写成
“bits 11:8/15:12/19:16 应分别对应 GPE DW0/1/2”的**假设**，不是已证布局。

**(b) 官方字段：假设成立。** Intel TGL-LP Vol2 §27.4.3 p.1106 明确定义：

```
19:16  4h RW  GPIO Group to GPE_DW2 assignment encoding (GPE0_DW2)
15:12  3h RW  GPIO Group to GPE_DW1 assignment encoding (GPE0_DW1)
11:8   2h RW  GPIO Group to GPE_DW0 assignment encoding (GPE0_DW0)
Default: 36043200h
```

所以脚本的 shift `8/12/16` 与 Intel 字段**逐位一致**；`2/3/4` 是真实的
`GPE0_DW0/1/2`，不是“12-bit slice 的巧合”。换句话说：**“不是三个寄存器”是对的；
“不是三个 documented fields”不成立**——它们是同一个 dword 里的三个有名字的 4-bit 字段。
coreboot 的 Intel common block 也这样实现：
`MISCCFG_GPE0_DW0_SHIFT 8`、`DW1_SHIFT 12`、`DW2_SHIFT 16`（`intelblocks/gpio.c:50-55`），
`gpio_route_gpe()` 用这三个 shift 写 MISCCFG（`:860-902`）。**结论：hypothesis 被 Intel 规范确认，
不是 heuristic 被当成事实。**

**(c) 但“4 vs 5 是矛盾”仍然不成立。** 理由三条：

1. **不同 boot、不同层**：`GEI0..2/GED0..2` 在 **PNVA**（不是 GNVS）：
   `OperationRegion (PNVA, SystemMemory, PNVB, PNVL)`（`DSDT.dsl:9464-9466`），
   `GEI0..GED2` 字段在 `DSDT.dsl:9521-9526`；值 `[2,3,5]/[0,0,0]` 来自 phase-3 的另一 boot
   （`raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:41`），E3b-3 没有重读（SANV SKIP；`e3b3.json` 无 GEI）。
   MISCCFG 是 E3b-3 的硬件读。两者不是同一 boot 的同一对象。
2. **不同编号空间**：MISCCFG `DW2=4` 是 **encoding 4 = GPD**（Intel p.1106）；
   `GEI2=5` 是 AML/ACPI **group index**，不是 MISCCFG encoding。把 4 和 5 直接比较，
   等于拿“GPD 的 encoding”与“ACPI index 5”比较。GPP_E 自己就是 encoding `0xC` vs ACPI group `14`，
   两套编号本来就不等。
3. **`GPIO_CFG.DW2` 未读**：Intel 要求 `GPIO_CFG.DW2`（PMC `0x1920` bits `11:8`）与
   `MISCCFG.DW2` **编程为同一 group**（Vol2 p.68、p.71、p.121-122；GPIO_CFG 默认 `432h` → DW2=4）。
   E3b-3 只读了 GPIO community 的 MISCCFG，没有读 PMC 的 GPIO_CFG。所以**有效的第三个 direct group
   没有被 L1 闭合**：可能是 4（GPD，两寄存器一致），也可能两寄存器不一致（Intel 称路由不可靠），
   但不能断言是 5。

**(d) ACPI index 5 是什么？** phase3 F3 §6.3（`F3-intel-pinmap.md:418-420`）把
`GEI=[2,3,5]` 解释为 `2=GPP_A, 3=GPP_R, 5=GPP_S`。前两个与 GPCL 表一致：
`GPCL[2]=0x006E0000`（GPP_A 25 pads，`DSDT.dsl:9965-9974`）、
`GPCL[3]=0x00690000`（GPP_R 8 pads，`9976-9985`）。但 **index 5 不是 LP GPP_S**：
`GPCL[5]=0x006C0000`、17 pads、`[6]=0xFFFF`（无 GPIO base）（`9998-10007`）；
LP GPP_S 是 `GPCL[6]=0x006D0000`、8 pads、`[6]=0x60=96`（`10009-10018`），
正是 Linux GPP_S 的 GPIO base 96（`pinctrl-tigerlake.c:348`）。`0x006C0000` 在 `PRRE._CRS`
中只在 `PCHS==PCHH/0x04` 时暴露
（`DSDT.dsl:11741-11755`），LP 分支暴露的是 `0x006B0000`（`11756-11770`）。因此
**phase3 F3 的“5=GPP_S”没有 raw GPCL 表支持**；ACPI index 5 的硬件 group 仍是未解问题。
这也进一步说明“4 vs 5”不是同 group 比较。

**(e) 对 E4/E16 的影响：没有。** E4/E16 的 group 是 **14（ACPI）/ 0xC（MISCCFG）**。
无论第三个 direct 字段是 4（GPD）、5（某 group）还是未定，**14/0xC 都不等于 2/3/4/5**；
`contains_0xC=false`。所以 GPP_E 不在任何 direct 窗口，走 tier-2 → 0x6F 的结论不变。
第三个 direct 窗口的归属只影响 **GPE0[95:64]** 的 owner（若 4=GPD，则 GPD[11:0]→GPE[75:64]；
若 AML 的 5 是另一个 group，则 AML 给该 group 算出的 GPE number 可能不对）。
若按 phase3 F3 的读法把 5 当作 GPP_S，则第三个窗口就是 **GPD（硬件 MISCCFG=4）vs GPP_S（AML 表=5）**
的潜在错配；这会影响 GPD/GPP_S 组的 `_PRW`/GPE number，但仍**不影响 E4/E16**（group 14 不在两者中）。
由于 raw GPCL 表不支持 5=GPP_S，这只是条件性推论，不是已证事实。
这是 **GPD/GPP_S 等组的潜在固件表问题**，不是 E4/E16 的路由问题。

**(f) 如果 hypothesis 被推翻怎么办？** 它没有被推翻：Intel p.1106 明确支持 bits 11:8/15:12/19:16。
如果未来发现某版 Intel 文档把字段移到别的位置，才需要删除“MISCCFG 字段”这一段；当前不需要。

### 4.4 硬件 vs AML：为什么 `GGPE=0x6F` 不是 AML 路由 E4 的证据

**(a) `GEI/GED` 只被 AML 消费，不编程硬件。** `GEI0..2/GED0..2` 位于 PNVA
（`DSDT.dsl:9464-9466,9521-9526`），由固件在 boot 时填。它们被三个 AML 方法使用：

| 方法 | 位置 | 作用 |
|---|---|---|
| `GGPE` | `DSDT.dsl:10431-10464` | 给 `_PRW` 等算 GPE number：命中 `(GEI,GED)` → direct number；否则 **`0x6F`** |
| `CAGS` | `DSDT.dsl:10791-10818` | 非 direct 时写 **GPIO STS dword**（`GADR(group,5)+dword*4`，W1C） |
| `ISME` | `DSDT.dsl:10820-10848` | 非 direct 时读 **GPIO STS & GEN** dword，返回该 bit |

它们都只做软件地址计算/读写；**没有一个写 MISCCFG、GPIO_CFG、PADCFG 或任何路由寄存器**。
注意：`GEI/GED` **不只被 `GGPE` 使用**；`CAGS/ISME` 也用同一个表来选择“direct GPE STS”还是
“GPIO STS dword”。但三者都只是 AML 软件分支，不编程硬件——硬件路由仍然是 tier-2 OR。
`GPCL[14]` 的 `[5]=0x014C` 是 `CAGS/ISME` 用的 GPIO STS offset（`GADR(...,0x05)`），
`+0x20` 是 EN（`0x16C`）。这与硬件 tier-2 路由是两条独立的路径。

**(b) `GGPE` 的 0x6F 是 fallback，不是 identity。** `GGPE` 的逻辑是：

```
if (group, pin>>5) in {(GEI0,GED0),(GEI1,GED1),(GEI2,GED2)}:
    return direct GPE number
else:
    return 0x6F
```

所以 **任何**非 direct (group,dword) 都返回 0x6F：E16（group 14）、GPP_C、GPP_F、GPP_H 等都可能。
按 `DSDT.dsl:10431-10464` 的逻辑，`GGPE(0x090E0004)` 与 `GGPE(0x090E0010)` 都会返回 0x6F，
尽管 E4 的 STS=1、E16 的 STS=0。
**0x6F 不能标识 E4，也不能证明 E4 被 AML 路由。**

**(c) 0x6F 的“巧合”不是因果。** 硬件 0x6F 是 Intel 固定的 tier-2 master
（`GPE0_STS[127:96].bit15`，`0x6F=96+15`；Vol2 p.68/72）；AML 的 0x6F 是固件写的 fallback 常量。
两者相等只说明固件作者知道硬件 tier-2 master 的编号，并把它用作“非 direct”的返回值；
它不说明 AML 代码触发了硬件路由。即使固件把 fallback 写成 `0x00`，E4 的硬件路径仍然是 0x6F。
**硬件路由的证据是**：`GPI_GPE_STS/EN.bit4` + GPP_E 非 direct（MISCCFG）+ PCH `0x6F` STS；
**不是** `GGPE` 的返回值。

**(d) E4 不是“AML 直接/间接路径”的消费者。** DSDT/SSDT 对 `0x000E0004`/`0x090E0004`/
`GPP_E_4` 的静态命中为 0（`e3b3.json:389-401`：`le_090e0004=0`、`le_000e0004=0`、
`dword_090e0004=0`、`dword_000e0004=0`、`aei=0`、`contains_e4=false`）。
`_L6F` 只调 `AL6F`；`AL6F` 只 `ISME/CAGS` PSWP/WLWK/WWKP/PSW2（`SSDT-5.dsl:2905-2946`）。
`CPRT=0`（phase3 raw `e3b.txt:42`），所以 `P0L6..P3L6` 也不执行。E4 在 AML 层是 orphan（L2）。

### 4.5 反证/会改变结论的检查

| 观察 | 会推翻什么 | 当前状态 |
|---|---|---|
| `GPIO_CFG.DW2`（PMC `0x1920` bits 11:8）≠ MISCCFG.DW2 | 第三个 direct 窗口的一致性；不影响 E4 | 未读（L3） |
| 同 boot `GEI/GED` 与 phase3 不同 | “4 vs 5”比较的跨 boot 前提 | E3b-3 未读（L3） |
| `MISCCFG` 某字段 = `0xC` | GPP_E 变成 direct；E4→0x6F 需重做 | 本机 `contains_0xC=false`（L1） |
| PCH `0x186D` bit7 在 E4 `STS&GEN=0` 时仍为 1 | E4 不是该 0x6F 的（唯一）源 | 未做同 boot 清源实验（L3） |
| E16 出现一次 edge 后 STS=1 | E16 从“armed”变“active”；第二风暴源 | 未观测（L3） |
| E4/E16 板级连通性接到某个器件 | 层 6 从 L3 升到 L1/L2 | 需 boardview/万用表（非只读） |

---

## 5. E16：armed source 还是 orphan？

### 5.1 edge 方向/极性（L1/L2/L3）

- **L1**：`PADCFG0=0x02080100` → `RXEVCFG=1`（bits 26:25 = `01`）、`RXINV=0`（bit23）、
  `GPIROUTSCI=1`（bit19）、`PMODE=0`、`RXDIS=0`、`TXDIS=1`。
- **L2**：Intel `RXEVCFG=1h` 是 Edge，`3h` 才是 either rising/falling（Vol2 p.1142）；
  `RXINV=0` 不反相。coreboot 的 `PAD_CFG0_TRIG_EDGE_SINGLE (1<<25)` 注释“controlled by RX_INVERT”
  也支持“single edge，极性由 RXINV 选”。因此寄存器层是 **single rising edge（low→high）**。
- **L3**：板级电气极性未知。如果板上是 active-low/idle-high，这个 rising 配置就是极性错误；
  仅凭寄存器不能判断。

### 5.2 ownership / lock / STS / GEN / PADCFG（L1）

| 项 | 值 | 来源 |
|---|---|---|
| `PAD_OWN` | `00` Host（nibble 0 of `0x48`） | `e3b3.json:4728-4733`；§2.5 |
| `HOSTSW_OWN` bit16 | 0 = ACPI Mode | `0x2080`；`e3b3.txt:50` |
| `PADCFGLOCK` bit16 | 0 = PADCFG/GEN 未锁 | `0x00C2FF6F`；Intel p.1110 |
| `PADCFGLOCKTX` bit16 | 1 = GPIOTxState 锁 | `0x0003F3F4`；Intel p.1111 |
| `GPI_IS`/`GPI_IE` bit16 | 0 / 0 | `0x0/0x0` |
| `GPI_GPE_STS` bit16 | 0 | `0x14` |
| `GPI_GPE_EN` bit16 | 1 | `0x10010` |
| `PADCFG0` | `0x02080100`（GPIO input, edge, SCI） | `e3b3.txt:53`；`pinctrl:244` |
| `PADCFG1` | `0x3C`（IRQ60, TERM=0） | `pinctrl:244`；Intel p.1104 default |
| `PADCFG2` | 0 | `pinctrl:244` |

### 5.3 AML direct/indirect 路径

| 路径 | 是否存在 | 说明 |
|---|---|---|
| ACPI `_PRW`/`_CRS`/`_AEI`/`_DSM` 直接引用 E16 | **否** | `0x000E0010`/`0x090E0010`/`GPP_E_16` 0 命中 |
| `GGPE(E16)` | 若调用 → **0x6F fallback** | group 14 不在 `{2,3,5}`；fallback 不标识 pad |
| `CAGS(E16)`/`ISME(E16)` | 方法能力存在；**无 caller** | 非 direct 分支会写/读 `GPI_GPE_STS/EN` dword（`0x14C/0x16C`） |
| `_L6F`/`AL6F` | **否** | `AL6F` 只处理 PSWP/WLWK/WWKP/PSW2 |
| EC/SMM/固件直接 MMIO | **未知（L3）** | 静态 AML 0 命中不能排除 |

**结论**：E16 在寄存器层是“正常的 armed GPIO edge SCI source”；在 AML 层是 **orphan**
（无 consumer、无 `_PRW`、无 `_L6F` 分支）。它既不是“未使用/disabled”（GEN=1、SCI=1、RXDIS=0 都是非默认），
也不是“已证明 functional”（无板级 net、STS=0）。最准确的标签是 **armed orphan**（L2/L3）。

### 5.4 为什么 `STS=0` 不能证明安全

1. `GPI_GPE_STS` 是 **sticky RW/1C**（Vol2 p.1118）：一旦置位，只有写 1 才清；信号变低不会自动清。
2. `GPI_GPE_EN.bit16=1`（Vol2 p.1120）：STS 置位后会参与 GPE/SCI 生成；且 `GPIROUTSCI=1`。
3. E16 是 **edge**：一次 rising edge 就会把 STS bit16 置 1；之后即使 pad 回低，STS 仍是 1。
4. 没有 AML consumer 清 E16 的 GPIO STS：`_L6F/AL6F` 不碰它；`CAGS` 没有 caller。
5. 因此 `(GPI_GPE_STS & GPI_GPE_EN).bit16` 会保持 1 → tier-2 OR 保持 1 → PCH `GPE0_STS 0x6F`
   被持续拉高 → 与 E4 同型的 SCI 风暴可以开始。**一次 edge 就够**，不需要持续高。
   前提是运行时 PCH `GPE0_EN 0x6F` 使能；30 s 的 `gpe6F` 活动支持这一点，5 s 窗口的 `EN=0`
   是 L3 暂停窗口，不能当作稳态未使能。
6. 当前 `STS=0` 只说明“自上次清/复位以来还没有 edge”；它是**单次 sweep**，不是 30 s 时间序列。
   30 s/15 s 采样只记录 E4 的 bit4，没有 E16 的 bit16。

> 这是 L2 机制推断（sticky STS + GEN + tier-2 OR 的官方语义），不是 L1 观测。要观测到 E16 风暴，
> 需要一次 E16 edge（器件动作/板级噪声），或用授权写测试；本轮都不做。

### 5.5 为什么不建议 mask E16

- **不知道它的板级功能**：mask `GPI_GPE_EN.bit16` 可能丢掉一个合法的 wake/SCI（如果 E16 是某个器件的
  IRQ/wake/strap）。这与“因为不知道 E4 是什么就清 GEN”是同一类风险。
- **只读阶段无法验证后果**：mask 是写操作；本轮没有授权，也没有 E16 的板级/AML consumer 证据。
- **不解决根因**：mask 只关掉一个未知源，不回答“E16 接了什么、为什么固件 arm 它、谁应该清它”。
- **正确下一步是表征，不是 mask**：只读观察 E16 `RX/STS/GEN` 随时间的变化、查 AML/SMM/EC consumer、
  找 boardview/连通性；在知道它是什么之前，不应动它。
- 本审计**不建议**任何 E16 mask/写操作；也不把“E16 当前 STS=0”当成“E16 安全”。

---

## 6. E4 / E16 对比表

| 维度 | E4（GPP_E4） | E16（GPP_E16） | 依据/级别 |
|---|---|---|---|
| 芯片 pad | GPP_E4 | GPP_E16 | L1 |
| ACPI group/pin | 14 / 4（`0x000E0004`） | 14 / 16（`0x000E0010`） | L1 |
| ACPI GPIO | **324** | **336** | L1 |
| Linux pin | **230** | **242** | L1 |
| PADCFG0 地址 | `0xFD6A0AB0` | `0xFD6A0B70` | L1/L2 |
| native mux 名 | `SATA_DEVSLP_0`（Intel DEVSLP0，OD **output**） | `ISH_GP_7`（Intel ISH_GP7，I/O） | L1 |
| 当前 mode | **PMODE=0 GPIO** | **PMODE=0 GPIO** | L1 |
| 方向 | input（RXDIS=0/TXDIS=1） | input（RXDIS=0/TXDIS=1） | L1 |
| RXSTATE | **1**（高） | **0**（低） | L1（快照） |
| RXEVCFG | **0 = level** | **1 = edge（single）** | L1 |
| RXINV | 0（active-high） | 0（rising） | L1/L2 |
| 路由 | SCI=1；IOAPIC/SMI/NMI=0 | SCI=1；IOAPIC/SMI/NMI=0 | L1 |
| PADCFG1 | `0x30`（IRQ48, TERM=0） | `0x3C`（IRQ60, TERM=0） | L1 |
| PAD_OWN | `00` Host | `00` Host | L1 |
| HOSTSW_OWN | bit4=0（ACPI） | bit16=0（ACPI） | L1 |
| PADCFGLOCK | bit4=0 | bit16=0 | L1 |
| PADCFGLOCKTX | bit4=1（TX state） | bit16=1（TX state） | L1 |
| GPI_IS/IE | 0/0 | 0/0 | L1 |
| GPI_GPE_STS | **bit4=1** | **bit16=0** | L1（E16 单次） |
| GPI_GPE_EN | **bit4=1** | **bit16=1** | L1 |
| AML 静态引用 | 无（`contains_e4=false`） | 无（0 命中） | L1/L2 |
| `GGPE` 若调用 | 0x6F（fallback） | 0x6F（fallback） | L2 |
| 板级 net | **未知（L3）** | **未知（L3）** | L3 |
| 当前状态 | **已断言源**（level-high） | **armed, unasserted**（edge） | L1/L2 |

---

## 7. 对 DSH / PIN-IDENTITY / prior docs 的更正

| # | 旧说法 | 判定 | 证据 |
|---:|---|---|---|
| 1 | `PIN-IDENTITY.md:9,41`：`SATA_DEVSLP_0` 是“平台信号名/板级功能名” | **L4**：这是 Intel native mux 名，不是板级 net | Intel Vol1 p.159；`pinctrl-tigerlake.c:289`；`PMODE=0` |
| 2 | `PIN-IDENTITY.md:41`：“SATA 设备睡眠状态输入” | **L4**：native DEVSLP0 是 PCH **open-drain output**，方向相反 | Intel Vol1 p.159 |
| 3 | PIN-IDENTITY/DSH 口径：“E16 = ISH_GP_7”被当作板级功能 | **L4**：native mux 名；ISH 不是 owner | Intel Vol1 p.105；`PAD_OWN=0`、`HOSTSW=0`、`PMODE=0` |
| 4 | `PIN-IDENTITY.md:51`：“持续高是风暴的直接机制” | **L2/L3**：30 s 599/599 是观测；level/sticky 机制是推断；A/B 模型仍未闭合 | `e3b3.txt:63`；phase5 brief §3.10 |
| 5 | `PIN-IDENTITY.md:52` 把“GEN0 可行且安全”列为待验证 | **L3（仍未闭合）**：GEN 可写未测；E16 未处理；不能说安全 | §2.6、§5 |
| 6 | prior（I3/E-plan）：“`PADCFGLOCK` 只覆盖 PADCFG，不锁 GEN” | **L4（更正）**：Intel p.1110 明说 PADCFGLOCK=1 会锁 `GPI_GPE_EN`；本机 bit=0 才没锁 | Intel Vol2 p.1110；`e3b3.txt:50` |
| 7 | `J3-redteam.md:49,186`：E16 `PAD_OWN` 在 `0x44` 还是 `0x48` 未定 | **已闭合**：nibble 布局，E16 在 `0x48` nibble0；`0x44` 是 E8–E15 | Intel p.1108；Linux `PADOWN_BITS=4`；§2.5 |
| 8 | `phase4/C-compat-matrix.md:121`：E16 `PADCFG0/1`、`PAD_OWN`、`PADCFGLOCK` 未读 | **已闭合**：本审计已读；E16 = GPIO input edge SCI，GEN=1/STS=0，TX lock | `e3b3.txt:53`；`pinctrl:244` |
| 9 | phase3 F3 §6.3：“GEI 5 = GPP_S” | **未证实/更正**：`GPCL[5]` 是 `0x006C0000`/17 pads；LP GPP_S 是 `GPCL[6]` `0x006D`/8 pads | `DSDT.dsl:9998-10018`；`11741-11770` |
| 10 | “MISCCFG dw2=4 vs GEI2=5 是路由矛盾” | **未证实**：不同 boot、不同编号空间；`GPIO_CFG.DW2` 未读；对 E4 无影响 | §4.3；Intel p.1106；`DSDT.dsl:9464-9526` |
| 11 | “`GGPE(E4)=0x6F` 证明 E4 路由” | **L4**：0x6F 是任何非 direct group 的 fallback；不标识 pad | `DSDT.dsl:10431-10464`；§4.4 |
| 12 | DSH/报告口径（若有）：“`STS=0` 说明 E16 安全” | **L4**：sticky W1C + GEN=1 + edge；一次 edge 可锁存 | Intel p.1118/1120；§5.4 |
| 13 | “`PAD_OWN=0` = ACPI ownership” | **L4**：00 = Host（ACPI **或** GPIO Driver）；ACPI mode 看 HOSTSW_OWN=0 | Intel p.1108/1113 |
| 14 | DSH/报告口径（若有）：“pinmux UNCLAIMED = 没有 consumer” | **L3（限定）**：只证明采样时没有 Linux pinctrl/gpiolib consumer | phase5 brief §3.5；§2.10 |
| 15 | DSH/报告口径（若有）：“599/599 RX=1 = 永远高” | **L4（措辞）**：只是 30 s 窗口（+15 s 指纹窗口） | `e3b3.txt:63`；`fingerprint/e3b3.txt:35` |

---

## 8. 未解决的映射问题与只读下一步

| # | 问题 | 现状 | 只读下一步（或标注不可只读） |
|---:|---|---|---|
| U1 | `GPIO_CFG.DW2`（PMC `0x1920` bits 11:8）是否 = MISCCFG.DW2=4？ | 未读 | 只读 `/dev/mem` PMC BAR + `0x1920`；需地址 guard |
| U2 | E3b-3 同 boot 的 `GEI0..2/GED0..2`？ | 未读（SANV SKIP） | 只读 PNVA `+0xA0..0xA5`；需同 boot |
| U3 | ACPI group index 5 对应哪个硬件 group？ | 未定；GPCL[5]=0x6C/17 pads，不是 LP GPP_S | 只读 `_CRS`/GPCL 映射 + `GPIO_CFG` 读 |
| U4 | 第三个 direct 窗口的 owner 是 GPD 还是别的？ | 未闭合 | 依赖 U1/U3 |
| U5 | E16 的板级 net/function？ | 未知 | boardview/万用表（非只读）或跨 SKU |
| U6 | E4 的板级 net/function？ | 未知；候选 L3 | 同上；D 负责 |
| U7 | E16 是否曾/会 edge？ | 只有单次 sweep（STS=0） | 1 kHz 只读采样 E16 RX/STS/GEN |
| U8 | GEN bit4/16 是否可写/被 SMM 锁？ | PADCFGLOCK=0，但未测写 | 授权后的 no-op RMW 写测试（本轮不做） |
| U9 | 0x6F 的其它 tier-2 源？ | 共享 GPE，未枚举 | 全 GPP 组 sweep + 同 boot STS/EN |
| U10 | SMM/EC 是否消费 E4/E16？ | 静态 AML 0 命中；SMM/EC 未排除 | 只读 ACPI/DSDT/SSDT/SMM 表搜索；SMM 需固件分析 |
| U11 | E4/E16 的精确 ball/pad？ | 封装级 GPP_E4/E16；ballmap 未公开 | 公开 Intel xlsx/boardview（不可得） |
| U12 | 实际电气极性？ | 配置 level/edge + RXINV=0；板级极性未知 | boardview/示波器（非只读） |

**不做**：不 mask E16；不写 GEN/CAGS/STS；不改 EFI/ACPI/BIOS/EC/NVRAM；不 reboot/Linux；
不执行修复代码。任何写测试都需要单独授权、回滚方案和同 boot 读回。

---

## 9. 来源索引

### 9.1 本地原始/固件

| 内容 | 位置 |
|---|---|
| E3b-3 control/sweep/E16 | `phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/run/e3b3.txt:49-54`；`run/e3b3.json:4696-4752,5693-5725` |
| E3b-3 30 s 基线 | `run/e3b3.txt:62-63`；`run/samples/sample-baseline.csv:1,600` |
| E3b-3 PCH 5 s | `run/e3b3.txt:66-68`；`run/samples/sample-pch.csv:1,101` |
| pinctrl/pinmux | `capture/pinctrl-INT34C5-00-pins.txt:232,244`；`capture/pinctrl-INT34C5-00-pinmux-pins.txt:233,245` |
| 指纹 300 样本 | `fingerprint/e3b3.txt:34-35` |
| DSDT `GPCL/GGPE/GADR/CAGS/ISME` | `DSDT.dsl:9941-10140,10401-10464,10791-10848` |
| DSDT PNVA/GEI/GED | `DSDT.dsl:9464-9466,9521-9526` |
| DSDT `_L6F` | `DSDT.dsl:28729-28770` |
| SSDT-5 `AL6F` | `SSDT-5.dsl:2905-2946` |
| FACP GPE0 | `FACP-1.dsl:39-45,147-152`（GPE0 `0x1860`，len `0x20`，byte access） |
| phase3 PNVA 值 | `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:41`（`GEI=[2,3,5] GED=[0,0,0]`） |
| phase3 CPRT | 同上 `:42`（`CPRT=0`） |

### 9.2 Intel（TGL-LP 专用）

| 内容 | 位置 |
|---|---|
| MISCCFG `GPE0_DW0/1/2` | Vol2 `631120-002.pdf` p.1106（§27.4.3；default `36043200h`） |
| PAD_CFG0 字段 | Vol2 p.1142-1143（§27.4.90；RXEVCFG/PMODE/RXDIS/TXDIS/SCI/RXSTATE） |
| PADCFGLOCK/TX | Vol2 p.1110-1112（§27.4.15-18；PADCFGLOCK 锁 GPI_GPE_EN；TX 只锁 GPIOTxState） |
| PAD_OWN | Vol2 p.1107-1108（§27.4.7-12；2-bit 字段/nibble） |
| HOSTSW_OWN | Vol2 p.1112-1113（§27.4.19-20；0=ACPI/1=GPIO Driver） |
| GPI_IS/IE GPP_E | Vol2 p.1099（offset 汇总）、p.1115/1116（§27.4.24/27） |
| GPI_GPE_STS/EN GPP_E | Vol2 p.1099、p.1118/1120（§27.4.30/33；sticky W1C；GEN 需 SCI） |
| GPE0 tier-2 | Vol2 p.68/71/72（§4.2.13/14；bit15 = tier-2 OR；bits 95:0 由 GPIO block 认领） |
| GPIO_CFG | Vol2 p.121-122（§4.3.72；PMC `0x1920`，default `432h`，DW0/1/2） |
| PAD_CFG_DW1 默认 | Vol2 p.1103-1104（E4 `30h`、E16 `3Ch`） |
| TERM/INTSEL | Vol2 p.980（TERM 0/4/C/F；INTSEL 8-bit RO） |
| DEVSLP0 | Vol1 `631119-007.pdf` p.159（`GGPP_E4/DEVSLP0`，OD output）、p.161（pin defaults to GPIO） |
| ISH_GP7 | Vol1 p.105（`GPP_E16 / ISH_GP7`，I/O，“ISH GPIO 7”） |

### 9.3 Linux / coreboot

| 内容 | 位置 |
|---|---|
| `REVID`/`PADBAR`/`PAD_OWN`/PADCFG0 字段 | Linux v6.18 `pinctrl-intel.c:35-37,48-53,58-88` |
| pad stride | 同上 `:178-195`（`padno * nregs * 4`，TGL nregs=4） |
| lock 语义 | 同上 `:250-300`（`PAD_LOCKED`/`PAD_LOCKED_TX`） |
| pinctrl 文本格式 | 同上 `:344-397`（`intel_pin_dbg_show`） |
| REVID 阈值 | 同上 `:1606-1612`（`>=0x94` → debounce/1K PD；全 1 = absent） |
| pin 230/242、GPP_E | Linux `pinctrl-tigerlake.c:289,301,359` |
| MISCCFG shifts/route | coreboot `intelblocks/gpio.c:50-55,860-902` |
| 4 DW/pad | coreboot `tigerlake/gpio_defs.h:8` |

### 9.4 被本审计更正的 prior docs

- `PIN-IDENTITY.md:9,30,41,51,52`（native 名/方向/安全表述）。
- `phase3/F3-intel-pinmap.md:418-420`（GEI 5=GPP_S 未证实）、`:289-290`（PADCFGLOCK/TX 与 GEN 写前提的表述需按 Intel p.1110 细化）。
- `phase3/I3-experiment-value.md:610`（“不必然锁 GPI_GPE_EN”与 Intel p.1110 不符）。
- `phase4/E-linux-plan-v2.md:497`（“PADCFGLOCK 不等于 GEN 锁”的表述需按 Intel p.1110 细化）。
- `phase3/J3-redteam.md:49,186`（E16 PAD_OWN 0x44/0x48 未定）。
- `phase4/C-compat-matrix.md:121`、`phase4/F-redteam.md:140-148`（E16 未表征）。

---

## 10. 一句话给主会话

**E4 与 E16 都是固件配置的 GPP_E GPIO 输入 + SCI：E4 是 level-high 且已断言（STS/GEN/PCH 0x6F 均置位），
E16 是 single-edge、GEN=1/STS=0 的 armed orphan。二者都不在 MISCCFG direct 窗口（DW0/1/2=2/3/4，无 0xC），
经 PCH GPIO tier-2 OR 汇到 GPE 0x6F；这是硬件路径，不是 AML `GGPE`。`SATA_DEVSLP_0`/`ISH_GP_7` 只是
Intel mux 名，不是板级网名；PADCFGLOCKTX 只锁 TX state，GEN 可写仍未证明；`dw2=4 vs GEI2=5` 是跨 boot、
跨编号的比较，GPIO_CFG.DW2 未读，不能升级为路由矛盾。E16 不得因 STS=0 被当作安全，也不建议 mask。**

---

*End of C. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no reboot/Linux; no repair code.*
