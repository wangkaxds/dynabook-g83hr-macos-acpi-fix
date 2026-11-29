# dynabook-g83hr-macos-acpi-fix

**Dynabook G83/HR 的 ACPI GPE 0x6F 中断风暴：macOS/OpenCore 适配与硬件研究。**

> ## 状态：实验性 — 单机实机验证
>
> - Layer 1 SSDT 已于 2026-11-28 在维护者的 G83/HR 上执行：
>   `E4RS=0x00`（bit4 清零、整 dword 读回匹配）、无 storm、30 秒合盖唤醒通过。
> - 最小 Layer 2a（恢复 OEM `_L6F`，E4 仍被 mask）也已运行：
>   启动和 67 秒唤醒后均无 0x6F storm。
> - 这是**单台机器、短窗口**证据。
> - **GPE 0x6F 的实际使能状态尚未独立确认**：没有读取 PCH
>   `GPE0_EN`/`GPE0_STS`；“无 storm”是由 `GpeLastDispatched`、
>   `acpi-wake-gpe` 与计数速率推断的。
> - **E16 未定性**（`GEN16=1`、`STS16=0` 是早期 Linux 数据）；不要 mask 它。
> - **长期睡眠稳定性尚未验证**：只有 Layer 1 的 30 秒和 Layer 2a 的 67 秒
>   合盖唤醒，加一次 10 分钟采样。
> - `_STA` oracle 是枚举时缓存；`GPI_GPE_EN` 的实时持久性未证明。
> - 测试机已冻结在 Layer 2a；只做日常观察，不再修改配置。
> - **不要在另一台机器上安装。** 保守基线仍是 **方案 C**，见
>   [`docs/installation/C-BASELINE.md`](docs/installation/C-BASELINE.md)。
> - 这是研究仓库，不是安装器，也不是受支持的修复。

---

## 1. 背景

一台运行 macOS（Tahoe 26.x）+ OpenCore 的 Dynabook G83/HR 出现
`kernel_task` 接近 100%、空闲约 15 W / 64 °C，根因是 ACPI GPE 风暴：
SCI ≈ 324–363/s，`GpeLastDispatched = 0x6F`。重启不消失，睡眠也不停止。
早期的内屏/显示修复（Sharp SHP1562 / WhateverXe）是另一个问题，不属于本仓库主题。

## 2. 支持/研究的硬件

| 项 | 值 |
|---|---|
| 机型 | dynabook G83/HR（`A6G9HREAD521`，SKU `PCR10N`） |
| 主板 | `A010D/0001`，Version A0 |
| CPU / GPU | Intel Core i7-1165G7 / Iris Xe 96EU |
| 固件 | BIOS **Version 8.60**（2023-07-19） |
| 系统 | macOS 26.7.3，OpenCore 1.0.8 |
| 参考兄弟机 | dynabook G83/HS，BIOS 8.90，Linux |

其他 G83/HR 可能不同。欢迎提交脱敏报告
（[硬件模板](.github/ISSUE_TEMPLATE/hardware_report.yml)）。

## 3. 故障表现

- `kernel_task` 约 96–100%，风扇高，空闲约 15 W / 64 °C。
- `/sys/firmware/acpi/interrupts/gpe6F` 约 350–363/s 增长（Linux）。
- ACPI 统计：5 s 内 SCI +1,618，`GpeLastDispatched = 111`（0x6F）。
- 睡眠不停止，重启复现。

## 4. 故障机制

```text
GPP_E_4（GPIO324，level，SCI，RX=1）
  -> GPI_GPE_STS.bit4 = 1（粘滞）
  -> GPI_GPE_EN.bit4 = 1
  -> GPIO 2-tier OR
  -> PCH GPE0 0x6F（STS 0x186D bit7 / EN 0x187D bit7）
  -> SCI -> _L6F -> AL6F（不处理 E4）
  -> ACPICA 清 PCH STS、重新使能
  -> GPIO OR 仍为 1 -> 重复（约 360/s）
```

