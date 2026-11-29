# F — macOS Layer 1/2/3 design v2 (Phase 5)

> **ERRATA (Phase 7):** the `E4RS=0x40` success oracle below is from the Phase-5
> design. The Phase-7 candidate uses `0x00` for success and `0x02–0x12` for
> failures. See `docs/architecture/LAYER1.md`.

> **只读设计，不部署。** 本文没有编译/加载 AML，没有安装 SSDT/kext，没有修改 EFI/config.plist/
> ACPI/BIOS/EC/NVRAM，没有写任何寄存器，没有重启/进入 Linux，没有执行候选代码。只做了本地文件
> 读取、公开源码阅读、`ioreg`/`kmutil`/`strings`/`log show` 的只读检查和算术复核。唯一写入是本文件。
>
> **继承输入：** `phase5/PHASE5-BRIEF.md`、`phase4/D-macos-precise-mask.md`、`phase4/F-redteam.md`
> （含 A–E/脚本审计）、`phase3/PHASE3-REPORT.md`、本地 DSDT/SSDT、稳定 C 配置。
>
> **证据等级：** **L1** 本机直接观测（文件/行号/字节/命令输出）；**L2** 高置信推断（源码 + 多源/
> 本地事实闭合）；**L3** 假设/未在本机验证；**L4** 已排除。公开来源访问日期 **2026-11-28**。
>
> **能力维度（与 L1–L4 不同）：** **D** 设计可行；**C** 离线编译可行；**M** macOS 实际执行可行；
> **W** 硬件写有效；**S** 睡眠/恢复可靠；**L** 长期部署安全。每个候选分别标注，禁止把
> “设计可行”当成“已可部署”。

---

## 0. 结论（先看这里）

1. **C 仍是唯一可部署基线。** 本文不授权 Layer 1/2/3 的任何安装或写入。C =
   `_L6F→XL6F`（config #21）+ `_PRW→XPRW`（#16–#19）+ `_L6F` 不存在；macOS 在 0x6F 上没有
   method/handler，ACPICA 在初始化时不会使能它。当前抽查 `GpeLastDispatched=110`（0x6E），
   `acpi-wake-gpe` 中没有 0x6F；没有持续 0x6F 风暴（L1，当前系统）。
2. **Layer 1 v2 = 保持完整 C，只加一张 Darwin-only SSDT：`E4MK._INI` + 自包含 `E4G0`
   （GEN0 等价方法）。`E4G0` 不是 `External`，它自己定义 method-local `OperationRegion`/
   `Field`、1-bit `E4EN`/`E4E16`、RMW 和 readback。Layer 1 不定义 `_L6F`。**
3. **`_INI` 顺序已被 ACPICA 20160930 源码闭合到 L2：** `AcpiEnableSubsystem()` 只创建 GPE block
   并清 PCH `GPE0_EN/STS`；`AcpiInitializeObjects()` 先跑 module-level code、再跑 `_REG`、再跑
   每个 device 的 `_STA`/`_INI`；`AcpiUpdateAllGpes()` 才使能有 `_Lxx/_Exx` method 的 GPE，而且
   ACPICA 注释要求它在 `_PRW` 之后调用。因此 `_INI` 在 0x6F 被使能之前，`_PRW` 在 `_INI` 之后。
   Apple 的 `AppleACPIPlatform` 二进制包含同一套 `nsinit`/`evgpe` 字符串（L1），但 Apple 具体
   调用 `AcpiUpdateAllGpes()` 的位置仍是 L3；**Layer 1 的安全性不依赖这个顺序，Layer 2 的
   mask 有效性依赖它。**
4. **Layer 1 的失败模式是“没写/没 mask”，不是“风暴”。** 因为不定义 `_L6F`，即使 `E4G0`
   被锁/no-op/地址 guard 拒绝，0x6F 也没有 method 派发；ACPICA 最坏只在第一发事件走
   default disable。**这是 Layer 1 必须先于 Layer 2/3 的唯一理由。**
5. **E16 在 Layer 1 完全不动。** `E4G0` 的 `PADCFG0` 身份 guard 对 E16（`0x02080100`）不匹配，
   不会误写 E16。E16 仍是 Layer 2/3 的阻断项：一旦恢复 `_L6F`，E16 是第二个“已使能、未断言”
   的 orphan 源；它断言时 `AL6F` 不处理它。
6. **S0ix/S3 后 `_INI` 不会重跑。** Layer 1 的“无 `_L6F`”安全属性保持，但 mask 可能被固件重写；
   Layer 2 是否需要在 resume 后重新 mask，取决于 T4；Layer 3 wrapper 只在 T4 证明会重写时才有
   必要。**wrapper 不是 Layer 1 的必需品，也不是“更安全的第一步”。**
7. **Layer 3 wrapper 的失败不是带内 fail-safe。** ACPICA 在 `_L6F` 返回后一定
   `AcpiEvFinishGpe()` → `CONDITIONAL_ENABLE` 重写 PCH `GPE0_EN`；AML 无法让 ACPICA 永久 disable
   0x6F。`E4G0` 失败时 wrapper 仍在、0x6F 仍使能，storm 继续；唯一回退是删 SSDT/回 C + 重启。
8. **`#20` 不是 per-call patch，而是把 `GGPE` 的 `Return(0x6F)` 字面量改成 `0x69`。** `GGPE`
   只被 7 个条件 `PPRW` 方法调用；因此 #20 影响的是这 7 个 `PPRW`，不是“某一次 `GGPE` 调用”。
   当前 `acpi-wake-gpe` 显示 50 个 endpoint 为 0x69、7 个为 0x6D、1 个为 0x6E、0 个为 0x6F
   （L1），与 #20 + C 的 `_PRW` 状态一致。
9. **Layer 2 的前置不是“Layer 1 设计完”，而是：** Layer 1 实测 `E4RS=0x40` + 无 storm；
   `_INI` 顺序被 macOS 侧证据接受；E16 定性或书面接受；`#20`/`PPRW`/`_PRW` 逐项核对；
   完整 ESP + USB test ESP + 回滚演练；用户书面接受 E4（及可能的 E16）wake 损失。
10. **当前没有 GO。** Layer 1 是未来单独授权的硬件写测试；Layer 2/3 是条件候选；kext、
    pad 重配置、BIOS/EC 仍是 NO-GO。

---

## 1. 证据基线与对 D/F 的更正

### 1.1 本机事实（L1）

| 项 | 值/位置 | 说明 |
|---|---|---|
| DSDT | `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`；SHA256 `b97a49fa…b44c` | OEM ID `TOSHIB`，Table ID `A010D`，OEM revision `0x20230620`；header `:10-21` |
| E4 ACPI 编码 | `0x000E0004`（group 14, pin 4） | `GGRP`/`GNMB` `:10420-10429`；`GPCL[14]` `:10097-10106` |
| E4 `PADCFG0` | `0x00080102`（PMODE=0, TXDIS=1, RXEVCFG=level, ROUTE_SCI=1, RXSTATE=1） | E3b `run/e3b3.json` `target padcfg0`；G3 sibling 同 mask |
| E4 `PADCFG1` | `0x00000030`（IRQ 48） | E3b `target padcfg1` |
| E4 `GPI_GPE_STS` | `0xFD6A014C` = `0x14`（bit4=1, bit2=status-only） | E3b `gpe_words` |
| E4 `GPI_GPE_EN` | `0xFD6A016C` = `0x10010`（bit4=E4, bit16=E16） | E3b `gpe_words` |
| E4 `HOSTSW_OWN` | `0xFD6A00BC` = `0x2080`，bit4=0（ACPI-owned） | E3b `target hostsw`；`GADR(14,3)` = `0xBC` |
| E4 `PAD_OWN` | 0 | E3b `controls` |
| E4 `PADCFGLOCK` | bit4=0 | E3b `controls` |
| E4 `PADCFGLOCKTX` | bit4=1 | E3b `controls`；只锁 TX，不是 GEN |
| E4 `RX` | 599/599 = 1（30 s） | E3b/PIN-IDENTITY；30 s 观测，不是“永远高” |
| E16 | `0x000E0010`；`PADCFG0=0x02080100`（edge）；`PADCFG1=0x3C`；`STS=0`；`GEN=1`；`HOSTSW` bit16=0；`PAD_OWN=0` | E3b `e16 *`；pin 242 `ISH_GP_7` 只是默认名 |
| `LPCB` | GNVS field，`DSDT.dsl:9519`；当前推算 `0xFD000000` | `GADR` `:10401-10406`；E3b `INT34C5` 窗口 `0xFD6A0000` |
| `PCHS/PCHL` | `PCHL=0x02` `:9461`；`PCHS` field `:9467` | `PCHS==PCHL` 才用 `GPCL`，否则 `GPCH` |
| `_L6F` | `:28729-28770`；`CPRT` 分支 `:28736` | `CPRT=0` 时只调 `AL6F`；`P0L6..P3L6` 跳过 |
| `AL6F` | `SSDT-5.dsl:2905-2946` | 只处理 `PSWP/WLWK/WWKP/PSW2`；**E4 不在其中** |
| `CAGS` | `:10791-10818`；method-local region `:10808`；写 `STSX` `:10815` | 只 W1C `GPI_GPE_STS` 单 bit |
| `ISME` | `:10820-10848`；region `0x24`，`STSX`/`GENX` `:10842-10844`；return `:10845` | 只读 `(STS & GEN) >> bit` |
| `GPC0` | `:10466-10478` | 读 `PADCFG0`，method-local region |
| `GGPE` | `:10431-10464`；`Return(0x6F)` `:10440` | 非 direct 组返回 0x6F |
| `PPRW` | `:8517-8594`；`GGPE` 调用 `:8519,8533,8538,8550,8561,8572,8583,8594` | 7 个条件 `PPRW`；只在 `PSWP/PSW2/WLWK/WWKP` 匹配时定义 |
| root-port `_PRW` | RP01 `:14064`、RP02 `:14336`、RP03 `:14608`、RP04 `:14880`、RP05 `:15152`、RP08 `:15968` 等 | 每处 `CondRefOf(PPRW)` 后 `Return(PPRW())`，否则 `GPRW(0x69,4)` |
| `PXSX._PRW` | 每 RP 内，如 `:14048` | 直接 `Return(GPRW(0x69,4))`；不在 #16–#19 改名范围 |
| `_L69` | `:27837` | 引用 `TXHC`/`PC01`/`TRP*`；`L6FHPME` 注释称 `PC01/TRP*` 不存在 |
| `_PTS/_WAK` | `:7637-7648` / `:7650-7659` | `_WAK` 调 `SWAK/RWAK/NWAK/TOAK/EWAK`；无 E4 GPIO hook |
| `GPRW` | `:25750` | 返回 `Package{Arg0, sleep-state}` |

**C 配置（L1）：** `Backups/stable-hardmask-20261127-1938/OC/config.plist`

- Add `:65-71` `SSDT-G83-RPWAKE.aml` Enabled=true；`:73-79` `SSDT-G83-PWRWAKE.aml` true；
  `:81-87` `SSDT-G83-GPEMASK.aml` false；`:89-95` `SSDT-G83-L6FHPME.aml` false；
  `:97-103` `SSDT-G83-L6FMASK.aml` false。
- Patch `:724-765` RP03 `_PRW→XPRW` true；`:766-807` RP04 true；`:808-849` RP05 true；
  `:850-891` RP08 true；`:892-930` `GGPE 0x6F→0x69` true；`:931-969` `_L6F→XL6F` true，
  Count=1。

**当前 macOS 只读抽查（L1，2026-11-28，值会变）：**

```
$ ioreg -p IOService -n AppleACPIPlatformExpert -l -w0 | grep "ACPI Statistics"
"ACPI Statistics" = {"GpeLastDispatched"=110,"MethodCount"=30051,
                     "SciCount"=25380,"GpeCount"=25380,"FixedEventCount"=0}
（5 s 后）"GpeLastDispatched"=110,"MethodCount"=30170,
          "SciCount"=25490,"GpeCount"=25490
```

