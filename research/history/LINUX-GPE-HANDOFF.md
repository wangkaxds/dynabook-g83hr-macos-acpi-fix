# Linux 现场实验交接：GPE 0x6F 根因（E2 + E3）

> 交接对象：手机端 OpenCode（通过 SSH/终端操作 Dynabook G83/HR 上的 SystemRescue）
> 目标机器：Dynabook G83/HR，BIOS **8.60（2023-07-19）**，DSDT **b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c**
> 当前状态：Linux 原生 `gpe6F` 约 **356–359/s**，`gpe6E` 约 **21/s**；macOS 硬屏蔽后 SCI 约 24–29/s（仅 0x6E）。
> 本轮只做**只读调查 + 物理拔插 SD 卡**，不写任何寄存器、不刷 BIOS、不改 EFI/SSD。

---

## 0. 一句话任务

在 Linux Live 里做三阶段 SD 卡对照（插卡 → 拔卡 → 插回），每阶段 ≥60 秒采样 `gpe6F/gpe6E/SCI`，并在每阶段用只读 `/dev/mem` 读取 GNVS/PNVA/SANV 和 DSDT 定义的 GPIO GPE STS/GEN，回答：

1. 拔掉 SD 卡后 `gpe6F` 是否降到 ~0/s（`gpe6E` 仍 ~21/s）？
2. 如果下降，GPIO GPE 表里哪个 pad 的 `STS=1 & GEN=1` 随之消失？
3. 如果不变，0x6F 的真实 pad 是哪一个，还是根本不在 `AL6F/P*L6` 覆盖的 8 个 pad 内？

---

## 1. 授权与禁止事项

### 已授权

- 物理拔出/插回 SD 卡（先安全卸载）。
- 只读采样 `/sys/firmware/acpi/interrupts/*`、`/proc/interrupts`。
- 只读打开 `/dev/mem`，读取 ACPI NVS 和 DSDT 定义的 GPIO GPE 寄存器。
- 只读读取 PCI 配置空间（`lspci`/`setpci` 的读操作）。
- 将结果写入 `/root` 和 SD 卡的 `gpe-diag/` 目录。

### 禁止

- **禁止写** `/dev/mem`、`/dev/port`、PCI 配置空间、MMIO、I/O 端口、sysfs。
- **禁止** `setpci` 写、`devmem` 写、`echo ... > /sys/...`。
- **禁止**刷 BIOS/EC 固件；**禁止**运行 `bios_v890.exe`。
- **禁止**修改内置 SSD、内置 EFI、USB 救援盘、SD 卡 `EFI/`。
- **禁止**在未确认地址/位/写安全性前做 RW1C、`GEN=0`、`STS=1` 等写入。
- 不要格式化/重装/更新 macOS。

> 本脚本只做两件“非纯读”的事：
> 1. `umount` SD 卡文件系统（拔卡前必须）；
> 2. 通过 `read` 等待你按 Enter（不写任何设备）。

---

## 2. 现场前置检查

在 Linux Live 的 root shell 中执行：

```bash
uname -a
cat /proc/cmdline
dmidecode -s bios-version
sha256sum /sys/firmware/acpi/tables/DSDT
lsblk -o NAME,SIZE,TYPE,MOUNTPOINT
findmnt -rn -o TARGET,SOURCE | grep -E 'mmcblk0|sd'
```

必须确认：

