# G2 — 修复方案设计复核（C / B1 / 处理器修复 / 根因修复）

> **状态：只读设计。** 本文件未编译、未安装任何 SSDT，未写任何寄存器（GEN/CAGS/RW1C），
> 未改 EFI/ACPI/BIOS，未重启。文中所有 ASL 片段均为 **design only**。
>
> 证据基线：E3b raw `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`（12/12 SHA256 OK）；
> DSDT SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`（BIOS 8.60）；
> 本地 ACPI `Captures/SysReport-20261127-0451/ACPI/`；稳定 config
> `Backups/stable-hardmask-20261127-1938/OC/config.plist`（SHA256 `469ccc87…`）。
>
> 证据级别：**L1** 直接观测；**L2** 高置信推断（多源一致）；**L3** 假设；**L4** 已排除/不支持。

---

## 0. 结论（先看这里）

1. **C（当前全局 `_L6F→XL6F` 硬屏蔽）仍是唯一可部署基线。** 它不写硬件、可逆、跨重启/S3 持久；
   代价是丢失整个 0x6F 共享域的事件/唤醒（`AL6F` 的 4 个、`P0L6..P3L6` 的 4 个，以及
   GPP_E_4/GPP_E_16 等 orphan）。[L1]

2. **B1 的“单 pad 机制”成立，但当前证据不足以部署。**
   `GEN0(0x000E0004)` 的地址链、bit、RMW 逻辑都能复核通过；清 bit4 预期把
   `GEN 0x00010010 → 0x00010000`，并让 GPP_E_4 不再向 0x6F 贡献 `(STS & GEN)`。[L1/L2]
   但 B1 会重新安装 `_L6F` 并让 ACPICA 重新启用 0x6F，从而把 **GPP_E_16（GEN bit16=1、
   STS=0、ACPI-owned、无 handler）** 从“休眠的 orphan”变成“下一次断言就会复现风暴”的活源。
   **保留 bit16 只保证不破坏它，不能保证它不制造风暴。** 这是 B1 的阻断性风险。[L1/L2/L3]

3. **E3b 的 GNVS 扫描已排除已知 ACPI 设备。** `GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI` 没有任何
   字段等于 `0x000E0004`（24-bit 比较，0 hit）。因此 GPP_E_4 不是触控板/指纹/蓝牙在 ACPI
   中声明的 IRQ。它更可能是 **BIOS GPIO 表里的板级 wake/strap** 或未使用 pad，而不是已知
   设备 IRQ。[L1/L2]
   **注意：** E3b 只对 `0x000E0004` 做了 whole-region 扫描；`0x000E0010`（E_16）**没有单独扫描**，
   7 个已知字段也不匹配。E_16 的 GNVS 归属仍未证明。[L1]

4. **PADCFG0/PADCFG1 的新读数把“native SATA DEVSLP”假设进一步削弱。**
   `PADCFG0=0x00080102` + `PADCFG1=0x00000030` 解码为：PMODE=0（GPIO）、TX disabled、
   RX enabled、RX state=1、level trigger、RXINV=0、route=SCI、pull=NONE。它更像 coreboot 的
   `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)`，即 **固件把该 pad 配成 ACPI-owned 的
   GPIO SCI 输入**，不是 SATA 原生功能。[L1/L2]

5. **“在 `_L6F` 里检测 E_4、清 STS、通知设备/驱动、保留 GEN”（方案 D）只在“陈旧锁存/瞬态源”
   下才是真修复。** 当前单次采样 `RXSTATE=1` + level + 不反相，指向“pad 仍持续为高”；
   此时 `CAGS` 清完 STS 会立刻重新锁存，风暴不变。必须先做 10 s 级 `RXSTATE/STS` 相关采样，
   才能判定 D 是否可行。[L2/L3]

6. **A（根因修复）目前只能做只读调查。** 需要板级 schematic 或 BIOS GPIO 表才能知道
   GPP_E_4 的真实信号；在未知信号上改 PMODE/pull/trigger/invert/route，风险高于收益。
   `PADCFGLOCK`/SAI 是否锁住 PADCFG 也未读。[L2/L3]

7. **旧 `SSDT-G83-GEN0.dsl` 必须废弃。** 它调用 `GEN0(\PSW2)`；`PSW2` 是 GNVS 字段
   （offset `0x961`，值 `0x090C0004` = GPP_F_4），不是 `0x000E0004`。GPP_F_4 的
   `STS=0、GEN=0、ISME=0`，清它是 no-op；它不会碰到风暴源 GPP_E_4，反而在语义上指向
   RP08/读卡器 wake，若将来 `PSW2` 变为有效 pad 可能误关读卡器 wake。[L1/L2]

8. **控制实验有一个此前未指出的混淆变量：** `GGPE` 0x6F→0x69 补丁（#20）在“恢复 OEM
   `_PRW`”后会改变 `_PRW` 的 GPE 号；此时 #20 不再是无害的死代码。要证明 B1 的因果，
   T2 控制必须把 #20 也作为变量处理（见 §9.3），不能笼统“保留 #20 不变”。[L1/L2]

9. **当前判定：C 继续；B1 不部署。** 最小充分证据是 T1（全 GPP_E 扫描 + 高频相关性）、
   T2（设备/所有权相关性）、T3（S3/重启持久性）、T4（单独授权的写实验）全部通过，
   且对 GPP_E_16 的去留有明确结论。[L2]

---

## 1. 本轮复核的事实基线

### 1.1 E3b 关键读数（L1）

| 项 | 值 | 来源 |
|---|---|---|
| `PADCFG0` GPP_E_4 | `0x00080102` | `e3b-pad/e3b.txt`，brief §3 |
| `PADCFG1` GPP_E_4 | `0x00000030` | 同上 |
| `GPI_GPE_STS` g14 dword0 | `0xFD6A014C = 0x00000014`（bit2、bit4） | 同上 |
| `GPI_GPE_EN` g14 dword0 | `0xFD6A016C = 0x00010010`（bit4、bit16） | 同上 |
| `HOSTSW_OWN` g14 | `0xFD6A00BC = 0x00002080`（bit4=0，bit16=0） | 同上 |
| `PAD_OWN` g14 dword0 | `0xFD6A0040 = 0x00000000` | 同上 |
| `PADCFGLOCK` / `PADCFGLOCKTX` | `0xFD6A0098` / `0xFD6A009C`，**未读** | E 报告 §6.3；coreboot `TGL_LP_PADCFGLOCK=0x080` |
| GNVS `GFPS/GFPI/GBTK/GBTI/GPDI/GPLI` | `0x00000000 / 0x090E0003 / 0x09000004 / 0x00000000 / 0x09000014 / 0x090E0011` | `e3b-gnvs/e3b.txt` |
| 24-bit 等于 `0x000E0004` 的字段 | **0 hit** | 同上 |
| `PINR()` 检查的 30 对 group/pin | 匹配 g14/pin4 的 **0 对** | `e3b-gnvs/e3b.txt` |
| 24-bit 等于 `0x000E0010` 的字段 | **未单独扫描**；7 个已知字段均不匹配 | E3b 只扫了 `0x000E0004` |
| `PSW2` | GNVS `0x961 = 0x090C0004`（GPP_F_4） | `compare_A_vs_B.txt:15`；DSDT:2028 |
| RTS522A 读卡器 | PCI `1C.0/0`；ACPI wake 用 PSW2/GPP_F_4，不是 GPP_E_4 | `PCIInfo.txt:49-51`；DSDT RP08 |
| `GFPI` | GPP_E_3（GPIO 323） | `e3b-gnvs/e3b.txt` |
| `GPDI` | GPP_B_20（GPIO 20） | 同上 |
| `GPLI` | GPP_E_17（GPIO 337） | 同上 |

> **重要：** E3b 的 GNVS 扫描是“全 region 24-bit 比较”，不是只看 7 个字段。
> 0 hit 意味着：ACPI 命名空间里没有任何 `GNUM()`/`GpioInt` 消费者会把 GPP_E_4 当作
> 触控/指纹/蓝牙 IRQ。它仍可能是 EC/板级信号，但不是已知 ACPI 设备。[L1/L2]
>
> **OS 范围：** E3b 在 Linux live 上采集；GPIO/GPE 寄存器是硬件事实，但 macOS 的
> AppleGPIO 所有权、`_PRW` 引用和 wake 行为可能不同。B1 是 macOS 部署，T2/T2b/T3
> 必须在 macOS 上复核，不能只用 Linux 读数外推。[L2]

### 1.2 PADCFG0 独立解码（L1/L2）

使用 coreboot `src/soc/intel/common/block/include/intelblocks/gpio_defs.h` 的位定义
（2026-11-28 访问，`raw.githubusercontent.com/coreboot/coreboot/main/.../gpio_defs.h`）：

| 字段 | bit | `0x00080102` | 含义 |
|---|---:|---:|---|
| `TX_STATE` | 0 | 0 | 输出低 |
| `RX_STATE` | 1 | 1 | pad 当前为高 |
| `TX_DISABLE` | 8 | 1 | 输出缓冲关闭 |
| `RX_DISABLE` | 9 | 0 | 输入缓冲开启 |
| `PMODE` | 10..12/13 | 0 | GPIO（不是 native NF1） |
| `ROUTE` | 17..20 | `0b0100` | 仅 SCI（bit19） |
| `RXTENCFG` | 21..22 | 0 | — |
| `RXINV` | 23 | 0 | 不反相 |
| `TRIG` | 25..26 | 0 | level |
| `RESET` | 30..31 | 0 | PWROK |

`PADCFG1=0x00000030`：`PULL` bits10..13 = 0 → **NONE**；`IOSTERM` bits8..9 = 0；
`IOSSTATE` bits14..17 = 0；低字节 `IRQ=0x30`（SCI 路由下不使用）。

> **与 E3b 脚本 decode 的差异：** 脚本的 `RXEVCFG=level` 对应 coreboot 的
> `TRIG[25:26]=0`；另有 `RXTENCFG[21:22]=0`。字段命名不同，结论一致：
> **GPIO 输入、TX 关闭、RX 开启且为高、level、不反相、SCI、无上下拉。** [L2]
>
> **推论（L2/L3）：** 这与 coreboot `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)`
> 的 PADCFG0 形态一致（`TX_DISABLE | ROUTE_SCI` + 实时 RXSTATE）。也就是说，固件
> **有意**把 GPP_E_4 配成 ACPI-owned 的 GPIO SCI 输入。PADCFG1 的 IOSSTATE 字段与
> coreboot 宏不完全一致（可能该 SoC 未启用 IOSTANDBY），不要过度解读 PADCFG1。

### 1.3 这些事实改变了什么

| 旧假设 | 新证据 | 影响 |
|---|---|---|
| GPP_E_4 可能是 native `SATA_DEVSLP_0` | `PMODE=0`，GPIO 输入；SATA 控制器不在 PCI 列表 | “未用 SATA strap”仍可能（GPIO strap），但不是 native 功能 |
| GPP_E_4 可能是触控/指纹/蓝牙 IRQ | GNVS 7 字段 0 hit；`GFPI=E_3`、`GPLI=E_17` 都在别的 pin | 不是已知 ACPI 设备 IRQ；B1 不会误伤这些设备 |
| E_16 只是“保留即可” | E_16 `GEN=1`、`STS=0`、`HOSTSW_OWN bit16=0`、无 handler | **B1 重新启用 0x6F 后，E_16 是活的风暴候选** |
| `PSW2` 是目标 | `PSW2=GPP_F_4`，`GEN=0` | 旧 `GEN0(PSW2)` 是 no-op；必须废弃 |

---

## 2. 四类方案总表（决策表）

| 维度 | C：全局硬屏蔽 | B1：精准 GEN 抑制 | D：处理器修复（ISME+CAGS+Notify） | A：根因修复 |
|---|---|---|---|---|
| **核心动作** | 保留 `_L6F→XL6F`，不安装 0x6F handler；可保留/不保留 #20 | 保留 rename，新增 `_L6F` wrapper 复刻 OEM 链，最后 `GEN0(0x000E0004)` | 新增 `_L6F`，检测 `ISME(0x000E0004)`，`CAGS(0x000E0004)`，Notify owner，保留 GEN | 改 PADCFG PMODE/pull/trigger/invert/route，或改 BIOS GPIO 表 |
| **针对已证实源** | 否（整个 0x6F） | 是（只 GPP_E_4 的 GEN bit4） | 是（只清 E_4 的 STS） | 是（修正 E_4 的电气/配置根因） |
| **预期寄存器变化** | 无硬件写；仅 ACPI 命名空间 | `GEN 0x10010→0x10000`；STS 不变或 `0x14→0x04`（若加 CAGS） | `STS 0x14→0x04`；GEN 不变；若源持续则立刻回 `0x14` | PADCFG0/1 改变；GEN/STS 随配置改变 |
| **正常功能** | 所有 0x6F 事件丢失 | E_4 的 GPE/wake 丢失；其他 0x6F pad 恢复 handler；E_16 变成活源 | 若 stale：保留 GEN；需 Notify owner 才能保留 wake；若 persistent：无效 | 取决于信号：可能恢复，也可能破坏 |
| **唤醒** | 全部 0x6F wake 丢失 | E_4 wake 丢失；E_16 GEN 保留但无 handler，wake 不可用/可能风暴 | 保留（若 stale；需 Notify owner） | 可恢复（若配置正确） |
| **S3/重启** | ACPI patch 持久；无运行时状态 | SSDT 持久；GEN 运行时，可能被固件重写；wrapper 首个 `_L6F` 重清 | SSDT 持久；无硬件状态 | PADCFG 可能被固件重写；BIOS 表修复才持久 |
| **可逆性** | 高（禁用 patch 即回 OEM） | 高（删 SSDT + 重启；GEN volatile） | 高（删 SSDT + 重启） | 低–中（PADCFG 可能锁定；BIOS flash 高风险） |
| **风险** | 低（隐藏问题；丢失全部 0x6F） | 中–高（写失败/锁定；E_16 风暴；wake 损失） | 低–中（若 persistent 则无效；CAGS 写有 OEM 先例） | 高（改错 pad/锁/破坏设备） |
| **无厂商文档可行性** | 高（已稳定） | 中–高（一次 RMW + 读回） | 中（需 owner 才能 Notify；否则只能清 STS） | 低（无 schematic/BIOS 表） |
| **当前判定** | **保留基线** | **条件式，暂不部署** | **先做判别实验** | **只读调查** |

### 2.1 B1 子变体

| 变体 | 动作 | 优点 | 缺点 | 判定 |
|---|---|---|---|---|
| **B1a** | 只清 GEN bit4，保留 bit16 | 最小改动；保留 E_16 GEN | E_16 是活源；下一次断言可能复现风暴；E_16 wake 无 handler | 旧设计；**不充分** |
| **B1b** | 清 GEN bit4 + bit16 | 消除两个已知 orphan | 丢失 E_16 wake；若 E_16 是功能 wake 则回归 | 仅在 T1 证明 E_16 未使用后可考虑 |
| **B1c** | 清 bit4，并在 `_L6F` 里对 E_16 做 `ISME/CAGS` | 保留 E_16 GEN/wake，处理其事件 | 若 E_16 persistent，CAGS 无效；若 edge，需 Notify owner（未知） | 需 T1 先定性 E_16 |
| **B1d** | 保持 C，不装 wrapper | 无 E_16 风险；稳定 | 不恢复任何 0x6F 处理 | **当前推荐** |

---

## 3. 方案 C — 全局硬屏蔽（当前基线）

### 3.1 机制

- Patch #21：DSDT `_L6F` 方法名 `_L6F → XL6F`（Find `14 4F 08 5F 4C 36 46 00`，
  Replace `14 4F 08 58 4C 36 46 00`，Count=1）。命名空间里不再有 `_L6F`，
  ACPICA 不安装 0x6F 的 method handler，也不 auto-enable 0x6F。
  [L1] 稳定 config 索引 21；DSDT:28729。
- Patch #20：`GGPE` 的 2-tier fallback `0x6F → 0x69`（Find `60 93 47 45 44 32 62 00 A4 0A 6F A1`，
  Replace `… A4 0A 69 A1`，Count=1）。它只改 `_PRW` 的返回值，不改硬件 GPE/GPIO。
  [L1] 稳定 config 索引 20；DSDT:10431-10464。
- Patch #16–#19：RP03/04/05/08 的 `_PRW → XPRW`；配合 `SSDT-G83-RPWAKE`（仅非 Darwin 定义
  `_PRW`），macOS 看不到这些 `_PRW`。[L1] 稳定 config 索引 16–19。
- `SSDT-G83-GPEMASK`、`SSDT-G83-L6FHPME`、`SSDT-G83-L6FMASK` 均为 `Enabled=false`，
  不在基线。[L1]

### 3.2 寄存器变化

- **无。** 不写 `GPI_GPE_EN`、不写 `GPI_GPE_STS`、不写 GPE0 0x186D/0x187D。
  只改 ACPI 命名空间/`_PRW` 返回值。[L1]
- 硬件状态保持：`GEN=0x00010010`、`STS=0x00000014`、`PADCFG0=0x00080102`。[L1]

### 3.3 副作用

- 丢失整个 0x6F 的 2-tier 事件：`AL6F` 的 PSWP/WLWK/WWKP/PSW2（GPP_F_5/GPP_C_23/GPP_C_9/
  GPP_F_4）以及 `P0L6..P3L6` 的 PEG wake；还有 GPP_E_4、GPP_E_16 等 orphan。[L1/L2]
- macOS 上 #20 使 `_PRW` 指向 0x69（`_L69`/HPME），但 RP03/04/05/08 的 `_PRW` 已被改名，
  所以 #20 在基线是死代码。[L1]
- 裸 Linux 未打补丁仍 352/s；C 只对 OpenCore/macOS 生效。[L1]

### 3.4 可逆性 / 验证 / 证据

- 可逆性：高。禁用 #21 即恢复 OEM `_L6F`；无硬件状态。
- 验证：`gpe6F` ≤1/s、SCI 20–35/s、`gpe6E` ~21/s；功能矩阵。
- 所需证据：当前 config SHA、基线测量、完整 ESP 备份（含 `EFI/BOOT`）。
- **C 的定位：** 稳定的“整体静音”，不是根因修复；保留为回退。[L2]

### 3.5 控制实验的 #20 混淆（新发现）

- 若 T2 恢复 OEM `_PRW`（#16–#19 关闭），`PPRW` 会调用 `GGPE(PSW2)`。此时 #20 若仍启用，
  `GGPE` 返回 **0x69**，`_PRW` 指向 0x69，而不是 0x6F。这样“恢复 `_PRW`”并不能证明
  0x6F 被使能；S2（只恢复 `_PRW`）会被 #20 污染。[L2]
- 但若同时恢复 `_L6F`，#21 关闭后 ACPICA 可能因为“有 method handler 且无 CAN_WAKE”
  而 auto-enable 0x6F（ACPICA `evgpeblk.c`：`AcpiEvInitializeGpeBlock` 启用所有有
  `_Lxx/_Exx` 且未标 `ACPI_GPE_CAN_WAKE` 的 GPE）。因此 `_L6F`-only 也可能复现，
  与旧文档“必须同时恢复 `_PRW`”不完全一致。[L2]
- **T2 的正确做法：** 把 #20 和 `_PRW` 都作为显式变量，做 3–4 个 cell 的矩阵；
  不要用“保留 #20 不变”来掩盖 `_PRW` 路由变化。详见 §9.3。

---

## 4. 方案 B1 — 精准 GEN 抑制

### 4.1 最小部署

1. 保留 Patch #21（`_L6F→XL6F`），确保命名空间里没有 OEM `_L6F`。
2. 新增 SSDT，在 `\_GPE` 定义唯一的 `_L6F` wrapper：
   - 复刻 OEM 链：`AL6F()`；`CPRT==1` 时按 `SGGP/P1GP/P2GP/P3GP` 调用 `P0L6..P3L6`。
   - 最后调用 `GEN0(0x000E0004)`。
3. 可选第二步：`CAGS(0x000E0004)`，仅在 GEN 已确认 0 后清 STS；**单独授权**。
4. 不新增 `AL6F` 重命名；用 `CondRefOf` 容忍缺失。
5. 保留 #20 作为常量（但注意 §3.5 的控制混淆）。

### 4.2 `GEN0` 公式复核（L1/L2）

| 项 | 公式/值 | 依据 |
|---|---|---|
| `GGRP(pad)` | `(pad >> 16) & 0xFF` → 14 | DSDT:10420-10424 |
| `GNMB(pad)` | `pad & 0xFFFF` → 4 | DSDT:10426-10429 |
| `GINF(group, idx)` | `PCHS==PCHL` 选 `GPCL`，否则 `GPCH` | DSDT:10377-10387 |
| `GADR(group, idx)` | `LPCB + GINF(group,0) + GINF(group,idx)` | DSDT:10401-10406 |
| `GPCL[14]` | `{0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140}` | DSDT:10097-10106 |
| `GADR(14,5)` | `0xFD000000 + 0x006A0000 + 0x014C = 0xFD6A014C` | 计算 |
| `dword` | `GNMB >> 5 = 0` | — |
| `bit` / mask | `GNMB & 0x1F = 4` / `0x10` | — |
| `GEN` | `GADR + 0x20 = 0xFD6A016C` | `ISME` 的 `Offset(0x20)`，DSDT:10837-10847 |
| `STS` | `0xFD6A014C` | `CAGS` 的 4-byte region，DSDT:10808-10815 |
| 目标 pad 常量 | `0x000E0004`（group14/pin4） | EDK2/ACPI 编码 |

> **注意：** `GEN0` 只应接受 `0x000E0004`。`GGRP/GNMB/GADR` 是 OEM 方法，但它们的输入
> 若被错误值污染，会算出别的地址。旧 `GEN0` 只检查 `Local3 & 0xFFFF != 0xFFFF`，
> 这**不足以**防止 `LPCB=0` 或 `PCHS` 错误时的误写（见 §4.9）。

### 4.3 预期寄存器变化（L1/L2）

| 步骤 | 寄存器 | pre | post | 备注 |
|---|---|---|---|---|
| `GEN0(0x000E0004)` | `GPI_GPE_EN @0xFD6A016C` | `0x00010010` | `0x00010000` | 只清 bit4；bit16 保留 |
| `GEN0` 单独 | `GPI_GPE_STS @0xFD6A014C` | `0x00000014` | `0x00000014`（不变） | GEN 不清 STS |
| `GEN0` + `CAGS` | `GPI_GPE_STS @0xFD6A014C` | `0x00000014` | `0x00000004` | 写 `0x10` W1C；bit2 保留 |
| `GEN0` + `CAGS`，pad 仍为高 | `STS` | `0x14` | 可能立刻回 `0x14` | **不要用 STS=0x04 作为成功判据** |
| `GEN0` | `PADCFG0/1` | `0x00080102/0x30` | 不变 | GEN 不碰 pad 配置 |
| `GEN0` | `HOSTSW_OWN/PAD_OWN` | `0x2080/0` | 不变 | 不改所有权 |
| `GEN0` | PMC GPE0 `0x186D/0x187D` | STS=1；EN 采样 0（dispatch window，见 C 报告） | 由 ACPICA finish 清 STS | 不由 GEN0 直接清 |

> **关键修正：** 旧文档把 `STS 0x14→0x04` 当作 B1 的预期结果。只有 **GEN0+CAGS** 才可能
> 得到 `0x04`；GEN0 单独时 STS 仍是 `0x14`。若 pad 持续为高，CAGS 后 STS 会重新锁存，
> 读回可能是 `0x14`。**稳定的成功判据是 `GEN` bit4=0 + `gpe6F` 速率下降，不是 STS。** [L2]

### 4.4 read-modify-write 语义（L2）

- `GEN0` 的 `And (GENX, Not (1 << (pin & 0x1F)), GENX)` 是 32-bit read-modify-write。
- coreboot `gpi_enable_gpe()` 使用 `pcr_or32` 置位，且只在 `PAD_CFG0_ROUTE_SCI` 时调用；
  这强烈指向 `GPI_GPE_EN` 是普通 RW（1=enable），不是 RW1C。[L2]
- 但 **没有 OEM AML 写 GEN 的先例**；`CAGS` 只写 STS，`SHPO` 只写 HOSTSW_OWN。
  因此“GEN 可写/未被锁”必须由 T4 的 no-op write/readback 确认，不能只靠 coreboot。[L3]
- 写宽度：必须 32-bit `DWordAcc`；`GEN` 在 `0x16C` 是 4-byte 对齐。byte/word 访问可能
  有不同语义或不被支持。[L2]
- 并发：RMW 可能丢失同一 dword 内其他 pad 的 GEN 更新（固件/OS 同时写）。风险低，
  但应在 quiescent 时机只做一次，并读回。[L3]

### 4.5 GPP_E_16 与其他 pad：B1 的最大问题

**事实（L1）：**
- `GEN=0x00010010`：bit4=GPP_E_4，bit16=GPP_E_16。
- `STS=0x14`：bit2=E_2（status-only，GEN=0），bit4=E_4；bit16=0。
- `HOSTSW_OWN=0x2080`：bit4=0、bit16=0（两者 ACPI/firmware owned）。
- `PAD_OWN dword0=0`：E_4 的 2-bit 字段为 0（ACPI owned）；E_16 在后续 dword
  （`0xFD6A0044` 或 `0xFD6A0048`，取决于 2/4-bit 打包），**本轮未读**，不能据此
  断言 E_16 的 PAD_OWN。
- Linux pinctrl：E_16 = pin 242 = `ISH_GP_7`；E_4 = pin 230 = `SATA_DEVSLP_0`。
- E3 全表扫描：18 组中只有 group14 的 GEN 非零；group14 只有 bit4/bit16。
  [L1] 旧 E3 `e3.txt` 的 group14 段。

**推论（L2/L3）：**
- E_16 是第二个“GEN enabled + ACPI owned + 无 AML handler”的 orphan。当前 `STS=0`，
  所以它现在不贡献 0x6F。但 B1 重新安装 `_L6F` 并让 ACPICA auto-enable 0x6F 后，
  一旦 E_16 断言（ISH/板级信号/浮空翻转），`(STS & GEN)` bit16=1 → 0x6F 风暴；
  wrapper 只清 E_4 的 GEN，不清 E_16 的 STS，因此风暴会持续。
- **保留 bit16 只是“不破坏 E_16”，不是“E_16 不会制造风暴”。** 这是旧 B1 设计的盲点。
- 若 E_16 是功能 wake（如 ISH sensor wake），清 bit16 会丢 wake；若 E_16 未使用，
  清 bit16 是安全的。当前没有证据区分。
- 其他 pad：RMW 只改 bit4，理论上保留 bits0–3、5–15、17–31；但 E_16 是唯一已知的
  另一个 GEN=1。若 T1 发现其他 GEN=1/STS=0 的 pad，同样要评估。

**B1 的必要条件（新增）：**
- T1 必须读 E_16 的 `PADCFG0/1`、`STS`、`GEN`、`HOSTSW_OWN`、`PAD_OWN`，并做 10 s 采样；
- 必须明确选择 B1a（保留 E_16，接受潜在风暴）、B1b（清 E_16，接受 wake 损失）、
  B1c（加 E_16 handler）或 B1d（保持 C）；
- 在 E_16 未定性前，**B1a 不应部署**。

### 4.6 正常功能 / 唤醒 / S3 副作用

| 方面 | 影响 | 级别 |
|---|---|---|
| GPP_E_4 的 GPE/SCI | 关闭；该 pad 不再向 0x6F 报告 | L2 |
| GPP_E_4 的 GPIO 中断（`GPI_IS/GPI_IE`） | 不受 GEN 影响；若 OS 驱动用 GPIO IRQ，仍可用 | L2（Linux `intel_gpio_irq_wake` 只操作 parent IRQ，不写 GEN） |
| GPP_E_4 的 wake | 丢失；若它是设备/板级 wake，该 wake 不再工作 | L2 |
| 数据路径 | 不改 PMODE/pull/TX/RX，不影响 SATA/设备数据 | L2 |
| 其他 0x6F pad | wrapper 恢复 `AL6F` 的处理；但 OS `_PRW` 补丁仍可能抑制实际 wake | L2 |
| E_16 | GEN 保留；无 handler；潜在风暴源 | L2/L3 |
| S3/重启 | SSDT 持久；GEN 是运行时寄存器，可能被固件重写；wrapper 在首个 `_L6F` 重清 | L2/L3 |
| 写失败/锁定 | GEN 仍 `0x10010`；wrapper 每次 `_L6F` 重试（需限次），风暴继续 | L3 |
| 写语义误判 | 若 GEN 是 RW1C（未证实），RMW 可能清掉别的位；readback 必须拦截 | L3 |

> **务实角度：** 当前 C 已经让 macOS 稳定使用，至少说明现有使用场景没有暴露“0x6F wake
> 必需”的问题（不等于所有 wake 都经过验证）。B1 并不会带来用户可见的额外收益；它的价值
> 是“只关错的那一位”和恢复其他 pad 的 handler。若 E_16 风险无法排除，C 的“整体静音”
> 反而更安全。[L2/L3]

### 4.7 可逆性 / 验证 / 所需证据

- **可逆性：高。** 删除 SSDT、恢复 config、重启；GEN 是 volatile，BIOS 重启恢复
  `0x00010010`。若写被锁，本来就没有持久变化。
- **验证：**
  1. 写前/写后读 `GEN/STS`（同一 ACPI OperationRegion 路径，不用 `/dev/mem` 写）。
  2. `gpe6F` 3×60 s；SCI；`gpe6E`。
  3. ACPI error log；`pmset -g log`；功能矩阵。
  4. S3/冷启动各 3 次。
- **所需证据：** T1/T2/T3/T4 全部；E_16 结论；wake 取舍的明确授权；完整 ESP 备份。

### 4.8 旧 `GEN0(\PSW2)` 为什么错误（逐条）

1. **`PSW2` 不是 pad 常量，是 GNVS 字段。** DSDT:2028 `PSW2, 32`，在 `GNVS`
   OperationRegion（DSDT:668 `0x59AED000, 0xABD`）内，offset `0x961`。它的运行时值是
   `0x090C0004`（`compare_A_vs_B.txt:15`），即 group 12 / pin 4 = **GPP_F_4**。[L1]
2. **它指向 GPP_F_4，不是 GPP_E_4。** `GEN0(\PSW2)` 会算 `GADR(12,5)=0xFD6A0144`，
   `GEN=0xFD6A0164`，bit4；GPP_F_4 的 `STS=0、GEN=0、ISME=0`（E3），所以是 **no-op**。
   [L1]
3. **它不会停 GPP_E_4 的风暴。** 风暴源是 group14/pin4，GEN `0xFD6A016C` bit4；
   旧调用完全不碰这个地址。[L1]
4. **语义上它指向 RP08/读卡器 wake。** 旧 SSDT 注释说 PSW2 是 “RP08 / RTS522A card reader
   WAKE#”。若将来 `PSW2` 变为有效 pad，清它的 GEN 会禁用读卡器 wake；这是错误的取舍。
   [L1/L2]
5. **旧 `GEN0` 的守卫不足。** 只检查 `Local3 & 0xFFFF != 0xFFFF`；若 `LPCB=0`、`PCHS`
   错误或 `GADR` 返回意外值，可能写到错误地址。没有精确地址断言、没有 readback、
   没有限次。新设计必须 fail-closed（§12）。[L2]
6. **旧控制实验仍有价值，但目标要改。** “同一 wrapper 去掉 GEN0”仍可用于 T2b；
   但必须把目标换成 `0x000E0004`，并处理 E_16/#20。[L2]

### 4.9 旧 `GEN0` 地址守卫的具体缺陷（新设计要修）

| 缺陷 | 后果 | 修法 |
|---|---|---|
| 只检查 `Local3 & 0xFFFF != 0xFFFF` | `LPCB=0` 时 `Local3=0x006A014C`，低16位不是 `0xFFFF`，会通过；可能写 RAM/错误 MMIO | 断言 `Local3 == 0xFD6A014C` |
| 不检查 `Local4` | 若 `GNMB>=32`，会算到别 dword；GPP_E_4 是 0，但 API 应拒绝 | 断言 `Local4 == 0` |
| 不检查 `Arg0` 具体值 | 任何 pad 都可调用；误用会清错 pad 的 GEN | 只接受 `0x000E0004` |
| 不检查 `GENX` 原值 | `0xFFFFFFFF`/`0`/多 bit 时会盲写 | 只接受 `0x00010010`（或 `0x00010000` 已清） |
| 无 readback | 写失败/锁定不可知 | 写后读回，失败返回错误 |
| 无限次重试 | 写失败时每个 `_L6F` 都写 | 3 次失败后停止；成功清零 |
| 不检查 `PCHS/LPCB` | 地址链错误时仍可能通过 | 精确地址断言已覆盖；可选加 `PCHS==2` |

### 4.10 B1 的预期收益 vs 风险

| 收益 | 风险 |
|---|---|
| 只关 GPP_E_4 的 GPE，不丢整个 0x6F | E_16 潜在风暴（阻断） |
| 恢复 `AL6F` 对 PSWP/WLWK/WWKP/PSW2 的处理 | E_4 wake 丢失（未知） |
| 保留其他 2-tier pad 的 handler | GEN 写可能被锁/失败 |
| 精确、可读回、可回退 | S3 后固件可能重写 GEN；首个 `_L6F` 前有窗口 |
| 比 C 更“干净” | 维护成本/BIOS 更新后地址链需复核 |

---

## 5. 方案 D — 正确处理并清除中断源（保留 GEN）

### 5.1 设计（design only）

在 `_L6F` 中：

```asl
If (\_SB.ISME (0x000E0004))
{
    /* 1. 若已知 owner，先 Notify(owner, 0x02) 或调用其事件方法 */
    /* 2. 清 GPIO GPE STS（W1C） */
    \_SB.CAGS (0x000E0004)
    /* 3. 若 owner 有独立 IRQ 状态，按 owner 的协议清它 */
}
```

- `ISME(0x000E0004)` 读 `(STS & GEN)` bit4；若为 1，说明该 pad 正在向 0x6F 贡献。
- `CAGS(0x000E0004)` 写 `1<<4` 到 `STS`，W1C 清 bit4；bit2 保留。
- 保留 GEN，因此不丢该 pad 的 GPE/wake 能力。
- 若 owner 已知（如 RP08），按 OEM `AL6F` 的模式 `Notify(owner, 0x02)`；若 owner 是
  GPIO 设备，正常 IRQ 走 `GPI_IS/GPI_IE`，不需要 Notify；若 owner 是 EC，走 EC 的 GPE 0x6E。
  **当前没有 owner**（GNVS 0 hit、无 `_PRW` 引用 g14p4），所以只能做第 2 步。[L2]

### 5.2 可行性

| 条件 | 结果 | 级别 |
|---|---|---|
| pad 是“陈旧锁存”：曾经断言，现已 deassert，STS 未清 | CAGS 清一次即停；D 是正确修复；保留 GEN；若要保留 wake 还需 Notify owner | L2 |
| pad 仍持续为高（RXSTATE=1、level、不反相） | CAGS 后立刻重新锁存；风暴不变；D 无效 | L2 |
| pad 是 edge/瞬态 | CAGS 可清；但若 edge 已过，STS 可能是唯一的记录；清后可能丢事件 | L2 |
| owner 未知 | 无法 Notify；只能清 STS；可能丢 wake 通知 | L2 |

### 5.3 判别：stale vs persistent

- **T1 高频采样**（≥1 kHz，10 s）：同时读 `PADCFG0` bit1（RXSTATE）、`STS` bit4、
  `GEN` bit4、PMC `0x186D` bit7、`gpe6F` 计数。
  - `RXSTATE` 恒 1、`STS` 恒 1、`gpe6F` 高 → persistent（D 无效）。
  - `RXSTATE` 恒 0 或翻转、`STS` 恒 1 → stale/edge（D 可能有效）。
  - `RXSTATE` 翻转、`STS` 跟随 → 真实周期信号（需示波器/更高采样）。
  - `RXSTATE` 恒 1、`STS` 偶尔 0 → 有别的清位路径（需查）。
- **T4d（可选，写）**：只加 `CAGS(0x000E0004)`，不加 GEN0；若风暴停 → stale；
  若不停 → persistent。CAGS 是 W1C，有 OEM 先例，风险低于 GEN0；但仍需单独授权。[L2]

### 5.4 副作用 / 可逆性 / 验证 / 证据

- 副作用：若 persistent，CAGS 只是多写一笔 STS，风暴不变；若 stale，可能丢掉该 pad 的
  一次 wake 事件（因为清 STS 后没有 Notify owner）。没有 GEN/数据路径改变。
- 可逆性：高。删除 SSDT/恢复 `_L6F` 即可。
- 验证：`gpe6F` 速率、`STS` 读回、功能矩阵、wake 测试。
- 所需证据：T1 高频采样；owner 识别（若要做 Notify）；T4d 的单独授权。

> **结论：** D 是“正确的 handler 修复”，但只在 stale/瞬态源下成立。当前证据
> （单次 RXSTATE=1 + level + 不反相）更像 persistent，因此 **D 不应作为首选**；
> 它是 T4 的判别手段，不是 B1 的替代。[L2/L3]

---

## 6. 方案 A — 根因修复

### 6.1 子选项

| 子选项 | 假设 | 修改 | 预期效果 | 风险 | 可行性 |
|---|---|---|---|---|---|
| A1 PMODE | pad 应是 native `SATA_DEVSLP_0` | PMODE 0→1（NF1） | 交给 SATA 控制器；可能不再作为 GPIO GPE | SATA 已禁用/不存在；可能锁；可能改变 pad 方向 | 低（无 SATA，且 PMODE=0 是有意 GPIO） |
| A2 Pull | pad 浮空，无上下拉 | PULL NONE→UP/DN（按有效电平） | 定义 idle 电平，STS 不再随机 | 若外部驱动，pull 可能冲突；选错方向会误唤醒 | 中（需 schematic） |
| A3 Trigger | 信号是脉冲/edge，不是 level | TRIG LEVEL→EDGE | 持续高不再风暴 | 若真是 level wake，会漏事件 | 中（需信号知识） |
| A4 Invert | 信号是 active-low，但 RXINV=0 | RXINV 0→1 | idle 高→逻辑低，不再断言 | 若信号 active-high，会反相误唤醒 | 中（需 schematic） |
| A5 Route | 应是 runtime GPIO IRQ，不是 SCI | ROUTE SCI→IOAPIC，HOSTSW_OWN=1 | OS 驱动接管，GPE 不再风暴 | 需要 ACPI `GpioInt` owner；当前无 | 低（无 owner） |
| A6 BIOS GPIO 表 | 固件表错误地把未用 pad 配成 GPI SCI + GEN | 改 BIOS GPIO 表/禁用 GEN | 真正根因修复，所有 OS 受益 | 无 BIOS 源；刷写风险高 | 低（不可行） |
| A7 PAD_NC | pad 未使用/浮空 | TX/RX disable，pull none | 关闭 RX，GPI_STS 不再置位（coreboot 注释明确） | 若 pad 实际连接设备，会破坏 | 中（需确认未使用；PADCFGLOCK 可能锁） |

> **当前 PADCFG0 的指向：** PMODE=0、TX disabled、RX enabled、level、no invert、SCI、
> no pull。这不是 native SATA 功能，而是“GPIO 输入 + SCI + 无上下拉”。因此
> **A1 不太可能是正确修复**；A2/A3/A4/A7 取决于板级信号；A6 才是固件层真修复，但不可行。
> [L2/L3]

### 6.2 为什么 A 目前只能只读

- 没有板级 schematic/BIOS GPIO 表，无法知道 GPP_E_4 连接什么；
- 改 PMODE/pull/trigger/invert 可能把“一个误唤醒”变成“设备不工作/漏唤醒”；
- `PADCFGLOCK`/SAI 可能锁住 PADCFG；写失败会留下半配置；
- 改 BIOS 表需要 BIOS 源/刷写，风险最高；`BIOS/v890/bios_v890.exe` 尚未解出 GPIO 表
  （旧分析只到容器/加密层）。[L2/L3]

### 6.3 可逆性 / 验证 / 所需证据

- 可逆性：PADCFG 写若未锁，重启恢复 BIOS 默认；若锁，可能直到重启都无法改回；
  BIOS flash 可逆性低。
- 验证：读回 PADCFG0/1、pad 电平、STS/GEN、`gpe6F`、设备功能、wake。
- 所需证据：板级 schematic、BIOS GPIO 表/SPI dump、SATA/ISH/设备 presence、
  `PADCFGLOCK`/SAI 状态、T2 设备相关性。

---

## 7. 精准抑制 vs 真正根因修复

| 概念 | 定义 | 本案例 |
|---|---|---|
| **全局抑制** | 让整个 GPE 不派发，不碰源 | C：`_L6F→XL6F`，0x6F 整体静音 |
| **精准抑制** | 只关闭已证实源的 GPE 贡献，保留其他路径 | B1：清 GPP_E_4 的 GEN bit4 |
| **处理器修复** | 正确识别并清除源的中断状态，保留 GPE | D：`ISME+CAGS(+Notify)` |
| **根因修复** | 修正源为什么会断言/为什么被使能 | A：改 PADCFG/BIOS GPIO 表 |

- **B1 是精准抑制，不是根因修复。** 它没有回答“为什么 GPP_E_4 持续为高”以及
  “为什么 BIOS 把 GEN 置 1”。它只是把该 pad 从 0x6F 的 OR 项里去掉。
- **D 只有在“源已 deassert、STS 是陈旧锁存”时才是根因修复**（修复“缺 handler”）。
  如果源持续为高，D 只是反复清一个会立刻回来的状态。
- **A 是唯一能同时恢复功能和 wake 的根因修复**，但需要板级文档；当前不可安全实施。
- **判定标准：** 如果目标是“稳定使用”，C 足够；如果目标是“恢复 0x6F 其他 pad 的
  处理并只关错的那一位”，B1；如果目标是“让该 pad 恢复正常功能/wake”，A。
- **不要混淆：** B1 的“精准”是范围精准，不是因果精准。它仍然是 workaround。

---

## 8. 决策树与最小证据

### 8.1 决策树（按顺序，前一个不通过就停）

```
G0. 是否已明确授权任何寄存器写？
    ├─ 否 → 只做 T1/T2/T3 只读；保持 C；结束。
    └─ 是 → G1

