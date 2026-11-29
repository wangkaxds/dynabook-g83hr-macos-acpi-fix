# E3b 第二轮 Agent E — 中断风暴因果链审计

> **范围**：只读。未写任何寄存器 / sysfs / EFI / ACPI，未重启，未运行 V8.90 / REA。
> **数据**：`E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/`（E2/E3）、
> `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`（E3b）、
> 本地 ACPI `Captures/SysReport-20261127-0451/ACPI/`、
> 04:52 诊断包 `<SD_VOLUME>/gpe-diag/gpe-diag-20261128-045218.tar.gz`（只读解包到临时目录）、
> Linux / coreboot / EDK2 公开源码。
> **证据等级**：L1 直接观测；L2 多源高置信推断；L3 假设；L4 已排除/不支持。
> 文中每个断言都标注等级；旧报告的具体过度推断集中在 §7.2。

---

## 0. 结论（先看这里）

1. **因果链成立（L2）**：`GPP_E_4`（PMODE=0、输入、无内部 pull、RX=1、SCI route、level）
   → `GPI_GPE_STS.bit4=1`（`0xFD6A014C=0x14`）且 `GPI_GPE_EN.bit4=1`（`0xFD6A016C=0x10010`）
   → 2-tier GPIO GPE OR → PCH `GPE0_STS` 0x6F（`0x186D` bit7）
   → `GPE0_EN` 0x6F（`0x187D` bit7）→ SCI（IRQ9）
   → `_L6F` → `AL6F`（对本 pad 不做任何 `CAGS`）
   → ACPICA `finish_gpe` 清 PCH STS、条件恢复 EN
   → GPIO 侧 OR 仍为 1 → PCH STS 立刻重锁 → 352/s 闭环。
2. **路由成立（L2）**：`GPCL[14]` = `{0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140}`；
   `LPCB=0xFD000000`；`GEI/GED=[2,3,5]/[0,0,0]`；group 14 dword 0 不在 direct 表
   → `GGPE()` 返回 `0x6F`；`ISME(0x000E0004)=1`。
   独立旁证：coreboot TGL `pmc.asl` 把 GPE0 `STS[127:96]` 的 **bit15 命名为 `GPIO_TIER_2`**，
   而 `0x6F = 111 = 96 + 15`。
3. **bit4 是当前唯一候选（L1/L2）**：`STS=0x14`（bit2、bit4），`GEN=0x10010`（bit4、bit16）；
   `STS & GEN = 0x10`。在 DSDT 声明的 18 个 `GPCL` 组的全扫描里，非 direct dword 中
   只有 `group 14 / dword 0 / bit 4` 同时 `STS=1 & GEN=1`。bit2 是 `GEN=0` 的残留；
   bit16 是 `GEN=1` 但 `STS=0`。
4. **level vs latch：现有数据只证明“2-tier OR 持续高”，不证明“pad 持续高”（L1/L2）**。
   374 个 1 Hz 样本全部 `STS=1`，且 `EN=1/STS=0` 为 **0**；这排除了“会自行撤销的脉冲源”
   和“每周期有人清 GPIO STS”的模型，但 **不能区分**：
   - A：pad 持续高，清 STS 后立即重设；
   - B：一次性锁存 STS，pad 已低，但因无人清 GPIO STS 而永久保持。
   两者在 ACPI/PCH 层的观测完全一致。E3b 的单次 `PADCFG0.RX=1` **偏向 A**，
   但单次采样不足以证明“持续高”，也可能是“偶发高”或“idle-high 的 active-low IRQ”。
5. **352/s 是软件往返延迟，不是源频率（L2）**：周期 2.84 ms；`EN=0` 的派发窗口占 91.2%
   （≈2.59 ms），`EN=1/STS=1` 的等待窗口占 5.1%（≈0.145 ms）。04:52 boot 的
   `kworker 254 s / 96031 事件 = 2.64 ms/事件` 与 2.84 ms 吻合，但 worker 名是 `-events`，
   CPU-vs-wait 的精确拆分仍是 L3。
6. **其他源基本排除（L2/L4）**：STS bit2（GEN=0）、GEN bit16（STS=0）不贡献；
   EC 是 0x6E，PCIe 热插拔/PME 是 GPE0 的其他位；0x6F 在 coreboot 位图里专属
   `GPIO_TIER_2`；`_L6F/AL6F` 的 8 个 pad 全部 `ISME=0`，且即使 `CAGS` 也写不到 group 14 的
   `0x14C` dword。SMM/固件直接置位的残余可能仍在，但 W1C 状态位不能用“写 1”置位，
   且 `PADCFG0.RXRAW1=0`、`PMODE=0`，可走的强制路径很窄（L3）。
7. **04:52 boot 的旧解释是错的（L1 更正）**：`gpe-0.txt` 原文是
   `96031  STS disabled  unmasked`。`STS` token 存在 ⇒ **硬件 STS=1**；`EN` 缺失 ⇒ EN=0；
   `disabled` ⇒ 软件 runtime 引用为 0。不是“STS=0 / 源消失”。C 报告 §1 表格把它写成
   “STS=0，源消失”，与 C 自己 §2.1 的 token 映射矛盾。正确解释：GPE 被 runtime 关掉，
   STS 仍为 1，计数冻结；OR 仍然高。这与 B/C 相位的暂停态是同一状态。
8. **下一步**：先做 **纯只读** 的高频 `RXSTATE + GPIO STS/GEN + PCH STS/EN` 联合采样，
   并增加 **`STS=1 & GEN=0` 对照 pad 的 `PADCFG0/1` 调查**（可在不写任何寄存器的情况下
   证明 GPIO STS 是否可能是 stale latch）。之后若需闭合 A/B，再做经单独授权的
   `W1C GPIO STS`（写 `0x10` 到 `0xFD6A014C`）与 `GEN0`（清 `0xFD6A016C` bit4）；
   这两项不在本轮执行。

---

## 1. 审计范围与方法

### 1.1 本轮实际做了什么

- 读取并交叉核对：E3b brief、E2/E3/E3b 原始数据、本地 DSDT/SSDT/FACP、A–G 第一轮报告。
- 独立重算 374 个 1 Hz 样本的分布与速率（Python 读 `samples.csv`，不用旧报告的数字）：
  `341 / 19 / 14 / 0`，总计 374；A 相 352.06/s、B 相稳态 352.4/s、C 相稳态 352.3/s、
  smoke 351.93/s。
- 只读解包 04:52 诊断 tar，核对 `gpe-0.txt`、`gpe-10.txt`、`ps-cpu.txt`、`dmesg.txt`。
- 读取 coreboot `gpio_defs.h` / `pmc.asl` / `gpio.c` 与 Linux `pinctrl-tigerlake.c`，
  核对 PADCFG 位域、GPE0 0x6F 的位名、GPP_E4 的 INTSEL。
- **没有**读写任何硬件寄存器；没有执行 `W1C`、`GEN0`、`CAGS`、`SHPO`；
  没有改 EFI/ACPI/BIOS；没有重启。

### 1.2 一个必须先说清的事实

E2/E3/E3b 全部来自 **SystemRescue Linux 6.18.60**，不是 macOS。
因此：

- “352/s”是 **Linux ACPICA 路径**的速率；macOS 的速率可能不同（L2/L3）。
- 因果链的硬件段（GPIO → 2-tier OR → PCH GPE0 → SCI）是 OS 无关的（L2）。
- 当前 macOS 的 “global mask” 是另一套抑制配置；不要把 Linux 的未屏蔽状态与 macOS 的
  已屏蔽状态混为一谈。E3/E3b 的 `gpe6F` flags 全部是 `unmasked`（L1）。

---

## 2. 因果链重建

### 2.1 端到端链路（每一级都给出寄存器/地址）

```
[板级信号 / strap / 器件线]
        │  GPP_E_4：PMODE=0(GPIO), TXDIS=1, RXDIS=0, PULL=0, RX=1,
        │           RXEVCFG=level, RXINV=0, RXRAW1=0, SCI route=1
        ▼
GPI_GPE_STS.bit4 = 1       0xFD6A014C  (W1C sticky)
GPI_GPE_EN .bit4 = 1       0xFD6A016C  (GEN，掩码位，不清 STS)
        │  (STS & GEN) OR 归约；group 14/dword 0 非 direct
        ▼
PCH GPE0_STS bit 0x6F = 1  0x186D bit7   (W1C sticky; coreboot 名 GPIO_TIER_2)
PCH GPE0_EN  bit 0x6F = 1  0x187D bit7   (ACPICA 在 dispatch 时先清、finish 时条件恢复)
        │  STS & EN
        ▼
SCI（IRQ9，level，threaded，IRQF_ONESHOT）
        │  irq/9-acpi：acpi_ev_detect_gpe() 扫描；EN&STS 命中 → gpe6F count++
        ▼
acpi_ev_gpe_dispatch()：PCH EN←0；level GPE 不在此时清 STS
        │  queue_work_on(0, kacpid_wq, ...)
        ▼
kacpid_wq：acpi_ev_asynch_execute_gpe_method() → _L6F() → AL6F()
        │  AL6F 只检查 PSWP/WLWK/WWKP/PSW2；四者 ISME=0
        │  CPRT=0 → P0L6..P3L6 整块跳过
        │  ⇒ 不会对 group 14 / pin 4 调 CAGS
        ▼
acpi_ev_finish_gpe()：
  1) level → 写 1 清 PCH GPE0_STS bit 0x6F（只清 PCH 层）
  2) enable_mask 位为 1 → 写 1 恢复 PCH GPE0_EN bit 0x6F
        │
        ▼
GPIO 侧 (STS & GEN) 仍为 1 ⇒ PCH STS 在硬件传播延迟内重新锁存
        └──────────────── 352 次/秒闭环 ────────────────┘
```