| 项目 | 期望 |
|---|---|
| BIOS | `8.60`（`dmidecode -s bios-version`） |
| DSDT SHA256 | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` |
| 内核参数 | 含 `iomem=relaxed`（E3 读 `/dev/mem` 需要） |
| SD 卡 | `/dev/mmcblk0`（通常 `mmcblk0p1` 挂载 `/mnt/sd`） |
| 启动盘 | USB 是 `/dev/sdX`，**不要**卸载/拔它 |

如果 DSDT 哈希不一致：**停止 E3**，说明 BIOS/表已变，地址表不能直接复用；只做 E2 采样并回报。

如果内核参数没有 `iomem=relaxed`：重启 SystemRescue，在启动菜单编辑 `linux` 行，末尾加 `iomem=relaxed`；或者先跑 E2，E3 会报 `/dev/mem` 权限错误。

---

## 3. 脚本与一次性部署

四个文件（已在 Mac 工作区生成，并复制到 SD 卡 `gpe-diag/`）：

| 文件 | 作用 |
|---|---|
| `gpe_sampler.py` | 只读采样 `gpe6F/gpe6E/SCI/gpe_all`，输出 CSV + 速率摘要 |
| `gpe_e3_probe.py` | 只读 `/dev/mem`，解析 GNVS/PNVA/SANV + GPIO GPE STS/GEN |
| `gpe_e3_compare.py` | 对比两份 `e3.json`，列出 pad/候选/STS-GEN 变化并给 verdict |
| `gpe_e2_three_phase.sh` | 三阶段编排、卸载 SD、等待拔插、汇总 |

### 部署（在 Linux Live 中）

```bash
mkdir -p /mnt/sd
mount /dev/mmcblk0p1 /mnt/sd

mkdir -p /root/gpe-tools
cp /mnt/sd/gpe-diag/gpe_sampler.py \
   /mnt/sd/gpe-diag/gpe_e3_probe.py \
   /mnt/sd/gpe-diag/gpe_e3_compare.py \
   /mnt/sd/gpe-diag/gpe_e2_three_phase.sh \
   /root/gpe-tools/
chmod +x /root/gpe-tools/gpe_e2_three_phase.sh \
         /root/gpe-tools/gpe_sampler.py \
         /root/gpe-tools/gpe_e3_probe.py \
         /root/gpe-tools/gpe_e3_compare.py
cd /root/gpe-tools
```

> **必须复制到 `/root` 再运行**。Phase B 会卸载 SD 卡；从 SD 卡直接运行会在拔卡后失败。

### 先做一次 10 秒冒烟测试（可选但推荐）

```bash
python3 /root/gpe-tools/gpe_sampler.py --label smoke --seconds 10 --outdir /root/gpe-results
python3 /root/gpe-tools/gpe_e3_probe.py --label smoke --outdir /root/gpe-results --monitor-seconds 3
```

检查：

- `gpe6F` 计数是否在涨（风暴基线约 350/s）；
- `E3` 是否打印 `LPCB=...` 和 8 个 pad 的 `STS/GEN`；
- 如果 E3 报 `cannot open /dev/mem`，见 §8。

---

## 4. E2：三阶段 SD 卡对照

### 一键交互式（推荐）

```bash
cd /root/gpe-tools
./gpe_e2_three_phase.sh all 120
```

流程：

1. **Phase A（插卡）**：采样 120s + E3 快照。
2. 脚本 `umount` SD 卡，提示：
   ```
   >>> Physically REMOVE the SD card now.
   Press Enter after the SD card is out:
   ```
   物理拔卡后按 Enter；脚本等待 `/dev/mmcblk0` 消失，再等 5s 开始采样。
3. **Phase B（拔卡）**：采样 120s + E3 快照。
4. 提示：
   ```
   >>> Physically INSERT the SD card now (same slot).
   Press Enter after the SD card is inserted:
   ```
   插回后按 Enter；脚本等待 `/dev/mmcblk0` 出现，再等 5s 采样。
5. **Phase C（插回）**：采样 120s + E3 快照。
6. 汇总并尝试把结果复制到 SD 卡 `gpe-diag/e2-<时间>/`。

> 每阶段默认 120s，满足“至少 60s”的要求；如要更长：`./gpe_e2_three_phase.sh all 180`。

### 分阶段执行（SSH 无 TTY 时）

```bash
# 插卡状态
./gpe_e2_three_phase.sh A 120

