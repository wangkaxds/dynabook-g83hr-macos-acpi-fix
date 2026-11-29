# A2 — 寄存器解码审计：GPP_E_4 的 PADCFG0/1、HOSTSW_OWN、PAD_OWN

> 第二轮独立复核。只读：未写任何寄存器、未改 EFI/ACPI/BIOS、未重启、未修改 `e3b_gnvs_probe.py`。
> 审计对象（E3b 快照，2026-11-28T10:21:00Z）：
> `PADCFG0=0x00080102`、`PADCFG1=0x00000030`、`HOSTSW_OWN=0x00002080`、`PAD_OWN=0x00000000`；
> 辅以 `GPI_GPE_STS=0x00000014`、`GPI_GPE_EN=0x00010010`。

## 0. 结论摘要

| # | 问题 | 结论 | 级别 |
|---:|---|---|---|
| 1 | RXSTATE / TXSTATE 顺序 | **RXSTATE = bit1，TXSTATE = bit0** | L1 |
| 2 | PMODE 宽度 | **TGL-LP 为 3 bit：bits 12:10**；bit13 保留/0。Linux 的 `GENMASK(13,10)` 是跨 SoC 超集，不改变本机结论 | L2（本值 PMODE=0 为 L1） |
| 3 | RXEVCFG 编码 | `0=level, 1=edge single, 2=disabled, 3=edge both`；本值 **0 = level** | L1 |
| 4 | RXINV | **bit23 = 0**，不反相；结合 RXEVCFG=0 → **level-active-high** | L1 |
| 5 | SCI/SMI/NMI/IOAPIC | **SCI=1（bit19）**；SMI=0、NMI=0、IOAPIC=0 | L1 |
| 6 | RXDIS / TXDIS | **RXDIS=0（输入使能）、TXDIS=1（输出关闭）→ 纯输入** | L1 |
| 7 | PADCFG1 `0x30` | **INTSEL=0x30=48**（GPP_E4 的 IOAPIC IRQ）；**TERM=0、TERM_UP=0 → 无内部 pull**。不是 pull 设置 | L1（字段） / L2（IRQ48 语义） |
| 8 | HOSTSW_OWN / PAD_OWN packing | HOSTSW_OWN **1 bit/pad**（GPP_E → `0xBC`，bit4=0=ACPI）；PAD_OWN **4 bit/pad**（GPP_E → `0x40`，pin4 nibble=0=host）。DSDT 的 GGPO 只读 nibble 的低 2 bit，不是 2-bit packing | L1/L2 |

**一句话结论**：GPP_E_4 当前是 **GPIO 模式、纯输入、内部无上下拉、RX 为高**；它被配置为 **level-active-high 的 SCI/GPE**，且 **由 ACPI 固件所有**（不是 OS GPIO driver，也不是 CSME）。`PADCFG1=0x30` 是 **INTSEL=0x30（IRQ48）**，不是上拉/下拉。它**不是** native `SATA_DEVSLP_0`（PMODE=0），也不是输出。

---

## 1. 证据等级与审计边界

- **L1 observed**：直接从本地文件、原始数据或公开源码/URL 读到的值或定义，附路径/行号/URL。
- **L2 high-confidence inference**：多个独立来源一致，但有一个通用/跨平台来源不完全一致，或需要组合推导。
- **L3 hypothesis**：合理但未证明；给出证明/反证方法。
- **L4 excluded**：已被证据否定；给出测试或反例。

**边界说明**：

1. 本报告在 macOS 上完成，**没有也不可能重新读取本机 MMIO**。因此：
   - 原始数据文件中的值 → 对“该文件记录了这些值”是 L1；
   - “这些值就是 2026-11-28T10:21Z 的真实硬件状态” → L2（读取路径可信、值自洽，但没有第二次独立读取）；
   - “现在的硬件状态仍相同” → 未验证（L3），因为寄存器可被固件/OS 改变。
2. 本地 DSDT 行号绑定到 `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`，其 `DSDT.aml` SHA256 = `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`。
3. 脚本行号绑定到 `E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py`，SHA256 前缀 `97caf41e…`（raw-data 的 `script-sha256.txt`）。
4. 原始值绑定到 `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` 第 77–84 行；JSON 键为 `padcfg.*`。

---

## 2. 位域复核（逐位）

### 2.1 PADCFG0（`0xFD6A0AB0`，值 `0x00080102`）

| Bits | 字段 | 本值 | 含义 | 独立来源 |
|---:|---|---:|---|---|
| 31:30 | PADRSTCFG | 0 | PWROK 复位 | Intel TGL `GpioRegs.h` `B_GPIO_PCR_RST_CONF`；Linux `PADCFG0_...`；coreboot `PAD_CFG0_RESET_MASK` |
| 29 | RXPADSTSEL | 0 | — | Linux `PADCFG0_RXPADSTSEL_MASK`；coreboot |
| 28 | RXRAW1 | 0 | 不强制 RX=1 | Intel `B_GPIO_PCR_RX_RAW1 BIT28`；DSDT `SRXO` skip28 |
| 27 | NAFVWE | 0 | — | coreboot `PAD_CFG0_NAFVWE_ENABLE` |
| 26:25 | **RXEVCFG** | 0 | **level** | Intel `B_GPIO_PCR_RX_LVL_EDG (BIT26\|BIT25)`；Linux `GENMASK(26,25)`；DSDT `DIPI` skip15→RCFG 2 bit |
| 24 | PREGFRXSEL | 0 | 无 glitch filter | Linux `PADCFG0_PREGFRXSEL`；coreboot |
| 23 | **RXINV** | 0 | 不反相 | Intel `B_GPIO_PCR_RXINV BIT23`；Linux；DSDT `GGII/SGII` bit23 |
| 22:21 | RXTENCFG | 0 | — | coreboot `PAD_CFG0_RXTENCFG_MASK (3<<21)` |
| 20 | GPIROUTIOAPIC | 0 | 不路由 IOAPIC | Intel `B_GPIO_PCR_RX_APIC_ROUTE BIT20`；DSDT `SGRA` bit20 |
| 19 | **GPIROUTSCI** | 1 | **路由 SCI** | Intel `B_GPIO_PCR_RX_SCI_ROUTE BIT19`；Linux `PADCFG0_GPIROUTSCI` |
| 18 | GPIROUTSMI | 0 | 不路由 SMI | Intel `B_GPIO_PCR_RX_SMI_ROUTE BIT18` |
| 17 | GPIROUTNMI | 0 | 不路由 NMI | Intel `B_GPIO_PCR_RX_NMI_ROUTE BIT17` |
| 13:10 | **PMODE** | 0 | **GPIO** | Intel `B_GPIO_PCR_PAD_MODE (BIT12\|BIT11\|BIT10)`；DSDT `GPMV/SPMV` 3 bit；coreboot 默认 3 bit |
| 9 | **GPIORXDIS** | 0 | RX 使能 | Intel `B_GPIO_PCR_RXDIS BIT9`；DSDT `DIPI` RDIS bit9 |
| 8 | **GPIOTXDIS** | 1 | **TX 关闭** | Intel `B_GPIO_PCR_TXDIS BIT8` |
| 1 | **GPIORXSTATE** | 1 | **RX 高** | Intel `B_GPIO_PCR_RX_STATE BIT1`；Linux `BIT(1)`；DSDT `GGIV` skip1 |
| 0 | **GPIOTXSTATE** | 0 | TX 低（但已关闭） | Intel `B_GPIO_PCR_TX_STATE BIT0`；Linux `BIT(0)`；DSDT `GGOV` bit0 |

