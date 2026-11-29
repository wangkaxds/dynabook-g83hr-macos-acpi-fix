# B — 上游移植分析：G83/HS → G83/HR，Linux → macOS/OpenCore

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> **结论**：上游的 **E4 寄存器布局、bit4 掩码、PADCFG0 身份掩码、读回语义**可直接复用；
> Python 加载器、configfs、systemd、`/dev/kmsg`、`aml_debug_output`、DMI 守卫全部拒绝。
> 上游的 `GGPE(0x090E0004)==0x6F` 守卫在本机 C 基线**必为假**（patch #20 把 fallback 改成 `0x69`），
> 而且即使为真也不标识 E4——`GGPE` 对任何非 direct 组都返回同一 fallback。
> 移植只做 **Layer 1**：`_INI` 中 32-bit RMW 清 `GPI_GPE_EN.bit4`，保留 bit16；
> 用 `LPCB`/`PADBAR`/`PADCFG0`/`PADCFGLOCK`/GEN 读回做硬件身份守卫；不加 `_L6F`，不写 PCH EN。

证据级别：**L1** 直接观察到（文件/寄存器/行号）；**L2** 源码/规范 + 多源；
**L3** 本地推断；**L4** 已排除/不适用。未执行项标 `NOT EXECUTED` / `NOT VERIFIED`。

边界：本次仅只读分析；未写任何寄存器/MMIO/PCI/EC，未加载或执行 AML，未修改上游 clone，
未安装 SSDT/kext，未做睡眠测试。`iasl`/`acpiexec` 在本机不可用，因此所有 AML 结论来自
源码与 DSDT 反汇编，**未编译、未解释执行**。

---

## 1. 上游实际做了什么

### 1.1 两个独立修复，只有一个是本任务对象

- 上游 HEAD `60c2af9` 新增 **awake GPP_E4 repair**；更早提交是 **s2idle/CHRG sleep fix**。
  两者可独立安装（`README.md:93`）。本报告只分析 GPP_E4 repair。
- `acpi/manifest.json` 只登记 CHRG SSDT 的哈希（`acpi/manifest.json:12-18`）；
  GPP_E4 三个 AML 的哈希硬编码在 `fix/gpp_e4_fix.py:25-29`，由
  `scripts/install_gpp_e4_fix.py:25-31` 编译并校验。**不要误以为 manifest 覆盖 GPP_E4。**

### 1.2 控制流（Python 侧）

- root-only，动作 `apply|pause|resume|restore|status`（`fix/gpp_e4_fix.py:157-160`）。
- `verify_machine()`（`:33-47`）检查 DMI（`:35-38`）、DSDT 头（`TOSHIB`/`A010D`/
  OEM rev `0x20240103`/compiler `0x20191018`，`:39-43`）、`/proc/iomem` 的 GPIO
  community（`:44-45`）、`gpe6F`/`gpe6E` 的 sysfs 状态（`:46-47`）。
- `read_payloads()`（`:50-55`）读 `read`/`disable`/`restore` 三个 AML 并比对 SHA-256。
- `main()`（`:157-180`）：`/run` 排他锁 → `restore_debug()` → 无主且无 group 的
  pause/resume/restore 直接返回 → `verify_machine()` → 必要时 `modprobe acpi_configfs`
  （`:173-175`）→ 清理旧 group → `change()`。
- `access()`（`:109-132`）一次完成 **加载-执行-卸载**：打开 `/dev/kmsg` 并 seek 末尾
  （`:110-112`）、建 configfs group（`:113`）、按需把 `aml_debug_output` 置 1
  （`:115-118`）、写 AML（`:119`）、解析收据（`:120`）、恢复 debug 并删 group（`:121-125`）。
- `change()`（`:135-150`）：`status` 只读；`apply` 先读 EN，bit4=0 则无主返回，
  否则**先写 owner（boot_id）再 disable**（`:139-144`）；`pause`→`restore`（bit4=1）；
  `resume`→`disable`；`restore`→`restore` 并删 owner（`:145-150`）。