# 手动卸载 + 拔卡（由现场人员操作）
findmnt -rn -o TARGET,SOURCE | grep mmcblk0
umount /mnt/sd          # 或实际挂载点
sync
# 物理拔卡，确认 /dev/mmcblk0 消失
lsblk -o NAME,SIZE,TYPE,MOUNTPOINT

# 拔卡状态
./gpe_e2_three_phase.sh B 120

# 物理插回，确认 /dev/mmcblk0 出现
./gpe_e2_three_phase.sh C 120
```

> `B` 会再次尝试卸载；如果已经卸载，会直接提示拔卡。`C` 只提示插回，不会自动挂载。

### E2 判定标准

| Phase B 现象 | 结论 |
|---|---|
| `gpe6F` ≈ 0/s，`gpe6E` ≈ 21/s | **读卡器/SD 卡相关**是 0x6F 源；继续看 E3 的 `PSW2`/候选 pad |
| `gpe6F` 仍 ≈ 350–360/s | **不是**读卡器；0x6F 源在别处；看 E3 全表候选 |
| `gpe6F` 降到中间值（如 100/s） | 读卡器是部分源，可能还有第二个 pad；看 E3 多个候选 |
| `gpe6E` 也变化很大 | 记录；0x6E 是 EC，正常约 21/s，异常时单独分析 |

**重要**：E2 只能证明“SD 卡/读卡器是否参与”，**不能直接证明具体引脚就是 PSW2**。必须结合 E3 的 `PSW2` 与 GPIO STS/GEN。

---

## 5. E3：只读 GNVS/GPIO 探针

### 单独运行

```bash
python3 /root/gpe-tools/gpe_e3_probe.py \
  --label e3-manual \
  --outdir /root/gpe-results \
  --monitor-seconds 10
```

- `--monitor-seconds 10`：对 8 个候选 pad 每秒读一次，统计 `STS=1/GEN=1/ISME=1` 的次数。
- `--no-scan`：跳过全表扫描，只看 8 个 pad（更快）。
- 不加 `--no-scan`：扫描 `GPCL/GPCH` 定义的所有 GPIO GPE STS/GEN 字，列出所有置位 bit。

### 它读什么

| 区域 | 物理基址 | 内容 |
|---|---|---|
| `GNVS` | `0x59AED000` | `PSWP/RPNB/PSW2/RPN2/WWKP/WLWK/WLRP/WWRP` |
| `PNVA` | `0x59B26B18` | `PCHS/LPCB/GEI0..2/GED0..2` |
| `SANV` | `0x59B26098` | `HGMD/SGGP/P1GP/P2GP/P3GP/P3WK/P0WK..P2WK/CPRT/HGST` |
| GPIO | `LPCB + GPCL/GPCH[group][0] + [5]` | 每组的 GPE STS；`+0x20` 为 GEN |

### 地址表（本 DSDT 专用）

**GNVS = `0x59AED000`**

| 字段 | 偏移 | 绝对地址 | 宽度 |
|---|---:|---:|---:|
| `PSWP` | `0x95B` | `0x59AED95B` | 32 |
| `RPNB` | `0x95F` | `0x59AED95F` | 8 |
| `PSW2` | `0x961` | `0x59AED961` | 32 |
| `RPN2` | `0x965` | `0x59AED965` | 8 |
| `WWKP` | `0x970` | `0x59AED970` | 32 |
| `WLWK` | `0x9A3` | `0x59AED9A3` | 32 |
| `WLRP` | `0x9A7` | `0x59AED9A7` | 8 |
| `WWRP` | `0x9D6` | `0x59AED9D6` | 8 |

**PNVA = `0x59B26B18`**

| 字段 | 偏移 | 绝对地址 | 宽度 |
|---|---:|---:|---:|
| `PCHS` | `0x00` | `0x59B26B18` | 16 |
| `LPCB` | `0x9C` | `0x59B26BB4` | 32 |
| `GEI0` | `0xA0` | `0x59B26BB8` | 8 |
| `GEI1` | `0xA1` | `0x59B26BB9` | 8 |
| `GEI2` | `0xA2` | `0x59B26BBA` | 8 |
| `GED0` | `0xA3` | `0x59B26BBB` | 8 |
| `GED1` | `0xA4` | `0x59B26BBC` | 8 |
| `GED2` | `0xA5` | `0x59B26BBD` | 8 |

**SANV = `0x59B26098`**

| 字段 | 偏移 | 绝对地址 | 宽度 |
|---|---:|---:|---:|
| `HGMD` | `0x88` | `0x59B26120` | 8 |
| `SGGP` | `0x8A` | `0x59B26122` | 8 |
| `P1GP` | `0x97` | `0x59B2612F` | 8 |
| `P2GP` | `0xA4` | `0x59B2613C` | 8 |
| `P3GP` | `0xB1` | `0x59B26149` | 8 |
| `P3WK` | `0xBE` | `0x59B26156` | 32 |
| `P0WK` | `0x101` | `0x59B26199` | 32 |
| `P1WK` | `0x105` | `0x59B2619D` | 32 |
| `P2WK` | `0x109` | `0x59B261A1` | 32 |
| `CPRT` | `0x18C` | `0x59B26224` | 8 |
| `HGST` | `0x1B6` | `0x59B2624E` | 8 |

### E3 输出怎么读

对每个 pad：

```
PSW2  pad=0x0008xxxx group=0x.. pin=0x.... dword=.. bit=.. direct=False
      STS@0x........=0x........ GEN@0x........=0x........
      STS_bit=1 GEN_bit=1 ISME=1 target=RP08 / RTS522A reader
