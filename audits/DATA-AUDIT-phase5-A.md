# A — E3b-3 原始数据与实验完整性审计

> Agent A / Phase 5。只读审计：未写任何寄存器、未改 EFI/ACPI/SSDT/EC/NVRAM、未重启、未进入 Linux、
> 未创建测试 ESP、未执行任何候选修复代码。全部计算均在拷回的原始数据副本上离线完成。
>
> 审计根目录（以下相对路径均以此为基准）：
> `E3B-INVESTIGATION/phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/`
> SD 源：`<SD_VOLUME>/gpe-diag/e3b3-<BOOT_ID>-20261128T233316Z/`

## 0. 结论摘要

| # | 审计项 | 结论 | 级别 |
|---|---|---|---|
| 1 | 66 条清单、SD↔工作区副本 | **全部通过**。66/66 哈希 OK；67/67 文件 SD 与工作区逐字节相同；两侧 tree-digest 相同 | L1 |
| 2 | boot_id / 脚本 / DSDT / 时间线 | **一致**。4 个 JSON 的 boot_id、script_sha256、DSDT sha256 全部相同且与文件实测相符；uptime 与墙钟互校误差 ≤5 ms | L1 |
| 3 | 599 / 100 / 300 样本与速率 | **可复现**。基线 360.805/s（Δ10822/29.994 s）、指纹 363.297/s（Δ5448/14.996 s）；无复位、无缺样、无重复、无墙钟跳变 | L1 |
| 4 | VOID 是否被排除 | **是，但排除是人工判断**，不是数据字段。VOID 目录是人工归档（内部 `outdir` 仍指向 `fingerprint/`）；两个指纹运行统计等价，排除不改变结论 | L1 |
| 5 | “独立 10 s 复查 Δ3632” | **原始数据中不存在**。全树仅出现在 `PHASE5-BRIEF.md:23,34`。只能作为 DSH 报告上下文 | L1 |
| 6 | `usb_candidate_bound=true` | **命名假象**。来自设备级通用 `usb` 驱动；接口 `3-7:1.0` 无驱动，`lsusb -t` 为 `Driver=[none]` | L1 |
| 7 | mmap/pread/dd | **同一地址、同宽 32-bit、同小端、同一 `/dev/mem` fd 的顺序读**。是一次访问方式交叉校验，不是三个独立硬件来源；且宽度对照（8/16/32）因 devmem 缺失**未执行** | L1+L2 |
| 8 | VFAT 冒号 / 空文件 / `capture/` | 冒号文件名导致 `EINVAL`，`run/capture` 只有 usb 文件；空文件是**原始为空**（清单已用空串哈希背书）；顶层 `capture/` 是 23:41:54 的**补充采集** | L1 |
| 9 | 是否超出单次只读授权 | 单 boot、全程只读；但存在**两次** 15 s 指纹按压（授权为“可选一次”）与一次非脚本化的手工 pinctrl 采集 | L1 |

**最重要的两条新发现**（不在 brief 的既有结论中，建议 B/C 采纳）：

- **F1：PCH 5 s 窗口不是中性基线。** `gpe6F` 在 23:35:31.67 就停止推进（`sample-baseline.csv:597-600`），
  紧随其后的 PCH 窗口内 `pch_en_byte ≡ 0x62`（bit7=0，即 GPE 0x6F 的 **PCH 使能位为 0**，100/100 样本），
  而 STS bit7 恒为 1。也就是说该 GPE 在 PCH 窗口内处于**被关闭**状态，而不是“正常派发窗口”。
- **F2：正式指纹运行没有任何按压证据。** 指纹 CSV 与基线 CSV 列结构完全相同（29 列，无 marker 列）；
  `--markers` 只往 stdout 打印（脚本 1283-1289 行），不落盘。因此“300 样本按压”无原始数据可自证。

---

## 1. 级别定义

| 级别 | 含义 |
|---|---|
| **L1** | 原始观测：直接存在于原始文件中的字节/行，或对原始文件可完全复现的算术 |
| **L2** | 源/文档支持：Linux 内核源码、ACPI 规范、项目内已核文档 |
| **L3** | 机制推断：由 L1+L2 推出、但未被本次数据直接观测到的因果 |
| **L4** | 类比/未验证假设：跨机型类比、外部报告、无法用现有证据判定的猜想 |

---

## 2. 哈希与副本核对（任务 1）

### 2.1 总清单

`SHA256SUMS.txt` 共 **66** 条（第 1–66 行），覆盖 66 个文件；第 67 个文件是清单自身（不自引用）。

```
master entries        : 66
verified OK           : 66
missing               : 0
mismatched            : 0
files not in manifest : 0  (除 SHA256SUMS.txt 自身)
```

按目录分布（对 `SHA256SUMS.txt` 逐行统计）：

| 条目数 | 目录 | 说明 |
|---:|---|---|
| 6 | `./` | `boot_id.txt` `cmdline.txt` `iomem.txt` `lsblk.txt` `PIN-IDENTITY.md` `script-sha256.txt` |
| 4 | `./capture` | 补充采集（见 §11） |
| 3+1 | `./fingerprint` | 3 = 嵌套清单条目数；+1 为 `fingerprint/SHA256SUMS` 自身 |
| 3+1 | `./fingerprint-VOID-markers-not-visible` | 同上 |
| 3 | `./plan` | |
| 3 | `./run` | `e3b3.json` `e3b3.txt` `run/SHA256SUMS` |
| 39 | `./run/acpi` | 38 张表 + `acpi-tables.sha256` |
| 1 | `./run/capture` | 仅 `usb-06cb_00d4.txt` |
| 2 | `./run/samples` | baseline / pch |

### 2.2 嵌套清单

| 清单 | 条目 | 结果 |
|---|---:|---|
| `run/SHA256SUMS` | 44 | **44/44 OK**（与 `run/e3b3.json` 的 `safety.result_files_written = 44` 一致） |
| `fingerprint/SHA256SUMS` | 3 | **3/3 OK** |
| `fingerprint-VOID-markers-not-visible/SHA256SUMS` | 3 | **3/3 OK** |
| `plan/SHA256SUMS` | 2 | **2/2 OK** |
| `run/acpi/acpi-tables.sha256` | 38 | **30 OK + 8 路径不可解析**（见下） |

`run/acpi/acpi-tables.sha256` 的 8 条 `dynamic/SSDT12 … dynamic/SSDT19` 在本目录不存在对应子目录；
实际文件名是 `dynamic_SSDT12 … dynamic_SSDT19`。**哈希值逐条相同**：

```
清单   dc100702…  dynamic/SSDT12      文件  dc100702…  dynamic_SSDT12
清单   aac6db87…  dynamic/SSDT13      文件  aac6db87…  dynamic_SSDT13
…（8/8 全部相同）
```

