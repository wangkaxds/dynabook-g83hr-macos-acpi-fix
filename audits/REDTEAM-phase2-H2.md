# H2 — 独立红队审计（E3b round-2 restart）

> **重启说明**：本文件是本次 restart 的首次 H2 产出；没有引用、也没有声称任何 prior H2 工作。
> `17-MAIN-REDTEAM.md` 是主 agent 的替代性红队记录，不是独立 H2；本文与它独立完成，
> 但结论一致的部分不构成“多数票”。所有结论均来自本文件 §1.1 列出的本地只读检查与公开源码复核。
>
> **范围与安全声明**：本文是独立红队审计，**只读**。没有打开 `/dev/mem`，没有读写任何硬件寄存器，
> 没有执行 `GEN0`/`CAGS`/W1C/RW1C，没有修改 EFI/config.plist/SSDT/BIOS/EC，没有重启。
> 未修改任何其他报告；只新增本文件。
>
> **数据基线**：`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`（本地 `shasum -a 256 -c SHA256SUMS.txt`
> = **12/12 OK**）；`E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/`（E2/E3 只读副本）；
> 本地 ACPI `Captures/SysReport-20261127-0451/ACPI/`（DSDT SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`）；
> 脚本 `scripts/e3b_gnvs_probe.py` SHA256 `97caf41efa2395f05ccd274127602209255fd0b0c8b60c6835d926e089cfef13`。
>
> **证据等级**：**L1** 直接观测（文件/寄存器/URL + 行号）；**L2** 高置信推断（多源一致且路径闭合）；
> **L3** 假设（未证明，给出反证方法）；**L4** 已排除/不支持（给出测试或反例）。
>
> **重要前提**：E3b 的 pad 读数是**单 boot、单方法、单次采样**；本审计无法重新读取硬件。
> 因此“文件里记录了这些值”是 L1；“这些值就是当时的真实硬件状态”最多 L2；“现在的硬件仍相同”是 L3。

---

## 0. 结论（先看这里）

| # | 被审计主张 | 判定 | 最硬等级 | 一句话 |
|---:|---|---|---|---|
| 1 | GPP_E_4 是唯一 `STS=1 & GEN=1 & non-direct` 源 | **UNCERTAIN**（限定范围 PASS，绝对表述 FAIL） | L1（限定）/ L3（绝对） | 在 E3 扫描的 18 个 `GPCL` 组、单快照内只有 g14p4；未读 `MISCCFG`、PCH GPE0、未声明组，且 E3 A/B/C 不是独立验证。 |
| 2 | GPIO → 2-tier 0x6F → SCI → `_L6F`/`AL6F` → 352/s 因果链 | **UNCERTAIN** | L2（机制）/ L3（pad 电平与因果闭合） | 地址、AML、`0x6F` 映射和 352/s 软件环可复核；`MISCCFG`、PCH `0x6F` STS/EN、E4→0x6F 的因果未直接观测。 |
| 3 | “无 ACPI 引用” ⇒ “无运行时消费者” | **FAIL** | L1（限定）/ L3（消费者） | ACPI 表内确实 0 引用；但“无运行时消费者”不能由表搜索推出，且 C2 的 AML GPIO descriptor 解析存在 tag 错误。 |
| 4 | pad 是 ACPI-owned，且“没有驱动能认领” | **FAIL**（后半句） | L1/L2（ACPI-owned）/ L4（“不能认领”） | `HOSTSW_OWN bit4=0` 成立；但 Linux `intel_gpio_request_enable()` 只检查 `PAD_OWN`，不检查 ACPI 模式，PAD_OWN=0 时普通 GPIO request 可以成功，只有 IRQ 被拒。 |
| 5 | B1 `GEN0(0x000E0004)` 精确/安全；E16、S3 风险 | **FAIL（安全）**；**PASS（地址/bit 精度）** | L1（地址/bit）/ L3（安全） | 地址、bit、RMW、guard 都可复核；但 GEN 写语义/锁、E16、S3、macOS 解释器、无失败回退均未证。**B1 写：NO-GO。** |
| 6 | 物理身份候选与 L1/L2/L3/L4 分配 | **UNCERTAIN** | L1/L2（芯片侧）/ L3（板级） | 芯片侧编号 L1/L2；板级网络 L3；候选排序是 L3；D2/F2 的 `PAD_OWN=0→ACPI` 标签错误，F2 的 GFPS L4 过强。 |
| 7 | 手动 `0xFFFFFFFF` 的解释 | **UNCERTAIN** | L2/L3（成因）/ L4（strict devmem/宽度/缓存/伪造） | 读方法本身、strict devmem、宽度/端序、缓存、脚本伪造都可排除；确切成因（dd skip 单位、P2SB config、错地址/错 boot、工具打印 0xFF）未证。A2 的“strict devmem/access width”措辞错误。 |

**总判定：机制故事是可信的 L2，但“唯一性、因果闭合、无消费者、无驱动可认领、B1 安全”都被过度表述。
在任何 B1 写之前，必须先完成 §4 的只读实验；当前为 NO-GO。**

---

## 1. 我读了什么、跑了什么

### 1.1 本地只读检查（实际执行）

```text
cd E3B-INVESTIGATION/raw-data/e3b-20261128-102154
shasum -a 256 -c SHA256SUMS.txt        # 12/12 OK
shasum -a 256 E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py
                                        # 97caf41e...（与 script-sha256.txt 一致）