### 2.2 关键寄存器与当前值

| 层 | 寄存器 | 地址 | 当前值 | 语义 |
|---|---|---|---:|---|
| pad | `PADCFG0` (GPP_E_4) | `0xFD6A0AB0` | `0x00080102` | PMODE=0, TXDIS=1, RXDIS=0, RX=1, SCI=1, RXEVCFG=level |
| pad | `PADCFG1` (GPP_E_4) | `0xFD6A0AB4` | `0x00000030` | PULL=0（bits 13:10）；INTSEL=0x30（GPP_E4_IRQ） |
| community | `GPI_GPE_STS` g14 d0 | `0xFD6A014C` | `0x00000014` | bit2、bit4 置位；W1C |
| community | `GPI_GPE_EN` g14 d0 | `0xFD6A016C` | `0x00010010` | bit4、bit16 使能 |
| community | `HOSTSW_OWN` g14 | `0xFD6A00BC` | `0x00002080` | bit4=0 → ACPI/BIOS 模式 |
| community | `PAD_OWN` g14 d0 | `0xFD6A0040` | `0x00000000` | nibble4=0 → host-owned（不是 ACPI 归属） |
| PCH | `GPE0_STS` 0x6F | `0x186D` bit7 | 1（374/374 样本） | W1C sticky |
| PCH | `GPE0_EN` 0x6F | `0x187D` bit7 | 0/1 以 ~91%/9% 占空比翻转 | dispatch 窗口 / 等待窗口 |
| PCH | SCI | IRQ9 | level, threaded | `irq/9-acpi` |

> 地址来源：`GPCL[14]`（`DSDT.dsl:10097-10106`）、`FACP-1.dsl:39-45,147-150`、
> E3 探针 `gpe_e3_probe.py` 的 `GADR` 算术。E3b 的 `e3b-pad/e3b.txt:77-84` 给出同样的值。

### 2.3 一个周期（2.84 ms）的时序

```
t = 0            PCH STS=1, EN=1 → SCI 触发
t = 0 + ε        irq/9-acpi: detect (count++), dispatch
                 PCH EN ← 0
                 ├──────────── EN=0 / STS=1 ────────────┐  ≈2.59 ms (91.2%)
                 │  queue_work_on(0, kacpid_wq)          │
                 │  _L6F → AL6F（对本 pad 空操作）        │
                 │  queue_work(kacpi_notify_wq)           │
t ≈ 2.59 ms      finish_gpe: PCH STS ← 0; PCH EN ← 1     │
t ≈ 2.59 ms + δ  GPIO OR 仍为 1 → PCH STS ← 1（硬件重锁）│
                 ├──────────── EN=1 / STS=1 ────────────┐  ≈0.145 ms (5.1%)
t ≈ 2.84 ms      下一次 SCI / detect                      │
                 └──────────── 352 次/秒 ────────────────┘
```

- `δ` 是从 GPIO community 到 PCH 的硬件传播延迟，远小于 1 µs；它不是限速环节。
- 限速环节是 `dispatch → workqueue → AML → finish` 的软件往返；详见 §2.4。
- `EN=0` 的 91.2% 是 **ACPICA 主动关 EN 的派发窗口**，不是“GPE 未使能”（L1 源码 + L1 计数）。

### 2.4 352/s 从哪里来

| 量 | 值 | 说明 | 等级 |
|---|---:|---|---|
| 周期 | 2.8409 ms | 1/352.06 | L1 |
| EN=0 窗口 | ≈2.59 ms | 91.2% × 2.84 ms | L1（分布）/L2（归因） |
| EN=1/STS=1 窗口 | ≈0.145 ms | 5.1% × 2.84 ms | L1/L2 |
| 04:52 kworker CPU | 254 s / 96031 = 2.64 ms/事件 | 与 2.84 ms 差 7% | L1 观测 / L2 归因 |
| 04:52 `irq/9-acpi` | 6 s / 96031 ≈ 62 µs/事件 | 硬中断/扫描很便宜 | L1 |

**结论**：

- 352/s 是 **软件闭环延迟**，不是 GPIO/器件的物理频率。物理源可以是 DC 高（A），也可以是
  一次性锁存（B）；两者都不需要 352 Hz 的输入。
- 91.2% 的 EN=0 占空比说明：一次事件的大部分时间花在“EN 已关、method 还没跑完”的窗口。
  AML `_L6F` 本身只有 4 次 `ISME` 读 + `CondRefOf`，真正的大头是两次 workqueue 跳转
  （`kacpid_wq` → `kacpi_notify_wq`）和调度延迟。
- 04:52 的 254 s/96031 说明 kworker 在这段时间里几乎是满负荷（254 s / ~273 s 风暴时长 ≈ 93%
  单核）。但 worker 名是 `[kworker/0:2-events]`（共享 worker 的 desc 被覆盖），
  不能 100% 断定全部是 `kacpid`，故 CPU-vs-wait 的精确拆分标 **L2/L3**。
- 352/s 的 ±0.4% 稳定性更像“固定软件开销 + CPU 频率”，而不是随机源。跨 boot 的
  356–360/s 旧数据与 352/s 的 ~2% 差异也支持“固定开销 + 频率/负载”（L3）。

### 2.5 为什么清 PCH GPE0 的 STS 无效

- ACPICA 的 `acpi_hw_clear_gpe()` 只写 **PCH GPE0 块**（I/O `0x186D`），不会写 GPIO community 的
  `0xFD6A014C`。两者是不同地址空间的两级状态位（L1/L2）。
- GPIO 侧的 `(STS & GEN)` 仍为 1，所以 PCH STS 在 `finish_gpe` 清掉后立刻被硬件重新置位。
- 能清 GPIO STS 的只有：AML `CAGS`（本机没有对 g14p4 调用）、Linux pinctrl 的 wake 路径
  （本 pad 是 ACPI 模式，Linux 不能 request）、或固件/SMM。当前都没有发生。
- 因此“清 PCH STS”是徒劳；“清 GPIO STS”只在 pad 已低（模型 B）时有效；pad 持续高（模型 A）
  时清完立即重设。**这是 §4 的核心。**

---

## 3. 路由验证：group 14 → 2-tier master GPE 0x6F

### 3.1 `GPCL[14]` 与地址算术

`DSDT.dsl:10097-10106`：

```asl
Package (0x07)
{
    0x006A0000,   // community offset（community 4, PCR port 0x6A）
    0x19,         // 25 pads
    0x0A70,       // pad config base
    0xBC,         // HOSTSW_OWN offset（GPP_E 是 community 内第 4 组：0xB0 + 3*4）
    0x40,         // PAD_OWN offset
    0x014C,       // GPI_GPE_STS offset
    0x0140        // GPIO number base = 320
}
```

计算（全部可手算复现）：

```
LPCB                         = 0xFD000000
community base               = LPCB + 0x006A0000 = 0xFD6A0000
GPI_GPE_STS (g14, dword 0)   = 0xFD6A0000 + 0x014C + 0*4 = 0xFD6A014C
GPI_GPE_EN  (g14, dword 0)   = 0xFD6A014C + 0x20        = 0xFD6A016C
PADCFG0 (pin 4)              = 0xFD6A0000 + 0x0A70 + 4*0x10 = 0xFD6A0AB0
HOSTSW_OWN (g14)             = 0xFD6A0000 + 0xBC        = 0xFD6A00BC
PAD_OWN (g14, dword 0)       = 0xFD6A0000 + 0x40        = 0xFD6A0040
```

- `GPI0._CRS` 的 `CML4 = LPCB + 0x006A0000`（`DSDT.dsl:22288-22291`）独立确认 community 4。
- `GPP_E` 的 pin 范围 226–250、GPIO base 320（Linux `pinctrl-tigerlake.c:378`）；
  pin 4 → GPIO 324；Linux pin 230 = `SATA_DEVSLP_0`（默认 pin 名，不是板级网络名）。

### 3.2 `GEI/GED` 与 `GGPE()`

E3b 实测：`GEI0..2 = [2,3,5]`，`GED0..2 = [0,0,0]`（`e3b-pad/e3b.txt:41`；
`PNVA` 字段在 `DSDT.dsl:9519-9526`）。

`GGPE()`（`DSDT.dsl:10431-10464`）的有效逻辑：

```asl
Local0 = GGRP(pad)              // group
Local1 = GNMB(pad)              // pin
Local2 = pin >> 5               // dword
if (group,dword) 不在 {(2,0),(3,0),(5,0)}:
    return 0x6F                 // 2-tier master
else:
    // 1-tier: (index - dword)*0x20 + pin
```

- group 14 / dword 0 不在 direct 表 → **返回 0x6F**。
- direct 组（2/3/5）的 1-tier GPE 范围是 `0x00–0x5F`，与 `0x6F` 不重叠。
- 本机 `GEI/GED` 的 `GED` 全为 0，故 1-tier 公式退化为标准 `index*0x20 + pin`；
  A 报告提到的“本机公式与 Intel 参考不同”在本机是死代码，不影响结论。

### 3.3 `ISME()` / `CAGS()` 的精确语义

`ISME()`（`DSDT.dsl:10820-10848`）：

```asl
if (direct) return 0
if (GADR(group,5) & 0xFFFF == 0xFFFF) return 0
STSX = read32(GADR(group,5) + dword*4)
GENX = read32(... + 0x20)
return (STSX & GENX) >> (pin & 0x1F) & 1
```

