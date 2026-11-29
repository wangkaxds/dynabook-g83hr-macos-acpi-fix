# G3 — 公开 GPE 0x6F / GPP_E_4 案例与既有修复

> **性质**：Phase-3 只读公开资料研究。访问日期 **2026-11-28**。
> **边界**：未购买文档、未登录、未绕过访问控制、未运行任何第三方脚本/二进制、未改本机 EFI/ACPI/BIOS/EC。
> **证据等级**：**L1** 直接观测（URL + 原文/数值/行）；**L2** 多源一致或带原始数据的自报；**L3** 推断；**L4** 已排除/不支持。
> **访问限制**：`bugzilla.kernel.org` 与 `lore.kernel.org` 对自动访问启用了 Anubis；本文使用 Wayback 公共存档、`lkml.iu.edu`/`openwall` 镜像和搜索索引。Reddit、Lenovo 论坛为 JS 渲染，部分只能引用搜索摘要，已在表中标注。

---

## 0. 结论（先看这里）

1. **存在一个与 B1 同机制、同 pad（GPP_E4）、同寄存器值的公开实机案例，但机型是 G83/HS，不是 G83/HR。**
   `soimy/dynabook-g83hs-acpi-fix`（G83/HS，基板字符串 A010D/0001，BIOS 8.90，kernel 7.2.15）报告：
   `GPP_E4` 为 level-high GPIO input → SCI，`GPI_GPE_STS=0x14`、`GPI_GPE_EN=0x10010`、
   `PADCFG0 & 0x06BE3F00 == 0x00080100`，`_L6F` 不处理该 pad。
   只清 `GPP_E_GPI_GPE_EN` bit4 后，`gpe6F` 从 **129.29/s → 0/s**，CPU0 `C3_ACPI` 从 **0.23% → 50.47%**；
   恢复 bit4 后回到 **130.55/s**。这是目前最强的“B1 机制在真实 Dynabook 上有效”的公开工程证据。[R1][R2][R3]

2. **它不是同一台机器，不能当同一块 PCB。**
   G83/HS 与本机都报基板字符串 **A010D/0001**；G83/HS 是 **BIOS 8.90**，本机是 **BIOS 8.60**，
   本机 SMBIOS SKU 是 **PCR10N**（平台/法规号，**不是 PCB 板号**）。同一 SoC/系列、同基板字符串、
   不同 BIOS/型号；`A010D/0001` 是共享基板族字符串，不是唯一 PCB 料号，不能证明 PCB 相同。[R38][R39]
   该仓库还是**单人自报、未同行评审**，但代码、AML 和 `validation/awake-gpp-e4.json` 是公开可复核的。
   本机与它的 `STS/GEN/PADCFG0` 数值相同，这是“两台机器观测到同一寄存器状态”的 L1/L2 证据，不是板级同一性。

3. **BIOS 8.90 不能当作修复。**
   上述 G83/HS 机器就是 **BIOS 8.90**，仍然需要 GPP_E4 修复；因此“把 8.60 升到 8.90 就好了”没有依据。
   目前没有公开的 G83/HR 8.90 DSDT/SSDT/SPI dump，不能证明 8.90 对 G83/HR 有效或无效；
   但 sibling 8.90 仍受影响，足以把“升 8.90 修复”从候选降为**低期望**。

4. **GPE 0x6F 是共享的 2-tier GPIO master，不是某一个设备。**
   Intel EDK2 TGL `GpioRegs.h` 明确写：`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`，
   “Groups mapped to 2-tier General Purpose Event will all be under one master GPE_111 (0x6F)”。[R30]
   公开案例里，0x6F 可来自 EC 风扇方法、NVMe root port wake、eSATA、`_L6F` 的其它 pad、冷启动锁存等。
   **同一个 GPE 号 ≠ 同一个源；同一个“CPU 100%” ≠ 同一个机制。**

5. **真正与 GPP_E4 直接相关的公开资料只有两份，且后者是前者的派生。**
   `soimy/dynabook-g83hs-acpi-fix`（G83/HS，BIOS 8.90）和 `kdjsf049/dynabook-gpe6f-fix`
   （G83/HU BIOS 8.60 实测、G83/HS 8.90 参考；2026-11-28 当天创建，明确致谢前者）。
   除此之外，没有找到任何公开案例直接点名 `GPP_E4` / GPIO 324；也没有 G83/HR 的公开 GPE 报告。

6. **macOS 侧没有公开的 GEN0 验证。**
   公开的 G83/HS Hackintosh EFI（97 stars）用的是 **RP03/04/05/08 `_PRW`→`XPRW` 抑制 + S0ixStandby/SSDT-DEEPIDLE**，
   配置里**没有** GPP_E4 GEN0，也没有 `_L6F` rename；其 issue #7 仍显示睡眠/唤醒问题，且没有 `gpe6F` 计数。
   **B 审计更正：** `soimy` 仓库本身（commit `60c2af9`）所有 commit 都没有
   `macOS`/`OpenCore`/`Darwin` 内容；“同机 macOS 也会出现，需要 OpenCore SSDT 补丁”
   属于派生的 G83/HU 仓库 A2（`kdjsf049/dynabook-gpe6f-fix`），不是 `soimy`。
   因此：**macOS 上 B1 仍是 L3；当前可部署基线仍是 C。**

7. **对 B1 的净影响**：
   - **加强**：blocker #3（GEN 是否可写）在 **G83/HS BIOS 8.90 + Linux ACPICA** 上被公开实测部分关闭；
     bit4 可写、写后读回、只影响 bit4、能清零 6F、可恢复。
   - **未关闭**：#1 E16、#2 wake loss、#4 S3 持久性、#5 #20 混淆、#7 macOS 解释器、#8 失败回滚。
   - **结论**：G3 **不支持**仅凭公开案例就在本机做硬件写；但它把“B1 机制不成立”的风险显著降低，
     并把“下一步在 G83/HR Linux 上做受控 GEN0 验证”提升为合理选项（仍需单独授权）。

---

## 1. 方法、检索面与限制

### 1.1 检索面

| 面 | 实际检索/读取 |
|---|---|
| Linux 内核邮件列表/提交 | `lore.kernel.org`（Anubis 阻断）、`lkml.iu.edu`、`lists.openwall.net`、`github.com/torvalds/linux` commit、ACPICA `evgpe.c` |
| Bugzilla | kernel bug 117481、188331、105491（Anubis；117481/188331 用 Wayback 存档） |
| GitHub issues/repos | `fwupd/firmware-lenovo#634`、`soimy/dynabook-g83hs-acpi-fix`、`kdjsf049/dynabook-gpe6f-fix`、`xiananliu/g83-11gen-hackintosh-tahoe-efi` |
| ACPICA/coreboot/EDK2 | ACPICA `AcpiEvGpeDispatch`/`AcpiEvFinishGpe`；Linux `pinctrl-tigerlake.c`；EDK2 TGL `GpioRegs.h`（mail-archive） |
| Hackintosh | TonyMacx86 `_L6F`→`XL6F`；G83/HS OpenCore EFI + issues；Olarila/InsanelyMac 仅作线索 |
| 日文 | Zenn、gist、note.com、Yahoo 知恵袋、修理店页面；关键词 `gpe6F`/`GPE 0x6F`/`dynabook G83 ACPI`/`高負荷`/`ファン` |
| 一般 web | Volumio、ASUS ROG、HP、Lenovo、Intel NUC、Fedora、Linux Mint、Linux.org、OpenBSD tech@ |

### 1.2 限制

- 没有厂商 schematic/boardview；没有 G83/HR 8.90 ACPI/SPI；没有 Windows GPIO/ACPI trace。
- 公开案例的诊断质量差异很大：有的只有“echo disable 就好了”，有的有完整 dmesg/acpidump/寄存器。
- 自报仓库的“实机验证”按 **L1（公开记录）+ L2（可复核的原始 JSON/代码）** 处理，不按厂商声明处理。
- A1 是公开 GitHub 仓库，但为**单人自报**；不能排除它与本案作者/社区存在关联，因此本文把它当作
  “公开可复核的工程记录”，**不当作独立第三方复现**。
- “没找到”只表示**公开索引中未发现**，不等于“证明不存在”。
- 未执行任何仓库脚本；`soimy` 的 AML 只做了静态阅读，未在本机加载。

---

## 2. 机制词汇：S / M1–M5

为了把“同症状”和“同机制”分开，本文使用以下标记：

| 标记 | 含义 |
|---|---|
| **S** | 同症状：一个核 100%、`irq/9-acpi`/`kworker` 高、`gpe6F` 高速增长；`disable`/`mask` 能降 CPU。 |
| **M1** | `0x6F` 是 2-tier GPIO master（共享汇总 GPE）。 |
| **M2** | 源是 level-high GPIO input → SCI，pending 位持续置位（GPP_E4 属于此类）。 |
| **M3** | AML `_L6F` 没有服务/清除该源：漏掉 pad、`AE_NOT_FOUND` 中止、或根本没有消费者。 |
| **M4** | ACPICA 清 PCH 状态后条件重使能；源仍有效 → 立即重新 latch；观测速率是 OS 派发环，不是硬件频率。 |
| **M5** | 源 pad 是 `GPP_E_4` / GPIO 324 / Linux pin 230。 |

