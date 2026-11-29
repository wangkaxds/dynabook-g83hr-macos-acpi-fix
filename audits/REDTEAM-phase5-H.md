# H — Phase 5 独立红队（只读）

> **只读声明**：本报告没有打开 `/dev/mem`/`/dev/port`，没有读写任何寄存器，没有改 EFI/config/SSDT/ACPI/BIOS/EC/NVRAM，没有重启/进入 Linux，没有创建 test ESP，没有执行任何候选修复代码。只做了本地文件读取、已有 raw data 的算术复核、DSDT/源码只读阅读。**唯一写入是本文件。**
>
> **审计时点**：2026-11-28。`phase5/` 现有 `PHASE5-BRIEF.md`、`raw-data/`、`A-data-audit.md`、`D-physical-net-review.md`、`E-causal-experiment-design.md`、`G-recovery-rollback-plan.md`。**`B-gpe-pause-analysis.md`、`C-gpio-routing-audit.md`、`F-macos-layered-design-v2.md` 尚未落盘**；本报告不能审计这三份不存在的文件，只能审计 brief、E3b-3 raw、A/D/E/G、phase3/4 和 agent 报告中的对应内容。后续若 B/C/F 落盘，应按 §7 的验收表复核。
>
> **证据等级**：**L1** 直接观测（raw 行/字节/哈希/官方字段）；**L2** 多源高置信（raw + 源码/规范/已核文档）；**L3** 机制推断（给出反证方法）；**L4** 已排除/应拒绝的表述。
>
> **总原则**：不因为 A/D/E/G 写得更细就降低安全标准；不把“不能排除”升级为候选；不把 sibling/文档/脚本解读当作本机证明。

---

## 0. 结论（先看这里）

**C 仍是唯一可部署基线。B1a/b/c、Layer 1/2/3、任何 GEN0/CAGS 写、任何内部 ESP 变更：NO-GO。B1d（保持 C）：GO。** 这不是沿用旧结论，而是本次独立复核后的结论；A/D/E/G 的新数据没有打开任何一道写门，反而增加了两个具体假阳性源和一个 E16 潜在风暴源。

**最重要的 8 条新/未闭合缺陷：**

1. **20 Hz 采样不能证明“持续高”。** 599/599 `RX=1` 是 30 s 内 599 个**采样瞬间**，不是连续时间；`gpe6F` 360.8/s 意味每个 50 ms 样本约 18 个事件（周期 2.77 ms）。一个高占空比的 ~363 Hz 脉冲串同样会得到 599/599。A 的 §5.2 把它记为 L1 观测（正确），但 `PIN-IDENTITY:16,50` 和 brief 的“持续高”把它升级成 DC 电平（L3/L4）。项目内部对采样率自相矛盾：I3 说 20 Hz 足够，D 说需 ≥1 kHz，04 说需 ≥2 kHz。
2. **PCH pause 是 0x6F 通道门控，不是 E4 信号停止；E 的“2.377 s 间隙/1 s 全局停顿”是算术错误。** 实际 gap 是 **0.377 s**，`gpe6E`/`sci` 该间隙 +21（约 55.7/s，是 burst，不是停顿）；5.5 s pause 几乎全在 baseline 尾部 + PCH 相位，且 `RX=1`、`STS4=1`、`GEN4=1` 100/100。A 的 Q2/E 的 §1.3.1 已正确指出；E 的 §1.3.4/§3.4 的“2.377 s/1 s 全局停顿”必须删掉。
3. **正式指纹 run 没有 marker，和 VOID 一样不能自证按压。** A Q1 已指出；D 仍说“削弱”，E 仍说“风暴不依赖按压”。正确的说法是：**该 15 s 窗口未标记，按压假设未被测试（inconclusive），不是 negative correlation。**
4. **E16 是潜在的单边沿风暴源，不是“safe”。** E16 `GEN16=1`、`STS16=0`、`RXEVCFG=edge`、`PADCFG1=0x3C`（TERM=0，无 pull）、`HOSTSW` bit16=0、`_L6F/AL6F` 不处理它。**edge + sticky `GPI_GPE_STS` + GEN=1 + 无 handler = 在 0x6F 使能时一次边沿即可锁存并持续驱动 0x6F**；`STS=0` 只说明“这次 boot 还没边沿”。C 抑制了它；B1a/Layer 2 没有。
5. **`usb_candidate_bound=true` 是脚本逻辑假象。** 脚本 779 行对**设备级** `usb_candidates` 做 `any(driver)`；`3-7` 的 driver 是通用 `usb`，接口 `3-7:1.0` 是 `driver=null`，`lsusb -t` 是 `Driver=[none]`。A §9/D §1.3 已正确纠正；brief 不应再把它写成“指纹驱动已绑定/可用”。
6. **`pinmux`/`gpioinfo` 的 UNCLAIMED 只证明“采样时无 Linux pinctrl/gpiolib consumer”。** `pinctrl-...-pins.txt:232` 同一行还写着 `[LOCKED tx, ACPI]`——这是 ACPI 持有的**正证据**；`gpioinfo` 在本次 run 根本不存在（`run/e3b3.txt:25`），`debugfs-gpio.txt` 只有 gpiochip 头。`PIN-IDENTITY:46` 的“没有任何代码清除其状态”是 L4 过度结论。
7. **Layer 1 无法被认证为“保留完整 C”。** F（macOS layered design v2）未落盘；唯一可审的是 phase4 D 的 Layer 1：SSDT 只 `External (\_SB.GEN0)`（D:521），**没有定义 GEN0、没有 readback**；在 C 下 `gpe6F` 本来就是 0，所以 `_INI` 的 CAGS/GEN0 效果在当前 boot 不可观测。安全性意图（不加 `_L6F`）是对的，但实现不可部署；任何 `_L6F`/config #21 漂移都会重新使能共享 0x6F。
8. **G 的 boot-failure 覆盖是“计划完整、能力为零”。** G 的 R-01..R-09/R-15 **未 PASS**（多数 FAIL；R-05 未演练），R-10 **partial**，R-11/R-12/R-14 **待签署/建立**，R-13 由本文件执行：完整 C ESP 不存在（只有 OC，无 `EFI/BOOT`）、内部 ESP 不能只读挂载、没有 USB test ESP、没有 D1–D8 演练、NVRAM 隔离未验证。G 的路径 A–H 和 D1–D8 写得足够好，但**没有执行**；当前 C 可恢复性最高 R1-，不是 R2/R3。任何内部 ESP 写 NO-GO。

**次重要但必须纠正的：**

9. **`PIN-IDENTITY:21-22` 把 GPIO community 的 `GPI_GPE_STS/EN` bit4 与 PCH `GPE0_STS/EN` 0x6F bit7 混为一谈。** 原始：`sts=0x14`、`en=0x10010`（0xFD6A014C/16C，child）；PCH：`pch_en_6f=0`（0x187D bit7，100/100），`pch_sts_6f=1`（0x186D bit7）。A Q3 已抓；brief §2 分开写，但 `PIN-IDENTITY` 没有。
10. **MISCCFG `dw2=4` vs DSDT `GEI=[2,3,5]` 是跨 boot 的未解一致性问题，不是同一 boot 的“矛盾”。** E3b-3 `MISCCFG=0x0E0432FB` 解出 2/3/4；`GEI` 来自 E3b-2（不同 boot，`raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt:41`）；E3b-3 `SANV: SKIP`（`run/e3b3.txt:23,57`），没有同 boot GEI。E 的 P0 却硬要求 `dw2=4`（E:258），把一个未解问题变成硬门；C（GPIO routing）未落盘，`GPIO_CFG`（PMC+0x1920）未读。E4 group 0xC 不在 {2,3,4} 也不在 {2,3,5}，所以 E4→0x6F 的 tier-2 结论对两个集合都成立；但“完整硬件路由 L1”不成立。
11. **sibling 证据本身是 L2 自报，不是 L1。** B-soimy 已指出 `validation/awake-gpp-e4.json` 没有原始 `gpe6F` 计数、dmesg、acpidump、`_L6F` 反汇编或编译 AML；它是作者自报摘要。E §1.6 已正确标注。`same_register_state_as_published_sibling:true` 只是与常量 `0x14/0x10010` 的比较（脚本 1444–1461），不是与 sibling 的 DSDT/BIOS/板级网络比较。
12. **`mmap`/`pread`/`dd` 是一次访问方式交叉校验，不是三个独立硬件源。** A Q6/§10 已完整纠正；宽度对照（8/16/32-bit）因 `devmem` applet 缺失未执行（`run/e3b3.txt:42-47`）；`0xFFFFFFFF` 手动读仍无原始命令/地址/boot。
13. **`SATA_DEVSLP_0` / `ISH_GP_7` 是 Intel/Linux 原生复用名，不是板级网络/实际用途。** A §11.4、D §1.1/§3.5、F3:10/156/177/633 已正确；`PIN-IDENTITY:41` 的“板级功能名”和 `J3:235`/`phase4/D:275` 的“E16 = ISH_GP_7”仍是 L4 措辞。E4 `PMODE=0`、TXDIS=1、输入；E16 `PMODE=0`、edge、输入；native 功能都未选中。
14. **`gpe6F` 360.8/s 是 OS 派发环速率，不是硬件信号频率。** 04:69、D:164、A:296 已指出；`PIN-IDENTITY:45` 的“352–363/s 风暴”容易被读成物理频率。速率差异（sibling 129/s vs 本机 352–363/s）本身证明它依赖 OS/workqueue。

### 0.1 反例表（counterexamples）