**PMODE 宽度的独立判定**：

- Intel Tiger Lake 官方 `TigerlakeSiliconPkg/Include/Register/GpioRegs.h`（edk2-devel patch，2021-02-04）明确：
  `#define B_GPIO_PCR_PAD_MODE (BIT12 | BIT11 | BIT10)`，`N_GPIO_PCR_PAD_MODE 10` → **3 bit**。
- 本机 DSDT 的 `GPMV`（`DSDT.dsl:10653-10667`）读 PADCFG0 时 `skip 10, width 3`；`SPMV`（`10669-10688`）同样写 3 bit → **3 bit**。
- coreboot TGL 的 `Kconfig` 没有 `select SOC_INTEL_COMMON_BLOCK_GPIO_PMODE_4BITS`；common `gpio_defs.h` 在该 config 未选时 `PAD_CFG0_MODE_BIT_WIDTH = _BIT_WIDTH(3)` → **3 bit**。
- Linux `pinctrl-intel.c` 使用 `PADCFG0_PMODE_MASK GENMASK(13,10)`（4 bit），但这是跨 CNL/TGL/ADL/… 的通用超集；TGL 的 bit13 在该 SoC 上保留/0。
- **结论 L2**：TGL-LP 的 PMODE 是 3 bit（12:10）；Linux 的 4-bit mask 不应被当作 TGL 的字段宽度。对 `0x00080102`，bits 13:10 全 0，所以两种宽度都得 `PMODE=0`（**L1**）。

### 2.2 PADCFG1（`0xFD6A0AB4`，值 `0x00000030`）

| Bits | 字段 | 本值 | 含义 | 独立来源 |
|---:|---|---:|---|---|
| 13 | TERM_UP | 0 | 无上拉方向 | Intel `B_GPIO_PCR_TERM (BIT13\|BIT12\|BIT11\|BIT10)`；Linux `PADCFG1_TERM_UP BIT13` |
| 12:10 | TERM | 0 | **无终端/无内部 pull** | Intel 同上；Linux `PADCFG1_TERM_MASK GENMASK(12,10)` |
| 9:8 | IOSTERM | 0 | — | coreboot `PAD_CFG1_IOSTERM_MASK (0x3<<8)` |
| 6:0 | **INTSEL** | `0x30` (48) | **GPIO 中断选择 = IRQ 48** | Intel `B_GPIO_PCR_INTSEL 0x7F`；coreboot `PAD_CFG1_IRQ_MASK 0xff` + `gpio_configure_itss()` |
| 7 | 保留（TGL 7-bit 字段） | 0 | — | Intel 字段只到 bit6；coreboot 的 0xff 是超集 |
| 17:14 | IOSSTATE（若实现） | 0 | — | coreboot common `PAD_CFG1_IOSSTATE_MASK (0xf<<14)` |
| 25 | TOL | 0 | 3.3 V（非 1.8 V tolerant） | coreboot `PAD_CFG1_TOL_MASK BIT25` |

**`0x30` 的正确含义**：

- `0x30 = 0b0000_0000_0011_0000`，置位的是 bit4、bit5；两者都在 **INTSEL[6:0]** 内 → `INTSEL=0x30=48`。
- coreboot TGL `gpio_defs.h` 定义 `GPP_E4_IRQ 0x30`；`gpio_configure_itss()` 把 `PADCFG1 & PAD_CFG1_IRQ_MASK` 直接当 IRQ 号 → 与 `0x30` 完全吻合。
- **TERM 字段（13:10）= 0**，所以 **没有内部上拉/下拉**；`0x30` 不是 pull 设置。
- `PADCFG0` 的 `GPIROUTIOXAPIC`（bit20）= 0，所以 direct IRQ 当前未启用；`INTSEL=0x30` 只是该 pad 的固定 IRQ 号/固件遗留值，不表示 IRQ 正在路由。

**关于 coreboot “PADCFG1 bit4 = ownership” 注释**：

- coreboot `intelblocks/gpio_defs.h` 有 `PAD_CFG_OWN_GPIO_DRIVER (1 << 4)`，`gpio.c` 的 `gpio_configure_owner()` 注释说“The 4th bit in pad_config 1 (RO) is used to indicate if the pad needs GPIO driver ownership”。
- 但这是 **coreboot 的 `pad_config[1]` 软件表位**：`PAD_DW1_MASK` 不包含 bit4，`gpio_configure_pad()` 不会把它写入硬件；实际写的是 `HOSTSW_OWN`。
- Intel TGL 的 `GpioRegs.h` 只定义 `B_GPIO_PCR_INTSEL 0x7F` 和 `B_GPIO_PCR_TERM`，**没有把 bit4 定义为 ownership**；`0x30` 与 `GPP_E4_IRQ=0x30` 的吻合也支持 bit4 只是 IRQ 号的一部分。
- **结论 L2**：不要把 `PADCFG1[4]` 当作 ownership；TGL 的 ownership 看 `HOSTSW_OWN` 和 `PAD_OWN`。若未来 TGL EDS 明确 bit4 另有 RO ownership 语义，需要重新评估（见 §7 反证）。

### 2.3 HOSTSW_OWN 与 PAD_OWN 的 packing