- 对 g14p4：`(0x14 & 0x10010) >> 4 & 1 = 1`。
- 对 g14p2：`(0x14 & 0x10010) >> 2 & 1 = 0`（GEN bit2=0）。
- 对 g14p16：`(0x14 & 0x10010) >> 16 & 1 = 0`（STS bit16=0）。

`CAGS()`（`DSDT.dsl:10791-10818`）：

```asl
if (direct) return
if (GADR(group,5) & 0xFFFF == 0xFFFF) return
write32(GADR(group,5) + dword*4, 1 << (pin & 0x1F))   // W1C，只清 STS
```

- **只清 STS，从不清 GEN**（L1 源码）。
- 对 g14p4 若被调用，会写 `0x10` 到 `0xFD6A014C`；但本机没有任何调用者传入 g14p4。

### 3.4 `STS=0x14` / `GEN=0x10010` 的位表

`GPI_GPE_STS = 0x00000014`，`GPI_GPE_EN = 0x00010010`：

| bit | pad | ACPI GPIO | STS | GEN | `STS&GEN` | 说明 |
|---:|---|---:|---:|---:|---:|---|
| 2 | GPP_E_2 | 322 | 1 | 0 | 0 | `SPI1_IO_3`；残留锁存，不贡献 |
| 4 | GPP_E_4 | 324 | 1 | 1 | **1** | 唯一贡献；`SATA_DEVSLP_0` 只是 NF1 名 |
| 16 | GPP_E_16 | 336 | 0 | 1 | 0 | `ISH_GP_7`；已使能但未断言 |

- `STS` 的其它位全 0；`GEN` 的其它位全 0（L1，四轮 E3 一致）。
- `GEN bit2=0` 但 `STS bit2=1`，这本身证明 **STS 是独立于 GEN 的锁存位**（或至少 GEN=0
  不会清 STS）；`GEN bit16=1` 但 `STS bit16=0`，证明 **GEN=1 不会强制 STS=1**。
  这两条是 §4 “latch vs level”的关键旁证。

### 3.5 其他 DSDT 组的全扫描

E3 探针扫描了 `GPCL` 的 18 个组（`gpe_e3_probe.py:84-103, 479-560`）。
非零 STS/GEN 的组只有：

| group | community | STS 地址 | STS | GEN | 置位 bit | 说明 |
|---:|---|---|---:|---:|---|---|
| 0 | `0x6E0000` | `0xFD6E0140` | `0x00220408` | 0 | 3,10,17,21 | 全部 `GEN=0`，不贡献 |
| 7 | `0x6D0000` | `0xFD6D0144` | `0x00005000` | 0 | 12,14 | 全部 `GEN=0`，不贡献 |
| 11 | `0x6A0000` | `0xFD6A0140` | `0x00003000` | 0 | 12,13 | 全部 `GEN=0`，不贡献 |
| 14 | `0x6A0000` | `0xFD6A014C` | `0x00000014` | `0x00010010` | 2,4 / 4,16 | **只有 bit4 是 `STS&GEN`** |

- 结论：在 **DSDT 声明的全部 GPE-capable 组**里，g14p4 是唯一的 `STS=1 & GEN=1` 非 direct pad（L1/L2）。
- 注意限定词：“DSDT 声明的组”与“当前时刻”。若固件/SMM 在别处使能了未声明的组，或后续有新 pad 断言，
  这个“唯一”会被打破（L3；见 §5.5）。
- 行 13/15（`0x6A`）、行 16/17（`0x6B`）的 `GPE STS offset = 0xFFFF`，AML 的 `ISME/CAGS`
  对它们直接返回 0；它们不可能通过 2-tier OR 贡献（L2，依据 AML 约定）。

### 3.6 PCH GPE0 0x6F 的独立证据

`FACP-1.dsl:39-45,147-150`：`GPE0_BLK = 0x1860`，长度 `0x20`，SystemIO。
因此：

```
0x6F / 8 = 0x0D; 0x6F % 8 = 7
STS = 0x1860 + 0x0D = 0x186D, bit7
EN  = 0x1860 + 0x10 + 0x0D = 0x187D, bit7
```

coreboot TGL `src/soc/intel/tigerlake/acpi/pmc.asl`（Gerrit 45301, patch set 1）把
`GPE0_STS_127_96`（offset `0x6C`）的 **bit15** 命名为：

```c
#define B_ACPI_IO_GPE0_STS_127_96_GPIO_TIER_2  BIT15
```

而 `0x6F = 111`，`111 - 96 = 15`。这与 `0x186C bit15 = 0x186D bit7` 完全一致。
EDK2 TGL `GpioRegs.h` 也定义：

```c
#define PCH_GPIO_2_TIER_MASTER_GPE_NUMBER  0x6F
```

两条独立源码（coreboot 的 PCH 位图 + EDK2 的 GPIO 2-tier 约定）+ DSDT 的 `GGPE` 回落
→ **group 14 → 0x6F 的映射是 L2 高置信**，不是仅凭“唯一 STS&GEN”猜出来的。

### 3.7 路由验证的缺口：`MISCCFG` 未读

`GPCL` 的 `GEI/GED` 是 **固件声明的约定**，硬件真正的 direct/2-tier 路由由
`GPIO_MISCCFG`（community offset `0x010`，本机 `0xFD6A0010`）的 bits 11:8 / 15:12 / 19:16
决定（coreboot `gpio.c:50-55, 887-889`）。

- E3/E3b 都**没有读** `MISCCFG`。因此“硬件确实把 group 14 当 2-tier”目前是 L2（依据固件约定 +
  观测自洽），不是 L1。
- 建议在只读实验里补读 `0xFD6A0010`，期望三个 4-bit 字段为 `2 / 3 / 5`（与 `GEI` 一致）。
  若读到别的值，说明固件的 `GEI/GED` 与硬件路由不一致，整个 `GGPE` 分析要重做（L3 风险）。
- 即使 `MISCCFG` 与 `GEI` 不一致，当前其它组的 `STS&GEN` 全为 0，所以“g14p4 是当前唯一贡献者”
  仍然成立；但“0x6F 的来源一定是 g14p4”会降级。

---

## 4. Level vs Latch：核心辨析

### 4.1 两种模型的精确定义

| | 模型 A：持续 level 高 | 模型 B：一次性锁存 |
|---|---|---|
| pad 当前电平 | 高（外部驱动/上拉/strap） | 低（事件已过去） |
| `GPI_GPE_STS.bit4` | 1；清后 µs 内重设 | 1；清后保持 0，直到下一次边沿 |
| `GPI_GPE_EN.bit4` | 1 | 1 |
| `GPE0_STS 0x6F` | 1；ACPICA 清后立刻重锁 | 1；ACPICA 清后仍由 GPIO latch 重锁 |
| `gpe6F` 速率 | 352/s | 352/s（完全一样） |
| 374 样本分布 | 91.2/5.1/3.7/0 | 91.2/5.1/3.7/0（完全一样） |
| 唯一可观测差异 | `PADCFG0.RX=1` 持续；W1C 后立即回 1 | `PADCFG0.RX=0`；W1C 后保持 0 |

**关键**：A 和 B 在 ACPI/PCH 层的所有观测完全一致。要区分，必须看 **pad 层**（RX）或做
**GPIO STS 的 W1C**。这就是为什么“374 样本全是 STS=1”不能证明 A。

### 4.2 单次 `RX=1` 能证明什么、不能证明什么

E3b `PADCFG0 = 0x00080102`（`e3b-pad/e3b.txt:78`）解码（位域经 coreboot `gpio_defs.h:10-58` 核对）：

| 字段 | 值 | 含义 |
|---|---:|---|
| `PMODE[12:10]` | 0 | GPIO 模式（不是 `SATA_DEVSLP0` native） |
| `TXDIS[8]` | 1 | 输出关闭 |
| `RXDIS[9]` | 0 | 输入开启 |
| `RXSTATE[1]` | 1 | 当前采样为高 |
| `TXSTATE[0]` | 0 | 输出值 0（但已关闭） |
| `ROUTE_SCI[19]` | 1 | 路由到 SCI/GPE |
| `ROUTE_IOAPIC[20]` | 0 | 不走 APIC |
| `RXINV[23]` | 0 | 不反相 |
| `RXEVCFG[26:25]` | 0 | **level** |
| `RXRAW1[28]` | 0 | 未强制 RX=1 |
| `PADCFG1.PULL[13:10]` | 0 | **无内部上拉/下拉** |
| `PADCFG1.INTSEL[7:0]` | 0x30 | 与 coreboot `GPP_E4_IRQ=0x30` 一致（旁证地址/字段正确） |

**能证明（L1，单次）**：

- 该 pad 当前是 GPIO 输入、输出关闭、无内部 pull、SCI 路由、level 触发、RX 采样为高。
- 它不是 `SATA_DEVSLP0` native function（PMODE=0），也不是 `RXRAW1` 强制高（bit28=0）。
- 无内部 pull + RX=1 ⇒ 高电平来自 **外部**（板级上拉/驱动/strap），不是 SoC 内部上拉。

**不能证明**：

- 不能证明“从过去到未来一直高”。单次采样可能正好落在一次偶发高、或 idle-high 的 active-low
  IRQ 的空闲期。
- 不能证明 `GPI_GPE_STS.bit4` 是“实时 level”而不是“边沿锁存”。STS 是 W1C sticky；
  `RXEVCFG=level` 只说明“触发条件是 level”，不说明“STS 镜像 level”。
- 不能证明 pad 的高与 0x6F 的断言是同一事件；虽然时间上高度一致，但单点无法排除巧合。
- 不能区分“静态高（strap/上拉）”与“idle-high 的 active-low IRQ”（见 §4.6 A1/A2）。

