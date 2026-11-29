# Phase 5 — E3b-3 证据审计、0x6F 因果闭合与 macOS 精确修复设计（最终合成）

> **只读阶段。** C（`_L6F→XL6F` + `_PRW→XPRW`，config `469ccc87…`）仍是唯一可部署基线。
> 本阶段没有写任何硬件寄存器，没有改 EFI/config/SSDT/ACPI/BIOS/EC/NVRAM，没有装 kext，
> 没有创建 test ESP，没有重启/进入 Linux，没有执行候选代码，没有新的硬件采样。
>
> 输入：`phase5/PHASE5-BRIEF.md`；8 份独立报告 `A`–`H`；`phase5/raw-data/e3b3-<BOOT_ID>-…/`。
> 证据等级：**L1** 本机原始观测（raw 文件/寄存器/行号）；**L2** 公开源码/规格 + 多源闭合；
> **L3** 本机机制推断（有源码与数据，但无直接 trace）；**L4** 未验证假设/口述/类比。

---

## 0. 结论（先给）

1. **C 继续。** 没有任何新证据使 B1/Layer 1/2/3 变成可部署；B1 的阻塞项一个都没有被消除，
   只是被描述得更精确了。
2. **E3b-3 数据本身是干净的。** 主清单 66/66、`run` 44/44、`fingerprint` 3/3、`plan` 2/2、
   VOID 3/3 全部通过；SD 与工作区 67/67 逐字节相同。**没有任何数据损坏，也没有必要重新生成哈希。**
3. **那 5 s 不是"E4 信号停了"，是"0x6F 通道被关了"。** 实测冻结 **5.45–5.55 s**（按最后变化算
   5.499 s），期间 `rx=1`、`sts4=1`、`gen4=1`、`padcfg0` 全不变，只有 PCH `GPE0_EN.0x6F=0`。
   这同时是一个**天然对照**：关掉 PCH 使能位，`gpe6F` 立刻归零 → Barton 机制在真实机器上成立。
4. **但"谁关的"没有闭合。** 两个机制都活着：M1（`kacpid_wq` 单线程派发延迟）与
   M2（GPE runtime enable reference 降到 0）。M2 目前证据更强，但 E3b-3 的 CSV 没有存 sysfs
   flags，**不能判定**。新发现的强混杂因素：**日志写在 SD 卡上，而 SD 读卡器在 RP08，其 `_PRW`
   经 `GGPE` fallback 正好落到 0x6F** —— 测量介质本身可能就是"关掉 0x6F"的那个人。
5. **MISCCFG 的"4 vs 5"不是已证矛盾。** `DW0/1/2=2/3/4` 是 Intel Vol2 定义的真实字段
   （不是我先前说的"脚本伪解码"，此处更正）；但 `GEI=[2,3,5]` 来自**另一个 boot**、是**另一套编号**，
   且 PMC `GPIO_CFG.DW2` 没读。它是**未闭合的一致性检查**，不是路由危机。E4/E16 的 group 14
   不在 {2,3,4} 也不在 {2,3,5}，tier-2 → 0x6F 不受影响。
6. **E16 仍是第二个源，不能宣布安全。** edge + 粘滞 `GPI_GPE_STS` + `GEN16=1` + `_L6F/AL6F` 不处理
   它 = 一旦 0x6F 可派发，**一个边沿就可能锁存并持续驱动**。`STS=0` 只说明"这次 boot 还没边沿"。
   C 把它一起压住了；B1/Layer 2 没有。
7. **真正卡住项目的不是硬件，是恢复能力。** 没有任何一个"可启动且等于 C"的介质：SD 上的启动 EFI
   是 **pre-C**（`92ce1a52…`），本地 C 备份只有 `OC/`、没有 `EFI/BOOT/BOOTx64.efi`，内盘 ESP
   当前不能只读挂载，没有 USB test ESP，没有回滚演练。**C 可恢复性最高 R1-。**
8. **下一步最高价值的单一动作不是再采样，是"做一个可启动、哈希可验证的 C 备份并演练一次"。**
   它零寄存器风险、是所有实验的前置、也是 C 的灾难恢复。见 `NEXT-ACTION.md`。

---

## 1. 十个问题的答案

### Q1 数据更正