| # | 被审计的主张 | 反例/替代解释 | 证据 |
|---:|---|---|---|
| C1 | “599/599 RX=1 ⇒ E4 一直高（DC）” | 一个 ~363 Hz、低脉冲窄于 50 ms 的脉冲串可能被 50 ms 采样漏掉（尤其低占空比/与采样同步时），同样得到 599/599；18 events/sample，周期 2.77 ms | `run/e3b3.txt:62-63`；A §5.2:244；本报告 Q19 |
| C2 | “PCH 5 s pause ⇒ E4 信号停止” | 同 100 样本 `RX=1`、`STS4=1`、`GEN4=1`、`pch_sts_6f=1`；只有 `pch_en_6f=0` | `sample-pch.csv:2-101`；`run/e3b3.txt:67`；A Q2/E §1.3.1 |
| C3 | “pinmux UNCLAIMED ⇒ 无 firmware/hardware consumer” | 同一 `pins` 行写 `[LOCKED tx, ACPI]`；`gpioinfo` 不存在；ACPI 持有是正证据 | `pinmux:233`；`pins:232`；`run/e3b3.txt:25`；A §11.4 |
| C4 | “`usb_candidate_bound=true` ⇒ 指纹功能驱动已绑定” | 设备级 driver 是通用 `usb`；接口 `3-7:1.0` 是 `driver=null`；`lsusb -t` `Driver=[none]` | 脚本 779；`run/e3b3.json:4425,4439,1216-1220,943`；A §9 |
| C5 | “E16 STS=0 ⇒ E16 safe” | edge + sticky `GPI_GPE_STS` + `GEN16=1` + `_L6F/AL6F` 不处理 = 一次边沿即可锁存并持续驱动 0x6F | `run/e3b3.txt:53,54`；`DSDT:28729-28735`；`SSDT-5:2905-2946`；本报告 Q20 |
| C6 | “sibling 129→0 ⇒ 本机 B1 有效” | sibling 是 8.90/`0x20240103`/Linux/自报 JSON；本机 8.60/`0x20230620`/macOS；verify_machine 拒绝 | B-soimy:25,30,587-595；E §1.6；`run/e3b3.txt:70` |
| C7 | “Layer 1 SSDT 保留 C” | SSDT 只 `External(\_SB.GEN0)`，没有定义/readback；C 下 `gpe6F=0` 效果不可观测；`_L6F` 漂移会重新使能 0x6F | `phase4/D:512-572`；D:521；G R-01..R-09 |
| C8 | “备份存在 ⇒ C 可回滚” | stable 只有 `OC/`，无 `EFI/BOOT`；内部 ESP 不可只读挂载；无 USB test/演练；完整 ESP 是 pre-C | G §0.1-0.5/§3.9；G R-01..R-09 |
| C9 | “5 s precise-mask 观察 = 因果” | 无 mask 时已有 ≥5.5 s 的 0x6F pause；5 s 窗口会把 B 误判成 A | A §5.6/§5.7；E §0.2/§1.3；本报告 E-2 |
| C10 | “MISCCFG dw2=4 是正确/硬门” | `GEI=[2,3,5]` 来自另一 boot；`GPIO_CFG` 未读；4 vs 5 未解；E4 对两个集合都是 tier-2 | A §16:683；F3:416-424；`run/e3b3.txt:47,50`；E:258 |

---

## 1. 审计范围与数据完整性

### 1.1 Phase 5 文件状态

| 文件 | 状态 | 本报告处理 |
|---|---|---|
| `PHASE5-BRIEF.md` | 存在 | 审计其 §2 主张与 §3 更正是否与 raw 一致 |
| `raw-data/e3b3-<BOOT_ID>-.../` | 存在；66 条主清单 | 复核关键行/算术；不重新生成 raw 哈希 |
| `A-data-audit.md` | 存在 | 审计 Q1–Q18；接受大部分；补 Q19–Q22 |
| `B-gpe-pause-analysis.md` | **不存在** | 不能审计；A/E 的 pause 分析替代但不等于 B |
| `C-gpio-routing-audit.md` | **不存在** | 不能审计；MISCCFG/GEI/GPIO_CFG 的完整路由仍缺 |
| `D-physical-net-review.md` | 存在 | 审计候选表；接受“全部 L3、无升级”；指出 WBDI/按压措辞 |
| `E-causal-experiment-design.md` | 存在 | 审计设计；接受假阳性控制方向；指出 2.377 s/全局停顿、SD 写 confounder、MISCCFG 硬门 |
| `F-macos-layered-design-v2.md` | **不存在** | **不能审计 Layer 1/2/3 的 Phase 5 版本**；只能审 phase4 D |
| `G-recovery-rollback-plan.md` | 存在 | 审计恢复/回滚；接受“计划完整、能力为零”；指出 R0/R1- 术语 |

### 1.2 数据完整性

- 我复跑了 `shasum -a 256 -c SHA256SUMS.txt`、`run/SHA256SUMS`、`fingerprint/SHA256SUMS`、`plan/SHA256SUMS`：**全部 OK**（主清单 66/66；`run` 44/44；`fingerprint` 3/3；VOID 3/3；`plan` 2/2）。`run/acpi/acpi-tables.sha256` 的 8 条 `dynamic/SSDT12…19` 路径在扁平化后不可解析，但哈希逐条相同（A §2.2 已解释）。**数据本身没有损坏。**
- `boot_id=<BOOT_ID>`；脚本 `faf81fd7…`；DSDT `b97a49fa…`；4 个 JSON 的 boot_id/script/DSDT 一致（A §3）。
- `PIN-IDENTITY.md` 是**派生人读摘要**，不是脚本产物；mtime 23:45:58，晚于 run 23:35:36（A §3.2/§11.3）。它的表格值大多与 raw 一致，但 §“意义”有 L4 措辞。**不要把它当 raw evidence。**
- `capture/*` 是 23:41:54 的**补充采集**，不在 `run/SHA256SUMS`（44 条）内；只能作旁证（A §11.3）。
- `capture/pins-E4-E16-neighborhood.txt` 是 0 字节（空串哈希），零信息；`run/capture` 只有 `usb-06cb_00d4.txt`；`gpioinfo`/`devmem` 在 tools 中不存在（`run/e3b3.txt:25`）。
- **正式 fingerprint run（23:56:47）与 VOID（23:53:07）同一 boot，均 15.0 s/300 样本，均无 marker 列/JSON 字段。** A §7.2/Q1 已指出；这是本次审计的**最强限制项**之一。

---

## 2. 对 A（data audit）的审计

A 是本次最扎实的数据审计；Q1–Q18 基本成立。以下只列**接受**与**需要补的**。

### 2.1 接受的关键结论

| A 项 | 结论 | 本报告判定 |
|---|---|---|
| A §0/§2 | 66/66 哈希、SD↔工作区 67/67 逐字节相同 | **接受（L1）** |
| A §3 | 单 boot、时间线/uptime 互校 ≤5 ms | **接受（L1）** |
| A §5.2 | baseline 599/29.994 s，360.805/s；`gpe6E` 20.838/s；`sci` 380.943/s | **接受（L1）** |
| A §5.3 | PCH 100/4.972 s；`gpe6F` Δ0；`gpe6E`/`sci` +105（21.118/s）；`pch_en_byte=0x62`；`pch_sts_byte=0x80` | **接受（L1）** |
| A §5.5 | 599/100/300 是循环语义，不是丢样 | **接受（L1）** |
| A §5.6 | 跨阶段 309.6/s、237.5/s，风暴不恒定 | **接受（L1）；这是 E 的 P2 设计必须引用的关键数据** |
| A §5.7/Q2 | `gpe6F` 最后一次推进在 23:35:31.671，之后冻结；PCH EN=0；不是“风暴自行停止” | **接受（L1+L2）** |
| A §7 | VOID 是人工标签，不是机器字段；两运行统计等价 | **接受（L1）** |
| A §8 | 10 s recheck Δ3632 无 raw 文件，只能作 DSH context | **接受（L1）** |
| A §9/Q4 | `usb_candidate_bound=true` 是设备级 `usb` 驱动；接口 `3-7:1.0` 无驱动 | **接受（L1）** |
| A §10/Q6 | mmap/pread/dd 同一 `/dev/mem`/同宽/同序；不是三源；宽度未验证 | **接受（L1+L2）** |
| A §11 | VFAT 冒号导致 capture 失败；空文件；顶层 capture 是 supplementary | **接受（L1）** |
| A §12 | 超出“一次主运行 + 可选一次 15 s 按压”的字面协议（2×15 s + 手工采集） | **接受（L1）** |
| A §13 Q1/Q3/Q7/Q8 | 无 marker；PIN-IDENTITY EN 混用；SANV skip 但派生文档仍作 GNVS 断言；跨阶段速率不恒定 | **接受；见 §2.2 的补充** |

### 2.2 A 需要补的四点（本报告新增）

**Q19 — 20 Hz 采样不能证明 DC/持续高。**
A §5.2 的 `rx=1 599/599` 是 L1，但只对**采样瞬间**成立。`gpe6F` 每 50 ms 增量均值 18.097（A §5.2:244），即 18 个事件/样本、周期 2.77 ms；50 ms 采样是 18× 欠采样。一个 ~363 Hz、低脉冲窄于 50 ms 的脉冲串可能被 599 个 50 ms 边界漏掉（尤其低占空比/与采样同步时），产生同样的 `RX=1`/`sts4=1`/`gen4=1` 和同样的 `gpe6F` 计数；**599/599 不能排除这种波形。**`STS` 是 sticky W1C，`sts_falls=0` 也不能区分“从未低”与“低脉冲后立刻重锁”。**A 应加一句：本 run 不能区分 DC 高与 >50 ms 的高占空比脉冲串；要区分需 1–2 kHz 的 RX/STS 采样。** 这直接影响 `PIN-IDENTITY:16,50` 的“持续高/恒定高”和 I3 的“20 Hz 足够”表述。
- 证据冲突：`phase3/I3-experiment-value.md:105,194-210` 说 20 Hz 足够、10 kHz 不值得；`phase4/D-macos-precise-mask.md:336,690` 说现有数据不能区分 A/B/C/D、T2 ≥1 kHz 是唯一低风险判别；`04-INTERRUPT-MECHANISM.md:73` 说 ≥2 kHz 相关。**三个文档互相矛盾，必须以 raw + 目标（是否需要 latch/persistent 区分）为准；不能用多数票。** 对 `GEN0` 选择而言，DC/脉冲都停，20 Hz 够；对“persistent level”“CAGS-only 是否够”“物理 sideband”而言，20 Hz 不够。