| 机制 | 粒度 | 组内布局 | GPP_E 偏移 | pin4 字段 | 本值 | 语义 |
|---|---|---|---|---|---|---|
| **HOSTSW_OWN** | **1 bit/pad** | 每 32 pad 一个 dword；组寄存器 `0xB0 + 4*reg_num` | `0xBC`（reg_num=3） | bit4 | 0 | **0 = ACPI/BIOS；1 = host/OS GPIO driver** |
| **PAD_OWN** | **4 bit/pad** | 每 8 pad 一个 dword；组内 nibble `(pin%8)*4` | `0x40`（GPP_E 组起始） | dword0，bits 19:16 | 0 | **0 = host（非 CSME）**；非 0 = 非 host |

**HOSTSW_OWN 证据链**：

- Intel TGL `GpioRegsVer2.h`：`R_GPIO_VER2_PCH_LP_GPIO_PCR_GPP_E_HOSTSW_OWN 0xBC`。
- Linux `TGL_LP_HOSTSW_OWN 0x0b0`，`offset = hostown_offset + padgrp->reg_num*4`；GPP_E 是 **Linux community index 2**（coreboot `COMM_4`，PCR port `0x6A`）的第 4 个 group（reg_num=3）→ `0xB0+0xC=0xBC`；`intel_pad_acpi_mode()` 返回 `!(hostown & BIT(pin-group_base))`。
- DSDT `GHPO/SHPO`（`10690-10730`）：地址 `GADR(group,3) + (pin>>5)*4`，bit `pin&0x1F`；1 bit/pad。
- 本值 `0x00002080`：bit7=1、bit13=1、**bit4=0** → GPP_E4 为 ACPI；E7/E13 为 OS。

**PAD_OWN 证据链**：

- Linux `pinctrl-intel.c`：`PADOWN_BITS 4`，`PADOWN_SHIFT(p)=((p)%8*4)`，`PADOWN_MASK(p)=GENMASK(3,0)<<shift`；`intel_pad_owned_by_host()` 返回 `!(readl(padown) & mask)`。
- Intel TGL `GpioRegsVer2.h` 的组偏移：GPP_C `0x20`、GPP_F `0x2C`、GPP_E `0x40`。按 **4 bit/pad + 4-byte 对齐** 计算：GPP_C 24 pad = 96 bit = 12 B → `0x2C`；GPP_F 25 pad = 100 bit = 12.5 B → 对齐 16 B → `0x3C`；HVCMOS 6 pad = 24 bit = 3 B → 对齐 4 B → `0x40`。**完全吻合**；若按 2 bit/pad，GPP_C 只到 `0x26`/`0x28`，不会到 `0x2C`。→ **4 bit/pad 是 L1/L2**。
- DSDT `GGPO`（`10732-10746`）：`GADR(group,4) + (pin>>3)*4`，`(TEMP >> ((pin&7)*4)) & 0x03`。这是 **读 4-bit nibble 的低 2 bit**，不是 2-bit packing。对 pin4：dword0，bits 19:16（低 2 bit 为 bits 17:16）；本值 0 → 0。
- 本值 `0x00000000`：所有 nibble 为 0 → 所有 pad 为 host（非 CSME）；pin4 的 nibble=0 → host/ACPI。
- **鲁棒性**：整个 dword 为 0，所以即使按 2-bit packing 解读（bits 9:8 而不是 19:16），pin4 仍是 0；**packing 的争议不改变本值“host/ACPI”的结论**。这也是本报告敢把 PAD_OWN 结论标为 L1 的原因之一。

### 2.4 三个“看起来像错误”的点，结论相反

| 说法 | 判定 | 理由 |
|---|---|---|
| “Linux 用 4-bit PMODE，所以 TGL 也是 4-bit” | **L4 excluded** | Intel TGL `GpioRegs.h`、DSDT `GPMV/SPMV`、coreboot TGL 都是 3-bit；Linux mask 是跨 SoC 超集 |
| “PADCFG1 bit4=1 表示 GPIO driver owned” | **L3（不采纳）** | Intel TGL 把 bits6:0 定义为 INTSEL；`0x30=IRQ48` 与 `GPP_E4_IRQ` 吻合；coreboot 的 bit4 是软件表位，不写硬件 |
| “DSDT 按 2 bit/pad 读 PAD_OWN，所以硬件是 2 bit/pad” | **L4 excluded** | DSDT 只 mask 0x03；硬件字段是 4 bit；EDK2 偏移算术与 Linux `PADOWN_BITS=4` 一致 |

---

## 3. 独立解码

### 3.1 PADCFG0 = `0x00080102`

二进制：`0000 0000 0000 1000 0000 0001 0000 0010`

| 字段 | 计算 | 结果 |
|---|---|---|
| PADRSTCFG | `(v>>30)&3` | 0 = PWROK |
| RXEVCFG | `(v>>25)&3` | 0 = **level** |
| RXINV | `(v>>23)&1` | 0 = **不反相** |
| ROUTE | `(v>>17)&0xF` | `0b01000` = **SCI only**（bit19） |
| PMODE | `(v>>10)&0x7`（TGL 3-bit） | 0 = **GPIO** |
| RXDIS | `(v>>9)&1` | 0 = **RX 使能** |
| TXDIS | `(v>>8)&1` | 1 = **TX 关闭** |
| RXSTATE | `(v>>1)&1` | 1 = **RX 高** |
| TXSTATE | `v&1` | 0 = TX 低（但已关闭） |

**方向判定**：`TXDIS=1` 关闭输出缓冲，`RXDIS=0` 使能输入 → **纯输入**。`TXSTATE=0` 只是“若输出使能会驱动低”，当前不驱动。**L1**。

**电平判定**：`RXINV=0`，`RXSTATE=1` → **RX 为高**。**L1**（对快照）。

**触发判定**：`RXEVCFG=0` + `RXINV=0` → **level-active-high**。**L1**（编码）/ **L2**（电气语义）。

**路由判定**：`SCI=1`，`SMI=NMI=IOAPIC=0` → **只路由 SCI**。**L1**。

### 3.2 PADCFG1 = `0x00000030`

| 字段 | 计算 | 结果 |
|---|---|---|
| INTSEL | `v & 0x7F` | **0x30 = 48** |
| TERM | `(v>>10)&0x7` | 0 |
| TERM_UP | `(v>>13)&1` | 0 |
| 结论 | — | **无内部 pull；direct IRQ 号为 48，但当前 IOAPIC 路由位=0** |

### 3.3 HOSTSW_OWN = `0x00002080`，PAD_OWN = `0x00000000`