- 实际写入只在 AML 内；Python 只负责加载、收据、读回比对和所有权。

### 1.3 AML 侧（`acpi/SSDT-GPPE4.dsl`）

- `DefinitionBlock("", "SSDT", 2, "SYMFIX", "GPPE4FIX", 1)`（`:2`）。
- `E4GR`：`OperationRegion(SystemMemory, \LPCB + 0x006A014C, 0x24)`（`:9`）；
  `E4ST` dword offset 0（`:12`）；`E4ER` dword offset `0x20`（`:13-14`）；
  同一 region 再声明 `E4EN` 为 offset `0x20` 的 **bit4**（`:16-21`）。
- `E4PR`：`OperationRegion(SystemMemory, \LPCB + 0x006A0AB0, 4)`（`:23`），`E4CF` 为 dword（`:24-27`）。
- `E4LG()`（`:29-33`）把 `"GPPE4FIX " + 标签 + " " + ToHexString(value)` 写入 AML `Debug` 对象；
  Python 端用 `aml_debug_output=1` 把这些行送到 `/dev/kmsg`，再用正则
  `GPPE4FIX (before|status|after) (0x...)` 解析（`fix/gpp_e4_fix.py:30`、`:94-106`）。
- 守卫：
  1. `If (\LPCB == 0xFD000000)`（`:36`）；
  2. `If ((\_SB.GGPE(0x090E0004) == 0x6F) && ((E4CF & 0x06BE3F00) == 0x00080100))`（`:39`）。
- 写入：`E4_DISABLE` → `Store(Zero, E4EN)`（`:43-45`）；`E4_RESTORE` → `Store(One, E4EN)`（`:46-48`）。
  写前/写后各读一次 `E4ER`，并读一次 `E4ST` 仅作日志（`:41-42`、`:49`）。
- **不**清 `E4ST`；**不**写 PCH `GPE0_EN`/`GPE0_STS`；**不**定义 `_L6F`/`_PRW`/`_PTS`/`_WAK`
  （全仓 grep 仅在 README 叙述中出现 `_L6F`）。`E4ST` 只读，不参与判定。
- 读回验证在 Python：`read` 期望 `after==before`；`disable` 期望 `before & ~0x10`；
  `restore` 期望 `before | 0x10`（`:128-131`）。不一致即 `RuntimeError`。
- 三个 AML 由同一 DSL 加 `-D E4_DISABLE` / `-D E4_RESTORE` 编译；`read` 不带定义。

### 1.4 睡眠暂停/恢复、systemd、清理

- `fix/dynabook-gpp-e4.service:1-13`：oneshot，`Requires=sys-kernel-config.mount`，
  `ExecStart=... apply`，`ExecStopPost=... restore`。
- `fix/dynabook-gpp-e4-sleep.service:1-15`：`Before=sleep.target`、`PartOf=sleep.target`，
  `ExecStart=... pause`，`ExecStopPost=... resume`。
- 语义：清醒 E4EN=0；睡前 `pause` 恢复 E4EN=1（把固件策略还给固件）；唤醒后 `resume`
  再清 0；停止时 `restore` 清 0 并释放所有权。另有独立的 6F sleep mask
  （`fix/sleep_fix.py`），与本修复解耦。
- `cleanup_group()`（`:74-85`）只删除内容等于自己 payload 的 group；`restore_debug()`
  （`:88-91`）只在原先为 `0` 时恢复 `aml_debug_output`；`owned()`（`:67-71`）用 boot_id
  做 boot 作用域。

### 1.5 失败路径

- 守卫失败 → AML 不写/不打印 → 收不到三行收据 → `RuntimeError`，不会误报成功。
- 写入成功但 kmsg 收据丢失 → 抛错；`apply` **先存 owner 再写**（`:139-144`），
  之后 `restore` 仍能恢复 bit4（`tests/test_gpp_e4_fix.py:51-65`）。
