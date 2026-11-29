# 未决问题（Phase 9 / Agent F 汇总）

> 只读整理。优先级按“会影响安全/部署/结论”的程度，不按学术兴趣。
> 标签：**O** observed / **D** derived / **I** inferred / **U** unknown / **NE** not executed。
> 相关细节与哈希见 `bios-crossmodel.md`、`bios-artifacts.csv`、`inventory.csv`。

## 0. 优先级总览

| 优先级 | 问题 | 当前状态 | 为什么现在重要 |
|---|---|---|---|
| **P0-1** | E16 的未来行为与物理 net | `GEN16=1`、`STS16=0`、edge；无 AML consumer；无候选分析 | B1/Layer 2a 只清 E4；E16 一次 edge 就可能成为第二个 0x6F 风暴源；“STS=0” 不是安全 |
| **P0-2** | 本机 GEN 写语义、live 持久性、S0ix resume 重写 | Phase 8 Layer 1 `E4RS=0x00` + 整 dword 读回；Layer 2a 67 s resume 无风暴；但 oracle 缓存、PCH EN/STS 未直读 | 单机短窗口成功不等于部署安全；resume 后 GEN 是否仍为 0、SMM 是否重锁未知 |
| **P0-3** | 可启动、哈希可验证的 C 回滚介质 | 无“可启动且等于 C”的介质；SD 是 pre-C；本地备份只有 `OC/`；无 USB test ESP/演练 | 所有写实验/移植的前置；失败时不能保证回到 C |
| **P0-4** | PCH `GPE0_EN/STS 0x6F` 原始值与 5.5 s 暂停机制 | 5 s 窗口 `STS bit7=1`、`EN bit7=0` 100/100；5.499 s 冻结；M1/M2 未闭合；日志写 SD 是混杂 | 只看 `gpe6F` 停会把 “通道被关” 误判为 “mask 生效”；影响所有实验判据 |
| **P1-1** | E4/E16 的板级 net | 无 boardview/FFC/continuity；D1–D9 全 L3；观测等价类 | 根因命名、pad 重配置、未来 orphan 预防；不影响“已知 E4 可 mask”但影响通用修复 |
| **P1-2** | BIOS 8.90/8.70 的实际 ACPI/GPIO 变化 | 无 8.90 SPI/ACPI；updater CAB 不透明；兄弟 8.90 仍受影响 | 决定 “升级 BIOS 是否是修复/缓解”；也是唯一可能不写寄存器的官方路径 |
| **P1-3** | 兄弟机原始数据与独立复现 | soimy 是单作者自报；只有摘要 JSON，无 raw `gpe6F`/dmesg；0 star/fork | 决定 129→0 的机制证据强度；决定能否把 GEN0 当作“已证机制” |
| **P1-4** | 跨 SKU presence/absence 对比（触摸/指纹/LTE/智能卡） | 无第二台同板族机器；候选无法升级/排除 | 唯一能低成本打破物理 net 观测等价类的路径（不拆机） |
| **P1-5** | macOS/AppleACPIPlatform 的 `_INI`/resume/AML 语义 | Layer 1/2a 单机执行成功；但 Apple 调用点、live GEN、长期 resume 未证 | 决定 Layer 1/2a 是否可在其他 G83/HR 复制；也决定 `_INI` 方案的可移植性 |
| **P2-1** | C 的真实成本 | SD 非唤醒未归因；TB4 hotplug/wake、Wi-Fi/WWAN wake、sleep power、Wi-Fi stability 未测 | C 是唯一可部署基线；成本未知会影响用户选择与“是否值得 B1” |
| **P2-2** | Windows 下 0x6F 是否自动使能/是否有独立 consumer | 无 Windows install/trace；ACPI/INF 层无 324 consumer | 影响 “这是固件缺陷而非 OS 差异” 的适用范围；也影响其他用户 |
| **P2-3** | EC 5.20 → 5.30 是否改变 E4 板级信号 | 8.90 `InternalName` 推断 EC 5.30；无 EC 行为数据 | 8.90 若只改 EC 也可能改变风暴；不要把 ACPI 未变误判为“没修” |
| **P2-4** | S3/ hibernation 与 S0ix 的差异 | 只测 S0ix/Deep Idle；无 S3；`hibernatemode 3` 但 59 s 测试非 hibernate | wake loss/持久性结论不能从 S0ix 外推到 S3 |
| **P2-5** | Layer 2a 长期稳定性 | 1×30 s + 1×67 s resume + 10 min/386 点；无长时 soak | “无风暴”是短窗口；长期睡眠/唤醒/热插拔未测 |
| **P3-1** | `PAD_OWN` 宽度、`MISCCFG` vs `GPIO_CFG.DW2`、第三个 direct group | `PAD_OWN` 2-bit（Vol2）vs nibble stride；`MISCCFG=2/3/4`、`GEI2=5` 跨 boot；`GPIO_CFG` 未读 | 不影响 E4/E16 结论，但影响 “路由表是否完全闭合” 的完整性 |
| **P3-2** | 精确 BGA ball 坐标 / 完整 NF 表 | Intel `631119-001-GPIO.xlsx` 未公开可下载；只有封装/信号名 | 不能替代 boardview；对 net 命名帮助有限 |
| **P3-3** | BIOS Guard/CAB 的合法解包 | 无密钥/工具；静态不可行 | 技术/法律成本高；优先拿已装 8.90 的 ACPI/SPI，而不是解密 |