G1. DSDT/BIOS/PCHS/LPCB/地址链是否全部匹配？
    ├─ 否 → 停止；重新采集；不要写。
    └─ 是 → G2

G2. T1 是否确认：只有 GPP_E_4 是 STS&GEN=1；E_16 已定性；无其他 2-tier 源？
    ├─ 否 → 保持 C；先解决 E_16/其他源；不要部署 B1a。
    └─ 是 → G3

G3. T1 高频采样：GPP_E_4 是 persistent high 还是 stale/edge？
    ├─ persistent → CAGS-only 无效；只有 GEN0（B1）或 A 可能有效 → G4
    ├─ stale → D（CAGS+Notify）可能足够；先做 T4d 判别 → G4
    └─ 不确定 → 补采样；不要写。

G4. T2 设备/所有权：是否有驱动 claim line 324/pin 230？GNVS 是否真的 0 hit？
    ├─ 有 owner / 有 wake 依赖 → 评估 wake 损失；不能接受 → 保持 C 或 A
    └─ 无 owner / 无依赖 → G5

G5. T3 S3/重启：GEN 是否被固件重写？wrapper 能否在首个 _L6F 清掉？
    ├─ 重写且无法及时清 → 需要 _WAK hook（更大改动）或保持 C
    └─ 可清 / 不重写 → G6