**Q20 — E16 的潜在单边沿风暴没有被 A/D/E 完整建模。**
A §5.2/§13 只记录 E16 `GEN=1/STS=0`；E §1.4/§3.5 把 E16 当 control，并规定“断言即 abort”；D 的候选表不覆盖 E16。**但 raw 的 E16 是 `RXEVCFG=edge`、`GEN16=1`、`PADCFG1=0x3C`（TERM=0，无 pull）、`_L6F/AL6F` 不处理它（DSDT:28729-28735；SSDT-5:2905-2946）。** `GPI_GPE_STS` 是 sticky W1C：**任意一次边沿都会把 bit16 置 1，且没有 OEM handler 清它；2-tier OR 会持续驱动 PCH 0x6F。** 这与 E4 的 level 源不同，但结果同样是持续风暴。`STS=0` 只证明“本次 boot 到采样时没有边沿”，不证明未来安全。**A 应把 E16 从“数据项”升级为“潜在第二风暴源”并写入 Q 表；E 的 control 设计正确，但不能把“本次 STS=0”当作 E16 安全的证据。**
- 证据：`run/e3b3.txt:53`（E16 `rxevcfg=edge`、`tx_disable=1`、`route_sci=1`、`rx_state=0`）、`:54`（`sts_bit=0`、`gen_bit=1`）、`run/e3b3.txt:50`（`padcfglocktx_bit4=1`；E16 的 lock 位同理）、`capture/pinctrl-...-pins.txt:244`（`pin 242 (ISH_GP_7) ... [LOCKED tx, ACPI]`）、`SSDT-5:2905-2946`（AL6F 只处理 PSWP/WLWK/WWKP/PSW2）。
- **注意**：E16 的 `PADCFG1=0x3C` 的 `TERM=0` 是“无内部 pull”，不是“外部无上拉”。E16 可能是被板级上拉/驱动的输入；无论哪种，边沿都可能发生。**不能把“无 pull”当作“不会动”。**

**Q21 — `PIN-IDENTITY:46` 的“没有任何代码清除其状态”是 L4。**
A Q7 已指出本 run `SANV: SKIP`，`PIN-IDENTITY:46` 的“GNVS/PINR 双零命中”不是本 run 的数据；但 A 没有单独审“no code clears”这个结论。正确的边界是：
- `_L6F`/`AL6F` 不服务 E4/E16（L1，DSDT/SSDT）；
- 捕获的 ACPI/GNVS/PINR 中没有 E4 的静态 consumer（L1/L2，但本 run SANV 未解析，需引 E3b-2）；
- **不能推出“没有任何代码清除”**：SMM/EC/固件/driver 可能直接 MMIO，`PAD_OWN=0` 还允许 Linux raw GPIO request（`13-E3B:28-31`）。`PIN-IDENTITY:46` 应改为“没有捕获到的静态 ACPI consumer；运行时 SMM/EC/firmware 未排除”。
- 同时 `PIN-IDENTITY:19` 的 `PAD_OWN=0（无 owner 指定）` 是错的：`PAD_OWN=0` 是 **host domain**，不是“无 owner”；`HOSTSW_OWN bit4=0` 才是 ACPI 持有（D §1.1:67-68；`13-E3B:76,83`）。

**Q22 — pause 的机制候选应写明（A 只写“某驱动/ACPICA”）。**
A §5.7:316 说“ACPICA 无 handler/风暴抑制或某驱动主动 disable”，但没有命名最具体的候选：**RP08 `_PRW`/SD reader 的 wake reference 被 drop**。`04-INTERRUPT-MECHANISM.md:34-46` 已记录 B-removed 0–4 s、C-returned 0–8 s 的同类 pause，并归因于 reader-driver `_PRW` reference drops/re-adds；`J3:203` 记录 0x6F 的使能来自 PSWP/PSW2/WLWK/WWKP 等**其它** wake pad，不是 E4 专属。E3b-3 的 PCH EN bit7=0、EC 0x6E 继续、`gpe6F` 冻结后（DSH 称）10 s 又恢复 363.2/s，最符合**瞬态 `_PRW` 引用丢失/恢复**，而不是永久 ACPICA storm disable（后者通常不会自己恢复）。这是 L3，不是 L1；但它是比“某驱动”更可检验的机制。**A 应把该候选写入 Q2，并给出反证：同一 boot 连续采样 `gpe6F` flags/`rtsx` runtime PM/dmesg，或把输出从 SD 改到 tmpfs 看 pause 是否消失。**

---

## 3. 对 D（physical net review）的审计

D 的候选表（D1–D9）和“全部 L3、无升级”的纪律是**正确且应采纳**的。以下只列需要修正/补强的。

### 3.1 接受

| D 项 | 结论 | 判定 |
|---|---|---|
| D §0.1/§1.2 | 正式指纹 15 s/300 样本无 marker；不是同步 press-response | **接受（L1）；与 A Q1 一致** |
| D §0.2/§1.3 | `usb_candidate_bound=true` 是通用 USB 设备绑定；接口无驱动；Remote Wakeup 是能力不是启用 | **接受（L1/L2）** |
| D §1.1 | `SATA_DEVSLP_0`/`ISH_GP_7` 是 Intel/Linux 原生名；`PAD_OWN=0` 是 host domain | **接受（L1/L2）** |
| D §1.4 | `FPNT._STA=0` 只关 ACPI SPI 指纹；`_CRS` 用 `GFPI=E3`、`GFPS`；无 E4 | **接受（L1）** |
| D §1.5 | `pinctrl` `UNCLAIMED` + `[LOCKED tx, ACPI]`；`gpioinfo` 缺失；不能排除 ACPI/SMM/EC/firmware | **接受（L1/L2）** |
| D §3.1 | D1–D9 全部 L3；无候选因“不能排除”升级 | **接受；这是本项目最需要的纪律** |
| D §3.2 | 触摸屏 detect 是命名+形态支持，不是连通性 | **接受（L3）** |
| D §3.3 | 指纹 press-driven 变体被削弱/未确认；wake-only 未测；模块 presence 被电平方向矛盾 | **部分接受；见 §3.2** |
| D §3.5 | native SATA 功能 L4；只保留 residual/strap/NC L3 | **接受（L3/L4）** |
| D §3.8 | L4 只排除“ACPI 描述的那个信号”，不排除未描述 sideband | **接受；这是正确的范围限定** |
| D §4.1/§4.5 | 观测等价类；继续采样本不会命名 net | **接受（L3）；与 A Q19 的“20 Hz 不区分波形”一致** |

### 3.2 需要修正/补强的三点

**D-1 — “WBDI”不是描述符事实。**
D §0.2/§3.3 写“指纹是 Synaptics USB WBDI `06CB:00D4`”。USB 描述符只有 `bDeviceClass=0xFF`、`bInterfaceClass=0xFF/0x00/0x00`、3 endpoints；**没有任何 WBDI 标识**。WBDI 是 Windows 生物识别驱动模型，来自官方 Windows 包/驱动推断（`phase4/A-fingerprint.md` L2/L3；A §9.3.4 明确说“WBDI 是推断，不是描述符事实”）。D 应写“Synaptics USB fingerprint device（vendor-specific class）；WBDI-class 是 L2/L3 推断”，不要把 WBDI 放在 L1 行。这个措辞不影响候选表，但影响“指纹已识别到功能级”的边界。

**D-2 — “按压削弱”仍然过强；A Q1 的结论应优先。**
D §0.1 说“只增加了一个负相关”，D §2.4 说“削弱 press-driven 变体”。但 A Q1 证明：正式 run 与 VOID 一样**没有 marker、没有 USB traffic、没有 function driver**；CSV 只有 29 列，`--markers` 只 print 到 stdout（脚本 1285/1288），不落盘。**没有被观测到的按压时刻，就没有“按压期间无变化”这个事实；只能说“在这段未标记的 15 s 窗口内没有变化”。** 对 press-driven 变体，正确的等级是 **untested/inconclusive**，不是“削弱”。D 自己在 §2.3 已列出五条限制；§2.4 的“削弱”应降为“未确认”。同样，E:75-76 的“风暴不依赖指纹按压”应删除：该 run 只是另一段 15 s 风暴，不能证明与按压无关。
- 这不改变指纹候选的 L3 弱地位：`FPNT._CRS` 用 E3、E4 高与低有效 presence detect 矛盾、USB 自带 connect/remote wake，这些是更强的降级理由（D §3.3 已列）。**不要用 press test 作为排除证据；它没有这个效力。**

**D-3 — E16 不在 D 的候选表中，但 D 的“E4 高与 absent 低有效 detect 一致”同样适用于 E16。**
D §4.1 的观测等价类只列 E4；E16 也是 `GEN=1/STS=0`、edge、no pull、ACPI-owned、无静态 consumer。**E16 的“不存在/未用”候选与 E4 的观测等价类相同；但 E16 的 edge+sticky 特性使它比 E4 更容易被一次边沿触发。** D 应在 §4.1 加一句：E16 的物理身份同样未知，且不能用 `STS=0` 推出安全；这属于 C（routing）/E（control）的范围，不是 D 的 net 结论。

---

## 4. 对 E（causal experiment design）的审计

E 的设计方向是**正确的**：连续采样、PCH EN 作为 A/B 判据、E16 作为 control 不 mask、随机写时刻、T4a no-op、restore、watchdog、停止条件。**执行仍 NO-GO**；以下缺陷必须在任何授权前修掉。

### 4.1 接受的关键设计

| E 项 | 结论 | 判定 |
|---|---|---|
| E §0.2/§1.3 | 5.5 s pause 是真实假阳性；5 s 窗口会把 B 误判成 A | **接受（L1/L2）** |
| E §0.3 | sibling 不是本地安全证明；8.90/`0x20240103` vs 8.60/`0x20230620` | **接受（L1/L2）** |
| E §0.4/§3.5 | E16 是 control，不是变量；断言即 abort；不 mask E16 | **接受；这是正确的安全设计** |
| E §2.2/§4.1 | A/B/C/D 判据：GEN4=0、PCH EN=1、gpe6F≈0、gpe6E/sci 活、E16=0、RX/STS4=1 | **接受（逻辑正确）** |
| E §3.3 | random write U(5,15) s；P2 no-write control；P1 3×30 s | **接受方向** |
| E §3.7.3 | 32-bit RMW 只清 bit4、保留 bit16、读回、其它位不变 | **接受（公式正确）** |
| E §3.8 | T4a no-op 写单独授权；失败即停/重启 | **接受（安全门正确）** |
| E §3.10/§3.11 | watchdog、SIGKILL/断电、restore、E16 被清的处理 | **接受方向** |
| E §0.1 | 执行 NO-GO：本地 GEN 写语义未证、32-bit RMW 可能清 E16 | **接受；这是正确的 NO-GO** |

