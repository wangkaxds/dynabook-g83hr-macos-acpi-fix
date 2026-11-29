# G — 独立红队审计：GPE 0x6F 根因假设

> 审计对象：`E2E3_SUMMARY.md` 的结论与 E3B 当前假设。
> 方法：先读原始 E2/E3（`<SD_VOLUME>/gpe-diag/e2e3-20261128-082059`，SHA256SUMS 34/34 已验证），再读本地 DSDT/SSDT/FACP 与 Linux 源码；形成独立判断后才看 `E3B-INVESTIGATION/01-EVIDENCE-INVENTORY.md`、`11-NEXT-ACTION.md`（当时 `agents/` 无其他报告）。全程只读，未写寄存器、未改 EFI/ACPI/BIOS、未重启。

## 结论（先给）

- **机制层成立（Level 2）**：GPE 0x6F 是 2-tier 共享 GPIO GPE；`_L6F → AL6F` 只覆盖 4 个 `_PRW` pad；E3 全表扫描中唯一 `STS=1 & GEN=1 & 非 direct` 的 pad 是 `GPP_E_4`；`AL6F` 只对这 4 个 pad 调 `CAGS`，而 `CAGS` 只清 STS（`DSDT.dsl:10791`），根本不碰 `GPP_E_4` → 电平可一直重申 SCI。352/s 与 ACPICA 异步电平 GPE 循环一致，不是“太快/太慢”的反证。
- **寄存器坐标**：FACP 的 GPE0 block 是 SystemIO `0x1860`、长度 `0x20`（`FACP-1.dsl:39,45`），STS=`0x1860..0x186F`、EN=`0x1870..0x187F`；GPE 0x6F = `0x186D` bit7 / `0x187D` bit7。GPIO 侧 STS=`0xFD6A014C`、GEN=`0xFD6A016C`。
- **pad 身份层未成立（Level 3）**：`GPP_E_4` 的板级网络没有证据。`SATA_DEVSLP_0` 只是 pinctrl 的默认功能名；GNVS `GPDI/GFPI/GBTI`（`0x465..0x479`）未读。它可能是触摸板/指纹/蓝牙 IRQ，也可能是未使用的 SATA DEVSLP 或 strap。
- **原结论有两处必须纠正**：
  1. `EN[0x6F]=0 → 未使能` 是 ACPICA dispatch 窗口的伪像；计数在涨就证明 GPE 已使能。
  2. E2 拔卡只排除“卡状态/卡检测”，不排除读卡器控制器的 GPE enable 引用；B/C 起始分别 5 s / 9 s 的软件禁用就是读卡器驱动与 0x6F 耦合的直接证据。
- **修复产物过期**：`Sources/ACPI/SSDT-G83-GEN0.dsl` 仍清 `PSW2`（E3 已证 `PSW2` STS/GEN=0），按现状安装对当前风暴无效。`FIX-DESIGN-GPE-0X6F.md:59` 也仍写 `GEN0(PSW2)`；`11-NEXT-ACTION.md:29` 已要求改为 `GEN0(0x000E0004)`，但产物未更新。

## 逐条审计

