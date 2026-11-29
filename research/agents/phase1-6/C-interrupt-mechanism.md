# Agent C — 中断 / 寄存器语义报告（GPE 0x6F storm）

> 范围：只读。未接触硬件、未写任何寄存器、未改 EFI/ACPI/BIOS。全部结论来自冻结数据包
> `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/`、本机 ACPI 反编译（`Captures/SysReport-20261127-0451/ACPI/`）
> 与 Linux v6.18 源码（本地抓取，逐行核对）。
> 运行内核是 `6.18.60-1-lts`；我读的是上游 tag `v6.18`。GPE 代码在该系列内稳定，且实测 sysfs 字符串
> （`EN` / `STS` / `enabled` / `masked`）与 v6.18 的格式串逐字一致，可作为版本代表性的旁证。

---

## 0. 结论（先看这段）

1. **`gpe6F` 的计数是"检测次数"，不是"处理完成次数"**。自增点在硬中断路径 `acpi_ev_detect_gpe()` 里，
   且被 `(status_reg & enable_reg)` 门控。**计数能涨，本身就直接证明 EN 位在检测瞬间是 1**——
   与 1 Hz 采样读到什么无关。
2. **`EN=0` 是 `acpi_ev_gpe_dispatch()` 在派发前主动关掉的**（`evgpe.c:765`），直到
   `acpi_ev_finish_gpe()` 才条件性恢复（`evgpe.c:599`）。0x6F 走 AML method → `kacpid_wq` 异步路径，
   这个"关断窗口"占了整个周期的 **91.2%**，所以 1 Hz 采样几乎总落在 EN=0。
3. **实测状态分布（374 个样本）**：EN=0/STS=1 **91.2%**，EN=1/STS=1 **5.1%**，
   EN=0/STS=0 且 runtime disabled **3.7%**，**EN=1/STS=0 为 0%**。
   最后一项是关键：源是**持续电平**，不是脉冲串。
4. **0x6F 是 level GPE（`_L6F`）**；PCH 的 GPE0 STS 是 W1C **锁存位**，但锁存的条件是持续电平。
   证据：B/C 相位开头有 5 s / 9 s 的 `STS disabled` 区间，期间 **STS 保持 1 而 EN=0、计数冻结**；
   一旦 EN 恢复，计数立刻回到 352/s（恢复那一秒只计到 242 / 155 次，正好对应秒内某时刻使能）。
5. **清 STS 无用，清 EN 只是临时，清 GPIO `GEN` 才是"停源"级操作**（详见 §4.3）。
   352/s ≈ 1/2.84 ms，是**软件往返延迟**决定的，不是源频率。CPU% 必须实测（§6）。

---

## 1. 因果链

```
  [物理源：GPIO community 0x6A0000 / GPCL idx 14 / pin 4 (GPIO 324) 持续断言]
        │  （A 相/B 相/C 相 GPIO 侧读数完全相同，与 SD 卡无关）
        ▼
  GPI_GPE_STS bit4 = 1   (0xFD6A014C, W1C 锁存)
  GPI_GPE_EN  bit4 = 1   (0xFD6A016C, GEN = STS + 0x20)
        │  OR 归约（level）
        ▼
  PCH GPE0 STS 0x186D bit7  ← 被持续重新置位（W1C 锁存，level 源立即重锁）
  PCH GPE0 EN  0x187D bit7
        │  STS & EN
        ▼
  SCI (IRQ9, level, threaded: irq/9-acpi, IRQF_ONESHOT)
        │  acpi_ev_gpe_detect()：读 EN 字节 + STS 字节；两字节都为 1 → count++（每 GPE 一次）
        ▼
  acpi_ev_gpe_dispatch()：EN←0（先关）；level GPE 不在此时清 STS
        │  queue_work_on(0, kacpid_wq, ...)   ← 固定在 CPU0
        ▼
  acpi_ev_asynch_execute_gpe_method() → _L6F() → AL6F()
        │  AL6F 只处理 PSWP/WLWK/WWKP/PSW2 四个 pad；
        │  CPRT=0 使 P0L6..P3L6 整段不执行；gpio324 不在覆盖范围
        │  ⇒ 不调用 CAGS(gpio324)，GPIO 侧 STS/GEN 原样保留
        ▼
  acpi_ev_finish_gpe()：level → 清 PCH STS (0x186D W1C)
        │  然后 CONDITIONAL_ENABLE：enable_mask 位为 1 → EN←1
        ▼
  GPIO 侧电平仍为 1 ⇒ PCH STS 立刻重新锁存 ⇒ 立刻再次 SCI
        └──────────────── 352 次/秒 闭环 ────────────────┘
```

**闭环的停止条件只有两个**（均有实测）：

| 停止方式 | 触发 | 现场特征 | 实测 |
|---|---|---|---|
| 源消失 | pad 不再断言 | STS=0（EN 取决于引用计数：仍启用则 EN=1，已归零则 `disabled`） | 04:52 那次启动的最终态：`96031  STS disabled`，计数冻结 |
| 引用计数归零 | `acpi_ev_remove_gpe_reference()`（驱动 disable / `acpi_setup_gpe_for_wake`） | EN=0, STS=1, **runtime disabled** | B 相 0–4 s、C 相 0–8 s：计数冻结，STS 仍为 1 |

---

## 2. 精确语义：`EN` / `STS` / `enabled` / `masked` / `invalid`

### 2.1 每个 GPE 文件只有**一行**

`counter_show()`（`drivers/acpi/sysfs.c:675-725`）先打 `"%8u"` 计数，再按位拼 token：