| # | 更正 | 级别 | 证据 |
|---|---|---|---|
| 1 | 主清单 66/66、`run` 44/44、`fingerprint` 3/3、VOID 3/3、`plan` 2/2 全通过；SD↔工作区 67/67 相同 | L1 | `A-data-audit.md` §2；`phase5/raw-data/…/SHA256SUMS.txt` |
| 2 | **VOID 是人工标签，不是机器状态**：VOID JSON 的 `outdir` 仍指向 `fingerprint/`；两次运行统计等价（363.006 vs 363.297/s），排除不产生挑选偏差 | L1 | A §5.5；`fingerprint-VOID-markers-not-visible/e3b3.json` |
| 3 | **"10 s 复测 Δ3632" 没有原始文件**；probe 脚本也没有该阶段（只有 `--seconds 30`、`--pch-seconds 5`）。363.2/s 与指纹阶段吻合，与"紧随 PCH 窗口"不吻合（那里速率是 0） | L1 | A §5.4；`run/e3b3.txt` 在 PCH summary 后结束 |
| 4 | **正式指纹 run 没有 marker 列**；`--markers` 只打印到 stdout。因此"300 样本按压"在 raw 中**不能自证**，VOID 与正式在数据上同类 | L1 | `fingerprint/samples/sample-fingerprint.csv:1`；A Q1 |
| 5 | `usb_candidate_bound=true` 是**通用 USB 设备驱动**：设备级 `driver="usb"`，接口 `3-7:1.0` 的 `driver=null`，`lsusb -t` 为 `Driver=[none]`。**不是**指纹 function driver | L1 | `run/e3b3.json`（device `driver:"usb"`）；`run/capture/usb-06cb_00d4.txt` |
| 6 | `mmap`/`pread`/`dd` 是**一次访问方式交叉校验**，不是三个独立硬件源；`devmem` applet 缺失 → 8/16/32-bit 宽度对照**未执行** | L1 | `run/e3b3.txt:42-47`；A §10 |
| 7 | 顶层 `capture/` 是**补充采集**（mtime 23:41:54，不在 `run/SHA256SUMS`）；`pins-E4-E16-neighborhood.txt` 为空是"原始为空"；VFAT 冒号导致 `EINVAL`、原 run 的 GPIO capture 整体未落盘 | L1 | `run/e3b3.txt:38`；A §7 |
| 8 | `run/acpi/acpi-tables.sha256` 有 8 条 `dynamic/SSDT12…19` 路径失效，但哈希与扁平文件名逐条相同 → **清单路径问题，不是数据损坏** | L1 | A Q13 |
| 9 | 根级 `boot_id.txt`/`cmdline.txt`/`iomem.txt`/`lsblk.txt`/`script-sha256.txt` 是 23:41:54 的**手工转写**，内容与 JSON 一致，属旁证 | L1 | A Q14 |
| 10 | 实际做了 **2×15 s** 指纹按压（VOID + 正式），授权是"可选 1 次" → **超出授权的重复按压**；不涉及写，但必须记录 | L1 | A §9 |
| 11 | **`GEI=[2,3,5]` 来自另一个 boot（E3b-2）**，不是 E3b-3；E3b-3 的 SANV 解析失败（`SANV: SKIP`） | L1 | `C-gpio-routing-audit.md` §4.3；`run/e3b3.txt:57` |
| 12 | `PIN-IDENTITY.md` 的 4 处措辞错误：`SATA_DEVSLP_0` 被称为"板级功能名"；E16 的"平台信号名 见上"；"GPE EN 0x6F bit=1" 把 **GPIO GEN** 与 **PCH EN** 混用；"持续高"来自 20 Hz 采样而非 DC 证明 | L1 | `PIN-IDENTITY.md:9,30,22,16`；C §7 |
| 13 | A 的"`pmode` 3 位 vs 内核 4 位是潜在缺陷"**不成立**：Vol2 §27.4.90 明确 TGL-LP `PMODE` 是 **3 bit（12:10）**，bit13 reserved；内核 4-bit 掩码是跨 SoC 超集 | L1/L2 | `phase3/F3-intel-pinmap.md:205`；A Q15（**不采纳**） |

**数据状态一句话**：E3b-3 可以作为 L1 使用；它**不能**证明"按压响应"、不能证明"DC 高"、
不能证明"GEN 可写"、不能命名板级网络。

---

### Q2 5 s GPE 停顿

**观测（L1）**

- `gpe6F` 最后一次递增：`t=29.843` / wall `23:35:31.671654`（177214→177227）。
- 之后到 PCH 采样结束 `23:35:37.171075` 恒为 177227；**冻结 5.449–5.550 s**（按最后变化算
  **5.499 s**）。"5 s" 只是 PCH 相位长度（4.971617 s），不是上界；真正的上界未知。
- 同一窗口：`gpe6E` +105、`sci` +105（21.1/s，EC 的 ~1 s 突发网格）；E4 `rx=1`、
  `sts4=1`、`gen4=1`、`padcfg0=0x00080102` **100/100 不变**。
