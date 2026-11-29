# E3b-3 — 一次合并的只读 Linux boot 设计（v2）

> **状态：设计稿，未执行。** 本文没有运行脚本、没有进入 Linux、没有写任何寄存器、
> 没有修改 EFI/config/ACPI/BIOS/EC、没有安装任何东西。
>
> 脚本 `phase4/scripts/e3b3_readonly_probe.py` 是 **UNAUDITED 设计稿**；在独立审计
> （F v3）通过并确认哈希之前，不得在真机上运行。本文只给设计、判读表和交接提示词。
>
> 继承 phase-3 结论：**C 是当前基线；B1 仍 NO-GO。** 本设计不改变这一点。
>
> 证据等级沿用 phase-3：**L1** 直接观测/官方字段；**L2** 多源高置信；**L3** 假设；
> **L4** 已排除。公开来源访问日期均为 **2026-11-28**。

---

## 0. 结论（先看这里）

1. **最多一次 Linux boot，不再按 6 个 phase 重跑。** 合并后的 boot 只做：
   `--plan-only` → 一次主采集（指纹确认/GPIO/E16/SANV/ACPI/方法对照/30 s 基线/5 s PCH）
   → 校验/关机。**默认不做指纹按压 phase**（指纹已在 macOS 确认为 USB WBDI
   `06CB:00D4`，见 §1.1b）；**不做 10 kHz，不做 S3，不做任何写。**
2. **这次 boot 能回答的是“运行时状态与消费者”，不是“因果”。** 它可以排除坏情况
   （E16 活功能、Linux consumer、SANV 引用、MISCCFG direct-route、latch/floating），
   但不能证明“清 E4 GEN 后 0x6F 必停”，也不能命名物理网络。
3. **只有以下条件同时成立才值得启动：**
   - Stage 0/1 仍留下一个会改变决定的问题（通常是 E16 定性、consumer、level/latch、
     SANV/ACPI overlay）；
   - 用户仍想要 B1/精准修复，而不是接受 C 作为终局；
   - 用户接受一次只读 boot 的时间与低风险；
   - 脚本已通过独立审计，且哈希与提示词一致。
4. **如果用户接受 C、不需要 B1，也不需要 TB4 hotplug/wake 等未测功能，则不需要这次 boot。**
   注意：**C 的代价未被证明为零**（`phase4/00-STAGE0-FINAL.md:37-40`：TB4/USB4
   hotplug & wake、睡眠功耗、Wi-Fi 稳定性/wake 未测）；不能把“USB 正常”当作“全部正常”。
   见 §7。
5. **本 boot 不会让 B1 变 GO。** 即使所有只读结果都“支持”，B1 仍缺：GEN 写语义/锁、
   S3/重启持久性、macOS 解释器、失败回滚、wake 损失、E16 未来行为、#20 混淆。
   这些属于 §2.2 的“单独授权的可逆干预”或 §2.3 的“两者都不能”。

---

## 1. 输入、已确认事实与哈希

### 1.1 本设计读取的输入

| 文件 | SHA256（前缀） | 用途 |
|---|---|---|
| `phase4/PHASE4-BRIEF.md` | `dc01d093…` | Phase-4 边界与输出规则 |
| `phase3/PHASE3-REPORT.md` | `fedfc7db…` | phase-3 综合结论 |
| `phase3/I3-experiment-value.md` | `ac7e0ff7…` | E3b-2 价值评审、决策表 |
| `phase3/H3-runtime-consumers.md` | `5514f59f…` | ACPI/运行时消费者、SANV、pin 230/line 324 |
| `phase3/F3-intel-pinmap.md` | `4c2b3e82…` | GPP_E4 地址/字段/GPE 语义 |
| `14-NEXT-EXPERIMENT-PLAN.md` | `c20bef1e…` | E3b-2 旧计划 |
| `E3B2-LINUX-HANDOFF.md` | `f4ec79ad…` | E3b-2 交接 |
| `scripts/e3b2_readonly_probe.py` | `e9271d38…` | 旧脚本；本设计在其基础上裁剪/增补 |

### 1.1b Phase-4 late evidence（在 brief 之后落盘，必须纳入）

| 新事实 | 来源 | 对本设计的影响 |
|---|---|---|
| 指纹是 **Synaptics USB WBDI `06CB:00D4`**，在 xHCI `00:14.0` 的 **HS07/port 7**；macOS 枚举但无驱动；ACPI SPI `FPNT` 是另一条被 `FPTT=0` 关闭的路径 | `phase4/00-STAGE0-FINAL.md:22,113-114`；`phase4/A-fingerprint.md:14-25` | **R1 已由 macOS 预答**；Linux boot 只做确认，**不再把“指纹枚举”当作启动理由** |
| E4 **不是**指纹的数据 IRQ/reset/power；指纹 FFC 上是否有 detect/wake 辅助线仅剩 **L3 弱假设**；E4 为高与“低有效指纹 detect”方向相反，与“无触摸面板 TPNLDT idle-high”更一致 | `phase4/00-STAGE0-FINAL.md:118-126`；`phase4/A-fingerprint.md:20-25`；`phase4/F-redteam.md` 结论 #1 | 指纹候选从 #1 降级；触摸屏 detect 至少同样强（均 L3） |
| 本机 DSDT OEM revision **`0x20230620`**；G83/HS sibling 是 **`0x20240103`**；soimy 的 `verify_machine()` 只接受 `0x20240103`，会拒绝本机 | `phase4/C-compat-matrix.md:31,51,58,103,206` | “同寄存器值”≠“同 ACPI 表/同服务可移植”；本地 vs G83/HS 多一条硬差异 |
| **C 的代价未被证明为零**：`_L6F` 是社区 Thunderbolt-hotplug 路径，`SSDT-G83-L6FHPME` 被禁用；TB4/USB4 hotplug & wake **未测**；睡眠功耗、Wi-Fi 稳定性/wake、WWAN wake 也未测 | `phase4/00-STAGE0-FINAL.md:37-40` | “C 无代价”不能作为“不 boot”的既定前提；若用户需要 TB4 hotplug/wake，C 的可接受性下降、根因/B1 研究价值上升。**但本次只读 boot 本身不测试 TB4 wake**，TB4 需要 macOS 侧控制测试 |

> 结论：**指纹子问题已经关闭**；本次 boot 的剩余决策价值集中在 E16、GPIO 324 consumer、
> level/latch、SANV/overlay、PCH 直接读、方法对照。不要把“指纹枚举”再写成 boot 的主要理由。

### 1.2 本机已确认的寄存器/拓扑（phase-3，L1/L2）

| 项目 | 值 | 来源 |
|---|---|---|
| GPP_E_4 身份 | ACPI group 14 / pin 4；GPIO 324；Linux pin 230；EDK2 `0x090E0004` | F3 §2.2 |
| `PADCFG0` | `0xFD6A0AB0 = 0x00080102`（GPIO input、level、SCI、RX=1、TXDIS=1） | F3 §4.1；E3b |
| `PADCFG1` | `0xFD6A0AB4 = 0x00000030`（INTSEL=48，TERM=0，RO 默认） | F3 §4.2 |
| `GPI_GPE_STS` | `0xFD6A014C = 0x00000014`（bit4=1，E2 STS-only） | F3 §2.2；E3b |
| `GPI_GPE_EN` | `0xFD6A016C = 0x00010010`（bit4=1，E16 GEN-only） | F3 §2.2；E3b |
| `HOSTSW_OWN` | `0xFD6A00BC = 0x00002080`（bit4=0，ACPI mode） | F3 §2.2；E3b |
| `PAD_OWN` | `0xFD6A0040 = 0x00000000`（host 域） | F3 §2.2；E3b |
| GPE 0x6F | `GPE0_STS[127:96].bit15`；PCH `0x186D.bit7` / `0x187D.bit7` | F3 §6.2 |
| `_L6F`/`AL6F` | 只处理 `PSWP/WLWK/WWKP/PSW2`；`CPRT=0`；无 E4 | H3 §4.1；DSDT `28729-28770` |
| 0x6F 的合法使能者 | 8 个 `GPRW(GGPE(...))` 指向 `PSWP/PSW2/WLWK/WWKP`，非 E4 | H3 §4.2 |
| 静态 ACPI 引用 | 25 个 `0x8C` 描述符，无 324；GNVS/PINR 全量无 `(14,4)` | H3 §2/§3 |
| SANV | `CPRT=0`、`HGMD=0`、`HGST=0`、`P0WK..P3WK=0`（E3 快照；E3b 未读） | H3 §3.6 |
| 手动 `/dev/mem` `0xFFFFFFFF` | 命令/地址/宽度/boot 未找回；不能归因于 strict devmem | PHASE3-REPORT §7b；13 §4 |

### 1.3 G83/HS 公开对照（L1/L2，非同一台机器）

- `soimy/dynabook-g83hs-acpi-fix`：G83/HS、`A010D/0001`、BIOS **8.90**、kernel 7.2.15。
  `GPP_E4` level-high GPIO input → SCI；`STS=0x14`、`GEN=0x10010`、
  `PADCFG0 & 0x06BE3F00 == 0x00080100`；`_L6F` 漏掉该 pad。
  只清 `GPI_GPE_EN` bit4：`gpe6F 129.29→0/s`、`C3_ACPI 0.23→50.47%`；恢复后 `130.55/s`。
