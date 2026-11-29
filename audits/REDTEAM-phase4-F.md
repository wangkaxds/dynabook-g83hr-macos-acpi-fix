# F — Phase 4 independent red team (read-only)

> **只读声明**：本报告没有打开 `/dev/mem`/`/dev/port`，没有读写任何寄存器、sysfs、EFI、
> config.plist、SSDT、ACPI、BIOS、EC，没有改电源设置，没有重启/进入 Linux，没有安装第三方
> kext，没有执行 soimy 仓库的任何脚本/AML/安装器。只做了本地文件读取、公开仓库只读阅读、
> 以及对已有捕获的算术复核。唯一写入是本文件。未修改任何其他 agent 的报告。
>
> **审计时点**：2026-11-28。`phase4/` 下只有 `PHASE4-BRIEF.md`、`00-STAGE0-FINAL.md`、
> `PHASE4-REPORT.md`、`sources/`；**A–E 五份报告尚未落盘**。因此本报告审计 Phase 3/4 现有
> 文本，并为 A–E 给出验收清单；A–E 到达后需按 §6 复核，不能把本报告当作对它们的审计。
>
> **证据等级**：**L1** 直接观测（文件/行号/字节/URL 原文）；**L2** 高置信（多源且路径闭合）；
> **L3** 假设（给出反证方法）；**L4** 已排除/应拒绝的表述。

---

## 0. 结论（先看这里）

**总判定：C 继续作为唯一可部署基线；B1 仍为 NO-GO，且不因 G3 的 G83/HS 成功案例而放宽。
Phase 4 目前只有 Stage 0 收尾和占位合成，A–E 未落盘，不能声称“六份独立报告已完成”。**

三个最需要纠正的推理问题：

1. **指纹物理存在被错误地当作 E4 候选 #1 的支持证据。** `FPTT=0` 只关闭 ACPI SPI `FPNT`
   设备；本机 DSDT 的 `FPNT` 明确在 `SPI1` 下，`_CRS` 使用 `GFPS`（GpioIo output）和
   `GFPI=GPP_E_3`（GpioInt level active-low），**E4 不在 `_CRS` 里**。如果物理传感器就是
   `FPNT` 设备，它的 ACPI IRQ 是 E3，不是 E4；如果它是 USB/I2C 侧带，E4 更没有理由连到它。
   更关键的是：**E4 当前为高**；一个“存在即拉低”的指纹 detect 与观测相反，而“无触摸面板
   则 TPNLDT 拉高”与观测一致。Stage 0 把指纹从 #2 提到 #1 的排序，缺少电平方向上的支持。
2. **G83/HS 的成功只证明“同寄存器值 + 同机制”在 sibling Linux 上有效**，不证明同板级网络、
   同 BIOS 表、同 macOS 行为。G83/HS 是 BIOS 8.90、Linux 7.2.15、awake-only 用户态服务；
   本机是 BIOS 8.60、macOS、S0ix。本机 DSDT OEM revision 是 `0x20230620`，soimy 服务要求
   `0x20240103`；**仅凭这一点，该服务就会拒绝本机**。
3. **B1 的“精准 mask”设计仍有实现级缺陷**：`_L6F` 是 `NotSerialized` 却共享 `GATN` 计数器；
   `GEN0` 的精确 guard 只接受 `0x00010010`，任一其他位变化就永久 3-strike 停止；失败后
   `_L6F` 仍在、0x6F 仍使能，**失败的 B1 比 C 更糟**；备份只有 `OC/`，没有 `EFI/BOOT` 和
   USB test ESP。设计本身不能成为放宽 NO-GO 的理由。

---

## 1. 总判定表

| # | 被审计的主张/问题 | 判定 | 证据等级 | 依据（本地/公开） | 需要做什么 |
|---:|---|---|---|---|---|
| 1 | 机器是 dynabook G83/HR，BIOS 8.60；`PCR10N` 是 SKU，`A010D/0001` 是 baseboard，`FCRYSY*` 是 PCB 家族 | **PASS** | L1/L2 | `phase3/A3-board-identity.md`；J3 §3.1；`DataV1.bin` strings | 保持 A3 的字段修正；不要再写“board PCR10N” |
| 2 | GPP_E_4 的芯片侧身份、地址链、位域 | **PASS** | L1/L2 | DSDT `GPCL[14]` 10097–10106；`GADR/GNMB` 10401–10429；E3b 六值 | `PADBAR` 用 `0x700`（不是 `0xA70`）；E16 的 `PAD_OWN` 读 0x44/0x48 两地址 |
| 3 | E4 → GPIO 2-tier → PCH GPE 0x6F 的机制 | **PASS（机制）**；因果 **L3** | L2/L3 | `GGPE` 10431–10464；`GPE0 0x186D/0x187D`；G3 A1 | 仍需同 boot 清源实验；`MISCCFG`、PCH 0x6F 原始 STS/EN 未读 |
| 4 | “E4 是唯一 `STS&GEN=1` 源” | **PASS（限定）**；绝对表述 **FAIL** | L1（限定）/L3（绝对） | 13 组被扫、5 组 `sts_off=0xFFFF` 跳过；E16 `GEN=1/STS=0` | 写“在 13 个声明组、dword0、单快照内唯一候选”，不要写“系统唯一” |
| 5 | “无 ACPI 引用 ⇒ 无运行时消费者” | **FAIL（推理）**；限定结论 PASS | L1（限定）/L3（消费者） | C2 的 tag 错误；H3 25 descriptors 无静态 324；SANV/SMM/EC/driver/dynamic 未闭合 | 只能写“捕获的 ACPI 表中无 g14p4 引用” |
| 6 | “没有驱动能认领 E4” | **FAIL** | L4 | Linux `intel_gpio_request_enable()` 只查 `PAD_OWN`；`PAD_OWN=0` 允许 raw GPIO request | 改为“mainline Linux 不会把它当 IRQ；普通 GPIO request 可成功；未观测到 consumer” |
| 7 | 板级物理网络（fingerprint/touchscreen/smartcard/SATA/strap） | **UNCERTAIN** | L3 | B3 无公开 boardview；G3 `board_signal_identified:false` | 保持 L3 工作清单，不排序为概率 |
| 8 | “物理指纹存在 → 指纹辅助网络 #1” | **FAIL（排序/措辞）** | L3 at best | `FPNT` 在 SPI1；`_CRS` 用 `GFPS`/`GFPI=E3`；若 E4 是低有效指纹 detect，E4 高与“存在即低”矛盾 | 降为 L3 弱候选；把 touchscreen detect 的形态证据并列或排前；删除“presence strong” |
| 9 | `FPTT=0` = 本机没有指纹硬件 | **FAIL** | L4 | 用户目视有传感器；`FPTT=0` 只使 `FPNT._STA=0` | 写“ACPI SPI 指纹设备被禁用”，不写“无指纹硬件” |
| 10 | G83/HS 的 129.29→0/s 可作为本机 B1 的证明 | **FAIL（作为本机证明）**；sibling L2 | L2（sibling）/L3（本机） | G3 A1 JSON/SSDT；本机 DSDT revision 不同；Linux-only | 用 §2.2 的四层区分；只承认“同寄存器值/同机制”，不承认同 net/同 BIOS 表/同 macOS |
| 11 | E16 已被充分处理 | **FAIL（未充分）** | L3 | E16 `GEN=1/STS=0`，PADCFG/ownership 未读；`ISH_GP_7` 只是默认名 | T1/F2 定性；B1a 不能部署；B1b/B1c/B1d 书面选择 |
| 12 | B1 会“重新使能 0x6F” | **条件成立，不能写成必然** | L2/L3 | macOS 是否 auto-enable 0x6F 未证；G2 T2b 的 S1a/S1c 未做 | 改为“若 macOS 因 `_L6F` 存在而 auto-enable 0x6F，则……”；T2b 先做 |
| 13 | `#20 GGPE 0x6F→0x69` 在 C 下是死代码 | **FAIL（过宽）** | L1 | DSDT 8517–8594 的 `PPRW` 仍调用 `GGPE`；RP01/RP09/RP21 等 `_PRW` 仍可返回 0x69；`PPRW` 是否定义取决于 `RPNB/RPN2/WWRP` 条件 | 改为“对 #16–#19 改名的四个 `_PRW` 是死代码；其他 `PPRW` 消费者必须逐项核对，不能证明全局死代码”；B1 测试必须关 #20 |
| 14 | 14:20 是 S0ix Deep Idle，不是 hibernate | **PASS** | L1/L2 | `pmset` 59 s、`lastSleepType='Deep Idle'`、`hibernateState=0`；`00-STAGE0-FINAL.md` | 保持；不要把 S0ix 与 S3 混用 |
| 15 | S3 持久性是 B1 的关键门 | **部分错位** | L2 | 本机实际 sleep 路径是 S0ix；S3 可能不可达；S0ix resume 未测 | 把 T3 改为“S0ix resume（以及 S3 若可用）”；不要只测 S3 |
| 16 | Wake loss 是 B1 相对于 C 的新增风险 | **不准确** | L2/L3 | C 已移除 0x6F handler；若 macOS 因此不派发 0x6F，E4 的 wake 在 C 下也已丢失（未逐项测）；B1 反而可能恢复其他 0x6F wake | 改为“B1 vs C 的净变化”；列出 E4 loss 已是 C 的机制代价，B1 的新增风险是 E16/写失败/解释器 |
| 17 | macOS 会执行 `_L6F` wrapper、维护 enable mask | **未证** | L3 | 公开 macOS GEN0 案例为 0；C 的 `_L6F→XL6F` 是社区 TB hotplug 做法；计数器只证明 GPE 在派发 | T2b 控制 cell；不要把 Linux ACPICA 外推 |
| 18 | B1 失败可回滚，失败不比 C 差 | **FAIL（设计）** | L2 | 3-strike 后 `_L6F` 仍在、0x6F 仍使能；备份只有 OC，无 EFI/BOOT/USB test ESP | 两级安装/失败即 mask 0x6F 或回 C；补齐完整 ESP + USB test ESP + 回滚演练 |
| 19 | C 的实际代价“很可能为零” | **UNCERTAIN**；I3 的“很可能”过强 | L3 | 只测了 SD 不唤醒；TB4 hotplug/wake、WiFi/WWAN wake、sleep power、Wi-Fi stability 未测；`Last wake source` 含 0x6F | 改写为“未证明为零”；补 TB4/WiFi/WWAN 的用户访谈与（需授权的）对照 |
| 20 | B1 当前应保持 NO-GO | **PASS** | L2/L3 | E16/S0ix/macOS/rollback/#20/T2b 未闭合；G3 只部分关闭 GEN 可写 | **NO-GO 不变**；见 §5 的最低门 |

---

## 2. 逐项审计

### 2.1 指纹传感器 vs GPP_E_4 的板级网络

**结论：报告在“`FPTT=0` 不等于无硬件”这一点上是对的；但在“物理存在 → E4 候选 #1”的排序上过度了。**

本地 DSDT 的事实（L1）：

- `Device (FPNT)` 在 `\_SB.PC00.SPI1` 下（`DSDT.dsl:64893`）。
- `_HID` 按 `FPTT` 返回 `FPC1011/FPC1020/VFSI6101/VFSI7500/EGIS0300/FPC1021`（`:64900` 附近）。
- `_STA` 仅当 `FPTT != 0 && SPIP == 1` 时返回 `0x0F`（`:64936-64944`）；本机 `FPTT=0`，所以
  `FPNT._STA=0`。
- `_CRS` 的 `GpioIo` 用 `GFPS`（`IoRestrictionOutputOnly`，power/reset），`GpioInt` 用
  `GFPI`（Level, ActiveLow, ExclusiveAndWake）；`GNUM(GFPI)=GPP_E_3`（`:64946-64980`；
  GNVS `GFPI=0x090E0003`）。