### 4.2 必须修正的五个缺陷

**E-1（高）— “2.377 s 间隙/1 s 全局停顿”是算术错误，且与 E 自己的 §1.3.1 矛盾。**
- 实际 baseline 末（23:35:31.822）到 PCH 首（23:35:32.199）的 gap 是 **0.377 s**，不是 2.377 s（`run/samples/sample-baseline.csv:600`；`sample-pch.csv:2`；A §5.6:290）。
- 该 gap 内 `gpe6E`/`sci` 各 +21；按 20.8/s 对 0.377 s 预期约 7.8，实际 21（约 55.7/s）——**是 burst，不是“少 28 次/约 1 s 全局停顿”**。E:104-105 的“按 20.8/s 应约 49，说明中间还有约 1 s 的全局停顿”只在 2.377 s 的错误前提下成立；在 0.377 s 下结论反转。
- E §1.3.1:94 已正确说“这不是全局停顿：gpe6E/sci 在 5 s 内各前进 105”；§1.3.4:104-105 又说“约 1 s 全局停顿”。**同一节自相矛盾。** 正确的表述：5.5 s pause 是 **0x6F 通道**的 pause；baseline 尾部 0.151 s 三者静止，gap 0.377 s 只有 0x6F 静止、EC 继续；没有证据支持该 gap 内的“全局停顿”。
- 影响：E §3.4:292 的“E3b-3 的 2.377 s 未采样间隙正好藏了 pause”应改为“0.377 s gap + 相位边界 + 5 s PCH 窗口共同覆盖了 5.5 s pause 的观测”；连续采样仍然正确，但理由要改。**这个错误会误导未来实验的窗口设计和对 pause 机制的理解。**

**E-2（高）— SD 写入本身是 pause 的 confounder。**
E §3.2:253 要求数据落盘到 SD/诊断目录；§3.4 每 10 行 flush。**已知 pause 的最具体候选（L3）是 RP08/SD reader 的 `_PRW` reference drop（04:34-46）**；E3b-3 的 outdir 就是 `<SD_MOUNT>`（`run/e3b3.json` files_written 全是 `<SD_MOUNT>/...`），pause 在 29.84 s 开始，恰好是 baseline CSV 写盘/相位切换附近。E 自己的连续 20 Hz 写 SD 可能**制造**它要检测的 pause。**设计应：live CSV 写 tmpfs/root，或写一个不挂在 RP08 的 USB 存储；测试结束再复制到 SD；同时记录 `rtsx` runtime PM/`gpe6F` flags。** 否则 P2 control 可能把“写盘引起的 pause”当成“自发 pause”，或者 experiment 永远过不了 P2。
- 证据：`run/e3b3.json` `safety.files_written` 路径均为 `<SD_MOUNT>/...`；`04:34-46` 的 reader `_PRW` pause；`00-STAGE0:90-92` RTS522A 在 RP08/PXSX。**E 没有讨论这个 confounder。**

**E-3（中高）— P0 的 `MISCCFG dw2=4` 是过具体的硬门。**
E:258 要求 “`MISCCFG` dw2=4 且不含 0xC”。但：
- `MISCCFG` 的 `dw0/1/2` 抽取是脚本自定义（`(v>>8)&0xF`、`>>12`、`>>16`，脚本 1041-1043）；A §16:683 明确说“与 DSDT GEI=[2,3,5] 的比对前提需自行论证”；C（GPIO routing）未落盘。
- `GEI` 来自 E3b-2（不同 boot），E3b-3 `SANV: SKIP`；没有同 boot GEI。`MISCCFG` 的第三个窗口是 4，`GEI2` 是 5；这是未解的一致性差异，不是已证的“正确值”。
- 对 E4 而言，只需要 **`contains_0xC == false`**（E4 group 0xC 不在三个 direct 窗口）；`dw2=4` 不是必要门。把 4 写成硬门会在“GEI=5 才是正确/固件更新”时错误 abort，也会把未解问题伪装成已解。
- **修正**：P0 门改为“`contains_0xC == false`；记录 dw0/1/2；同 boot 读 `GEI/GED` 与 PMC `GPIO_CFG`（BAR+0x1920）；若 `GPIO_CFG` 与 `MISCCFG` 不一致，abort 并先解决 C 的路由问题”。不要把 4 当硬门。

**E-4（中）— P2 30 s 的 pause 基线太短；A 的跨阶段数据说明 pause 是 recurrent。**
A §5.6 的跨阶段平均 309.6/s、237.5/s（相对 360.8/s 少约 15%/35%）说明 pause 不是一次性的 5.5 s；E 的 P1 3×30 s + P2 30 s（总 120 s）可能刚好落在 quiet 窗口，或反复撞 pause 而 abort。E 的 retry/abort 是安全的，但**应先做 5–10 min 的只读 pause-rate 调查**（A Q2/E §3.6），用实测 pause 率决定窗口长度和是否值得做写实验；不要在 2 min 基线上直接进入 P3/P4。E §3.6.4 已说“>30 s pause 先做 10 min 只读调查”，但应把 10 min 调查前置到 P1 之前，而不是 abort 之后。
- 这也回应 brief 的“spontaneous pause false positives”：**5 s 窗口绝对不够；30 s 窗口也可能被 5.5 s pause 命中；必须用连续采样 + PCH EN=1 + 无 pause 的 quiet 窗口 + 多次重复，且 baseline pause 率要单独测量。**

**E-5（中）— 指纹 15 s 不能作为“风暴不依赖按压”的证据。**
E:75-76 写“15 s 指纹相位（formal，不是 VOID）... 说明风暴不依赖指纹按压”。A Q1 已证明正式 run 无 marker；它只是另一段 15 s 风暴，不能证明与按压无关。**删除该句；指纹相位不应进入 E 的因果 baseline。** 如果保留，只能写“未标记的 15 s 窗口内风暴继续；按压时刻不可对齐”。

**E-6（低/中）— `gpioinfo` 是可选工具，不应成为唯一 consumer 门。**
E:264 要求 `gpioinfo` line 324 `unused`。E3b-3 的 `gpioinfo` 路径是 null；SystemRescue 可能没有 libgpiod。`pinctrl` `pinmux` + `pins` + `/proc/interrupts` + `debugfs-gpio` 已能给出“无 Linux consumer”的强证据（A §11.4/D §1.5）。**P0 应要求“至少一个独立的 consumer 视图为 unused/UNCLAIMED，且没有 IRQ 48”，而不是“必须有 gpioinfo”；如果所有视图都不可用，abort（不能静默通过）。**

**E-7（低）— restore 的 `cur | bit4` / `rb | bit16` 也是写。**
E §3.11:524/483 的恢复写 `cur | 0x10`/`rb | 0x10000`；如果 GEN 有 RW1C 语义，写 1 到其它已置位 bit 可能清它们。E 已用 T4a 测试，但恢复路径应以保存的 `old` dword 为基准并逐位断言，而不是简单 OR；T4a 失败时不要连续写。**这是失败模式下的二次风险，E 应写明“restore 也只写一次、读回、失败即断电”。**

---

## 5. 对 G（recovery/rollback）的审计

G 是**本次最完整的恢复/回滚计划**；它正确地得出“当前 C 可恢复性未验证、任何内部干预 NO-GO”。以下只列需要精确化的。

### 5.1 接受

| G 项 | 结论 | 判定 |
|---|---|---|
| G §0.1/G-01 | stable 备份只有 `OC/`，无 `EFI/BOOT`；不是完整 C ESP | **接受（L1）** |
| G §0.2/G-02 | 完整 ESP 备份是 pre-C（`a1913441…`），不是 C | **接受（L1）** |
| G §0.3/G-03 | SD `92ce1a52…` 是 pre-C rescue，不是 C | **接受（L1）** |
| G §0.4/G-06 | 内部 ESP 不能只读挂载；无逐文件清单 | **接受（L1）** |
| G §0.5/G-04/G-05 | 无 USB test ESP；无 D1–D8 演练 | **接受（L1）** |
| G §0.6/G-07..G-10 | NVRAM 依赖、`WriteFlash=true`、`AllowSetDefault=true` | **接受（L1/L2）** |
| G §2 R-01..R-15 | R-01..R-09/R-15 未 PASS（多数 FAIL；R-05 未演练）；R-10 partial；R-11/R-12/R-14 pending；最低前置条件未满足 | **接受；NO-GO** |
| G §6 路径 A–H | boot failure/picker/panic/config/NVRAM/部分 ACPI/ESP 损坏 | **接受为计划；未执行** |
| G §9 D1–D8 | 构建/首次启动/config 损坏/BOOT 缺失/scratch 恢复/NVRAM/回滚 | **接受为计划；未执行** |
| G §10 C-01..C-13 | USB-only 实验的 Go/No-Go 门 | **接受；当前全 ☐，NO-GO** |
| G §11 停止条件 | 含 GEN readback/E16 STS/设备丢失/NVRAM diff | **接受** |

### 5.2 需要精确化的两点

**G-1 — R0/R1-/N/A 术语不一致，但不改变 NO-GO。**
G §0.1:18 说“C 的可恢复性目前是 R0”；G §1.3:56 说“完整 C ESP 不存在（N/A，不是 R0）”；G §3.9:282 说 stable C OC 是 **R1-**；G §3.9:287 说内部 ESP 是 **R0**；G §3.9:288 说完整 C ESP 是 **N/A**。正确的分级：
- stable C OC（只有 `OC/`，hash/ocvalidate 通过，无 `BOOT`）= **R1-**；
- 内部 ESP（未挂载/未逐文件哈希）= **R0**；
- 完整 C ESP = **N/A**；
- C 的“可启动恢复能力” = **无（R2/R3 都不存在）**。
G 的结论“C 可恢复性未验证、NO-GO”正确；只是不要把三个不同对象都叫 R0。**这不是安全标准降低；是让报告在审计时可复现。**