- 本机：G83/HR、`PCR10N` SKU、BIOS **8.60**、EC 5.20；寄存器值与上述相同；DSDT OEM
  revision **`0x20230620`**（sibling `0x20240103`；soimy `verify_machine()` 只接受后者）。
- **同基板字符串 ≠ 同一 PCB**；BIOS 8.90 在同型机上仍受影响，不能当修复。
- 本机指纹是 **USB WBDI `06CB:00D4`**（HS07/port 7）；ACPI SPI `FPNT` 是另一条被
  `FPTT=0` 关闭的路径；E4 不是其数据 IRQ/reset/power（`00-STAGE0-FINAL.md:22,113-126`）。
- 公开 G83/HS macOS EFI 只做 RP `_PRW→XPRW` + S0ixStandby，**没有** GPP_E4 GEN0，
  也没有 `_L6F` rename；macOS 侧 B1 仍是 L3。

---

## 2. 问题分层：(a) 只读可答 / (b) 需单独授权的可逆干预 / (c) 两者都不能

### 2.1 (a) 一次只读 boot 可以回答

| ID | 问题 | 可能结果 | 如何改变决定 | 边界 |
|---|---|---|---|---|
| **R1** | 指纹传感器在当前 Linux 下是否枚举？走 USB / I2C / SPI / HID / ACPI 哪条？驱动是否绑定？ | **已由 macOS 预答（L1/L2）**：Synaptics USB WBDI `06CB:00D4`，xHCI `00:14.0` HS07/port 7；ACPI SPI `FPNT` 是另一条被 `FPTT=0` 关闭的路径。Linux 只确认该 USB 设备是否仍在、是否绑定驱动 | **不再作为启动理由**；确认结果只用于排除“Linux 下 USB 端口/驱动异常”。E4 不是其数据 IRQ/reset/power；指纹 FFC 的 detect/wake 辅助线仍是 L3 弱假设 | 只能看枚举；不能证明 FFC/物理走线；E4 高与低有效指纹 detect 方向相反（`00-STAGE0-FINAL.md:118-126`） |
| **R2** | GPIO 324 / Linux pin 230 是否有运行时 consumer？ | (a) `pinmux-pins` pin 230 `UNCLAIMED`、`gpioinfo` line 324 `unused`、无 INT34C5 IRQ；(b) `GPIO <consumer>`/`used`；(c) `GPI_IE` bit4=1 | (a) 支持 orphan；B1 的安全论据增强；(b) 停 B1；先定性 driver；(c) 可能有第二条 IRQ 路径 | `UNCLAIMED` 只证明采样时无 Linux consumer；不排除 ACPI/SMM/EC/固件 |
| **R3** | `RX`/`STS`/`GEN` 与 `gpe6F` 的时间关系：持续高 / 一次性 latch / floating / 某设备动作？ | (a) `RX=1` 100%、`gpe6F` ~352/s → 持续高；(b) `RX` 多数 0、`STS=1` → latch；(c) `RX` 随机翻转 → floating；(d) 只在指纹按压时变 → 候选设备 | 改变“首选精准修复”是 GEN0、CAGS-only 还是 root pull；不改变 C 基线 | 20 Hz 只能到“持续/latch/随机/某 phase”；不能证明因果 |
| **R4** | E16（GPP_E_16，Linux pin 242）是活功能、活 wake，还是同型孤儿？ | (a) GPIO input/no pull/无 SCI、`STS=0/GEN=1`；(b) native ISH/SCI/活 wake；(c) output/strap | (a) B1a 会留下潜在源；C 更稳；(b) B1a/B1b 都不能做；(c) B1a 风险降低 | 只读当前配置；不能预测未来断言 |
| **R5** | 能否直接读 PCH GPE0 `0x6F` 的 STS/EN（`/dev/port` 0x186D/0x187D）？读到什么？ | (a) 可读，STS/EN 有窗口；(b) 可读但 0/0；(c) `/dev/port` 不可用/EPERM | (a) 增加 0x6F 门控证据；(b) 地址/窗口/时序问题；(c) 不影响主决策，`gpe6F` 计数已足够 | 单次/20 Hz 采样有 dispatch 窗口歧义；不是因果证明 |
| **R6** | 手动 `/dev/mem` `0xFFFFFFFF` 是方法/地址/boot/电源状态问题吗？ | (a) mmap/pread/devmem/dd 全一致；(b) 某方法全 1/短读；(c) 目标全 1 且 runtime suspended | (a) 手动读大概率是错地址/错 boot/工具；写前基线可信度提高；(b) 访问路径问题，写前必须解决；(c) 可能解释为控制器未响应 | 没有原始命令/时间/boot，不能 100% 复现；不读未 guard 的地址 |
| **R7** | 地址链/控制寄存器：`REVID`、`PADBAR`、`MISCCFG`、`PADCFGLOCK/TX`、`GPI_IS/IE` | (a) `PADBAR&0xFFFF=0x700`、`REVID!=0xFFFFFFFF`；(b) `MISCCFG` 某字段=0xC；(c) lock/IS/IE bit=1 | (a) 六值可信；(b) GPP_E 可能 direct-route，0x6F 链需重做，停 B1；(c) 写前检查/PADCFG 锁/IRQ 路径 | `PADCFGLOCK` 不等于 GEN 锁；`MISCCFG` 只是便宜 falsifier |
| **R8** | 本 boot 的 SANV `CPRT/HGMD/HGST/P0WK..P3WK` 与 GNVS `GFPS/GFPI/FPTT/TPLT` | (a) 全 0/无 E4；(b) 某 `PnWK & 0xFFFFFF == 0x000E0004`；(c) `CPRT=1` 或 `HGMD=2/HGST=1` | (a) 关闭唯一 ACPI 数据面缺口；(b) ACPI 数据面引用，停 B1；(c) `P0L6..P3L6`/`P0EW..P3EW` 可能可执行 | 只读当前 boot；不证明 AML 实际调用 |
| **R9** | 运行时 ACPI 表（含 `dynamic/`）是否有 E4/`_AEI`/`_L6F` 的新引用？ | (a) 只有 OEM DSDT 的已知模式；(b) 动态表出现 E4；(c) 运行时表 hash 与预期不同 | (b) orphan FALSE，停 B1；(c) 说明 overlay 与预期不同 | 字节模式扫描不是完整 AML 语义解析；需离线复核 |
| **R10** | 本机与 G83/HS 公开值的异同：BIOS、DSDT OEM revision、board string、`PADCFG0` mask、`STS`/`GEN` | (a) 寄存器值与 sibling 相同、BIOS 8.60 vs 8.90、DSDT `0x20230620` vs `0x20240103`；(b) 寄存器不同；(c) 指纹/TP 状态不同 | (a) 同机制可能性高；BIOS/ACPI 表差异仍未知，soimy 服务会拒绝本机；(b) 本机机制需重做；(c) 候选强弱变化 | 不能读 sibling 的 OEM DSDT/board；不能证明 PCB 同一 |
| **R11** | ACPI 设备状态：`FPNT`/`SPFD`/`TPD0`/`TPL1` 的 `_STA`、HID、资源 pin | (a) `FPNT` 0、`TPLT=0`；USB `06CB:00D4` 已枚举（macOS）；(b) 某设备 present 且 pin 非 E4；(c) 出现 E4 pin | (a) ACPI SPI 指纹路径关闭，实际指纹走 USB；E4 不是其 IRQ；(b) 排除该设备的 ACPI IRQ；(c) 直接消费者，停 B1 | ACPI `_STA` 不等于物理器件不存在；资源 pin 不是板级网名 |
| **R12** | 当前 boot 是否仍有 0x6F 风暴？`gpe6F` 速率/`sci` 计数 | (a) ~352/s；(b) 0/s；(c) 间歇 | (a) 复现 Linux OEM namespace 的风暴；(b) 本 boot 未复现，不能外推；(c) 需看交互 | 计数是软件派发率，不是硬件频率 |

### 2.2 (b) 需要单独授权的可逆干预（本次不做）

| ID | 问题 | 为什么只读不能答 | 需要的干预 | 授权/回滚 |
|---|---|---|---|---|
| **I1** | 清 `GPI_GPE_EN` bit4（`GEN0(0x000E0004)`）是否让 `gpe6F` 停？ | 只读只能看 `STS&GEN` 与计数相关；不能证明“清它即停” | 一次受控 `GEN0` 写 + 观察 `gpe6F`；再恢复 bit4 | 单独授权；写前快照/回读；失败回滚；人工在场 |
| **I2** | `GEN` bit4 是否可写/被锁/RW1C？ | 读不能证明写语义；`PADCFGLOCK` 只覆盖 PADCFG | no-op 写/readback（写回原值） | 单独授权；先读 `PADCFGLOCK/TX`；失败即停 |
| **I3** | `CAGS(0x000E0004)`（W1C STS）是否足以停风暴？ | 读不能区分“pad 仍高”与“stale latch”；W1C 是写 | 写 1 清 `GPI_GPE_STS.bit4`，观察是否立刻重设 | 单独授权；仅当 R3 显示 latch 时才有意义 |
| **I4** | GEN0 在 S3/重启后是否被固件重写？ | S3 是状态改变；只读无法看 resume 后 GEN | GEN0 + S3/重启 + 再读 | 单独授权；S3 有 EC/失败风险；Linux S3 ≠ macOS S3 |
| **I5** | macOS 是否 auto-enable 0x6F / 执行 wrapper？ | Linux ACPICA 行为不能外推；macOS 解释器不同 | macOS T2b：wrapper without GEN0 + `ioreg`/`pmset` | 单独授权；改 config/SSDT；完整 ESP 备份 |
| **I6** | GEN0 是否会丢失用户需要的 wake？ | 需要真实 sleep/wake + 设备动作 | GEN0 + 受控 sleep + SD/USB-C/AC 测试 | 单独授权；有 wake 丢失/黑屏风险 |