- **E4 不在 `FPNT._CRS`/`_PRW`/`_DSM` 中。** E4 是 GPIO input/level/active-high/SCI；
  `GFPS` 是 output；`GFPI` 是 GpioInt active-low。三者不是同一个信号。

因此：

1. 如果物理指纹就是 `FPNT` 描述的 SPI 设备，它的 ACPI IRQ 是 **E3**，power/reset 是
   `GFPS`（当前为 0），**不是 E4**。
2. 如果物理指纹是 USB/I2C 侧带（brief 的猜测），它的中断不走 GPP_E 的 SCI，E4 更不可能是
   它的 IRQ。
3. “GPP_E 是指纹 SPI1 组、E4 紧邻 `GFPI=E3`”只是**拓扑邻近**，不是连通性。SPI1 的
   E1/E2/E8/E10–E13 与 E4 同组，但 E4 的 `PMODE=0` 是 GPIO，不是 SPI1 的 native 功能。
4. **电平方向**：本机 E4 为高。若指纹存在且用低有效 detect，E4 应为低；观测为高，和
   “指纹存在”矛盾（除非传感器未连接/未供电，或 E4 是另一种信号）。相反，本机无触摸面板，
   `TPNLDT-P3N` 低有效 detect 应 idle 高，和 E4 高一致。C3 的 C1 在“命名+形态”上仍比 C2
   强；Stage 0 把 C2 提到 #1，缺少电平方向的支持。

**要求**：A-fingerprint 必须把“物理存在”与“E4 连通性”分开；不得用“presence strong”作为
等级；必须给出指纹机 vs 非指纹机的 E4/GFPS 判别测试，以及 FFC pinout/连通性测试（需授权）。
在拿到连通性之前，指纹辅助只能是 L3 弱候选，不能排 #1。

### 2.2 G83/HS 成功案例的边界

**结论：G3 的报告本身写得克制；需要防止后续合成把它升级为“本机证明”。**

G3 A1 的事实（L1/L2，`phase4/sources/soimy-dynabook-g83hs-acpi-fix/`）：

- `validation/awake-gpp-e4.json`：G83/HS、`A010D/0001`、BIOS 8.90、kernel 7.2.15；
  `STS=0x14`、`GEN=0x10010`、`PADCFG0 & 0x06BE3F00 == 0x00080100`；
  awake 10 s：`gpe6F` 129.29→0→130.55/s；`C3_ACPI` 0.23→50.47→0.35%；
  `board_signal_identified: false`。
- `acpi/SSDT-GPPE4.dsl`：`E4GR` 在 `LPCB+0x6A014C`，`E4EN` 是 `E4ER` 的 bit4；
  guard `LPCB==0xFD000000`、`GGPE(0x090E0004)==0x6F`、`PADCFG0` mask；
  `Store(Zero, E4EN)`；读回 `E4ER`。
- `fix/gpp_e4_fix.py`：用户态服务，`verify_machine()` 要求 G83/HS + BIOS 8.90 +
  DSDT OEM ID `TOSHIB`、OEM Table ID `A010D`、OEM revision **`0x20240103`**；
  通过 `acpi_configfs` 加载 read/disable/restore 三个 AML；有 boot-id ownership、flock、
  readback、cleanup；sleep 前 restore、wake 后 reapply。
- 本机 DSDT header 的 OEM revision 是 **`0x20230620`**（`Captures/.../DSDT.aml`，独立读取）；
  soimy 的 `verify_machine()` 会直接拒绝本机。这不是“同一个 BIOS 表”。

四层区分（必须写进任何 Phase 4 合成）：

| 层 | G83/HS vs G83/HR | 证据 | 等级 |
|---|---|---|---|
| 同寄存器值 | **是**：`STS=0x14`、`GEN=0x10010`、`PADCFG0` mask 一致 | G3 JSON + 本机 E3b | L1/L2 |
| 同机制 | **是（sibling）**：level-high GPIO input → SCI，`_L6F` 漏 E4，2-tier 0x6F | G3 + 本机 DSDT | L2（sibling）/L3（本机因果） |
| 同板级网络 | **未证**：G3 自己 `board_signal_identified:false`；无 boardview/continuity | G3 §9.3；B3 | L3 |
| 同 BIOS 表 | **否/未证**：8.90 vs 8.60；OEM revision `0x20240103` vs `0x20230620`；无 HS DSDT dump | soimy `verify_machine`；本机 DSDT header | L1（不同）/L3（表内容） |
| 同 macOS 行为 | **未证**：G3 是 Linux；无 macOS GEN0；A5 用 `_PRW` 而非 GEN0 | G3 §6.1/§9.1 | L3 |

G3 的 129.29/s 也提醒：**速率是 OS 派发环，不是硬件频率**；本机 352/s 与 sibling 129/s
的差异不改变机制，但也不能用 sibling 的数值预测本机。

### 2.3 E16、共享 0x6F、S0ix、wake loss、S3、macOS、rollback

**E16（L3，未充分）**

- `GEN=0x00010010`：bit4=E4，bit16=E16；`STS=0x14`：bit16=0；`HOSTSW_OWN=0x2080`：
  bit16=0（ACPI-owned）。E16 当前不贡献 0x6F，但它是“已使能、未断言”的第二个 orphan。
- 报告说 E16 = Linux pin 242 = `ISH_GP_7`；这是 **NF1 默认名**，不是板级用途证明。
  E16 的 `PADCFG0/1`、`PAD_OWN`、`HOSTSW` 之外的用途未读；`PAD_OWN` 宽度（2 vs 4 bit/pad）
  未定，必须读 `0x44` 和 `0x48` 两地址。
- B1a 保留 bit16 只保证“不破坏 E16”，不保证“E16 不会在未来断言”。B1 重新安装 `_L6F`
  并（若 macOS auto-enable）重新使能 0x6F 后，E16 是活的风暴候选；C 移除了 0x6F handler，
  若 macOS 因此不派发 0x6F，E16 也被压住。**B1 相对 C 的新增风险正是 E16 暴露**，不是 E4 本身。
- 结论：E16 未定性前 B1a 不应部署；B1b 会丢 E16 wake；B1c 需要 E16 owner；B1d（保持 C）
  是当前唯一安全选择。

**共享 GPE 0x6F（L2）**

- 0x6F 是 2-tier GPIO master；`_L6F`/`AL6F` 只服务 PSWP/WLWK/WWKP/PSW2 和 P0L6..P3L6；
  E4 不在其中。H3 的 8 个 `GPRW(GGPE(...))` 调用说明 0x6F 的使能可以来自**其它** wake pad，
  不是 E4 专属；这解释了“没有 E4 引用、0x6F 却使能”。
- 但不能证明 `#20` 是**全局**死代码：DSDT 8517–8594 的 `PPRW` 仍调用 `GGPE`；RP01/RP09/RP21
  等 `_PRW` 仍可返回 0x69（如 `DSDT.dsl:14064-14071`），`_L69`（`:27837`）存在。`PPRW`
  是否定义取决于 `RPNB/RPN2/WWRP` 条件，必须逐项核对；能成立的是“对 #16–#19 的四个
  `_PRW` 是死代码”，不能成立的是“#20 在 C 下全局无作用”。C 的 0x6F 使能路径没有被
  完全证明移除。
- 对 B1 测试：若保留 #20，恢复的 OEM `_PRW` 会返回 0x69 而不是 0x6F，测试 cell 被污染；
  B1 测试必须关 #20，并证明所有 `PPRW` 消费者的去向。

**S0ix vs S3（L2，关键错位）**

- 本机 14:20 的 sleep 是 **S0ix Deep Idle**（`IOPlatformSleepAction -> S0ixStandby`，
  `lastSleepType='Deep Idle'`，`hibernateState=0`），不是 S3/hibernate。`pmset` 的
  `standbydelay` 是 3 h/24 h，59 s 远未到。
- 报告和 G2 T3 把“S3/reboot 持久性”作为 B1 的阻断项；这在逻辑上没错，但**本机实际路径是
  S0ix**。S3 可能不可达（`S0ixStandby`/`SSDT-DEEPIDLE` 的存在表明系统走 S0ix）。真正要测的是
  **S0ix resume 后 GEN 是否被固件重写**，以及 `_L6F` wrapper 是否在 resume 后第一个 0x6F
  事件前执行。
- G3 的 s2idle 测试不能作为“永久 GEN0 跨 sleep 持久”的证明：JSON 里
  `e4_enabled_before_sleep:true`、`e4_enabled_after_resume:false`、
  `shared_6f_mask_restored:true`；服务在 sleep 前 restore、wake 后 reapply，且 sleep 期间
  mask 0x6F。它证明的是“服务能恢复/重放”，不是“GEN 位在固件 resume 后保持 0”。
- 要求：D-macos-precise-mask 必须把 T3 改写为“S0ix resume（以及 S3 若可用）”；E-linux-plan
  不应把 S3 作为唯一持久性测试。

**Wake loss（L2，比较基线错）**

- C 已经把 `_L6F` 改名为 `XL6F`，没有 0x6F handler；macOS 若因无 handler 而禁用 0x6F，
  则 **E4 的 wake 在 C 下也会丢失**，同时 PSWP/WLWK/WWKP/PSW2 的 0x6F wake 也丢失。
  B1 的“E4 GEN0 会丢 wake”不是 B1 相对于 C 的新增损失；B1 反而可能恢复其它 0x6F wake。
- B1 真正的新增风险是：E16 暴露、GEN 写失败/锁、macOS 不执行 wrapper、失败后 `_L6F` 仍在、
  #20/S0ix 交互。报告应把“wake loss”写成“B1 vs C 的净变化”，而不是“B1 vs OEM”。
- 用户侧的 C 代价候选不只是 SD：`_L6F` 在 Hackintosh 社区常用于 **Thunderbolt hotplug**；
  本机 config 的 #21 注释写“pair with SSDT-G83-L6FHPME”，但该 SSDT 是 `Enabled=false`。
  也就是说 C 可能影响 TB4 hotplug/wake，而 Stage 0 只测了 USB/SD，没有测 TB4。C 的
  “代价可能为零”不能成立，至少要把 TB4 hotplug/wake、WiFi/WWAN wake、sleep power、
  Wi-Fi stability 列为未测。

**macOS ACPI 解释器（L3）**

- 所有 auto-enable/dispatch 证据来自 Linux ACPICA；macOS 的 AppleACPIPlatform 是否在
  `_L6F` 存在时 auto-enable 0x6F、是否执行 wrapper、是否维护 enable mask，均未证。
- 反向证据：C 的 `_L6F→XL6F` 是社区 TB hotplug 做法，说明 macOS 会执行 `_L6F`（若存在）；
  A5 的 G83/HS Hackintosh EFI 用 `_PRW` 抑制而不是 GEN0，issue #7 仍有睡眠问题。这些是
  线索，不是 B1 可部署的证明。
- macOS 计数器 `GpeCount=345289`、`SciCount=345394`、boot 02:27:33、捕获约 12 h：
  平均约 **8/s**，远低于 352/s。若 0x6F 风暴在 C 下**持续**，计数应约 1500 万；因此
  计数器不支持“C 下持续 352/s 风暴”（或 0x6F 未被 enable），但不能排除短时风暴，
  也不证明 C 是原因或 C 代价为零。可以作为“C 目前没有持续 352/s 风暴”的 L2 旁证。

**失败回滚（L2，设计缺陷）**