| # | 主张 | 攻击 | 证据 | 判定 |
|---|---|---|---|---|
| 1 | E2 用 A/B/C 稳态 352.4/s 排除 SD 读卡器 | 拔卡只移除卡介质与卡检测；读卡器 PCIe 控制器仍供电，`_PRW` 仍指向 0x6F；B/C 首窗并非纯“过渡” | `B-removed/summary.txt` 首 10 s 183.47/s，`C-returned` 17.21/s；`samples.csv` 首 5/9 个采样点 flags=`STS disabled`（对应 4/8 个零 delta），随后变 `STS enabled`；`PSW2`（GPP_F_4）STS=0/GEN=0 | **弱化（措辞）**；结论仍成立，但更强证据是 E3 的 `PSW2=0`，不是 E2 的速率 |
| 2 | 唯一 0x6F 候选是 GPP_E_4（STS=1, GEN=1） | 候选判据是启发式：`STS&GEN & 非 direct`，并未证明该 pad 的 GPE 号就是 0x6F；`GGPE` 对**所有**非 direct pad 都返回 0x6F | `tools/gpe_e3_probe.py:516-521`；`DSDT.dsl:10431` `GGPE` 的 `Return (0x6F)` 兜底；Intel 500 系 PCH 的 1-tier/2-tier GPIO GPE 方案；`e3.json` 三相同候选 | **成立（有保留）**：它是唯一“正在断言且已使能”的非 direct pad；但“pad→0x6F”是 2-tier 共享 GPE 推断，不是直接观测 |
| 3 | `STS@0xFD6A014C=0x14`，`GEN@0xFD6A016C=0x10010` | GPIO 编号/社区/组/偏移错；0xFD6A0000 在 LPCB ACPI 区外；可能读到未映射页或镜像 | GPCL group14 = `{0x6A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x14C, 0x140}`（`DSDT.dsl:10099`）；`ISME` 明确 `STSX 32, Offset(0x20), GENX 32`（`DSDT.dsl:10820`），即 GEN=STS+0x20 是固件自己的算法；`GPI0._CRS` 的 `CML4 = LPCB+0x6A0000`（`DSDT.dsl:22289`）；pinctrl 的 GPP_E 正是 community 4 | **成立**；`0xFFFFFFFF` 是另一条 strict-devmem 读取路径的产物，不是 E3 的 mmap 读数。仍建议读 community `REVID` 复核 BAR |
| 4 | `CPRT=0`；`AL6F` 8 个 pad 全 `ISME=0`；`_L6F` 空转 | CPRT 偏移读错；`AL6F` 未被调用；`_L6F` 被别的 SSDT 覆盖 | 我按 DSDT `Field(SANV)` 逐字段重算：`CPRT=0x18C`、`P3WK=0xBE`、`P0WK=0x101` 等与探针完全一致；GNVS `PSWP=0x95B`、`PSW2=0x961` 也与探针一致；全表只有 DSDT 一个 `_L6F`，`AL6F` 只在 SSDT-5 | **成立**；注意 A/B/C 的 E3 JSON 除 label/time 外完全相同，是同一静态观测重复 3 次，不是 3 次独立验证 |
| 5 | 根因：未处理的 GPP_E_4 GPIO GPE 电平风暴 | `GPP_E_4` 的物理身份未知；`SATA_DEVSLP_0` 只是默认名；0x6F 与该 pad 的硬件 OR 关系未直接观测 | `pinctrl-tigerlake.c` 的 `PINCTRL_PIN(230, "SATA_DEVSLP_0")` 与 `INTEL_GPP(3, 226, 250, 320)`；GNVS `GFPS/GFPI/GBTK/GBTI/GPDI` 在 `0x465..0x479`（`DSDT.dsl:1055-1060`），E3 未读；触摸板 `_CRS` 用 `GNUM(GPDI)`（`DSDT.dsl:63569`），指纹用 `GFPI`（`64990`），蓝牙用 `GBTI/GBTK`（`56045`） | **机制成立 / 身份弱化**。可写到 Level 2：“某个已使能的非 direct pad 在断言，handler 不覆盖”；不能写 Level 1：“SATA DEVSLP 就是源” |
| 6 | `EN[0x6F]=0 → 未使能`（E2E3 摘要） | 采样落在 `acpi_ev_gpe_dispatch` 派发前的 disable 窗口；计数增长本身证明 `(STS&EN)` 在检测时为 1 | Linux `drivers/acpi/sysfs.c` `counter_show`：`EN`=`ENABLE_SET`，`STS`=`STATUS_SET`，`enabled/disabled`=软件 `enable_for_run`；`evgpe.c` 的 `acpi_ev_gpe_dispatch` 先 `ACPI_GPE_DISABLE`；`samples.csv` 偶发 `EN STS enabled` | **证伪**。不要再把“EN=0”当作“固件使能、OS 未使能”的证据；修复方向是 pad 的 GEN，不是 GPE0 EN |
| 7 | 352.4/s 稳定 = 电平风暴的硬件速率 | 电平风暴应被 CPU/AML 吞吐限制，速率不应如此稳；也可能是 352 Hz 真实周期信号 | `evgpe.c`：dispatch 禁用 → 异步执行 `_L6F` → `acpi_ev_finish_gpe` 清 level status 并条件重使能；每次约 2.84 ms，正好是 workqueue 往返；CSV 每秒 delta 350–354；macOS 侧 300–345/s（旧证据） | **弱化**：电平风暴仍成立，但 352/s 是 OS 调度环的速率，不能用来证明“352 Hz 硬件信号”，也不能用来反证风暴 |
| 8 | `GPIO 324 = GPP_E_4`；pinctrl 不导出 324 | 把 Linux pinctrl pin 号与 GPIO offset 混为一谈 | 驱动：GPP_E base pin 226、GPIO base 320；`324 = 320+4`，`pin 230 = 226+4`；`pinmux-pins` 列的是 **pin 230**，`gpioinfo` 列的才是 **offset 324** | **映射成立**；“pinctrl 只有 277 pad、找不到 324”是命名空间错误，不是映射错误 |
| 9 | `GEN0(0x000E0004)` 修复安全有效 | pad 身份未知 → 可能关掉触摸板/指纹/蓝牙唤醒；固件可能在 S3/重启后重写 GEN；现有 SSDT 仍清 PSW2；地址在 LPCB 区外 | `SSDT-G83-GEN0.dsl` 的 `GEN0` 用 `GADR(group,5)+dword*4+0x20` 做 RMW，只清目标位（保留 bit16，正确），但调用的是 `\_SB.GEN0 (\PSW2)`；E3 `GEN=0x00010010`（bit4+bit16）；`0xFD6A016C` 在 GPI0 `_CRS` 内、LPCB ACPI 区外 | **未知/弱化**。RMW 逻辑对，目标 pad 过期；在 GNVS 未确认前不能安装，且需 readback/rollback/bit16 保留/清 pad STS |
| 10 | `compare_A_vs_C.txt` 与 A vs B 完全相同 = 复制/数据问题 | 文件 SHA 相同、标题写 “A vs B” | 我重算：A/B/C 的 `e3.json` 除 `label`/`time` 外**逐字段完全相同**；`gpe_e3_compare.py:75` 在未给 `--label-a/--label-b` 时默认打印 “A vs B” | **证伪（良性）**：不是复制，是三次快照相同 + 默认标签；数据完整性无问题，但“三阶段独立”不成立 |