- PCH：`pch_sts_6f=1`、`pch_en_6f=0`、`sts_byte=0x80`、`en_byte=0x62` **100/100**。
- `FACP GPE0_BLK=0x1860`、`LEN=0x20` → GPE 0x6F = offset `0x0D` bit7 → **STS `0x186D` / EN `0x187D`**；
  `/dev/port` 的 `inb` 对 RW1C/RW 无副作用，且 onset 早于第一次 PCH read ~0.54 s。

**判定（L1/L2）**：状态 **B**——E4 pad 仍 asserted、community `EN4=1`、PCH `EN7=0`、count=0。
A（源停止）与 C（采样/计数伪影）**排除**。

**这为什么不是"正常 ACPICA dispatch window"**：本机 360.8/s → 2.77 ms/event；04 文档 374 样本中
91.2% 是 `STS enabled`，即每次 dispatch 的 disable 窗口约 **2.6–2.8 ms**。5.5 s 是它的 **~2000 倍**，
量级上被排除（L2）。

**两个机制（都还没证）**

| | 机制 | 支持 | 反对/缺口 |
|---|---|---|---|
| **M2（首选）** | GPE **runtime enable reference** 降到 0：`acpi_disable_gpe()` → `acpi_ev_remove_gpe_reference()` → 硬件 EN=0，直到 `acpi_enable_gpe()` 再加引用 | `acpi_setup_gpe_for_wake()` 在 `_PRW` 处理时**主动 drop** `ACPI_GPE_AUTO_ENABLED` 引用（`evxfgpe.c:423-431`）；E2E3 raw 的启动窗确实是 `gpe6F_flags="STS disabled"`（software disabled），持续 4–8 s | E3b-3 没存 flags；E2E3 的"STS disabled"窗在**启动时**（行 2–6 / 2–10），不是运行中，类比强度有限 |
| **M1（备选）** | method GPE：`acpi_ev_gpe_dispatch()` 先清 EN，把 `_L6F` 排到 **`kacpid_wq`（单线程、CPU0）**，方法结束后再经 `kacpi_notify_wq` 的 `acpi_ev_asynch_enable_gpe` 才 `acpi_ev_finish_gpe()` 重开 | 源码逐行闭合（`evgpe.c:757-765/817-829`，`osl.c:1143-1152/1714`）；能解释 0x6E 不停（EC 走 raw handler，`ec.c:1497-1499`） | `_L6F/AL6F/ISME/SHPO/CAGS` 的 AML 体都是短 MMIO/GNVS 操作，**没有 5.5 s 的自然后果**；需要另一个 GPE method 或 notify handler 阻塞队列，未被观测 |

**新增的混杂因素（重要，H 提出、我采纳）**：E3b-3 的 CSV 全部写在 `<SD_MOUNT>`，SD 读卡器是
**RTL522A @ RP08/PXSX**，而 RP08 的 `_PRW` 经 `GGPE` fallback **正好落到 0x6F**（`01-EVIDENCE-INVENTORY.md:104-111`
已记录 E2E3 启动窗的 `STS disabled` 就是 reader `_PRW` 引用掉/加）。也就是说：**测量介质本身挂在
0x6F 的 `_PRW` 使能引用上**。5.5 s 的 onset 正好在 baseline CSV flush/close 附近，不能排除
"SD 写 → runtime PM → `acpi_disable_gpe(0x6F)`"。E2E3 的拔卡实验只证明 SD **不是源**（拔卡风暴不变），
**不排除它是 enabler**。

**但这条也有反证**：脚本每 10 行（0.5 s）flush 一次，PCH 阶段每 50 ms 写一行；如果 0.5 s 一次的
I/O 会重新加引用，**5.5 s 的连续 EN=0 就不该出现**。所以 SD 写是**必须消除的设计混杂**，
但**不足以单独解释这次 5.5 s**——M2 仍要同 boot flags 才能定罪。任何未来实验：**实时日志写
tmpfs/内盘，不要写 SD**；这既排除混杂，也避免"测量制造被测现象"。

**实验影响**：只看 `gpe6F` 停止会把 M2/M1 暂停误判成"mask 生效"。判据必须同时记录：
community `GPI_GPE_EN.bit4`、PCH `GPE0_EN.bit7`、`/sys/firmware/acpi/interrupts/gpe6F` 的 flags、
时间戳；并要求 **GEN4=0 且 PCH EN7=1**。

---

### Q3 MISCCFG / GGPE 一致性

