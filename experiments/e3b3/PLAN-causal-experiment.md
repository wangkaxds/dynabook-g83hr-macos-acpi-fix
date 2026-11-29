# E — 未来最小因果实验设计：只清 E4 的 GPE enable bit

> **状态：设计稿，未执行。** 本文件没有打开 `/dev/mem`/`/dev/port`，没有写任何寄存器、
> 没有执行 GEN0/CAGS/T4a/B1，没有改 EFI/config/SSDT/ACPI/BIOS/EC/NVRAM，没有重启或进入
> Linux，没有创建 test ESP，没有执行 soimy 仓库的任何脚本/AML。只做了本地文件读取、已有
> E3b-3 原始数据的算术复核、DSDT/源码的只读阅读。
>
> **证据等级：** **L1** 直接观测（原始 CSV 行、JSON 指针、DSDT/源码行号）；**L2** 高置信
> （多源且路径闭合）；**L3** 假设/推断（给出反证方法）；**L4** 已排除/应拒绝的表述。
>
> **边界：** C 仍是唯一可部署基线；B1 仍为 NO-GO。本文只设计一个**未来、单独授权**的
> Linux 侧单 bit 因果实验，不授权任何写，也不把实验结果当作可部署修复。
> 冲突回到 raw data/source；不以多数票代替证据。

---

## 0. 结论（先看这里）

1. **设计可用，执行 NO-GO。** 现有 E3b-3 数据足以把实验的相位、采样、控制、判读和回滚
   设计出来；但**不足以授权执行**。当前最具体的阻塞是：**本地 GEN 写语义未被证明，
   32-bit RMW 可能清掉同 dword 的 E16**。在本地 T4a 通过之前，实验不能满足“只改 E4
   enable bit、保留 E16/其它位”的前提。
2. **5 s PCH pause 是真实的假阳性来源，且比 5 s 更长。** E3b-3 原始数据表明：PCH 相位
   5 s 内 `gpe6F` 恒为 177227、`pch_en_6f=0` 100/100，但 `gpe6E`/`sci` 各 +105（约 21/s）。
   把 baseline 末尾的静止段算进去，`gpe6F` 约静止 **5.5 s（≥5.49 s，L1 算术）**，不是
   “5 s 窗口正常”。若实验只观察 5 s，会把 **B（通道被关）** 误判成 **A（源被停）**。
3. **sibling 成功不是本地安全证明。** G83/HS 是 BIOS 8.90、DSDT OEM revision
   `0x20240103`、Linux 7.2.15；本机是 BIOS 8.60、`0x20230620`、Linux 6.18.60。soimy 的
   Python `verify_machine()` 会拒绝本机；其 AML 内层 guard 反而会通过本机静态值——这是
   最危险的移植点。同寄存器值/同机制只到 L2（sibling）/L3（本机），不等于同板网、同
   BIOS 表、同 SMM/EC、同 macOS。[F §2.2 / §5.2]
4. **不推荐、也不设计 E16 mask。** E16 是控制量，不是变量：实验全程保持
   `GEN16=1`、要求 `STS16=0`；一旦 E16 断言就停止，而不是把 E16 关掉。E16 mask 会改变
   系统状态、掩盖第二个 0x6F 源，并使因果判读失效。
5. **当前判定：** C 继续作为唯一可部署基线；B1 继续 NO-GO；本实验即使未来通过，也只证明
   “本 boot 当前 0x6F 风暴的源是 E4”，不证明板级网络、S0ix/S3 持久性、macOS 行为或
   wake 净变化。**未来授权建议见 §8：先只读 pause/源清单调查，再单独授权 T4a，最后才
   单独授权一次 GEN4 clear/restore；不把三者打包。**

---

## 1. 证据基线（E3b-3，只读）

### 1.1 运行身份与数据归属

