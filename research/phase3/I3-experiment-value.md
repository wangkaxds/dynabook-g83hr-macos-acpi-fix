# I3 — E3b-2 实验价值/成本评审与更优路线

> **ERRATA (2026-11-29):** statements below that call patch #20 "dead code" are
> **superseded**. #20 is dead only for the four `_PRW` renamed by #16–#19; other
> `PPRW` consumers still call `GGPE`, so #20 still affects them. See
> `errata/ERRATA-20261129.md` E-4.

> **只读评审**。本报告没有打开 `/dev/mem`、`/dev/port`，没有读写任何硬件寄存器，没有执行
> `e3b2_readonly_probe.py` 或任何写/挂起操作，没有修改 EFI/config/SSDT/BIOS/EC，没有重启。
> 只做了本地文件阅读、公开源码/资料核对、以及对脚本与计划文档的逐项对照。
> 唯一写入是本文件。
>
> **输入**：`phase3/PHASE3-BRIEF.md`、`13-E3B-COMPREHENSIVE-AUDIT.md`、
> `14-NEXT-EXPERIMENT-PLAN.md`、`E3B2-LINUX-HANDOFF.md`、
> `scripts/e3b2_readonly_probe.py`（SHA256 `e9271d38…`）、`agents/H2-redteam.md`、
> `agents/F-e3b2-script-audit-v2.md`；并交叉核对 `raw-data/e3b-20261128-102154/`、
> `raw-data/e2e3-20261128-082059/`、`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`、
> 稳定 config `Backups/stable-hardmask-20261127-1938/OC/config.plist`。
> 公开来源访问日期均为 **2026-11-28**。
>
> **证据等级**：**L1** 直接观测（文件/行号/URL/字节）；**L2** 多源高置信；
> **L3** 假设（给出反证）；**L4** 已排除（给出测试）。

---

## 0. 结论（先看这里）

**不建议把 E3b-2 当作默认的下一步。** 理由不是它危险（它是只读的，F v2 已判 YES），
而是**它的信息增益与当前决策不匹配**：

1. **C 的实际代价很可能已经是零。** 0x6F 的四个已知消费者 `PSWP/WLWK/WWKP/PSW2`
   （RP05/RP03/RP04/RP08）在 E3 中全部 `ISME=0`，且当前 macOS config 已把
   `_PRW→XPRW`（#16–#19），`CPRT=0`；C（`_L6F→XL6F`）屏蔽的是一个 macOS 当前
   没有使用的 GPE。**B1 的收益是理论上的，除非用户明确要恢复某个 0x6F wake。**
   这是本评审最重要的决策论发现：先问“C 有没有造成任何实际损失”，再决定是否值得
   为 B1 做任何实验。
2. **E3b-2 的脚本与 14 号计划不一致。** 14 号计划声称覆盖 `MISCCFG`、`PCH GPE0`、
   `REVID/PADBAR`、`PADCFGLOCK`、`GPI_IS/IE`、正确的 ACPI `0x8C` parser、`PINR/GNUM`、
   `SANV`；**脚本实际只覆盖 GPP_E 25-pad sweep、GPE dword0、method comparison、
   pinctrl/debugfs/IRQ/dmesg 捕获、20 Hz 采样**。脚本里没有 `MISCCFG`、`PADCFGLOCK`、
   `REVID`、`PADBAR`、`GPI_IS/IE`、`/dev/port`、`0x8C`、`SANV`（`grep` 全无命中）。
   所以“跑 E3b-2 = 关闭 T1”是错的；它只关闭 T1 的一部分。
3. **只读实验无法闭合因果。** `gpe6F` 计数 + GPIO `STS&GEN` + 声明组内无第二源，
   只能给出“E4 仍是唯一候选”的收敛证据；要证明“清 E4 的 GEN 后 0x6F 停”，
   必须做一次写实验。该写实验当前 NO-GO。因此 E3b-2 的最好结果也只是**排除坏情况**，
   不是**证明 B1 可用**。
4. **物理网络名只能靠公开数据/目视，不能靠 Linux 寄存器采样。** boardview/schematic、
   同型机 ACPI、Windows 驱动、BIOS 字符串、以及“clickpad 上有没有指纹 sensor”的目视，
   才是回答“它到底连到什么”的路线。Linux 只能回答“它是不是活的、有没有消费者”。
5. **最高信息增益/最低风险的顺序**：
   **Stage 0 零成本**（用户访谈 + 目视 + 手动读命令取证 + macOS 运行时日志）
   → **Stage 1 公开数据**（B3 boardview / C3 同型 ACPI / D3 Windows 驱动 /
   E3 BIOS 字符串 / G3 公开案例 / F3 pinmap）
   → **Stage 2 一次合并的只读 Linux boot**（仅当 Stage 0/1 仍不能决定，且用户仍想要
   B1/精准修复；用已审计脚本 + 少量只读 `devmem` 控制读）
   → **Stage 3 推迟**（S3、GEN 写语义、B1）。
6. **C 仍是基线；B1 仍 NO-GO。** 本评审不改变 13 号报告的 B1 阻断项；它只是指出
   “在 C 代价为零的前提下，B1 的优先级应下降”。

**一句话**：先用零成本手段问清楚“C 有没有害”和“E4 连到什么”；只有在答案仍指向
“必须精准修复”时，才做一次合并的只读 Linux boot，而不是按 6 个 phase 逐项重跑。

---

## 1. 事实基线（本评审依赖的已确认事实）

### 1.1 已确认（L1/L2）

