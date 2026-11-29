# D — macOS 精确屏蔽 GPP_E_4（共享 GPE 0x6F）设计比较

> **ERRATA (2026-11-29):** statements below that call patch #20 "dead code" are
> **superseded**. #20 is dead only for the four `_PRW` renamed by #16–#19; other
> `PPRW` consumers still call `GGPE`, so #20 still affects them. See
> `errata/ERRATA-20261129.md` E-4.

> **Phase 4 / Agent D — design only.** 未部署、未改 EFI/config.plist/SSDT/ACPI/BIOS/EC，未写寄存器，
> 未装 kext，未重启/进入 Linux。本文只读本地 ACPI 转储与公开资料。
>
> 继承 `phase3/PHASE3-REPORT.md`、`13-E3B-COMPREHENSIVE-AUDIT.md`、`agents/H2-redteam.md`、
> `phase3/J3-redteam.md`。本文只回答 phase-4 的新问题：**macOS 上怎样只屏蔽 GPP_E_4，同时保留
> 共享 GPE 0x6F 的正常事件**。
>
> 证据等级：**L1** 本机直接观测；**L2** 高置信推断（多来源一致）；**L3** 假设/未在本机验证；
> **L4** 已排除。公开来源统一标注 URL + 访问日期 **2026-11-28**。
>
> **F follow-up 审计注（2026-11-28）：** 本文是设计稿，不是部署授权。F 发现：
> (1) §6.2 的 SSDT 只 `External (\_SB.GEN0)`，没有定义 `GEN0`；Layer 1 必须包含
> scope-level `OperationRegion`/1-bit field/readback，或用第二张 SSDT，不能只 External。
> (2) Layer 2 恢复 OEM `_L6F`/`_PRW` 时必须显式关闭 #20，并逐项核对 `PPRW` 消费者。
> (3) `_L6F` wrapper 应 `Serialized` 或使用 Mutex；不要依赖 `NotSerialized` + 共享计数器。
> (4) 先做只读 `_INI` 可达性/顺序验证（只 log `ISME`/`GEN`，不写 `CAGS`/`GEN0`），
> 再谈 Layer 1。(5) 当前备份只有 `OC/`，缺 `EFI/BOOT`/USB test ESP/回滚演练；Layer 2/3
> 前必须补齐。(6) Layer 1 不是当前 “GO”，只是未来单独授权的测试候选。

---

## 0. 结论（先看这里）

1. **C 仍是唯一可部署基线。** 本文不建议现在安装任何新 SSDT。C = `_L6F→XL6F`（config #21）+
   `_PRW→XPRW`（#16–#19）+ 无 `_L6F`；它让 macOS 在 0x6F 上“无 handler/method → 永久 disable”，
   所以不会风暴，但会连同其它 0x6F 事件一起丢掉。
2. **“只屏蔽 E4、保留正常 0x6F 事件”的最低风险路线不是 `_L6F` wrapper，而是“启动前预掩码 +
   OEM handler”**：
   - **Layer 1（安全测试）**：保留 C，只加一个 Darwin-only `_INI`，在 GPE 使能前
     `ISME(E4)` → `CAGS(E4)`；若仍为 1，再条件 `GEN0(E4)`。**不定义 `_L6F`**，所以不会把 0x6F
     重新使能，失败也不会制造风暴。
   - **Layer 2（保留正常事件）**：在 Layer 1 证明 `_INI` 能跑、写能生效后，恢复 OEM `_L6F`
     （禁用 #21）和需要的 `_PRW`（禁用 #16–#19 中相关项）。OEM `_L6F` 继续服务 PSWP/WLWK/WWKP/PSW2；
     E4 已在 `_INI` 中被掩码。
   - **Layer 3（S3/再次断言保险）**：若 S3/S0ix 后固件重写 GEN/STS，再加 Darwin-only `_L6F` wrapper：
     `XL6F()` → E4 的 `CAGS`/条件 `GEN0`。此时 0x6F 本来就被 OEM handler 使能，wrapper **不是**
     新的使能者，风险低于“C 下直接加 wrapper”。
3. **`_L6F` wrapper + `ISME(0x000E0004)` + `CAGS(0x000E0004)` 在语义上可行，但不是“安全”的第一步。**
   `ISME` 只读，`CAGS` 只对 GPIO `GPI_GPE_STS` 的 bit4 做 W1C，和 OEM `AL6F` 对四个 wake pad 做的是
   同一种操作。问题在于：wrapper 的存在会让 ACPICA/AppleACPIPlatform 把 0x6F 当作“有 method 的
   runtime GPE”自动使能；如果 E4 是**持续高电平**，`CAGS` 清完立刻重锁，风暴照旧，而 C 本来没有风暴。
   这是 J3 说的“回归风险”，不是理论问题。
4. **E4 是 persistence 还是 latch，决定一切。**
   - latch：`CAGS` 一次就够；`GEN0` 不必要，还会白丢潜在 wake。
   - persistent level：`CAGS` 无效，必须 `GEN0`（或改 pad 配置/路由）；`GEN0` 是唯一“只动 E4、
     不改 pad 功能”的精确 enable mask，但不是唯一办法（CAGS/路由/整组 mask 也能停，只是代价不同）。
5. **`GEN0` 可以条件化，但不能在 `_L6F` 内真正 fail-safe 到 C。** ACPICA 在 `_L6F` 返回后一定会
   `AcpiEvFinishGpe()` 重新按软件状态写 `GPE0_EN`；AML 清 PCH `GPE0_EN` 会被立刻覆盖（`L6FMASK`
   因此不是持久 mask）。如果 `GEN0` 被锁/无效，wrapper 没有带内办法让 ACPICA 永久 disable 0x6F；
   唯一可靠回退是**删 SSDT/恢复 C + 重启**。所以 `GEN0` 必须先在“C + `_INI`”这种不会制造风暴的
   环境里验证写语义，再进 wrapper。
6. **kext 不可行（在不破坏 macOS/安全的前提下）。** 公开的 `IOACPIPlatformDevice::installInterruptForGPE`
   是为设备 GPE 设计的；0x6F 是共享/孤儿 GPE，没有干净的 owner。直接 map GPIO MMIO 又会和
   `VoodooGPIO`/AppleACPIPlatform 竞争。更要命的是签名/SIP：Apple 明确说 kext 有内核完整性风险，
   第三方 kext 需要用户批准/降低安全策略；OpenCore 注入未签名 kext 需要 `SecureBootModel=Disabled`
   或降低 SIP。**NO-GO。**
7. **最小证据**（从设计到“单独授权的可逆测试”）：
   - **T2（只读，最高优先）**：≥1 kHz、10 s 采样 `PADCFG0.RXSTATE`、`GPI_GPE_STS` bit4、
     `GPI_GPE_EN` bit4、PCH `GPE0_STS/EN 0x6F`、`gpe6F`，判定 latch vs persistent。
   - **T1**：全 GPP_E + E16 的 PADCFG/ownership/STS/GEN；确认 E16 不是第二个风暴源。
   - **C 代价控制**：恢复 RP08 `_PRW` + SD 插入/不插入对照，确认 C 到底丢了什么。
   - **macOS 解释器控制**：确认 `_INI` 在 GPE 使能前执行、`_L6F` 会被派发；用 `GpeCount`/`SciCount`
     观测，不用假设 Linux ACPICA。
   - **备份/回滚**：完整 ESP + USB test ESP + stable config；任何 Layer 2/3 变更前完成。

---

## 1. 本机事实与 AML 精确语义（只列本文需要的）

### 1.1 寄存器/地址（L1/L2）

| 项 | 值 | 来源/说明 |
|---|---|---|
| GPP_E_4 ACPI 编码 | `0x000E0004`（group 14, pin 4） | `DSDT.dsl` `GGRP/GNMB`；phase3 |
| EDK2 pad | `0x090E0004` | phase3 F3 |
| GPIO number / Linux pin | 324 / 230 | phase3 F3 |
| `PADCFG0` | `0xFD6A0AB0` = `0x00080102` | phase3 A2/B2；PMODE=0, TXDIS=1, RXEVCFG=level, ROUTE_SCI=1, RXSTATE=1 |
| `PADCFG1` | `0xFD6A0AB4` = `0x00000030` | INTSEL=48，非 pull（phase3 B2） |
| `GPI_GPE_STS` | `0xFD6A014C` = `0x14` | bit4=E4, bit2=status-only；sticky W1C |
| `GPI_GPE_EN` | `0xFD6A016C` = `0x10010` | bit4=E4, bit16=E16 |
| `HOSTSW_OWN` | GPP_E 组 = `0xFD6A00BC` = `0x2080` | bit4=0 → ACPI/firmware owns |
| PCH `GPE0_STS` 0x6F | `0x186D` bit7 | FADT GPE0=0x1860, len=0x20 |
| PCH `GPE0_EN` 0x6F | `0x187D` bit7 | 同上；OS 管理 |
| EC GPE | 0x6E | 独立，不受 0x6F mask 影响 |

> `PADBAR` 是 `0x700`；`0xA70` 是 `GPCL[14][2]` 的 pad-cfg 组偏移，不是 PADBAR（H2 纠正）。
> 本文所有 `CAGS`/`ISME`/`GEN0` 地址都由 `GADR`/`LPCB` 计算，不硬编码。

### 1.2 OEM AML 方法（L1，逐行语义）