- 5 s 差分：`GpeCount/SciCount +110`（约 22/s），`MethodCount +119`；`GpeLastDispatched=110`
  = **0x6E**，不是 0x6F。当前 C 没有持续 0x6F 风暴。
- `acpi-wake-gpe` 直方图：**50×105（0x69）、7×109（0x6D）、1×110（0x6E）、0×0x6F**。
  50 个 PCIe endpoint 都是 0x69；没有 0x6F wake GPE。
  命令：`ioreg -p IOACPIPlane -l -w0 | grep -o '"acpi-wake-gpe" = [0-9]*' | sort | uniq -c`。
- `kmutil showloaded`：`com.apple.driver.AppleACPIPlatform (6.1)`、
  `com.apple.iokit.IOACPIFamily (1.4)`。
- `BootKernelExtensions.kc` 含 ACPICA 字符串：`Initializing Device/Processor/Thermal objects`、
  `during %s._INI execution`、`Executed %u _INI methods`、`No handler or method for GPE`、
  `Initializing General Purpose Events`、`Completing Region/Field/Buffer`。这是 Apple 的
  ACPICA `nsinit`/`evgpe` 代码路径存在的直接字符串证据（L1）；版本 20160930 仍是公开日志 + L2。
  复现：`grep -a -o "Executed %u _INI methods" /System/Library/KernelCollections/BootKernelExtensions.kc`
  （其余字符串同理；只读）。

**E3b-3 原始数据（L1）：** `phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/run/e3b3.json`：
`boot_id=<BOOT_ID>-…`、DSDT SHA `b97a49fa…`、`PADCFG0=0x00080102`、`PADCFG1=0x30`、
`STS=0x14`、`EN=0x10010`、`HOSTSW=0x2080`、`PAD_OWN=0`、`RX=1`、E16 `GEN=1/STS=0`。

**修正：** `PIN-IDENTITY.md` 把 `SATA_DEVSLP_0` 称为“板级功能名”是 overclaim；它是 Intel
TGL-LP NF1 原生复用名，不是 Dynabook board net（PHASE5-BRIEF §3.1）。本文不依赖任何板级 net
假设；E4 的物理 owner/wake 仍是 L3。

### 1.2 对 D/F 的更正/加强

| # | D/F 的说法 | v2 更正/加强 | 证据 |
|---|---|---|---|
| 1 | D §2.3：`_INI` 在 GPE 使能前是 ACPICA 设计（L2/L3） | **加强到 L2**：ACPICA 20160930 的 `AcpiEnableSubsystem` 只创建/清 GPE block；`AcpiInitializeObjects` 才跑 `_INI`；`AcpiUpdateAllGpes` 才使能 method GPE，且注释要求 `_PRW` 之后。Apple 二进制含同一 nsinit 代码（L1），Apple 调用点仍 L3。 | ACPICA `utxfinit.c`、`nsinit.c`、`evgpeinit.c`、`evgpeblk.c`、`evxfgpe.c`；`BootKernelExtensions.kc` strings |
| 2 | F §2.4 #6：method 内 `OperationRegion` “可重复/泄漏未证，应 scope 级” | **部分修正**：OEM 自己的 `CAGS`/`ISME`/`GPC0`/`SPC0` 就在 method 内创建 region/field，且在 0x6F 风暴中可高频执行；method-local 是 OEM 已验证模式。scope 级**动态地址**反而在 table load 期不可 guard，风险更高。v2 用 method-local + guard。 | `DSDT.dsl:10471,10490,10808,10839` |
| 3 | F §2.3/#20：“#20 不是全局死代码；其他 `PPRW` 可能生效” | **精确化**：#20 改的是 `GGPE` 的 `Return(0x6F)` 字面量（`a4 0a 6f`→`a4 0a 69`），不是某次调用；`GGPE` 只被 7 个 `PPRW` 调用。因此 #20 对这 7 个 `PPRW` 全局生效，对直接 `GPRW(0x69,4)` 的 `_PRW` 无影响。 | config `:892-930`；`DSDT.dsl:10440`；`GGPE` 调用点 8 处；`acpi-wake-gpe=105` |
| 4 | D §2.5：macOS 20160930 不可靠执行 table body 裸 `If`/`Store` | **保留但限定**：本机 `PWRWAKE.aml` 的 `If (_OSI("Darwin")) { Scope; Method(_PRW) }` 是 93 B 的 table-body 代码，Enabled=true；Stage 0 有 3 次 PWRB wake。可作“module-level `_OSI` 可能工作”的 L3 旁证，但不足以证明所有 table-body 代码可靠。v2 不依赖 table-body 执行。 | `PWRWAKE.aml` bytes；`phase3/PHASE3-REPORT.md:190-218` |
| 5 | `SSDT-G83-RPWAKE` 是 C 的 `_PRW` 抑制机制 | **更正**：它在 Darwin 下是 `If (!_OSI("Darwin"))`，条件为假；macOS 上不定义任何 `_PRW`。C 的抑制来自 #16–#19 的 rename，不是这张 SSDT。 | `RPWAKE.dsl`；`RPWAKE.aml` `a0 43 0a 00 92 5f 4f 53 49…` |
| 6 | F/D：`#20` 在 C 下“对四个改名 `_PRW` 是死代码” | **成立但不够**：对四个改名 `_PRW` 是死；对 7 个 `PPRW` 仍生效（若定义）。当前 `acpi-wake-gpe=0x69` 证明 endpoint 路径在用 0x69。 | `ioreg` 直方图；`DSDT.dsl:8517-8594` |
| 7 | F：`E16` 未定性 | **保持 L3**：`GEN=1/STS=0`，edge，`ISH_GP_7` 只是默认名；Layer 1 不碰它；Layer 2/3 必须书面选择。 | E3b；`phase3/PHASE3-REPORT.md:136-149` |

### 1.3 L4 — 已排除（不要再作为设计前提）

- **E4 是指纹数据 IRQ/reset/power。** 物理指纹是 Synaptics USB WBDI `06CB:00D4`；ACPI
  `FPNT` 在 `SPI1`，`_CRS` 用 `GFPI=GPP_E_3`/`GFPS`，没有 `_PRW/_DSM`；E4 不在其中。
  E4 高电平也与“低有效指纹 detect”矛盾。指纹 FFC sideband 只剩 L3 弱假设。
- **E4 是触摸板 IRQ / BT / WWAN / SD / EC / PD。** 这些的 ACPI 路径分别是
  `GPDI=GPP_B_20`、`GBTK=GPP_B_4`、无 SIM/未定、`PXSX`/RP08、`_GPE=0x6E`、EC/USBC；
  E4 不在其中。
- **`SATA_DEVSLP_0` 是 Dynabook board net。** 它是 Intel TGL-LP NF1 原生复用名；`PMODE=0`
  GPIO，不是 native SATA 功能。
- **在 C 下直接加 `_L6F` wrapper 是“安全的第一步”。** 它是 0x6F 的 method enabler；
  persistent E4 下会把“无 storm”变成“有 storm”。Layer 3 只在 Layer 2 已使能 0x6F 后使用。
- **`L6FMASK` 是持久 mask。** ACPICA 在 `_L6F` 返回后 `CONDITIONAL_ENABLE` 重写 PCH
  `GPE0_EN`；AML 的 clear 是瞬时的。
- **`GPEMASK` 是精确 E4 修复。** 它掩整个共享 0x6F，不是只 E4；在 OEM `_L6F` 存在时不可靠。
- **失败的回滚可以带内完成。** Layer 2/3 的 `_L6F` 失败不能带内 disable 0x6F；只能删 SSDT/
  回 C + 重启。

---

## 2. `_INI` 可达性与顺序（核心问题）

### 2.1 ACPICA 20160930 的实际调用图（L2）

以 `open-acpica/acpica` tag `R09_30_16` 为准（与 macOS 公开日志的 20160930 同代）：

```
AcpiInitializeSubsystem()
  -> AcpiLoadTables()
  -> AcpiEnableSubsystem(Flags)
       -> AcpiEnable()                       // 进入 ACPI mode
       -> AcpiTbInitializeFacs()
       -> AcpiEvInitializeEvents()
            -> AcpiEvFixedEventInitialize()  // 固定事件先 disable
            -> AcpiEvGpeInitialize()
                 -> AcpiEvCreateGpeBlock()   // FADT GPE0 block
                      -> AcpiEvCreateGpeInfoBlocks()
                           // 写 0x00 到 PCH GPE0_EN，写 0xFF 到 STS
                      -> AcpiEvMatchGpeMethod()
                           // 注册 _Lxx/_Exx；对 0x6F 先 disable
       -> AcpiEvInstallXruptHandlers()       // SCI + GlobalLock
  -> AcpiInitializeObjects(Flags)
       -> module-level code list             // DSDT/SSDT table-body code
       -> AcpiNsInitializeObjects()          // region/field/buffer/package
       -> AcpiNsInitializeDevices(Flags)
            -> \_SB._INI (if present)
            -> _REG methods
            -> walk all Device/Processor/Thermal:
                 -> _STA (if present)
                 -> _INI (if present and device present)
  -> OS evaluates _PRW methods               // OSPM, not ACPICA nsinit
  -> AcpiUpdateAllGpes()
       -> AcpiEvInitializeGpeBlock()
            // 使能所有有 _Lxx/_Exx 且非 ACPI_GPE_CAN_WAKE 的 GPE
```

关键点（逐条对应源码）：

1. `AcpiEnableSubsystem()` 的注释（`utxfinit.c`）：
   > “Fixed events are initialized and enabled here. GPEs are initialized, but cannot be enabled
   > until after the hardware is completely initialized (SCI and GlobalLock activated) and the
   > various initialization control methods are run (_REG, _STA, _INI) on the entire namespace.”
2. `AcpiEvGpeInitialize()` 只调用 `AcpiEvCreateGpeBlock()`（`evgpeinit.c`），不调用
   `AcpiEvInitializeGpeBlock()`；因此 method GPE 此时只是注册 + disable。
3. `AcpiEvCreateGpeInfoBlocks()` 明确“Disable all GPEs within this register”写 `0x00` 到
   PCH `GPE0_EN`，“Clear any pending GPE events”写 `0xFF` 到 `GPE0_STS`（`evgpeblk.c`）。
   这发生在 `_INI` **之前**。注意：它清的是 **PCH GPE0 block**，不是 GPIO 的 `GPI_GPE_EN`。
4. `AcpiInitializeObjects()` 先执行 module-level code，再 `AcpiNsInitializeObjects()`，再
   `AcpiNsInitializeDevices()`（`utxfinit.c`）。`AcpiNsInitializeDevices()` 的注释：
   > “Walk the entire namespace and initialize all ACPI devices. This means running _INI on all
   > present devices.”
   `AcpiNsInitOneDevice()` 先 `_STA`，只有 `PRESENT` 才跑 `_INI`；`_HID` 不是条件（`nsinit.c`）。
5. `_PRW` 不在 `AcpiNsInitializeDevices()` 里执行。`evgpeinit.c` 的历史注释明确：
   > “As of 10/2010, the _PRW method execution has been removed... The host OS must in fact
   > execute all _PRW methods...”
6. `AcpiUpdateAllGpes()` 的注释（`evxfgpe.c`）：
   > “Complete GPE initialization and enable all GPEs that have associated _Lxx or _Exx methods...
   > NOTE: Should be called after any GPEs are added to the system. Primarily, after the system
   > _PRW methods have been run...”
   它调用 `AcpiEvInitializeGpeBlock()`，后者遍历所有有 `_Lxx/_Exx` 且非 `CAN_WAKE` 的 GPE，
   `AcpiEvAddGpeReference()` 使能（`evgpeblk.c`）。
7. 派发时（`evgpe.c`）：
   - `AcpiEvGpeDispatch()` 先 `AcpiHwLowSetGpe(DISABLE)`；
   - 无 handler/method → 报 “No handler or method for GPE … disabling event”，永久 disabled；
   - 有 method → 异步执行 `_Lxx`；
   - 返回后 `AcpiEvAsynchEnableGpe()` → `AcpiEvFinishGpe()`：level 清 PCH STS，然后
     `AcpiHwLowSetGpe(CONDITIONAL_ENABLE)` 按 `EnableMask` 重写 PCH `GPE0_EN`。
   `hwgpe.c` 的 `AcpiHwLowSetGpe()` 是读 PCH EN、改单 bit、写回；**AML 在 handler 里清
   PCH EN 会被覆盖**。