- 读回不符 → 抛错，owner 保留。`disable` 期望整个 dword 的 `before & ~0x10`，
  bit4 之外的意外变化也会被发现（`:128-131`）。
- configfs group 被无关表占用 → 拒绝（`:83-84`）；`SIGTERM`/`SIGHUP` →
  `InterruptedError`（`:153-154`），`finally` 仍恢复 debug/清理 group。
- 跨 boot owner → `owned()` 删除并返回 false（`:67-71`）。

### 1.6 上游刻意不做的事

- 不识别 E4 的板级网络/信号用途；`board_signal_identified:false`
  （`validation/awake-gpp-e4.json:17`；`README.md:15`、`:93`）。
- 不写 PCH GPE0 的 EN/STS；不永久屏蔽 6F；不加 `_L6F`；不做 S3 对照
  （`validation/verified.json:110`）；未测 fresh boot（`awake-gpp-e4.json:44`）及其他唤醒方式（`verified.json:54-57`）。

---

## 2. 版本与许可

- 仓库 `https://github.com/soimy/dynabook-g83hs-acpi-fix`；HEAD
  `60c2af9909e46d0d44caf79f14fbec770bb59c2f`，`2026-11-18 23:10:59 +0800`，
  作者 **Shen Yiming**（邮箱按要求脱敏），message “Fix awake GPP_E4 ACPI interrupt storm”。**[L1]**
- 21 个提交，仅 `main` 分支，**无 tag**；`git ls-remote origin` 的 `refs/heads/main`
  与本地 HEAD 相同，**HEAD 未移动**。**[L1]**
- **MIT**（`LICENSE:1-21`），`Copyright (c) 2026 Shen Yiming`：允许使用/复制/修改/分发/
  再许可/销售，但所有副本或 substantial portions 须保留版权与许可声明；无担保。**[L1/L2]**
- 上游不分发 vendor ACPI 固件（`README.md:164`）；MIT 只覆盖其代码/文档。建议 clean-room
  重实现，只复用寄存器事实、掩码和设计思路；逐字复制任何 AML/Python 片段则须附完整 MIT
  文本。不得复制 `validation/*.json` 的机器数据、DSDT dump 或 README 大段文字。**[L3]**

---

## 3. Reuse / Adapt / Reject 矩阵

### 3.1 直接可复用（事实/逻辑，不照抄代码）

| 项目 | 上游位置 | 级别 | 用法 |
|---|---|---|---|
| E4 GPE region 基址/长度 | `acpi/SSDT-GPPE4.dsl:9` | L1/L2 | `\LPCB + 0x006A014C`，len `0x24`；与本机 `0xFD6A014C` 一致。 |
| `E4ST` / `E4ER` 偏移 | `acpi/SSDT-GPPE4.dsl:12-14` | L1 | STS=dword 0；EN=dword `0x20`；只读 STS，不清。 |
| `E4EN` bit4 | `acpi/SSDT-GPPE4.dsl:16-21` | L1 | `1<<4`；与本机 `GPI_GPE_EN=0x10010` 一致。 |
| E4 PADCFG0 地址 | `acpi/SSDT-GPPE4.dsl:23-27` | L1 | `\LPCB + 0x6A0AB0`；与本机 `0xFD6A0AB0` 一致。 |
| PADCFG0 身份掩码 | `acpi/SSDT-GPPE4.dsl:39` | L2 | `(CFG0 & 0x06BE3F00)==0x00080100`；本机 `0x00080102` 通过；E16 `0x02080100` 不通过。 |
| `LPCB==0xFD000000` | `acpi/SSDT-GPPE4.dsl:36` | L1 | 本机 `\LPCB` 是 root field unit（DSDT `:9520`），值一致。 |
| bit4 掩码/读回期望 | `fix/gpp_e4_fix.py:24`、`:128-131` | L2 | `before & ~0x10` / `before | 0x10`；写后重读，bit4 或其他位不符即失败。 |
| bit16 保留证据 | `validation/awake-gpp-e4.json:15-16`；`tests/test_gpp_e4_fix.py:31` | L1（仅 HS） | HS 原生 EN `0x10010` → 修复后 `0x10000`，bit16 保留；HR 必须自己读回验证。 |
| 只动 bit4、不碰 PCH/6F | `acpi/SSDT-GPPE4.dsl` 全文；`README.md:93` | L1/L2 | 保持最小作用域；不写 `GPE0_EN/STS`，不加 `_L6F`。 |