- B1 的 `_L6F` wrapper 一旦安装，ACPI 不能运行时卸载；若 `GEN0` 失败（guard 不符、锁、
  RW1C、S0ix 重写），3-strike 后停止写，但 `_L6F` 仍在、0x6F 仍使能，风暴继续。用户只能
  改 config + 重启；若 boot 失败，需要 USB test ESP。当前备份只有 `OC/`，没有 `EFI/BOOT`，
  也没有 USB test ESP/回滚演练（J3 §3.8/§6.3；H2 §2.5.3）。
- **失败的 B1 比 C 更糟**：C 没有 handler，0x6F 不派发；B1 失败时 handler 在、0x6F 在、
  E4 GEN 未清。这个结论在 13/H2/G2 中已有；Phase 4 的 D 报告必须把它转成设计约束，而不是
  只写在风险表里。

### 2.4 “precise mask”设计审查（G2 §12）

**地址/bit 精确性：PASS（L1/L2）。** `GEN0(0x000E0004)` 的 `GGRP=14`、`GNMB=4`、
`GADR(14,5)=0xFD6A014C`、`GEN=+0x20=0xFD6A016C`、mask `0x10` 都可复核；`Local3` 的
`0xFD6A014C` 断言是好的 fail-closed 设计；写后读回也是对的。

**实现级缺陷（需要 D 报告修）：**

1. **`_L6F` 是 `NotSerialized`，但共享 `GATN`。** `GATN` 的 `Increment`/`Store` 不是原子；
   若 GPE 派发在多个 CPU 并发（macOS 未证），计数器会竞态。`GEN0` 是 `Serialized`，只序列化
   自己的调用，不保护 `GATN`。应把 `_L6F` 设为 `Serialized`，或用 ACPI Mutex 保护 `GATN`。
2. **精确 guard 太脆。** `If (LNotEqual (Local5, 0x00010010)) Return(0x06)` 只接受当前值。
   若 S0ix/固件/其它 agent 改变了 bit16 或任何其它位（例如 E16 被清、E2 被置），B1 永久
   拒绝写，风暴继续。fail-closed 是对的，但“永久不工作”不是安全的失败模式。应改成
   “bit4=1 且其它位按当前读回保留”的 mask 检查，或在 T4a 证明 RW 后用 1-bit field 写。
3. **3-strike 后永久停止。** 如果前三次失败是瞬态（读回竞争、power state、guard 暂时不符），
   之后条件恢复也不会再试。应使用“成功即 reset、失败指数退避/有限重试”，或在失败时进入
   明确的 fail-safe（见 #5）。
4. **没有调用 `XL6F`。** 设计复刻 `AL6F + P0L6..P3L6`；当前 OEM `_L6F` 确实只有这些
   （`DSDT.dsl:28729-28770`），但 BIOS 更新/分支变化会让复刻漂移。J3 §4.11 已建议
   `CondRefOf(\_GPE.XL6F)` 后直接调用；至少应有 `XL6F` 存在性 guard，缺失时 fail-closed。
5. **没有失败 fallback。** 三次失败后应能 mask PCH GPE0 0x6F（`0x187D` bit7）或回到 C 的
   行为；否则 `_L6F` 在、0x6F 在，等于“比 C 更糟”。更好的设计是**两级安装**：先装一个
   只清 GEN 的 `_INI`/boot 表（无 `_L6F`），确认 GEN=0 后再装 wrapper；或者先证明
   `GEN0` 成功再让 `_L6F` 生效（AML 不能动态卸载，但可以用 flag 让 wrapper 只调用 XL6F）。
6. **`OperationRegion`/`Field` 在方法内创建。** G2 的 `GEN0` 每次调用都创建 region/field；
   G83/HS 的工作 SSDT 把 `E4GR`/`E4PR` 定义在 scope 级（`acpi/SSDT-GPPE4.dsl:7-27`）。
   方法内创建命名对象在 ACPI 解释器上是否可重复、是否泄漏，未证；应改为 scope 级。
7. **dword RMW vs 1-bit field。** G2 用 `Store(Local6, GENX)` 写整个 dword；G83/HS 用
   `Store(Zero, E4EN)` 写 1-bit field。后者更不容易碰到其它位；前者在 GEN 是 RW1C 时
   写 1 到 bit16 可能清 E16。T4a 必须先证明 RW；若不能证明，使用 1-bit field + readback。
8. **没有 `CondRefOf` 保护 `GADR/GGRP/GNMB/CAGS`。** 这些 OEM 方法在当前 DSDT 存在，但
   BIOS 更新可能改名/删除；`External` 不等于运行时存在。缺失时方法 abort，wrapper 可能
   在清 GEN 前中止，风暴继续。应逐个 `CondRefOf`，缺失时走 fail-safe。
9. **`GATN` 在 root scope，名字冲突风险。** 若旧 SSDT 或另一个副本也定义 `GATN`/`GEN0`，
   ACPI 加载会冲突。pre-write 检查表已要求“无重复 GEN0/_L6F”，但应把 `GATN` 也纳入
   命名空间检查。
10. **读回判据过严。** `If (LNotEqual (Local7, Local6)) Return(0x07)` 要求整个 dword 完全
    等于写入值；若另一个 agent 同时改了别的位，读回不等，但 bit4 可能已经清成功。应以
    “bit4=0 且其它位未被本方法改变”为成功判据，并记录读回值供审计。
11. **没有处理 `GEN` 的写锁/SAI。** `PADCFGLOCK/TX` 锁的是 PADCFG，不必然锁 GEN；但
    `GEN` 是否受 SAI/固件保护未测。T4a 的 no-op 写是唯一办法；设计不能假设 RW。
12. **没有 `_WAK`/`_INI` hook。** 若 S0ix/S3 后固件重写 GEN，wrapper 只会在第一个 0x6F
    事件时清；风暴可能在 resume 早期发生。G2 说“不定义 `_WAK`，属于更大改动”；这可以
    作为范围限制，但必须把“resume 早期风暴”列为已知风险，并在 T3 专门测。

**结论：地址/bit 精确不等于可部署。** 上述 12 点中，1/2/3/5/6/7/8/10 是设计缺陷，不是
“未来优化”；它们会直接影响失败模式和安全性。D 报告必须逐条给出修正或明确接受理由。

---

## 3. Findings（按证据等级）

### L1 — 直接观测

- **F1**：`FPNT` 在 `\_SB.PC00.SPI1` 下；`_HID` 是 FPC/VFSI/EGIS 系列；`_STA` 由
  `FPTT`/`SPIP` 决定；`_CRS` 用 `GFPS`（GpioIo output）和 `GFPI`（GpioInt level active-low，
  `GNUM=GPP_E_3`）；E4 不在 `_CRS`。`DSDT.dsl:64893-64980`。
- **F2**：稳定 config 的 ACPI Add #9–#11（`SSDT-G83-GPEMASK`、`L6FHPME`、`L6FMASK`）
  全部 `Enabled=false`；Patch #16–#21 全部 `Enabled=true`；`#21` 是 `_L6F→XL6F`，
  `#20` 是 `GGPE 0x6F→0x69`。`Backups/stable-hardmask-20261127-1938/OC/config.plist`。
- **F3**：不能证明 `#20` 完全死代码：DSDT `8517-8594` 的 `PPRW` 仍调用 `GGPE`；RP01 的
  `_PRW` 在 `:14064-14071` 返回 `PPRW()`；`_L69` 在 `:27837` 存在。`PPRW` 是否定义取决于
  `RPNB/RPN2/WWRP` 等条件，必须逐项核对；**“#20 对四个改名 `_PRW` 是死代码”成立，
  “#20 全局死代码”没有证明**。C 的 0x6F 使能路径没有被完全移除。
- **F4**：本机 DSDT OEM revision 是 `0x20230620`；soimy `fix/gpp_e4_fix.py:39-43` 要求
  `0x20240103`。G83/HS 服务会拒绝本机；不是同一个 BIOS 表。
- **F5**：G3 JSON 的 `installed_sleep_test` 是 `e4_enabled_before_sleep:true`、
  `e4_enabled_after_resume:false`、`shared_6f_mask_restored:true`；服务在 sleep 前 restore、
  wake 后 reapply，不能证明“永久 GEN0 跨 sleep 持久”。
- **F6**：macOS `GpeCount=345289`、`SciCount=345394`、boot 02:27:33，捕获约 12 h →
  平均约 8/s；若 0x6F 风暴持续，计数应约 1500 万。**不支持“C 下持续 352/s 风暴”**；
  不能排除短时风暴，也不证明 C 是原因或 C 代价为零。
- **F7**：`SSDT-G83-L6FHPME`/`L6FMASK`/`GPEMASK` 虽然 disabled，但仍在备份里；启用
  `L6FHPME` 会定义 `_L6F` 并调用 `XL6F`+HPME，启用 `L6FMASK`/`GPEMASK` 会写 `0x187D`。
  它们不是 C，也不是“无害的旧文件”；是回归/不同机制风险。
- **F8**：`phase4/` 下 A–E 未落盘；`PHASE4-REPORT.md:11-12` 说“six independent reports
  live in phase4”，但实际只有 Stage 0/占位合成。合成不能在 A–E 到达前声称“六份完成”。

### L2 — 高置信

- **F9**：指纹物理存在不能加强 E4；`FPNT` 的 ACPI IRQ 是 E3，`GFPS` 是 output，E4 是
  input/SCI。若 E4 是“指纹存在即拉低”的低有效 detect，则观测到的高电平与指纹存在矛盾
  （除非传感器未连接/未供电，或 E4 是另一种信号）；而“无触摸面板则 TPNLDT 高”与 E4 高
  更一致。CANDIDATE-TABLE 的“presence strong”应删除；指纹辅助降为 L3 弱候选。
- **F10**：G83/HS 成功只支持“同寄存器值/同机制”；不支持同板级网络、同 BIOS 表、同 macOS。
  本机 DSDT revision 与 soimy 服务要求不同是 L1 反证；G3 自己 `board_signal_identified:false`。
- **F11**：C 的实际代价未证明为零；只测了 SD 不唤醒。TB4 hotplug/wake、WiFi/WWAN wake、
  sleep power、Wi-Fi stability 未测；`_L6F` 是社区 TB hotplug 路径，`L6FHPME` 被禁用。
  I3 的“很可能已经是零”应降为 L3。
- **F12**：B1 “重新使能 0x6F”是条件句，不是事实；macOS auto-enable 未证；T2b S1a/S1c
  必须先做。把“B1 会重新使能 0x6F”写成必然，会误导因果判断。
- **F13**：本机实际 sleep 是 S0ix，不是 S3；T3 只测 S3 会测错路径。需要 S0ix resume 的
  GEN/STS/gpe6F 读数，以及 resume 后第一个 `_L6F` 的时序。
- **F14**：B1 设计缺陷（§2.4）：`_L6F` NotSerialized + `GATN` 竞态；精确 guard 过脆；
  3-strike 永久停止；无 `XL6F`；无 `CondRefOf`；方法内 OperationRegion；dword RMW；
  读回判据过严；无失败 fallback。
- **F15**：备份/回滚不完整：只有 `OC/`，无 `EFI/BOOT`、无 USB test ESP、无回滚演练。
  对 config-only 的 C 够用；对 B1 boot 失败不够。
- **F16**：Wake loss 的比较基线错：C 已移除 0x6F handler；若 macOS 因无 handler 而不派发
  0x6F，E4 wake 在 C 下也已丢失（L3，未逐项测）。B1 的新增风险是 E16/写失败/解释器/
  rollback，不是“E4 wake 从有到无”；B1 可能恢复其他 0x6F wake，净效果要单独评估。

### L3 — 假设/未闭合

- **F17**：板级网络仍是未知；fingerprint/touchscreen/smartcard/SATA/strap 全是 L3。
  触摸屏 detect 的“命名+形态”证据不弱于指纹，Stage 0 的排序没有决定性证据。