```c
700:  if (status & ACPI_EVENT_FLAG_ENABLE_SET)  "  EN"   else "    "
704:  if (status & ACPI_EVENT_FLAG_STATUS_SET) " STS"   else "    "
709:  if (!(status & ACPI_EVENT_FLAG_HAS_HANDLER))     " invalid     "
711:  else if (status & ACPI_EVENT_FLAG_ENABLED)       " enabled     "
713:  else if (status & ACPI_EVENT_FLAG_WAKE_ENABLED)  " wake_enabled"
715:  else                                             " disabled    "
717:  if (status & ACPI_EVENT_FLAG_MASKED)             " masked  " else " unmasked"
```

| 打印 token | flag | 来源 | 含义 |
|---|---|---|---|
| `EN` | `ENABLE_SET` | **硬件** enable 寄存器位（`hwgpe.c:300-307`，读 `enable_address`） | PCH GPE0 EN 位当前为 1 |
| `STS` | `STATUS_SET` | **硬件** status 寄存器位（`hwgpe.c:311-318`） | PCH GPE0 STS 位当前为 1 |
| `enabled` | `ENABLED` | **软件** `enable_for_run`（`hwgpe.c:282-284`） | 有 runtime 引用（`runtime_count>0`） |
| `wake_enabled` | `WAKE_ENABLED` | 软件 `enable_for_wake` | 仅作为 S3 wake 使能 |
| `disabled` | 以上都没有 | 软件 | `runtime_count==0`（**不是**"硬件 EN=0"） |
| `invalid` | 无 `HAS_HANDLER` | `dispatch_type == NONE` | 没有 `_Lxx/_Exx` 也没有 handler |
| `masked` | `MASKED` | 软件 `mask_for_run`（`acpi_mask_gpe`） | 屏蔽后 `acpi_hw_low_set_gpe()` **完全不写 EN 寄存器**（`hwgpe.c:188-194`） |

**两个关键陷阱：**

- `enabled` ≠ `EN`。前者是软件引用计数，后者是硬件位。`acpi_ev_gpe_dispatch()` 关 EN 时**不会**清
  `enable_for_run`（`disable_for_dispatch` 是另一个字段），所以派发过程中一定打印 `enabled` 而可能没有 `EN`。
- `counter_show()` 里 EN 和 STS 是**两次独立的 MMIO 读**（`acpi_hw_get_gpe_status()` 先读 EN 再读 STS，
  `hwgpe.c:298-318`），两次读之间状态可以变化。这是唯一会产生"混合态"字面值的采样竞态。

> 数据包里的 `tools/gpe_sampler.py` docstring 写"Linux prints two lines"，是**错的**（它自己只解析
> `lines[0]`）。早期 `09_gpe_samples` 的误读就来自这里：那两行是 `gpe6F` 和 `gpe6E` 两个文件。

### 2.2 计数在哪里加

`evgpe.c:655-694`：

```c
659:  status = acpi_hw_gpe_read(&enable_reg, &gpe_register_info->enable_address);
666:  status = acpi_hw_gpe_read(&status_reg, &gpe_register_info->status_address);
682:  enabled_status_byte = (u8)(status_reg & enable_reg);
683:  if (!(enabled_status_byte & register_bit)) goto error_exit;
689:  acpi_gpe_count++;                       // ACPICA 内部计数器（sysfs 不显示）
690:  if (acpi_gbl_global_event_handler)
691:      acpi_gbl_global_event_handler(...); // → sysfs.c:611 gpe_count() → all_counters[gpe].count++
```

所以 `gpe6F` 的每一次自增，都意味着"在某个瞬间，**硬件 EN=1 且硬件 STS=1**"。
`gpe_all` 是同一个回调累加的（`sysfs.c:585` 的 static 计数器，与 ACPICA 的 `acpi_gpe_count` 同名但不同变量），
故应有 `gpe_all ≈ Σ gpeNN`。实测 smoke：`372.83 ≈ 351.93 + 20.80 = 372.73` ✅（差 1 次/10 s，舍入）。

---

## 3. 为什么 EN=0 时计数还在涨

### 3.1 派发路径（源码事实，Level 1）

```
acpi_ev_gpe_dispatch()          evgpe.c:747
  765:  acpi_hw_low_set_gpe(DISABLE)        ← EN←0，无条件，先关
  776:  if (edge) clear STS                  ← 0x6F 是 level，不走这里
  817:  case METHOD/NOTIFY:
  823:      acpi_os_execute(OSL_GPE_HANDLER, acpi_ev_asynch_execute_gpe_method, ...)
                 └─ osl.c:1145 queue_work_on(0, kacpid_wq, ...)   ← CPU0
acpi_ev_asynch_execute_gpe_method()  evgpe.c:455  （workqueue 线程）
  ...    acpi_ns_evaluate(_L6F)
  526:  acpi_os_execute(OSL_NOTIFY_HANDLER, acpi_ev_asynch_enable_gpe, ...)
                 └─ osl.c:1135 queue_work(kacpi_notify_wq, ...)   ← 第二次 workqueue 跳转
acpi_ev_finish_gpe()            evgpe.c:578
  582:  if (level) acpi_hw_clear_gpe()        ← 清 PCH STS（W1C）
  599:  acpi_hw_low_set_gpe(CONDITIONAL_ENABLE) ← 只有 enable_mask 位为 1 才恢复 EN
```

一次事件 = **3 个线程上下文**：`irq/9-acpi`（threaded IRQ，`osl.c:579` 用
`request_threaded_irq(..., IRQF_SHARED|IRQF_ONESHOT, "acpi", ...)`）→ `kworker/0:N-kacpid` →
`kworker/*-kacpi_notify`。这解释了为什么"关断窗口"是毫秒级而不是微秒级。

### 3.2 实测状态分布（Level 1）

四个 run 共 374 个 1 Hz 样本（A 121 + B 121 + C 121 + smoke 11）：