### 3.2 必须为 macOS/OpenCore 适配

| 项目 | 上游位置 | 问题 | 移植动作 |
|---|---|---|---|
| 运行时 configfs 加载 | `fix/gpp_e4_fix.py:109-132`、`:173-175` | macOS 无 `/sys/kernel/config/acpi/table`，无 `modprobe`。 | 改为 OpenCore 静态 SSDT；每次 boot 由 `_INI` 重放；不做运行时加载/卸载。 |
| 模块级 `If` 执行 | `acpi/SSDT-GPPE4.dsl:36-51` | OpenCore 在 OS 启动前加载；`\LPCB`（`PNVA` field）可能尚未被固件填充，模块级读地址不可靠。 | 把守卫/写入放进 device `_INI` 内，使用 method-local `OperationRegion`；`_INI` 调用时机标 L3，需实测。 |
| `Debug` + kmsg 收据 | `acpi/SSDT-GPPE4.dsl:29-33`；`fix/gpp_e4_fix.py:94-106`、`:110` | macOS 无 `aml_debug_output`、无 `/dev/kmsg`；`Debug`/字符串拼接在 Apple 解释器上未验证。 | 删除 `E4LG`、`Debug`、`Concatenate`/`ToHexString`；需要诊断时用 `Name (E4RS, ...)` 存返回码，不能依赖它做安全判定。 |
| `#ifdef` 三 payload | `acpi/SSDT-GPPE4.dsl:43-48`；`scripts/install_gpp_e4_fix.py:25-31` | OpenCore 加载的是已编译 AML，没有 iASL 预处理器。 | Layer 1 只编译 **disable-only** 一张 SSDT；restore/pause 不作为 Layer 1 的一部分。 |
| 1-bit field 写入 | `acpi/SSDT-GPPE4.dsl:16-21`、`:44`、`:47` | 位域写在不同解释器上可能按 byte/dword 实现；语义不够显式。 | 用整个 dword 的 `OperationRegion`/Field，显式 `old & 0xFFFFFFEF`，32-bit store，再读回；只清 bit4。 |
| 机器守卫 | `fix/gpp_e4_fix.py:33-47` | DMI、`/proc/iomem`、`/sys/firmware/acpi/interrupts` 在 macOS/AML 内不可用；HR 的 DSDT rev/BIOS 也不同。 | AML 内用寄存器身份守卫（见 §4）；用户态预检可用 `ioreg`/`system_profiler`，但不能替代 AML 守卫。 |
| boot_id 所有权 | `fix/gpp_e4_fix.py:67-71`、`:139-144` | macOS 无 `/run`、无同等 boot_id 文件语义。 | AML 无状态；每次 boot 由 `_INI` 重新执行；失败即 no-op，不持久化“已修复”状态。 |
| 睡前 pause / 醒后 resume | `fix/gpp_e4_fix.py:145-150`；`fix/dynabook-gpp-e4-sleep.service:1-15` | systemd 专属；macOS 睡眠路径未证明。 | Layer 1 **不做**睡眠恢复；若未来要做，只能在证明 Apple 调用 `_PTS`/`_WAK` 且 E4 wake 行为后单独设计，不能照搬 systemd。 |
| 安装/回滚 | `scripts/install_gpp_e4_fix.py:62-106` | systemd、`/usr/local/libexec`、`/etc/systemd/system`、`/var/lib`。 | OpenCore `config.plist` + ACPI 目录 + 可启动恢复介质；先备份 config/EFI。 |

### 3.3 拒绝（Linux-only / 不可用）

