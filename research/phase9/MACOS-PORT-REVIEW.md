# macOS 移植/复现公开包索引（Phase 9 · Agent E）

## 结论（先给）

- 当前 `v0.1.0-alpha.2`（`bbb654e`）已经有一个可读的 macOS/OpenCore 移植包，但材料分散在
  `src/acpi/`、`build/`、`docs/`、`evidence/phase8/`、`agents/` 和 `experiments/`，缺少一条
  “从干净 clone 到离线构建、到理解 `_STA` oracle、到判断能否安装/回滚”的单一入口。
- 建议保留现有目录结构，不搬文件；新增 `docs/macos/` 的 README 入口 + 8 篇对照文档，把已有内容串起来，
  并补 2 篇 Phase 8 审计/恢复材料。新增文档只做索引、对照、复现和安全边界，不重复实现细节。
- 必须继续保留 **alpha.2 的单机、短窗口限制**。本包不是通用修复，不是安装器，不附带
  可启动恢复介质；不得把 `E4RS=0x00` 或“无 0x6F storm”写成因果证明。
- 本次审计只做了离线构建复现（临时副本）；**没有新的硬件测试、没有加载/执行 AML、没有改
  EFI/config/NVRAM**。所有硬件结论仍是 2026-11-28 的单机观察。

---

## 1. 范围与版本

| 项 | 值 |
|---|---|
| 仓库 | `<HOME>/Documents/dynabook-g83hr-macos-acpi-fix` |
| HEAD / tag | `bbb654e` / `v0.1.0-alpha.2` |
| 目标机 | Dynabook G83/HR，board `A010D/0001` A0，BIOS 8.60，Tiger Lake-LP |
| macOS | 26.7.3 / OpenCore 1.0.8（测试机） |
| 候选 | `src/acpi/SSDT-G83HR-E4INI.dsl` → `build/SSDT-G83HR-E4INI.aml`（1071 B） |
| 状态 | **EXPERIMENTAL — single-unit hardware validation；不是通用修复** |
| 审计快照 | HEAD `bbb654e` 的 `git archive`；审计期间其他 Phase 9 agent 有并行改动，见 `REPORT.md` §8 |

本索引只覆盖 macOS/OpenCore 侧：SSDT 源码/AML、离线构建、`_STA` oracle、OpenCore 配置片段、
C/Layer 1/Layer 2a 对照、安装/验证/回滚、兼容性和未闭合项。Linux 上游、GPIO 寄存器研究、
E2/E3 实验和公开案例不在本索引展开；它们由 `research/` 和 `experiments/` 的其他文件覆盖。

---

## 2. 公开包目录树

`[E]` = 已存在；`[N]` = 建议新增；`[R]` = 已存在但需脱敏后发布。

```text
.
├── README.md / README.zh-CN.md / CHANGELOG.md / PUBLICATION-MANIFEST.md   [E]
├── NOTICE.md / UPSTREAM.md / LICENSE / LICENSE-DOCS.md                    [E]
├── src/acpi/
│   ├── SSDT-G83HR-E4INI.dsl                                               [E]
│   ├── README.md                                                          [E]
│   └── third-party/xiananliu/
│       ├── SSDT-G83-RPWAKE.dsl                                            [N]
│       ├── SSDT-G83-PWRWAKE.dsl                                           [N]
│       └── LICENSE                                                        [N]
├── build/
│   ├── SSDT-G83HR-E4INI.aml                                               [E]
│   ├── disasm.dsl                                                         [E]
│   ├── static-check.json / logic-sim.json / namespace-check.json          [E]
│   └── SHA256SUMS                                                         [E]
├── scripts/
│   ├── build.sh                                                           [E]
│   ├── check_candidate.py                                                 [E]
│   ├── check_namespace.py                                                 [E]
│   └── normalize_build.py                                                 [E]
├── tests/
│   ├── simulate_guard.py                                                  [E]
│   └── README.md                                                          [E]
├── docs/
│   ├── architecture/
│   │   ├── OVERVIEW.md                                                    [E]
│   │   ├── LAYER1.md                                                      [E]
│   │   └── LAYER2-LAYER3.md                                               [E]
│   ├── compatibility/
│   │   ├── HR-VS-HS.md                                                    [E]
│   │   └── REGISTERS.md                                                   [E]
│   ├── installation/
│   │   ├── C-BASELINE.md                                                  [E]
│   │   └── CANDIDATE-NOT-FOR-INSTALL.md                                   [E]
│   ├── recovery/
│   │   ├── ROLLBACK.md                                                    [E][R]
│   │   └── RECOVERY-MEDIA-GAP.md                                          [E]
│   └── macos/
│       ├── README.md                                                      [N]
│       ├── PORT-REPRODUCTION.md                                           [N]
│       ├── SSDT-E4INI-CODE-MAP.md                                         [N]
│       ├── STA-ORACLE.md                                                  [N]
│       ├── CONFIG-FRAGMENTS.md                                            [N]
│       ├── VALIDATION-MATRIX.md                                           [N]
│       ├── COMPATIBILITY-GATES.md                                         [N]
│       ├── RECOVERY-RUNBOOK.md                                            [N]
│       └── OPEN-ITEMS.md                                                  [N]
├── evidence/phase8/
│   ├── README.md                                                          [E]
│   ├── PROBE-RESULT.md / LAYER1-RESULT.md / LAYER2A-RESULT.md             [E]
│   ├── layer2a-gpe-sample.csv                                             [E]
│   └── RECOVERY-BOOT-RESULT.md                                            [N]
├── experiments/phase8-zero-write-probe/
│   ├── README.md / SSDT-P8PROBE.dsl / SSDT-P8PROBE.aml                    [E]
│   ├── INSTALL-NOTES.md                                                   [N]
│   └── install-probe.sh                                                   [N]
├── research/phase8/
│   ├── PHASE8-REPORT.md                                                   [E]
│   └── AUDIT-RECONCILIATION.md                                            [N]
└── agents/
    ├── D-MACOS-IMPLEMENTATION.md                                          [E]
    └── E-TEST-AND-RECOVERY.md                                             [E]
```

