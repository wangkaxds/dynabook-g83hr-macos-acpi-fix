# E — 验证、部署与恢复计划（Phase 7）

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> **Phase 8 update (2026-11-28):** 候选已在维护者机器上执行（Layer 1
> `E4RS=0x00`；Layer 2a 无 0x6F storm）。下文的 NO-GO/“未部署”是 Phase 7
> 快照结论，不是当前测试机状态。见 `evidence/phase8/`。

> **Snapshot note (post-audit):** the candidate was extended after this review
> (full-dword readback; 768 B; 41/41 static; 23/23 logic). The defects listed
> below were triaged; see `PUBLICATION-MANIFEST.md` for the final state.

**结论：离线可编译、模型可通过，但离线性证据仍不足以支持真机部署；恢复介质、可观测性、授权、E16 与 resume 五项均未闭合。当前判定 NO-GO。**

- 本文只做离线阅读、编译与逻辑审查。**未执行 AML、未访问硬件、未写寄存器、未创建/格式化介质、未重启。**
- 审查对象在写作期间被并发修改过（514→597→631→681 B，检查项 36→39，模型 13→16）。下文以**最终快照**为准；任何真机测试必须先冻结 SHA256。
- 证据等级沿用 L1/L2/L3/L4；未验证处标 `NOT TESTED` / `NOT VERIFIED`。

## 0. 审查快照

| 项 | 值 |
|---|---|
| `src/acpi/SSDT-G83HR-E4INI.dsl` | `dfcee159605817b6a90384fba0bc571dbbbcefe7823676d3d55d8eea9ae9d4be` |
| `build/SSDT-G83HR-E4INI.aml` | `bd92f1d0cf9865de7c4463e66c87286fcb049133d340fb476f390e2bbdf4a23e`（681 B） |
| 独立重编译 | iasl 20260930，`0 Errors / 0 Warnings / 6 Remarks`；AML 与上表**逐字节一致** |
| `check_candidate.py` | 41/41 PASS（文本级检查，见 §1.3） |
| `simulate_guard.py` | 16/16 PASS（手写模型，非 AML 执行） |
| 命名空间预检 | 0451 `.dsl` 集 PASS；当前 0513 集未做 AML 级检查 |

## 1. 离线测试计划

### 1.1 必跑项与各自能证明什么

| 测试 | 做法 | 能证明 | 不能证明 |
|---|---|---|---|
| 编译 | `iasl -ve`，临时目录，不写工作区 | ASL 语法、AML 编码、表头/校验和、可复现 hash | 外部对象在目标机可解析；`_INI` 会被执行 |
| 反汇编复核 | `iasl -d`，与源码逐项 diff | 编译器没有插入意外写、路径/参数正确 | Apple 解释器行为；SMM/固件语义 |
| 表头/名字扫描 | 校验 Signature、Length、Checksum、OEM ID/Table ID、Revision；扫描 `_L6F/_PRW/_WAK/_PTS/XPRW` | 表不是别的东西；没有明显禁用名 | 名字编码/路径语义；方法体语义 |
| 静态检查 | `check_candidate.py` | 文本中存在预期 guard/常量、AML 头合法 | 代码路径真的执行；注释不能伪造（当前可伪造） |
| 逻辑模型 | `simulate_guard.py` | 决策表在模型内自洽、失败路径不写 | 模型与 AML 同构；硬件读回/并发 |
| 命名空间预检 | 扫全部 DSDT/SSDT，`.dsl` + `.aml` | 扫描范围内无同名全局对象 | 当前实际加载表集；`Scope/Alias` 等定义形式 |
| 变异测试 | 在临时副本中注入已知坏改动，断言检查器 FAIL | 检查器有检出能力 | 真实硬件的未知失败模式 |

### 1.2 命名空间冲突预检（精确名字）

候选的**全局**对象只有三个：`\_SB.E4RS`、`\_SB.E4G0`、`\_SB.E4MK`。方法内 `OperationRegion/Field` 创建的名字是方法局部，不应与 OEM 根级对象冲突，但仍应确认没有被意外 `External` 引用。

需要 grep 的名字：