G6. T4 写语义：no-op write/readback 是否证明 GEN 是 RW、未锁？
    ├─ 否 → 保持 C；B1 不可行
    └─ 是 → G7

G7. T2b 控制：wrapper without GEN0 是否复现风暴？
    ├─ 否 → 停止；B1 因果未证明
    └─ 是 → G8

G8. E_16 取舍是否明确（B1a/B1b/B1c）且用户接受相应风险（wake 损失或潜在风暴）？
    ├─ 否 → 保持 C
    └─ 是 → 可在完整备份/回滚下试点 B1；否则 C。
```

### 8.2 最小证据表

| 证据 | 必须回答 | 通过标准 | 失败后果 |
|---|---|---|---|
| T1 全 GPP_E 扫描 | 是否只有 E_4 的 `STS&GEN=1`？E_16 的 PADCFG/STS/GEN/所有权？ | 只有 E_4；E_16 已定性；无其他源 | B1a 不足以覆盖所有源 |
| T1 高频采样 | E_4 是 persistent 还是 stale？ | 10 s 内 RXSTATE/STS 稳定或可解释 | CAGS-only 是否可行的判据缺失 |
| T2 设备相关性 | 是否有驱动/设备依赖 E_4？ | 无 owner、无 GNVS match、无活动相关 | 可能破坏设备/wake |
| T3 S3/重启 | GEN 是否被重写？ | 记录 pre/post；wrapper 可重清 | 需要 `_WAK` 或回退 C |
| T4 写语义 | GEN 是否 RW、未锁？ | no-op 读回不变；bit4 清后读回 `0x10000` | B1 不可行 |
| T2b 控制 | 风暴是否由 wrapper 复现？ | `gpe6F` ≥300/s | 因果未证明；停止 |
| 备份/回滚 | 是否能恢复？ | 完整 ESP + USB 测试 + 稳定 config | 不允许写 |

### 8.3 当前判定

- **不足以选 B1。** 缺口：E_16 定性、persistent/stale 判别、设备/wake 依赖、
  GEN 写语义/锁、S3 持久性、T2b 控制。
- **C 继续。** 不建议在缺口补齐前安装任何 `GEN0`/`CAGS` SSDT。
- 若用户只关心“稳定使用”，C 已经是答案；B1 是工程整洁性/精度优化，不是必需。

---

## 9. 下一阶段最小实验（只读优先）

> 所有实验默认只读；T4 是唯一写实验，必须单独授权。实验前记录基线、备份、
> 确认 DSDT/BIOS/PCHS/LPCB。不要在 EFI/SSD 上写；结果只写 `agents/scratch/G2/` 或 SD 的
> `gpe-diag/`。

### 9.1 T1 — 全 GPP_E group PADCFG/STS/EN 扫描（只读）

**目的：** 把“只有 E_4 是源”从单点读数升级为全组/全 2-tier 证据；给 E_16 定性；
判断 persistent vs stale。

**步骤：**
1. 校验 DSDT SHA256、PCHS=2、LPCB=0xFD000000、`/proc/iomem` 的 `INT34C5:00` 覆盖
   `0xFD6A0000–0xFD6AFFFF`。任何一次读数 `0xFFFFFFFF` → 停止，不用该读数；
   用第二条读路径（`pread`/ACPI OperationRegion）复核。
2. 对 GPP_E 的 25 个 pin（0..24）读：
   - `PADCFG0 @ 0xFD6A0A70 + 0x10*pin`
   - `PADCFG1 @ +4`，`PADCFG2 @ +8`（如存在）
   - `STS dword0 @0xFD6A014C`、`GEN dword0 @0xFD6A016C`
   - `HOSTSW_OWN @0xFD6A00BC`、`PAD_OWN @0xFD6A0040`
   - `PADCFGLOCK @0xFD6A0098`、`PADCFGLOCKTX @0xFD6A009C`
3. 对 18 个 GPCL group 的每个 dword 读 `STS/GEN`（跳过 `GPE_STS=0xFFFF` 的组），
   列出所有 `STS&GEN=1`。
4. 读 `PMC GPIO_GPE_CFG @0xFE001920`，找 4-bit 字段 = `0xC`（`PMC_GPP_E`）；
   读 FACP GPE0 `0x1860..0x187F`，记录 0x6F 的 STS/EN。
5. 高频采样（≥1 kHz，10 s）：`PADCFG0 bit1`、`STS bit4`、`GEN bit4`、
   `PMC 0x186D bit7`、`0x187D bit7`、`gpe6F` 计数。
6. 输出 JSON/CSV；不写任何寄存器。

**预期：**
- E_4：PADCFG0=`0x00080102`、PADCFG1=`0x30`、STS bit4=1、GEN bit4=1、
  HOSTSW_OWN bit4=0、PAD_OWN=0。
- E_16：PADCFG0/1 待定；STS bit16=0、GEN bit16=1、HOSTSW_OWN bit16=0。
- 其他 24 个 pad：多数 PADCFG 默认/功能配置；STS/GEN 不应有第二个 `1&1`。
- 高频：若 RXSTATE 恒 1、STS 恒 1 → persistent；若 RXSTATE 0/翻转 → stale/edge。

**反证：**
- 若发现第二个 `STS&GEN=1`（E_16 或其他）→ B1a 不足；需扩大处理或保持 C。
- 若 E_16 PADCFG 显示它是功能 wake（例如 ISH）→ 不能随便清 bit16；B1b 不可行。
- 若 RXSTATE 翻转/STS 跟随 → 不是静态 level；D/edge 方案需重新设计。
- 若 PADCFG0 与 E3b 不一致（例如 PMODE=1）→ 读路径或地址链有问题；停止。

**风险：** 只读；`/dev/mem` mmap 无效 MMIO 可能 SIGBUS，使用已验证范围/`pread`。
**回滚：** 无需；若读路径异常，停止并复核地址。
**证据：** 原始 hex、采样 CSV、脚本 SHA、时间戳。

### 9.2 T2 — 设备交互相关性（只读）

**目的：** 判断 GPP_E_4 是否被某个驱动/设备使用；B1 是否会破坏正常功能/wake。

**步骤：**
1. Linux live：`gpioinfo` 看 line 324；`/sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins`
   看 pin 230；`/sys/kernel/debug/gpio`；`dmesg | grep -i "INT34C5\|gpio\|i2c-hid\|RTS522A"`；
   `lspci -nn`、`lsusb` 记录设备 presence。
2. 记录 `HOSTSW_OWN bit4` 是否在驱动 bind 后变为 1；`PAD_OWN` 是否变化。
3. 逐个改变设备状态（不写硬件，只做用户态操作）：
   - 触摸板输入、TrackPoint；
   - Wi-Fi/BT 开/关（`ip link`/`bluetoothctl`，若可用）；
   - SD 插/拔（只读挂载或不动数据）；
   - 指纹（若有驱动/工具）；
   - 合盖/开盖、AC 插/拔、电源键短按（避免关机）；
   - USB/显示/音频活动。
4. 每次记录 `gpe6F` 速率、`STS bit4`、`RXSTATE`、`PADCFG0`。
5. 不卸载/重载驱动，不写 sysfs 硬件参数；只做用户态、可逆操作。

**预期：** 无 owner；HOSTSW_OWN bit4 保持 0；设备活动不改变 E_4 状态；
`gpe6F` 只随 0x6F 使能状态变化（RP08 `_PRW` 引用），不随设备 I/O 变化。

**反证：**
- 某驱动 claim line 324/pin 230 → E_4 是设备 IRQ；B1 可能影响其 wake/IRQ。
- `HOSTSW_OWN bit4` 变 1 → OS 接管；GEN 清位的效果可能被驱动重配。
- 设备活动与 `STS/RXSTATE` 相关 → E_4 是设备信号；需重新评估 B1。
- 若 E_4 与 SD/读卡器相关 → 与 PSW2 混淆；重新核对 pad。

**风险：** 用户态设备操作可能触发误唤醒/耗电；避免写硬件、避免拔内部盘。
**回滚：** 停止操作；设备状态恢复；无需寄存器回滚。
**证据：** `gpioinfo`/`pinmux-pins` 输出、dmesg、每次操作的采样。

### 9.3 T2b — 控制实验（wrapper without GEN0；无寄存器写）

**目的：** 证明“安装 `_L6F` wrapper（不含 GEN0）”会在目标配置复现 0x6F 风暴；
否则 B1 的因果不成立。

**配置矩阵（每个 cell 需重启；单独授权）：**

| Cell | #21 `_L6F→XL6F` | #16–#19 `_PRW→XPRW` | #20 `GGPE 6F→69` | 预期 |
|---|---|---|---|---|
| S0 当前 C | 开 | 开 | 开 | 无风暴 |
| S1a `_L6F` only | 关 | 开 | 开 | 可能复现（ACPICA auto-enable method GPE） |
| S1b `_PRW` only | 开 | 关 | **关** | 若 `_PRW` 指向 0x6F，可能复现；若 #20 开则指向 0x69，无效 |
| S1c both，干净 | 关 | 关 | **关** | 应复现；这是 T2b 的控制 |
| S1d both，保留 #20 | 关 | 关 | 开 | `_PRW` 指向 0x69；`_L6F` 仍可能 auto-enable 0x6F；记录 `gpe69/gpe6F` |

> **关键：** 旧文档说“保留 #20 当常量”。在 S1b/S1c 里 #20 会改变 `_PRW` 的 GPE 号，
> 不是常量。要证明 B1，至少做 S1c（#20 关）和 S0；S1a 用于判断 ACPICA 是否 auto-enable。
> [L2]

**步骤：**
1. 完整 ESP/config 备份；USB 测试 ESP；稳定 config 可回退。
2. 按 cell 改 config（只改 ACPI Patch Enabled / Add），不写硬件。
3. 启动后 3×10 s 记录 `gpe6F`、`gpe69`、SCI、`GEN/STS`。
4. 时间盒 30 s；若风暴过强/温度异常，立即回退。
5. 记录 ACPI error、`pmset`/dmesg。

**预期：** S0 `gpe6F` ≤1/s；S1c ≥300/s；S1a 可能 ≥300/s（ACPICA auto-enable）；
S1b 若 #20 关且 `_PRW` 指向 0x6F，可能复现；若 #20 开，`gpe69` 上升而 `gpe6F` 不升。

**反证：**
- S1c 不复现 → 风暴不依赖 `_L6F`/0x6F 使能；停止，不要测 GEN0。
- S1a 不复现 → macOS ACPICA 行为与 Linux 不同；B1 的 wrapper 可能不会 auto-enable 0x6F；
  需要重新设计“如何让 GEN0 被执行”（例如 `_INI`/`_WAK`）。
- S1b 在 #20 开时复现 → #20 未生效/`_PRW` 不走 `GGPE`；重新核对。

**风险：** 风暴回归（CPU/温度）；启动失败；config 改错。
**回滚：** 恢复完整 ESP/config；重启；C 基线。
**证据：** 每个 cell 的 config diff、`gpe6F/gpe69`、SCI、寄存器读数。

### 9.4 T3 — S3 / 重启前后持久性（只读）

**目的：** 回答“固件是否在 S3/重启后重写 GEN”；wrapper 是否能在第一个 `_L6F` 清掉；
是否存在“GEN=1 但 0x6F 未 enable”的潜在风险。

**步骤：**
1. 先确认机器能进/出 S3；若 `hostBridge.preventSleep`/S3 不可用，记录“S3 不可用”，
   不要把 S3 失败归因于 B1。
2. 在 B1/C 状态下，记录 pre：`GEN/STS/PADCFG0/PMC 0x186D/0x187D/gpe6F`。
3. 触发 S3（Linux `rtcwake -m mem -s 20`；macOS `pmset sleepnow`）。
4. resume 后尽快（<1 s）读一次；1 s/10 s 再读；记录第一个 `_L6F` 是否运行。
5. 冷启动/重启各 3 次，重复。
6. 若 B1 已装：记录 GEN 是否回到 `0x10010`、多久被清、期间 `gpe6F` 是否尖峰。

**预期：**
- 重启：BIOS 重新初始化 GPIO，GEN 很可能回到 `0x10010`；wrapper 首个 `_L6F` 清。
- S3：不确定；可能保留 `0x10000`，也可能被 BIOS 恢复 `0x10010`。
- 若 GEN=1 且 0x6F 未 enable：`gpe6F` 不升，但下一次 0x6F enable 会风暴；这是潜在风险。

**反证：**
- S3 后 GEN=1 且 `gpe6F` 立即高，wrapper 未及时清 → B1 需要 `_WAK` hook 或回退 C。
- S3 后 GEN=0 且 `gpe6F` 0 → 持久性良好。
- 冷启动后 GEN=1 但 `gpe6F` 0 且长时间不升 → 0x6F 未 enable；记录为潜在风险，不算通过。

**风险：** S3 挂起/恢复失败；数据丢失（先保存工作）；需要强制断电。
**回滚：** 强制关机/重启；boot C；恢复备份；不要改 EFI。
**证据：** pre/post 读数、时间戳、`pmset -g log`/dmesg、`gpe6F` 采样。

### 9.5 T4 — 写实验（仅在单独授权后）

> **本节不授权任何写。** 只有在 T1/T2/T3 完成、E_16 结论明确、完整备份/回滚就绪、
> 用户明确授权“对 `GPI_GPE_EN @0xFD6A016C` bit4 做一次 RMW”后才可执行。

#### T4a — no-op write / readback（语义/锁）

- 在 **C 基线** 下（0x6F 仍被硬屏蔽），写当前值 `0x00010010` 回 `GEN`，读回。
- **写路径必须是 ACPI OperationRegion/SSDT（与 B1 同一路径）；`/dev/mem` 只读旁证，不用于写。**
- 目的：确认 GEN 是普通 RW、未被锁；不是 RW1C。
- 预期：读回 `0x00010010`。
- 反证：读回变化（例如 bit4/bit16 被清）→ 语义不是普通 RW；停止，不要继续；
  重启让 BIOS 恢复。
- 风险：若 GEN 是 RW1C，写 `0x10010` 会清 bit4/bit16；但在 C 下 0x6F 屏蔽，
  不会风暴；bit16 wake 暂时丢失，重启恢复。
- 回滚：重启；GEN 由 BIOS 恢复。

#### T4b — 清 bit4（C 基线下的 B2 预检）

- 写 `0x00010000` 到 `GEN`，读回；确认 bit4=0、bit16=1。
- **同样使用 ACPI OperationRegion 写路径；不要用 `/dev/mem` 写。**
- 目的：验证写路径/地址/锁，不引入风暴（0x6F 仍屏蔽）。
- 预期：读回 `0x00010000`；`STS` 仍 `0x14`；`gpe6F` ≤1/s。
- 反证：读回仍 `0x10010` → 锁定/失败；停止，保持 C。
- 风险：同 T4a；写错地址（必须 exact-address 断言）。
- 回滚：重启；恢复 C。

#### T4c — 完整 B1（wrapper + GEN0；0x6F 使能）

- 安装 §12 的 SSDT（design only，先 `iasl`/`ocvalidate`）；保留/调整 #20/#16–#19 按 T2b 结论。
- 预期：B1a `GEN 0x10010→0x10000`；B1b `0x10010→0x00000000`；`gpe6F` ≤1/s；
  SCI 20–35/s；无 ACPI error。
- 反证：
  - GEN 不是预期值（B1a `0x10000` / B1b `0x00000000`）→ 写失败/锁定 → 回退 C。
  - `gpe6F` 仍高 + GPIO STS bit4=1 → 先看 GEN；若 GEN=0，可能是 E_16/其他源。
  - `gpe6F` 仍高 + GEN=0 + E_16 STS=1 → E_16 风暴；回退 C 或 B1b/B1c。
  - 设备功能/wake 回归 → 回退 C/A。
- 风险：风暴回归、E_16 风暴、wake 丢失、启动失败。
- 回滚：删除 SSDT/恢复 ESP；重启；C 基线。测试时间盒 30 s；若风暴过强/温度异常，
  立即强制断电，不要在风暴中继续观察。

#### T4d — CAGS-only 判别（可选，低风险写）

- 在 wrapper 中只加 `CAGS(0x000E0004)`，不加 GEN0；保留 GEN。
- 预期：若 stale → `gpe6F` 降到 ≤1/s；若 persistent → 仍高。
- 反证：仍高 → persistent；转 T4b/T4c 或 A。
- 风险：CAGS 写 STS；OEM 先例；若 persistent 只是多写；可能丢一次 wake。
- 回滚：删除 SSDT/恢复 `_L6F`；重启。

---

## 10. 预写检查表（B1；全部通过才允许 GEN 写）

| # | 检查项 | 证据/命令 | 通过标准 |
|---:|---|---|---|
| 1 | 明确授权 | 用户书面授权：目标 `GPI_GPE_EN @0xFD6A016C` bit4 + SSDT 安装 | 有；范围/实验名明确 |
| 2 | 固件身份 | DSDT SHA256、BIOS 8.60、PCHS=2、LPCB=0xFD000000 | 全部匹配 |
| 3 | Patch #21 | 稳定 config #21 Count=1；运行 DSDT/ACPI dump 有 `XL6F`、无 `_L6F` | 恰好一次；无重复 |
| 4 | 命名空间 | `AL6F` 存在；`CPRT/SGGP/P1GP/P2GP/P3GP` 存在；`GADR/GGRP/GNMB/CAGS` 存在 | 全部可解析；否则 fail-closed |
| 5 | Pad 身份 | GPCL[14]={0x6A0000,0x19,0x0A70,0xBC,0x40,0x014C,0x0140}；GPIO 324 | 与 E3b 一致 |
| 6 | 地址链 | `GADR(14,5)=0xFD6A014C`；`GEN=0xFD6A016C`；bit4；mask 0x10 | 与 E3b 一致 |
| 7 | 目标状态 | `GEN=0x00010010`、`STS=0x00000014`、`PADCFG0=0x00080102`、`PADCFG1=0x30` | 3 次/1 s 稳定；无 0xFFFFFFFF |
| 8 | 所有权 | `HOSTSW_OWN bit4=0`、`PAD_OWN pin4=0`；无驱动 claim line 324/pin 230 | 与 E3b 一致；T2 通过 |
| 9 | 锁 | `PADCFGLOCK @0xFD6A0098`、`PADCFGLOCKTX @0xFD6A009C` 已读 | 记录；若锁，B1 的 GEN 写仍可能可行，A 不可行 |
| 10 | 唯一候选 | 全 GPP_E/全 2-tier 扫描：只有 E_4 是 `STS&GEN=1` | T1 通过 |
| 11 | E_16 | `PADCFG/STS/GEN/HOSTSW/PAD_OWN` 已读；B1a/B1b/B1c 选择明确 | 有书面结论；否则不装 |
| 12 | 设备/wake | GNVS 7 字段 0 hit；T2 无 owner/依赖；wake 取舍已接受 | 有书面接受 |
| 13 | 读路径一致 | E3 mmap、`/dev/mem` pread、ACPI OperationRegion 三者一致 | 一致；任一 0xFFFFFFFF → 停 |
| 14 | 写语义 | T4a no-op 读回不变；T4b bit4 清后 `0x10000` | 通过；否则停 |
| 15 | S3/重启 | T3 记录 GEN pre/post；wrapper 可重清 | 有结论；若不可清，需 `_WAK` 或 C |
| 16 | 控制实验 | T2b S1c 复现风暴；S0 无风暴 | 通过；否则停 |
| 17 | SSDT 质量 | `iasl` 0 errors；`ocvalidate` 通过；无重复 `GEN0/_L6F`；AML 大小合理 | 通过 |
| 18 | 备份 | 完整 ESP（含 `EFI/BOOT`）+ USB 测试 ESP + 稳定 config + rescue | SHA256 验证 |
| 19 | 回滚演练 | 能在 USB ESP 上启动 C；知道如何删 SSDT/恢复备份 | 已演练 |
| 20 | 功能基线 | 触控/蓝牙/Wi-Fi/指纹/SD/音频/显示/电池/S3 基线已记录 | 有基线 |

---

## 11. 回滚步骤

### 11.1 立即回滚（系统不稳定/风暴/启动失败）

1. **强制断电**（长按电源），不要反复重启；避免风暴/过热。
2. 用 **USB 测试 ESP** 启动（稳定 config，C 基线）；不要改内部 ESP。
3. 删除/禁用 `SSDT-G83-GEN1.aml`（`OC/ACPI` + `config.plist` 的 `ACPI > Add`）。
4. 恢复完整 ESP 备份（含 `EFI/BOOT` 与 `OC/`），用 SHA256 验证。
5. 重启；确认 `gpe6F` ≤1/s、SCI 20–35/s；确认 C 基线。
6. 记录失败现象、寄存器读数、config diff；不要在同一 boot 继续写。

### 11.2 配置回滚（B1 试点失败但能启动）

1. 在 OpenCore 中禁用新增 SSDT；保留 #21（`_L6F→XL6F`）和 #20/#16–#19。
2. 重启；确认 `_L6F` 不再存在、0x6F 不派发。
3. 若 GEN 被写成 `0x10000`，重启让 BIOS 恢复；若重启后仍 `0x10000`，记录（可能
   固件未重写），但不影响 C。
4. 恢复 `Backups/stable-hardmask-20261127-1938/OC/config.plist`（SHA `469ccc87…`）。
5. 复测 `gpe6F`、SCI、功能矩阵。

### 11.3 设备/wake 回归

1. 若某设备运行 IRQ 坏：先确认 B1 只改了 GEN bit4，没有碰 PADCFG/所有权；
   重启恢复 GEN；若仍坏，恢复完整 ESP。
2. 若某 wake 丢失：记录是哪一个 wake；C 基线本来也丢所有 0x6F wake；若必须恢复，
   回 A（根因修复）/保持 C，不要用 B1 假装恢复。
3. 若 E_16 风暴：回退 C；或按 T1 结论选 B1b/B1c；不要在未定性时清 bit16。

### 11.4 写失败/锁定

1. 读回仍 `0x10010` → 写被锁/未生效；不要反复写；回退 C。
2. 若误写导致 `GEN` 其他位变化：立即停止；重启让 BIOS 恢复；记录读回值。
3. 若 GEN 是 RW1C（no-op 写导致清位）：不要写回“恢复”（会再清）；重启。
4. 若 S3 后 GEN 恢复且 wrapper 不能及时清：回退 C；或设计 `_WAK` hook（单独评审）。

### 11.5 备份要求

- 完整 ESP 备份必须含 `BOOT/` 与 `OC/`；旧 `Backups/stable-hardmask-20261127-1938/`
  只有 `OC/`，**不足以单独回退**（F 报告已指出）。
- USB 测试 ESP 必须先验证能启动 C；不要直接改内部 ESP。
- 保留 rescue EFI（<PHONE_UEFI>）；不要修改它的 EFI。
- 不刷 BIOS、不改内部 SSD、不碰 SD 的 `EFI/`。

---

## 12. Design-only DSL（不编译、不安装）

> 以下仅为设计态伪代码/ASL 片段；未运行 `iasl`，未安装。真正实现前必须：
> `iasl` 0 errors、`ocvalidate`、命名空间冲突检查、完整备份、单独授权。

```asl
/*
 * SSDT-G83-GEN1 — DESIGN ONLY, NOT COMPILED, NOT INSTALLED.
 *
 * Target: Dynabook G83/HR, BIOS 8.60, DSDT b97a49fa...
 * Scope:  GPP_E_4 (ACPI 0x000E0004, GPIO 324), GPI_GPE_EN @0xFD6A016C bit4.
 *
 * Preconditions:
 *   - Patch #21 renames OEM _L6F -> XL6F, exactly once.
 *   - T1/T2/T3/T4 passed; E_16 disposition decided; user authorized the write.
 *   - Old SSDT-G83-GEN0.aml is NOT loaded (duplicate GEN0 would conflict).
 */