**G-2 — G 的“完整 ESP 备份”是 pre-C，不是 C 的回滚目标。**
G §0.2:19 说 `Baseline-Working-Display/20261127-0213/EFI` 有 `BOOT`+`OC`、837/837、config `a1913441…`。我复核了该路径：`Baseline-Working-Display/20261127-0213/EFI/EFI/BOOT` 和 `EFI/EFI/OC` 确实存在；它是**完整 ESP，但 pre-C**（缺 #20/#21）。G 已正确标注。**不要因为“有完整 ESP”就认为 C 可回滚**；C 的 `config 469ccc87` 只在 stable 的 `OC/`，没有 `BOOT`。G 的 R-01/R-02 已覆盖。

**G-3 — G 的 `C-05/C-07/C-08` 是硬门；当前没有任何一项 PASS。**
因此：
- **USB-only 实验（S3a/S3b）也 NO-GO**，因为 C-05（完整 C ESP 双介质）、C-07（首次 USB 启动 R2）、C-08（回滚演练）都不满足。
- **内部 ESP 写（S3d）NO-GO**，额外需要 C-13 第二次授权。
- **B1/GEN 写（S3c）NO-GO**，额外需要 E 的 T4a 和 G 的 R2/R3。
- 这与 brief 的“no test ESP creation”一致：Phase 5 不创建；但未来必须先创建并演练，不能直接写内部。

---

## 6. 逐项回答 brief 的 15 个检查点

| # | 检查点 | 判定 | 证据/理由 |
|---:|---|---|---|
| 1 | `SATA_DEVSLP_0` 是板级 net 还是 native mux | **板级 net 说法 L4；native mux 名 L1/L2** | `PIN-IDENTITY:9,41` 的“平台/板级功能名”错；A §11.4/D §1.1/§3.5、F3:10,156,177,633、B3:13,137 正确；E4 `PMODE=0`、TXDIS=1、输入（`run/e3b3.txt:53`）；native DEVSLP 是输出；本机 NVMe-only（`lsblk.txt` 只有 `nvme0n1`，无 ATA/SATA 盘；`run/e3b3.json` lspci 为 Samsung NVMe）。只保留“同一 ball 被复用为 GPIO/strap/NC”L3。 |
| 2 | `ISH_GP_7` 是 E16 的实际用途 | **L4 作为实际用途；L1 只是 pinctrl pin 名** | `capture/pinctrl-...-pinmux-pins.txt:245`/`pins:244` 只给 Linux 名；E16 `PADCFG0=0x02080100`、`PMODE=0`、edge、`RX=0`（`run/e3b3.txt:53`）；DSDT/SSDT 无 ISH 引用；J3:235 / phase4/D:275 的“E16 = ISH_GP_7”应改为“Linux pin 名，非板级用途”。 |
| 3 | 599/599 RX=1 被扩成“always high” | **只支持“30 s 内 599 个 50 ms 采样瞬间为高”；不支持 DC/always high** | `run/e3b3.txt:62-63`；A §5.2:238,244；18 events/sample；50 ms vs 2.77 ms；`STS` sticky；`PIN-IDENTITY:16,50` 的“持续/恒定高”是 L3/L4。需要 1–2 kHz 才能区分 DC vs 高占空比脉冲串；20 Hz 不够。 |
| 4 | pinmux/gpioinfo UNCLAIMED = 无 firmware/hardware consumer | **只证明“采样时无 Linux pinctrl/gpiolib consumer”；不排除 ACPI/SMM/EC/firmware** | `pinmux:233` `MUX/GPIO UNCLAIMED`；同一 `pins:232` `[LOCKED tx, ACPI]` 是 ACPI 持有正证据；`gpioinfo` 不存在（`run/e3b3.txt:25`）；`debugfs-gpio.txt:1` 只有 chip 头；A §11.4/D §1.5；`PIN-IDENTITY:46` “没有任何代码清除”L4。 |
| 5 | mmap/pread/dd 是三个独立硬件证据 | **不是；一次访问方式交叉校验** | `run/e3b3.txt:42-47`；A §10/Q6；同一 `/dev/mem`/同宽/同序；`devmem` rc=127；宽度对照未执行；`0xFFFFFFFF` 手动读无原始命令。 |
| 6 | `usb_candidate_bound=true` = 指纹 function driver | **不是；通用 USB 设备驱动** | 脚本 779；`run/e3b3.json:4425,4439`（device driver `usb`）；`:1216-1220`（interface `driver:null`）；`:943` `Driver=[none]`；A §9/D §1.3。 |
| 7 | 指纹按压无相关 → 排除物理 sideband | **不能；正式 run 无 marker，press 假设未测试** | A Q1；`fingerprint/e3b3.txt:34-36` 无 MARK；`e3b3.json` 无 marker；脚本 1285/1288 只 print；VOID 同名问题；D §2.3 也承认；D §2.4/E:75-76 的“削弱/不依赖”过强。 |
| 8 | E16 被提前宣布 safe | **没有任何可用 Phase 5 报告宣布 E16 safe；`STS=0` 不能推出 safe** | A/D 记录配置；E §0.4/§3.5 把 E16 当 control、断言即 abort（正确）；raw：edge+GEN16=1+`PADCFG1=0x3C` TERM=0+`_L6F/AL6F` 不处理 → 单边沿可锁存并持续驱动 0x6F；C 抑制，B1a/Layer 2 不。 |
| 9 | PCH 5 s pause = E4 信号停止 | **错；是 0x6F 通道门控** | `sample-pch.csv` 100/100 `pch_en_6f=0`、`pch_sts_6f=1`；同 100 样本 `RX=1`、`STS4=1`、`GEN4=1`；`gpe6F` 177227 冻结；`gpe6E`/`sci` +105；A Q2/E §1.3.1；脚本 `run/e3b3.txt:68` 的“ACPICA dispatch window”是 L3 误读（正常 ~2.6 ms vs 5.5 s）。 |
| 10 | MISCCFG `dw2=4` vs `GEI=[2,3,5]` | **E4 不受影响；完整路由未闭合；跨 boot + `GPIO_CFG` 未读** | `run/e3b3.txt:47,50`；F3:416-424,571；A §16:683；E:258 的 `dw2=4` 硬门应改为 `contains_0xC=false`；`GEI` 来自 E3b-2；E3b-3 SANV skip；`GPIO_CFG` 未读；E4 group 0xC 不在 {2,3,4}/{2,3,5}，tier-2 对两者都成立。 |
| 11 | sibling 因果证据 = 本地证明 | **不是；sibling L2 自报，不是本地 L1/L2** | B-soimy:25,30,587-595；`validation/awake-gpp-e4.json` 是自报摘要；E §1.6；`run/e3b3.txt:70` 只是 STS/GEN 常量比较；DSDT `0x20230620` vs `0x20240103`；BIOS 8.60 vs 8.90；verify_machine 拒绝本机。 |
| 12 | 自发 pause 造成未来 precise-mask 假阳性 | **是；A Q8/E §0.2；E 设计需要修正** | A §5.6 跨阶段 309.6/237.5/s；E §1.3/§3.6；E 的 5 s/30 s 窗口控制方向正确，但 2.377 s/1 s 全局停顿错误、P2 30 s 太短、SD 写 confounder；见 §4.2。 |
| 13 | Layer 1 没有真正保留 C / 失败重新使能 0x6F | **F 未落盘，不能认证；phase4 D 的 Layer 1 不完整** | D:13-20,31-39,512-572；D:521 只 `External(\_SB.GEN0)`；无定义/无 readback；D:566 S3 不重跑；D:556 无 `_L6F` 的意图正确；任何 `_L6F`/config #21 漂移会重新使能 0x6F；G 的 R-01..R-09/R-15 未 PASS、R-10 partial，R2/R3 不存在。 |
| 14 | recovery/rollback 不覆盖 boot failure | **G 已覆盖为计划，但能力为零；NO-GO** | G §0.1-0.7；G R-01..R-15；G §6 路径 A–H；G §9 D1–D8；G §10 C-01..C-13；stable 只有 OC，无 `EFI/BOOT`；内部 ESP 不可只读挂载；无 USB test ESP；无演练。 |
| 15 | 是否还需要更多只读 Linux 实验 | **条件需要；不是 20 Hz 重复，也不是 10 kHz；见 §6.1** | A Q1/Q2/Q5/Q8；E §3.6/§3.10；D §4.5；G S2；I3:105/113/194-210；D:336/690；04:73。 |

### 6.1 对第 15 点的直接回答

- **如果用户接受 C、不需要 B1/精准修复：不需要更多 Linux。** C 是唯一可部署基线；剩余 C 代价（TB4/USB4 hotplug & wake、Wi-Fi/WWAN wake、睡眠功耗、Wi-Fi 稳定性）是 **macOS 侧功能测试**，不是 Linux 只读能回答的（`00-STAGE0:37-40`；`PHASE4-REPORT:16-19`）。
- **如果还要 B1/根因：需要一次“重新设计”的只读 boot，但不是 E3b-3 的 20 Hz 重复，也不是 10 kHz。** 最低价值项：
  1. **pause 机制/率**：≥5–10 min 连续 20 Hz（或 100 Hz）采样 `gpe6F`/`gpe6E`/`sci`/`pch_en_6f`/`pch_sts_6f`/`GEN4`/`STS4`/`E16`；同时记录 `gpe6F` sysfs 原始行（enabled/disabled/unmasked）、dmesg、`rtsx` runtime PM、SD 读写时刻；**live CSV 写 tmpfs/root，不写 SD**。这能回答 A Q2/E 的“谁关了 0x6F”，并量化 E 的 P2 窗口。
  2. **1–2 kHz 的 RX/STS/GEN/PCH EN**（10 s）用于区分 DC vs 高占空比脉冲串/latch；这不是 10 kHz，也不需要新工具链，1–2 kHz 已能看见 363 Hz 的翻转。若用户只关心 `GEN0` 是否停，20 Hz 已够；若还要“persistent vs latch/CAGS-only”，1–2 kHz 是必需的。
  3. **同 boot 的 `GEI/GED` + `MISCCFG` + PMC `GPIO_CFG`（BAR+0x1920）+ SANV `CPRT/HGMD/P0WK..P3WK`**，解决 MISCCFG/GEI 的跨 boot 问题；这是 C（routing）未落盘的核心。
  4. **`gpioinfo` line 324 / `debugfs-gpio` line 状态 / `/proc/interrupts` IRQ 48**；如果工具不可用，用 pinctrl + debugfs 的多视图，不能静默通过。
  5. **E16 的 PADCFG/PAD_OWN/HOSTSW/GPI_GPE_STS/EN bit16**；不写，只读；如果 E16 边沿出现，记录并停止。
