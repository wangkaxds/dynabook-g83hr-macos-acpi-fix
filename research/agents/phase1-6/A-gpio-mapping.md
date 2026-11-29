# Agent A — Intel chipset / GPIO mapping（Dynabook G83/HR，GPE 0x6F）

> 范围：只读。未写任何寄存器，未改 EFI/ACPI/BIOS，未运行 V8.90 分析。
> 数据：`<SD_VOLUME>/gpe-diag/e2e3-20261128-082059`（本地副本哈希已在 `01-EVIDENCE-INVENTORY.md` 核对）。
> 本地 ACPI：`Captures/SysReport-20261127-0451/ACPI/`（DSDT SHA256 与 E3 运行一致）。

---

## 0. 结论（先给结论）

1. **[L1/L2] 映射成立**：`community 0x6A0000` = TGL-LP **GPIO community 4**（PCR port `0x6A`）；`GPCL[14]` = **GPP_E**（25 pads，GPIO base `0x140`=320）。因此 `0x000E0004` = `GPP_E_4` = **GPIO 324** = Linux pinctrl pin **230**。寄存器基址 `0xFD6A014C`（GPE STS）/ `0xFD6A016C`（GPE EN），目标 bit 4。
2. **[L1] 0x6F 不是某一个 pad 专属的 GPE，而是 Intel 的 2-tier 主 GPE**：EDK2 TGL 头文件定义 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER = 0x6F`，注释为 “Groups mapped to 2-tier General Purpose Event will all be under one master GPE_111 (0x6F)”。`GGPE()` 对不在 3 个 direct `(GEI,GED)` 表项里的 pad 一律返回 `0x6F`。GPP_E 不在 direct 表里 → 2-tier → `0x6F`。
3. **[L1/L2] 本机 `_L6F` 实际“什么都不清”**：`CPRT=0` 使 `P0L6..P3L6` 整块跳过；`AL6F` 的四个 pad（PSWP/WLWK/WWKP/PSW2）全部 `ISME=0`，`CAGS()` 一次都不会调用。**没有任何 AML 路径会写 group 14 的 `GPI_GPE_STS`**。因此只要某个 2-tier pad 的 `STS & GEN = 1`，`0x6F` 就会永久重复触发——与观测完全一致。
4. **[L3] 未证明**：GPP_E_4 的板级网络名；它当前是“被外部/内部拉高”还是“边沿锁存的旧状态”；它处于 GPIO 还是 `SATA_DEVSLP0` 复用模式。
5. **[L4] 已排除**：TGL-H 映射；“strict devmem 导致 0xffffffff”的解释（Linux 会返回 `-EPERM`，不会返回全 1）。

---

## 1. 同一个 pad 的多套编号（最容易混淆的地方）

| 层次 | 值 | 含义 | 依据 |
|---|---|---|---|
| ACPI/EDK2 `GpioPad` | `0x090E0004`（DSDT 去掉 chipset 字节 → `0x000E0004`） | chipset `0x09`，group `0x0E`=14，pin 4 | EDK2 `GpioPinsVer2Lp.h`；DSDT `GGRP`/`GNMB` |
| ACPI 包索引 | **14** | `GPCL[14]` | `DSDT.dsl:9941-10140` |
| Intel GPIO community | **4**（PCR port `0x6A`） | base = `LPCB + 0x6A0000` | inteltool `tigerlake.h`；DSDT `GPI0._CRS` 的 `CML4` |
| Linux community 数组下标 | **2** | `tgllp_communities[2]` | `pinctrl-tigerlake.c` |
| Linux 社区内 padgroup 下标 | **3** | `INTEL_GPP(3, 226, 250, 320)` | 同上 |
| Linux pinctrl pin | **230** | `226 + 4` | 同上 |
| GPIO number | **324** | `320 + 4` | `GPCL[14][6]=0x140`；Linux base 320 |
| Pad 名 | **GPP_E_4** | — | — |
| 原生功能 1 名 | `SATA_DEVSLP_0` | 仅表示 NF1 信号名 | inteltool / Linux pin name |

**关键澄清**：ACPI 的 “group 14” 是 EDK2 `GpioPad` 的 group ID `0x0E`，**不是** community 号（4），也**不是** Linux padgroup 下标（3）。三者数值不同但指向同一个 pad。

---

## 2. 映射验证

### 2.1 `GPCL[14]` 原始行（`DSDT.dsl:10097-10106`）

```asl
Package (0x07) {
    0x006A0000,   // community base offset (PCR port 0x6A)
    0x19,         // 25 pads
    0x0A70,       // pad config base (community-relative)
    0xBC,         // HOSTSW_OWN register offset
    0x40,         // PAD_OWN register offset
    0x014C,       // GPI_GPE_STS register offset
    0x0140        // GPIO number base = 320
}
```

### 2.2 多个独立寄存器偏移交叉验证（不是只看 pad 数）

| 字段 | `GPCL[14]` | 独立来源 | 计算 |
|---|---:|---|---|
| pad count | `0x19` = 25 | EDK2 `GPIO_VER2_PCH_LP_GPIO_GPP_E_PAD_MAX = 25`；Linux `226..250` | 250-226+1 = 25 |
| padcfg base | `0x0A70` | EDK2 `GPP_E_PADCFG_OFFSET = 0xA70` | `0x700 + (24+25+6)*0x10 = 0xA70` |
| HOSTSW_OWN | `0x0BC` | EDK2 `GPP_E_HOSTSW_OWN = 0xBC`；Linux `gpp->reg_num=3` | `0xB0 + 3*4 = 0xBC` |
| PAD_OWN | `0x040` | EDK2 `GPP_E_PAD_OWN = 0x40`；Linux `PADOWN_BITS=4` | `0x20 + (3+4+1)*4 = 0x40` |
| GPE STS | `0x014C` | EDK2 `GPP_E_GPI_GPE_STS = 0x014C` | — |
| GPE EN | `0x014C + 0x20 = 0x016C` | EDK2 `GPP_E_GPI_GPE_EN = 0x016C` | 固定 stride `+0x20` |

这些字段同时命中，基本排除“pad 数巧合”。

> **对 E3 probe 注释的更正**：`gpe_e3_probe.py` 把 GPCL 的 `[3]/[4]` 标成 `gpi_sts/gpi_en`，但 DSDT 的 `GPC1/SPC1/GHPO/SHPO` 用 `[3]` 配合 `(pin>>5)*4`（1 bit/pad）→ 这是 **`HOSTSW_OWN`**；`GGPO` 用 `[4]` 配合 `(pin>>3)*4`、4 bit/pad → 这是 **`PAD_OWN`**。GPE 逻辑只用 `[5]`，所以既有结论不受影响；但不要把 `[3]/[4]` 当作 GPI 中断状态/使能来用。

### 2.3 社区归属的独立证据

- **DSDT 自己的字段名**：`GPI0._CRS`（PCHS≠PCHH 的 LP 分支）声明 4 个 64 KiB 窗口，字段名直接是 `CML0/CML1/CML4/CML5`，其中 `CML4 = LPCB + 0x006A0000`（`DSDT.dsl:22284-22291`）。这证明 `0x6A0000` 就是 **community 4**。
- **inteltool**：`tigerlake_pch_lp_community_4` 的 `.pcr_port_id = 0x6a`，groups 顺序 `C, F, HVCMOS, E, JTAG`；`.pcr_port_id` 左移 16 位就是 ACPI 的 community offset。
- **Linux**：`tgllp_community4_gpps[]` 里 `GPP_E = INTEL_GPP(3, 226, 250, 320)`；`tgllp_pins[230] = "SATA_DEVSLP_0"`。
- **EDK2**：`GPIO_VER2_LP_GROUP_GPP_E = 0x090E`，`GPIO_VER2_LP_GPP_E3 = 0x090E0003`；`0x090E0004` 即 GPP_E_4。

### 2.4 平台类型（LP vs H）

| 证据 | 值 | 结论 |
|---|---|---|
| `PNVA.PCHS`（E3 实测） | `2`；`PCHL=2`（`DSDT.dsl:9461`） | `GINF()` 选 **GPCL** |
| `GPI0._HID` | `PCHS != PCHH` → `INT34C5`（`DSDT.dsl:22194-22208`） | Linux 绑定 **tgllp_soc_data** |
| Host bridge PCI ID | `8086:9A14`（`PCI/PCIInfo.txt:2`） | Tiger Lake-UP3 |
| LPC PCI ID | `8086:A082`（`PCI/PCIInfo.txt:62`） | **Tiger Lake-LP LPC Controller** |
| Linux pinctrl 导出 | 277 pads（E3 侧观察） | 与 `tgllp_pins` 的 277 项一致 → 绑定的是 LP 表 |
| CPU | i7-1165G7（UP3，4C） | LP |

---

## 3. DSDT 方法语义（逐条核对）

| 方法 | 行号 | 实际行为 |
|---|---|---|
| `GGRP(pad)` | 10420-10424 | `(pad >> 16) & 0xFF`，取 EDK2 group ID |
| `GNMB(pad)` | 10426-10429 | `pad & 0xFFFF`，取组内 pad 号 |
| `GINF(idx, field)` | 10377-10387 | `PCHS == PCHL` 时取 `GPCL[idx][field]`，否则 `GPCH` |
| `GADR(group, field)` | 10401-10406 | `LPCB + GINF(group,0) + GINF(group,field)` |
| `GGPE(pad)` | 10431-10464 | 若 `(group, pad>>5)` 命中 `(GEI0,GED0)`/`(GEI1,GED1)`/`(GEI2,GED2)` 之一，返回 `(index - dword)*0x20 + pin`；**否则返回 `0x6F`** |
| `CAGS(pad)` | 10791-10818 | 仅对 2-tier pad：向 `GADR(group,5) + dword*4` 写 `1 << (pin & 0x1F)`（W1C 清 GPIO GPE STS） |
| `ISME(pad)` | 10820-10848 | 仅对 2-tier pad：读 `[STS, +0x20: GEN]`，返回 `(STS & GEN) >> pin & 1`；direct pad 直接返回 0 |
| `SHPO(pad, v)` | 10705-10730 | 写 `HOSTSW_OWN`（`GADR(group,3) + (pin>>5)*4`）的对应 bit |

**本机取值**（E3 实测）：

```
GEI0..2 = [2, 3, 5]      GED0..2 = [0, 0, 0]
direct (group,dword) = (2,0), (3,0), (5,0)
GPP_E: group=14, dword=0  → 不在 direct 表 → GGPE = 0x6F (2-tier)
```

> 注意：`GGPE` 的 1-tier 分支写法 `(index - dword)*0x20 + pin` 与 Intel 参考实现 `(GPEM_value - 1)*0x20 + pin` 不同；本 DSDT 中所有 `GGPE()` 调用只传入 group `0x0B/0x0C` 的 4 个 wake pad，全部走 2-tier 分支，**1-tier 分支是死代码，未验证，也不应依赖**。

### 3.1 `_L6F` / `AL6F` 为什么什么都不清

- `_L6F`（`DSDT.dsl:28729-28770`）：先 `AL6F()`；然后 `If (CPRT == 1)` 才调用 `P0L6..P3L6`（`SSDT-2.dsl:1517-1555`，各自对 `P0WK..P3WK` 调 `CAGS()`）。
- E3 实测 `CPRT = 0` → 整块跳过。
- `AL6F`（`SSDT-5.dsl:2905-2946`）：对 PSWP/WLWK/WWKP/PSW2 分别 `If (ISME(pad)) { SHPO(pad,1); Notify(...); CAGS(pad) }`。
- E3 实测四个 pad 的 `STS & GEN` 对应 bit 全为 0 → `ISME=0` → **连 SHPO/CAGS 都不会执行**。
- `PSWP/WLWK/WWKP/PSW2` 的 group 是 `0x0C/0x0B`，本来也不在 direct 表（`2,3,5`）里；它们的 `_PRW` 都通过 `GGPE()` 声明为 **GPE 0x6F**（`DSDT.dsl:8519-8594`）。
- ACPI 层：`FACP` 的 GPE0 块 = `0x1860`，长度 `0x20`，SystemIO；GPE `0x6F` 的 STS = `0x186D` bit 7，EN = `0x187D` bit 7。OS 每次 dispatch 会清 ACPI 层的 STS，但 **GPIO 层的 STS（`0xFD6A014C` bit 4）没有被任何人清**，所以 ACPI STS 会立刻重新置位 → 352/s 风暴。

结论：**`_L6F` 是一个空处理程序**。它既不认识 group 14，也不会清 group 14 的 STS。

---

## 4. GPIO GPE 寄存器布局与地址计算

### 4.1 寄存器

| 寄存器 | 社区内偏移（GPP_E） | 绝对地址 | 位宽/语义 |
|---|---:|---|---|
| `PADBAR` | `0x00C` | `0xFD6A000C` | 32-bit，pad 配置块基址（TGL-LP `PAD_CFG_BASE=0x700`） |
| `MISCCFG` | `0x010` | `0xFD6A0010` | GPE DW0/1/2 路由（bits 11:8 / 15:12 / 19:16） |
| `PAD_OWN` | `0x040` | `0xFD6A0040` | 4 bit/pad（8 pad/dword）；E_4 在 nibble 4 |
| `PADCFGLOCK` | `0x098` | `0xFD6A0098` | 1 bit/pad；E_4 = bit 4 |
| `PADCFGLOCKTX` | `0x09C` | `0xFD6A009C` | 1 bit/pad；E_4 = bit 4 |
| `HOSTSW_OWN` | `0x0BC` | `0xFD6A00BC` | 1 bit/pad；1 = host/OS GPIO driver，0 = ACPI/BIOS |
| `GPI_IS` | `0x10C` | `0xFD6A010C` | APIC 中断状态，1 bit/pad；W1C |
| `GPI_IE` | `0x12C` | `0xFD6A012C` | APIC 中断使能，1 bit/pad |
| `GPI_GPE_STS` | `0x14C` | `0xFD6A014C` | 2-tier GPE 状态，1 bit/pad；W1C |
| `GPI_GPE_EN` | `0x16C` | `0xFD6A016C` | 2-tier GPE 使能，1 bit/pad |
| `PADCFG_DW0` | `0xAB0` | `0xFD6A0AB0` | 见 §5.2 |
| `PADCFG_DW1` | `0xAB4` | `0xFD6A0AB4` | 见 §5.2 |
| `PADCFG_DW2` | `0xAB8` | `0xFD6A0AB8` | debounce |

### 4.2 地址推导（全部可手算复现）

```
LPCB                        = 0xFD000000            (PNVA offset 0x9C; E3 实测)
community 4 PCR port        = 0x6A                  (inteltool pcr_port_id)
community base              = LPCB + (0x6A << 16)
                            = 0xFD000000 + 0x6A0000
                            = 0xFD6A0000