DefinitionBlock ("", "SSDT", 2, "G83FIX", "GEN1", 0x00000001)
{
    External (\CPRT, FieldUnitObj)
    External (\SGGP, FieldUnitObj)
    External (\P1GP, FieldUnitObj)
    External (\P2GP, FieldUnitObj)
    External (\P3GP, FieldUnitObj)
    External (\_SB.GADR, MethodObj)
    External (\_SB.GGRP, MethodObj)
    External (\_SB.GNMB, MethodObj)
    External (\_SB.CAGS, MethodObj)
    External (\_GPE.AL6F, MethodObj)
    External (\_GPE.P0L6, MethodObj)
    External (\_GPE.P1L6, MethodObj)
    External (\_GPE.P2L6, MethodObj)
    External (\_GPE.P3L6, MethodObj)

    /* Failed GEN0 attempts; 3 strikes then stop to avoid a write loop. */
    Name (GATN, Zero)

    Scope (\_SB)
    {
        /*
         * GEN0(pad) — clear one GPI_GPE_EN bit; fail closed.
         * Return: 0 = already clear, 1 = cleared, 2..7 = refused/failed.
         *
         * Only 0x000E0004 is accepted. The full STS base is asserted to
         * 0xFD6A014C, so a wrong PCHS/LPCB/GPCL/table cannot redirect the
         * write to RAM or another community.
         */
        Method (GEN0, 1, Serialized)
        {
            If (LNotEqual (Arg0, 0x000E0004)) { Return (0x02) }

            Store (\_SB.GGRP (Arg0), Local0)            /* 14 */
            Store (\_SB.GNMB (Arg0), Local1)            /* 4 */
            Store (ShiftRight (Local1, 0x05), Local4)   /* 0 */
            Store (\_SB.GADR (Local0, 0x05), Local3)    /* 0xFD6A014C */

            If (LNotEqual (Local4, Zero)) { Return (0x05) }
            If (LNotEqual (Local3, 0xFD6A014C)) { Return (0x05) }

            OperationRegion (GPPX, SystemMemory,
                Add (Local3, Multiply (Local4, 0x04)), 0x24)
            Field (GPPX, DWordAcc, NoLock, Preserve)
            {
                STSX,   32,
                Offset (0x20),
                GENX,   32
            }

            Store (GENX, Local5)
            If (LEqual (Local5, 0x00010000)) { Return (Zero) }
            If (LNotEqual (Local5, 0x00010010)) { Return (0x06) }

            /* Clear bit4 only; preserve bit16 and every other GEN bit. */
            Store (And (Local5, 0xFFFFFFEF), Local6)
            Store (Local6, GENX)

            Store (GENX, Local7)
            If (LNotEqual (Local7, Local6)) { Return (0x07) }

            Return (One)
        }
    }

    Scope (\_GPE)
    {
        Method (_L6F, 0, NotSerialized)
        {
            /* Replicate the OEM chain: AL6F + CPRT-gated P0L6..P3L6. */
            If (CondRefOf (\_GPE.AL6F)) { \_GPE.AL6F () }

            If (LEqual (\CPRT, One))
            {
                If (LAnd (LEqual (\SGGP, One), CondRefOf (\_GPE.P0L6)))
                {
                    \_GPE.P0L6 ()
                }
                If (LAnd (LEqual (\P1GP, One), CondRefOf (\_GPE.P1L6)))
                {
                    \_GPE.P1L6 ()
                }
                If (LAnd (LEqual (\P2GP, One), CondRefOf (\_GPE.P2L6)))
                {
                    \_GPE.P2L6 ()
                }
                If (LAnd (LEqual (\P3GP, One), CondRefOf (\_GPE.P3L6)))
                {
                    \_GPE.P3L6 ()
                }
            }

            /* Three failed writes then stop; a successful write resets. */
            If (LLess (\GATN, 0x03))
            {
                Store (\_SB.GEN0 (0x000E0004), Local0)

                If (LEqual (Local0, One))
                {
                    Store (Zero, \GATN)

                    /*
                     * OPTIONAL, SECOND WRITE, SEPARATE AUTHORIZATION:
                     * only after GEN bit4 is confirmed 0. If the pad is
                     * still high, STS re-latches; that is expected.
                     *
                     * \_SB.CAGS (0x000E0004)
                     */
                }
                ElseIf (LGreaterEqual (Local0, 0x02))
                {
                    Increment (\GATN)
                }
            }
        }
    }
}
```

**设计说明：**

1. **精确地址断言**：`Local3 == 0xFD6A014C` 是 fail-closed 的核心；旧的
   `low16 != 0xFFFF` 不够。
2. **只接受 `0x00010010`**：任何其他值（0、`0xFFFFFFFF`、多 bit）都拒绝写。
   若固件版本改变 GEN 值，先重新评估，不要放宽守卫。
3. **readback**：写后读回；失败返回 0x07，wrapper 计 3 次后停止。不要写回原值
   “恢复”（若 GEN 是 RW1C 会再次清位）；重启让 BIOS 恢复。
4. **bit16 保留**：`0xFFFFFFEF` 只清 bit4；但保留 bit16 不等于 E_16 安全（§4.5）。
5. **可选 CAGS**：单独授权；只在 GEN 成功后调用；不要把它当成功判据。
6. **不定义 `_WAK`**：`\_SB._WAK` 已存在（DSDT:7650）；要 hook 需重命名/包装，
   属于更大改动，不在 B1 最小范围。

---

## 13. 未解决问题与需要用户决策

1. **E_16 的用途**：GPP_E_16 / GPIO 336 / Linux pin 242 `ISH_GP_7`；`GEN=1`、`STS=0`、
   ACPI-owned、无 handler。是 ISH wake、板级信号，还是未使用？T1 必须读 PADCFG/STS 并采样。
   **决策：** B1a（保留，接受潜在风暴）、B1b（清 bit16，接受 wake 损失）、B1c（加 handler）、
   B1d（保持 C）。未定前不装 B1。
2. **E_4 的板级信号**：无 GNVS match、无驱动 owner；可能是 EC/板级 wake 或未使用。
   需要 schematic/BIOS GPIO 表。**决策：** 是否接受“丢失该 wake”的 B1；还是只做 C。
3. **persistent vs stale**：当前单次 RXSTATE=1 指向 persistent；需要 T1 10 s 采样/T4d。
   **决策：** 若 persistent，D 无效；只有 B1/A。
4. **GEN 写语义/锁**：coreboot 指向 RW；但无 OEM 先例；T4a/T4b 必须确认。
5. **S3 持久性**：未知；T3 必须测；若 wrapper 不能及时清，考虑 `_WAK` 或 C。
6. **控制实验 #20 混淆**：T2b 必须把 #20 当变量；旧“保留 #20”会污染 `_PRW` 路由。
7. **备份缺口**：旧 `Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，没有 `BOOT/`；
   写前必须完整 ESP 备份 + USB 测试。