- **这次 boot 不能回答**：物理 net（D §4.3/§4.5）、E16 未来、GEN 写语义、macOS `_INI`/`_L6F`、S0ix、rollback。**它不是 B1 GO 的门；只是把 E 的 P0 做实。**
- **不要做**：20 Hz 重复、10 kHz、S3、指纹按压、任何写。E 的 T4a/GEN4 是另一个独立授权，不是只读 boot 的一部分。
- **更高优先级的只读证据**：macOS `ioreg`/`log show`/`pmset` 对 `_L6F`/`gpe6F`/`GGPE` 的运行时验证（F 的核心），以及 G 的 R2/R3 恢复能力；这两项比再跑一次 Linux 20 Hz 更影响 B1 决策。

---

## 7. 修复候选 / 物理候选 / 实验候选的 GO/NO-GO

### 7.1 物理身份候选（D1–D9；全部 L3，无 GO 作为事实）

| 候选 | 判定 | 理由 | 需要的判别证据 |
|---|---|---|---|
| D1 触摸屏 detect（`TPNLDT-P3N`） | **NO-GO（作为事实）；GO（作为最高 L3 调查项）** | 命名信号 + 本机 `TPLT=0` + GPP_E 显示组形态；E4 不在 `TPL1._CRS`；无 continuity；E4 高与absent 低有效 detect 一致，但不是唯一解释（D §3.2） | PCR10N boardview/CN5390 continuity；触摸/非触摸同 SKU E4；EC GPIO map |
| D2 指纹 FFC sideband | **NO-GO（作为事实）；弱 L3** | 物理指纹是 USB `06CB:00D4`；E4 不在 `FPNT._CRS`（`GFPI=E3`）；E4 高与模块 presence detect 矛盾；press test 无 marker/无驱动/无 USB traffic，不能排除 wake-only；USB 自带 remote wake 能力 | FFC pinout/continuity；remote wake 是否使能；S0ix/S3 wake 测试；指纹/无指纹同 SKU |
| D3 智能卡 detect（`SCRMDL-P3N`） | **NO-GO（作为事实）；L3** | X30L-J 命名信号；本机无 smart card；CN2170 population 未知；E4 不在 ACPI smart-card 路径 | boardview/CN2170 population；continuity；带/无卡同 SKU |
| D4 `SATA_DEVSLP_0` residual/strap/NC | **NO-GO（native SATA 功能，L4）；L3（residual/strap/NC）** | `PMODE=0` 证明 native 未选中；无 SATA controller；E4 是输入；名字不是 net | M.2 DEVSLP continuity；BIOS GPIO 表；boardview |
| D5 board ID/存储/端口 strap | **NO-GO（作为事实）；L3** | input/no-pull/high + 多 SKU 固件；`GPI_SCI` 不是 strap 宏；无电阻/BIOS 表 | board ID 电阻图；BIOS GPIO 表；电池 S/L 或 GCX83 对比 |
| D6 NC/未用 | **NO-GO（作为事实）；L3 默认桶** | 无 ACPI consumer；`UNCLAIMED` 只证 Linux；显式 SCI/GEN 不像随机 NC；`PAD_OWN=0` 不是 NC 证明 | boardview/BOM；pad continuity；同 SKU |
| D7 摄像头 detect（`CAMDET-P3N`） | **NO-GO（作为事实）；L3** | 命名信号；摄像头 presence 未验证；E4 不在 ACPI 路径 | camera presence；continuity；boardview |
| D8 LTE/WWAN detect（CN2610） | **NO-GO（作为事实）；L3 弱** | 无 SIM/WWAN；`WWKP/WBBR` 不是 E4；无 CN2610 population/continuity | CN2610 population；continuity；LTE SKU |
| D9 USB4/TB retimer alert | **NO-GO（作为事实）；L3 跨模型类比** | 只有不同 OEM 板先例；E4 是 input 不是 output；无 retimer population/走线 | retimer population；1 口 vs 2 口 E4；boardview |

> **纪律**：不要因为“E3b-3 不能排除”把任何一行升级；不要用 press test 作为排除；不要把 `SATA_DEVSLP_0`/`ISH_GP_7` 当 board net。D §0.4/§3.1 的“全部 L3”是正确的。

### 7.2 修复/部署候选

| 候选 | 判定 | 理由 |
|---|---|---|
| **C（`_L6F→XL6F` + `_PRW→XPRW`）** | **GO（唯一基线）** | 无 0x6F handler → ACPICA disable；当前可启动；代价未证零（TB4/WiFi/WWAN/sleep power untested），但可接受；G 的 C config `469ccc87` 有 OC 备份（无 BOOT） |
| **B1a（只清 GEN4，保留 bit16）** | **NO-GO** | E16 是潜在单边沿风暴源；本地 GEN 写语义/锁未证；macOS `_L6F`/auto-enable 未证；S0ix/rollback 未证；G 的 R2/R3 不存在 |
| **B1b（清 bit4+bit16）** | **NO-GO** | 丢 E16 wake；E16 owner 未知；仍缺 GEN 写/macOS/S0ix/rollback |
| **B1c（清 bit4 + E16 handler）** | **NO-GO** | E16 owner/wake 未知；handler 语义/Notify 无 owner；仍缺其他门 |
| **B1d（保持 C）** | **GO（当前唯一推荐）** | 不引入 E16 写风险；C 稳定；代价未证零但可接受 |
| **Layer 1（C + Darwin `_INI`，无 `_L6F`）** | **NO-GO（现在）；CONDITIONAL（未来）** | F 未落盘；phase4 D 的 SSDT 只 External `GEN0`、无定义/readback；C 下 `gpe6F=0` 效果不可观测；`_INI` 顺序/S3 L3；G 的 C-05/C-07/C-08 不满足；任何 `_L6F`/config #21 漂移会重新使能 0x6F |
| **Layer 2（OEM `_L6F`/`_PRW` + `_INI`）** | **NO-GO** | 恢复 0x6F 使能；E16 未处理；`#20` 未关；`_INI` 失败/顺序不对会风暴；需要 Layer 1 + E16 + macOS + G R2/R3 |
| **Layer 3（+ `_L6F` wrapper）** | **NO-GO** | 以上 + S3/S0ix 重写未证；wrapper 是 0x6F method dispatch；失败可能比 C 更糟 |
| **kext GPE/MMIO** | **NO-GO** | 共享 orphan GPE 无 owner；VoodooGPIO/AppleACPIPlatform 竞争；SIP/kext 安全 |
| **pad 重配置 / BIOS 8.90 / EC** | **NO-GO** | 无 board net；可能破坏 live device；BIOS 8.90 仍受影响；EC/BIOS 写不可逆 |
| **直接运行 sibling service/AML** | **NO-GO** | Python guard 拒绝本机（G83/HR/8.60/`0x20230620`）；AML 内层 guard 会过；绕过 guard 是明令禁止；Linux-only |

### 7.3 实验候选

| 候选 | 判定 | 理由 |
|---|---|---|
| **E 的 T4a no-op 32-bit 写** | **NO-GO（现在）** | 硬件写；需单独授权；GEN RW1C/锁未知；E16 可能被清；G 的 R2/R3 不存在 |
| **E 的 GEN4 clear/restore** | **NO-GO（现在）** | 以上 + E16/本地写语义/macOS/S0ix/rollback；E 自己 §0.1 说执行 NO-GO |
| **A/E 的 pause 只读调查（连续 5–10 min，tmpfs，dmesg/flags/rtsx）** | **GO（只读；如果还追求 B1）** | 直接回答 A Q2/E 的假阳性机制；零硬件写；比再跑 20 Hz 有用 |
| **1–2 kHz 只读 RX/STS/GEN/PCH EN（10 s）** | **CONDITIONAL GO（只读；如果还要 latch/persistent）** | 20 Hz 不能区分 DC vs 脉冲；1–2 kHz 足够；不是 10 kHz；需新脚本/审计 |
| **同 boot GEI/GPIO_CFG/SANV 只读** | **GO（只读；如果还追求 B1）** | 解决 MISCCFG/GEI 跨 boot 和路由；C 未落盘；`GPIO_CFG` 未读 |
| **指纹按压 phase** | **NO-GO** | 无 marker/无 USB traffic/无 driver；A Q1；D §2.3；不增加判别力 |
| **20 Hz baseline 重复** | **NO-GO** | A/D 已证明观测等价类；D §4.5；不命名 net；不解决 pause 机制 |
| **10 kHz 采样** | **NO-GO** | I3:113/194-210；1–2 kHz 足够；10 kHz 成本/审计不必要 |
| **S3/S0ix 测试** | **NO-GO（现在）** | 状态改变；EC/失败风险；B1 其他门未过；需单独授权 |
| **macOS 只读 `_INI`/`_L6F`/`gpe6F`/`pmset` 验证** | **GO（只读；F 落盘后）** | 比 Linux 20 Hz 更影响 Layer 1/2 决策；不改 config/SSDT 的只读日志/ioreg 可做 |
| **Boardview/continuity/同 SKU 对比** | **GO（物理；需单独授权）** | 唯一能命名 net 的路径；D §4.3；不是软件只读 |

---

## 8. Resolved / Unresolved

### 8.1 已解决（L1/L2）