GPP_E GPE STS (dword 0)     = base + 0x14C
                            = 0xFD6A014C
GPP_E GPE EN  (dword 0)     = base + 0x16C
                            = 0xFD6A016C
GPP_E_4 PADCFG_DW0          = base + 0xA70 + 4*0x10
                            = 0xFD6A0AB0
```

- `GADR(14,5)` 的 `+0x14C` 与 `+0x20` 的 GEN stride 是 EDK2/DSDT 一致的定义；E3 的实测地址与手算完全一致。
- `PADBAR` 是社区偏移 `0x00C`（Linux `pinctrl-intel.c: #define PADBAR 0x00c`），不是 `0x000`；`GPCL[14][2]=0xA70` 是“该 group 第一个 pad 的 DW0 偏移”，不是 PADBAR 寄存器本身。
- 每个 pad 的配置块为 4 个 DW（`GPIO_NUM_PAD_CFG_REGS=4`，`0x10` 字节）。

### 4.3 本机观测值（四轮独立运行完全一致）

| 运行 | STS @0xFD6A014C | GEN @0xFD6A016C | STS&GEN |
|---|---|---|---|
| smoke | `0x00000014` | `0x00010010` | `0x00000010` |
| A-inserted | `0x00000014` | `0x00010010` | `0x00000010` |
| B-removed | `0x00000014` | `0x00010010` | `0x00000010` |
| C-returned | `0x00000014` | `0x00010010` | `0x00000010` |

