# B — PCH GPE0 0x6F 暂停窗口分析（E3b-3）

> 只读分析。未写任何寄存器，未改 EFI/ACPI/BIOS/EC，未重启/进 Linux。
>
> **数据**：`phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/`（boot_id `<BOOT_ID>`；DSDT SHA256 `b97a49fa…b44c`；脚本 SHA256 `faf81fd7…d01`）。
> **源码**：本机运行的 Linux 6.18.60-1-lts（`run/e3b3.json`；B/C 运行的 `summary.txt` 同版本）；上游 `torvalds/linux` tag `v6.18` 的 `drivers/acpi/{osl.c,ec.c,sysfs.c,acpi/acpica/evgpe.c,acpica/hwgpe.c,acpica/evxfgpe.c}` 与 `drivers/char/mem.c`；本地 ACPICA 20260930（`Tools/acpica/acpica-unix-20260930/`）。
> **AML**：`run/acpi/DSDT`（SHA 同上）用 iasl 20260930 反汇编；稳定行号引用 `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`（同 BIOS 8.60，对象相同，行号 ±1–2）。
>
> **等级**：**L1** = 本目录原始观测/寄存器/时间戳/脚本行；**L2** = 公开源码、ACPI 规格、Intel 数据手册；**L3** = 本机归因/机制推断（有源码路径与本机数据，但无 dmesg/trace 直接证明）；**L4** = 跨模型类比、DSH 报告、未验证假设。

---

## 0. 结论（先给）

1. **暂停是真实的，不是采样伪影。** 5.45–5.55 s 内 `gpe6F` 0 次 dispatch（按 360.8/s 期望 ~1800 次），同一窗口 `gpe6E` 与 `sci` 都 +105（21.1/s）；PCH `GPE0_STS` 0x6F bit=1、`GPE0_EN` 0x6F bit=0；E4 的 `RX=1`、`STS4=1`、`GEN4=1` 全程不变。**状态是 B：E4 仍 asserted，共享 GPE 通道被关**，不是 A（E4 源停止），也不是 C（采样/计数伪影）。
2. **观测窗口 = 23:35:31.671654 → 23:35:37.171075 = 5.499421 s**（严格括号 5.449–5.550 s）。"5 s" 只是 PCH 采样阶段本身（4.971617 s）；**"≥7.3 s" 不成立**（把 baseline 的 elapsed `t=29.843` 当成 wall second，见 §1.2）；**"2.2 s gap" 在 raw CSV 中不存在**（实测阶段间 gap = 0.377158 s）；**10 s recheck 不在 raw 文件，probe 脚本也没有该阶段**（见 §1.2）。
3. **正常的 ACPICA dispatch 窗口约 2.6–2.8 ms**：本机 storm 360.8/s → 2.77 ms/event；04 文档的 374 样本中 91.2% 为 `STS enabled`（硬件 EN=0、软件 enable_for_run=1），即每 dispatch 的 disable 窗口。5.5 s 约是它的 **2000 倍**；把它称为 "normal ACPICA dispatch window" 在数量上被排除。
4. **机制排序（重要）**：
   - **M2（首选，最佳支持）**：GPE 的 **runtime enable reference 降到 0**（`acpi_disable_gpe` → `acpi_ev_remove_gpe_reference`），`enable_for_run=0`，硬件 EN=0，直到 `acpi_enable_gpe` 重新加 reference。`acpi_setup_gpe_for_wake()` 会在 `_PRW` 枚举时**主动 drop 掉 auto-enable reference**，所以 0x6F 的 EN 可以跟随某个 `_PRW` 设备的 runtime/wake reference 开/关，持续任意秒数。注意 source/enabler 分离：E2E3 的拔卡实验已证明 **SD 卡/RTS522A 不是 0x6F 的源**（拔卡 storm 不变，`E2E3_SUMMARY.md:20`）；RTS522A 在 `RP08`（`00-EXECUTIVE-SUMMARY.md:110`），是 `_PRW`/PSW2 enabler 路径的候选，不是源。B/C 两个既有 raw 运行的 5 s/9 s 暂停正是 `gpe6F_flags = "STS disabled"`（软件 disabled），这是 M2 的直接签名。
   - **M1（有效备选，未证）**：method GPE 的 **dispatch-disable + 异步 `_L6F`/finish 延迟**。`acpi_ev_gpe_dispatch()` 先清 EN，再把 `_L6F` 排到 `kacpid_wq`（单线程、CPU0）；方法结束后还要经 `kacpi_notify_wq` 的 `acpi_ev_asynch_enable_gpe` 才 `acpi_ev_finish_gpe()` 条件重开。任一阶段被拖 5.5 s，就会得到同样的 `EN=0/STS=1/count=0`。但 `_L6F`/`AL6F`/`ISME`/`SHPO`/`CAGS` 的 AML 体都是短 MMIO/GNVS 操作，**没有一个 5.5 s 的自然后果**；若成立，需要另一个 GPE method（0x61/0x62/0x66 或 0x68–0x6F 之外的字节，未采样）或 notify handler 阻塞单线程队列。
   - **判别字段**：暂停时 `/sys/firmware/acpi/interrupts/gpe6F` 的 flags 词。M1 = `STS enabled`（`enable_for_run=1`，只是硬件 EN=0）；M2 = `STS disabled`（`enable_for_run=0`）。E3b-3 的 CSV 只存了计数（`parse_counter` 只取第一个 token），**没有存 flags**；所以 E3b-3 本身不能 100% 判 M1/M2，但 B/C raw 的同一机器/同一内核对“长暂停”给出的签名是 M2（§4.3–4.5）。
5. **`EN byte 0x62` 不是 wake mask 的证据**：0x62 = 0b0110_0010 = {0x69, 0x6D, 0x6E}，正好是 0x68–0x6F 中有 AML method 或 handler 的三个（`_L69`、`_L6D`、EC `_GPE=0x6E`）；0x6F（`_L6F`）是唯一缺的，正是暂停对象。**0x62 是字节值，不是 GPE 0x62**。macOS 的 halt-armed 集合同样是 {0x69,0x6D,0x6E}，所以两种解释都“看起来对”；判别证据见 §3.2。
6. **地址/位/块映射正确**：FACP `GPE0_BLK=0x1860`、`LEN=0x20` → GPE 0x6F = offset 0x0D、bit7 → **STS 0x186D / EN 0x187D**。`/dev/port` 读是 `inb`，对 RW1C 的 STS / RW 的 EN 无副作用；而且**暂停开始早于第一次 PCH read 约 0.54 s**，PCH 采样不可能是起因。
7. **对 GEN0 precise-mask 实验**：这种自发暂停会产生 **false positive**（mask 后 count=0 可能只是又一次 M2 暂停）。实验必须同时记录 **community `GPI_GPE_EN` bit4**、**PCH `GPE0_EN` bit7**、**sysfs flags** 和时间戳，并要求 GEN0 后 **community EN4=0 且 PCH EN7=1**；否则无法与 M2 区分（§7）。

### 0.1 对三项 check 的逐条核对

| Check | 核对结果 | 证据/位置 |
|---|---|---|
| 1. onset 不是 5 s；0.15 s tail；gap；7.3 s | **部分修正**：0.15 s tail 成立（0.150646 s）；5 s 只是 PCH 阶段（4.971617 s）；onset 在 baseline 内（31.621–31.722），冻结 5.449–5.550 s；**"≥7.3 s" 不成立**（7.328 = 37.171−29.843 的 t/wall 混算）；**2.2 s gap 不在 raw**（实测 0.377158 s）；脚本在 gap 内无 ACPI 调用/sysfs 写，只有 O_RDONLY 打开 `/dev/port` | §1.1–1.3 |
| 2. EN=0x62 是 normal runtime minus 0x6F | **成立**：0x62={0x69,0x6D,0x6E}；DSDT 的 consumer 正好是 `_L69`/`_L6D`/EC 0x6E；`_L6F` 是唯一缺的；macOS halt-armed 集合同样是这三个，但 0x6F 平时 360/s + `_L6F` 存在，排除“永久 wake mask”；判别需 flags 的 `enabled` vs `wake_enabled` | §3.1–3.2 |
| 3. kacpid_wq 机制 | **源码成立，归因未证**：v6.18 `evgpe.c:757–765/817–829` + `osl.c:1137–1146/1697`；re-enable 是第二跳 `kacpi_notify_wq`（`evgpe.c:526–527`）；EC 0x6E 是 `acpi_install_gpe_raw_handler`（`ec.c:1497–1499`）→ raw 分支（`evgpe.c:699–719`），不是 `ACPI_REENABLE_GPE`；L2 源码 / L3 本机；B/C raw 的长暂停是 `STS disabled`，更支持 M2 | §4.2–4.5 |