- **F18**：E16 用途未知；`ISH_GP_7` 只是默认名；PADCFG/ownership 未读；E16 是否活 wake
  未知。B1a 不能部署。
- **F19**：S0ix/S3 resume 后 GEN 是否被固件重写、macOS 是否执行 wrapper、失败模式如何，
  均未证。
- **F20**：`MISCCFG`、PCH GPE0 0x6F 原始 STS/EN、SANV、正确的 `0x8C` parser、运行时
  SMM/EC/driver consumer 仍是缺口；E3b-2 脚本不覆盖这些（`14-NEXT-EXPERIMENT-PLAN.md:54-57`）。
- **F21**：手动 `/dev/mem` `0xFFFFFFFF` 的 command/address/width/boot 未知；`boot_id` 未记录，
  E3b 是否另一个 boot 未证。不要用它证明/否定 C。

### L4 — 应拒绝的表述

- **F22**：`FPTT=0` = 没有指纹硬件。**错**；只表示 ACPI SPI `FPNT` 被禁用，物理传感器存在。
- **F23**：E4 是 ACPI 描述的指纹 IRQ / 触摸板 IRQ / BT / WWAN / SD / EC / PD。**错**；
  这些的 ACPI 路径分别是 E3/B20/B4/C10/C23/F4/0x6E/EC；E4 不在其中。
- **F24**：G83/HS 是同一台机器/同一块 PCB/同一 BIOS 表。**错**；共享 baseboard 字符串
  不等于同 revision/population；BIOS 8.90 vs 8.60；DSDT revision 不同。
- **F25**：`SATA_DEVSLP_0` 是板级网络名。**错**；是 TGL-LP NF1 默认名。
- **F26**：“没有驱动能认领 E4”。**错**；`PAD_OWN=0` 允许 raw GPIO request，只有 IRQ 被拒。
- **F27**：“C 的代价为零”“352/s 是硬件频率”“EN=0 表示 GPE 未使能”。**错/未证**；
  C 的代价只测了 SD 不唤醒；352/s 是 OS 环；EN=0 可能是 dispatch 窗口。
- **F28**：旧 `SSDT-G83-GEN0.dsl` 只是 no-op。**错**；它定义 `_L6F`，是回归风险；
  `GEN0(PSW2)` 又指向 GPP_F_4，不是 E4。不要安装。

---

## 4. Required corrections

| # | 文件/位置 | 必须改什么 | 优先级 |
|---:|---|---|---|
| R1 | `phase4/00-STAGE0-FINAL.md:103-109`；`phase3/CANDIDATE-TABLE.md:19-31`；`phase3/PHASE3-REPORT.md:263-280` | 删除“fingerprint presence strong”“#1”措辞；写“物理存在 ≠ E4 连通性；`FPNT` 是 SPI1，IRQ=E3，GFPS 是 output；若 E4 是低有效指纹 detect，E4 高与‘存在即低’矛盾；touchscreen detect 仍是并列/更强的形态候选”。 | 高 |
| R2 | `phase3/PHASE3-REPORT.md:11-46, 161-181` | 加 §2.2 的四层表：同寄存器值/同机制/同板网/同 BIOS 表/同 macOS；写明本机 DSDT revision `0x20230620` vs soimy `0x20240103`。 | 高 |
| R3 | `phase3/PHASE3-REPORT.md:317-337`（§10）；`13` §8.2 #5 | “#20 死代码”改为“对 #16–#19 的四个 `_PRW` 死；其他 `PPRW`（RP01/RP09/RP21/PXSX）仍可能生效，必须逐项核对；B1 测试必须关 #20”。 | 高 |
| R4 | `phase3/PHASE3-REPORT.md:11-46`；`phase3/I3-experiment-value.md:24-30` | “C 代价很可能为零”改为“未证明为零”；列出 TB4 hotplug/wake、WiFi/WWAN wake、sleep power、Wi-Fi stability；`_L6F` 是社区 TB hotplug 路径，`L6FHPME` disabled。 | 高 |
| R5 | `phase3/PHASE3-REPORT.md:317-337`；`agents/G2-repair-design.md:672-698`（T3） | 把“S3 持久性”改为“S0ix resume（以及 S3 若可用）”；加 resume 后第一个 `_L6F` 的时序。 | 高 |
| R6 | `agents/G2-repair-design.md:820-960` | 按 §2.4 修 12 点：`_L6F` Serialized/Mutex；guard 用 bit4 mask；3-strike 可恢复；调 `XL6F`；`CondRefOf` GADR/GGRP/GNMB；scope 级 OperationRegion；1-bit field 或 T4a 证明 RW；读回只看 bit4；失败 fallback；`GATN` 命名检查。 | 高 |
| R7 | `agents/G2-repair-design.md:751-819`；`phase3/J3-redteam.md:484-517` | 备份/回滚：完整 ESP（含 `EFI/BOOT`）+ USB test ESP + 回滚演练；当前只有 `OC/`，不满足 B1 预写条件。 | 高 |
| R8 | `phase3/PHASE3-REPORT.md:351-373`；`phase3/J3-redteam.md:298-302` | 明确 `SSDT-G83-L6FHPME`/`L6FMASK`/`GPEMASK` 是回归/不同机制风险；保持 disabled；不要在 B1 邻近启用。 | 中 |
| R9 | `agents/F-e3b2-script-audit-v2.md:350,500`；`agents/A2-register-decode-audit.md:226-229` | `PADBAR` 期望 `0x700`，不是 `0xA70`；`PAD_OWN` 宽度 2 vs 4 bit/pad 未定；E16 读 `0x44` 和 `0x48` 两地址。 | 中 |
| R10 | `phase4/PHASE4-REPORT.md:8-13` | A–E 未落盘前不要写“six independent reports live”；改成“pending”，并附最终 hash。 | 中 |
| R11 | `phase3/PHASE3-REPORT.md:293-297`；`phase3/J3-redteam.md:288-291` | 记录 `boot_id`/`uptime`；E3b 是否另一个 boot 未证；不要把“另一次读”写成“跨 boot 复核”。 | 中 |
| R12 | `phase3/CANDIDATE-TABLE.md:44-53` | 明确“候选表是工作清单，不是概率排序”；删除“presence strong”；把 touchscreen detect 的形态证据与指纹并列。 | 中 |
| R13 | `phase3/PHASE3-REPORT.md:351-373`；`13` §8.2 | 把“B1 重新使能 0x6F”写成条件句；把 T2b S1a/S1c 列为 B1 的前置，而不是可选。 | 中 |
| R14 | `phase3/PHASE3-REPORT.md:183-261` | 加一句“macOS 计数器平均 ~8/s，不支持‘C 下持续 352/s 风暴’；但计数器是累计值，不能排除短时风暴，也不是 C 因果证明”。 | 低 |

---

## 5. Go / No-Go

### 5.1 当前判定

| 路线 | 判定 | 条件/理由 |
|---|---|---|
| **C（当前基线）** | **GO（继续）** | 只改 config/SSDT，无硬件写；可逆；用户报告 BT/USB/SD/手动 wake 正常。但“代价为零”未证；需补 TB4/WiFi/WWAN/sleep power/Wi-Fi 的未测项。 |
| **B1（GEN0 + `_L6F` wrapper）** | **NO-GO（不变）** | E16 未定性、S0ix resume 未测、macOS 解释器未证、失败回滚不完整、#20 未清、T2b 未做。G3 只部分关闭“GEN 可写”，不关闭其余门。 |
| **Stage 2 一次只读 Linux boot** | **条件 GO** | 仅当用户仍要 B1/精准修复；脚本需补 `MISCCFG/REVID/PADBAR/PADCFGLOCK/GPI_IS/IE/PCH GPE0/SANV/0x8C`，记录 `boot_id`；不做 S3/写。 |
| **BIOS 8.90** | **NO-GO** | 官方不可降级；sibling 8.90 仍受影响；不是实验。 |
| **旧 `SSDT-G83-GEN0.dsl`（PSW2）** | **NO-GO（永不安装）** | `GEN0(PSW2)` 指向 GPP_F_4；定义 `_L6F`，可能重新引入风暴；回归风险。 |
| **拆机/boardview/万用表** | **NO-GO now** | 保修/装配/板级技能；最后手段；先做零成本/只读证据。 |
| **Phase 4 A–E 合成** | **HOLD** | A–E 未落盘；`PHASE4-REPORT.md` 是占位；不能在缺报告时给“六份独立完成”的结论。 |

### 5.2 B1 的最低门（全部满足，缺一不可；本报告不授权任何写）

1. **T1/F1 同 boot**：`boot_id`/`uptime`；DSDT hash；`REVID != 0xFFFFFFFF`；
   `PADBAR & 0xFFFF == 0x700`；`GPCL[14][2]==0xA70`；六值/方法对照一致。
2. **T1/F2 E16 定性**：`PADCFG0/1`、`HOSTSW`、`PAD_OWN`（0x44/0x48）、`STS/GEN`、
   `pinmux`/`gpioinfo`；明确 B1a/B1b/B1c/B1d，并书面接受代价。
3. **T1/F3 路由**：`MISCCFG` 不含 group 14；PCH GPE0 `0x6F` STS/EN 与 GPIO `STS&GEN`
   同步；`PADCFGLOCK/TX` 记录；`GPI_IS/IE` 记录。
4. **T2/F4 level/latch**：20 Hz 采样区分持续高/latch/floating；决定 GEN0 vs CAGS。
5. **T2/F5 consumer**：无 driver/IRQ consumer；`HOSTSW` bit4=0；`gpioinfo` line 324 /
   `pinmux` pin 230 都查。
6. **T1/F6 ACPI**：正确 `0x8C` parser；`PINR/GNUM` 全量；SANV `P0WK..P3WK`；dynamic
   tables；无 E4 引用。
7. **T2b 控制**：wrapper **不带 GEN0** 在 macOS 目标 config 复现风暴；证明 `_L6F` 被执行/
   0x6F 被 auto-enable。S1c 必须干净（#20 关、OEM `_PRW` 恢复）。
8. **T3 持久性**：S0ix resume（以及 S3 若可用）后 GEN/STS/gpe6F；resume 后第一个 `_L6F`
   的时序；若固件重写，需 `_WAK`/`_INI` 或保持 C。
9. **T4a 写语义**：no-op RMW/1-bit field 写回读；证明 RW、未锁、非 RW1C；bit16 不丢。
10. **T4b/T4c 受控 GEN0**：先 C 基线写 bit4，读回；再完整 B1；`gpe6F` 下降；E16 不变；
   失败即回 C。
11. **Wake 净变化**：B1 vs C 的 wake 清单；E4 loss 已是 C 的代价；B1 是否恢复其他 0x6F
    wake；用户书面接受。
12. **备份/回滚**：完整 ESP（含 `EFI/BOOT`）+ USB test ESP + 回滚演练 + 失败 fallback
    （mask 0x6F 或回 C）。
13. **用户书面授权**：目标 `GPI_GPE_EN @0xFD6A016C` bit4、SSDT 安装、测试窗口、回滚责任。

**未满足 1–13 的任何一项，B1 保持 NO-GO。** G3 的 sibling 成功只影响第 9 项的一部分，
不影响 2/7/8/10/11/12。

### 5.3 什么会改变判定

- **会把“E4→0x6F”从 L3 升到 L2**：同 boot 的 `MISCCFG` + PCH 0x6F STS/EN + GPIO
  `STS&GEN` 同步，且 `gpe6F` 只随该位变化。
- **会把板级网络从 L3 升到 L2**：同 baseboard/同 BIOS 分支的 DSDT/SSDT dump，显示 E4 随
  选件变化；或 boardview/continuity 证明 E4↔某具名信号。