约 360/s 是 **OS/ACPICA 派发环速率**，不是物理信号频率。Linux 实测
360.8/s；G83/HS 兄弟机报告约 129–131/s，也是派发速率差异。

## 5. E4 / E16 寄存器状态

| | E4（GPP_E_4） | E16（GPP_E_16） |
|---|---|---|
| GPIO / pin | 324 / 230 | 336 / 242 |
| 原生复用名 | `SATA_DEVSLP_0` | `ISH_GP_7` |
| `PADCFG0` | `0x00080102` | `0x02080100` |
| `PADCFG1` | `0x00000030` | `0x0000003C` |
| 触发 | level | **edge** |
| 路由 | SCI | SCI |
| `GPI_GPE_STS` | bit4=1 | bit16=**0** |
| `GPI_GPE_EN` | bit4=1 | bit16=**1** |
| `HOSTSW_OWN` | bit4=0 | bit16=0 |
| `PADCFGLOCK` | bit4=0 | bit16=0 |

原生名是 Intel 复用功能名，**不是**已证明的板级网络名。E4 的板级信号仍未知（L3）。

## 6. G83/HR 与 G83/HS

同样的 Tiger Lake-LP 拓扑、同样的 **E4 STS/GEN 与 PADCFG0 身份掩码**值；但固件
不同（8.60 vs 8.90）、DSDT OEM revision 不同（`0x20230620` vs `0x20240103`）、
OS 不同（macOS vs Linux）、事件速率不同。HS 的 `PADCFG1`/`HOSTSW_OWN`/`PAD_OWN`/
lock 值未公开；E16 未定性。相似不等于行为相同。完整对照见
[`docs/compatibility/HR-VS-HS.md`](docs/compatibility/HR-VS-HS.md)。

## 7. 上游与署名

本工作改编自 **soimy/dynabook-g83hs-acpi-fix**
（MIT，© 2026 Shen Yiming），commit
`60c2af9909e46d0d44caf79f14fbec770bb59c2f`：

- https://github.com/soimy/dynabook-g83hs-acpi-fix

上游在 G83/HS（BIOS 8.90，Linux）上证明：清除 GPP_E_4 的 `GPI_GPE_EN`
bit4 可停止 0x6F 风暴。本项目复用寄存器布局、身份掩码和“只清 bit4、读回验证”
的方法；macOS/OpenCore 实现、guard、测试和研究档案为独立完成。
见 [`UPSTREAM.md`](UPSTREAM.md) 与 [`NOTICE.md`](NOTICE.md)。

## 8. 移植原则

- 优先复用上游已验证路线，不重新发明机制。
- 用 OpenCore/Darwin 等价物替换 Linux 专属组件（configfs、systemd、
  `/dev/kmsg`、DMI guard）。
- **不要**照抄上游 `GGPE(...) == 0x6F` guard：本机可部署 C 含 #20，
  `GGPE(0x000E0004)` 返回 **0x69**。改用硬件身份 guard。
- Layer 1 保持最小：不定义 `_L6F`、不写 PCH `GPE0_EN`、不 mask E16。

## 9. 当前实现（Layer 1 + oracle）

`src/acpi/SSDT-G83HR-E4INI.dsl` → `build/SSDT-G83HR-E4INI.aml`（1071 字节）：

- `E4MK._INI` 仅在 `_OSI("Darwin")` 下执行；
- `E4G0(0x000E0004)` 依次 guard `LPCB`、`PADBAR`、`PADCFG0`、`PADCFGLOCK`、`GEN`；
- 唯一写入：32-bit RMW `GPI_GPE_EN &= ~0x10`，保留 bit16（E16）；
- 读回验证整个 dword 等于 `original & 0xFFFFFFEF`（bit4 清零，bit16 与其它位不变）；
- `E4RS` 返回结果码（`0x00` 成功，`0x02–0x12` 失败）；
- `E4R0..E4R4` 把 `E4RS` 每一位发布为 `_STA` 0x0F/0x0B（全 0x0B = 0x00）；
- 不定义 `_L6F`/`_PRW`/`_WAK`/`_PTS`，不写 PCH `GPE0_EN`，不 mask E16；
- **AML 没有任何路径写 bit4=1**；这只是写值属性，不代表写入被接受。回滚是“删 SSDT + 重启”。