`docs/macos/` 是“阅读路径 + 对照表”，不是第二套实现说明；所有规范性描述仍以
`docs/architecture/`、`docs/installation/`、`docs/recovery/` 和 `src/acpi/README.md` 为准。

### 2.1 不在本包范围（仍属于公开仓库）

- 根治理文件：`LICENSE`、`LICENSE-DOCS.md`、`SECURITY.md`、`CONTRIBUTING.md`、`RESUME-HERE.md`、
  `.github/`、`.gitignore`、`.gitattributes`。
- `research/phase1`–`phase7`、`research/architecture` 的 Linux/GPIO 研究、`research/compatibility`
  的公开案例、`audits/`、`errata/`、`manifests/`。
- `experiments/e2-e3`、`e3b`、`e3b2`、`e3b3`（Linux 只读实验/数据）。
- `agents/A`–`C`、`F`–`H`（归档/上游/兼容性/发布审计/红队）；本包只重点引用 `D`、`E`。

这些文件对理解全项目有用，但不是 macOS 移植/复现包的最小阅读集；本索引不重复它们的内容。

---

## 3. 已有文件：逐项角色

### 3.1 SSDT 源码与构建产物

| 路径 | 角色 | 公开注意 |
|---|---|---|
| `src/acpi/SSDT-G83HR-E4INI.dsl` | Layer 1 ASL；10721 B；SHA256 `6ca091e0…` | 可直接公开；需修正头部状态和 `0x01` 死代码说明 |
| `src/acpi/README.md` | 源码目录说明；构建/规则/状态 | 可直接公开；与源码头部“NOT DEPLOYED”矛盾，需统一 |
| `build/SSDT-G83HR-E4INI.aml` | 1071 B；SHA256 `d3529f01…` | 可公开/可作 release asset；是二进制但由公开 ASL 可复现 |
| `build/disasm.dsl` | iasl 20260930 反汇编 | 可公开；路径已由 `normalize_build.py` 处理 |
| `build/static-check.json` | 41 项静态检查 | 可公开；仅静态，不是执行证据 |
| `build/logic-sim.json` | 25 例逻辑模型 | 可公开；不是 AML 解释器 |
| `build/namespace-check.json` | 对 14 个 OEM `.dsl` 的命名空间预检 | 可公开；`acpi_dir` 已替换为 `<ACPI_DIR>`，但依赖私有 OEM 表才能重跑 |
| `build/SHA256SUMS` | 上述工件哈希 | 可公开；需在干净 clone 复跑验证 |
| `scripts/build.sh` | 编译、反汇编、静态/逻辑/命名空间检查、哈希 | 可公开；`iasl -ve` 隐藏警告，`ACPI_DIR` 缺失时跳过命名空间检查 |
| `scripts/check_candidate.py` | 41 项文本/AML 检查 | 可公开；文本级，不能证明代码路径 |
| `scripts/check_namespace.py` | OEM `.dsl` 名称冲突预检 | 可公开；只扫 `.dsl`，不扫纯 AML |
| `scripts/normalize_build.py` | 去掉 disasm 中的绝对 home 路径 | 可公开；只处理 `build/disasm.dsl` |
| `tests/simulate_guard.py` | 守卫 + 32-bit RMW 逻辑模型 | 可公开；不是执行测试 |
| `tests/README.md` | 测试说明 | 可公开；第 31–32 行有与当前源码不一致的旧描述，需修正 |

### 3.2 架构、安装、恢复文档

| 路径 | 角色 | 公开注意 |
|---|---|---|
| `docs/architecture/OVERVIEW.md` | 故障机制、C/L1/L2/L3 总览 | 可公开；L1 行“no storm”需与“C 下本就不派发 0x6F”一起读 |
| `docs/architecture/LAYER1.md` | Layer 1 设计、守卫顺序、执行结果、限制 | 可公开；需修 oracle 歧义、`E4MK=15` 过度解读、结果表顺序 |
| `docs/architecture/LAYER2-LAYER3.md` | Layer 2a 结果、Layer 2b/3 设计、门槛 | 可公开；L2a 局限写得最完整 |
| `docs/compatibility/HR-VS-HS.md` | G83/HR vs G83/HS 对照 | 可公开；第 29 行已改为“L2a single-unit attempt; no independent replication; PCH EN7 not read”，避免读成“没有任何效力测试” |
| `docs/compatibility/REGISTERS.md` | E4/E16 寄存器快照 | 可公开；快照不是保证 |
| `docs/installation/C-BASELINE.md` | C 基线组成、代价、禁止事项 | 可公开；C 是“移除 dispatch”，不是修 pad |
| `docs/installation/CANDIDATE-NOT-FOR-INSTALL.md` | 另一台机器的安装门槛 | 可公开；这是最重要的安全入口 |
| `docs/recovery/ROLLBACK.md` | 测试机 L2a→L1、L2a→C 的回滚路径 | **需脱敏**：手机卷标出现两次（第 16、48 行），替换为 `<PHONE_C_VOLUME>` |
| `docs/recovery/RECOVERY-MEDIA-GAP.md` | 恢复介质缺口、已知哈希 | 可公开；不得把 archive 当恢复介质 |

### 3.3 Phase 8 证据与实验