8. **是否值得做 B1**：C 已稳定；B1 不带来用户可见收益，且引入 E_16 风险。
   若目标是“工程整洁/恢复其他 0x6F pad”，在 T1/T2 通过后再做；否则保持 C。

---

## 14. 证据索引

### 14.1 本地 ACPI / DSDT

| 对象 | 位置 |
|---|---|
| `_L6F` | `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:28729-28770` |
| `GADR` | `DSDT.dsl:10401-10406` |
| `GGRP` | `DSDT.dsl:10420-10424` |
| `GNMB` | `DSDT.dsl:10426-10429` |
| `GINF` | `DSDT.dsl:10377-10387` |
| `GPCL[14]` | `DSDT.dsl:10097-10106` |
| `CAGS` | `DSDT.dsl:10791-10818` |
| `ISME` | `DSDT.dsl:10820-10848` |
| `SHPO` | `DSDT.dsl:10705-10730` |
| `PSW2` 字段 | `DSDT.dsl:2028`；GNVS region `668-669` |
| `_WAK` | `DSDT.dsl:7650-7658` |
| `PNVA/PCHS/LPCB` | `DSDT.dsl:9464-9520` |
| `AL6F` | `SSDT-5.dsl:2905-2946` |
| `P0L6..P3L6` | `SSDT-2.dsl:1517/1527/1537/1549` |
| 旧 `GEN0` | `Sources/ACPI/SSDT-G83-GEN0.dsl:59-87, 98-127`；`:126` 是 `GEN0(\PSW2)` |