| 项目 | 上游位置 | 拒绝理由 |
|---|---|---|
| 整个 Python 加载器 | `fix/gpp_e4_fix.py:1-184` | DMI（`:34-38`）、`/proc/iomem`（`:44`）、sysfs GPE（`:46`）、configfs（`:21-22`、`:113`）、`/dev/kmsg`（`:110`）、`aml_debug_output`（`:20`）、`flock`/`/run`/`boot_id`/`modprobe`（`:17-19`、`:166-175`）。macOS 无对应接口。 |
| 整个 sleep fix | `fix/sleep_fix.py:1-180` | sysfs `gpe6F` mask（`:15`、`:117`、`:138`）、configfs CHRG（`:21`、`:78-98`）、s2idle（`:104`）、PMC debugfs（`:23`）、systemd。与本任务无关。 |
| systemd units | `fix/dynabook-gpp-e4.service:1-13`；`fix/dynabook-gpp-e4-sleep.service:1-15` | systemd 专属；macOS 无 systemd。 |
| 安装器 | `scripts/install_gpp_e4_fix.py:1-130`；`scripts/install_sleep_fix.py:1-189` | systemd/root 路径/configfs/`systemctl`；不能作为 macOS 安装路径。 |
| `build_ssdt.py` 运行时部分 | `scripts/build_ssdt.py:31-40` | `iasl`/`acpiexec` 是离线开发工具；脚本只构建 CHRG，不构建 GPPE4。可在开发机复用 iasl，不能部署。 |
| CHRG SSDT | `acpi/SSDT-CHRG.dsl:1-19` | 解决 Linux 命名空间缺失 CHRG；HR DSDT 已有 `CHRG`（DSDT `:73`），macOS 命名空间不同。 |
| `manifest.json` | `acpi/manifest.json:1-19` | 目标是 HS/BIOS 8.90；只登记 CHRG；不能当 HR 身份或许可依据。 |
| validation JSON | `validation/awake-gpp-e4.json`；`validation/verified.json` | HS 特定测量；不能证明 HR/macOS；不得复制其机器数据。仅作 prior art 引用。 |
| tests / Omarchy / README / prompt | `tests/*.py`；`omarchy/sym.auto-suspend/*`；`README.md:62-101`；`prompts/repair.md:1-73` | Linux mock、桌面 idle 策略、Linux 安装流程/agent 指令；代码/命令不可移植。`prompts/repair.md:64` 的 “Do not add `_OSI`” 是 Linux s2idle 上下文，不是 macOS SSDT 禁令。 |

---

## 4. 关键不兼容：`GGPE` 守卫在本机必为假

### 4.1 本机 DSDT 的 `GGPE` 语义

本机 HR DSDT（`<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`）
中，`\_SB.GGPE` 定义在 `Scope (_SB)`（DSDT `:10375`、`:10431-10464`）：

- `GGRP(Arg0)` = `(Arg0 & 0x00FF0000) >> 16`（DSDT `:10420-10424`）；
- `GNMB(Arg0)` = `Arg0 & 0xFFFF`（DSDT `:10426-10429`）；
- 若 `(group, pin>>5)` 不匹配 `GEI0..2/GED0..2`，`GGPE` **返回 `0x6F`**
  （DSDT `:10436-10441`）；否则按 direct 组计算返回 `(block - gpe_index)*0x20 + pin`
  （DSDT `:10444-10462`）。

因此：

- `0x090E0004` 与 `0x000E0004` 在 `GGPE` 里**等价**：`GGRP` 只看 bits 16–23，`0x09` 被忽略；
  两者都是 group `0x0E`、pin `0x0004`。**[L2]**
- 未打补丁时，两者都会走“非 direct → `0x6F`”分支；`0x6F` 只证明“不是 direct 组”，
  **不证明是 E4**。任何非 direct pad（例如 PSW2/WLWK/WWKP）也会得到 `0x6F`。**[L2]**