| 寄存器 | 计算 | 结果 |
|---|---|---|
| HOSTSW_OWN | `(v>>4)&1` | **0 = ACPI/BIOS** |
| PAD_OWN | `(v >> ((4%8)*4)) & 0xF` = `(v>>16)&0xF` | **0 = host（非 CSME）** |
| 其他 HOSTSW 位 | bit7=1、bit13=1 | GPP_E7/E13 为 OS；与 E4 无关 |
| 其他 PAD_OWN nibble | 全 0 | 该组所有 pad 为 host |

**所有权合并**：`PAD_OWN=0` 表示 host 侧（不是 CSME）；`HOSTSW_OWN=0` 表示 host 侧由 **ACPI** 而不是 OS GPIO driver 控制。→ **ACPI 固件所有**。**L1（位值）/ L2（组合语义）**。

### 3.4 GPE 状态/使能

| 寄存器 | 值 | 置位 | 含义 |
|---|---:|---|---|
| `GPI_GPE_STS` `0xFD6A014C` | `0x00000014` | bit2、**bit4** | GPP_E2、**GPP_E4** 的 GPE 状态置位 |
| `GPI_GPE_EN` `0xFD6A016C` | `0x00010010` | **bit4**、bit16 | **GPP_E4 使能**；GPP_E16 使能但 STS=0 |

→ 在该快照中，**GPP_E4 是 GPP_E 组内唯一“STS=1 且 EN=1”的 pad**；GPP_E2 只有 STS，GPP_E16 只有 EN。**L1**。

### 3.5 状态总表

| 维度 | 值 | 级别 |
|---|---|---|
| 方向 | **输入**（TXDIS=1，RXDIS=0） | L1 |
| TX | 输出关闭；TXSTATE=0（不驱动） | L1 |
| RX | **高**（RXSTATE=1；RXINV=0） | L1（快照） |
| 触发 | **level**（RXEVCFG=0） | L1 |
| 极性 | **active high**（RXINV=0） | L1/L2 |
| 路由 | **SCI only**（bit19=1；SMI/NMI/IOAPIC=0） | L1 |
| GPE | E4 STS=1、EN=1；2-tier master 0x6F | L1（寄存器）/ L2（完整路径） |
| 所有权 | **ACPI/BIOS**（HOSTSW bit4=0；PAD_OWN=0=host） | L1/L2 |
| 内部 pull | **无**（TERM=0、TERM_UP=0） | L1 |
| PMODE | **GPIO**（0） | L1 |
| 复位 | PWROK（PADRSTCFG=0） | L1 |
| RXRAW1 / PREGFRXSEL / NAFVWE | 全 0 | L1 |

---

## 4. 地址与身份核对

### 4.1 地址推导

绑定条件：`PNVA.PCHS=2`（PCH-LP，选 `GPCL` 而非 `GPCH`）、`LPCB=0xFD000000`、`GPCL[14]`。

| 地址 | 推导 | 依据 |
|---:|---|---|
| `0xFD6A0000` | `LPCB 0xFD000000 + community 0x006A0000` | DSDT `GPCL[14]`（`10097-10106`）；e3b.txt `PNVA` |
| `0xFD6A0A70` | `+ PADBAR/PADCFG 组偏移 0x0A70` | DSDT `GPCL[14]`；Intel TGL `GPP_E_PADCFG_OFFSET 0xA70` |
| `0xFD6A0AB0` | `+ pin4*0x10 = 0x40` | DSDT `GPC0`（`10466-10478`）；Intel `S_GPIO_PCR_PADCFG 0x10` |
| `0xFD6A0AB4` | `PADCFG0 + 4` | DSDT `GPC1`（`10499-10512`）；Intel |
| `0xFD6A014C` | `+ GPI_GPE_STS 0x014C` | DSDT `GPCL[14]`；Intel `GPP_E_GPI_GPE_STS 0x014C` |
| `0xFD6A016C` | `GPE_STS + 0x20` | DSDT `ISME` `+0x20`（`10837-10845`）；Intel `GPP_E_GPI_GPE_EN 0x016C` |
| `0xFD6A00BC` | `+ HOSTSW_OWN 0xBC` | DSDT `GPCL[14]`；Intel `GPP_E_HOSTSW_OWN 0xBC` |
| `0xFD6A0040` | `+ PAD_OWN 0x40`，pin4 dword0 | DSDT `GGPO`（`10732-10746`）；Intel `GPP_E_PAD_OWN 0x40` |

**关键保留**：`PADCFG0/1` 的地址依赖 `PADBAR=0xA70`。本报告**没有**读到 `PADBAR` 寄存器（`0xFD6A000C`）本身；`0xA70` 来自 DSDT 与 Intel EDK2 头文件的架构默认值。因此：
- 地址公式与“GPP_E4 的架构偏移” → **L1/L2**；
- “运行时 `PADBAR` 确实等于 `0xA70`” → **L3**（未读）。
- `0x14C/0x16C/0xBC/0x40` 不依赖 `PADBAR`，只依赖 community base，置信度更高。

### 4.2 DSDT `GPCL[14]` 的 7 个字段

`DSDT.dsl:10097-10106`（`GPCL` 包从 `9941` 开始，0-based index 14）：

```
0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140
```

| 字段 | 值 | 用途 |
|---|---:|---|
| community base | `0x006A0000` | `GADR = LPCB + base + field[n]` |
| pad count | `0x19` = 25 | GPP_E 25 pad（E0–E23 + CLK_LOOPBK） |
| PADBAR/PADCFG | `0x0A70` | `GADR(group,2)` |
| HOSTSW_OWN | `0xBC` | `GADR(group,3)`（`GHPO/SHPO`） |
| PAD_OWN | `0x40` | `GADR(group,4)`（`GGPO`） |
| GPE STS | `0x014C` | `GADR(group,5)`（`CAGS/ISME`） |
| GPIO base | `0x0140` = 320 | `GNUM = base + (desc & 0xFFFF)` |

`GADR`（`10401-10406`）= `LPCB + GINF(group,0) + GINF(group,n)`；`GINF`（`10377-10387`）在 `PCHS==PCHL` 时读 `GPCL`。`GNUM`（`10408-10413`）= `GINF(group,6) + GNMB(desc)`。

### 4.3 四套编号的交叉验证