## 最强替代假设

**H1（最优先）：`GPP_E_4` 是某个板级设备的 IRQ/wake pad，不是 SATA DEVSLP。**
`SATA_DEVSLP_0` 只是该 pad 的默认 native 功能；GPP_E 组同时承载 SPI1（指纹）、SATA DEVSLP、ISH、DP 等。GNVS 里正好有 `GPDI`（触摸板 IRQ）、`GFPI`（指纹 IRQ）、`GBTI/GBTK`（蓝牙）四个 pad 值，E3 一个都没读。若 `GPDI`、`GFPI` 或 `GBTI` 等于 `0x090E0004`，则风暴源是触摸板/指纹/蓝牙把 level 线拉死；`GEN0(GPP_E_4)` 只是把该设备的唤醒 GPE 关掉，属于抑制，不是修设备。

**H2：`GPP_E_4` 是未使用的 SATA DEVSLP pad，被固件留在高电平且 GEN=1。**
若 GNVS 四个 pad 都不是 `0x090E0004`，且 PADCFG0 显示 native SATA DEVSLP/输出或高阻，则这是“固件给无用 pad 开了 GPE”的配置 bug，`GEN0` 风险低。

**H3：真正的 0x6F 源不是 `GPP_E_4`。**
`GPP_E_4` 的 STS=1 可能只是输出/上拉造成的静态锁存，而 0x6F 由非 GPIO 源或 direct GPE 触发。若同时高频采样 GPE0_STS 0x6F 与 pad 的 `PADCFG0.GPIORXSTATE`，发现 pad 电平不变而 GPE0 仍在跳、或 pad 电平与 GPE 不同步，则 H3 成立。