**先更正我自己（也是对 brief 的更正）**：`dw0/dw1/dw2` **不是**"脚本伪解码"。
`MISCCFG @0xFD6A0010 = 0x0E0432FB` 的 bits `11:8`/`15:12`/`19:16` 正是 Intel TGL-LP Vol2
§27.4.3 p.1106 定义的 `GPE0_DW0/1/2`（默认 `36043200h`），coreboot `intelblocks/gpio.c:50-55`
用同样的 shift 写它。脚本的切片与官方字段**逐位一致**（C §4.3(b)）。

**但"`dw2=4` vs `GEI2=5` 是矛盾"不成立**，三条理由：

1. **不同 boot**：`GEI0..2/GED0..2[2,3,5]/[0,0,0]` 来自 **E3b-2**（`raw-data/e3b-20261128-102154`），
   E3b-3 的 SANV 解析失败，没有同 boot 值。MISCCFG 是 E3b-3 的硬件读。两者不是同一对象。
2. **不同编号空间**：MISCCFG `DW2=4` 是 **encoding 4 = GPD**；`GEI2=5` 是 AML/ACPI 的
   **group index**。GPP_E 自己就是 encoding `0xC` vs ACPI group `14`——两套编号本来就不等。
3. **`GPIO_CFG.DW2` 未读**：Intel 要求 PMC `GPIO_CFG`（`0x1920` bits `11:8`）与 `MISCCFG.DW2`
   **编程为同一 group**（Vol2 p.68/71/121-122；`GPIO_CFG` 默认 `432h` → DW2=4）。E3b-3 只读了
   community 侧，所以**有效的第三个 direct group 没有被 L1 闭合**。

**顺带更正 phase-3 F3**：`GEI2=5` **不是** LP GPP_S。`GPCL[5]=0x006C0000`、17 pads；
LP GPP_S 是 `GPCL[6]=0x006D0000`、8 pads（`DSDT.dsl:9998-10018`）。F3 的"5=GPP_S"没有 raw
GPCL 表支持（C §4.3(d)）。

**对 E4/E16 的影响：没有。** group 14（ACPI）/ `0xC`（MISCCFG）不在 {2,3,4} 也不在 {2,3,5}；
`contains_0xC=false`；`GGPE` fallback 0x6F 与硬件 tier-2 0x6F 都不受影响。

**硬件 vs AML 必须分开**：

- 硬件 0x6F = `GPE0_STS[127:96].bit15`（tier-2 master），由 GPIO `STS&GEN` 驱动。
- AML 0x6F = `GGPE` 的 **fallback 常量**：任何不在 `GEI/GED` 表里的 group 都返回 0x6F
  （`DSDT.dsl:10431-10464`）。它只用于算 `_PRW` 的 GPE number，**不能标识任何 pad**。
  两者相等只是固件约定，不是"AML 路由 E4"的证据。

**结论**：E 的 P0 硬门不应写 `dw2=4`；应写 `contains_0xC=false`，并在未来只读 run 里补
**同 boot 的 `GEI/GED` + `GPIO_CFG.DW2`**。

---

### Q4 E16 阻塞

**事实（L1）**：GPIO336 / pin 242 / native 名 `ISH_GP_7`；`PADCFG0=0x02080100`
（PMODE=0、TXDIS=1、RXDIS=0、`ROUTE_SCI=1`、**`RXEVCFG=edge`**、RXINV=0、RXSTATE=0）；
`PADCFG1=0x3C`（IRQ 60，RO 默认）；`HOSTSW_OWN.bit16=0`；`PAD_OWN=0`；
`PADCFGLOCK.bit16=0`、`PADCFGLOCKTX.bit16=1`；`GPI_GPE_STS.bit16=0`、`GPI_GPE_EN.bit16=1`。

**为什么它阻塞**：`GPI_GPE_STS` 是 **RW/1C 粘滞位**（Vol2 p.1118），信号变低不会自动清；
`GPI_GPE_EN.bit16=1`；`_L6F/AL6F` 只 `CAGS` 处理 PSWP/WLWK/WWKP/PSW2，**不处理 E16**。
所以在 0x6F 可派发时，**一个上升沿就能把 bit16 锁存，并持续把共享 0x6F 拉高**——与 E4 同型的
第二个风暴源。`STS=0` 只说明"这次 boot 还没边沿"（L2 机制，L3 本地未来行为）。

**结论**：

- C 下它被一起压住（无 `_L6F` 派发）→ 不是当前问题。
- B1 / Layer 2 / 任何恢复 `_L6F` 的方案下，它**是**问题；必须要么定性、要么书面接受。
- **不建议 mask E16**：它是控制量（"E16 有没有边沿"是实验判据之一），mask 会掩盖证据。
- 现有缺口：E16 没有时间序列（只有单次 sweep）；PADCFG 只读了一次；没有 AML consumer；
  没有板级网络。