### 4.3 `STS` 为何在 `GEN=1` 时保持

- `GPI_GPE_EN`（GEN）是 **OR 归约的掩码位**，不是“清 STS”位。写 1 只让该 pad 的 STS 参与
  2-tier OR；写 0 只把它从 OR 中屏蔽。GEN 的任何值都不会清 STS。
- `GPI_GPE_STS` 是 **W1C sticky**：硬件在 pad 条件满足时置 1；只有写 1 才清。
  证据：
  - `CAGS` 的存在与 W1C 写法（`DSDT.dsl:10815`）；
  - `STS bit2=1 & GEN bit2=0` 的残留（同组、同 dword，GEN 已关但 STS 仍在）；
  - group 0/7/11 的多个 `STS=1 & GEN=0` 位（§3.5）。
- 本机没有任何软件清它：
  - AML：`CAGS` 只被 `AL6F` 的 4 个 pad 和 `P0L6..P3L6` 的 4 个 pad 调用；没有 g14p4。
  - Linux pinctrl：v6.18 的 `pinctrl-intel.c` 里 **没有** `GPI_GPE_STS` / `GPE` 的引用
    （对源文件搜索 `GPE` 为 0 次）；`intel_gpio_irq_wake()` 只做 `enable_irq_wake()`，
    不写 GPIO GPE 寄存器。旧内核曾有 `intel_gpio_irq_wake` 写 `GPI_GPE_STS/EN` 的路径，
    但本 pad 是 `HOSTSW_OWN=0`（ACPI 模式），Linux 不能 request，所以当前内核不会清它。
  - ACPICA：只清 PCH GPE0 块，不碰 GPIO community。
- 因此：一旦 STS 置 1，它会一直保持，直到 W1C 或硬件复位。若 pad 仍高，清后立刻重设；
  若 pad 已低，清后保持 0（模型 B）。

### 4.4 ACPICA 清 PCH GPE0 后如何重新触发

1. `acpi_ev_finish_gpe()` 对 level GPE 调 `acpi_hw_clear_gpe()`，写 1 清 `0x186D` bit7。
2. 紧接着 `acpi_hw_low_set_gpe(CONDITIONAL_ENABLE)`：若 `enable_mask` 位为 1，写 1 恢复
   `0x187D` bit7。
3. 此时 GPIO 侧的 `(STS & GEN)` 仍是 1；2-tier OR 输出仍为高；PCH 硬件在传播延迟内把
   `0x186D` bit7 重新置 1。
4. SCI 线再次有效；`irq/9-acpi` 线程在 `IRQF_ONESHOT` 解除屏蔽后被调度，进入下一次 detect。

**注意**：第 3 步的“重新置 1”不是新的 GPIO 事件，而是 **电平/锁存的持续**。
所以“清 PCH STS”永远不会让 OR 变低；只有清 GPIO STS（模型 B）或清 GEN（两种模型）才能让 OR 变低。

### 4.5 374 个 1 Hz 样本的分布

独立重算（四个 `samples.csv`）：

| 打印 | EN | STS | runtime | 样本 | 占比 | 物理含义 |
|---|---|---:|---:|---:|---:|---|
| `STS enabled` | 0 | 1 | enabled | 341 | **91.2%** | dispatch 窗口：EN 已关，level 仍断言，等 method 完成 |
| `EN STS enabled` | 1 | 1 | enabled | 19 | **5.1%** | finish 已恢复 EN，等下一次 SCI/detect |
| `STS disabled` | 0 | 1 | **disabled** | 14 | **3.7%** | runtime 引用归零（B 相 0–4 s、C 相 0–8 s），计数冻结 |
| `EN enabled` | 1 | 0 | enabled | **0** | **0%** | 已使能但源未断言（正常 idle） |

- **374/374 样本的 STS 都是 1**；`EN=1/STS=0` 一次都没有。
- 3.7% 的 14 个样本全部落在 B/C 相位开头；B 的 t=1..4（5 个含 t=0）、C 的 t=1..8（9 个含 t=0）。
  这 5 s / 9 s 内 `gpe6F` 计数完全冻结（B：`432151→432151`；C：`536155→536155`），
  只有 `sci`/`gpe6E` 继续 +21/s。
- 恢复那一秒只计到 242 / 155 次（不是 352），正好对应“秒内某时刻才恢复 EN”；下一整秒回到 352/s。
- `gpe6E` 在每个相位的 120/121 个样本里 EN=1（`EN enabled` 或 `EN STS enabled`），速率 20.8–21.5/s；
  与 0x6F 的 ~5% EN 占空比形成强对照。这排除了“共享 SCI 伪影”和“固件单独使能 EN”的解释（L4）。

### 4.6 这些分布能说明什么、不能说明什么

**能说明（L1/L2）**：

- 在整段观测期内，**2-tier OR / PCH STS 从未被观测到低**（374/374 STS=1）。
- EN=0 时计数仍涨的说法不成立；实际是计数冻结、STS=1（C 的 §3.5 更正正确）。
- 源不是“会自行撤销的窄脉冲”：若每周期只有很短的断言，`EN=1/STS=0` 会大量出现；实际为 0。
- 也没有“每周期有人清 GPIO STS”：若有人清且 pad 已低，STS 会周期性变 0；实际从未观测到。
- EN 是唯一的“计数门”：引用计数归零 → EN=0 → 计数冻结；恢复 → 352/s 立刻回来。

**不能说明（关键）**：

- **不能说明 pad 持续高**。STS 是 sticky；一个一次性的边沿/脉冲锁存后，OR 会一直高，
  同样给出 374/374 STS=1、0% `EN=1/STS=0`、以及暂停期 STS=1。模型 B 与 A 在这些统计上完全同构。
- 不能说明“清 GPIO STS 无效”。在模型 B 下，清 GPIO STS 会让 OR 变低、风暴停止；
  在模型 A 下才会立刻重设。这个差别必须靠 W1C 实验（§6.7）。
- 不能说明“源在暂停期没有撤销”。暂停期 STS=1 只证明 OR/锁存仍高；若 pad 早已低、STS 锁存，
  同样 STS=1。C 报告 §4.3 的“源一直没有撤销”是过度推断。

### 4.7 现有证据对 A/B 的权重

| 证据 | 对 A 的支持 | 对 B 的支持 | 评价 |
|---|---|---|---|
| E3b 单次 `RX=1` | 强（但单点） | 弱（需要巧合高/float） | 偏向 A，不排除 B |
| `PULL=0` + `TXDIS=1` | 强：高来自外部 | 中性 | 说明不是内部上拉/输出 |
| `RXEVCFG=level` | 强：当前高会持续断言 | 中性（level 也可锁存） | 支持“level 触发”，不证明“当前仍高” |
| 374/374 STS=1；0% `EN=1/STS=0` | 一致 | 一致 | **不区分** |
| 暂停期 STS=1、计数冻结 | 一致 | 一致 | **不区分** |
| `STS bit2=1 & GEN=0` 残留 | 中性 | 强：证明 latch 可长期保持 | 支持“STS 是 sticky” |
| 04:52 `STS disabled`（STS=1, EN=0） | 一致 | 一致 | **不区分**；只证明 OR 仍高 |

**当前判断**：A 是更简约的解释（RX=1 + level + 无 pull），但 B **没有被排除**。
在没有高频 RX 或 W1C 之前，不能把“持续 level 高”写成 L1/L2 结论；最多是 **L3 偏 A**。

### 4.8 一个容易忽略的第三种情况：A2（idle-high 的 active-low IRQ）

如果 GPP_E_4 是某个器件的 active-low IRQ/Wake 线：

- 空闲时线被外部上拉/器件驱动为高 → `RX=1`；
- 固件把 GPE 配成 `RXINV=0` + level-high → 空闲高被当成“断言”；
- 器件真正中断时线拉低 → GPE 反而“撤销”。

这会表现为：单次 `RX=1`、持续风暴；设备活动时 `RX` 短暂变 0，若 STS 是实时 level，风暴会暂停；
若 STS 是 latch，风暴不停。它与 A1（静态 strap 高）在寄存器层的区别只有“设备活动时 RX 是否变 0”。
§6.5 的设备交互矩阵就是为区分 A1/A2 设计的。

---

## 5. 其他可能源审计

### 5.1 `STS bit2` 与 `GEN bit16`

| 位 | pad | STS | GEN | 贡献？ | 说明 |
|---:|---|---:|---:|---|---|
| 2 | GPP_E_2 | 1 | 0 | **否** | `SPI1_IO_3`；残留锁存；GEN=0 把它从 OR 屏蔽 |
| 4 | GPP_E_4 | 1 | 1 | **是** | 当前唯一贡献 |
| 16 | GPP_E_16 | 0 | 1 | **否** | `ISH_GP_7`；已使能但未断言 |

- bit2 的 STS=1 是“GEN=0 时 STS 仍可保持”的直接证据（L1）。它不影响 0x6F，因为 `ISME` 和
  2-tier OR 都是 `STS & GEN`。
- bit16 的 GEN=1/STS=0 是“GEN=1 不强制 STS=1”的直接证据（L1）。若该 pad 以后断言，它会成为
  第二个源；当前没有。
- 若未来有人把 GEN bit2 置 1，bit2 会立刻成为第二个源（因为 STS 已是 1）。这是修复/实验时
  必须注意的“沉睡源”（L2）。

### 5.2 GPE0 0x6F 的其他来源

coreboot TGL `pmc.asl` 的 `GPE0_STS_127_96` 位图（`0x6C`，即 `0x186C`）：