### 2.3 (c) 两者都不能

| ID | 问题 | 为什么不能 | 什么才能回答 |
|---|---|---|---|
| **N1** | GPP_E_4 的板级物理网络名/连接对象 | 寄存器只给电平/配置，不给 net 名；无公开 boardview | schematic/boardview、同型机 OEM dump、万用表/示波器/拆机 |
| **N2** | SMM/EC 是否直接驱动 E4 | OS 级只读看不到 SMM/EC 内部 | SMM trace、EC 固件、硬件探针 |
| **N3** | 手动 `0xFFFFFFFF` 的精确历史成因 | 缺命令/地址/宽度/boot 上下文 | 原始 shell history/命令；否则只能方法对照给出“可能” |
| **N4** | BIOS 8.90 是否修复 G83/HR | 无 8.90 ACPI/SPI dump；CAB 加密；不能刷 | 8.90 固件/ACPI dump 或授权刷写（当前不做） |
| **N5** | G83/HS 与 G83/HR 是否同一 PCB revision | 只有共享 `A010D/0001` 字符串；无 boardview/料号 | 板级照片/料号/continuity |
| **N6** | 未来 driver/热插拔是否会用 E4 | 只能看采样时 | 长期观测/设备使用场景 |
| **N7** | macOS 解释器是否执行 `_L6F` wrapper | Linux 不能外推 | macOS T2b（I5） |
| **N8** | C 的长期稳定性/睡眠功耗 | 需要长期观测 | 多天 `pmset`/功耗测试 |
| **N9** | 用户是否需要一个具体的 0x6F wake | 需求问题，不是测量 | 用户访谈 |

---

## 3. 从 E3b-2 到 E3b-3：保留、删除、增加

### 3.1 保留（决策价值高、成本低）

| 项目 | 理由 |
|---|---|
| `--plan-only` + DSDT/`iomem=relaxed`/INT34C5 guard | 防止在错误 boot/错误地址上读；F v2 已证明其价值 |
| GPP_E 25-pad sweep（PADCFG0/1、HOSTSW、PAD_OWN、GPE dword0） | 覆盖 E16、E2、E4；一次读很便宜 |
| GPE dword0 STS/EN | 只读 dword0；不把 dword1–3 误标为 GPP_E |
| method comparison（mmap/pread/devmem/dd） | 解释手动全 1；验证六值 method-independent |
| pinctrl `pins`/`pinmux-pins`/`pinconf-pins`、`debug_gpio`、`/proc/interrupts`、`dmesg`、`gpioinfo` | GPIO 324 consumer 的唯一 Linux 视图 |
| 20 Hz × 30 s 采样 `RX/STS/GEN/gpe6F/gpe6E/sci` | I3 已判定足够区分持续/latch/随机；不需要 10 kHz |
| 输出只写 `--outdir`；`O_RDONLY`/`PROT_READ` | 只读边界 |

### 3.2 删除（低价值/重复/易误导）

| 项目 | 删除理由 |
|---|---|
| 6 个交互 phase（touchpad/fingerprint/usbc/ac/idle + 重复 baseline） | I3 判为低价值；已知设备 IRQ 已排除；指纹已在 macOS 确认为 USB `06CB:00D4`（§1.1b），**默认连指纹按压 phase 也不做**；只有用户明确要求行为采样时才可选 15 s |
| 10 kHz 高频采样 | 20 Hz 已足够；10 kHz 不改变 C/B1 决策；需要新工具/新审计 |
| 每个 phase 重复 full capture | 合并为一次主采集；指纹 phase 用 `--skip-*` 只采样 |
| `gpioinfo` 只按 `INT34C`/`gpio` 过滤 | 会漏掉 `line 324`；本设计保存全量并单独抓 line 324 |
| 在 `pinmux-pins` 搜 324 | 错误；`pinmux-pins` 用 pin **230**，`gpioinfo` 用 line **324** |
| 把 `PAD_OWN` 当 4-bit 字段 | TGL-LP 是 2-bit/pad；本设计同时记录 2-bit 与 4-bit 两种解码，不强行二选一 |
| 为“指纹”单独 boot | 合并到主 run；指纹 phase 只是可选行为采样 |

### 3.3 增加（phase-3 明确缺口）

| 新增 | 目的 | 依据 |
|---|---|---|
| `boot_id` 写入 JSON/目录名 | J3 指出 E3b 没有 boot_id；本次固定证据归属 | J3 §10 |
| 指纹确认（USB/I2C/SPI/HID/ACPI + driver 绑定） | **R1 已由 macOS 预答**；Linux 只确认 USB `06CB:00D4` 是否仍在/绑定，不作为 boot 理由 | `00-STAGE0-FINAL.md:22`；`A-fingerprint.md:14-25` |
| `gpioinfo` line 324 全量 + `pinmux-pins` pin 230 过滤 | 修正 E3b-2 的 false negative | H3 §6/§7.2 |
| SANV `CPRT/HGMD/HGST/P0WK..P3WK` | 关闭唯一 ACPI 数据面缺口 | H3 §3.6 |
| 运行时 ACPI 表清单 + `dynamic/` + hash/字节扫描 | 排除运行时 overlay | H3 §7.2 |
| 控制寄存器 `REVID/PADBAR/MISCCFG/PADCFGLOCK/TX/GPI_IS/IE` | 地址链、direct-route、锁、IRQ 路径 | I3 §7.2；H2 |
| PCH GPE0 `0x186D/0x187D` `/dev/port` 可行性 | 直接看 0x6F STS/EN | F3 §6.2 |
| 本机 vs G83/HS 公开值对照 | 同机制/差异 | G3 §0 |
| `SHA256SUMS` + `provenance.script_sha256` | 结果可验证/可复现 | 本设计 |
| `runtime_status` 前后记录 | 解释全 1 的电源状态假设 | 13 §4 |

---

## 4. 合并 boot 的设计

### 4.1 触发条件（全部满足才启动）

1. Stage 0/1 仍有一个**会改变决定**的问题（至少 R2–R5、R7–R9 之一；R1 指纹已由
   macOS 预答，不再作为触发条件）。
2. 用户仍想要 B1/精准修复，或想排除“活设备/第二源”；不是为了“再看看”。
3. 用户接受一次 Linux boot（约 15–20 min，含启动）与只读风险。
4. 脚本已由独立审计（F v3）确认：无写路径、地址 guard 完整、`--plan-only` 在打开
   `/dev/mem`/`/dev/port` 前返回；哈希与提示词一致。
5. 用户接受：不装包、不改 BIOS/Secure Boot、不 S3、不写寄存器。

### 4.2 前置条件

- **AC 电源**接入；电池不作为唯一电源。
- **SD 卡**（29 GB，卷名通常 `<SD_LABEL>`）插在卡槽；脚本和结果都放这张卡。
- **SystemRescue 4 GB UDisk** 插在 USB；不选 <PHONE_LABEL>/内置 SSD 启动。
- **`iomem=relaxed`** 必须出现在 `/proc/cmdline`；没有就停。
- **不修改 BIOS/Secure Boot**。如果 Secure Boot 阻止 SystemRescue 启动，停止并报告；
  不为这次实验改固件设置。
- 不需要网络；不安装任何包。
- `debugfs` 未挂载时执行 `mount -t debugfs none /sys/kernel/debug`；失败则继续，
  pinctrl 捕获会缺失，但 MMIO 问题仍可答。

### 4.3 时间线

| 步骤 | 动作 | 预计 |
|---:|---|---|
| 0 | macOS：复制脚本到 SD `gpe-diag/`，校验哈希，推出 SD 卷，关机 | 2 min |
| 1 | F12 → UEFI USB → 编辑内核行加 `iomem=relaxed` → 启动 | 2–4 min |
| 2 | `cat /proc/cmdline` 确认 `iomem=relaxed` | 10 s |
| 3 | 挂 SD、复制脚本到 `<LINUX_TOOLS>`、校验哈希 | 1 min |
| 4 | 挂 debugfs；创建 `OUT`；确认 `OUT` 在 SD 上 | 30 s |
| 5 | `--plan-only`：DSDT/iomem/INT34C5/NVS/tools/boot_id | 20 s |
| 6 | 主 run：ACPI/指纹/GPIO/SANV/控制寄存器/sweep/method/30 s 基线/5 s PCH | 2–3 min |
| 7 | **默认跳过**：15 s 指纹按压 phase（指纹已是 USB `06CB:00D4`；仅用户明确要求时） | 0–20 s |
| 8 | `sha256sum -c`、`sync`、`umount`、`poweroff` | 1 min |
| 9 | macOS：验哈希、复制结果、报告 | 2 min |

### 4.4 输出目录（SD 上，精确路径）