| 方法 | 位置 | 精确语义 | 对 E4 的可用性 |
|---|---|---|---|
| `GGRP(arg)` | `DSDT.dsl:10420-10424` | `(arg & 0x00FF0000) >> 16` | E4→14 |
| `GNMB(arg)` | `DSDT.dsl:10426-10429` | `arg & 0xFFFF` | E4→4 |
| `GADR(g,idx)` | `DSDT.dsl:10401-10406` | `GINF(g,0)+LPCB + GINF(g,idx)` | E4 `idx=5`→`0xFD6A014C` |
| `GGPE(arg)` | `DSDT.dsl:10431-10464` | 非 direct 组返回 `0x6F`；direct 组返回 `(idx - dword)*0x20 + pin` | E4 group14 非 direct→`0x6F` |
| `CAGS(pad)` | `DSDT.dsl:10791-10818` | 非 direct 组才执行；`GADR(g,5)+(pin>>5)*4`，`STSX = 1<<(pin&31)`；**只写 GPIO STS，W1C** | E4→写 `0x10` 到 `0xFD6A014C` |
| `ISME(pad)` | `DSDT.dsl:10820-10848` | 非 direct 组才执行；`(STSX & GENX) >> (pin&31) & 1`；**只读** | E4→读 `(0x14 & 0x10010)>>4 & 1 = 1` |
| `SHPO(pad,val)` | `DSDT.dsl:10705-10730` | RMW `HOSTSW_OWN` 的 `1<<(pin&31)`；**改 ownership** | E4 会变 host-owned；不要用 |
| `SGRA(pad,val)` | `DSDT.dsl:10748-10767` | 写 `PADCFG0` bit20（RXINV）；**改极性** | 不要用 |
| `SGWP(pad,val)` | `DSDT.dsl:10769-10789` | 写 `PADCFG1` bits10-13（TERM/pull）；**改电气** | 不要用 |
| `SPC0/SPC1` | `DSDT.dsl:10480-10532` | 直接写 `PADCFG0/1` 整 dword | 不要用 |
| `GEN0` | **OEM 不存在** | 自定义 SSDT 方法才写 `GPI_GPE_EN` | 必须自建；B1 的 `SSDT-G83-GEN0.dsl:59-87` 是模板（但目标曾是 PSW2） |

关键点：

- **OEM AML 没有任何写 `GPI_GPE_EN` 的路径。** `CAGS` 只清 STS；`ISME` 只读；`SHPO` 写 HOSTSW；
  `SGRA`/`SGWP` 写 pad 配置；`_L6F/AL6F` 不写 GEN。`GEN0` 必然是自定义方法（L1）。
- `CAGS`/`ISME` 的 direct-route guard 用 `GEI0/1/2`、`GED0/1/2`。本机 `GEI=[2,3,5]`、
  `GED=[0,0,0]`（phase3），group14 不在 direct 集合，所以两者对 E4 都正常执行（L2）。
- `CPRT=0`（phase3），所以 OEM `_L6F` 只调用 `AL6F`；`P0L6..P3L6` 块被跳过。`AL6F` 只处理
  `PSWP/WLWK/WWKP/PSW2` 四个 pad（`SSDT-5.dsl:2905-2946`）。**E4 不在其中。**
- `AL6F` 的顺序是：`ISME(pad)` → `SHPO(pad,1)` → `Notify(RPxx,0x02)` → `CAGS(pad)`。
  这是 OEM 对“有 owner 的 wake pad”的标准处理；E4 没有 owner，不能照搬 `SHPO`/`Notify`。

### 1.3 共享 0x6F 的因果链（L2，phase3 已建立）

```
GPP_E_4: GPIO input, level, active-high, SCI, ACPI-owned, no pull, RX=1
  -> GPI_GPE_STS.bit4=1 & GPI_GPE_EN.bit4=1
  -> 2-tier GPIO OR -> PCH GPE0_STS 0x6F
  -> SCI -> _L6F -> AL6F (no E4) -> ACPICA clears PCH STS, re-enables
  -> GPIO OR still 1 -> re-latch -> ~352/s
```

E16 = `0x000E0010`，`GEN=1/STS=0`，同样 ACPI-owned、无 handler；它是**潜在的第二源**（J3）。
本文所有“只处理 E4”的设计都必须回答 E16 怎么办。

### 1.4 当前 C 基线（L1，config）

`Backups/stable-hardmask-20261127-1938/OC/config.plist`：

- #21 `_L6F → XL6F`：Enabled，Count=1（`config.plist:937-963`）。
- #16–#19 RP03/04/05/08 `_PRW → XPRW`：Enabled。
- #20 `GGPE 0x6F→0x69`：Enabled，但在 `_PRW` 改名后是死代码。
- `SSDT-G83-L6FMASK.aml`、`SSDT-G83-L6FHPME.aml`：Add 条目 **Disabled**。
- `SSDT-G83-RPWAKE.aml`：只在 `!Darwin` 定义 `_PRW`（config 注释）。

C 的机制不是“忽略 0x6F”，而是：**没有 `_L6F` → ACPICA 在 0x6F 上找不到 handler/method →
`AcpiEvGpeDispatch()` 的 default 分支把 GPE disable 并永久留在 disabled**。这是 C 能压住风暴的
关键（L2 ACPICA；macOS 行为 L3，但公开 Asrock 案例支持：删掉 `_L6F` 后 kernel_task 降下来）。

---

## 2. macOS `AppleACPIPlatform` 到底是什么（不要假设 Linux ACPICA）

### 2.1 版本与来源

- 公开 macOS 日志里大量出现 `(20160930/dswload-292)`、`(20160930/psparse-632)`、
  `(20160930/evregion-252)`。这说明 macOS 的 `AppleACPIPlatform` 内嵌的是 **ACPICA 20160930**
  派生物，而不是 Linux 当前的 ACPICA 2026。
  - 例：InsanelyMac 的 OpenCore 日志、hackintosh-forum 的 ACPI 日志、tonymacx86 的 DSDT 线程。
  - `https://labs.watchthelight.org/WTLLegionOpenCore/docs/HOW-IT-WORKS/` 明确写：
    “The ACPICA to test against is 20160930, the version inside macOS's `AppleACPIPlatform`.”
  - Alex James 的 reversing 也直接看到 ACPICA 的 `AcpiTbPrintTableHeader` 代码：
    `https://alextjam.es/debugging-appleacpiplatform/`
- 但 **Apple 的 fork 不是 Linux ACPICA**：它更老、更严格、模块级代码行为不同、表加载失败会丢整张表。
  所以下面每条都要分“ACPICA 通用语义（L2）”和“macOS 本机行为（L3）”。

### 2.2 GPE 派发与自动使能（ACPICA 通用语义，L2）

ACPICA 的通用流程（`source/components/events/evgpe.c`、`hwgpe.c`）：

1. `AcpiEvGpeDispatch()` 先 `AcpiHwLowSetGpe(DISABLE)`，把 PCH `GPE0_EN` 对应 bit 清 0。
2. 如果是 edge，先清 STS；如果是 level，先不动 STS。
3. 派发 handler 或 `_Lxx`/`_Exx` method。
4. method 完成后，`AcpiEvFinishGpe()`：level GPE 清 PCH `GPE0_STS`；然后
   `AcpiHwLowSetGpe(CONDITIONAL_ENABLE)` **按 ACPICA 的软件 EnableMask 重新写 `GPE0_EN`**。
5. 如果没有 handler/method：default 分支报 “No handler or method for GPE … disabling event”，
   GPE 留在 disabled。

自动使能（`source/components/events/evgpeblk.c` `AcpiEvInitializeGpeBlock()`）：

- 初始化时遍历 GPE block，**对每个有 `_Lxx`/`_Exx` method 且没有 `ACPI_GPE_CAN_WAKE` 的 GPE
  调用 `AcpiEvAddGpeReference()`**，即“有 method 的 GPE 在系统初始化时被隐式使能”。
- `_PRW` 使用的 wake GPE 带 `ACPI_GPE_CAN_WAKE`，不会被这个循环自动使能；它由 OS 的 wake
  管理在需要时 `AcpiEnableGpe()`。ACPICA 2019 的 changelog 原文：
  “GPEs with existing _Lxx and _Exx methods are enabled implicitly by ACPICA during system
  initialization.”
  `https://github.com/acpica/acpica/blob/master/documents/changes.txt`

对本机的含义（L3，需 macOS 验证）：

- 当前 C 没有 `_L6F`；如果 `_PRW` 也被改名，0x6F 既无 method 也无 wake 引用 → ACPICA 初始化时
  不会使能；即使固件留了 EN=1，第一次 SCI 也会走 default 分支被 disable。**C 因此稳定。**
- 如果在 C 上新增 `_L6F` wrapper，0x6F 变成“有 method、非 wake” → 初始化时被自动使能；
  wrapper 开始收到 E4 事件。**wrapper 的存在本身就是 0x6F 的 enabler。**
- 如果恢复 `_PRW`（0x6F 成为 wake GPE），它不会被 init 自动使能，只在 sleep/wake 时被 OS
  enable；风暴可能只在 wake 路径出现。这会让“wrapper 是否执行”的测试矩阵更复杂。

### 2.3 `_INI` 与 GPE 使能的顺序（关键设计前提）

ACPICA `AcpiEnableSubsystem()` 的注释（`source/components/utilities/utxfinit.c`）明确：

> “Fixed events are initialized and enabled here. GPEs are initialized, but cannot be enabled
> until after the hardware is completely initialized (SCI and GlobalLock activated) and the
> various initialization control methods are run (_REG, _STA, _INI) on the entire namespace.”

也就是说，**ACPICA 的设计是 `_INI` 先跑，GPE 后使能**。这给了一个非常重要的窗口：