| 项 | 值 | 等级/来源 |
|---|---|---|
| boot_id | `<BOOT_ID>` | L1 `run/e3b3.json:/boot_id`；`boot_id.txt` |
| DSDT SHA256 | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` | L1 `run/e3b3.txt:1-3` |
| kernel | `6.18.60-1-lts`，SystemRescue | L1 `run/e3b3.json:/identity/uname` |
| cmdline | `... iomem=relaxed` | L1 `run/e3b3.txt:4` |
| uptime | 541.52 s（采样前） | L1 `run/e3b3.json:/identity/uptime` |
| 机器 | dynabook G83/HR，BIOS 8.60，board `A010D/0001` | L1 `run/e3b3.txt:29` |
| 写计数 | `hardware_writes: 0` | L1 `run/e3b3.json:/safety/hardware_writes` |

**不要**把 E3b-3 的 360.8/s 当作未来实验的 baseline；它只用于确定窗口长度和阈值量级。
未来实验必须在自己的 boot 上重新测 baseline，且 baseline/intervention/recovery 必须
**同一个 boot_id**；中途重启即作废，从 P0 重来。

### 1.2 风暴：30 s baseline（L1）

`run/samples/sample-baseline.csv:2`（t=0.0）与 `:600`（t=29.994）：

| 指标 | 首 | 末 | delta | 速率 |
|---|---:|---:|---:|---:|
| `gpe6F` | 166405 | 177227 | 10822 | **360.805/s** |
| `gpe6E` | 15655 | 16280 | 625 | 20.84/s |
| `sci` | 181680 | 193106 | 11426 | 380.94/s |
| `rx` / `sts4` / `gen4` | 1 / 1 / 1 | 1 / 1 / 1 | 0 翻转 | 599/599 |

- `gpe6F ≈ sci − gpe6E`（360.8 ≈ 380.9 − 20.8），说明 SCI 主要由 0x6F 风暴和 0x6E 构成；
  这是后续最便宜的一致性检查。L1/L2。
- 599/599 `RX=1`/`STS4=1`/`GEN4=1` 是**30 s 观测**，不是“永久高”；P0/P1 必须重新确认。
- 30 s 内只有末尾 0.151 s（t=29.843–29.994，`sample-baseline.csv:597-600`）
  `gpe6F`/`gpe6E`/`sci` 三者同时静止；这是一个短全局停顿，不是 A。L1。
- 15 s 指纹相位（formal，不是 VOID）`gpe6F` 556625→562073，363.297/s；该窗口内
  RX/STS/GEN 无变化。**但 CSV 没有 marker 列**（`fingerprint/samples/sample-fingerprint.csv:1`
  只有 29 列；脚本的 `--markers` 只打印到 stdout），所以这不是“同步按压”证据；只能说
  该窗口内风暴持续，不能据此证明/否证指纹按压的影响。L1；brief `PHASE5-BRIEF.md:37-39`；
  A 的 F2。`fingerprint-VOID-markers-not-visible/` 是 void run，不得用作正式结果（L4）。

### 1.3 5 s PCH 相位：真正的假阳性来源（L1）

`run/samples/sample-pch.csv:2`（t=0.0）与 `:101`（t=4.972）：

| 指标 | t=0.0 | t=4.972 | delta |
|---|---:|---:|---:|
| `gpe6F` | 177227 | 177227 | **0** |
| `gpe6E` | 16301 | 16406 | +105（21.1/s） |
| `sci` | 193127 | 193232 | +105（21.1/s） |
| `pch_sts_6f` | 1 | 1 | 100/100 = 1 |
| `pch_en_6f` | 0 | 0 | **100/100 = 0** |
| `pch_sts_byte` / `pch_en_byte` | 0x80 / 0x62 | 0x80 / 0x62 | 不变 |

`pch_en_byte=0x62` 还使能 0x6E/0x6D/0x69（bit6/5/1）；本实验只读 PCH EN，不写 `0x187D`，
避免影响这些通道。L1。

结论（L1/L2）：

1. 这 **不是全局停顿**：`gpe6E` 和 `sci` 在 5 s 内各前进 105，说明 ACPI/SCI 子系统还活着；
   只有 0x6F 通道静止。用“所有计数器都静止”来判断 C 是不够的；必须看 PCH EN。
2. 这 **不是 A（源被停）**：`pch_en_6f=0` 表示 PCH GPE0 0x6F 的 enable 位是 0，通道被关
   或被 ACPICA 在 dispatch 期间 mask；`gpe6F` 不前进是通道层的现象。它是 **B**，不是
   “GEN4 生效”。
3. 把 baseline 末尾的静止段算进去（`sample-baseline.csv:596-600`；`sample-pch.csv:2-101`）：
   `gpe6F` 最后一次递增在 t=29.793→29.843（177214→177227），之后一直静止到 PCH 相位结束
   t=4.972（wall 23:35:37.171）。
   从 23:35:31.672 到 23:35:37.171 约 **5.5 s（≥5.49 s）**；"5 s" 只是 PCH 相位长度，
   不是 pause 的上界。L1 算术。真正的上界未知；brief 明确说 10 s recheck 不在 raw 文件中，
   只能作为 DSH 报告上下文（`PHASE5-BRIEF.md:23-24,60`）。
4. baseline 末尾的 0.151 s 三者全静止（短全局停顿；低于 500 ms 全局 pause 判据，
   不单独作废 30 s 窗口）。baseline 最后样本到
   PCH 开始的 0.377 s 未采样间隙里，`gpe6E`/`sci` 各 +21（约 55.7/s；可能是一次补发/
   突发），**不是**停顿；
   但这 0.377 s 仍未采样，不能排除更短的 pause。**未来实验必须连续采样，不能在相位
   之间留未采样间隙**；E3b-3 的 0.377 s 间隙就是 pause 可以藏身的地方。
5. `run/e3b3.txt:68` 的 “consistent with the ACPICA dispatch window” 是 **L3 假设**，
   不是 L1；`PHASE5-BRIEF.md:60` 明确说 5 s 连续 pause 需要一个机制。本设计不依赖该
   机制；它只把 `pch_en_6f=0` 当作 B 的可观测判据。

### 1.4 E4/E16 寄存器与锁（L1）

来自 `PIN-IDENTITY.md:10-22,31-37`、`run/e3b3.txt:50,53,60`、`run/e3b3.json:/target`、
`/e16`、`/controls`：

| 字段 | E4 | E16 |
|---|---|---|
| pin / GPIO / Linux | 4 / 324 / 230 | 16 / 336 / 242 |
| `PADCFG0` | `0x00080102`（GPIO input, TXDIS=1, SCI=1, level, RX=1） | `0x02080100`（GPIO input, TXDIS=1, SCI=1, **edge**, RX=0） |
| `PADCFG1` | `0x30`（IRQ 48） | `0x3C`（IRQ 60） |
| `HOSTSW_OWN` bit | 0（ACPI） | 0（ACPI） |
| `PAD_OWN` 0x40/0x44/0x48 | 0 | 0 |
| `PADCFGLOCK` bit | bit4=0 | bit16=0 |
| `PADCFGLOCKTX` bit | bit4=**1** | bit16=1 |
| `GPI_IS`/`GPI_IE` bit | 0/0 | 0/0 |
| `STS` | bit4=1（0x14 含 bit2） | bit16=**0** |
| `GEN` | bit4=1（0x10010） | bit16=**1** |
| 分类 | gpio-input-sci, level | gpio-input-sci, edge, enabled-not-observed |

E4 的 `SATA_DEVSLP_0` 和 E16 的 `ISH_GP_7` 都是 Intel native mux 名，不是 Dynabook
板级网络名；本实验不据此命名板级功能（L4；brief trap #1/#2）。

`STS=1` 是 **sticky W1C**，不单独证明 pad 当前高；本设计用 `RX`（PADCFG0 bit1）作当前
电平证据，`STS4` 只作锁存/一致性控制（phase3 F3）。`0x6F` 是
`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER`，OR 了所有 tier-2 GPIO `sci_wake`；E4 只是其中
一个源，其他 pad 也能贡献（L2；phase3 F3）。

其它控制寄存器（L1 `run/e3b3.txt:50`）：

- `REVID = 0x00960000`（`9830400`），非全 1；`PADBAR = 0x00000700`（低 16 位 0x700）。
- `MISCCFG = 0x0E0432FB`，dw2=4，`contains_0xC=false`；本 boot 未见 group 14 direct-route。
- `PADCFGLOCK` bit4=0；`PADCFGLOCKTX` bit4=1；`GPI_IS/IE` bit4=0。
- `STS=0x14`（bit2=E2 STS-only，bit4=E4）；`GEN=0x10010`（bit4=E4，bit16=E16）。
- 25-pad sweep 中 E4 是**dword0 内**唯一 `STS&GEN=1` 的 pad；但 sweep 只覆盖 13 个声明组、
  5 个组因 `sts_off=0xFFFF` 跳过，dword1–3 未读。因此只能写“dword0/已扫组内唯一”，
  不能写“系统唯一”。L1/L3；brief `PHASE5-BRIEF.md:47-49`、F §1 第 4 条。
- `pinmux`/`gpioinfo` 的 `UNCLAIMED`/`unused` 只证明采样时无 Linux consumer；不排除
  ACPI/SMM/EC/固件（brief trap #5）。
- E16 `STS=0` 只证明当前未断言，不证明未来安全（brief trap #9）。
- `MISCCFG` dw2=4 与 DSDT `GEI=[2,3,5]` 的路由矛盾仍未闭合（brief trap #11）；P0 若
  发现 group 14 direct-route 或无法解释的矛盾，abort，不得用 sibling 匹配来 hand-wave。

### 1.5 DSDT 路径（L1/L2）

`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`：

- `GPCL[14]`：`:10097-10106`，base `0x006A0000`，STS 基址 `0x014C`；EN 由
  `GADR(14,5)+0x20` 得 `0x016C`（E3b 实测）。package 里的 `0x0140` 是 block base，
  **不要**把它当作 EN 地址。
- `GGPE(0x090E0004)`：`:10431-10464`，把 group 14/pin 4 映射到 native 0x6F；2-tier
  （GPIO community GPE → PCH GPE0 0x6F）。L2。
- `_L6F`：`:28729-28770`，`NotSerialized`；先 `AL6F()`，若 `CPRT=1` 再按 `SGGP/P1GP/P2GP/P3GP`
  调 `P0L6..P3L6`；**不处理 E4**。L1。
- `CAGS`：`:10791-10818`，对 STS 写 `1<<bit`（W1C）；本实验**不用** CAGS。L1。
- `ISME`：`:10820-10848`，返回 `(STS & GEN) >> bit`；可用于只读确认。L1。
- `AL6F`/`P0L6..P3L6` 是 External，不在本 DSDT 内；5.5 s pause 是否由某个长 dispatch
  造成，仍是 L3，不得写成 L1。brief `PHASE5-BRIEF.md:60`。

### 1.6 同级 G83/HS（L1/L2，sibling）

`phase4/sources/soimy-dynabook-g83hs-acpi-fix/`（commit `60c2af9`）：

- `validation/awake-gpp-e4.json:4-17`：G83/HS、`A010D/0001`、BIOS 8.90、kernel 7.2.15；
  `group_status=0x14`、`native_group_enable=0x10010`、`awake_repair_group_enable=0x00010000`、
  `board_signal_identified=false`。
- `:19-28`：10 s awake 可逆测试，`gpe6f` 129.29→0.0→130.55/s；`gpe6e` 35.2→36.8→35.89/s；
  `original_enable_restored=true`。
- `:29-38`：s2idle 测试；`e4_enabled_before_sleep=true`、`after_resume=false`、
  `shared_6f_mask_restored=true`；服务在 sleep 前 restore、wake 后 reapply，**不是**
  “GEN 位跨 sleep 永久保持 0”。
- `acpi/SSDT-GPPE4.dsl:9-21`：`E4GR` 在 `LPCB+0x6A014C`，`DWordAcc`，`E4ST`/`E4ER`，
  `E4EN` 是 `E4ER` 的 bit4；`:36-51` 先 guard `LPCB==0xFD000000`、
  `GGPE(0x090E0004)==0x6F`、`PADCFG0 mask`，再 `Store(Zero, E4EN)` / `Store(One, E4EN)`
  并读回 `E4ER`。
- `fix/gpp_e4_fix.py:33-47`：`verify_machine()` 要求 G83/HS、8.90、DSDT OEM revision
  `0x20240103`；本机 `0x20230620` 会被拒绝。`:129-131` 用完整 dword 比较
  `before & ~MASK` / `before | MASK`；`:144-149` restore 是 `OR 0x10`，不是完整 EN 快照。
- **AML 内层 guard 会通过本机静态值**（`PHASE4-REPORT.md:24-28`、F §2.2）；绕过 Python
  guard 直接加载 sibling AML 是本实验明令禁止的路径。

### 1.7 C 基线（L1/L2）

- C 是当前唯一可部署基线；C 的代价**未被证明为零**：TB4/USB4 hotplug & wake、Wi-Fi/WWAN
  wake、sleep power、Wi-Fi stability 未测（`00-STAGE0-FINAL.md:37-40`；
  `PHASE4-REPORT.md:16-19`）。
- 本机 sleep 是 S0ix Deep Idle，不是 S3（`00-STAGE0-FINAL.md:9-14`）；本实验是 awake-only
  Linux，不测 S0ix/S3/macOS。L1/L2。

---

## 2. 假设与可检验预测

### 2.1 H1（本实验要检验的因果假设）

**H1：** 本 boot 当前 0x6F 风暴的源是 E4 的 GPIO GPE；只清 `GPI_GPE_EN` bit4（GEN4），
不改变 PCH GPE0 0x6F 的 EN、不改变 E16、不清 STS，`gpe6F` 会停止；把 bit4 恢复为 1，
风暴会重新出现。L3（待实验升级）。

如果 P0/P1 出现 `RX=0`、`STS4=1`，则可能是 **latch/one-shot 模型**；本实验的 P0 门要求
`RX=1`，因此 **abort**。latch 模型需要另一个 CAGS/one-shot 设计，不在本实验范围。
不要用 `STS=1` 单独证明持续高（phase3 F3）。L3。

### 2.2 竞争假设

| ID | 假设 | 可检验预测 | 如果成立 |
|---|---|---|---|
| H0a | 通道被关/暂停（PCH 0x6F EN=0 或 ACPICA dispatch mask） | `pch_en_6f=0`；`gpe6F` 静止；`gpe6E`/`sci` 继续 | 判 B，不是 A |
| H0b | 采样伪影（全局停顿/CSV/计数器） | `gpe6F`/`gpe6E`/`sci` 全静止 ≥500 ms，或采样间隙 > 200 ms，或读错误 | 判 C，窗口作废 |
| H0c | 另一个 0x6F 源（E16、P0L6..P3L6、SMM/EC） | `GEN4=0` 但 `gpe6F` 仍 ≥50% baseline；或 E16 `STS=1` | 判 D，先解决第二源 |
| H0d | 写未生效/被固件/SMM 回写 | 读回 bit4=1；或 bit4=0 但其它位变化 | 判 D，停止/回滚 |

### 2.3 预测表

| 观察 | H1 | H0a | H0b | H0c |
|---|---|---|---|---|
| `GEN4` 读回 | 0 | 0/1 | 任意 | 0 |
| `PCH EN_6F` | 1 | **0** | 任意 | 1 |
| `gpe6F` | ≈0（≤1% baseline） | ≈0 | 全静止/间隙 | ≥50% baseline |
| `gpe6E`/`sci` | 继续（≥5/s） | 继续 | 全静止 | 继续 |
| E16 `STS/GEN` | 0/1 | 0/1 | 任意 | 0/1 或 **1/1** |
| restore 后 | 风暴回来 | 可能回来 | 不可判 | 风暴本来就在 |

---

## 3. 实验设计

### 3.1 目标与非目标

**目标：**

1. 在**同一个 boot** 内，建立 baseline → 只清 E4 GEN4 → 恢复 GEN4 的因果链。
2. 用 E4/E16/PCH/SCI/gpe6E 五个控制量，把 **A（源停）** 与 **B（通道关）**、
   **C（采样伪影）**、**D（其它）** 分开。
3. 证明或否证：本地 GEN4 写是否可逆、是否 sticky、是否保留 E16/其它位。
4. 产出可审计的 CSV/JSON/SHA256，供未来 macOS 精准修复设计使用。

**非目标（明确不做）：**

- 不是修复，不是 B1，不是 macOS SSDT/`_L6F` wrapper/PCH mask。
- 不测 S0ix/S3/resume、不测 wake 净变化、不测 macOS ACPI 解释器。
- 不命名板级物理网络；不证明 `SATA_DEVSLP_0` 是板级功能名（它只是 Intel native mux 名，
  brief trap #1）。
- 不写 CAGS/STS、不写 PCH `0x187D`、不写 `PADCFG0/1`、不写 `HOSTSW`、不写 `MISCCFG`。
- **不 mask E16**；不把 E16 关掉当“安全措施”。
- 不改 EFI/config/SSDT/ACPI/BIOS/EC/NVRAM；不创建 test ESP；不安装 kext。

### 3.2 环境与前置门（P0 之前）

**环境（全部满足才进入 P0）：**

| 项 | 要求 | 检查 |
|---|---|---|
| OS | 一次 Linux rescue boot（SystemRescue 或等价），**同一 boot** 完成全部相位 | `boot_id`、`uptime` |
| 权限 | root；`/dev/mem` O_RDWR 可打开；`/dev/port` O_RDONLY 可读 | `id -u`、`ls -l /dev/mem /dev/port` |
| 内核 | `iomem=relaxed`；无 lockdown；无 Secure Boot 拦截 | `/proc/cmdline`、`/sys/kernel/security/lockdown`、dmesg |
| MMIO | `INT34C5:00 [0xfd6a0000-0xfd6affff]` 覆盖 `0xFD6A016C`；不是 System RAM | `/proc/iomem`、`check_mmio` |
| 机器 | G83/HR、BIOS 8.60、board `A010D/0001`、DSDT hash 与预期一致 | DMI、DSDT |
| 电源/姿态 | AC 供电、开盖、屏幕亮、无 sleep、无 hotplug、无网络、无其他用户进程 | 运行前记录；全程不变 |
| 数据落盘 | 写到 SD/诊断目录，**不写 ESP、不写内部 SSD 系统盘**；两份副本 | `outdir` guard、`fsync`、SHA256 |
| 人工 | 用户在场；同意随时断电/重启；同意测试窗口 | 书面授权 |

**电源说明：** sibling 的 awake test 用 battery（`awake-gpp-e4.json:20`）；E3b-3 的电源
来源未在 raw 中记录。本设计要求 AC 并全程不变；速率只用同 boot 的相对判据，不用
sibling 的 129/s 或本地 360/s 当绝对阈值。L3。

**P0 只读门（任一失败即 abort，不做任何写）：**

1. `REVID != 0xFFFFFFFF`；`PADBAR & 0xFFFF == 0x700`；`MISCCFG` dw2=4 且不含 0xC。
2. `PADCFGLOCK` bit4=0、bit16=0；`PADCFGLOCKTX` bit4=1（记录，不要求 0）。
3. `HOSTSW_OWN` bit4=0；`PAD_OWN` 0x40/0x44/0x48 的 E4 2-bit/4-bit 均为 0；
   `GPI_IS`/`GPI_IE` bit4=0。
4. E4 `PADCFG0=0x00080102`、`PADCFG1=0x30`、`STS4=1`、`GEN4=1`、`RX=1`。
5. E16 `PADCFG0=0x02080100`、`PADCFG1=0x3C`、`STS16=0`、`GEN16=1`、`PAD_OWN=0`。
6. 无 Linux driver/IRQ consumer：`pinmux-pins` pin 230 `UNCLAIMED`、`gpioinfo` line 324
   `unused`、`/proc/interrupts` 无 INT34C5 IRQ 48；`HOSTSW` bit4=0。
7. `gpe6F` 可读且速率 ≥100/s；`gpe6E` 可读且 ≥5/s；`sci` 可读；`/dev/port` 读
   `0x186D`/`0x187D` 成功。
8. 无 `0xFFFFFFFF` 全 1 目标寄存器；无 `dmesg` 的 ACPI Error/Machine Check/Oops。
9. 原状态已保存并回读校验（见 §3.7.1）。

### 3.3 相位与时长（同一 boot，连续采样）

| 相位 | 时长 | 写？ | 目的 | 通过条件 |
|---|---:|---|---|---|
| **P0 preflight** | 60 s | 否 | 身份/地址/锁/E16/consumer/原状态保存 | §3.2 全过 |
| **P1 baseline BL1/BL2/BL3** | 3 × 30 s（间隔 5 s，仍采样） | 否 | 证明风暴存在、量速率/方差/pause | 3 个窗口均 ≥100/s 且 ≥3×`gpe6E`；无 E16 STS=1；`GEN4=1` |
| **P2 control** | 30 s | 否 | 同采样、无写；测自发 pause 率 | 无 ≥1 s pause；风暴持续 |
| **P3 T4a gate** | 10 s | **是**（no-op 32-bit） | 测写语义/副作用；E16 保留 | 读回与写入完全一致；E16=1；风暴继续 |
| **P4 intervention** | 2 s settle + 2 × 30 s | **是**（GEN4=0） | 测源停 | A 判据（§4） |
| **P5 recovery** | 2 s settle + 30 s | **是**（GEN4=1） | 测风暴重现 | A2 判据 |
| **P6 final** | 10 s | 否 | 最终状态/证据封存 | `GEN4=1`、E16=1、其它位=原值（或记录可解释差异；未解释差异 → D） |

- 总时长约 4–5 min；硬上限 10 min（因 pause 重试最多 20 min）。超过上限即 abort/回滚。
- P3 的“读回一致”只证明 no-op 无副作用；**不证明写被接受**。接受性由 P4 的 `bit4=0`
  读回证明（§3.8）。
- **因果对比是 P1/P2（GEN4=1）→ P4（GEN4=0）→ P5（GEN4=1）**；P3 T4a 不是第三个实验
  条件，只是写前安全门。
- **P3 是单独的写授权**：如果用户不授权 T4a，P4 不得执行（见 §7/§8）。如果 T4a 已在
  **前一次授权 boot** 通过，Step 3 可省略 P3；但仍必须重跑 P0/P1/P2，并记录 T4a 的
  脚本哈希/读回/日期；不能把前一次的 baseline 拿来用。
- P4 的写入时刻 = **P3（T4a）结束后** `U(5,15) s` 的随机延迟；若最后 2 s 有 pause，
  则等到 EN=1 且 `gpe6F` 连续 2 s 前进后再写；最多等 30 s，否则 abort。随机偏移记录在
  日志中。
- **不允许在 P3/P4/P5 之间停止采样**；所有相位共用一个连续 sampler（见 §3.4）。

### 3.4 连续采样与数据格式

**一个 sampler 从 P0 跑到 P6，20 Hz（50 ms），不在相位边界停表。** 这是对 E3b-3 的
直接修正：E3b-3 在 baseline 与 PCH 相位之间留了 0.377 s 未采样间隙，pause 可以藏在那里。

每个样本（CSV 一行）：

| 字段 | 说明 |
|---|---|
| `t_mono` / `wall_utc` | `time.monotonic_ns()` + UTC；记录 loop latency |
| `phase` / `event` | P0..P6；`pre_write`/`write`/`post_write`/`restore`/`abort` |
| `gen_dword`, `gen4`, `gen16` | `0xFD6A016C` 32-bit；bit4/bit16 |
| `sts_dword`, `sts4`, `sts16`, `sts2` | `0xFD6A014C` 32-bit |
| `e4_padcfg0`, `e4_padcfg1`, `e4_rx`, `e4_hostsw`, `e4_padown` | E4 控制 |
| `e16_padcfg0`, `e16_padcfg1`, `e16_hostsw`, `e16_padown` | E16 控制（相位边界读；STS/GEN 每样本） |
| `pch_sts_byte`, `pch_en_byte`, `pch_sts_6f`, `pch_en_6f` | `/dev/port` 0x186D/0x187D |
| `gpe6F`, `gpe6E`, `sci`, `sci_irq` | 计数器；保留原始行 |
| `sampler_gap_ms`, `error` | 采样间隙/错误 |

- P3/P4/P5 写入后 1 s 内尽量 100 Hz（20 ms）采样；若 loop 撑不住，退回 20 Hz 并记录。
- 每 10 行 `flush`；每相位结束 `fsync`；最终 `SHA256SUMS`。
- 读 `gpe6F`/`gpe6E`/`sci` 的原始文本（含 unmasked/invalid 状态）另存；解析失败记
  `error`，不得把 0 当真实值。
- PCH `pread` 失败/阻塞 >100 ms：记 `pch_error` 继续；连续 >5 s 无 PCH 数据 → abort
  （A/B 判别不可用）。
- 采样线程/进程与写控制器分离；写是单次 32-bit store，采样读是 aligned 32-bit，
  不会撕裂；写时刻前后 ±1 样本从速率统计中剔除。
- sampler/controller 尽量绑到不同 CPU（例如 sampler CPU1、controller CPU0），避免
  `_L6F` 长 dispatch 阻塞采样；若只能单 CPU，记录并接受 C 风险。

### 3.5 控制与随机化

| 控制 | 作用 | 判据 |
|---|---|---|
| **E4** | 自变量：`GEN4` 0/1；`STS4`/`RX` 证明源仍高 | 写后 `GEN4=0`；`RX=1`、`STS4=1` |
| **E16** | 同 dword 的第二 enable；必须是 1/0 | 全程 `GEN16=1`、`STS16=0`；违反即 abort |
| **PCH 0x6F EN** | 通道门；区分 A/B | A 要求 1；0 即 B/pause |
| **PCH 0x6F STS** | 通道锁存一致性 | 期望 settle 后 0；1 且 EN=1 且无事件 → A-with-note；1 且有事件 → D |
| **SCI** | 总 SCI 活性/一致性 | 应 ≈ `gpe6F + gpe6E`；GEN0 后应降到 ≈`gpe6E` |
| **gpe6E** | 独立 GPE/EC 活性 | ≥5/s；若停 → C/全局停顿 |
| **baseline ×3** | 速率/方差/自发 pause | 3 窗口都满足风暴门 |
| **P2 无写 control** | 控制时间/温度/EC 周期 | 与 P1 同速率；无长 pause |
| **随机写时刻** | 避免与观测到的 5.5 s pause 对齐 | `U(5,15) s`，记录 |
| **T4a no-op** | 控制“写这个动作”本身 | 读回不变、风暴继续；否则 C/D |

- **E16 是特异性控制：** 如果清 E4 后风暴停了，但 E16 也被清，不能说是 E4 特异性；
  本设计因此把 E16 读回作为硬门，而不是把 E16 当作“可牺牲的邻居”。
- **PCH 读在所有相位都开启**，不只 PCH 相位；这样“打开 `/dev/port` 是否导致 pause”
  这个 confounder 在 baseline/control 就被检验。如果 baseline 中 PCH 读开启时风暴仍
  360/s，说明读本身不造成 pause。
- 不 blinding；但阈值在 P1 结束后、P4 之前写入日志（pre-registered），P4 后不得改。
- 如果 P2 出现 ≥1 s pause：等 60 s，重做 P2；连续 3 次失败则 abort（先做 pause 调查）。

### 3.6 Pause 检测器（针对 5.5 s PCH pause）

定义（全部 L1 可观测）：

| 类型 | 定义 | 判读 |
|---|---|---|
| **全局 pause** | `gpe6F`、`gpe6E`、`sci` 三者 ≥500 ms 不变 | C；窗口作废 |
| **通道 pause** | `pch_en_6f=0` ≥200 ms，且 `gpe6E`/`sci` 继续 | B；窗口作废 |
| **长 pause** | 上述任一 ≥1 s | 强假阳性；quiet 窗口必须重来 |
| **观测到的 0x6F pause** | ≥5.5 s（§1.3） | 5 s 窗口绝对不够；30 s 窗口才安全 |

规则：

1. baseline：允许短 pause；速率按非 pause 时间计算；若 pause >10% 窗口，加一个窗口。
2. intervention quiet：**任何 channel pause ≥200 ms 或 global pause ≥500 ms 都使该
   30 s 窗口作废**；等 EN=1 且 `gpe6F` 重新前进 2 s 后重开窗口；最多 3 次；仍失败则 abort。
3. 如果 `pch_en_6f=0` 持续 >5 s，按 B 处理；等它恢复（EN=1）后重开窗口，不要把它
   当 A。若 >30 s 不恢复，abort/回滚。
4. 如果 pause >30 s，说明 30 s 窗口本身不可靠；停止实验，先做 10 min 只读 pause 调查。
5. **不要**用“`gpe6F` 静止”单独判 A；必须同时满足 `GEN4=0`、`PCH EN=1`、`gpe6E`/`sci`
   活着、E16=0。

### 3.7 写路径：地址、原状态、32-bit RMW、E16、锁、权限

#### 3.7.1 原状态保存（写前，必须）

保存到 `.../causal-<boot_id>/original-state.json` + `original-state.bin`（4 字节）+
`SHA256SUMS`；两份副本（SD + 第二个可写卷），`fsync` 后回读：

- `en_dword`（`0xFD6A016C`）连续读 3 次必须完全一致；`sts_dword`（`0xFD6A014C`）。
- E4/E16 的 `PADCFG0/1`、`HOSTSW`、`PAD_OWN` 0x40/0x44/0x48。
- `PADCFGLOCK`、`PADCFGLOCKTX`、`GPI_IS`、`GPI_IE`、`REVID`、`PADBAR`、`MISCCFG`。
- PCH `0x186D`/`0x187D` 原始字节；`gpe6F`/`gpe6E`/`sci` 原始行。
- `boot_id`、`uptime`、`cmdline`、DSDT SHA256、`uname`、DMI、工具/脚本 SHA256。

**原状态不是“写死恢复值”。** 恢复时以**当前** dword 为基准做 RMW；保存值只用于审计和
最终对比。若写前 `GEN4 != 1` 或 `GEN16 != 1` 或 `STS4 != 1`，abort（风暴源不在预期状态）。

#### 3.7.2 地址与 bit

| 项 | 值 | 说明 |
|---|---|---|
| GPIO community | `INT34C5:00` `0xFD6A0000–0xFD6AFFFF` | L1 |
| `GPI_GPE_STS` group 14 | `0xFD6A014C` | `GGPE`/`GPCL[14]`；bit4=E4，bit16=E16 |
| `GPI_GPE_EN` group 14 | **`0xFD6A016C`** | 本实验唯一写目标；bit4=E4，bit16=E16 |
| E4 bit | `1 << 4 = 0x00000010` | L1 |
| E16 bit | `1 << 16 = 0x00010000` | 必须保持 1 |
| PCH GPE0 0x6F EN | `0x187D` bit7 | **只读控制，不写** |
| PCH GPE0 0x6F STS | `0x186D` bit7 | **只读控制，不写** |

**2-tier 说明：** 本实验清的是 **Tier 1**（GPIO community 的 E4 GPE enable），不是
**Tier 2**（PCH GPE0 0x6F 的 EN）。清 Tier 1 是“关源”，清 Tier 2 是“关通道”。把两者
混为一谈会把 B 误判成 A。L2（sibling + 本地 DSDT `GGPE`）。

#### 3.7.3 32-bit RMW 公式

```
old = read32(0xFD6A016C)          # 3 次一致
new = (old & ~0x00000010) & 0xFFFFFFFF
assert (old ^ new) == 0x00000010  # 只改 bit4
assert (new & 0x00010000) == 0x00010000  # E16 保持 1
write32(0xFD6A016C, new)          # 单次 32-bit store
rb = read32(0xFD6A016C)           # 0/1/10 ms 三次
assert (rb & 0x00000010) == 0
assert (rb & 0x00010000) == 0x00010000
assert (rb & 0xFFFFFFEF) == (old & 0xFFFFFFEF)  # 除 bit4 外全部一致
```

- **写宽度**：默认 32-bit（寄存器原生宽度；sibling 也是 `DWordAcc`）。32-bit 写必然写
  bit16，所以 E16 读回是硬要求。RMW 的读-改-写不是与 SMM/固件的原子事务；写后读回
  若发现其它位变化，按 D 处理。
- **备选（不在本设计授权内）**：只写低字节 `0xFD6A016C`（`old_byte & ~0x10`）可从构造上
  不触碰 bit16；但硬件是否接受 byte write、是否有别名，需要新的审计/授权。不得在没有
  新设计的情况下临时改用。
- **不允许的替代路径**：`devmem` 写、`setpci`、`outb`、`/dev/port` 写、ACPI SSDT/configfs、
  sibling AML、EFI variable。若 `/dev/mem` 写被拒，abort；不要换路径。

#### 3.7.4 E16/其它位保留

- `new` 必须保持 bit16=1；写后读回 bit16=1。
- 其它位（bit0–3、5–15、17–31）必须与 `old` 完全一致；任何变化 → D，立即恢复。
- 如果 bit16 被清 0：不要“顺手 mask E16”；这是**失败**。尝试 `rb | 0x00010000` 修复，
  读回；仍 0 则写 marker、`sync`、断电/重启。E16 不是本实验的变量。
- 如果读回 `0xFFFFFFFF`：设备不响应；abort，不写。
- 如果读回 bit4 仍 1：写未生效/被锁/被 SMM 回写；D，不重复写。

#### 3.7.5 锁

| 锁 | 期望 | 处理 |
|---|---|---|
| `PADCFGLOCK` bit4 | 0 | 1 → abort；不尝试 unlock |
| `PADCFGLOCK` bit16 | 0 | 1 → abort |
| `PADCFGLOCKTX` bit4 | 1（E4 是 input，TXDIS=1） | 记录；不要求 0；若 TXDIS=0 才重新评估 |
| `PADCFGLOCKTX` bit16 | 1（E16 input） | 记录；不要求 0 |
| `GPI_IS`/`GPI_IE` bit4/16 | 0/0 | 1 → abort（第二 IRQ 路径） |
| `HOSTSW_OWN` bit4 | 0（ACPI） | 1 → abort（OS owned） |
| `PAD_OWN` E4/E16 | 0 | 非 0 → abort（他人 owner） |

地址（L1 `run/e3b3.json:/checks`）：`PADCFGLOCK` `0xFD6A0098`；`PADCFGLOCKTX`
`0xFD6A009C`；`HOSTSW_OWN` `0xFD6A00BC`；`PAD_OWN` `0xFD6A0040`（另读 `0x44`/`0x48`）。

`PADCFGLOCK` 锁的是 PADCFG，不必然锁 GEN；但本实验要求它为 0，因为一旦写坏 PADCFG
就无法恢复。GEN 是否有独立锁/SMM 保护未知（L3）；T4a/读回是唯一探测。

#### 3.7.6 访问权限

- root；`/dev/mem` `O_RDWR | O_SYNC | O_CLOEXEC`；`mmap` 4 KiB page at `0xFD6A0000`，
  offset `0x16C`，`PROT_READ|PROT_WRITE`，`MAP_SHARED`。
- 先用 `pread` 读同一地址，与 mmap 读比较；不一致 abort。
- `/dev/port` 只 `O_RDONLY`；只用 `pread` 读 0x186D/0x187D。
- 写前 `msync`/读回；写后 `msync(MS_SYNC)` 再读回。
- 记录 `lockdown`、`Secure Boot`、`iomem=relaxed`、`/dev/mem` mode、脚本 SHA256。
- 如果 `lockdown` 不是 `[none]`、`/dev/mem` O_RDWR 被拒、`CONFIG_STRICT_DEVMEM` 阻止
  INT34C5 非 RAM 访问、或 mmap `EPERM`：abort，不找绕过。

### 3.8 T4a no-op gate（单独授权）

**目的：** 在真正清 bit4 之前，用“写回当前 dword”探测 32-bit 写是否有 RW1C/锁/别名
副作用，尤其是 E16 是否被清。它是本实验的安全门，不是可选项。

步骤：

1. 读 `old` 3 次一致；确认 `GEN4=1`、`GEN16=1`、`STS16=0`。
2. `write32(0xFD6A016C, old)`（单次 32-bit store）。
3. 0/1/10 ms 读回 3 次；要求 `rb == old` 完全一致，bit16=1。
4. 继续采样 10 s；要求无 channel pause ≥200 ms 或 global pause ≥500 ms，且 `gpe6F`
   ≥50% baseline（按非 pause 时间；写这个动作本身没停风暴）。若出现 pause，延长/重做；
   若风暴停止且不是 pause，fail。
5. 若任何位变化、E16 变 0、风暴停止、dmesg 出现 ACPI/MCE 错误：**T4a fail**；
   立即恢复（写 `old`，读回）；若 E16 仍 0，marker + 断电/重启；不得进入 P4。

**限制（必须写进报告）：** no-op 写不能证明“写被接受”（读回相同也可能是被忽略）；它只能
证明“这个宽度/值的写没有可观测副作用”。写入是否 sticky，由 P4 的读回证明。T4a 本身
不是零风险：如果 GEN 有 RW1C 位，no-op 写可能清 E16；这正是它需要单独授权、且失败即
重启恢复的原因。**T4a 不是 E16 的保护**；它只是把“写这个 dword 是否改变其它位”提前
暴露。真正的 E16 保护只有：读回 + 失败即恢复/重启，以及绝不写 bit16=0。L3。

### 3.9 干预与恢复的精确序列

#### P4 intervention（GEN4=0）

1. 前置：P1/P2 全过；T4a 已在本 boot 或前一次授权 boot 通过（记录哈希/读回）；最后
   2 s 无 pause；`pch_en_6f=1`；`gpe6F` 前进；`GEN4=1`；`GEN16=1`；`STS16=0`；
   `RX=1`；`STS4=1`。
2. 读 `old` 3 次一致；计算 `new`；断言只改 bit4、bit16=1。
3. 记录 `t_write`；单次 `write32(new)`；`msync`。
4. 0/1/10 ms 读回 3 次；要求 `bit4=0`、`bit16=1`、其它位=`old`。失败 → D → P5 恢复。
5. 2 s settle（仍采样）；之后 W1=30 s、W2=30 s（中间不停止采样）。
6. 判 A/B/C/D（§4）。若 A：进入 P5。若 B/C：窗口作废，按 §3.6 重试；若 D：立即 P5。

#### P5 recovery（GEN4=1）

1. 读 `cur` 3 次一致；要求 `bit4=0`、`bit16=1`（若 bit16=0，先按 §3.7.4 修复）。
2. `restored = (cur | 0x00000010) & 0xFFFFFFFF`；断言只改 bit4。
3. 单次 `write32(restored)`；`msync`；0/1/10 ms 读回；要求 `bit4=1`、`bit16=1`、其它位=`cur`。
4. 2 s settle；30 s 观察；要求 `gpe6F` 在 10 s 内回到 ≥50% baseline，30 s 内 ≥80%。
5. 若风暴回来：A2 成立；进入 P6。若没回来：见 §3.11。

### 3.10 超时、异常退出、看门狗

| 项 | 预算/动作 |
|---|---|
| 单次 MMIO 读/写 | 100 ms；阻塞则 `alarm(1)` 中断 → abort |
| P0 | 60 s |
| P1 | 120 s（3×30 + gaps） |
| P2 | 60 s |
| P3 | 30 s |
| P4 | 120 s（2 + 60 + 余量） |
| P5 | 90 s |
| P6 | 30 s |
| 总硬上限 | 10 min（pause 重试最多 20 min） |
| 采样间隙 | >200 ms 标记；>1 s abort |
| 看门狗 | 独立进程；主进程每 100 ms 写 heartbeat；P4 写后 5 s 无 heartbeat → 执行 restore；最多 3 次 |
| 信号 | SIGINT/SIGTERM/SIGHUP/SIGQUIT → `finally` restore；SIGKILL/断电 → 下次 boot P0 检查 |
| 异常 | 任何异常 → 尝试 restore → 写 `ABORT` marker → `sync` → 退出 |
| 退出 | 正常/异常都保留 CSV/JSON/SHA256；不删除证据 |

**看门狗要求：** 单独的 `restore-gen4.py`，与主实验脚本分开，提前写好并做 `--plan-only`
只读演练；它只读当前 dword，若 bit4=0 则写 bit4=1，若 bit4=1 则退出；不碰其它位。
看门狗和主进程用 flock 串行化，避免并发写。内核完全 hang 时看门狗也跑不了，最终手段是
断电/重启；用户必须在场。

### 3.11 恢复失败与风暴不再出现

**恢复失败（bit4 仍 0）：**

1. 重试 3 次（100 ms/1 s/5 s）；每次读回。
2. 仍失败：写 `RECOVERY-FAILED` marker（含当前 dword、时间、boot_id）；`sync`；断电
   （不是自动重启，保留现场）。不要 mask E16/PCH 来“解决”。
3. 下次 boot：P0 先读 `GEN4`；若 0，用 `restore-gen4.py` 恢复；若固件已重置为 1，记录。
4. 在恢复完成前，不再运行任何写实验。

**E16 被清（bit16=0）：**

1. 视为 D/失败；尝试 `cur | 0x00010000`，读回。
2. 仍 0：marker + 断电/重启；下次 boot 检查 E16。**不要**用“mask E16”掩盖。

**风暴不再出现（restore 后 `gpe6F`≈0）：**

1. 检查 `GEN4=1`、`pch_en_6f=1`、`RX=1`、`STS4=1`、`E16 STS=0`。
2. 若都满足但 30 s 无风暴：可能是 level GPE 在 disable 后没有重新触发，或源已变；
   再等 60 s；仍无 → D（restore 未复现）。不要反复 toggle GEN4；原始状态已恢复。
3. 若 `RX=0`：pad 变低，源消失；D/confounded，不是 A2 失败。
4. 若 `pch_en_6f=0`：等 EN=1；若持续 0 → B/pause；再等 10 s；仍无 → D。
5. 记录“A1-only”（clear 停了，但 restore 没复现）；这仍是强证据，但不满足完整 A。

### 3.12 意外硬件副作用监测

每相位开始/结束记录：

- `dmesg --ctime` 尾部；grep `ACPI Error|ACPI BIOS Error|GPE storm|nobody cared|Machine Check|thermal|EC|Oops|BUG|Call Trace|irq 9`。
- `gpe6E`/`sci` 速率；PCH STS/EN；E16 STS/GEN；E4/E16 PADCFG/HOSTSW/PAD_OWN。
- `PADCFGLOCK/TX`、`REVID`、`PADBAR`、`MISCCFG`、`GPI_IS/IE` 是否变化。
- 系统响应：键盘/触摸板/显示/风扇/温度/电源键；rescue 下至少 `top`、`dmesg`。
- 任何异常 → 立即 P5 恢复/断电；不要用额外写“修复”。

---

## 4. 判读标准：A / B / C / D

### 4.1 决策树（每个样本/窗口）

```
if 采样间隙 >200ms 或 (gpe6F/gpe6E/sci 全静止 ≥500ms):
    C (sampling artifact)