| bit | GPE | 名称 | 与 0x6F 的关系 |
|---:|---:|---|---|
| 15 | 0x6F | **GPIO_TIER_2** | 就是 2-tier GPIO OR；本风暴的入口 |
| 14 | 0x6E | （coreboot 未列；dmesg 为 EC GPE） | EC，独立位 |
| 13 | 0x6D | PME_B0 | 独立 |
| 12 | 0x6C | ME_SCI | 独立 |
| 11 | 0x6B | PME | 独立 |
| 10 | 0x6A | BATLOW | 独立 |
| 9 | 0x69 | PCI_EXP | 独立（PCIe 热插拔/PME） |
| 8 | 0x68 | RI | 独立 |
| 7 | 0x67 | SMB_WAK | 独立 |
| 6 | 0x66 | TC0SCI | 独立 |
| 2 | 0x62 | SWGPE | 独立 |
| 1 | 0x61 | HOT_PLUG | 独立（PCIe 热插拔） |
| 16 | 0x70 | LAN_WAKE | 独立 |
| 17 | 0x71 | USB_CON_DSX | 独立 |
| 18 | 0x72 | WADT | 独立 |
| 19 | 0x73 | CPU_WAKE_EN | 独立 |

- **0x6F 这个位本身专属 `GPIO_TIER_2`**，不是 EC/PCIe/LAN/热插拔的共享位（L2，coreboot 位图）。
- EC 的 dmesg 是 `GPE=0x6e`（04:52 `dmesg.txt:493`），与 0x6F 是相邻但不同的位。
- PCIe 热插拔走 `HOT_PLUG`(0x61)、`PCI_EXP`(0x69)、`PME`(0x6B) 等，不会直接置 0x6F。
- 但 **PCIe 器件的 WAKE# 可以路由到某个 2-tier GPIO pad**（例如 PSWP/PSW2），那样它会以
  GPIO 2-tier 的身份出现在 0x6F。当前这些 pad 全部 `ISME=0`（E3 八 pad 表），所以不是。
- SMM/固件是否可以“直接置 0x6F”？`GPE0_STS` 是 W1C：写 1 是清，不是置。软件不能用写 1 置位。
  SMM 只能通过改 pad（`RXRAW1`/`PMODE`/`GEN`）间接影响；当前 `RXRAW1=0`、`PMODE=0`、
  `GEN bit4=1` 已是“正常”配置。没有证据支持 SMM 直接置位（L3，低概率残余）。

### 5.3 EC / PCIe / 热插拔

| 候选 | 证据 | 判定 |
|---|---|---|
| EC | `dmesg: EC GPE=0x6e`；`gpe6E` 20.8–21.5/s；EN≈100% | 独立，**不解释 0x6F**（L4） |
| PCIe 热插拔 | `pciehp` 用 `HOT_PLUG`/`PCI_EXP`/`PME` 位；不是 0x6F | 独立，**不解释 0x6F**（L2/L4） |
| PCIe WAKE# 经 GPIO | 4 个 wake pad（PSWP/WLWK/WWKP/PSW2）全部 `ISME=0` | 当前**不贡献**（L1/L2） |
| SD 卡 / RTS522A | E2 拔卡后稳态 352.4/s 不变；PSW2 `STS=0/GEN=0` | **排除**（L1/L4） |
| EC 共享 SCI 伪影 | 04:52：`gpe6E` 21.5/s 而 `gpe6F` 冻结；速率差 17× | **排除**（L1/L4） |

### 5.4 `_L6F` 分支

`_L6F`（`DSDT.dsl:28729-28770`）：

```
AL6F()
if (CPRT == 1) {
    if (SGGP==1) P0L6()
    if (P1GP==1) P1L6()
    if (P2GP==1) P2L6()
    if (P3GP==1) P3L6()
}
```

`AL6F`（`SSDT-5.dsl:2905-2946`）对四个 pad：

```
if (ISME(PSWP)) { SHPO(PSWP,1); Notify(PEG0/RP05); CAGS(PSWP) }
if (ISME(WLWK)) { SHPO(WLWK,1); Notify(RP03);     CAGS(WLWK) }
if (ISME(WWKP)) { SHPO(WWKP,1); Notify(RP04);     CAGS(WWKP) }
if (ISME(PSW2)) { SHPO(PSW2,1); Notify(RP08);     CAGS(PSW2) }
```

E3 实测：

- 四个 pad 全部 `ISME=0`（PSWP/WLWK/WWKP/PSW2 的 STS&GEN 对应 bit 全 0）。
- `CPRT=0`；`SGGP/P1GP/P2GP/P3GP=0`；`P0WK..P3WK=0`；即使 `CPRT=1` 也不会调用 `P*L6`。
- 即使四个 pad 中某个 `ISME=1`，`CAGS` 写的是：
  - PSWP/PSW2 → group 0x0C 的 `0xFD6A0144`；
  - WLWK/WWKP → group 0x0B 的 `0xFD6A0140`；
  - **都不是 group 14 的 `0xFD6A014C`**。
- 结论：`_L6F/AL6F` 对 g14p4 **结构性无能**，不是“漏了一个 if”，而是“根本不认识这个 pad，且写的 dword 也不同”（L1）。

### 5.5 未扫描的组 / community / SMM

- `GPCL` 的 18 行覆盖了 TGL-LP 的社区 0x6E/0x69/0x6C/0x6D/0x6A/0x6B；`GPE STS offset=0xFFFF`
  的行（13/15/16/17）没有 GPE 寄存器，AML 也直接返回 0。
- E3 的扫描对每个有效组读 `ceil(pad_count/32)` 个 dword；当前所有有效组的 pad_count ≤ 32
  （最大 0x1B=27），所以每个组只读 dword0，已覆盖该组的全部 32 个 STS/GEN 位（包括
  outside-pad-count 的位；脚本注释也说明它按 AML 不检查 pad_count）。
- 因此“DSDT 声明的 18 组内没有第二个 `STS&GEN`”是可靠的（L1/L2）。
- 未覆盖的风险：
  1. **未声明的社区/组**：若固件在 `GPCL` 之外配置了 2-tier pad，E3 看不到（L3）。
  2. **SMM/ME 在运行时改 pad**：例如把某个 pad 的 `RXRAW1` 置 1，或改 `PMODE`。当前
     g14p4 的 `RXRAW1=0`、`PMODE=0`，但没有 SMM 的运行时 trace（L3）。
  3. **`MISCCFG` 与 `GEI/GED` 不一致**：见 §3.7（L3）。
  4. **新的热插拔器件**在观测后断言：当前没有，但不能保证未来（L3）。
- 这些风险不改变“当前风暴的主源是 g14p4”的 L2 结论，但改变了“唯一源”的绝对性。

### 5.6 04:52 boot 的状态更正（重要）

04:52 诊断包的 `gpe-0.txt:235-236` 原文：

```
== /sys/firmware/acpi/interrupts/gpe6F
   96031     STS disabled     unmasked
```

按 C 报告 §2.1 自己的 token 映射：

- `STS` 存在 ⇒ **硬件 STS=1**；
- `EN` 缺失 ⇒ 硬件 EN=0；
- `disabled` ⇒ 软件 `runtime_count=0`，不是“硬件未使能”；
- 计数 96031，`gpe-10.txt` 仍是 96031 ⇒ **冻结**；
- 同一 10 s 内 `gpe6E` +215（21.5/s），`gpe_all`/`sci` 也 +215 ⇒ SCI 和 EC 仍活着。

**正确解释**：这不是“源消失 / STS=0”，而是 **GPE 被 runtime 关掉、STS 仍为 1、计数冻结**。
它与 B/C 相位的 `STS disabled` 暂停态是同一状态，只是持续更久（永久，直到重新 enable）。
这反过来证明：

- 关闭 GPE **不会清 GPIO/PCH 的 STS**；
- OR 在关闭期间仍然是高（否则 STS 应为 0）；
- 风暴停止的原因是 EN=0，不是源消失。

C 报告 §1 表格的“源消失 | STS=0”这一行是 **事实错误**（与 `gpe-0.txt` 和 C 自己的 token 映射
都矛盾）。C §7 的 L1 字符串“96031 STS disabled”本身没错，错的是把它解释成“STS=0/源消失”。
这个更正很重要：它把 04:52 boot 从“源消失的证据”变成了“OR 持续高的第三个独立观测”。

### 5.7 374 分布的统一解释

把 91.2/5.1/3.7/0 放回一个 2.84 ms 周期：

- **91.2% `STS enabled`**：`dispatch` 已把 EN 清 0，AML/workqueue 还没跑完；STS 因 level/锁存仍 1。
- **5.1% `EN STS enabled`**：`finish_gpe` 已恢复 EN，下一次 SCI 还没被 detect；STS 仍 1。
- **3.7% `STS disabled`**：`_PRW`/runtime PM 把引用计数降到 0，EN=0；STS 仍 1；计数冻结。
  这不是稳态周期的一部分，而是 B/C 相位开头的 5 s/9 s 暂停。
- **0% `EN enabled`**：若源是低占空比脉冲，或有人每周期清 GPIO STS 且 pad 已低，这一态会大量出现；
  实际一次都没有。它证明 **OR 在 EN=1 时从未被观测到低**，但不证明 pad 持续高。

---

## 6. 只读判别实验设计

> 本轮**不执行**这些实验；以下是给下一轮（有机器访问时）的设计。
> §6.1–§6.5 是纯只读；§6.6–§6.7 需要单独授权（S3 / W1C / GEN0）。

### 6.1 目标与假设矩阵