- **会把 B1 从 NO-GO 改为“可请求授权”**：§5.2 的 1–13 全部满足。
- **会把 C 判为“代价可接受”**：用户确认不需要 SD/RP/TB4/WiFi/WWAN wake，且 TB4 hotplug/
  sleep power/Wi-Fi stability 无回归；仅“SD 不唤醒”不够。
- **会重新考虑 8.90**：出现 G83/HR 8.90 DSDT/SSDT dump，显示 `GPCL[14]`/`GEN`/`_L6F`
  改变；仅 release notes 不够。

---

## 6. Phase 4 A–E 验收清单（报告未落盘时使用）

> A–E 到达后，逐项对照；缺一项即退回，不得用“其他报告都同意”代替证据。

### A — `A-fingerprint.md`

- [ ] 引用 `FPNT` 的 `_HID`/`_STA`/`_CRS`/`_INI` 行号；确认 `FPNT` 在 `SPI1` 下。
- [ ] 确认 `_CRS` 用 `GFPS`（GpioIo output）和 `GFPI`（GpioInt level active-low，
  `GNUM=GPP_E_3`）；E4 不在 `_CRS/_PRW/_DSM`。
- [ ] 明确“物理传感器存在”不等于“E4 连通”；区分 SPI/USB/I2C 三种 transport。
- [ ] 解释 E4 高电平与“指纹存在/低有效 detect”的方向矛盾；把 touchscreen detect 的
  形态证据并列，不得把指纹排 #1 而无连通性。
- [ ] 给出判别测试：指纹机 vs 非指纹机 E4/GFPS；FFC pinout；连通性（需授权）；
  指纹按压时 E4/RX 采样（只读）。
- [ ] 给出否证条件：E4 不随指纹动作变；`GFPS` 不是 E4；E4↔FFC 不连通。
- [ ] 不写“FPTT=0 = 无指纹硬件”；不写“指纹就是 E4”。

### B — `B-soimy-audit.md`

- [ ] 固定 commit `60c2af9`（2026-11-18）；引用 `validation/awake-gpp-e4.json`、
  `acpi/SSDT-GPPE4.dsl`、`fix/gpp_e4_fix.py` 的行号/字段。
- [ ] 逐项复核 `STS=0x14`、`GEN=0x10010`、`PADCFG0` mask、`E4EN` bit4、读回/restore。
- [ ] 明确它是 **Linux 7.2.15 + BIOS 8.90 + G83/HS + awake-only 用户态服务**；
  sleep 前 restore、wake 后 reapply；不是永久 GEN0；不是 macOS。
- [ ] 检查 `verify_machine()` 的 DSDT revision `0x20240103` 与本机 `0x20230620` 不同；
  该服务会拒绝本机。
- [ ] 给出 §2.2 四层表；只承认同寄存器值/同机制，不承认同 net/同 BIOS 表/同 macOS。
- [ ] 检查 E16：G3 的 `GEN=0x10010` 同样 bit16=1；A1 未测 E16；不能把 A1 当作 E16 安全证明。
- [ ] 检查失败回滚：A1 有 read/disable/restore + readback + cleanup；不是“锁/失败模式”
  证明；不要把它等同于 B1 SSDT 的永久 wrapper。

### C — `C-compat-matrix.md`

- [ ] 列出 `PCR10N`/`A6G9HREAD521`/`A010D/0001`/`FCRYSY*` 的字段含义；引用 A3。
- [ ] 列出 G83/HR、HS、HU、HV、X30L-J、GCX83 的 BIOS 版本、DSDT/SSDT hash、选件
  （指纹/触摸/LTE/TB4）、EC 版本；标注“未知”而不是推断。
- [ ] 明确“同 baseboard 字符串 ≠ 同 PCB revision/population”；“同寄存器值 ≠ 同 BIOS 表”。
- [ ] 给出升级到“同板网”的最低证据：boardview/continuity，或同 BIOS 分支 DSDT 显示
  E4 随选件变化。
- [ ] 不把 A5 的 G83/HS macOS EFI 当作本机 GEN0 证据；A5 用 `_PRW`，没有 `gpe6F` 计数。

### D — `D-macos-precise-mask.md`

- [ ] 设计只读；不写 GEN/STS/PADCFG；不安装 SSDT。
- [ ] 逐条审查 §2.4 的 12 个设计缺陷，给出修正或书面接受理由。
- [ ] 覆盖 E16、共享 0x6F、S0ix vs S3、wake loss（B1 vs C）、macOS 解释器、#20、
  失败回滚、备份完整性。
- [ ] 给出 fail-safe：两级安装（先清 GEN 无 `_L6F`，再装 wrapper）或失败即 mask 0x6F/
  回 C；不能留下“`_L6F` 在、GEN0 不成功”的状态。
- [ ] 给出 `GEN0` 的最终 ASL 片段：`XL6F` 调用、`CondRefOf`、Serialized/Mutex、
  scope 级 OperationRegion、1-bit field 或 T4a 证明的 dword RMW、bit4-only readback。
- [ ] 明确“设计不等于授权”；B1 仍需 §5.2 的 1–13。

### E — `E-linux-plan-v2.md`

- [ ] 只读：`/dev/mem` O_RDONLY、mmap PROT_READ、pread；无 `pwrite`/`devmem` 写/
  `setpci` 写/`outb`/sysfs 写；无 S3/安装/重启（Linux boot 本身除外）。
- [ ] 记录 `boot_id`/`uptime`/`cmdline`/DSDT hash；`iomem=relaxed`；INT34C5 覆盖。
- [ ] 覆盖：`REVID`、`PADBAR`（`&0xFFFF==0x700`）、`MISCCFG`、PCH GPE0 `0x186D/0x187D`、
  `PADCFGLOCK/TX`、`GPI_IS/IE`、正确 `0x8C` parser、SANV、E16 0x44/0x48。
- [ ] `pinmux-pins` 搜 pin 230；`gpioinfo` 搜 line 324；不要互相替换。
- [ ] 方法对照（mmap/pread/devmem/dd）；`--plan-only` 在打开 `/dev/mem` 前返回。
- [ ] stop conditions：DSDT/INT34C5 不符、driver claim、HOSTSW bit4=1、AML 找到 consumer、
  RX 随机翻转、SIGBUS；`--outdir` 拒绝 `/dev` 精确路径和 `/dev/` 前缀。
- [ ] 明确 E3b-2 不覆盖 T1 全部；不要声称“一次 run 关闭 T1”或“证明 B1”。

### 跨报告一致性

- [ ] 每份报告只写自己的文件；不修改他人报告；不执行 soimy 代码/安装器。
- [ ] 所有主张有 L1–L4 标签和本地行号/URL+日期；没有“多数票”。
- [ ] 指纹、G83/HS、E16、#20、C 代价、S0ix/S3、wake loss、rollback 的措辞与 §2 一致。
- [ ] 没有任何报告把 B1 从 NO-GO 放宽，除非 §5.2 全满足。
- [ ] `PHASE4-REPORT.md` 的“六份报告”与实际情况一致；A–E 的 hash 在合成前写入。

---

## 7. 缺失证据与获取方式

| 缺失 | 影响 | 获取方式（只读/需授权） |
|---|---|---|
| 指纹 transport/FFC pinout/E4 连通性 | 候选排序、根因命名 | 目视 clickpad/FFC；X30L-J/G83 服务手册 connector pin；万用表（需拆机授权） |
| 同 baseboard 同 BIOS 分支的 DSDT/SSDT dump | 同表/同网判断 | 公开 dump/用户提供；不要买/绕过 |
| G83/HR 8.90 DSDT/SSDT/SPI dump | 8.90 是否修复 | 官方/服务渠道；当前不可得 |
| `MISCCFG`/PCH GPE0/SANV/0x8C 运行时 | E4→0x6F 因果、consumer | 一次只读 Linux boot + 审计过的脚本/`devmem` 读 |
| E16 PADCFG/ownership | B1a 安全 | 同上；读 0x44/0x48 两地址 |
| S0ix resume 后 GEN/STS | B1 持久性 | 受控 sleep/wake（需授权；先保存工作） |
| macOS 是否执行 `_L6F`/auto-enable 0x6F | B1 可部署性 | T2b 控制 cell（config 改 + 重启，需授权） |
| GEN 写语义/锁/RW1C | B1 可行性 | T4a no-op 写（需单独授权） |
| 失败回滚 | B1 安全 | 完整 ESP + USB test ESP + 回滚演练 |
| 手动 `/dev/mem` 命令/时间 | 写前信任 | 用户 shell history/记录；未知则标记未知 |
| C 的 TB4/WiFi/WWAN/sleep power/Wi-Fi | C 代价 | 用户访谈 + 受控动作（TB4 hotplug 是用户级；sleep power 需仪表） |

---

## 8. 来源与 hash

### 8.1 本地输入（审计时 SHA256）

| 文件 | SHA256（前 16） |
|---|---|
| `phase3/PHASE3-REPORT.md` | `214ca8b670bd325e` |
| `13-E3B-COMPREHENSIVE-AUDIT.md` | `ddf949d74638088c` |
| `agents/H2-redteam.md` | `9ef1cb71c1c27b6c` |
| `phase3/J3-redteam.md` | `948bc2e22547a6ee` |
| `phase3/CANDIDATE-TABLE.md` | `8736fab4b2721a0a` |
| `phase3/G3-public-cases.md` | `254de09f9e255e5d` |
| `phase3/C3-sibling-configs.md` | `a0c4d40a811b6273` |
| `phase3/A3-board-identity.md` | `a3d76e9dc022903b` |
| `phase3/I3-experiment-value.md` | `ac7e0ff76c51d302` |
| `phase3/H3-runtime-consumers.md` | `5514f59fca182bfa` |
| `agents/G2-repair-design.md` | `dbf5e276d117f5b9` |
| `14-NEXT-EXPERIMENT-PLAN.md` | `c20bef1e6b7ab933` |
| `scripts/e3b2_readonly_probe.py` | `e9271d3844cc4aa6` |
| `phase3/sources/macos-runtime-note.md` | `6483ac1b43f47577` |
| `Captures/.../ACPI/DSDT.aml` | `b97a49fa70c0a5f4` |
| `Captures/.../ACPI/DSDT.dsl` | `4ceb2fd923ace110` |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist` | `469ccc87664532aa` |

### 8.2 本地 DSDT 行号

- `FPNT`: `DSDT.dsl:64893`；`_INI` `:64930`；`_STA` `:64936`；`_CRS` `:64946`。
- `PPRW`: `:8517-8594`；RP01 `_PRW`: `:14064-14071`；`_L69`: `:27837`。
- `GGPE`: `:10431-10464`；`CAGS`: `:10791-10818`；`ISME`: `:10820-10848`；
  `_L6F`: `:28729-28770`；`GPCL[14]`: `:10097-10106`。
- 本机 DSDT header：OEM ID `TOSHIB`，OEM Table ID `A010D`，OEM revision `0x20230620`，
  creator `INTL`/`0x20191018`。

### 8.3 公开/仓库来源（访问 2026-11-28）

- `phase4/sources/soimy-dynabook-g83hs-acpi-fix/`（commit `60c2af9`，2026-11-18）：
  `README.md`、`validation/awake-gpp-e4.json`、`acpi/SSDT-GPPE4.dsl`、`fix/gpp_e4_fix.py`。
- `https://github.com/soimy/dynabook-g83hs-acpi-fix`（README 说明 G83/HS、BIOS 8.90、
  Linux 7.2.15、s2idle、awake-only、board signal unknown）。
- `https://github.com/kdjsf049/dynabook-gpe6f-fix`（G83/HU 8.60 ~300/s；派生自 A1）。
- `https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi`（G83/HS macOS `_PRW`
  抑制 + S0ixStandby；无 GEN0）。
- 本报告未执行以上仓库的任何脚本/AML/安装器；只做静态阅读。