elif pch_en_6f == 0 for ≥200ms:
    B (channel disabled / pause)
elif gen4 == 0 and gpe6F ≈ 0 and gpe6E >= 5/s and sci advancing and e16_sts == 0 \
        and rx == 1 and sts4 == 1:
    A (source stopped)
elif gen4 == 0 and gpe6F ≈ 0 and (rx == 0 or sts4 == 0):
    D (source changed; not attributable to GEN4)
elif gen4 == 0 and gpe6F ≈ 0 and e16_sts == 1:
    D (E16 active; second source)
elif gen4 == 0 and gpe6F >= 50% baseline:
    D (other source / write ineffective)
elif gen4 == 1 and gpe6F ≈ 0 and pch_en_6f == 1:
    D (unexpected quiet)
else:
    baseline / not applicable
```

### 4.2 判据表

| 类别 | 必须观察 | 不能观察 | 解释 | 动作 |
|---|---|---|---|---|
| **A（源停）** | `GEN4=0`；`PCH EN_6F=1`；`gpe6F` ≤1% baseline 连续 2×30 s；`gpe6E`≥5/s；`sci` 前进；`E16 STS=0/GEN=1`；`RX=1`/`STS4=1`；`PCH STS=0`（若 1 且无事件，记 A-with-note）；A2：restore 后 ≥50% baseline（§4.4） | `PCH EN=0`；`GEN4` 回 1；E16 变 0；其它位变化；`RX=0`/`STS4=0` | Tier 1 关源，Tier 2 通道仍开；源仍高但被 gate | 记录 A；进入 P5；完整 A 需 A2 |
| **B（通道关）** | `gpe6F` 静止，但 `PCH EN_6F=0`（≥200 ms，尤其 ≥5% 窗口）；或 EN 在无 GEN4 变化时 0/1 跳 | — | 静是通道/pause，不是 Tier 1 因果 | 窗口作废；等 EN=1 重试；持续则 abort |
| **C（采样伪影）** | `gpe6F`/`gpe6E`/`sci` 全静止 ≥500 ms；采样间隙 >200 ms；计数器读错误；时钟跳变；CSV 写失败 | — | 数据不可用 | 窗口作废；重复；>1 s abort |
| **D（其它）** | `GEN4=0` 但 `gpe6F` ≥50% baseline；写未生效/bit4 回 1；restore 后风暴不回来；E16/其它位变化；`RX=0`/`STS4=0`（源变）；PCH EN 异常变化；dmesg 错误/挂起 | — | 源不是 E4、写失败、第二源、源变或 confound | 立即 P5 恢复；停止；重新评估 |

### 4.3 阈值（pre-registered）

| 指标 | 阈值 |
|---|---|
| 风暴存在 | `gpe6F` ≥100/s **且** ≥3×`gpe6E`；P1 三个 30 s 窗口均满足 |
| baseline | P1 的 `gpe6F` 中位数（1 s bin）；记录 min/max |
| 静（A） | `gpe6F` 总 delta ≤1% baseline delta（E3b-3 即 ≤108/30 s ≈3.6/s），且无 1 s bin >5% baseline（≈18/s） |
| 恢复 A2 | 10 s 内 ≥50% baseline；30 s 内 ≥80% |
| PCH EN | A 要求 post-settle 100% 样本 =1；B 为 0 |
| E16 | `STS16=0`、`GEN16=1` 100%；违反即 abort |
| 活性 | `gpe6E` ≥5/s；`sci` 每 30 s ≥150（E3b-3 约 21/s） |
| 采样间隙 | ≤200 ms；>1 s abort |
| pause | channel ≥200 ms 或 global ≥500 ms 使 quiet 窗口作废；≥1 s 长 pause；观测 ≥5.5 s |

### 4.4 A1 / A2

- **A1（源停）：** `GEN4=0` → `gpe6F` 静，`PCH EN=1`，E16 完好；`RX=1`/`STS4=1` 说明
  源仍高但被 gate。回答“清 E4 enable 是否停止当前风暴”。
- **A2（可逆）：** restore `GEN4=1` → 风暴回来。回答“恢复是否重新制造风暴”。
- **A-with-note：** `GEN4=0`、`PCH EN=1`、`gpe6F=0` 60 s，但 `PCH STS=1`；记录为
  “源 gate 已关、PCH latch 未清”，不写 PCH STS；若出现任何 `gpe6F` 事件 → D。
- **完整 A = A1 + A2。** 只有 A1、没有 A2 → “A1-only；restore 未复现”，按 D 记录
  restore 部分；不要把它写成完整因果闭环。

### 4.5 用 E3b-3 数据校准判读

- E3b-3 baseline（360.8/s，`GEN4=1`，PCH 未采样）是“风暴存在”的 L1 样例。
- E3b-3 PCH 相位（`gpe6F=0`，`PCH EN=0`，`gpe6E`/`sci` +105）是 **B** 的 L1 样例；
  它不是 A，也不是 C（因为 gpe6E/sci 活着）。如果未来实验只截取这 5 s，会误判 A；
  本设计的 EN=1 + 30 s ×2 + pause 检测就是为此。
- E3b-3 baseline 末尾 0.151 s 三者全静止是**短全局停顿**（低于 500 ms 全局 pause 判据，
  不单独作废 30 s 窗口）；0.377 s 的未采样间隙不能判读。它们不否定 30 s 风暴，但说明
  必须连续采样。
- E3b-3 没有一次“`GEN4=0` 且 `gpe6F=0` 且 `PCH EN=1`”的观测；所以本地 A 仍未被证明。

### 4.6 不推荐 E16 mask（明确）

- E16 是控制，不是变量；本实验全程 `GEN16=1`，要求 `STS16=0`。
- 如果 E16 `STS=1`：停止实验，先定性 E16；**不要**把 E16 的 GEN 清 0 来“排除”。
- E16 mask 会改变系统状态、隐藏第二源、使 A/B 判读失效；它不是安全措施，是另一个
  未授权的实验。

---

## 5. 为什么 sibling 成功不是本地安全证明

### 5.1 四层区分（L2 sibling / L3 local）

| 层 | G83/HS vs G83/HR | 证据 | 等级 |
|---|---|---|---|
| 同寄存器值 | **是**：`STS=0x14`、`GEN=0x10010`、`PADCFG0` mask `0x00080100` | `awake-gpp-e4.json:14-16`；E3b-3 `run/e3b3.txt:53,60` | L1/L2 |
| 同机制 | **sibling 是**：level-high GPIO input → SCI，`_L6F` 漏 E4，2-tier 0x6F | sibling JSON/SSDT + 本地 DSDT `_L6F`/`GGPE` | L2 sibling / L3 local |
| 同板级网络 | **未证**：sibling 自己 `board_signal_identified:false`；无 boardview/continuity | `awake-gpp-e4.json:17`；F §2.1 | L3 |
| 同 BIOS 表 | **否/未证**：8.60 vs 8.90；DSDT `0x20230620` vs `0x20240103`；soimy `verify_machine()` 拒绝本机 | `gpp_e4_fix.py:33-47`；F §2.2 | L1（不同）/L3（表内容） |
| 同 macOS 行为 | **未证**：sibling Linux 7.2.15；本机实验 Linux 6.18.60；macOS 解释器未测 | sibling README/JSON；F §2.3 | L3 |

### 5.2 代码级差异（L1）

- sibling 是 **Linux configfs SSDT + systemd 服务**，不是 macOS SSDT；`verify_machine()`
  先拒绝本机；其 AML 内层 guard 只检查 `LPCB`/`GGPE`/`PADCFG0`，会通过本机静态值。
  **不要**绕过 Python guard 加载 sibling AML；那会把机器/BIOS/DSDT 检查全部跳过。
- sibling 用 `DWordAcc` 的 1-bit field `E4EN`；ACPI 解释器实际做 **32-bit RMW**，所以它
  同样会写 bit16。它的 Python 用完整 dword 比较 `before & ~MASK` / `before | MASK`
  （`gpp_e4_fix.py:129-131`），能在 sibling 上发现 E16 丢失；但这是 sibling 的 BIOS/EC，
  不是本地证明。`restore` 是 `OR 0x10`，不是完整 EN 快照（`:144-149`）。
- sibling 的 `awake_reversible_test` 是 **10 s** 窗口（`awake-gpp-e4.json:21-22`）；
  E3b-3 的 0x6F pause 约 5.5 s。10 s 窗口在本地会被 pause 严重污染；本设计用 30 s ×2。
- sibling 的 `gpe6e` 约 35/s，本地约 21/s；`gpe6f` 129/s vs 本地 360.8/s。速率是 OS
  dispatch 环，不是硬件频率；不能用 sibling 的数值预测本地，也不能用 sibling 的
  “129→0” 当作本地“360→0”的证明。
- sibling 的 s2idle 测试 `e4_enabled_after_resume:false` + 服务 reapply
  （`awake-gpp-e4.json:29-38`）只证明“服务能恢复/重放”，不证明 GEN 位跨 sleep 持久；
  本实验是 awake-only，不测这一点。

### 5.3 结论

sibling 成功最多证明“同寄存器值/同机制在另一台 G83/HS、BIOS 8.90、Linux 7.2.15 上
有效”（L2 sibling）。它**不**证明本机 GEN 可写、不被 SMM/EC 回写、E16 不被清、5.5 s
pause 不存在、macOS 会执行、或板级网络相同。**本地安全/因果必须由本地实验证明**；
sibling 只能作为正控制/机制合理性，不是安全证明。

---

## 6. 安全前提、风险、回滚

### 6.1 风险表

| 风险 | 可能性 | 影响 | 缓解 |
|---|---|---|---|
| 32-bit RMW 清 E16（RW1C） | 中/未知 | 高：第二个 enable 丢失 | T4a 全 dword 读回；E16 监控；失败即恢复/重启；不 mask E16 |
| 写被 SMM/锁忽略或回写 | 中 | 中：实验 D | 读回；不重复写；D 即停 |
| 5.5 s pause 假阳性 | 高 | 高：误判 A | EN=1 + 30 s×2 + pause 检测 + 连续采样 |
| 第二 0x6F 源（E16/其它） | 中 | 高：误判 A/D | P0 全源 sweep；E16 STS=0；D 即停 |
| 系统 hang/MCE | 低 | 高 | 看门狗；用户在场；断电/重启 |
| 恢复失败（bit4 仍 0） | 低 | 中：E4 GPE 暂时关闭 | 3 次重试；marker；断电；下次 boot 恢复 |
| 风暴恢复导致 SCI 过载 | 低 | 中 | 已知 360/s 可运行；>1000/s 则断电 |
| 丢失 wake/设备事件 | 低 | 中 | 短实验；restore；不睡眠；用户接受 |
| 数据损坏/丢失 | 低 | 低 | 两份副本；`fsync`；SHA256；不写 ESP/系统盘 |
| 误用 sibling AML | 低 | 高 | 明令禁止；只用本地审计脚本 |

### 6.2 回滚

1. **正常回滚：** P5 `write32(cur | 0x10)`；读回 bit4=1、bit16=1、其它位=cur；30 s 风暴
   回来；P6 最终对比原状态。
2. **异常回滚：** `finally`/信号处理调同一 restore；看门狗 5 s 无 heartbeat 兜底。
3. **恢复失败：** 3 次；marker + `sync` + 断电；下次 boot P0 检查/恢复；不 mask E16/PCH。
4. **最终兜底：** MMIO 是 volatile；冷/热重启应由固件重新初始化 `GEN4=1`。下次 boot
   必须验证；若固件保留 0，用 `restore-gen4.py` 恢复，或接受“E4 GPE 关闭”的状态并
   安排后续；不得把它当作已完成的修复。
5. **不改任何持久介质：** 不写 EFI/ESP/SSDT/ACPI/BIOS/EC/NVRAM；只写诊断输出目录。

### 6.3 Stop conditions（任一即停）

- `PADCFGLOCK` bit4=1 / `HOSTSW` bit4=1 / `PAD_OWN` 非 0 / `GPI_IS` 或 `GPI_IE` bit4=1。
- `REVID=0xFFFFFFFF` / `PADBAR` 不符 / `MISCCFG` 含 0xC / INT34C5 不覆盖。
- E16 `STS=1` 或 `GEN=0`；E4 `RX=0` 或 `STS4=0`。
- `PCH EN=0` 持续 >30 s 不恢复；quiet 窗口 3 次因 pause 作废。
- 写读回 bit4 仍 1；bit16=0；其它位变化；`0xFFFFFFFF`。
- `gpe6F` 在 `GEN4=0` 后仍 ≥50% baseline（D）。
- dmesg ACPI Error/MCE/Oops；系统 hang/无响应。
- 用户要求停止；测试窗口超时；电源/姿态变化。

---

## 7. 当前证据是否足够：设计 GO，执行 NO-GO

### 7.1 够用来设计的部分（L1/L2）

- E3b-3 给出了真实的 360.8/s baseline、20.8/s `gpe6E`、380.9/s SCI、E4/E16 寄存器状态、
  `PADCFGLOCK/TX`、`MISCCFG`、25-pad sweep、PCH 直接读、5.5 s pause。这些足以确定：
  - 目标地址/bit（`0xFD6A016C` bit4）；
  - 需要 E16/PCH/SCI/gpe6E 四个控制；
  - 30 s ×2 + EN=1 + pause 检测的判读；
  - 原状态保存/读回/回滚的字段。
- DSDT `_L6F`/`GGPE`/`CAGS`/`ISME` 与 sibling 代码给出了 2-tier 机制和写路径的 L2/L3
  依据。

### 7.2 不够用来执行的部分（NO-GO 的具体阻塞）

按重要性排序：

1. **本地 GEN 写语义/T4a 未证明（主阻塞）。** 没有本地 no-op 写/readback；不知道
   `GPI_GPE_EN` 是否 RW、是否有 RW1C 位、是否被 SMM/固件锁。32-bit RMW 必然写 bit16；
   如果 bit16 是 RW1C，清 bit4 的同时会清 E16。sibling 的完整 dword 读回是 sibling-only，
   不是本地证明。**在 T4a 通过前，实验不能满足“只改 E4、保留 E16/其它位”。**
2. **5.5 s pause 机制/分布未闭合（第二阻塞）。** E3b-3 只观测到一次 ≥5.5 s 的
   `PCH EN=0` pause；不知道频率、上界、是否与 `_L6F` 长 dispatch 有关。若 pause 可能
   >30 s，30 s 窗口也会假 A；若 pause 频繁，quiet 窗口会被反复作废。需要一次 ≥10 min
   的只读连续采样（PCH EN + gpe6F/gpe6E/sci）来量化。
3. **0x6F 源清单未闭合（第三阻塞）。** E4 只是 dword0/13 个已扫组内唯一
   `STS&GEN=1`；5 个组跳过、dword1–3 未读、E16 `GEN=1`、`P0L6..P3L6` 共享 0x6F。
   如果第二源存在，GEN4=0 不会停风暴，实验会得 D；更糟的是若第二源恰好在窗口内停，
   会假 A。需要同 boot 的只读全 GPE sweep + PCH 关联。
4. **恢复路径未演练。** 恢复失败时 bit4 可能保持 0 直到重启；需要用户授权重启/断电、
   独立 `restore-gen4.py`、看门狗、下次 boot 检查。当前备份只有 `OC/`，没有完整
   ESP/USB test ESP/回滚演练（F §2.3/§5.2；G 的 R0–R3 结论同样是“C 可恢复性未验证”）；
   本实验不改 ESP，但“寄存器恢复失败”仍是状态风险。
5. **授权/环境未满足。** 需要 root Linux rescue boot、`/dev/mem` O_RDWR、
   `iomem=relaxed`、无 lockdown、用户在场、书面授权。Phase 5 是只读；本文件不授权。

### 7.3 判定

| 路线 | 判定 | 条件 |
|---|---|---|
| **本设计（写文件）** | **GO** | 只写设计文件；无硬件写 |
| **只读 pause/源清单调查** | **条件 GO** | 单独授权一次 Linux boot；只读；§3.2 门 |
| **T4a no-op 写** | **NO-GO now** | 需单独书面授权；只在只读调查通过后 |
| **GEN4 clear/restore（本因果实验）** | **NO-GO now** | 需 T4a 通过 + pause 调查 + 源清单 + 回滚演练 + 书面授权 |
| **B1 / macOS 精准修复** | **NO-GO（不变）** | F §5.2 的 1–13 未满足；本实验不改变 |
| **C 基线** | **GO（继续）** | 唯一可部署；代价未证明为零 |

### 7.4 什么会改变判定

- **T4a 通过**：no-op 32-bit 写读回完全一致，E16=1，风暴继续；且只读调查显示 30 s
  EN=1 窗口可稳定获得；且全源 sweep 无第二活源；且有书面授权/回滚演练 → 可把
  “GEN4 clear/restore”从 NO-GO 改为“可请求单次授权”。
- **T4a 失败**：任何位变化/E16 丢失/写被忽略 → 停止；不要尝试 GEN0；重新设计（可能
  需要 byte-write 或 ACPI 侧方案，另审）。
- **pause 调查显示 >30 s 或高频 pause**：30 s 窗口不可靠；改为更长窗口/不同判据，或
  放弃 Linux 侧因果实验。
- **全源 sweep 发现第二活源**：先定性/处理第二源；GEN4-only 实验会 D。
- **用户接受 C、不需要因果证明**：不需要任何实验；C 继续。

---

## 8. 未来授权建议（明确、分阶段）

### 8.1 建议

**现在不要授权任何写。** 推荐顺序：

1. **Step 1（只读，单独授权）：** 一次 Linux rescue boot，运行已审计的只读探针 +
   **连续 10 min** 的 `gpe6F`/`gpe6E`/`sci`/PCH EN/STS 采样（20 Hz，无间隙）；同 boot
   做全 GPE sweep（所有声明组/dword，不只 dword0）、E16 复核、`PADCFGLOCK/TX`、consumer、
   `MISCCFG`、SANV。输出：pause 分布、baseline 速率、源清单、写权限/锁状态。
2. **Step 2（写，单独授权）：** 仅当 Step 1 通过，授权 **T4a no-op 32-bit 写**；读回
   全 dword 一致、E16=1、风暴继续。T4a 失败即停止；不进入 Step 3。**Step 1 的只读
   boot 不能当作 Step 3 的 baseline；Step 3 必须在自己的 boot 内重测 P1。**
3. **Step 3（写，单独授权）：** 仅当 Step 2 通过，授权**一次** baseline → GEN4=0 →
   restore 循环；同 boot；按 §3/§4 执行；最多一次；不重复 toggle。
4. **Step 4（仅设计，不执行）：** 若 Step 3 得 A，更新 macOS 精准修复设计；B1 仍按
   F §5.2 的 1–13 逐项关门，不因本实验放宽。

**不要打包授权。** T4a 和 GEN0 必须是两个独立决定；T4a 的结果必须人工复核后再决定
是否进入 GEN0。**不要**授权 E16 mask、PCH 0x6F mask、CAGS、B1、SSDT/EFI/ACPI/BIOS/EC
改动、test ESP。

### 8.2 授权前 checklist

- [ ] 用户已读本设计，接受“T4a 可能清 E16、需重启恢复”的风险。
- [ ] Step 1 只读调查完成：pause 分布、全源 sweep、E16、锁/权限。
- [ ] Step 1 显示 30 s EN=1 无 pause 窗口可稳定获得；否则重新设计。
- [ ] T4a 单独授权；no-op 读回全 dword 一致、E16=1、风暴继续。
- [ ] `restore-gen4.py` + 看门狗已写好并做 `--plan-only` 演练。
- [ ] 原状态两份副本已保存/回读/SHA256。
- [ ] 用户在场；AC、开盖、无 sleep/hotplug/网络；测试窗口约定。
- [ ] 书面授权：地址 `0xFD6A016C` bit4、写值、时间窗口、重启/断电责任。
- [ ] Stop conditions（§6.3）已同意。
- [ ] 明确：本实验不是 B1、不是修复、不改变 C；B1 仍 NO-GO。

### 8.3 一句话建议

**如果用户的目标只是“有一台能用的机器”，保持 C，不做本实验。** 如果用户要 causal
closure/未来精准修复，**先只读、再 T4a、最后单次 GEN4**；在当前证据下，**GEN4 执行
仍为 NO-GO**，唯一可以现在推进的是只读 pause/源清单调查。

---

## 9. 引用与证据等级

### 9.1 本地 E3b-3 raw

| 文件/位置 | 用途 | 等级 |
|---|---|---|
| `phase5/raw-data/e3b3-<BOOT_ID>-.../run/samples/sample-baseline.csv:2,600` | baseline 首末；360.805/s；`gpe6E`/`sci` | L1 |
| `.../run/samples/sample-pch.csv:2,101` | PCH 5 s；`EN=0`；`gpe6F=0`；`gpe6E`/`sci` +105 | L1 |
| `.../run/e3b3.txt:63,67,68` | baseline/PCH summary；ACPICA 解释 | L1/L3 |
| `.../run/e3b3.json:/target,/e16,/controls,/pch/summary,/safety` | 寄存器/锁/E16/写计数 | L1 |
| `.../PIN-IDENTITY.md:10-22,31-37,41-46` | E4/E16 身份/电平/锁 | L1/L2 |
| `.../fingerprint/samples/sample-fingerprint.csv:2,301` | 15 s 指纹相位 363.297/s | L1 |
| `phase5/PHASE5-BRIEF.md:15-24,26-41,47-49,60` | 数据归属/陷阱/5 s pause | L1/L2 |
| `phase4/F-redteam.md:45-64,103-134,215-262,370-409,552-560` | B1 门/四层/设计缺陷/NO-GO | L1-L3 |
| `phase4/00-STAGE0-FINAL.md:9-14,37-40` | C 基线/S0ix/代价未零 | L1/L2 |
| `phase4/PHASE4-REPORT.md:16-28,34-38` | C 代价/ sibling 非本地修复/只读 boot | L1/L2 |
| `phase5/G-recovery-rollback-plan.md:0-20` | C/ESP 恢复 R0–R3；本实验不改 ESP | L1/L2 |

### 9.2 DSDT / sibling

| 文件/位置 | 用途 | 等级 |
|---|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10097-10106` | `GPCL[14]` base/offset | L1 |
| `.../DSDT.dsl:10431-10464` | `GGPE` 2-tier | L1/L2 |
| `.../DSDT.dsl:10791-10818` | `CAGS` W1C（本实验不用） | L1 |
| `.../DSDT.dsl:10820-10848` | `ISME` STS&GEN | L1 |
| `.../DSDT.dsl:28729-28770` | `_L6F` 不处理 E4；NotSerialized | L1 |
| `phase4/sources/soimy-.../validation/awake-gpp-e4.json:4-17,19-28,29-38` | sibling 值/129→0→130.55/s2idle | L1/L2 |
| `.../acpi/SSDT-GPPE4.dsl:9-21,36-51` | `E4EN` bit4；DWordAcc；guard | L1 |
| `.../fix/gpp_e4_fix.py:33-47,129-131,144-149` | 机器 guard/完整 dword 比较/OR restore | L1 |
| `.../README.md:13,89-103` | GPE6E=EC；GPP_E4 repair；服务只拥有 bit4 | L1/L2 |

### 9.3 外部来源

- `https://github.com/soimy/dynabook-g83hs-acpi-fix`（访问 2026-11-28；commit `60c2af9`）：
  README、`validation/awake-gpp-e4.json`、`acpi/SSDT-GPPE4.dsl`、`fix/gpp_e4_fix.py`。
- `https://github.com/kdjsf049/dynabook-gpe6f-fix`（G83/HU 8.60 ~300/s；派生自 A1）。
- 本文件没有执行以上仓库的任何脚本/AML/安装器；只做静态阅读。

---

*End of E. 设计稿；未执行；C 仍是唯一可部署基线；B1 仍为 NO-GO；不推荐 E16 mask。*