- 本机 C 基线 patch #20 把该 fallback 从 `0x6F` 改为 `0x69`，且是**全局**的
  （`FIX-DESIGN-GPE-0X6F.md:35`、`:40`、`:171-172`）。所以 `GGPE(0x000E0004)` 返回 `0x69`，
  上游 `==0x6F` 守卫为假，SSDT **整段不执行**；这是 fail-closed，但不是修复。**[L1/L2]**

### 4.2 为什么不能“把守卫改成 0x69”

- `0x69` 同样是非 direct 组的统一 fallback，仍然不标识 E4；改了只是让守卫重新“通过”，
  并没有增加身份保证。**[L2]**
- 若未来 #20 被回退或改成别的值，守卫再次失效；把补丁常量写进 SSDT 会把两个独立变量耦合。**[L3]**
- 上游 `prompts/repair.md:26` 的原则“不要为了跑通而放宽守卫”在这里应反过来用：
  **不是放宽，而是换成真正能标识 E4 的硬件守卫**。**[L2]**

### 4.3 建议的硬件身份守卫（按顺序，全部 fail-closed）

1. **`\LPCB == 0xFD000000`**：确认 ACPI PM base；本机 `\LPCB` 是 root field unit
   （DSDT `:9520`），与上游路径一致。**[L1]**
2. **`PADBAR & 0xFFFF == 0x700`**：确认 GPIO community 寄存器窗口；本机 `PADBAR=0x700`
   （brief  frozen facts；候选实现用 `\LPCB+0x6A000C`）。**[L2]**
3. **`(PADCFG0 & 0x06BE3F00) == 0x00080100`**：E4 的 PMODE=GPIO、level、SCI、RXINV=0；
   本机 `PADCFG0=0x00080102` 通过；E16 `0x02080100` 不通过。这是**最强的 pad 身份守卫**。**[L2]**
4. **`PADCFGLOCK & 0x10 == 0`**：确认 GEN bit4 未被锁；本机为 0。**[L2]**
5. **`GPI_GPE_EN` 读值有效**：不是 `0`/`0xFFFFFFFF`；bit4=1 才需要清；bit4=0 直接 no-op。**[L1]**
6. **写后读回**：bit4=0；bit16 与写前一致；其他位不变。若 bit16 变化，恢复原 dword 并报错。**[L2]**
7. **可选**：`HOSTSW_OWN.bit4==0`、`PADCFG1==0x30`、`MISCCFG` 的 `GPE0_DW`——
   这些是辅助一致性检查，不是必需；不要因为它们的变化而误判为“不是 E4”。**[L3]**
8. **不要**用 `GPI_GPE_STS.bit4==1` 作为 disable 的前置条件：STS 可能在干净 boot 为 0，
   而风暴是之后才出现；要求 STS=1 会跳过预防。上游也只读 STS 作日志，不参与判定
   （`acpi/SSDT-GPPE4.dsl:12`、`:42`）。**[L2]**

> 结论：**删除 `\_SB.GGPE` external 和调用**；用上述寄存器守卫替代。`GGPE` 是固件路由查询，
> 不是 pad 身份；在本机还被 #20 改写，不能作为移植守卫。

---

## 5. 上游没有证明什么（对 G83/HR/macOS）