---

*End of F. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no B1 install; no third-party
hardware code execution. C remains the baseline; B1 remains NO-GO.*

---

# Phase 4 A–E + script audit (follow-up)

> **只读/追加**：本节是在 F 原始结论之后追加的 follow-up；原始 F 的结论未被改写。
> 本节没有执行 `e3b3_readonly_probe.py`，没有打开 `/dev/mem`/`/dev/port`，没有写任何
> 寄存器/EFI/config/ACPI/BIOS/EC，没有重启/进入 Linux。只做了：读取 A–E、`compile()`
> 语法检查（不执行）、静态 grep、SHA256、以及已有捕获的对照。
>
> **审计时点**：2026-11-28。A–E 均已落盘；当前 `phase4/E-linux-plan-v2.md` =
> `32afa80f…`，`phase4/scripts/e3b3_readonly_probe.py` = `65ab7e83…`（1876 行）。
> E §10.2 与 DSH 提示词的脚本哈希与当前文件一致；E §1.1 的 `PHASE3-REPORT` 输入哈希
> 仍与当前文件不一致（见 E2/F-7）。F-1/F-3 中按旧哈希 `c0194590`/1844 行写的 S1–S3
> 已在当前文件修复；以 **F-7** 的最终 re-audit 为准。

## F-1. A–E 判决表

| 报告 | 判决 | 关键理由 | 必须修 |
|---|---|---|---|
| **A-fingerprint** | **PASS（小修）** | `06CB:00D4` USB WBDI 与本机 DSDT/`FPTT=0` 一致：`FPNT` 是 SPI1、`_STA=0`，USB 指纹是另一条独立路径；A 明确 E4 不是指纹数据 IRQ/reset/power，sideband 仅 L3 弱假设。A 还纠正了 `FPNT` **没有** `_PRW/_DSM`（F/phase3 的措辞应改）。 | 把 F/phase3 的“E4 not in `FPNT._PRW/_DSM`”改为“`FPNT` 无 `_PRW`/`_DSM`”；保持 A 的排序（触摸 detect #1、指纹 #2）。 |
| **B-soimy-audit** | **PASS（小修）** | commit `60c2af9`、configfs SSDT、`GPI_GPE_EN` bit4、机器 guard（`G83/HS`/8.90/`0x20240103`）、sleep pause/resume、restore=OR bit4、owner/readback/cleanup、无 E16/S3/macOS 均核实。B 对 G3 的 macOS 说法、raw-register 措辞、失败回滚措辞的更正成立。 | “23 个文件”应为 24（`git ls-tree -r` 含 `.gitignore`）；其余保留。 |
| **C-compat-matrix** | **PASS（一处更正）** | 四层区分（同寄存器值/同机制/同板网/同 BIOS 表）清楚；明确 `A010D/0001` 不是 PCB、`0x20230620` ≠ `0x20240103`、无同 macOS；矩阵行/证据等级总体准确。 | C §2.3 row 25 说 `#20` “当前因 `_PRW` rename 而死”过宽；改为“对 #16–#19 的四个 `_PRW` 死；其他 `PPRW` 可能仍生效，必须逐项核对”。 |
| **D-macos-precise-mask** | **PASS\*（设计，缺口较多）** | Layer 1 `_INI` 预掩码的方向比“C 下直接加 `_L6F` wrapper”安全；D 正确指出 wrapper 是 0x6F 的 enabler、ACPICA 会覆盖 AML 的 PCH EN clear、失败不能带内回 C、kext NO-GO。 | `_INI` 执行/顺序/GPIO MMIO 可达性仍是 L3；D 的 Layer 1 SSDT 只 `External` `GEN0` 未定义；依赖 G2 的 `GEN0` 缺陷；Layer 2 未明确关 #20；`_L6F` NotSerialized/counter race；当前备份只有 OC。见 D1–D7。 |
| **E-linux-plan-v2** | **PASS\*（计划，provenance/脚本缺口）** | 一次合并只读 boot、`--plan-only`、20 Hz、E16/SANV/MISCCFG/PCH、无 S3/写/安装，方向正确；明确 C 代价未证明为零、指纹已由 macOS 预答；当前 E 报告 `32afa80f…`。 | §1.1 的 `PHASE3-REPORT` 哈希仍与当前文件不一致（`PHASE4-BRIEF` 已对上）；脚本仍 UNAUDITED；S1–S3/S5 已修，S6 仍部分。 |
| **e3b3_readonly_probe.py** | **PASS\*（当前 `65ab7e83…`，1876 行；S1–S3/S5 已修；S6 仍部分；见 F-7）** | 当前文件 `65ab7e83…`；`/dev/mem`/`/dev/port` 均 `O_RDONLY`，mmap `PROT_READ`，`pread`；无 `pwrite`/`O_RDWR`/`PROT_WRITE`/`ioctl`/`setpci`/`outb`/`shell=True`/`os.system`/`of=`/`devmem` value；`--plan-only` 在 `PhysReader`/`PchReader` 之前返回；outdir guard 拒绝 `/dev`/`/proc`/`/sys`/`/efi`/`/boot`/`/system`；有 MMIO/NVS/System-RAM guard；有 `boot_id` 与 `SHA256SUMS`。 | S1/S2/S3/S5 已修；S6 仍部分（`devmem` 走 `which_tool`，`dd`/`lsusb`/`lspci`/`dmesg`/`lsblk`/`dmidecode` 仍裸名）；见 F-7。 |

## F-2. A–E findings

### A — fingerprint

- **A1（PASS，L1/L2）**：A 的 `06CB:00D4` USB WBDI 结论与 DSDT 一致：`FPNT` 在 `SPI1`
  下，`FPTT=0`/`_STA=0`；`_CRS` 用 `GFPS`（output）和 `GFPI=GPP_E_3`；USB 指纹是独立
  设备。**E4 不是**指纹数据 IRQ/reset/power；sideband 仅 L3 弱假设。A 没有把 E4 说成指纹。
- **A2（PASS，L1）**：A 纠正了 F/phase3 的措辞：本机 `FPNT` **没有** `_PRW`/`_DSM`，
  只有 `_HID/_INI/_STA/_CRS`（`A-fingerprint.md:300-302`）。F 原文“E4 不在
  `FPNT._CRS`/`_PRW`/`_DSM`”应读作“这些方法不存在”，不是“存在但未包含 E4”。
- **A3（PASS，L2）**：A 把触摸屏 detect 排 #1、指纹 sideband 排 #2；这与 E4 高电平/
  “低有效 detect”方向一致。A 没有 overclaim E4=fingerprint。

### B — soimy audit

- **B1（PASS，L1/L2）**：commit `60c2af9`、tree、日期、23/24 文件、无 macOS/OpenCore/
  Darwin 字符串均核实；G3 的“soimy README 说 macOS”说法确实不成立（属于 A2）。
- **B2（PASS，L1）**：修复是 Linux configfs 动态 SSDT，表加载时一次 `E4EN` bit4 清零；
  不是 `_L6F` handler，不是 CAGS，不是 PCH 0x6F mask。`DWordAcc/Preserve` 使 1-bit
  写成为 32-bit RMW；`restore` 是 `OR 0x10`，不是完整 EN 快照。
- **B3（PASS，L1）**：Python guard `product_name=G83/HS`、`bios=8.90`、
  DSDT rev `0x20240103`；本机 `G83/HR`/8.60/`0x20230620` 会被拒绝。AML 内层 guard
  在本地静态值上会通过——这是“不要绕过 Python 直接加载裸 AML”的关键。
- **B4（PASS，L1）**：B 指出 `status` 不是纯只读：它会 `GROUP.mkdir()`、写 `aml`、临时
  改 `aml_debug_output`，只是不写 `E4EN`。Phase 4 只读规则下也不应运行 `status`。
- **B5（小修，L1）**：B 说“23 个文件”；`git ls-tree -r -l HEAD` 为 24（含 `.gitignore`）。
  不影响结论，但应改。
- **B6（PASS，L2）**：B 的 sleep 顺序发现成立：`dynabook-gpp-e4-sleep.service` 与
  `system-sleep` 6F mask 都 `Before=sleep.target`，无相互 `Before/After`；`pause` 先于
  mask 时，`E4ST` 仍为 1 会有短暂风暴窗口。`SIGKILL`/RMW 非原子/锁未测也成立。

### C — compatibility

- **C1（PASS，L2）**：C 的四层区分正确：同寄存器值（STS/GEN/PADCFG0 mask/GGPE/ISME）
  成立；同板网未知；同因果源仅软件机制；同 BIOS/ACPI 表**否**（8.60/`0x20230620` vs
  8.90/`0x20240103`）；同 macOS 未证。没有“同 net/同 BIOS/同 macOS”的 overclaim。
- **C2（FAIL/措辞，L1）**：C §2.3 row 25（`:131`）说 `#20` “当前因 `_PRW` rename 而死”。
  这只对 #16–#19 的四个 `_PRW` 成立；DSDT `8517-8594` 的 `PPRW` 仍被 RP01/RP09/RP21
  等 `_PRW` 调用，`PPRW` 是否存在取决于 `RPNB/RPN2/WWRP` 条件，不能证明 `#20` 全局死。
  应改成“对四个改名 `_PRW` 死；其他 `PPRW` 必须逐项核对”。
- **C3（PASS，L2）**：C 的 M1–M12 门槛合理；M6 的 ≥1 kHz 比 F 建议的 20 Hz 更重，但不
  违反安全；M9–M11 明确标注需配置/写入/授权。

### D — macOS precise mask

- **D1（PASS\*，L2/L3）**：Layer 1（C + Darwin-only `_INI`，无 `_L6F`）在概念上比
  “C 下直接加 wrapper”安全：不新增 `_L6F`，失败也不会制造 0x6F 风暴。**但 `_INI` 在
  GPE 使能前执行是 ACPICA 通用设计（L2），macOS AppleACPIPlatform 20160930 是否同样
  执行是 L3；自定义 `_HID` 设备的 `_INI` 是否一定被 macOS 执行也是 L3。**
- **D2（FAIL/设计缺口，L1/L2）**：D §6.2 的 SSDT 只 `External (\_SB.GEN0)`，没有定义
  `GEN0`；如果单独编译/加载，`CondRefOf(\_SB.GEN0)` 为假，Layer 1 实际只做 `CAGS`，
  不会测试 GEN0。D 必须把 `GEN0` 的 scope-level `OperationRegion`/1-bit field/readback
  定义包含进来，或明确“第二张 SSDT”，并采用 F §2.4 的修正（不要依赖 G2 的精确
  `0x10010` guard/3-strike 永久停止）。
- **D3（FAIL/设计缺口，L2）**：Layer 2 恢复 OEM `_L6F`/`_PRW` 时没有明确关 `#20`。
  若 `#20` 仍在，恢复的 `_PRW` 会返回 0x69 而不是 0x6F，测试 cell 被污染；Layer 2 必须
  显式关 `#20`，并逐个核对 `PPRW` 消费者。
- **D4（PASS，L2）**：D 正确指出 wrapper 是 0x6F 的 method enabler、ACPICA 会在
  `_L6F` 返回后 `CONDITIONAL_ENABLE` 覆盖 AML 的 PCH EN clear、失败不能带内回 C；
  这些与 F §2.3/§2.4 一致。
- **D5（PASS，L2）**：D 的 E16 处理正确：只处理 E4 的 D1/D2 对 E16 不 fail-safe；
  E16 未定性前不能当生产修复。
- **D6（FAIL/设计缺口，L2）**：D 的 `_L6F` 伪代码是 `NotSerialized`，并用计数器判断
  persistent；D 自己承认多核 race。应改为 `Serialized` 或 ACPI Mutex，并把计数器
  重置/上限写成明确状态机；否则与 F §2.4 的 `GATN` 竞态同类。