### 2.1 为什么“有 `_L6F`”反而更糟

ACPICA `AcpiEvGpeDispatch()` 的逻辑（原文要点）：[R28]

- 先无条件 disable 该 GPE；
- 若有 handler/method，则调用；level GPE 在 `AcpiEvFinishGpe()` 中清 status，然后
  `ACPI_GPE_CONDITIONAL_ENABLE`；
- 若**没有** handler/method，则走 default：
  `"No handler or method for GPE %02X, disabling event"`，并永久保持 disabled。

也就是说：

- **完全没有 `_L6F`** 的 GPE，ACPICA 会在第一次触发后自动关掉，通常不会形成风暴；
- **有 `_L6F` 但方法不清理源** 的 GPE，ACPICA 认为“有人处理”，每次清 status 后重新使能；
  源仍高 → 立刻重新 latch → 风暴。

Linux commit `9c4aa1e` 的提交说明把这一点说得更直接：[R27]

> “Normally, if a GPE cannot be dispatched, ACPICA core automatically prevents the GPE from firing.
> But there are cases the GPE is dispatched by `_Lxx/_Exx` provided via AML table, and OSPM is lacking
> of the knowledge to get `_Lxx/_Exx` correctly executed to handle the GPE, thus the GPE flooding may
> still occur.”

这正好解释：本机 `_L6F` 存在、`AL6F` 处理四个别的 pad、E4 不在其中；ACPICA 不会自动关 0x6F，
而每次 `_L6F` 返回后 0x6F 又被重新使能 → 352/s。G83/HS 的 `_L6F` 同样漏掉 E4 → 129/s。
**“孤儿 GPE”不是“没有方法”，而是“有方法但不服务这个源”。**

### 2.2 0x6F 的权威定义

Intel EDK2 Tiger Lake `GpioRegs.h`（2021-02-04，mail-archive）：[R30]

```c
///
/// Groups mapped to 2-tier General Purpose Event will all be under
/// one master GPE_111 (0x6F)
///
#define PCH_GPIO_2_TIER_MASTER_GPE_NUMBER  0x6F
```

同文件给出 TGL-LP GPP_E 的寄存器偏移，与本机 E3b 完全一致：
`GPP_E_PAD_OWN 0x40`、`HOSTSW_OWN 0xBC`、`GPI_GPE_STS 0x014C`、`GPI_GPE_EN 0x016C`、
`PADCFG_OFFSET 0xA70`。Linux `pinctrl-tigerlake.c` 给出 GPP_E 为 pin 226–250、GPIO base 320，
pin 230 = `SATA_DEVSLP_0` → GPIO 324。[R29]

> 本地 audit 还引用了 coreboot TGL `pmc.asl` 的 `GPIO_TIER_2` bit；本次尝试直接抓取当前 coreboot main
> 的 `pmc.asl` 未成功（路径已变/404），因此本文以 EDK2 `GpioRegs.h` 作为 0x6F 的一手定义，
> coreboot 仅作为本地 audit 的交叉引用，未在本文逐字复核。

> 这证明“0x6F 是共享 master”“E4 的芯片侧编号是 324”“E4 的默认功能名是 SATA_DEVSLP_0”，
> **不证明**本机 E4 的板级网络是 SATA；G83/HS 也明确说板级信号未识别。

---

## 3. 表 A — 同系列 / 同 pad / 同机制

> 这些是权重最高的案例。G83/HS、G83/HU、G83/HR 是**同系列不同型**；不能当同一块板。

| # | 来源 / 日期 | 机型 / BIOS / 内核 | GPE / 源 / 证据 | 修复 / 结果 | 适用性 |
|---|---|---|---|---|---|
| **A1** | [R1][R2][R3] `soimy/dynabook-g83hs-acpi-fix`；commit `60c2af9` **2026-11-18**；验证 JSON `2026-11-18` | dynabook **G83/HS**，基板字符串 **A010D/0001**，**BIOS 8.90**，kernel **7.2.15-1-omarchy** | `GPP_E4` level-high GPIO→SCI；`STS=0x14`、`GEN=0x10010`、`PADCFG0 & 0x06BE3F00 == 0x00080100`；`_L6F` 漏掉该 pad；板级信号**未识别** | 只清 `GPP_E_GPI_GPE_EN` bit4：`gpe6F 129.29→0/s`、`C3_ACPI 0.23→50.47%`；恢复后 `130.55/s`。另有 sleep-only `mask 6F` | **最高**：同 pad、同 `STS/GEN/PADCFG0 mask/GGPE/ISME`、同机制、自报实机有效；但 PADCFG1/HOSTSW/PAD_OWN 未公开、Linux only、同基板字符串/不同 BIOS/型号；无原始 dump/第三方复现 |
| **A2** | [R5] `kdjsf049/dynabook-gpe6f-fix`；initial commit **2026-11-28 13:03 UTC** | dynabook **G83/HU**（**BIOS 8.60 实测**）；G83/HS 8.90 参考；V83/HS 未实测 | `gpe6F` 约 **300/s**，`enabled unmasked`；sleep 后约 2 s 自动唤醒；无原始寄存器 | 仅睡眠期 `mask 6F`、唤醒后 unmask；核心思路来自 A1；**明确说 macOS 需 OpenCore SSDT 补丁，但未提供** | **中高**：证明 G83/HU 8.60 同症状；派生自 A1，**不是独立验证**；不覆盖醒着时的 GEN0 |
| **A3** | [R6] Volumio 论坛 page 53，posts **1089–1091**，**2024-12-14/15** | 帖内型号不一致：post 1089 写 **G82/HU**，post 1090/1091 写 **G83/HU**；i5-1145G7；Volumio 3.757 x64 | CPU#0 **98%**；`grep -r /sys/firmware/acpi/interrupts/` 发现 **`gpe6F` 高**；无 dmesg/寄存器 | `echo "disable" > .../gpe6F` 后 CPU#0 下降；**无 mask/重启持久化讨论** | **中**：同系列、同 GPE、Linux 可复现；型号自相矛盾，机制未证 |
| **A4** | 本机（对照）[R34][R35] | dynabook **G83/HR**，基板字符串 **A010D/0001**，SMBIOS SKU **PCR10N**，**BIOS 8.60**（2023-07-19），kernel **6.18.60-1-lts** | `GPP_E4`：`PADCFG0=0x00080102`、`STS=0x14`、`GEN=0x10010`、`HOSTSW_OWN=0x2080` bit4=0、`PAD_OWN=0`；352/s；`_L6F` 漏 E4 | 当前仅 C（`_L6F→XL6F`）；B1 NO-GO | **本机基线**；与 A1 的 `STS/GEN/PADCFG0` 数值一致 |
| **A5** | [R7][R8][R9] `xiananliu/g83-11gen-hackintosh-tahoe-efi`；issues #7 **2026-11-21**，README 更新至 2026-11 | dynabook **G83/HS**，i5-1135G7，macOS Sequoia 15.8.x / Tahoe 26.x，OpenCore 1.0.8；issue #1 报告机 **BIOS 6.30**（可能另一台） | 配置：RP03/04/05/08 **`_PRW`→`XPRW`**、`SSDT-G83-RPWAKE`、`SSDT-DEEPIDLE`、S0ixStandby；**无 GPP_E4 GEN0、无 `_L6F` rename** | 声称 1.4.8 改善异常循环唤醒；issue #7 仍报睡眠复位/黑屏，**无 `gpe6F` 计数** | **macOS 侧参考**：同系列、同 GPE 的 `_PRW` 抑制路线；**不是 GPP_E4 修复的验证** |

### 3.1 表 A 的关键读法

- **A1 是“同机制”而非“同机器”**：两者都报 A010D/0001 基板字符串，但 BIOS 8.90 vs 8.60、型号/配置不同；
  A010D/0001 是共享基板字符串，不是唯一 PCB 料号。[R38][R39] A1 的 `STS=0x14`、`GEN=0x10010`、`PADCFG0` 掩码
  与本机完全一致；这不是“模型假设”，是两台机器各自读出的相同寄存器状态。
- **A2 说 G83/HU BIOS 8.60 也有 300/s 的 6F 风暴**，并明确“同机 macOS 也有，需要 OpenCore SSDT”。
  但它是 A1 的派生脚本，且创建于 2026-11-28（本报告同日），**不能当第二份独立证据**。
- **A3 的型号有冲突**：同一帖先写 G82/HU、后写 G83/HU。它只能证明“Dynabook 同代 + Linux + gpe6F + disable 有效”，
  不能证明具体型号。
- **A5 是 macOS 上最接近的公开工程实践**：它没有用 GEN0，而是把 RP03/04/05/08 的 `_PRW` 改成 `XPRW`
  来抑制 GPIO wake。这条路线只能阻止“这些 root port 作为 wake 源”，**不能阻止醒着时 E4 持续拉高 6F**；
  A1 也明确说它的 awake GPP_E4 修复与 sleep 修复是两件事。

