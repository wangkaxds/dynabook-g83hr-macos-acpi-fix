# Dynabook G83/HR ↔ G83/HS：GPE 0x6F 技术交流包

> **版本：** 2026-11-28（Phase 9）
> **对象：** `soimy/dynabook-g83hs-acpi-fix` 维护者及跨机型/跨 OS 研究合作者
> **范围：** 只读研究、寄存器对照、Linux/macOS 实验、macOS 移植与单机实机结果
> **原则：** 默认公开、例外保留；不包含私人邮件、序列号/UUID/MAC、完整 EFI/config、BIOS/OEM 固件、完整 OEM ACPI 表。

---

## 0. 结论摘要

1. **机制相同，结论不可直接移植。** 两台机器都观测到 GPP_E_4（group 14 / pin 4 / GPIO324 / Linux pin230）是 `GPI_GPE_STS=0x14`、`GPI_GPE_EN=0x10010` 的 orphan GPIO GPE；GPP_E 不在 direct GPE 窗口，走 Intel 2-tier 共享 GPE `0x6F`。
2. **G83/HS 的 Linux GEN0 方案证明“bit4 可写、清后 6F 降为 0”**，但它是 G83/HS + BIOS 8.90 + Linux/configfs/systemd；本机是 G83/HR + 8.60 + macOS/OpenCore。`PADCFG1/HOSTSW/PAD_OWN/E16` 等兄弟未公开，不能直接移植安装器或裸 AML。
3. **本机 Phase 8 是单机、短窗口结果：** Layer 1 `E4RS=0x00`；Layer 2a（恢复 OEM `_L6F`）启动无 storm、67 秒唤醒通过、10 分钟 386 点无 burst。**但 PCH `GPE0_EN/STS` 未直接读、E16 未定性、长期睡眠未验证。**
4. **板级 net 仍未命名。** 所有候选（触摸屏 detect、指纹 FFC sideband、智能卡 detect、SATA strap、NC 等）都预测“稳定高”；没有 boardview/FFC/continuity/同 SKU 对比，无法打破观测等价类。
5. **建议合作：** 交换 8.90 ACPI 的 hash/短 excerpt、E4/E16 寄存器、PCH `0x186D/0x187D` 同 boot 值、raw `gpe6F`/dmesg、resume 后 GEN 是否重写；共同建立跨机型/跨 OS 的只读测试矩阵。

---

## 1. 机型与固件差异

| 项 | G83/HR（本机） | G83/HS（soimy） | 可继承？ |
|---|---|---|---|
| 型号 | dynabook G83/HR | dynabook G83/HS | ✘ |
| Type 1 Version | `A6G9HREAD521` | 未公开 | ✘ |
| Type 1 SKU | `PCR10N` | 未公开 | ✘ |
| 基板 DMI | `A010D/0001` A0 | `A010D/0001` | △ 共享字符串，不证明同 PCB revision/贴装 |
| BIOS / EC | 8.60（2023-07-19）/ 5.20 | 8.90 / ~5.30（推断） | ✘ |
| DSDT OEM revision | `0x20230620` | `0x20240103` | ✘ |
| CPU | i7-1165G7 | 11 代 TGL-U（具体 SKU 未公开） | △ 平台族同 |
| OS | macOS 26.x / OpenCore 1.0.8 | Linux 7.2.15 | ✘ |
| PCH GPIO | `INT34C5`，`LPCB=0xFD000000` | 同 | ✔ 控制器窗口同 |

> `A010D/0001` 是共享 DMI 字符串，不是唯一 PCB 料号。`FCRYSY2`/`FCRYSY4` 等同型号板 revision 也未证明与本机相同。

---

## 2. ACPI 关键方法与调用关系

### 2.1 `_L6F` / `AL6F`

- `_L6F`（DSDT）调用 `AL6F`（SSDT5），仅在 `CPRT==1` 时调用 `P0L6..P3L6`（SSDT2）。
- 本机 `CPRT=0`，所以 `P0L6..P3L6` 整块不执行。
- `AL6F` 只处理 `PSWP / WLWK / WWKP / PSW2`；本机这四个 `ISME=0`，执行完**不清任何 E4/E16 状态**。
- `_L6F` 没有 E4/E16 consumer；`CAGS` 只清那四个 RVP pad 的 `GPI_GPE_STS`；`ISME` 只读 `STS & GEN`。
- 没有 `_E6F`、没有第二个 0x6F handler、没有 OEM AML writer 写 `GPI_GPE_EN`。