- 在 `_INI` 里 `CAGS(E4)` / `GEN0(E4)`，可以在 0x6F 被使能之前把 E4 的 child source 清掉/掩掉；
- 之后 OEM `_L6F` 再被使能时，E4 已经不贡献 OR，其他 pad 正常；
- 不需要新增 `_L6F`，也就没有“wrapper 重新使能 0x6F”的回归。

但这是 **ACPICA 通用设计（L2）**；Apple 2016 fork 是否完全照此执行是 **L3**。必须用 macOS ACPI
debug 日志或“Layer 2 是否风暴”来验证。若 `_INI` 实际在 GPE 使能之后，预掩码仍会在很短窗口后
生效，但不能保证“零事件”。

`_INI` 的另一个限制：**S3 resume 不会重跑 `_INI`**（ACPI 只在 namespace init 跑；resume 走
`_WAK`）。所以 `_INI` 预掩码只覆盖冷启动；S3/S0ix 后的固件重写需要 `_WAK` 或 `_L6F` wrapper。

### 2.4 `SystemMemory` / `SystemIO` OperationRegion

- OEM DSDT 自己就用 `OperationRegion(SystemMemory, GADR(...))` 实现 `CAGS`/`ISME`，macOS 能跑
  这些方法（否则 `_L6F` 的其它 pad 早报 ACPI error）。这说明 macOS 支持对 GPIO MMIO 的
  `SystemMemory` 访问（L2/L3）。
- `GEN0` 只是把同一个 window 的 offset 从 `+0x00`（STS）换成 `+0x20`（GEN）；访问类型不变。
  这降低了“macOS 不允许写 MMIO”的担忧，但不等于 GEN 一定可写（锁/只读仍未知）。
- `GPE0_EN` 是 `SystemIO 0x187D`，FADT 描述为 SystemIO；OEM/SSDT 可以访问，但 ACPICA 会在
  handler 返回后重写（见 2.2），所以 AML 清 EN 不是持久 mask。

### 2.5 macOS 特有的坑（L2/L3）

- **模块级可执行代码**：ACPICA 20160930 不会可靠执行 table body 里的裸 `If`/`Store`；WTLLegion
  文档明确说它“runs those only after the table has loaded”，导致后面的 `Scope` 解析失败。
  **所有自定义 SSDT 代码必须放进 `Method`/`_INI`，不要在 table body 写 `Store`。**
- **表加载失败会丢整张表**：namespace lookup 错误会让 macOS 丢掉整张 DSDT/SSDT（ASUS Z790、
  Lenovo ALD-H 的公开案例）。所以 `External` 必须正确、不能有重复 `_L6F`、`_L6F` rename
  patch 必须 Enabled 且 Count=1。
- **`_OSI("Darwin")`**：macOS 支持；用于把掩码限制在 Darwin，Windows/Linux 保留 OEM 行为。
- **`_INI` 会跑**：Pike 的 ACPI debug 文章和公开日志都显示 `_INI` 被调用；但“自定义 `_HID` 设备
  的 `_INI` 是否一定在 GPE 使能前跑”仍是 L3。
- **`_L6F` 会被派发**：tonymacx86 的 Asrock 案例显示 macOS 执行 `\_GPE._L6F` 并报
  `AE_NOT_FOUND`，kernel_task 100%；删掉 `_L6F` 后恢复。另一个日志显示 macOS 对
  `GPE _L6B has no implementation` 发 warning。这说明 macOS 确实枚举/派发 `_Lxx`。

---

## 3. Route 1 — ACPI/SSDT wrapper around `_L6F`/`AL6F`

### 3.1 变体

| 变体 | `_L6F` 内容 | 目的 |
|---|---|---|
| **D0** | `XL6F()` only | 控制实验：证明 `_L6F` 执行/0x6F 使能；会复现风暴 |
| **D1** | `XL6F()` → `If (ISME(E4)) CAGS(E4)` | 只清 latch；不写 GEN |
| **D2** | `XL6F()` → `CAGS(E4)` → `If (ISME(E4)) GEN0(E4)` | 清 latch + 条件掩 persistent |
| **D3** | `XL6F()` → `GEN0(E4)` | 无条件掩 E4；丢 latch wake，较少诊断价值 |

### 3.2 能做什么 / 不能做什么

**能：**

- 保留共享 0x6F 的派发：`XL6F()` 先跑，`AL6F` 继续服务 PSWP/WLWK/WWKP/PSW2，`CPRT=1` 时
  `P0L6..P3L6` 也继续。
- 只对 E4 做额外处理：`CAGS`/`GEN0` 都只动 E4 bit；E16/其它 pad 的 GEN/STS 不变（RMW 保留）。
- 运行时自愈：每次 0x6F 事件都重新检查 E4；S3/S0ix 后固件重写 GEN 也能在下一次事件被清。
- 可逆：删 SSDT/禁用 Add + 重启即回 C；GEN 是 volatile，重启恢复固件值。

**不能：**

- **不能阻止自己把 0x6F 使能。** 在 C 下加 wrapper，ACPICA 会把 0x6F 当 runtime GPE 自动使能
  （2.2）。如果 E4 是 persistent、`CAGS` 无效，风暴从“没有”变成“有”；这是比 C 更糟的失败模式。
- **不能在 `GEN0` 失败时带内回退到 C。** ACPICA 在 method 返回后一定 `AcpiEvFinishGpe()` 重写
  `GPE0_EN`；AML 清 PCH EN 会被覆盖。删 SSDT/重启是唯一可靠回退。
- **不能处理 E16。** wrapper 只清 E4；E16 若断言，仍会驱动 0x6F，`XL6F` 不处理它，风暴可回来。
- **不能证明 E4 的物理 owner/wake。** 如果 E4 是某个设备的 wake，`GEN0` 会丢 wake；CAGS 只清
  status，不丢 enable，但可能丢事件语义。
- **不能修复根因。** 它只是 runtime mask；BIOS GPIO 表/板级 net 仍是未知。

### 3.3 E16

- E16 `0x000E0010`：`GEN=1/STS=0`，ACPI-owned，`HOSTSW_OWN` bit16=0，Linux pin 242 = `ISH_GP_7`
  （J3）。
- D1/D2 只处理 E4，E16 不动。若 E16 未来断言：
  - 若 E16 是 latch：`XL6F` 不 CAGS 它，STS 留 1，0x6F 持续 → 风暴。
  - 若 E16 是 persistent：同样风暴。
- 因此 D1/D2 **不是对 E16 fail-safe 的**。可选：
  - 在 wrapper 里对 E16 做同样的 `ISME→CAGS→ISME→GEN0`；但 `GEN0(E16)` 会丢 E16 wake，必须先
    由 T1/T3 定性。
  - 或在 E16 断言时回退 C（删 SSDT/重启）；这是运维回退，不是带内 fail-safe。
- **在 E16 未定性前，任何“只处理 E4”的 wrapper 都不应被当成生产修复。**

### 3.4 顺序：STS clear vs GEN disable

正确顺序：**先 `CAGS`（清 child latch），再 `GEN0`（掩 enable）。**

理由：

1. 如果先 `GEN0`，`GPI_GPE_STS` 可能仍是 1；一旦固件/S3 重新把 GEN 置 1，stale STS 会立刻
   再触发。先清 STS 可以避免这个“埋雷”。
2. `ISME` 读的是 `STS & GEN`；`GEN0` 之后 `ISME` 必为 0，无法再区分“STS 已清”还是“GEN 已掩”。
   条件式设计必须在 `GEN0` 之前做第二次 `ISME`。
3. OEM `AL6F` 的顺序是 `SHPO → Notify → CAGS`；它没有 GEN。wrapper 应 `XL6F()` 先跑（保留
   OEM 顺序/Notify），再对 E4 做 `CAGS`/`GEN0`。E4 不在 `AL6F` 里，先后不影响其它 pad。

推荐 D2 的伪代码（设计，不部署）：

```
Method (_L6F, 0, NotSerialized) {
    If (CondRefOf (\_GPE.XL6F)) { XL6F() }          // OEM: AL6F + P0L6..P3L6
    If (_OSI ("Darwin")) {
        If (CondRefOf (\_SB.ISME)) {
            If (\_SB.ISME (0x000E0004)) {
                \_SB.CAGS (0x000E0004)               // W1C child STS first
                If (\_SB.ISME (0x000E0004)) {        // still set -> persistent
                    \_SB.GEN0 (0x000E0004)           // clear GPI_GPE_EN bit4, RMW+readback
                }
            }
        }
    }
}
```

注意：

- `ISME` 在 `CAGS` 后立刻读，可能因硬件重锁延迟而读到 0（persistent 也会偶尔读到 0）。仅靠
  一次 readback 可能永远不进 `GEN0`；应加计数器（例如连续 0x20 次仍回来就强制 `GEN0`）或
  在 `CAGS` 后加很小的 `Stall`。计数器更稳，但 `_L6F` 是 `NotSerialized`，多核下计数可能 race；
  可接受为启发式，不能当精确状态机。
- `GEN0` 必须 **RMW 只清 bit4**，保留 bit16（E16）和其它 bit；写后读回，若 bit4 仍 1 或其它
  bit 变了，停止并回退 C。
- `GEN0` 的地址必须由 `GADR(group,5)+0x20` 计算，不能硬编码 `0xFD6A016C`（BIOS 可能改
  LPCB/GPIO base）。同时加 `LPCB != 0 && LPCB != 0xFFFFFFFF` 和 `GADR & 0xFFFF != 0xFFFF`
  的 guard；旧 `SSDT-G83-GEN0.dsl` 只检查了后者。