→ 数据完好，只是内层清单保留了采集时的 `dynamic/` 路径约定，而落盘时被扁平化。**不是数据损坏**。
外层 `run/SHA256SUMS` 用的是扁平名，可正常校验。

### 2.3 SD 与工作区副本

| 项 | SD | 工作区 |
|---|---:|---:|
| 文件数 | 67 | 67 |
| 仅一侧存在 | 0 | 0 |
| 内容不同 | 0 | 0 |
| 逐字节相同 | **67** | **67** |
| tree-digest（`sha256(排序后的 "hash  ./path" 行)`) | `ce2aba632713284d80e3a2584288b3ca7b207f0d92558bab7bd51e3fe3c23716` | `ce2aba632713284d80e3a2584288b3ca7b207f0d92558bab7bd51e3fe3c23716` |

未重新生成任何原始数据的哈希；以上为对现有文件重算后与既有清单逐一比对。

### 2.4 关键单项哈希

| 文件 | SHA256 | 来源 |
|---|---|---|
| `run/acpi/DSDT` | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` | 实测 = 清单 `SHA256SUMS.txt:27` = `run/e3b3.txt:2-3` 的 `sha256`/`expected` |
| 探针脚本 | `faf81fd751c02ad791efadce3c4a9c0107153398bd50b97d9b1f4bbf08c49d01` | 实测（`<SD_VOLUME>/gpe-diag/e3b3_readonly_probe.py`）= `script-sha256.txt` = 4 个 JSON 的 `provenance.script_sha256` |
| `run/e3b3.json` | `a5084aa03cdf912819e3aee5e913723ac0bd93397f70330204dbe1aa069214dc` | `SHA256SUMS.txt:61` |
| `run/e3b3.txt` | `6d2d752bf2251d39800d2f8388ed268c7b508bb45d92694e528991e0d5469789` | `SHA256SUMS.txt:62` |
| `sample-baseline.csv` | `f024a8e3f4f94b8a6f04e0587bcab58945aaa27a777fd6c07a1912e3434b09f7` | `SHA256SUMS.txt:63` |
| `sample-pch.csv` | `7a5bcf9bd49b23fb4e3dc45ce2893ec89428818be36e4cdd579fd071fabead87` | `SHA256SUMS.txt:64` |
| `fingerprint/sample-fingerprint.csv` | `4059d53127cea1e0013255efa84abd97c1d522d8a3c9d597a9180d9bb2c5b345` | `SHA256SUMS.txt:9` |
| VOID 同名文件 | `2fcdfbeb6c8e9ecbcdd582801fc4d294d2a210e9ff0d76cc80eceb584719c13f` | `SHA256SUMS.txt:13` |
| `capture/pins-E4-E16-neighborhood.txt` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`（空串哈希） | `SHA256SUMS.txt:5`，文件 0 字节 |

DSDT 头部实测（`run/acpi/DSDT` 偏移 0x00–0x2F）：签名 `DSDT`、长度 `0x00072029`=466985、
OEM ID `TOSHIBA`、OEM Table ID `A010D`。与 `run/e3b3.txt:1` 的来源路径一致。

---

## 3. 身份与时间线（任务 2）

### 3.1 身份三元组

4 个 JSON（`plan/`、`run/`、VOID、`fingerprint/`）的以下字段**完全一致**：

| 字段 | 值 |
|---|---|
| `boot_id` | `<BOOT_ID>`（= `boot_id.txt`） |
| `provenance.script_sha256` | `faf81fd7…c49d01` |
| `dsdt.sha256` = `dsdt.expected` | `b97a49fa…b44c` |
| `cmdline` | `BOOT_IMAGE=… archisolabel=RESCUE1303 iomem=relaxed`（含 `iomem=relaxed`，符合 `STAGE2-LINUX-HANDOFF.md:28`） |

`identity.dmi`（`run/e3b3.json`）与 `run/e3b3.txt:29` 一致：Dynabook G83/HR、`A6G9HREAD521`、
board `A010D/0001`、BIOS `Version 8.60` / `07/19/2023`。

### 3.2 阶段时间线

墙钟为 UTC；`uptime` 取自各 JSON 的 `identity.uptime`（秒）。

| 阶段 | 墙钟 | uptime | 产物 | 证据 |
|---|---|---:|---|---|
| plan-only | 23:33:54.680 | — | `plan/` 3 文件 | `plan/e3b3-plan.json` `timestamp_utc`；`plan/e3b3-plan.txt` 末行 “plan-only: no /dev/mem or /dev/port opened” |
| main run | 23:35:00.881 | 541.52 | `run/` 44 文件 | `run/e3b3.json` `timestamp_utc`/`identity.uptime` |
| baseline 采样 | 23:35:01.829 → 23:35:31.822 | — | `sample-baseline.csv` | 首/末行 `wall_utc` |
| PCH 采样 | 23:35:32.199 → 23:35:37.171 | — | `sample-pch.csv` | 首/末行 `wall_utc` |
| run 收尾 | 23:35:36 | — | `run/SHA256SUMS`、`run/e3b3.json/txt` | 文件 mtime |
| 手工采集批次 | 23:41:54 | — | 根级 5 文件 + `capture/` 4 文件 | 文件 mtime（FAT32，2 s 分辨率） |
| `PIN-IDENTITY.md` | 23:45:58 | — | 派生文档 | mtime |
| VOID 指纹 | 23:53:07.946 | 1628.59 | 后归档为 `fingerprint-VOID-…/` | VOID JSON `timestamp_utc`/`identity.uptime` |
| 正式指纹 | 23:56:47.632 | 1848.28 | `fingerprint/` | `fingerprint/e3b3.json:…` |
| 主清单 | 23:58:04 | — | `SHA256SUMS.txt` | mtime |

### 3.3 墙钟 ↔ 单调钟互校

```
run  → VOID  : 23:35:00.881 + (1628.59 − 541.52) = 23:53:07.951   实测 23:53:07.946   差 5 ms
VOID → 正式  : 23:53:07.946 + (1848.28 − 1628.59) = 23:56:47.636   实测 23:56:47.632   差 4 ms
```

→ 全程墙钟单调，无跳变；4 个阶段属于**同一个 boot**。

### 3.4 DSDT 与地址自洽

- FACP 实测（`run/acpi/FACP`）：`GPE0_BLK`（u32 @0x50）= `0x1860`；`GPE0_BLK_LEN`（u8 @0x5C）= `0x20`；
  `GPE1_BLK_LEN`（u8 @0x5D）= `0`。
  → GPE0 STS 区 `0x1860–0x186F`、EN 区 `0x1870–0x187F`。GPE `0x6F` = 字节 `0x0D` 位 7 →
  **STS `0x186D` bit7、EN `0x187D` bit7**，与脚本常量 `PCH_GPE0_STS_6F`/`PCH_GPE0_EN_6F`（脚本 95-96 行）一致。**L1**