---

## 4. 表 B — 同 GPE 0x6F、不同机型/源

> 这些案例证明 0x6F 是跨厂商、跨代的共享 GPE；**不证明**它们的源是 GPP_E4。

| # | 来源 / 日期 | 机型 / BIOS / 内核 | 源 / 证据 | 修复 / 结果 | 机制 | 适用性 |
|---|---|---|---|---|---|---|
| **B1** | [R10] `fwupd/firmware-lenovo#634`，**2026-10-05** | Lenovo **ThinkPad T14p Gen4** 21XN0001CD，**BIOS 1.8**（2026-06-05），Manjaro **kernel 7.2.3** | DSDT `_L6F→AL6F` 无条件引用 `\_SB.PC00.RP05.WAKG`；该符号只在 RP02 SSDT 定义；NVMe RP05 wake 时 `AE_NOT_FOUND`，GPE 未清 → **0x6F storm**；dmesg 4 次/~2 ms | `echo mask > .../gpe6F`（**必须 mask，不能 disable**，否则 suspend 重新 enable）；persist 用 systemd oneshot | **S+M1+M3+M4**（M3=方法中止；源是 NVMe RP05） | **同 GPE/同“方法中止→level 重触发”机制**；不同源；证明 `mask` vs `disable` 的差异 |
| **B2** | [R11] Launchpad **#2126636**，报 **2025-10-02**，解决 **2026-02-22** | ASUS **ExpertBook P3605CVA**，**BIOS 302**（2025-05-17），Ubuntu 25.04 **kernel 6.14.0-33**；后 6.18.7 | `\_SB.PC00.LPCB.H_EC.TFN1._FST` 引用不存在的 `CFSP` → `AE_NOT_FOUND`；IRQ9 113M+；`gpe6F` 同数 | `echo disable > .../gpe6F` 立即降 CPU；sound/EC/键盘/触摸板正常；Windows 双启动正常 | **S+M1+M3+M4**（源是 EC thermal 方法，不是 GPIO） | **同 GPE/同方法中止机制**；不同源；证明“Windows 正常 ≠ firmware 没 bug” |
| **B3** | [R12] kernel bug **188331**（Wayback 2020-11-11 存档），报 **2016-11-21**，关 **2018-12-27** | 自定义桌面（`aaron-xub16desk`），Ubuntu 16.04，**kernel 4.4.0-47**；后 4.15/4.19-rc5；**具体主板未在可读文本中给出** | `_L6F` 引用不存在的 `PGRT` → `AE_NOT_FOUND`；**1000/s（后 2000/s）**；插 **eSATA 外置硬盘**触发；附 dmesg/acpidump/lspci/整个 `/var/log` | 无确定修复；ACPICA 讨论过日志限流（`ACPI_DO_ONCE`）和表执行 flags，但没有根因修复；Robert Moore：`"why is this GPE ever enabled?"`；**CLOSED INSUFFICIENT_DATA** | **S+M1+M3+M4**（M3=方法中止；源=eSATA/`_L6F`） | **最接近“孤儿 `_L6F`”的原始日志案例**；证明上游也未能修；不同源 |
| **B4** | [R15] Linux Mint 论坛，**2016-06-08**；[R32] gist，**2016-12-16** | ASRock **H110M-DGS** + Pentium G4400，Linux Mint 17.3（kernel 未记）；ASRock **B150M PRO4**；ASRock **Z170 Extreme6** + i7-6700；ASRock **H110M-HDS** | `ACPI Exception: AE_NOT_FOUND, while evaluating GPE method [_L6F]`；syslog ~1 MB/s；一个核 100%；`gpe6F` | `echo disable` 可立刻止血；**BIOS L1.71 / 2.60 / 7.30 更新后 `gpe6F=0`**；gist 用 BIOS flash 解决 | **S+M1+M3+M4** | **同机制、Skylake 代**；证明“BIOS 更新确实修过 0x6F”；但都是 ASRock/Skylake，不能外推到 G83 |
| **B5** | [R16] Hawramani 博客，**2017-01-02** | ASRock **Z170 Pro4** + i7-6700K，Ubuntu（版本未记） | `ACPI Error: Method parse/execution failed [\_GPE._L6F] ... AE_NOT_FOUND`；`kworker` 100%；`kern.log/syslog` 1 MB/s | BIOS **7.3/7.5** 更新后 kworker 正常、日志不再刷 | **S+M1+M3+M4** | 同上；BIOS 修复的又一例 |
| **B6** | [R17] Fedora Discussion，**2026-04-04** | ASRock **H170 Pro4S** + i5-6400，Fedora 43 **kernel 6.19.10**，**BIOS P1.80**（2016-01-22） | `gpe6F: 49954`、`EN STS enabled unmasked`；`gpe_all: 49955`；一个核被 `kworker/0:*` 打满；Windows 10 双启动无此问题 | `echo disable` 后 CPU 立刻降；systemd unit 持久化；`acpi_mask_gpe=0x06` 无效（错误的 GPE 号） | **S+M1+M4**（未给 `_L6F` 错误文本，M3 未证） | 2026 年仍在上演；证明 `disable` 的即时有效性；不同代 |
| **B7** | [R18] ASUS ROG 论坛，**2020-08-05** | ASUS **ProArt Z490-CREATOR 10G**，**BIOS 607**（后 0707 仍旧），i7-10700K，Win10 2004 + Ubuntu 20.04 | **冷启动**后一个核被 `ACPI.sys`/`gpe6F` 打满；重启/进 BIOS 再退出/断 PSU 可解；两种 OS 都有 | 无彻底修复；workaround 是重启或 BIOS 进出 | **S+M1+M4**（冷启动锁存；公开文本未给 AML 错误证据） | 证明“0x6F 可以是冷启动固件锁存”；是否与 `_L6F` 无关未证 |
| **B8** | [R19][R37] HP 社区，**2019-07**（page 3 post 2019-07-21）；另一帖 **2018-05-14**（Omen 17-an051nd） | HP **OMEN 15/17**（同帖含 ZBook 17 G5），Windows + Linux；**Omen 17-an051nd**，i7-7700HQ，Kubuntu，**BIOS F.15.rev.A** | Windows `System`/`ACPI.sys` 高 CPU，标题即 **GPE.L6F Storm**；Linux 同症状；Omen 17 登录后约 1 分钟 8 线程之一 **90–95%**，`gpe6F` | Linux `echo disable > .../gpe6F` 可绕过；Windows 无等价用户态控制；Omen 17 作者确认 Windows 也有，最新 BIOS F.15 未修 | **S+M1+M4**（源未证） | 跨 OS、跨厂商；证明 Windows 不免疫、最新 BIOS 也不一定修；不同源 |
| **B9** | [R20] Lenovo 论坛（仅搜索摘要可读；页面 JS；**日期未获取**） | Lenovo **IdeaCentre 510A-15ICB**，Windows 11 + Ubuntu | 搜索摘要：Ubuntu 下 **GPE 0x6F 约 5,600 events/s**；mask 后 CPU idle 99.5% | `mask GPE 0x6F` 有效 | **S+M1+M4**（源未证） | **弱证据**（未能读取全文/日期）；只作同症状补充 |
| **B10** | [R21] Intel Community（Wayback 2022-11-13），**2022-11-01** | Intel **NUC 11 Pro Kit NUC11TNHi70L**（11 代 Core i7，TGL-U），OpenBSD；BIOS **67–69**；另复现于 Jasper Lake N5105 | `ACPI GPE 0x6F` 不受控触发；ACPI 内核线程 100% 一个核；OpenBSD `marc.info` 线程；mask 有效 | OpenBSD 自定义 patch/mask；Intel 未给根因 | **S+M1+M4**（无 pin 证据；M3 未证） | **同 SoC 代（TGL-U）+ 同 GPE**；不同 OS；说明 TGL 上 0x6F 风暴并非本机独有 |
| **B11** | [R23][R24] LKML/Patchwork，**2026-11-16/17** | Lenovo **ThinkPad P1 Gen 9 (21UF, Panther Lake)**，**BIOS N4SET31W 1.10 / N4SET32W 1.11** | 固件使能 NVMe root port **RP05 `_PRW`**；NVMe 进入 D3 时 spurious PME → **GPE 0x6F (SCI)**；s2idle 每次 ~2.5 s 被唤醒 | `mask gpe6F` 或 `/proc/acpi/wakeup` 关闭 RP05 wake 可保持睡眠；提交 PCI quirk 在 late_initcall 关闭 RP05 wake | **S+M1+M4**（spurious PME；公开文本未分析 `_L6F`） | **同 GPE、现代平台**；证明“0x6F 也可以是 root port wake”；修复在 `_PRW`/wake 层，不在 GEN0 |
| **B12** | [R22] OpenBSD tech@，**2023-02-23** | 跨厂商：Intel NUC、Lenovo T480s、HP OMEN、ASUS、Apple 等 | 提出 5 s 窗口、>2000/s 判定 storm、自动 disable GPE 的 patch；引用 Intel NUC 0x6F 线程 | patch 讨论；不是上游默认行为 | **S+M1**（通用） | 证明 0x6F 风暴是跨厂商已知问题；不提供 GPP_E4 结论 |