### 2.2 对本机的含义

| 阶段 | PCH `GPE0_EN` 0x6F | E4 `GPI_GPE_EN` bit4 | `_L6F` 是否存在 | 结果 |
|---|---|---|---|---|
| 固件刚交接 | 可能 1 | 1 | OEM 有（C 已 rename） | 未初始化 |
| `AcpiEnableSubsystem` 后 | **0**（block 创建时清） | 1 | Layer 2 已注册但 disabled | 无 SCI |
| `_INI` 执行时 | **0** | 1（尚未 mask） | Layer 2 已注册但 disabled | 可安全写 E4 |
| `_PRW` 评估时 | 0 | 0（Layer 1/2 成功 mask） | Layer 2 已注册 | 不 arm 0x6F 的 E4 |
| `AcpiUpdateAllGpes` 后 | Layer 2=1；Layer 1=0 | 0 | Layer 2 有；Layer 1 无 | Layer 2 其它 pad 正常；E4 不贡献 |
| S0ix/S3 resume | 可能被固件重写 | 可能被重写 | 仍存在 | `_INI` 不跑；Layer 2 可能 storm；Layer 1 无 `_L6F` 不 storm |

**一个容易漏掉的细节：** `AcpiEvCreateGpeInfoBlocks()` 清的是 **PCH GPE0** 的 EN/STS，
不是 GPIO 的 `GPI_GPE_STS`/`GPI_GPE_EN`。所以冷启动时 PCH 0x6F 的 STS 被清，但 E4 的
`GPI_GPE_STS` bit4 仍是 1；一旦 0x6F 在 `AcpiUpdateAllGpes` 后被使能，2-tier OR 会立刻
把 PCH 0x6F 再拉高。E4 的 child STS 必须在 `_INI` 里清/掩，不能指望 PCH block 的清 STS
顺带清掉 GPIO child。这也是 `CAGS` 之后仍要 `GEN0` 的原因（如果 E4 是 persistent level）。

**结论：** 在 ACPICA 20160930 的设计里，`_INI` 有一个真实窗口：PCH 0x6F 已经被 block 创建
清掉，method GPE 还没被 `AcpiUpdateAllGpes` 使能，GPIO E4 的 GEN 还是 1。此时 `CAGS`/`E4G0`
只动 E4，不会触发 0x6F SCI。**这正是 Layer 1 的立足点。**

### 2.3 Apple 侧证据与限制

- **L1：** `BootKernelExtensions.kc` 含 `Initializing Device/Processor/Thermal objects`、
  `during %s._INI execution`、`Executed %u _INI methods`、`No handler or method for GPE`、
  `Initializing General Purpose Events`、`Completing Region/Field/Buffer`。这说明 Apple 的
  `AppleACPIPlatform` 包含 ACPICA `nsinit`/`evgpe` 代码路径，且 `_INI` 错误路径/无 handler
  disable 路径都在。
- **L2：** `kmutil showloaded` 显示 `AppleACPIPlatform 6.1`；公开 macOS 日志显示内嵌
  ACPICA 20160930（D §2.1 的来源）。因此用 20160930 源码分析 Apple 的**代码语义**是合理的。
- **L3：** Apple 具体在哪个 IOKit 生命周期调用 `AcpiUpdateAllGpes()`、是否在 `_INI` 之前
  调用，未在本机直接观测。若 Apple 在 `_INI` 前调用 `AcpiUpdateAllGpes()`，Layer 2 的
  `_INI` 预掩码会晚于 0x6F 使能；Layer 1 仍安全（无 `_L6F`）。
- **L3：** 自定义 `_HID "GABF001"` 的 `_INI` 是否一定被 Apple 执行。ACPICA 的
  `AcpiNsInitOneDevice()` 不看 `_HID`，只看 `_STA`/`_INI`；Apple 若未改这段，就会执行。
  `PWRWAKE`/`DEEPIDLE` 的 table-body `_OSI` 是旁证，不是 `_INI` 证明。
- **L1/L3：** 现有日志没有 `_INI` trace。`ACPI Statistics` 只能证明“当前没有 0x6F 风暴/
  `GpeLastDispatched=0x6E`”，不能证明 `_INI` 顺序。`DEEPIDLE` 的 `Store("S0IX: ...", Debug)`
  字符串没有出现在已捕获日志里，说明 ACPI debug 输出未开启或未被捕获。

### 2.4 如何验证（只读/未来授权）

**现在可做的只读检查：**

1. `ioreg -p IOService -n AppleACPIPlatformExpert -l -w0 | grep "ACPI Statistics"`，
   10 s 差分 `GpeCount`/`SciCount`/`GpeLastDispatched`。当前 22/s、last=0x6E；若出现
   0x6F 或 ~350/s，说明有 0x6F 派发。
2. `ioreg -p IOACPIPlane -l -w0 | grep -o '"acpi-wake-gpe" = [0-9]*' | sort | uniq -c`。
   当前 50×0x69、7×0x6D、1×0x6E、0×0x6F；这是 C 的 wake GPE 现状。
3. 离线 ACPI/源码：本文 §2.1 的源码路径 + 本地 DSDT 的 `_INI`/`_L6F`/`_PRW` 结构。
4. `pmset -g log` 的 wake reason（已有 Stage 0：113 RTC + 3 PWRB，0 GPE，59 s S0ix）。

**未来单独授权（配置变更，不是硬件写）：**

- **只读 `_INI` probe（L1a）**：一张 Darwin-only SSDT，`E4MK._INI` 只做
  `Store("E4INI: enter", Debug)`、`Store(ISME(E4), Debug)`、`Store(E4EN, Debug)`；
  **不调用 `CAGS`/`E4G0`**。需要 ACPI debug boot-arg
  `debug=0x12a acpi_layer=0x08 acpi_level=0x02`（D §11.2 的 Gate 0b）。它验证：
  `_INI` 是否执行、`_HID` 设备是否被 walk、`ISME(E4)` 是否为 1、`E4EN` bit4 是否为 1。
  它**不**验证 `_INI` 与 `AcpiUpdateAllGpes` 的先后；那需要 Layer 1b/2 的行为对照。
- **Layer 1b 行为对照**：如果 `E4RS=0x40` 且 `_INI` 在 GPE 使能前，Layer 1 无 storm；
  但 Layer 1 无 `_L6F`，无 storm 不能区分“mask 成功”与“0x6F 本来没使能”。真正区分
  顺序的是 Layer 2 的首发：`_INI` 先 mask → 无 storm；`_INI` 后 mask → 先 storm 后停。
  这就是为什么 **Layer 2 必须等 Layer 1 的 `E4G0` 写语义证明**。
- **`E4RS` 可观测性**：`E4G0` 返回码写入 `\_SB.E4RS`；没有简单的 macOS 用户态读 ACPI
  Name 的工具。可用 `Debug` 字符串（需 boot-arg），或在 Layer 2 用 `ACPI Statistics`
  的行为对照。不要假装 `ioreg` 能直接读 `E4RS`。

---

## 3. Layer 1 v2 设计

### 3.1 目标与硬约束

**目标：** 保持完整 C；不恢复共享 0x6F；不定义 `_L6F`；在 Darwin 下只对 E4 做 `_INI`
预掩码；证明 `_INI` 可达、`CAGS`/`E4G0` 的写语义、以及失败不会制造风暴。

**“保持完整 C” 的精确含义：** #16–#21 全部维持 C 的 Enabled 状态；现有 Add 条目
（RPWAKE/PWRWAKE/DEEPIDLE 等）不变；只 **新增** 一张 `SSDT-G83-E4INI.aml` 到 ACPI Add。
不 disable #21，不恢复 `_L6F`，不改 `_PRW`，不碰 #20。

**硬约束：**

- 不定义 `_L6F`，不调用 `XL6F`，不调用 `AL6F`。
- 不写 PCH `GPE0_EN`/`GPE0_STS`；不写 `HOSTSW_OWN`/`PADCFG0`/`PADCFG1`；不调用
  `SHPO`/`SGRA`/`SGWP`/`SPC0`/`SPC1`。
- 只对 `0x000E0004` 的 `GPI_GPE_EN` bit4 做 RMW 清零；保留 bit16 和其它位。
- 失败不“自动恢复 0x6F”：不写 GEN=1，不写 PCH EN=1，不重新安装 handler。
- 所有 OEM 对象先 `CondRefOf`；地址先 guard；写后 readback。
- `Serialized`；不共享 `NotSerialized` 计数器。

### 3.2 SSDT 结构

**一张 SSDT，三个命名对象：**

```
SSDT-G83-E4INI.aml  (DefinitionBlock "SSDT", OEM ID "G83FIX", Table ID "E4INI", rev 0x0002)
  \_SB.E4RS      Name, Integer        // 结果码/调试
  \_SB.E4G0      Method(1, Serialized) // GEN0 等价；自包含 region/field/readback
  \_SB.E4MK      Device
      _HID "GABF001", _UID 0, _STA 0x0F
      _INI (Serialized)              // Darwin-only pre-mask
```

- **不定义 `_L6F`。** 不定义 `_PRW`。不定义 `_WAK`。不改 `_PTS`。
- `E4G0` 不是 `External`；它在本 SSDT 内有完整定义。这样 F 的 FD1（“只 External GEN0”）
  被关闭。
- `E4MK` 是 fake device，只为 `_INI` 有一个可 walk 的 Device 节点；`_HID` 不是 `_INI`
  执行条件（ACPICA 只看 `_STA`/`_INI`），但给 `_STA` 一个存在理由。
- 命名空间预检：加载前 grep 所有启用的 SSDT/DSDT，确认没有 `E4MK`/`E4G0`/`E4RS`/
  `E4EN`/`E4E16` 冲突；旧 `SSDT-G83-GEN0.dsl` 未编译/未加载，但其 `GEN0`/`_L6F` 名字
  仍是“永不安装”的理由（D §10）。

### 3.3 `E4G0`（GEN0 等价）ASL

> **命名澄清：** 这里的 `E4G0`/“GEN0”指 GPIO child 的 `GPI_GPE_EN` bit4（`0xFD6A016C`），
> **不是** PCH 共享 `GPE0_EN` 0x6F（`0x187D` bit7）。Layer 1 绝不写 PCH `GPE0_EN`。