- `iomem.txt:43` `fd6a0000-fd6affff : INT34C5:00`；DSDT `_CRS` 声明的 4 个 `Memory32Fixed`
  （`LPCB+0x6E0000/6D0000/6A0000/690000`）见 `01-EVIDENCE-INVENTORY.md:184`。目标地址均落在 `0xFD6A0000–0xFD6AFFFF` 内。**L1+L2**
- PADCFG 地址推导可自洽复算：`PADBAR`（`0xFD6A000C`）= `0x700`；`0xFD6A0AB0 − 0xFD6A0700 = 0x3B0 = 59×0x10`
  → 社区内 padno = 59；Linux `intel_get_padcfg()` 用 `pad_regs + pin_local × 4 × nregs`
  （`pinctrl-intel.c`，`nregs=4` → 步长 16）。**L1+L2**
  独立旁证：debugfs 对同一 pin 打印 `pin 230 (SATA_DEVSLP_0) 324:INT34C5:00 GPIO 0x00080102 0x00000030`
  （`capture/pinctrl-INT34C5-00-pins.txt:232`），与脚本在 `0xFD6A0AB0/AB4` 读到的 `0x00080102/0x00000030`
  完全相同 → **E4 PADCFG0 地址得到驱动自身视角的独立印证**。**L1**
- `PADCFG0` 位定义与主线内核逐位一致（`drivers/pinctrl/intel/pinctrl-intel.c`）：
  `GPIORXSTATE=BIT(1)`、`GPIOTXSTATE=BIT(0)`、`GPIOTXDIS=BIT(8)`、`GPIORXDIS=BIT(9)`、
  `GPIROUTNMI=BIT(17)`、`GPIROUTSMI=BIT(18)`、`GPIROUTSCI=BIT(19)`、`GPIROUTIOXAPIC=BIT(20)`、
  `RXEVCFG=GENMASK(26,25)`。脚本 `decode_padcfg0()`（450-471 行）与之逐项相同
  → **“RX=1” 解的是 bit1，方向正确**。**L1+L2**

---

## 4. 数据索引

| 文件 | 大小 | 内容 | 可用于 |
|---|---:|---|---|
| `run/e3b3.json` | 213178 | 主运行完整结构（5761 行，缩进 JSON） | 寄存器快照、方法对照、USB/ACPI 枚举 |
| `run/e3b3.txt` | 8799 | 人读摘要（75 行） | 快速引用；注意其 `interpretation` 是脚本内嵌结论，非原始观测 |
| `run/samples/sample-baseline.csv` | 73607 | 600 行 = 1 表头 + **599** 样本 | 基线速率/翻转/计数器 |
| `run/samples/sample-pch.csv` | 12583 | 101 行 = 1 表头 + **100** 样本 | PCH GPE0 直读 |
| `fingerprint/samples/sample-fingerprint.csv` | 37765 | 301 行 = 1 表头 + **300** 样本 | 正式指纹 |
| `fingerprint-VOID…/samples/sample-fingerprint.csv` | 37764 | 301 行 = **300** 样本 | VOID 指纹 |
| `run/capture/usb-06cb_00d4.txt` | 2390 | `lsusb -v -d 06cb:00d4` 全文 | USB 描述符 |
| `run/acpi/*` | 38 表 | ACPI 表原文 + `acpi-tables.sha256` | DSDT/FACP 复算 |
| `capture/*` | 4 文件 | 23:41:54 手工 pinctrl/debugfs 采集 | **补充**，非 run 产物 |
| `plan/*` | 3 文件 | plan-only 门禁输出 | 证明 plan 阶段未开 `/dev/mem` |
| `PIN-IDENTITY.md` | 2089 | 派生身份表 | 二手文档，含 1 处事实错误（见 Q3） |

CSV 列（29 列，四个 CSV 完全相同）：
`t, phase, wall_utc, rx, tx, pmode, rxevcfg, rxinv, rxdis, txdis, sts4, gen4, hostsw4, padown2,
padcfg0, padcfg1, sts, en, hostsw, padown, gpe6F, gpe6E, sci,
pch_sts_6f, pch_en_6f, pch_sts_byte, pch_en_byte, pch_error, error`
`run/samples/sample-baseline.csv:1`

---

## 5. 独立复算（任务 3）

以下全部由 CSV 重算，不依赖脚本的 `summary`。

### 5.1 算术定义

```
span   = t[last] − t[0]
rate   = (counter[last] − counter[0]) / span
dt[i]  = t[i] − t[i−1]
drift  = (wall[last] − wall[0]) − (t[last] − t[0])
```

### 5.2 基线（`sample-baseline.csv`，行 2–600）

| 量 | 实测 | 脚本声明 | 一致 |
|---|---|---|---|
| 样本数 | 599 | 599 | ✓ |
| span | 29.994 s（非 30.000） | — | — |
| `dt` 均值 / 中位 / 最小 / 最大 / 标准差 | 0.050157 / 0.050 / 0.050 / 0.051 / 0.000364 | 0.05 标称 | ✓ |
| 墙钟漂移 | −0.000477 s | — | ✓ |
| `gpe6F` | 166405 → 177227，Δ10822，**360.805/s** | `run/e3b3.txt:63` 360.805 | ✓ |
| `gpe6E` | 15655 → 16280，Δ625，**20.838/s** | 摘要未给 | 新增 |
| `sci` | 181680 → 193106，Δ11426，**380.943/s** | 摘要未给 | 新增 |
| `rx` / `sts4` / `gen4` | 1 / 1 / 1，各 599/599 | 599/599 | ✓ |
| `pmode` | 0，599/599 | — | ✓ |
| 计数器回落 | **无** | `sts_falls=0` | ✓ |
| 缺样、重复 `t`、`dt>1.5×标称` | **无** | — | ✓ |
| `error` 非空行 | 0 | `valid=599` | ✓ |

`gpe6F` 每 50 ms 增量分布：min 0、max 19、p5 17、p95 19、均值 18.097（= 361.9/s 瞬时）。
零增量只出现在末尾 3 步（`596,597,598` 索引 / 行 598–600）。

### 5.3 PCH（`sample-pch.csv`，行 2–101）