| 路径 | 角色 | 公开注意 |
|---|---|---|
| `evidence/phase8/README.md` | 证据索引、config/AML 哈希、证据等级 | 可公开；哈希不是秘密，但不要附完整 config |
| `evidence/phase8/PROBE-RESULT.md` | 零写 `_STA` probe 结果 | 可公开；`P8A0=15` 只证明表/设备存在，不证明 `_INI` 执行 |
| `evidence/phase8/LAYER1-RESULT.md` | Layer 1 `E4RS=0x00`、30 s resume | 可公开；单机、单 boot、短窗口 |
| `evidence/phase8/LAYER2A-RESULT.md` | L2a boot、67 s resume、10 分钟采样 | 可公开；0x6F enable 未独立确认 |
| `evidence/phase8/layer2a-gpe-sample.csv` | 386 个 1 Hz ACPI 计数样本 | 可公开；只有计数，无身份信息 |
| `experiments/phase8-zero-write-probe/README.md` | probe 目的、机制、结果、限制 | 可公开 |
| `experiments/phase8-zero-write-probe/SSDT-P8PROBE.dsl` | probe ASL；489 B AML | 可公开；零 MMIO/port I/O |
| `experiments/phase8-zero-write-probe/SSDT-P8PROBE.aml` | probe AML | 可公开/可作 release asset |
| `research/phase8/PHASE8-REPORT.md` | Phase 8 总报告 | 可公开；§6 局限必须保留 |
| `agents/D-MACOS-IMPLEMENTATION.md` | 实现记录（非独立审计） | 可公开；Phase 7 快照，已有 Phase 8 更新头 |
| `agents/E-TEST-AND-RECOVERY.md` | 验证/部署/恢复计划（Phase 7 快照） | 可公开；正文计数和“未部署”结论已过时，需以头部/新文档为准 |

### 3.4 不应直接进入公开树的内部材料

| 路径 | 原因 | 处理 |
|---|---|---|
| `_internal/phase8-layer1/config.plist` | 完整 config，含 `PlatformInfo` 私密字段 | 不发布；只提取 ACPI 片段 |
| `_internal/phase8-layer2/config.plist` | 同上（L2a） | 不发布；只提取 ACPI 片段 |
| `_internal/phase8-layer*/config.plist.pre-*` | 同上，备份副本 | 不发布 |
| `_internal/phase8-recovery/EFI/**` | 62 MB 完整 EFI；含第三方 kext/驱动/BOOTx64/完整 config | 不发布；不复制 |
| `_internal/phase8-evidence/**/acpi-plane.txt` | 5 MB 原始 ioreg 转储；可能含设备路径/标识 | 不发布；只保留已脱敏摘要 |
| `_internal/phase8-agents/A–D.md` | 内部报告；含本机路径、卷标、设备标识，且部分结论已过时 | 不原样发布；可改写为公开审计摘要 |
| `_internal/bin/**`、`_internal/gh-auth.log` | 第三方 gh 工具/凭据日志 | 不发布 |
| `_internal/phase8-final` 备份（仓库外） | 完整 configs、bundle、原始证据 | 不发布；只引用哈希/结论 |

---

## 4. 建议新增文档

| 新路径 | 目的 | 主要依据 |
|---|---|---|
| `docs/macos/README.md` | macOS 包入口、阅读顺序、状态横幅 | 本索引 §2/§3 |
| `docs/macos/PORT-REPRODUCTION.md` | 干净 clone 的离线构建/复现、iasl 版本、预期哈希、失败模式 | `scripts/build.sh`、`build/SHA256SUMS`、本次临时副本复跑 |
| `docs/macos/SSDT-E4INI-CODE-MAP.md` | 源码/AML 对象图、精确守卫顺序、错误码、唯一写路径、解释器 caveat | `src/acpi/SSDT-G83HR-E4INI.dsl`、`build/disasm.dsl` |
| `docs/macos/STA-ORACLE.md` | `_STA` oracle 编码表、歧义、缓存、读法、probe 证据 | `src/acpi/...dsl:238-319`、`evidence/phase8/PROBE-RESULT.md` |
| `docs/macos/CONFIG-FRAGMENTS.md` | 脱敏的 ACPI/Add + ACPI/Patch 片段；C/L1/L2a 差异；禁止发布项 | `_internal/phase8-*/config.plist`（只读提取） |
| `docs/macos/VALIDATION-MATRIX.md` | C vs L1 vs L2a、证据等级、alpha.2 限制、未测项 | `docs/architecture/*`、`evidence/phase8/*` |
| `docs/macos/COMPATIBILITY-GATES.md` | HR vs HS、BIOS/board 差异、跨机门槛 | `docs/compatibility/HR-VS-HS.md`、`REGISTERS.md` |
| `docs/macos/RECOVERY-RUNBOOK.md` | 通用安装/验证/回滚模板；不写死测试机卷标 | `docs/recovery/*`、`docs/installation/*` |
| `docs/macos/OPEN-ITEMS.md` | 未闭合验证项清单（可直接转 issue） | 本索引 §12 |
| `evidence/phase8/RECOVERY-BOOT-RESULT.md` | 脱敏的 phone-C 恢复启动结果 | `_internal/phase8-evidence/20261128T195702Z-phone-c/` |
| `experiments/phase8-zero-write-probe/INSTALL-NOTES.md` | probe 的安装/读取/移除步骤（不含完整 config） | `_internal/phase8_install_probe.sh`（改写） |
| `experiments/phase8-zero-write-probe/install-probe.sh` | 参数化、无硬编码 home 的参考脚本 | 同上 |
| `research/phase8/AUDIT-RECONCILIATION.md` | 把 B/C/D 的部署前审计与 1071 B 当前源码对齐 | `_internal/phase8-agents/B–D` |
| `src/acpi/third-party/xiananliu/SSDT-G83-RPWAKE.dsl` | C 基线 `_PRW` 抑制的公开来源（BSD-3） | `E3B-INVESTIGATION/phase3/sources/g83hs-efi/docs/acpi/SSDT-G83-RPWAKE.dsl` |
| `src/acpi/third-party/xiananliu/SSDT-G83-PWRWAKE.dsl` | C 基线 PWRB/EC 0x6E wake 的公开来源（BSD-3） | 同目录 `SSDT-G83-PWRWAKE.dsl` |
| `src/acpi/third-party/xiananliu/LICENSE` | BSD-3-Clause 全文与版权行 | 同目录 `LICENSE` |