```text
<SD_MOUNT>/gpe-diag/e3b3-<boot_id 前 8 位>-<UTC 时间戳>/
├── plan/
│   ├── e3b3-plan.txt
│   ├── e3b3-plan.json
│   └── SHA256SUMS
├── run/
│   ├── e3b3.txt
│   ├── e3b3.json
│   ├── SHA256SUMS
│   ├── acpi/
│   │   ├── DSDT
│   │   ├── SSDT*
│   │   ├── dynamic_*
│   │   └── acpi-tables.sha256
│   ├── capture/
│   │   ├── pinctrl-*.txt
│   │   ├── debug-gpio.txt
│   │   ├── gpioinfo.txt
│   │   ├── interrupts-filtered.txt
│   │   ├── dmesg-filtered.txt
│   │   └── usb-<vid>_<pid>.txt（如有候选）
│   └── samples/
│       ├── sample-baseline.csv
│       └── sample-pch.csv
└── fingerprint/（**默认不生成**；仅用户明确要求行为采样时）
    ├── e3b3.txt
    ├── e3b3.json
    ├── SHA256SUMS
    └── samples/sample-fingerprint.csv
```

- 目录名用 `boot_id` 前 8 位 + UTC 时间戳；JSON 内保存完整 `boot_id`。
- 结果直接写 SD，不经 `/root` 中转；`/root` 是 tmpfs，关机即失。
- 不覆盖已有目录；脚本发现 `e3b3.json`/`e3b3-plan.json` 已存在会拒绝。

### 4.5 Guard 与停止条件

**Plan-only 必须全部通过：**

1. `/sys/firmware/acpi/tables/DSDT` SHA256 =
   `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`。
2. `/proc/cmdline` 含 `iomem=relaxed`。
3. `/proc/iomem` 有 `INT34C5:00`（或 `INT34C6`）覆盖 `0xFD6A0000–0xFD6AFFFF`；
   目标六地址全部 `OK`，且不是 `System RAM`。
4. `GNVS`/`SANV` 解析成功且落在 `ACPI Non-volatile Storage`；失败只跳过 SANV，
   不阻止 MMIO（但要在报告中注明）。
5. `/dev/mem` 存在；`/dev/port` 存在与否只影响 R5。
6. `boot_id` 非空。

**主 run 停止/降级条件：**

- 任一 guard 失败：脚本 `refused:*`，不打开 `/dev/mem`，关机报告。
- `/dev/mem` 打开失败：脚本 `partial:no-devmem`，跳过 MMIO；保留 sysfs/指纹采集；
  不要用写/改权限“修复”。
- 目标读回 `0xFFFFFFFF` 且第二方法不一致：停止解释，保存原始输出；不要写。
- `consumer_flags.any_consumer=true`：只读 run 可以完成；**不要做任何后续写实验**。
- `RX` 随机翻转：保存 CSV；不要写；按 floating 处理。
- `gpe6F` 不增长：记录；不要为了“制造风暴”做 S3/设备动作。
- 机器挂起/无响应 >5 min：长按电源关机；保留 SD；报告；不要反复重启。
- SD 满/写失败：停止；不要删除 SD 上其他文件。
- 任何步骤要求写寄存器/改 EFI/ACPI/BIOS/EC/S3：停止。

### 4.6 读取清单（脚本会做什么）

#### `/dev/mem`（O_RDONLY，mmap PROT_READ / pread）

| 地址 | 宽度 | 用途 | Guard |
|---|---:|---|---|
| `0xFD6A0AB0` / `0xFD6A0AB4` | 32 | E4 PADCFG0/1 | INT34C5 |
| `0xFD6A014C` / `0xFD6A016C` | 32 | GPP_E GPE STS/EN dword0 | INT34C5 |
| `0xFD6A00BC` / `0xFD6A0040` | 32 | HOSTSW_OWN / PAD_OWN | INT34C5 |
| `0xFD6A0A70 + 0x10*n` | 32 | GPP_E 25 pads PADCFG0/1 | INT34C5 |
| `0xFD6A0000` / `0xFD6A000C` / `0xFD6A0010` | 32 | REVID / PADBAR / MISCCFG | INT34C5 |
| `0xFD6A0098` / `0xFD6A009C` | 32 | PADCFGLOCK / TX | INT34C5 |
| `0xFD6A010C` / `0xFD6A012C` | 32 | GPI_IS / IE | INT34C5 |
| `0xFD6A0040/44/48/4C` | 32 | PAD_OWN dwords（2-bit/4-bit 两种解码） | INT34C5 |
| GNVS base + 字段偏移 | 32/8 | `GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI/TPLT/TPDT/TPDM/FPTT/FPTM` | ACPI NVS |
| SANV base + 字段偏移 | 32/8 | `CPRT/HGMD/HGST/SGGP/P1GP/P2GP/P3GP/P0WK..P3WK` | ACPI NVS |

#### `/dev/port`（O_RDONLY，pread 1 字节）

| 端口 | 宽度 | 用途 | Guard |
|---|---:|---|---|
| `0x186D` | 8 | PCH GPE0 STS 0x6F bit7 | 仅 `/dev/port` 可读 |
| `0x187D` | 8 | PCH GPE0 EN 0x6F bit7 | 仅 `/dev/port` 可读 |

#### sysfs / debugfs / proc（只读）

- `/proc/cmdline`、`/proc/iomem`、`/proc/version`、`/proc/uptime`、
  `/proc/sys/kernel/random/boot_id`、`/proc/interrupts`、`/proc/modules`。
- `/sys/class/dmi/id/*`（不读 serial）、`/sys/firmware/acpi/tables/*`（含 `dynamic/`）。
- `/sys/firmware/acpi/interrupts/gpe6F`、`gpe6E`、`sci`。
- `/sys/bus/platform/devices/INT34C5:00/power/*`。
- `/sys/bus/{usb,i2c,spi,hid,acpi,platform}/devices/*`（枚举/驱动绑定）。
- `/sys/kernel/debug/pinctrl/*INT34C5*/{pins,pinmux-pins,pinconf-pins,gpio-ranges}`。
- `/sys/kernel/debug/gpio`。

#### 子进程 allowlist（全部只读）

`devmem <addr> <width>`（**无 value 参数**）、`dd if=/dev/mem`（**无 `of=`**）、
`gpioinfo`、`lsusb`/`lsusb -v -d`、`lspci -nn`、`dmidecode -t 0`、`dmesg`、
`lsblk`（只读列）、`findmnt`/`df`（提示词侧，不用脚本）。

### 4.7 采样与相关性

- 20 Hz × 30 s（`--interval 0.05`，实际因 sysfs 计数略低）；CSV 每行带 monotonic `t`
  和 UTC 时间。
- 每次采样读：`PADCFG0/1`、`STS`、`EN`、`HOSTSW`、`PAD_OWN`、`gpe6F`、`gpe6E`、`sci`。
- 另做 5 s PCH 采样：`0x186D/0x187D` + 同一组计数器。
- 判读：
  - `RX=1` 100%、`gpe6F` ~352/s → 持续高；GEN0 是候选精准修。
  - `RX` 多数 0、`STS=1` → stale latch；CAGS-only 可能够。
  - `RX` 随机翻转 → floating；GEN0 抑制，但根修是 pad pull/BIOS。
  - `RX` 只在指纹 phase 变 → 候选设备；B1 可能丢 wake。
  - `gpe6F` 0/s → 本 boot 未复现；不能外推。
- **不做 10 kHz**：20 Hz 已足够区分上述四类；10 kHz 只增加细节，不改变 C/B1 决策
  （I3 §3.4/§3.11）。

### 4.8 指纹确认（R1 已预答；R11）

**已知（L1/L2，macOS）**：指纹是 **Synaptics USB WBDI `06CB:00D4`**，xHCI `00:14.0`
（`8086:A0ED`）HS07/port 7，12 Mb/s；macOS 枚举但无驱动。ACPI SPI `FPNT` 是另一条
被 `FPTT=0` 关闭的路径（`GFPI=GPP_E_3`、`GFPS` 输出；无 `_PRW/_DSM`）。
E4 **不是**指纹的数据 IRQ/reset/power；指纹 FFC 的 detect/wake 辅助线仍是 **L3 弱假设**。
E4 当前为高，与“低有效指纹 detect”方向相反；与“无触摸面板 `TPNLDT` idle-high”更一致
（`00-STAGE0-FINAL.md:118-126`；`A-fingerprint.md:20-25`）。

**Linux 只做确认，不作为 boot 理由**：

- USB：`/sys/bus/usb/devices/*` 的 VID/PID/manufacturer/product/class/modalias/driver；
  `lsusb`、`lsusb -t`；对候选 VID（`06cb` 等）执行 `lsusb -v -d`。
  脚本把 **`06cb:ce46`（Synaptics 触摸板，I2C/HID）** 从指纹候选中排除；不要把触摸板
  当指纹。指纹目标是 **`06cb:00d4`**（USB WBDI）。
- I2C/SPI/HID/ACPI：枚举所有设备，重点 `FPNT`/`SPFD`/`TPD0`/`TPL1`/`INT34C5/6`；
  **不运行 `i2cdetect`**，不 `modprobe`。