| 量 | 实测 |
|---|---|
| 样本数 / span | 100 / **4.972 s**（非 5.000） |
| `gpe6F` | 177227 → 177227，**Δ0**，99/99 步为 0 |
| `gpe6E` | 16301 → 16406，Δ105，**21.118/s** |
| `sci` | 193127 → 193232，Δ105，**21.118/s** |
| `pch_sts_byte` | **恒 128 = 0x80** |
| `pch_en_byte` | **恒 98 = 0x62** |
| `pch_sts_6f` / `pch_en_6f` | 恒 1 / 恒 0 |
| 社区 `sts` / `en` | 恒 0x14 / 0x10010 → `sts4=1`、`gen4=1` |
| `pch_error` | 全空 |

复算：`105 / 4.972 = 21.118/s`，与 brief“`gpe6E` ~21/s”一致。
**`sci` 增量与 `gpe6E` 增量逐样本相等（99/99），即该 5 s 内全部 SCI 都来自 0x6E，0x6F 贡献 0。** **L1**

### 5.4 指纹（正式 / VOID，各 300 样本）

| 量 | 正式 `fingerprint/` | VOID |
|---|---|---|
| span | 14.996 s | 14.997 s |
| `gpe6F` | 556625 → 562073，Δ5448，**363.297/s** | 502572 → 508016，Δ5444，**363.006/s** |
| `gpe6E` | Δ313，20.872/s | Δ312，20.804/s |
| `sci` | Δ5751，383.502/s | Δ5747，383.210/s |
| `rx`/`sts4`/`gen4` | 1/1/1，300/300 | 1/1/1，300/300 |
| `pmode` | 0，300/300 | 0，300/300 |
| 回落 / 缺样 / 重复 | 无 | 无 |

两者 `gpe6F` 每步增量分布几乎重合（均值 18.221 vs 18.207；众数均为 18）。
→ **排除 VOID 不会改变任何统计结论**（见 §7）。

### 5.5 采样数为什么是 599 / 100 / 300 而不是 600 / 101 / 301

采样循环为 `while True: t = monotonic()−t0; if t > seconds: break`，并用
`sleep_for = interval − (monotonic()−t0−t)` 补偿（脚本 1278-1341 行）。实测 `dt` 均值略大于 0.05
（0.050157），30 s 内累计漂移约 94 ms，故第 600 个样本落在 `t≈30.04 > 30` 被丢弃。
**这是循环语义的正常结果，不是丢样。** 速率用实际 span 计算，因此不受影响。

### 5.6 跨阶段连续性（揭示 F1）

| 区间 | 间隔 | `gpe6F` 增量 | 隐含均值 |
|---|---:|---:|---:|
| baseline 末 → PCH 首 | 0.377 s | **0** | **0/s** |
| PCH 末 → VOID 首 | 1050.781 s | 325345 | 309.6/s |
| VOID 末 → 正式首 | 204.689 s | 48609 | 237.5/s |

按 360.8/s 外推，1050.781 s 应有 379,128 次，实测少 53,783 次（≈149 s 的“停摆”）；
204.689 s 应有 73,853 次，实测少 25,244 次（≈70 s 的“停摆”）。
→ **风暴不是全程恒定的 360/s**；“整段 ~360/s”是错误表述。**L1**

### 5.7 风暴停止的精确时刻（F1 的核心）

`sample-baseline.csv` 末尾：

```
行 597  29.843  23:35:31.671654  gpe6F=177227  Δ=13   （前一间隔 177214→177227）
行 598  29.893  23:35:31.721878  gpe6F=177227  Δ=0
行 599  29.943  23:35:31.772101  gpe6F=177227  Δ=0
行 600  29.994  23:35:31.822300  gpe6F=177227  Δ=0
```

即最后一次推进结束于 **23:35:31.671**，此后 `gpe6F` 恒为 177227，直到 PCH 采样结束
（`sample-pch.csv:101`，23:35:37.171）。同一时刻 `sci` 也同步停住（193106 不变）。

结合 PCH 窗口 `pch_en_byte ≡ 0x62`（bit7=0）：**GPE 0x6F 在该时段被关闭（EN=0），而 STS bit7 仍为 1。**
脚本自身在 `run/e3b3.txt:68` 写的 “consistent with the ACPICA dispatch window” 属于**未经验证的解读**：
一个持续 ≥5 s 的 EN=0 是状态，不是派发窗口的瞬时现象。**L1（观测）+ L2（EN 语义）+ L3（谁关闭了它尚未确定）**

> 机制候选（L3，未验证）：ACPICA 在 GPE 无 handler / 风暴抑制时会把 EN 清 0；也可能是某驱动
> 主动 disable。`run/e3b3.json:4421` 的过滤 dmesg（14 行，含 `int34c`/`gpio`/`gpe` 关键字过滤）
> 中**没有任何 GPE/storm 文本**；指纹阶段的 JSON 不含 `dmesg_filtered` 字段，无法补证。
> 因此“内核打了日志”这一条不成立，也不能据此反推是谁关的。

---

## 6. 门槛与安全性核对

- `/dev/mem` 与 `/dev/port` 均 `os.open(..., os.O_RDONLY)`（脚本 367、429 行）；mmap 为
  `PROT_READ`（脚本 391-397 行）。全脚本 grep `pwrite|os.write|writel|outb|O_RDWR|O_WRONLY|PROT_WRITE|ioctl|setpci` 无命中；
  唯一的写路径是 `write_text_file/write_binary_file`（207-218 行）写 `--outdir` 下的结果文件。**L1**
- 4 个 JSON 的 `safety` 均为 `devmem_open=O_RDONLY, mmap_prot=PROT_READ, devport_open=O_RDONLY,
  hardware_writes=0`。**L1**
- `plan/e3b3.txt` 末行 “plan-only: no /dev/mem or /dev/port opened”，与 handoff §2.5 的“plan 阶段不得开 /dev/mem”一致。**L1**
- 6 个靶地址的 `check.ok=true` 且 `why=INT34C5:00 [0xfd6a0000-0xfd6affff]`（`run/e3b3.txt:7-21`）。
- `all_ones_registers=[]`、`all_ones_target=false` → 未读到 0xFFFFFFFF 的“设备不存在”特征（`run/e3b3.txt:50,60`）。
- `busybox devmem` **不可用**：`rc=127, out="devmem: applet not found"`，6 个地址全部如此
  （`run/e3b3.txt:42-47`；`run/e3b3.json` `methods.*.methods.devmem`）。
  → brief §2 “manual `0xFFFFFFFF` command still unknown” 在本 run 中**没有任何 devmem 读数支撑**；
  本次运行的 devmem 通道整体缺失。**L1**

---

## 7. VOID 是否被排除（任务 4）

### 7.1 事实

- `fingerprint-VOID-markers-not-visible/e3b3.json:7` 的 `outdir` 是
  `…/e3b3-<BOOT_ID>-…/fingerprint`，**不是** VOID 目录；`safety.files_written` 也全部指向 `fingerprint/…`。