> 新增 `docs/macos/` 时不要复制 `docs/architecture/LAYER1.md` 的整段内容；用“结论 + 链接 +
> 差异表”。否则两份文档会再次漂移。

---

## 5. C vs Layer 1 vs Layer 2a

### 5.1 配置差异（精确）

| 项 | C | Layer 1 | Layer 2a |
|---|---|---|---|
| config SHA256 | `469ccc87…c893` | `00edee32…7c28` | `78ed7bda…e794` |
| `ACPI/Patch[16..19]` RP03/04/05/08 `_PRW→XPRW` | Enabled | Enabled | Enabled |
| `ACPI/Patch[20]` `GGPE 0x6F→0x69` | Enabled | Enabled | Enabled |
| `ACPI/Patch[21]` `_L6F→XL6F` | **Enabled** | **Enabled** | **Disabled** |
| `ACPI/Add` 数量 | 12 | 13 | 13 |
| `SSDT-G83HR-E4INI.aml` | 无 | Enabled | Enabled |
| `SSDT-G83-RPWAKE.aml` | Enabled | Enabled | Enabled |
| `SSDT-G83-PWRWAKE.aml` | Enabled | Enabled | Enabled |
| `GPEMASK`/`L6FHPME`/`L6FMASK` | Disabled | Disabled | Disabled |
| OEM `_L6F` | 不存在（被改名） | 不存在 | **存在** |
| `_L6F` 派发 0x6F | 不会（无 handler） | 不会 | 可能 |
| E4 mask | 无 | `_INI` 一次 RMW | `_INI` 一次 RMW |
| 结果 | 停 storm，但移除 dispatch | `E4RS=0x00`，无 storm | `E4RS=0x00`，无 storm，67 s resume |

**注意编号**：文档使用 `ACPI/Patch` 的 0-based 数组下标（`#16–#21`）；`_internal/phase8-layer2/state.json`
把 `_L6F→XL6F` 写成 `#22`（1-based）。公开文档应统一写成 `ACPI/Patch[21]`，并注明
“文档旧称 #21 / 1-based #22”。

### 5.2 行为对照

| 项 | C | Layer 1 | Layer 2a |
|---|---|---|---|
| 目的 | 移除 0x6F dispatch | 只清 E4 的 `GPI_GPE_EN.bit4` | 恢复 OEM `_L6F`，同时 E4 已 mask |
| 是否修 pad | 否 | 否（只清 enable） | 否 |
| 是否证明因果 | 否 | **否**（C 下 0x6F 本就不派发） | **首次效力信号，但不是因果证明** |
| `E4RS` | 无 | `0x00`（测试机） | `0x00`（测试机） |
| `GpeLastDispatched` | 110 (0x6E) | 110 | 110 |
| `acpi-wake-gpe` | 无 0x6F | 110 | 50×0x69, 7×0x6D, 1×0x6E, 0×0x6F |
| resume | 1 次 59 s 观察（非因果） | 30 s | 67 s |
| 证据等级 | L3/L4 单机 | L3 单机 | L3 单机、短窗口 |
| 公开状态 | 文档化，不随仓库发 EFI | 源码/AML 公开 | 只文档化；不发布 config |

### 5.3 关键结论

- C 是“移除 dispatch”，不是“修 pad”；它的代价没有证明为零（RP03/04/05/08 wake、TB4
  hotplug、Wi-Fi/WWAN wake、sleep power 未测）。
- Layer 1 在 C 下只能证明“表加载 + `_INI` 跑到 + 一次 RMW 的状态”，不能证明 storm 被抑制。
- Layer 2a 是第一次效力信号：恢复 OEM `_L6F` 后没有复现 0x6F storm。但它仍是单机、短窗口，
  且 **PCH `GPE0_EN` bit7 / `GPE0_STS` bit7 没有被独立读取**；“无 storm”是从
  `GpeLastDispatched=110`、`acpi-wake-gpe`（0×0x6F）和计数率推断的。

---

## 6. SSDT 源码/AML 与错误码

### 6.1 对象

| 对象 | 作用 | 源码行 |
|---|---|---|
| `\_SB.E4RS` | 结果码；默认 `0xFFFF` | 58 |
| `\_SB.E4G0(Arg0)` | 守卫 + 32-bit RMW；`Serialized` | 65–236 |
| `\_SB.E4MK` | 假设备；`_HID "GABF001"`；`_INI` 仅在 Darwin 调用 `E4G0` | 242–259 |
| `\_SB.E4R0..E4R4` | 只读 oracle；每位一个 `_STA` 0x0F/0x0B | 266–319 |

### 6.2 精确守卫顺序（以当前 1071 B 源码为准）