| 事实 | 来源 |
|---|---|
| GPP_E_4 = group 14 / pin 4 / GPIO 324 / Linux pin 230；`PADCFG0=0x00080102`（GPIO input, level, SCI, RX=1）、`PADCFG1=0x30`（INTSEL 48, no pull）、`STS=0x14`、`GEN=0x10010`、`HOSTSW_OWN=0x2080`（bit4=0 ACPI）、`PAD_OWN=0`（host 域） | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:77-84`；A2/B2 |
| 在 E3 的 18 个 DSDT 声明组、dword0、单快照内，只有 g14p4 同时 `STS=1 & GEN=1`；E2 `STS=1/GEN=0`；E16 `GEN=1/STS=0` | `raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt:60-75` |
| `0x6F` 是 2-tier GPIO master；`_L6F/AL6F` 不处理 g14p4；`CPRT=0`；四个 AL6F pad `ISME=0` | DSDT `GGPE` 10431–10464、`ISME` 10820–10848、`_L6F` 28729–28770；SSDT-5 `AL6F` 2905–2946；E3 raw |
| 352/s 是 OS/ACPICA 派发环，不是硬件频率；374 个 1 Hz 样本 `STS enabled` 91.2%、`EN/STS` 5.1%、`STS disabled` 3.7%、`EN=1/STS=0` 0% | 13 §6；E3b-causal §4 |
| 当前 macOS 基线：`_L6F→XL6F`（#21）、RP03/04/05/08 `_PRW→XPRW`（#16–#19）、`GGPE 0x6F→0x69`（#20，`_PRW` 改名后为死代码）；`SSDT-G83-GPEMASK`、`L6FHPME`、`L6FMASK` 均 `Enabled=false` | `Backups/stable-hardmask-20261127-1938/OC/config.plist`（`_PRW` patch 730/772/814/856 行；`_L6F` patch 937 行；`Enabled=false` 的 SSDT 80–110 行） |
| 脚本 `e9271d38…` 硬件只读；`/dev/mem` `O_RDONLY`、mmap `PROT_READ`、`pread`；`--plan-only` 在打开 `/dev/mem` 前返回 | F v2 §0/§2；脚本 L122/L146-148/L158/L524-530 |
| 脚本**不包含** `MISCCFG`、`PADCFGLOCK`、`REVID`、`PADBAR`、`GPI_IS/IE`、`/dev/port`、ACPI `0x8C` parser、`SANV` | `grep` 脚本全无命中（本评审 L1） |
| 已知 G83/HS Hackintosh repo 只有 EFI/OC 与自建 SSDT，**没有 OEM DSDT/SSDT dump** | GitHub tree `xiananliu/g83-11gen-hackintosh-tahoe-efi`（343 项，`docs/acpi` 仅两个自建 SSDT；访问 2026-11-28） |

### 1.2 关键未决问题（按决策相关性排序）

| ID | 未知 | 当前等级 | 影响 |
|---|---|---|---|
| U1 | C 是否造成任何实际损失（wake/设备/稳定性） | 未问用户；config 证据偏向“零” | **决定是否值得做 B1/E3b-2** |
| U2 | E16 是活功能/wake，还是同型孤儿 | L3 | B1a 安全性 |
| U3 | 是否有运行时 driver/ACPI/SMM consumer | L3（静态表已查，运行时未查） | B1 安全性 |
| U4 | pad 是持续高、一次性 latch、还是 floating/脉冲 | L3 | CAGS-only vs GEN0 vs root pull |
| U5 | E4 是否真是 0x6F 的当前源 | L2/L3（收敛证据，无写实验） | B1 精准性 |
| U6 | GEN 是否可写/被锁、是否 RW1C | L3（未做 no-op 写） | B1 可行性 |
| U7 | macOS 是否 auto-enable 0x6F、是否执行 `_L6F` wrapper | L3（Linux ACPICA 不可外推） | B1 可部署性 |
| U8 | 板级物理网络名 | L3（无 boardview） | 根因/根修 |
| U9 | S3/重启后 GEN 是否被固件重写 | L3 | B1 持久性 |
| U10 | 手动 `0xFFFFFFFF` 的确切成因 | L3（最可能是 dd skip 单位/错地址/错 boot） | 仅影响写前信任 |

---

## 2. 决策表（7 问逐项）

> 说明：**“决定改变”** 指该结果是否改变“继续 C / 设计 B1 / 做根修”的选择；
> **“只读可答”** 指不写硬件、不挂起、不装 SSDT 能否回答；
> **“Linux?”** 指是否必须进入 Linux（macOS 无 raw MMIO/debugfs）。

### 2.1 E3b-2 软件检查

| ID | 检查 | 1. 解决的未知 | 2. 可能结果 | 3. 结果如何改变决定 | 4. 更便宜的替代 | 5. 可合并 | 6. 必须 Linux? | 7. 只读可答? | 结论 |
|---|---|---|---|---|---|---|---|---|---|
| M1 | **E16 定性**（sweep 已覆盖 PADCFG0/1、HOSTSW、PAD_OWN；dword0 含 bit16） | U2：E16 是活功能还是孤儿 | (a) GPIO input/no pull/无 SCI、STS=0/GEN=1；(b) native ISH/SCI/活 wake；(c) output/strap | (a) 同型孤儿 → B1a 留下潜在源，C 更稳；(b) 活功能 → B1a/B1b 都不能做；(c) 非 wake → B1a 风险降低 | 无（E16 的 PADCFG 只能运行时读；公开 RVP 表只能给默认值） | 与 M2/M3/M4 同一次脚本 run | 是 | 是 | **高价值、低成本；现有脚本已覆盖，保留** |
| M2 | **全 GPP_E sweep + 声明组第二源复查** | U5：是否有第二个 `STS&GEN` 源 | (a) 只有 E4；(b) 另一 pad `STS&GEN`；(c) E16 STS=1 | (a) 支持 E4 唯一候选；(b) B1a 不足，先定性新源；(c) 第二活源，B1a 危险 | E3 已做过 18 组一次；重复只测时间稳定性，可用旧 E3 数据替代一部分 | 与 M1/M3/M4 合并 | 是 | 是 | **中高；脚本覆盖 GPP_E，但不覆盖其他组；是否重扫全组取决于是否要 B1** |
| M3 | **运行时消费者**（pinctrl pins/mux/conf、debug_gpio、/proc/interrupts、dmesg、gpioinfo） | U3：是否有 driver 认领 pin 324 | (a) 无 consumer/UNCLAIMED；(b) 某 driver claim；(c) GPIO IRQ 在用 | (a) 支持 orphan；(b) B1 可能破坏活设备，停；(c) 重新评估 IRQ 路径 | macOS `ioreg`/`log` 可做弱替代，但看不到 raw pin ownership | 与 M1/M2/M4 合并 | 是 | 是 | **高价值、低成本；现有脚本已覆盖，保留** |
| M4 | **level vs latch**（20 Hz × 20–30 s：RX/STS/GEN/gpe6F/gpe6E/sci） | U4：持续高/ latch / floating | (a) RX≈100% 1；(b) RX 多数 0、STS=1；(c) RX 随机翻转；(d) 仅某 phase 变 | (a) GEN0 必要；(b) CAGS-only 可能够；(c) floating，根修是 pull；(d) 活设备，wake 风险 | 无 raw 替代；但 20 Hz 已够区分 a/b/c，不必 10 kHz | 与 M1/M2/M3 合并 | 是 | 是 | **中高；现有脚本已覆盖；20 Hz 足够，暂不做 10 kHz** |
| M5 | **MISCCFG 直接路由**（0xFD6A0010） | U5 的一部分：E4 是否被 direct-route 到 0x6C/0x6D/0x6E | (a) 字段 = A/R/S（2/3/5），无 E；(b) 某字段对应 GPP_E（0xC/14）；(c) 其他不一致 | (a) E4 非 direct，0x6F 是架构 fallback，支持；(b) E4 是 direct，0x6F 因果链需重做，停 B1；(c) 固件表不一致，降级但不一定否定 | 公开 TGL datasheet 只给 reset 值；RVP GPIO 表可给“意图”，不能给本机运行时值 | 同 boot 一次 `devmem` 读 | 是 | 是 | **中价值、极低成本；脚本未覆盖，建议加一条只读 `devmem`；注意 H2 的语义说过强（见 §8 I-2）** |
| M6 | **PCH GPE0 0x6F STS/EN 原始读**（0x186D/0x187D，I/O port） | U5 的一部分：0x6F 当前是否真的 assert/enable | (a) STS=1/EN=1；(b) STS=0/EN=1（可能是 dispatch 窗口）；(c) EN=0（窗口）；(d) 矛盾 | (a) 一致；(b)(c) 单次读歧义，需同步采样；(d) 地址/窗口错 | `gpe6F` 计数已证明 detect 时 `STS&EN=1`；原始读的边际价值低 | 同 boot，但需 `/dev/port`，是新访问路径 | 是 | 是（需审计 `/dev/port`） | **低中；不是决策必需；若加，必须单独审计** |
| M7 | **REVID/PADBAR/GPCL 偏移** | 地址链是否可信 | (a) `REVID!=0xFFFFFFFF`、`PADBAR&0xFFFF==0x700`；(b) 不匹配 | (a) 六值基线可信；(b) 地址链需重算，所有 pad 解码作废 | 无（运行时值） | 同 boot 一次 `devmem` 读 | 是 | 是 | **中；写前必需，当前可不急；一行读很便宜** |
| M8 | **PADCFGLOCK/TX、GPI_IS/IE** | PADCFG 是否锁；GPIO IRQ 是否在用 | (a) lock=0、IS/IE=0；(b) lock bit=1；(c) IS/IE bit=1 | (a) 无锁、无 GPIO IRQ；(b) PADCFG 锁，但 GEN 未必受影响；(c) GPIO IRQ 路径在用，重新评估 | 无 | 同 boot 一次 `devmem` 读 | 是 | 是 | **低中；PADCFGLOCK 不直接回答 GEN 写语义；可读但别过度解读** |
| M9 | **method comparison**（mmap/pread/devmem/dd） | U10：手动全 1 的成因；六值是否 method-independent | (a) 全一致；(b) 某方法全 1/短读；(c) 全 1 复现 | (a) 基线可信，手动读是错地址/错 boot/工具；(b) 访问路径问题，写前解决；(c) 复现错误用法 | **先问用户要手动命令/history**；若是 `dd bs=4 skip=<addr>`，块单位错已解释，无需 boot | 同 boot；但可能零成本关闭 | 是（若命令未知） | 是 | **低（当前无写）；先做零成本取证** |
| M10 | **设备交互矩阵**（touchpad/fingerprint/USB-C/AC/SD） | U4/U8 的一部分：E4 是否随设备动作变 | (a) 全不变；(b) 某 phase 变 | (a) 支持静态/strap/absent，但不能命名；(b) 找到候选设备，wake 风险，B1 需 handler | **目视 clickpad 指纹 sensor**；同型机 ACPI 对比；已知设备 IRQ 已排除（GPDI=B20、GFPI=E3、GPLI=E17、PSW2=F4） | 同 boot，4×10 s；但期望值低 | 是 | 是 | **低；不要为它单独 boot；最多作为附带 phase** |
| M11 | **S3/重启持久性** | U9：GEN 是否被固件重写 | (a) resume 后 GEN=0x10010；(b) GEN=0；(c) S3 失败 | (a) B1 需 `_WAK` hook；(b) wrapper 可能持久；(c) confounder，停 | macOS `pmset` 日志可看 wake，但不能看 GEN；Linux S3 ≠ macOS S3 | 不能与只读 run 合并（挂起是状态改变） | 是（但外推有限） | 否（挂起不是严格只读） | **推迟；只在 B1 其他门都过后做** |
| M12 | **GEN 写语义 / B1** | U6/U5：GEN 是否 RW/锁/RW1C；清 bit4 是否停风暴 | (a) no-op 写回读 `0x10010`；(b) 锁/写失败；(c) 清 bit4 后 `gpe6F` 停；(d) 不停（第二源） | (a)(c) B1 可行；(b)(d) 停/回退 C | 无；这是唯一能闭合因果的实验 | 不能与只读合并 | 是 | **否（写）** | **NO-GO；单独授权、完整备份、回滚演练后再谈** |
| M13 | **10 kHz 高频采样** | U4 的精细结构：352 Hz 翻转 vs 恒定高 | (a) 恒定 1；(b) ~352 Hz 翻转；(c) 与 STS clear 相关 | (a) 持续高；(b) 真实周期信号，root cause 改写；(c) clear 导致重触发，影响 CAGS 设计 | 20 Hz 已够区分“持续高 vs latch vs 随机”；10 kHz 只增加细节，不改变 C/B1 决策 | 可与 M4 合并，但需新工具 | 是 | 是 | **低；暂不做；除非 M4 结果矛盾** |

### 2.2 公开数据 / 零硬件检查

| ID | 检查 | 1. 解决的未知 | 2. 可能结果 | 3. 结果如何改变决定 | 4. 成本/风险 | 5. 可合并 | 6. 必须 Linux? | 7. 只读可答? | 结论 |
|---|---|---|---|---|---|---|---|---|---|
| P1 | **PCR10N boardview/schematic** | U8：物理网络名/连接对象 | (a) 找到，E4 连到具名网络/器件；(b) 只有连接器级服务手册；(c) 无公开资料 | (a) 根因直接闭合，可评估根修；(b) 仍未知；(c) 仍未知 | 1–3 h 搜索；零硬件风险；**不买文档、不绕过访问控制** | 与 P2/P3 并行 | 否 | 是 | **最高价值但低概率；B3 先做** |
| P2 | **同型机 ACPI/GNVS 对比**（G83/HS、G83/HP、X30L-J、PCR10U 等） | U8/U2：E4 是否随 SKU/选件变化；GFPS 是否指向 E4 | (a) 某同型机 E4 配置不同/GFPS=E4；(b) 所有同型机相同；(c) 无 OEM dump | (a) 强支持“可选设备网络”，可能命名；(b) 支持“通用固件表未按 SKU 裁剪”；(c) 无结论 | 1–3 h；零硬件风险；已知 G83/HS repo **无 OEM dump**（L1） | 与 P1/P3 并行 | 否 | 是 | **高价值、中低概率；C3 重点** |
| P3 | **Windows 驱动包静态分析**（INF/ACPI/GPIO filter） | U3/U8：是否有 driver 引用 GPIO 324/GPP_E_4 | (a) 某 INF/DSM 引用 pin 324；(b) 无引用；(c) 只有 ACPI 间接引用 | (a) 消费者命名，B1 危险；(b) 弱负证据；(c) 与 C2 一致 | 1–2 h；只静态解析，不运行；零风险 | 与 P1/P2 并行 | 否 | 是 | **中价值；D3** |
| P4 | **BIOS 字符串/Setup 选项**（8.60/8.90 updater PE 的静态 strings；release notes） | 是否有禁用指纹/触摸/GPE 的 BIOS 选项 | (a) 找到相关 setup 字符串；(b) 无；(c) 只有 EC/风扇等无关 | (a) 可能零成本根修（改 BIOS 设置）；(b) 无；(c) 无 | 1 h；**不运行 updater、不 flashing**；零风险 | 与 P1/P2 并行 | 否 | 是 | **低中；E3；CAB 加密，别期待过高** |
| P5 | **用户访谈 + 目视** | U1/U8：C 是否有害；是否需要 0x6F wake；clickpad 是否有指纹 sensor；手动读命令 | (a) C 无损失、无 wake 需求 → C 终局；(b) 需要某 wake → B1/D 有价值；(c) 有指纹 sensor → 指纹辅助候选增强；(d) 无 sensor → 该候选减弱 | **直接改变整个计划的优先级** | 5–10 min；零风险 | 与 P6 一起 | 否 | 是 | **最高价值、零成本；Stage 0 第一项** |
| P6 | **macOS 运行时/wake 审计**（`ioreg`、`log show`、`pmset -g`、wake reason） | U1/U3：C 是否造成 wake 丢失/错误；是否有 GPIO consumer | (a) 无异常；(b) 某 wake 失效/报错；(c) 发现 GPIO/GPE consumer | (a) C 终局更有底；(b) 重新评估 C/B1；(c) 消费者线索 | 10–20 min；只读日志；零风险 | 与 P5 一起 | 否 | 是 | **中；Stage 0** |
| P7 | **物理测量/ donor board**（万用表/示波器/拆机） | U8：E4 实际电平/网络 | (a) 静态高/无连接；(b) 连到某器件；(c) 周期性信号 | 直接根因；但需要拆机/硬件访问 | 高成本/高风险；可能失去保修 | 不与软件合并 | 否 | 是（但非纯软件） | **不推荐现在做；仅作最后手段** |

---

## 3. 逐项评审（重点项的 7 问展开）

### 3.1 M1 — E16 定性：现有脚本已经覆盖，是最值得保留的检查

1. **未知**：E16 = GPP_E_16 = Linux pin 242 = `ISH_GP_7`；`GEN bit16=1`、`STS bit16=0`、
   `HOSTSW bit16=0`。它是第二个“已使能”的 pad，但用途/是否活 wake 未知。
2. **可能结果**：
   - (a) `PADCFG0` 是 GPIO input、no pull、无 SCI；`PAD_OWN=0`；`PADCFGLOCK` 未锁。
     → 同型孤儿，和 E4 一样是固件表未裁剪的产物。
   - (b) `PADCFG0` 是 native function（ISH/SCI/其他）、有 pull、或 `HOSTSW=1`。
     → E16 是活功能/活 wake。
   - (c) output/strap/NC。→ 非 wake。
3. **决定改变**：
   - (a) B1a（只清 E4 bit4）会留下一个潜在风暴源；C 更稳；若做 B1，至少要保留/处理 E16。
   - (b) B1a/B1b 都不能做（会破坏功能/wake）；C 也在屏蔽它，但 C 是现状。
   - (c) B1a 的“未来风暴”风险降低。
4. **更便宜的替代**：无。公开 RVP 表只能给默认值；E16 的运行时 `PADCFG` 只能读。
5. **可合并**：与 M2/M3/M4 同一次脚本 run；`sweep_group` 已经读 25 个 pad 的
   `PADCFG0/1`、`HOSTSW`、`PAD_OWN`；`read_gpe_words` dword0 含 bit16。
6. **必须 Linux？** 是。macOS 没有 raw MMIO/debugfs 视图。
7. **只读可答？** 是。脚本的 `sweep_group` 就是只读。

**结论**：这是 E3b-2 里**最值得保留**的检查。即使其他项都砍掉，E16 也应该跑。

### 3.2 M2 — 全 GPP_E sweep / 第二源：脚本覆盖 GPP_E，但不覆盖其他组

1. **未知**：是否有第二个 `STS&GEN=1` 的 pad（当前声明组内只有 E4；E16 是 GEN-only）。
2. **可能结果**：
   - (a) 25 个 GPP_E pad 只有 E4 `STS&GEN`；E16 仍 GEN-only；E2 仍 STS-only。
   - (b) 另一个 GPP_E pad `STS&GEN`。→ 第二源。
   - (c) E16 `STS=1`（在任何采样点）。→ 第二活源。
3. **决定改变**：
   - (a) 支持“E4 是当前唯一候选”；不改变 C/B1 的安全门，但增强信心。
   - (b)(c) B1a 不足；必须先定性新源；C 仍是安全基线。
4. **更便宜的替代**：E3 已经扫过 18 个 DSDT 声明组一次；如果只是要“当前 boot 是否仍只有
   E4”，现有脚本的 GPP_E sweep 足够。若要“所有组”，需要 E3 式全组扫描（脚本没有）。
5. **可合并**：与 M1/M3/M4 合并。
6. **必须 Linux？** 是。
7. **只读可答？** 是。

**结论**：**中高**。现有脚本只扫 GPP_E，不扫其他组；但 E3 已扫过 18 组，重复全组扫描的
边际价值不高。除非 M1/M4 出现异常，否则不必为“全组”单独加代码。

### 3.3 M3 — 运行时消费者：脚本已覆盖，且是 B1 安全的关键门

1. **未知**：是否有 Linux driver 认领 pin 324，或 ACPI/IRQ 路径在用它。
2. **可能结果**：
   - (a) `pinmux-pins` 显示 pin 230 UNCLAIMED/ACPI；`/sys/kernel/debug/gpio` 无 line 324
     consumer；`/proc/interrupts` 无 INT34C5 GPIO IRQ；`dmesg` 无 claim。
   - (b) 某 driver claim pin 324（普通 GPIO request 可以通过，因为 `PAD_OWN=0`；
     只有 IRQ 被 `intel_gpio_irq_type` 拒绝）。
   - (c) GPIO IRQ 在用（`GPI_IS/IE` bit4=1）。
3. **决定改变**：
   - (a) 支持 orphan；B1 的“无 owner”论据增强（但仍不是“不能有 owner”）。
   - (b) B1 可能破坏活设备；停，先定性 driver。
   - (c) 重新评估 IRQ 路径；B1 可能影响中断。
4. **更便宜的替代**：macOS `ioreg`/`log` 可以看部分 GPIO/GPE consumer，但看不到
   Linux pinctrl 的 raw ownership。弱替代。
5. **可合并**：与 M1/M2/M4 同一次 run；`capture_system` 已读 pinctrl/debug_gpio/IRQ/dmesg/gpioinfo。
6. **必须 Linux？** 是（要 pinctrl debugfs）。
7. **只读可答？** 是。

**结论**：**高价值、低成本**。这是 E3b-2 的第二根支柱。

### 3.4 M4 — level vs latch：20 Hz 足够，10 kHz 不值得

1. **未知**：pad 是持续高、一次性 latch、floating、还是某设备信号。
2. **可能结果**：
   - (a) RX≈100% 1 → 持续高；GEN0 必要；CAGS-only 不够。
   - (b) RX 多数 0、STS=1 → 一次性 latch；CAGS-only 可能够；GEN0 仍有效。
   - (c) RX 随机翻转 → floating；GEN0 抑制风暴，但真正根修是 pad pull/BIOS。
   - (d) RX 只在某 phase 变 → 活设备；B1 可能丢 wake。
3. **决定改变**：改变“首选精准修复”是 GEN0、CAGS-only、还是 root pull；不改变“C 是基线”。
4. **更便宜的替代**：无 raw 替代；但**20 Hz 已经足够**区分 a/b/c。10 kHz 只增加细节，
   不改变 C/B1 决策。
5. **可合并**：与 M1/M2/M3 合并；脚本 `sample` 默认 0.05 s（名义 20 Hz；每次还要读 3 个
   sysfs 计数，实际略低），20–30 s 约数百样本，足够判读。
6. **必须 Linux？** 是。
7. **只读可答？** 是。

**结论**：**中高**。保留现有 20 Hz 采样；**不要**为 10 kHz 新写工具，除非 M4 结果自相矛盾。

### 3.5 M5 — MISCCFG：值得一读，但 H2 的语义说过强

1. **未知**：GPP_E 是否被 `MISCCFG` 选为三个 direct GPE0 路由之一（0x6C/0x6D/0x6E）。
2. **可能结果**：
   - (a) 字段 = A/R/S 的 PMC group（2/3/5），无 E（0xC）→ E4 非 direct，0x6F 是架构 fallback。
   - (b) 某字段对应 GPP_E（coreboot/TGL-LP 编码 `0xC`；若硬件字段用 ACPI 索引则为 `14`）
     → E4 被 direct-route 到 0x6C/0x6D/0x6E；0x6F 不再是它的主要 GPE，当前因果链需重做。
   - (c) 其他不一致 → 固件 direct 表与 ACPI `GEI/GED` 不一致；E4 仍可能非 direct，但整体降级。
3. **决定改变**：
   - (a) 支持“E4→0x6F”；不证明，但不否定。
   - (b) **停 B1**；重新映射 GPE。
   - (c) 降级；先解释不一致。
4. **更便宜的替代**：公开 TGL datasheet 只给 reset 值；RVP GPIO 表可给“意图值”（F2 已查，
   RVP 无 E4 条目），但不能给本机运行时值。
5. **可合并**：同 boot 一次 `devmem 0xFD6A0010 32`，无需改脚本。
6. **必须 Linux？** 是。
7. **只读可答？** 是。

**重要更正（L2，基于 coreboot 源码）**：H2 说“`MISCCFG` 三个字段 = 2/3/5，与 `GEI` 一致；
如果不等，g14p4→0x6F 就降级”。这**过强**：
- coreboot `gpio_route_gpe(gpe0b,gpe0c,gpe0d)` 把 **三个 direct GPE0 路由**（ACPI GPE0b/c/d，
  即 0x6C/0x6D/0x6E）映射到 GPIO group；`MISCCFG` 字段是 **PMC group number**
  （TGL-LP：A=2、R=3、S=5、E=0xC），不是 ACPI `GPCL` 的组索引（GPP_E 在 DSDT 是 14）。
- 因此：
  - 期望值 `2/3/5` 对应 A/R/S 三个 direct 路由，数值上确实等于 `GEI=[2,3,5]`，但这是
    **PMC group 编号的巧合对齐**，不能把 `MISCCFG` 字段直接与 ACPI group 14 比较。
  - 真正的 falsifier 是：**某个字段对应 GPP_E**（coreboot/TGL-LP 编码 `0xC`；若该字段用
    ACPI 索引则是 `14`），说明 E4 被 direct-route 到 0x6C/0x6D/0x6E；0x6F 不再是它的
    主要 GPE，当前因果链需重做。
  - 如果字段只是与 `GEI` 不同但没有 0xC，E4 仍可能是非 direct；不能仅凭“≠2/3/5”就否定
    0x6F 链。
- 结论：`MISCCFG` 是一颗**便宜的 falsifier**，不是“因果闭合”的关键；不要把它当成
  E3b-2 的中心。

### 3.6 M6 — PCH GPE0 0x6F 原始读：单次读有歧义，边际价值低

1. **未知**：0x6F 的 PCH `STS/EN` 当前位。
2. **可能结果**：
   - (a) STS=1/EN=1 → 一致。
   - (b) STS=0/EN=1 → 可能是 ACPICA 刚清 STS 的 dispatch 窗口（91.2% 的样本是 STS enabled，
     但仍有 3.7% STS disabled / 5.1% EN+STS；单次读可能落在任何窗口）。
   - (c) EN=0 → dispatch 窗口，不能读成“未使能”。
   - (d) STS=1/EN=0 → 与计数增长矛盾，先查地址/窗口。
3. **决定改变**：单次读的 (b)(c) 不改变决定；只有 (d) 会提示地址/窗口错误。真正有用的是
   **同步高频采样** PCH STS/EN 与 GPIO STS/GEN，但那是更大的工具。
4. **更便宜的替代**：`/sys/firmware/acpi/interrupts/gpe6F` 计数增长已经证明“detect 瞬间
   STS&EN=1”；原始读只增加当前位，不增加因果信息。
5. **可合并**：同 boot，但需要 `/dev/port`（新路径）；不与现有脚本的 `/dev/mem` 保护共用。
6. **必须 Linux？** 是。
7. **只读可答？** 是，但 `/dev/port` 需要单独审计。

**结论**：**低中**。不是决策必需；如果加，必须作为独立审计项，不要混进“已审计脚本”。

### 3.7 M7/M8 — REVID/PADBAR/锁/IS/IE：便宜的控制读，但不是决策中心

1. **未知**：地址链是否可信；PADCFG 是否锁；GPIO IRQ 是否在用。
2. **可能结果**：
   - REVID=`0xFFFFFFFF` → community 不响应；六值不可用。
   - PADBAR `&0xFFFF != 0x700` → pad 块基址不对；`0xAB0` 需重算（注意 `0xA70` 是
     `GPCL[14][2]` 组偏移，不是 PADBAR）。
   - PADCFGLOCK bit4=1 → PADCFG 锁；**不必然锁 GEN**；不要把“PADCFG 锁”误读成“GEN 锁”。
   - GPI_IS/IE bit4=1 → GPIO IRQ 在用；重新评估。
3. **决定改变**：
   - 地址不匹配 → 所有 pad 结论降级；先修地址。
   - 锁/IRQ → 影响写前检查，不影响 C。
4. **更便宜的替代**：无（运行时值）。
5. **可合并**：同 boot 一组 `devmem` 读。
6. **必须 Linux？** 是。
7. **只读可答？** 是。

**结论**：**中/低中**。写前必需；当前可不急。一行读很便宜，可以顺手做。

### 3.8 M9 — method comparison：先问用户要命令，可能零成本关闭

1. **未知**：手动 `0xFFFFFFFF` 的成因；六值是否 method-independent。
2. **可能结果**：
   - (a) 所有方法一致 → 手动读是错地址/错 boot/工具；六值可信。
   - (b) 某方法全 1/短读 → 访问路径问题；写前解决。
   - (c) 复现全 1 → 解释错误用法（例如 `dd bs=4 skip=<address>` 的块单位错）。
3. **决定改变**：当前无写，**不改变 C/B1 决策**；只影响“六值是否可作为写前前提”。
4. **更便宜的替代**：**问用户要手动命令/shell history**。若是 `dd bs=4 skip=$((0xFD6A0AB0))`，
   块单位错（实际偏移 `0x3F5A82AC0`）已经解释（B2 §4.2 #1；H2 §2.7.2 #1）。零成本关闭。
5. **可合并**：同 boot；但可能根本不需要 boot。
6. **必须 Linux？** 仅在命令未知时。
7. **只读可答？** 是。

**结论**：**低（当前）**。先做零成本取证；不要把 method comparison 当作 E3b-2 的理由。

### 3.9 M10 — 设备交互矩阵：期望值低，不要为它单独 boot

1. **未知**：E4 是否随某设备动作变化。
2. **可能结果**：
   - (a) 全不变 → 支持静态/strap/absent；不能命名。
   - (b) 某 phase 变 → 候选设备；wake 风险；B1 需 handler。
3. **决定改变**：(b) 会改变 B1 安全评估；(a) 只是弱支持。
4. **更便宜的替代**：**目视 clickpad 指纹 sensor**（D2 §2.6/§5.3）；同型机 ACPI 对比；
   已知设备 IRQ 已排除（GPDI=B20、GFPI=E3、GPLI=E17、PSW2=F4、WBBR=C10）。
5. **可合并**：同 boot 4×10 s；但期望值低。
6. **必须 Linux？** 是（要 raw RX/STS）。
7. **只读可答？** 是。

**结论**：**低**。如果 boot，顺手做；不要为它单独设计一轮。

### 3.10 M11/M12 — S3 与写实验：明确推迟

- **S3**：只在 B1 其他门都过后才有意义；Linux S3 ≠ macOS S3；挂起有失败/EC 状态风险。
  当前不做。若未来做，需单独授权、人工在场、强制断电回滚。
- **写实验（T4a/T4b/T4c/T4d）**：这是**唯一**能闭合“E4→0x6F”因果的实验，但当前 NO-GO。
  需要：E16 定性、运行时 consumer 排除、GEN 写语义/锁、macOS T2b、S3 持久性、
  完整 ESP 备份（含 `EFI/BOOT`）、USB 测试 ESP、回滚演练、用户对精确写的单独授权。
  本评审不改变 13/H2 的 NO-GO。

### 3.11 M13 — 10 kHz 采样：信息增益低，成本高

- 20 Hz 已足够区分“持续高 / latch / 随机 / 某 phase 变”。
- 10 kHz 需要 C 或紧凑 Python 循环、CPU pin、避开 `kacpid`，还要新审计；它只能回答
  “是否有 352 Hz 翻转/与 clear 相关”，而这不会改变 C/B1 的当前决策。
- **结论：暂不做**。除非 M4 的 20 Hz 结果自相矛盾（例如 RX 既不是稳定 1 也不是稳定 0）。

---

## 4. 公开数据替代路线（按信息增益/风险排序）

### 4.1 P1 — boardview/schematic（最高价值，最低概率）

- **能回答**：E4 连到哪个网络/器件；是否有外部上拉、测试点、到连接器的走线。
- **现状**：D2 已查 G83 服务手册（S7），只有连接器级，没有 net 名；公开 PCR10N
  boardview 未发现（本评审的 `"PCR10N" boardview` 搜索无结果，L3“未找到”，不是“证明没有”）。
  并行 phase-3 的 **B3** 对 EN/JP/ZH/RU 做了独立检索，结论同样是：没有公开、可核实、
  与 PCR10N/A010D/FCRYSY2 对得上的 schematic/boardview，也没有来源点名 GPP_E_4；
  B3 把“不存在”标为 L3（`B3-schematic-boardview.md` §0/§9）。这与本评审的 P1
  “高价值、低概率”判断一致，但“没找到”不等于“不存在”。
- **成本/风险**：1–3 h 搜索；零硬件风险；**不买文档、不绕过访问控制**（brief §4）。
- **决定影响**：若找到，U8 从 L3→L1，可直接评估根修；若找不到，仍然未知。
- **建议**：B3 已完成公开检索（EN/JP/ZH/RU）；若还要继续，只值得查 B3 未覆盖的
  公开免费来源（新的 GitHub/论坛帖子），不要再花大量时间；不要把付费/邀请制来源
  作为计划依赖。

### 4.2 P2 — 同型机 ACPI/GNVS 对比（高价值，中低概率）

- **能回答**：E4 是否随 SKU/选件（指纹、触摸、LTE）变化；`GFPS` 是否在某同型机指向 E4；
  `PADCFG`/`GEN` 是否不同。
- **现状**：已知 G83/HS Hackintosh repo **没有 OEM DSDT/SSDT dump**（本评审 L1，GitHub tree
  343 项，`docs/acpi` 只有两个自建 SSDT）。其他 repo/论坛可能有 `origin` dump，但未确认。
- **成本/风险**：1–3 h；零硬件风险。
- **决定影响**：
  - 若某带指纹/触摸的同型机 E4 配置不同，或 `GFPS=0x090E0004` → 强支持“可选设备网络”，
    可能命名。
  - 若所有同型机相同 → 支持“通用固件表未按 SKU 裁剪”，但不命名。
- **B3 的身份补充（并行 phase-3，独立检索）**：G83/HR 在海外同型为 **Portege X30L-J**；
  服务板代码 **FCRYSY2**，但 `A010D/0001` 与 `FCRYSY2` 不是已证明的同一标识层
  （`B3-schematic-boardview.md` §2）。因此 C3 找同型 ACPI 时，X30L-J 可能比 G83/HS
  更值得查，但仍需证明板级对应。
- **建议**：C3 重点；同时找 G83/HR 带指纹/触摸的 DSDT；**不要把同型机当 identical board**
  （brief §4），只作对比。

### 4.3 P3 — Windows 驱动包（中价值，中概率）

- **能回答**：是否有 driver 的 INF/ACPI/GPIO filter 引用 pin 324/GPP_E_4。
- **现状**：D2 S19 的 G83/HS Windows driver scan 显示 `I2C HID Device` + touch screen/pad；
  没有直接 GPIO 324 引用。D3 可查 G83/HR 的指纹/触摸/System Driver 包。
- **成本/风险**：1–2 h；只静态解析 INF/PE，不运行；零风险。
- **决定影响**：
  - 若有引用 → 消费者命名，B1 危险。
  - 若无 → 弱负证据（driver 可能通过 ACPI 间接使用）。
- **建议**：D3；只下载公开驱动包，不执行安装器。

### 4.4 P4 — BIOS 字符串/Setup（低中价值，低成本）

- **能回答**：是否有禁用指纹/触摸/GPE 的 BIOS Setup 选项；8.60/8.90 是否有相关变更。
- **现状**：F2 已确认 8.60/8.90 updater 的 CAB 加密/不透明；8.90 release notes 只提
  USB-C LAN、关机功耗、EC 5.30，没有 GPIO/GPE/ACPI。不能从 CAB 取 DSDT。
- **成本/风险**：1 h；**不运行 updater、不 flashing**；零风险。
- **决定影响**：若找到 setup 选项 → 可能零成本根修；若没有 → 无。
- **建议**：E3 做静态 `strings`/PE 资源扫描；同时找 G83/HR BIOS Setup 菜单照片/手册。
  不要期待过高。

### 4.5 P5 — 用户访谈 + 目视（最高价值，零成本）

- **能回答**：
  1. C 是否造成任何实际损失（wake 丢失、设备不工作、稳定性）？→ U1。
  2. 是否需要一个 0x6F wake（SD 卡唤醒、PCIe 唤醒、USB-C/AC 唤醒）？→ 决定 C/B1 的价值。
  3. clickpad 上是否有指纹 sensor 区域/开孔？→ 指纹辅助候选的强弱（D2 §2.6/§5.3）。
  4. 手动 `/dev/mem` 读的**确切命令**是什么？→ U10 可能零成本关闭。
  5. BIOS Setup 菜单有哪些电源/指纹/触摸选项？→ P4 的补充。
- **成本/风险**：5–10 min；零风险。
- **决定影响**：**直接改变整个计划的优先级**。如果 C 无损失且不需要 0x6F wake，
  E3b-2/B1 的操作价值接近零；如果 C 造成实际损失，才值得做 Stage 2。
- **建议**：**Stage 0 第一项**。在跑任何 Linux 之前做。

### 4.6 P6 — macOS 运行时/wake 审计（中价值，零成本）

- **能回答**：C 是否造成 wake 丢失/错误；是否有 GPIO/GPE consumer；0x6F 是否在 wake 路径。
- **方法**：`ioreg -l`（GPIO/GPE 属性）、`log show --last 2h --predicate 'eventMessage CONTAINS
  "GPE" OR eventMessage CONTAINS "gpio"'`、`pmset -g assertions`、`pmset -g log`（wake reason）。