```

- `STS_bit=1`：GPIO GPE 状态置位（有事件）。
- `GEN_bit=1`：该 pad 的 GPE 使能。
- `ISME=1`：`AL6F` 会进入该分支，调用 `SHPO → Notify → CAGS`；`CAGS` 会 RW1C 清 STS。
- `direct=True`：该 pad 的 `(group,dword)` 命中 `GEI0..2/GED0..2`，`ISME/CAGS` 会跳过；它走直接 GPE，不是 0x6F 的 catch-all。
- `0x6F-candidate`：`STS=1 & GEN=1 & not direct`，这是 0x6F 风暴的最可能来源。

全表扫描会列出每个非零的 `STS/GEN` 字和 bit。重点看：

1. 是否有 `0x6F-candidate`；
2. 它的 `group/dword/bit/pin`；
3. Phase B（拔卡）后它是否消失；
4. 它是否等于 `PSW2` 的 `(group,pin)`。

### 典型结论

| E3 现象 | 结论 |
|---|---|
| `PSW2 != 0`，`ISME=1`，且 Phase B 后消失 | **RP08 / RTS522A / PSW2 是源**；最小修复方向：禁读卡器 wake（`GEN=0` 或设备 wake），保留数据 |
| `PSW2 != 0`，`direct=True` | `AL6F` 不会清它；0x6F 可能不是它，或需要修 `ISME/CAGS` 的 gating |
| `PSW2 == 0` | 本 boot 未使用 PSW2；RP08 不是 0x6F 源；看其他候选 |
| 候选是 `PSWP/WLWK/WWKP/P0WK..P3WK` | 对应 PEG/RP 设备；按同一思路分析 |
| 有 `STS=1` 但 `GEN=0` | 状态位有事件但未使能；`ISME` 为 0，`CAGS` 不执行；风暴源可能是别的 pad |
| 8 个 pad 都没有候选，但 `gpe6F` 仍风暴 | 源不在 `AL6F/P*L6` 覆盖范围；需要扩展调查（先不要写寄存器） |

---

## 6. 源码依据（便于现场核对）

本机/手机端原始 AML 哈希一致：

- DSDT `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`
- SSDT2 `af5492179a2282baae1a09bda58fd787cad9ecbd55d25f2a843b23c8b4a7deb2`
- SSDT5 `0f2fbcb535d9abc9aeaa408e45f446c60f7bc2d8d518973478bcf4334a97c3ae`
- FACP `f82a6df64a29bdd75120c7c245ddc39d9eb1800b183ee3513a409d0fb8d06672`

关键方法（`thunder-research/acpi/` 下的反编译）：

| 方法 | 位置 | 作用 |
|---|---|---|
| `_L6F` | `DSDT.dsl:28729` | 0x6F handler；调 `AL6F`，`CPRT==1` 时调 `P0L6..P3L6` |
| `AL6F` | `SSDT5.dsl:2905` | 检查 `PSWP/WLWK/WWKP/PSW2`，`ISME→SHPO→Notify→CAGS` |
| `P0L6..P3L6` | `SSDT2.dsl:1517+` | 检查 `P0WK..P3WK`，对应 PEG0..PEG3 |
| `ISME` | `DSDT.dsl:10820` | 命中 `GEI/GED` 直接返回 0；否则读 `STS & GEN` |
| `CAGS` | `DSDT.dsl:10791` | 非直接映射时写 `STSX`（RW1C），**不写 GEN** |
| `GADR` | `DSDT.dsl:10401` | `GINF(group,0)+LPCB+GINF(group,idx)` |
| `GINF` | `DSDT.dsl:10377` | `PCHS==PCHL(2)` 选 `GPCL`，否则 `GPCH` |
| `GGPE` | `DSDT.dsl:10431` | 非直接映射返回 `0x6F` |
| `GPCL/GPCH` | `DSDT.dsl:9941/10141` | community/GPE STS/GPIO 编号表 |

**FACP**：`GPE0_BLK=0x1860`，`X_GPE0_BLK=SystemIO 0x1860`，Byte Access，长度 `0x20`；0x6F 的 STS = `0x186D` bit7，EN = `0x187D` bit7。`/dev/port` 的 `read_port()` 直接执行 `inb()`，不经过 `CONFIG_STRICT_DEVMEM`/`request_region`；E1 的静态值更可能是单次采样落在 GPE disable/clear 窗口或读取偏移问题，不代表寄存器失效。`GPEMASK` 的 `0x187D` 地址本身正确。

**`EN/STS` 语义（Linux 6.18 源码）**：每个 GPE 文件只输出**一行**；`EN`=硬件 enable 寄存器位，`STS`=硬件 status 位，`enabled/disabled`=软件 `enable_for_run`。`gpe6F` 多数样本无 `EN`，是因为 `acpi_ev_gpe_dispatch` 在派发前把 GPE disable，采样落在方法执行窗口；`20_storm_timeline` 已出现 `EN STS enabled`。不要用单次 `EN` 缺失判断 GPE 未使能，也不要把 `gpe6F` 和 `gpe6E` 的两行当成同一 GPE 的 STS/EN。

---

## 7. 结果打包与回传

每个 phase 目录包含：

```
/root/gpe-results/<label>/
  samples.csv
  summary.txt
  gpe6F_raw_start.txt
  gpe6E_raw_start.txt
  e3.txt
  e3.json