| # | 返回码 | 条件 | 源码行 |
|---:|---:|---|---|
| 1 | `0x0F` | `_OSI("Darwin")` 为假 | 68–71 |
| 2 | `0x02` | `Arg0 != 0x000E0004` | 74–77 |
| 3 | `0x03` | `LPCB == 0` 或 `0xFFFFFFFF` | 80–83 |
| 4 | `0x04` | `LPCB != 0xFD000000` | 84–87 |
| 5 | `0x0D` | `PCHS != PCHL` | 88–91 |
| 6 | `0x05` | `PADBAR & 0xFFFF != 0x700` | 133–136 |
| 7 | `0x10` | `MISCCFG` 为 `0`/`0xFFFFFFFF` | 139–142 |
| 8 | `0x0E` | `MISCCFG` 的 DW0/1/2 任一为 `0xC`（direct route） | 148–153 |
| 9 | `0x10` | `MISCCFG != 0x0E0432FB`（非本机已知值） | 159–162 |
| 10 | `0x06` | `(PADCFG0 & 0x06BE3F00) != 0x00080100` | 169–172 |
| 11 | `0x11` | `PADCFGLOCK` 为 `0`/`0xFFFFFFFF` | 175–178 |
| 12 | `0x07` | `PADCFGLOCK.bit4 == 1` | 181–184 |
| 13 | `0x12` | `HOSTSW_OWN` 为 `0`/`0xFFFFFFFF` | 187–190 |
| 14 | `0x0C` | `HOSTSW_OWN.bit4 != 0` | 193–196 |
| 15 | `0x0B` | `GEN` 读为 `0`/`0xFFFFFFFF`（写前） | 198–202 |
| 16 | `0x08` | `GEN.bit4` 已经为 0 | 203–206 |
| 17 | — | **唯一写**：`GEN = GEN & 0xFFFFFFEF` | 212–213 |
| 18 | `0x0B` | 读回为 `0`/`0xFFFFFFFF` | 216–219 |
| 19 | `0x00` | 读回 == `pre & 0xFFFFFFEF`（成功） | 222–225 |
| 20 | `0x09` | 读回 == pre（bit4 仍 1，其它位未变） | 228–231 |
| 21 | `0x0A` | 其它任何 dword 变化；不重试、不恢复 | 235 |

### 6.3 错误码表

| 码 | 含义 | 备注 |
|---:|---|---|
| `0x00` | 成功：bit4 清零，整 dword 等于 `pre & 0xFFFFFFEF` | 只证明本次读回窗口 |
| `0x01` | 源码头部写“bad argument” | **死代码**：所有坏参数实际返回 `0x02`；公开文档应删掉或标“reserved” |
| `0x02` | 参数不是 `0x000E0004` | 只接受 GPP_E_4 |
| `0x03` | `LPCB` 为 0/全 1 | 无法定位 GPIO community |
| `0x04` | `LPCB != 0xFD000000` | 不是本机 TGL-LP 值 |
| `0x05` | `PADBAR` 低 16 位不是 `0x700` | community 窗口不对 |
| `0x06` | `PADCFG0` 身份掩码不匹配 | E16 会触发此码 |
| `0x07` | `PADCFGLOCK.bit4 == 1` | 保守拒绝；**不能**据此断言“GEN 只读” |
| `0x08` | `GEN.bit4` 已为 0 | 不写；可能是已 mask，也可能是他人已清 |
| `0x09` | 写后读回仍等于 pre | bit4 仍 1，且其它位未变（成功比较在它之前） |
| `0x0A` | 其它 dword 变化 | 含 bit16 变化；**不恢复**。bit4 可能仍为 1（部分写），也可能已为 0；必须看读回值 |
| `0x0B` | `GEN` 读为 0/全 1（写前或写后） | 同一码覆盖两个时点 |
| `0x0C` | `HOSTSW_OWN.bit4 != 0` | pad 不再由 ACPI 拥有 |
| `0x0D` | `PCHS != PCHL` | PCH 表选择不符 |
| `0x0E` | `MISCCFG` 指示 direct route（DW0/1/2=0xC） | 2-tier 0x6F 前提不成立 |
| `0x0F` | `_OSI("Darwin")` 为假 | 非 Darwin 拒绝写 |
| `0x10` | `MISCCFG` 不可读或不是 `0x0E0432FB` | 同一码覆盖“不可读”和“非已知值” |
| `0x11` | `PADCFGLOCK` 不可读 | 无法证明解锁 |
| `0x12` | `HOSTSW_OWN` 不可读 | 无法证明 ACPI 所有权 |
| `0xFFFF` | `E4RS` 默认值 | `_INI` 未跑或非 Darwin；若 `E4MK`/readers 都不存在，则是表未加载/禁用 |

### 6.4 唯一写路径

```text
GPI_GPE_EN @ LPCB + 0x006A016C
  pre  = dword read
  new  = pre & 0xFFFFFFEF      // clear bit 4 only
  write new
  readback
  success iff readback == new
```

- `E4GR` 是方法内 `OperationRegion`，长度 `0x24`，`E4ST` 在偏移 0，`E4ER` 在偏移 `0x20`；
  `E4ST` 声明但未读/未写。
- 读-改-写不是原子操作；`Serialized` 只序列化 AML 调用，不锁 MMIO。并发固件/SMM/OS 写者
  可能被覆盖；整 dword 读回只能证明一个写后样本，不能证明写前 bit16 为 1。
- 没有任何路径写 `bit4=1`；这是“store 值”的属性，不是“store 被接受/落到目标地址/未被 trap”
  的证明。

### 6.5 解释器 caveat

- 方法内命名 `OperationRegion`/`Field` 是合法的（iasl 6 条 Remark 2173），OEM `GPC0`/`SPC0`
  也使用同样模式；但若某个解释器不清理方法局部节点，第二次调用可能 `AE_ALREADY_EXISTS`。
  `_INI` 只调用一次，失败是 fail-closed（不写）。
- `_INI` 是否执行、是否在 ACPICA 使能 GPE 0x6F 之前执行，只在测试机上观察过；不是通用保证。
- `_OSI("Darwin")` 在 `_INI` 和 `E4G0` 两处都存在；非 Darwin 只创建命名空间对象，不写硬件。
- `E4RS` 是 AML `Name`，不是设备属性；直接读需要 kext/helper，公开包用 `_STA` oracle 代理。

---

## 7. `_STA` oracle

### 7.1 编码

`E4R0..E4R4` 分别返回 `E4RS` 的 bit0..bit4：置位 `0x0F`，清零 `0x0B`。