---

### Q5 重复只读采样能不能结束

**分三个目标：**

| 目标 | 还能靠只读采样解决吗 | 结论 |
|---|---|---|
| 命名 E4 的板级网络 | **不能** | 所有剩余候选（触摸屏 detect、指纹 FFC sideband、智能卡 detect、SATA 残留/strap、NC 带上拉）都预测同一个可观测状态"高"。没有 boardview / FFC pinout / continuity / 同 SKU presence-absence 对比，无法打破观测等价类（D §4） |
| 闭合 5.5 s 暂停的 M1 vs M2 | **能，但需要重新设计** | 必须同 boot 记录 `gpe6F` flags、dmesg/journal、PCH EN、community EN、`rtsx` runtime PM；可选 10 s 1–2 kHz burst。**不能**再用 20 Hz + 写 SD 的旧设计 |
| 让 B1 变 GO | **不能** | 采样不能证明 GEN 写语义、S0ix resume 重写、macOS ACPICA 行为、回滚可用性 |

**结论**：**例行的"再采一次"应当停止。** 只有在用户仍追求 B1/根因时，才值得做**一次**重新设计的
5–10 min 只读调查；它能把暂停机制、E16 分布、同 boot GEI/GPIO_CFG/SANV、`/dev/mem` 方法异常
收掉，但**不会**让 B1 变 GO。

---

### Q6 因果实验就绪度

**设计：GO。执行：NO-GO。** 阻塞项按顺序：

1. **GEN 写语义未证**：本机 `PADCFGLOCK.bit4=0`（Intel 说它才会锁 `GPI_GPE_EN`，Vol2 p.1110），
   所以 GEN **没有被这把锁锁住**；但"未锁"≠"已证明可写"——没有写/读回测试，SMM 可能 trap/重锁，
   寄存器可能有部分写语义。**GEN 可写仍是 L3。**
2. **32-bit RMW 可能清掉 E16**：`GPI_GPE_EN=0x10010`，写 bit4=0 必须保留 bit16=1；任何
   非原子 RMW 都有窗口。这是 E 的第一阻塞。
3. **暂停分布未闭合**：M1/M2 + SD 写混杂；一次 5.5 s 暂停就能把"mask 生效"误判。
4. **0x6F 源清单不完整**：只扫了 GPP_E dword0（25 pads）；E16 `GEN=1`；`P0L6..P3L6` 共享 0x6F；
   其它 group 未扫。
5. **没有可验证的 C 回滚介质**（见 Q8）。
6. **macOS / S0ix 未测**：`_INI` 不重跑；resume 是否重写 GEN 未知。
7. **E16 未定性**。

**E 的设计本身是合格的**：P0 预检 → P1 3×30 s baseline → P2 30 s 无写 control → P3 T4a no-op gate
→ P4 `GEN4=0`（2 s settle + 2×30 s）→ P5 restore（2 s + 30 s）→ P6 final；全程连续 20 Hz；
写时刻 `U(5,15) s` 随机化；判据 A/B/C/D 能区分"源停/通道停/伪影/其它"。
**必须补三条**：(a) 记录 sysfs flags；(b) **实时日志不写 SD**（tmpfs/内盘，结束再复制）；
(c) 成功判据要求 **community `EN4=0` 且 PCH `EN7=1`**，否则与 M2 暂停不可区分。

---

### Q7 Layer 1 前置条件

**设计（F v2）**：保持完整 C，只加一张 **Darwin-only** SSDT：`E4MK._INI` + **自包含** `E4G0`
（GEN0 等价方法）。`E4G0` 自己定义 method-local `OperationRegion`/`Field`、1-bit `E4EN`/`E4E16`、
`Serialized`、dword RMW、`PADCFG0` 身份 guard、readback 到 `E4RS`。**不定义 `_L6F`，不碰 PCH
`GPE0_EN`，不碰共享 0x6F。**

**为什么这个顺序是对的**：ACPICA 20160930 源码闭合到 L2——`AcpiEnableSubsystem()` 只创建 GPE block
并清 PCH `GPE0_EN/STS`；`AcpiInitializeObjects()` 先 module-level code、再 `_REG`、再
`_STA`/`_INI`；`AcpiUpdateAllGpes()` 才使能有 `_Lxx/_Exx` 的 GPE，而且注释要求它在 `_PRW` 之后。
所以 `_INI` 在 0x6F 被使能之前。**Apple 的具体调用点仍是 L3**；但 Layer 1 的安全性**不依赖**这个顺序
（没有 `_L6F`，最坏只是"没 mask"，不会制造风暴）。

**前置清单**：