| 假设 | 核心预测 | 反证 |
|---|---|---|
| A1：静态 level 高（strap/上拉/常高） | `RX=1` 持续；设备交互不变；W1C 后 µs 内回 1 | `RX` 出现 0；W1C 后保持 0 |
| A2：idle-high 的 active-low IRQ | `RX=1` 大部分时间；设备活动时短暂 0；若 STS 为 level，风暴短暂暂停 | 设备活动完全不影响 RX |
| B：一次性锁存，pad 已低 | `RX=0` 大部分时间；STS=1；W1C 后保持 0、风暴停 | `RX=1` 持续；W1C 后回 1 |
| C：第二个 0x6F 源 | GEN0(bit4) 后风暴继续 | GEN0 后风暴停 |

### 6.2 采样点

| 地址 | 宽度 | 字段 | 读取方式 | 期望（A） | 期望（B） |
|---|---:|---|---|---|---|
| `0xFD6A0AB0` | 4 B | `PADCFG0.RXSTATE` bit1；也记录 PMODE/RXEVCFG/RXINV/RXRAW1 | `/dev/mem` mmap `PROT_READ` | 1（≈100%） | 0（多数） |
| `0xFD6A014C` | 4 B | `GPI_GPE_STS` bit4 | 同上 | 1（≈100%） | 1（100%，latch） |
| `0xFD6A016C` | 4 B | `GPI_GPE_EN` bit4 | 同上 | 1（100%） | 1（100%） |
| `0x186D` | 1 B | PCH `GPE0_STS` bit7 | `/dev/port` pread 或 `iopl(3)+inb` | 1（≈100%） | 1（≈100%） |
| `0x187D` | 1 B | PCH `GPE0_EN` bit7 | 同上 | 0≈91%，1≈9% | 0≈91%，1≈9% |
| `/sys/firmware/acpi/interrupts/gpe6F` | 文本 | 计数 + flags | 1 Hz | +352/s | +352/s |
| `/proc/interrupts` 的 IRQ9 | 文本 | `irq/9-acpi` 计数 | 起止各一次 | +372/s | +372/s |

补充只读点（用于路由/拥有者）：

| 地址 | 字段 | 用途 |
|---|---|---|
| `0xFD6A0010` | `MISCCFG` bits 11:8/15:12/19:16 | 验证 direct 路由 = 2/3/5 |
| `0xFD6A00BC` | `HOSTSW_OWN` bit4 | 0=ACPI 模式 |
| `0xFD6A0040` | `PAD_OWN` nibble4 | 0=host-owned（≠ACPI 归属） |
| `0xFD6A0098` / `0xFD6A009C` | `PADCFGLOCK` / `PADCFGLOCKTX` bit4 | 评估未来 GEN0 是否会被锁 |
| `0xFD6A010C` / `0xFD6A012C` | `GPI_IS` / `GPI_IE` bit4 | 确认 APIC 路径未用（预期 0） |

### 6.3 高频采样程序（建议）

目标：10 kHz × 10 s，记录 5 个寄存器 + 时间戳；采样线程 pin 到 CPU2（避开 CPU0 的 `kacpid`）。
只读，不写任何寄存器。

```c
// 伪代码；实际实现用 C，避免 Python 的 syscall 抖动
int memfd = open("/dev/mem", O_RDONLY);
uint8_t *page = mmap(NULL, 0x1000, PROT_READ, MAP_SHARED, memfd, 0xFD6A0000);
volatile uint32_t *padcfg0 = (uint32_t *)(page + 0x0AB0);
volatile uint32_t *gpe_sts = (uint32_t *)(page + 0x014C);
volatile uint32_t *gpe_en  = (uint32_t *)(page + 0x016C);
iopl(3);                       // 仅 I/O 读，不写
for (i = 0; i < N; i++) {
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    uint32_t rx  = (*padcfg0 >> 1) & 1;
    uint32_t sts = (*gpe_sts >> 4) & 1;
    uint32_t gen = (*gpe_en  >> 4) & 1;
    uint8_t psts = inb(0x186D) & 0x80;
    uint8_t pen  = inb(0x187D) & 0x80;
    record(t, rx, sts, gen, psts, pen);
    // 10 kHz: 用 nanosleep 或忙等；忙等会占 CPU2，可接受
}
```

安全与扰动：

- 只读 `mmap(PROT_READ)` + `inb`；**绝不** `outb`/`memcpy` 到映射页。
- 10 kHz × 5 读 ≈ 50 k 读/s；MMIO 读 ~100 ns，I/O 读 ~1 µs，总开销可控。
- 采样线程 pin 到 CPU2；避免和 `kacpid`（CPU0）抢核。
- 先跑 10 s 空采样（不读硬件）测抖动；再跑 10 s 硬件采样；比较 `gpe6F` 速率是否被扰动。
- 如果 10 kHz 不够（怀疑窄脉冲），用 50–100 kHz 只读 `PADCFG0` + `GPI_GPE_STS` 两个 dword，
  持续 2 s；I/O 端口不必每样本读。
- 记录顺序固定为 RX → GPIO STS → GEN → PCH STS → PCH EN；分析时保留顺序，避免把“读之间变化”
  误判为同一时刻。

### 6.4 对照 pad 调查（纯只读，最重要的新增实验）

目的：在不写任何寄存器的情况下，证明 `GPI_GPE_STS` 是否可能是 **stale latch**。
方法：对 §3.5 里所有 `STS=1 & GEN=0` 的 pad，读它们的 `PADCFG0/PADCFG1`：

| pad | 组/引脚 | `PADCFG0` 地址 | `PADCFG1` 地址 | 关键字段 |
|---|---|---|---:|---|
| GPP_E_2 | g14 p2 | `0xFD6A0A90` | `0xFD6A0A94` | RX, PMODE, RXEVCFG, PULL |
| GPP_E_16 | g14 p16 | `0xFD6A0B70` | `0xFD6A0B74` | RX（GEN=1/STS=0 对照） |
| GPD? p3 | g0 p3 | `0xFD6E0730` | `0xFD6E0734` | RX, PMODE, RXEVCFG, PULL |
| GPD? p10 | g0 p10 | `0xFD6E07A0` | `0xFD6E07A4` | 同上 |
| GPD? p17 | g0 p17 | `0xFD6E0810` | `0xFD6E0814` | 同上 |
| GPD? p21 | g0 p21 | `0xFD6E0850` | `0xFD6E0854` | 同上 |
| g7 p12 | g7 p12 | `0xFD6D0840` | `0xFD6D0844` | 同上 |
| g7 p14 | g7 p14 | `0xFD6D0860` | `0xFD6D0864` | 同上 |
| g11 p12 | g11 p12 | `0xFD6A07C0` | `0xFD6A07C4` | 同上 |
| g11 p13 | g11 p13 | `0xFD6A07D0` | `0xFD6A07D4` | 同上 |

判读：

- 若某个 `STS=1 & GEN=0` 的 pad 满足 `PMODE=0`、`PULL=0`、`RX=0`、`RXEVCFG=level`
  → **直接证明** GPIO STS 可以是 stale latch（模型 B 在硬件上成立）。这是最强的只读证据。
- 若所有对照 pad 的 `RX=1`（可能因内部 pull 或外部高），对照不成立；只能靠 W1C。
- 若某个对照 pad `PMODE≠0`（native），它的 RX 语义不同，单独标注，不作为干净对照。
- 若 GPP_E_16（`GEN=1, STS=0`）的 `RX=1` 且 `RXEVCFG=level`，那是反常：
  说明 STS 不是实时 level，或该 pad 的 GPE 路径被别的条件屏蔽（HOSTSW_OWN/edge）。
  这本身也是重要线索。

### 6.5 设备交互矩阵（只读观测）

在风暴正在跑的 boot 上，按以下顺序做，每步前后各 5 s 记录 `gpe6F/gpe6E/sci` 与
`RX/STS/GEN`：

| 交互 | 预期（A1 静态高） | 预期（A2 active-low IRQ） | 预期（B latch） | 风险 |
|---|---|---|---|---|
| AC 插/拔 | gpe6F 不变；gpe6E 可能尖峰 | 可能短暂 RX=0 | gpe6F 不变 | 低 |
| USB 插/拔 | gpe6F 不变 | 若器件相关，RX 可能变 | gpe6F 不变 | 低 |
| SD 插/拔 | gpe6F 不变（E2 已证） | PSW2 相关，但 PSW2 ISME=0 | gpe6F 不变 | 低 |
| 触摸板/键盘活动 | 不变 | 若 g14p4 是触摸板 IRQ，RX 短暂 0 | 不变 | 低 |
| 蓝牙/WWAN 活动 | 不变 | 若相关，RX 可能变 | 不变 | 低 |
| 合盖/开盖 | 可能触发 S3；避免 | — | — | **高**（可能 suspend） |
| 电源键短按 | 可能 S3/关机；避免 | — | — | **高** |

判读：

- 若某个交互让 `RX` 短暂变 0，而 `STS` 仍 1 → A2 + latch（或 level + 迟滞）。
- 若 `RX` 变 0 且 `STS`/PCH STS 也跟着变 0 → A2 + 实时 level；风暴应在该瞬间暂停。
- 若所有交互都不影响 `RX` → A1 或 B；仍需高频 RX/W1C 区分。

### 6.6 S3 实验（需单独授权）

**前置条件**：

- 只在能恢复的 rescue Linux 上做；确认 `/sys/power/state` 含 `mem`，`/sys/power/mem_sleep`
  的当前值（04:52 是 `[s2idle] deep`）。
- 本地落盘日志（不要只依赖 SSH；S3 可能断连）。
- 记录风暴基线 ≥30 s；确认 `gpe6F` 是 `enabled` 且速率 352/s。
- 有断电重启的兜底；电池/AC 状态稳定。

**步骤**：