| 打印 | EN | STS | runtime | 样本 | 占比 | 物理含义 | 估算时长（周期 2.84 ms） |
|---|---|---|---|---|---|---|---|
| `STS enabled` | 0 | 1 | enabled | 341 | **91.2%** | 派发中：EN 已关，level 仍断言，等待 method 完成 | ≈2.59 ms |
| `EN STS enabled` | 1 | 1 | enabled | 19 | **5.1%** | 已使能、STS 已置位，等 SCI 被服务 | ≈145 µs |
| `STS disabled` | 0 | 1 | **disabled** | 14 | **3.7%** | 引用计数归零（B/C 相位开头的 5 s / 9 s 暂停） | 5–9 s |
| `EN enabled` | 1 | 0 | enabled | **0** | **0%** | 已使能但源未断言（正常 idle） | — |

> **0 个 `EN=1 / STS=0`** 是本报告最重要的一条统计：如果源是脉冲串（比如 1% 占空比），
> 绝大多数样本应该是这一态。实际一次都没有 ⇒ 源在整段观测期内**持续断言**。

### 3.3 对照组：`gpe6E`（EC）

- dmesg：`ACPI: EC: GPE=0x6e`（04:52 那次启动，Level 1）。
- `drivers/acpi/ec.c:1497` 用 `acpi_install_gpe_raw_handler(..., ACPI_GPE_EDGE_TRIGGERED, ...)`，
  handler 在 **IRQ 线程内同步执行**，由 EC 状态机显式 `acpi_ec_enable_gpe()` 恢复。
- 实测 `gpe6E` 在每个相位 120/121 个样本里 EN=1（`EN enabled` 或 `EN STS enabled`），速率 20.8–21.5/s。

同一个 GPE 块、同一条 SCI、同一个内核：**0x6E 的 EN=0 占空比 ≤1%，0x6F 的 ≈91%**。
差别只能来自派发路径（raw handler vs AML method + 两次 workqueue），不能来自硬件或采样方法。
这是排除"固件使能/采样假象"的最强对照。

### 3.4 竞争解释逐条判定

| # | 解释 | 机制 | 支持证据 | 判定 |
|---|---|---|---|---|
| 1 | **采样竞态**（读 EN 与读 STS 之间状态变化） | `hwgpe.c:298-318` 两次独立读 | 会产生 `EN=0/STS=0` 的混合字面值；但解释不了 91% 的系统性偏向 | **部分成立**（只解释个别混合样本） |
| 2 | **派发前 disable** | `evgpe.c:765` | 91.2% 的 `STS enabled` 正是该窗口；0x6E 对照 | **成立（主因）**，Level 1 |
| 3 | **level 重新断言** | GPIO 侧 STS&EN 持续为 1 → PCH STS 立刻重锁 | B/C 暂停期 STS=1 且计数冻结；EN=0 时 STS 仍为 1；`EN=1/STS=0` 为 0 样本 | **成立**，Level 2（强） |
| 4 | **conditional enable** | `hwgpe.c:162-168` + `evgpe.c:599` | 引用计数归零后 `finish_gpe` 拒绝恢复 EN → B/C 暂停、04:52 冻结 | **成立**，Level 1 |
| 5 | **固件/BIOS 单独使能**（ACPICA 不知道） | 固件写 0x187D=1 | 持续 352/s 要求 EN **每个周期都被重新置 1**；ACPICA 只在 `enable_mask`（= `enable_for_run`）位为 1 时才 conditional-enable（`hwgpe.c:162-168`）。实测 flags 是 `enabled`，说明该位就是 1，EN 由内核恢复；固件不可能以 352 Hz 反复写 EN | **排除**，Level 4 |
| 6 | **寄存器地址/位错** | 0x186D/0x187D 或 0x14C/0x16C 弄错 | FADT：GPE0=0x1860,len=0x20（⇒ STS 0x1860-0x186F，EN 0x1870-0x187F）；三条独立读路径（sysfs / `/dev/port` / `/dev/mem`）一致；DSDT 自己的 `GADR/ISME/CAGS` 算术一致 | **排除**（GPE 地址）；GPIO 候选**映射**仅 Level 2 |
| 7 | **计数器语义**（把检测当处理） | `gpe_count()` 在 detect 里 | 计数在 `acpi_ev_dispatch` 之前；`_L6F` 空转也计数 | **成立**，Level 1 |
| 8 | **共享 SCI 伪影**（0x6E 的 SCI 顺带数到 0x6F） | 一次 SCI 扫全块 | 04:52 那次：`gpe6E` 21.5/s 而 `gpe6F` 冻结；速率差 17× | **排除**，Level 4 |
| 9 | **另一个源**（非 gpio324 / 非 DSDT 声明的组） | 0x6F 由别的 pad 或 SMM 直接置位 | E3 扫描只在 DSDT `GPCL/GPCH` 声明的 18 组内；`GGPE()` 对非 direct pad 回落 0x6F 只是固件约定 | **不能排除**，Level 3（见 §5） |

### 3.5 对任务书两条前提的更正

- ✅ "早期样本常见 `STS enabled` 而无 `EN`" —— **确认**（91.2%）。
- ❌ "`gpe6F` flags 有时 `STS disabled`，计数仍增长" —— **本数据集不支持**。
  14 个 `STS disabled` 样本全部落在 B 的 0–4 s 和 C 的 0–8 s，这些区间 `gpe6F` **完全冻结**
  （`432151→432151`；`536155→536155`），只有 `sci`/`gpe6E` 继续 +21/s。
  若在别处看到"disabled 但整秒增量仍涨"，只能是 enable 状态在**同一秒内**快速翻转
  （瞬时字面值 vs 整秒增量），不能据此说"禁用状态下仍在计数"。
  另注意：`STS disabled`（`disabled` token）和派发瞬态的清零窗口打印的是
  `enabled`（无 STS/EN），两者不要混。