---

## P0-1. E16 的未来行为与物理 net

**问题：** `GPP_E_16`（GPIO 336 / pin 242 / `ISH_GP_7`）当前
`PADCFG0=0x02080100`（GPIO input、single edge、SCI、`RXSTATE=0`）、
`GEN16=1`、`STS16=0`、ACPI mode（`HOSTSW_OWN.bit16=0`；`PAD_OWN=0` host domain）、无 AML consumer。一次 rising edge 会把 sticky
`GPI_GPE_STS.bit16` 锁存，并持续把共享 0x6F 拉高；`_L6F/AL6F` 没有 E16 分支。
**为什么重要：** 所有 B1/Layer 2/Layer 2a 方案只清 E4；E16 是第二个“armed but
unasserted”源。`STS16=0` 只说明 “这次 boot 还没 edge”，不是安全。若 E16 未来
assert，Layer 2a 的 “无风暴” 可能失效；mask E16 又会掩盖证据、且不知道它控制什么。
**当前证据：** `phase5/C-gpio-routing-audit.md:15-38,164-205,330-470`；
`phase5/PHASE5-REPORT.md` Q4；`README.md` §5。
**闭合需要：** 同 boot 读 E16 `PADCFG0/1/2`、`PAD_OWN`、`HOSTSW_OWN`、`PADCFGLOCK`；
确认 `ISH_GP_7` 是否只是 mux 名；设备交互矩阵（若有）；跨 SKU 对比；至少书面风险接受。
**风险：** 不闭合就必须把 E16 写进所有部署限制；不能声称 “只清 E4 就安全”。

## P0-2. 本机 GEN 写语义、live 持久性、S0ix resume 重写

**问题：** Phase 8 Layer 1 在测试机执行 `_INI` + `E4G0`，`E4RS=0x00`，
整 dword 读回等于 `old & 0xFFFFFFEF`；Layer 2a 恢复 OEM `_L6F` 后 67 s resume
无风暴。但 `_STA` oracle 是枚举时缓存，**没有 live 读 `GPI_GPE_EN.bit4`**；
PCH `GPE0_EN/STS` 未直读；SMM 是否重锁/部分写、32-bit RMW 是否原子、其他位是否
被改写，都未在 resume 后逐次验证。
**为什么重要：** “写成功” 与 “持续有效” 是两件事；S0ix resume 可能重写 GEN；
若 resume 后 bit4 回 1，风暴会回来。Layer 2a 的 67 s 只是一次窗口。
**当前证据：** `evidence/phase8/LAYER1-RESULT.md`、`LAYER2A-RESULT.md`；
`phase5/PHASE5-REPORT.md` Q6/Q7；`DECISION-MATRIX.md` G4/G5/G10。
**闭合需要：** 独立 live 读路径（AML readback + 用户态可见 oracle 不能证明实时）；
多次 boot/resume 采样；Linux T4a no-op → GEN4=0 → restore；或 macOS 侧在同一 boot
用第二个 SSDT 读回；记录 `PADCFGLOCK/TX`、SMM 行为。
**风险：** 不闭合不能把 “单机成功” 写成 “通用修复”；不能去掉 C 的兜底。