### 3.5 level-high 会不会重锁？

- **会**（如果 E4 是真正的 level source）：ACPICA 清 PCH `GPE0_STS` 后，只要 GPIO 的
  `STS & GEN` 仍为 1，2-tier OR 立刻把 PCH STS 再置 1。`CAGS` 清 child 后，如果 pad 仍高，
  child STS 会再置 1；`GEN0` 把 child 从 OR 中摘掉，才真正停。
- **不一定**（如果 E4 是 one-time latch）：`GPI_GPE_STS` 是 sticky W1C；如果 boot 时被置 1、
  pad 后来变低，STS 会一直保持 1，直到有人 `CAGS`。这种情况下 `CAGS` 一次就停，`GEN0` 不必要。
- 现有数据（`RX=1` 单次、`STS=1/EN=0` 状态、352/s 循环）**不能区分** A/B/C/D 模型（phase3 §6）。
  T2 的 ≥1 kHz RX/STS 采样是唯一低风险判别。

### 3.6 共享 handler 是否还跑？

- D1/D2/D3 都先调 `XL6F()`：**是**，其它 pad 继续由 OEM 逻辑处理。
- 但 wrapper 自身会在每个 0x6F 事件上多跑一次 AML（`ISME` 只在 E4 为 1 时才 `CAGS`）；如果其它
  pad 很活跃，额外开销很小但非零。
- 如果 wrapper 不调 `XL6F()`（自己重写 AL6F），会漏掉 `SHPO`/`Notify`/`CAGS` 的顺序和分支，
  **不可接受**。J3 已建议直接调 `XL6F`，不要复制。

### 3.7 S0ix / S3 / 固件重写

- **S0ix**：GPIO community 可能进入低功耗；`GPI_GPE_EN` 是否保留取决于 power domain。若保留，
  `GEN0` 持续；若固件在 resume 重写，wrapper 在下一次 0x6F 事件重清。当前 macOS 的 S0ix
  只 arm 0x69/0x6d/0x6e，不含 0x6F；如果 C 的 `_PRW` 抑制仍在，0x6F 不是 wake GPE，S0ix
  期间不会因 E4 唤醒（也没有正常 0x6F wake）。
- **S3**：固件可能重写 PADCFG/GEN；如果 `_L6F` 仍存在且 0x6F 被使能，第一发事件会进 wrapper，
  wrapper 重清；通常一发就够。如果 OS 在 resume 后不使能 0x6F，则没有事件，也就没有风暴。
- **Hibernate/S4**：等同于冷启动的固件重初始化；`_INI` 会重跑（如果是冷启动），wrapper 也会
  在第一次事件处理。
- **不能保证**：如果固件在每次 S0ix exit 都重写 GEN，且 0x6F 在 resume 后被使能，storm 会每次
  回来一发再被清；如果重写发生在 wrapper 之后且 GPE 仍使能，可能循环。需要 T4 实测。

### 3.8 macOS 解释器

- `_L6F` 是标准 level GPE method；macOS 公开案例证明它会派发（Asrock `_L6F` AE_NOT_FOUND）。
- `CAGS`/`ISME` 是 DSDT 里的 `Serialized` 方法；OEM `AL6F` 已在用，说明解释器支持。
- `OperationRegion(SystemMemory)` 写 GPIO MMIO：OEM 已用；自定义 `GEN0` 只是同一 window 的
  另一个 offset，**大概率**可行（L2/L3），但 GEN 是否可写/是否被锁仍是 L3。
- `_OSI("Darwin")` 可用；`CondRefOf` 可用。
- **不要**在 table body 写模块级 `Store`/`If`；不要重复定义 `_L6F`；保持 #21 rename Enabled。

### 3.9 失败/回退到 C

- 失败模式：
  1. `GEN0` 被锁/no-op → E4 仍使能，storm 继续；wrapper 无法带内 disable 0x6F。
  2. `CAGS` 写失败/地址错 → 同上。
  3. E16 断言 → wrapper 不处理，storm。
  4. S3 固件重写 → 第一发事件可能风暴，wrapper 后清；如果 wrapper 没跑，持续。
- 回退：
  1. 禁用 wrapper SSDT 的 Add 条目；保留 #21（OEM `_L6F`→`XL6F`）→ 回 C；重启。
  2. 如果 boot 失败，用 USB test ESP 或 OpenCore picker 禁用条目；不要改内部 ESP 做实验。
  3. 如果 GEN0 写了但想恢复，重启即可（GEN volatile）；不要试图在运行中“反向写”未知 bit。
- **失败的 wrapper 比 C 更糟**：C 没有 `_L6F`，ACPICA 会 disable 0x6F；失败的 wrapper 有
  `_L6F`，ACPICA 会保持使能并反复派发。这是 H2/J3 的核心安全结论，本文确认。

---

## 4. Route 2 — 复用 OEM AML 方法（精确语义）

### 4.1 `ISME`：能安全用

- 只读 `(STS & GEN)`，不改任何寄存器。
- 对 E4：group14 非 direct，`GADR(14,5)=0xFD6A014C`，`pin&31=4`，返回 bit4。
- 对 E16：同一 dword 的 bit16，也可用。
- 唯一注意：它读的是 `STS & GEN`，不是裸 STS。`GEN=0` 时永远返回 0；条件式 `GEN0` 之后不能
  再用它判断 STS。

### 4.2 `CAGS`：能安全用，但只对 latch 有效

- 只写 `GPI_GPE_STS` 的 `1<<(pin&31)`，W1C；不写 GEN/HOSTSW/PADCFG。
- 对 E4：写 `0x10` 到 `0xFD6A014C`；其它 bit 写 0，对 W1C 无影响。
- OEM `AL6F` 对 PSWP/WLWK/WWKP/PSW2 做的就是这件事；所以“用 `CAGS` 清 E4”不是新语义。
- 但 `CAGS` 是 `Serialized`，每次调用会拿解释器锁；在 352/s 的风暴里每发都调，开销/对象分配
  需要评估。建议只在 `ISME(E4)=1` 时调，并用计数器限制连续尝试次数。
- `CAGS` 的 direct-route guard 对 group14 通过；如果 BIOS 把 group14 改成 direct，`CAGS` 会
  return 0（不写），wrapper 应检测 `ISME` 仍 1 并走 `GEN0`/回退。

### 4.3 `SHPO` / `SGRA` / `SGWP`：不要用

- `SHPO(E4,1)` 会把 `HOSTSW_OWN` bit4 从 0 改成 1，把 pad 从 ACPI-owned 变 host-owned。这会改变
  GPIO 中断状态寄存器行为（host 更新 `GPI_IS`，不再更新 `GPI_GPE_STS`），可能让 GPE 路径失效或
  让某个 driver 误以为可以 claim。**没有必要，且不可逆（运行中）**。
- `SGRA(E4,1)` 改 `PADCFG0.RXINV`（极性）；`SGWP(E4,val)` 改 `PADCFG1.TERM`（pull）。这些是
  电气/极性修改，可能让真实设备失效；没有 board net 不能做。
- `SPC0/SPC1` 直接写整个 PADCFG dword；风险更高，禁止。

### 4.4 `GEN0`：不是 OEM，必须自建

- OEM 没有任何写 `GPI_GPE_EN` 的路径（L1）。B1 的 `GEN0` 是自定义 SSDT 方法。
- 语义：`GADR(group,5) + (pin>>5)*4 + 0x20`，RMW 清 `1<<(pin&31)`。
- 对 E4：`0xFD6A014C + 0x20 = 0xFD6A016C`，清 bit4；必须保留 bit16（E16）。
- 写语义/锁：G3 的 G83/HS Linux 实测 bit4 可写、读回、只影响 bit4、可恢复
  （`https://github.com/soimy/dynabook-g83hs-acpi-fix`）；但这是 sibling/8.90/Linux，不是本机
  8.60/macOS。`PADCFGLOCK/TX` 未读；GEN 是否被 SMM 锁未知（L3）。
- `GEN0` 的安全性取决于 RMW 正确性和地址 guard。旧 `SSDT-G83-GEN0.dsl:59-87` 是一个模板，但它：
  - 目标是 `PSW2`（GPP_F_4），不是 E4；
  - 只检查 `Local3 & 0xFFFF != 0xFFFF`，没有检查 `LPCB` 是否为 0/0xFFFFFFFF；
  - 没有写后读回；
  - 同一 DSL 还定义了 `_L6F`（回归风险）。
  **不能直接改用；要重写。**

### 4.5 方法语义总表

| 需求 | 方法 | 安全性 | 备注 |
|---|---|---|---|
| 读 E4 是否 `STS&GEN` | `ISME(0x000E0004)` | 安全（只读） | `GEN=0` 后返回 0 |
| 清 E4 latch | `CAGS(0x000E0004)` | 安全（W1C 单 bit） | persistent 会重锁 |
| 掩 E4 GPE enable | 自定义 `GEN0(0x000E0004)` | 中风险（MMIO RMW） | 本机未验证；保留 bit16 |
| 改 ownership | `SHPO` | 不要 | 改 HOSTSW_OWN |
| 改极性 | `SGRA` | 不要 | 改 RXINV |
| 改 pull | `SGWP` | 不要 | 改 TERM |
| 改整个 pad | `SPC0/SPC1` | 禁止 | 可能砖设备 |

---

## 5. Route 3 — IOKit kext / driver

### 5.1 公开 API 能做什么

Apple 开源的 `IOACPIFamily`（`https://github.com/apple-oss-distributions/IOACPIFamily`）提供：