---

## 4. Level vs Edge，以及 GPIO → PCH 路径

### 4.1 0x6F 是 level，且 `_L` 只影响"何时清 STS"

- `evgpeinit.c:333-342`：方法名第二字符 `L` ⇒ `ACPI_GPE_LEVEL_TRIGGERED`；`E` ⇒ EDGE。
  DSDT 里是 `Method (_L6F, ...)`（`DSDT.dsl:28729`），所以 **0x6F 在 ACPICA 里是 level**。
- `evgpe.c:776-787`：edge 在**派发时**清 STS；`evgpe.c:582-592`：level 在**方法完成后**清 STS。
- 但**硬件 STS 永远是 W1C 锁存位**，与 `_L/_E` 无关；`_L/_E` 只决定软件何时写这个 W1C。
  所以"level"描述的是固件对**源行为**的假设，不是寄存器类型。

### 4.2 GPIO GPE 路径（寄存器语义）

| 层 | 寄存器 | 地址（本机） | 语义 |
|---|---|---|---|
| pad | `PADCFG0` | `0xFD6A0A70 + 0x10*pin`（pin4 → `0xFD6A0AB0`） | PMODE[3:0] / GPIORXDIS=bit9 / RXINV=bit23 / **RXEVCFG[26:25]**：决定 pad 的 GPE 条件是 level 还是 edge（本包未读，见 §9） |
| community | `GPI_GPE_STS` | `0xFD6A014C`（=`GADR(g,5)+dword*4`） | W1C 锁存；`CAGS` 写 `1<<bit` 清除（`DSDT.dsl:10808-10815`） |
| community | `GPI_GPE_EN` | `0xFD6A016C`（=STS+0x20） | `ISME` 读 `STSX & GENX` 判"该 pad 是否在断言"（`DSDT.dsl:10837-10847`） |
| PCH | `GPE0_STS` | `0x186D` bit7 | W1C 锁存；由 GPIO community 的 GPE 输出（level）置位 |
| PCH | `GPE0_EN` | `0x187D` bit7 | STS&EN → SCI |
| PCH | SCI | IRQ9，level，threaded | `irq/9-acpi`，`IRQF_ONESHOT` |

`ISME` 的 `STS & GEN` 语义很重要：**GEN=0 的 pad 即使 STS=1 也不算断言**。
E3 里 `g=14` 的 `GEN=0x10010`（pin 4、pin 16），`STS=0x14`（pin 2、pin 4）⇒ 只有 **pin 4** 同时满足 STS&GEN。
pin 2 是 `GEN=0` 的**残留锁存**——这本身就证明 GPIO GPE STS 是"没人清就一直在"的锁存位。

### 4.3 GPP_E_4 的 STS 是"持续电平"还是"锁存状态"？

**两者都是，但层次不同**：

- **寄存器层**：`0xFD6A014C` bit4 是 W1C **锁存状态**（`CAGS` 存在即为证；pin2 的残留为证）。
- **条件层**：它锁存的**条件**是一个持续电平，因为：
  1. B/C 暂停期（EN=0、runtime disabled）长达 5–9 s，`gpe6F` 仍是 `STS` 置位（`0x186D` bit7=1），
     说明源一直没有撤销（若源撤销，最后一次 `finish_gpe` 的 W1C 会把它清掉并保持 0）；
  2. 一旦 EN 恢复，计数**立刻**回到 352/s（恢复那一秒只有 242 / 155 次，对应秒内 4.31 s / 8.56 s 使能），
     说明 STS 早就置位、只等 EN；
  3. 374 个样本中 `EN=1/STS=0` 出现 **0 次**。

⇒ 结论：**"持续断言的 level" 被锁存进 W1C 状态位**。所以"清 STS"治不了，因为 level 会立刻重锁。

### 4.4 各种"清"操作的后果

| 操作 | 立即效果 | 对风暴 | 代价/风险 |
|---|---|---|---|
| 清 PCH `0x186D` bit7（W1C） | 状态位清零 | **无**：level 仍在，几百 ns 内重锁；ACPICA 每个 level 周期本来就在做 | 无（但也没用） |
| 清 PCH `0x187D` bit7（直接写） | SCI 立刻停 | **临时**：`enable_mask` 软件位仍为 1，下一次 `finish_gpe` 会重新置 1 | 与 ACPICA 抢寄存器，行为不确定 |
| `echo disable > .../gpe6F`（`acpi_disable_gpe`） | `runtime_count--`→0，`enable_for_run`=0，EN 被清 | **有效**：不再写 EN，计数冻结（等价于 B/C 暂停态） | 丢失该 GPE 的真实 wake；重启恢复；STS 仍为 1 |
| `acpi_mask_gpe` / `acpi_mask_gpe=0x6F` | `mask_for_run`=1，先 disable 一次，之后 `acpi_hw_low_set_gpe` **完全不写** EN | **有效**：`masked` 可见，SCI 停 | 同上；且会掩盖真实事件 |
| 清 GPIO `GPI_GPE_STS` bit4（`CAGS` 语义） | 清掉锁存 | **对持续 level 无效**（立刻重锁）；对 edge 源有效 | 无 |
| 清 GPIO `GPI_GPE_EN` bit4（GEN=0） | 该 pad 退出 GPE OR 树 | **停源级**：PCH STS 不再被重新置位，1 个周期内停；残留 STS 需再清一次 | 丢失该 pad 的 wake 能力；需确认它没有真实用途 |
| 改 `PADCFG0`（RXEVCFG/RXINV/PMODE） | 改变 pad 的 GPE 条件 | 可能停源 | 影响引脚功能，风险最高；不推荐 |