## P0-3. 可启动、哈希可验证的 C 回滚介质

**问题：** 没有 “可启动且等于 C” 的介质：SD 上是 pre-C（`92ce1a52…`），本地 C
备份只有 `OC/`、没有 `EFI/BOOT/BOOTx64.efi`，内盘 ESP 当前不能只读挂载，
没有 USB test ESP，没有回滚演练。C 可恢复性最高 R1-。
**为什么重要：** 所有后续实验（T4a、Layer 1/2/3、GEN0）的前置；失败时若不能回到 C，
现场可能回到 pre-C（风暴回来）。它零寄存器风险，是最高价值的单一动作。
**当前证据：** `phase5/PHASE5-REPORT.md` Q8/Q9；`phase5/G-recovery-rollback-plan.md`；
`DECISION-MATRIX.md` G8/G9。
**闭合需要：** 完整 C ESP（`OC/` + `EFI/BOOT/BOOTx64.efi`）双介质、哈希清单、
USB test ESP、一次 “从 USB 启动 → 验证 config 哈希/无 `_L6F`/无风暴 → 回内盘” 演练、
NVRAM/boot-order 快照、书面 pass/fail。
**风险：** 未闭合前任何内部 ESP 写都是 NO-GO。

## P0-4. PCH `GPE0_EN/STS 0x6F` 原始值与 5.5 s 暂停机制

**问题：** E3b-3 的 5 s PCH 窗口 `STS bit7=1`、`EN bit7=0` 100/100；
`gpe6F` 冻结 5.499 s；期间 E4 `rx=1`、`sts4=1`、`gen4=1` 不变。两个机制都活着：
M1（`kacpid_wq` 单线程派发延迟）与 M2（GPE runtime enable reference 降到 0）。
E3b-3 CSV 没存 sysfs flags；**日志写在 SD 上，而 SD reader 在 RP08，其 `_PRW`
经 `GGPE` fallback 正好落到 0x6F**——测量介质本身可能是 “关掉 0x6F” 的人。
**为什么重要：** 只看 `gpe6F` 停止会把 M2/M1 暂停误判成 “mask 生效”；所有
GEN0/T4a 判据都要求 **community `GEN4=0` 且 PCH `EN7=1`**，否则无法区分。
**当前证据：** `phase5/PHASE5-REPORT.md` Q2；`phase5/B-gpe-pause-analysis.md`；
`phase5/DECISION-MATRIX.md` G3。
**闭合需要：** 一次重新设计的只读 run：同 boot 记录 `gpe6F` flags、dmesg/journal、
PCH `EN/STS`、community `EN4`、`rtsx` runtime PM；日志写 tmpfs/内盘，不写 SD；
可选 1–2 kHz burst。不要再用 20 Hz + 写 SD 的旧设计。
**风险：** 不闭合会污染所有 “mask 有效” 的结论；也会让 Layer 2a 的 no-storm 归因不纯。

## P1-1. E4/E16 的板级 net

**问题：** E4 是 level-high GPIO input→SCI，stable high；D1–D9 候选（触摸屏 detect、
指纹 FFC sideband、智能卡 detect、SATA strap、board strap、NC、摄像头、LTE、TB4
retimer）都预测同一个可观测状态。没有 boardview/FFC pinout/continuity/同 SKU 对比。
E16 连候选分析都没有。
**为什么重要：** 根因命名、pad 重配置、未来 orphan 预防；不影响 “已知 E4 可 mask”
的短期修复，但影响通用修复与“为什么只有这个 SKU”的解释。
**当前证据：** `phase5/D-physical-net-review.md:10-41,202-379`；
`phase5/CANDIDATE-TABLE.md`；`phase3/B3-schematic-boardview.md`；`phase3/C3-sibling-configs.md`。
**闭合需要：** boardview/主板照片/万用表 continuity；FFC pinout；同 SKU 有/无
触摸/指纹/LTE 的 E4 读数；CN5390/CN2170 population。
**风险：** 继续采样不会收敛；不要把 “不能排除” 升级为候选。