- VOID 目录 mtime `23:53:06`，VOID 运行 `23:53:07.946`，正式运行 `23:56:47.632`。
- 两个目录各有独立 `SHA256SUMS`，均 3/3 校验通过；主清单 `SHA256SUMS.txt:11-14` 也覆盖 VOID。
- **两个 JSON 都没有 `void`/`valid`/`excluded` 字段**，`conclusion` 都是 `"ok"`。

### 7.2 判定

1. VOID 目录是**人工归档**：脚本先写入 `fingerprint/`，操作者判定无效后另行复制/改名保存，
   随后正式运行再次写入 `fingerprint/` 并覆盖。因此“VOID”只是目录名与 brief 中的叙述，**不是机器状态**。
   **L1**
2. 排除**确实发生了**（brief §1 明确 “must not be used as a formal result”），但排除理由是
   “markers not visible”——这是操作者对 stdout 标记的观察，不是 CSV 里的字段。
3. **排除不改变结论**：两个运行的统计几乎相同（363.297 vs 363.006/s；两者 RX/STS/GEN 全 1、零变化）。
   所以“用正式运行、弃 VOID”不会造成结果挑选偏差。**L1**
4. 但反过来也一样：**保留 VOID 也不能让结论更强**。两次运行都是“无变化”。真正的解释力缺口在 §8。

### 7.3 清单层面

`fingerprint/SHA256SUMS`（3 条）与 VOID 的同名清单（3 条）哈希互不相同（同名文件内容不同），
说明它们是两次独立采集，未被互相覆盖污染。主清单里两组都收录，且都能校验 → 归档完整。**L1**

---

## 8. “独立 10 s 复查 Δ3632”（任务 5）

### 8.1 检索结果

对整棵 `E3B-INVESTIGATION` 做全文检索 `3632`：仅 4 行命中（其中 2 行是同一份 pmset 文本的两份副本），且都不是原始数据——

```
phase5/PHASE5-BRIEF.md:23   （“not present as a raw file”）
phase5/PHASE5-BRIEF.md:34   （“later 10 s recheck gpe6F delta 3632”）
phase3/macos-pmset-wakes.txt:18 / sources/…:352   （pmset 的 deltaSecs=3632，无关巧合）
```

在 `phase5/raw-data/**` 内检索 `3632`：唯一命中是 `sample-baseline.csv:546` 的
`gpe6F=176301` 中出现子串，**不是**一个 delta。

SD 卡 `gpe-diag/` 下 `grep -ril recheck` 仅命中 `01-EVIDENCE-INVENTORY.md`（那是阶段 4 的报告副本，
不是原始数据）。`e3b3-…/` 目录内没有第二个 `samples/`、没有 `recheck*.csv`、没有 10 s 采样文件。

**结论：该 10 s 复查没有原始文件。** **L1**

### 8.2 只能作为 DSH 报告上下文

按 brief §1 与 §3.12 的要求，须标注为 **DSH-report context，非 raw evidence**，且：
- 不得进入证据表；
- 不得用于计算任何速率或作为“风暴可复现”的独立证据；
- 若引用，必须写明“来源为 DSH 报告转述，无 raw 文件”。

### 8.3 一个数值一致性观察（L3）

`3632 / 10 s = 363.2/s`，与**指纹阶段**的 363.297/s 吻合，而与基线 360.805/s 不吻合。
若该复查真存在，它更可能发生在指纹阶段附近（23:53–23:57），而不是紧随 PCH 窗口——
因为 PCH 窗口结束时 `gpe6F` 冻结在 177227（§5.7），紧接着的 10 s 不可能产生 3632 次增量。
这与 brief 把“10 s recheck”放在 PCH 小节后面的叙述顺序**不吻合**，引用时需注意。**L3**

---

## 9. `usb_candidate_bound=true` 审计（任务 6）

### 9.1 计算逻辑

脚本 779 行：

```python
"usb_candidate_bound": any(d.get("driver") for d in usb_candidates),
```

判定条件是“候选设备字典里 `driver` 非空”，**不区分设备级驱动与接口级功能驱动**。

### 9.2 原始证据

| 证据 | 位置 | 值 |
|---|---|---|
| 候选设备 | `run/e3b3.json:4424-4441` | `path=/sys/bus/usb/devices/3-7`，`06cb:00d4`，`bDeviceClass=ff` |
| 设备级驱动 | `run/e3b3.json:4439` | **`"driver": "usb"`** |
| 接口 0 | `run/e3b3.json:1216-1220` | `3-7:1.0`，`bInterfaceClass=ff`，`bInterfaceSubClass=00`，**`"driver": null`** |
| `lsusb -t` | `run/e3b3.json:943` | `\|__ Port 007: Dev 005, If 0, Class=Vendor Specific Class, Driver=[none], 12M` |
| 描述符 | `run/capture/usb-06cb_00d4.txt` | `Bus 003 Device 005: ID 06cb:00d4`；1 个接口；3 个端点（2 Bulk + 1 Interrupt）；`bmAttributes 0xa0 (Bus Powered) Remote Wakeup` |

### 9.3 判定

1. `driver="usb"` 是 **USB 核心的设备级驱动**（`usbcore` 给每个枚举成功的 USB 设备挂的 `usb` 驱动），
   与指纹功能无关。**L1**
2. 接口 `3-7:1.0` 的 `driver=null`，`lsusb -t` 显示 `Driver=[none]` → **没有任何指纹功能驱动绑定**。**L1**
3. 因此 `usb_candidate_bound=true` 只能读作“候选设备已被 USB 核心枚举”，**不能**读作
   “指纹驱动已绑定/可用”。brief §3.3 的要求成立且有必要。**L1+L2**
4. **“WBDI” 是推断，不是描述符事实**：接口类是 `FF/00/00`（Vendor Specific），
   描述符里没有任何 WBDI 标识。WBDI 是 Windows 生物识别驱动模型的名字。**L1+L2**
5. `Remote Wakeup`（`bmAttributes` bit5）是**配置级能力声明**，不能推出 E4 参与唤醒（brief §3.7）。**L1**

> 附带：设备路径 `3-7`（Port 007，Dev 005）与 `lsusb` 的 “Bus 003 Device 005” 一致；
> `run/e3b3.json:4424` 的 `devnum=5`、`busnum=3` 与之吻合。

---

## 10. mmap / pread / dd 的实际含义（任务 7）

### 10.1 同地址、同宽、同字节序

脚本 `method_compare()`（930-1003 行）对 6 个标签各做 4 种读：