> 关键区分：`CAGS` 只清 STS（`DSDT.dsl:10815`），**从不清 GEN**。所以 OEM 的"清状态"链路
> 对持续电平源天然无效——这也解释了为什么 `_L6F` 跑了 352 次/秒却什么都没解决。

---

## 5. `0x186D` / `0x187D` 与 E3 GPIO 数值的一致性

### 5.1 数值与推论

| 观测 | 值 | 推论 | 等级 |
|---|---|---|---|
| `0x186D` bit7 | 1（E1 `/dev/port` 单次；sysfs 96%） | PCH GPE0 STS 锁存中 | L1 |
| `0x187D` bit7 | 0（同一时刻） | 采样落在派发窗口；不表示"未使能" | L1 |
| `0xFD6A014C` | `0x14`（bit2, bit4） | pin4 断言；pin2 残留 | L1（读）/L2（映射） |
| `0xFD6A016C` | `0x10010`（bit4, bit16） | pin4/pin16 的 GPE 被固件使能 | L1 |
| pin4 = 唯一 `STS&GEN` | — | 与"唯一断言源"自洽 | L2 |
| `GGPE(pad)` 对 group14/dword0 | 返回 `0x6F` | 固件自己把该组非 direct pad 归到 0x6F | L1（AML）/L2（硬件真如此） |

**通过的一致性检查（5 项）：**

1. 地址算术：FADT `GPE0=0x1860,len=0x20` ⇒ `0x6F/8=0xD`、`0x6F%8=7` ⇒ `0x186D`/`0x187D` ✅
2. 三条独立读路径互相印证（sysfs flag 与 E1 `/dev/port` 读 PCH GPE；E3 `/dev/mem` 读 GPIO），模型自洽 ✅
3. `gpe_all ≈ gpe6F + gpe6E`（372.83 vs 372.73）✅
4. 0x6E 对照：同一 SCI、同一块，EN 占空比 ~100% vs ~5% ✅
5. 暂停/恢复：EN 关→计数冻结；EN 开→当秒部分计数（242/155）+ 随后 352/s ✅

### 5.2 矛盾与替代解释

| # | 现象 | 冲突点 | 处理 |
|---|---|---|---|
| C1 | pin2 `STS=1, GEN=0` | 若 STS 是"实时电平"，pin2 的 pad 也应断言；但它 GEN=0，不产生 GPE | **不是矛盾**：STS 是 W1C 锁存，残留。反而支持"锁存"模型 |
| C2 | 04:52 启动 `gpe6F = 96031, STS disabled`（STS=0） | 与 B/C 暂停态（STS=1）不同 | **状态变体，非矛盾**：那次源已撤销，随后引用计数归零。必须在实验设计里区分 |
| C3 | E3 四次快照 GPIO `STS=0x14` 都是 1 | 若 pad 是窄脉冲，4/4 命中概率极低 | 与"持续 level"一致；**支持**而非矛盾 |
| C4 | "STS disabled 时计数仍涨" | 与 `conditional enable` 语义冲突 | **前提错误**；实测该区间计数冻结（§3.5） |
| C5 | `gpe6F` 速率 352/s 极稳（±0.4%） | 若是调度延迟主导，应有更大抖动 | 说明闭环由**确定性开销**主导（更偏 CPU-bound），支持 §6 的待测假设 |
| C6 | gpio324 → 0x6F 的映射 | 只有固件 `GGPE()` 回落约定 + "唯一 STS&GEN"启发式 | **Level 2**，不是硬件文档级证明 |

**替代解释（未排除）：**

- **A. 0x6F 的真实源不是 gpio324。** E3 只扫了 DSDT `GPCL/GPCH` 声明的 18 组；
  `GPE STS offset = 0xFFFF` 的组、以及不在包里的 community 都没扫。若真实源在别处，
  gpio324 的 `STS&GEN` 只是巧合。**判别**：清 GEN 实验（需授权）或高采样率相关性（§9）。
- **B. SMM/固件直接置位 PCH STS。** 无法从 OS 侧排除；但它解释不了 GPIO 侧
  `STS&GEN` 恰好只有 pin4 这一事实，也解释不了 EN 门控的完美相关性。
- **C. 源是"边沿锁存 + 固件周期性清 GPIO STS"。** 若如此，GPIO STS 应在两次清之间出现 0；
  高采样率一测便知（§9 检查 1/3）。

---

## 6. 352/s 与 CPU 时间

### 6.1 先把两件事分开

- **速率** = 1 / (disable→enable 往返) = 1/2.84 ms。它是**闭环延迟**，不是源频率。
  证据：B/C 暂停后恢复的第一秒只计 242 / 155 次（秒内某时刻才使能），之后严格 352/s。
- **CPU%** = 速率 × 每次事件的 **CPU 时间**。二者不能互推：
  - 352/s × 50 µs = 1.8%
  - 352/s × 2.6 ms = 92%

### 6.2 已有的两个独立数字（Level 1 观测 / Level 2 归因）

| 来源 | 观测 | 推算 |
|---|---|---|
| E2/E3 sysfs | 周期 2.84 ms；EN=0 占 91.2% ⇒ 关断窗口 ≈2.59 ms | 若全为 CPU，则 CPU0 ≈91% |
| 04:52 启动（独立 boot） | `gpe6F=96031`；`[kworker/0:2-…]` 累计 **4:14 CPU**；`[irq/9-acpi]` 仅 6 s；该 boot 平均 SCI ≈297/s | 254 s / 96031 ≈ **2.64 ms/事件**，与 2.84 ms 周期吻合到 7% |