## P1-2. BIOS 8.90/8.70 的实际 ACPI/GPIO 变化

**问题：** 8.90 updater 的 CAB 不透明；没有 8.90 DSDT/SSDT/SPI dump；release notes
无 GPIO/GPE/ACPI/SCI。G83/HS 8.90 仍受影响，说明 8.90 不是通用修复；但 G83/HR 8.90
的 `_L6F`/GNVS/pad 值仍未测。
**为什么重要：** 如果 8.90 改了 `_L6F` 或 GNVS，可能是不写寄存器的官方缓解；
如果没改，升级只会增加风险。它也是唯一可能“合法、可复现”的官方路径。
**当前证据：** `phase3/E3-bios-init.md:52-75,246-269,555-592`；
`agents/F2-bios-root-cause.md:141-278,647-700`。
**闭合需要：** 已装 8.90 的同型 G83/HR 只读 SPI dump 或 `BIOS_Package` 残留；
`acpidump` + `iasl -d`；按 `bios-crossmodel.md` §3.7 的六条判据；不要刷 BIOS。
**风险：** 不要把 “8.90 兄弟仍受影响” 外推为 “G83/HR 8.90 一定也受影响”；
也不要说 “8.90 会修”。

## P1-3. 兄弟机原始数据与独立复现

**问题：** soimy 仓库是单作者、2026-11-15 创建、0 star/0 fork/0 issue；实机证据是
摘要 JSON，不是 raw `gpe6F`/dmesg；没有第三方复现。它的 `verify_machine()` 拒绝
G83/HR、8.60、DSDT `0x20230620`；AML 内层 guard 却会在本机静态值上通过。
**为什么重要：** 129.29→0→130.55 是 “GEN 可写、可停风暴” 的最强公开证据；但只有
L2（自报+可复核 JSON），不是独立 L1。移植前必须知道 guard 分裂与 sleep ordering race。
**当前证据：** `phase4/B-soimy-audit.md:19-37,144-175,545-634`；
`phase4/C-compat-matrix.md:20-42,211-247`。
**闭合需要：** 对方提供 raw counter/dmesg/AML 反汇编/同 boot flags；第三方复现；
或本机一次受控 Linux T4a（需单独授权）。
**风险：** 不要把 “兄弟成功” 当 “本机可移植”；不要绕过 Python guard 载入裸 AML。

## P1-4. 跨 SKU presence/absence 对比

**问题：** 没有第二台同板族机器；无法比较触摸/非触摸、指纹/非指纹、LTE/非 LTE、
智能卡/非智能卡的 E4 电平。
**为什么重要：** 这是不拆机、不买 boardview 就能把 D1/D2/D3/D8 从 L3 升级/排除的
唯一低成本路径；也能判断 E4 是 “共同 strap/NC” 还是 “某选件”。
**当前证据：** `phase3/C3-sibling-configs.md:54-57`；`phase5/D-physical-net-review.md:441-462`。
**闭合需要：** 第二台 G83/HR/HS/HU/HV 或 GCX83/P；只读 E3b 脚本 + `TPLT/FPTT/WBBR`
+ E4 值；同 SKU 有/无模块对比。
**风险：** 兄弟机不同 BIOS/PCB revision；结果只能作 L2/L3，不能当同一块板。

## P1-5. macOS/AppleACPIPlatform 的 `_INI`/resume/AML 语义

**问题：** Phase 8 Layer 1 的 `_INI` 在测试机执行；但 AppleACPIPlatform 的具体调用点、
`AcpiUpdateAllGpes()` 与 `_PRW` 的顺序、resume 是否重写 GEN，仍是 L3。Layer 1
“成功” 只证明 SSDT 加载 + guard + 读回；效力证明要靠 Layer 2a，而 Layer 2a 只有
一次 67 s。
**为什么重要：** 决定 Layer 1/2a 是否能复制到另一台 G83/HR；也决定 `_INI` 是否是
可靠的 “GPE 使能前 mask” 时机。
**当前证据：** `evidence/phase8/*`；`research/architecture/F-macos-layered-design-v2.md`；
`phase5/PHASE5-REPORT.md` Q7。
**闭合需要：** 多次 boot/resume、live readback、不同 macOS 版本、另一台同型机；
记录 AppleACPIPlatform 版本/调用顺序（若可得）。
**风险：** 不要把 “单机一次” 写成 “macOS 通用”。