- **成本/风险**：10–20 min；只读日志；零风险。
- **决定影响**：若发现 C 造成问题 → 重新评估；若无 → C 终局更有底。
- **注意**：macOS 的 ACPI 日志有限，不能替代 Linux pinctrl；这是弱替代，不是强证据。

### 4.7 P7 — 物理测量/ donor board（不推荐现在做）

- 万用表/示波器测 E4 电平、拆机看走线、买同型 donor board：能直接回答 U8，但成本/风险高，
  可能失去保修，且需要板级技能。**仅作最后手段**；不在本阶段推荐。

---

## 5. 只读实验不能回答什么（必须诚实标注）

| 问题 | 为什么只读不能答 | 需要什么 |
|---|---|---|
| **E4 的物理网络名** | 寄存器只给电平/配置，不给 net 名 | boardview/schematic、同型机对比、物理测量 |
| **E4 是否真是 0x6F 的源（因果）** | 只读只能看 `STS&GEN` 与计数相关；不能证明“清它即停” | 一次受控写（GEN0 或 CAGS）+ 观察 `gpe6F`；当前 NO-GO |
| **GEN 是否可写/锁/RW1C** | 读不能证明写语义；`PADCFGLOCK` 只覆盖 PADCFG，不覆盖 GEN | T4a no-op 写/readback；写实验 |
| **macOS 是否 auto-enable 0x6F / 执行 wrapper** | Linux ACPICA 行为不能外推；macOS 解释器不同 | macOS T2b 测试（wrapper without GEN0） |
| **SMM/EC 是否直接驱动 E4** | OS 级只读采样看不到 SMM/EC 内部 | SMM/EC trace、固件分析 |
| **E16 未来是否会断言** | 只能看当前配置，不能预测未来 | 长期观测/设备使用场景 |
| **用户是否需要某个 0x6F wake** | 这是需求问题，不是测量问题 | 用户访谈 |
| **手动 `0xFFFFFFFF` 的确切成因** | 需要当时的命令/boot/工具上下文 | shell history/命令取证；method comparison 是 fallback |
| **8.90 是否修复** | 无 8.90 ACPI/SPI dump；CAB 加密 | 8.90 固件/ACPI dump；当前不可得 |