- `irq/9-acpi` 只花 6 s ⇒ **硬中断/扫描很便宜**；开销在 workqueue/AML 侧。
- `ps` 的 `%CPU` 是进程生命期均值，不是瞬时值；04:52 抓取时风暴已停（`top` 99.4% idle），
  所以 75.5% 是"风暴期间"的累计。
- **归因保留**：worker 名显示 `-events`（共享 worker 的 `desc` 会被最后一次执行的 workqueue 覆盖），
  不能 100% 断定那 254 s 全属于 `kacpid`。故此项标 **Level 2/3**，需 §9 检查 4 证实。

### 6.3 测量设计（只读；不要在未授权时执行）

目标：把 2.59 ms 的关断窗口拆成 **CPU run time** 与 **wait time**。

```bash
# 0) 先确认风暴在跑，并记录基线
cat /sys/firmware/acpi/interrupts/gpe6F; grep -E '^\s*9:' /proc/interrupts

# 1) 每事件 CPU ns —— 最便宜、无需 perf
#    风暴期间 kworker 的 comm 会变成 kworker/0:N-kacpid
for p in /proc/[0-9]*; do c=$(cat $p/comm 2>/dev/null); case "$c" in *kacpid*) echo "$p $c";; esac; done
cat /proc/<pid>/schedstat        # 字段1 = run_ns
# 10 s 后再读一次，配合 Δgpe6F：ns/event = Δrun_ns / Δcount

# 2) 聚合占比
perf stat -a -e cycles,instructions,cpu-clock -- sleep 10
perf stat -e cycles,instructions -p <kworker_pid> -- sleep 10

# 3) 热点（确认时间花在 AML 解释器还是 HAL）
perf record -a -g -F 999 -e cycles:k -- sleep 10
perf report --stdio --sort comm,dso,symbol | grep -E 'acpi_|kacpid|irq/9'

# 4) 每事件延迟分解（ftrace，单次调用耗时）
cd /sys/kernel/tracing
echo 'acpi_ev_detect_gpe acpi_ev_gpe_dispatch acpi_ev_finish_gpe acpi_ev_asynch_execute_gpe_method acpi_hw_low_set_gpe acpi_hw_clear_gpe acpi_ns_evaluate' > set_ftrace_filter
echo function_graph > current_tracer
# 跑 2 s 后取 max/avg；再 echo nop > current_tracer

# 5) run vs wait（调度器视角）
perf sched record -- sleep 10 && perf sched latency --sort max

# 6) 每 CPU 占用（确认是否只在 CPU0）
mpstat -P ALL 1 10
```

**判读规则：**

- `Δrun_ns/Δcount ≈ 2.6 ms` ⇒ 闭环 CPU-bound，352/s 就是 CPU 的产物；此时"降 count"没有意义，
  必须停源或停 GPE。
- `Δrun_ns/Δcount ≪ 2.6 ms`（比如 100 µs）⇒ 2.5 ms 是 workqueue/线程唤醒等待；
  CPU 影响小，但延迟敏感型负载（音频、显示）仍可能被 SCI 抖动影响。
- `perf sched latency` 里 `kacpid`/`kacpi_notify` 的 max 延迟若接近 1 ms 量级，说明是调度问题。
- `irq:irq_handler_entry/exit` 可单独给出 `irq/9-acpi` 每次的耗时（预期几十 µs）。

**不要**用 `count × 常数` 或 `top` 的总体 CPU% 去反推"风暴占多少 CPU"——两者都缺少归因。

---

## 7. 证据等级汇总

| 等级 | 内容 |
|---|---|
| **L1 实测** | 374 样本状态分布（91.2/5.1/3.7/0）；B/C 暂停期 STS=1 且计数冻结；恢复秒的部分计数 242/155；速率 352.1–352.3/s（±0.4%）；`gpe_all≈Σ`；`gpe6E` 20.8–21.5/s；04:52 boot `96031 STS disabled`；dmesg `EC: GPE=0x6e`；`Enabled 8 GPEs`；`gpe6F` 96031 + 其余 7 个 enabled = 8；kworker 4:14 CPU / irq 6 s；FADT 0x1860/0x20 |
| **L1 源码** | `counter_show` 位映射；detect 的 `STS&EN` 门控与计数点；dispatch 先 disable；level 在 finish 清；conditional enable；`_L` ⇒ level；`acpi_os_execute` 两次 workqueue + `queue_work_on(0)`；`request_threaded_irq(IRQF_ONESHOT)`；EC raw handler；`setup_gpe_for_wake` 丢弃 auto-enable；DSDT `CAGS/ISME/GADR/GGPE/AL6F/_L6F` |
| **L2 高置信推断** | 0x6F 的 STS 由 GPIO community 的持续 level 重新锁存；gpio324 是唯一候选源；2.6 ms 关断窗口主要是方法/workqueue 路径；04:52 的 `disabled` 由 `acpi_setup_gpe_for_wake`（`_PRW`）触发 |
| **L3 假设** | 2.6 ms 主要是 CPU 而非等待；B/C 暂停由 SD 卡插拔引发的设备 PM/枚举触发；352/s 的确定性来自 AML 路径固定开销 |
| **L4 已排除** | "固件单独使能、ACPICA 不知道"；GPE 地址/位错；共享 SCI 伪影；"STS disabled 时仍在计数" |

---

## 8. 未解决问题

1. **谁在开关 0x6F 的 runtime 引用？** B/C 相位开头 5 s / 9 s 的暂停、04:52 boot 的永久 disable，
   都指向 `acpi_ev_remove_gpe_reference()`。最可能是 `acpi_setup_gpe_for_wake()`（`evxfgpe.c:423-430`）
   在某个 `_PRW` 设备枚举时丢弃 auto-enable；但哪个设备、为什么 E2/E3 boot 里没有生效，未知。
   （`DSDT.dsl:8524-8541` 的 RP08 `_PRW` = `GPRW(GGPE(PSW2)=0x6F, 4)` 是头号嫌疑。）