- STS bit 2（`GPP_E_2`，Linux pin 名 `SPI1_IO_3`）为 1，但 GEN bit 2 = 0 → 不贡献。
- GEN bit 16（`GPP_E_16`，Linux pin 名 `ISH_GP_7`）为使能，STS bit 16 = 0 → 当前不贡献。
- 唯一贡献：**bit 4 = GPP_E_4**。

---

## 5. GPP_E_4：复用、PADCFG、只读方法

### 5.1 复用（mux）

TGL-LP GPP_E 组在 inteltool 中是 6 列（pad 名 + NF1..NF5）：

```
"GPP_E4", "SATA_DEVSLP0", "n/a", "n/a", "n/a", "n/a"
```

即 **只有两个可选功能**：

| PMODE（DW0 bits 12:10） | 功能 | 方向 |
|---:|---|---|
| 0 | GPIO（GPP_E_4） | 由 PADCFG 决定 |
| 1 | `SATA_DEVSLP0`（NF1） | 输出（DEVSLP 由 PCH 驱动；方向为定义性，[L3]） |
| 2..7 | 无（n/a） | — |

**不要**把 `SATA_DEVSLP_0` 当成板级网络名：它只是 pin 的“原生功能 1”名字。要让这个判断成立，必须读 `PADCFG_DW0.PMODE`；本报告没有该读数。