### 14.2 E3b raw / E3 raw

| 对象 | 位置 |
|---|---|
| E3b pad 读数 | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` |
| E3b GNVS 读数 | `raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt` |
| E3b JSON | `e3b-pad/e3b.json`、`e3b-gnvs/e3b.json` |
| E3 group14 扫描 | `raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt`（g14 段） |
| PSW2 值 | `compare_A_vs_B.txt:15` |
| E2 三相 | `E2E3_SUMMARY.md:12-21` |

### 14.3 配置 / 外部源码

| 对象 | 位置/URL |
|---|---|
| 稳定 config #16–#21 | `Backups/stable-hardmask-20261127-1938/OC/config.plist` |
| coreboot GPIO 位定义 | `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/include/intelblocks/gpio_defs.h`（2026-11-28） |
| coreboot `gpi_enable_gpe` | `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/gpio/gpio.c`（2026-11-28） |
| coreboot TGL PMC | `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/pmc.h`（2026-11-28） |
| Linux TGL pinctrl | `https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c`（2026-11-28） |
| Linux `intel_gpio_irq_wake` | `https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-intel.c`（2026-11-28） |
| ACPICA GPE 初始化 | `https://raw.githubusercontent.com/acpica/acpica/master/source/components/events/evgpeblk.c`（2026-11-28） |
| FACP GPE0 | `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl:39,45`（0x1860, len 0x20） |