- [ ] config 仍是 `469ccc87…`；#16–#21 未漂移；`_L6F` 仍不存在；#20 未被动过。
- [ ] 命名空间预检：所有启用 SSDT/DSDT 中没有 `E4MK`/`E4G0`/`E4RS`/`E4EN`/`E4E16` 冲突。
- [ ] `iasl` 离线编译通过；反汇编 diff 只多出预期的 `_INI`/`E4G0`/`E4RS`。
- [ ] 地址/身份 guard：`LPCB==0xFD000000`、`PADBAR&0xFFFF==0x700`、`PADCFG0` 匹配 E4（不匹配 E16）。
- [ ] 失败路径：非 0 返回只写 `E4RS=0x30+code`，**不重试、不恢复、不写 PCH EN**。
- [ ] 可观测性：`E4RS` readback（AML 写、用户态读需要另一条路径；**不要假装 `ioreg` 能直接读**）。
- [ ] 完整 ESP + USB test ESP + 回滚演练（见 Q8）。
- [ ] 明确：**Layer 1 不能证明"风暴被抑制"**——C 下 0x6F 本来就不派发。Layer 1 的成功是
      "SSDT 加载 + guard 通过 + `E4RS=0x40` + 无回归"；**效力证明必须靠 Layer 2**。

---

### Q8 回滚缺口

**当前事实（L1，我独立复核）**：