| `E4RS` | E4R0/E4R1/E4R2/E4R3/E4R4 | 说明 |
|---:|---|---|
| `0x00` | `0B/0B/0B/0B/0B` | 成功 |
| `0x01` | `0F/0B/0B/0B/0B` | 死代码；实际不会出现 |
| `0x02` | `0B/0F/0B/0B/0B` | bad pad |
| `0x03` | `0F/0F/0B/0B/0B` | LPCB 0/全 1 |
| `0x04` | `0B/0B/0F/0B/0B` | LPCB 非预期 |
| `0x05` | `0F/0B/0F/0B/0B` | PADBAR 不对 |
| `0x06` | `0B/0F/0F/0B/0B` | PADCFG0 身份不符 |
| `0x07` | `0F/0F/0F/0B/0B` | PADCFGLOCK |
| `0x08` | `0B/0B/0B/0F/0B` | 已 mask |
| `0x09` | `0F/0B/0B/0F/0B` | 写未生效 |
| `0x0A` | `0B/0F/0B/0F/0B` | 其它位变化 |
| `0x0B` | `0F/0F/0B/0F/0B` | GEN 读无效 |
| `0x0C` | `0B/0B/0F/0F/0B` | HOSTSW_OWN |
| `0x0D` | `0F/0B/0F/0F/0B` | PCHS/PCHL |
| `0x0E` | `0B/0F/0F/0F/0B` | MISCCFG direct |
| `0x0F` | `0F/0F/0F/0F/0B` | 非 Darwin |
| `0x10` | `0B/0B/0B/0B/0F` | MISCCFG 无效 |
| `0x11` | `0F/0B/0B/0B/0F` | PADCFGLOCK 不可读 |
| `0x12` | `0B/0F/0B/0B/0F` | HOSTSW_OWN 不可读 |
| `0xFFFF` | `0F/0F/0F/0F/0F` | 默认值：`_INI` 未跑或非 Darwin；设备不存在=未加载 |

### 7.2 歧义与限制

- **`E4MK._STA=0x0F` 只证明设备存在，不证明 `_INI` 已执行。** `_INI` 执行要靠
  `E4R0..E4R4` 的非 `0xFFFF` 模式（通常是全 `0x0B`）来证明。
- **全 `0x0F` 不等于“`_INI` 没跑”**：也可能是非 Darwin；如果 `E4MK`/readers 可见，表已加载，
  只是 `E4RS` 仍为 `0xFFFF`。若设备完全不存在，才是未加载/禁用。
- **oracle 在枚举时缓存**：它证明 `_INI` 的结果，不证明 `_INI` 之后或 resume 之后
  `GPI_GPE_EN.bit4` 仍为 0。
- 读取方法（只读）：

```sh
ioreg -p IOACPIPlane -l -w0 | grep -E 'GABF001|GABF010|GABF011|GABF012|GABF013|GABF014'
```

- 零写 probe（`SSDT-P8PROBE`）已在测试机上证明：OpenCore 注入的 SSDT 会加载，`_INI` 在
  兄弟 `_STA` 之前执行，非标准 `_STA` 0x09/0x0A 会进入 `IOACPIPlane`。但 probe 的
  `P8A0=15` 同样只是静态 `_STA`，`_INI` 执行是由 `P8B0..P8B4 = 15/11/15/11/15` 证明的。

---

## 8. 构建环境与可复现构建

### 8.1 要求

- `iasl`（ACPICA）**20260930**；`scripts/build.sh` 先找 `PATH`，找不到则回退到
  `$HOME/Documents/Hackintosh-Diagnostics/Tools/acpica/acpica-unix-20260930/.../iasl`。
- Python 3.9+。
- 命名空间预检可选：`ACPI_DIR` 指向 OEM `.dsl` 目录；缺省指向冻结归档中的
  `Captures/SysReport-20261127-0451/ACPI`。

```sh
git clone <repo>
cd dynabook-g83hr-macos-acpi-fix
./scripts/build.sh
```

### 8.2 本次离线复现（observed）

在 `_internal/phase9/agent-e/repro` 用 `git archive HEAD` 解出的干净树运行
`./scripts/build.sh`：

```text
Compilation successful. 0 Errors, 0 Warnings, 6 Remarks, 2 Optimizations
...
25/25 cases passed
...
shasum -a 256 -c build/SHA256SUMS  -> all OK
```

| 产物 | SHA256 |
|---|---|
| `src/acpi/SSDT-G83HR-E4INI.dsl` | `6ca091e082ad932838a6fa5db180029e9f8fa2fb676113149c6b4fefd83bb9a0` |
| `build/SSDT-G83HR-E4INI.aml` | `d3529f0194a3313efa4714a0cd900cb7ce964a9d6d4f21489cc531d05ce1dfc0` |
| `build/disasm.dsl` | `3b39725b17303a36827e13a118af2a06026bcd7033e410e7a9b3ef9b9ce55699` |
| `build/static-check.json` | `13334e8596ccdc5504843ce4bba6d21e8c914b85fef3858adb692900e962271b` |
| `build/namespace-check.json` | `c8ab9cc5ef0e4e4ccb1956f836a599da4cecca02f06c8953fe1b623e4912e91a` |
| `build/logic-sim.json` | `457f7a5d7ffa040ebeebd050e243036aba4a89240b534d033ef6847f36750ff9` |

### 8.3 构建链缺口（必须写进公开文档）

- `iasl -ve` 只报告错误，warning/remark 明细不打印（汇总行仍给出数量）；审计应另跑不带
  `-ve` 的 `iasl`（或 `-vi`）以看到明细。本次临时副本的 `build.sh` 汇总为 0 errors /
  0 warnings / 6 remarks。
- `build.sh` 不清理 `build/`；`ACPI_DIR` 缺失时跳过 `check_namespace.py`，但旧的
  `build/namespace-check.json` 仍会被 `SHA256SUMS` 收录。干净 clone 里这个文件是提交的，
  因此“构建通过”不等于“本次重新跑了命名空间检查”。