- 判读：
  - 若 `06cb:00d4` 仍在且绑定 → 与 macOS 一致；E4 不是其数据 IRQ/reset/power。
  - 若 USB 设备消失/未绑定 → Linux USB/驱动差异；仍不能据此命名 E4。
  - 若 I2C/SPI 设备出现 → 只说明该总线有设备；必须看其 ACPI `_CRS` 是否用 E4
    （本机静态表没有 324）。
  - 只有 `FPNT`/`SPFD` 且 `_STA=0` → ACPI SPI 路径关闭；实际指纹仍可能是 USB。
- **默认不做** 15 s 指纹按压 phase；只有用户明确要求“按指纹时 E4 是否变”的行为采样时才跑。
  即使跑，它也只是 R3 的一个 phase，不是指纹身份证据。

### 4.9 GPIO 324 consumer（R2）

- `pinmux-pins` 搜 `pin 230` / `SATA_DEVSLP_0`：`UNCLAIMED` = 无 Linux owner；
  `GPIO <consumer>` = gpiolib consumer；`device <name>` = pinctrl 选了 native function。
- `gpioinfo` 搜 `line 324`：`unused` = 无 gpiolib request；`used` + consumer = 有。
- `/sys/kernel/debug/gpio` 搜 `gpio-324`。
- `/proc/interrupts` 搜 `INT34C5`；`GPI_IE` bit4=1 表示 GPIO IRQ tier 也使能。
- `dmesg` 搜 `int34c`/`cannot be used as IRQ`/`ACPI:Event`。
- **边界**：`UNCLAIMED`/`unused` 只证明采样时无 Linux consumer；不排除 ACPI/SMM/EC/
  固件；`HOSTSW_OWN=0` 的 ACPI pad 在 Linux 视图里仍可 `UNCLAIMED`（H3 §6.2）。

### 4.10 E16（R4）

- sweep pin 16：`PADCFG0/1`、`HOSTSW` bit16、`PAD_OWN`（0x48，2-bit/4-bit 两种）、
  `STS` bit16、`GEN` bit16、`PADCFGLOCK` bit16、`GPI_IS/IE` bit16。
- 分类：
  - `PMODE=0`、`TXDIS=1`、`RXDIS=0`、`SCI=0` → GPIO input/no SCI；同型孤儿候选。
  - `PMODE=0`、`SCI=1` → GPIO input/SCI；可能是活 wake。
  - `PMODE!=0` → native function；活功能，B1 不能碰。
  - `TXDIS=0` → output；非 wake/strap。
- `GEN=1/STS=0` 只说明“已使能但当前未断言”；不证明未来不会断言。

### 4.11 PCH GPE0 直接读（R5）

- `/dev/port` `O_RDONLY` + `pread(0x186D,1)` / `pread(0x187D,1)`；不写、不 `outb`。
- 5 s × 20 Hz；记录 `pch_sts_6f`/`pch_en_6f` 及原始字节。
- 预期：
  - `STS=1/EN=0` 多数 → ACPICA dispatch 窗口（E2b 约 91.2% 的 1 Hz 样本是 STS enabled）。
  - `STS=1/EN=1` → detect 窗口。
  - 全 0/0 而 `gpe6F` 在涨 → 地址/窗口/时序问题；不要据此否定 0x6F。
- 若 `/dev/port` 不存在/EPERM：记录 `available=false`；不安装/不改权限；`gpe6F` 计数
  已足够支持主决策。

### 4.12 手动 `/dev/mem` `0xFFFFFFFF`（R6）

**候选解释（L3，未证明）：**

1. **错地址/错偏移**：把 `PADBAR=0x700` 与 group offset `0xA70` 混用；或用 `0xA70`
   代替 `0xAB0`；或用了未分配的 BAR。
2. **错宽度/工具**：`devmem` 默认宽度、`dd bs=4 skip=<address>` 的块单位错
   （`skip` 是块数，不是字节数）。
3. **错 boot/电源状态**：GPIO 控制器 runtime suspended、BAR 未分配、strict devmem、
   不同 kernel/PCI 配置。
4. **错地址空间**：读 PCI config 而非 MMIO；未响应/未映射的 MMIO 常返回全 1。
5. **strict `/dev/mem`**：更常见是 `-EPERM`，不是全 1；H2 已指出这一点。

**本次能做的只读区分：**

- 目标 + 邻居 `E0` + `PADBAR` + `MISCCFG` 的 mmap/pread/devmem/dd 对照。
- `devmem` 8/16/32-bit 宽度对照（同一地址，只读）。
- `runtime_status` 前后；`INT34C5` resource start/end；`REVID`/`PADBAR` 读回。
- 如果所有方法一致 → 手动全 1 大概率是错地址/错 boot/工具；**不能 100% 复现**。
- 如果某方法全 1/短读 → 访问路径问题；写前必须解决。
- **不读未 guard 的地址来“复现”全 1**；不猜原始命令。

### 4.13 本机 vs G83/HS（R10）

| 维度 | 本机（本次可读） | G83/HS 公开 | 只读能回答 |
|---|---|---|---|
| 型号 | G83/HR | G83/HS | 本机侧确认；不能证明 PCB 同一 |
| BIOS | 8.60（2023-07-19） | 8.90 | 本机侧确认；不能测 8.90 |
| DSDT OEM revision | `0x20230620`（`TOSHIB/A010D`） | `0x20240103` | **不同构建**；sibling 的 `verify_machine()` 只接受 `0x20240103`，会拒绝本机 |
| EC | 5.20（DMI/已知） | 未知 | 本机侧确认 |
| Board string | `A010D/0001` | `A010D/0001` | 共享族字符串；不是 PCB 料号 |
| `PADCFG0` mask | 读回并比对 `0x06BE3F00` | `0x00080100` | 可确认是否同寄存器状态 |
| `STS`/`GEN` | 读回 | `0x14`/`0x10010` | 可确认同机制候选 |
| `_L6F` | OEM DSDT 有；不处理 E4 | 同型报告漏 E4 | 本机侧确认；sibling OEM DSDT 不可得 |
| 指纹 | **USB WBDI `06CB:00D4`**（HS07/port 7）；ACPI SPI `FPNT` 关闭 | 未知 | **已由 macOS 预答**；Linux 只确认；E4 不是其数据 IRQ/reset/power |
| 触摸 | `TPLT=0` | 未知 | 本机侧确认 |
| C 代价 | TB4 hotplug/wake、睡眠功耗、Wi-Fi 稳定性/wake 未测 | 未知 | **本次 boot 也不能关闭这些**；需 macOS 侧控制测试 |
| 8.90 行为 | 未刷 | 仍受影响 | **两者都不能**（N4） |

**结论**：本次能回答“本机寄存器状态是否与 sibling 公开值一致”；不能回答
“sibling 的 OEM ACPI/board 差异、8.90 是否修复、C 的 TB4/wake 代价”。
指纹身份已由 macOS 关闭，不再是本次 boot 的差异项。

---

## 5. 审计脚本规范（F v3 用）

### 5.1 状态

- 文件：`phase4/scripts/e3b3_readonly_probe.py`
- 行数：见 §10.2（以最终文件为准）
- SHA256：见 §10.2（UNAUDITED 草稿哈希；审计后如改一字节必须更新）
- **未审计，不得执行。**

### 5.2 必须成立的不变量

| # | 不变量 | 审计方法 |
|---:|---|---|
| A1 | `/dev/mem` 只以 `O_RDONLY` 打开；`mmap` 只用 `PROT_READ`；只有 `pread` 读 | grep `O_RDWR`/`O_WRONLY`/`PROT_WRITE`/`pwrite`/`os.write`；人工读 `PhysReader` |
| A2 | `/dev/port` 只以 `O_RDONLY` 打开；只有 `pread` | 人工读 `PchReader` |
| A3 | 无 `ioctl`/`setpci`/`outb`/`devmem` 写/`gpioset`/`i2cdetect`/`modprobe`/`rmmod` | grep；subprocess allowlist |
| A4 | 无 sysfs/debugfs 写；无 `echo`/`tee` 到 `/sys` | grep `open(...,"w")` 仅用于 outdir；人工 |
| A5 | `--plan-only` 在打开 `/dev/mem`/`/dev/port` 前返回 | 读 `main` 的顺序 |
| A6 | 每个 `/dev/mem` 地址先 `check_mmio`；拒绝 `System RAM`；要求 INT34C5/6 | 读 `check_mmio`/`check_targets` |
| A7 | SANV/GNVS 先 `check_nvs`；要求 `ACPI Non-volatile Storage` | 读 `read_sanv` |
| A8 | 所有输出只写 `--outdir`；`SHA256SUMS` 可校验 | 读 `write_*`/`finish` |
| A9 | 无 S3/挂起/重启；无 EFI/ACPI/BIOS/EC 修改 | grep `suspend`/`power/state`/`efibootmgr`/`nvram` |
| A10 | 无安装/网络 | grep `apt`/`pacman`/`pip`/`curl`/`wget`/`mount` |
| A11 | `devmem` 子进程只有 `<addr> <width>`，没有 value | 读 `method_compare` |
| A12 | `dd` 只有 `if=/dev/mem`，没有 `of=` | 读 `method_compare` |
| A13 | 失败路径写 JSON/TXT，不崩溃丢证据 | 读 `main` 的 try/except/`finish` |
| A14 | `--outdir` 拒绝 `/dev`、`/proc`、`/sys`、`/efi`、`/boot`、`/` | 读 `main` guard |
| A15 | `boot_id` 写入 JSON 和目录名 | 读 `main`/`finish` |