补充旁证：macOS 的 PCI 列表里**没有 0:17.0 SATA 控制器**（`PCI/PCIInfo.txt` 只有 0:1C/0:1D/0:1F 等），说明 SATA 很可能在 BIOS 里被禁用；一个被禁用的 SATA 控制器不会“主动”使用 `SATA_DEVSLP0` 输出。[L2]
但 FSP 仍可能把该 pad 留在 NF1 或 GPIO+pull-up 的默认状态，所以**不能**据此推断 PMODE。

### 5.2 PADCFG 位图（TGL，DW0/DW1/DW2）

DW0（`0xFD6A0AB0`）：

| Bits | 字段 | 说明 |
|---:|---|---|
| 0 | TX state | GPO 当前驱动值 |
| 1 | RX state | GPI 当前采样值（读这个可判断 pad 电平） |
| 8 | TX disable | 1 = 关输出 |
| 9 | RX disable | 1 = 关输入 |
| 12:10 | **PMODE** | 0=GPIO，1=NF1，…（3 bit） |
| 17 | route NMI | — |
| 18 | route SMI | — |
| 19 | **route SCI** | coreboot 的 `gpi_enable_gpe()` 只在置位时才写 `GPI_GPE_EN`；FSP 行为未独立验证 |
| 20 | route IOAPIC | — |
| 22:21 | RXTENCFG | — |
| 23 | **RXINV** | 1 = 输入反相 |
| 24 | PREGFRXSEL | — |
| 26:25 | **RXEVCFG** | 0=level，1=edge single，2=off，3=edge both |
| 27 | NAFVWE | native function virtual wire |
| 28 | **RXRAW1** | 1 = 内部强制 RX=1（会制造“永久高”） |
| 29 | RXPADSTSEL | — |
| 31:30 | reset config | PWROK/DEEP/PLTRST/RSMRST |