| 命名空间 | GPP_E_4 的值 | 来源 |
|---|---|---|
| ACPI group/pin | `14 / 4` | DSDT `GPCL[14]`；ACPI descriptor `0x000E0004` |
| ACPI GPIO number | **324**（320+4） | `GNUM`；e3b.txt |
| Linux pinctrl pin | **230**（GPP_E base 226 + 4） | `pinctrl-tigerlake.c` `PINCTRL_PIN(226..250)` + `TGL_GPP(3,226,250,320)` |
| Linux GPIO offset | **324**（gpio_base 320） | 同上 |
| coreboot global pad | **247**（GPP_E0=243 + 4） | `gpio_soc_defs.h` |
| EDK2 `GPIO_PAD` | **`0x090E0004`** | `GPIO_VER2_LP_GROUP_GPP_E 0x090E` + pad 4；`GPIO_VER2_LP_CHIPSET_ID 0x9` |
| Linux 默认 pin 名 | `SATA_DEVSLP_0` | `pinctrl-tigerlake.c` `PINCTRL_PIN(230, ...)`；只是 NF1 名，不是当前 mux |

**EDK2 解码**：`0x090E0004` = `0x09`（TGL-LP chipset ID）<<24 | `0x0E`（GPP_E group）<<16 | `0x04`（pad 4）。**L1**（`GpioPinsVer2Lp.h`）。  
**ACPI 解码**：`0x000E0004` = group `0x000E`=14，pin `0x0004`=4。**L1**。  
两者不是同一个编码空间，但指向同一个 pad；不要因为 `0x090E` ≠ `0x000E` 就认为冲突。

### 4.4 GPE 0x6F 的归属

- DSDT `GGPE`（`10431-10464`）：`GEI=[2,3,5]`、`GED=[0,0,0]`；对 group14/pin4，`Local0=14`、`Local2=0`，三个 `(GEI,GED)` 都不匹配 → 返回 **0x6F**。**L1**（AML 逻辑 + e3b.txt `PNVA`）。
- Intel TGL `GpioRegs.h`：`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`。**L1**。
- `_L6F`（`DSDT.dsl:28729-28770`）调用 `AL6F()`；`AL6F`（`SSDT-5.dsl:2905-2946`）只处理 `PSWP/WLWK/WWKP/PSW2`，并只对这四个调用 `CAGS()`。**没有 E4 的清理路径**。**L1**。
- `SANV.CPRT=0`（e3b.txt 第 43 行）使 `_L6F` 跳过 `P0L6..P3L6`；即使不跳过，这四个方法也不覆盖 E4。**L1**。
- 因此：E4 的 level-high + `GPE_EN` bit4=1 → 组 STS bit4=1 → 2-tier master 0x6F；`_L6F/AL6F` 不清 E4。**L2**（完整硬件路径）——`MISCCFG` 的 GPE DW 路由未读，见 §8。

### 4.5 物理身份的边界

- 寄存器/编号身份：**GPP_E4 = GPIO324 = Linux pin230 = EDK2 0x090E0004** → **L1**。
- 板级物理网络：**未知（L3）**。`SATA_DEVSLP_0` 只是 pin 的 NF1 默认名；当前 `PMODE=0`，pad 不在该 native function 上。
- 不能用“Linux pin 名”直接宣布物理网络；需要原理图、板级 GPIO 表、或 ACPI 消费者描述。**L3**。

---

## 5. 脚本审计（`e3b_gnvs_probe.py`，SHA256 `97caf41e…`）

### 5.1 `decode_padcfg0`（行 423–442）

| 行 | 字段 | 判定 |
|---:|---|---|
| 426 | `padrstcfg = (v>>30)&3` | 正确 |
| 427 | `rxraw1 = (v>>28)&1` | 正确 |
| 428 | `rxpadstsel = (v>>29)&1` | 正确 |
| 429-431 | `rxevcfg = (v>>25)&3`；0/1/2/3 名称 | 正确 |
| 432 | `rxinv = (v>>23)&1` | 正确 |
| 433 | `gpioutioapic = (v>>20)&1` | 正确 |
| 434 | `gpioutsci = (v>>19)&1` | 正确 |
| 435 | `gpioutsmi = (v>>18)&1` | 正确 |
| 436 | `gpioutnmi = (v>>17)&1` | 正确 |
| 437 | `pmode = (v>>10)&0x7` | **对 TGL-LP 正确**（3-bit；Intel 头文件/DSDT） |
| 438 | `gpiorxdis = (v>>9)&1` | 正确 |
| 439 | `gpiotxdis = (v>>8)&1` | 正确 |
| 440 | `gpiorxstate = (v>>1)&1` | 正确 |
| 441 | `gpiotxstate = v&1` | 正确 |

**结论**：`decode_padcfg0` **没有位域错误**。遗漏（不是错误）：bit27 `NAFVWE`、bit24 `PREGFRXSEL`、bits22:21 `RXTENCFG`。这些位在本值都是 0，不影响结论。

> 注意：如果把 `decode_padcfg0` 复用到 4-bit PMODE 的 SoC（某些新平台），`&0x7` 会漏 bit13；但本脚本绑定 TGL-LP，且 Intel TGL 头文件明确 3-bit，所以**不构成对本机的错误**。

### 5.2 `decode_padcfg1`（行 445–453）

```python
445: def decode_padcfg1(v):
446:     return {
447:         "raw": v,
448:         "term_up": (v >> 13) & 0x1,
449:         "term": (v >> 10) & 0x7,
450:         "term_20k": (v >> 2) & 0x1,
451:         "term_5k": (v >> 1) & 0x1,
452:         "term_1k": v & 0x1,
453:     }
```

**错误**：行 450–452 把 **INTSEL[2:0]** 当成 `TERM_20K/5K/1K`。TGL 的 TERM 强度在 **bits 12:10**（bit13 为 `TERM_UP`），bits 6:0 是 **INTSEL**；Intel TGL `GpioRegs.h` 只定义 `B_GPIO_PCR_TERM (BIT13|BIT12|BIT11|BIT10)` 和 `B_GPIO_PCR_INTSEL 0x7F`。  
**对本值的影响**：`0x30` 的 bits0–2 都是 0，所以“无 pull”这个结论**碰巧仍然正确**；但字段标签是错的，且**完全遗漏了 `INTSEL=0x30`**。如果 `PADCFG1` 的低 3 位非 0（例如 `0x...07`），脚本会误报 pull 位。

**正确解码（仅说明，不修改脚本）**：

```
ints   = v & 0x7F          # 0x30 -> 48
term   = (v >> 10) & 0x7   # 0
term_up= (v >> 13) & 0x1   # 0
# 0x30: ints=0x30, term=0, term_up=0 -> 无内部 pull
```

**结论**：`decode_padcfg1` 有 **1 处语义错误（行 450–452）** 和 **1 处遗漏（INTSEL）**；本值的关键结论“无 pull”不受影响，但 JSON 的 `term_20k/5k/1k` 字段不可信。