```asl
DefinitionBlock ("", "SSDT", 2, "G83FIX", "E4INI", 0x00000002)
{
    External (\_SB.ISME, MethodObj)
    External (\_SB.CAGS, MethodObj)
    External (\_SB.GPC0, MethodObj)
    External (\_SB.GADR, MethodObj)
    External (\_SB.GGRP, MethodObj)
    External (\_SB.GNMB, MethodObj)
    External (\_SB.LPCB, FieldUnitObj)
    External (\_SB.PCHS, FieldUnitObj)
    External (\_SB.PCHL, IntObj)

    Scope (\_SB)
    {
        Name (E4RS, 0xFFFF)

        /*
         * E4G0: GEN0 equivalent for GPP_E_4 only.
         * Returns:
         *   0x00 success (bit4 cleared, bit16 unchanged)
         *   0x01 bad arg
         *   0x02 wrong group
         *   0x03 wrong dword/pin range
         *   0x04 PCHS != PCHL
         *   0x05 LPCB zero/0xFFFFFFFF
         *   0x06 LPCB not 0xFD000000
         *   0x07 GADR low16 == 0xFFFF
         *   0x08 computed address outside 0x6A0000..0x6AFFFF
         *   0x09 PADCFG0 identity mask mismatch
         *   0x0A HOSTSW_OWN address invalid or bit4 != 0
         *   0x0B GEN bit4 already 0
         *   0x0C GEN bit4 readback still 1
         *   0x0D GEN bit16 changed (RW1C/other agent)
         */
        Method (E4G0, 1, Serialized)
        {
            If (LOr (LEqual (Arg0, Zero), LEqual (Arg0, 0xFFFFFFFF)))
            {
                Return (0x01)
            }

            Store (\_SB.GGRP (Arg0), Local0)
            Store (\_SB.GNMB (Arg0), Local1)
            If (LNotEqual (Local0, 0x0E)) { Return (0x02) }
            If (LGreaterEqual (Local1, 0x20)) { Return (0x03) }
            If (LNotEqual (\_SB.PCHS, \_SB.PCHL)) { Return (0x04) }
            If (LOr (LEqual (\_SB.LPCB, Zero), LEqual (\_SB.LPCB, 0xFFFFFFFF)))
            {
                Return (0x05)
            }
            If (LNotEqual (\_SB.LPCB, 0xFD000000))
            {
                Return (0x06)
            }

            Store (\_SB.GADR (Local0, 0x05), Local3)
            If (LEqual (And (Local3, 0xFFFF), 0xFFFF)) { Return (0x07) }

            Store (Add (Local3, Multiply (ShiftRight (Local1, 0x05), 0x04)), Local4)
            If (LOr (LLess (Local4, Add (\_SB.LPCB, 0x006A0000)),
                     LGreater (Local4, Add (\_SB.LPCB, 0x006AFFDC))))
            {
                Return (0x08)
            }

            /* Identity/route guard: E4 only, PMODE=GPIO, TXDIS=1,
             * RXEVCFG=level, ROUTE_SCI=1. Same mask as G3 sibling. */
            Store (\_SB.GPC0 (Arg0), Local5)
            If (LNotEqual (And (Local5, 0x06BE3F00), 0x00080100))
            {
                Return (0x09)
            }

            /* HOSTSW_OWN bit4 must be 0 (ACPI/firmware owns the pad). */
            Store (\_SB.GADR (Local0, 0x03), Local6)
            If (LOr (LEqual (And (Local6, 0xFFFF), 0xFFFF),
                     LOr (LLess (Local6, Add (\_SB.LPCB, 0x006A0000)),
                          LGreater (Local6, Add (\_SB.LPCB, 0x006AFFFC)))))
            {
                Return (0x0A)
            }
            OperationRegion (E4HS, SystemMemory, Local6, 0x04)
            Field (E4HS, DWordAcc, NoLock, Preserve)
            {
                E4HW,   32
            }
            If (LNotEqual (And (E4HW, 0x10), Zero)) { Return (0x0A) }

            /*
             * GEN dword at STS+0x20. 1-bit fields at bit4/bit16.
             * DWordAcc forces the 32-bit RMW that OEM ISME/G3 use.
             */
            OperationRegion (E4GN, SystemMemory, Local4, 0x24)
            Field (E4GN, DWordAcc, NoLock, Preserve)
            {
                Offset (0x20),
                    , 4,
                E4EN,   1,
                    , 11,
                E4E16,  1
            }

            If (LNotEqual (E4EN, One)) { Return (0x0B) }

            Store (E4E16, Local2)       /* expected bit16 */
            Store (Zero, E4EN)          /* clear only bit4 */
            If (LNotEqual (E4EN, Zero)) { Return (0x0C) }
            If (LNotEqual (E4E16, Local2)) { Return (0x0D) }

            Return (Zero)
        }
    }
}
```

**为什么用 1-bit field + `DWordAcc`，而不是 `Store(And(GENX,0xFFFFFFEF),GENX)`？**

- 两者在 ACPICA 下都变成 32-bit RMW；1-bit field 更清楚地表达“只清 bit4”，且 G3 sibling
  的 `SSDT-GPPE4.dsl` 就是 `Store(Zero, E4EN)` 1-bit field + `DWordAcc`（B §2、F §2.2）。
- `E4E16` 单独读出，写后比较，能检测 GEN 是否 RW1C/被其它 agent 改。不要用整个 dword
  相等作为成功判据（F §2.4 #10）。
- **不**使用 `ByteAcc` 来避开 bit16：GPIO 寄存器是 32-bit，OEM `ISME` 用 32-bit 读，
  `CAGS` 用 32-bit 写；16/8-bit 访问在本机未证。`DWordAcc` 是已知模式。
- **不**使用 method 外的 scope-level `OperationRegion`：地址是动态 `GADR`，table load 期
  无法 guard；固定 `0xFD6A016C` 会在 BIOS 改 `LPCB` 时写错 MMIO。method-local 允许先 guard
  再创建 region；OEM 的 `CAGS`/`ISME`/`GPC0` 已经证明 Apple 解释器支持这种模式（L2）。

| 方案 | 地址 | 创建时机 | 能否先 guard | 风险 |
|---|---|---|---|---|
| Scope-level 固定 `0xFD6A016C` | 固定 | table load | 否 | BIOS 改 `LPCB` → 写错 MMIO |
| Scope-level 动态 `GADR(...)` | 动态 | table load/module-level | 难 | ACPICA 20160930 module-level 执行不可靠；表加载失败 |
| **Method-local 动态 `GADR(...)`（v2）** | 动态 | 每次 `E4G0` 调用 | **是** | 每次建 region/field 的开销；OEM 同模式 |
| 第二张 SSDT 固定地址 | 固定 | load | 否 | 同 fixed；多一张表/加载顺序依赖 |

- `E4G0` 是 `Serialized`；不使用 `NotSerialized` 共享计数器。`CAGS`/`ISME` 本身已是
  `Serialized`，嵌套调用由 ACPICA 方法 mutex 保护；没有跨方法共享 `GATN`。
- RMW 语义：1-bit `E4EN` + `DWordAcc` 让解释器做 32-bit RMW；写后读 `E4EN`/`E4E16`，
  不要求整个 dword 等于固定值。若硬件把 GEN 做成 RW1C，`E4E16` 读回会变，返回 0x0D；
  这是 T4a 必须排除的风险。

**guard 顺序（任何一步失败 → 不写，返回码）：**

| 顺序 | guard | 失败码 | 防什么 |
|---:|---|---:|---|
| 1 | `Arg0 != 0/0xFFFFFFFF` | 0x01 | 空/通配 pad |
| 2 | `GGRP==0x0E` | 0x02 | 误写其它 group |
| 3 | `GNMB < 0x20` | 0x03 | 误写 dword1+ |
| 4 | `PCHS==PCHL` | 0x04 | `GPCH` 表/不同 PCH |
| 5 | `LPCB != 0/0xFFFFFFFF` | 0x05 | GNVS 未初始化 |
| 6 | `LPCB == 0xFD000000` | 0x06 | 社区基址漂移 |
| 7 | `GADR(14,5) & 0xFFFF != 0xFFFF` | 0x07 | `GINF` 缺失 |
| 8 | `Local4 ∈ [LPCB+0x6A0000, LPCB+0x6AFFDC]` | 0x08 | 计算越界 |
| 9 | `PADCFG0 & 0x06BE3F00 == 0x00080100` | 0x09 | pad 不是 E4/GPIO/level/SCI |
| 10 | `HOSTSW_OWN` 地址在窗口内且 bit4 == 0 | 0x0A | pad 已 host-owned/地址坏 |
| 11 | `GEN bit4 == 1` | 0x0B | 已 disabled/无需写 |
| 12 | 写后 `GEN bit4 == 0` | 0x0C | 写无效/锁 |
| 13 | 写后 `GEN bit16 == 旧值` | 0x0D | RW1C/其它 agent |

**注意：** `PADCFG0` mask 对 E16 是 `0x02080100`，不等于 `0x00080100`，所以 `E4G0(0x000E0010)`
会在 guard 9 失败；Layer 1 不会误写 E16。要处理 E16 必须另写 `E16G0` 或用参数化 mask，
不能复用 `E4G0`。

### 3.4 `_INI` ASL

```asl
        Device (E4MK)
        {
            Name (_HID, "GABF001")
            Name (_UID, Zero)

            Method (_STA, 0, NotSerialized)
            {
                Return (0x0F)
            }

            Method (_INI, 0, Serialized)
            {
                Store (0x10, \_SB.E4RS)

                If (LNot (_OSI ("Darwin")))
                {
                    Store (0x00, \_SB.E4RS)
                    Return
                }

                If (LNot (CondRefOf (\_SB.ISME)))
                {
                    Store (0x11, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.CAGS)))
                {
                    Store (0x12, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.GPC0)))
                {
                    Store (0x13, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.GADR)))
                {
                    Store (0x14, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.GGRP)))
                {
                    Store (0x15, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.GNMB)))
                {
                    Store (0x16, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.LPCB)))
                {
                    Store (0x17, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.PCHS)))
                {
                    Store (0x18, \_SB.E4RS)
                    Return
                }
                If (LNot (CondRefOf (\_SB.PCHL)))
                {
                    Store (0x19, \_SB.E4RS)
                    Return
                }

                /* If E4 is not asserted (STS&GEN=0), clear any stale STS. */
                If (LNot (\_SB.ISME (0x000E0004)))
                {
                    \_SB.CAGS (0x000E0004)
                    Store (0x20, \_SB.E4RS)
                    Return
                }

                /* Clear child latch first. */
                \_SB.CAGS (0x000E0004)
                Stall (0x03E8)          /* 1 ms; _INI only, not hot path */

                /*
                 * Decide whether GEN0 is needed:
                 *  - STS&GEN still 1 -> persistent/level, or
                 *  - PADCFG0.RXSTATE (bit1) still 1 -> pad still high.
                 * If latch only, RX=0 and ISME=0 -> leave GEN alone.
                 */
                Store (Zero, Local0)
                If (\_SB.ISME (0x000E0004))
                {
                    Store (One, Local0)
                }
                Else
                {
                    If (LEqual (And (\_SB.GPC0 (0x000E0004), 0x02), 0x02))
                    {
                        Store (One, Local0)
                    }
                }

                If (LNot (Local0))
                {
                    Store (0x21, \_SB.E4RS)
                    Return
                }

                Store (\_SB.E4G0 (0x000E0004), Local1)
                Store (Add (0x30, Local1), \_SB.E4RS)
                If (LNotEqual (Local1, Zero))
                {
                    Return
                }

                /* Final hygiene: clear any STS latched during the write. */
                \_SB.CAGS (0x000E0004)
                Store (0x40, \_SB.E4RS)
            }
        }
```

**设计说明：**

- `_INI` 是 `Serialized`。它调用 `ISME`/`CAGS`（OEM 已 `Serialized`）和 `E4G0`（`Serialized`），
  嵌套序列化没有问题。
- `Stall(0x03E8)` = 1000 µs。只在冷启动 `_INI` 用；不在 `_L6F` 热路径用。它给 GPIO 的
  re-latch 一个观察窗；如果 `ISME` 仍为 0 但 RX=1，仍走 `E4G0`。
- `GPC0` 的 `RXSTATE` 是 `PADCFG0` bit1（E3b raw `0x00080102`，`rx_state=1`；`0x02` mask）。
  这是对 A2/B2 解码的引用；若未来 BIOS 改 bit 定义，guard 9 会先失败（fail-closed）。
- `E4G0` 的返回码 0x00 表示 bit4 清成功且 bit16 未变；`_INI` 再用 `CAGS` 清一次 STS，
  然后 `E4RS=0x40`。如果 `E4G0` 返回非 0，`E4RS=0x30+code`，**不重试、不恢复、不写 PCH EN**。
- `E4RS=0x21` 表示“latch 已清，GEN 未动”；这是合法结果，不是失败。
- `E4RS=0x20` 表示 `_INI` 时 E4 没有 assert（可能已被固件清）；只 `CAGS` 清 stale STS，
  不写 GEN。
- `_INI` 不调用 `Notify`/`SHPO`/`SGRA`/`SGWP`/`SPC0`；不改 pad 电气/ownership。

### 3.5 只读 `_INI` probe（L1a，建议先做）

如果连 `_INI` 是否执行都不确定，先加载一张**不写 MMIO** 的 probe SSDT：