**区分证据**：GNVS `0x465..0x479` 一次只读窗口即可把 H1 与 H2 分开；PADCFG0 的 PMODE/输入方向把“设备拉线”与“输出/悬空”分开；高频相关采样把“同一 pad”与“别的源”分开。

## 5 个可区分的只读测试

1. **读 GNVS `0x465..0x479`**（当前 boot 的 `GNVS` base 必须重新推导，不要复用绝对地址）：取 `GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI`，逐个与 `0x090E0004`（或 `0x000E0004`）比较。若 `GPDI=0x090E0004` → 触摸板；`GFPI` → 指纹；`GBTI/GBTK` → 蓝牙；全不匹配 → 倾向 H2。只读，无需拔卡/重启。
2. **按正确命名空间读 pin 230 / GPIO 324**：`/sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins` 找 **pin 230**（不是 324），`pinconf-pins` 看 pull/mode；`gpioinfo` 找 **line 324**，`gpioget` 读电平；看 consumer 是否被 i2c-hid/spi/蓝牙驱动占用。只读。
3. **读 `GPP_E_4` 的 PADCFG0/PADCFG1**（community `0xFD6A0000` + PADBAR + pad 偏移；或直接 `pinconf-pins` pin 230）：解码 PMODE（0=GPIO，非 0=native）、`GPIOTXDIS/RXDIS`、`GPIORXSTATE`、`GPIROUTSCI`、`TERM`。这能区分“输入被设备拉死”“输出/悬空固定高”“native SATA DEVSLP”。只读。
4. **高频相关采样（1–2 s，≥10 kHz）**：同时读 GPE0_STS 0x6F（I/O `0x186D` bit7）、GPE0_EN 0x6F（`0x187D` bit7）、GPIO GPE STS `0xFD6A014C` bit4、`PADCFG0.GPIORXSTATE`，并记录 `gpe6F` 计数。若 pad 电平恒定高、GPE0 STS 被清后又立刻置位 → 电平风暴；若 pad 电平以 352 Hz 翻转 → H3/真实周期信号；若 pad 恒定而 GPE0 仍在跳 → 源不是该 pad。只读（`/dev/port` 读 I/O，`/dev/mem` mmap 只读）。
5. **地址与路径复核**：读 community `REVID`（`0xFD6A0000`，期望不是 `0xFFFFFFFF`）；`dmesg | grep -i pinctrl` 确认 INT34C5 绑定；`GPHD`/`GPI0._HID` 确认不是 PNP0C02；再读 `GPI_IS/GPI_IE`（`0xFD6A010C`/`0xFD6A012C` bit4）看 GPIO IRQ 路径是否也在断言。只读。

> 唯一的因果判决实验是清 `GEN` bit4（`0xFD6A016C`，RMW 保留 bit16），加对照与回滚；这属于写寄存器，**未获授权，不应在本轮执行**。

## 即使主假设成立，仍然不确定的事