### 5.3 PAD_OWN / HOSTSW_OWN 的地址与移位

| 行 | 代码 | 判定 |
|---:|---|---|
| 848-849 | `hostsw_addr = ... + 0xBC` | 正确（Intel/DSDT） |
| 851 | `padown_addr = ... + 0x40` | 对 pin4 正确；**缺 `(pin>>3)*4`**，pin≥8 会读错 dword |
| 889 | `hostsw_own_bit = (hostsw >> TARGET_PIN) & 1` | 对 GPP_E（25 pad，pin4）正确；若 pin≥32 应 `%32` |
| 892 | `pad_own_2bit = (padown >> ((pin&7)*4)) & 0x3` | 数值上等于“4-bit nibble 的低 2 bit”（DSDT GGPO 的语义），**不是 2-bit packing** |
| 894 | `pad_own_4bit = (padown >> ((pin&7)*4)) & 0xF` | 正确（4 bit/pad） |

**结论**：对本目标（pin4）地址/移位都正确；注释“2 bits per pad in this DSDT”是**误导**——DSDT 只是读 2 bit，硬件是 4 bit/pad。潜在 bug（pin≥8 的 PAD_OWN dword、pin≥32 的 HOSTSW）不影响本次 pin4。

### 5.4 脚本总体判定

| 项目 | 判定 |
|---|---|
| `--read-pad` 只读路径（O_RDONLY/PROT_READ、iomem 检查） | F v2 已审计；本报告不重复，但 raw JSON 的 `iomem.checks.gpp_e_4` 全部 `ok=true`（`INT34C5:00`） |
| `decode_padcfg0` | **无位域错误**；3-bit PMODE 对 TGL 正确 |
| `decode_padcfg1` | **行 450–452 语义错误**；遗漏 INTSEL |
| PAD_OWN 注释/移位 | 注释误导；pin4 数值正确 |
| 对本值 `0x00080102/0x30/0x2080/0x0` 的最终结论 | **正确**（除 PADCFG1 字段标签） |

---

## 6. 与 DSH Go / 旧报告的差异

| 主题 | DSH Go / 旧报告的说法 | 本审计的结论 | 证据 |
|---|---|---|---|
| **GPDI** | DSH Go 交接词说“GPDI=g14p4（触摸板）是合理候选但未证明” | **GPDI = `0x09000014` = GPP_B_20，不是 g14p4**；全 GNVS 扫描 `0x000E0004` = 0 命中 | `e3b-pad/e3b.txt:50`；`GPDI @0x479 = 0x09000014`；`PINR` 0/30 命中 |
| **PMODE 分支** | DSH Go 第 5 节：“PMODE=1/native → 支持 SATA DEVSLP” | `PMODE=0` → **GPIO**；SATA DEVSLP 分支不适用 | PADCFG0 bits12:10=0 |
| **所有权分支** | DSH Go 第 5 节：“PMODE=0 + 输入/level + **驱动持有** → 设备 IRQ/wake” | `HOSTSW_OWN bit4=0`、`PAD_OWN=0` → **ACPI 所有**，不是驱动持有 | HOSTSW/PAD_OWN |
| **`PADCFG1=0x30`** | 旧 D 报告只把它当“termination/上拉” | **INTSEL=0x30=IRQ48**；TERM=0 → 无 pull | Intel TGL `GpioRegs.h`；coreboot `GPP_E4_IRQ 0x30` |
| **INTSEL 宽度** | coreboot 用 `0xff`；某些资料写 7:0 | TGL 官方头文件是 **6:0（0x7F）**；`0x30` 不受影响 | Intel TGL `B_GPIO_PCR_INTSEL 0x7F` |
| **PAD_OWN** | 旧 D 报告“本 DSDT 按 2 bit/pad” | 硬件 **4 bit/pad**；DSDT GGPO 只读低 2 bit | Linux `PADOWN_BITS 4`；EDK2 偏移算术 |
| **PMODE 宽度** | 旧 C 报告写“PMODE[3:0]” | TGL 是 **bits 12:10（3-bit）**；bit13 保留 | Intel TGL 头文件；DSDT `GPMV` |
| **RXSTATE** | 旧 C 报告写“GPIORXSTATE bit10” | **bit1**；bit10 是 PMODE 的一部分 | Intel/Linux/coreboot/DSDT `GGIV` |
| **RX/TX 顺序** | 脚本已按 RX=bit1、TX=bit0 | **正确**；四个独立来源一致 | Intel/Linux/coreboot/DSDT |
| **`GEN` 的 bit16** | DSH Go 给出 `GEN=0x10010`，未说明 bit16 的归属 | bit16 是 GPP_E16 的 EN，不是 E4；E4 只看 bit4 | GPE EN 解码 |
| **物理身份** | DSH Go 说“板级身份未知；默认名 SATA_DEVSLP_0” | **同意未知**；但 `PMODE=0` 证明当前不是 SATA DEVSLP native function | PADCFG0 |

**总结**：DSH Go 的寄存器值（STS=0x14、GEN=0x10010、GPIO324、Linux230）与原始数据一致；但它的 **GPDI 叙述是错的**，且它的两个条件分支都没有覆盖“PMODE=0 + 输入/level + **ACPI 所有**”这个实际组合。旧报告中 C 的 PMODE/RXSTATE 位号错误、D 的 PAD_OWN 2-bit 说法误导；A 的 INTSEL 6:0 与 PMODE 3-bit 是对的，但 bit4 ownership 留了未决，本研究将其归为 INTSEL。

---

## 7. 反证条件（哪些证据会推翻当前解码）