---

## 1. L1 原始时间线

### 1.1 精确表

| 事件 | CSV `t` (s) | wall UTC | `gpe6F` | `gpe6E` | `sci` | 证据 |
|---|---:|---|---:|---:|---:|---|
| baseline 第 1 行 | 0.000 | 23:35:01.828777 | 166405 | 15655 | 181680 | `sample-baseline.csv` 行 2 |
| baseline 最后一个“有变化”的前一采样 | 29.793 | 23:35:31.621432 | 177214 | 16280 | 193093 | CSV 行 596 |
| **最后一次观测到 gpe6F 变化** | **29.843** | **23:35:31.671654** | **177227** | 16280 | 193106 | CSV 行 597（+13） |
| **第一个冻结采样** | **29.893** | **23:35:31.721878** | **177227** | 16280 | 193106 | CSV 行 598 |
| baseline 结束 | 29.994 | 23:35:31.822300 | 177227 | 16280 | 193106 | CSV 行 600（最后一行） |
| 阶段间 gap 结束 / PCH 第 1 行 | 0.000 (pch) | 23:35:32.199458 | 177227 | 16301 | 193127 | `sample-pch.csv` 行 2 |
| PCH 最后一行 | 4.972 | 23:35:37.171075 | 177227 | 16406 | 193232 | CSV 行 101 |
| **观测到的冻结** | — | 31.671654 → 37.171075 | **Δ0** | **Δ+105** | **Δ+105** | 算术 |

- baseline：599 行，dt 实测 0.050055–0.050244 s，总 span 29.993523 s；`gpe6F` 166405→177227，Δ10822，率 **360.805/s**；598 个相邻对中 595 个 advancing，**仅最后 3 个不 advancing**（29.843→29.893→29.943→29.994 均为 177227）。也就是说：**在 29.843 之前没有任何 50 ms 级停顿**，onset 是尖锐的。
- onset 严格括号：`(31.621432, 31.721878]`。最后一段 50 ms 只增加了 +13（平均 ~18），若事件均匀，停止点约在 31.621432 + 13/18×0.050 ≈ **31.657**，即 baseline 结束前约 **0.165 s**。这是一个估计；可证明的区间是上述括号。
- **baseline tail = 31.822300 − 31.671654 = 0.150646 s**（3 个采样），与“0.15 s baseline tail”一致。
- **阶段间 gap = 32.199458 − 31.822300 = 0.377158 s**；在这 0.377 s 内 `gpe6E` 16280→16301（+21）、`sci` 193106→193127（+21）、`gpe6F` 177227→177227（**+0**）。所以冻结**跨越了阶段边界**，不是 PCH 阶段造成的。
- PCH：100 行，span 4.971617 s（nominal 5.0）；`gpe6F` 恒 177227；`gpe6E` 16301→16406（+105，**21.12/s**）；`sci` 193127→193232（+105，**与 gpe6E 逐事件相等**）；`pch_sts_6f=1` 100/100；`pch_en_6f=0` 100/100；`pch_sts_byte=0x80` 100/100；`pch_en_byte=0x62` 100/100；`pch_error` 全空。
- `gpe6E` 是**突发式**的：PCH 内 10 次变化，均为 +5 然后 +16，周期 ~1.004 s（33.003/34.007/35.011/36.016/37.020 的 +5，随后 +0.1 s 的 +16）。baseline 同样是 ~1.0 s 的突发网格（以 +5/+16 为主，25.18/26.18/27.18/28.18/29.19…）。这不是随机噪声，而是 EC/SCI 侧的周期性事件；**它证明 SCI IRQ 与 ACPI dispatch 在暂停期间仍然活着**。
- `gpe6F` 每 5 s 的增量：1801, 1805, 1799, 1780, 1801, 1744（最后一箱被 0.15 s 的停止截掉 ~57 个），与 360/s 稳定一致。没有渐变/减速，是**开关式**停止。

### 1.2 四个数字的独立核对（含用户提出的 7.3 s / 2.2 s）

| 说法 | 原始数据核对 | 结论 |
|---|---|---|
| 0.15 s baseline tail | 31.822300 − 31.671654 = **0.150646 s**；最后 3 个采样 177227 | ✅ 成立（L1） |
| 2.2 s gap | raw 中唯一阶段间 gap = 32.199458 − 31.822300 = **0.377158 s**；没有 2.2 s 的空洞；baseline 内部 dt 最大 0.050244 s，PCH 内部 0.050264 s | ❌ raw 不支持；若 DSH 报告指“PCH 结束到缺失的 10 s recheck 开始”的延迟，只能是 L4 上下文，不能用于冻结时长 |
| 5 s PCH | 100 行 × 0.05 s nominal；实际 span **4.971617 s** | ✅ 成立，但只是冻结窗口的一部分 |
| 10 s recheck（Δ3632） | `run/`、`fingerprint/`、`plan/` 均无该文件；`e3b3_readonly_probe.py` 的参数只有 `--seconds 30`、`--pch-seconds 5`（L1524–1526），**没有 recheck 代码/阶段**；`run/e3b3.txt` 在 PCH summary 后结束 | ❌ 不在 raw；只能标 DSH-report context（L4） |
| “≥7.3 s” | 7.328075 s 正好 = 23:35:37.171075 − **29.843**。但 29.843 是 baseline 的 **elapsed `t`**，其 wall = 23:35:31.671654；正确差 = **5.499421 s** | ❌ 数值来自 t/wall 混算，误差 1.829 s；raw 支持 **5.45–5.55 s**，不是 ≥7.3 s |

> 备注：如果 10 s recheck 真的在 PCH 结束后 2.2 s 才开始（L4 假设），冻结的**总时长上限**可能是 31.672 → (37.171+2.2) ≈ 7.7 s；但 recheck 的首个计数没有 raw，无法把“≥7.3 s”当下界。**能证明的下界是 5.449 s**（第一个冻结采样到 PCH 结束），**用最后变化算是 5.499 s**。

### 1.3 脚本在 baseline 结束到 PCH 开始之间做了什么

`e3b3_readonly_probe.py` 的顺序（L1，脚本行）：

1. baseline `sample()` 返回前 `f.flush(); f.close()`（L1342–1344），CSV 落在 `<SD_MOUNT>`（`lsblk.txt`：`mmcblk0p1` vfat `<SD_LABEL>` → `<SD_MOUNT>`）。
2. `analyze(rows)`（L1348–1445）：纯 Python，遍历 599 行，无 ACPI/寄存器访问。
3. `out("  summary=…")` / `out("  interpretation=…")`（L1800–1801）：打印/写入文本（stdout 可能也重定向到 SD）。
4. 进入 PCH 分支：`out("\nPCH GPE0 0x6F direct read feasibility (/dev/port)")`，`pch_reader = PchReader()`（L1806–1810）；`PchReader.__init__` 只做 `os.open(path, os.O_RDONLY)`（L424–429）；`sample()` 打开新的 PCH CSV、写 header（L1271–1274），第一行在 32.199458。

因此这 0.377 s 内**没有任何 `acpi_*` 调用、没有 `/sys` 写、没有 `/dev/mem` 或 `/dev/port` 写**；唯一的新硬件动作是 **O_RDONLY 打开 `/dev/port`**（真正第一次 `pread` 发生在第一行的 MMIO/counter 读之后，约 32.1995）。冻结在 31.66–31.72 已经开始，**早于**这次 open/read；所以**暂停不是脚本/PCH 采样触发的**（L1）。阶段边界与 onset 的接近（~0.5 s）是巧合或外部事件；脚本在 onset 时刻没有 ACPI 动作。