2. **2.6 ms 是 CPU 还是等待？** 见 §6.3。
3. **gpio324 的物理信号是什么？** 归 Agent A/D；本报告只确认"寄存器层它是唯一 STS&GEN 的 pad"。
4. **PADCFG0 的 RXEVCFG 是 level 还是 edge？** 未读。这决定 GPIO 侧 STS 是"实时电平"还是"边沿锁存"。
5. **0x6F 的源是否真为 gpio324？** 需要清 GEN（需授权）或高采样率相关性来闭合。
6. **为什么恰好 352/s？** 若是 CPU-bound，应随 CPU 频率/负载变化；若跨 boot 仍稳定在 352±2，
   则更像固定开销（MMIO 序列 / ACPI 解释器路径）。更早的 `20_storm_timeline`（356–360/s）
   与本次 352/s 已有 ~2% 差异，倾向"固定开销 + CPU 频率"。

---

## 9. 给 Agent G 的 5 个判别性检查（全部只读）

> 目标：在不写任何寄存器的前提下，闭合 §8 的 1/2/4/5。建议在**风暴正在跑**的 boot 上做。

### G1. 高采样率联合采样（闭合"持续 level vs 脉冲/边沿"）

同一个循环里交替读 4 个地址，≥2 kHz，持续 3–5 s：

| 地址 | 宽度 | 期望（持续 level 模型） |
|---|---|---|
| `0x186D`（`/dev/port`） | 1 B | bit7 约 96% 为 1；与 `0x187D` 的 0→1 边沿同步 |
| `0x187D`（`/dev/port`） | 1 B | bit7 占空比 ≈5%，周期 ≈2.84 ms |
| `0xFD6A014C`（`/dev/mem` mmap） | 4 B | **bit4 应始终为 1**（若出现 0，说明是脉冲/被清） |
| `0xFD6A016C`（`/dev/mem` mmap） | 4 B | bit4 恒 1（GEN 不会被 OS 改） |

- 若 `0xFD6A014C.bit4` 恒 1 而 `0x187D.bit7` 以 352 Hz 翻转 ⇒ 持续 level + 派发窗口，模型闭合。
- 若 `0xFD6A014C.bit4` 周期性变 0 ⇒ 有第三方在清 GPIO STS（固件/SMM），需重新评估。
- 同时记录 `gpe6F` 计数，验证 Δcount 与 `0x187D` 的上升沿数一致（应 1:1）。

### G2. 读 PADCFG0，判定 pad 的 level/edge 配置（闭合 §8-4）

```
PADCFG0(pin4) = 0xFD6A0A70 + 0x10*4 = 0xFD6A0AB0   (4 B, /dev/mem, 只读)
  PMODE    [3:0]   ：应为 0（GPIO）
  GPIORXDIS bit9   ：1 = RX 关闭
  GPIORXSTATE bit10：pad 当前电平（只读状态位）
  RXINV    bit23
  RXEVCFG [26:25]  ：0=level, 1=edge, 2=disabled, 3=both
  （定义见 pinctrl-intel.c:60-66,80）
```
- `RXEVCFG=0` ⇒ GPIO STS 反映实时电平（支持"持续 level"）。
- `RXEVCFG=1/3` ⇒ 边沿锁存；但配合 G1 的"bit4 恒 1"仍可解释为"锁存后无人清"，
  此时必须靠 G3 区分。
- 顺带读 pin4 的 `PADCFG1`/RX 状态位，确认 pad 当前电平。

### G3. 在 `STS disabled` 暂停窗口里读 GPIO STS（零成本、最强）

复现 B/C 的暂停（插拔 SD 卡后 5–10 s 内），在同一秒内读：

```
cat /sys/firmware/acpi/interrupts/gpe6F     # 期望: <count>  STS disabled unmasked
读 0xFD6A014C (bit4)                        # 关键
读 0xFD6A016C (bit4)
```

- `bit4=1` ⇒ 暂停期间源仍断言，只是 EN 被关 ⇒ **"持续 level + 门控"模型成立**，
  且证明"清 STS"无效。
- `bit4=0` ⇒ 暂停期间源也撤销了 ⇒ B/C 暂停与 04:52 是同一类"源消失"，需要另找 enable 翻转的原因。

### G4. 用 `schedstat` 直接量每事件 CPU（闭合 §8-2，不需要 perf）

```
# 风暴期间找 kacpid worker
for p in /proc/[0-9]*; do c=$(cat $p/comm 2>/dev/null); case "$c" in *kacpid*) echo "$p $c";; esac; done
# t0
awk '{print $1}' /proc/<pid>/schedstat; cat /sys/firmware/acpi/interrupts/gpe6F
sleep 10
# t1 同读
ns_per_event = (run_ns1 - run_ns0) / (count1 - count0)
```
- ≈2.6 ms ⇒ CPU-bound（与 04:52 的 254 s/96031 一致）。
- ≪2.6 ms ⇒ 大部分是等待；再用 `perf sched latency` 看 `kacpid`/`kacpi_notify` 的唤醒延迟。
- 同时看 `/proc/<pid>/stat` 的 `processor` 字段，确认是否固定在 CPU0
  （`acpi_os_execute()` 用 `queue_work_on(0, ...)`，`osl.c:1145`）。

### G5. 定位"开关 0x6F"的设备事件（闭合 §8-1）

在插拔 SD 卡的同时抓**只读**事件流，找出与 `gpe6F` 的 `enabled↔disabled` 翻转对齐的那一条：