| # | 当前结论 | 级别 | 反证条件 | 只读验证方法 |
|---:|---|---|---|---|
| 1 | `RXSTATE=bit1, TXSTATE=bit0` | L1 | 对一个已知高/低的 strap pad 读取，发现 bit0 随电平变化而 bit1 不变；或 Intel TGL EDS 明确相反 | 读同一 PADCFG0 的 bit0/bit1 与外部已知电平对比 |
| 2 | TGL-LP PMODE 3-bit（12:10） | L2 | 在 TGL 上发现某 pad 的 bit13=1 且该 pad 处于 NF8+；或 TGL EDS 说 4-bit | 读一个 native-mode pad 的 PADCFG0；查 TGL EDS |
| 3 | 本 pad `PMODE=0`（GPIO） | L1 | 重读 PADCFG0，bits13:10 非 0 | 重读 `0xFD6A0AB0` |
| 4 | `RXEVCFG=0` = level | L1 | 重读 bits26:25 非 0；或行为测试显示 RX 变化后 STS 仍锁存（edge） | 10 Hz 采样 RXSTATE 与 STS bit4 10 s |
| 5 | `RXINV=0` → active high | L1 | 重读 bit23=1 | 重读 |
| 6 | SCI only | L1 | 重读 bit19=0，或 bit17/18/20 非 0 | 重读 |
| 7 | E4 是输入 | L1 | 重读 bit8=0（TX 使能）或 bit9=1（RX 关闭） | 重读 |
| 8 | RX 为高 | L1（快照） | 重读 bit1=0，或 bit23=1 且逻辑反相 | 重读；结合外部电平 |
| 9 | 无内部 pull | L1 | 重读 PADCFG1 bits13:10 非 0 | 重读 `0xFD6A0AB4` |
| 10 | `PADCFG1[6:0]=INTSEL=0x30` | L1 | 重读低 7 位非 0x30；或 TGL EDS 说 bit4 是独立 ownership 位 | 重读；查 EDS |
| 11 | ACPI 所有 | L1/L2 | 重读 HOSTSW bit4=1，或 PAD_OWN nibble≠0 | 重读 `0xFD6A00BC`/`0xFD6A0040`；Linux debugfs 看 `[ACPI]` |
| 12 | 地址对应 GPP_E4 | L2 | 读 `PADBAR @0xFD6A000C` ≠ `0xA70`；或 `PNVA.PCHS` ≠ 2（应选 `GPCH`） | 读 PADBAR；重读 PNVA |
| 13 | 六个值是真实硬件状态 | L2 | 同一 boot、同一 `iomem=relaxed` 下，第二种只读方法（mmap vs `devmem` 32-bit）返回不同值 | 受控 A/B 读取（B2 的范围） |
| 14 | 完整路径到 GPE 0x6F | L2 | `MISCCFG` 的 GPE0_DW 路由不包含 group14；或 ACPI/PMC GPE block 的 0x6F STS/EN 不随 E4 变化 | 读 `0xFD6A0010`；读 PMC/ACPI GPE block 的 0x6F STS/EN |
| 15 | 物理网络未知 | L3 | 原理图/板级 GPIO 表/ACPI 消费者明确指出该 net | 原理图/DSDT/SSDT |

**最重要的三个反证**：

1. **独立重读**：如果 `0xFD6A0AB0` 在受控条件下返回 `0xFFFFFFFF` 或不同值，整个 PADCFG 解码失效。当前 `0xFFFFFFFF` 的手动读更像 strict `/dev/mem`/地址/访问宽度问题（六个寄存器全 1 的组合不自洽：HOSTSW 全 1 = 全 OS、PAD_OWN 全 1 = 全非 host、PADCFG0 全 1 = PMODE 7/全部路由/双关闭，这不是一个合理的固件配置）。**L2**。
2. **PADBAR**：`PADCFG0/1` 的地址依赖 `0xA70`；读 `0xFD6A000C` 可直接证实/推翻。`0x14C/0x16C/0xBC/0x40` 不依赖它。
3. **RXEVCFG 行为**：单次快照不能证明“持续 level”。如果 RXSTATE 在 0/1 间变化而 STS 恒 1，则更像边沿锁存；如果 STS 跟随 RX，则 level。**L3**。

---

## 8. 局限与未读寄存器

| 未读/未验证 | 影响 | 级别 |
|---|---|---|
| `PADBAR`（`0xFD6A000C`） | `PADCFG0/1` 地址的运行时确认 | L3 |
| `PADCFGLOCK`（GPP_E `0xFD6A0098`/`0x9C`） | pad 是否被锁；不影响当前解码，但影响修复 | 未读 |
| `PADCFG2`（`0xFD6A0AB8`） | debounce/glitch filter；本值 bit24=0 提示无 filter，但未读 DW2 | 未读 |
| `MISCCFG`（`0xFD6A0010`） | GPE0_DW 路由；完整 0x6F 路径 | 未读 |
| `PADCFG1` 的 IOSSTATE/TOL | 本值相关位为 0；不影响 pull/SCI 结论 | L1（值）/未读（语义） |
| 第二次独立 MMIO 读取 | 值的时间稳定性/读取方法一致性 | 未做（B2） |
| 板级物理网络 | `SATA_DEVSLP_0` 只是默认名 | L3 |
| `_PRW`/设备消费者 | 谁引用 GPP_E4 | 0 命中（GNVS）；仍需 SSDT/完整 ACPI 搜索 |

**手动读 `0xFFFFFFFF` 的评估（L2/L3）**：

- 该现象与“strict `/dev/mem` 拒绝/地址错误/访问宽度错误”一致；`0xFFFFFFFF` 不是“寄存器全 1”的合理配置。
- 脚本的 `--read-pad` 路径有 `O_RDONLY`、`PROT_READ`、`/proc/iomem` 检查，且 JSON 中六个地址都在 `INT34C5:00 [0xfd6a0000-0xfd6affff]` 内；值之间相互自洽（STS bit4=1 & EN bit4=1 & HOSTSW bit4=0 & PADCFG0 SCI/level/input/RX=1 & PADCFG1 INTSEL=0x30 与 GPP_E4_IRQ 吻合）。
- 因此：**脚本值可信度高于手动全 1 读**（L2），但在 B2 完成受控 A/B 之前，不把“实时硬件状态”标为 L1。

---

## 9. 参考（访问日期 2026-11-28）

### 9.1 本地文件

| 文件 | 用途/行号 |
|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `GPCL` 9941；`GPCL[14]` 10097–10106；`GINF` 10377–10387；`GADR` 10401–10406；`GGPE` 10431–10464；`GPC0` 10466–10478；`GPC1` 10499–10512；`SRXO` 10534–10553；`GGIV` 10555–10574；`GGOV` 10576–10594；`GGII` 10616–10630；`GPMV` 10653–10667；`SPMV` 10669–10688；`GHPO` 10690–10703；`SHPO` 10705–10730；`GGPO` 10732–10746；`SGRA` 10748–10767；`SGWP` 10769–10789；`CAGS` 10791–10818；`ISME` 10820–10848；`DIPI` 10850–10876；`_L6F` 28729–28770 |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl` | `AL6F` 2905–2946 |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | 第 77–84 行：六个寄存器值 |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.json` | `padcfg.*`、`iomem.checks.gpp_e_4` |
| `E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py` | `decode_padcfg0` 423–442；`decode_padcfg1` 445–453；地址 842–851；PAD_OWN 891–894；输出 897–914 |
| `E3B-INVESTIGATION/agents/E3B-ROUND2-BRIEF.md` | 共享事实/安全边界 |