- 全局：`E4RS`、`E4G0`、`E4MK`
- 方法局部（确认只出现在候选方法内）：`E4PB`、`PBR`、`E4LK`、`LOK`、`E4MC`、`MCC`、`E4HS`、`HSW`、`E4CF`、`CFG0`、`E4GR`、`E4ST`、`E4ER`
- 引用而非定义：`LPCB`、`PCHS`、`PCHL`
- 设备标识：`_HID "GABF001"`、`_UID 0`

建议命令（对**实际加载**的 DSDT + 所有 SSDT 的 `.dsl`）：

```bash
grep -nE '^[[:space:]]*(Device|Method|Name|OperationRegion|Field|Scope|Alias|Processor|ThermalZone|PowerResource)[[:space:]]*\([[:space:]]*(E4RS|E4G0|E4MK|E4PB|PBR|E4LK|LOK|E4MC|MCC|E4HS|HSW|E4CF|CFG0|E4GR|E4ST|E4ER)\b' *.dsl
```

对只有 AML 的表，按 4 字符 NameString 扫描（注意短名在 AML 中以 `_` 补齐，例如 `PBR_`）：

```bash
python3 - <<'PY'
from pathlib import Path
names=[b'E4RS',b'E4G0',b'E4MK',b'E4ST',b'E4ER',b'PBR_',b'LOK_',b'MCC_',b'HSW_',b'CFG0']
for p in sorted(Path('.').glob('*.aml')):
    d=p.read_bytes(); hit=[n.decode() for n in names if n in d]
    if hit: print(p.name, hit)
PY
```

本轮在 0451 `.dsl` 集与 0513 `.aml` 集未发现 `E4RS/E4G0/E4MK` 全局冲突；`PBR` 在 DSDT 根级存在（PNVA 字段），候选的 `PBR` 在 `E4G0` 方法内，二者不构成全局冲突。**但这不等于运行时无冲突**：`check_namespace.py` 只扫 `.dsl`、只识别 `Device/Method/Name/OperationRegion/Field` 的简单定义形式，未覆盖 `Scope/Alias/Processor/ThermalZone/PowerResource`，也未扫当前 0513 的纯 AML 表。`iasl -e`（带 OEM 表集）或 `acpiexec` 的命名空间 dump 未运行（后者会执行 AML，禁止）。

### 1.3 当前检查器的覆盖缺口

`check_candidate.py` 大多用**原始文本**做 `in` 判断，而不是解析 ASL/AML AST。注释可以满足检查；本轮已观察到实例：在 18:27 的快照中，`MISCCFG direct guard` 已显示 PASS，但 AML 只声明了 `MCC` 字段、没有任何读取/比较，`0x0E` 只存在于注释；随后代码才补上。这说明绿色结果不能证明代码路径存在。建议：

1. 所有 guard 检查改为解析 `build/disasm.dsl` 的 AST/结构化模式，或至少先剥离注释再匹配，并断言**可执行语句**中存在对应 `If/And/LEqual`。
2. 增加 known-bad fixtures：删掉 `_OSI("Darwin")`、把 `0xFFFFFFEF` 改成 `0xFFFFFFFE`、加 `Method (_L6F)`、加 `0x187D`、把 `E4ER` 写改成 `Store(One, E4ER)`；每个都必须让检查器 FAIL。当前检查器没有变异测试。
3. 断言 `E4G0` 是 1 参数 `Serialized` 方法、`E4MK` 是 Device、`E4RS` 是 Integer、`_INI` 是 0 参数方法、`_STA` 返回 `0x0F`；仅名字扫描不够。
4. 断言唯一的写目标只有 `E4ER`；`E4ST`/`MCC`/`PBR`/`LOK`/`HSW`/`CFG0` 只读。当前 `E4ST` 声明后完全未使用，`E4RS` 结果可读但 `GPI_GPE_STS` 未被记录。
5. 断言 `_INI` 的方法体**只有** `If (_OSI("Darwin")) { E4RS = E4G0(0x000E0004) }`，没有其它 `Store`/`Notify`/`Sleep`。

### 1.4 逻辑模型缺失的用例

`simulate_guard.py` 是手写镜像，不是 AML 解释器；16/16 只证明模型自洽。至少缺以下用例：