> 要注意的相关性（不是因果）：CSV 写在 `mmcblk0`（RTS522A SD reader，`10EC:522A`，位于 `RP08`——`00-EXECUTIVE-SUMMARY.md:110`）。E2E3 的拔卡实验已证明 **SD 卡/RTS522A 不是 0x6F 的源**（`E2E3_SUMMARY.md:20`）；它是 RP08 `_PRW`/PSW2 这条 **enabler** 路径的候选（PSW2 本身 STS/GEN=0，`ISME=0`，`E2E3_SUMMARY.md`）。baseline 的周期 flush 在 31.32，close 在 31.87（onset 之后），所以“SD 写入空闲 → runtime PM”只能作为 L4 触发候选，不能解释 onset 的精确时刻；而且 31.87 的 close 并没有恢复 storm。

---

## 2. 地址 / 位 / 块映射（含 `EN byte=0x62` vs bit7，`STS=0x80`）

### 2.1 FACP 与偏移（L1）

`Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl`：

- L39：`GPE0 Block Address : 00001860`
- L45：`GPE0 Block Length : 20`
- L147–152：GPE0 GAS = `Space ID 01 [SystemIO]`、`Address 0x1860`、`Encoded Access Width 01 [Byte Access:8]`

我另外直接解析 raw `run/acpi/FACP`（276 字节，sig `FACP`）：offset `0x50` = `0x1860`，offset `0x5C` = `0x20`，`PM1a_EVT_BLK = 0x1800`。与 DSL 一致（L1）。

GPE0 块布局（ACPI：STS 在前，EN 在后，各 `LEN/2`）：

```
STS: 0x1860 .. 0x186F   (16 bytes, GPE 0x00..0x7F)
EN : 0x1870 .. 0x187F   (16 bytes, GPE 0x00..0x7F)

GPE 0x6F: 0x6F >> 3 = 0x0D; 0x6F & 7 = 7
  STS byte = 0x1860 + 0x0D = 0x186D, bit7
  EN  byte = 0x1870 + 0x0D = 0x187D, bit7
```

脚本常量与注释完全一致：`PCH_GPE0_STS_6F = 0x186D`、`PCH_GPE0_EN_6F = 0x187D`，注释“FACP GPE0_BLK=0x1860, length 0x20 … Phase-3 verified”（`e3b3_readonly_probe.py` L93–97）。**地址/位映射正确**（L1 arithmetic + L2 FACP/ACPI）。

### 2.2 `EN byte 0x62` 与 `STS byte 0x80` 的位含义

字节 `0x187D` 覆盖 GPE **0x68–0x6F**，bit0=0x68 … bit7=0x6F：

- `pch_en_byte = 0x62 = 0b0110_0010` → bit1=0x69、bit5=0x6D、bit6=0x6E；bit7(0x6F)=0。
- `pch_en_6f = (0x62 >> 7) & 1 = 0`。正确。
- `pch_sts_byte = 0x80 = 0b1000_0000` → bit7=0x6F；`pch_sts_6f = 1`。正确。

**关键澄清**：`0x62` 是**字节值**，不是“GPE 0x62”。GPE 0x62 在另一个字节（STS 0x186C / EN 0x187C 的 bit2；`_L62` 在 DSDT:28704），与本讨论无关。把 `0x62` 读成 GPE 0x62 会得出完全错误的 consumer 清单。

### 2.3 两级 gate：community 与 PCH 不是同一个寄存器

| 层级 | 地址 | 位 | 暂停时 | 含义 | 证据 |
|---|---|---|---:|---|---|
| GPIO community GPE STS | `0xFD6A014C` | bit4 (E4) | **1** | GPP_E_4 的 `GPI_GPE_STS`（sticky W1C） | `sts=0x14` bits[2,4]；`e3b3.txt` L54 |
| GPIO community GPE EN | `0xFD6A016C` | bit4 (E4) | **1** | `GPI_GPE_EN`，pad 级 GPE 使能 | `en=0x10010` bits[4,16] |
| PCH GPE0 STS | `0x186D` | bit7 (0x6F) | **1** | tier-2 master `GPIO_TIER2_SCI_STS`（所有 tier-2 `sci_wake` 的 OR） | `pch_sts_byte=0x80` |
| PCH GPE0 EN | `0x187D` | bit7 (0x6F) | **0** | OS/ACPICA 控制的全局 GPE 使能 | `pch_en_byte=0x62` |

**PIN-IDENTITY.md 的 “GPE EN 0x6F bit=1” 有歧义**：如果它指 GPIO community 的 `GPI_GPE_EN` bit4，则在本窗口内是 1（正确）；如果它指 PCH `GPE0_EN` bit7，则在本窗口内是 0（错误）。两者不是同一个 gate；下表把两者分开。两个 gate 串联：community EN4=1 允许 tier-2 pad 把 STS 置位；PCH EN7=0 阻止它变成 SCI/dispatch。这正好解释了“pad 仍高、STS 仍 1、count 不涨”。