## P2-1. C 的真实成本

**问题：** C（`_L6F→XL6F` + RP03/04/05/08 `_PRW→XPRW`）零风暴、可逆，但
TB4/USB4 hotplug & wake、Wi-Fi/WWAN wake、sleep power、Wi-Fi stability 未测；
SD insert 不唤醒未归因于 C（缺 `_PRW` 恢复对照）。
**为什么重要：** C 是唯一可部署基线；成本未知会影响用户选择，也会影响 “是否值得
冒险做 B1”。`_L6F` 是社区 TB hotplug 路径，`L6FHPME` 被禁用。
**当前证据：** `phase3/PHASE3-REPORT.md` §7b；`phase4/PHASE4-REPORT.md` §1；
`DECISION-MATRIX.md` G11。
**闭合需要：** RP08 `_PRW` 恢复/关闭 C 的对照 + 同睡眠/SD 插入；TB4 hotplug/wake；
Wi-Fi/WWAN wake；sleep power；Wi-Fi stability。
**风险：** 不要写 “C 成本为零”；只能说 “未观察到明显损失”。

## P2-2. Windows 下 0x6F 是否自动使能/是否有独立 consumer

**问题：** 没有 Windows install/trace。公开 INF/ACPI 层没有 324 consumer；GPE 0x6F
handler 是 OEM AML，不是 Windows 驱动。Windows 是否 auto-enable 0x6F、是否继承同一
orphan，未测。
**为什么重要：** 影响 “这是固件缺陷而非 OS 差异” 的适用范围；也影响其他 Windows
用户的报告。当前 Linux + macOS 双 OS 已支持 “固件” 结论，但 Windows 仍是空白。
**当前证据：** `phase3/D3-windows-drivers.md:22-49,80-140`。
**闭合需要：** 一次 Windows 安装/`acpidump`/`!gpe`/GPIO trace；或用户提供
`powercfg /sleepstudy`/`acpidump`。非本任务授权范围。
**风险：** 不要把 “没有 Windows 驱动” 写成 “Windows 不会风暴”。

## P2-3. EC 5.20 → 5.30 是否改变 E4 板级信号

**问题：** 8.60 `InternalName` 后缀 `08600520`、8.90 `08900530`，推断 EC 5.20/5.30；
没有 EC 行为数据。8.90 即使 ACPI 未变，EC 也可能改变 E4 的板级驱动/上拉。
**为什么重要：** 解释 8.90 是否可能 “间接” 改变风暴；也解释 G83/HS 8.90 仍受影响
但速率 129/s（EC/OS 差异）。
**当前证据：** `phase3/E3-bios-init.md:138-150,226-227`；`phase4/C-compat-matrix.md:102`。
**闭合需要：** 读 SMBIOS Type 221 `EC FW Version`；8.90 机器的 EC 行为；
若可得，EC 更新日志。不要刷 EC。
**风险：** 不要把 “疑似 EC 5.30” 当事实；不要把 EC 变更当 ACPI 修复。

## P2-4. S3 / hibernation 与 S0ix 的差异

**问题：** 只测 S0ix `Deep Idle`/`S0ixStandby`；`hibernatemode 3` 但 59 s 测试
不是 hibernate；无 S3。兄弟也只测 s2idle，明确 `s3_power_comparison_performed=false`。
**为什么重要：** wake loss、GEN 持久性、C 成本不能从 S0ix 外推到 S3；
如果用户启用 S3/hibernate，结论可能不同。
**当前证据：** `phase3/PHASE3-REPORT.md` §7b；`phase4/C-compat-matrix.md:147-150`。
**闭合需要：** 若硬件支持 S3，单独授权的 S3 测试；否则明确 “仅 S0ix”。
**风险：** 不要把 “S0ix 无风暴” 写成 “S3 无风暴”。

## P2-5. Layer 2a 长期稳定性