- `IOACPIPlatformDevice::installInterruptForGPE(UInt32 gpeNumber, void *gpeBlockDevice,
  IOOptionBits options)`：public virtual，第三方 kext 可以调用。
- `IOACPIPlatformExpert::installDeviceInterruptForGPE(...)`：**protected**，只有
  AppleACPIPlatform 子类能实现/调用。
- `evaluateObject`、`readAddressSpace`、`writeAddressSpace`、`setDeviceWakeEnable` 等。

理论上，kext 可以：

1. 拿到一个 `IOACPIPlatformDevice`，对它 `installInterruptForGPE(0x6F, ...)`，注册一个 GPE
   handler。
2. 在 handler 里调用 `evaluateObject("XL6F")` 保留 OEM 行为，再 `CAGS(E4)`/写 GEN。
3. 或直接 map GPIO MMIO BAR，清 `GPI_GPE_EN` bit4。

### 5.2 为什么不可行/不安全

- **没有干净的 owner**：0x6F 是 FADT GPE0 的共享 bit，`\_GPE` 不是 `IOACPIPlatformDevice`；
  `installInterruptForGPE` 的 `device` 参数需要一个有 GPE 的设备。为一个孤儿 GPE 造 fake
  device 是 hack，且会和其他设备的 handler 冲突。
- **handler 会覆盖 method 派发**：ACPICA 的 dispatch 里 `ACPI_GPE_DISPATCH_HANDLER` 优先于
  `ACPI_GPE_DISPATCH_METHOD`；装 handler 后 OEM `_L6F` 不会自动跑，kext 必须自己 `XL6F()`，
  否则其它 pad 的 `SHPO`/`Notify`/`CAGS` 全丢。
- **和 VoodooGPIO/AppleACPIPlatform 竞争**：`VoodooGPIOTigerLakeLP` 已绑定 `INT34C5` 并 map
  了 GPIO MMIO。kext 再 map/写同一窗口，可能和 pinctrl 的 RMW 竞争；没有锁协议。
- **加载时机晚**：kext 在 ACPI 初始化之后才加载；如果 0x6F 已经使能并风暴，kext 只能事后清，
  boot 已经受影响。
- **S3/S0ix**：kext 需要注册 power management/wake 通知才能在每个 resume 重清；否则固件重写
  后 storm 回来。
- **签名/SIP**：Apple 明确说 kext 有内核完整性/可靠性风险，第三方 kext 需要用户批准；macOS 11+
  还要 AuxKC/重启，Apple Silicon 要 Reduced Security。OpenCore 注入未签名 kext 需要
  `SecureBootModel=Disabled` 或降低 SIP（`csr-active-config` 的 `CSR_ALLOW_UNTRUSTED_KEXTS`）。
  这是安全回退，不是“不破坏安全”。
  - `https://support.apple.com/guide/security/securely-extending-the-kernel-sec8e454101b/web`
  - `https://developer.apple.com/library/archive/technotes/tn2459/_index.html`
  - `https://dortania.github.io/OpenCore-Post-Install/universal/security/applesecureboot.html`

### 5.3 判定

**NO-GO。** 技术上“能写”，但：
- 需要降低 SIP/AMFI 或注入未签名 kext；
- 没有干净的共享 GPE API；
- 与 VoodooGPIO 竞争；
- 版本脆弱、回滚要重启、可能 panic；
- 不解决 E16/根因。

如果未来一定要走 kext，最小实现应是 **只读/观测**（读 `GPI_GPE_STS/EN`，不写），用于诊断，
而不是修复；即便如此也要签名/安全评估。

---

## 6. Route 4 — OpenCore/bootloader 或 init-time

### 6.1 OpenCore 能做什么/不能做什么

- `ACPI > Patch`：在表交给 OS 前做二进制改名（`_L6F→XL6F`、`_PRW→XPRW`）。它**不能执行 AML**，
  不能写寄存器。
- `ACPI > Add`：插入 SSDT；SSDT 里的 `_INI`/`_L6F` 才会在 OS 解释器里跑。
- 顺序（Dortania Configuration）：`Delete` → `Quirks` → `Patch` → `Add`。Patch 先于 Add；
  所以“先改名 OEM `_L6F`，再加自定义 `_L6F`”是可行的。
- `Kernel > Patch` 可以 patch AppleACPIPlatform/内核，但版本特定、破坏签名/SIP，不建议。
- bootloader 本身没有“任意 MMIO 写”接口；所有 init-time 写都必须通过 ACPI `_INI` 或 kext。

`https://dortania.github.io/docs/latest/Configuration.html`

### 6.2 `_INI` 预掩码路线（本文推荐的低风险核心）

设计（Layer 1/2）：

```
DefinitionBlock ("", "SSDT", 2, "G83FIX", "E4INI", 0x00000001)
{
    External (\_SB.ISME, MethodObj)
    External (\_SB.CAGS, MethodObj)
    External (\_SB.GEN0, MethodObj)   // custom, only if GEN0 is used
    External (\LPCB, FieldUnitObj)

    Scope (\_SB)
    {
        Device (E4MK)
        {
            Name (_HID, "GABF001")
            Name (_UID, Zero)
            Method (_STA, 0, NotSerialized) { Return (0x0F) }

            Method (_INI, 0, NotSerialized)
            {
                If (_OSI ("Darwin"))
                {
                    If (CondRefOf (\_SB.ISME))
                    {
                        If (\_SB.ISME (0x000E0004))
                        {
                            \_SB.CAGS (0x000E0004)
                            If (\_SB.ISME (0x000E0004))
                            {
                                If (CondRefOf (\_SB.GEN0)) { \_SB.GEN0 (0x000E0004) }
                            }
                        }
                    }
                }
            }
        }
    }
}
```

优点：

- **不定义 `_L6F`**：在 C 下，0x6F 不会因为“有 method”被自动使能；Layer 1 不会制造风暴。
- **只动 E4**：`CAGS`/`GEN0` 都只清 E4 bit；E16/其它 pad 不变。
- **在 GPE 使能前跑**（ACPICA 设计，L2/L3）：E4 的 child source 先被清/掩，之后 OEM `_L6F`
  恢复时不会立刻风暴。
- **可逆**：删 SSDT + 重启；GEN volatile；C 不变。
- **是安全的 GEN0 写语义测试**：在 C 下写 GEN0，即使失败也没有 0x6F handler，不会风暴；可以
  用后续 Linux 只读 T1 或 ACPI debug 验证 bit4 是否真的变 0。

缺点/限制：

- `_INI` 只跑冷启动；S3/S0ix 后不跑。需要 `_WAK` 或 `_L6F` wrapper 处理重写。
- `_INI` 是否在 GPE 使能前跑，macOS 未证（L3）；如果在后，仍会有一小段窗口。
- 自定义 `_HID` 设备的 `_INI` 是否一定被 AppleACPIPlatform 执行，L3；需要 macOS ACPI debug 或
  `GpeCount` 观察。
- 写 GEN0 是 MMIO 写；如果 GPIO community 在 `_INI` 时未上电，读/写可能失败或挂起；需要
  guard/readback。
- 不能单独解决 S3；需要 Layer 3。

### 6.3 `GPEMASK` / `L6FMASK` 为什么不是精确修复

现有 `Sources/ACPI/SSDT-G83-GPEMASK.dsl` 和 `SSDT-G83-L6FMASK.dsl`：

- **`GPEMASK`**：自定义设备 `GPMK._INI` 清 `GPE0_EN` 0x187D bit7。它掩的是**整个共享 0x6F**，
  不是 E4；而且如果 OEM `_L6F` 存在，ACPICA 初始化/派发会重新按软件状态写 EN，mask 可能被
  覆盖。它只在“C（无 `_L6F`）”下是冗余的；在“恢复 OEM `_L6F`”下不可靠。
- **`L6FMASK`**：`_L6F` wrapper 先 `And(G6FK,0x7F,G6FK)` 再 `XL6F()`。ACPICA 在进入
  `_L6F` 前已经把 `GPE0_EN` disable；method 返回后 `AcpiEvFinishGpe()` 会
  `AcpiHwLowSetGpe(CONDITIONAL_ENABLE)` 按 `EnableMask` 重新置 1。**AML 的 clear 是瞬时的，
  会被覆盖**。它不能作为持久 mask；而且它定义了 `_L6F`，会把 0x6F 重新使能（回归风险）。
- **`L6FHPME`**（`Sources/ACPI/SSDT-G83-L6FHPME.dsl`）：`XL6F()` 后对 RP01..RP08 调 `HPME()`，
  清 PCIe root-port PME。它针对的是 PCIe PME 源，不是 GPIO E4；而且同样定义 `_L6F`、会把 0x6F
  重新使能。phase3 的采样范围内 E4 是唯一 `STS&GEN=1`，没有证据说 0x6F 的持续源是 root-port PME；
  **不作为 E4 方案**。如果未来 E4 被排除、0x6F 仍风暴，它可以作为单独的 PME 诊断，但仍需证明
  源和 `_L6F` 回归风险。
- 结论：三者都不是“只屏蔽 E4、保留其它 0x6F 事件”的方案。`GPEMASK` 最多是 C 的变体/诊断；
  `L6FMASK`/`L6FHPME` 有 `_L6F` 回归风险。**不要安装。**

### 6.4 bootloader/init-time 判定

- 纯 bootloader patch（改名/删表）只能实现 C；不能精确到 E4。
- `_INI` 预掩码是 init-time 里唯一有价值的精确路线；它必须和 OEM `_L6F` 恢复配合，且 S3 需要
  额外处理。