### 9.2 公开源码/文档

| 来源 | 关键内容 |
|---|---|
| Intel TigerlakeSiliconPkg `GpioRegs.h` / `GpioRegsVer2.h` / `GpioPinsVer2Lp.h`（edk2-devel patch，2021-02-04）<br>https://www.mail-archive.com/devel@edk2.groups.io/msg27240.html | `B_GPIO_PCR_PAD_MODE (BIT12\|BIT11\|BIT10)`；`B_GPIO_PCR_TERM (BIT13..10)`；`B_GPIO_PCR_INTSEL 0x7F`；`RX_STATE BIT1`/`TX_STATE BIT0`；`GPP_E_PAD_OWN 0x40`、`GPP_E_HOSTSW_OWN 0xBC`、`GPP_E_GPI_GPE_STS 0x014C`、`GPP_E_GPI_GPE_EN 0x016C`、`GPP_E_PADCFG_OFFSET 0xA70`、`GPP_E_PAD_MAX 25`；`GPIO_VER2_LP_GROUP_GPP_E 0x090E` |
| Linux `pinctrl-intel.c`（v6.12）<br>https://cdn.jsdelivr.net/gh/torvalds/linux@v6.12/drivers/pinctrl/intel/pinctrl-intel.c | `PADCFG0_RXEVCFG_MASK GENMASK(26,25)`；`RXINV BIT23`；`GPIROUTIOXAPIC/SCI/SMI/NMI`；`PMODE_MASK GENMASK(13,10)`；`RXDIS BIT9`/`TXDIS BIT8`；`RXSTATE BIT1`/`TXSTATE BIT0`；`PADCFG1_TERM_UP BIT13`/`TERM_MASK GENMASK(12,10)`；`PADOWN_BITS 4`；`intel_pad_acpi_mode()`/`intel_pad_owned_by_host()` |
| Linux `pinctrl-tigerlake.c`（v6.12）<br>https://cdn.jsdelivr.net/gh/torvalds/linux@v6.12/drivers/pinctrl/intel/pinctrl-tigerlake.c | `TGL_LP_PAD_OWN 0x020`、`TGL_LP_HOSTSW_OWN 0x0b0`；GPP_E pins 226–250；`TGL_GPP(3, 226, 250, 320)`；`PINCTRL_PIN(230, "SATA_DEVSLP_0")` |
| coreboot TGL `gpio_defs.h`<br>https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_defs.h | `HOSTSW_OWN_REG_0 0xb0`、`GPI_GPE_STS_0 0x140`、`GPI_GPE_EN_0 0x160`、`PAD_CFG_BASE 0x700`；`GPP_E4_IRQ 0x30` |
| coreboot TGL `gpio_soc_defs.h`<br>https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_soc_defs.h | GPP_E0=243 … GPP_E4=247；GPP_E group 0xC |
| coreboot TGL `gpio.c`<br>https://cdn.jsdelivr.net/gh/coreboot/coreboot@main/src/soc/intel/tigerlake/gpio.c | community 4 = GPP_F/C/HVCMOS/E/JTAG；`INTEL_GPP_BASE(GPP_C0, GPP_E0, GPP_E_CLK_LOOPBK, 320)` |
| coreboot `intelblocks/gpio_defs.h`<br>https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/include/intelblocks/gpio_defs.h | `PAD_CFG0_TX_STATE_BIT 0`、`RX_STATE_BIT 1`；`MODE_SHIFT 10`；`ROUTE` bits；`RXEVCFG (3<<25)`；`RXINV (1<<23)`；`RXDIS/TXDIS`；`PAD_CFG1_IRQ_MASK 0xff`；`PULL_MASK 0xf<<10`；`PAD_CFG_OWN_GPIO_DRIVER (1<<4)` |
| coreboot `intelblocks/gpio.c`<br>https://cdn.jsdelivr.net/gh/coreboot/coreboot@main/src/soc/intel/common/block/gpio/gpio.c | `gpio_configure_owner()` 用 `pad_config[1]` bit4 决定 HOSTSW_OWN；`gpio_configure_itss()` 读 PADCFG1 低字节当 IRQ；`gpio_get()` 读 RX_STATE bit1 |
| coreboot TGL `Kconfig`<br>https://github.com/coreboot/coreboot/raw/refs/heads/main/src/soc/intel/tigerlake/Kconfig | 没有 `select SOC_INTEL_COMMON_BLOCK_GPIO_PMODE_4BITS`；`select SOC_INTEL_COMMON_BLOCK_GPIO_IOSTANDBY` |
| Intel “General Purpose I/O Configuration Best Practices”（ID 834810）<br>https://www.intel.com/content/www/us/en/developer/articles/technical/software-security-guidance/technical-documentation/gpio-configuration-best-practices.html | TGL CPUID 列表；GPIO 锁定位的背景（不用于位域） |

---

## 10. 最终判定（给主 Agent 的短结论）

1. **解码结论**：GPP_E4 = GPIO 输入、RX 高、TX 关闭、level-active-high、SCI 路由、ACPI 所有、无内部 pull；`PADCFG1=0x30` 是 INTSEL=48，不是 pull。
2. **脚本**：`decode_padcfg0` 正确；`decode_padcfg1` 行 450–452 把 INTSEL 低 3 位误标为 TERM 的 1k/5k/20k，且漏掉 INTSEL；对本值“无 pull”结论不变，但 JSON 字段不可信。
3. **地址**：`0xFD6A0AB0/AB4/014C/016C/00BC/0040` 与 DSDT `GPCL[14]`、Intel TGL EDK2 头文件的 GPP_E 偏移**逐项精确吻合**；唯一未读的是 `PADBAR` 本身（L3）。
4. **身份**：GPP_E4 / GPIO324 / Linux pin230 / EDK2 `0x090E0004` 四套编号一致；物理网络仍未知（L3）。
5. **与 DSH Go 的关键差异**：DSH Go 的 `GPDI=g14p4` 是错的（实际 `0x09000014`=GPP_B20）；它的“驱动持有”分支不成立（HOSTSW=0=ACPI）；`PADCFG1=0x30` 不是 pull。
6. **最优先反证**：受控重读 `0xFD6A0AB0`（解决 `0xFFFFFFFF` 争议）与读 `PADBAR @0xFD6A000C`；其次是 10 s 的 RXSTATE/STS 采样，区分 level 与边沿锁存。