1. 后台采样器 10 Hz 记录：`gpe6F` 计数+flags、`gpe6E`、`sci`、`PADCFG0.RX`、GPIO STS/GEN、
   PCH STS/EN；日志写 `/root/gpe-s3.log`。
2. 基线 30 s。
3. `echo mem > /sys/power/state`（或 `echo freeze`；**这是系统状态写，需授权**）。
4. 10–20 s 后唤醒（键盘/电源键/合盖，取决于 wake 配置）。
5. 恢复后记录 60 s；取回日志。

**预期**：

| 结果 | 解释 |
|---|---|
| 恢复后 `RX=1`、STS=1、GEN=1、352/s 立刻回来 | A（level 仍高）；或固件重新锁存 |
| 恢复后 `RX=0`、STS=0、风暴消失 | B（latch 被 S3 清掉，pad 已低） |
| 恢复后 `RX=0`、STS=1、风暴回来 | B + 固件在 resume 重新锁存（或 STS 未清） |
| 恢复后 `gpe6F` 是 `disabled`、计数冻结 | `_PRW`/runtime PM 把 GPE 关了；**不能**据此说源消失 |

**风险/混杂**：

- S3 会重新初始化 GPIO/ACPI，可能清 STS、改 GEN、改 `_PRW` 引用；结果不是单一变量。
- `s2idle` 与 `deep` 的 GPIO 电源域不同；必须记录用的是哪个。
- 若 macOS 的 global mask 在 EFI 里，rescue Linux 的 S3 不经过它；不要混用结论。
- 恢复失败/丢 SSH/EC 状态变化；需要人工在场。

### 6.7 W1C / GEN0（需单独授权，本轮不执行）

#### W1C GPIO STS（最直接的 A/B 判别）

```
基线：gpe6F 352/s，EN 翻转，GPIO STS bit4=1
写：  write32(0xFD6A014C, 0x00000010)   // 只清 bit4；W1C
观测：10 kHz × 10 ms，然后 1 Hz × 10 s
```

| 结果 | 结论 |
|---|---|
| STS bit4 在 µs 内回 1；gpe6F 仍 352/s | **A**（pad 仍高/level 重设） |
| STS bit4 保持 0；PCH STS 在下一周期后保持 0；gpe6F 冻结 | **B**（latch 被清，pad 已低） |
| STS 回 1 但 gpe6F 不恢复 | 另一个源/GPE 状态问题（矛盾，需复查） |

风险：

- 只写 W1C 状态位，不改 PADCFG/GEN；不会永久改配置。
- 若 pad 是真实 wake 源，会消费一次事件；若 pad 仍高，立即重设；若是一次性事件，事件被清掉。
- 写 0x10 对其他位写 0，W1C 的 0 不改变它们。
- 最好在 `STS disabled` 暂停窗口做，避免与 ACPICA 的 `finish_gpe` 竞态；或在风暴中做多次取一致结果。

#### GEN0（源级判别/修复）

```
基线：同上
读：  PADCFGLOCK 0xFD6A0098/0x9C bit4（评估是否锁）
写：  read-modify-write 0xFD6A016C，只清 bit4（保留 bit16）
读回：确认 bit4=0
观测：gpe6F 速率、PCH STS/EN、GPIO STS
```

| 结果 | 结论 |
|---|---|
| 风暴在一个周期内停；gpe6F 冻结 | g14p4 是唯一/主源；GEN0 是源级修复 |
| 风暴继续 | 还有第二个 0x6F 源（或写没生效/被锁） |
| 写后 bit4 仍 1 | GPE_EN 被锁；需要固件/早期启动修复 |

风险：

- 会关闭该 pad 的 wake 能力；本 pad 不在 GNVS 的 6 个 pin 字段里，可能没有 ACPI 用户，
  但仍可能是固件/OS driver 的 wake（L3）。
- 若 `PADCFGLOCK` 已锁，写可能无效；coreboot 注释明确说 GPIO lock 后 GPE_EN 可能不可写。
- 需要恢复方案（重启恢复固件默认；不要在 EFI 里持久化）。

### 6.8 预期/反证/风险汇总

| 实验 | 观察 | 支持 | 反证 | 风险 |
|---|---|---|---|---|
| 10 kHz RX+STS | RX 恒 1 | A | RX 出现 0 ⇒ B/A2 | 低（只读） |
| 10 kHz PCH EN | 91/9 占空比 | 机制 | EN=1/STS=0 出现 ⇒ 脉冲/清 STS | 低 |
| 对照 pad RX | 某 STS=1/GEN=0 pad RX=0 | latch 语义（B 可能） | 全 RX=1 ⇒ 对照无效 | 低 |
| 设备交互 | 某器件让 RX 变 0 | A2/器件源 | 全无影响 ⇒ A1/B | 低–中 |
| S3 | 恢复后 RX/STS | A/B 倾向 | 被 `_PRW`/电源域混杂 | 高 |
| W1C GPIO STS | 回 1 vs 保持 0 | A vs B | — | 中（写） |
| GEN0 | 风暴停 vs 继续 | 源确认 | 第二个源 | 中（写） |

---

## 7. 证据等级与旧报告审计

### 7.1 L1 / L2 / L3 / L4 汇总

| 等级 | 内容 |
|---|---|
| **L1 观测** | `PADCFG0=0x00080102`、`PADCFG1=0x30`、`STS=0x14`、`GEN=0x10010`、`HOSTSW_OWN=0x2080`、`PAD_OWN=0`；374 样本 341/19/14/0；B/C 暂停 5/9 s、恢复秒 242/155；A 352.06/s、B/C 稳态 352.4/352.3/s；`gpe6E` 20.8–21.5/s；04:52 `96031 STS disabled`（STS=1, EN=0）、`gpe6E` 21.5/s、`gpe6F` 冻结；FACP `0x1860/0x20`；DSDT `GPCL[14]`、`GGPE/CAGS/ISME/_L6F`、SSDT-5 `AL6F`；coreboot PADCFG 位域、`GPE0_STS_127_96 bit15 GPIO_TIER_2`、`GPP_E4_IRQ=0x30`；Linux `GPP_E` pin 230 名。 |
| **L2 高置信推断** | group 14 → `0x6F`；g14p4 是 DSDT 声明组中唯一 `STS&GEN` 非 direct pad；PCH STS 由 GPIO 2-tier OR 重锁；352/s 是软件往返；没有 AML/Linux 清 g14p4 的 GPIO STS；GEN bit4 由固件侧置位；`_L6F/AL6F` 对 g14p4 无清路径。 |
| **L3 假设** | pad 当前持续高（vs 一次性 latch）；板级物理信号（strap / active-low IRQ / 未使用）；CPU-vs-wait 的精确拆分；第二个未声明源/SMM；macOS `_L6F→XL6F` 的具体抑制机制；S3 后的行为；`MISCCFG` 与 `GEI/GED` 一致。 |
| **L4 已排除/不支持** | SD 卡/RTS522A 作为稳态源（E2 拔卡不变）；EC 0x6E 作为 0x6F 源；PCIe 热插拔/PME 直接置 0x6F；TGL-H 映射；`strict devmem` 造成 `0xffffffff`；direct pad 贡献 0x6F；固件单独以 352 Hz 写 PCH EN；共享 SCI 伪影；`STS disabled` 时计数仍涨（本数据集不支持）；04:52 是“STS=0/源消失”（事实错误，见 §5.6）。 |

### 7.2 旧报告可能的过度推断（逐条）

1. **C §0.3 / §4.3：`0% EN=1/STS=0` ⇒ “源是持续电平，不是脉冲串”**。
   - 统计本身是 L1；结论是 **过度推断**。
   - 它只能证明“2-tier OR / PCH STS 在观测期内从未低”，不能证明“pad 持续高”。
   - 一个一次性的边沿锁存（模型 B）同样给出 0%。应改为：“OR 持续高；pad 是否持续高需 RX/W1C 判定。”
2. **C §4.3：暂停期 `STS=1` ⇒ “源一直没有撤销”**。
   - 同上；stale latch 也保持 STS=1。暂停期数据只能证明“ACPICA disable 不清 GPIO/PCH STS”。
3. **C §1 表格：“04:52 最终态 96031 STS disabled … STS=0，源消失”**。
   - **事实错误**：`gpe-0.txt` 的 `STS disabled` 含 `STS` token ⇒ 硬件 STS=1；`EN` 缺失 ⇒ EN=0；
     `disabled` ⇒ 软件 runtime=0。计数冻结是因为 EN=0，不是因为源消失。
   - 正确：这是“runtime disable + STS=1”的第三例，与 B/C 暂停同态。
4. **E2E3_SUMMARY：“GPE 0x6F 的 STS 被 … 持续拉高”**。
   - “持续拉高”是 L3；现有数据只证明 OR 持续高。应改为“持续断言/锁存（OR 高）”。
5. **E2E3_SUMMARY：“EN [0x6F]=0x187D bit7=0 ← 未使能”**。
   - 单次采样落在 91.2% 的 dispatch 窗口；风暴本身证明 EN 在 detect 瞬间是 1。
   - 这是 **采样窗口 artifact**，不是“未使能”。C 已更正。
6. **Brief §3：“PAD_OWN 2-bit=0 → ACPI owns”**。
   - 混淆两层：`PAD_OWN=0` = host-owned（vs CSME）；`HOSTSW_OWN=0` = ACPI/BIOS 模式。
   - 正确链：`PAD_OWN=0` + `HOSTSW_OWN=0` → host-owned 且 ACPI 事件逻辑。
7. **A §8 L3：“PADCFG_DW0[19]=1（GEN 使能的前提）”**。
   - bit19 是 **ROUTE_SCI**，不是 GEN。GEN 在 `GPI_GPE_EN` bit4。
   - 固件可能在“SCI route=1”时才写 GEN（coreboot 的策略），但 bit19 本身不是 GEN 使能。