DW1（`0xFD6A0AB4`）：

| Bits | 字段 | 说明 |
|---:|---|---|
| 6:0 | INTSEL | APIC IRQ（GPP_E4 的默认 IRQ = `0x30`，见 coreboot `GPP_E4_IRQ`） |
| 4 | OWN?（coreboot 注释） | coreboot 把 INTSEL 的 bit 4 用作 RO ownership 指示；该位与 INTSEL 重叠，含义未独立核实，优先用 `HOSTSW_OWN` |
| 9:8 | IOSTERM | — |
| 13:10 | **PULL** | 0=none，2=5k down，4=20k down，9=1k up，0xA=5k up，0xB=2k up，0xC=20k up，0xF=native |
| 17:14 | IOSSTATE | — |
| 25 | TOL | 1.8 V tolerant |

DW2（`0xFD6A0AB8`）：bit 0 = DEBEN，bits 4:1 = debounce。

所有权相关的三个东西（容易混）：

| 机制 | 地址/位 | 语义 |
|---|---|---|
| `HOSTSW_OWN` | `0xFD6A00BC` bit 4 | **host 软件所有权**：1 = OS/GPIO driver，0 = ACPI/BIOS。Linux `intel_pad_acpi_mode()` 读它 |
| `PAD_OWN` | `0xFD6A0040` nibble 4 | 4 bit/pad 的硬件 ownership strap；Linux `intel_pad_owned_by_host()` 把 nibble=0 视为 host 可用，非 0 会让 `gpio_request_enable()` 返回 `-EBUSY` |
| `PADCFG_DW1[4]` | `0xFD6A0AB4` bit 4 | coreboot 注释中的 RO ownership 指示；与 INTSEL 重叠，未独立核实，**不要**把它当作唯一依据 |

### 5.3 安全只读方法

已验证的路径：`/dev/mem` 打开 `O_RDONLY`，对 4 KiB 页做 `mmap(PROT_READ)`；E3 probe 的 `PhysReader` 就是这样读的（mmap 失败才回退 `pread`）。读以下寄存器**没有副作用**：

```
0xFD6A0AB0  DW0
0xFD6A0AB4  DW1
0xFD6A0AB8  DW2
0xFD6A00BC  HOSTSW_OWN
0xFD6A0040  PAD_OWN
0xFD6A0098  PADCFGLOCK
0xFD6A010C  GPI_IS
0xFD6A012C  GPI_IE
0xFD6A014C  GPI_GPE_STS   (读不会清；写 1 才清)
0xFD6A016C  GPI_GPE_EN
0xFD6A0010  MISCCFG
```

备选：`inteltool -G`（coreboot，走 PCR）；或 `debugfs` 的 `/sys/kernel/debug/pinctrl/INT34C5/pinconf-pins`（可能不显示未被 request 的 pin，且需要 debugfs）。**不要**用 `/dev/port` 读 MMIO（它只到 64 KiB I/O 空间）。

---

## 6. 为什么不是 TGL-H / 不是别的 group

| 项目 | TGL-LP（本机，`GPCL`） | TGL-H（`GPCH`） |
|---|---|---|
| `PCHS` 选择值 | 2（`PCHL`） | 1（`PCHH`） |
| GPP_E 的 group 索引 | **14** | **10** |
| GPP_E pad 数 / GPIO base | 25 / 320 | 13 / 288 |
| GPP_E community | `0x6A0000`（community 4） | `0x6B0000`（community 3） |
| `GPCH[14]` 是什么 | — | **GPP_J**（10 pads，base 384） |
| `0x000E0004` 会解成 | **GPP_E_4 / GPIO 324** | **GPP_J_4 / GPIO 388** |

`GPCH` 的实测行（从 DSDT 解析）：`[10] comm=0x6B0000 pads=13 base=288`、`[14] comm=0x6A0000 pads=10 base=384`。这与 inteltool 的 TGL-H `tgl_community3_groups`（E 13 pads / base 288）和 `tgl_community4_groups`（J 10 pads / base 384）一致。

**判定**：`PCHS=2` + `GPI0._HID=INT34C5` + LPC ID `A082` + i7-1165G7 四重证据 → **TGL-LP 正确，TGL-H 排除**。[L1/L2]

---

## 7. 地址区域疑点：`0xFD6A0000` 在 PNP 区域之外，以及 `0xffffffff`

### 7.1 事实

- `PRRE`（PNP0C02，“PCHRESV”，`DSDT.dsl:11687-11793`）在 LP 上声明：
  - `0xFD000000-0xFD68FFFF`（`SBR0`，length `0x00690000`）
  - `0xFD6B0000-0xFD6CFFFF`（LP 分支 `SBRL`，length `0x00020000`）
  - `0xFD6F0000-0xFDFFFFFF`（`SBRE`）