研究机实测：`E4RS=0x00`、`GpeLastDispatched=110`、无 storm、30 秒唤醒通过。
见 [`evidence/phase8/`](evidence/phase8/)。

细节见 [`docs/architecture/LAYER1.md`](docs/architecture/LAYER1.md)。

## 10. 测试与单机实机执行

离线：

| 测试 | 结果 |
|---|---|
| `iasl` 20260930 编译 | 0 error / 0 warning / 6 remark |
| AML header/length/checksum/OEM ID | 通过 |
| 禁止符号（`_L6F`/`_PRW`/`_WAK`/`_PTS`/`XPRW`） | 无 |
| 禁止的 PCH GPE0 常量（`0x187D`、`0x186D` 等） | 无 |
| guard/RMW 静态检查 | 41/41 |
| 逻辑模拟（25 例，含 E16 保留、锁、写失败、bit16/其它位异常停止） | 25/25 |

实机（维护者机器，2026-11-28）：

| 测试 | 结果 |
|---|---|
| 零写 `_STA` oracle 探针 | `P8B0..4` 15/11/15/11/15；`P8C0/1` 9/10 |
| Layer 1 `_INI` + 写入 | `E4RS=0x00`；读回匹配 |
| Layer 1 启动 | `GpeLastDispatched=110`；~24 GPE/s；无 storm |
| Layer 1 30 秒唤醒 | 通过；计数正常 |
| Layer 2a（OEM `_L6F`）启动 + 67 秒唤醒 | 无 storm；0×0x6F wake GPE |
| Layer 2a 10 分钟采样（386 点） | 只有 110；~21.3 GPE/s；单点最大增量 45 |

离线检查不等于执行；实机行是单机、短窗口观察。见
`build/static-check.json`、`build/logic-sim.json` 与
[`evidence/phase8/`](evidence/phase8/)。

## 11. 尚未验证

- 长期稳定性，以及唤醒后 `GPI_GPE_EN.bit4` 是否保持（oracle 是枚举时缓存，
  不是实时读取）。
- E16 的未来行为（edge、粘滞 `STS16`、`GEN16=1`）；仍未定性。
- `_L6F`/`AL6F` 对每一种可能的 0x6F 源的行为。
- GPP_E_4/E16 的板级网络。
- 另一台 G83/HR（BIOS 8.60 或不同版本）——没有新的授权与恢复演练，结果不可迁移。

## 12. 当前可部署基线 C

OpenCore 补丁：RP03/04/05/08 `_PRW→XPRW`、`GGPE 0x6F→0x69`、`_L6F→XL6F`
（无 handler）、`-s0ixecwake`；config SHA256
`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`。
C 移除了 0x6F 派发，不是修好 pad；其代价未证明为零
（RP03/04/05/08 唤醒、TB4 热插拔、Wi-Fi/WWAN 唤醒、睡眠功耗未测）。

维护者的测试机目前运行 **Layer 2a**（Layer 1 + 恢复 OEM `_L6F`），并已
**冻结**用于日常观察。仓库不提供该 EFI/config；见
[`docs/architecture/LAYER2-LAYER3.md`](docs/architecture/LAYER2-LAYER3.md) 与
[`docs/recovery/ROLLBACK.md`](docs/recovery/ROLLBACK.md)。

## 13. 已知问题与安全限制

- **仓库不提供通用恢复介质。** 维护者机器的手机 C 是**用户确认的 F12 启动**（非机器验证）；OS 无法把它与内盘 ESP 区分，因为两者使用同一 config `469ccc87…`，且手机文件集并非逐字节相同；未测试睡眠。仓库不提供可启动 C USB。见
  [`docs/recovery/RECOVERY-MEDIA-GAP.md`](docs/recovery/RECOVERY-MEDIA-GAP.md)。