```asl
        Method (_INI, 0, Serialized)
        {
            If (LNot (_OSI ("Darwin"))) { Return }
            Store ("E4INI: enter", Debug)
            If (CondRefOf (\_SB.ISME))
            {
                Store ("E4INI: isme", Debug)
                Store (\_SB.ISME (0x000E0004), Debug)
            }
            If (CondRefOf (\_SB.GPC0))
            {
                Store ("E4INI: padcfg0", Debug)
                Store (\_SB.GPC0 (0x000E0004), Debug)
            }
            /* Optional: read E4EN/E4E16 with a read-only E4RD;
             * no Store to E4EN, no CAGS. */
        }
```

- 它只读 `ISME`/`GPC0`（`SystemMemory` 读），不写 `GPI_GPE_STS`/`GPI_GPE_EN`。
- 需要 ACPI debug boot-arg 才能看到 `Debug` 字符串；否则只有 `_INI` 执行与否无法观测。
- 它是“配置变更”，不是“硬件写”；仍不在 Phase 5 执行。
- 通过条件：日志出现 `E4INI: enter`、`isme=1`、`padcfg0=0x00080102`；说明 `_INI` 可达、
  `ISME`/`GPC0` 可调用、E4 处于预期状态。失败：无字符串 → `_INI` 未执行/日志未开；
  `isme=0` → E4 未 assert 或 `GEN` 已 0；`padcfg0` 不符 → 不要进 Layer 1b。

### 3.6 状态机（`E4RS`）

| 值 | 含义 | 下一步 |
|---:|---|---|
| 0xFFFF | SSDT 已加载，`_INI` 未跑 | 检查 `_STA`/`_INI`/日志 |
| 0x00 | 非 Darwin | 正常；不写 |
| 0x10 | `_INI` 进入 | — |
| 0x11–0x19 | 缺 `ISME/CAGS/GPC0/GADR/GGRP/GNMB/LPCB/PCHS/PCHL` | 停；BIOS 表变了 |
| 0x20 | `ISME(E4)=0`，只 `CAGS` 清 stale STS，未写 GEN | 不写 GEN；可能已 mask/latch 已清 |
| 0x21 | `CAGS` 后 latch 清、RX=0，未写 GEN | 合法；E4 是 latch |
| 0x30 | `E4G0` 成功（bit4=0, bit16 不变） | 成功；随后 0x40 |
| 0x31–0x3D | `E4G0` 失败码 1–13 | 停；不要进 Layer 2 |
| 0x40 | `E4G0` 成功 + final `CAGS` | Layer 1 通过候选 |

### 3.7 失败处理

| 失败 | 检测 | 硬件状态 | 是否有 0x6F storm | 动作 |
|---|---|---|---|---|
| `_INI` 未跑 | `E4RS=0xFFFF` | C 原样；E4 GEN=1；0x6F 无 method | **否**（无 `_L6F`） | 检查 `_STA`/日志；不改 C |
| OEM 对象缺失 | 0x11–0x19 | 未写 | 否 | 停；BIOS 表变化 |
| guard 失败 | 0x31–0x39 | 未写 | 否 | 停；记录码 |
| `E4G0` 写后 bit4 仍 1 | 0x3C | 可能仍 1 | 否（Layer 1） | 停；不要进 Layer 2 |
| `E4G0` 写后 bit16 变 | 0x3D | E16 GEN 可能被清 | 否（Layer 1） | 停；E16 风险升级 |
| 地址错/挂死 | 无返回 | 可能写错 MMIO | 可能 boot 失败 | USB test ESP/回 C；guard 应避免 |
| S0ix 后 GEN 重写 | `ACPI Statistics`/`GpeLastDispatched` | E4 GEN 可能 1 | 否（无 `_L6F`） | 记录；Layer 2 前做 T4 |

**关键：** Layer 1 没有任何路径会把 0x6F 重新使能：
- 不定义 `_L6F`；
- 不写 PCH `GPE0_EN`；
- 不写 `GEN=1`；
- 不调用 `SHPO`/`Notify`/`_L6F`。
所以“失败”最多是“没 mask”，不是“风暴”。

### 3.8 Layer 1 能力评估

| 维度 | 评级 | 依据/限制 |
|---|---|---|
| D 设计可行 | ✅ | 自包含 ASL；OEM `CAGS`/`ISME`/`GPC0` 语义；地址/bit 可复核 |
| C 离线编译可行 | ⚠️ | ASL 2.0 语法已人工审阅；**未运行 iasl**（Phase 5 约束）；加载前必须单独编译/校验 |
| M macOS 执行可行 | ⚠️ | Apple 二进制含 nsinit 字符串；OEM method-local region 模式；自定义 `_HID` `_INI` 仍是 L3 |
| W 硬件写有效 | ❓ | G3 sibling Linux 证明同寄存器值/同机制可写；本机 macOS 未测；`PADCFGLOCK` 不锁 GEN，但 SMM/SAI 未知 |
| S 睡眠恢复可靠 | ⚠️ | `_INI` 不重跑；mask 可能丢；但无 `_L6F`，安全属性保持；mask 持久性未知 |
| L 长期部署安全 | ⚠️ | 只适合作为一次授权测试；不是生产；BIOS 更新会使 guard fail-closed |

---

## 4. Layer 2 设计（条件候选）

### 4.1 目标

在 Layer 1 证明 `E4G0` 写语义后，恢复 OEM `_L6F`/选定 `_PRW`，让 0x6F 继续服务
`PSWP/WLWK/WWKP/PSW2`，而 E4 在 `_INI` 已被 mask。**Layer 2 不是“保留所有 0x6F 事件”的
保证；它只恢复 OEM handler，E4 仍被 mask。**

### 4.2 配置变更

| 项 | C 当前 | Layer 2 建议 | 说明 |
|---|---|---|---|
| #21 `_L6F→XL6F` | Enabled | **Disabled** | 恢复 OEM `_L6F`；只定义一个 `_L6F` |
| #16–#19 RP03/04/05/08 `_PRW→XPRW` | Enabled | **选择性 Disabled** | 先只恢复 RP08（SD）作为 `_PRW` 变更；#20 仍是全局的，见 §4.3 |
| #20 `GGPE 0x6F→0x69` | Enabled | **先保留（0x69 路径）**，再单独评估 **Disabled（真 0x6F）** | #20 是全局的：关闭它会让所有 `PPRW` 返回 0x6F，不只是恢复的 `_PRW`；见 §4.3 |
| `SSDT-G83-RPWAKE` | Enabled | 保持 | Darwin 下 `If(!Darwin)` 为假；不干扰 |
| `SSDT-G83-PWRWAKE` | Enabled | 保持 | PWRB/EC 0x6E wake |
| `SSDT-G83-L6FHPME` | Disabled | **保持 Disabled** | 会定义 `_L6F`，与 OEM `_L6F` 重复/改变 HPME 行为 |
| `SSDT-G83-L6FMASK` | Disabled | **保持 Disabled** | PCH EN clear 被 ACPICA 覆盖；且定义 `_L6F` |
| `SSDT-G83-GPEMASK` | Disabled | **保持 Disabled** | 掩整个 0x6F，不是只 E4 |
| `SSDT-G83-E4INI` | 不存在 | **Enabled** | Layer 1 的 `_INI`；必须在 OEM `_L6F` 使能前跑 |

### 4.3 `#20` / `PPRW` / `_PRW` 逐项

**#20 的精确语义（L1/L2）：**

- config #20 的 Find/Replace 是 `a4 0a 6f a1` → `a4 0a 69 a1`，即把 `GGPE` 的
  `Return(0x6F)` 改成 `Return(0x69)`；`GGPE` 在 `DSDT.dsl:10440` 只有这一处 fallback。
- `GGPE` 只被 7 个条件 `PPRW` 调用（`DSDT.dsl:8519,8533,8538,8550,8561,8572,8583,8594`），
  对应 RP05/RP08/RP03/RP04/RP09/RP01/RP21。
- 因此 **#20 不是 per-call**；它改变 `GGPE` 对所有这些 `PPRW` 的返回。对直接
  `Return(GPRW(0x69,4))` 的 `_PRW`（包括 `PXSX._PRW`）无影响。
- 注意 `GGPE` 的 direct-route 分支不走 `0x6F` fallback；如果某个 `PPRW` pad 属于
  `GEI0/1/2` 的 direct 组，`GGPE` 返回计算值，#20 不改变它。E4 group14 是非 direct，
  但 `PSWP/PSW2/WLWK/WWKP` 的 group 要逐项用 `GGPE` 语义核对（L3）。
- 当前 `acpi-wake-gpe` 直方图 50×0x69 / 7×0x6D / 1×0x6E / 0×0x6F，说明 endpoint 路径在
  用 0x69；没有 0x6F wake GPE。

**`_PRW` 消费者表（静态，L1；运行时定义 L3）：**

| 消费者 | 位置 | 返回 | 备注 |
|---|---|---|---|
| `PXSX._PRW`（每 RP） | 如 `:14048` | `GPRW(0x69,4)` | 不在 #16–#19 改名范围；C 下仍 arm 0x69 |
| RP01 `_PRW` | `:14064` | `PPRW()` 或 `GPRW(0x69,4)` | `PPRW` 条件：`PSW2 && RPN2==1` |
| RP03 `_PRW` | `:14608` | `PPRW()` 或 0x69 | `PPRW` 条件：`WLWK && WLRP==3` |
| RP04 `_PRW` | `:14880` | `PPRW()` 或 0x69 | `PPRW` 条件：`WWKP && WWRP==4` |
| RP05 `_PRW` | `:15152` | `PPRW()` 或 0x69 | `PPRW` 条件：`PSWP && RPNB==5` |
| RP08 `_PRW` | `:15968` | `PPRW()` 或 0x69 | `PPRW` 条件：`PSW2/RPN2==8` 或 `WLWK/WLRP==8` |
| RP09 `_PRW` | `:16240` | `PPRW()` 或 0x69 | `PPRW` 条件：`WWKP && WWRP==9` |
| RP21 `_PRW` | `:19504` | `PPRW()` 或 0x69 | `PPRW` 条件：`PSWP && RPNB==0x15` |
| 其它 RP `_PRW` | `:14336` 等 | `GPRW(0x69,4)` | 直接 0x69 |

- `PPRW` 是否定义取决于 GNVS 的 `PSWP/PSW2/WLWK/WWKP/RPNB/RPN2/WLRP/WWRP`；本机运行时值
  **未读**（L3）。如果某个 `PPRW` 未定义，对应 `_PRW` 返回 0x69，Layer 2 的“0x6F 测试 cell”
  会被污染。
- `_L69` 在 `:27837`，引用 `\_SB.PC01`/`TRP*`；`L6FHPME` 注释称这些对象不存在。**#20 保留
  （0x69 路径）时，必须测 `_L69` 是否 AE_NOT_FOUND；#20 关闭（0x6F 路径）时，`_L69` 不参与，
  由 OEM `_L6F`/`AL6F` 处理 PSWP 等。**
- **关键：`#20` 是全局的，不能“只对 RP08 关闭”。** 关闭 #20 会让 **所有** 条件 `PPRW`
  返回 0x6F，包括那些 `_PRW` 从未被 #16–#19 rename 的 port（RP01/RP09/RP21 等，若其
  `PPRW` 在运行时定义）。选择性恢复 `_PRW` 只控制 RP03/04/05/08 这四个被 rename 的 port，
  不能隔离 #20 的全局效果。
- **建议分两步：**
  - **L2a（低 0x6F 暴露）**：#21 Disabled（恢复 OEM `_L6F`），**#20 保持 Enabled**，
    #16–#19 保持 Enabled（四个 `_PRW` 仍不返回）。`_L6F` 会被 `AcpiUpdateAllGpes` 使能，
    E4 在 `_INI` 已 mask；0x6F 事件由 OEM `_L6F` 服务。这个 cell 测 `_L6F`/`_INI` 顺序，
    不让 `_PRW` 把更多 0x6F wake 拉进来；`_PRW` 仍是 0x69。
  - **L2b（真 OEM 0x6F）**：#20 **Disabled**，#16–#19 不变；所有仍被 `_PRW` 调用的
    `PPRW`（RP01/RP09/RP21 等，若定义）返回 0x6F；RP03/04/05/08 的 `PPRW` 因 `_PRW` 仍
   被 rename 而不会被调用。再决定是否恢复一个/四个 `_PRW`。此时 test cell 是
    “所有仍被调用的 `PPRW` 0x6F”，不是“只 RP08”；要监测 0x6F wake 范围和 `_L69` 是否被绕过。
  - 如果用户只想让 RP08 走 0x6F、其它 `PPRW` 保持 0x69，需要额外的 Darwin-only `_PRW`
    wrapper（对 RP01/RP09/RP21 等返回 0x69）或 rename；那是另一个设计，不是 C/Layer 2
    最小改动，本文不把它当作 Layer 2 的默认路径。