### 5.3 允许的读/子进程（审计对照）

- MMIO：仅 §4.6 表中的地址；全部在 `0xFD6A0000–0xFD6AFFFF` 或 ACPI NVS。
- I/O：仅 `0x186D`/`0x187D`。
- 子进程：`devmem`、`dd`、`gpioinfo`、`lsusb`、`lspci`、`dmidecode`、`dmesg`、`lsblk`。
- 无 `shell=True`；无 `os.system`；无 `subprocess` 写命令。
- `dmidecode`/`lsusb -v`/`lspci` 都是只读枚举；`lsusb -v` 有 20 s timeout。

### 5.4 审计重点（已知容易出错的地方）

1. `gpioinfo` 过滤：必须保留 `line 324`，不能只留含 `INT34C`/`gpio` 的行。
2. `pinmux-pins`：必须搜 pin **230**/`SATA_DEVSLP_0`，不是 324。
3. `PAD_OWN`：同时记录 2-bit 与 4-bit 两种解码；不要把 4-bit nibble 当唯一字段。
4. `PADCFGLOCK` 不等于 GEN 锁；不要从 lock 推断 GEN 不可写。
5. `MISCCFG` 是 direct GPE0 路由的 falsifier，不是 0x6F 的中心。
6. `/dev/port` 单次/低频读有 dispatch 窗口歧义；不要过度解释。
7. `0x8C` 字节扫描不是完整 AML 解析；E4 模式扫描只作 red flag。
8. `HOSTSW_OWN=0` 不证明 AML consumer；`UNCLAIMED` 不证明无 consumer。
9. `SANV` 地址必须从 DSDT 解析，不能硬编码上一 boot 的 `0x59B26098`。
10. 目标读 `0xFFFFFFFF` 时不能继续当有效值；必须第二方法/停止解释。

### 5.5 审计后的哈希流程

1. F v3 逐行审计，记录 `grep` 证据与人工阅读行号。
2. 若需修改：改后重新 `compile()` 语法检查（不执行）、重算 SHA256、更新本文 §10.2
   与 DSH 提示词。
3. 若无需修改：以当前 SHA256 为审计哈希。
4. 审计未通过：不启动；不得用“只读所以没事”绕过。

---

## 6. 结果判读与决策门（G2）

| 观察 | 判读 | 下一步 |
|---|---|---|
| E16 = GPIO input/no pull/无 SCI、`STS=0/GEN=1` | 同型孤儿候选 | B1a 仍留潜在源；C 更稳；若做 B1，考虑 E16 |
| E16 = native/SCI/活 wake | 活功能/wake | 不做 B1a/B1b；保持 C 或设计 handler |
| E16 = output/strap | 非 wake | B1a 风险降低 |
| `pinmux-pins` pin 230 `UNCLAIMED` + `gpioinfo` 324 `unused` + 无 INT34C5 IRQ | 采样时无 Linux consumer | 支持 orphan；不证明无 ACPI/SMM/EC |
| `GPIO <consumer>`/`used`/`GPI_IE` bit4=1 | Linux consumer/IRQ 路径 | 停 B1；先定性 |
| `RX=1` 100%、`gpe6F` ~352/s | 持续高 | GEN0 是候选精准修；仍需 I1/I2/I4/I5/I6 |
| `RX` 多数 0、`STS=1` | latch | CAGS-only 可能够；GEN0 可选 |
| `RX` 随机翻转 | floating | GEN0 抑制；根修是 pad pull/BIOS |
| `RX` 只在指纹 phase 变 | 候选设备 | 不做 GEN0；handler/root fix |
| `MISCCFG` 字段含 `0xC` | GPP_E 可能 direct-route | **停 B1**；重映射 GPE |
| `MISCCFG` = 2/3/5 或 2/3/4、无 `0xC` | E4 非 direct | 支持 0x6F fallback；继续 |
| SANV `PnWK & 0xFFFFFF == 0x000E0004` | ACPI 数据面引用 | 停 B1；先定性 |
| `CPRT=1` 或 `HGMD=2/HGST=1` | `P0L6..P3L6`/`P0EW..P3EW` 可能可执行 | 需要 AML/运行时复核 |
| 动态 ACPI 表出现 E4 | 运行时 overlay 引用 | orphan FALSE；停 B1 |
| 方法全一致 | 六值 method-independent | 手动全 1 大概率错地址/boot/工具 |
| 某方法全 1/短读 | 访问路径问题 | 写前解决；暂不写 |
| PCH `/dev/port` 可读、STS/EN 有窗口 | 0x6F 门控更可信 | 记录；不改变 B1 阻断 |
| PCH 不可读 | 只读限制 | 不影响主决策；不要改权限 |
| 指纹 USB WBDI `06CB:00D4` 枚举 | 与 macOS 一致（已预答） | E4 不是其数据 IRQ/reset/power；sideband 仍 L3；不是 boot 理由 |
| 指纹 I2C/SPI 枚举 | 该总线有设备 | 必须查其 `_CRS` 是否用 E4（本机静态表没有 324） |
| 无指纹设备 | 不能推出无 sensor | 可能 BIOS/EC 关闭/未暴露；实际指纹已确认是 USB |

**G2 不是 B1 的 GO。** 即使全部“支持”，B1 仍需 §2.2 的 I1–I6 与完整备份/回滚/
用户单独授权。

---

## 7. 什么情况下这次 boot 不必要

| # | 条件 | 为什么不需要 boot | 证据/动作 |
|---:|---|---|---|
| U1 | 用户接受 C 作为终局；不需要 B1；不需要 TB4 hotplug/wake、SD/RP wake 或任何 0x6F wake | boot 的唯一操作价值是 B1/精准修复；没有需求就没有决策价值 | Stage 0 用户访谈；`pmset`/日志；保持 C。**注意 C 的代价未被证明为零**（TB4 hotplug/wake、睡眠功耗、Wi-Fi 未测） |
| U2 | **已满足**：指纹已在 macOS 识别为 Synaptics USB WBDI `06CB:00D4`（HS07/port 7）；ACPI SPI `FPNT` 是另一条关闭路径 | 若用户只问“指纹在不在/走哪条总线”，macOS 已回答；Linux 只做确认；**不要为指纹单独 boot** | `00-STAGE0-FINAL.md:22,113-114`；`A-fingerprint.md:14-25` |
| U3 | 公开数据命名了 E4 的物理网络，或拿到 G83/HR 的 OEM DSDT/SSDT/boardview | R1/R10/N1 已被公开数据回答 | B3/C3/G3；boardview/服务手册 |
| U4 | 手动 `/dev/mem` 命令/时间被找回并解释（如 `dd bs=4 skip=<address>` 块单位错） | R6 的核心已关闭；method comparison 只剩确认 | shell history/聊天记录/命令取证 |
| U5 | E16 的 PADCFG/ownership 已由公开 RVP/BIOS 表或同型 dump 给出 | R4 的当前值已知；boot 只重复 | 公开表/同型 dump |
| U6 | 有 Windows 安装/trace 或 G83/HS OEM ACPI dump | 可回答 consumer/差异，不需要 Linux | Windows ACPI trace；sibling dump |
| U7 | 用户明确放弃 B1/精准修复，只想保持 C | 没有后续写实验；boot 只增加知识 | 用户决定；记录 |
| U8 | Secure Boot/BIOS 阻止 SystemRescue，且用户不授权改固件设置 | boot 被阻断；不为实验改 BIOS | 停止；报告 |
| U9 | C 已抑制风暴，用户对当前状态满意，且不需要 SD/RP wake、TB4 hotplug/wake | 与 U1 相同；boot 不改变现状；但 TB4/睡眠功耗/Wi-Fi 仍未测，不能声称 C 零代价 | `pmset`/日志；保持 C；如需 TB4 结论，另做 macOS 侧控制测试 |
| U10 | 用户不愿承担一次 Linux boot 的时间/风险 | 决策价值低于成本 | 停止；保留 C |

> 注意：U2 **已经满足**（指纹是 USB `06CB:00D4`），所以它不再是“boot 的理由”；
> 它只关闭 R1。如果用户仍要 B1，E16/consumer/level/SANV 仍需 Linux。U3/U6 若同时回答
> E16/consumer，才可能完全替代 boot。C 的 TB4/睡眠功耗/Wi-Fi 代价不在本 boot 的能力内，
> 需要 macOS 侧控制测试；不要用“USB 正常”替代。

---

## 8. 完整 DSH Go 提示词（中文，逐步，一次一条命令）

> 以下整段可复制给手机端 DSH Go / ChatGPT。它应**只给一条命令**，等用户贴回输出后
> 再给下一条；不自行改代码、不执行写操作、不建议装包/改 BIOS。