| 未证明项 | 证据/级别 | 说明 |
|---|---|---|
| G83/HR 适用 | L1 | 上游目标是 G83/HS、A010D/0001、BIOS 8.90、kernel 7.2.15-1-omarchy（`acpi/manifest.json:3-6`）；其 `verify_machine` 会拒绝 HR/8.60（`fix/gpp_e4_fix.py:35-38`、`:41-43`）。 |
| `\LPCB` 在 OpenCore 加载时已初始化 | L3 | `\LPCB` 是 `PNVA` field（DSDT `:9464`、`:9520`），`PNVB` 随 boot 变化（`README.md:23`）；模块级读地址可能过早。 |
| 板级网络/信号用途 | L1 | 上游明确 `board_signal_identified:false`（`validation/awake-gpp-e4.json:17`；`README.md:15`、`:93`）。禁用 E4 可能影响未知功能。 |
| macOS Apple ACPI 解释器语义 | L3 | `_INI` 调用、method-local `OperationRegion`、32-bit field store、`_OSI("Darwin")`、`Debug` 均只在 Linux ACPICA 上验证；macOS 未测。 |
| macOS 睡眠路径 | L3 | 上游只测 Linux s2idle（`validation/verified.json:20-53`）；无 S3 对照（`:110`）；systemd pause/resume 不能映射到 macOS。 |
| fresh boot 后自动应用 | L1 | `fresh_boot_tested:false`（`validation/awake-gpp-e4.json:44`）；上游没有证明“每次 boot 都能在正确时机执行”。 |
| 其他唤醒方式/重启后首次 suspend | L1 | 上游 `not_yet_verified`（`validation/verified.json:54-57`）。 |
| E16/共享 GPE 的 HR 行为 | L1/L2 | 上游未讨论 E16；HS 测试显示 EN `0x10010→0x10000`（`validation/awake-gpp-e4.json:15-16`），只能证明 HS 那一次 bit16 保留。 |
| 0x6F 在 macOS C 的实际状态 | L2 | C 通过“无 `_L6F` handler”抑制 0x6F（brief；`_L6F` 不在上游代码中）；这与上游 Linux 的 6F sleep mask 不是同一机制。E4 修复对 C 的收益未测。 |
| 回滚/恢复介质 | L1 | 上游有 installer/remove；本项目当前无可启动的 C 等价恢复介质（brief），部署前必须解决。 |
| 能耗/电池收益 | L1 | 上游数据是 HS 的 RAPL/电池测量（`validation/awake-gpp-e4.json:22-27`、`validation/verified.json:67-119`）；不能外推到 HR/macOS。 |

---

## 6. 具体移植建议（Layer 1 最小方案）

1. **只做一件事**：在 `_INI` 中把 `GPI_GPE_EN.bit4` 清 0；不改变其他位，不写 PCH，
   不加 `_L6F`，不定义 `_PRW`/`_PTS`/`_WAK`，不做睡眠 pause/resume。
2. **触发点**：一个 `\_SB` 下的 dummy Device（唯一 `_HID`，`_STA=0x0F`）的 `_INI`；
   `If (_OSI("Darwin"))` 后调用 `E4G0(0x000E0004)`，返回值存 `Name (E4RS, 0xFFFF)`。
   `_INI` 在 macOS 的调用时机是 L3，必须用 `E4RS` 读回验证；若未被调用，停止，不要改用
   `_PTS`/`_WAK` 猜测。
3. **方法内局部 region**：`PADBAR`（`\LPCB+0x6A000C`）、`PADCFGLOCK`（`+0x6A0098`）、
   `PADCFG0`（`+0x6A0AB0`）、`GPI_GPE_EN`（`+0x6A014C`，offset `0x20`）全部在 `E4G0` 内声明；
   不要在模块级读 `\LPCB` 或建 region。
4. **守卫顺序**：`Arg0==0x000E0004` → `\LPCB` 有效且 `==0xFD000000` → `PADBAR&0xFFFF==0x700`
   → `PADCFG0` 掩码 → `PADCFGLOCK.bit4==0` → 读 EN 有效 → bit4=1；任一失败返回错误码，不写。
5. **RMW**：`old = EN`；`new = old & 0xFFFFFFEF`；`EN = new`；`readback = EN`；
   要求 `readback.bit4==0` 且 `readback.bit16==old.bit16`；否则 `EN = old` 并返回错误。
   不要用 `Store(One/Zero, bitfield)` 这种隐式位域写；用整 dword 更可审计。**[L2/L3]**
6. **保留 E16**：`bit16=1` 是共享寄存器里的另一个事件；任何 RMW 都必须保留。
   本机 `GPI_GPE_EN=0x10010`，目标值是 `0x10000`。**[L1]**