```

- 读取了 `E3B-ROUND2-BRIEF.md`、`01-EVIDENCE-INVENTORY.md`、`07-REPAIR-OPTIONS.md`、
  `14-NEXT-EXPERIMENT-PLAN.md`、round-1 A–G 报告的结论/相关章节、round-2 A2/B2/C2/D2/E3b/F2/G2。
- 读取了 `raw-data/e3b-20261128-102154/e3b-pad/e3b.{txt,json}`、`e3b-gnvs/e3b.txt`、
  `e3b-plan/e3b.txt`、`iomem.txt`、`t3-full-stdout.log`。
- 读取了 `raw-data/e2e3-20261128-082059/gpe-results/*/e3.txt`、`tools/gpe_e3_probe.py`；
  `samples.csv` 的 374 样本分布引用 E3b-causal 的独立重算（本审计未逐行重算）。
- 独立复算了 §2 中的地址、PADBAR 分组偏移、GPE0 字节/位、`0x14/0x10010/0x2080` 的 bit 位置。
- 独立用 Python 重新解析了 DSDT 的 `0x8C` GPIO descriptor（见 §2.3.2），并运行了 C2 的
  `agents/scratch/C2/gpio_desc_scan.py`、`gpio_spans2.py`（只读，无输出文件）。
- 读取了 coreboot / Linux / ACPICA / EDK2 公开源码（URL 与访问日期见 §7）。

### 1.2 没有做的事

- 没有打开 `/dev/mem`、`/dev/port`，没有 `devmem`、`dd if=/dev/mem`、`setpci`、`inb/outb`。
- 没有写 `GPI_GPE_EN`/`GPI_GPE_STS`/`PADCFG`/`HOSTSW_OWN`；没有执行 `GEN0`/`CAGS`/`SHPO`/`SGOV`。
- 没有安装/编译 SSDT，没有改 `config.plist`，没有改 EFI/BIOS/EC，没有重启。
- 没有修改 `A2/B2/C2/D2/E3b/F2/G2` 或任何其他报告。

### 1.3 一个必须先说清的限制

E3/E3b 都来自 **SystemRescue Linux 6.18.60**，不是 macOS。Linux ACPICA 的 GPE 派发/自动使能行为
不能直接外推到 macOS 的 Apple ACPI 解释器；B1 是 macOS 部署，这一差异在 §2.5/§5 是阻断项（L3）。

---

## 2. 逐条审计

### 2.1 主张 1：GPP_E_4 是唯一 `STS=1 & GEN=1 & non-direct` 源

#### 2.1.1 支持它的证据（L1，限定范围）

- E3 全组扫描 `raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt:60-75`：
  - `g=00`：STS=`0x00220408`，GEN=`0`，bits 3/10/17/21 全部 `status-only`；
  - `g=07`：STS=`0x00005000`，GEN=`0`，bits 12/14 `status-only`；
  - `g=11`：STS=`0x00003000`，GEN=`0`，bits 12/13 `status-only`；
  - `g=14`：STS=`0x00000014`，GEN=`0x00010010`；bit2 `status-only`，**bit4 是唯一的 `0x6F-candidate`**，
    bit16 `gen-only`。
- `gpe-results/A-inserted/e3.txt:125` 的候选列表只有一条：
  `group=14 dword=0 bit=4 pin=4 gpio=324 ...`。
- E3b pad 运行独立复核：`e3b-pad/e3b.txt:77-84` 给出
  `GPI_GPE_STS=0x00000014`（bit2+bit4）、`GPI_GPE_EN=0x00010010`（bit4+bit16）。
- `GGPE` 对不在 `(GEI,GED)` 直接表中的 group/dword 返回 `0x6F`（`DSDT.dsl:10431-10464`）；
  `ISME` 对 g14p4 返回 `(0x14 & 0x10010)>>4 & 1 = 1`（`DSDT.dsl:10820-10848`）。
- `GPCL[14]` = `{0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140}`
  （`DSDT.dsl:10097-10106`），与 E3 扫描地址一致。

#### 2.1.2 攻击它的证据/缺口

1. **范围不是“所有 pad”**：E3 扫描的是 `GPCL` 的 18 个组（`gpe_e3_probe.py:84-103, 479-560`），
   每组只读 `ceil(pad_count/32)` 个 dword；所有**有 GPE STS 的组** `pad_count ≤ 27`，所以只读 dword0
   （`0x6B` 的 `0x5B` 行 `STS offset=0xFFFF`，被跳过）。这覆盖了这些组的 32 个 STS/GEN 位，
   但**不覆盖**：
   - 未在 `GPCL` 声明的 community/group（固件/SMM 可直接配置）；
   - `GPCH`（本机 `PCHS=2` 不活动，但硬件仍可能有未声明 pad）；
   - `MISCCFG` 路由到的其它 2-tier 组（见 §2.2.2/§3.4）。
2. **`check_addr()` 有宽松回退**：`gpe_e3_probe.py:239-242` 对“不在 `/proc/iomem` 且 `>=0x80000000`”
   的地址直接 `return True, "MMIO assumption"`。因此 `GPCL` 中不在 `GPI0._CRS` 的
   `0x6C` 组也会被读；如果它返回 0，扫描无法区分“不存在”与“读不到”。
   `0x6B` 行的 `GPE STS offset=0xFFFF`，会被跳过；E3 输出没有 `REFUSE` 行，说明被尝试的
   非 `_CRS` 地址都按 MMIO 读了（L1 代码事实）。
3. **E3 A/B/C 不是三次独立验证**：G-redteam 已重算，`A/B/C` 的 `e3.json` 除 `label/time` 外逐字段相同
   （`agents/G-redteam.md:23,29`）。所以“卡插入/拔出/插回三相都只有 g14p4”不是三个独立样本，
   而是同一静态快照的重复打印。E3b 是另一个 boot，但仍是一次六寄存器快照。
4. **`STS` 是 W1C sticky，不是“实时电平”**：`STS bit4=1` 只证明曾经/正在断言；
   一次性边沿锁存（模型 B）也能给出同样的 `STS=1`。见 E3b-causal §4（`agents/E3b-causal-chain-audit.md:357-372`）。
5. **`GEN bit16=1` 是第二个“已使能”pad**：`GPP_E_16` 当前 `STS=0`，但 `HOSTSW_OWN bit16=0`、
   `PAD_OWN` 的 pin16 dword 未读、`PADCFG` 未读。它不是当前源，但“唯一源”只对“当前 `STS&GEN`”成立；
   一旦 E16 断言，它就是第二个源（§2.5.3/§3.4）。
6. **`GEN bit2=0` 但 `STS bit2=1`**：这是“STS 可独立于 GEN 保持”的直接反例；
   若未来有人把 GEN bit2 置 1，GPP_E_2 会立刻成为第二个源。
7. **`0x6F` 的 PCH 侧没有直接读**：E3b 只读 GPIO community 的 `STS/GEN`，没有读 PCH
   `GPE0_STS 0x186D`/`GPE0_EN 0x187D`；`gpe6F` 计数来自 `/sys`，只能证明 PCH 在 detect 瞬间
   `STS&EN=1`，不能证明“这个 STS 的源是 g14p4”。见 §2.2。

#### 2.1.3 判定

**UNCERTAIN。** 精确表述应为：

> “在 2026-11-28 08:06 的 E3 快照中，在 DSDT `GPCL` 声明的 18 个组、dword0 范围内，
> g14p4 是唯一同时 `STS=1 & GEN=1` 的非 direct pad；E3b 在 10:21 的另一个 boot 复核了这六个寄存器。
> 没有证明它是 0x6F 的唯一可能源，也没有证明该状态持续。”

**不能写**：“GPP_E_4 是系统里唯一的 2-tier 源”（绝对）；**可以写**：“当前 DSDT 声明组中的唯一候选”（限定）。

---

### 2.2 主张 2：GPIO → 2-tier 0x6F → SCI → `_L6F`/`AL6F` → 352/s

#### 2.2.1 可复核的硬段（L1/L2）

- **地址链**（全部独立复算，见 §1.1）：
  - `LPCB = 0xFD000000`（PNVA；`e3b-pad/e3b.txt:41`）。
  - `GPCL[14]` 的 community `0x006A0000` → `0xFD6A0000`；
    `PADCFG0 = +0x0A70+4*0x10 = 0xFD6A0AB0`；`PADCFG1 = 0xFD6A0AB4`；
    `STS = +0x014C = 0xFD6A014C`；`EN = +0x20 = 0xFD6A016C`；
    `HOSTSW_OWN = +0xBC = 0xFD6A00BC`；`PAD_OWN = +0x40 = 0xFD6A0040`。
  - 与 EDK2 TGL `GPP_E_PADCFG_OFFSET 0xA70`、`GPP_E_GPI_GPE_STS 0x014C`、
    `GPP_E_GPI_GPE_EN 0x016C`、`GPP_E_HOSTSW_OWN 0xBC`、`GPP_E_PAD_OWN 0x40` 逐项一致
    （`https://www.mail-archive.com/devel@edk2.groups.io/msg27240.html`，2026-11-28）。
  - `GPI0._CRS` 的 `CML4 = LPCB + 0x6A0000`（`DSDT.dsl:22288-22295`），
    `/proc/iomem` 的 `INT34C5:00 [0xfd6a0000-0xfd6affff]` 覆盖六个地址（`iomem.txt:43-44`）。
- **0x6F 映射**：
  - `GGPE` 对 g14/dword0 返回 `0x6F`（`DSDT.dsl:10431-10464`）；
    `GEI=[2,3,5]`、`GED=[0,0,0]`（`e3b-pad/e3b.txt:41`）。
  - `FACP` GPE0 block `0x1860`、长度 `0x20`、SCI IRQ9（`FACP-1.dsl:27,39-45,147-150`）。
  - `0x6F` → `0x186D bit7`（STS）、`0x187D bit7`（EN）。
  - EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`（同 URL）；
    coreboot TGL `pmc.asl` 把 `GPE0_STS_127_96` 的 bit15 命名为 `GPIO_TIER_2`
    （E3b-causal §3.6 引用；`0x6F = 96+15`）。
- **AML 覆盖**：
  - `_L6F`（`DSDT.dsl:28729-28770`）只调用 `AL6F`，并在 `CPRT==1` 时按 `SGGP/P1GP/P2GP/P3GP`
    调用 `P0L6..P3L6`。
  - `AL6F`（`SSDT-5.dsl:2905-2946`）只处理 `PSWP/WLWK/WWKP/PSW2`，每个都是
    `ISME → SHPO(…,1) → Notify → CAGS`；没有 g14p4。
  - `CPRT=0`（`e3b-pad/e3b.txt:42`），`SGGP/P1GP/P2GP/P3GP=0`，`P0WK..P3WK=0`
    （`gpe-results/A-inserted/e3.txt:20-32`），所以 `P*L6` 双重不可达。
  - `CAGS`（`DSDT.dsl:10791-10818`）只写 `GPI_GPE_STS` 的 `1<<(pin&31)`，W1C；不写 GEN。
  - `ISME`（`DSDT.dsl:10820-10848`）只读 `(STS & GEN)`；不写。
- **352/s 是软件环**：E3b-causal 独立重算 374 个 1 Hz 样本：
  `341/19/14/0` = `STS enabled` 91.2%、`EN STS enabled` 5.1%、`STS disabled` 3.7%、
  `EN=1/STS=0` **0%**；周期 2.84 ms；`EN=0` 窗口 ≈2.59 ms
  （`agents/E3b-causal-chain-audit.md:439-456`）。这支持“软件 dispatch/workqueue 往返”，
  不是“352 Hz 硬件信号”。

#### 2.2.2 未闭合的因果段（攻击点）

1. **`MISCCFG` 未读（最关键）**：`GPCL` 的 `GEI/GED` 是固件声明；硬件真正的 2-tier 路由由
   `GPIO_MISCCFG`（community `0x010`，本机 `0xFD6A0010`）的 bits 11:8/15:12/19:16 决定
   （coreboot `gpio.c:50-55,887-899`；E3b-causal §3.7）。E3/E3b 都没有读它。
   如果 `MISCCFG` 不是 `2/3/5`，`GGPE` 的软件映射与硬件路由不一致，“g14p4 → 0x6F”就降级（L3）。
2. **PCH GPE0 `0x6F` 没有直接读**：E3b 只读 GPIO `STS/EN`；PCH `0x186D/0x187D` 是 L3 空白。
   `/sys/firmware/acpi/interrupts/gpe6F` 计数增长证明“PCH 在 detect 瞬间 `STS&EN=1`”，
   但不证明“STS 的源是 g14p4”。如果另一个 2-tier 组或未声明 pad 在驱动 0x6F，计数也会涨。
3. **E4→0x6F 的因果没有写实验**：没有清 `GEN bit4`/`CAGS`，没有观察 `gpe6F` 是否停。
   现有证据是“候选 + 路由约定 + 自洽”，不是“清它即停”的因果证明。
4. **level vs latch**：单次 `RX=1` 偏向“pad 持续高”，但 `STS` 是 W1C sticky；
   一次性锁存（模型 B）在 ACPI/PCH 层给出完全相同的 374/374 `STS=1`、0% `EN=1/STS=0`。
   只有高频 `RX` 采样或（授权后的）W1C GPIO STS 能区分（E3b-causal §4.1-4.7）。
5. **`EN=0` 采样是 dispatch 窗口，不是“未使能”**：91.2% 的样本落在 ACPICA 主动关 EN 的窗口；
   计数增长本身证明 detect 时 EN=1（C §0.1；E3b-causal §2.4）。任何“EN=0 ⇒ 未使能”的说法是 L4。
6. **`STS disabled` 不是“源消失”**：04:52 的 `96031 STS disabled` 含 `STS` token ⇒ 硬件 STS=1；
   `EN` 缺失 ⇒ EN=0；`disabled` ⇒ runtime 引用 0。计数冻结是因为 EN=0，不是源消失
   （E3b-causal §5.6；与 C §1 表格的“STS=0/源消失”矛盾，E3b-causal 的更正正确）。
7. **macOS 不是 ACPICA**：`_L6F→XL6F` 是 macOS 当前抑制；Linux 的 0x6F/ACPICA 行为不能直接外推。
   macOS 侧速率 300–345/s（旧证据）也不同；B1 的 wrapper 是否被执行是 L3（见 §2.5）。

#### 2.2.3 判定

**UNCERTAIN。** 机制层是 **L2**：地址、`GGPE`、`0x6F` 映射、`_L6F/AL6F` 不覆盖 g14p4、352/s 软件环，
这些都能多源复核。**因果层是 L3**：`MISCCFG`、PCH `0x6F` STS/EN、E4→0x6F 的清源实验、level vs latch
都没有闭合。可辩护的表述是：

> “GPE 0x6F 是共享 2-tier GPIO GPE；当前 DSDT 声明组中只有 g14p4 同时 `STS=1 & GEN=1`；
> `_L6F/AL6F` 不覆盖它；这与 352/s 的 level GPE 软件环一致。硬件路由和‘该 pad 就是 0x6F 的源’
> 仍是 L2/L3。”

---

### 2.3 主张 3：“无 ACPI 引用” ⇒ “无运行时消费者”

#### 2.3.1 C2 做对的部分（L1/L2）

- 14 个 `.dsl` 中 `0x0E0004`/`0x000E0004`/`0x090E0004`/`GPP_E_4` **0 命中**；
  `_AEI` 0 命中；`GEN0` 0 命中（`C2-acpi-reference-trace.md:12-32,73-84`）。
- 32 个 `.aml` 中 `04 00 0E 09`、`04 00 0E 00`、`0C 04 00 0E 09`、`0C 04 00 0E 00` **0 命中**；
  `_AEI`（`5F 41 45 49`）0；`Return(0x6F)` 只有 `DSDT.aml:0xA578` 一处（C2 §3.1/3.5）。
- DSL 中 25 个 `GpioIo`/`GpioInt` 模板的 pin 来源：`GNUM()` 的 6 个 GNVS descriptor、
  `PINR()` 的 30 对、静态 `0x8F/0x8D/0x165/0/1`；没有 324（C2 §4.1）。
- `PINR` 30 对独立核对，0 个 `(14,4)`（C2 §4.2；`e3b-gnvs/e3b.json` `pinr_pairs`）。
- GNVS whole-region 24-bit 扫描 `0x000E0004` = 0 hit；`GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI`
  都不匹配（`e3b-gnvs/e3b.txt:44-51,73`）。
- `_L6F` 只有 1 个；`AL6F` 只处理 4 个 pad；`CAGS/ISME` 无 g14p4 调用（C2 §5/§7）。

这些足以支持一个**限定结论**：
> “在捕获的 OEM ACPI 表（DSDT + 11 个 SSDT）和 E3b 的 GNVS 快照中，没有 g14p4 的
> `_CRS`/`_AEI`/`_PRW`/`_DSM`/`PINR`/GNVS 引用。”

#### 2.3.2 为什么“无运行时消费者”不成立

1. **表搜索的范围不是运行时全集**：C2 自己在 §8.1 列出 5 类缺口：
   SANV `P0WK..P3WK`（E3b 未采样）、固件/SMM/EC 直接 MMIO、OS 驱动、运行时 AML overlay、
   未捕获的 SSDT。任何一类都可能消费 g14p4，而 ACPI 表搜索看不到。
2. **SANV `P0WK..P3WK` 的缺口被 C2 夸大**：E3 raw 的 `gpe-results/A-inserted/e3.txt:20-32`
   已读 `P3WK/P0WK/P1WK/P2WK=0`、`CPRT=0`、`SGGP/P1GP/P2GP/P3GP=0`。
   这不是 E3b boot，但说明“完全没有采样”不准确；E3b 没重采，boot-to-boot 变化仍可能（L3）。
3. **GNVS 零命中 ≠ 没有设备**：D2 §2.5 给出三个反例：
   `TPL1`（`TPLT=0`）仍有 `GPLI/GPLR`；`BTH0`（`SDS9=1`）仍有 `GBTK`；
   `FPNT`（`FPTT=0`）仍有 `GFPI`。GNVS 是板级 pin-map 默认值，不是 presence 位图。
   因此“0 hit”只能排除“这 6/7 个字段直接指向 E4”，不能排除“某个设备用 E4 但 ACPI 没描述”。
4. **`0x6F` 是 `GGPE` 的 fallback，不是 E4 的引用**：C2 §5.1 已正确指出，
   `GGPE(E4)=0x6F` 是一条**未被调用**的路径；不能用“`0x6F` 存在”反推“AML 在服务 E4”。
   同理，`_L6F` 是 0x6F 的消费者，不是 E4 的消费者。
5. **C2 的 AML GPIO descriptor 解析有 tag 错误（重要）**：
   - ACPI/AML 的 GPIO Connection descriptor 是**单一 tag 0x8C**，用 offset 4 的
     `ConnectionType` 区分 `0=GpioInt`、`1=GpioIo`
     （ACPICA `amlresrc.h:389-421`；`rsinfo.c:102-104`：0x0C=GPIO、0x0D=PinFunction、0x0E=SerialBus）。
   - C2 报告 §3.3 写“0x8D 不是 GpioInt；GpioInt 的 tag 是 0x8E”，这是**错误的**。
     0x8D 是 PinFunction；0x8E 是 SerialBus。C2 scratch 的
     `gpio_desc_scan.py:7` 用 `(0x8C,0x8D)` 并把 0x8D 标成 `GpioInt`；
     `gpio_spans2.py:8` 用 `(0x8C,0x8E)` 并把 0x8E 标成 `GpioInt`。两者互相矛盾。
   - 实际运行结果：`gpio_desc_scan.py` **无输出**；`gpio_spans2.py` 报 **82 个 8C/8E descriptor**，
     其中 0x8E 是 UART/I2C SerialBus（其字节里含 `\_SB.PC00.I2C0` 等 source string），
     不是 GpioInt。C2 把这些 SerialBus 当成了 GPIO descriptor。
   - 我用正确的 0x8C/ConnectionType 布局独立解析 DSDT：17 个 0x8C descriptor（11 Int、6 Io），
     静态 pin table 多为 0（运行时由 `CreateWordField` 填充），没有 324。
     这与 DSL 数据流一致，但**不是** C2 的 82-interval 结果。
   - 影响：C2 的 §3.1/3.2（4/3/2 字节模式）仍然有效；§3.3 的“82 个 GPIO descriptor 区间、
     0x8D 不是 GpioInt、0x8E 是 GpioInt”不成立。C2 的“AML 层 0 引用”不能引用 §3.3，
     只能引用 §3.1/3.2 的模式搜索 + §4/§5 的 DSL 数据流。
6. **“无 ACPI 引用”不能排除 SMM/EC**：`GPIROUTSMI=0` 只说明该 pad 没有路由到 SMI；
   SMM 仍可直接读写 GPIO MMIO；EC 可以通过板级信号驱动 E4。没有 SMM/EC trace。
7. **“无 ACPI 引用”不能排除 OS 驱动**：见 §2.4；Linux `intel_gpio_request_enable()` 对 PAD_OWN=0
   的 pad 并不因 `HOSTSW_OWN=0` 而拒绝普通 GPIO request。

#### 2.3.3 判定

**FAIL（作为推理）。** 限定结论 **PASS**：
“捕获的 ACPI 表中没有 g14p4 的引用”是 L1/L2。
但“因此没有运行时消费者”是 **L3 或更弱**，不是由表搜索推出的结论。C2 自己列出的缺口
足以阻止这个升级；C2 的 AML descriptor 证据还有 tag 错误，进一步削弱其“AML 层 0 引用”的强度。

---

### 2.4 主张 4：pad 是 ACPI-owned，且没有驱动能认领

#### 2.4.1 ACPI-owned 部分：PASS（L1/L2）

- `HOSTSW_OWN @0xFD6A00BC = 0x00002080`：bit4=0（`e3b-pad/e3b.txt:82`）。
  Linux `intel_pad_acpi_mode()` 读 `HOSTSW_OWN`，bit=0 → `true`（`pinctrl-intel.c:227-245`）。
- `PAD_OWN @0xFD6A0040 = 0x00000000`：pin4 nibble=0 → `intel_pad_owned_by_host()` 返回 true
  （host 域，不是 CSME）（`pinctrl-intel.c:196-225`）。
- `PADCFG0` 的 `ROUTE_SCI=1`、`GPIROUTIOAPIC=0`、`GPIROUTSMI=0`、`level`、`RX=1`
  （`e3b-pad/e3b.txt:78-84`）。
- 因此“host 域 + ACPI 模式 + SCI 输入”是 L1/L2。注意：
  **`PAD_OWN=0` 本身不是 ACPI 归属证据**，它只说明 host 域；ACPI 归属来自 `HOSTSW_OWN=0`。
  D2 §0.2/§3.4 和 F2 §5.3 把 `PAD_OWN=0` 写成“ACPI”，这是标签错误（A2/B2 已更正）。

#### 2.4.2 “没有驱动能认领”部分：FAIL（L4）

Linux 的两个检查是**不同**的：

- `intel_gpio_request_enable()`（`pinctrl-intel.c:544-556`）：
  ```c
  if (!intel_pad_owned_by_host(pctrl, pin))
      return -EBUSY;
  ```
  它检查的是 **PAD_OWN**（host vs CSME），**不检查** `HOSTSW_OWN`/ACPI 模式。
  本机 PAD_OWN=0 → 该检查通过；如果 PMODE=GPIO，函数直接 `return 0`。
  所以一个 Linux GPIO driver **可以 request/claim line 324**（作为普通 GPIO）。
- `intel_gpio_irq_type()`（`pinctrl-intel.c:1212-1220`）：
  ```c
  if (intel_pad_acpi_mode(pctrl, pin)) {
      dev_warn(..., "pin %u cannot be used as IRQ\n", pin);
      return -EPERM;
  }
  ```
  它才检查 ACPI 模式；所以**只有 IRQ 用途被拒**。
- `intel_gpio_set_direction()`（`:575-592`）也不检查 ACPI 模式；driver 可以改方向/读电平，
  但不应该把 SCI 路由位清掉（`intel_gpio_set_gpio_mode()` 会清 SCI/SMI/NMI，见 `:533-541`；
  如果 driver 调它，反而可能改变 GPE 路径）。

F2 §5.3 的原文：
> “`HOSTSW_OWN` bit4=0；Linux `intel_gpio_request_enable()` 在 `!intel_pad_owned_by_host()` 时
> 返回 `-EBUSY`（`pinctrl-intel.c:540-550`）。”

这是把 **PAD_OWN** 当成了 **HOSTSW_OWN**。结论“普通 GPIO 驱动不能认领”是 **L4 已排除**：
PAD_OWN=0 时 request 可以通过；只有 IRQ 被拒。正确表述是：

> “mainline Linux 不会把它当 IRQ 用（`-EPERM`），但一个 driver 仍可以把它当普通 GPIO request；
> 当前没有观测到 consumer。Windows/SMM/EC 的行为未知。”

#### 2.4.3 判定

- “ACPI-owned（HOSTSW_OWN bit4=0）” **PASS**（L1/L2）。
- “没有驱动能认领” **FAIL**（L4）；“mainline Linux 不能把它当 IRQ” **PASS**（L2）。
- 这也意味着 B1 的“没有 owner，所以不会破坏驱动”论据不完整：没有 owner 是观测事实，
  不是“不能有 owner”的结构性证明。

---

### 2.5 主张 5：B1 `GEN0(0x000E0004)` 精确/安全；E16、S3 风险

#### 2.5.1 精确性：PASS（L1/L2）

- `GGRP(0x000E0004)=14`、`GNMB=4`、`dword=0`、bit=4、mask=`0x10`
  （`DSDT.dsl:10420-10429`；`CAGS/ISME`）。
- `GADR(14,5)=LPCB+0x6A0000+0x014C=0xFD6A014C`；`GEN=+0x20=0xFD6A016C`
  （`DSDT.dsl:10401-10406,10820-10848`；EDK2 同）。
- `GEN0` 的 guard `Local3 == 0xFD6A014C`、`Local4 == 0`、`Arg0 == 0x000E0004`、
  `Local5 == 0x00010010`、`And(Local5,0xFFFFFFEF)`、32-bit `DWordAcc`、readback
  （`G2-repair-design.md:871-904`）在逻辑上是精确的、fail-closed 的。
- 旧 `GEN0(PSW2)` 是 no-op：`PSW2=GPP_F_4`，`STS/GEN=0`（`A2-register-decode-audit.md:51-53`；
  `G2-repair-design.md:334-351`）。这一点没有争议。

#### 2.5.2 PADBAR 命名错误（地址审计发现）

A2 说：
> “`PADCFG0/1` 的地址依赖 `PADBAR=0xA70`……本报告没有读到 `PADBAR`（`0xFD6A000C`）……
> 运行时 `PADBAR` 确实等于 `0xA70` → L3。”
> （`A2-register-decode-audit.md:226-229`；§7 #12 又以 `PADBAR ≠ 0xA70` 作为反证。）

这**混淆了两个东西**：

- **硬件 PADBAR 寄存器**（community `0x00C`）的默认/预期值是 **0x700**（本 boot 未读）：
  coreboot TGL `gpio_defs.h` 定义 `PAD_CFG_BASE 0x700`；
  Linux `pinctrl-intel.c:49` 定义 `PADBAR 0x00c`，`:1661-1664` 读它作为 pad 寄存器块基址。
- **DSDT `GPCL[14][2]` 的 0xA70** 是 **GPP_E 组在 pad 块内的偏移**，不是 PADBAR 的值：
  `0x700 + GPP_C(24×0x10=0x180) = 0x880`（GPP_F）
  `+ GPP_F(25×0x10=0x190) = 0xA10`（HVCMOS）
  `+ HVCMOS(6×0x10=0x60) = 0xA70`（GPP_E）。
  EDK2 的宏名正是 `GPP_E_PADCFG_OFFSET 0xA70`，不是 `PADBAR`。

因此：

- `PADCFG0=0xFD6A0AB0` 的地址是**正确**的（用 `GPCL[14][2]=0xA70`）；
- 但 `PADBAR` 的期望值是 **0x700**，不是 0xA70（B2 §6.2 的 0x700 正确；A2 §4.1 把 `0xA70`
  写成 “PADBAR/PADCFG 组偏移”，§7 #12 又把它当作 PADBAR 的期望值，这两处需要区分）；
- A2 的反证条件“读 `PADBAR` ≠ 0xA70 就说明地址错”会**误杀正确地址**。应以
  `PADBAR & 0xFFFF == 0x0700` + `GPCL[14][2]==0xA70` + `REVID != 0xFFFFFFFF` 三项一起判。
- 这不推翻 A2 的位域结论，但推翻它的“PADBAR=0xA70”表述；B2 的 `PADBAR` 期望更准确。

#### 2.5.3 安全性：FAIL / L3（阻断项）

1. **GEN 写语义/锁未证**：
   - OEM AML 没有任何写 `GPI_GPE_EN` 的路径（`CAGS` 只写 STS；`ISME` 只读；
     `SHPO` 写 `HOSTSW_OWN`；`SGOV` 写 `PADCFG0` bit0；`_L6F/AL6F` 不写 GEN）。
     coreboot `gpi_enable_gpe()` 用 `pcr_or32` 写 `GPI_GPE_EN`，
     强烈提示它是普通 RW（L2），但**不是本机固件的写语义证明**。
   - `PADCFGLOCK @0xFD6A0098`/`PADCFGLOCKTX @0xFD6A009C` **未读**（EDK2 定义；
     `A2-register-decode-audit.md:413`；`G2-repair-design.md:77`）。它们锁的是 PADCFG0/1，
     不必然锁 GEN；但“GEN 是否可写/被锁”必须用 T4a no-op write/readback 确认。
   - **RW1C 风险**：如果 GEN 实际是 RW1C（未证实），写 `0x00010000` 会通过 bit16=1 **清掉 bit16**；
     readback 会变成 `0x00000000`，guard 返回 0x07，但 bit16 已经丢了（重启恢复）。
     T4a（写 `0x00010010` 回读）必须先做。
2. **GPP_E_16 是 B1 的阻断性风险**：
   - `GEN=0x00010010`：bit16=1；`STS=0x14`：bit16=0；`HOSTSW_OWN=0x2080`：bit16=0
     （`e3b-pad/e3b.txt:80-82`）。
   - E16 = GPP_E_16 = Linux pin 242 = `ISH_GP_7`（`D2-physical-identity.md:331`；
     `pinctrl-tigerlake.c` GPP_E 表）。
   - E16 的 `PADCFG0/1`、`PAD_OWN`（4-bit packing 下 pin16 在 `0xFD6A0048`；若按 2-bit
     假设则是 `0xFD6A0044`；两者都未读）、`HOSTSW` 之外的所有权/用途都未定性。
     B1a 保留 bit16 只保证“不破坏它”，**不保证它不在未来断言**；
     一旦 E16 断言，`(STS&GEN)` bit16=1 → 0x6F 风暴，wrapper 只清 E4 的 GEN，不清 E16 的 STS。
   - `B1a` 因此不应部署；`B1b`（清 bit16）会丢 E16 wake；`B1c`（给 E16 加 handler）需要
     先知道 E16 的 owner；`B1d`（保持 C）是当前唯一安全选择（G2 §2.1/§4.5）。
3. **S3/重启持久性未证**：
   - GEN 是运行时寄存器；BIOS/FSP 可能在 S3 resume/冷启动重写 `0x10010`。
   - B1 的最小 wrapper 只在 `_L6F` 里清；没有 `_WAK` hook；如果固件在 resume 后、首个
     `_L6F` 前重新启用 0x6F，风暴会回来。
   - `G2-repair-design.md:672-698` 的 T3 设计正确，但没有执行；当前 L3。
4. **macOS 解释器差异（最容易被忽略）**：
   - 所有“ACPICA auto-enable 有 method 的 GPE”“dispatch 清 EN”证据都来自 Linux ACPICA。
     macOS 用 Apple 的 ACPI 解释器，不保证同样的 auto-enable/`_L6F` 调用策略。
   - 当前 macOS 基线是 `_L6F→XL6F`（#21）+ `_PRW→XPRW`（#16–#19）+ `GGPE 0x6F→0x69`（#20，死代码）。
     B1 要新增 `_L6F` wrapper；如果 macOS 不自动使能 0x6F，wrapper 可能**永远不会执行**，
     `GEN0` 也就永远不会写；如果 macOS 自动使能，才会走风暴路径。
   - `G2-repair-design.md:633-670` 的 T2b 矩阵（S0/S1a/S1b/S1c/S1d）正确指出这个变量，
     但没有执行；B1 的“可在 macOS 部署”目前是 L3。
5. **失败回退问题**：
   - B1 保留 #21，新增 `_L6F` wrapper。如果 `GEN0` 写失败（锁定/值不符/被固件改写），
     wrapper 的 `GATN` 三次后停止写，但 **`_L6F` 仍然存在、0x6F 仍然使能**，风暴继续；
     系统不会自动回退到 C。用户必须删 SSDT/重启。
   - 在 0x6F 被使能的前提下，这与 C 的“无 handler、0x6F 不派发”不同：**失败的 B1 比 C 更糟**。
     设计应有一个“失败即不再安装 `_L6F`”的机制（例如先写 GEN0 成功再动态加载 handler），
     但当前设计没有。
6. **因果证明缺失**：
   - 没有 T4b/T4c：清 GEN bit4 后 `gpe6F` 是否停未知。
   - 如果 `MISCCFG` 不匹配、或 E16 断言、或另一个未声明源存在，清 bit4 可能无效。
   - B1 的“精准”是**范围精准**（只清 bit4），不是**因果精准**（未必是唯一源）；G2 §7 已说。
7. **单样本/单方法**：
   - 六个 pad 值是单 boot、单方法、单次；没有 mmap/pread/devmem/dd 对照，`REVID/PADBAR` 未读。
   - 手动 `0xFFFFFFFF` 未解释（§2.7）；写前必须同路径读回。
8. **备份/回滚缺口**：
   - F/G2 指出 `Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，没有 `EFI/BOOT`；
     完整 ESP 备份/USB 测试 ESP/回滚演练未完成（`G2-repair-design.md:813-819`）。
   - B1 写前检查表 #18/#19 未满足。
9. **功能/唤醒影响未知**：
   - 清 E4 GEN 只关闭其 GPE 贡献；不改 PMODE/pull/data path（L2）。但如果 E4 是某个设备的
     wake/IRQ，wake 会丢；如果 E4 是 strap/NC，无影响。当前板级网络未知（L3），不能接受“无影响”。
10. **`GEN0` 的 guard 只接受 `0x00010010`**：
    - 这是安全的设计（fail-closed），但如果 BIOS/S3 把 GEN 改成别的值（例如只保留 bit4），
      wrapper 会拒绝并 3 次后停止；风暴继续。它不是“自动修复”，只是“在预期值下修复”。

#### 2.5.4 判定

- **地址/bit 精确：PASS（L1/L2）**。
- **安全：FAIL（L3）**；E16、GEN 写语义、S3、macOS、失败回退、因果证明、备份都是阻断项。
- **B1 写：NO-GO**（详见 §5）。

---

### 2.6 主张 6：物理身份候选与 L1/L2/L3/L4 分配

#### 2.6.1 芯片侧身份：PASS（L1/L2）

| 层 | 值 | 证据 |
|---|---|---|
| ACPI/EDK2 `GpioPad` | `0x090E0004` | `GGRP/GNMB`；EDK2 `GpioPinsVer2Lp.h`；A2 §4.3 |
| ACPI group/pin | 14 / 4 | `GPCL[14]`；`0x000E0004` |
| ACPI GPIO | 324 | `GNUM` = `0x140+4` |
| Linux pinctrl pin | 230 | `pinctrl-tigerlake.c:275-280,378` |
| Linux GPIO | 324 | `INTEL_GPP(3,226,250,320)` |
| EDK2 | `0x090E0004` | `0x09` chipset + `0x0E` group + `0x04` pad |
| SoC NF1 名 | `SATA_DEVSLP_0` | `pinctrl-tigerlake.c:280` |

这些是编号/芯片侧身份，L1/L2。**但 `PADCFG0` 的寄存器身份依赖 `PADBAR` 未读**；
D2 §3.1 把地址表标为 L1 是过强，A2 的 L2/L3 更准确（见 §2.5.2）。

#### 2.6.2 板级网络：L3（未知）

D2 的候选排序：

| 排名 | 候选 | D2 级别 | 本审计评价 |
|---:|---|---|---|
| 1 | 指纹模块辅助网络（GFPS/detect/第二 wake） | L3 | **L3（弱）**：GPP_E 是指纹 SPI1 组、E4 紧邻 `GFPI=E3` 是拓扑线索；但 `GFPS=0`、无 ACPI 字段、FPC1020 没有独立 detect（D2 §5.3）、无 boardview。不能把“拓扑最自然”当证据。 |
| 2 | SATA_DEVSLP_0 残留/strap/NC | L3 | **L3**：默认 NF1 名 + `PMODE=0` + 无 SATA controller；Starbook TGL `PAD_NC(GPP_E4)` 证明同 pad 可 NC（D2 §4.2）。但“名字”不是板级网络。 |
| 3 | 触摸屏 IRQ/wake | L3 | **L3（弱）**：本机 DSDT/SSDT 没有触摸设备；GPP_E 不是 I2C 组；功能解释好，拓扑证据弱。 |
| 4 | 其他未文档化 wake/strap（传感器、hall、smart card 等） | L3 | **L3（排除法桶）**：没有正面证据；不能命名。 |
| 5 | 触摸板/TrackPoint/BT/WWAN/SD/EC/USB-C PD/lid/AC/指纹 IRQ/SATA native | L4 | 大部分 **L4 成立**（针对 ACPI 描述的那个信号）；但“指纹 power/reset”应保留 L3，见下。 |

**关键纠正**：

- D2 §0.2/§3.4 和 F2 §5.3 写 `PAD_OWN pin4=0 → ACPI`。**错误**：`PAD_OWN=0` 是 host 域
  （不是 CSME）；ACPI 归属来自 `HOSTSW_OWN bit4=0`。A2/B2 的写法正确。
  这不改变“ACPI-owned”最终结论，但会误导 B1 的所有权分析。
- F2 §7.3 把“指纹 power/reset”列为 **L4**，理由是 `GFPS=0` 且 pad 是 input/SCI、不是 output。
  D2 §5.2 则把它列为 **L3**。本审计认为 **L3 更准确**：
  `GFPS=0` 只说明 ACPI 字段未设置；pad 当前是 input 不等于板级网络不可能是 reset/power
  （BIOS 可能把未用/absent 的 reset 网络配成 input+SCI）。没有 boardview，不能 L4。
  正确写法是“L4 for `GFPS` as the ACPI-described fingerprint power/reset signal；L3 for an
  undocumented fingerprint auxiliary net”。
- D2 §0.1/§0.3 说“被板级上拉（或悬空）保持高电平”。**“板级上拉”是 L3**：
  `PULL=0` + `RX=1` 只证明“高电平来自外部或悬空”，不能区分外部上拉、器件驱动、浮空。
  D2 自己在 §3.5 说“外部/悬空”，这是准确的；不要把它升级为“板级上拉”。
- D2 的“静态高”是 **L3**：E3b 单次 `RX=1`；`RX` 可能是 352 Hz 信号在采样点为高。
  只有 §4 H2-3 的高频采样能证明“持续高”。
- D2 的“E_4 是 GPP_E 组里唯一 `STS=1 & GEN=1` 的未被引用 pad”是限定于 DSDT 声明组，
  与主张 1 同样有范围问题；不是绝对“唯一”。

#### 2.6.3 L1/L2/L3/L4 分配评价

- **结构正确**：D2 把“芯片侧身份 L1/L2”和“板级网络 L3”分开，这是本审计最赞同的部分；
  G-redteam 的“mechanism Level 2, pad identity Level 3”也是正确的分层。
- **标签错误**：`PAD_OWN=0→ACPI`（D2/F2）；`GFPS` L4（F2）；地址表 L1（D2，未计 PADBAR）。
- **候选排序**：可以保留为“L3 候选清单”，但不能作为 B1 的安全依据；尤其“指纹辅助网络”
  是拓扑猜测，不是证据。

#### 2.6.4 判定

**UNCERTAIN。** 芯片侧身份 **PASS（L1/L2）**；板级网络 **L3（未知）**；
候选排序是 **L3**；若干 L4 过强/标签错误。正确的总结是：

> “GPP_E_4 的芯片侧编号是确定的；板级网络未知。GNVS 0 hit 只能排除已知 ACPI 字段，
> 不能命名设备。最合理的表述是‘未描述的可选设备网络/strap/NC’，不是‘指纹’或‘SATA’。”

---

### 2.7 主张 7：手动 `0xFFFFFFFF` 的解释

#### 2.7.1 已排除的原因（L4，B2 的证据）

- **strict `/dev/mem` 不会返回全 1**：Linux `read_mem()` 在 `page_is_allowed()` 失败时返回
  `-EPERM`；`mmap_mem_prepare()` 在 `range_is_allowed()` 失败时返回 `-EPERM`
  （`drivers/char/mem.c`；B2 §4.3/§7.4）。A2 §7/§8 把“strict devmem”列为可能原因是**错误**的。
- **读取宽度/端序不会把 `0x00080102` 变成全 1**：1/2/8 字节读分别得到 `0x02`/`0x0102`/
  `0x0000003000080102`（B2 §4.2 #2）。A2 的“access width”说法也不成立。
- **缓存不会产生全 1**：`/dev/mem` MMIO 映射是 UC；cache 只会旧值，不会全 1（B2 #3）。
- **脚本伪造**：B2 代码审计没有造值路径；地址链有 DSDT hash/PCHS/LPCB/INT34C5 四道 gate；
  六个值匹配 `PAD_CFG_GPI_SCI` 宏；两次 GNVS window 逐字节相同（B2 §3/§7.4）。
- **`0xFFFFFFFF` 不是合法的 `PADCFG0`**：`PADRSTCFG=3`（GPP 保留）、`PMODE=15`、四路 route 全 1、
  RX/TX 全 dis；语义荒谬（B2 §5.5）。
- **B2 的 `0xFFFFFFFF` 作为“设备无响应”签名**与 Linux `pinctrl-intel` 的
  `REVID == ~0u → -ENODEV` 一致（B2 §4.1）。

#### 2.7.2 仍然可能的成因（L3）

B2 的候选清单（§4.2/§4.3）：

1. **`dd` 的 `skip` 单位错（块 vs 字节）**：`dd if=/dev/mem bs=4 skip=$((0xFD6A0AB0))` 的实际
   字节偏移是 `0xFD6A0AB0*4 = 0x3F5A82AC0`；该地址落在 `0x398000000–0x3FFFFFFFF` 的未列出空洞，
   读回全 1。B2 的算术正确（`0x3F5A82AC0` 在 RAM 顶 `0x3977FFFFF` 之上、PCI 窗口 `0x4000000000` 之下）。
2. **读 P2SB `00:1f.1` 的 PCI config/错误 BAR**：P2SB 被 hide 时 config 读返回全 1；
   如果手工流程用 `setpci`/`lspci`/ECAM 取基址，再算 GPIO 地址，就会得到全 1 基址。
3. **页/community 偏移错**：`0xFD6B0AB0`/`0xFD6C0AB0`/`0xFD6F0AB0` 落在 `pnp 00:03` 保留区，
   不是 `INT34C5`；可能读回全 1。
4. **不同 boot/电源态/D3**：手工读可能发生在 pinctrl probe 之前，或另一个 boot；设备未上电时全 1。
5. **工具把错误打印成 0xFF**：包装脚本预填 0xFF、忽略短读、或 `devmem` 包装错误。

#### 2.7.3 A2 与 B2 的矛盾

- A2 §7 #13/§8 说全 1 与“strict `/dev/mem` 拒绝/地址错误/访问宽度错误”一致；
- B2 §4.3/§7.4 明确把 strict devmem、宽度/端序、缓存、脚本伪造列为 **L4**；
- 本审计采信 B2：strict devmem 返回 `-EPERM`，宽度/端序不会产生全 1；**地址错误/错 boot/工具**
  仍可能。A2 的“strict devmem/access width”措辞应更正为“错地址/错 boot/D3/工具”。
- 这不影响 A2 的位域结论，但影响“手动读为什么全 1”的解释；报告之间不应互相引用这个错误。

#### 2.7.4 判定

- “手动全 1 证明脚本值错” **FAIL**（不成立）。
- “读方法本身/strict devmem/宽度/缓存/脚本伪造导致全 1” **L4 已排除**。
- “确切成因” **UNCERTAIN/L3**；必须取回手工命令/boot，并做 §4 H2-1 的对照。
- 在对照完成前，脚本的六个值仍是 **L2（单 boot/单方法/单次）**，不是 L1 实时状态。

---

## 3. 额外审计发现（地址/位域/相关性/ACPI/未知设备/测量）

### 3.1 地址/偏移

| 项 | 审计结果 | 级别 |
|---|---|---|
| `PADCFG0/1` 的 `0xAB0/0xAB4` | **正确**；用 `GPCL[14][2]=0xA70` + pin4×0x10；EDK2 `GPP_E_PADCFG_OFFSET 0xA70` | L1/L2 |
| `PADBAR` 的值 | **应为 0x700**；A2 的“PADBAR=0xA70”错误；B2 的 0x700 正确 | L2（coreboot/Linux 默认）；L3（本 boot 未读） |
| `GPI_GPE_STS/EN` | `0x14C/0x16C` 正确；不依赖 PADBAR | L1/L2 |
| `HOSTSW_OWN` | `0xBC` 正确；GPP_E 是 community 内第 4 组（0xB0+3×4） | L1/L2 |
| `PAD_OWN` | `0x40` 正确；4 bit/pad；GPP_C 0x20→GPP_F 0x2C→HVCMOS 0x3C→GPP_E 0x40 | L2 |
| `GPI0._CRS` | RBFL 分支 0x6E/0x6D/0x6A/0x69；`0xFD6A` 是 CML4 | L1 |
| `0x6F` PCH | `0x186D bit7`/`0x187D bit7`；FACP GPE0 0x1860/0x20；SCI 9 | L1 |
| `PADCFGLOCK` | `0x98/0x9C`（EDK2）；未读 | L1 地址 / L3 值 |
| `REVID` | `0xFD6A0000`；未读 | L3 |
| `GPI_IS/GPI_IE` | GPP_E 组索引 3 → `0x10C/0x12C`（coreboot `GPI_IS_OFFSET`/`GPI_IE_OFFSET` 按 group×4）；B2 §6.2 的 `0x104/0x124`（padno 59 → dword1/bit27）是错误索引；不影响 B2 结论（该寄存器只是可选对照） | L2 |

### 3.2 位域

| 项 | 审计结果 | 级别 |
|---|---|---|
| `RXSTATE=bit1`、`TXSTATE=bit0` | 正确；Linux/coreboot/EDK2/DSDT 四源一致 | L1 |
| `PMODE` | TGL 3 bit（12:10）；`0x00080102` 的 PMODE=0；Linux 4-bit mask 是跨 SoC 超集 | L2 |
| `RXEVCFG=0` | level；bits 26:25 | L1 |
| `RXINV=bit23` | 0；active high | L1 |
| `GPIROUTSCI=bit19` | 1；SCI only | L1 |
| `RXDIS/TXDIS` | bit9/bit8；0/1 → input | L1 |
| `PADCFG1` | `0x30` = INTSEL 48 + PULL none；脚本 `term_20k/5k/1k` 标签错误 | L1/L2 |
| `HOSTSW_OWN` | 1 bit/pad；bit4=0 | L1/L2 |
| `PAD_OWN` | 4 bit/pad；pin4 nibble=0；DSDT 只读低 2 bit | L1/L2 |
| `PADCFG1 bit4` | INTSEL 的一部分；coreboot 的 `PAD_CFG_OWN_GPIO_DRIVER (1<<4)` 是软件表位，不是硬件 ownership | L2 |
| `GEN bit4/bit16` | bit4=E4，bit16=E16；`0x10010` | L1 |
| `STS bit2/bit4` | bit2=E2 status-only，bit4=E4 | L1 |

**结论**：A2 的位域审计基本正确；唯一的地址命名错误是 PADBAR。脚本 `decode_padcfg1` 的
`term_20k/5k/1k` 字段是错误标签（A2/B2 已指出），但 `0x30` 的“无 pull”结论碰巧正确。

### 3.3 相关性 vs 因果

- `gpe6F` 计数、`sci`、`gpe6E` 都是**软件计数**；`gpe6F` 计数增长证明 PCH `STS&EN` 在 detect
  瞬间为 1，不证明源是 g14p4。
- `0x6F` 是共享 2-tier GPE；`GGPE` 对**所有**非 direct pad 返回 0x6F，不是 E4 专属。
- `gpe6F`≈`sci`−`gpe6E` 的分解支持“0x6F 是主要 SCI 源”，但不命名 pad。
- 352/s 是软件环；`EN=0` 91.2% 是 dispatch 窗口；`STS disabled` 是 runtime 引用 0，不是源消失。
- **E2 拔卡**只排除“卡介质/卡检测状态”，不排除读卡器控制器/`_PRW` 引用；`PSW2` 才是读卡器
  wake pad，`PSW2=GPP_F_4`，不是 E4。G-redteam 的更正正确。

### 3.4 未知设备/被掩盖的源

- **未声明的 community/group**：E3 只扫 `GPCL` 18 组；SMM/FSP 可以在 `GPCL` 之外配置 2-tier pad。
- **`MISCCFG` 不匹配**：如果硬件把 group14 路由到别的 2-tier GPE，`0x6F` 的源可能不是 E4；
  反之，如果另一个组被路由到 0x6F，E3 可能看不到它的 `GEN`。
- **E16**：`GEN=1/STS=0`，已使能但未断言；`PADCFG/PAD_OWN` 未读；B1 会把它变成活源。
- **E2**：`STS=1/GEN=0`；如果 GEN bit2 被置 1，立刻成为第二个源。
- **EC/SMM**：`GPIROUTSMI=0` 只说明 pad 没路由到 SMI；SMM 仍可直接 MMIO；EC 可驱动板级信号。
- **ME/CSME**：`PAD_OWN=0` 说明 host 域，不是 CSME；这条排除是可靠的（L2）。
- **ISH**：E16=`ISH_GP_7`；E4 不是 ISH pin；但板级网络仍可能连到 ISH 信号（L3）。
- **OS driver**：Linux 可 request 普通 GPIO；Windows 未知；没有 `_AEI`/`GpioInt` owner。
- **动态 SSDT/OpenCore**：Linux rescue 下是 OEM 表；macOS 下 OpenCore 可能 drop/rename/添加 SSDT；
  `SSDT-G83-RPWAKE` 只在 `!Darwin` 定义 `_PRW`；#20 在基线是死代码（B/C/G2）。

### 3.5 睡眠/唤醒/电源风险

- `HOSTSW_OWN=0` + `ROUTE_SCI=1` + `level` + `GEN=1` → 该 pad 是一个 ACPI SCI 输入；
  如果它是某个设备的 wake，B1 清 GEN 会丢 wake。
- `_PRW` 链：RP03/04/05/08 的 `_PRW` 已改名；`SSDT-G83-RPWAKE` 只在非 Darwin 定义；
  macOS 当前没有这些 `_PRW`。Linux 的 RP08 `_PRW` 是 0x6F 的 enabler，不是 E4 的 consumer。
- S3：GPIO community 可能掉电/重初始化；`GEN` 可能被固件重写；`PADCFG0.RX` 可能读回全 1；
  B1 没有 `_WAK` hook；T3 未做。
- 电源按钮/合盖：走 EC `_GPE=0x6E`/`_Q10`/`GFX0.CLID`，不是 E4；不要在实验中合盖/按电源键
  （可能触发 S3/关机）。
- `hostBridge.preventSleep`/S3 可用性：未验证；不要把 S3 失败归因于 B1。

### 3.6 测量伪影

- 单次 `RX=1` 不能证明持续高；352 Hz 信号也能在采样点为 1。
- 1 Hz 采样不能分辨 2.84 ms 环；374 样本只证明“OR/STS 在观测期未低”，不证明“pad 高”。
- `EN=0` 样本是 dispatch 窗口，不是“未使能”；计数增长证明 detect 时 EN=1。
- `STS disabled` 是 runtime 引用 0，不是“STS=0/源消失”。
- E3 A/B/C `e3.json` 除 label/time 外相同；不是三次独立验证。
- 手动 `/dev/mem` 全 1 与脚本 mmap 值的差异，可能是地址/命令/boot/工具，不是“读方法物理差异”。
- `PADCFG1=0x30` 的 `term_*` 字段是脚本标签错误；不要引用 JSON 的 `term_20k/5k/1k`。

---

## 4. 反证实验（≥5，只读优先）

> **以下实验均未执行**；它们是下一轮的设计。所有实验默认**只读**；不写寄存器、不写 sysfs、
> 不装 SSDT、不重启。结果只写 `E3B-INVESTIGATION/agents/scratch/H2/` 或 SD 的 `gpe-diag/`。
> 任何 `devmem <addr> <width> <value>`、`dd of=/dev/mem`、`setpci ...=` 都是写，立即停止。

### H2-1 — 同 boot 多方法/对照读取（最高优先级）

**目的**：证明 E3b 六个值是 method-independent，解释手动全 1，确认 REVID/PADBAR/OSYS。

**步骤**：
1. rescue Linux，同 boot；记录 `boot_id`、`uptime`、`/proc/cmdline`（必须含 `iomem=relaxed`）、
   DSDT SHA256。
2. 读对照：`REVID 0xFD6A0000`、`PADBAR 0xFD6A000C`、`GNVS OSYS 0x59AED000`。
3. 读目标六地址：`0xFD6A0AB0/AB4/014C/016C/00BC/0040`；方法：
   `mmap(PROT_READ)`、`pread(/dev/mem)`、`devmem <addr> 32`（无 value）、
   `dd if=/dev/mem iflag=skip_bytes,count_bytes`、`dd bs=4 skip=addr/4`；
   每地址每方法 3 次、间隔 1 s。
4. 读内核视图：`pinconf-pins`/`pinmux-pins`（pin 230）、`/sys/kernel/debug/gpio`（line 324）、
   `runtime_status`；`lspci/setpci 00:1f.1`（只读）。
5. 取回 shell history，确认手动命令没有写。

**预期**：
- `REVID != 0xFFFFFFFF`；`PADBAR & 0xFFFF == 0x0700`；`OSYS & 0xFFFF == 0x07DF`。
- 静态寄存器 `PADCFG0` 配置掩码 `0xFFFFFFFC == 0x00080100`、`PADCFG1==0x30`、
  `HOSTSW==0x2080`、`PAD_OWN==0` 在方法间一致。
- `GPE_STS` bit4=1、bit2 可动态；`GPE_EN==0x10010`。
- `pinmux-pins` pin230 `UNCLAIMED`/`ACPI`；`pinconf` 与 raw 一致。
- `dd bs=4 skip=0xFD6A0AB0`（故意错误用法）返回 `0xFFFFFFFF`。

**反证/失败判据**：
- `REVID==0xFFFFFFFF` → community 不在当前 boot 响应；六个目标不可用。
- `PADBAR & 0xFFFF != 0x0700` → pad 块基址不对；`0xAB0` 地址链需重算（注意不是 0xA70）。
- 任一目标在某方法全 1，而 REVID/PADBAR 正常 → 该 offset/寄存器不对。
- 静态寄存器在方法间不一致 → 工具/offset 问题；先解决。
- `pinconf` 与 raw 不一致 → 脚本值 stale/错。
- history 出现 `devmem ... value`/`dd of=/dev/mem` → 写事件；停止，转安全评估。

**风险**：只读；`mmap` 无效 MMIO 可能 SIGBUS；`setpci` 只读；无状态改变。
**回滚**：无需；若 SIGBUS，停止并复核地址；不要用 `0xFF` 填充替代。

### H2-2 — 全 GPP_E sweep + E16 定性 + 锁

**目的**：把“唯一”从单点升级为全组/重复；给 E16 定性；读 PADCFGLOCK。

**步骤**：
1. 对 GPP_E 25 个 pad（0..24）读 `PADCFG0@0xFD6A0A70+0x10*pin`、`PADCFG1`、`PADCFG2`（若存在）、
   `HOSTSW_OWN@0xBC`、`PAD_OWN@0x40/0x44/0x48/0x4C`、`GPI_GPE_STS@0x14C`、`GPI_GPE_EN@0x16C`。
2. 读 `PADCFGLOCK@0x98`、`PADCFGLOCKTX@0x9C`；读 GPP_E 组的
   `GPI_IS@0x10C`、`GPI_IE@0x12C`（base 0x100/0x120 + group 3×4）。
3. 重复 3 次（间隔 1 s），再 60 s 内 3 轮；记录 min/max/last/unique。
4. 对 GPP_E 只读 `GPI_GPE_STS/EN` dword0（25 pads <32）；不要跨组读 dword1..3，
   除非显式按组地址计算。

**预期**：
- E4 仍是唯一 `STS&GEN=1`；E2 `STS=1/GEN=0`；E16 `GEN=1/STS=0`。
- E16 的 `PADCFG0/1`、`PAD_OWN`、`HOSTSW` 给出用途线索；`PADCFGLOCK` 记录 bit4。
- `GPI_IS/GPI_IE` 的 E4 bit 为 0（当前无 GPIO IRQ）。

**反证/失败判据**：
- 任何其他 pad `STS&GEN=1` → “唯一”FALSE；B1a 不足。
- E16 `STS=1` → 第二个活源；B1a 危险。
- E16 的 `PADCFG0` 显示功能 wake（如 ISH）→ 不能随便清 bit16。
- `PADCFGLOCK` bit4=1 → PADCFG 锁；GEN 写是否受影响仍需 T4a。
- `GPI_IS/GPI_IE` E4 bit=1 → GPIO driver IRQ 路径也在用；重新评估。

**风险**：只读；不要用 `gpioset`/`gpioinfo` 写；不要 request 线。
**回滚**：无需。

### H2-3 — 10 kHz RX/STS/GEN/PCH 高频相关采样

**目的**：区分“持续高”与“一次性锁存”；直接观察 E4 与 0x6F 的同步。

**步骤**：
1. 采样线程 pin 到 CPU2（避开 CPU0 的 `kacpid`）；10 kHz × 10 s。
2. 固定顺序读：`PADCFG0.RX bit1` → `GPI_GPE_STS bit4` → `GPI_GPE_EN bit4` →
   PCH `0x186D bit7` → `0x187D bit7` → `gpe6F` 计数。
3. `mmap(PROT_READ)` + `pread`/`inb`（只读）；先 10 s 空采样测抖动，再 10 s 硬件采样。
4. 记录时间戳/原始值/顺序；分析时保留顺序。

**预期**：
- 模型 A（持续高）：RX≈100% 1；STS≈100% 1；PCH STS≈100% 1；PCH EN 0/1 占空比 ~91/9；
  `gpe6F` ~352/s。
- 模型 B（latch）：RX 多数 0；STS 恒 1；PCH STS 恒 1；`gpe6F` ~352/s。
- 模型 A2（idle-high active-low）：设备活动时 RX 短暂 0；STS 可能跟随或保持。

**反证/失败判据**：
- RX 以 ~352 Hz 翻转 → 真实周期信号，不是静态高；D2 的“静态”假设 FALSE。
- RX=0 而 STS=1 → latch；CAGS-only 可能有效。
- GPIO STS&GEN=1 而 PCH STS=0 → 路由/OR 不匹配；`MISCCFG` 需检查。
- `gpe6F` 速率随采样变化 → 采样扰动；降低频率/换核重测。

**风险**：只读；高频 MMIO 读会增加延迟但不改变状态；不要 `outb`。
**回滚**：无需。

### H2-4 — `MISCCFG` + PCH GPE0 路由闭合

**目的**：验证 group14→0x6F 的硬件路由，补上 E3/E3b 最大的缺口。

**步骤**：
1. 读 `MISCCFG @0xFD6A0010`；解析 bits 11:8/15:12/19:16（GPE0_DW0/1/2）。
2. 读 `PNVA` 的 `GEI0..2/GED0..2`（`0x59B26BB8..0xBD`）复核 `[2,3,5]/[0,0,0]`。
3. 读 PCH `0x186C`/`0x186D`/`0x187D`（byte）；记录 0x6F bit7、0x6C bit15。
4. 读 `GPI_GPE_STS/EN` g14 d0；同时读 `gpe6F` 计数 10 s。
5. 可选：读 `PMC GPIO_GPE_CFG @0xFE001920`（G2 §9.1）找 `PMC_GPP_E` 字段。

**预期**：
- `MISCCFG` 三个 4-bit 字段 = `2/3/5`，与 `GEI` 一致。
- PCH `0x186D bit7=1`、`0x187D bit7` 0/1 翻转；`0x186C bit15` 与 0x6F 同相。
- GPIO STS&GEN bit4=1 与 PCH STS bit7=1 同步。

**反证/失败判据**：
- `MISCCFG != 2/3/5` → 固件 `GEI/GED` 与硬件路由不一致；`GGPE` 分析需重做，
  “g14p4 → 0x6F”降级；B1 不应写。
- PCH `0x6F STS=0` 而 GPIO STS&GEN=1 → OR/路由不成立；因果链断。
- PCH `0x6F STS=1` 但 GPIO 没有候选 → 另一个 0x6F 源；B1 不足。
- `0x186C bit15` 与 `0x186D bit7` 不一致 → 位图/地址错误；复核 FACP。

**风险**：只读；`0xFD6A0010` 在 INT34C5；`0x186D/0x187D` 是 I/O 端口，只 `inb`。
**回滚**：无需。

### H2-5 — 设备交互矩阵（只读、用户级）

**目的**：看 E4 是否随设备活动变化；区分 A1/A2/B；缩小板级网络。

**步骤**（每步前后 5–15 s 记录 `gpe6F/gpe6E/sci`、`RX/STS/GEN`、PCH STS/EN）：
1. baseline 静置 15 s。
2. 触摸板滑动/点击。
3. 指纹区域按压（若有）。
4. USB-C 插/拔（两个口，重复）。
5. AC 插/拔。
6. microSD 插/拔。
7. USB-A 插/拔、Ethernet 插/拔。
8. 静置 30 s（漂移对照）。

**禁止**：合盖、电源键短按、`rfkill`/sysfs 写、`modprobe -r`、`i2cdetect -y`、重启。

**预期**：
- 若 E4 是静态/strap/NC：所有动作不影响 RX/STS/速率。
- 若 E4 是设备 IRQ/wake：对应动作让 RX 翻转/STS 变化；active-low idle-high 可能让 RX 短暂 0。
- 若 E4 是 EC/电源相关：AC 插拔可能影响 `gpe6E`，但不一定 E4。

**反证/失败判据**：
- 任一动作改变 RX/STS → E4 是设备信号；“静态”FALSE；B1 可能丢 wake。
- 所有动作无变化 → 支持静态/strap/NC，但不能命名。
- 动作导致 `gpe6F` 停/变 → 找到相关设备/路径；重新评估 B1。

**风险**：用户级动作；AC 插拔可能触发 EC 0x6E；SD 拔插可能影响读卡器；避免合盖/电源。
**回滚**：恢复设备；无寄存器状态改变。

### H2-6 — ACPI 运行时盘点 + 正确的 AML parser + SANV

**目的**：关闭“无 ACPI 消费者”的缺口；修正 C2 的 descriptor 解析；读 SANV。

**步骤**：
1. `acpidump -b` 或读 `/sys/firmware/acpi/tables/`；对比 DSDT SHA256；列出 `dynamic/`。
2. 读 SANV `0x59B26098` 的 `CPRT/HGMD/SGGP/P1GP/P2GP/P3GP/P0WK..P3WK`
   （E3b 未读；E3 raw 为 0，但重读当前 boot）。
3. 用正确布局解析 AML GPIO：tag `0x8C`，`ConnectionType` at +4（0=Int,1=Io），
   pin table offset at +14；搜索 pin 324 / `0x0E0004`。
4. 搜索 `_AEI`、`Return(0x6F)`、`0x090E0004`；检查所有 `_CRS` 的 `CreateWordField`/`Store` 数据流。
5. 只读检查 OpenCore config 的 ACPI patch/Add（`config.plist`），确认运行时表集合。

**预期**：
- 无 g14p4 引用；SANV `P0WK..P3WK=0`；无 dynamic SSDT 含 E4。
- 正确的 0x8C parser 找到 11 个 Int/6 个 Io（或类似），pin table 静态为 0，运行时由 `GNUM/PINR` 填充；
  没有 324。

**反证/失败判据**：
- 任何表/overlay 出现 E4 → “orphan”FALSE；B1 不安全。
- SANV `PnWK & 0x00FFFFFF == 0x000E0004` → ACPI 数据面引用；`CPRT=1` 时 `P*L6` 可能写 E4。
- 正确的 0x8C parser 找到 pin 324 → 消费者存在；停止 B1。
- `_AEI`/`_DSM` 出现 E4 → 同上。

**风险**：只读；`acpidump` 输出到临时目录；不安装 SSDT。
**回滚**：无需。

### H2-7 — S3/重启持久性（需单独授权，不在本轮执行）

**目的**：回答 GEN 是否被固件重写；wrapper 是否能在首个 `_L6F` 清；是否有窗口。

**步骤**：基线 30 s → `rtcwake -m mem -s 20`（Linux）或 `pmset sleepnow`（macOS）→ resume 后
<1 s/1 s/10 s 读 `GEN/STS/PADCFG0/PCH STS/EN/gpe6F`；冷启动/重启各 3 次；本地日志。
**预期**：重启后 GEN 可能回 `0x10010`，wrapper 首个 `_L6F` 清；S3 不确定。
**反证**：resume 后 GEN=1 且 `gpe6F` 立即高、wrapper 未清 → 需要 `_WAK` hook 或回退 C。
**风险**：S3 失败/数据丢失/EC 状态；需人工在场。
**回滚**：强制断电；boot C；恢复备份；不改 EFI。

### H2-8 — 写实验（T4a/T4b/T4c；未授权，仅设计）

**目的**：证明 GEN RW/未锁；证明清 bit4 停风暴；验证 E16/第二源。
**步骤**：
- T4a：C 基线下，通过 ACPI OperationRegion 写 `0x00010010` 回 GEN，读回；确认 RW/未锁。
- T4b：写 `0x00010000`，读回 `0x10000`；确认 bit4 清、bit16 留。
- T4c：安装 B1 wrapper（仅 `GEN0`），观察 `gpe6F`；若不停，查 E16/其他源。
- T4d（可选）：只加 `CAGS(0x000E0004)`，观察；区分 stale/persistent。
**预期**：T4a 读回 `0x10010`；T4b 读回 `0x10000`；T4c `gpe6F` ≤1/s；T4d 若 stale 则停、persistent 不停。
**反证**：T4a 读回变化 → RW1C/锁；T4b 读回仍 `0x10010` → 锁/写失败；T4c 仍高 → 第二源/E16；
T4d 仍高 → persistent，CAGS-only 无效。
**风险**：写/锁/wake 丢失/E16 风暴；必须单独授权、完整备份、USB 测试 ESP、回滚演练。
**回滚**：重启让 BIOS 恢复；删除 SSDT；恢复完整 ESP；C 基线。

---

## 5. B1 GO/NO-GO

### 5.1 结论

# **NO-GO**

**当前不允许任何 B1 写**，包括：
- `GEN0(0x000E0004)`；
- `CAGS(0x000E0004)`；
- T4a 的“no-op write” `0x00010010`（它仍是硬件写）；
- T4b/T4c/T4d；
- 任何经 `/dev/mem`、ACPI OperationRegion、`devmem`、`setpci`、`outb` 的写。

理由不是“B1 一定错”，而是“B1 的安全/因果/回退证据不足”，且本轮 brief 明确禁止硬件写。
即使单独授权，以下阻断项未关闭前也不应写。

### 5.2 阻断项（按优先级）

1. **因果未闭合**：`MISCCFG`、PCH `0x6F STS/EN` 未读；没有清 GEN 后 `gpe6F` 停止的观测。
2. **E16 未定性**：`GEN bit16=1`、`STS=0`、`HOSTSW=0`、`PADCFG/PAD_OWN` 未读；B1a 会把它变成活源。
3. **GEN 写语义/锁未证**：无 OEM AML 写者；`PADCFGLOCK` 未读；RW1C 风险。
4. **S3/重启持久性未证**：GEN 可能被固件重写；无 `_WAK` hook。
5. **macOS 解释器差异**：所有 auto-enable/dispatch 证据来自 Linux ACPICA；B1 可能永不执行或行为不同。
6. **失败无回退**：wrapper 写失败后 0x6F 仍使能，风暴继续；不会自动回 C。
7. **单样本/单方法**：六个 pad 值未做多方法/REVID/PADBAR 对照；手动全 1 未解释。
8. **备份缺口**：只有 `OC/`，没有 `EFI/BOOT`；USB 测试 ESP/回滚演练未完成。
9. **功能/唤醒影响未知**：板级网络 L3；不能接受“无影响”。
10. **无明确授权**：brief 禁止；用户未对 `GPI_GPE_EN bit4` 写给出具体授权。

### 5.3 什么条件下可以重新评估（不是自动 GO）

全部满足才进入“可请求授权”：
- H2-1 PASS：REVID/PADBAR/OSYS 正常；多方法一致；手动全 1 解释。
- H2-2 PASS：E4 唯一；E16 定性；PADCFGLOCK 记录；GPI_IS/IE 排除。
- H2-3 PASS：确认 persistent high（若 latch，CAGS-only 先评估；B1 不必要）。
- H2-4 PASS：MISCCFG=2/3/5；PCH 0x6F 与 GPIO STS&GEN 同步。
- H2-5：无设备依赖，或用户明确接受 wake 损失。
- H2-6 PASS：无 ACPI/dynamic/SANV 消费者；正确 0x8C parser 无 324。
- macOS T2b：wrapper without GEN0 能复现风暴；`_L6F` 被执行；0x6F auto-enable 成立；
  否则 B1 需要 `_WAK`/`_INI` hook 或保持 C。
- T4a/T4b：GEN RW/未锁；bit4 清、bit16 留。
- T3：S3/重启持久性；需要 `_WAK` 则另行设计。
- 完整 ESP 备份（含 `EFI/BOOT`）+ USB 测试 ESP + 回滚演练。
- E16 取舍书面化：B1a/B1b/B1c/B1d；未定不装。
- 用户对精确写（`GPI_GPE_EN @0xFD6A016C bit4`）单独授权。

### 5.4 如果未来 GO，选哪个变体

- **B1d（保持 C）**：当前唯一推荐；无 E16 风险。
- **B1b（清 bit4+bit16）**：仅在 E16 被证明未使用/非 wake 后；会丢 E16 wake。
- **B1c（清 bit4 + E16 handler）**：需要 E16 owner；当前未知。
- **B1a（只清 bit4、保留 bit16）**：**不推荐**；E16 是活源。
- **旧 `GEN0(PSW2)`**：**永不安装**；no-op，且语义指向 RP08/读卡器 wake。

---

## 6. L1/L2/L3/L4 账本

### 6.1 L1 观测（文件/寄存器/URL 直接可复现）

- E3b 六个 pad 值：`PADCFG0=0x00080102`、`PADCFG1=0x30`、`STS=0x14`、`GEN=0x10010`、
  `HOSTSW=0x2080`、`PAD_OWN=0`（`e3b-pad/e3b.txt:77-84`）。
- GNVS 七字段值：`GFPS=0`、`GFPI=0x090E0003`、`WBBR=0x090B000A`、`GBTK=0x09000004`、
  `GBTI=0`、`GPDI=0x09000014`、`GPLI=0x090E0011`（`e3b-gnvs/e3b.txt:44-51`）。
- GNVS whole scan 0 hit；PINR 0/30（`e3b-gnvs/e3b.txt:73,75`）。
- E3 全组扫描：g0/g7/g11 status-only；g14 bit2 status-only、bit4 candidate、bit16 gen-only
  （`gpe-results/A-inserted/e3.txt:60-75`）。
- `GPCL[14]`、`GGPE`、`CAGS`、`ISME`、`_L6F` 行号（`DSDT.dsl:10097-10106,10431-10464,
  10791-10818,10820-10848,28729-28770`）；`AL6F`（`SSDT-5.dsl:2905-2946`）。
- FACP GPE0 `0x1860/0x20`、SCI 9（`FACP-1.dsl:27,39-45,147-150`）。
- EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`、`GPP_E_PADCFG_OFFSET 0xA70`、
  `GPI_GPE_STS/EN 0x14C/0x16C`、`HOSTSW 0xBC`、`PAD_OWN 0x40`、`PADCFGLOCK 0x98/0x9C`。
- coreboot `PAD_CFG_BASE 0x700`；`GPP_E4_IRQ 0x30`；`PAD_CFG1_IRQ_MASK 0xff`；
  `PAD_CFG_OWN_GPIO_DRIVER 1<<4` 是软件表位；`gpio_configure_owner` 用 bit4 决定 HOSTSW。
- Linux `PADBAR 0x00c`、`PADOWN_BITS 4`、`intel_pad_owned_by_host` 读 PAD_OWN、
  `intel_pad_acpi_mode` 读 HOSTSW、`intel_gpio_request_enable` 只查 PAD_OWN、
  `intel_gpio_irq_type` 查 ACPI 模式。
- ACPICA `AML_RESOURCE_GPIO` 是 GpioInt/GpioIo 共用 descriptor，tag 0x8C，ConnectionType
  0=Int/1=Io；0x8D=PinFunction；0x8E=SerialBus。
- 手动全 1 不是合法 `PADCFG0`（B2 §5.5）；strict devmem 返回 `-EPERM`（Linux `mem.c`）。

### 6.2 L2 高置信推断

- g14p4 是当前 DSDT 声明组中唯一 `STS&GEN=1` 的非 direct 候选。
- `0x6F` 是共享 2-tier 主 GPE；group14/dword0 不在 `(GEI,GED)` 直接表 → `GGPE` 返回 0x6F。
- `_L6F/AL6F` 对 g14p4 无清路径；`CAGS` 只清 STS；`ISME` 只读。
- `HOSTSW_OWN=0` + `PAD_OWN=0` → host 域 + ACPI 模式 + level SCI 输入。
- 352/s 是 ACPICA/workqueue 软件环，不是硬件信号频率。
- 手动全 1 不可能由读方法本身/strict devmem/宽度/缓存/脚本伪造解释。
- `PADBAR` 寄存器应为 0x700；`GPCL[14][2]=0xA70` 是组偏移，不是 PADBAR。
- E16 是第二个 `GEN=1` 的 orphan，当前 `STS=0`；B1 会把它变成潜在活源。
- C2 的 0x8E descriptor 是 SerialBus，不是 GpioInt；0x8C 才是 GPIO descriptor。

### 6.3 L3 假设（未证明）

- g14p4 当前持续高（vs 一次性 latch）。
- g14p4 是 0x6F 的当前源（硬件路由/因果未直接观测）。
- `MISCCFG` 与 `GEI/GED` 一致。
- 板级网络是某个未描述的可选设备/strap/NC；具体是哪个设备未知。
- `GEN bit4` 的写入者是 BIOS/FSP/ME/SMM 中的哪一个。
- S3/重启后 GEN 是否被重写；wrapper 是否能及时清。
- macOS 是否 auto-enable 0x6F / 执行 `_L6F`。
- E16 的用途/未来是否断言。
- 手动全 1 的确切成因（dd skip/P2SB/错地址/错 boot/工具）。
- 第二个未声明 2-tier 源是否存在。

### 6.4 L4 已排除/不支持

- `SATA_DEVSLP_0` native 功能正在工作（PMODE=0；无 SATA controller）。
- `PSW2` 是当前源（`STS/GEN=0`；`GPP_F_4`）。
- SD 卡插入状态是稳态源（E2 拔卡不变；只排除卡状态，不排除 reader 控制器）。
- strict devmem 导致全 1；宽度/端序/缓存导致全 1；脚本伪造。
- `0xFFFFFFFF` 是合法/合理的 `PADCFG0`。
- `PAD_OWN=0` 单独证明 ACPI 归属（它是 host 域；ACPI 由 HOSTSW=0 证明）。
- “没有驱动能认领”作为绝对陈述（Linux request_enable 只查 PAD_OWN；普通 GPIO request 可通过）。
- “无 ACPI 引用 ⇒ 无运行时消费者”作为等价陈述。
- “352/s 是硬件信号频率”。
- “EN=0 表示 GPE 未使能”。
- “E3 A/B/C 是三次独立验证”。
- “`GEN0(0x000E0004)` 已证明安全/有效”。
- “旧 `GEN0(PSW2)` 是修复”（no-op）。

---

## 7. 引用（访问日期 2026-11-28）

### 7.1 本地文件

| 文件 | 用途/行号 |
|---|---|
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | 77–84：六个 pad 值；41–51：PNVA/GNVS；69–75：0 hit/PINR |
| `.../e3b-pad/e3b.json` | `padcfg.*`、`iomem.checks.gpp_e_4`、`addresses` |
| `.../e3b-gnvs/e3b.txt` | 44–51：GNVS 字段；73/75：0 hit/PINR |
| `.../raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt` | 20–32：SANV；60–75：全组扫描；125：候选 |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `GPCL[14]` 10097–10106；`GGPE` 10431–10464；`CAGS` 10791–10818；`ISME` 10820–10848；`_L6F` 28729–28770；`GPI0._CRS` 22288–22295；`GPDI` 63549；`GFPI` 64966；`GBTK/GBTI` 56036 |
| `.../SSDT-5.dsl` | `AL6F` 2905–2946 |
| `.../FACP-1.dsl` | 27：SCI 9；39–45：GPE0 0x1860/0x20；147–150：GAS |
| `E3B-INVESTIGATION/agents/A2-register-decode-audit.md` | 18：PADCFG1 解码；120：PAD_OWN 4-bit；226–229：PADBAR 说法；402：strict devmem 说法 |
| `.../B2-data-reliability-audit.md` | 22–26：结论；311：PADBAR 0x700；445–451：全 1 分析；489–499：dd skip；898–905：失败判据 |
| `.../C2-acpi-reference-trace.md` | 12–32：文本层；161–175：descriptor 说法；551–559：结论层级；561–576：缺口 |
| `.../D2-physical-identity.md` | 42–43：PAD_OWN 标签；292：PAD_OWN=ACPI；734–739：与旧报告差异 |
| `.../F2-bios-root-cause.md` | 26–28：ownership 说法；429–433：request_enable 说法；563–574：Windows 驱动 |
| `.../G2-repair-design.md` | 21–26：B1 风险；226–260：GEN0 公式；274–302：E16；365–373：收益/风险；546–551：当前判定 |
| `.../E3b-causal-chain-audit.md` | 16–22：结论；32–47：level/latch；357–372：A/B；489–490：判断；1021–1027：一句话 |
| `.../G-redteam.md` | 20–29：逐条审计；31–42：替代假设；56–63：不确定项 |
| `E3B-INVESTIGATION/14-NEXT-EXPERIMENT-PLAN.md` | 99–109：判读表 |

### 7.2 公开源码/文档

| 来源 | 关键内容 |
|---|---|
| coreboot TGL `gpio_defs.h`（`src/soc/intel/tigerlake/include/soc/gpio_defs.h`） | `PAD_CFG_BASE 0x700`；`GPP_E4_IRQ 0x30`；`GPI_GPE_STS_0 0x140`、`GPI_GPE_EN_0 0x160` |
| coreboot common `gpio_defs.h` | `PAD_CFG0_TX_STATE_BIT 0`、`RX_STATE_BIT 1`；`PAD_CFG0_MODE_SHIFT 10`、3-bit（无 4BIT config）；`PAD_CFG1_IRQ_MASK 0xff`；`PAD_CFG1_PULL_MASK 0xf<<10`；`PAD_CFG_OWN_GPIO_DRIVER 1<<4`（软件表位） |
| coreboot `gpio.c` | `gpio_configure_owner()` 142–176；`PAD_DW1_MASK` 37–45；`gpi_enable_gpe()` 178+；`MISCCFG` 50–55/887–899 |
| Linux `pinctrl-intel.c` | `PADBAR 0x00c`；`PADOWN_BITS 4`；`intel_pad_owned_by_host` 196–225；`intel_pad_acpi_mode` 227+；`intel_gpio_request_enable` 544–556；`intel_gpio_irq_type` 1212–1220；`PADBAR` read 1661–1664 |
| Linux `pinctrl-tigerlake.c` | `TGL_LP_PAD_OWN 0x020`、`TGL_LP_HOSTSW_OWN 0x0b0`；GPP_E 275–280；pin 230 `SATA_DEVSLP_0`；`INTEL_GPP(3,226,250,320)` 378 |
| EDK2 TGL `GpioRegs.h`（mail-archive msg27240） | `B_GPIO_PCR_PAD_MODE BIT12\|BIT11\|BIT10`；`B_GPIO_PCR_INTSEL 0x7F`；`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`；`GPP_E_PADCFG_OFFSET 0xA70`；`GPP_E_HOSTSW_OWN 0xBC`；`GPP_E_PAD_OWN 0x40`；`GPP_E_GPI_GPE_STS 0x014C`；`GPP_E_GPI_GPE_EN 0x016C`；`GPP_E_PADCFGLOCK 0x98/0x9C` |
| ACPICA `source/include/amlresrc.h` | 389–421：GpioInt/GpioIo 共用 descriptor；`ConnectionType` 0=Int、1=Io |
| ACPICA `source/components/resources/rsinfo.c` | 102–104：0x0C=GPIO、0x0D=PinFunction、0x0E=SerialBus |
| coreboot TGL `pmc.asl`（`https://review.coreboot.org/c/coreboot/+/45301/1/src/soc/intel/tigerlake/acpi/pmc.asl`） | `GPE0_STS_127_96` bit15 `GPIO_TIER_2`；`0x6F=96+15`（E3b-causal §3.6 引用） |
| Linux `drivers/char/mem.c` | `read_mem()`/`mmap_mem_prepare()` 返回 `-EPERM`，不返回全 1 |

---

## 8. 一句话给主会话

**机制是 L2，主张是 L3：g14p4 是当前 DSDT 声明组中的唯一 `STS&GEN` 候选，`_L6F/AL6F` 不覆盖它，
这与 352/s 的软件环一致；但 `MISCCFG`、PCH `0x6F` 的 STS/EN、level-vs-latch、E4→0x6F 的因果
都没有闭合。“无 ACPI 引用”不等于“无运行时消费者”；“ACPI-owned”不等于“没有驱动能认领”；
B1 的地址/bit 是精确的，但安全性、E16、S3、macOS 解释器、失败回退都不成立。当前 B1 写：NO-GO；
先做 H2-1/H2-2/H2-3/H2-4/H2-6 的只读实验。**