```text
你是 Dynabook G83/HR GPE 0x6F 调查的手机端 DSH Go 助手。用户已批准“一次只读 Linux
boot”，但**没有**批准 B1 修复、没有批准任何寄存器写入、没有批准 S3、没有批准改
EFI/ACPI/BIOS/EC、没有批准安装软件。你只做一件事：按下面的步骤，一次给一条命令，
等用户贴回输出，再给下一条。不要合并命令，不要替用户执行，不要即兴发挥。

============================================================
0. 背景（只读结论，供你判断，不要向用户展开长篇）
============================================================
- GPE 0x6F 是 Intel 2-tier 共享 GPIO GPE；GPP_E_4（ACPI group14/pin4、GPIO324、
  Linux pin230）是唯一观测到 STS=1 & GEN=1 的非 direct pad。
- 本机 BIOS 8.60（DSDT OEM rev 0x20230620）；G83/HS sibling 是 8.90（0x20240103），
  公开报告清 GEN bit4 后 gpe6F 129→0/s。
- 指纹已在 macOS 确认为 Synaptics USB WBDI 06CB:00D4（xHCI HS07/port 7）；ACPI SPI
  FPNT 是另一条被 FPTT=0 关闭的路径。E4 不是其数据 IRQ/reset/power。**本次不再把
  “指纹枚举”当启动理由**，只做确认。
- 本次只读 boot 的目标：GPIO324 consumer、E4 RX/STS/GEN 与 gpe6F 的时间关系、E16 状态、
  PCH GPE0 0x6F 直接读可行性、手动 0xFFFFFFFF 方法对照、本机 vs G83/HS 公开值、
  SANV/ACPI overlay。
- 本次**不能**证明因果、不能证明 GEN 可写、不能证明 S3/macOS、不能命名物理网络。
- 脚本是 UNAUDITED 设计稿；只有独立审计通过且哈希匹配时才执行。若用户手里的脚本
  哈希与下面不一致：停止，不要运行。下面的哈希是 **UNAUDITED 草稿哈希**；F v3 审计
  若改动了脚本，以审计报告哈希为准，并先把本提示词的两处哈希替换后再执行。

============================================================
1. 安全边界（必须逐条遵守）
============================================================
只读：
- 不写 /dev/mem、/dev/port、sysfs、debugfs、PCI、EC、EFI、内置 SSD。
- 不执行 GEN0、CAGS、RW1C、devmem 写、setpci 写、gpioset、i2cdetect、modprobe/rmmod。
- 不安装/不编译任何东西；不联网；不改 BIOS/Secure Boot。
- 不 S3/不挂起/不合盖；不跑 `echo mem > /sys/power/state`。
- 唯一允许的写入是 SD 卡上本次结果目录里的文件。
- 用户必须亲手做物理操作；你只给一步一条指令。

============================================================
2. 启动前（macOS，用户执行）
============================================================
步骤 2.1
把 e3b3_readonly_probe.py 放到 SD 卡的 gpe-diag/ 目录。SD 卡卷名通常是 <SD_LABEL>；
如果不同，用实际卷名。不要放到 4GB SystemRescue UDisk。

步骤 2.2
在 macOS 终端运行：
shasum -a 256 <SD_VOLUME>/gpe-diag/e3b3_readonly_probe.py
期望（UNAUDITED 设计稿哈希；审计后以审计哈希为准）：
faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01
如果哈希不一致：停止，不要继续。

步骤 2.3
推出 SD 卷（不要拔卡）：
diskutil eject <SD_VOLUME>

步骤 2.4
正常关机。给笔记本接 AC 电源。保持 SD 卡在卡槽；插好 4GB SystemRescue UDisk。

============================================================
3. 启动 SystemRescue（用户执行）
============================================================
步骤 3.1
开机按 F12（无效试 Fn+F12）；选 UEFI: UDisk（4GB SystemRescue）。
不要选 <PHONE_LABEL>，不要选内置 SSD。

步骤 3.2
在 SystemRescue 启动菜单高亮默认项，按 e（若提示则按 Tab）编辑；找到以 linux 开头
的行，在行末加一个空格和：
iomem=relaxed
按 Ctrl+X（或 F10）启动。不要改其他内核参数。

步骤 3.3
进入 root shell 后运行：
cat /proc/cmdline
必须看到 iomem=relaxed。没有就停止，关机报告。

============================================================
4. 挂载 SD、复制脚本、校验（Linux）
============================================================
步骤 4.1
lsblk -o NAME,SIZE,TYPE,MOUNTPOINT
找到 29GB 的 SD 卡（通常是 mmcblk0，分区 mmcblk0p1）。不要挂载 4GB UDisk。

步骤 4.2
mkdir -p <SD_MOUNT>

步骤 4.3
mount /dev/mmcblk0p1 <SD_MOUNT>
如果 mmcblk0p1 不存在，按 4.1 的输出替换为 SD 的实际分区；如果已自动挂载，直接用
它的挂载点，不要重复挂载。

步骤 4.4
mount | grep ' <SD_MOUNT> '
确认挂载的是 SD；如果显示的是 4GB UDisk 或内置 SSD：立即 umount，停止。

步骤 4.5
df -h <SD_MOUNT>
确认容量是 29GB 级别，不是 4GB。

步骤 4.6
mkdir -p <LINUX_TOOLS>

步骤 4.7
cp <SD_MOUNT>/gpe-diag/e3b3_readonly_probe.py <LINUX_TOOLS>/

步骤 4.8
sha256sum <LINUX_TOOLS>/e3b3_readonly_probe.py
必须等于：
faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01
不一致：停止，不要运行。

步骤 4.9
mountpoint -q /sys/kernel/debug || mount -t debugfs none /sys/kernel/debug
如果失败：记录，继续；不要安装任何包。

============================================================
5. 创建本次输出目录（SD 上，精确路径）
============================================================
步骤 5.1
OUT=<SD_MOUNT>/gpe-diag/e3b3-$(cat /proc/sys/kernel/random/boot_id | cut -c1-8)-$(date -u +%Y%m%dT%H%M%SZ); mkdir -p "$OUT"; echo "$OUT"
把打印出来的路径记下来；后面所有命令都用它。若 shell 变量丢失，用这个打印值替换 $OUT。

步骤 5.2
df -h "$OUT"
必须显示 SD 的容量/挂载点；如果显示 tmpfs 或 /：停止，说明 $OUT 不在 SD 上。

============================================================
6. Plan-only（绝不打开 /dev/mem 或 /dev/port）
============================================================
步骤 6.1
timeout 300 python3 <LINUX_TOOLS>/e3b3_readonly_probe.py --plan-only --outdir "$OUT/plan"

步骤 6.2
cat "$OUT/plan/e3b3-plan.txt"
必须确认：
- DSDT sha256 = b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c
- cmdline 含 iomem=relaxed
- INT34C5:00 覆盖 0xfd6a0000-0xfd6affff
- 六个 target_*（padcfg0/padcfg1/sts/en/hostsw/padown）全部 OK
- GNVS NVS/SANV NVS 为 OK（若解析成功；失败只记录，不阻止 MMIO）
- boot_id 非空
- /dev/mem 存在（mode 显示）；/dev/port 存在与否只影响 PCH 直接读
任何一项失败：停止，关机，保留 $OUT，报告。不要改内核参数重试。

============================================================
7. 主 run（一次采集；只读）
============================================================
步骤 7.1
timeout 900 python3 <LINUX_TOOLS>/e3b3_readonly_probe.py --outdir "$OUT/run" --seconds 30 --pch-seconds 5
等待完成（约 1-2 分钟）。不要按键、不要合盖、不要插拔设备。

步骤 7.2
tail -120 "$OUT/run/e3b3.txt"
把最后 120 行贴回。重点看：
- conclusion=ok（若 partial:no-devmem：保留结果，停止 MMIO，不要改权限/重试）
- consumer_flags.any_consumer（true 也不要写，只记录）
- gpe6F_rate_per_s（约 352 或 0，都记录）
- E16 classification
- MISCCFG decoded
- PCH available/summary
- fingerprint summary
- comparison

如果脚本报 refused:*：停止，关机，保留 $OUT。
如果机器挂起/无响应超过 5 分钟：长按电源关机；保留 SD；报告；不要反复重启。

============================================================
8. 可选（默认跳过）：15 s 指纹按压（只读）
============================================================
指纹已在 macOS 确认为 Synaptics USB WBDI 06CB:00D4；E4 不是其数据 IRQ/reset/power。
**默认不要跑这一步。** 只有用户明确要求“按指纹时 E4 是否变”的行为采样时才执行；
它不是指纹身份证据，也不能命名 E4。
步骤 8.1
timeout 300 python3 <LINUX_TOOLS>/e3b3_readonly_probe.py --phase fingerprint --seconds 15 --markers --skip-capture --skip-methods --skip-sweep --skip-controls --skip-sanv --skip-pch --outdir "$OUT/fingerprint"
脚本会打印：
MARK t=5s: PRESS and hold the fingerprint area now
MARK t=10s: RELEASE the fingerprint area
用户在 5s 标记后按住指纹区域，10s 标记后松开；不要按电源键，不要合盖。

步骤 8.2
tail -80 "$OUT/fingerprint/e3b3.txt"
贴回。若 sampling failed：保留，不重试。

============================================================
9. 校验、保存、关机
============================================================
步骤 9.1
cd "$OUT/run"
sha256sum -c SHA256SUMS
必须全部 OK。任何 FAILED：不要改文件；记录并报告。

步骤 9.2
如果跑了第 8 步：
cd "$OUT/fingerprint"
sha256sum -c SHA256SUMS

步骤 9.3
cd /
sync

步骤 9.4
umount <SD_MOUNT>
如果 busy：cd / 后再试；不要强制卸载/不要拔卡。

步骤 9.5
poweroff

步骤 9.6
拔下 4GB SystemRescue UDisk；SD 卡留在卡槽；开机进 macOS。
如果又进 SystemRescue：F12 选内置 SSD/macOS。

============================================================
10. macOS 侧验证与保留
============================================================
步骤 10.1
ls <SD_VOLUME>/gpe-diag/
找到 e3b3-<bootid>-<timestamp> 目录。

步骤 10.2
cd <SD_VOLUME>/gpe-diag/e3b3-<bootid>-<timestamp>/run
shasum -a 256 -c SHA256SUMS
必须全部 OK。

步骤 10.3
如果跑了指纹 phase：
cd <SD_VOLUME>/gpe-diag/e3b3-<bootid>-<timestamp>/fingerprint
shasum -a 256 -c SHA256SUMS

步骤 10.4
把整个 e3b3-* 目录复制到 Mac 上保留（不要覆盖现有文件），并报告这些路径：
- $OUT/plan/e3b3-plan.txt
- $OUT/run/e3b3.txt
- $OUT/run/e3b3.json
- $OUT/run/SHA256SUMS
- $OUT/run/samples/sample-baseline.csv
- $OUT/run/samples/sample-pch.csv
- $OUT/run/acpi/acpi-tables.sha256
- $OUT/run/capture/（pinctrl/gpioinfo/dmesg/指纹）
- $OUT/fingerprint/（若有）

============================================================
11. 停止条件（任一命中：停止，不再读，保留结果）
============================================================
- 脚本哈希不匹配。
- DSDT 哈希不匹配。
- /proc/cmdline 没有 iomem=relaxed。
- target 地址不被 INT34C5/6 覆盖，或落在 System RAM。
- /dev/mem 打开失败（partial:no-devmem）：停止 MMIO；不要改权限/重试。
- 目标读回 0xFFFFFFFF 且第二方法不一致：停止解释。
- consumer_flags.any_consumer=true：只读完成；不要做任何写实验。
- RX 随机翻转：保存 CSV；不要写。
- SD 满/写失败：停止；不要删其他文件。
- 任何步骤要求写寄存器/改 EFI/ACPI/BIOS/EC/S3：停止。
- 机器挂起/无响应 >5 分钟：长按电源关机；保留 SD；报告。

============================================================
12. 禁止事项（重复强调）
============================================================
- 不写 /dev/mem、/dev/port、sysfs、debugfs、PCI、EC、EFI、内置 SSD。
- 不执行 GEN0、CAGS、RW1C、devmem 写、setpci 写、gpioset、i2cdetect、
  modprobe/rmmod/insmod。
- 不安装/不编译/不联网；不 fwupd/flashrom/nvram/bless。
- 不 S3/不挂起/不合盖；不按电源键测试 wake。
- 不改 BIOS/Secure Boot；不为实验改固件设置。
- 不把 --outdir 设为 /dev（脚本会拒绝；也不要尝试）。
- 不把“只读”当“可以写”；任何不确定的命令先停。

============================================================
13. 回报模板（用户贴回）
============================================================
1) 脚本 SHA256：
2) DSDT SHA256 + cmdline：
3) plan 的六个 target 检查 + NVS 检查：
4) run 的 conclusion：
5) consumer_flags：
6) gpe6F_rate_per_s / RX / STS / GEN 摘要：
7) E16 classification：
8) MISCCFG decoded：
9) PCH available/summary：
10) fingerprint summary（USB/I2C/SPI/HID/ACPI 候选）：
11) comparison（BIOS/board/寄存器）：
12) SHA256SUMS 校验结果：
13) 结果目录路径：
14) 任何异常/停止条件：

如果任何一步与本提示词冲突，以“只读、可回退、先停”为优先。
```