| 方法 | 实现 | 宽度 | 字节序 | 设备 |
|---|---|---|---|---|
| `mmap` | `mmap(fd, 0x1000, MAP_SHARED, PROT_READ, offset=page)`，切片 4 字节 → `u32` | 32-bit | `<I` 小端 | `/dev/mem`（同一 fd） |
| `pread` | `os.pread(fd, 4, addr)` → `u32` | 32-bit | `<I` 小端 | 同上 |
| `devmem` | `busybox devmem <addr> 32` | 32-bit | 由 busybox 决定 | 未执行（rc=127） |
| `dd` | `dd if=/dev/mem bs=4 count=1 skip=addr//4` → `u32` | 32-bit | `<I` 小端 | `/dev/mem`（新进程） |

`u32()` = `struct.unpack("<I", b)[0]`（脚本 163-164 行）。
`skip=addr//4` + `bs=4` 等价于字节偏移 `addr`（要求 4 字节对齐；本 run 全部满足）。

### 10.2 读数

`run/e3b3.txt:42-47`（= `run/e3b3.json` `methods`）：

```
target_padcfg0      @0xfd6a0ab0: mmap 524546  pread 524546  devmem rc=127  dd 524546
neighbor_e0_padcfg0 @0xfd6a0a70: 67109376 / 67109376 / rc=127 / 67109376
target_sts          @0xfd6a014c: 20 / 20 / rc=127 / 20
target_en           @0xfd6a016c: 65552 / 65552 / rc=127 / 65552
padbar              @0xfd6a000c: 1792 / 1792 / rc=127 / 1792
misccfg             @0xfd6a0010: 235156219 / 235156219 / rc=127 / 235156219
```

### 10.3 判定

1. 三种成功方法**读同一地址、同宽（4 B）、同小端**，且都经由 `/dev/mem` → `ioremap` → 同一 MMIO 读。
   这是**一次访问方式交叉校验**（用户态路径不同：mmap 页映射 / pread / 子进程 dd），
   **不是三个独立硬件来源**。**L1+L2**
2. 它证明的是：该地址在 ~ms 窗口内值稳定，且三种用户态读法未被 libc/工具链差异扭曲。
   它**不能**证明该寄存器语义、也不能排除内核缓存或平台固件在更长时间尺度上的介入。**L2**
3. **宽度对照没有做**：`width_controls_target_padcfg0` 的 8/16/32 三个条目**全部**是
   `rc=127, value=None, "devmem: applet not found"`（`run/e3b3.json` `methods.width_controls_target_padcfg0`）。
   因此“32 位读宽度正确”**没有**被独立宽度读验证，只能靠“值与 debugfs 的 32 位打印一致”间接支持。**L1**
4. `neighbor_e0_padcfg0 = 0x04000200` 是一个有效值（非 0xFFFFFFFF），说明地址落在真实寄存器区而非空洞。**L1**

---

## 11. VFAT 冒号、空文件、顶层 `capture/`（任务 8）

### 11.1 VFAT 冒号失败

- SD 卷实测为 **MS-DOS FAT32**（`mount` → `msdos`；`diskutil` → `Windows_FAT_32`）。**L1**
- 脚本 `capture_gpio()`（795 行起；失败写在第 813 行）
  `write_text_file(os.path.join(capdir, "pinctrl-%s-%s.txt" % (name, fname)), txt)`，
  `name` 是 debugfs 目录名 `INT34C5:00`，含冒号 → VFAT 非法字符。
- 首个写 `pinctrl-INT34C5:00-pins.txt` 即抛错，与 JSON 记录完全一致：
  `run/e3b3.txt:38` `GPIO capture failed: [Errno 22] Invalid argument: '…/run/capture/pinctrl-INT34C5:00-pins.txt'`；
  `run/e3b3.json` `gpio.error` 同文。**L1**
- 因为 `fname` 顺序是 `pins → pinmux-pins → pinconf-pins → gpio-ranges`，异常在**第一次写**就抛出，
  `capture_gpio()` 后续的 `debug-gpio.txt`/`gpioinfo.txt`/`interrupts-filtered.txt`/`dmesg-filtered.txt`
  **一个都没有写**。这解释了 `run/capture/` 只有 `usb-06cb_00d4.txt`：该文件由指纹枚举阶段先写
  （执行顺序见 `run/e3b3.txt:34` “Capturing fingerprint enumeration” → `:37` “Capturing GPIO/pinctrl”）。**L1**
- `gpio.runtime_status = "unsupported"`、`gpioinfo`/`devmem` 路径为 `null`（`run/e3b3.txt:25,39`）。

### 11.2 空文件