- `GPI0._CRS`（`INT34C5` 分支，`DSDT.dsl:22259-22292`）单独声明 4 个 64 KiB 窗口：
  `0xFD6E0000`、`0xFD6D0000`、**`0xFD6A0000`**、`0xFD690000`。
- 因此 `0xFD6A014C` **不在** PNP0C02 区域，但在 **GPI0 设备自己的 _CRS** 里。这是固件的刻意分工，不是“越界”。
- E3 probe 打印的 `region=pnp 00:03 [0xfd000000-0xfd68ffff]` 只是 `LPCB` 命中了 PRRE；GPIO 地址走的是 `check_addr(..., "gpio")` 的 “>0x80000000, not in /proc/iomem” 分支，因此仍被允许。
- `LPCB = 0xFD000000` 实际是 **PCR/P2SB MMIO base**（[L2]）：DSDT 用 `LPCB + (ICKP << 16) + 0x8000` 访问 clock PCR（`DSDT.dsl:9782`），这正是 P2SB PCR 的寻址方式；community `0x6A` 就是 PCR port `0x6A`。
- macOS PCI 列表里**没有 0:31.1（P2SB）**（`PCI/PCIInfo.txt` 只有 0:1F.0/3/4/5/6），说明 P2SB function 被 BIOS hide 了。但 hide 只影响 config space 可见性；`GPI0._CRS` 和 pinctrl 的 MMIO 仍然可用（E3 四轮读数稳定即证明）。

### 7.2 为什么“strict devmem”不是 `0xffffffff` 的原因

Linux `read_mem()`（`drivers/char/mem.c`）在 `page_is_allowed()` 失败时返回 **`-EPERM`**；`mmap_mem()` 在 `range_is_allowed()` 失败时也返回 **`-EPERM`**。`CONFIG_STRICT_DEVMEM` 只会产生权限错误，不会产生全 1 数据。`iomem=relaxed` 只放宽 `iomem_is_exclusive()` 检查。

因此 `0xffffffff` 只能来自：

1. **地址算错**（最可能）：重复加 community base、漏加 `LPCB`、dword/offset 错、页偏移错；或者对未解码的地址做了 `pread/dd`。全 1 是 PCI/MMIO 空间“无人响应”的典型返回值。
2. **读的是 P2SB 的 PCI config space**（0:31.1）：该 function 被 hide，config 读返回 `0xFFFFFFFF`；如果先读 BAR 再拿这个值去算地址，就会得到全 1。
3. **读了另一个地址空间**（`/dev/port`、某个 PCI BAR 资源文件、或 `mmap` 长度不足导致 SIGBUS 后打印了未初始化 `0xFF` 缓冲）。
4. **设备/电源状态**：若 P2SB BAR 被关，mmap 读也会返回全 1；但 E3 的 mmap 读得到可信值，所以这条与观测矛盾，基本可排除。
5. **strict devmem**：已排除（见上）。

### 7.3 E3 读路径的可信度

- 4 轮独立运行（smoke/A/B/C）读到完全相同的 `STS=0x14, GEN=0x10010`，且地址与 DSDT/EDK2 手算一致；这比“单次直接读”可信得多。
- `PhysReader` 对每页单独处理（优先 4 KiB `mmap(PROT_READ)`；mmap 失败才回退 `pread`），两条路径都是 `/dev/mem` 只读；捕获的读数没有跨页缓冲问题。
- 结论：`0xFD6A014C/0xFD6A016C` 的读数是可信的；`0xffffffff` 的那次读没有留下命令/地址，无法复现，不能用来否定该窗口。

---

## 8. 观测 vs 推断（证据级别）

| 级别 | 陈述 |
|---|---|
| **L1 观测** | `PCHS=2`、`LPCB=0xFD000000`、`GEI/GED=[2,3,5]/[0,0,0]`；`GPCL[14]` 的 7 个字段值；`STS=0x14`、`GEN=0x10010`（四轮一致）；`CPRT=0`；四个 AL6F pad 的 `ISME=0`；`_L6F`/`AL6F` 源码；`GPI0._CRS` 的 `CML4`；PCI ID `9A14/A082`；`0:1F.1` 不在 PCI 列表；SATA `0:17.0` 不在 PCI 列表 |
| **L2 高置信推断** | `0x6A0000` = community 4；`GPCL[14]` = GPP_E；`0x000E0004` = GPP_E_4 = GPIO 324 = pin 230；`0x6F` = 2-tier master GPE；`_L6F` 对 group 14 完全不作为；四个 AL6F pad 不贡献当前风暴 |
| **L3 假设** | 板级网络名；PMODE（GPIO vs SATA_DEVSLP0）；pad 当前电平 vs 边沿锁存；`PADCFG_DW0[19]=1`（GEN 使能的前提）；`0xffffffff` 的具体成因 |
| **L4 排除** | TGL-H 映射；strict devmem 造成 `0xffffffff`；SD 卡插入状态作为稳态源（E2 已证）；PSW2/RP08 作为当前源（E3 已证 `ISME=0`） |