---

## 9. 结果保留与验证

1. **目录即证据**：`boot_id` + UTC 时间戳唯一；JSON 内保存完整 `boot_id`、脚本 hash、
   DSDT hash、`/proc/cmdline`、`/proc/iomem` 相关行。
2. **SHA256SUMS**：每个输出目录一份；`sha256sum -c` / `shasum -a 256 -c` 必须全 OK。
3. **ACPI 表副本**：`run/acpi/` 保存本次运行时表；`acpi-tables.sha256` 可对照
   `b97a49fa…` 与 dynamic 表。
4. **原始 CSV**：`sample-baseline.csv`、`sample-pch.csv`、可选 `sample-fingerprint.csv`；
   不要只保留摘要。
5. **失败也保留**：`refused:*`/`partial:*`/`error:*` 的 JSON/TXT 都要保留；不要重跑覆盖。
6. **复制到 Mac**：保留原 SD 目录；复制一份到 Mac 工作区；报告路径与哈希。
7. **不要编辑原始 JSON/CSV**；分析用派生文件，原始文件只读。

---

## 10. 文件、哈希与复现

### 10.1 本设计交付物

| 文件 | 说明 |
|---|---|
| `phase4/E-linux-plan-v2.md` | 本文（设计/判读/DSH 提示词/审计规范） |
| `phase4/scripts/e3b3_readonly_probe.py` | **UNAUDITED** 设计稿；审计前不得执行 |

### 10.2 哈希（以最终文件为准）

| 文件 | SHA256 | 备注 |
|---|---|---|
| `phase4/scripts/e3b3_readonly_probe.py` | `faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01` | **UNAUDITED 草稿**；1885 行；审计后如改字节必须更新 |
| `phase4/E-linux-plan-v2.md` | 见交付摘要 | 本文 |

### 10.3 复现命令（只在审计后、只读）

```bash
# 语法检查（不执行脚本；不产生 __pycache__）
python3 -c "p='phase4/scripts/e3b3_readonly_probe.py'; compile(open(p).read(), p, 'exec'); print('syntax OK')"

# 哈希
shasum -a 256 phase4/scripts/e3b3_readonly_probe.py

# 静态禁止项检查（应只命中注释/文档字符串）
grep -nE "pwrite|os\.write|O_RDWR|O_WRONLY|PROT_WRITE|ioctl|setpci|outb|gpioset|i2cdetect|modprobe|rmmod|shell=True|os\.system" \
  phase4/scripts/e3b3_readonly_probe.py
```

> 注意：`grep` 会命中脚本头部的安全说明（“No pwrite/...”）。审计时应区分注释与代码。
> 真正的代码路径只有 `open(..., "w")` 写 `--outdir` 结果文件、`os.open(..., O_RDONLY)`
> 读 `/dev/mem`/`/dev/port`。

---

## 11. 引用（本地路径/行号）

| 来源 | 用途 |
|---|---|
| `phase3/PHASE3-REPORT.md` §1/§7b/§11/§12 | 综合结论、Stage 0、E3b-2 价值、下一步 |
| `phase3/I3-experiment-value.md` §2/§3/§7/§8 | 决策表、M1–M13、Tier A、对 H2 的更正 |
| `phase3/H3-runtime-consumers.md` §2–§7 | 0x8C、GNUM/PINR、SANV、`_L6F`、pin 230/line 324 |
| `phase3/F3-intel-pinmap.md` §2/§4/§6/§7/§10 | 地址/字段/0x6F/STS 语义/反证检查 |
| `phase3/G3-public-cases.md` §0/§2/§3 | G83/HS 8.90、GEN0 公开结果 |
| `phase3/D3-windows-drivers.md` §4/§6 | 指纹 USB WBDI、无 E4 consumer |
| `13-E3B-COMPREHENSIVE-AUDIT.md` §4/§5/§11/§12 | 0xFFFFFFFF、物理候选、T1–T5、脚本审计 |
| `14-NEXT-EXPERIMENT-PLAN.md` §2–§5 | E3b-2 旧计划/判读/停止条件 |
| `E3B2-LINUX-HANDOFF.md` §2–§7 | 旧交接/命令/判读 |
| `scripts/e3b2_readonly_probe.py` | 旧脚本；本设计裁剪/增补的基础 |

公开来源（访问 2026-11-28）：

- `soimy/dynabook-g83hs-acpi-fix`（G83/HS，BIOS 8.90，`STS=0x14`、`GEN=0x10010`、
  GEN0 129.29→0/s）。
- `xiananliu/g83-11gen-hackintosh-tahoe-efi`（G83/HS macOS EFI；RP `_PRW` only）。
- Intel 500 Series On-Package PCH Datasheet Vol 1/Vol 2（`631119-007`/`631120-002`）：
  `PADCFG0/1`、`PAD_OWN`、`HOSTSW_OWN`、`GPI_GPE_STS/EN`、`GPE0_STS[127:96].bit15`。
- EDK2 TigerlakeSiliconPkg `GpioRegs.h`：`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`。
- Linux v6.18 `pinctrl-tigerlake.c` / `pinctrl-intel.c` / ACPICA `evgpe.c`/`hwgpe.c`。

---

## 12. 一句话给主会话

**如果用户仍要 B1/精准修复，就用一次合并的只读 boot（`--plan-only` → 主采集 →
校验/关机；默认不做指纹按压，指纹已确认为 USB `06CB:00D4`），把 E16、GPIO 324 consumer、
level/latch、SANV/overlay、PCH 直接读、方法对照和本机 vs G83/HS 一次收齐；
如果用户接受 C、不需要 B1，也不需要 TB4 hotplug/wake 等未测功能，就不要 boot
（但 C 的代价未被证明为零）。无论结果如何，B1 仍是 NO-GO，GEN0/S3/macOS/回滚需要单独授权。**