> 0x6F 是 **tier-2 master**（`0x6F = 96 + 15`；Intel Vol2 §4.2.13/4.2.14；EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`；见 `F3-intel-pinmap.md` §6.1–6.2）。所以 STS 0x6F=1 只证明“某个 tier-2 pad 的 `sci_wake` OR 为 1”，**不单独证明 E4 是唯一源**；E4 的 `RX=1/STS4=1/GEN4=1` 是本机的直接候选证据（L2/L3）。本报告的分类 B 只要求“E4 仍 asserted 且共享通道被关”，不要求 E4 是唯一源。
>
> 另注意：`RX=1` 只证明 **pad 电平仍高**（外部驱动/板上拉/strap 都可能；F3 已说明无内部上拉）。它不区分“设备仍在驱动”与“板上拉保持高”；但对 level GPE 而言，条件就是电平高，所以 pad 侧没有变化，暂停发生在 PCH gate。

### 2.4 `/dev/port` 读是否有副作用

- `PchReader.read` = `os.pread(fd, 1, port)`，fd 是 `O_RDONLY`（L424–443）。
- 内核 `read_port()` 对每个字节执行 `inb(i)`（Linux v6.18 `drivers/char/mem.c:369–378`）；这是普通 I/O 读，不经过 ACPI GPE lock，不写寄存器。
- PCH `GPE0_STS` 是 RW1C：**读不清除**，只有写 1 才清；`GPE0_EN` 是 RW：读无副作用（L2，ACPI/Intel；F3 §6.2）。因此 0x186D/0x187D 的 `pread` 不会关 GPE。
- 经验排除：onset 31.66–31.72 早于第一次 PCH `pread`（~32.1995）约 **0.54 s**；baseline 完全没读 PCH，已经在 31.72 冻结。**PCH 读不可能造成 onset**（L1）。
- 读序列是 STS 然后 EN 两次独立 `pread`，不是原子对；理论上可撕裂，但 100/100 行 `0x80/0x62` 完全稳定，且 `pch_error` 空，排除撕裂/读错误（L1）。
- 交叉校验：`0x62` 的位集合与 DSDT 的 consumer 清单（§3）精确吻合；如果地址错，不会这么巧（L2）。

---

## 3. GPE 0x68–0x6F 的 consumer 清单（check 2）

### 3.1 DSDT/SSDT 实测

对 `run/acpi/DSDT` 与 SSDT1–11、dynamic_SSDT12–19 全部反汇编后 grep `Method (_L6x` / `_E6x`：

| GPE | 0x187D 的 bit | DSDT/SSDT consumer | 暂停时 EN | 说明 |
|---|---:|---|---:|---|
| 0x68 | 0 | 无 | 0 | 无 method/handler |
| **0x69** | 1 | `_L69`（DSDT.dsl:27837，level，Serialized） | **1** | USB Type-C/TRP HPME 等（`Notify`） |
| 0x6A | 2 | 无 | 0 | — |
| 0x6B | 3 | 无 | 0 | — |
| 0x6C | 4 | 无 | 0 | — |
| **0x6D** | 5 | `_L6D`（DSDT.dsl:27705，level） | **1** | XHCI/HDAS/GLAN/CNVW/XDCI `GPEH()` |
| **0x6E** | 6 | **EC `_GPE=0x6E`**（DSDT.dsl:93322）；无 `_L6E`/`_E6E` | **1** | Linux EC driver 安装 **raw GPE handler**（§4.4） |
| **0x6F** | 7 | **`_L6F`**（DSDT.dsl:28729，level） | **0（暂停）** | `AL6F`（SSDT-5.dsl:2905）+ 条件 `P0L6..P3L6`（SSDT-2.dsl:1517…） |

- 全部表里 **没有 `_E6x`**（0x60–0x6F 的 edge method），也没有 `_L68`/`_L6A`/`_L6B`/`_L6C`/`_L6E`。
- 另有 `_L61`（27948）、`_L62`（28704）、`_L66`（28720）、`_L73`（27701）、`_L72`（28772），但它们属于别的字节，**不影响 0x187D 的 0x62**。它们可以在 M1 里作为“别的 GPE method 阻塞单线程 kacpid_wq”的候选（§4.2），但与 EN 字节的解释无关。
- `_L6F` 体：先 `If (CondRefOf(\_GPE.AL6F)) AL6F()`；再 `If (CPRT==1)` 才调 `P0L6..P3L6`。`AL6F` 检查 `ISME(PSWP/WLWK/WWKP/PSW2)`，命中才 `SHPO`/`Notify`/`CAGS`；`ISME` 读 `GPI_GPE_STS & GPI_GPE_EN`（DSDT:10820），`SHPO` 写 GPIO PM（10705），`CAGS` 对命中的 pad 写 W1C `STSX`（10791）。**没有 E4 分支，没有 EC 调用，没有 `Sleep`**。这支持“E4 是 orphan GPE，AML 不清它”，也说明 `_L6F` 本身没有天然的 5 s 长路径。
- `GGPE`（DSDT:10431）对非 direct group 返回 **0x6F**；RP08 `_PRW` 走 `GPRW(GGPE(PSW2),4)`（DSDT:8533），还有 RP03/04/05 的 `PSWP/WLWK/WWKP`（8519/8561/8572 等）。所以 0x6F 是这些 `_PRW` 的 wake GPE（L2）。

### 3.2 `EN=0x62` 是“正常 runtime 减去 0x6F”，还是 wake mask？

**结论：两种都“形式上”与 0x62 相符，但证据强烈偏向“正常 runtime consumer 集减去 0x6F”。**

支持“正常 runtime minus 0x6F”：

1. `_L69`/`_L6D`/EC 0x6E 正好是 0x68–0x6F 中仅有的三个 consumer；`_L6F` 是第四个。ACPICA 在 GPE block init 时会把有 `_Lxx`/`_Exx` 的 GPE **auto-enable**（`evgpeblk.c:478–515`，`AcpiEvAddGpeReference`），所以正常 runtime 的 enable_for_run 集就是这些 method/handler；0x6F 正常也应在内。
2. 0x6F 在暂停前 `gpe6F` = **360.8/s**、暂停后（DSH 10 s recheck）≈363/s：**0x6F 平时是启用的**。一个静态的 wake mask 若永久排除 0x6F，无法解释这个 storm。
3. 暂停期间 EN 字节 = {0x69,0x6D,0x6E}，只缺 0x6F；这与“0x6F 正处于 dispatch/ref-drop 的临时 EN=0”一致，而不是“整组被换成 wake mask”。

支持“wake mask”的表面证据：

- macOS 的 halt-armed 集合是 **0x69/0x6D/0x6E**（`D-macos-precise-mask.md:351`，L3），与 0x62 完全一样；0x6F 被 macOS 作为“Last wake source”另算（`C-compat-matrix.md:150`）。
- 0x6F 确实是 `_PRW`/`GGPE` 的 wake GPE（§3.1）。所以“0x62 是 wake 集”在字面上也说得通。

**判别证据（未来只读一次即可定案）**：

| 观察 | 若为“runtime minus 0x6F” | 若为“wake mask” |
|---|---|---|
| `/sys/firmware/acpi/interrupts/gpe6F` flags（正常时） | `enabled`（enable_for_run=1）或 `wake_enabled`（若只有 wake ref） | `wake_enabled`（或 `disabled` 当 wake 未 arm） |
| `gpe6F` 计数在正常时 | ~360/s | 0（除非 wake 事件） |
| `gpe69/gpe6D/gpe6E` flags | `enabled`（runtime） | `wake_enabled` |
| `_L6F` 是否存在 + 计数历史 | 存在且平时 storm → 0x6F 平时 enabled | 存在但只在 wake 时 enabled；与 360/s 矛盾 |

本机已经有的两条硬证据（0x6F 平时 360/s；`_L6F` 存在且 auto-enable 路径存在）已经足以否定“0x62 是永久 wake mask、0x6F 从不在 runtime 集里”。剩下唯一未定的，是**暂停期间** 0x6F 是 `enabled` 还是 `disabled`（M1 vs M2），这需要 flags 字段（E3b-3 没存）。所以：**0x62 本身不是 wake mask 的证据；它恰好是 consumer 集**。

---

## 4. ACPICA / Linux 机制（check 3）

### 4.1 count 与 EN 的语义（L1/L2）

- `gpe6F` 文件计数来自 `acpi_global_event_handler` → `gpe_count(gpe_number)`（`sysfs.c:611–641`）。
- ACPICA 只有在 `(status_reg & enable_reg)` 的对应位非零时才调用 global handler / `acpi_gpe_count++`（`evgpe.c:681–689`，`enabled_status_byte = status_reg & enable_reg; if (!(...)) goto error_exit;`）。
- **因此：count 增长本身证明“detection 瞬间 EN=1”；count 冻结 + STS=1 说明 EN=0 或没有 detection。** 单次 20 Hz 采到 `EN=0` **不是**“GPE 被禁用”的证据——正常 360/s storm 中，EN 在每 2.77 ms 周期里有 ~2.6 ms 是 0（04 文档 91.2% 的 `STS enabled` 样本）。E3b-3 的强证据是 **5 s 内 0 次增长**（期望 ~1800 次，Poisson p≈e^-1800），不是 `pch_en_6f=0` 本身。
- `gpe6E`/`sci` 在同一 5 s 内 +105，证明 SCI IRQ（FACP SCI=9，`FACP-1.dsl:27`）和 ACPI dispatch 仍然工作；0x6F 是**单 GPE** 的门控，不是全局 SCI mask/IRQ storm mitigation。

### 4.2 M1：dispatch-disable + 异步 method + 两个单线程队列（L2 源码；L3 本机）

Linux 6.18 `drivers/acpi/acpica/evgpe.c`：

1. `acpi_ev_gpe_dispatch()`（L748）在 dispatch 前**无条件**清 EN：
   - L757–765：注释 “Always disable the GPE so that it does not keep firing before any asynchronous activity completes…”，`acpi_hw_low_set_gpe(gpe_event_info, ACPI_GPE_DISABLE)`。
   - L789：`disable_for_dispatch = TRUE`。
2. method 分支（`ACPI_GPE_DISPATCH_METHOD`，`_L6F` 就是这种）：
   - L817–829：`acpi_os_execute(OSL_GPE_HANDLER, acpi_ev_asynch_execute_gpe_method, gpe_event_info)`。
   - `osl.c:1137–1146`：`OSL_GPE_HANDLER` → `queue_work_on(0, kacpid_wq, ...)`；注释明确“always queueing on CPU 0”。
   - `osl.c:1697`：`kacpid_wq = alloc_workqueue("kacpid", 0, 1)` → **max_active=1**，per-CPU，CPU0 pinned。
3. 方法执行完（`evgpe.c:526–527`）→ `acpi_os_execute(OSL_NOTIFY_HANDLER, acpi_ev_asynch_enable_gpe, ...)` → `kacpi_notify_wq`（`osl.c:1134–1136, 1698`）。
4. `acpi_ev_finish_gpe()`（L578–600）：level GPE 先 `acpi_hw_clear_gpe()`，再 `acpi_hw_low_set_gpe(..., ACPI_GPE_CONDITIONAL_ENABLE)`；conditional enable 只在 `enable_mask`（`enable_for_run`）位仍为 1 时真正写 EN=1（`evgpe.c:37–63`，`hwgpe.c` 的 `acpi_hw_low_set_gpe`）。
5. 因此 **EN=0 窗口 = kacpid 排队 + `_L6F` 执行 + kacpi_notify 排队 + finish**；正常 ~2.6 ms（04 文档；本机 360.8/s → 2.77 ms）。若任一阶段被拖 5.45 s，就会得到 E3b-3 的 `EN=0/STS=1/count=0`。

**为什么 5.45 s 的 M1 在本机不自然**：

- `_L6F`/`AL6F`/`ISME`/`SHPO`/`CAGS` 都是短 MMIO/GNVS 操作，无 EC、无 `Sleep`、无长循环（§3.1）。一个 `_L6F` 调用本身没有 5.45 s 的来源。
- `_L6F` 是 `NotSerialized`，但它调用的 `CAGS`/`ISME`/`SHPO` 都是 `Serialized`（DSDT:10791/10820/10705）。如果另一个 AML 线程长期持有这些方法的 mutex，`_L6F` 可以在 mutex 上阻塞数秒；这同样属于 M1 的“method 延迟”，但需要另一个 consumer，当前未观测到。
- `kacpid_wq` 是单线程的：如果**另一个** GPE method 正在跑（例如 `_L61`/`_L62`/`_L66`，或 0x68–0x6F 之外字节的 GPE），它可以把 0x6F 的 method/finish 排在后面 5.45 s。但 PCH 采样只读了 0x186D/0x187D（0x68–0x6F），**没有读 0x1860–0x186C/0x186E–0x187F**，所以“别的 GPE 正在跑”既不能证明也不能排除。这是 M1 的**主要未采样缺口**。
- 另一个 M1 变体：`AL6F` 的 `Notify(RP03/04/05/08, 0x02)` 会把 notify 排到 `kacpi_notify_wq`；若某个 notify handler 慢，`acpi_ev_asynch_enable_gpe` 会排在它后面，EN 一直 0。这也未被采样证明。
- M1 的**签名**：`enable_for_run` 仍是 1（runtime reference 还在），只有硬件 EN 位被 dispatch 清 0。sysfs 行会显示 **`STS enabled`**（没有 `EN` token，软件 `enabled`）。这与“正常 dispatch 窗口”的 flags 完全相同，只有**持续时间**不同；所以仅凭 `pch_en_6f=0` 不能判 M1。

> 对用户引用的核对/修正：`evgpe.c:799–815` 的 `ACPI_GPE_DISPATCH_HANDLER` 分支确实在 handler 返回 `ACPI_REENABLE_GPE` 时直接 `acpi_ev_finish_gpe()`；但 **EC 0x6E 走的是 `ACPI_GPE_DISPATCH_RAW_HANDLER`**（`ec.c:1497–1499` 的 `acpi_install_gpe_raw_handler(..., ACPI_GPE_EDGE_TRIGGERED, ...)`），它在 `evgpe.c:699–719` 的 raw 分支被调用，**完全绕过** dispatch-disable/finish；handler 返回 `ACPI_INTERRUPT_HANDLED`（`ec.c:1327–1333`），不是 `ACPI_REENABLE_GPE`；EN 由 EC driver 自己用 `acpi_ec_enable_gpe`/`acpi_ec_disable_gpe`（`ec.c:347–375`，`acpi_set_gpe`）和 `acpi_ec_submit_request/complete_request`（`ec.c:380–396`）管理。**“0x6E 不受 kacpid_wq 影响”这个结论成立，但机制是 raw handler + driver-managed EN，不是 `ACPI_REENABLE_GPE`。**
>
> 另外，`OSL_GPE_HANDLER` 与 re-enable 并不在同一个队列：re-enable 是第二次 `acpi_os_execute(OSL_NOTIFY_HANDLER, ...)`（`evgpe.c:526–527`）→ `kacpi_notify_wq`。所以 M1 的窗口包含**两个**单线程队列的排队；用户引用的 L817–831 只是第一跳。

### 4.3 M2：GPE runtime enable reference 降到 0（L2 源码；L3 本机；B/C raw L1 类证据）

Linux 6.18：

- `acpi_disable_gpe()`（`evxfgpe.c:148–169`）→ `acpi_ev_remove_gpe_reference()`（`evgpe.c:206–235`）：`runtime_count--`；到 0 时 `acpi_ev_update_gpe_enable_mask()` 清 `enable_for_run`，并 `acpi_hw_low_set_gpe(..., ACPI_GPE_DISABLE)` → **EN=0，且保持 0**。
- `acpi_enable_gpe()`（`evxfgpe.c:92–131`）→ `acpi_ev_add_gpe_reference()`（`evgpe.c:159–192`）：第一个 reference 时 `acpi_ev_update_gpe_enable_mask()` + `acpi_ev_enable_gpe()` → EN=1。
- **`acpi_setup_gpe_for_wake()`（`evxfgpe.c:352–474`）在 `_PRW` 枚举时，如果 GPE 带 `ACPI_GPE_AUTO_ENABLED`，会显式 `acpi_ev_remove_gpe_reference()` 掉 auto-enable reference（L414–424），并设置 `ACPI_GPE_CAN_WAKE`（L461）。** 这就是“0x6F 的 EN 由某个 `_PRW` 设备的 runtime/wake reference 决定”的源码路径：一旦该设备 drop 最后一个 reference，0x6F 的 EN=0，可以持续任意秒；重新 `acpi_enable_gpe` 后 EN=1，storm 立刻回来。
- `sysfs.c` 的 flags 行（L695–730）：`EN` token = 硬件 EN 位（`ACPI_EVENT_FLAG_ENABLE_SET`）；`STS` = 状态位；`enabled/disabled` = **软件 `enable_for_run`**（`hwgpe.c:283`）；`wake_enabled` = `enable_for_wake`（`hwgpe.c:295`）；`masked` = `mask_for_run`（`hwgpe.c:289`）。**`disabled` 正是 `runtime_count==0` 的签名。**

**B/C raw 的直接签名（L1，同机 6.18.60-1-lts，不同 boot）**：

`E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/gpe-results/`：

- `B-removed/samples.csv`：t=0.0–4.002，`gpe6F = 432151` 不变，`gpe6F_flags = "STS disabled unmasked"`（硬件 STS=1、EN=0、软件 `enable_for_run=0`、unmasked）；`gpe6E_flags = "EN enabled unmasked"`，`gpe6E` 每秒 +21。t=5.003 起 `gpe6F_flags = "STS enabled unmasked"`，`gpe6F` 432393，随后 352/s。
- `C-returned/samples.csv`：t=0.0–8.004 同样 `"STS disabled unmasked"`、`gpe6F=536155` 冻结；t=9.005 起 `"STS enabled unmasked"`，536310，随后 352/s。
- 两个运行的 `summary.txt` 都写 `kernel: 6.18.60-1-lts`，`gpe6E` ~21/s。

**这就是 M2 的完整签名：单 GPE、software disabled、count 冻结数秒、`gpe6E`/SCI 继续、随后自动恢复。** B/C 的 5 s/9 s 分别与卡移除/插入相关；E3b-3 的 5.5 s 没有记录的卡事件，但**机制类型**相同：某个持有 0x6F reference 的 `_PRW` 设备 drop/re-add。注意 source/enabler 分离：E2E3 已证明 SD 卡/RTS522A **不是源**（拔卡 storm 不变，`E2E3_SUMMARY.md:20`）；RTS522A 在 RP08（`00-EXECUTIVE-SUMMARY.md:110`），RP08 `_PRW` → `GPRW(GGPE(PSW2),4)`（DSDT:8533）→ `GGPE` 返回 0x6F，所以它是 enabler 路径的候选。E3b-3 的触发可能是 RP08/reader runtime PM 的一次 toggle，也可能是别的 `_PRW` 设备；触发未证（L3/L4），机制是 L2。

### 4.4 EC 0x6E 为什么不受影响（L2 源码）

- `ec.c:1491–1504` `install_gpe_event_handler()`：`acpi_install_gpe_raw_handler(NULL, ec->gpe, ACPI_GPE_EDGE_TRIGGERED, &acpi_ec_gpe_handler, ec)`；`ec->gpe` 来自 DSDT `_GPE=0x6E`（`ec.c:1476–1479`；DSDT:93322）。
- `ec.c:1327–1333` handler：`acpi_ec_handle_interrupt(data); return ACPI_INTERRUPT_HANDLED;`（0x01，不是 `ACPI_REENABLE_GPE` 0x80；`actypes.h:1235/1239`）。
- `ec.c:1296–1313` `clear_gpe_and_advance_transaction()`：先 `acpi_clear_gpe()`（W1C 清 STS），再 `advance_transaction()`；`ec.c:347–375` 的 `acpi_ec_enable_gpe`/`acpi_ec_disable_gpe` 用 `acpi_set_gpe(..., ACPI_GPE_ENABLE/DISABLE)` 直接管 EN；`ec.c:380–396` 的 `acpi_ec_submit_request/complete_request` 在事务期间保持 reference。
- 结论：**0x6E 完全绕过 `acpi_ev_gpe_dispatch()` 的 disable/async finish 机制**，所以即使 `kacpid_wq`/`kacpi_notify_wq` 被 0x6F 的 method 堵住，EC GPE 仍能在 IRQ 级 dispatch 并按自己的事务节奏重开 EN。这解释了“0x6F 停、0x6E 继续”的不对称（L2）。
- EC storm 机制（`ec_storm_threshold=8`，`ec.c:133`；`acpi_ec_spurious_interrupt` → `acpi_ec_mask_events`，651–657；事务结束 `acpi_ec_unmask_events`，808–809）只作用于 **0x6E**，不是 0x6F；而且 0x6E 在暂停期间一直 `EN enabled`/+21/s，说明没有 EC storm mask 生效。排除“EC storm 顺手关了 0x6F”。

### 4.5 E3b-3 到底更像 M1 还是 M2？

| 证据 | M1（dispatch stall） | M2（ref drop） |
|---|---|---|
| 5 s 内 count=0 | ✅ | ✅ |
| PCH EN7=0 | ✅ | ✅ |
| PCH STS7=1 | ✅（level，method 未 finish，STS 未清） | ✅（sticky/level，未 handle） |
| software `enable_for_run` | **1** → flags `STS enabled` | **0** → flags `STS disabled` |
| 正常时长 | 2.6–2.8 ms；5.5 s 需异常 method/queue | 任意时长；由外部 reference 决定 |
| 本机同类长暂停的 raw 签名 | 未观测到 5 s 的 `STS enabled` 暂停 | B/C raw 的 5 s/9 s 全是 `STS disabled` |
| `_L6F` body | 短，无 5.5 s 来源；需别的 GPE method/notify 堵队列 | 不需要 method 运行 |
| 触发 | 恰好一次 dispatch（360/s 下随时可能） | 一次 `acpi_disable_gpe`（设备 runtime PM/_PRW） |

**判定：M2 是本机长暂停的最佳支持假设；M1 是有效但未证的备选。** 依据是 B/C raw 的直接 flags（`STS disabled`）——同一机器、同一内核、同类 5 s/9 s 单 GPE 暂停；E3b-3 只缺了 flags 字段。**不能**把 E3b-3 的 `pch_en_6f=0` 单独当作 M1 或 M2 的证明：正常 360/s storm 中 20 Hz 采样本来就有 ~91% 概率读到 EN=0；真正的证明是 5 s 的 count 冻结。M1 的 L2 源码路径成立（用户要求的 kacpid_wq 不对称确实存在），但**本机 5.5 s 的 M1 需要一个未观测到的 method/queue 阻塞**，而 M2 有 B/C 的直接同类签名。两者都是 **L2 源码 + L3 本机归因**；M2 额外有 B/C 的 **L1 类证据**（不同 boot，不能直接替代 E3b-3 的 flags）。

---

## 5. 排除表（A / B / C / D）

| 假设 | 预测 | 实测 | 判定 | 等级 |
|---|---|---|---|---|
| **A. E4 源停止** | `RX` 0；pad 电平低；level GPE 自然 deassert；STS 可能仍 sticky 但 RX=0 | `rx=1` 100/100；`padcfg0=0x80102`、`padcfg1=0x30`、community `sts=0x14`、`en=0x10010` 全不变 | **排除**：源仍 asserted（live RXSTATE） | L1/L2 |
| **B. E4 仍 asserted，共享 GPE 通道被关** | RX=1；community EN4=1；PCH EN7=0；count 0；gpe6E/SCI 继续 | 全部命中 | **成立（观测状态）** | L1 |
| **C. 采样/计数伪影** | 计数器/寄存器读错；PCH 地址错；读有副作用；阶段边界造成 | 地址正确（FACP 0x1860/0x20 → 0x186D/0x187D）；`pch_error` 空；100/100 稳定；count 冻结在 baseline 内已开始（早于 PCH 0.54 s）；sysfs count 与 /dev/port 独立一致；gpe6E/SCI 正常 | **排除** | L1/L2 |
| **D. 其他（SMM/固件写 PM1_EN）** | SMM 直接写 PCH GPE0_EN；EC 越权；PCH 自动 storm mask | 无 SMI/固件证据；PCH EN 是 OS RW 位；EC 走 eSPI 无 PM I/O；PCH 无 auto-clear 文档 | **未验证，低优先**；保留为 residual | L4 |
| M1（dispatch stall） | software enabled、EN=0、count 0、自动恢复 | 与 E3b-3 兼容；但无 5 s 级同类 raw 签名；`_L6F` 短 | **备选，未证** | L2/L3 |
| M2（ref drop） | software disabled、EN=0、count 0、外部 re-add 后恢复 | B/C raw 5 s/9 s 完全命中；E3b-3 缺 flags | **首选，L3（E3b-3）** | L2/L3 + B/C L1 |
| 全局 SCI mask / IRQ storm mitigation | gpe6E 也会停；sci 不增 | gpe6E +105、sci +105 | **排除** | L1 |
| EC storm 关闭 0x6F | EC GPE 0x6E 也会被 mask | 0x6E `EN enabled` +21/s | **排除** | L1/L2 |
| `/dev/port` 读副作用 | onset 应在首次 read 之后 | onset 早于首次 PCH read ~0.54 s | **排除** | L1/L2 |

**状态与原因分开**：观测状态是 **B**（通道被关、源仍在）；**原因**是 OS 侧 GPE enable/dispatch 管理（M2 首选，M1 备选），不是 A/C。D（SMM/固件）没有证据，保留但低优先。

---

## 6. E4 与 PCH 是否“同步”

**不是真正同步；是同一循环迭代内的顺序子读。**

`sample()` 的行顺序（`e3b3_readonly_probe.py`）：

1. `row["t"]` / `wall_utc`（L1291–1294）——时间戳在**所有读之前**。
2. 6 个 MMIO 读：`PADCFG0`、`PADCFG1`、`STS`、`EN`、`HOSTSW`、`PADOWN`（L1296–1301）→ 解出 `rx/sts4/gen4/...`（L1302–1321）。
3. 3 个 sysfs 读：`gpe6F`、`gpe6E`、`sci`（L1324–1325，`parse_counter` 只取第一个 token）。
4. 2 个 `/dev/port` 读：`0x186D`、`0x187D`（L1326–1335）。

所以 **E4 的 `rx` 先读，PCH 的 `en` 后读**，中间隔着 3 个 sysfs 读；行内的 skew 约几十–几百 µs，不是零。20 Hz 是**行速率**，不是两条独立的 20 Hz 流；不要把它们称为“synchronized”。对 5.5 s 的稳态现象，这个 skew 不影响结论（E4 和 PCH 都是 100/100 不变）；对“EN 哪一毫秒掉”的边沿定时，分辨率是 50 ms 行周期 + 行内 skew，**不能**用这一份 CSV 做微秒级因果判断。

**同一 100 行的自然对照（L1）**：

| 字段 | 100 行唯一值 | 含义 |
|---|---|---|
| `rx` | 1 | E4 pad live high |
| `sts4` / `gen4` | 1 / 1 | community STS/GEN bit4 |
| `padcfg0` / `padcfg1` | `0x00080102` / `0x30` | PMODE=0、level、SCI、TXDIS=1、RXDIS=0 |
| `sts` / `en` | `0x14` / `0x10010` | community bits；E4 的 STS4/GEN4 都在 |
| `hostsw` / `padown` | `0x2080` / 0 | HOSTSW_OWN bit4=0（ACPI mode）；无 owner |
| `pch_sts_6f` / `pch_en_6f` | 1 / 0 | PCH GPE0 STS=1、EN=0 |
| `pch_sts_byte` / `pch_en_byte` | `0x80` / `0x62` | 只有 0x6F STS；EN={0x69,0x6D,0x6E} |
| `gpe6F` | 177227 | 0 dispatch（5 s） |
| `gpe6E` / `sci` | +105 / +105 | EC/SCI 活着 |
| `pch_error` / `error` | 空 / 空 | 无读错误 |

这就是“**PCH GPE0 enable gate 关掉本地 dispatch，而 pad 仍 asserted**”的直接证据：不是“E4 源停止”，也不是“采样器把计数读坏”。

---

## 7. 对 GEN0 precise-mask 实验的影响（设计，不是现在执行）

### 7.1 False positive 风险

- 本 session 观测到 **1 次自发 5.5 s 暂停**（baseline 30 s + PCH 5 s + gap 0.377 s 内）。如果实验的终点只是“写 GEN0 后 `gpe6F` 停止/为 0”，一次 M2 自发暂停就能被误判为 mask 成功。
- 正常 360/s storm 中，50 ms 采样有 ~91% 概率落在 EN=0 的 dispatch 窗口；**单次 `EN=0` 或单次 `count` 不变没有意义**。终点必须是“持续 N 秒 0 dispatch + 正确的 gate 组合”。

### 7.2 必须同时记录的两级 gate

| 状态 | community `GPI_GPE_EN` bit4 (`0xFD6A016C`) | PCH `GPE0_EN` bit7 (`0x187D`) | sysfs `enable_for_run` | PCH `STS` bit7 | `gpe6F` | E4 `RX` |
|---|---:|---:|---|---:|---:|---:|
| 正常 storm | 1 | 1（dispatch 瞬间 0） | 1 | 1 | +360/s | 1 |
| **GEN0 预期** | **0** | **1**（OS ref 仍持有时） | 1 | 0（OR 掉后） | 0 | **1** |
| M1 暂停 | 1 | 0 | **1**（`STS enabled`） | 1 | 0 | 1 |
| M2 暂停 | 1 | 0 | **0**（`STS disabled`） | 1 | 0 | 1 |
| A（源停） | 1 | 1 | 1 | 0/1（sticky，可能残留） | 0 | **0** |

- **GEN0 的判别不是“count=0”**，而是 **community EN4=0 且 PCH EN7=1**（如果 OS 的 0x6F reference 仍被持有）。如果 PCH EN7 也变 0，说明是 OS 侧把 GPE 关了（M1/M2），不是 GEN0 的效果。
- **STS 是 sticky W1C**：GEN0 后 PCH STS7 可能残留 1，直到最后一次 dispatch 的 `acpi_ev_finish_gpe()` 清掉；不要用 “STS7=0” 作为唯一条件。真正的判据是 community EN4=0 + `gpe6F` 不再增长 + PCH EN7=1。
- 如果实验写的是 PCH GPE0_EN bit7（而不是 community GEN4），那终点签名不同（PCH EN7=0 是预期），必须与 GEN0 分开定义；不要混用。
- 如果实验是 `_L6F→XL6F` hardmask，AML method 被移除，ACPICA 可能把 GPE 留在 disabled（没有 method/handler），PCH EN7=0；这是“移除 handler”的预期，不是 GEN0；终点应单列为“method 不存在 + count 0 + PCH EN7=0”，不能与 GEN0 的“community EN4=0 + PCH EN7=1”混判。

### 7.3 控制与时间戳

1. **Pre-write 控制窗**：≥10 s，确认 `gpe6F` 以 ~360/s advancing，`pch_en_6f` 至少出现 1（或 sysfs flags 为 `enabled`/`wake_enabled`），E4 RX=1，`gpe6E`/`sci` 正常。
2. **写时刻时间戳**：记录 GEN0 写的 exact register/bit、UTC、`t`；不要用行号近似。
3. **Post-write**：≥10–60 s；要求 (a) community EN4=0，(b) PCH EN7=1（若 reference 仍持有），(c) PCH STS7=0，(d) `gpe6F` 0 dispatch，(e) E4 RX=1，(f) `gpe6E`/`sci` 继续。任一 gate 不符，判为 confounded。
4. **重复 3 次**：mask 效果应与写时刻 time-locked；自发 M2 不会每次都恰好发生在写后。
5. **若发生自发暂停**：记录 sysfs flags；如果是 `STS disabled`（M2），标注并排除该次，不要把它算成 mask 成功。
6. **10 s recheck**：若使用 DSH 的 Δ3632，标为 L4 context；不要把它当作 raw baseline；实验自身应采集完整的 10 s pre/post。

### 7.4 结论

**自发暂停会让“只看 gpe6F 停止”的 GEN0 实验产生 false positive。** 设计必须把 **community EN4 / PCH EN7 / software flags / 时间戳** 作为共同终点；仅凭 `pch_en_6f=0` 或 `gpe6F` delta=0 不足以证明 GEN0 生效。

---

## 8. 未决问题与未来只读捕获（不在本阶段执行）

1. **暂停期间的 `gpe6F` flags**：`cat /sys/firmware/acpi/interrupts/gpe6F` 的 `enabled` vs `disabled`（M1 vs M2 最直接的判别）。E3b-3 的 probe 只存了 count（`parse_counter` 只取第一 token），这是本次分析最大的缺口。
2. **dmesg/journal**：`acpi`、`ACPI: EC`、`mmc0`/`rtsx`、`pcieport`、`thunderbolt` 在 onset 前后的 runtime PM/wake 消息；ACPICA 的 “Unable to queue handler for GPE 0x6F” 若出现则支持 M1 队列失败。
3. **`/proc/interrupts` 的 irq 9**：确认 SCI IRQ 在暂停期间仍计数（本数据用 `sci` 文件已间接证明，但 irq9 行更直接）。
4. **kworker 证据**：`/proc/<kworker>/schedstat`、`perf sched`、`/sys/kernel/debug/workqueue`（若可读）看 `kacpid`/`kacpi_notify` 是否在 5 s 内被阻塞；CPU0 的 `queue_work_on(0, ...)` 是关键。
5. **`_PRW` 设备的 runtime PM**：RP03/04/05/08、RTS522A SD reader（`10EC:522A`）、USB4/TB 的 `/sys/bus/pci/devices/*/power/runtime_status`、`.../power/wakeup` 在 onset 前后的变化；这能定位 M2 的 trigger。
6. **缺失的 10 s recheck**：找到原始 CSV 或 DSH 报告的时间戳；确认它是否在 PCH 结束后 2.2 s 开始，以及首个 count 是否已经 advancing。
7. **`gpe6E` 的 +5/+16 周期**：确认是 EC query/battery 轮询还是别的 1 Hz 源；不影响 0x6F 结论，但有助于排除 EC 侧耦合。

> 以上全部是**只读**捕获；本阶段不执行，不写寄存器，不重启。

---

## 9. 引用索引

### 9.1 原始数据（L1）

- `phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/run/samples/sample-baseline.csv`：599 行；t=29.843/177227/wall 31.671654；t=29.893/177227/wall 31.721878；最后 3 行冻结；`gpe6F` 166405→177227。
- `.../run/samples/sample-pch.csv`：100 行；wall 32.199458–37.171075；`gpe6F` 恒 177227；`gpe6E` 16301→16406；`sci` 193127→193232；`pch_sts_6f=1`、`pch_en_6f=0`、`pch_sts_byte=0x80`、`pch_en_byte=0x62` 全 100 行。
- `.../run/e3b3.txt` L62–68：baseline/PCH summary；L54：GPE dword0；L60：target snapshot。
- `.../run/e3b3.json`：`samples.baseline.summary`、`pch.summary`；kernel 6.18.60-1-lts。
- `.../lsblk.txt`：`mmcblk0p1` vfat `<SD_LABEL>` → `<SD_MOUNT>`；SD reader `10EC:522A`（`C3-sibling-configs.md:115`）。
- `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/gpe-results/B-removed/samples.csv`、`C-returned/samples.csv`、`summary.txt`：`gpe6F_flags="STS disabled unmasked"` 5 s/9 s；`gpe6E_flags="EN enabled unmasked"`；kernel 6.18.60-1-lts（B/C 类证据，不同 boot）。

### 9.2 脚本（L1/L2）

- `E3B-INVESTIGATION/phase4/scripts/e3b3_readonly_probe.py`：L93–97（PCH 0x186D/0x187D + FACP 注释）；L424–443（`PchReader` O_RDONLY/pread）；L1258–1345（`sample()` 顺序/时间戳/close）；L1271–1274（CSV header）；L1296–1335（MMIO→counters→PCH）；L1342–1344（flush/close）；L1524–1526（`--seconds 30`、`--interval 0.05`、`--pch-seconds 5`）；L1787–1826（baseline → PCH）。
- `--plan-only`：L1676（no /dev/mem or /dev/port opened）。

### 9.3 AML（L1 结构 / L2 语义）

- `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl`：L39（GPE0=0x1860）、L45（LEN=0x20）、L147–152（GAS SystemIO/0x1860/byte）、L27（SCI IRQ 9）。
- `.../DSDT.dsl`：L28729 `_L6F`；L27705 `_L6D`；L27837 `_L69`；L27948 `_L61`；L28704 `_L62`；L28720 `_L66`；L93322 `EC _GPE=0x6E`；L10431 `GGPE`；L10705 `SHPO`；L10791 `CAGS`；L10820 `ISME`；L8519/8533/8561/8572 `_PRW`/`GPRW(GGPE(...))`。
- `.../SSDT-5.dsl:2905` `AL6F`；`.../SSDT-2.dsl:1517` `P0L6`。
- `run/acpi/DSDT` SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`；iasl 20260930 反汇编与本 DSL 对象一致（行号 ±1–2）。

### 9.4 Linux 6.18 / ACPICA（L2）

- `drivers/acpi/acpica/evgpe.c`：L37–63 `acpi_ev_update_gpe_enable_mask`；L159–192 `acpi_ev_add_gpe_reference`；L206–235 `acpi_ev_remove_gpe_reference`；L526–527 `OSL_NOTIFY_HANDLER`→`acpi_ev_asynch_enable_gpe`；L578–600 `acpi_ev_finish_gpe`/conditional enable；L681–689 `status&enable`/count；L699–719 raw handler；L748–789 dispatch disable；L799–815 `ACPI_GPE_DISPATCH_HANDLER` + `ACPI_REENABLE_GPE`；L817–829 method→`OSL_GPE_HANDLER`。
- `drivers/acpi/osl.c`：L1134–1136 `OSL_NOTIFY_HANDLER`→`kacpi_notify_wq`；L1137–1146 `OSL_GPE_HANDLER`→`queue_work_on(0, kacpid_wq, ...)`；L1697 `alloc_workqueue("kacpid", 0, 1)`；L1698 `kacpi_notify_wq`。
- `drivers/acpi/ec.c`：L133 `ec_storm_threshold=8`；L347–375 `acpi_ec_enable_gpe/disable_gpe`；L380–396 submit/complete request；L400–420 mask/unmask；L651–657 spurious→mask；L808–809 unmask；L1296–1313 `clear_gpe_and_advance_transaction`；L1327–1333 handler returns `ACPI_INTERRUPT_HANDLED`；L1476–1479 `_GPE`；L1491–1504 `acpi_install_gpe_raw_handler(..., ACPI_GPE_EDGE_TRIGGERED, ...)`。
- `drivers/acpi/sysfs.c`：L611–613 `gpe_count`；L641 `gpe_count(event_number)`；L695–730 flags（EN/STS/enabled/wake_enabled/disabled/masked）。
- `drivers/acpi/acpica/hwgpe.c`：L250–310 `acpi_hw_get_gpe_status`；L283 `ENABLED`=enable_for_run；L289 `MASKED`；L295 `WAKE_ENABLED`；L306 `ENABLE_SET`=硬件 EN。
- `drivers/acpi/acpica/evxfgpe.c`：L92–131 `acpi_enable_gpe`；L148–169 `acpi_disable_gpe`；L352–474 `acpi_setup_gpe_for_wake`；L414–424 drop auto-enable ref；L461 `CAN_WAKE`。
- `drivers/acpi/acpica/evgpeblk.c`：L443–478 auto-enable method GPEs（skip `CAN_WAKE`）。
- `drivers/acpi/bus.c`：L1361 `acpi_enable_subsystem`（GPE init）早于 L1469 `acpi_scan_init`（`_PRW` 枚举）——所以 auto-enable ref 先存在，随后 `acpi_setup_gpe_for_wake` 会 drop 它；本地 ACPICA `utilities/utxfinit.c:192` `AcpiEvInitializeEvents` 是同一阶段的 GPE/event 初始化。
- `drivers/char/mem.c`：L369–378 `read_port()`→`inb()`。
- 本地 ACPICA 20260930：`evgpe.c:941–950/976/987–1000/1003–1016/593–600/741–769`；`evgpeinit.c:345–348`（`_L`=level，`_E`=edge）；`evgpeblk.c:478–515`；`actypes.h:1235/1239`（HANDLED=0x01，REENABLE_GPE=0x80）。

### 9.5 既有阶段文档（L2/L3/L4，不是 E3b-3 raw）

- `E3B-INVESTIGATION/04-INTERRUPT-MECHANISM.md`：L12–15（count 只在 EN=1 时增长）；L19（dispatch 窗口 ~2.6 ms）；L20–30（374 样本 flags 分布：91.2% `STS enabled`、5.1% `EN STS enabled`、3.7% `STS disabled`）；L36–39（B/C 5 s/9 s 暂停，`gpe6E` +21/s，flags `STS disabled`）；L44–46（RP08 `_PRW`/0x6F）；L65–67（L2/L3 表）。
- `E3B-INVESTIGATION/phase4/D-macos-precise-mask.md:351`：macOS halt-armed 0x69/0x6D/0x6E。
- `E3B-INVESTIGATION/phase3/F3-intel-pinmap.md`：§6.1–6.2（0x6F = tier-2 master；FACP 0x1860/0x20；0x186D/0x187D）；L2（Intel Vol2/EDK2）。
- `E3B-INVESTIGATION/phase3/C3-sibling-configs.md:115,123`：SD reader `10EC:522A`；EC `_GPE=0x6E`。
- `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/E2E3_SUMMARY.md:20`：拔卡 storm 不变 → SD/RTS522A 不是源；`.../gpe-results/B-removed/samples.csv`、`C-returned/samples.csv`：`gpe6F_flags="STS disabled unmasked"` 5 s/9 s，`gpe6E_flags="EN enabled unmasked"`。
- `E3B-INVESTIGATION/00-EXECUTIVE-SUMMARY.md:110`：RTS522A 在 `RP08@1c0000/PXSX@0`（enabler 路径，不是源）。
- `E3B-INVESTIGATION/phase5/PHASE5-BRIEF.md`：L23–24（10 s recheck 不在 raw）；L33–34（5 s PCH 声明）；L60–64（不自动接受 normal dispatch window；10 s recheck 标 DSH context）。

---

## 10. 一句话总结

**E3b-3 的 0x6F 暂停是真实的 PCH GPE0 enable-gate 关闭（状态 B），观测窗口 5.45–5.55 s（不是 5 s，也不是 ≥7.3 s）；正常 ACPICA dispatch 窗口只有 2.6–2.8 ms，5.5 s 需要机制。M2（GPE runtime reference 降到 0，`STS disabled`）是本机长暂停的最佳支持假设，M1（`kacpid_wq` 单线程 dispatch 延迟，`STS enabled`）是有效备选；E3b-3 没存 flags 是唯一缺口。`EN=0x62` 是 {0x69,0x6D,0x6E} 的 consumer 集，不是 wake mask 的证据；地址/位映射正确，`/dev/port` 读无副作用；E4 与 PCH 是同一行的顺序子读，不是同步。未来 GEN0 实验必须用 community EN4 / PCH EN7 / flags / 时间戳共同判据，否则自发暂停会造成 false positive。**