**关键结论**：E3b-2 的最好结果是“排除坏情况 + 增强收敛”，不是“证明 B1 可用”。
把 E3b-2 当成 B1 的充分条件是错误的。

---

## 6. 推荐路线（分阶段，决策优先）

### Stage 0 — 零成本信息闭合（先做，今天就能做）

1. **用户访谈**（P5）：
   - C 基线有没有造成任何实际问题？（wake 丢失、设备不工作、日志报错、稳定性）
   - 是否需要 SD 卡/PCIe/USB-C/AC 的 0x6F wake？
   - 手动 `/dev/mem` 读的确切命令是什么？
2. **目视**：clickpad 是否有指纹 sensor 区域/开孔？（D2 §2.6/§5.3）
3. **macOS 运行时**（P6）：`ioreg`、`log show`、`pmset -g log`，看 C 是否造成 wake 异常。
4. **BIOS Setup 菜单**：拍照/记录电源、指纹、触摸、GPIO 相关选项（不修改）。

**决策门 G0**：
- 若 **C 无实际损失，且不需要任何 0x6F wake** → **C 是终局**；E3b-2/B1 的操作价值接近零。
  仍可用 Stage 1 满足“物理网络”的知识目标，但不需要 Linux。
- 若 **C 造成损失，或用户需要某 0x6F wake** → 进入 Stage 1/2。