### 2.2 `GGPE` 与 0x6F

- `GGPE(0x000E0004)` 返回 `0x6F`，但 `GGPE` 对**任何**非 direct `(group,dword)` 都返回 `0x6F`（E4、E16、GPP_C、GPP_F…）。
- 硬件 0x6F 是 Intel 2-tier master：`0x6F = 96 + 15`，`GPE0_STS[127:96].bit15`，I/O `0x186D.bit7` / `0x187D.bit7`。
- **AML 的 0x6F 是 fallback 常量，不是路由或身份证明。** 真正的路由证据是 `GPI_GPE_STS/EN.bit4` + 非 direct MISCCFG + PCH STS 0x6F。
- `GGPE 0x6F→0x69` patch 仍影响其他 `PPRW`；不要在没有逐项 trace 的情况下删除。

### 2.3 `_PRW` / RP08 / SD

- RP08 `_PRW` 在 DSDT 的后续 `Scope` 中添加，`PPRW()` 条件性返回 `GPRW(GGPE(PSW2),4)`。
- E2/E3 的 A/B/C 拔插 SD 实验：稳态 352.4/s 不变 → **SD 读卡器不是源**。
- 但 E3b-3 的日志写在 SD 上，SD 读卡器在 RP08，`_PRW` 经 `GGPE` fallback 可落到 0x6F；这是**测量混杂**，不是源。后续实验应把日志写到 tmpfs/内盘。

---

## 3. E4 / E16 / GPE 0x6F / EC 0x6E 寄存器

### 3.1 GPP_E_4（E4）

| 项 | 值 | 说明 |
|---|---|---|
| ACPI | group 14 / pin 4 | `0x090E0004` |
| 编号 | GPIO324 / Linux pin230 | Intel TGL-LP |
| `PADCFG0` | `0x00080102` | PMODE=GPIO, TXDIS=1, RXEVCFG=level, ROUTE_SCI=1, RXSTATE=1 |
| `PADCFG1` | `0x30` | INTSEL=48; 不是 pull |
| `HOSTSW_OWN` | `0x2080` | bit4=0：ACPI/firmware owns |
| `PAD_OWN` | `0` | host domain；ACPI 归属看 `HOSTSW_OWN.bit4=0` |
| `GPI_GPE_STS` | `0x14` | bit4=1（E4），bit2=1（status-only） |
| `GPI_GPE_EN` | `0x10010` | bit4=1（E4），bit16=1（E16） |
| `MISCCFG` | `0x0E0432FB` | GPE0_DW0/1/2 = 2/3/4；不含 GPP_E 的 0xC |
| `LPCB` / `PADBAR` | `0xFD000000` / `0x700` | community `0xFD6A0000` |
| `GGPE(E4)` | `0x6F` | AML fallback，不是路由 |

### 3.2 GPP_E_16（E16）

| 项 | 值 | 说明 |
|---|---|---|
| 原生名 | `ISH_GP_7` | Intel native 名，不是板级 net |
| `PADCFG0` | `0x02080100` | edge, ROUTE_SCI=1 |
| `PADCFG1` | `0x3C` | IRQ 60 |
| `HOSTSW_OWN.bit16` | 0 | ACPI owns |
| `PAD_OWN` | 0 | host domain |
| `PADCFGLOCKTX.bit16` | 1 | TX lock；GEN 锁看 PADCFGLOCK |
| `GPI_GPE_STS.bit16` | 0 | 本次 boot 未断言；sticky W1C |
| `GPI_GPE_EN.bit16` | 1 | armed but unasserted |

> **E16 是第二个潜在风暴源。** 一次 rising edge 可能锁存 `STS16`，而 `_L6F/AL6F` 没有 E16 分支。**不要 mask E16**；它也是“是否发生边沿”的判据。

### 3.3 GPE 0x6F / EC 0x6E