### 4.4 Layer 2 前置条件（全部满足才可请求授权）

1. **Layer 1 通过：** `E4RS=0x40`（或 0x21 latch + 书面接受），`E4G0` 返回 0，无 storm；
   `ACPI Statistics` 10 s 差分正常，`GpeLastDispatched` 不是 0x6F。
2. **`_INI` 顺序：** 接受 ACPICA 20160930 的 L2 证据，并完成一次 macOS 侧行为对照（L2a
   首发的 storm/no-storm，或 ACPI debug 日志）。若顺序仍 L3 且不能接受首发 storm，Layer 2
   必须带 Layer 3 wrapper，否则不部署；L2a 是受控的顺序测试，不是“无 storm 保证”。
3. **E16：** 完成 T1（PADCFG0/1、HOSTSW、PAD_OWN 0x44/0x48、STS/GEN、pinmux/gpioinfo），
   或书面接受“E16 未定性，短测窗口内风险自担”。E16 断言时 `_L6F` 会 storm。
4. **`#20`/`PPRW`/`_PRW`：** 逐项核对上表；决定 #20 开/关（#20 是全局的，不能只对
   一个 port 生效）；决定 L2a（#20 保留）还是 L2b（#20 关闭）；决定恢复哪个 `_PRW`；
   记录运行时 `acpi-wake-gpe` 前后值。不要声称“只让 RP08 走 0x6F”，除非另写 `_PRW`
   wrapper/rename。
5. **`_L6F` 命名空间：** 确认只有 OEM `_L6F` 一个；L6FHPME/L6FMASK 保持 disabled；旧
   `SSDT-G83-GEN0.dsl` 不编译/不加载。
6. **备份/回滚：** 完整 ESP（含 `EFI/BOOT`）+ USB test ESP + stable config + 回滚演练；
   当前 `Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，不满足（F15/D7）。
7. **S0ix 计划：** 明确 S0ix 是实际路径；T4 设计（sleep 60 s → wake → `ACPI Statistics`
   10 s 差分 → `GpeLastDispatched`）；不要只测 S3。
8. **用户书面授权：** 目标 `GPI_GPE_EN @0xFD6A016C` bit4、SSDT 安装、测试窗口、回滚责任；
   接受 E4 wake 损失（如果 GEN0）和 E16 风险。

### 4.5 Layer 2 失败模式

| 失败 | 机制 | 结果 | 回退 |
|---|---|---|---|
| `_INI` 晚于 0x6F 使能 | `_L6F` 已 enabled，E4 GEN=1 | 首发 storm，随后 `_INI` mask；可能短时高 CPU | 重开 #21 + 重启；或 Layer 3 wrapper |
| `_INI` 未跑 | `E4RS=0xFFFF` | `_L6F` enabled，E4 GEN=1 → 持续 storm | 重开 #21 + 重启 |
| `E4G0` 失败 | GEN bit4 仍 1 | 持续 storm | 重开 #21 + 重启 |
| E16 断言 | `AL6F` 不处理 E16 | 持续 storm | 重开 #21 + 重启 |
| `#20` 错 | `_PRW` 返回 0x69/0x6F 与预期不符 | test cell 污染；`_L69` AE_NOT_FOUND | 改 #20；重启 |
| `_PRW` 错 | 恢复的 port 没有 `PPRW` | 返回 0x69；没有 0x6F 测试 | 换 port |
| S0ix 重写 | 固件恢复 E4 GEN=1 | resume 后 storm | Layer 3 或回 C |
| 表加载失败 | 重复 `_L6F`/坏 External | macOS 丢整张表/启动异常 | USB test ESP；回 C |

**失败比 C 更糟：** C 没有 `_L6F`，0x6F 不派发；Layer 2 失败时 `_L6F` 在、0x6F 在、E4 GEN
未清。这个结论在 F/D 已成立，v2 确认。

### 4.6 Layer 2 能力评估

| 维度 | 评级 | 依据/限制 |
|---|---|---|
| D 设计可行 | ✅ | OEM `_L6F` + `_INI` 预掩码；配置项可逆 |
| C 离线编译可行 | ⚠️ | 只改 config + 复用 Layer 1 SSDT；未编译/未加载 |
| M macOS 执行可行 | ⚠️ | `_L6F` 派发有公开案例；`_INI` 顺序 Apple 侧 L3；`_PRW` 运行时定义 L3 |
| W 硬件写有效 | ❓ | 依赖 Layer 1；本机未测 |
| S 睡眠恢复可靠 | ❓ | `_INI` 不重跑；S0ix 重写未知；E16 未知 |
| L 长期部署安全 | ❌ | 失败即 storm；E16/顺序/回滚未闭合；只能受控测试 |

---

## 5. Layer 3 设计（条件候选）

### 5.1 wrapper 到底需不需要？

**决策树：**

1. **只做 Layer 1：** 不需要 wrapper。Layer 1 的目标是测试 `_INI`/`E4G0`，不是恢复 0x6F。
2. **Layer 2 且 T4 证明 S0ix/S3 不重写 GEN/STS，且无运行时重新断言：** **不需要 wrapper。**
   Layer 2 的 `_INI` mask 已经够；wrapper 只会增加一个 `_L6F` 热路径和失败模式。
3. **Layer 2 且 T4 证明 resume 后 GEN 被重写，或 E4 会再次断言：** **需要 wrapper**（或
   `_WAK` hook）。wrapper 是局部化方案；`_WAK` 需要 `_WAK→XWAK` rename，改动更大。
4. **`_INI` 顺序仍是 L3、但用户坚持 Layer 2：** wrapper 可作为“首发保险”，但这不是
   “更安全的第一步”：wrapper 自己就是 0x6F 的 method dispatch，`E4G0` 失败时 storm 继续。
   正确顺序仍是先 Layer 1 证明 `E4G0`，再 Layer 2（可带 wrapper）。
5. **用户不需要任何 0x6F 事件：** 保持 C；不需要 Layer 2/3。

### 5.2 wrapper ASL 草图

**前置：** Layer 3 需要把 #21 `_L6F→XL6F` 重新 **Enabled**，让 OEM `_L6F` 变成 `XL6F`，
wrapper 定义唯一的 `_L6F`。不要同时保留 OEM `_L6F` 和 wrapper（重复定义 → 表加载失败）。
`SSDT-G83-L6FHPME`/`L6FMASK` 仍保持 Disabled；它们的 `_L6F` 会与 wrapper 冲突。

```asl
    External (\_GPE.XL6F, MethodObj)
    External (\_SB.ISME, MethodObj)
    External (\_SB.CAGS, MethodObj)
    External (\_SB.E4G0, MethodObj)
    External (\_SB.GPC0, MethodObj)

    Scope (\_GPE)
    {
        /*
         * Layer 3 only. OEM _L6F was renamed to XL6F by #21.
         * Serialized: no NotSerialized shared counters.
         */
        Method (_L6F, 0, Serialized)
        {
            If (LNot (CondRefOf (\_GPE.XL6F)))
            {
                Return
            }
            XL6F ()

            If (LNot (_OSI ("Darwin"))) { Return }
            If (LNot (CondRefOf (\_SB.ISME))) { Return }
            If (LNot (CondRefOf (\_SB.E4G0))) { Return }
            If (LNot (CondRefOf (\_SB.GPC0))) { Return }

            Store (Zero, Local0)
            If (\_SB.ISME (0x000E0004))
            {
                Store (One, Local0)
            }
            Else
            {
                If (LEqual (And (\_SB.GPC0 (0x000E0004), 0x02), 0x02))
                {
                    Store (One, Local0)
                }
            }

            If (LNot (Local0)) { Return }

            \_SB.CAGS (0x000E0004)

            /* Persistent/level: ISME may transiently read 0; RX=1 decides. */
            If (LOr (\_SB.ISME (0x000E0004),
                     LEqual (And (\_SB.GPC0 (0x000E0004), 0x02), 0x02)))
            {
                \_SB.E4G0 (0x000E0004)
            }
        }
    }
```

**注意：**

- `_L6F` 必须 `Serialized`；不要用 `NotSerialized` + 共享 `GATN` 计数器（F §2.4 #1）。
- 先 `XL6F()` 保留 OEM `AL6F` 对 PSWP/WLWK/WWKP/PSW2 的 `SHPO`/`Notify`/`CAGS`；不要复制
  `AL6F` 逻辑。
- 只对 E4 做 `CAGS`/`E4G0`；E16 默认不处理（见 §5.4）。
- `E4G0` 自带 guard/readback；wrapper 不重复写 GEN，不写 PCH EN。
- 如果 `E4G0` 失败，wrapper 返回；**不**尝试“恢复 0x6F”或“清 PCH EN”。storm 继续是
  已知失败模式，只能运维回退。若 `E4G0` 连续失败，建议停止重试并把结果写入 `E4RS`，避免
  在 storm 中反复做无效 MMIO；storm 本身仍需删 SSDT/回 C。

### 5.3 S0ix / S3 / 固件重写

- **S0ix：** 本机实际 sleep 是 S0ix Deep Idle（`lastSleepType='Deep Idle'`，
  `hibernateState=0`，59 s；phase3 §7b）。`_INI` 只在 namespace init 跑，S0ix resume 不跑。
  macOS 是否在 S0ix 路径调用 `_WAK` 未证（S0ix 不是 S3；Stage 0 只见 `ACPI S0 WAKE`，
  未见 `_WAK` trace）；即使调用，当前 `_WAK` 也没有 E4 hook。若固件在 S0ix exit 重写 GPIO
  `GPI_GPE_EN`，Layer 2 的 mask 可能丢失；`_L6F` 仍 enabled → 第一发 E4 事件进 wrapper，
  wrapper 重清。如果固件重写发生在 wrapper 之后且 0x6F 仍 enabled，可能循环；T4 必须测。
- **S3（若可用）：** 同 S3 resume；`_INI` 不跑；`_WAK` 跑；固件可能重写 PADCFG/GEN。
  wrapper 在 resume 后第一发 0x6F 事件处理；若 OS 不使能 0x6F，则没有事件，也没有 storm。
- **Hibernate/S4：** 冷启动路径，`_INI` 会重跑；等同于冷启动。
- **不能保证：** 如果固件每次 resume 都重写 GEN，且 0x6F 在 wrapper 之前已 enabled，
  会有“首发 storm → wrapper 清”的窗口；如果 wrapper 没跑/失败，持续 storm。T4 是唯一
  判据；没有 T4 不要部署 Layer 3。

### 5.4 E16 策略

| 选项 | 做法 | 代价 | 判定 |
|---|---|---|---|
| L3-E16-a | 不处理 E16 | E16 断言时 storm | 短测可接受；生产不可 |
| L3-E16-b | `_INI` 同时 `E16G0` mask | 丢 E16 wake；E16 用途未知 | 需书面接受 |
| L3-E16-c | wrapper 在 E16 断言时 `CAGS`+条件 `E16G0` | 保留到首次断言；之后丢 wake | 需 E16 定性 |
| L3-E16-d | 保持 C | 丢所有 0x6F 事件 | 最安全 |

- `E16G0` 不能复用 `E4G0`：`PADCFG0` mask 不同（`0x02080100` vs `0x00080100`），
  `E4G0` 会在 guard 9 拒绝。要单独写 `E16G0`，并把 `PADCFG0` mask 作为参数或常量。
- E16 是 **edge**，`ISME`/`CAGS` 语义可用；`GEN0` 会丢 E16 wake。
- 在 E16 未定性前，Layer 3 默认 **不处理 E16**；这是已知 residual risk，不是“已解决”。