---

## 15. 与旧报告的差异（供交叉核对）

| 旧说法 | G2 复核 | 依据 |
|---|---|---|
| B1 条件式，保留 bit16 即可 | 保留 bit16 必要但不充分；E_16 是活源 | §4.5；E3 group14 GEN=0x10010 |
| 旧 `GEN0(PSW2)` 是 no-op，不能装 | 同意；补充：PSW2 是 GNVS 字段，不是常量；旧 `GEN0` 守卫不足 | §4.8/§4.9 |
| STS `0x14→0x04` 是 B1 预期 | 只有 GEN0+CAGS 才可能；persistent 时会回 `0x14`；不要用 STS 判成功 | §4.3 |
| T2 必须同时恢复 `_L6F` + `_PRW` | `_L6F`-only 也可能复现（ACPICA auto-enable method GPE）；#20 会污染 `_PRW` 路由；做矩阵 | §3.5/§9.3 |
| 保留 #20 当常量 | 在恢复 OEM `_PRW` 的 cell 里 #20 不是常量；S1b/S1c 要关 #20 或显式记录 `gpe69` | §3.5 |
| A 只读调查 | 同意；补充：PMODE=0/GPIO + no pull + level + no invert 指向 `PAD_CFG_GPI_SCI`，不是 native SATA | §1.2/§6 |
| D 是“正确处理源” | 只在 stale/瞬态下成立；persistent 时无效；无 owner 无法 Notify | §5 |
| 352/s 是硬件频率 | 仍不支持；是 OS/workqueue 循环率 | 旧 C 报告；§0 |

---

## 16. 一句话总结

**当前保留 C；B1 的地址/bit/RMW 机制成立，但 GPP_E_16 的潜在风暴、E_4 的持续性/
wake 归属、GEN 写锁、S3 持久性四项证据未齐，B1 不能部署。先做 T1/T2/T3；只有在
T1 证明 E_16 可控、T2 证明无设备/wake 依赖、T3 证明可重清、T4 证明可写之后，
才允许在完整备份下试点 B1；否则 C 是正确答案。**

---

*G2，2026-11-28。只读设计；未编译、未安装、未写寄存器、未改 EFI/ACPI/BIOS、未重启。*