| 缺失用例 | 期望/风险 |
|---|---|
| `LPCB=0xFFFFFFFF` | 代码走 `0x03`；模型只测了 `0` |
| `MCC=0` / `0xFFFFFFFF` / 部分读 | 当前 `0x0E` 只在任一 DW 字段等于 `0xC` 时触发；全 0/全 1 会继续执行。按 brief 的 `GPE0_DW0/1/2=2/3/4`，应校验期望值而非只排除 `0xC`，否则读失败会放行 |
| `MCC=2/3/5` | 只排除 `0xC` 会放行非预期路由；应 fail-closed 或给出独立代码 |
| 写后读回 `0xFFFFFFFF` | 代码先判 bit4=1，返回 `0x09` 而非 `0x0B`；模型未覆盖 |
| 写后读回 `0` | 原 bit16=1 时走 `0x0A`；原 bit16=0 时返回 `0x00`，可能把整字写成 0；模型未覆盖 |
| 其它位被硬件改变（bit0/bit2…） | 代码只比较 bit16；`preserve_others` 在模型里恒真，不能证明“其他位不变”。建议读回比较 `(Local2 & ~0x10) == (Local0 & ~0x10)`，或明确文档只承诺 bit16 |
| `0x0A` 的 restore 写失败 | 代码写回后不读回；模型假设 restore 必成功。需定义“restore 失败”状态并停止 |
| 读-写之间并发写者 | `Serialized` 只序列化 AML 方法，不排除 SMM/固件/OS。需建模：bit4 被重新置 1（`0x09`）、bit16 被翻转（`0x0A` 的 restore 可能覆盖并发写）、其它位被改（当前检测不到） |
| `_OSI("Darwin")` 为假 | `E4RS` 应保持 `0xFFFF`，`E4G0` 不得被调用；模型完全没有 `_INI` 层 |
| `_INI` 未执行 / `_STA=0` / 设备不存在 | `E4RS=0xFFFF`；不能把“没风暴”当成成功 |
| 幂等/重复调用 | 第二次 `E4G0` 应返回 `0x08` 且不写；未测 |
| `0x01` | 文档列了“bad argument”，代码实际对所有错误参数返回 `0x02`；`0x01` 是死代码 |
| AML 名字编码 | 4 字符名、`_` 补齐、`\`/`^`/`0x2E`/`0x2F` 路径前缀；当前只做原始字节扫描，短名会漏，字符串会误报 |
| 命名空间 | 见 §1.2；模型完全不涉及 |

### 1.5 测试结论边界

- 编译/反汇编/静态/模型**不能证明**：macOS 执行 `_INI`；`GEN` 可写；SMM 不 trap；E16 不被影响；0x6F 风暴被抑制；S0ix 后 mask 仍在。
- 在 C 基线下，`_L6F` 不存在，ACPICA 不会使能 0x6F，因此**Layer 1 单独无法证明“源停止”**；它最多证明“SSDT 加载 + `_INI` 跑到 + 一次 RMW 的状态”。效力证明需要 Layer 2。
- 当前 `PCHS==PCHL` guard 是 fail-closed，但 `PCHL=0x02`（DSDT `Name (PCHL, 0x02)`）已知，`PCHS` 的运行时值未读。若 `PCHS != 2`，候选返回 `0x0D` 且不写；这不是故障，但会让测试“什么都没发生”。真机前必须把 `PCHS` 列入只读基线，不能假设它等于 2。
- 旧研究文档有 `E4RS=0x40` / `0x30+code` 的写法；**当前实现返回原始 `0x00–0x0E`**。测试 oracle 必须用当前代码，不得沿用 `0x40`。

## 2. `E4RS` 可观测性

`E4RS` 是 `\_SB` 下的 AML `Name`，不是设备属性。`ioreg -p IOACPIPlane` 不会直接显示它；`E4MK` 设备可能出现，但 `E4RS` 不在其属性里。

| 选项 | 能读到什么 | 风险 |
|---|---|---|
| ACPI debug / 内核日志 | 可能看到 `_INI` 执行计数、ACPI 错误；不保证看到 `E4RS` 值 | 需 debug 级日志/`AppleDebug`；日志可能被裁剪；计数有噪声；不能证明具体代码 |
| OpenCore debug / SysReport | 证明 SSDT 被加载、表头/hash、config 与表列表 | 不能证明 `_INI` 执行，更不能读 `E4RS`；开 debug 会改变启动环境并写 ESP |
| 签名的只读 helper（kext） | 直接读 ACPI namespace / `E4RS`，信息最完整 | 需要第三方 kext 签名、SIP/降低安全性、macOS 26 兼容性；helper 本身改变被测环境；失败可能影响启动；不应作为第一步 |
| 约定的 proxy（独立只读 SSDT） | 把 `E4RS` 复制到可见对象（如 `_UID`）或用条件 `_STA` 表示成功；`ioreg` 读取 | 依赖命名空间遍历顺序、`_UID` 缓存、proxy 表必须后加载；是间接读数，不是 `E4RS` 本身；需非目标环境先验证 |

**推荐（未来测试）**：使用**独立只读 proxy SSDT**，不修改候选：

- 增加一个始终存在的 marker 设备（如 `E4OB`，`_HID "GABF002"`，`_STA=0x0F`），其 `_INI` 在 `E4MK._INI` 之后运行，执行 `Store (\_SB.E4RS, \_SB.E4OB._UID)`；`ioreg -p IOACPIPlane -l` 读取 `_UID`。
- 再增加一个始终存在的 control marker，用于区分“proxy 未加载”与“`E4RS` 非 0”。
- 该 proxy 只写 AML `Name`，不写任何寄存器；只放在测试 ESP，不放进 C 基线。
- 先决条件：源级审查 + 在非目标环境（VM/第二台机器）验证 `_INI` 顺序与 `_UID` 可见性；若 `ioreg` 不显示 `_UID`，停止，不要用“没风暴”替代读数。
- 若必须读到精确代码而 proxy 不可行，才考虑签名只读 helper；helper 必须在测试启动之后单独加载，且记录 SIP/安全性状态，不能与候选同一步变更。

## 3. 真机测试设计（未来、另行授权）

### 3.1 前置

- 两台 C 等价 USB 已完成并演练（§4）；测试 ESP 与内部 ESP 分离；C config hash `469ccc87…` 冻结。
- 候选 AML hash 已冻结；`config.plist` 只增加一条 `ACPI/Add`（`Enabled=true`），其它 #16–#21 不变。
- `E4RS` proxy 已加载；`PCH EN7`/`GPI_GPE_EN` 的只读观测路径已确定。若没有 EN7 读数，任何“无风暴”窗口都不可分类，测试只能算“执行观察”，不能算效力。
- 同一 OS build、同一 OpenCore、同一 C 配置；控制 boot 与测试 boot 只差候选 SSDT。

### 3.2 控制 boot（C，候选 disabled）

记录 3×30 s，1 Hz：

- `E4RS=0xFFFF`（proxy 未跑或候选未加载）；`E4MK` 不存在。
- `GPI_GPE_EN`（bit4/bit16）、`GPI_GPE_STS`（bit4/bit16）、`PADCFG0`、`HOSTSW_OWN`、`PADCFGLOCK`、`MISCCFG`、`PCHS/PCHL`；全部只读。
- PCH `GPE0_EN` 0x6F（`EN7`）、`GPE0_STS` 0x6F（`STS7`）。
- `ioreg -p IOService -n AppleACPIPlatformExpert -l -w0` 的 `GpeCount/SciCount/GpeLastDispatched`；每秒采样，记录时间戳。
- `pmset -g log`、`log show` 中 ACPI 错误/暂停；`gpe6F` 若可得（Linux 只读或既有日志）单独作为对照，不与本次 boot 混用。

### 3.3 测试 boot（候选 enabled）

同一套采样。`_INI` 在用户态之前运行，因此**无法在同一 boot 内取得“写前”用户态样本**；真正的“同 boot 基线”只能用匹配的控制 boot，或额外加载一个只读 pre-snapshot SSDT（在候选之前读 GEN/STS/PCH EN 并存到 `_UID`）。不要声称有同 boot 前后对比而没有 pre-snapshot。

成功判据（执行层）：

- `E4RS=0x00`（proxy 可读）；`GEN.bit4=0`；`GEN.bit16=1`；其它位若可读则与 pre-snapshot 一致。
- `PCH EN7` 与 C 控制 boot 相同（C 下应为 0）；`GpeLastDispatched` 不出现 `0x6F`；无 panic、无新的 ACPI 错误、无 5.499 s 级暂停。
- **这不证明风暴被抑制**；C 本就不派发 0x6F。

失败/停止判据：

| 观察 | 判定 | 动作 |
|---|---|---|
| `E4RS=0xFFFF` | `_INI` 未跑 / proxy 未加载 / 候选未加载 | 停止；先修可观测性，不重试 |
| `E4RS=0x07/0x08/0x09/0x0A/0x0B/0x0C/0x0D/0x0E` | guard 拒绝或写失败 | 停止；记录代码；不改寄存器、不重试 |
| `GEN.bit16 != 1` 或 bit16 与 pre-snapshot 不同 | E16 可能被改 | 立即停止；冷启动；用 C USB |
| `GEN.bit4 != 0` | 写未生效 | 停止；不要写第二次 |
| 其它 GEN 位改变 | 违反“其它位保留”承诺 | 停止；记录完整 dword |
| `PCH EN7=1` 且 0x6F 无 handler | 通道被打开/配置漂移 | 停止；恢复 C |
| `GpeLastDispatched=0x6F` 或 SCI 率异常 | 风暴/新源 | 停止；C USB |
| 5.499 s 级暂停且 `PCH EN7=0` | **假阳性**（通道 gated） | 丢弃该窗口，不算成功；继续观察但不据此判定 |
| 5.499 s 级暂停且 `EN7=1`、`GEN4=0` | 源停止候选证据 | 记录；仍需 Layer 2 才能证明因果 |
| panic / 无 boot | 候选不可用 | 直接 C USB；同一 boot 不重试 |

### 3.4 5.499 s 暂停检测器

- 以 1 Hz 采样 `GpeCount`、`SciCount`、`GpeLastDispatched`（`ioreg` 只读），记录单调时钟时间戳。
- 若连续 ≥4.5 s 计数完全不变、且 `pmset`/`log` 同期无可解释的睡眠/唤醒，标记“疑似 5.499 s 暂停”。
- 与 `PCH EN7` 对齐：`EN7=0` → 通道停（假阳性）；`EN7=1` + `GEN4=1` → 候选未生效；`EN7=1` + `GEN4=0` → 源停候选。
- 暂停检测器不能区分“源停”与“PCH 通道停”；必须同时记录 EN7 和 GEN4，否则该窗口无效。

### 3.5 控制组

1. **C 控制 boot**：候选 disabled，proxy 在。
2. **no-op 控制**：同结构 SSDT，`E4G0` 只读并返回 `0x08`，不写；用于区分“SSDT 存在”与“RMW 发生”。
3. **候选 boot**：唯一变量是 RMW。
4. 每个 boot 记录 config hash、AML hash、表列表、boot ID/时间；不满足则丢弃。

## 4. 恢复介质（要求，不创建）

### 4.1 两台 C 等价 USB

每台必须是完整 ESP，不是“只有 OC 目录”的备份：

```text
EFI/BOOT/BOOTx64.efi
EFI/OC/OpenCore.efi
EFI/OC/config.plist
EFI/OC/ACPI/        （C 的表集；不得含候选）
EFI/OC/Kexts/
EFI/OC/Drivers/
EFI/OC/Resources/   （如使用）
```

已记录的组装 hash（使用前重新计算）：

| 文件 | SHA256 前缀 |
|---|---|
| `EFI/BOOT/BOOTx64.efi` | `d0163dfb…` |
| `EFI/OC/OpenCore.efi` | `9ef21f9d…` |
| `EFI/OC/config.plist` | `469ccc87…`（C） |

要求：

- 两台独立物理介质；至少一台完成真实 boot 演练，另一台至少完成逐文件 hash + 结构校验，并在条件允许时补 boot。
- 复制后 `shasum -a 256`、`plutil -lint`、`ocvalidate`、`fsck_msdos -n`、`diskutil verifyVolume`；核对 `config.plist` 为 `469ccc87…`。
- 核对 C 表集：`_L6F` 不存在、候选 AML 不存在、`E4RS` 不存在；`OpenCore` 日志中的表列表与 C 基线一致。
- 至少一台写保护/离线保存；测试 ESP 与恢复介质物理分离。

### 4.2 演练步骤（未来）

1. 从介质 A 启动，进 OpenCore picker；确认不是内部 ESP。
2. 启动 macOS；读 `config.plist` hash、表列表、`_L6F` 缺失、无 0x6F 风暴；记录 `E4RS` 不存在。
3. 正常关机；从内部 ESP 启动；确认内部 config 未变。
4. 介质 B 重复 1–3（或至少 hash/结构校验 + 一次 boot）。
5. 记录日期、测试者、结果、任何差异；失败则恢复介质不合格。

### 4.3 NVRAM / 启动顺序快照

- `nvram -xp`（脱敏，去掉序列号/UUID/MLB/ROM 等）、`bless --info`、`diskutil list`、`system_profiler SPStorageDataType`。
- 记录默认启动项、`EFI/BOOT` 路径、OpenCore 版本；测试前后各一次。
- 恢复路径：从 C USB 启动后 `bless --mount /Volumes/<C_VOL> --setBoot --file /Volumes/<C_VOL>/EFI/BOOT/BOOTx64.efi`；不要用 `nvram -c` 作为第一步。
- 不在本轮执行任何 `bless`/`nvram` 写操作。

## 5. 回滚

| 层级 | 动作 | 验证 |
|---|---|---|
| 文件级 | 从测试 ESP 删除 `EFI/OC/ACPI/SSDT-G83HR-E4INI.aml`，并从 `config.plist` 的 `ACPI/Add` 删除或 `Enabled=false` | `config.plist` hash 回到 `469ccc87…`；`ocvalidate`；候选 AML 不存在 |
| 配置级 | 用 hash 校验过的 C `config.plist` 整体替换；不手改 | hash、`plutil -lint`、`ocvalidate`、表列表 |
| 启动失败 | OpenCore picker → 内部 ESP；失败 → C USB；内部 ESP 损坏 → 从 C USB 挂载/修复 | 能进 macOS；C hash 正确；无候选 |
| NVRAM/顺序 | 从 C USB `bless` 指回内部 ESP；不做无依据的 NVRAM reset | `bless --info`、重启验证 |

**为什么“删 SSDT + 重启”不够**：

- 若候选导致 panic/无 boot，用户态根本进不去，无法删文件；若候选在内部 ESP，删除需要另一个可启动系统。
- 启动顺序/NVRAM 可能仍指向测试 ESP；重启会再次加载候选。
- panic 可能形成循环；OpenCore picker 也未必可达。
- 该 RMW 是单 bit，但若 SMM/固件反应异常，冷启动/EC reset 之前寄存器状态可能保持；恢复介质是唯一独立控制路径。
- 恢复介质不能“修寄存器”，它保证你能启动 C、挂载 ESP、恢复文件和配置，并完成诊断。

## 6. 睡眠/唤醒

`_INI` 只在 boot 的 ACPICA `AcpiInitializeObjects` 阶段运行一次；resume 走 `_PTS`/`_WAK`，**不会重跑 `_INI`**（ACPICA 20160930 源码 L2；Apple 调用点 L3）。因此 `E4RS` 在 resume 后仍是 boot 时的值，不能当作“唤醒后重新执行”的证据。

需要测量：

| 时点 | 项目 |
|---|---|
| sleep 前 | `pmset -g`（sleep 类型、hibernatemode、standby）、`pmset -g log` 基线；`GEN4/16`、`STS4/16`、`PADCFG0`、`HOSTSW`、`PCH EN7/STS7`、`E4RS`、`GpeCount/SciCount` |
| sleep 进入 | `pmset -g log` 的 sleep reason；若有 `_PTS` 日志；确认是 S0ix 还是 S3 |
| 唤醒后 0–60 s | `GEN4/16`、`STS4/16`、`PCH EN7/STS7`、`E4RS`、`GpeCount/SciCount`、`GpeLastDispatched`、`log show` ACPI 错误、5.499 s 暂停 |
| 唤醒后 5 min | 是否出现风暴/暂停/设备丢失；`pmset -g log` 的 wake reason |

判定：

- `GEN4=0` 且 `GEN16=1`：mask 保持；仍不能证明 Layer 2 的 0x6F 行为。
- `GEN4=1`：固件/OS 在 resume 重写了 GEN；Layer 1 的 boot-time mask 丢失。在 C 下 0x6F 未使能，通常无风暴；若 Layer 2 已使能 0x6F，可能立即风暴。
- `STS4=1` 且 `GEN4=0`：sticky status 仍在；Layer 2 使能 0x6F 后可能立即再次触发。Layer 1 不清 STS，这是 Layer 2 的前置风险。
- E16 在 resume 产生 edge：`STS16` 可能置位；若 Layer 2 使能 0x6F，E16 可成为第二个源。必须先表征 E16 或书面接受风险；不得 mask E16。
- **需要 Layer 3 的条件**：resume 把 `GEN4` 改回 1；`STS4` 重新 arm；Layer 2 恢复 `_L6F` 后需要重新 mask；或 `_WAK` 必须重装 handler。Layer 3 应是 `Serialized`、保留 OEM `_WAK`/`AL6F` 行为、只清自己拥有的位、失败时“风暴继续”而不是“未知 handler”。
- 不要强制 S3：先读 `pmset -g` 支持的状态；不支持就只测 S0ix，并明确结论范围。

## 7. 就绪判定

| Gate | 状态 | 依据 |
|---|---|---|
| 离线编译 / 可复现 hash | **PASS** | iasl 20260930，0/0/6；AML `bd92f1d0…` 681 B；独立重编译逐字节一致 |
| 静态检查（按当前实现） | **PASS** | 41/41；但为文本级，见下 |
| 逻辑模型（按当前实现） | **PASS** | 16/16；手写镜像，非 AML 执行 |
| 命名空间预检（0451 `.dsl`） | **PASS** | 无 `E4RS/E4G0/E4MK` 定义冲突 |
| 命名空间预检（当前 0513 全集 / AML 级） | **NOT TESTED** | 只扫了 0451 `.dsl`；未含纯 AML 表、`Scope/Alias` 等形式 |
| 离线测试“充分性” | **FAIL** | 缺 §1.4 用例；检查器可被注释/死代码满足；无变异测试；`PCHS` 未读；MISCCFG 只排 `0xC` 不校验 2/3/4 |
| 文档/计数一致性 | **FAIL** | `tests/README` 仍写 36 checks；`RESUME-HERE` 仍写 514 B/36/13；`CHANGELOG` 仍写 36；与 681 B/39/16 不一致 |
| 工件冻结 | **FAIL** | 审查期间 514→597→631→681 B 连续变化；无 commit/freeze；真机前必须固定 hash |
| 可观测性（`E4RS`） | **FAIL** | 无已实现的读数路径；proxy/helper 仅为方案 |
| 恢复介质（两台 C USB + 演练） | **FAIL** | 不存在；`RECOVERY-MEDIA-GAP.md` 仍为 R1- |
| 真机写入授权 | **FAIL** | 无单独授权 |
| E16 表征 | **FAIL** | 仍为 armed orphan；`GEN16=1`、`STS16=0`、无 AML clear；未表征 |
| S0ix/S3 resume | **NOT TESTED** | `_INI` 不重跑；GEN 是否被重写未知 |
| 独立红队（H） | **NOT TESTED** | H 报告未完成/未在本轮读取 |
| **总判定** | **NO-GO** | 任一 FAIL 即不得加载候选；C 仍是唯一可部署基线 |

## 8. 最小下一步（按顺序）

1. 冻结候选 + 构建 hash；把 `tests/README`、`RESUME-HERE`、`CHANGELOG` 的计数改到当前值。
2. 给 `check_candidate.py` 加 AST/注释剥离与 known-bad 变异测试；补 §1.4 的 6 个高风险用例（`0xFFFFFFFF` 读、读回 0/全 1、其它位变化、restore 失败、并发写、`_OSI` 假）。
3. 完成 0513 全表集 + AML 级命名空间预检；把 `PCHS`、`MISCCFG`、`PADBAR`、`PADCFG0`、`PADCFGLOCK`、`HOSTSW` 的只读基线写进测试表。
4. 实现并验证只读 proxy；若不可行，停止，不要用“没风暴”替代 `E4RS`。
5. 完成两台 C USB 与演练；完成 NVRAM/启动顺序快照。
6. 另取书面授权后，才讨论真机 boot；E16 与 resume 必须在 Layer 2 之前闭合。

---

**本文件：** `agents/E-TEST-AND-RECOVERY.md`
**SHA256：** 见下方返回（写入后计算）。