- 5.499 s 暂停（PCH `EN7=0`）意味着“计数归零”不能证明 mask 生效；因果测试必须记录
  PCH `EN7` 与 `gpe6F` flags。
- `PADCFGLOCK.bit4=0` 只说明 GEN 没被该机制锁住，**不证明可写**。
- E16（`GEN16=1`、`STS16=0`、edge、粘滞）是 armed orphan；`STS=0` 不是安全。
  不要 mask 它。
- 2026-11-28 的结果是单机、短窗口；候选不是通用已验证修复，不要这样分发。

## 14. 研究资料导航

- [`docs/INDEX.md`](docs/INDEX.md) — 按目标导航的文档索引。
- [`research/`](research/) — Phase 1–9 报告、架构、兼容性、THUNDER、raw agents、
  prompts、历史方案、失败 ASL、ERRATA、冻结记录（已脱敏）。
- [`experiments/`](experiments/) — E2/E3、E3b、E3b-2、E3b-3 数据与计划，
  以及 Phase 8 零写探针。
- [`evidence/`](evidence/) — 精选原始 CSV/JSON、macOS/GPIO 采集、时间线与 Phase 8 结果。
- [`data/`](data/) — 派生的 Linux GPE 快照/采样/时间线。
- [`tools/`](tools/) — 研究工具（含安全等级与审计状态）。
- [`exchange/`](exchange/) — 中文兄弟机型交流包。
- [`audits/`](audits/) — 独立红队与发布审计。
- [`agents/`](agents/) — 独立子代理报告。
- [`errata/`](errata/) — VOID / NOT EXECUTED / 已更正结论。
- [`PUBLICATION-MANIFEST.md`](PUBLICATION-MANIFEST.md) — 公开/未公开清单与原因。

先读 [`docs/architecture/OVERVIEW.md`](docs/architecture/OVERVIEW.md)，再读
[`RESUME-HERE.md`](RESUME-HERE.md)。Phase 9 增加了原始数据/工具与交流包，
**没有新增实机验证**。

## 15. 构建

需要 `iasl`（ACPICA 20260930）与 Python 3.9+。

```bash
./scripts/build.sh
```

输出：`build/SSDT-G83HR-E4INI.aml`、`build/disasm.dsl`、
`build/static-check.json`、`build/logic-sim.json`、`build/SHA256SUMS`。

## 16. 验证状态与回滚

2026-11-28 已在维护者的 G83/HR 上完成单机测试（Layer 1 与 Layer 2a）。
见 [`evidence/phase8/`](evidence/phase8/)。这**不授权**另一台机器。

另一台机器仍需要：

1. 双介质、可启动、哈希可验证、等价于 C 的 USB/SD，并完成演练；
2. 单独书面授权加载 SSDT；
3. `E4RS` 的读回路径（`_STA` oracle 是一种选择）；
4. 同 boot 基线、PCH `EN7` 记录、暂停检测；
5. 回滚方案与停止条件。

见 [`docs/recovery/ROLLBACK.md`](docs/recovery/ROLLBACK.md) 与
[`docs/architecture/LAYER2-LAYER3.md`](docs/architecture/LAYER2-LAYER3.md)。
**五项未齐之前，不要在另一台机器上安装候选。**

## 17. 贡献

欢迎脱敏硬件报告、独立审查、负面结果和文档修正。先读
[`CONTRIBUTING.md`](CONTRIBUTING.md) 与 [`SECURITY.md`](SECURITY.md)。
禁止提交序列号、UUID、密钥、token、完整 EFI/config 或 BIOS 二进制。

## 许可证

代码：MIT（`LICENSE`）。原创文档：CC BY 4.0（`LICENSE-DOCS.md`）。
第三方资料保留原许可证；见 `NOTICE.md`。