### 4.1 表 B 的关键读法

- **B1/B2/B3 是“同 GPE + 同方法中止机制”**：`_L6F`/`_FST` 因缺失符号 `AE_NOT_FOUND` 中止，
  level GPE 被 ACPICA 清 status 后立刻重触发。它们与“E4 漏 pad”在**软件机制**上同型，但**源不同**。
- **B7 是“冷启动锁存”**：重启/BIOS 进出能解，说明不是持续高电平；这提醒我们“同症状”可能只是
  firmware 在 cold boot 把某个 2-tier latch 留住了，不一定是 E4。
- **B10 是同 SoC 代**（TGL-U i7-1165G7 级），但没有 pin/寄存器证据；不能拿它证明 E4。
- **B11 是现代同 GPE 反例**：公开文本说源是 NVMe root port 的 spurious PME，但没有说明它经过哪个
  GPIO pad、是否 level；它的修复在 `_PRW`/wake 层，不是 GEN0。这再次说明“0x6F 号相同”远不等于“机制相同”。
- **B12 是元证据**：跨厂商的 0x6F 风暴早已有之；不要把它当成“Dynabook 特有”。

### 4.2 其他同症状线索（未入表）

- **XMG Fusion 15**，**BIOS 0134**，Linux **kernel 5.8.0-55**：Reddit r/XMG_gg 帖称一个 CPU 持续处理
  `gpe6F` 中断；无寄存器/AML 证据。仅作“同症状”补充：
  <https://www.reddit.com/r/XMG_gg/comments/nrxrf5/insane_cpu_usage_by_acpi_interrupt_linux/>
- **FreeBSD 论坛** “Disabling GPE6 - GPE flooding prevention”：搜索摘要显示用户在 FreeBSD 上也要
  禁用 `gpe6`/`gpe6F`；访问时返回 503，未读取全文。仅作跨 OS 线索：
  <https://forums.freebsd.org/threads/disabling-gpe6-gpe-flooding-prevention.56963/>

---

## 5. 表 C — 同“方法中止→level 重触发”机制、不同 GPE

> 这些案例的 GPE 号不是 0x6F，但机制与 A1/A4 的“AML 方法中止 → GPE 重触发”同型。
> 它们用于证明**机制类别**，不能用于证明 0x6F/GPP_E4。

| # | 来源 / 日期 | 机型 / 内核 | GPE / 证据 | 修复 / 结果 | 适用性 |
|---|---|---|---|---|---|
| **C1** | [R13] kernel bug **117481**（Wayback 2019-08-19 存档），报 **2016-05-01**，关 **2017-07-04** | **2016 MacBook Pro**，Ubuntu，**kernel 4.4.0-21** | **GPE 0x06**；`gpe06: 222,309,848 enabled`；一个核 80–90% `kworker`；`_L06` 是 IGPU display 方法；附 acpidump/perf/中断计数 | `echo disable > .../gpe06` 释放核心；上游最终以 `acpi_mask_gpe=`（commit `9c4aa1e`）提供通用 quirk | **同机制类别**（不同 GPE）；是 `acpi_mask_gpe` 的源头案例；证明“disable 可止血、上游不做 DMI quirk” |
| **C2** | [R25] Zenn，**2025-10-14** | dynabook **RZ/EX**（Meteor Lake），**BIOS 21.91**，Ubuntu 24.04，kernel **6.15.1/6.15.2** | **GPE 0x6E**（EC）；`_Q01` 引用缺失 `CHRG` → `AE_NOT_FOUND`；I2C-HID 触摸板超时；`gpe6E` 高频 | `acpi_mask_gpe=0x6e` / `echo disable`；副作用：电池更新可能延迟 | **同厂商、同“EC 方法中止→GPE 风暴”机制**；不同 GPE/机型；日文社区最接近的案例 |
| **C3** | [R26] GitHub gist，**2026-08-24** | dynabook（DSDT OEM `DYNABO` / `OK0119` / 2023-10-19），Arch Linux，kernel **7.1.4**，ACPICA 20251212 | **GPE 0x6E**；`_Q01` 每 20–30 s 调 `Notify(CHRG)`，`CHRG` 不存在 → `AE_NOT_FOUND`；`gpe6E` **997/60 s（~17/s）**；伴随 `ACPI Large Reference Count` printk flood | **DSDT patch**：给 `Notify(CHRG)` 加 `CondRefOf` 守卫；OEM Revision +1；initrd override；`cmp` 验证；无 GPE mask | **同厂商、同机制、不同 GPE**；是“根因在 AML，不在 GPE 号”的强案例；但它是 EC query，不是 GPIO SCI |

### 5.1 表 C 的关键读法

- C1 证明：**level GPE + 方法每轮都失败** 足以让一个核 80–90%；`disable` 是有效止血；
  上游的结论是“这类问题通常是 kernel/AML 的 feature gap，不做 endless DMI quirk，给 `acpi_mask_gpe=`”。
- C2/C3 证明：**Dynabook 的 EC `_Q01`/`CHRG` 缺失** 是另一个真实、可复现的 Dynabook 固件 bug；
  C3 的 DSDT patch 是“补命名空间”而不是“清 GPE”，与 B1 的“清 GEN”是两种不同层次的修复。
- 这三个案例都不能直接套到 GPP_E4：它们的 GPE 号、源、AML 方法都不同。

---

## 6. 重点案例详注

### 6.1 A1 — G83/HS：目前唯一有解码寄存器摘要 + 自报 GEN0 的公开案例

**来源**：[R1] README、[R2] `validation/awake-gpp-e4.json`、[R3] `acpi/SSDT-GPPE4.dsl`。
**机器**：dynabook G83/HS，A010D/0001，BIOS 8.90，Omarchy，kernel 7.2.15-1-omarchy。
**日期**：commit `60c2af9` 2026-11-18；awake 验证 `tested_at 2026-11-18`。

**解码寄存器摘要/行为（JSON 原文；不是原始 dump）**：

```json
"gpio_evidence": {
  "pad": "GPP_E4",
  "trigger": "level-high GPIO input routed to SCI",
  "native_ggpe": "0x6F",
  "native_isme": 1,
  "group_status": "0x00000014",
  "native_group_enable": "0x00010010",
  "awake_repair_group_enable": "0x00010000",
  "board_signal_identified": false
}
```

**实测（10 s 窗口，电池）**：

| 指标 | before | during | after |
|---|---:|---:|---:|
| `gpe6F` events/s | 129.29 | **0.0** | 130.55 |
| `gpe6E` events/s | 35.2 | 36.8 | 35.89 |
| CPU0 `C3_ACPI` % | 0.23 | **50.47** | 0.35 |
| Package C10 % | 0.0 | 0.0 | 0.0 |
| RAPL package W | 6.44 | 5.39 | 6.10 |

安装后的三次 10 s 采样：`gpe6F` **0/0/0**，`gpe6E` 35.69/35.70/34.4，C3 **51.82/61.20/65.43%**，
Package C10 仍 0。说明不是一次性“测量窗口碰巧没触发”，而是持续抑制。

**AML 关键片段**（`SSDT-GPPE4.dsl`）：

```asl
OperationRegion (E4GR, SystemMemory, (\LPCB + 0x006A014C), 0x24)
Field (E4GR, DWordAcc, NoLock, Preserve)
{
    E4ST, 32,
    Offset (0x20),
    E4ER, 32
}
Field (E4GR, DWordAcc, NoLock, Preserve)
{
    Offset (0x20),
        , 4,
    E4EN, 1
}
...
If ((\_SB.GGPE (0x090E0004) == 0x6F) && ((E4CF & 0x06BE3F00) == 0x00080100))
{
    E4LG ("before", E4ER)
    E4LG ("status", E4ST)
#ifdef E4_DISABLE
    Store (Zero, E4EN)
#endif
    E4LG ("after", E4ER)
}
```

**它证明了什么**：

- `GPP_E4` 在该板上确实是 **level-high GPIO input → SCI**；
- `_L6F` 确实漏掉该 pad（与 A4 的 `_L6F`/`AL6F` 漏 E4 同型）；
- `GPP_E_GPI_GPE_EN` bit4 **可写**，只清 bit4 就能把 6F 降到 0，且 `E4ER` 读回证明其它位未变；
- `0x14 / 0x10010` 不是本机独有，sibling 也是同一状态；
- 板级网络**仍然未知**（作者明确写 `board_signal_identified: false`）。

**它没有证明什么**：