```
udevadm monitor --udev --property      # 只读
dmesg -w                                # 只读
# 每秒轮询: cat /sys/firmware/acpi/interrupts/gpe6F
```
关注：`0000:00:1d.0`（RP08 所在根端口）、`mmc0`/`rtsx` 的 bind/unbind、runtime PM 的
`power/runtime_status` 变化，以及 `_PRW` 设备（RP08/PXSX）的 probe/remove。
若翻转与某设备的 runtime resume/suspend 对齐，即可把"门控者"从 Level 3 升到 Level 1。

> 注意：G1/G2/G3 只用 `/dev/port` 的 `pread` 和 `/dev/mem` 的 `PROT_READ` mmap，不写。
> 若 strict devmem 限制导致 `/dev/mem` 读失败，退回 E3 已验证的读取路径（`gpe_e3_probe.py` 的 `PhysReader`）。
> `echo disable` / `acpi_mask_gpe` 属于**写**，不在本报告授权范围内，需单独批准。

---

## 10. 引用

**源码（tag `v6.18`，2026-11-28 抓取；行号以该 tag 为准）**

| 文件 | 关键行 | URL |
|---|---|---|
| `drivers/acpi/sysfs.c` | 611-623 `gpe_count`；637-649 全局回调；675-725 `counter_show`（700-720 token 映射）；684-689 `sci`/`gpe_all`；856-877 安装回调 | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/sysfs.c?h=v6.18 |
| `drivers/acpi/acpica/evgpe.c` | 36-64 `enable_for_run`；158-190 / 205-234 引用计数；347-437 `ev_gpe_detect`；394-409 整寄存器跳过；455-535 异步方法；552-602 `asynch_enable_gpe`/`finish_gpe`；625-730 `ev_detect_gpe`（659-694 门控+计数）；747-847 `gpe_dispatch`（765 disable，776-787 edge，817-831 method 入队） | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/acpica/evgpe.c?h=v6.18 |
| `drivers/acpi/acpica/hwgpe.c` | 43-66 读写；110-116 bit；133-196 `low_set_gpe`（162-168 conditional，188-194 masked 跳过写）；210-234 `clear_gpe`；249-324 `get_gpe_status`（282/288/294/300/311） | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/acpica/hwgpe.c?h=v6.18 |
| `drivers/acpi/acpica/evgpeinit.c` | 329-352 `_L`⇒level / `_E`⇒edge；413-415 绑定 dispatch | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/acpica/evgpeinit.c?h=v6.18 |
| `drivers/acpi/acpica/evgpeblk.c` | 441-487 自动使能所有 METHOD GPE（CAN_WAKE 除外） | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/acpica/evgpeblk.c?h=v6.18 |
| `drivers/acpi/acpica/evxfgpe.c` | 423-430 `setup_gpe_for_wake` 丢弃 auto-enable；609-636 `get_gpe_status` | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/acpica/evxfgpe.c?h=v6.18 |
| `drivers/acpi/acpica/evsci.c` | 76-106 SCI 分发 | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/acpica/evsci.c?h=v6.18 |
| `drivers/acpi/osl.c` | 544-553 `acpi_irq` handled/not；579 `request_threaded_irq(...IRQF_ONESHOT)`；1092-1160 `acpi_os_execute`（1135 notify wq，1145 `queue_work_on(0,kacpid_wq)`） | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/osl.c?h=v6.18 |
| `drivers/acpi/ec.c` | 1327-1332 raw handler；1497-1499 `install_gpe_raw_handler(EDGE)` | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/acpi/ec.c?h=v6.18 |
| `include/acpi/acpixf.h` | 273 `acpi_current_gpe_count`（`acpi_gpe_count` 不在公共头，sysfs 的 static 是独立变量） | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/include/acpi/acpixf.h?h=v6.18 |
| `drivers/pinctrl/intel/pinctrl-intel.c` | 60-66 `RXEVCFG[26:25]`/`RXINV`；80 `GPIORXDIS=BIT(9)` | https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/pinctrl/intel/pinctrl-intel.c?h=v6.18 |

**固件 / 数据**

| 内容 | 位置 |
|---|---|
| FACP：SCI=9，GPE0=0x1860 len 0x20，GPE1 无 | `Captures/SysReport-20261127-0451/ACPI/FACP-1.dsl:27, 39-46` |
| `GADR/GINF/GGPE/SHPO/CAGS/ISME` | `.../DSDT.dsl:10377-10464, 10705-10848` |
| RP08 `_PRW` = `GPRW(GGPE(PSW2),4)` | `.../DSDT.dsl:8524-8541` |
| `_L6F`（CPRT 门控） | `.../DSDT.dsl:28729-28770` |
| `AL6F`（四个 pad + CAGS） | `.../SSDT-5.dsl:2905-2946` |
| 状态分布原始 CSV | `raw-data/.../gpe-results/{A-inserted,B-removed,C-returned,smoke}/samples.csv` |
| 04:52 独立 boot（`96031 STS disabled`、kworker 4:14） | `<SD_VOLUME>/gpe-diag/gpe-diag-20261128-045218.tar.gz` → `gpe-0.txt`, `ps-cpu.txt`, `dmesg.txt`, `system.txt` |

**方法学备注**

- CSV 是 CRLF，且列序为 `elapsed,gpe6F,gpe6E,sci,gpe_all,gpe6F_flags,gpe6E_flags`。
  用 awk 按 `$8` 取 `gpe6F_flags` 会得到空串（末列带 `\r`，NF=7）——这会让人把 `gpe6E` 的
  `EN enabled` 误当成 `gpe6F` 的。本报告所有统计均用 `$6` 并剥离 `\r` 后重算。