### 5.5 Layer 3 能力评估

| 维度 | 评级 | 依据/限制 |
|---|---|---|
| D 设计可行 | ✅ | `XL6F` + `CAGS`/`E4G0`；Serialized；局部化 |
| C 离线编译可行 | ⚠️ | ASL 语法人工审阅；未编译 |
| M macOS 执行可行 | ⚠️ | `_L6F` 派发有公开案例；`XL6F`/`E4G0` 调用 L3 |
| W 硬件写有效 | ❓ | 依赖 `E4G0`；本机未测 |
| S 睡眠恢复可靠 | ⚠️ | wrapper 可处理首发；GEN0 失败仍 storm；T4 未做 |
| L 长期部署安全 | ❌ | 失败非 fail-safe；E16/固件重写/回滚未闭合 |

---

## 6. 候选比较

> 评级是**能力维度**，不是 L1–L4 证据等级。`✅` 可行/已证；`⚠️` 条件/部分；`❓` 未知；
> `❌` 不可行/NO-GO；`—` 不适用。

| ID | 候选 | D 设计 | C 编译 | M macOS | W 写有效 | S 睡眠 | L 长期 | 判定 |
|---|---|---|---|---|---|---|---|---|
| 0 | **C 基线** | — | — | ✅ | — | ✅ | ✅ | **唯一 baseline**；代价未证零 |
| 1 | **L1a C + 只读 `_INI` probe**（无 MMIO 写） | ✅ | ⚠️ | ⚠️ | — | — | ⚠️ | 先做；验证 `_INI`/`ISME`/`PADCFG0` |
| 2 | **L1b C + `_INI` `CAGS` + 条件 `E4G0`** | ✅ | ⚠️ | ⚠️ | ❓ | ⚠️ | ⚠️ | **推荐的第一项硬件写测试** |
| 3 | L1c C + `_INI` `E4G0` only | ✅ | ⚠️ | ⚠️ | ❓ | ⚠️ | ❌ | 不推荐；stale STS/丢 latch |
| 4 | **L2a OEM `_L6F` + `_INI`，#20 保留，#16–#19 保持** | ✅ | ⚠️ | ⚠️ | ❓ | ❓ | ❌ | 测 `_L6F` auto-enable/0x69 路径；0x6F 由 method 使能，E4 已 mask |
| 5 | **L2b 同 L2a，#20 关闭，`_PRW` 不变** | ✅ | ⚠️ | ⚠️ | ❓ | ❓ | ❌ | 真 OEM `GGPE` 0x6F：所有仍被调用的 `PPRW` 返回 0x6F；test cell 变宽 |
| 6 | L2c #20 关闭 + 恢复一个 `_PRW`（如 RP08） | ✅ | ⚠️ | ⚠️ | ❓ | ❓ | ❌ | 仍是“仍被调用的 `PPRW` 0x6F + 一个 `_PRW`”，不是“只 RP08” |
| 7 | **L3a L2b/L2c + E4 wrapper** | ✅ | ⚠️ | ⚠️ | ❓ | ⚠️ | ❌ | S0ix/顺序保险；失败非 fail-safe |
| 8 | L3b L3a + E16 handling | ⚠️ | ⚠️ | ⚠️ | ❓ | ⚠️ | ❌ | E16 未定性前不部署 |
| 9 | kext GPE handler/raw MMIO | ⚠️ | ❌ | ⚠️ | ⚠️ | ❌ | ❌ | **NO-GO** |
| 10 | pad 重配置（SHPO/SGRA/SGWP/SPC） | ⚠️ | ⚠️ | ⚠️ | ✅ | ✅ | ❌ | board net 未知；NO-GO |
| 11 | BIOS/EC 8.90/flash | ❌ | ❌ | ❌ | ❓ | ❓ | ❌ | **NO-GO** |

**比较要点：**

- **L1b 是唯一“失败不会制造 storm”的写测试**；L2/L3 失败都可能 storm。这是层级顺序的
  根本理由。
- **L2b 的 W/S 仍是 ❓**：`E4G0` 写有效性和 S0ix 重写没有本机证据；G3 sibling 只证明
  “同寄存器值/同机制”，不证明本机 macOS。
- **L3a 不是“更安全”**：它增加一个 `_L6F` 热路径和 GEN0 失败模式；只在 L2 已证明
  `E4G0` 且 T4 显示需要时才有价值。
- **kext/pad 重配置/BIOS 仍 NO-GO**：签名/SIP、board net、不可逆性没有变化。

---

## 7. 状态转换与 Gate

### 7.1 状态转换

| 状态/触发 | PCH 0x6F EN | E4 GEN | `_L6F` | E4 是否贡献 0x6F | Storm? | 备注 |
|---|---|---|---|---|---|---|
| 固件刚交接 | 可能 1 | 1 | OEM（C 已 rename） | 是（硬件） | 未初始化 | 未跑 ACPICA |
| `AcpiEnableSubsystem` 后 | **0** | 1 | Layer 2 注册/disabled | 否（0x6F off） | 否 | block 创建清 PCH EN/STS |
| `_INI` 执行 | 0 | 1→0（成功） | Layer 2 注册/disabled | 否 | 否 | 写 E4 的窗口 |
| `_PRW` 评估 | 0 | 0 | Layer 2 注册 | 否 | 否 | `_PRW` 只记录 wake GPE |
| `AcpiUpdateAllGpes` 后（Layer 1） | 0 | 0 | 无 | 否 | 否 | 0x6F 无 method，不使能 |
| `AcpiUpdateAllGpes` 后（Layer 2） | 1 | 0 | 有 | 否 | 否 | 其它 pad 正常 |
| `_INI` 失败（Layer 2） | 1 | 1 | 有 | 是 | **是** | 失败比 C 糟 |
| S0ix resume（Layer 1） | 0/可能 1 | 可能 1 | 无 | 否（无 handler） | 否 | mask 可能丢；安全属性在 |
| S0ix resume（Layer 2） | 1 | 可能 1 | 有 | 是 | **可能** | T4；wrapper 首发清 |
| S0ix resume（Layer 3） | 1 | 可能 1 | wrapper | 是（首发） | 首发后停 | `E4G0` 失败则持续 |
| S3 resume（若可用） | 1 | 可能 1 | 有/wrapper | 是 | 可能 | 同 S0ix；`_INI` 不跑 |
| 重启 | 固件值 | 固件值 | C/配置 | — | — | `_INI` 重跑 |
| 回滚（删 SSDT/重开 #21） | 0 | 固件值 | 无 | 否 | 否 | C |

### 7.2 Gate

| Gate | 类型 | 证据 | 通过条件 | 失败含义 |
|---|---|---|---|---|
| **G0 只读** | 零变更 | `ACPI Statistics` 10 s 差分；`acpi-wake-gpe` 直方图；DSDT/SSDT 行号；ACPICA 源码；kernelcache strings | 当前无 0x6F 派发；C 结构可复核；`_INI` 路径存在 | 先解释现状；不要进 G1 |
| **G1a 只读 `_INI` probe** | 配置变更（SSDT + boot-arg），无 MMIO 写 | `Debug` 字符串/`E4RS` | 出现 `E4INI: enter`；`ISME=1`；`PADCFG0=0x00080102` | `_INI` 不可达/日志不可用；停 |
| **G1b Layer 1** | 硬件写（GEN bit4） | `E4RS=0x40`；`E4G0` readback；`ACPI Statistics` 无 storm；`PADCFGLOCK`/`HOSTSW` guard | `E4G0` 返回 0；bit4=0；bit16 不变；无 storm | 写无效/地址错；回 C；不要进 L2 |
| **G2 Layer 2** | 配置变更（#21/#16–#20/`_PRW`） | L1b 通过；`_INI` 顺序；E16；`#20`/`PPRW` 表；USB test ESP | 恢复的 `_PRW` 的 `acpi-wake-gpe` 符合预期；无 storm；S0ix 正常 | storm/E16/顺序不符；回 C |
| **G3 Layer 3** | 配置变更（wrapper） | L2 通过；T4 显示 resume 重写/再断言；E16 决策 | resume 后首发被清；无持续 storm | GEN0 失败/E16；回 C |
| **G4 长期** | 生产 | 多次冷启动/S0ix/BIOS 更新/电池循环 | 稳定、可回滚、无回归 | 不满足则保持 C |

---

## 8. 明确的部署阻断项

### 8.1 现在（Phase 5）

1. **Phase 5 只读边界**：任何 Layer 1 的 SSDT 安装、boot-arg、GEN 写都不在本次授权内。
2. **没有本机 GEN 写证据**：G3 sibling Linux 只证明同寄存器值/同机制；本机 macOS 的
   `PADCFGLOCK`/SMM/SAI 未测。
3. **没有 macOS `_INI` 直接 trace**：ACPICA 源码 + kernelcache strings 是 L1/L2，但
   Apple 的 `AcpiUpdateAllGpes` 调用点仍是 L3；现有日志不能证明顺序。
4. **E16 未定性**：Layer 1 不碰它；Layer 2/3 不能在没有书面选择的情况下部署。
5. **备份不完整**：只有 `OC/`，缺 `EFI/BOOT`、USB test ESP、回滚演练（F15/D7）。
6. **没有 `E4RS` 可观测性**：没有 ACPI debug boot-arg/日志采集计划；Layer 1 的通过条件
   无法审计。
7. **没有命名空间预检**：`E4MK`/`E4G0`/`E4RS` 冲突未查；旧 `SSDT-G83-GEN0.dsl` 仍是
   回归风险（定义 `_L6F`、目标 PSW2）。
8. **没有用户对 E4 wake 损失的书面接受**：如果 E4 是 live wake，`GEN0` 会丢；C 下 E4 wake
   已经可能丢失（无 `_L6F`），但净变化仍需书面确认。

### 8.2 Layer 1 追加

- 硬件写授权（目标 `0xFD6A016C` bit4、测试窗口、回滚责任）。
- `E4G0` 的 ASL 由独立工具编译/校验；加载前检查 `External`/`Field`/`OperationRegion` 语法。
- ACPI debug 或等效 `E4RS` 观测；否则无法区分 0x21/0x40/失败码。
- 测试 ESP + 完整 ESP；失败时能 1 次重启回 C。

### 8.3 Layer 2 追加

- `_INI` 顺序的 macOS 侧行为对照（Layer 2 首发 storm/no-storm 或 ACPI debug）。
- E16 T1 定性或书面接受。
- `#20`/`PPRW`/`_PRW` 逐项表；`_L69` AE_NOT_FOUND 测试。
- S0ix T4 计划；`ACPI Statistics`/`GpeLastDispatched` 前后对照。
- 用户接受“Layer 2 失败比 C 更糟”的运维风险。

### 8.4 Layer 3 追加

- T4 证明 resume 重写/再断言；否则 wrapper 无收益。
- `E4G0` 已在 Layer 1 证明；否则 wrapper 失败即 storm。
- E16 决策（不处理/`E16G0`/回 C）。
- 接受“GEN0 失败无带内 fail-safe”；唯一回退是删 SSDT/回 C + 重启。
- `_WAK` 替代方案的评估（需要 `_WAK→XWAK` rename，改动更大；v2 不实现）。

### 8.5 长期

- BIOS 更新可能改 `LPCB`/`GADR`/`PADCFG0`；`E4G0` 会 fail-closed，但 SSDT 需要更新。
- S0ix 固件行为可能随 BIOS/EC 变化；每次更新后重跑 G0/G1。
- kext/pad 重配置/BIOS 仍是 NO-GO；不要用“长期”作为放宽理由。

---

## 9. 对 F/D 具体 finding 的逐条回答