- `0x6F`：共享 2-tier master；PCH `GPE0_STS`/`EN` 的 dword 3 bit15（I/O `0x186D.bit7` / `0x187D.bit7`）。
- `0x6E`：EC GPE；`-s0ixecwake` 在 Deep Idle 期间 arm，正常约 21/s。
- 5.499 s 暂停：`GPI_GPE_EN.bit4=1`、`STS.bit4=1`、`PADCFG0` 不变，只有 PCH `GPE0_EN.0x6F=0` → 通道被关，不是信号停止。

---

## 4. Linux / macOS 对照实验

| 实验 | 条件 | 结果 | 结论/限制 |
|---|---|---|---|
| E2/E3 A/B/C | SystemRescue 6.18.60；SD 插入/拔出/插回，各 120 s | 稳态 352.4/s 三段一致；gpe6E ~21/s | SD 读卡器不是源；H2 排除 |
| E3 | 只读 `/dev/mem`/`/dev/port` | E4 `STS=0x14`、`GEN=0x10010`；PCH `EN[0x6F]=0` | E4 orphan；`_L6F` 不清 E4 |
| E3b-2 | GNVS/PNVA/SANV + PADCFG | `CPRT=0`；`GEI/GED=2/3/5`；`MISCCFG=0x0E0432FB` | GPP_E 非 direct |
| E3b-3 | 30 s/5 s 采样、pinctrl、指纹 | 5.499 s PCH EN=0；E16 `GEN16=1/STS16=0`；VOID 标签 | 暂停机制 M1/M2 未判定 |
| macOS Stage 0 | 2026-11-28，C 配置，只读 | `GpeLastDispatched=110`；`acpi-wake-gpe` 0×0x6F；14:20 S0ix 59 s | C 下 0x6F 不派发；`Last wake source` 含 0x6F 但可能是旧 boot |
| Phase 8 探针 | 零写 `_STA` oracle，内部 ESP | `P8B0..4=15/11/15/11/15`；`P8C0/1=9/10` | SSDT 加载、`_INI` 先于兄弟 `_STA`、非标准 `_STA` 可发布 |
| Phase 8 Layer 1 | `E4RS=0x00` | bit4 清零、整 dword 读回匹配；30 s 唤醒；无 storm | 单机；oracle 是缓存 |
| Phase 8 Layer 2a | 恢复 OEM `_L6F` | 启动 110；67 s 唤醒 110；10 分钟 386 点全 110；0×0x6F wake GPE | **0x6F 实际使能未独立确认**；E16 未定性；长期未验证 |

---

## 5. macOS 移植与实机结果

### 5.1 设计层次

| 层 | 做什么 | 状态 |
|---|---|---|
| C | `_L6F→XL6F`（无 handler）、`GGPE 0x6F→0x69`、RP03/04/05/08 `_PRW→XPRW`、`-s0ixecwake` | 保守基线；0x6F 不派发 |
| Layer 1 | Darwin-only `_INI` 清 `GPI_GPE_EN.bit4`；`E4MK` + `E4G0` + `E4R0..E4R4` oracle | 测试机执行成功 |
| Layer 2a | 只关闭 `_L6F→XL6F`，恢复 OEM `_L6F`；E4 仍 mask | 测试机无 storm；E16 风险自担 |
| Layer 2b/3 | 真 0x6F `_PRW`/wrapper/resume | 设计 only；未部署 |

### 5.2 `_STA` oracle

- `E4MK._INI`（仅 `_OSI("Darwin")`）调用 `E4G0(0x000E0004)`，结果写入 `\_SB.E4RS`。
- `E4R0..E4R4` 各发布一位：`_STA=0x0F` 表示该位=1，`0x0B` 表示 0。
- 全 11 = `E4RS=0x00` 成功；全 15 = `0xFFFF`（`_INI` 未先跑）。
- 限制：值是枚举时缓存，不是实时 MMIO 读；不能证明 resume 后 bit4 仍为 0。

### 5.3 实机结果（2026-11-28，单机）

- Layer 1：`E4RS=0x00`；`GpeLastDispatched=110`；~24 GPE/s；30 s 合盖唤醒；无 ACPI error。
- Layer 2a：启动 110；67 s 合盖唤醒；10 分钟 386 点全部 110；平均 21.3 GPE/s；单点最大增量 45；`acpi-wake-gpe` 0×0x6F。
- **未证明：** PCH `GPE0_EN/STS` 的实际 0x6F 状态、E16 未来边沿、resume 后 GEN 持久性、长期睡眠稳定性、第二台机器可移植性。