| 介质 | `config.plist` SHA256 | 是否 C |
|---|---|---|
| `<SD_VOLUME>/EFI/OC/config.plist`（SD，可直接启动） | `92ce1a52…` | **否**（pre-C，2026-11-26） |
| `Backups/20261126-2345/SD_<SD_LABEL>_EFI` | `92ce1a52…` | 否 |
| `Backups/20261126-2345/PHONE_EFI` | `81770ca8…` | 否 |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist`（项目目录，内盘） | **`469ccc87…`** | **是（C）** |

**缺口**：

1. **没有"可启动且等于 C"的介质**：本地备份只有 `OC/`，没有 `EFI/BOOT/BOOTx64.efi`；SD 是 pre-C。
2. **内盘 ESP `disk0s1` 当前不能只读挂载** → "内盘现在跑的是 C"只有历史哈希记录。
3. 没有 USB test ESP；没有 NVRAM/boot-order 快照；没有第二介质；没有 D1–D8 演练。
4. G 的 R-01..R-09/R-15 **未 PASS**，R-10 partial，R-11/R-12/R-14 待签署/建立 → **最高 R1-**。

**要补的**：完整 C ESP（`OC/` + `EFI/BOOT/BOOTx64.efi`）双介质、哈希清单、USB test ESP、
一次"从 USB 启动 → 验证 config `469ccc87…` / `_L6F` 不存在 / 无风暴 → 回到内盘"的演练、
NVRAM/boot-order 快照、书面恢复步骤与 pass/fail。**在这些完成前，任何内部 ESP 写都是 NO-GO。**

---

### Q9 最高价值的单一动作

**做一个"可启动、哈希可验证、经演练"的 C 备份（USB），并演练一次回滚。**

理由：

- 它是**所有**后续实验（T4a、GEN0、Layer 1/2/3）的前置，当前完全缺失；
- **零寄存器风险**，不碰 ACPI/BIOS/EC；
- 同时是 **C 的灾难恢复**——现在如果内盘 ESP 起不来，现场只能回到 pre-C（风暴会回来，
  WhateverXe 版本也不同）；
- 它不需要先解决板级网络、E16、M2，也不依赖任何未证机制。

**不做**：再采一次样（信息增量低）、T4a、Layer 1 安装、mask E16、改 #20。

**前置授权**：需要写 USB/读内盘 ESP（只读挂载），仍不需要写寄存器、不需要重启进入 Linux。

---

### Q10 仍然 NO-GO 的清单

| 项 | 状态 | 原因 |
|---|---|---|
| B1 / `GEN0` / `CAGS` / 任何寄存器写 | **NO-GO** | GEN 写语义 L3；RMW 可能清 E16；暂停假阳性；无回滚介质；macOS/S0ix 未测 |
| T4a no-op 探针 | **NO-GO**（本阶段） | 同上是写；需单独授权 |
| Layer 1 / 2 / 3 安装 | **NO-GO** | 设计合格，但未编译验证、无 test ESP、无演练、Layer 1 效力不可观测 |
| SSDT / kext 安装 | **NO-GO** | 同上；kext 另有 SIP/安全与共享 GPE 问题 |
| pad 重配置 / BIOS / EC | **NO-GO** | 板级网络未知；可能破坏在用设备；BIOS 8.90 不是修复 |
| mask E16 | **NO-GO** | 它是控制量；mask 会掩盖证据 |
| 恢复 `_L6F` / 删 #21 | **NO-GO** | 会重新使能共享 0x6F；与 C 的安全属性冲突 |
| 删 #20 而不逐项追踪 `PPRW` | **NO-GO** | #20 改的是 `GGPE` 的 `Return(0x6F)` 字面量，影响 7 个 `PPRW`，不是 per-call |
| 旧 `SSDT-G83-GEN0.dsl` / `L6FMASK` / `GPEMASK` | **NO-GO** | 旧 SSDT 也定义 `_L6F`（回归风险）；mask 不持久 |
| 绕过 sibling Python guard 载入裸 AML | **NO-GO** | guard 拒绝本机（8.60/`0x20230620`）；裸 AML 内层 guard 会通过本机静态值 |
| 本阶段创建 test ESP | **NO-GO（本阶段）** | 属下一阶段动作，需授权 |
| 宣称"E4 = 指纹"或"板级网络已命名" | **NO-GO** | 全部 L3；观测等价类未打破 |

---

## 2. 证据等级总表（本阶段更新）

| 主张 | 级别 | 说明 |
|---|---|---|
| E3b-3 清单 66/66、run 44/44、fp 3/3、plan 2/2、VOID 3/3 全通过；SD↔工作区 67/67 | **L1** | A §2 |
| baseline 599/29.994 s → 360.805/s；PCH 0；fp 363.297/s；VOID 363.006/s | **L1** | A §5，我复算 |
| 冻结 5.449–5.550 s；onset `(31.621432, 31.721878]`；状态 B | **L1** | B §1，我复算 |
| 正常 dispatch 窗口 2.6–2.8 ms；5.5 s ≈ 2000× | **L2** | B §0.3 |
| M2（enable reference）为首选；M1（`kacpid_wq`）为备选 | **L2 源码 + L3 本机** | B §4；E3b-3 无 flags |
| 5.5 s 暂停由 SD 写/RP08 `_PRW` 触发 | **L3（新混杂）** | H E-2；B 的 enabler 路径；无 flags/dmesg |
| MISCCFG `DW0/1/2=2/3/4` 是真实 Intel 字段 | **L1/L2** | C §4.3；Vol2 p.1106 |
| "`dw2=4` vs `GEI2=5` 是矛盾" | **L4（不成立）** | 跨 boot + 不同编号 + `GPIO_CFG` 未读 |
| E4/E16 group 14 不在任何 direct 窗口 → tier-2 0x6F | **L1/L2** | C §4.3(e) |
| `GGPE` fallback 0x6F 是 AML 常量，不是硬件路由 | **L1** | `DSDT.dsl:10431-10464` |
| `PADCFGLOCK.bit4=0` → GEN 未被该锁锁定；但可写仍 L3 | **L1 + L3** | Vol2 p.1110；C §2.6 |
| E16 是潜在单边沿风暴源 | **L2 机制 / L3 本地** | C §5；H #4 |
| 20 Hz 599/599 `RX=1` ≠ "DC 高" | **L1 限定** | H #1；2.77 ms 周期 vs 50 ms 采样 |
| 指纹按压窗口无 marker → 结论 inconclusive | **L1** | A Q1；H #3 |
| 无可启动 C 介质；C 可恢复性 R1- | **L1** | G §0；我复核 4 个 config 哈希 |
| Layer 1 设计（`_INI` + 自包含 `E4G0`，无 `_L6F`） | **L2 设计 / L3 macOS 执行** | F §0 |
| Layer 1 效力（风暴抑制） | **不可观测** | C 下 0x6F 本就不派发；需 Layer 2 |
| 物理板级网络 | **L3/unknown** | D §4 |

---

## 3. 8 份报告的裁定（含冲突处理）

| Agent | 文件 | 采纳 | 不采纳/更正 |
|---|---|---|---|
| A 数据审计 | `A-data-audit.md` | 清单/时间线/跨阶段速率（309.6、237.5/s）/10 s 复测缺失/2×15 s 超授权/`usb` 绑定/capture 补充 | Q15 的 "pmode 3 vs 4 bit" —— Vol2 是 3 bit，**驳回** |
| B 暂停分析 | `B-gpe-pause-analysis.md` | 5.499 s、状态 B、2.6–2.8 ms、M1/M2、ECS raw handler 更正、`0x62` 语义、地址映射 | "E2E3 的 5 s/9 s 暂停"实为**启动窗**，不是运行中暂停；类比强度要降级 |
| C 路由审计 | `C-gpio-routing-audit.md` | MISCCFG 真实字段、跨 boot/编号空间、`GPIO_CFG` 未读、PADCFGLOCK 锁 GEN、GGPE fallback、E16 | 无（它更正了我和 F3） |
| D 物理网络 | `D-physical-net-review.md` | 候选全 L3、按压 inconclusive/弱、无收敛路径、`FPNT._STA=0` 语义 | "削弱"要降为 "inconclusive"（H #3） |
| E 实验设计 | `E-causal-experiment-design.md` | 相位/随机化/判据 A–D/T4a gate/不 mask E16 | **实时日志写 SD 是混杂**（H E-2）；0.151 s 三者静止不是"全局停顿"（是 EC 突发间隙 + 0x6F 停止）；P0 硬门改 `contains_0xC=false` |
| F macOS 分层 | `F-macos-layered-design-v2.md` | Layer 1 v2/`_INI` 顺序 L2/自包含 `E4G0`/失败模式/#20 语义/`acpi-wake-gpe` 0×0x6F | 无实质；Layer 1 效力不可观测这一点要写进判据 |
| G 回滚 | `G-recovery-rollback-plan.md` | R-01..R-15、R1-、C 介质缺失、USB test ESP 设计、D1–D8 | 无；我复核了 4 个 config 哈希 |
| H 红队 | `H-independent-redteam.md` | 欠采样、SD 写混杂、E16 单边沿、press inconclusive、pinmux 边界、G 能力为零、sibling L2 | E-1 的 "2.377 s" 对**最终版 E 已过时**（最终版是 0.377 s）；其余采纳 |

**冲突处理原则**：以 raw 数据和公开规格为准，不搞多数票。典型例子：

- `pmode` 位宽：A（内核 4-bit）vs F3（Vol2 3-bit）→ **Vol2 胜**。
- MISCCFG：我先说"伪解码"→ C 用 Vol2 p.1106 证明字段真实 → **更正为"字段真、比较错"**。
- E 的 2.377 s：H 引的是旧稿；最终版已改 → **以最终版为准**，但 SD 混杂仍成立。

---

## 4. 因果链（scope-limited，更新）

```text
GPP_E4: PMODE=0, GPIO input, level, active-high, SCI, TXDIS=1, RXSTATE=1
  -> GPI_GPE_STS.bit4=1 (RW/1C sticky), GPI_GPE_EN.bit4=1
  -> community 2-tier OR -> PCH GPE0 0x6F (GPE0_STS[127:96].bit15)
  -> PCH GPE0_EN.bit15=1 -> SCI
  -> ACPICA: _L6F -> AL6F (只处理 PSWP/WLWK/WWKP/PSW2，不处理 E4)
  -> ACPICA 清 PCH STS、条件重开
  -> GPIO OR 仍为 1 -> 再触发
  -> 观测速率 360.8/s = OS/ACPICA 派发环速率（不是信号频率）