- `check_candidate.py` 主要是源码文本匹配；不能证明 AML 里存在对应代码路径，也不能证明
  守卫顺序。`check_namespace.py` 只扫 `.dsl`，不扫纯 AML，也不覆盖 `Scope/Alias` 等形式。
- `simulate_guard.py` 是手写镜像，不是 AML 解释器；没有 `_INI`/oracle 层，也没有
  “写未生效 + 其它位变化”的模型用例。
- `normalize_build.py` 只处理 `build/disasm.dsl` 的 home 路径；不处理其他产物。

---

## 9. 测试方法与证据

### 9.1 离线

| 层 | 命令 | 能证明 | 不能证明 |
|---|---|---|---|
| 编译 | `iasl`（默认显示 warning/remark；`build.sh` 用 `-ve`） | 语法、AML 编码、头/校验和、可复现 hash | 目标解释器行为 |
| 反汇编 | `iasl -d` + `build/disasm.dsl` | 编译结果与源码一致；只有一条 `E4ER` 写 | 运行时是否执行 |
| 静态检查 | `scripts/check_candidate.py` | 文本/头/名字/常量约束 | 代码路径、顺序、MMIO 语义 |
| 逻辑模型 | `tests/simulate_guard.py` | 模型内的守卫/RMW 决策表 | 模型与 AML 同构、硬件 |
| 命名空间 | `scripts/check_namespace.py` | 扫描的 14 个 `.dsl` 无候选名冲突 | 运行时加载表集、纯 AML、`Scope/Alias` |

### 9.2 硬件（单机，2026-11-28）

| 测试 | 观察 | 证据等级 |
|---|---|---|
| 零写 probe | `P8B0..B4=15/11/15/11/15`；`P8C0/1=9/10` | observed（单机） |
| Layer 1 | `E4RS=0x00`；`GpeLastDispatched=110`；~24 GPE/s；30 s resume | observed（单机、短窗口） |
| Layer 2a boot | `E4RS=0x00`；`GpeLastDispatched=110`；~24.6 GPE/s；`acpi-wake-gpe` 0×0x6F | observed（单机、短窗口） |
| Layer 2a resume | 67 s clamshell；`GpeLastDispatched=110`；~24.8 GPE/s | observed（单机） |
| 10 分钟采样 | 386 点；110 only；21.3 GPE/s；最大单样本 delta 45 | observed（单机、短窗口） |

### 9.3 alpha.2 明确限制（必须原样保留）

- **单机、短窗口**：Layer 1 和 Layer 2a 都只在维护者一台 G83/HR 上跑过。
- **PCH `GPE0_EN` bit7 / `GPE0_STS` bit7 未独立读取**：没有 PCH EN7/STS7 读数；
  “no storm”是从 `GpeLastDispatched=110`、`acpi-wake-gpe`（0×0x6F）和计数率推断的。
- **E16 未表征**：`GEN16=1`、`STS16=0` 是先前 Linux 数据；本次没有 E16 GEN/STS 读或边沿测试。
  不要 mask E16。
- **`_STA` oracle 是缓存的**：不能证明 `_INI` 之后或 resume 之后 `GPI_GPE_EN` 仍保持。
- **长期睡眠未验证**：只有一次 30 s（L1）和一次 67 s（L2a）合盖恢复，加 10 分钟采样。
- **没有通用恢复介质**：测试机有已验证的 phone-C；仓库不提供可启动 C USB/SD。
- **C 的代价未证明为零**：RP03/04/05/08 wake、TB4 hotplug、Wi-Fi/WWAN wake、sleep power 未测。
- **Layer 2b / Layer 3 只是设计**：未实现、未安装、未测试。
- **板级网络未知**：GPP_E_4/E16 的板级 net 仍是 L3/unknown。

---

## 10. 安装/验证/回滚

### 10.1 状态

- 测试机当前冻结在 **Layer 2a**；仓库不发布该 EFI/config。
- 另一台机器：**不要安装**。正确动作是“对机器什么都不做”，先读
  `docs/installation/CANDIDATE-NOT-FOR-INSTALL.md`。
- C 是保守可部署基线，但 C 也不是“修 pad”；它只是移除 0x6F dispatch。

### 10.2 测试机的最小 diff（仅作记录，不是安装指令）

- 新增 `EFI/OC/ACPI/SSDT-G83HR-E4INI.aml`；
- 在 `ACPI/Add` 增加一条 `{Comment, Enabled=true, Path=SSDT-G83HR-E4INI.aml}`；
- 不改 `#16–#21`、boot-args、`SecureBootModel`、`csr-active-config`、`Kernel/Add`、`Booter/Quirks`；
- Layer 2a 只把 `ACPI/Patch[21]` 的 `Enabled` 从 true 改为 false。

### 10.3 验证清单

```sh
shasum -a 256 build/SSDT-G83HR-E4INI.aml          # d3529f01…
shasum -a 256 <ESP>/EFI/OC/config.plist    # 00edee32… / 78ed7bda…
plutil -lint <ESP>/EFI/OC/config.plist
ocvalidate <ESP>/EFI/OC/config.plist
ioreg -p IOACPIPlane -l -w0 | grep -E 'GABF001|GABF010|GABF011|GABF012|GABF013|GABF014'
ioreg -n AppleACPIPlatformExpert -r -d 1 -l -w0 | grep -o '"ACPI Statistics" = {[^}]*}'
ioreg -p IOACPIPlane -l -w0 | grep -o '"acpi-wake-gpe" = [0-9]*' | sort | uniq -c
pmset -g log | tail
log show --last 5m --style compact | grep -i 'ACPI Error'
```

判读：