- E3b-3 数据完整性：66/66 + 嵌套清单；单 boot；DSDT/脚本/boot_id 一致（A §2/§3）。
- E4 身份/地址/寄存器：pin 230/GPIO 324/group14/pin4；`PADCFG0=0x00080102`、`PADCFG1=0x30`、`HOSTSW=0x2080`、`PAD_OWN=0`、`PADCFGLOCK bit4=0`、`PADCFGLOCKTX bit4=1`、`GPI_IS/IE bit4=0`；`STS=0x14`、`GEN=0x10010`（`run/e3b3.txt:50,53,54,60`；A §3.4）。
- PCH GPE0 0x6F 地址/位：FACP GPE0=0x1860 len=0x20；STS 0x186D bit7、EN 0x187D bit7（A §3.4:170-173；`run/e3b3.txt:67`）。
- E16 配置：`0x02080100`/`0x3C`、edge、GEN16=1、STS16=0、HOSTSW bit16=0、PAD_OWN=0、TXDIS=1（`run/e3b3.txt:53,54,60`）。
- `usb_candidate_bound=true` 语义：设备级 `usb`，接口 `3-7:1.0` 无驱动（A §9；D §1.3）。
- mmap/pread/dd：同一 `/dev/mem`/同宽/同序，一次交叉校验（A §10）。
- `SATA_DEVSLP_0`/`ISH_GP_7`：原生 mux 名，不是 board net（A §11.4；D §1.1；F3/B3）。
- C 基线可启动；C config `469ccc87` 有 OC 备份；无 0x6F storm（phase3/4；G §3.5）。
- G 的 boot-failure 路径/演练/门是完整的**计划**（不是能力）。

### 8.2 未解决（L3/L4）

| 问题 | 当前等级 | 需要 |
|---|---|---|
| pause 的机制/谁关 0x6F | L3 | 连续只读采样 `gpe6F` flags/dmesg/`rtsx` runtime PM；tmpfs 输出；A Q2/E §3.6 |
| E4 是 DC 高还是高占空比脉冲/latch | L3 | 1–2 kHz RX/STS/GEN；20 Hz 不够；D:336/690 |
| E4 物理 net | L3/unknown | boardview/continuity/同 SKU；D §4.3 |
| `0xFFFFFFFF` 手动读 | unknown | 原始命令/地址/宽度/boot；A §8/§10 |
| MISCCFG vs GEI vs GPIO_CFG | L3 | 同 boot GEI/GED + MISCCFG + PMC GPIO_CFG；C 未落盘 |
| SANV/`CPRT`/`P0WK..P3WK` | L3 | 正确 SANV parse（E3b-3 `SANL=None`）；A Q7 |
| E16 owner/future | L3 | PADCFG/OWN/HOSTSW + 行为/owner；E16 是 control，不是变量 |
| 本地 GEN 写语义/锁/RW1C | L3 | T4a no-op + P4；E §3.7/§3.8；需单独授权 |
| macOS `_INI`/`_L6F`/auto-enable | L3 | F 落盘 + macOS 只读/受控测试；Linux 不能外推 |
| S0ix/S3 resume 重写 | L3 | 单独 sleep 测试；E §3.3 非目标 |
| C 的 boot-failure 恢复 | **无（R2/R3）** | G D1–D8；完整 C ESP + USB test + 演练 |
| C 的代价（TB4/WiFi/WWAN/sleep power） | L3 | macOS 功能测试；00-STAGE0:37-40 |

### 8.3 报告间矛盾（必须回到 raw/source，不能多数票）

| 矛盾 | 报告 A | 报告 B | 裁决 |
|---|---|---|---|
| 20 Hz 是否足够 | I3:105/194-210 说够；E 用 20 Hz | D:336/690 说需 ≥1 kHz；04:73 说 ≥2 kHz | **对 `GEN0` 选择够；对 DC/latch 不够。** 1–2 kHz 才能区分；20 Hz 不能证明 “always high”。 |
| 2.377 s vs 0.377 s gap | A §5.6:290 说 0.377 s | E:104,292 说 2.377 s/1 s 全局停顿 | **raw：0.377 s。** E 的 2.377/1 s 结论错误；5.5 s 是 0x6F 通道 pause，不是全局。 |
| press test 的效力 | A Q1：无 marker，不能自证 | D §2.4 “削弱”；E:75 “不依赖按压”；brief §3.8 “weakens” | **A 优先：未标记窗口 = inconclusive，不是 negative correlation。** 不要用它排除 sideband。 |
| `usb_candidate_bound` | A §9：通用 usb | D §1.3：通用 usb；brief §3.3：不是 function driver | **一致；brief 的更正正确。** |
| `MISCCFG dw2=4` | F3:416-424 说 reset 默认 [2,3,4] vs GEI [2,3,5]；A §16 说比对前提未证 | E:258 把 4 当硬门 | **4 不是硬门；`contains_0xC=false` 才是。** E4 对两个集合都是 tier-2。 |
| C 可恢复性 | G §0.1 说 R0；G §3.9 说 stable OC R1-/内部 R0/完整 C N/A | — | **G 的结论（不可恢复）正确；术语应统一为 R1-/R0/N/A。** |

---

## 9. 安全门（任何未来写/ESP 变更前必须全过）

> 这些门不是新发明；它们是 A/D/E/G/phase3/4 已有门的合并。任何一项 FAIL → **NO-GO**。不要用“先试试看”绕过。

### 9.1 证据门

1. **E16 定性**：owner/用途；`PADCFG0/1`、`PAD_OWN` 0x40/0x44/0x48、`HOSTSW`、`GPI_GPE_STS/EN` bit16；是否活 wake；是否可能边沿。未定性 → B1a 不部署。
2. **E4 level/latch/DC**：1–2 kHz RX/STS/GEN 或等效；20 Hz 不足；未定性 → 不声称“persistent/CAGS-only”。
3. **pause 机制/率**：连续 ≥5–10 min，`gpe6F` flags/dmesg/`rtsx` runtime PM；tmpfs 输出；未量化 → 不做 precise-mask 写（5 s 假阳性）。
4. **本地 GEN 写语义/锁/RW1C**：T4a no-op + readback；未过 → 不写 GEN4。
5. **同 boot 路由**：`GEI/GED` + `MISCCFG` + PMC `GPIO_CFG` + SANV；未过 → 不声称完整 0x6F 路由。
6. **macOS 解释器**：`_INI` 顺序、`_L6F` 派发/auto-enable、`gpe6F`/`GPE` 日志；未过 → 不做 Layer 1/2/3。
7. **S0ix/S3 重写**：未测 → 不声称持久。
8. **C 代价**：TB4/WiFi/WWAN/sleep power；未测 → 不声称 C 零代价。

### 9.2 恢复门（G）

- **G R-01**：完整 C ESP（`EFI/BOOT`+`EFI/OC`，config `469ccc87`，BOOT `d0163dfb`，OC `9ef21f9d`，`ocvalidate` 无问题）→ **FAIL**。
- **G R-02**：两个独立介质 + 数据卷副本 → **FAIL**。
- **G R-03**：USB test ESP（GPT 512 MB `OCTEST`，`WriteFlash=false`，`AllowSetDefault=false`，无 ResetNvram）→ **FAIL**。
- **G R-06**：从介质启动到 picker+macOS，NVRAM diff=0，内部 ESP 未写 → **FAIL**。
- **G R-07**：D1–D6、D8 演练 → **FAIL**。
- **G R-08**：内部 ESP 只读挂载 + 完整 SHA256 → **FAIL**。
- **G R-09**：NVRAM 快照/恢复流程 → **FAIL**。
- **G C-05/C-07/C-08** 任一 FAIL → **NO-GO**；当前全 ☐。
- **G C-13** 未签 → 不得 S3c/S3d。
- **G §11 停止条件** 必须签署/演练。

### 9.3 Layer 1 专项门（F 落盘后）

1. **最终 SSDT/AML 中不存在 `_L6F`/`_PRW` 定义**；`grep -a _L6F`/`iasl -d` 复核。
2. **config #21 `_L6F→XL6F` Enabled，Count=1**；#16–#19/#20 状态与 C 一致；`ocvalidate` 无问题。
3. **`GEN0` 有真实定义**（不是只有 `External`）：`OperationRegion(SystemMemory)`/1-bit field 或等价；RMW 只清 bit4、保留 bit16、读回；地址由 `GADR(14,5)+0x20` 计算（D:325）。
4. **可观测性**：`_INI` 的结果必须能被读取（存到 ACPI 变量/`Debug`/后续 Linux T1），否则 C 下 `gpe6F=0` 无法证明写生效。
5. **失败不会重新使能 0x6F**：即使 `GEN0` no-op/锁，C 的 `_L6F` 已 rename，0x6F 仍无 handler；任何实现不得定义 `_L6F`。
6. **回滚**：删 SSDT/禁用 Add + 重启回 C；G 的 R2/R3+USB test 先过。
7. **E16**：Layer 1 不处理 E16；若 E16 断言，C 仍抑制；Layer 2 恢复 0x6F 前必须先定性 E16。
8. **S3/S0ix**：`_INI` 不重跑（D:566）；需要 `_WAK`/Layer 3；未测 → 不声称持久。

---

## 10. 对 Phase 5 文本的具体更正清单