```

先对比 A/B（只读 JSON）：

```bash
python3 /root/gpe-tools/gpe_e3_compare.py \
  --a /root/gpe-results/A-inserted/e3.json \
  --b /root/gpe-results/B-removed/e3.json
```

打包：

```bash
cd /root/gpe-results
tar czf /root/gpe-e2e3-$(date +%Y%m%d-%H%M%S).tar.gz .
sha256sum /root/gpe-e2e3-*.tar.gz
```

复制到 SD：

```bash
mkdir -p /mnt/sd
mount /dev/mmcblk0p1 /mnt/sd
mkdir -p /mnt/sd/gpe-diag/e2e3-$(date +%Y%m%d-%H%M%S)
cp -a /root/gpe-results/. /mnt/sd/gpe-diag/e2e3-$(date +%Y%m%d-%H%M%S)/
sync
```

> 如果 Phase B 拔卡后系统崩溃/重启，`/root` 是 RAM，结果会丢；请尽量在 Phase C 后立即复制到 SD。

---

## 8. 故障处理

### `/dev/mem` 打不开（EACCES/EPERM）

- 确认 `cat /proc/cmdline` 含 `iomem=relaxed`。
- 仍失败：重启 SystemRescue，在启动菜单给 `linux` 行加 `iomem=relaxed`；这只放宽 `/dev/mem` 的只读访问，不改变任何寄存器。
- 不要用 `devmem` 写；不要 `chmod` 设备节点。

### `mmap` 失败但 `pread` 可用

脚本会自动回退到 `os.pread`；如果两者都失败，E3 会报错并继续 E2。把完整错误贴回即可。

### SD 卡卸载失败

```bash
findmnt -rn -o TARGET,SOURCE | grep mmcblk0
lsof +f -- /mnt/sd 2>/dev/null
fuser -vm /mnt/sd 2>/dev/null
```

先退出占用进程；不要 `umount -l`（懒卸载）后拔卡，容易丢数据。

### 拔卡后 `/dev/mmcblk0` 仍存在

读卡器可能延迟；脚本等 30s。若仍存在，确认卡真的拔出（不是只弹出盘符），再继续；E3 会显示 reader 是否还在。

### 插回后 `/dev/mmcblk0` 不出现

等 60s；换直连 USB 口不是对 SD 卡的操作，别拔 USB 救援盘。若仍不出现，Phase C 可跳过，先保存 A/B 结果。

### `gpe6F` 计数偶尔显示 `STS disabled`

这是 ACPICA 软件标志的瞬态，不代表计数停止；脚本取第一行第一个数字，持续增长即风暴仍在。不要因为单次 `disabled` 判定“已修复”。

---

## 9. 判定与下一步（现场只需给结论，不改配置）

现场完成后，回报以下 7 个数/事实：

1. Phase A/B/C 的 `gpe6F` 速率（/s）。
2. Phase A/B/C 的 `gpe6E` 速率（/s）。
3. `PSW2` 原始值、`group/pin`、`STS_bit/GEN_bit/ISME`。
4. Phase B 是否出现 `0x6F-candidate`；是哪个 `group/dword/bit/pin`。
5. `PCHS/LPCB` 值，以及 `LPCB` 在 `/proc/iomem` 里的区域名。
6. 是否有 `/dev/mem`/`mmap` 错误。
7. **0x6E 单独处理**：本轮只记录 `gpe6E` 速率；它是 EC GPE（`ACPI: EC: GPE=0x6e`），Linux ~21/s、macOS ~24–29/s。不要把它与 0x6F 当同一根因；等 0x6F 根治后再单独做 EC query trace（`_Qxx`/ec_sys），避免现场变量混淆。

**不要**在现场做 `GEN=0`、`STS=1`、RW1C 或任何寄存器写入；等 Mac 端确认地址/位/写安全性后再单独授权。

---

## 10. 附：为什么不能只靠 E2 认定 PSW2

- `AL6F` 只在 `ISME(PSW2)` 为真时处理 `PSW2`；`ISME` 要求 `STS & GEN` 的对应 bit 同时为 1，且 `(group,dword)` 不命中 `GEI/GED`。
- `CAGS` 只清 `STS`，不清 `GEN`；如果 `PSW2` 是持续电平，清完立刻重新置位，风暴继续。
- 拔卡可能让读卡器进入 D3，`PSW2` 的 STS 可能消失；但也可能让另一个 pad 接管 0x6F。E3 的 `0x6F-candidate` 列表是区分这两者的关键。
- 因此：**E2 证明“是否读卡器参与”，E3 证明“具体哪个 pad 在断言”**；两者都成立，才能把修复限定到 `PSW2`/RP08。

---

*文档版本：2026-11-27，基于 BIOS 8.60 DSDT/SSDT2/SSDT5 原始 AML 哈希一致的现场。*