- `capture/pins-E4-E16-neighborhood.txt` = **0 字节**。
- 主清单第 5 行为 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`，
  正是空串的 SHA256。
→ **该文件在生成清单时就是空的**，拷贝没有出错；但它是**零信息文件**，不得作为任何结论的依据。**L1**
- 该文件名不在脚本中（全脚本检索 `neighborhood` 无命中），说明它不是脚本产物。

### 11.3 顶层 `capture/` 的性质

| 判据 | 观察 |
|---|---|
| mtime | **23:41:54**，晚于 run 结束（23:35:36）6 分 18 秒，早于 VOID（23:53:07） |
| 命名 | `pinctrl-INT34C5-00-pins.txt`（**冒号→短横**）、`debugfs-gpio.txt`（脚本写的是 `debug-gpio.txt`） |
| 归属 | **不在** `run/SHA256SUMS`（44 条）内；仅在主清单 `SHA256SUMS.txt:2-5` |
| 内容 | 真实 debugfs 输出：`registered pins: 277`；`pin 230 … GPIO 0x00080102 0x00000030 … [LOCKED tx, ACPI]` |

→ **性质：补充采集（supplementary），不是本次 run 的原始 capture。** **L1**

但它是**有价值的旁证**：23:41:54 手工读到的 pin 230 / pin 242 的 PADCFG0/1 与 23:35 的 run 完全一致
（`0x00080102/0x30`、`0x02080100/0x3C`），说明 E4/E16 的配置在 6 分钟内稳定。**L1**

### 11.4 `pinctrl-INT34C5-00-pins.txt` 的两条关键行（供 C/D 引用）

```
:232  pin 230 (SATA_DEVSLP_0) 324:INT34C5:00 GPIO 0x00080102 0x00000030 0x00000000 [LOCKED tx, ACPI]
:244  pin 242 (ISH_GP_7)      336:INT34C5:00 GPIO 0x02080100 0x0000003c 0x00000000 [LOCKED tx, ACPI]
```

`pinmux-pins.txt`：

```
:233  pin 230 (SATA_DEVSLP_0): (MUX UNCLAIMED) (GPIO UNCLAIMED)
:245  pin 242 (ISH_GP_7): (MUX UNCLAIMED) (GPIO UNCLAIMED)
```

注意 `SATA_DEVSLP_0` / `ISH_GP_7` 是 **Intel 原生复用功能名**（pinctrl 侧字符串），
不是板级网络名——brief §3.1/§3.2 的更正成立。**L1+L2**

---

## 12. 是否超出“单次只读”授权（任务 9）

授权文本：`phase4/STAGE2-LINUX-HANDOFF.md:3` “**one** consolidated read-only Linux experiment”；
`:33` 主运行 `--seconds 30 --pch-seconds 5`；`:34-35` “**Optional 15 s** fingerprint press … not required”。

实际发生（同一 boot，全程只读）：

| 项 | 授权 | 实际 | 判定 |
|---|---|---|---|
| boot 次数 | 1 | 1（boot_id 全局唯一） | ✅ |
| plan-only | 1 | 1 | ✅ |
| 主运行 30 s + 5 s | 1 | 1（29.994 s + 4.972 s） | ✅ |
| 指纹按压 | 可选 **1 次** ×15 s | **2 次** ×15 s（VOID + 正式，共 30 s） | ⚠ 超出字面授权 |
| 手工 pinctrl/debugfs 采集 | 未列出 | 1 批（23:41:54，4 文件） | ⚠ 非脚本化附加 |
| 写硬件 | 禁止 | 0（`hardware_writes=0`，无写路径） | ✅ |
| 改配置/EFI/EC/NVRAM | 禁止 | 无证据 | ✅ |

**结论**：没有超出“一个 boot、只读”的实质边界；但**超出了“一次主运行 + 可选一次 15 s 按压”的字面协议**——
多了一次 15 s 按压和一批手工采集。二者都不改变硬件状态，但使“单次实验”的可复现叙述变复杂。**L1**

补充：`00-EXECUTIVE-SUMMARY.md:132` 曾出现 “4×10 s interaction” 的表述，与 STAGE2 handoff 的
“optional 15 s” 不一致；以 handoff 为准，且实际做的是 2×15 s。存在文档间口径不一致。**L1**

---

## 13. 质量与偏差清单

按影响排序。每条给出级别、证据、影响面。

| ID | 问题 | 级别 | 证据 | 影响 |
|---|---|---|---|---|
| **Q1** | **指纹运行无按压证据**：CSV 29 列无 marker 列；`--markers` 只 print 到 stdout（脚本 1283-1289）；JSON 不记录 argv/marker 时间 | L1 | 四个 CSV 表头相同；`run/e3b3.json` 无 `args` 字段 | “按压期间无变化”无法与“没有按压”区分。正式与 VOID 在数据上同类。**最强的限制项** |
| **Q2** | **PCH 窗口被前序风暴污染，且 EN=0**：`gpe6F` 自 23:35:31.671 冻结；PCH 全程 `en_byte=0x62`（bit7=0） | L1(+L2/L3) | `sample-baseline.csv:597-600`；`sample-pch.csv` 全列 | “gpe6F Δ0”不是“风暴自行停止”，而是“GPE 被关闭”。`run/e3b3.txt:68` 的“dispatch window”解读不成立 |
| **Q3** | **PIN-IDENTITY 把社区 GEN 与 PCH GPE0 EN 混为一谈**：表中写 “GPE EN 0x6F bit=1” | L1 | `PIN-IDENTITY.md:22` vs `pch_en_6f=0`（100/100） | 只有社区 `en=0x10010` 的 bit4=1；PCH EN bit7=0。二者是两级门控，必须分开写 |
| **Q4** | **`usb_candidate_bound` 语义错位** | L1 | 脚本 779 行；`run/e3b3.json:4439` vs `:1219` | 见 §9 |
| **Q5** | **宽度对照未执行**（devmem 缺失） | L1 | `run/e3b3.txt:42-47`；`width_controls_*` 全 rc=127 | 32-bit 宽度无独立验证 |
| **Q6** | **mmap/pread/dd 被当作三源** | L1+L2 | 脚本 956-981 行；同一 `/dev/mem` fd | 见 §10 |
| **Q7** | **SANV/GNVS 解析失败**，但派生文档仍作 GNVS 断言 | L1 | `run/e3b3.txt:57` `SANV: SKIP`；`run/e3b3.json` `sanv.gnvs_fields={}` `whole_scan={}` `skipped="GNVS/SANB/SANL parse failed"` vs `PIN-IDENTITY.md:46` “GNVS/PINR 双零命中” | 本 run **不能**支持任何 GNVS 字段结论；该断言必须改引 E3b 或删除 |
| **Q8** | **跨阶段速率不恒定** | L1 | §5.6：309.6/s、237.5/s | 不能写“整段 360/s 持续风暴” |
| **Q9** | **VOID 是人工标签，非机器状态** | L1 | VOID JSON `outdir=…/fingerprint` | 排除是判断；幸好两运行等价，不产生挑选偏差 |
| **Q10** | **补充采集混入主清单** | L1 | `capture/*` mtime 23:41:54；不在 `run/SHA256SUMS` | 可作为旁证，必须标注 supplementary |
| **Q11** | **无 argv/参数留痕** | L1 | JSON 无 `--seconds/--interval/--markers` | 时长只能由行数反推；复现性缺口 |
| **Q12** | **时长标签略夸大** | L1 | 29.994 / 4.972 / 14.996 s | 速率用实际 span 计算，数值不受影响；文字上应写实测值 |
| **Q13** | **内层 ACPI 清单 8 条路径失效** | L1 | `run/acpi/acpi-tables.sha256` `dynamic/SSDT12…19` | 哈希逐条相同，仅路径约定过期；`shasum -c` 会报 8 个 FAILED open |
| **Q14** | **根级 provenance 文件是手工转写** | L1 | `boot_id.txt`/`cmdline.txt`/`iomem.txt`/`lsblk.txt`/`script-sha256.txt` mtime 23:41:54 | 内容与 JSON 一致，属旁证而非原始产物 |
| **Q15** | `pmode` 只取 3 位（10-12），内核掩码是 4 位（10-13） | L1+L2 | 脚本 458 行 vs `PADCFG0_PMODE_MASK GENMASK(13,10)` | 本 run 的 0x00080102 / 0x02080100 在 bit13 均为 0，**结论不受影响**；是潜在缺陷 |
| **Q16** | `sci` ≠ `gpe6F + gpe6E` 精确成立 | L1 | 基线 21/598 步不等，净差 −21（−0.18%） | 与读序/在途事件一致；不要把 `sci` 当作 `gpe6F` 的独立校验 |
| **Q17** | `run/e3b3.json` 顶层 `phase="baseline"` 但含 PCH | L1 | `run/e3b3.json:6` | 元数据小瑕疵，易误读 |
| **Q18** | 控制寄存器（PADCFGLOCK/GPI_IS/IE）的位映射未独立复算 | L1+L2 | 脚本 86-89 行硬编码；仅 `debugfs [LOCKED tx]` 与 `padcfglocktx_bit4=1` 相互吻合 | 属 C 的范围；本 run 只做了“一致”而非“证明” |

### 正向确认（可用于提高置信度）

- `PADCFG0` 位定义与主线内核逐位一致（§3.4），**“RX=1”方向正确**。
- E4 的 `PADCFG0/1` 在 6 分钟后的独立 debugfs 采集中复现（§11.3）。
- 社区 `sts4=1` 与 PCH `sts_6f=1` 在 PCH 窗口同时成立，互相印证 bit4↔0x6F 的映射至少**自洽**。**L2**
- PCH EN 字节 `0x62` 的 bit1/5/6 = GPE 0x69/0x6D/0x6E；其中 0x6E 正是本窗口内唯一在计数的 GPE
  （`sci` 增量 = `gpe6E` 增量 = 105）。**这是一次强内部一致性检验**：使能位置位状态与被计数的 GPE 完全对应。**L1**
- 全程无计数器回落、无缺样、无重复、无墙钟跳变。

---

## 14. 可用 / 不可用 claim 边界

**可以直接引用（L1）**

- 66/66 清单校验通过；SD 与工作区 67/67 逐字节相同；tree-digest 相同。
- 单 boot `<BOOT_ID>-…`；脚本 `faf81fd7…`；DSDT `b97a49fa…`。
- 基线 599 样本 / 29.994 s，`gpe6F` 360.805/s，`gpe6E` 20.838/s，`sci` 380.943/s，
  RX/STS4/GEN4 恒 1，零回落。
- PCH 100 样本 / 4.972 s，`gpe6F` Δ0，`gpe6E`=21.118/s，`sci`=21.118/s，`pch_sts_byte=0x80`，
  `pch_en_byte=0x62`。
- 正式指纹 300 样本 / 14.996 s，`gpe6F` 363.297/s；VOID 363.006/s；两者 RX/STS/GEN 全 1。
- `usb_candidate_bound=true` 来自设备级 `usb` 驱动；接口 `3-7:1.0` 无驱动。
- `capture/pins-E4-E16-neighborhood.txt` 为 0 字节。

**需要降级表述（L3，须标注推断）**

- “风暴在 23:35:31.67 停止是因为 GPE 被别人 disable”——观测到的是“停止 + EN=0”，
  **谁**改的、**为什么**改没有证据。
- “指纹按压对 E4 无影响”——只能说“操作者声称的按压窗口内未见变化”。
- “mmap/pread/dd 三法一致 ⇒ 硬件值可靠”——只能说“同一 `/dev/mem` 路径的三种读法一致”。

**不得使用（无原始证据）**

- 10 s 复查 Δ3632（无文件）。
- 任何 GNVS/SANV 字段结论（本 run 解析失败）。
- `busybox devmem` 读数、`0xFFFFFFFF` 读值（applet 不存在，6/6 rc=127）。
- “整段会话 ~360/s 恒定风暴”（§5.6 反证）。
- “PCH 5 s 是正常 ACPICA 派发窗口”（Q2 反证）。

---

## 15. 复现方法

所有数字由下列逻辑在原始 CSV 上重算（Python 3，标准库）：

```python
import csv, statistics as st, datetime as dt
def load(p): return list(csv.DictReader(open(p, newline='')))
def T(s):    return dt.datetime.fromisoformat(s)

rows = load("run/samples/sample-baseline.csv")
t  = [float(r['t']) for r in rows]
F  = [int(r['gpe6F']) for r in rows]
span = t[-1] - t[0]
rate = (F[-1] - F[0]) / span                 # 10822 / 29.994 = 360.805
dt_  = [b - a for a, b in zip(t, t[1:])]
drift = (T(rows[-1]['wall_utc']) - T(rows[0]['wall_utc'])).total_seconds() - span
```

跨阶段连续性：

```python
def fl(p):
    r = load(p)
    return T(r[0]['wall_utc']), int(r[0]['gpe6F']), T(r[-1]['wall_utc']), int(r[-1]['gpe6F'])
b, p = fl("run/samples/sample-baseline.csv"), fl("run/samples/sample-pch.csv")
gap, dF = (p[0] - b[2]).total_seconds(), p[1] - b[3]   # 0.377 s, 0
```

哈希核对：

```bash
cd <copy>            && shasum -a 256 -c SHA256SUMS.txt
cd run               && shasum -a 256 -c SHA256SUMS
cd fingerprint       && shasum -a 256 -c SHA256SUMS
cd fingerprint-VOID-markers-not-visible && shasum -a 256 -c SHA256SUMS
cd plan              && shasum -a 256 -c SHA256SUMS
cd run/acpi          && shasum -a 256 -c acpi-tables.sha256   # 8 条 dynamic/ 路径会 FAILED open（见 §2.2）
```

---

## 16. 交给其他 Agent 的具体输入

- **给 B（GPE 暂停分析）**：§5.7 的停止时刻 `23:35:31.671`；`pch_en_byte≡0x62`；
  `sci` 与 `gpe6E` 在 PCH 窗口逐样本相等（99/99）；跨阶段速率 309.6 / 237.5 /s（§5.6）。
  合起来意味着 PCH 窗口里的“暂停”是**EN=0 的门控结果**（且 EN 必然在基线末由 1 变为 0，
  因为 0.4 s 前同一 STS 条件下计数仍在 360/s），不是源信号消失；且风暴在会话中有开/关分段。
- **给 C（GPIO 路由审计）**：`PIN-IDENTITY.md:22` 的 EN 混用（Q3）；控制寄存器位映射未复算（Q18）；
  `MISCCFG=0x0E0432FB` 的 `dw0/1/2` 抽取是脚本自定义（`(v>>8)&0xF`、`>>12`、`>>16`，脚本 1041-1043 行），
  与 DSDT `GEI=[2,3,5]` 的比对前提需自行论证。
- **给 D（物理网络复核）**：`capture/pinctrl-INT34C5-00-pins.txt:232,244` 是 23:41:54 的补充采集，
  可作旁证但须标注；`SATA_DEVSLP_0`/`ISH_GP_7` 是原生复用名。
- **给 E（因果实验设计）**：Q1（无按压证据）与 Q5（无宽度对照）是下一轮必须先补的两项；
  Q2 说明任何“PCH 观察窗口”必须与风暴解耦（例如先确认 EN=1）。
- **给 H（红队）**：§13 全表；特别 Q1、Q2、Q7。