- 不是 G83/HR、不是本机 SKU/BIOS 8.60；
- 没有 macOS 数据；没有 AppleACPIPlatform 执行证据；
- 没有 E16 测试（它的 `GEN=0x10010` 同样 bit16=1；修复保留 bit16，但没有触发 E16）；
- 没有 S3 测试（它的 sleep 修复用 s2idle + mask 6F，不是永久 GEN0）；
- 没有失败回滚测试（只有读回和 restore，没有“GEN 写失败/被锁”场景）。

> **对本机的意义**：B1 的“地址/bit/可写性”在 sibling Linux 上被实测；这比 A2 的“地址算得对”强一个数量级。
> 但“macOS 上也能执行、睡眠不丢 wake、E16 不炸、失败可回滚”仍未被公开证明。

### 6.2 A2 — G83/HU BIOS 8.60：同症状、同系列、但派生

**来源**：[R5]，2026-11-28 创建，4 个 commit。README 明确：

- G83/HU（**BIOS 8.60，实测**）、G83/HS（8.90，参考仓库验证）、V83/HS（未实测）；
- `gpe6F` 约 **300/s**，suspend 后约 **2 s** 自动唤醒；
- 修复只是 **sleep 前 mask 6F、wake 后 unmask**；
- “同一台机器安装 macOS 时也会出现（macOS 需要 OpenCore SSDT 补丁，本脚本不覆盖）”；
- 核心思路来自 A1，且明确说 A1 还包含 CHRG SSDT 和醒着时的 GPP_E4 修复。

**价值**：它把“G83/HU 8.60 也有 6F 风暴”写成了公开记录，且 8.60 与本机 BIOS 同版；
但它是 A1 的派生、当天创建、没有原始寄存器/日志，**不能作为独立验证**。
它也没有做 GEN0，所以不能用来证明“8.60 上 GEN0 可写”。

### 6.3 A3 — Volumio / Dynabook G83/HU：同症状的最早公开记录之一

**来源**：[R6] page 53，posts 1089–1091，2024-12-14/15。
帖子先写 **G82/HU**，后写 **G83/HU**；CPU i5-1145G7；Volumio 3.757 x64。

关键原文：

```text
# grep . -r /sys/firmware/acpi/interrupts/
gpe6F is high number.
# cp /sys/firmware/acpi/interrupts/gpe6F /BKUP1
# echo "disable" > /sys/firmware/acpi/interrupts/gpe6F
...
The result of “top” command showed lowered CPU#0 performance by gpe6F disable
on Dynabook G83/HU.
```

**价值**：证明同系列 Linux 上 `gpe6F` 风暴真实存在，`disable` 可降 CPU；
**局限**：型号冲突、无 dmesg/寄存器、无 `_L6F` 文本、无重启/睡眠验证。

### 6.4 B1 — ThinkPad T14p Gen4：`mask` vs `disable` 的最佳教材

**来源**：[R10]，2026-10-05，BIOS 1.8，Manjaro kernel 7.2.3。

DSDT 事实：`_L6F` 调 `AL6F`；`AL6F` 无条件引用 `\_SB.PC00.RP05.WAKG`；
该符号只在 RP02 的 SSDT 定义，RP05 缺失；NVMe RP05 wake 时 `AE_NOT_FOUND`，方法中止，
level GPE 0x6F 立刻重触发；dmesg 4 次/~2 ms。

修复：

```bash
echo mask | sudo tee /sys/firmware/acpi/interrupts/gpe6F
```

作者明确：**必须 `mask` 而不是 `disable`**，因为 ACPI suspend 路径会重新 enable 这个 wake GPE。
这与本机 audit 的“`disable` 不持久、`mask` 持久”一致；也是 macOS 没有 sysfs 的现实痛点。

### 6.5 B2 — ASUS ExpertBook P3605CVA：EC 方法中止 → 0x6F

**来源**：[R11]，2025-10-02 报告，2026-02-22 解决；BIOS 302；Ubuntu 25.04 kernel 6.14。

`\_SB.PC00.LPCB.H_EC.TFN1._FST` 引用不存在的 `CFSP` → `AE_NOT_FOUND`；
IRQ9 113M+，`gpe6F` 同数；`echo disable > gpe6F` 立即降 CPU，sound/EC/键盘/触摸板正常；
Windows 双启动无问题。

**价值**：证明“同 GPE 0x6F + 方法中止 + level 重触发”不是 Dynabook 独有；
也证明“Windows 正常”不能反推 firmware 没 bug；但源是 EC thermal，不是 GPIO。

### 6.6 B3 — kernel bug 188331：最接近“孤儿 `_L6F`”的原始日志

**来源**：[R12] Wayback 2020-11-11 存档；报 2016-11-21，关 2018-12-27；kernel 4.4.0-47 → 4.15/4.19-rc5。

原始 dmesg：

```text
ACPI Exception: AE_NOT_FOUND, while evaluating GPE method [_L6F]
ACPI Error: [PGRT] Namespace lookup failure, AE_NOT_FOUND
ACPI Error: Method parse/execution failed [\_GPE._L6F], AE_NOT_FOUND
```

- 约 **1000 次/s**（2016），后 **2000 次/s**（2018）；
- 触发条件：插 **eSATA 外置硬盘**；
- 附 `acpidump`、`lspci -vx`、`/sys/firmware/acpi/interrupts/gpe6F`、整个 `/var/log`；
- Robert Moore（ACPICA）分析 `_L6F` 后问：**“why is this GPE ever enabled?”**；
- 最终 **CLOSED INSUFFICIENT_DATA**，没有根因修复；只讨论过 `ACPI_DO_ONCE` 日志限流。

**价值**：它与本机最像——`_L6F` 存在、引用缺失符号、方法中止、level GPE 重触发；
它证明这类问题在 2016–2018 年就没被上游修好，不能指望“新版内核自动修”。
**局限**：主板型号未在可读文本中给出；源是 eSATA，不是 E4；没有 GPP_E4 数据。

### 6.7 B11 — ThinkPad P1 Gen 9：0x6F 的另一种现代形态

**来源**：[R23][R24]，2026-11-16/17，Panther Lake 21UF，BIOS 1.10/1.11。

LKML 原文：

> “firmware enables the ACPI wake capability (`_PRW`) of PCIe root port 00:1c.4 … a spurious PME is raised …
> which sets ACPI GPE 0x6F (SCI). … masking gpe6F, or disabling RP05 wake via `/proc/acpi/wakeup`,
> makes s2idle stay asleep.”

修复是在 `drivers/pci/quirks.c` 里 late_initcall 关闭 RP05 的 wake，不是清 GEN，也不是改 `_L6F`。
**价值**：证明 0x6F 在现代平台仍然被用作 root port wake 的汇总 GPE；修复可以在 `_PRW`/wake 层；
**局限**：公开文本没有说明该 wake 经过哪个 GPIO pad/是否 level，也不是 GPP_E4，不能套到本机 awake 风暴。

---

## 7. “同症状” vs “同机制”矩阵

| 案例 | S | M1 0x6F master | M2 level GPIO→SCI | M3 `_L6F` 漏/中止/无消费者 | M4 OS 重触发环 | M5 GPP_E4 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **A1 G83/HS 8.90** | ✅ | ✅ | ✅ | ✅（漏 pad） | ✅ | ✅ |
| **A2 G83/HU 8.60** | ✅ | ✅ | [INF] | [INF] | ✅ | [INF]（派生自 A1） |
| **A3 Volumio G83/HU** | ✅ | ✅ | ? | ? | [INF] | ? |
| **A4 G83/HR 本机** | ✅ | ✅ | ✅ | ✅（漏 pad） | ✅ | ✅ |
| **A5 G83/HS Hackintosh** | ⚠️（睡眠） | ✅ | [INF] | ? | ✅ | [INF] |
| **B1 T14p** | ✅ | ✅ | ?（NVMe RP05；是否 level GPIO 未证） | ✅（WAKG 缺失） | ✅ | ❌ |
| **B2 ASUS P3605CVA** | ✅ | ✅ | ❌（EC thermal） | ✅（CFSP 缺失） | ✅ | ❌ |
| **B3 bug 188331** | ✅ | ✅ | ?（eSATA/`_L6F`；是否 level GPIO 未证） | ✅（PGRT 缺失） | ✅ | ❌ |
| **B4 ASRock Skylake** | ✅ | ✅ | ? | ✅（`_L6F` AE_NOT_FOUND） | ✅ | ❌ |
| **B5 ASRock Z170 Pro4** | ✅ | ✅ | ? | ✅（`_L6F` AE_NOT_FOUND） | ✅ | ❌ |
| **B6 ASRock H170 Pro4S** | ✅ | ✅ | ? | ?（无错误文本） | [INF] | ❌ |
| **B7 ASUS ProArt Z490** | ✅ | ✅ | ? | ?（冷启动锁存） | [INF] | ❌ |
| **B8 HP OMEN** | ✅ | ✅ | ? | ? | [INF] | ❌ |
| **B10 Intel NUC11** | ✅ | ✅ | ? | ? | [INF] | ❌ |
| **B11 P1 Gen 9** | ✅ | ✅ | ?（spurious PME；是否 level GPIO 未证） | ?（`_L6F` 未分析） | ✅ | ❌ |
| **C1 MacBookPro 2016** | ✅ | ❌（GPE 0x06） | [INF] | ✅（`_L06` 失败） | ✅ | ❌ |
| **C2 Dynabook RZ/EX** | ✅ | ❌（GPE 0x6E） | ❌（EC） | ✅（CHRG 缺失） | ✅ | ❌ |
| **C3 Dynabook DYNABO** | ✅ | ❌（GPE 0x6E） | ❌（EC） | ✅（CHRG 缺失） | ✅ | ❌ |