```

**证据等级**：机制 **L2**；"E4 是当前唯一/主要物理源" **L3**（没有同 boot 的 clear-source 测试）；
板级网络 **L3/unknown**。

**新增的天然对照（L1）**：5.5 s 窗口内 PCH `EN7=0` → `gpe6F` 0 次，而 pad 仍高、`GEN4=1`。
这证明"关通道"确实能停本地派发，也证明"暂停 ≠ 源停止"。

---

## 5. 决定

**C 继续，B1 NO-GO，本阶段不做任何硬件干预。**

下一步顺序（全部需要单独授权）：

1. **P5-A（推荐，零寄存器风险）**：可启动 C 备份（双介质）+ USB test ESP + 回滚演练。
2. **P5-B（条件）**：若仍追求 B1，做**一次**重新设计的 5–10 min 只读调查
   （flags/dmesg/同 boot GEI+GPIO_CFG/SANV、`rtsx` runtime PM、可选 1–2 kHz burst；
   **日志写 tmpfs，不写 SD**）。
3. **P5-C（写，需单独授权）**：T4a no-op → GEN4=0/restore；判据按 E + 本报告 Q6 的三条补充。
4. **P5-D（macOS，需单独授权）**：Layer 1 →（效力证明）Layer 2 →（必要时）Layer 3。
5. **P5-E（物理）**：boardview/FFC continuity/同 SKU 对比——只有用户能做。

---

## 6. 文件与哈希

本目录最终文件：`PHASE5-REPORT.md`、`EVIDENCE-INDEX.md`、`CANDIDATE-TABLE.md`、
`DECISION-MATRIX.md`、`NEXT-ACTION.md`、`SHA256SUMS.txt`，以及 A–H 八份报告。
逐文件哈希见 `SHA256SUMS.txt`（本文件写完后统一生成；不修改任何 raw data）。