---

## 6. 未解决问题

1. E4/E16 的板级 net（L3/unknown）。
2. 5.499 s 暂停是 M1 还是 M2（需同 boot `gpe6F` flags + PCH EN + dmesg）。
3. GEN 写语义/SMM；resume 是否重写。
4. E16 是否会发生边沿；不要 mask。
5. GPE 0x6F 是否真的 enabled/silent（需 PCH `GPE0_EN/STS` 直读）。
6. C 的 wake 代价（RP03/04/05/08、TB4、Wi-Fi/WWAN、睡眠功耗）。
7. 跨机型/跨 OS 的通用修复是否可行。
8. 8.90 是否修复（无 8.90 ACPI/SPI；G83/HS 8.90 仍受影响；“升 8.90 就好”未证）。

---

## 7. 建议合作方向

1. **交换只读证据**：8.90 ACPI 表 hash/短 excerpt（不传完整表）、E4/E16 的 PADCFG0/1、STS/GEN、HOSTSW_OWN、PAD_OWN、MISCCFG、PMC `GPIO_CFG.DWx`。
2. **同 boot 对照**：PCH `0x186D/0x187D`、`gpe6F` flags、`dmesg`、resume 后 GEN 值。
3. **独立复现**：在各自机器上跑同一只读矩阵，记录是否出现 0x6F 派发/风暴。
4. **跨 OS 设计**：Linux 的 configfs/systemd 与 macOS 的 OpenCore/`_INI`/oracle 对照；明确哪些是芯片侧、哪些是 OS 侧。
5. **板级 net**：如有 boardview/FFC/continuity，优先确认 E4/E16；这是根因修复的关键。
6. **安全边界**：任何写实验单独授权、先只读、先恢复介质、先 stop condition；不 mask E16。

---

## 8. 数据/源码索引

| 路径 | 内容 |
|---|---|
| `data/gpe-snapshot.csv` | Linux GPE/fixed-event 快照（137 行） |
| `data/storm-timeline.csv` | 1 Hz storm 时间线（240 行） |
| `data/gpe-samples.csv` | gpe6F/gpe6E 初始采样 |
| `data/layer2a-gpe-sample.csv` | Phase 8 10 分钟 386 点 |
| `data/acpi-devices-layer1.csv` | Layer 1 ACPI 设备表（`_STA`/`_UID`/name） |
| `src/SSDT-G83HR-E4INI.dsl` | Layer 1 + oracle 源码 |
| `src/SSDT-G83HR-E4INI.aml` | 1071 B，`d3529f01…` |
| `src/SSDT-P8PROBE.dsl` | 零写 `_STA` 探针 |
| `register-table.csv` | 寄存器/位域表 |
| `experiment-matrix.csv` | 实验对照表 |
| `INDEX.csv` | 本包文件/哈希索引 |
| `SHA256SUMS.txt` | 校验和 |

原始/完整数据与代码在公开仓库：
<https://github.com/wangkaxds/dynabook-g83hr-macos-acpi-fix>

本包 ZIP 公开下载：
<https://github.com/wangkaxds/dynabook-g83hr-macos-acpi-fix/releases/download/research-20261128/soimy-exchange-20261128.zip>

---

## 9. 隐私、版权与安全

- 本包不含私人邮件内容、序列号、UUID、MAC、USB serial、完整 EFI/config、BIOS/OEM 固件、完整 OEM ACPI 表。
- 文档：CC BY 4.0；代码：MIT。第三方内容保留原许可证/署名；soimy 仓库以其 MIT 许可证为准。
- 所有实验均为只读或已在测试机上一次授权写入；不要在另一台机器上直接运行安装器/AML。
- 若需要某份未公开材料做验证，请描述研究需求；不要索取固件/EFI 或个人信息。

---

## 10. 不公开内容

- 完整 `config.plist`、PlatformInfo、SMBIOS/MLB/ROM、序列号/UUID/MAC。
- 完整 BIOS/updater、OEM ACPI 表（含 MSDM）、第三方 EFI/kexts/PDF。
- 私人邮件/通信内容。
- 未脱敏的 raw ioreg/SysReport/`pmset` 全量 dump。

> 本包是研究交流材料，不是通用修复，也不构成对任何机器的安装授权。