> `?` = 公开资料没有足够证据；`[INF]` = 本文推断；`❌` = 明确不匹配。
> 只有 A1/A4 同时满足 S+M1–M5；A2 是派生；其余都是“同 GPE”或“同机制类别”，不是同源。
> B1/B3/B11 的源不是 GPP_E4，且公开资料没有证明其 wake 信号一定是 level-high GPIO input，
> 因此 M2 标 `?` 而不是 `❌`；这不影响“它们不是 M5/GPP_E4”的结论。

---

## 8. 既有修复清单与适用性

### 8.1 总表

| 修复 | 公开证据 | 验证强度 | 作用层 | 对本机 macOS 的适用性 | 备注 |
|---|---|---|---|---|---|
| **BIOS 更新** | ASRock L1.71/2.60/7.30、ASRock Z170 7.3/7.5、B150M flash | 多例用户实测（L2） | 固件 GPIO/AML 表 | **低**：G83/HS **8.90 仍受影响**；无 G83/HR 8.90 证据 | 不能把“升 8.90”当修复；不要刷 BIOS |
| **`echo disable > gpe6F`** | A3、B2、B4、B5、B6、B8、C1 | 多例（L2） | Linux sysfs，GPE disable | **不适用**（macOS 无 sysfs） | 立即止血；suspend 后可能被重新 enable |
| **`echo mask > gpe6F`** | B1、B9、B11、A1 sleep | 多例（L2） | Linux sysfs，`ACPI_GPE_MASKED` | **不适用** | 比 disable 持久；适合 wake GPE；仍不解决醒着时的源 |
| **`acpi_mask_gpe=0x6F`** | commit `9c4aa1e`、C1、B12 | 上游机制（L1/L2） | Linux boot param（0x00–0x7F） | **不适用** | 启动即 mask；不能按需 unmask；不是根因 |
| **`_PRW` 抑制（RP03/04/05/08）** | A5、B11 | 工程实践 + 单 patch（L2） | ACPI `_PRW`/wake | **部分适用**：可阻止这些 root port 作为 wake；**不解决 awake 6F** | 本机 config 已有类似 #16–#19；A5 没有 GEN0 |
| **AML 缺失符号守卫/补定义** | B1（WAKG）、B2（CFSP）、C3（CHRG） | 多例（L2） | AML 方法/命名空间 | **仅在知道缺失符号时**；E4 没有已知消费者 | 补 CHRG **不能**阻止 A1 的提前唤醒（A1 明确对照） |
| **`_L6F` 按 pad 扫描 + `ISME`/`CAGS`** | 公开 Intel/EDK2 平台实践（`_L6F` 查 `GPI_GPE_STS/EN`；本地 audit 引用，本文未逐字复核）；A1 的 `_L6F` 漏 pad | 设计层（L3） | AML handler | **可能**：清 STS 但不解决持续高电平；无 G83 公开验证 | 若 E4 持续高，`CAGS` 后立刻重 latch；A1 选 GEN0 而非 handler |
| **GEN bit4 清零（B1/GEN0）** | **A1 实测** | **L2（Linux sibling）** | ACPI SSDT / MMIO | **未验证**：无 macOS 公开案例 | 只清 bit4；保留 bit16；需 guard/readback/restore；A1 是 awake-only |
| **`_L6F→XL6F` rename（C）** | TonyMac `_L6F`→`XL6F` 仅用于 TB hotplug；无风暴修复公开案例 | 技术先例（L2/L3） | ACPI 表 rename | **当前基线**；无公开风暴验证 | 比 A5 的 `_PRW` 更全局；可能屏蔽合法 6F wake |
| **OS kext / S0ixStandby** | A5 | 工程实践（L2） | macOS Deep Idle | **不是 GPE 修复**；可减少唤醒循环 | 不能替代 GEN0/`_PRW` 抑制 |
| **板级 rework / BIOS GPIO 表修正** | 无公开资料 | — | 硬件/固件 | **不适用（不可行）** | 需要 schematic/boardview；本地 audit 已判 NO-GO |

### 8.2 BIOS 更新：为什么不能把 8.90 当答案

- **正面**：ASRock H110M-DGS（L1.71）、Z170 Extreme6（2.60）、H110M-HDS（7.30）、
  Z170 Pro4（7.3/7.5）、B150M PRO4（flash）都出现了“更新 BIOS 后 `gpe6F=0`/日志停止”。[R15][R16][R32]
  这些是真实的“BIOS 修 0x6F”案例，但都是 **Skylake 代、ASRock 不同型号、不同源（相对 Dynabook）**。
- **反面（关键）**：A1 的目标就是 **G83/HS + BIOS 8.90**，仍然需要 GPP_E4 GEN0；
  说明 8.90 并没有修掉 G83/HS（A010D/0001）的 E4 配置/`_L6F` 漏 pad。[R1][R2]
- **本机**：G83/HR BIOS 8.60；没有公开 8.90 DSDT/SSDT/SPI；F2 已说明 8.90 updater 是加密/不透明 CAB。
  因此：
  - “8.90 可能修 G83/HR” = **L3，低期望**；
  - “8.90 一定不修” = **未证明**（没有 G83/HR 8.90 数据）；
  - 不建议为了这个假设去刷 BIOS/EC。

### 8.3 GEN0：A1 的做法与本机 B1 的差异

A1 的 AML 与本机 B1 设计在**寄存器层**几乎相同：

| 项 | A1（G83/HS 8.90） | 本机 B1（G83/HR 8.60，设计） |
|---|---|---|
| 目标 | `LPCB + 0x006A014C` 起 0x24 | `GADR(14,5)=0xFD6A014C`；`GENX=0xFD6A016C` |
| 清 | `E4EN` bit4（offset 0x20） | `And(GENX, Not(0x10), GENX)` |
| 读回 | `E4ER` before/after | 计划读回 `0x10010→0x10000` |
| Guard | `LPCB==0xFD000000`、`GGPE(0x090E0004)==0x6F`、`PADCFG0 & 0x06BE3F00 == 0x00080100` | 本机 audit 建议同样 guard；B1 设计已有 `GGPE`/`ISME` |
| 其它位 | 保留 bit16=1；只拥有 bit4 | 计划保留 bit16 |
| 生命周期 | awake 服务；sleep 前 restore，wake 后 reapply | 尚未定；B1 若永久清，需评估 wake/S3 |
| 失败处理 | AML 读回 + service restore | 尚未实现/测试 |

**结论**：A1 证明“这个 guard + 这个 bit + 这个读回”在 sibling Linux 上可工作；
它**不证明**本机 BIOS 8.60 的 GEN 写语义相同（虽然概率高），也不证明 macOS 的 AppleACPIPlatform
会执行同样的 AML/维护同样的 enable mask。

### 8.4 `_PRW` 抑制：macOS 公开路线，但不是 awake 修复

A5 的 config 明确：

- `SSDT-G83-RPWAKE.aml`：“G83 RP03/RP04/RP05/RP08 wake fix; retain original `_PRW` on non-Darwin”；
- ACPI Patch：RP03/04/05/08 `_PRW`→`XPRW`，注释“suppress GPIO wake on macOS”；
- `SSDT-G83-PWRWAKE.aml`：“power-button wake: arm EC GPE 0x6E on Darwin”；
- `SSDT-DEEPIDLE.aml` + S0ixStandby。

这条路线与 B11 的 P1 Gen 9 修复同层：**关闭/绕过 wake 源**，而不是清 GPE enable。
它可以让睡眠不被这些 root port 唤醒，但 A1 明确说“awake GPP_E4 仍持续产生 6F”，
所以它**不能**解决本机醒着时 352/s 的 CPU 负载。A5 也没有给出 `gpe6F` 计数或 GEN0 验证。

### 8.5 `_L6F→XL6F`（C）：为什么仍是基线，但证据等级不能升

- Hackintosh 社区用 `_L6F`→`XL6F` 主要是为了 **Thunderbolt hotplug**：
  “Thunderbolt hot plug event is handled by GPE method `_L6F`. So it is necessary to rename `_L6F` to `XL6F`.” [R31]
  这是“让 macOS 不执行 OEM 的 `_L6F`”，不是“修 GPE 风暴”。
- 本机 C 的机制（在 Linux ACPICA 语义下）是：把 `_L6F` 改名，ACPICA 在 init 时不再因该方法自动使能 0x6F；
  若 `_PRW` 也不引用 0x6F，则 0x6F 不再作为 runtime GPE 被使能。macOS 的 AppleACPIPlatform 是否同样处理
  仍未证明；这个推理成立，但**没有公开同型验证**。