- `GPP_E_4` 的板级网络（SATA DEVSLP / 触摸板 / 指纹 / 蓝牙 / strap）与电气原因（悬空、输出固定高、设备拉死、真实周期信号）。
- 0x6F 是否只由该 pad 驱动：2-tier 聚合是固件/硬件推断，未直接观测“清该 pad 的 STS 后 0x6F 立即消失”。
- `GEN` bit4 是谁使能的：Linux pinctrl 只用 GPI_IS/GPI_IE（0x100/0x120），不写 GPE_EN；因此更像固件（BIOS）置位，但未证明；S3/重启是否重写也未证明。
- macOS 侧：现有 `GGPE 0x6F→0x69` 与 `_L6F→XL6F` 补丁会改变路由；Linux 的 0x6F 机制不能直接外推到 macOS，GEN0 的效果需单独实验。
- 修复的功能影响：若 pad 是设备唤醒源，清 GEN 会丢该设备的 S3 唤醒；若只是 SATA DEVSLP/strap，风险低。清 GEN 不改 PADCFG/PMODE，故不直接影响 native 功能，但会影响 wake。
- 352/s 的精确环机制（workqueue 延迟 vs 硬件节流）与 macOS 300–345/s 的差异；速率不是硬件频率证据。
- E2 的排除范围：只排除卡状态；读卡器控制器的 GPE enable 引用与 B/C 首窗的 5/9 s 禁用原因仍未定位。
- `0xFFFFFFFF` strict-devmem 读数与 E3 mmap 读数为何不同；`REVID` 未读前，GPIO BAR 的有效性仍是“高置信推断”。

## 交叉核对与引用链

- `E3B-INVESTIGATION/01-EVIDENCE-INVENTORY.md` 的 GPIO 映射与我的独立推导一致（GPP_E、pin 230、GPIO 324、`SATA_DEVSLP_0`），且已正确标注“默认名不是板级网络”。它不是循环证据，因为它直接引用了 `pinctrl-tigerlake.c`。
- **过期引用**：`MERGE-GPE-AUDIT.md` 仍把 `PSW2/RTS522A` 称为“最强候选”；E2/E3 已证 `PSW2` STS/GEN=0。后续报告若继续引用 PSW2，属于过期结论。
- **过期产物**：`FIX-DESIGN-GPE-0X6F.md:59` 与 `Sources/ACPI/SSDT-G83-GEN0.dsl` 仍清 `PSW2`；`11-NEXT-ACTION.md:29` 已要求改 `0x000E0004`。在产物更新前，任何人安装该 SSDT 都只会清一个已经为 0 的位，风暴不变。
- **良性误报**：`compare_A_vs_C.txt` 与 `compare_A_vs_B.txt` SHA 相同，不是复制/篡改；A/B/C 的 `e3.json` 静态字段完全相同，`gpe_e3_compare.py` 未给 label 时默认打印 “A vs B”。但这说明 E3 的“三阶段”只是同一静态观测重复，不能当作三次独立验证。
- **小数据质量缺陷**：`gpe_sampler.py:198` 的 `start_local` 实际是采样**结束**时间（`bc.log` 的 `PHASE_B_DONE 08:13:54` 与 B 的 08:13:49 结束时间吻合）；`bin_rates` 的 10 s 桶实际只覆盖 9 个间隔，窗口 delta 之和（约 38 040）小于总 delta（42 259），但总速率 352.06/s 与逐秒 delta 350–354 仍支持“稳态 352/s”。这些不影响主结论，但引用时不要用窗口表做精确积分。

## 底线

- 当前可辩护的表述是：**“GPE 0x6F 是共享 2-tier GPIO GPE；唯一同时 STS=1、GEN=1 且不在 AL6F 覆盖内的 pad 是 GPP_E_4；`_L6F` 不清它，因此形成电平风暴。”** 这是 Level 2。
- **不能**表述为：“已证明是 SATA DEVSLP/读卡器/触摸板”，或“EN=0 说明未使能”，或“352/s 是硬件频率”。这些是 Level 3 或已被证伪。
- 下一步优先级：GNVS `0x465..0x479`（H1 vs H2）→ PADCFG0/pin 230（输入 vs 输出/native）→ 高频 GPE0/pad 相关采样（同一源 vs 别的源）。在这三步完成前，不要安装任何 `GEN0` 产物，也不要把 `GPP_E_4` 写成 Level 1 根因。