- `Kernel > Patch`/改 AppleACPIPlatform：NO-GO（版本/签名/安全）。

---

## 7. Route 5 — 其它安全/可逆方案

### 7.1 C（基线）

- 做法：`_L6F→XL6F`，无 `_L6F`；`_PRW→XPRW`。
- 能：零风暴；不写硬件；完全可逆。
- 不能：保留任何 0x6F 事件（包括 RP03/04/05/08 的 wake、可能的其它 pad）。
- 风险：最低；代价是“可能丢 SD/RP wake”。Stage 0 显示 `pmset` 0 GPE wake、手动 wake 正常、
  SD 插入不自动 wake；但没有 `_PRW` 恢复对照，不能证明 C 的代价为零（J3）。
- 判定：**当前唯一 baseline**。

### 7.2 Layer 1：C + `_INI` 预掩码（推荐的第一项可逆测试）

- 做法：保持 C；加 6.2 的 `_INI`，只 `CAGS`（latch）或 `CAGS+条件 GEN0`（persistent）。
- 能：在不会制造 0x6F 风暴的前提下，测试：
  - `_INI` 是否执行；
  - `CAGS` 是否清 E4 latch；
  - `GEN0` 是否可写/读回；
  - E4 是 latch 还是 persistent（通过 `ISME` 二次读 + 后续 T1）。
- 不能：保留正常 0x6F 事件（C 仍屏蔽）；S3 后不重跑。
- 风险：低（无 `_L6F`；GEN0 失败也不会有 handler 派发；最坏是写无效/需要重启）。
- 判定：**GO（单独授权、可逆）**，前提是 T2/T1 证据和备份。

### 7.3 Layer 2：OEM `_L6F`/`_PRW` + `_INI` 预掩码（保留正常事件）

- 做法：禁用 #21（恢复 OEM `_L6F`）；禁用需要的 `_PRW` 抑制（#16–#19）；保留 6.2 的 `_INI`。
- 能：OEM `_L6F` 继续服务 PSWP/WLWK/WWKP/PSW2；E4 在 `_INI` 已掩；正常 0x6F 事件回来。
- 不能：S3 后 `_INI` 不跑；如果固件重写 GEN/STS，E4 可能回来；E16 未处理。
- 风险：中（恢复 OEM `_L6F` 后 0x6F 被使能；如果 `_INI` 失败/顺序不对，风暴回来；回退是
  重新启用 #21 + 重启）。
- 判定：**conditional GO**，只在 Layer 1 证明 `_INI`/写有效后；需要 USB test ESP。

### 7.4 Layer 3：+ `_L6F` wrapper（S3/再次断言保险）

- 做法：在 Layer 2 基础上，重新启用 #21（OEM `_L6F`→`XL6F`），加 wrapper：
  `XL6F()` → E4 `CAGS`/条件 `GEN0`。
- 能：S3/S0ix 后第一发事件重清；运行时自愈；其它 pad 由 `XL6F` 保留。
- 不能：GEN0 失败时带内回退；E16 仍未处理；wrapper 自身是 0x6F 的 method dispatch（但 0x6F
  本来就被 OEM handler 使能，所以不是新的 enabler）。
- 风险：中（比“C 下直接加 wrapper”低，因为 0x6F 已经使能；但仍有 GEN 写/E16/S3 风险）。
- 判定：**conditional GO**，只在 Layer 2 + T4 证明 S3 会重写、且用户接受 E4 wake 损失时。

### 7.5 `_INI` GEN0-only（B1 变体）

- 做法：C + `_INI` `GEN0(E4)`，无 `CAGS`，无 `_L6F`。
- 能：在 C 下安全测试 GEN 写；如果成功，E4 永久掩到重启。
- 不能：不处理 latch 的 STS（GEN=0 后 STS 可能仍 1，但被掩；重启后如果固件恢复 GEN，stale STS
  可能立刻触发）；不保留正常事件；S3 不重跑。
- 风险：低-中；比 `CAGS` 少一次 W1C，但可能在重启/恢复后埋 stale STS。建议先 `CAGS` 再
  `GEN0`（即 6.2 的顺序），不要只 GEN0。
- 判定：**不推荐单独使用**；作为 6.2 的一部分可以。

### 7.6 pad 重配置 / BIOS/EC

- `SGRA`/`SGWP`/`SPC0` 改极性/pull/route：能根治（如果 E4 是极性错/浮空），但没有 board net，
  可能让真实设备失效；不可逆（运行中）；**NO-GO**。
- BIOS 8.90：sibling 8.90 仍受影响（G3），不可降级，无 8.90 ACPI dump；**NO-GO**。
- EC/BIOS 写：**NO-GO**。

---

## 8. 明确回答

### 8.1 `_L6F` wrapper 能否安全地 `ISME(0x000E0004)` + `CAGS(0x000E0004)`？

**语义上可以，但不是“安全的第一步”。**

- `ISME` 只读，`CAGS` 只对 `GPI_GPE_STS` bit4 做 W1C；地址/bit 由 `GADR` 计算，guard 通过；
  和 OEM `AL6F` 对四个 wake pad 的操作同类。**没有类型/越界/ownership 问题。**
- 但：
  1. wrapper 的存在会让 ACPICA/AppleACPIPlatform 把 0x6F 当“有 method 的 runtime GPE”自动使能；
     在 C 下这是新增的 enable，可能把“无风暴”变成“有风暴”。
  2. 如果 E4 是 persistent，`CAGS` 立刻重锁；wrapper 会以 352/s 空转，风暴不变。
  3. `CAGS`/`ISME` 是 `Serialized`；每发调用有解释器锁/对象分配开销；352/s 下要评估。
  4. 如果 E4 是 live wake，`CAGS` 清 status 可能丢事件语义（虽然没有 ACPI consumer）。
  5. `CAGS` 只清 child；如果 E16/其它源也在 0x6F 上，wrapper 不处理它们。
- **安全用法**：在 Layer 2/3（OEM `_L6F` 已经使能 0x6F）里用 wrapper；不要在 C 下直接加。
  先 `XL6F()`，再 `ISME`→`CAGS`→（条件）`GEN0`；`GEN0` 只在 `CAGS` 后仍为 1 时执行；写后
  读回；失败回退 C。

### 8.2 E4 是 persistent level 还是 one-time latch？

- **persistent level**：`CAGS` 清完，pad 仍高，`GPI_GPE_STS` 立刻再置 1；PCH 0x6F 再锁；
  风暴继续。**只有 `GEN0`（或改 pad 路由/极性）能停。**
- **one-time latch**：boot 时 STS 被置 1，pad 后来低；没人清，STS 一直 1；`CAGS` 一次就停，
  `GEN0` 不必要。latch 还可能来自 S3/固件重初始化；需要 T4。
- **toggling/floating**：`CAGS` 可能降低但不清；`GEN0` 能停；根因是 pad 配置/pull，`GEN0`
  只是 mask。
- **现有数据不能区分**：`RX=1` 单次、`STS=1/EN=0`、352/s 循环都兼容 A/B/C/D 模型（phase3 §6）。
  **T2 ≥1 kHz 采样是唯一低风险判别。** 在 T2 之前，任何“CAGS-only 就够”或“必须 GEN0”的断言
  都是 L3。

### 8.3 `GEN0` 是停 level source 的唯一办法吗？

**不是。** 但它是**唯一“只动 E4、不改 pad 功能”的精确 per-pin enable mask**。

其它办法：

1. `CAGS`：只对 latch 有效；persistent 无效。
2. 改 `PADCFG0`：`ROUTE_SCI=0`、`RXEVCFG=edge/disabled`、`RXINV`、`PMODE=native`、pull；
   能停，但改变 pad 功能/电气，可能破坏真实设备；没有 board net 不能做。
3. 清 PCH `GPE0_EN` 0x6F：停整个共享 GPE；C/GPEMASK 的路子；ACPICA 可能重写；不精确。
4. 清 GPIO community 的 GPE 路由（`MISCCFG`/整组 `GPI_GPE_EN`）：广播，影响其它 pad。
5. 移除/禁用 GPIO 控制器/驱动：不可接受。

所以：`GEN0` 是“精确掩 E4”的首选，但不是唯一；它的优势是 **RMW 单 bit、保留 pad 配置和
其它 pad**，代价是可能丢 E4 wake、写语义未在本机证明。

### 8.4 `GEN0` 能否条件化、fail-safe？

**条件化：可以。Fail-safe 到 C：不能带内做到。**

条件化设计：

```
If (ISME(E4)) {
    CAGS(E4)
    If (ISME(E4)) { GEN0(E4) }     // only if still asserted
}
```

或加计数器：连续 N 次 `CAGS` 后仍回来 → `GEN0`。这避免“读回延迟导致永远不 GEN0”。

Fail-safe 的硬限制：

- ACPICA `AcpiEvAsynchExecuteGpeMethod()` 对 `_L6F` 的返回值使用 `ACPI_IGNORE_RETURN_VALUE`；
  即使 `_L6F` 返回 error，之后仍 `AcpiEvAsynchEnableGpe()` → `AcpiEvFinishGpe()` 重新
  `CONDITIONAL_ENABLE`。**AML 无法让 ACPICA 永久 disable 0x6F。**
- `AcpiHwLowSetGpe()` 读 `GPE0_EN`、按软件 `EnableMask` 置/清 bit、写回。AML 在 handler 里
  清 `GPE0_EN` 会被 `AcpiEvFinishGpe()` 覆盖。`L6FMASK` 因此不是持久 mask。