| F/D finding | v2 回答 | 证据 |
|---|---|---|
| F FD1/D2：Layer 1 只 `External GEN0`，未定义 | **已修**：`E4G0` 在同一 SSDT 内完整定义（method-local `OperationRegion`/`Field`/1-bit/readback），不是 External-only。 | §3.3 |
| F FD2/D3：Layer 2 未明确关 #20 | **已修**：§4.2/§4.3 给出 #20 开/关两条路径；真 0x6F 测试要求 #20 Disabled（所有仍被调用的 `PPRW` 0x6F，不只是 RP08），并逐项核对 `PPRW`/`_PRW`。 | §4.3 |
| F FD3/D6：`_L6F` `NotSerialized` + 共享计数器 | **已修**：Layer 1 无 `_L6F`；Layer 3 `_L6F` 为 `Serialized`，不使用 `NotSerialized` 共享计数器。 | §5.2 |
| F FD4/D4：先做只读 `_INI` 可达性/顺序验证 | **已加**：L1a 只读 `_INI` probe（只 log `ISME`/`GPC0`，不写 `CAGS`/`E4G0`）；Layer 1b 才写。 | §3.5 |
| F FD5/D7：备份只有 `OC/` | **已列为阻断**：Layer 2/3 前必须完整 ESP + USB test ESP + 回滚演练。 | §4.4/§8 |
| F FD6/D8：Layer 1 不是当前 GO | **明确**：Layer 1 是未来单独授权的测试候选；Phase 5 不授权。 | §0/§8 |
| F §2.4 #1：`_L6F` NotSerialized + `GATN` 竞态 | Layer 3 `Serialized`；Layer 1 无此问题。 | §5.2 |
| F §2.4 #2：guard 太脆（只接受 0x10010） | **已修**：`E4G0` 用 bit4/bit16 分别检查，不要求整个 dword 等于固定值；bit16 与旧值比较。 | §3.3 |
| F §2.4 #3：3-strike 永久停止 | **已修**：Layer 1 单次 `_INI`，无 3-strike；失败返回码，不重试。Layer 3 不做永久 3-strike；失败即停写，storm 由运维回退。 | §3.4/§5.2 |
| F §2.4 #4：未调 `XL6F` | **已修**：Layer 3 先 `XL6F()`，缺失则返回；不复制 `AL6F`。 | §5.2 |
| F §2.4 #5：无失败 fallback | **部分接受**：Layer 1 的 fallback 是“不写/留 C”，无 storm；Layer 2/3 的 fallback 只能是运维回 C，不能带内 disable 0x6F（ACPICA 会覆盖）。 | §3.7/§5.2 |
| F §2.4 #6：method 内 `OperationRegion` | **解释/接受**：OEM `CAGS`/`ISME`/`GPC0` 就是 method-local；v2 用同一模式，先 guard 再建 region。scope 级动态地址更差。 | §3.3 |
| F §2.4 #7：dword RMW vs 1-bit field | **已选**：1-bit `E4EN`/`E4E16` + `DWordAcc`；等价于 G3 的 1-bit write；readback 只查 bit4/bit16。 | §3.3 |
| F §2.4 #8：没有 `CondRefOf` GADR/GGRP/GNMB | **已加**：`_INI` 逐个 `CondRefOf`；`E4G0` 仍直接调用，但 `_INI` 已 guard；加载前还需 namespace 预检。 | §3.4 |
| F §2.4 #9：`GATN` 名字冲突 | v2 不用 `GATN`；用 `E4RS`/`E4G0`/`E4MK`；加载前 grep。 | §3.2 |
| F §2.4 #10：读回判据过严 | **已修**：只要求 bit4=0、bit16 不变；不要求整个 dword 相等。 | §3.3 |
| F §2.4 #11：GEN 写锁/SAI | **未关闭**：`PADCFGLOCK` bit4=0 只说明 PADCFG 未锁，不证明 GEN；T4a no-op/写读仍是 Gate 1b 的 W 条件。 | §3.8 |
| F §2.4 #12：没有 `_WAK`/`_INI` hook | **Layer 1 有 `_INI`**；Layer 3 wrapper 是 S0ix 方案；`_WAK` 需要 rename，v2 不做。 | §5.3 |
| D §8.1：wrapper 语义可行但不是安全第一步 | **同意**；Layer 1 先做；Layer 3 只在 L2/T4 后。 | §5.1 |
| D §8.4：GEN0 条件化可以，fail-safe 不能带内 | **同意**；Layer 1 失败无 storm；Layer 2/3 失败只能运维回 C。 | §3.7/§5.2 |
| D §8.5：kext NO-GO | **同意**；签名/SIP/竞争/回滚没有变化。 | §6 |
| F §5.2 B1 gates | **保留**；v2 把 L1a/L1b 拆开，增加 `_INI` 可达性/顺序证据，不改变 B1 NO-GO。 | §7 |

---

## 10. 来源

### 10.1 本地（L1/L2）

| 路径 | 用途 |
|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:10-21` | DSDT header/revision |
| `.../DSDT.dsl:668` | GNVS OperationRegion |
| `.../DSDT.dsl:9461,9467,9519` | `PCHL`/`PCHS`/`LPCB` |
| `.../DSDT.dsl:10097-10106` | `GPCL[14]` |
| `.../DSDT.dsl:10377-10387` | `GINF` |
| `.../DSDT.dsl:10401-10406` | `GADR` |
| `.../DSDT.dsl:10420-10429` | `GGRP`/`GNMB` |
| `.../DSDT.dsl:10431-10464` | `GGPE`；`Return(0x6F)` `:10440` |
| `.../DSDT.dsl:10466-10478` | `GPC0` |
| `.../DSDT.dsl:10791-10818` | `CAGS` |
| `.../DSDT.dsl:10820-10848` | `ISME` |
| `.../DSDT.dsl:8517-8594` | `PPRW` 7 个条件方法 |
| `.../DSDT.dsl:14048,14064` 等 | `PXSX._PRW` / root-port `_PRW` |
| `.../DSDT.dsl:27837` | `_L69` |
| `.../DSDT.dsl:28729-28770` | `_L6F` |
| `.../DSDT.dsl:7637-7659` | `_PTS`/`_WAK` |
| `.../SSDT-5.dsl:2905-2946` | `AL6F` |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist:65-104,724-969` | C Add/Patch/#16–#21 |
| `Sources/ACPI/SSDT-G83-GEN0.dsl:59-87,98-127` | 旧 GEN0（PSW2 + `_L6F`）缺陷 |
| `Sources/ACPI/SSDT-G83-L6FMASK.dsl`、`GPEMASK.dsl`、`L6FHPME.dsl` | 不持久/不精确/定义 `_L6F` |
| `E3B-INVESTIGATION/phase5/raw-data/e3b3-…/run/e3b3.json` | E4/E16 原始值、DSDT hash、boot_id |
| `E3B-INVESTIGATION/phase5/raw-data/e3b3-…/PIN-IDENTITY.md` | E4/E16 身份（含 `SATA_DEVSLP_0` overclaim） |
| `E3B-INVESTIGATION/phase4/D-macos-precise-mask.md` | D 的设计/风险矩阵 |
| `E3B-INVESTIGATION/phase4/F-redteam.md` | F 的 12 点设计缺陷、D1–D8、B1 gates |
| `E3B-INVESTIGATION/phase3/PHASE3-REPORT.md` | C 基线、S0ix、因果链、red team |
| `E3B-INVESTIGATION/phase5/PHASE5-BRIEF.md` | Phase 5 边界/陷阱 |

### 10.2 公开（访问 2026-11-28）

| 主题 | URL |
|---|---|
| ACPI 6.6 规范 | `https://uefi.org/specs/ACPI/6.6/` |
| ACPICA 20160930 `utxfinit.c` | `https://github.com/open-acpica/acpica/blob/R09_30_16/source/components/utilities/utxfinit.c` |
| ACPICA 20160930 `nsinit.c` | `https://github.com/open-acpica/acpica/blob/R09_30_16/source/components/namespace/nsinit.c` |
| ACPICA 20160930 `evgpeinit.c` | `https://github.com/open-acpica/acpica/blob/R09_30_16/source/components/events/evgpeinit.c` |
| ACPICA 20160930 `evgpeblk.c` | `https://github.com/open-acpica/acpica/blob/R09_30_16/source/components/events/evgpeblk.c` |
| ACPICA 20160930 `evgpe.c` | `https://github.com/open-acpica/acpica/blob/R09_30_16/source/components/events/evgpe.c` |
| ACPICA 20160930 `hwgpe.c` | `https://github.com/open-acpica/acpica/blob/R09_30_16/source/components/hardware/hwgpe.c` |
| ACPICA 20160930 `evxfgpe.c` | `https://github.com/open-acpica/acpica/blob/R09_30_16/source/components/events/evxfgpe.c` |
| macOS ACPICA 20160930（WTLLegion） | `https://labs.watchthelight.org/WTLLegionOpenCore/docs/HOW-IT-WORKS/` |
| AppleACPIPlatform reversing | `https://alextjam.es/debugging-appleacpiplatform/` |
| macOS `_L6F` storm/删除后恢复 | `https://tonymacx86.com/threads/solved-skylake-acpi-error-is-eating-kernel_task.204351/` |
| macOS `GPE _L6B has no implementation` | `https://www.tonymacx86.com/threads/how-to-build-your-own-imac-pro-successful-build-extended-guide.229353/page-754` |
| IOACPIFamily（kext API） | `https://github.com/apple-oss-distributions/IOACPIFamily` |
| Apple kext 安全（AuxKC/用户批准/Reduced Security） | `https://support.apple.com/guide/security/securely-extending-the-kernel-sec8e454101b/web` |
| Apple TN2459 | `https://developer.apple.com/library/archive/technotes/tn2459/_index.html` |
| OpenCore ACPI Patch/Add 顺序 | `https://dortania.github.io/docs/latest/Configuration.html` |
| OpenCore SecureBootModel/未签名 kext | `https://dortania.github.io/OpenCore-Post-Install/universal/security/applesecureboot.html` |
| Intel TGL GPIO 寄存器（STS/EN/PADCFG） | `https://review.coreboot.org/c/coreboot/+/64088/4/src/soc/intel/tigerlake/include/soc/gpio_defs.h` |
| Linux pinctrl-intel（GPE wake/SCI） | `https://github.com/torvalds/linux/blob/master/drivers/pinctrl/intel/pinctrl-intel.c` |
| G83/HS sibling GEN0 实测 | `https://github.com/soimy/dynabook-g83hs-acpi-fix`（commit `60c2af9`） |
| G83/HU 8.60 storm | `https://github.com/kdjsf049/dynabook-gpe6f-fix` |
| G83/HS macOS `_PRW` EFI | `https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi` |

---

## 11. 最终判定

- **C：GO（继续作为唯一 baseline）。** 它没有 `_L6F`，当前 `GpeLastDispatched=0x6E`、
  `acpi-wake-gpe` 无 0x6F；但 C 的代价仍未证明为零（TB4 hotplug/wake、Wi-Fi/WWAN wake、
  sleep power、Wi-Fi stability 未测）。
- **L1a 只读 `_INI` probe：未来单独授权的配置测试。** 不写 MMIO；先证明 `_INI` 可达、
  `ISME`/`PADCFG0` 可读。
- **L1b C + `_INI` `CAGS` + 条件 `E4G0`：未来单独授权的第一项硬件写测试。** 设计可行；
  未编译；macOS 执行 L2/L3；GEN 写有效 L3；失败不 storm。
- **L2：conditional，NO-GO until Layer 1 + `_INI` 顺序 + E16 + #20/`_PRW` + 备份 + 用户授权。**
- **L3：conditional，NO-GO until Layer 2 + T4 + E16 决策 + 接受“失败非 fail-safe”。**
- **kext / pad 重配置 / BIOS/EC：NO-GO。**

**下一步最小证据（不是部署）：** 在只读范围内完成 G0（当前 `ACPI Statistics`/`acpi-wake-gpe`
基线、DSDT/SSDT 行号复核、ACPICA 源码复核）；然后由用户决定是否单独授权 L1a 只读 probe。
在 L1a/L1b 之前，不安装任何 SSDT、不改 config、不写 GEN、不进 Layer 2/3。

---

*End of F v2. Read-only design; no compile/load, no SSDT/kext install, no EFI/config/ACPI/BIOS/EC
change, no register write, no reboot/Linux. C remains the only deployable baseline; Layer 1/2/3
are future, separately authorized test candidates.*