---

## 9. 未解决问题

1. **GPP_E_4 的板级信号**：是 SATA DEVSLP、指纹、蓝牙、触控、还是未使用/strap？当前只有 pin 名，没有网络名。
2. **PMODE**：GPIO（0）还是 `SATA_DEVSLP0`（1）？没有 `PADCFG_DW0` 读数。
3. **电平/边沿**：`RXEVCFG` 是 level 还是 edge？`RX state` 当前是 0 还是 1？这决定“外部持续拉高”还是“边沿锁存未清”。
4. **`GEN bit4` 是谁置的**：FSP GPIO 表、ACPI `_PRW`/`GpioInt`、还是 OS？没有 BIOS GPIO 表或运行时 trace。
5. **`0xffffffff` 的原始命令/地址**：未保留，无法复现。
6. **DSDT `GGPE` 1-tier 分支的算术**：`(index - dword)*0x20 + pin` 与参考实现不同，且在本机是死代码；未验证。

---

## 10. 给 Agent G 的 5 个判别性检查（按优先级）

1. **读 GPP_E_4 的 PADCFG（最关键）**
   - `0xFD6A0AB0` DW0：解 `PMODE[12:10]`、`RX state[1]`、`RXEVCFG[26:25]`、`RXINV[23]`、`RXRAW1[28]`、`route SCI[19]`、`TX/RX disable[8/9]`。
   - `0xFD6A0AB4` DW1：解 `PULL[13:10]`、`INTSEL[6:0]`；ownership 以 `HOSTSW_OWN`（`0xFD6A00BC` bit 4）和 `PAD_OWN`（`0xFD6A0040` nibble 4）为准。
   - 判据：PMODE=1 → pad 是 PCH 驱动的 `SATA_DEVSLP0`（输出高会被自己采到）；PMODE=0 + RX=1 → 外部/上拉为高；PMODE=0 + RX=0 + RXEVCFG=edge → STS 是旧锁存，不是当前电平。
2. **读 GNVS 的板级 pad 分配**
   - `0x59AED465` GFPS、`0x59AED469` GFPI、`0x59AED471` GBTK、`0x59AED475` GBTI、`0x59AED479` GPDI（各 32 bit）。
   - 与 `0x090E0004`（GPP_E_4）比较：若任一相等，直接定位到指纹/蓝牙/触控；若都不等，则 GPP_E_4 不是这些设备，板级网络仍需别的手段。
3. **一次性 W1C 试验（需明确批准，不属于本次只读范围）**
   - 向 `0xFD6A014C` 写 `0x00000010`（只清 bit 4），1–2 s 后重读。
   - STS 保持 0 → pad 当前未 assert（边沿锁存/旧状态）；STS 立刻回 1 → pad 当前为高（外部或内部 `RXRAW1`/NF1 输出）。
   - 该写只影响 W1C 状态位，不会碰 `GEN`（写 0 对其它位无影响）。`PADCFGLOCK`（`0xFD6A0098`）只锁 PADCFG，不锁 GPE STS；读它是为了评估后续 pad 配置修法，不是为了这次 W1C。
4. **读 `MISCCFG` 验证 2-tier/direct 路由**
   - `0xFD6A0010` 的 bits 11:8 / 15:12 / 19:16 应分别对应 GPE DW0/1/2 的 group；与 `GEI0..2=[2,3,5]` 对照。这能独立确认“group 14 不在任何 direct dword”。
5. **复核 ACPI GPE 的 EN 状态（消除 E3 的 `EN=0` 假象）**
   - 连续读 `/sys/firmware/acpi/interrupts/gpe6F` 100 次，统计每行 `EN` 字段（`ACPI_EVENT_FLAG_ENABLE_SET`）为 1 的比例；同时看 `sci` 计数。
   - 预期：多数样本 `EN=1`；偶发 `EN=0` 是 level GPE 在 handler 期间被 ACPICA 临时 disable 的窗口，不代表稳态未使能。

---

## 11. 引用（精确到行/URL）

### 本地文件