- 唯一可靠回退：**删 wrapper SSDT/恢复 C + 重启**。这不是带内 fail-safe，是运维回退。
- 因此 `GEN0` 必须先在“C + `_INI`”里验证写语义（不会制造风暴），再进 wrapper。不要在
  “C 下直接加 wrapper”的环境里第一次试 GEN0。

### 8.5 kext 能否在不破坏 macOS/安全的前提下可行？

**不能。**

- API 层面：`IOACPIPlatformDevice::installInterruptForGPE` 是 public，但为设备 GPE 设计；
  0x6F 是共享/孤儿 GPE，没有干净 owner；handler 会覆盖 OEM `_L6F` 派发，必须自己 `XL6F()`。
- 资源层面：`VoodooGPIO` 已 map `INT34C5`；kext 再 map/写同一 MMIO 会竞争。
- 安全层面：Apple 明确 kext 有内核完整性/可靠性风险；第三方 kext 需要用户批准；macOS 11+
  AuxKC/重启；OpenCore 注入未签名 kext 需要 `SecureBootModel=Disabled`/降低 SIP。这是安全回退。
- 维护层面：版本脆弱、S3/S0ix 要 power management、回滚要重启、可能 panic；不解决 E16/根因。
- **判定：NO-GO。** 最多做只读诊断 kext，不做写。

---

## 9. 风险矩阵

> 评分是定性：Likelihood（发生概率）× Impact（后果）× Evidence（证据强度）× Reversibility。
> “目标 E4”= 是否只动 E4；“共享 handler”= 其它 0x6F pad 是否继续被服务。

| # | 路线 | 目标 E4 | E16 | STS/GEN 顺序 | level 重锁 | 共享 handler | S0ix/S3 | macOS 解释器 | 回退 | 风险 | 判定 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | **C**（基线） | 否（全 0x6F） | 一并屏蔽 | N/A | N/A | 否 | 稳定 | 已证 | 删 patch/重启 | **低** | **baseline** |
| 1 | D0 `XL6F` only | 否 | 不处理 | N/A | 会 | 是 | wrapper | `_L6F` 公开案例 | 删 SSDT | **高**（重新使能 0x6F） | 只做控制，不做修复 |
| 2 | **D1 `XL6F`+`CAGS`** | 是 | 不处理 | CAGS | 仅 latch | 是 | wrapper | L3 | 删 SSDT | **低-中** | 第一项 wrapper 测试 |
| 3 | **D2 `XL6F`+`CAGS`+条件`GEN0`** | 是 | 不处理 | CAGS→GEN0 | 是 | 是 | wrapper | L3 | 删 SSDT | **中** | 生产候选（过 gate 后） |
| 4 | D3 无条件 `GEN0` | 是 | 不处理 | GEN0（应先 CAGS） | 是 | 是 | wrapper | L3 | 删 SSDT | **中-高**（丢 latch wake） | 不推荐 |
| 5 | **I1 C + `_INI` `CAGS`** | 是 | 不处理 | CAGS | 仅 latch | 否（C）；Layer 2 恢复后是 | `_INI` 一次 | L3 | 删 SSDT | **低** | **第一项可逆测试（推荐）** |
| 6 | **I2 C + `_INI` `CAGS`+条件`GEN0`** | 是 | 不处理 | CAGS→GEN0 | 是 | 否（C）；Layer 2 恢复后是 | `_INI` 一次 | L3 | 删 SSDT | **低-中** | 安全 GEN0 写测试 |
| 7 | Layer 2 OEM `_L6F`+`_PRW`+`_INI` | 是 | 不处理 | CAGS→GEN0 | 是 | 是 | `_INI` 一次/S3 需 `_WAK` | L3 | 重开 #21/重启 | **中** | 保留正常事件的主设计 |
| 8 | Layer 3 + wrapper | 是 | 不处理/可扩展 | CAGS→GEN0 | 是 | 是 | wrapper | L3 | 删 SSDT | **中** | S3 保险 |
| 9 | B1 `_INI` `GEN0` only | 是 | 不处理 | GEN0 only | 是 | 否（C）；OEM 恢复后是 | `_INI` 一次 | L3 | 删 SSDT | **中-高** | 不推荐单独用 |
| 10 | `L6FMASK` | 否（全 0x6F） | 一并 | PCH EN | N/A | 第一发后 | 无效 | **ACPICA 会覆盖** | 删 SSDT | **中** | **NO-GO** |
| 11 | `GPEMASK` | 否（全 0x6F） | 一并 | PCH EN | N/A | 否 | 无效 | L3 | 删 SSDT | **中** | **NO-GO** |
| 12 | kext GPE handler | 可能 | 不处理 | kext | 可能 | 仅当调 `XL6F` | 需 PM | 不保证 | 删 kext/重启 | **高** | **NO-GO** |
| 13 | kext raw MMIO | 是 | 不处理 | kext | 可能 | 是 | 需 PM | 不保证 | 删 kext/重启 | **高** | **NO-GO** |
| 14 | pad 重配置 | 是 | 不处理 | pad | 根治 | 是 | 持久 | L3 | 重启 | **高**（board net 未知） | **NO-GO** |
| 15 | BIOS/EC | 否 | 全部 | N/A | 可能 | N/A | 未知 | N/A | 不可逆 | **极高** | **NO-GO** |

---

## 10. “Do not deploy” 清单

**永不安装/执行：**

1. 旧 `Sources/ACPI/SSDT-G83-GEN0.dsl`：目标是 `PSW2`（GPP_F_4），不是 E4；还定义了 `_L6F`，
   会把 0x6F 重新使能。**回归风险，不是 no-op。**
2. `SSDT-G83-L6FMASK.dsl`：PCH `GPE0_EN` 的 clear 会被 ACPICA `AcpiEvFinishGpe()` 覆盖；
   且定义 `_L6F`。
3. `SSDT-G83-GPEMASK.dsl`：掩整个共享 0x6F，不是只 E4；在 OEM `_L6F` 存在时不可靠。
4. 任何无条件 `GEN0(E4)`（D3/B1）在没有 T2/T5/E16/S3 gate 时。
5. 任何 `GEN0(E16)`：E16 未定性，可能是 live wake。
6. 任何 `SHPO(E4,1)`、`SGRA(E4,*)`、`SGWP(E4,*)`、`SPC0/SPC1(E4,*)`。
7. 任何写 GPIO MMIO / 安装 0x6F handler 的 kext。
8. 任何 BIOS/EC flash/update（8.90 不是修复；sibling 8.90 仍受影响）。
9. 任何在内部 ESP 上“先试试”的 Layer 2/3 变更；必须 USB test ESP + 完整备份。
10. 任何移除 #21（`_L6F→XL6F`）同时新增 `_L6F` SSDT 的组合：会重复定义，表加载失败/丢表。
11. 任何在 C 下直接加 `_L6F` wrapper 的“第一步”：会重新使能 0x6F，persistent 时比 C 更糟。
12. 任何把 `L6FMASK`/`GPEMASK` 当“精确修复”的部署。

**需要单独授权、且必须先过 gate 的：**

- Layer 1（C + `_INI` CAGS/条件 GEN0）：可逆，但仍写硬件。
- Layer 2（恢复 OEM `_L6F`/`_PRW`）：配置变更，可能风暴。
- Layer 3（wrapper）：运行时 `_L6F`，可能风暴。
- 任何 `GEN0` 写。

---

## 11. 推荐设计与最小证据

### 11.1 推荐架构（按风险从低到高）

**推荐结论：如果目标是“保留正常 0x6F 事件”，主设计是 Layer 2（OEM `_L6F`/`_PRW` + `_INI`
预掩码）；第一次单独授权的可逆测试是 Layer 1（C + `_INI` 预掩码）。Layer 3 只在 S3/T4
证明会重写时加。**

```
Layer 0  C（当前）
  └─ 目标：零风暴；代价：所有 0x6F 事件丢失
Layer 1  C + _INI 预掩码（无 _L6F）
  └─ 目标：安全测试 CAGS/GEN0、判定 latch/persistent；不制造风暴
Layer 2  OEM _L6F/_PRW + _INI 预掩码
  └─ 目标：保留正常 0x6F 事件；E4 在 GPE 使能前被掩
Layer 3  Layer 2 + _L6F wrapper
  └─ 目标：S3/S0ix/再次断言的运行时保险；XL6F + E4 CAGS/条件 GEN0
```

**最小风险的设计**：

- 如果用户**不需要**正常 0x6F 事件：**保持 C**。这是零硬件写、零风暴、完全可逆的答案。
- 如果用户**需要**正常 0x6F 事件：
  - 先做 **Layer 1**（C + `_INI`）证明 `_INI` 执行、`CAGS`/`GEN0` 生效，且不制造风暴。
  - 再做 **Layer 2**（恢复 OEM `_L6F`/`_PRW` + `_INI`）；如果 T4 显示 S3 会重写，再加
    **Layer 3** wrapper。
  - 不要从 wrapper 开始；wrapper 是 Layer 3 的运行时保险，不是第一项。

### 11.2 最小证据（从设计到“单独授权的可逆测试”）

**Gate 0a — 纯只读，零配置/硬件变更（必须先做）**