- **D7（FAIL/前置条件，L1）**：D 说 Layer 2/3 前要“完整 ESP + USB test ESP”；当前
  `Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，没有 `EFI/BOOT`，也没有 USB
  test ESP/回滚演练。D 应明确“当前备份不满足，先补备份再谈 Layer 2/3”。
- **D8（措辞，L2）**：D §7.2 把 Layer 1 标为“GO（单独授权、可逆）”。在 Phase 4 的
  只读边界下，这不是当前授权；应写“未来单独授权的测试候选”，并先做只读 `_INI`
  可达性/顺序验证（只读日志，不写 `CAGS`/`GEN0`）。

### E — Linux plan v2

- **E1（PASS，L1）**：E 当前脚本哈希 `65ab7e83d25eb3029b2c35c72e0ea95189f65d3854e82d383115c9164f118da5`
  与文件一致；1876 行也一致；`UNAUDITED` 标注正确。E 报告当前哈希
  `32afa80f70626e3ecae3b84f230526b6cd5af592222eccc49013652bc603510d`。
- **E2（FAIL/provenance，L1）**：E §1.1（`:47-48`）：`PHASE4-BRIEF.md` 已更新为
  `dc01d093…`，与当前一致；`PHASE3-REPORT.md` 写 `e93cca21…`，当前为
  `a2a3e3bb…`（文件在 15:06 再次更新；审计早期为 `7aaf5102…`/`214ca8b6…`）。
  E 报告本身已更新到 `32afa80f…`，但 `PHASE3-REPORT` 这一行仍未对上；执行前应更新。
- **E3（PASS，L2）**：E 的 DSH 提示词没有直接写寄存器/`devmem` 值/`dd of=`/S3/安装/
  网络；`--plan-only` 先于 `PhysReader/PchReader`；`mount`/`debugfs`/`poweroff` 是
  Linux 运维动作，不是硬件写。提示词里的脚本哈希 `65ab7e83…` 与当前文件一致。
- **E4（PASS，L2）**：E 正确把指纹从 boot 理由中移除；把 C 的代价（TB4 hotplug/wake、
  sleep power、Wi-Fi）列为未测；把 E16/SANV/MISCCFG/PCH 作为只读目标；不声称能证明
  因果或 B1。

## F-3. Script audit (`e3b3_readonly_probe.py`, prior draft `c0194590…`, 1844 lines)

> 本节记录的是对旧草稿 `c0194590…`（1844 行）的审计；当前文件已更新为
> `65ab7e83…`（1876 行），S1/S2/S3/S5 已修，S6 仍部分。**以 F-7 为准。**
> 本节的行号只对旧草稿成立，保留作为审计轨迹。

### F-3.1 只读边界：PASS

- `PhysReader`：`os.open(path, os.O_RDONLY)`（`:344`）；`mmap(..., PROT_READ, ...)`
  （`:369`）；`os.pread`（`:380`）。无 `pwrite`/`O_RDWR`/`PROT_WRITE`。
- `PchReader`：`os.open(path, os.O_RDONLY)`（`:406`）；`os.pread`（`:417`）；只读
  `/dev/port`。
- `method_compare`：`devmem <addr> 32`，**无 value 参数**（`:956`）；`dd if=/dev/mem
  bs=4 count=1 skip=... status=none`，**无 `of=`**（`:967`）。
- `check_mmio` 要求 `INT34C5/6` 并拒绝 `System RAM`（`:277-286`）；`check_nvs` 要求
  `ACPI Non-volatile Storage` 并拒绝 `System RAM`（`:289-298`）。
- `main` 的 `--plan-only` 在 `PhysReader()`/`PchReader()` 之前返回（`:1633-1636` vs
  `:1684`/`:1769`）；它只 `os.stat` `/dev/mem`/`/dev/port`（`:1624-1631`），不打开。
- `outdir` guard 拒绝 `/dev`、`/proc`、`/sys`、`/efi`、`/boot`、`/system` 及其子路径
  （`:1514-1527`）；`realpath` 后检查；`os.makedirs` 只写 outdir。
- 子进程无 `shell=True`/`os.system`；无 `ioctl`/`setpci`/`outb`/`gpioset`/`i2cdetect`/
  `modprobe`/`rmmod`/`curl`/`wget`/`apt`/`pacman`/`pip`；无 S3/`power/state`。
- `capture_fingerprint` 只读 sysfs/`lsusb`/`dmesg`/`lspci`；`capture_gpio` 只读 pinctrl/
  debugfs/`gpioinfo`；`capture_power` 只读 sysfs；`capture_acpi` 只读并复制表到 outdir
  （`:521`, `:574`, `:772`, `:863`）。
- `boot_id` 写入 JSON/目录名（`:1511-1512`, `:1545`）；`SHA256SUMS` 在 `finish` 生成
  （`:1459-1476`），包含 `FILES_WRITTEN` 中的 txt/json/CSV/ACPI/capture 文件。

**结论：未发现硬件写路径；脚本的只读声明在静态检查下成立。** 在当时 `c0194590…`
DSH 提示词与 §10.2 均与文件一致；当前 `65ab7e83…` 的 DSH 哈希见 F-7。但以下问题
需修后才可执行。

### F-3.2 Script findings

- **S1（高，L1，code bug）**：`read_control_regs` 的 `e16_padown_2bit` 使用
  `padown.get("0x48", 0)`（`:1049`），但 2-bit/pad 的 pin16 应在 dword `0x44`
  （16 pads/dword，pin16 offset 0）；4-bit/pad 的 pin16 才在 `0x48`（`:1050`）。
  当前会把 2-bit E16 ownership 读成 4-bit dword 的低 2 位，**正好破坏 E16 2/4-bit
  宽度的判别**。修：`e16_padown_2bit = (padown.get("0x44",0) >> 0) & 0x3`；保留
  `e16_padown_4bit` 用 `0x48`。这与 E 的“读 0x44/0x48 两地址”目标直接相关。
- **S2（中，L1，robustness）**：`--seconds`/`--pch-seconds`/`--interval` 只做
  `type=float`（`:1494-1496`），没有拒绝 `inf`/`nan`/`<=0`。`sample` 的
  `while True: if t > seconds: break`（`:1267`）在 `seconds=inf`/`nan` 时不会退出；
  `interval=0`/`nan` 时 `time.sleep(max(0.0, sleep_for))`（`:1326-1327`）会忙循环。
  修：`math.isfinite` + `seconds>0` + `interval>=0.01`（或明确下限）+ 上限（例如
  600 s）；`--pch-seconds` 同理。
- **S3（中，L1，reporting）**：`safety.writes` 硬编码 `0`（`:1552`），但脚本会写
  txt/json/CSV/ACPI/capture 文件；`files_written` 在 `finish` 才填（`:1463`）。
  该字段容易被读成“没有任何写”。修：改名 `hardware_writes: 0`，另加
  `result_files_written` 计数；或在 `finish` 里用 `len(FILES_WRITTEN)`。
- **S4（低，L1，coverage）**：`read_gpe_words` 只读 `TARGET_STS/TARGET_EN`
  （`:1121-1133`），不是全组；E 的“GPE dword0”描述正确，但输出字段名应明确
  `gpp_e_dword0_only`，避免被误读为“全组”。
- **S5（低，L2，coverage）**：`sweep_group` 对 25 个 pad 直接 `reader.u32`，没有对每个
  pad 的 `padcfg0_addr` 调 `check_mmio`（`:1096-1104`）。这些地址都在 `INT34C5`
  64 KiB 窗口内，当前风险低；但为防未来 `LPCB`/`PADCFG_BASE` 变化，建议在循环内
  `check_mmio(addr,4,ranges)`，失败则 `continue` 并记录。
- **S6（PASS\*/partial，L2，supply chain）**：当前脚本用 `which_tool()` 只接受
  `/usr/bin`、`/bin`、`/usr/sbin`、`/sbin` 下的 realpath（`:249-257`），
  `devmem`/`busybox`/`gpioinfo` 等走该函数（`:528`, `:815`, `:932`, `:965`）。
  **`devmem` 已用受信任路径；但 `run(["dd",...])`、`run(["lsusb"...])`、
  `run(["lspci"...])`、`run(["dmesg"...])`、`run(["lsblk"...])`、`run(["dmidecode"...])`
  仍是裸名，由 PATH 解析**（`which_tool` 只用于存在性检查，不用于执行路径）。
  在干净 SystemRescue 上风险低；严格只读审计应把 `which_tool` 的返回值传给 `run`，
  或使用绝对路径。不是硬件写路径，但属于 root 执行链。
- **S7（PASS，L1）**：`SHA256SUMS` 排除自身（`:1470-1471`），包含 `FILES_WRITTEN`；
  `finish` 在写 txt/json 后计算，故主结果文件会被覆盖。`refuse` 也走 `finish`，保留证据。
- **S8（PASS，L1）**：`--plan-only` 的“不打开 `/dev/mem`/`/dev/port`”成立；`outdir`
  guard 比 e3b2 更严（拒绝 `/dev` 精确路径和子路径），F v2 的 exact-`/dev` 缺口已关闭。

## F-4. Required corrections (A–E + script)

| # | 文件/位置 | 必须改什么 | 优先级 |
|---:|---|---|---|
| FA1 | `phase4/F-redteam.md` §2.1；`phase3/CANDIDATE-TABLE.md`/`PHASE3-REPORT.md` | 按 A 的更正：`FPNT` **无** `_PRW/_DSM`；不要写“E4 不在 `_PRW/_DSM`”而暗示它们存在。 | 中 |
| FB1 | `phase4/B-soimy-audit.md:21,89-117` | “23 个文件”改为 24（含 `.gitignore`）；其余保留。 | 低 |
| FC1 | `phase4/C-compat-matrix.md:128,131` | `#20` 不是全局死代码；改为“对 #16–#19 的四个 `_PRW` 死；其他 `PPRW` 仍可能生效，B1 测试必须关 #20”。 | 高 |
| FD1 | `phase4/D-macos-precise-mask.md:503-543` | 把 `GEN0` 定义纳入 SSDT（scope-level `OperationRegion`/1-bit field/readback），或明确第二张 SSDT；不要只 `External`。采用 F §2.4 的 guard/3-strike/Serialized 修正。 | 高 |
| FD2 | `phase4/D-macos-precise-mask.md:616-623` | Layer 2 明确关 `#20`；逐个核对 `PPRW` 是否定义/返回 0x69；否则恢复的 `_PRW` 不测试 0x6F。 | 高 |
| FD3 | `phase4/D-macos-precise-mask.md:290-318,625-633` | `_L6F` 改 `Serialized`/Mutex；计数器加 reset/上限；不要用 `NotSerialized` + 共享计数器。 | 中 |
| FD4 | `phase4/D-macos-precise-mask.md:184-204,503-563` | 先做只读 `_INI` 可达性/顺序验证（只 log `ISME`/`GEN`，不写 `CAGS`/`GEN0`）；`_INI` 在 GPE 前/后、假设备 `_INI`、GPIO MMIO 上电状态都是 L3。 | 高 |
| FD5 | `phase4/D-macos-precise-mask.md:832`；`phase3/J3-redteam.md` | 明确当前备份只有 `OC/`，缺 `EFI/BOOT`/USB test ESP/回滚演练；Layer 2/3 前必须补齐。 | 高 |
| FD6 | `phase4/D-macos-precise-mask.md:614` | 把 Layer 1 的“GO”改成“未来单独授权的测试候选”；Phase 4 只读边界下不授权。 | 中 |
| FE1 | `phase4/E-linux-plan-v2.md:47-48` | 更新 `PHASE4-BRIEF`/`PHASE3-REPORT` 哈希到当前值；否则输入 provenance 不成立。 | 中 |
| FE2 | `phase4/E-linux-plan-v2.md:462-480`；script | 修 S1–S3、S5；S6 仅部分修复（`devmem` 受信任，`dd`/`lsusb`/`lspci`/`dmesg`/`lsblk`/`dmidecode` 仍裸名）；重算脚本哈希；更新 §10.2 和 DSH 提示词；重审（F v3）后才可执行。 | 高 |
| FS1 | `phase4/scripts/e3b3_readonly_probe.py:1049` | `e16_padown_2bit` 用 `0x44`，不是 `0x48`；保留 `e16_padown_4bit` 用 `0x48`。 | 高 |
| FS2 | `phase4/scripts/e3b3_readonly_probe.py:1494-1496,1267,1326-1327` | 校验 `seconds/pch-seconds` 有限且 >0，`interval` 有限且 >= 下限；拒绝 `inf/nan/0`。 | 中 |
| FS3 | `phase4/scripts/e3b3_readonly_probe.py:1552` | `safety.writes` 改为 `hardware_writes: 0` + `result_files_written`；不要用裸 `writes:0`。 | 中 |