- A5 的 macOS 方案没有用 C，而是 `_PRW` 抑制；这说明“macOS 上更精细的 wake 层修复”是可行的，
  但也说明 C 不是唯一/首选。C 的优点是全局、简单、可逆；缺点是可能屏蔽合法 6F wake（本机 audit 已列）。
- **结论**：C 仍是当前唯一可部署的 macOS 基线；G3 不改变其证据等级，也不建议在没有 macOS 对照的情况下换掉它。

---

## 9. 这对 E3b / B1 意味着什么

### 9.1 B1 阻断项逐条更新

| # | H2 阻断项 | G3 后的状态 | 依据 |
|---:|---|---|---|
| 1 | **E16**：`GEN bit16=1/STS=0`，B1 只清 E4，E16 以后可能风暴 | **未关闭** | A1 的 `GEN=0x10010` 同样 bit16=1；A1 只清 bit4，没有 E16 测试；本机 E16 仍未表征 |
| 2 | **Wake loss**：E4 可能是 live wake，GEN0 会移除 | **未关闭** | A1 在 sleep 前 restore bit4、wake 后 reapply；没有测试“永久 GEN0 跨 sleep”；A5 用 `_PRW` 而非 GEN0 |
| 3 | **GEN 写语义/锁**：GEN 是否可写、是否被锁 | **部分关闭（仅 G83/HS 8.90 Linux）** | A1 实测 bit4 可写、读回正确、只影响 bit4、可恢复；本机 8.60/macOS 未测 |
| 4 | **S3/reboot**：固件可能重写 GEN | **未关闭** | A1 是 s2idle；没有 S3；A1 的 service 在 sleep 前 restore，不能证明永久 GEN0 的 S3 行为 |
| 5 | **#20 混淆**：`GGPE 0x6F→0x69` patch | **未关闭** | 本地配置问题；G3 无新证据 |
| 6 | **T2b 对照**：没有“wrapper 不带 GEN0”的 macOS 复现 | **未关闭** | A1 是 Linux；A5 没有 `gpe6F` 计数/对照 |
| 7 | **macOS 解释器**：AppleACPIPlatform 是否执行/维护 enable mask | **未关闭** | 无公开 macOS GEN0 案例；A5 走 `_PRW`/S0ixStandby |
| 8 | **失败回滚**：GEN 锁/无操作/部分写 | **未关闭（但有可借鉴模式）** | A1 有 AML 读回 + service restore + 安装记录；不是失败模式证明 |

### 9.2 对“BIOS 8.90”假设

- **G83/HS 8.90 仍受影响**（A1），所以“8.90 修 GPP_E4”在 sibling 上被否定；
- G83/HR 8.90 没有公开数据；不能断言“8.90 一定不修 G83/HR”，但**不应把它作为计划中的修复**；
- 不建议刷 BIOS/EC；F2 的“8.90 updater 不透明”结论不变。

### 9.3 对物理板级网络

- A1 明确 `board_signal_identified: false`；即使有 GEN0 修复，也没有识别 E4 连到哪个网络；
- 因此 G3 **不帮助** B2/A3 命名网络；本机“fingerprint aux / SATA residual / touchscreen / strap”仍是 L3；
- A1 的描述“`_L6F` dispatches to PCIe/PEG GPIO wake paths”只说明 handler 的用途，**不证明** E4 是 PCIe/PEG；
  不能据此排除 SATA/指纹等候选。

### 9.4 建议的下一步（研究层，不是授权）

1. **先做本机只读 T1/T2**：全 GPP_E 扫描、E16、PCH GPE0 0x6F STS/EN、1 kHz 采样 level/latch。
   G3 的 129/s vs 352/s 再次说明“速率是 OS 环”，T2 仍必要。
2. **若要验证 GEN0**：优先在 **Linux** 上复刻 A1 的受控实验（guard `GGPE==0x6F` + `PADCFG0` 掩码 +
   before/after 读回 + 恢复），并先做 **no-op RMW** 和 **E16 读回**；仍需单独授权、ESP/配置备份。
3. **macOS**：在 A5 的 `_PRW` 路线与 C 之间做对照（不改内部 ESP；用 USB test ESP），
   先证明“醒着时 6F 是否仍高”“`_L6F` rename 是否真的阻止 6F enable”“睡眠是否丢 wake”；
   不要把 A1 的 Linux 结果直接外推。
4. **BIOS**：不把 8.90 当修复；若未来拿到 8.90 的公开 ACPI dump，再做 DSDT/SSDT 对比。

---

## 10. 负结果与“没找到”的边界

| 问题 | 结果 | 说明 |
|---|---|---|
| 公开的 **G83/HR** GPE 0x6F / GPP_E4 案例 | **未发现** | 只有 G83/HS、G83/HU、G82/HU（型号冲突）；G83/HR 只出现在 Geekbench、销售页、官方 BIOS 下载页，没有 GPE 案例 |
| 公开点名 **GPP_E4 / GPIO 324** 的案例 | **仅 A1、A2**（A2 派生） | DuckDuckGo 与 websearch 索引、GitHub 搜索均只命中这两份；没有第三份独立资料 |
| 公开的 **macOS GEN0** 案例 | **未发现** | A5 用 `_PRW`/S0ixStandby；A1 README 说 macOS 需 OpenCore SSDT，但未公开 |
| 公开的 **G83/HR 8.90** DSDT/SSDT/SPI | **未发现** | F2 已说明 8.90 updater 不透明；G3 未找到新 dump |
| 日文修理论坛的 **G83/HR GPE** 案例 | **未发现** | 日文资料集中在 GPE 0x6E/CHRG（C2/C3）、风扇/黑屏硬件故障；没有 0x6F/GPP_E4 |
| 厂商 erratum（Intel/Toshiba）明确写 GPP_E4/0x6F | **未发现** | 不能证明不存在；只说明公开索引中没有 |
| 公开的 G83/HR 板级网络（E4 连到哪） | **未发现** | A1 也没有识别；仍是 L3 |
| 公开的“`_L6F` rename 修 0x6F 风暴”案例 | **未发现** | Hackintosh 的 rename 主要用于 TB hotplug；C 仍缺公开验证 |

> 这些是“公开索引未发现”，不是“证明不存在”。特别是厂商内部 errata、日文修理店内部记录、
> 未公开的 Windows 驱动 trace，都不在可检索范围内。

---

## 11. 引用（访问日期 2026-11-28）

### 11.1 直接相关（GPP_E4 / Dynabook G83 系列）

- **[R1]** `soimy/dynabook-g83hs-acpi-fix` — README（G83/HS A010D BIOS 8.90，GPP_E4，GEN0，sleep mask）：
  <https://github.com/soimy/dynabook-g83hs-acpi-fix>
- **[R2]** 同上，`validation/awake-gpp-e4.json`（129.29→0→130.55/s，C3 0.23→50.47→0.35%，STS/GEN 原始值）：
  <https://github.com/soimy/dynabook-g83hs-acpi-fix/blob/main/validation/awake-gpp-e4.json>
- **[R3]** 同上，`acpi/SSDT-GPPE4.dsl`（`E4EN` bit4、`GGPE`/`PADCFG0` guard、before/after 读回）：
  <https://github.com/soimy/dynabook-g83hs-acpi-fix/blob/main/acpi/SSDT-GPPE4.dsl>
- **[R4]** 同上，`fix/gpp_e4_fix.py`（运行时 model/BIOS/DSDT guard、owner、pause/resume/restore）：
  <https://github.com/soimy/dynabook-g83hs-acpi-fix/blob/main/fix/gpp_e4_fix.py>
- **[R5]** `kdjsf049/dynabook-gpe6f-fix` — README（G83/HU BIOS 8.60 实测，G83/HS 8.90 参考，sleep-only mask；派生自 R1）：
  <https://github.com/kdjsf049/dynabook-gpe6f-fix>
- **[R6]** Volumio 论坛 “X86 Hardware issues…” page 53，posts 1089–1091，2024-12-14/15（G82/HU vs G83/HU，gpe6F，disable）：
  <https://community.volumio.com/t/x86-hardware-issues-graphics-wifi-onboard-sound-external-dacs-disks-bios-uefi-boot-problems-etc/50280?page=53>
- **[R7]** `xiananliu/g83-11gen-hackintosh-tahoe-efi` — G83/HS OpenCore EFI（macOS Sequoia/Tahoe）：
  <https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi>
- **[R8]** 同上，`EFI/OC/config.plist`（RP03/04/05/08 `_PRW`→`XPRW`；无 GEN0/`_L6F` rename）：
  <https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi/blob/main/EFI/OC/config.plist>
- **[R9]** 同上，issue #7（2026-11-21，G83/HS 睡眠/黑屏日志；无 gpe6F 计数）：
  <https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi/issues/7>

### 11.2 同 GPE 0x6F（不同机型/源）