| 内容 | 位置 |
|---|---|
| `GPCL` 包（18 行） | `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:9941-10140` |
| `GPCL[14]`（GPP_E 行） | 同上 `10097-10106` |
| `GINF` / `GMXG` / `GADR` | 同上 `10377-10406` |
| `GGRP` / `GNMB` | 同上 `10420-10429` |
| `GGPE` | 同上 `10431-10464` |
| `CAGS` | 同上 `10791-10818` |
| `ISME` | 同上 `10820-10848` |
| `SHPO` | 同上 `10705-10730` |
| `_L6F` | 同上 `28729-28770` |
| `GPI0` 设备 / `_HID` / `_CRS` | 同上 `22192-22305`（`CML4` 在 `22288-22291`） |
| `PRRE` PNP0C02 `_CRS` | 同上 `11687-11793`（SBR0 `11731-11740`；LP 分支 `11756-11769`；SBRE `11772-11789`） |
| `PCHL=2` / PNVA `LPCB` | 同上 `9461` / `9464-9526` |
| `AL6F` | `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl:2903-2947` |
| `P0L6..P3L6`（仅 `CPRT=1` 时调用） | `Captures/SysReport-20261127-0451/ACPI/SSDT-2.dsl:1517-1555` |
| FACP `GPE0_BLK=0x1860`, len `0x20`, SystemIO | `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl:39,45,147-150` |
| PCI ID `9A14` / `A082` | `Captures/SysReport-20261127-0451/PCI/PCIInfo.txt:2,62` |
| E3 四轮 JSON/TXT | `<SD_VOLUME>/gpe-diag/e2e3-20261128-082059/gpe-results/{smoke,A-inserted,B-removed,C-returned}/` |

### 公开源码/文档

| 内容 | URL |
|---|---|
| Linux `pinctrl-tigerlake.c`（LP pins 226-250、base 320、community4 gpps、HOSTSW_OWN 0x0b0） | https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c |
| Linux `pinctrl-intel.c`（`PADBAR 0x00c`、`PADOWN_BITS 4`、`PADCFG0` 位域、`intel_pad_acpi_mode`） | https://raw.githubusercontent.com/torvalds/linux/v6.12/drivers/pinctrl/intel/pinctrl-intel.c |
| Linux `drivers/char/mem.c`（`read_mem` → `-EPERM`，`mmap_mem` → `-EPERM`） | https://raw.githubusercontent.com/torvalds/linux/v6.12/drivers/char/mem.c |
| coreboot TGL `gpio.c`（community4 groups、PAD_CFG_BASE 0x700、HOSTSW_OWN 0xB0、GPE STS/EN 0x140/0x160） | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/gpio.c |
| coreboot TGL `gpio_defs.h`（`HOSTSW_OWN_REG_0 0xb0`、`GPI_GPE_STS_0 0x140`、`GPI_GPE_EN_0 0x160`、`PAD_CFG_BASE 0x700`） | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_defs.h |
| coreboot `intelblocks/gpio_defs.h`（PADCFG_DW0/DW1/DW2 位域） | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/include/intelblocks/gpio_defs.h |
| coreboot `intelblocks/gpio.c`（`pad_config_offset = pad_cfg_base + rel_pad*0x10`；`gpi_enable_gpe` 需 `PAD_CFG0_ROUTE_SCI`；HOSTSW_OWN 编程；MISCCFG GPE DW 路由） | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/gpio/gpio.c |
| coreboot `inteltool` TGL pin 表（LP community 4 `pcr_port_id=0x6a`；`GPP_E4 = SATA_DEVSLP0`；H 的 E/J 分组） | https://raw.githubusercontent.com/coreboot/coreboot/main/util/inteltool/gpio_names/tigerlake.h |
| EDK2 TGL `GpioPinsVer2Lp.h` / `GpioRegs.h` / `GpioRegsVer2.h`（`GPIO_VER2_LP_GROUP_GPP_E=0x090E`、`GPP_E_PAD_MAX 25`、`PAD_OWN 0x40`、`HOSTSW_OWN 0xBC`、`GPI_IS 0x010C`、`GPI_IE 0x012C`、`GPE_STS 0x014C`、`GPE_EN 0x016C`、`PADCFG_OFFSET 0xA70`、`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`） | https://www.mail-archive.com/devel@edk2.groups.io/msg27240.html |
| Intel 参考 `GpioLib.asl`（`GGPE` 对 2-tier 返回 `0x6F`；`ISME = STS & EN`；`CAGS` W1C） | https://github.com/andreiw/lampone-edk2-platforms/blob/master/Silicon/Intel/LewisburgPkg/AcpiTables/Dsdt/GpioLib.asl （deprecated fork；同源实现） |
| PCI ID `8086:9A14`（Tiger Lake-UP3/H35 host bridge） | https://linux-hardware.org/?id=pci%3A8086-9a14 |
| PCI ID `8086:A082`（Tiger Lake-LP LPC Controller） | https://linux-hardware.org/?id=pci%3A8086-a082 |

---

## 12. 一句话给主会话

**GPP_E_4 = GPIO 324 = Linux pin 230 的映射是硬证据；GPE 0x6F 是 2-tier 共享 GPE，而本机 `_L6F` 对 group 14 完全不作为。因此“GPP_E_4 的 GPIO GPE 被使能但没有清除路径”是当前最强的机制解释；但“它到底连到板上的什么”仍是 L3，必须靠 `PADCFG_DW0` + GNVS `GFPS/GFPI/GBTK/GBTI/GPDI` 的读数来定。**