| 位置 | 现文 | 应改为 | 依据 |
|---|---|---|---|
| `PIN-IDENTITY:9,41` | “平台信号名/板级功能名 SATA_DEVSLP_0” | “Intel/Linux 原生复用名（NF1）；板级 net 未知；当前 PMODE=0 GPIO 输入” | A §11.4；D §1.1；F3:10,156,177,633 |
| `PIN-IDENTITY:16,50` | “持续高/恒定高” | “30 s 内 599 个 20 Hz 采样瞬间为高；DC/脉冲未区分” | A §5.2；本报告 Q19 |
| `PIN-IDENTITY:19` | “PAD_OWN=0 无 owner 指定” | “PAD_OWN=0 = host domain；HOSTSW_OWN bit4=0 = ACPI 持有” | D §1.1:67-68；13-E3B:76,83 |
| `PIN-IDENTITY:21-22` | “GPE STS/EN 0x6F bit=1” | 分开写：child `GPI_GPE_STS/EN` bit4；PCH `GPE0_STS/EN` 0x6F bit7；PCH EN 在 pause 时=0 | A Q3；`run/e3b3.txt:50,54,60,67` |
| `PIN-IDENTITY:30` | “平台信号名见上（pin 242）” | “Linux pinctrl pin 名 `ISH_GP_7`；不是板级用途” | A §11.4；D §1.1；J3:235 的 L4 措辞 |
| `PIN-IDENTITY:46` | “没有任何代码清除其状态” | “捕获的 ACPI 表中无静态 consumer；SMM/EC/firmware 未排除” | A Q7；13-E3B:21-24 |
| brief §2 “599/599 RX=1” | 未标采样率 | 加“20 Hz × 30 s；599 个瞬间；不是 DC” | A §5.2；Q19 |
| brief §2 “PCH 5 s” | “PCH 5 s” | “pause 从 baseline 29.843 s 开始，≥5.5 s；PCH 相位只是其中 4.972 s” | A §5.7；E §1.3.3 |
| brief §2 “pinmux/gpioinfo UNCLAIMED” | 暗示 gpioinfo 有输出 | “gpioinfo 不存在；pinmux UNCLAIMED；pins `[LOCKED tx, ACPI]`” | A §11.4；`run/e3b3.txt:25` |
| brief §2 “formal 300-sample press” | 当作 press test | “15 s/300 样本；无 marker；按压时刻不可对齐；inconclusive” | A Q1；D §2.3 |
| brief §2 “usb_candidate_bound=true” | 作为绑定证据 | “设备级通用 `usb`；接口 `3-7:1.0` 无驱动” | A §9；D §1.3 |
| E:104,292 | “2.377 s 间隙/1 s 全局停顿” | “0.377 s gap；EC +21 是 burst；5.5 s 是 0x6F 通道 pause” | A §5.6:290；`sample-baseline.csv:600`/`sample-pch.csv:2` |
| E:258 | “MISCCFG dw2=4 且不含 0xC” | “`contains_0xC=false`；记录 dw0/1/2；同 boot GEI/GPIO_CFG” | A §16:683；F3:416-424 |
| E:75-76 | “风暴不依赖指纹按压” | 删除；未标记窗口不能证明 | A Q1；D §2.3 |
| E:253 | “数据落盘到 SD” | “live CSV 写 tmpfs/root 或非 RP08 介质；结束再复制 SD；记录 rtsx runtime PM” | 04:34-46；A §5.6；本报告 E-2 |
| D:18/264 | “USB WBDI” L1 | “Synaptics USB fingerprint（vendor-specific）；WBDI 是 L2/L3 推断” | A §9.3.4 |
| D:§2.4 | “削弱 press-driven” | “inconclusive；未标记窗口不测试按压” | A Q1 |
| G:18/302 | “C 可恢复性 R0” | “stable C OC = R1-；内部 ESP = R0；完整 C ESP = N/A；R2/R3 不存在” | G §1.3/§3.9 |
| J3:235 / phase4/D:275 | “E16 = ISH_GP_7” | “E16 的 Linux pin 名是 ISH_GP_7；PMODE=0；实际用途未知” | A/D；F3:10 |
| `run/e3b3.txt:68` 脚本解读 | “ACPICA dispatch window” | 5.5 s 连续 EN=0 不是 2.6 ms dispatch window；谁关未知 | A Q2；E §1.3 |

---

## 11. 最终判定

### 11.1 部署

- **C：GO。** 唯一可部署基线；不改变。C 的代价未证零，但比任何未验证写安全。
- **B1a/b/c、Layer 1/2/3、kext、BIOS/EC/pad reconfig、sibling service：NO-GO。**
- **B1d（保持 C）：GO。**
- **任何内部 ESP 变更：NO-GO。** G 的 R-01..R-09/R-15 与 C-05/C-07/C-08 均不满足；没有完整 C ESP/USB test/演练。
- **任何 GEN0/CAGS/T4a 写：NO-GO。** E 自己 §0.1 说执行 NO-GO；本地写语义/E16/rollback 未过。

### 11.2 如果仍要推进 B1（不降低标准）

顺序不能跳：

1. **先做只读 pause/route 调查**（A Q2/E §3.6）：5–10 min 连续，tmpfs，`gpe6F` flags/dmesg/`rtsx` runtime PM，同 boot `GEI/GPIO_CFG/SANV`；1–2 kHz 只在需要 DC/latch 时做。**这不是写实验。**
2. **E16 定性**：owner/用途/是否可能边沿；未定性 → 不做 B1a/Layer 2。
3. **F（macOS layered design v2）落盘并审计**：Layer 1 必须有 `GEN0` 定义/readback、无 `_L6F`、#21 Count=1、可观测、失败不重新使能 0x6F；先做 macOS 只读 `_INI`/`_L6F`/`gpe6F` 验证。
4. **G 恢复能力**：完整 C ESP（BOOT+OC）双介质 R1；USB test ESP R2；D1–D6/D8 R3；内部 ESP 只读挂载；NVRAM 隔离；C-01..C-13 全过。
5. **E 的 T4a/GEN4**：单独授权；E 的 P0 修正（0.377 s/`contains_0xC`/tmpfs/P2 基线）后再谈。
6. **任何一步失败 → 回 C，不继续。**

### 11.3 不降低安全标准的底线

- **不能用 sibling 成功代替本机写验证。**
- **不能用 20 Hz 的 599/599 代替 DC/脉冲判别。**
- **不能用 5 s PCH 窗口的 `gpe6F=0` 代替“源被停”；PCH EN 必须=1，且无 5.5 s pause。**
- **不能用 `STS16=0` 代替 E16 安全；edge+sticky+GEN=1 是潜在风暴。**
- **不能用 `pinmux UNCLAIMED` 代替“无 ACPI/SMM/EC consumer”。**
- **不能用“文件存在”代替“可启动恢复”；G 的 R2/R3 没有。**
- **不能用 `usb_candidate_bound=true` 代替“指纹功能驱动已绑定”。**
- **不能用“按压无变化”代替“排除 sideband”；正式 run 没有 marker。**

---

## 12. 附录：关键算术与引用

### 12.1 算术

```
baseline: 599 samples, 29.994 s, gpe6F 166405→177227, Δ10822, 360.805/s
          dt≈0.050157 s; gpe6F per sample mean 18.097; period 2.77 ms
fingerprint: 300 samples, 14.996 s, 556625→562073, Δ5448, 363.297/s
PCH: 100 samples, 4.972 s, 177227→177227, Δ0; gpe6E/sci +105 (21.118/s)
pause onset: 29.843 s (23:35:31.671654) first 177227; prior 29.793 177214
             PCH end 4.972 (23:35:37.171075); frozen ≥5.499 s
gap: 23:35:31.822300 → 23:35:32.199458 = 0.377158 s; gpe6E/sci +21 (55.7/s)
cross-stage: baseline end→VOID start 1050.781 s, Δ325345, 309.6/s
             VOID end→formal start 204.689 s, Δ48609, 237.5/s
MISCCFG 0x0E0432FB: (>>8)&0xF=2, (>>12)&0xF=3, (>>16)&0xF=4; no 0xC
PADCFG0 E4 0x00080102: bit1 RX=1, bit8 TXDIS=1, bit9 RXDIS=0, bit19 SCI=1,
          RXEVCFG bits26:25 = 0 (level) for E4; E16 0x02080100 has bit25=1 (edge)
PADCFG1 E4 0x30: INTSEL=48, TERM=0 (none), IOSTERM=0, IOSSTATE=0
PADCFG1 E16 0x3C: INTSEL=60, TERM=0 (none)
GEN 0x10010: bit4 E4, bit16 E16; STS 0x14: bit2 E2, bit4 E4
```

### 12.2 关键 raw/source 行

- `run/e3b3.txt:23,25,35,38,42-47,50,53,54,57,60,62-64,66-68,70,72-75`
- `run/samples/sample-baseline.csv:2,596-600`；`sample-pch.csv:2,101`
- `fingerprint/e3b3.txt:34-36`；`fingerprint/samples/sample-fingerprint.csv:1`
- `capture/pinctrl-INT34C5-00-pins.txt:232,244`；`pinmux-pins.txt:233,245`
- `capture/debugfs-gpio.txt:1`；`capture/pins-E4-E16-neighborhood.txt`（0 字节）
- `run/capture/usb-06cb_00d4.txt:2,26-39`
- `run/e3b3.json:943,1216-1220,4425,4439,4533`
- `PIN-IDENTITY.md:9,12,16,18-23,30,34-37,41-46,50`
- `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:15-21,9521-9523,10377-10464,10791-10848,28729-28735,64893-64944`
- `SSDT-5.dsl:2905-2946`；`FACP-1.dsl:39,45`
- `phase5/A-data-audit.md:14-30,49-57,227-262,286-319,340-359,368-401,404-435,442-481,543-564,570-591,604-631`
- `phase5/D-physical-net-review.md:10-41,49-68,70-87,89-138,140-154,158-198,202-224,226-341,343-397,401-482`
- `phase5/E-causal-experiment-design.md:17-38,60-77,79-110,112-139,191-215,241-269,271-287,291-313,315-355,359-447,449-486,488-534`
- `phase5/G-recovery-rollback-plan.md:3-24,47-58,62-80,84-140,278-302,306-332,335-435,439-560,564-642,663-739,743-787`
- `phase4/D-macos-precise-mask.md:13-20,31-39,105,193-212,286-327,371-381,512-572,613-642`
- `phase4/F-redteam.md:34-37,47-64,136-162,208-210,312-326,376,659-661`
- `phase4/B-soimy-audit.md:12,25,29-30,346,357,519-521,587-595,642-650,717`
- `phase3/F3-intel-pinmap.md:10,20-26,100,122-125,156-177,416-424,571,574,633,730-734`
- `phase3/B3-schematic-boardview.md:12-19,137`
- `phase3/CANDIDATE-TABLE.md:19-26,34-45,58-65`
- `phase3/J3-redteam.md:129-133,231-243,478`
- `13-E3B-COMPREHENSIVE-AUDIT.md:18-24,28-31,73-85,88-96,101-109,125-128,132-151,462`
- `04-INTERRUPT-MECHANISM.md:10-15,19,21-30,34-39,41-46,48-54,60-69,71-78`

### 12.3 未审计文件

- `phase5/B-gpe-pause-analysis.md` — **不存在**。若落盘，须独立复核 A Q2/E §1.3 的 pause 机制、2.377 s 错误、`_PRW`/SD reader 候选。
- `phase5/C-gpio-routing-audit.md` — **不存在**。若落盘，须独立复核 MISCCFG dw0/1/2 抽取、GEI/GED 同 boot、PMC `GPIO_CFG`、2-tier 路由、E16 `GPI_GPE_EN` bit16。
- `phase5/F-macos-layered-design-v2.md` — **不存在**。若落盘，须按 §9.3 的 Layer 1 专项门逐项复核；**在它落盘并通过前，Layer 1/2/3 不能称为“已审计”。**

---

**本报告只读；未修改任何其他文件。**