8. **A / D：“PMODE 未知；SATA_DEVSLP0 native 可能”**。
   - E3b 已读 `PMODE=0`，**native SATA DEVSLP 输出被排除**（L1）。
   - 剩余可能：GPIO strap / 未使用 / active-low IRQ；`SATA_DEVSLP0` 只是 NF1 名。
9. **D：GFPS/GFPI 可能等于 g14p4**。
   - E3b：`GFPI=0x090E0003`（GPP_E_3）、`GFPS=0`；全 GNVS 扫描 0 命中；PINR 30 对 0 命中。
   - g14p4 **不是**任何 ACPI 声明的 GNVS pin（L1/L2）。
10. **C §5 表：“pin4 唯一断言源”**。
    - 应改为“DSDT 声明组中唯一 `STS&GEN` 候选”；“断言”暗示 pad 电平，未证。
11. **E2E3_SUMMARY：“macOS `_L6F→XL6F` 为何有效”**。
    - 机制上是“不安装 handler / 不使能 GPE”的抑制；不是清源。具体 macOS 行为未在本轮验证（L3）。
12. **C §1 停止条件表：“源消失 → STS=0”**。
    - 本数据集没有任何 `STS=0` 的观测；04:52 也是 STS=1。该行是理论状态，不是实测（L3）。

### 7.3 与 A/B/C/D/E/F/G 的一致性

- **A（mapping）**：`GPCL[14]`/`GGPE`/地址算术与我的核对一致；PADCFG 位域与 coreboot 一致。
  需要更新的只有 PMODE/RX（E3b 已读）和 bit19 的措辞。
- **B（ACPI chain）**：`_L6F/AL6F` 的 8 pad 结论、`CAGS` 只清 STS、`GEN0` 是源级操作，均一致。
  B 的“没有 AML 写 GEN”与我的 coreboot/Linux 核对一致（L2）。
- **C（interrupt mechanism）**：源码路径、EN 门控、conditional enable、374 分布均正确；
  需要更正的是“持续电平”的措辞和 04:52 的 STS=0 事实错误。
- **D（GNVS/device）**：GNVS 偏移/值一致；`GFPS/GFPI` 不是 g14p4；SATA native 假设被 PMODE=0 排除。
- **E（repair）**：`GEN0` 优先、`CAGS` 只在 latch 模型有效的逻辑与我的 A/B 分析一致；
  `GEN0` 的锁风险需要补充（`PADCFGLOCK`/GPE_EN lock）。
- **F（safety/script）**：E3b `--read-pad` 只读批准正确；脚本的 `decode_padcfg1` 有字段错误（见 §7.4），
  但不是安全问题。
- **G（redteam）**：其“机制 L2、pad 身份 L3、最强替代是板级 device IRQ/wake”与我的结论一致；
  A2 假设就是该替代的具体化。

### 7.4 一个工具层面的更正（E3b 脚本）

`scripts/e3b_gnvs_probe.py:445-453` 的 `decode_padcfg1()` 解的是：

```python
term_up = bit13; term = bits12:10; term_20k = bit2; term_5k = bit1; term_1k = bit0
```

这是 **旧的 TERM 布局**，不是 TGL PADCFG1 的 PULL/INTSEL 布局。正确的 TGL 字段是：

```c
PAD_CFG1_PULL_MASK  (0xf << 10)   // 0=none, 2=5k down, 4=20k down, 9=1k up, ...
PAD_CFG1_IRQ_MASK   (0xff << 0)   // INTSEL
```

- 这次输出没有打印 `padcfg1` 的子字段，所以没有污染主结论；但如果有人读 JSON 的
  `padcfg.padcfg1.term_*`，会得到错误解释。
- 对 `0x30` 的正确解读：`PULL=0`（无内部 pull），`INTSEL=0x30`（GPP_E4_IRQ）。
  不是“term_20k=0/term_5k=0/term_1k=0”那种分解。
- 建议下一版脚本改为 `pull = (v >> 10) & 0xF`、`intsel = v & 0xFF`，并删掉 `term_*`。

---

## 8. 未解决问题

1. **GPP_E_4 的板级物理信号**：strap / 未使用 / active-low IRQ / OS-driver-only 器件？
   GNVS 已排除 ACPI 声明 pin；需要原理图、板级测量或设备交互矩阵（L3）。
2. **A vs B**：需要高频 RX + 对照 pad +（授权后）W1C；当前 L3 偏 A。
3. **CPU vs wait**：352/s 的 2.59 ms EN=0 窗口里，多少是 CPU、多少是调度等待？
   需要 `schedstat` / `perf sched`（L3）。
4. **`MISCCFG` 与 `GEI/GED` 是否一致**：只读补读 `0xFD6A0010`（L3）。
5. **谁置了 GEN bit4**：FSP / BIOS GPIO table / ME / strap？Linux rescue 无 OS 写者，
   但具体固件组件未证（L3）。
6. **S3 后的行为**：`_PRW`/电源域会混杂；需要单独授权和本地日志（L3）。
7. **PADCFGLOCK/GPE_EN lock**：若未来做 GEN0，先读 `0xFD6A0098/0x9C` 并做写回读；
   锁住则只能早期启动/固件修（L3）。
8. **macOS 侧的 `_L6F→XL6F` / global mask**：抑制机制未在本轮验证；不要把 Linux 的
   “352/s”直接套到 macOS（L3）。

---

## 9. 引用

### 9.1 本地数据 / ACPI

| 内容 | 位置 |
|---|---|
| E3b PADCFG/STS/GEN/HOSTSW/PAD_OWN | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:77-84`；`e3b.json` 的 `padcfg` |
| E3b GNVS/PNVA/SANV | `e3b-pad/e3b.txt:41-51`；`e3b.json` 的 `addresses` |
| E3 全组扫描（A 相） | `raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt:56-74` |
| E3 四轮 STS/GEN | `gpe-results/{smoke,A-inserted,B-removed,C-returned}/e3.txt` |
| 374 样本 | `gpe-results/{A,B,C,smoke}/samples.csv`；本报告独立重算 |
| 04:52 `gpe6F` | `<SD_VOLUME>/gpe-diag/gpe-diag-20261128-045218.tar.gz` → `gpe-0.txt:235-236`、`gpe-10.txt:235-236` |
| 04:52 CPU | 同上 → `ps-cpu.txt`（`kworker/0:2-events` 4:14、`irq/9-acpi` 0:06） |
| 04:52 EC | 同上 → `dmesg.txt:493`（`EC: GPE=0x6e`） |
| `GPCL[14]` | `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10097-10106` |
| `GGPE` | 同上 `10431-10464` |
| `CAGS` | 同上 `10791-10818` |
| `ISME` | 同上 `10820-10848` |
| `_L6F` | 同上 `28729-28770` |
| `GPI0._CRS` CML4 | 同上 `22288-22291` |
| `PNVA` LPCB/GEI/GED | 同上 `9465`, `9519-9526` |
| `AL6F` | `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl:2905-2946` |
| FACP GPE0 | `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl:39-45,147-150` |

### 9.2 公开源码 / 文档

| 内容 | URL / 位置 |
|---|---|
| coreboot PADCFG0 位域、PULL、IRQ | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/include/intelblocks/gpio_defs.h （lines 10-58, 80-95） |
| coreboot TGL `GPP_E4_IRQ=0x30` | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_defs.h （line 262） |
| coreboot TGL `GPE0_STS_127_96 bit15 GPIO_TIER_2` | https://review.coreboot.org/c/coreboot/+/45301/1/src/soc/intel/tigerlake/acpi/pmc.asl （lines 188-205） |
| coreboot `MISCCFG` bits 8-19 | https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/common/block/gpio/gpio.c （lines 50-55, 887-889） |
| coreboot `HOSTSW_OWN=1` 屏蔽 GPE（Intel EDS 引用） | https://review.coreboot.org/c/coreboot/+/35460 |
| EDK2 TGL `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER=0x6F`、`GPI_GPE_STS/EN 0x14C/0x16C` | https://www.mail-archive.com/devel@edk2.groups.io/msg27240.html |
| Linux `pinctrl-tigerlake.c` GPP_E pin 226-250、pin 230 `SATA_DEVSLP_0` | https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c （lines 275-300, 378） |
| Linux `pinctrl-intel.c` `HOSTSW_OWN`/`PAD_OWN` 语义 | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/plain/drivers/pinctrl/intel/pinctrl-intel.c?h=v6.18 |

### 9.3 旧报告（本轮审计对象）

`agents/A-gpio-mapping.md`、`B-acpi-call-chain.md`、`C-interrupt-mechanism.md`、
`D-gnvs-device-mapping.md`、`E-repair-options.md`、`F-safety-validation.md`、
`F-e3b-script-audit-v2.md`、`G-redteam.md`、`E2E3_SUMMARY.md`、`E3B-ROUND2-BRIEF.md`。

---

## 10. 一句话给主会话

**因果链和 0x6F 路由是硬的（L2）；“GPIO 侧持续 level 高”不是硬的（L3 偏 A）。
现有 374 样本只证明 2-tier OR 从未低，不能区分“持续高”与“一次性锁存”；
04:52 的 `STS disabled` 实际是 STS=1/EN=0，不是“源消失”。
下一步先做纯只读的 10 kHz RX+STS 联合采样和 `STS=1/GEN=0` 对照 pad 调查；
若对照 pad 出现 `RX=0`，就证明 latch 语义成立，A/B 只能用 W1C 或 GEN0 闭合。**