- `E4MK=15` + `E4R0..R4=11/11/11/11/11` → `E4RS=0x00`；只证明本次 `_INI` 的 RMW 读回。
- 全 `0x0F` → `E4RS=0xFFFF`；可能是 `_INI` 未跑或非 Darwin。若 `E4MK`/readers 完全不存在，
  才是表未加载/禁用。
- `0x09` → 写未生效；`0x0A` → 其它位变化；都不重试、不恢复。
- “无 storm 但 PCH EN7=0”是**假阳性**（通道被 gate）；但没有 EN7 读数时无法分类。

### 10.4 回滚

- L2a → Layer 1：恢复 `config.plist.pre-layer2-20261128-203757`（`00edee32…`），保留 E4INI AML。
- L2a → C：恢复 `config.plist.pre-p8probe-20261128-201342`（`469ccc87…`），删除 E4INI AML。
- 内部 SSD 不能启动：F12 选 phone-C（卷标已脱敏），挂载内部 ESP，执行上面任一路径，重启。
- **没有可启动恢复介质就没有回滚**；`docs/recovery/RECOVERY-MEDIA-GAP.md` 已明确。

---

## 11. 兼容性

| 项 | G83/HR（本机） | G83/HS（上游） |
|---|---|---|
| Board | `A010D/0001` A0 | `A010D/0001` |
| BIOS | 8.60（2023-07-19） | 8.90 |
| DSDT OEM rev | `0x20230620` | `0x20240103` |
| OS | macOS 26.7.3 / OpenCore 1.0.8 | Linux 7.2.15 |
| E4 `PADCFG0` | `0x00080102` | `0x00080102` |
| E4 `HOSTSW/PAD_OWN` | `0x2080` / `0` | not published |
| STS/GEN | `0x14` / `0x10010` | `0x14` / `0x10010` |
| Shared GPE | 0x6F | 0x6F |
| `GGPE` fallback | 0x69 on C（#20） | 0x6F |
| Event rate | ~350–363/s macOS；360.8/s Linux | ~129–131/s |

可继承：寄存器布局/bit 位置、身份掩码、2-tier 0x6F 聚合、“clear bit4 only, read back”方法。
不可继承：BIOS/DSDT 行为、E16 安全、macOS `_INI` 顺序/MMIO、GEN 写语义、S0ix resume 重写、
板级 net、上游成功在本机复现。

另一台机器仍需要：两台可启动、hash 验证的 C 介质 + 演练；单独书面授权；`E4RS` 读回路径；
同 boot 基线 + PCH EN7 日志 + pause detector；回滚计划和停止条件。

---

## 12. 未闭合验证项

1. PCH `GPE0_EN` bit7 / `GPE0_STS` bit7 的只读路径（macOS 用户态没有）。
2. E16 的 GEN/STS 读、边沿测试、resume 行为；是否会在 0x6F 可派发时成为第二个源。
3. `GPI_GPE_EN.bit4=0` 的独立、写后/唤醒后读数（oracle 是缓存）。
4. 长期睡眠/唤醒稳定性（多天、多次 S0ix/S3）。
5. 第二台 G83/HR（同 BIOS 和不同 BIOS）结果。
6. `_INI` 在其它 firmware/OS 上的执行顺序；`AcpiUpdateAllGpes` 之前/之后。
7. `MISCCFG` 之外的 `GPIO_CFG`（PMC `0x1920`）交叉检查；`PAD_OWN`（`0x6A0040`）。
8. 方法内命名 `OperationRegion` 在 Apple 解释器上的重复调用行为。
9. `check_candidate.py` 的 AST/顺序检查；`check_namespace.py` 的纯 AML 覆盖。
10. `build.sh` 的 warning/remark 失败策略、`build/` 清理、`ACPI_DIR` 缺失时的 stale JSON。
11. 可启动 C 恢复介质（两台、hash 验证、真实 boot drill）。
12. 文档修正：源码头部状态/`0x01`/`PADCFGLOCK` 措辞；`tests/README` 第 31–32 行；
    `HR-VS-HS` 第 29 行；`E4MK=15` 的 oracle 解读；`ROLLBACK` 的 EN7 假阳性表述；
    手机卷标脱敏。

---

## 13. 发布/脱敏规则（本包）

- **PUBLISH**：源码、构建产物、脚本、测试、架构/安装/恢复文档、Phase 8 脱敏证据、probe。
- **REDACT**：`docs/recovery/ROLLBACK.md` 的手机卷标；任何本机 home 路径、设备卷标、
  USB serial、SMBIOS 值、NVRAM dump。
- **EXCLUDE**：完整 `config.plist`、`PlatformInfo`、完整 EFI、kext/驱动、BIOS、完整 OEM
  ACPI 表、原始 ioreg/SysReport、git bundle、gh 凭据日志。
- **RELEASE-ASSET**：`build/SSDT-G83HR-E4INI.aml`、`experiments/phase8-zero-write-probe/SSDT-P8PROBE.aml`；
  可选 `SSDT-G83-RPWAKE.aml`/`PWRWAKE.aml`（BSD-3，需带版权/许可）。
- 第三方许可证据：`E3B-INVESTIGATION/phase3/sources/g83hs-efi/LICENSE`（BSD-3-Clause，
  © 2026 xiananliu）。若发布 `SSDT-G83-RPWAKE.dsl`/`PWRWAKE.dsl`，必须在 `NOTICE.md`
  增加 attribution，并附 `LICENSE` 全文。

---

## 14. 证据标签

- **observed**：2026-11-28 测试机上的 `_STA`/计数/resume；本次离线构建复跑。
- **derived**：config diff、哈希、`E4RS` 编码表、C/L1/L2a 对照。
- **inferred**：L2a “E4 mask 是可能原因”；0x6F enable 状态；板级 net。
- **not executed**：本次审计没有加载/执行 AML、没有写寄存器、没有重启、没有新硬件测试。