### Stage 1 — 公开数据（与 Stage 0 并行，零硬件风险）

按信息增益排序：
1. **B3 boardview/schematic**（P1）：最高价值，低概率。
2. **C3 同型机 ACPI/GNVS**（P2）：高价值，中低概率；注意 G83/HS repo 无 OEM dump。
3. **D3 Windows 驱动**（P3）：中价值，中概率。
4. **E3 BIOS 字符串/Setup**（P4）：低中价值，低成本。
5. **G3 公开案例**：低概率，零成本。
6. **F3 TGL-LP pinmap**：确认 NF1/alternate/reset，低决策影响。

**决策门 G1**：
- 若 **P1/P2 命名了物理网络** → 根因闭合；评估根修（仍可能需要写/BIOS，另议）。
- 若 **P3 找到 driver consumer** → B1 危险；保持 C 或设计 handler。
- 若 **P4 找到 BIOS 选项** → 可能零成本根修；先验证选项是否真的影响 GPE。
- 若 **都没有** → 进入 Stage 2（如果用户仍想要 B1/精准修复）；否则停在 C。

### Stage 2 — 一次合并的只读 Linux boot（条件触发）

**触发条件（全部满足）**：
- Stage 0/1 没有给出“C 足够”或“物理网络已命名”的结论；
- 用户明确仍想要 B1/精准修复，或想排除“活设备/第二源”；
- 用户接受一次 Linux boot 的时间与低风险；
- 脚本/命令的审计状态明确（Tier A 用已审计脚本；Tier B 先做 delta 审计）。