**问题：** 1×30 s（Layer 1）+ 1×67 s（Layer 2a）resume + 10 min/386 点；
无长时 soak、无重复 sleep/wake、无 TB4/Wi-Fi 热插拔。
**为什么重要：** “无风暴” 是短窗口；长期 resume 可能重写 GEN 或触发 E16。
**当前证据：** `evidence/phase8/LAYER2A-RESULT.md`；`README.md` §11。
**闭合需要：** 多日/多次 sleep-wake、不同电源状态、热插拔；记录 live GEN/E16。
**风险：** 不要把 “10 分钟” 当长期稳定。

## P3-1. `PAD_OWN` 宽度、`MISCCFG` vs `GPIO_CFG.DW2`、第三个 direct group

**问题：** Intel TGL-LP Vol2 说 `PAD_OWN` 2 bit/pad；Linux `PADOWN_BITS=4` 是
nibble stride。本机 `MISCCFG.GPE0_DW0/1/2=2/3/4`；`GEI=[2,3,5]` 来自另一个 boot 的
PNVA；PMC `GPIO_CFG.DW2` 未读。`GEI2=5` 不是 LP GPP_S（`GPCL[5]=0x006C0000` 17 pads；
GPP_S 是 `GPCL[6]=0x006D0000` 8 pads）。
**为什么重要：** 不影响 E4/E16（group 14 不在任何 direct 集合），但影响 “路由表
完全闭合” 的完整性；也是早期报告互相矛盾的来源。
**当前证据：** `phase5/PHASE5-REPORT.md` Q3；`phase5/C-gpio-routing-audit.md:36-38,119-205`；
`phase3/F3-intel-pinmap.md:566-572`。
**闭合需要：** 同 boot 读 `GEI/GED` + `GPIO_CFG.DW2`；记录 `PAD_OWN 0x40/44/48`
与宽度解释。
**风险：** 低；不要把它升级为 “路由危机”。

## P3-2. 精确 BGA ball 坐标 / 完整 NF 表

**问题：** Intel Vol1 §16.1 指向 `631119-001-GPIO.xlsx`；公开页面未直接提供，
构造 URL 403。没有精确 ball 网格坐标/完整 NF 表。
**为什么重要：** 不能替代 boardview；对 net 命名帮助有限，但对 “同一 ball 是否
可复用为 GPIO/strap” 有参考。
**当前证据：** `phase3/F3-intel-pinmap.md:89-94`。
**闭合需要：** 官方渠道获取 xlsx 或板级 ballmap；不要买/绕过访问控制。
**风险：** 低；不是当前阻塞。

## P3-3. BIOS Guard/CAB 的合法解包

**问题：** CAB 熵 8.0、无标准容器/固件签名；updater 无 `CryptDecrypt`/`BCrypt*`；
无厂商密钥/签名工具；`candidate_15mb.bin` 是失败变换。
**为什么重要：** 如果能合法解包，可直接比较 8.60/8.90 的 GPIO 表/`_L6F`；但技术/
法律成本高，且已有更便宜的 “已装 8.90 只读 ACPI/SPI” 路径。
**当前证据：** `phase3/E3-bios-init.md:185-218`；`agents/F2-bios-root-cause.md:172-190,271-278`。
**闭合需要：** 厂商授权/合法镜像；否则不做。**不建议**继续 15 MB 变换/Ghidra。
**风险：** 高（法律/时间）；优先级低于 P1-2。

---

## 最少的“下一步”集合（如果只能做三件事）

1. **P0-3**：做可启动、哈希可验证的 C 备份 + USB test ESP + 回滚演练（零寄存器风险）。
2. **P1-2**：向 soimy/其他 G83/HS 8.90 用户要 **ACPI hash/短 excerpt + E4/E16 寄存器**，
   不要求完整表/BIOS；回答 “8.90 是否改 `_L6F`/GNVS”。
3. **P0-1/P0-2**：在任何进一步写之前，补 E16 表征 + live GEN/resume 读回；否则保持
   “单机 Layer 2a，不推广” 的表述。

> 不建议的下一步：再采一次 20 Hz 样、刷 8.90、解密 CAB、买 boardview、直接移植
> soimy 安装器、旧 `SSDT-G83-GEN0.dsl`。