- **[R10]** `fwupd/firmware-lenovo#634`（2026-10-05，T14p Gen4，`_L6F`→`AL6F` 缺 `WAKG`，mask）：
  <https://github.com/fwupd/firmware-lenovo/issues/634>
- **[R11]** Launchpad #2126636（2025-10-02 / 2026-02-22，ASUS P3605CVA，`_FST` 缺 `CFSP`，disable）：
  <https://bugs.launchpad.net/bugs/2126636>
- **[R12]** kernel bug 188331（2016-11-21–2018-12-27，`_L6F` 缺 `PGRT`，eSATA，1000–2000/s；Wayback 2020-11-11）：
  <https://web.archive.org/web/20201111233325/https://bugzilla.kernel.org/show_bug.cgi?id=188331>
- **[R15]** Linux Mint 论坛 “ASRock skylake flooding syslog with gpe6F”（2016-06-08，H110M-DGS，BIOS L1.71；Z170 Extreme6 2.60）：
  <https://forums.linuxmint.com/viewtopic.php?t=223180>
- **[R16]** Hawramani，“Fixing the kworker CPU usage / ACPI errors … ASRock Z170 Pro4”（2017-01-02，BIOS 7.3/7.5）：
  <https://hawramani.com/fixing-the-kworker-cpu-usage-acpi-errors-issue-on-a-skylake-motherboard-asrock-z170-pro4/>
- **[R17]** Fedora Discussion（2026-04-04，ASRock H170 Pro4S，kernel 6.19.10，gpe6F 49,954，disable）：
  <https://discussion.fedoraproject.org/t/the-kworker-0-x-thingies-are-overwhelming-my-cpus-first-core/185453>
- **[R18]** ASUS ROG 论坛（2020-08-05，ProArt Z490-CREATOR 10G，BIOS 607/0707，冷启动 gpe6F）：
  <https://rog-forum.asus.com/t5/other-motherboards/proart-z490-creator-10g-high-cpu-due-to-acpi-sys-interrupt-gpe6f/td-p/831911>
- **[R19]** HP 社区（2019-07，OMEN 15/17，GPE.L6F，Linux disable）：
  <https://h30434.www3.hp.com/t5/Gaming-Archive-Read-Only/High-CPU-Usage-System-ACPI-sys-GPE-L6F-Storm-Omen-15-17/td-p/7169255/page/3>
- **[R37]** HP 社区 “One CPU thread constantly at 90% in Linux (acpi gpe6F interrupt storm)”（2018-05-14，
  Omen 17-an051nd，i7-7700HQ，Kubuntu，BIOS F.15.rev.A；`echo disable` 有效；作者确认 Windows 也有）：
  <https://h30434.www3.hp.com/t5/Gaming-Notebooks/One-CPU-thread-constantly-at-90-in-Linux-acpi-gpe6F/td-p/6691253>
- **[R20]** Lenovo 论坛（IdeaCentre 510A-15ICB，GPE 0x6F ~5,600/s，mask；仅搜索摘要可读）：
  <https://forums.lenovo.com/t5/Lenovo-Desktop-Towers/Persistent-ACPI-Interrupt-Storm-and-BIOS-Compatibility-with-Windows-11-%E2%80%93-IdeaCentre-510A-15ICB/m-p/10055421>
- **[R21]** Intel Community（2022-11-01，NUC11TNHi70L，OpenBSD，GPE 0x6F；Wayback 2022-11-13）：
  <https://web.archive.org/web/20221113123041/https://community.intel.com/t5/Intel-NUCs/APCI-GPE-0x6F-Interrupt-Storm-under-OpenBSD/m-p/1426755>
- **[R22]** OpenBSD tech@ “Detect and mitigate uncontrolled ACPI GPE storms”（2023-02-23）：
  <http://www.mail-archive.com/tech@openbsd.org/msg73950.html>
- **[R23]** LKML “Re: [PATCH v3] PCI: Disable spurious s2idle wake from the NVMe root port on ThinkPad P1 Gen 9”（2026-11-17）：
  <https://lkml.iu.edu/2611.2/04135.html>
- **[R24]** 同 patch 的 openwall 镜像（2026-11-16，BIOS 1.10/1.11，RP05 `_PRW`→GPE 0x6F）：
  <https://lists.openwall.net/linux-kernel/2026/11/16/3525>

### 11.3 同机制类别（不同 GPE）

- **[R13]** kernel bug 117481（2016 MacBook Pro，gpe06 222,309,848，`_L06`；Wayback 2019-08-19）：
  <https://web.archive.org/web/20190819035917/https://bugzilla.kernel.org/show_bug.cgi?id=117481>
- **[R14]** kernel bug 105491（2016-05-20，`_L6F`/Skylake，dup of 117481；Anubis 阻断，仅索引）：
  <https://bugzilla.kernel.org/show_bug.cgi?id=105491>
- **[R25]** Zenn “怪しいACPI絡みの割り込みを握り潰して誤魔化す方法 on Linux”（2025-10-14，Dynabook RZ/EX，GPE 0x6E，CHRG）：
  <https://zenn.dev/kaz399/articles/8c049c3ab456d7>
- **[R26]** gist “ACPI の DSDT にパッチを当てて ACPI BIOS Error を解消する話”（2026-08-24，DYNABO OK0119，GPE 0x6E，CondRefOf）：
  <https://gist.github.com/buzztaiki/a64bf98f3fe6789015fe200847e01f36>

### 11.4 机制/内核/固件源

- **[R27]** Linux commit `9c4aa1eecb48cfac18ed5e3aca9d9ae58fbafc11`，“ACPI / sysfs: Provide quirk mechanism to prevent GPE flooding”：
  <https://github.com/torvalds/linux/commit/9c4aa1eecb48cfac18ed5e3aca9d9ae58fbafc11>
- **[R28]** ACPICA `source/components/events/evgpe.c`（`AcpiEvGpeDispatch` default “No handler or method … disabling event”；`AcpiEvFinishGpe` level clear + conditional enable）：
  <https://raw.githubusercontent.com/acpica/acpica/master/source/components/events/evgpe.c>
- **[R29]** Linux `drivers/pinctrl/intel/pinctrl-tigerlake.c`（GPP_E pin 226–250，pin 230 `SATA_DEVSLP_0`，GPIO base 320）：
  <https://raw.githubusercontent.com/torvalds/linux/master/drivers/pinctrl/intel/pinctrl-tigerlake.c>
- **[R30]** EDK2 Tiger Lake `GpioRegs.h`（2021-02-04，`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`；GPP_E 偏移）：
  <https://www.mail-archive.com/devel@edk2.groups.io/msg27348.html>
- **[R31]** TonyMacx86 `_L6F`→`XL6F` 用于 Thunderbolt hotplug（技术先例，非风暴修复）：
  <https://tonymacx86.com/threads/success-gigabyte-designare-z390-thunderbolt-3-i7-9700k-amd-rx-580.316533/post-2121491>
- **[R32]** gist “Temporary fix for ACPI (GPE interrupts) failure, disable GPE6f …”（2016-12-16，ASRock B150M PRO4，BIOS flash 解决）：
  <https://gist.github.com/StefanoBelli/0aab46b858a797c4eedb90e8799dffa2>
- **[R33]** Scribd “Kabylake BIOS Release Notes V144.1”（仅搜索摘要提到 GPE 0x6F 2 ms/24% CPU；全文未独立复核，
  **不作为结论证据**，仅记录线索）：
  <https://www.scribd.com/document/527481654/Kabylake-BIOS-Release-Notes-V144-1>

### 11.5 本机对照（非公开）

- **[R34]** `13-E3B-COMPREHENSIVE-AUDIT.md`（本机 E3b 寄存器、GNVS、DSDT、B1 设计）。
- **[R35]** `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` 行 77–84（`PADCFG0=0x00080102`、`STS=0x14`、`GEN=0x10010`、`HOSTSW=0x2080`、`PAD_OWN=0`）。
- **[R36]** `phase3/PHASE3-BRIEF.md`（本机 G83/HR、BIOS 8.60、GPP_E4/GPIO 324、352/s、C 基线）。
- **[R38]** `phase3/A3-board-identity.md`（`PCR10N` 是 SMBIOS SKU/VCCI 平台号，不是 PCB 板号；
  `A010D/0001` 是共享基板字符串，不等于唯一 PCB）。
- **[R39]** `phase3/C3-sibling-configs.md`（G83/HR、HS、HU 都报 `A010D/0001`；该字符串是板族标识，
  不是 PCB revision；不要假设兄弟板 identical）。

---

## 12. 一句话回答

**公开世界确实有“同一个 GPP_E4、同一个 GEN bit4、同一个 129/s→0”的实机修复，但它来自 G83/HS（A010D/0001）+ BIOS 8.90 的 Linux 自报仓库，不是 G83/HR；它把 B1 的“机制/可写性”风险大幅降低，却没有证明 macOS 解释器、E16、wake、S3 和失败回滚。BIOS 8.90 在 sibling 上仍受影响，不能当修复；当前 macOS 可部署基线仍是 C。**

---

*End of G3. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no third-party code executed.*