**不做**：S3、任何写、B1 安装、`--outdir /dev`、合盖、rfkill/sysfs 写、`modprobe -r`。

### Stage 3 — 推迟（只在 B1 其他门都过后）

- S3 持久性（M11）。
- GEN 写语义/T4a（M12）。
- macOS T2b（wrapper without GEN0）。
- 完整 ESP 备份、USB 测试 ESP、回滚演练。
- 用户对精确写的单独授权。

---

## 7. 一次合并 Linux boot 的设计（如果 Stage 2 触发）

### 7.1 触发与目标

**目标**：用一次 boot 回答“E16 是否活 / 是否有 runtime consumer / pad 是持续高还是 latch /
六值是否可信 / E4 是否 direct-routed”，而不是重跑 6 个 phase 的完整计划。

**不目标**：证明因果、证明 GEN 可写、证明 macOS 行为、命名物理网络。

### 7.2 Tier A — 不改脚本（推荐的最小方案）

使用已审计的 `e3b2_readonly_probe.py`（SHA256 `e9271d38…`），F v2 已判 YES：

1. SystemRescue（4 GB UDisk），`iomem=relaxed`，SD 卡插入。
2. 挂载 SD，复制脚本，`sha256sum` 必须等于 `e9271d38…`；不符则停。
3. `python3 e3b2_readonly_probe.py --plan-only --outdir <LINUX_OUT>/e3b2-plan`
   → DSDT `b97a49fa…`、`iomem=relaxed`、INT34C5 覆盖、六地址 OK；任一失败停。