| 证据 | 方法 | 通过条件 | 失败含义 |
|---|---|---|---|
| **E4 latch vs persistent** | T2：≥1 kHz、10 s 采样 `PADCFG0.RXSTATE`、`GPI_GPE_STS` bit4、`GPI_GPE_EN` bit4、PCH `GPE0_STS/EN 0x6F`、`gpe6F` | RX 持续 1 → persistent；RX 大部分 0 且 STS 保持 → latch | 不能选 CAGS vs GEN0；停在 Layer 1 |
| **E16 定性** | T1：全 GPP_E + E16 的 PADCFG/ownership/STS/GEN；T3 设备交互 | E16 不随设备活动断言；或明确它是可接受的低风险 | E16 可能第二风暴源；wrapper 不 fail-safe |
| **当前 macOS 0x6F 派发/风暴** | `ioreg` ACPI Statistics（`GpeCount`/`SciCount`/`GpeLastDispatched`）10 s 差分；`pmset -g log` | 无持续增长 → C 当前不派发 0x6F | 需要先解释现有 0x6F 源 |
| **备份/回滚** | 完整 ESP + USB test ESP + stable config | 可在 1 次重启内回 C | 不允许任何 Layer 2/3 |

**Gate 0b — 配置变更/对照（单独授权；不是硬件写，但会改 EFI/NVRAM）**

| 证据 | 方法 | 通过条件 | 失败含义 |
|---|---|---|---|
| **C 的代价** | 恢复 RP08 `_PRW` + SD 插入/不插入对照 | 明确 C 丢了哪些 wake；用户接受或拒绝 | 不能证明 C 可接受；需要 Layer 2 |
| **macOS `_INI`/`_L6F` 顺序** | ACPI debug boot-arg `debug=0x12a acpi_layer=0x08 acpi_level=0x02`，看 `_INI` 与 “Enabled N GPEs”/`_L6F` 的先后 | `_INI` 在 GPE 使能前；`_L6F` 会被派发 | 预掩码/wrapper 前提不成立；停在 C |

**Gate 1 — Layer 1（C + `_INI`，单独授权）**

- 只写 `CAGS(E4)`（latch）或 `CAGS+条件 GEN0(E4)`（persistent）。
- 通过：`_INI` 执行；`CAGS` 后 `ISME` 变 0（latch）或 `GEN0` 读回 bit4=0（persistent）；无风暴。
- 失败：写无效/地址错/`_INI` 不跑 → 停，回 C；不要进 Layer 2。

**Gate 2 — Layer 2（OEM `_L6F`/`_PRW` 恢复，单独授权）**

- 前提：Gate 1 通过；T2 已判定；E16 已定性；USB test ESP 就绪。
- 通过：正常 0x6F 事件回来（`GpeCount` 增长但 CPU 正常）；E4 不风暴；S0ix 正常。
- 失败：风暴回来 → 立即回 C（重开 #21 + 重启）。

**Gate 3 — Layer 3（wrapper / S3，单独授权）**

- 前提：Gate 2 通过；T4 显示 S3 会重写 GEN/STS；用户接受 E4 wake 损失（如果 GEN0）。
- 通过：S3 后第一发事件被清；无持续风暴；其它 pad 仍工作。
- 失败：GEN0 无效/E16 风暴 → 删 SSDT/回 C。

### 11.3 为什么这是“最小风险”

- Layer 1 在 C 下没有 `_L6F`，所以即使 `GEN0`/`CAGS` 写失败，也不会因为 wrapper 而持续派发
  0x6F；即使固件留了 EN=1，ACPICA 也最多走一次 default disable。最坏是“写没生效”，不是风暴。
- Layer 2 才恢复 0x6F；此时预掩码已经证明；失败可回 C。
- Layer 3 只在 0x6F 已经使能的环境里加 wrapper；它不是新的 enabler。
- 全程只动 E4；E16/其它 pad 不被 `GEN0`/`CAGS` 触碰；共享 handler 在 Layer 2/3 保留。

---

## 12. 来源

### 12.1 本地（L1/L2）

| 路径 | 用途 |
|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10401-10406` | `GADR` |
| `.../DSDT.dsl:10431-10464` | `GGPE` |
| `.../DSDT.dsl:10705-10730` | `SHPO` |
| `.../DSDT.dsl:10748-10789` | `SGRA`/`SGWP` |
| `.../DSDT.dsl:10791-10818` | `CAGS` |
| `.../DSDT.dsl:10820-10848` | `ISME` |
| `.../DSDT.dsl:28729-28770` | `_L6F` |
| `.../DSDT.dsl:10097-10106` | `GPCL[14]` |
| `.../SSDT-5.dsl:2905-2946` | `AL6F`（PSWP/WLWK/WWKP/PSW2） |
| `.../FACP-1.dsl:39-46` | GPE0=0x1860, len=0x20 |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist:937-963` | #21 `_L6F→XL6F` |
| `Sources/ACPI/SSDT-G83-GEN0.dsl:59-87` | 旧 `GEN0` 模板（目标 PSW2） |
| `Sources/ACPI/SSDT-G83-L6FMASK.dsl` | PCH EN mask（不持久） |
| `Sources/ACPI/SSDT-G83-GPEMASK.dsl` | `_INI` PCH EN mask（不精确） |
| `phase3/PHASE3-REPORT.md`、`agents/H2-redteam.md`、`phase3/J3-redteam.md` | 继承事实/red team |

### 12.2 公开（访问日期 2026-11-28）

| 主题 | URL |
|---|---|
| ACPI 6.6 规范（GPE/level/`_PRW`） | `https://uefi.org/specs/ACPI/6.6/` |
| ACPICA `evgpe.c`（disable→dispatch→clear→enable；no handler→disable） | `https://github.com/acpica/acpica/blob/master/source/components/events/evgpe.c` |
| ACPICA `hwgpe.c`（`AcpiHwLowSetGpe` 读-改-写 EN） | `https://github.com/acpica/acpica/blob/master/source/components/hardware/hwgpe.c` |
| ACPICA `evgpeblk.c`（有 method 的 GPE 初始化时使能） | `https://github.com/acpica/acpica/blob/master/source/components/events/evgpeblk.c` |
| ACPICA `utxfinit.c`（GPE 在 `_INI` 后才能使能） | `https://github.com/acpica/acpica/blob/master/source/components/utilities/utxfinit.c` |
| ACPICA changelog（`_Lxx`/`_Exx` 隐式使能） | `https://github.com/acpica/acpica/blob/master/documents/changes.txt` |
| macOS ACPICA 20160930（WTLLegion） | `https://labs.watchthelight.org/WTLLegionOpenCore/docs/HOW-IT-WORKS/` |
| AppleACPIPlatform reversing（ACPICA 代码） | `https://alextjam.es/debugging-appleacpiplatform/` |
| macOS `_L6F` storm / 删除后恢复 | `https://tonymacx86.com/threads/solved-skylake-acpi-error-is-eating-kernel_task.204351/` |
| macOS ACPI 20160930 日志/`_Lxx` 执行 | `https://www.insanelymac.com/forum/topic/350754-opencore-general-discussion/page/190/` |
| macOS `GPE _L6B has no implementation` | `https://www.tonymacx86.com/threads/how-to-build-your-own-imac-pro-successful-build-extended-guide.229353/page-754` |
| IOACPIFamily（`installInterruptForGPE`） | `https://github.com/apple-oss-distributions/IOACPIFamily` |
| Apple kext 安全（AuxKC/用户批准/Reduced Security） | `https://support.apple.com/guide/security/securely-extending-the-kernel-sec8e454101b/web` |
| Apple TN2459（User-Approved KEXT Loading） | `https://developer.apple.com/library/archive/technotes/tn2459/_index.html` |
| OpenCore ACPI Patch/Add 顺序 | `https://dortania.github.io/docs/latest/Configuration.html` |
| OpenCore SecureBootModel/未签名 kext | `https://dortania.github.io/OpenCore-Post-Install/universal/security/applesecureboot.html` |
| Intel TGL GPIO 寄存器（GPI_GPE_STS/EN, PAD_CFG_BASE） | `https://review.coreboot.org/c/coreboot/+/64088/4/src/soc/intel/tigerlake/include/soc/gpio_defs.h` |
| Linux pinctrl-intel（GPI_GPE_EN wake/SCI） | `https://github.com/torvalds/linux/blob/master/drivers/pinctrl/intel/pinctrl-intel.c` |
| G83/HS sibling GEN0 实测 | `https://github.com/soimy/dynabook-g83hs-acpi-fix` |

---

## 13. 仍未解决（L3/unknown）

1. **E4 latch vs persistent**：T2 未做；现有 `RX=1` 单次不能区分。
2. **E4 的物理 net / owner / wake**：board net 未知；T3 未做；如果是 live wake，`GEN0` 会丢。
3. **E16 的未来行为**：`GEN=1/STS=0`，无 handler；是否会断言未知。
4. **macOS `_INI` 顺序**：ACPICA 设计是 `_INI` 先于 GPE 使能；Apple 2016 fork 未在本机证明。
5. **macOS `_L6F` 自动使能**：公开 Asrock 案例支持；本机未做控制实验。
6. **GEN 写语义/锁**：G3 sibling Linux 可写；本机 8.60/macOS 未测；`PADCFGLOCK/TX` 未读。
7. **S3/S0ix 是否重写 GEN/STS**：T4 未做；`_INI` 不覆盖 S3。
8. **C 的实际代价**：RP08 `_PRW` 恢复对照未做；“C 代价为零”未证。
9. **`_INI` 结果的可观测性**：macOS 侧没有简单的 MMIO 读工具；需要 ACPI debug 或后续 Linux
   只读 T1 才能确认 `GEN0` 读回。
10. **#20 `GGPE 0x6F→0x69`**：在 `_PRW` 改名后是死代码；恢复 `_PRW` 时会污染测试，必须先处理。

---

*End of D report. Design only; no deployment, no hardware write, no EFI/ACPI/BIOS/EC change.*