## F-5. B1 decision

**B1 remains NO-GO. Nothing in A–E changes that.**

- **A** closes the fingerprint identity but **does not** identify E4's source; it explicitly
  leaves fingerprint sideband as L3 weak. It removes a candidate, not a blocker.
- **B** confirms the G83/HS success is Linux/configfs/8.90 and its Python guard rejects
  G83/HR/8.60/`0x20230620`; it does not provide E16/S3/macOS/failure-rollback.
- **C** confirms no same board net, no same BIOS table, no same macOS; the four-layer
  distinction survives. B1 still lacks local causality and local GEN write proof.
- **D** proposes a safer **future** Layer 1 (`C + _INI`, no `_L6F`) and a Layer 2/3 path,
  but its own gaps (`_INI` order/MMIO, undefined `GEN0`, `#20`, backup, race) mean it is
  **design only**. It does not satisfy F §5.2.
- **E/script** is read-only and can exclude bad cases (E16 live function, consumer, SANV,
  MISCCFG direct-route, latch/floating), but it cannot prove causality, GEN writability,
  S0ix/S3 persistence, macOS execution, or rollback. The script also needs S1–S3, S5 and
  the remaining S6 bare-name fixes, plus a new hash, before execution.

**The B1 gates in F §5.2 are unchanged:** T1/F1 same-boot; E16 disposition; MISCCFG/PCH
0x6F; level/latch; consumer; correct `0x8C`/SANV; T2b wrapper-without-GEN0 on macOS;
S0ix/S3 persistence; T4a write semantics; T4b/T4c controlled GEN0; wake net change;
full ESP + USB test ESP + rollback drill; written user authorization.

**C remains the baseline.** If the user wants to preserve normal 0x6F events, D's Layer 1
(`C + _INI`, no `_L6F`) is the least-risk future test, but it is a hardware write and
requires separate authorization; it is not B1 GO and not part of Phase 4.

## F-6. Updated hashes (follow-up)

| File | SHA256 |
|---|---|
| `phase4/A-fingerprint.md` | `a25b2221a44b0768a8ca65a6e0bef9ac4e357c2c5c0ef9f2d58b2236109f201d` |
| `phase4/B-soimy-audit.md` | `92e2e687203ab58bfa2c37a3302757515a1a513c215eace182c7792ddadb0ce3` |
| `phase4/C-compat-matrix.md` | `9413c9725bab9c7bc950ce6f1838132b840c47ec3d05c4bf17c60cfb08a6598a` |
| `phase4/D-macos-precise-mask.md` | `68d94430739298a6dd75b2b21802094f41d3c9d01fb3d7990433d153be3ec0b7` |
| `phase4/E-linux-plan-v2.md` | `32afa80f70626e3ecae3b84f230526b6cd5af592222eccc49013652bc603510d` |
| `phase4/scripts/e3b3_readonly_probe.py` | `65ab7e83d25eb3029b2c35c72e0ea95189f65d3854e82d383115c9164f118da5` |
| `phase3/PHASE3-REPORT.md` (current) | `a2a3e3bb41bcf1854d0c4b69474bb3545f43018146a1cd6bfffb18bfe961d868` |
| `phase4/PHASE4-BRIEF.md` (current) | `dc01d093df889774eea6b6d3598186c10d14bba70a277bb3c490b9d187a81783` |

*End of follow-up. Original F conclusions remain intact; C remains the baseline; B1
remains NO-GO. A–E and the script were not executed; only static/read-only checks were
performed.*

---

## F-7. Final re-audit after fixes (2026-11-28)

> **只读/未执行**：没有运行 `e3b3_readonly_probe.py`，没有打开 `/dev/mem`/`/dev/port`，
> 没有写任何寄存器/EFI/config/ACPI/BIOS/EC。只做了 `ast.parse` 语法检查、静态 grep、
> 行号/哈希对照。下面的行号对当前 `65ab7e83…`（1876 行）成立。

### F-7.1 Current hashes

| File | SHA256 |
|---|---|
| `phase4/scripts/e3b3_readonly_probe.py` | `65ab7e83d25eb3029b2c35c72e0ea95189f65d3854e82d383115c9164f118da5` |
| `phase4/E-linux-plan-v2.md` | `32afa80f70626e3ecae3b84f230526b6cd5af592222eccc49013652bc603510d` |
| `phase4/B-soimy-audit.md` | `92e2e687203ab58bfa2c37a3302757515a1a513c215eace182c7792ddadb0ce3` |
| `phase4/C-compat-matrix.md` | `9413c9725bab9c7bc950ce6f1838132b840c47ec3d05c4bf17c60cfb08a6598a` |
| `phase4/D-macos-precise-mask.md` | `68d94430739298a6dd75b2b21802094f41d3c9d01fb3d7990433d153be3ec0b7` |

`ast.parse` = OK. 1876 lines. E §10.2（`:887-889`）与 DSH 提示词（`:619`, `:679`）
的脚本哈希均为 `65ab7e83…`，与文件一致。

### F-7.2 Check results

| 检查 | 结果 | 证据/备注 |
|---|---|---|
| (a) 没有引入硬件写路径 | **PASS** | `PhysReader` `O_RDONLY`/`PROT_READ`/`pread`；`PchReader` `O_RDONLY`/`pread`；`devmem <addr> 32` 无 value；`dd if=/dev/mem` 无 `of=`；无 `pwrite`/`O_RDWR`/`PROT_WRITE`/`ioctl`/`setpci`/`outb`/`shell=True`/`os.system`；无 S3/`power/state`；结果只写 `--outdir`。 |
| (b) `--plan-only` 在打开 `/dev/mem`/`/dev/port` 前返回 | **PASS** | `args.plan_only` 在 `:1665-1668`；`PhysReader` 在 `:1716`；`PchReader` 在 `:1801`。plan 只 `os.stat` 两个设备（`:1656-1663`），不打开。 |
| (c1) S1 E16 2-bit 修复 | **PASS** | `e16_padown_2bit` 用 `0x44`（`:1064`）；`e16_padown_4bit` 用 `0x48`（`:1065`）；4-bit/2-bit 不再混用。 |
| (c2) S2 时间参数校验 | **PASS** | `math.isfinite` + `--seconds` 0..600（`:1527-1529`）、`--pch-seconds` 0..600（`:1530-1532`）、`--interval` 0.01..60（`:1533-1535`）；`inf/nan`/负值拒绝；`math` 已 import（`:45`）。 |
| (c3) S3 写计数语义 | **PASS** | `hardware_writes: 0` + `result_files_written: 0`（`:1583-1584`）；`finish` 用 `len(planned)` 填 `result_files_written`（`:1484`）。不再用裸 `writes:0`。 |
| (c4) S5 per-pad guard | **PASS** | `sweep_group` 每个 pad 先 `check_mmio(padcfg0_addr, 8, ranges)`（`:1100-1104`）；失败记 `guard:` 并跳过；E4/E16 行仍会存在。 |
| (c5) S6 工具路径 | **PARTIAL** | `which_tool()` 只接受 `/usr/bin`、`/bin`、`/usr/sbin`、`/sbin` realpath（`:249-257`）；`devmem` 使用其返回路径（`:932-936`）。**但 `capture_fingerprint`/`capture_identity`/`capture_gpio`/`method_compare` 仍用裸名**：`run(["lsusb"])`（`:594-595`）、`run(["lspci"])`（`:596`）、`run(["dmesg"])`（`:702`, `:825`）、`run(["lsblk"])`（`:517`）、`run(["dmidecode"])`（`:509`）、`run(["gpioinfo"])`（`:815`）、`run_bytes(["dd",...])`（`:965-968`）；`which_tool` 只做存在性检查，不用于执行路径。 |
| (d) E DSH 哈希一致 | **PASS** | E `:619`/`:679`/`:889` 均为 `65ab7e83…`，与当前脚本一致；无 mismatch。 |
| (e1) B 24 文件修正 | **PASS** | B `:21`/`:740` 已写 24 个文件；`git ls-tree -r` 为 24。 |
| (e2) C #20 修正 | **PASS** | C `:131` 已改为“#20 仅对这四个改名 `_PRW` 死；其他 `PPRW` 消费者仍可能生效”。 |
| (e3) D follow-up 注 | **PASS** | D `:13-20` 已加 F 注：`GEN0` 定义、#20、Serialized、只读 `_INI`、备份、Layer 1 非 GO。 |
| (e4) E 输入哈希 | **PARTIAL** | `PHASE4-BRIEF` 已是 `dc01d093…`（当前一致）；`PHASE3-REPORT` 写 `e93cca21…`，当前 `a2a3e3bb…`（15:06 再次更新）。E 报告/DSH 脚本哈希正确，但这一输入行仍过期。 |

### F-7.3 Final script verdict

**PASS (read-only, conditional).**

- **No hardware write path was introduced**; `/dev/mem`/`/dev/port` remain `O_RDONLY`,
  `mmap` remains `PROT_READ`, `devmem` has no value, `dd` has no `of=`, and `--plan-only`
  still returns before either device is opened.
- S1, S2, S3, S5 are fixed and syntactically valid; no logic regression found in the
  changed paths.
- **S6 is only partial**, despite the “used for dmidecode/lsusb/lspci/dmesg/gpioinfo/devmem/
  busybox/dd” claim: most `run()` calls still use bare names, so the actual execution path
  is PATH-resolved. This is not a hardware write path, but it is a root execution-chain
  residual. In the intended clean SystemRescue environment the risk is low; a strict
  “zero bare-name execution” standard would be **NO-PASS** until `run()` uses
  `which_tool()` results (or absolute paths).
- E DSH hash matches `65ab7e83…`; E’s `PHASE3-REPORT` input hash is still stale
  (`e93cca21…` vs current `a2a3e3bb…`). This is a provenance residual, not a script
  safety issue.
- The script remains **UNAUDITED by its author** and must not be run until the operator
  accepts the S6 residual or fixes it; after any edit, recompute the hash and update
  E §10.2/DSH.

**B1 remains NO-GO; C remains the baseline.** A read-only run can exclude bad cases but
cannot prove causality, GEN writability, S0ix/S3 persistence, macOS execution, or
rollback.

*End of F-7. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no script execution.*

**FINAL: PASS** — S6 verified: all listed tools resolve through `which_tool`/`run_tool` (`dd` via `dd_path`; `devmem`/`busybox` via resolved paths); E `af06510a…` with PHASE3 `fedfc7db…` and DSH `faf81fd7…` matches. Residual: trusted-path symlink/TOCTOU only, and the author still labels the script UNAUDITED; it is read-only-audited for the one-boot experiment but **not authorized to execute without user approval**.