4. `timeout 600 python3 e3b2_readonly_probe.py --seconds 30 --phase baseline \
   --outdir <LINUX_OUT>/e3b2-baseline`
   → full GPP_E sweep（含 E16 PADCFG/ownership）、GPE dword0、method comparison、
   pinctrl/debugfs/IRQ/dmesg/gpioinfo、30 s 20 Hz 采样。
5. **只读控制读**（不改脚本；每条都是 `devmem <addr> 32`，无 value 参数）：
   ```bash
   devmem 0xFD6A0000 32   # REVID; expect != 0xFFFFFFFF
   devmem 0xFD6A000C 32   # PADBAR; expect low16 == 0x0700
   devmem 0xFD6A0010 32   # MISCCFG; decode DW0/1/2 (bits 11:8/15:12/19:16)
   devmem 0xFD6A0098 32   # PADCFGLOCK (GPP_E); bit4; address per H2/EDK2, verify group offset
   devmem 0xFD6A009C 32   # PADCFGLOCKTX (GPP_E); bit4
   devmem 0xFD6A010C 32   # GPI_IS GPP_E (group index 3)
   devmem 0xFD6A012C 32   # GPI_IE GPP_E (group index 3)
   ```
   **前置**：先 `devmem --help` 确认为 busybox 兼容实现（第二参数是 width，不是 value）；
   不确定就跳过，或只用脚本的 method comparison。这些地址都在 `INT34C5:00`
   （`0xFD6A0000–0xFD6AFFFF`）窗口内；`--plan-only` 已确认该窗口覆盖目标地址。
   把输出 `tee` 到 `<LINUX_OUT>/controls.txt`。
6. **可选**：`/dev/port` 读 0x186D/0x187D（PCH GPE0 0x6F STS/EN）。这是**新访问路径**，
   需要单独的一行审计；不确定就跳过（`gpe6F` 计数已足够）。
   ```bash
   dd if=/dev/port bs=1 skip=$((0x186D)) count=1 2>/dev/null | od -An -tx1
   dd if=/dev/port bs=1 skip=$((0x187D)) count=1 2>/dev/null | od -An -tx1
   ```
7. **可选**：4×10 s 交互 phase（`--skip-methods --skip-sweep --skip-capture`）：
   touchpad、USB-C、AC、idle。期望值低；不做也不影响主决策。
8. 保存到 SD（`cp -a <LINUX_OUT>/e3b2-* "$DEST"/; sync; umount`），`poweroff`。

**Tier A 能回答**：E16、runtime consumer、level/latch、method、GPP_E sweep；
第 5 步的 `devmem` 还能回答 REVID/PADBAR/MISCCFG/PADCFGLOCK/GPI_IS/IE。
**Tier A 脚本本身不回答**：MISCCFG（需第 5 步手读）、PCH raw（需 `/dev/port`）、
全组第二源（只扫 GPP_E）、SANV/dynamic ACPI。

### 7.3 Tier B — delta 审计后（仅当 Tier A 不足）

如果需要“完整 T1”，对脚本做以下**只读**增量，并先交给独立审计（F v3）：

1. `read_ctrl()`：REVID 0x0、PADBAR 0xC、MISCCFG 0x10、PADCFGLOCK 0x98、
   PADCFGLOCKTX 0x9C、GPI_IS 0x10C、GPI_IE 0x12C；全部 `check_mmio` + `reader.u32`。
2. `read_pch_gpe0()`：`/dev/port` O_RDONLY + `os.pread(fd,1,0x186D/0x187D)`；
   fail-closed if unavailable；记录 raw byte。
3. `all_group_sweep()`：复用 `scripts/gpe_e3_probe.py` 的 18 组 STS/EN dword0 逻辑；
   只读，跳过 `STS offset=0xFFFF`；对非 INT34C5 的 community 地址，要求 `/proc/iomem`
   覆盖且非 System RAM（沿用 E3 的 guard，但不要用“MMIO assumption”宽松回退）。
4. `dynamic_tables()`：列出 `/sys/firmware/acpi/tables/dynamic/` 并 hash；只读。
5. `sanv_read()`：可选；需要 GNVS 指针解析；可复用 `e3b_gnvs_probe.py` 的只读逻辑；
   低优先，因为 E3 raw 已给 `CPRT=0/P0WK..P3WK=0`。
6. 证据完整性修复：`u32` 记录 mmap/pread 方法；`--outdir` 精确 `/dev` 一行修复；
   `dmesg`/`gpioinfo` timeout；`sample_summary.error_count`。

**审计重点**：任何新路径不得有 `pwrite`/`os.write`/`ioctl`/`setpci`/`outb`/`O_RDWR`/
`PROT_WRITE`/sysfs 写/EFI/ACPI 写；`/dev/port` 必须 O_RDONLY；`pread` 长度 1；
所有地址先 guard；结果只写 `--outdir`。审计通过后重算 SHA256，更新 handoff。

### 7.4 运行顺序与停止条件

**顺序**：plan-only → baseline（30 s）→ controls（devmem）→ 可选 /dev/port → 可选 phases
→ 保存/关机。

**停止条件**（任一命中即停，不再读）：
- DSDT hash 不符、`iomem=relaxed` 缺失、INT34C5 不覆盖六地址；
- 任一目标读回 `0xFFFFFFFF` 且第二方法不一致；
- driver claim pin 324、`HOSTSW_OWN` bit4=1、ACPI/AML consumer 出现；
- `RX` 随机翻转（先保存数据，不写）；
- 任何意外写路径/工具行为。

**时间/风险**：~15–20 min 用户时间；只读；SIGBUS/`dmesg` 挂起是主要运行时风险；
用 `timeout 600` 包住脚本；`<LINUX_OUT>/...` 输出；不用 `--outdir /dev`。

### 7.5 结果判读（决策门 G2）

| 观察 | 判读 | 下一步 |
|---|---|---|
| E16 = GPIO input/no pull/无 SCI、STS=0/GEN=1 | 同型孤儿 | B1a 留下潜在源；C 更稳；若做 B1，考虑 E16 处理 |
| E16 = native ISH/SCI/活 wake | 活功能/wake | 不做 B1a/B1b；保持 C 或设计 handler |
| pinctrl/IRQ 显示 driver claim pin 324 | 活 consumer | 停 B1；先定性 driver |
| `pinmux-pins` UNCLAIMED/ACPI、无 IRQ | orphan | 支持 B1 的安全论据（但不证明） |
| RX≈100% 1、`gpe6F`~352/s | 持续高 | GEN0 是唯一稳健精准修；CAGS-only 不够 |
| RX 多数 0、STS=1 | latch | CAGS-only 可能够；GEN0 可选 |
| RX 随机翻转 | floating | GEN0 抑制；根修是 pad pull/BIOS |
| RX 仅某 phase 变 | 活设备 | 不做 GEN0；handler/root fix |
| MISCCFG 字段含 0xC（GPP_E） | E4 direct-routed | **停 B1**；重映射 GPE |
| MISCCFG = 2/3/5、无 0xC | E4 非 direct | 支持 0x6F fallback；继续 |
| 另一 pad `STS&GEN=1` | 第二源 | B1a 不足；先定性 |
| method 全一致 | 基线可信 | 手动全 1 是错地址/错 boot/工具 |
| method 不一致 | 访问路径问题 | 写前解决；暂不写 |

**注意**：即使 G2 全部“支持”，B1 仍然需要 macOS T2b、GEN 写语义、S3、备份、授权；
**G2 不是 B1 的 GO**。

---

## 8. 对现有报告的更正/补充（本评审的增量发现）