7. **不加 `_L6F`**：C 的基线是 `_L6F→XL6F` 且无 handler；新增 handler 会让 ACPICA 重新
   auto-enable 0x6F，可能引入第二风暴源。上游也没有加。**[L2]**
8. **不写 PCH EN**：`GPE0_EN`（`0x187D`）/`GPE0_STS`（`0x186D`）与 0x6F 及其他设备共享；
   上游只动 GPIO 的 `GPI_GPE_EN.bit4`。**[L1/L2]**
9. **构建门禁**：`iasl` 编译后反汇编，断言：
   - 只有一处对 E4 EN dword 的 `Store`（或严格受限的 RMW）；
   - 无 `Debug`、无 `_L6F`、无 `_PRW`、无 `0x187D`/`0x186D`、无 `GGPE`；
   - 有 `0xFFFFFFEF`/bit16 检查；
   - 模块级没有 `Store`/`OperationRegion` 读取。
10. **部署门禁**：先备份 OpenCore config/EFI，准备可启动恢复介质；部署后读回
    `E4RS`、`GPI_GPE_EN`、`PADCFG0`、`PADCFGLOCK`、`E16`，确认 bit4=0、bit16=1；
    再做睡眠/唤醒与 0x6F 计数对照。当前 brief 明确“无可启动 C 等价恢复介质”，
    因此在恢复介质就绪前**不要部署**。**[L1/L3]**
11. **与现有候选对齐**：工作区已有 `src/acpi/SSDT-G83HR-E4INI.dsl`（实验候选，未验证）。
    其守卫顺序与本建议一致；编译前确认它使用 `\LPCB`（本机 root field，正确）、
    不调用 `GGPE`、显式保留 bit16。`tests/simulate_guard.py` 只是逻辑模型，不是 AML 执行。**[L1]**

---

## 7. 归属/许可文本（供 NOTICE/README）

若最终只复用寄存器事实与设计思路、不复制上游代码，建议：

```text
This project's GPP_E4 register analysis and GPE-enable readback approach are
derived from prior work in dynabook-g83hs-acpi-fix by Shen Yiming
(https://github.com/soimy/dynabook-g83hs-acpi-fix, commit 60c2af9, MIT License).
No upstream source code is included; the implementation here is an independent
reimplementation for the Dynabook G83/HR and macOS/OpenCore.
The upstream project is not affiliated with this project and does not endorse it.
```

若复制了任何上游 AML/Python 代码，必须在 `NOTICE` 中附完整 MIT 文本
（直接取自上游 `LICENSE:1-21`，含 `Copyright (c) 2026 Shen Yiming`、许可声明和
“AS IS”免责声明；不要改写版权行）。只复用事实/思路时，上面的 NOTICE 段落即可。

---

## 8. 核查记录

- `git log -1`：HEAD/日期/作者/提交信息；`git rev-list --count HEAD` = 21；`git tag -l` 为空；
  `git ls-remote origin` 的 `refs/heads/main` 与本地 HEAD 相同。**[L1]**
- 读取并交叉核对：`LICENSE`、`README.md`、`README.zh-CN.md`（与英文版同为 164 行，
  关键 hex 常量一致，无额外技术数据）、`acpi/SSDT-GPPE4.dsl`、`acpi/SSDT-CHRG.dsl`、
  `acpi/manifest.json`、`fix/gpp_e4_fix.py`、`fix/sleep_fix.py`、`fix/*.service`、
  `scripts/build_ssdt.py`、`scripts/install_gpp_e4_fix.py`、`scripts/install_sleep_fix.py`、
  `tests/*`、`validation/*.json`、`prompts/*`。**[L1]**
- `iasl`/`acpiexec` 不在本机 PATH；**未编译、未执行 AML**。所有 AML 行为结论来自
  `SSDT-GPPE4.dsl` 源码、HR DSDT 反汇编和上游 validation 记录。**[L1]**
- 未修改上游 clone；未运行上游 installer/tests；未写任何硬件寄存器。