| # | 发现 | 级别 | 影响 |
|---|---|---|---|
| I-1 | **E3b-2 脚本 ≠ 14 号计划**：脚本缺 `MISCCFG`、`PADCFGLOCK`、`REVID`、`PADBAR`、`GPI_IS/IE`、`/dev/port`、ACPI `0x8C` parser、`SANV` | L1（`grep` 全无命中） | 不能声称“跑 E3b-2 = 关闭 T1”；handoff/计划需修正 |
| I-2 | **`MISCCFG` 语义被 H2 说过强**：它是三个 **direct** GPE0 路由（0x6C/0x6D/0x6E）的 PMC group 选择，不是 0x6F 的 2-tier OR；字段对应 GPP_E（0xC/14）才是“E4 direct”的 falsifier；“≠2/3/5”不等于“0x6F 链错” | L2（coreboot `gpio.c` `gpio_route_gpe` + `gpio.h` 注释；访问 2026-11-28） | 不要把 `MISCCFG` 当中心；它是一颗便宜 falsifier |
| I-3 | **C 的可感知代价很可能为零**：四个已知 0x6F consumer（PSWP/WLWK/WWKP/PSW2）`ISME=0`，macOS `_PRW→XPRW`（#16–#19），`CPRT=0`；在 C 已抑制风暴的前提下，B1 的唯一可感知收益是恢复 0x6F 的其他用途（wake/hotplug） | L1/L2（E3 raw；config.plist patch 730/772/814/856/937；13 §8.4） | **先问用户“C 有没有害/要不要 wake”，再决定 B1 优先级** |
| I-4 | **G83/HS Hackintosh repo 无 OEM ACPI dump**：只有 EFI/OC 与自建 SSDT（`docs/acpi` 2 个自建 SSDT） | L1（GitHub tree，343 项，访问 2026-11-28） | 同型机 ACPI 路线不能只靠这个 repo；C3 需找其他来源 |
| I-5 | **20 Hz 采样足够**：脚本默认 0.05 s（名义 20 Hz，实际因 sysfs 计数略低）；20–30 s 数百样本，足以区分持续高/latch/随机/phase 变；10 kHz 的边际价值低 | L2（脚本 L427-428；M4 判读） | 不要为 10 kHz 新写工具；保留现有采样 |
| I-6 | **PCH 0x6F 单次原始读有歧义**：可能落在 ACPICA 清 STS/EN 的 dispatch 窗口；`gpe6F` 计数已证明 detect 时 `STS&EN=1` | L2（E3b-causal §2.4；13 §6） | PCH raw 读不是决策必需；若加需 `/dev/port` 审计 |
| I-7 | **方法对照可能零成本关闭**：若用户手动命令是 `dd bs=4 skip=<addr>`，块单位错已解释 `0xFFFFFFFF` | L2（B2 §4.2 #1；H2 §2.7.2 #1） | 先取证，不要为 method comparison 单独 boot |
| I-8 | **`PADCFGLOCK` 不等于 GEN 锁**：它锁 PADCFG0/1，不必然锁 `GPI_GPE_EN`；不要把“PADCFG 锁”误读成“GEN 不可写” | L2（EDK2/ coreboot lock 语义；H2 §2.5.3） | 写前仍需 T4a no-op 写；`PADCFGLOCK` 只是参考 |
| I-9 | **P1 的公开检索大概率已到顶**：并行 B3 独立检索 EN/JP/ZH/RU，未发现公开 PCR10N/FCRYSY schematic/boardview 或 net 名；B3 标 L3“不存在” | L1（B3 检索）/L3（不存在） | 物理网络名只剩 P2（同型 ACPI）、P5（目视）或物理测量；不要把时间再全押在 P1 |

---

## 9. 最终建议（给主会话）

1. **不要默认启动 E3b-2。** 先做 Stage 0（用户/目视/macOS 日志）和 Stage 1（公开数据）。
   如果 C 没有实际损失且不需要 0x6F wake，**C 就是终局**；E3b-2/B1 的操作价值接近零。
2. **如果仍要 B1/精准修复**：先做 Stage 1；只有 Stage 1 不能回答“活设备/第二源”时，
   才做 **一次合并的 Tier A boot**（现有已审计脚本 + 少量只读 `devmem` 控制读）。
   **不要**按 6 个 phase 逐项重跑；**不要**为 10 kHz 新写工具；**不要**做 S3/写。
3. **任何脚本增量先做独立 delta 审计**（F v3），审计通过前不执行；本报告只给规范，不改脚本。
4. **C 保持基线；B1 保持 NO-GO。** 13/H2 的阻断项一个都没关闭；E3b-2 的最好结果是
   “排除坏情况”，不是“证明 B1 可用”。
5. **物理网络名**只能靠 P1/P2/P5；Linux 寄存器采样不能命名网络。若“真实物理用途”是
   本轮的核心目标，**公开数据/目视的优先级高于 Linux boot**。

**一句话给主会话**：
> 先用零成本手段问清楚“C 有没有害”和“E4 连到什么”；只有在答案仍指向“必须精准修复”时，
> 才做一次合并的只读 Linux boot（Tier A），并且仍然不做 S3/写/B1。E3b-2 是一个安全门，
> 不是 B1 的通行证。

---

## 10. 引用

### 10.1 本地文件

| 文件 | 用途/行号 |
|---|---|
| `phase3/PHASE3-BRIEF.md` | 目标、规则、agent 分工（L6-55） |
| `13-E3B-COMPREHENSIVE-AUDIT.md` | §5 物理候选、§6 level/latch、§7 BIOS、§8 B1、§11 T1-T5、§12 脚本审计 |
| `14-NEXT-EXPERIMENT-PLAN.md` | §2 脚本能力声明（L39-51）、§4 判读、§7 决策树 |
| `E3B2-LINUX-HANDOFF.md` | §2 plan-only、§3 读取范围、§6 判读、§7 停止条件 |
| `scripts/e3b2_readonly_probe.py` | L38-54 常量、L105-114 check_mmio、L117-168 PhysReader、L214-260 capture、L263-319 method、L322-352 sweep、L355-377 GPE dword0、L380-419 sample、L422-588 main |
| `agents/H2-redteam.md` | §2.1-2.7 逐条审计；§4 H2-1..H2-8；§5 B1 NO-GO；§6 L1/L2/L3/L4 |
| `agents/F-e3b2-script-audit-v2.md` | §0 总结论、§2.5 `/dev` 窄缺口、§2.6 fallback provenance、§4 YES + 条件 |
| `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | L77-84 六个 pad 值 |
| `raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt` | L20-32 SANV、L60-75 全组扫描、L125 候选 |
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `GPCL` 9941-10106、`GGPE` 10431-10464、`CAGS` 10791-10818、`ISME` 10820-10848、`_L6F` 28729-28770 |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-5.dsl` | `AL6F` 2905-2946 |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist` | `_PRW` patch 730/772/814/856；`_L6F` patch 937；禁用的 SSDT 80-110 |
| `Sources/ACPI/SSDT-G83-GPEMASK.dsl` | 0x187D bit7 说明（仅作 C 的替代设计参考；当前禁用） |
| `phase3/B3-schematic-boardview.md` | 并行 phase-3：无公开 boardview/net 名（§0/§9）；G83/HR=X30L-J、FCRYSY2 身份提醒（§2） |

### 10.2 公开来源（访问日期 2026-11-28）

| 来源 | 用途 |
|---|---|
| coreboot `src/soc/intel/common/block/gpio/gpio.c`（`gpio_route_gpe`、`MISCCFG_GPE0_DW*`） | `MISCCFG` 是三个 direct GPE0 路由的 group 选择；非 0x6F OR |
| coreboot `src/soc/intel/common/block/include/intelblocks/gpio.h` L282-290 | “dw0 = gpe0_route[11:8]. This is ACPI GPE0b” 等注释 |
| coreboot `src/soc/intel/tigerlake/include/soc/gpio_soc_defs.h` | TGL-LP group enum：B=0、T=1、A=2、R=3、S=5、H=6、D=7、U=8、F=0xA、C=0xB、E=0xC |
| coreboot `src/soc/intel/tigerlake/gpio.c` L226-244 | `soc_pmc_gpio_routes`：PMC group ↔ GPIO group |
| coreboot `src/soc/intel/tigerlake/include/soc/pmc.h` | TGL-LP `PMC_GPP_*` 值 |
| Linux `pinctrl-intel.c` / `pinctrl-tigerlake.c`（H2 §7.2 引用） | `PAD_OWN`/`HOSTSW`/request/IRQ 语义；pin 230 `SATA_DEVSLP_0` |
| ACPICA `amlresrc.h` / `rsinfo.c`（H2 §7.2 引用） | `0x8C` GPIO descriptor、`0x8D` PinFunction、`0x8E` SerialBus |
| GitHub `xiananliu/g83-11gen-hackintosh-tahoe-efi` tree（343 项） | G83/HS repo 无 OEM ACPI dump；只有 EFI/OC + 自建 SSDT |
| dynabook G83/HR 规格页、G83 服务手册（D2 S5/S7） | 指纹/触摸/LTE 选件；服务手册连接器级，无 net 名 |

---

*End of I3 review. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no script execution; no B1.*
