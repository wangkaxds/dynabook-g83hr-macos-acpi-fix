# GPE 0x6F 证据合并与技术审计（电脑端 × 手机端）

> 输入：
> - 手机端现场研究：`<SD_VOLUME>/gpe-diag/thunder-research/`（tarball SHA256 `de55f1860f27429a0255985116446b555b4253dcd636f04fe0fa0a594c98b78a`）
> - 电脑端既有分析：`PLAN-GPE-ROOT-FIX.md`、`PROGRESS.md`、`HANDOFF.md`、`Captures/SysReport-20261127-0451/ACPI/`、历史实验
> - 证据标签：**[实测-手机]**、**[实测-本机]**、**[源码/固件]**、**[推测]**、**[已排除]**

---

## 0. 结论摘要

1. **风暴真实存在，且跨 OS 同源**：Linux 原生 `gpe6F` 约 **356–359/s**（240s 与 176s 两条时间线），macOS 300–345/s；AML 链完全一致 → 固件/硬件层问题，不是 macOS 独有。**[实测-手机][实测-本机]**
2. **手机端“CAGS 不清 GPIO STS / 全链只 Notify”是错误结论**：`CAGS` 在 `acpi/DSDT.dsl:10791` **确实写 `STSX`（RW1C）**（`:10815`），但只在“pad 的 GPE 组/位不匹配 GEI0..2/GED0..2”时执行；`ISME` 以 `STS & GEN` 门控。真正的问题是 **GEN 门控/实际 pad 覆盖/持续断言**，不是“完全没有清源代码”。**[源码/固件]**
3. **手机端“E1 证明 legacy I/O 是死的”不成立**：FACP 明确 `GPE0_BLK = 0x1860`、`X_GPE0_BLK = SystemIO 0x1860`、Byte Access、长度 0x20。`/dev/port` 的 `read_port()` 直接执行 `inb()`，不经过 `CONFIG_STRICT_DEVMEM`/`request_region`；静态读更可能是单次采样落在 GPE disable/clear 窗口或读取偏移问题，不是“寄存器已死”。`GPEMASK` 的 `0x187D` 地址本身正确，失败原因是 ACPICA 重新使能/时序。**[实测-手机 FACP][源码/固件]**
4. **`gpe6F` 的 `EN` 缺失是采样落在 dispatch 的 disable 窗口，不是“固件使能、ACPICA 未使能”**：Linux `counter_show` 每个 GPE 文件只输出**一行**；`EN` 是硬件 enable 寄存器位（`ACPI_EVENT_FLAG_ENABLE_SET`），`STS` 是硬件 status 位（`STATUS_SET`），`enabled/disabled` 才是软件 `enable_for_run`。`09_gpe_samples.txt` 的两行是 **`gpe6F` 与 `gpe6E` 两个文件**，不是同一 GPE 的 STS/EN；`20_storm_timeline.txt` 明确出现过 `gpe6F ... EN STS enabled`，计数 ~360/s。0x6E 是 EC，`EN` 置位、约 21/s。**[实测-手机][源码/固件]**
5. **PCIe PME 不是主源**：RP08/读卡器虽 `D3 + PME-Enable+`，但 PME 状态为 `PME-`，PCIe PME MSI 计数约 1；真正路径是 **GPIO/SCI**。**[实测-手机]**
6. **最可能的具体源**：RP08（`00:1c.0`）+ RTS522A（`57:00.0`）+ `PSW2` GPIO WAKE#，SD 卡物理插入（Linux 下 `/dev/mmcblk0p1` 挂载 `/mnt/sd`）。`AL6F` 的 `PSW2` 分支正好指向 RP08。**[推测-中高]**
7. **下一步不是 RW1C**：先做 **E2 物理拔 SD 卡**（Linux 一键采样），再做 **E3 只读 GNVS/GPIO STS/GEN**（`GNVS=0x59AED000`，`PSW2` 等），确认 pad 与 `GEN/STS` 后再设计 `GEN=0` 或 wake 禁用的最小补丁。**[计划]**

---

## 1. 证据清单与完整性

### 手机端

- tarball：`gpe-diag-20261128-045218.tar.gz`，SHA256 `de55f1860f27429a0255985116446b555b4253dcd636f04fe0fa0a594c98b78a`（手机端记录与 SD 卡副本一致）。**[实测-手机]**
- ACPI：`acpi/DSDT.dsl`（466,985 bytes AML）、`SSDT2.dsl`、`SSDT5.dsl`；原始表在 tarball `acpi-tables/`，含 `FACP`、`DSDT`、`SSDT1-11`、dynamic SSDT。**[实测-手机]**
- 原始日志：`raw/linux/00_identity.txt`、`02_dmesg.txt`、`03_journal_k.txt`、`05_wakeup.txt`、`06_acpi_params.txt`、`08_pci.txt`、`09_gpe_samples.txt`、`10_sd.txt`、`20_storm_timeline.txt`、`21_long_timeline.txt`、`30_lspci_vv.txt`、`31_pci_wakeup.txt`、`32_rootport_pme.txt`、`33_pme2.txt`。**[实测-手机]**
- 工具：`lspci`、`setpci`、`dmidecode`、`xxd`、`od`、`python3` 可用；`acpidump`、`iasl`、`acpidbg` **不可用**。`pinctrl_tigerlake` 已加载，`gpiochip0: 360 GPIOs, parent INT34C5:00`；`debugfs gpio` 为空；`pinctrl` pins 未含 STS。**[实测-手机]**

### 电脑端

- `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`（3.46 MB，466,985 AML）、`FACP-1.dsl`、`SSDT-*.dsl`。**[实测-本机]**
- `FACP-1.dsl` 与手机 `FACP` 一致：`GPE0_BLK=0x1860`、`X_GPE0=SystemIO 0x1860`、Byte、长度 0x20；`PM1A_EVT=0x1800`、`PM1A_CNT=0x1804`、`PM_TMR=0x1808`、`PM2=0x1850`；`GPE1=0`。**[实测-本机][实测-手机]**
- 当前 macOS 硬屏蔽配置：config SHA `469ccc87…`；SCI ~24–29/s（0x6E），`kernel_task` 3.5–16%，5.75W/49°C；S3 仍被 `kPMCPUAssertion`/`hostBridge.preventSleep` 阻塞。**[实测-本机]**

---

## 2. 已达成共识的事实

1. **Linux 风暴速率**：`20_storm_timeline` 240s：1,208,128 → 1,251,263，**+43,135 / 121s = 356.5/s**；`21_long_timeline` 176s：1,341,333 → 1,404,494，**+63,161 / 176s = 358.9/s**。**[实测-手机]**
2. **0x6E 是 EC**：`dmesg ACPI: EC: GPE=0x6e`；`gpe6E` 约 **20.9–21.0/s**；`ec-gpe.txt = 0x0000006e`。0x6E 与 0x6F 无因果。**[实测-手机]**
3. **SCI 总量 = 0x6F + 0x6E（近似）**：`sci_total` 1,284,676 → 1,330,264（121s，376.8/s）；`gpe6F` 356.5 + `gpe6E` 20.9 = 377.4/s。0x6F 占 **~94.7%**。**[实测-手机]**
4. **处理链**：`_L6F`（DSDT）→ `AL6F`（SSDT5）+ `P0L6..P3L6`（SSDT2）；`AL6F` 对 `PSWP/WLWK/WWKP/PSW2`，`P*L6` 对 `P0WK..P3WK`；每路 `ISME → SHPO → Notify → CAGS`。**[源码/固件]**
5. **AML 里唯一的 RW1C 是 `CAGS`**：`CAGS` 写 `STSX = 1 << (pin % 0x20)`，地址 `GADR(group,0x05) + (pin>>5)*4`；但只在 pad 的组/位**不匹配** GEI/GED 时执行。**[源码/固件]**
6. **`ISME` 门控**：pad 匹配 GEI/GED 时直接 `Return(0)`；否则读 `STSX & GENX`，返回对应 bit。`GEN` 是 GPIO GPE enable；`CAGS` **不写 GEN**。**[源码/固件]**
7. **0x6F 无静态 `_PRW` 使用者**：现有 `_PRW` 使用 0x69/0x6D/0x72；0x6F 是 GPIO 事件路由/固件使能，不是标准 PCIe PME 唤醒源。**[实测-手机][源码/固件]**
8. **PCIe PME 状态**：RP08 `00:1c.0`、RTS522A `57:00.0` 均 `D3 + PME-Enable+`，但 `PME-`（未断言）；PCIe PME MSI 计数 `00:1c.0`=1、`00:1d.0`=1；`57:00.0` 的 `power/wakeup=disabled`，RP08 `wakeup=enabled`。**[实测-手机]**
9. **SD 卡物理插入**：`10_sd.txt` 显示 `/dev/mmcblk0p1` 挂载 `/mnt/sd`（OPENCORE）；读卡器 `RTS522A` 在 `57:00.0`，RP08 根端口 `00:1c.0`。**[实测-手机]**
10. **BIOS 8.60 / DSDT 20230620**：手机端 `00_identity.txt`；本地 V8.90 已只读下载，静态分析未取得 DSDT（见 §7），不阻塞 E2/E3。**[实测-手机]**

### 2.1 macOS 当前 config `469ccc87…` 的 0x6F 相关补丁（2026-11-27 23:30 核对）

- `Backups/stable-hardmask-20261127-1938/OC/config.plist` 的 SHA256 = `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`，与当前稳定 config 一致。
- 启用的 ACPI Patch：
  - `GGPE` fallback `0x6F`→`0x69`（Find `60 93 47 45 44 32 62 00 A4 0A 6F A1` → Replace `... A4 0A 69 A1`）。
  - `_L6F`→`XL6F`（Find `14 4F 08 5F 4C 36 46 00` → Replace `... 58 4C 36 46 00`）；无 `_L6F` handler。
  - RP03/RP04/RP05/RP08 `_PRW`→`XPRW`（配对 `SSDT-G83-RPWAKE`）。
- `SSDT-G83-GPEMASK`、`L6FHPME`、`L6FMASK` 禁用；`SSDT-DEEPIDLE`、`RPWAKE`、`PWRWAKE` 启用。
- **含义**：macOS 的 0x6F 路由不是裸固件路径：`GGPE` 对非直接 pad 返回 **0x69**；Linux E2/E3 是未打补丁的固件，`gpe6F` 是原始 0x6F。E3 识别的是硬件 pad（OS 无关），但 macOS 对照实验必须把 `GGPE` 补丁当常量，先只改 `_L6F`；不能假设“恢复 `_L6F` 后风暴一定复现”。
- GEN0 修复作用于 `AL6F`（由 `_L6F` 调用），与 `GGPE`/`_L69` 正交；默认保留 `GGPE` 补丁，避免第二个变量。**[源码/固件][实测-本机]**

---

## 3. 矛盾与审计结论

### 3.1 “CAGS 不清 GPIO STS / 全链只 Notify” → **错误**

- `CAGS`（`DSDT.dsl:10791-10818`）：
  ```asl
  If (!((GEI0==Local0 && GED0==Local4) | ...)) {
      Local3 = GADR(Local0, 0x05)
      If ((Local3 & 0xFFFF) != 0xFFFF) {
          OperationRegion(GPPX, SystemMemory, Local3 + Local4*4, 0x04)
          Field(GPPX){ STSX, 32 }
          Local2 = 1 << (Local1 % 0x20)
          STSX = Local2          // ← RW1C，清 GPIO STS
      }
  }
  ```
- `ISME`（`:10820-10848`）：
  ```asl
  If (!!((GEI0==Local0 && GED0==Local4) | ...)) Return (Zero)
  If ((GADR(Local0,0x05) & 0xFFFF) == 0xFFFF) Return (Zero)
  Local2 = GADR(Local0,0x05) + Local4*4
  Local3 = Local1 & 0x1F
  OperationRegion(GPPX, SystemMemory, Local2, 0x24)
  Field(GPPX){ STSX,32, Offset(0x20), GENX,32 }
  Return (((STSX & GENX) >> Local3) & One)
  ```
- `SHPO`（`:10705`）写 `GADR(group,0x03)`（TX/PME 类），不是 STS，也不是 GEN。
- **结论**：`CAGS` 确实有 RW1C；`AL6F`/`P*L6` 不是“只 Notify”。真正的缺口是：
  1. `ISME` 要求 `STS & GEN` 同时为 1；若 `GEN=0`，`ISME` 返回 0，`CAGS` 根本不会被调用；
  2. 实际 pad 若不在 8 个 GNVS pad 内，`AL6F`/`P*L6` 根本不会处理它；
  3. 若 pad 是持续电平（卡检测/WAKE# 常闭），`CAGS` 清 STS 后硬件立刻重新置位；
  4. `CAGS` 不清 `GEN`，没有任何 AML 写 `GEN`；要停住持续源，必须清 `GEN` 或禁用设备 wake，而不是反复清 STS。
- **证据等级**：**[源码/固件]**（无直接运行时 pad 读数）。

### 3.2 “E1 证明 legacy I/O 已死” → **不成立**

- FACP（手机 `acpi-tables/FACP`，电脑 `FACP-1.dsl` 一致）：
  - `GPE0_BLK = 0x1860`
  - `X_GPE0_BLK = SystemIO 0x1860`
  - `Bit Width=0x80`、`Byte Access`、`GPE0_LEN=0x20`
  - `GPE1_BLK=0`
- GPE 0x6F：status `0x186D` bit7，enable `0x187D` bit7。**[源码/固件]**
- `/dev/port` 读 `0x1860..0x187F` 返回静态值，但：
  - Linux 6.18 `drivers/char/mem.c` 的 `read_port()` 直接执行 `inb(i)`，**不经过** `devmem_is_allowed()`、`CONFIG_STRICT_DEVMEM` 或 `request_region`；只受 `CAP_SYS_RAWIO` 和 `security_locked_down(LOCKDOWN_DEV_MEM)` 限制；
  - `iomem=relaxed` 只影响 `/dev/mem`，不影响 `/dev/port`；ACPI PM 区域被 `request_region` 占用也不会阻止 `read_port()`；
  - 因此“用户态端口访问受限/被资源占用”不是正确解释；更可能是**单次采样落在 `acpi_ev_gpe_dispatch` 的 disable 窗口**（EN=0）或 `CAGS`/硬件刚清完 STS 的瞬间，也可能是读取偏移/工具用法问题；
  - `sysfs` 的 `gpe6F` 仍然 `STS` 且计数增长，说明 ACPICA 通过内核 `inb` 能读到实时状态。
- **结论**：E1 的“legacy I/O 是死的”不成立；但也不能反过来说“I/O 一定活着”，需要用**循环采样**（与 `gpe6F` 计数同步）或 E3 的 GPIO `STS/GEN` 复核。`GPEMASK`/`_L6F` 自屏蔽写 `0x187D` 的地址**本身正确**；失败原因是 ACPICA `AcpiEvFinishGpe` 按 `EnableMask` 重写 enable、`_INI` 时序早于 auto-enable，而不是地址错。**[源码/固件]**
- **GPIO STS 与 GPE0 STS 是两层**：`CAGS` 写的是 `GADR` 的 GPIO `STS`（SystemMemory），不是 0x186D/0x187D 的 PCH GPE 寄存器。E1 读的是 GPE0 I/O 块，没有读 GPIO STS；不能用它否定 GPIO 路径。**[源码/固件]**

### 3.3 “`_PRW` 无 0x6F” → **不矛盾，但不能据此排除 GPIO**

- 静态 `_PRW` 多为 0x69/0x6D/0x72；但 RP03/04/05/08 的 `_PRW` 通过 `PPRW → GPRW(GGPE(...),4)` 动态返回；`GGPE` 在组/位不匹配时返回 **0x6F**。**[源码/固件]**
- `_PRW` 影响的是 ACPICA 的 `CAN_WAKE`/auto-enable 策略，不是物理 GPIO 路由；0x6F 即使没有 `_PRW` 也可以被固件/GPIO 使能。**[源码/固件]**
- 手机端“无 `_PRW` 0x6F”的扫描可能只看了静态值/未评估 `GGPE`；它不能证明 0x6F 不是 GPIO 源。**[推测]**

### 3.4 `gpe6F` 无 `EN` 但计数增长 → **采样落在 dispatch 的 disable 窗口，不是“固件使能”**

- **先纠正一个证据误读**：`09_gpe_samples.txt` 的每个时间点有**两行**，但它们是 `cat gpe6F` 和 `cat gpe6E` 两个文件的输出，不是同一个 GPE 的 STS/EN 两行。第一行（计数 1,007,187 → 1,009,571）是 `gpe6F`；第二行（66,451 → 66,618）是 `gpe6E`。**[实测-手机][源码/固件]**
- Linux 6.18 `counter_show` 每个 GPE 文件只输出一行：
  - `EN` = 硬件 enable 寄存器位（`ACPI_EVENT_FLAG_ENABLE_SET`）；
  - `STS` = 硬件 status 寄存器位（`ACPI_EVENT_FLAG_STATUS_SET`）；
  - `enabled/disabled` = 软件 `enable_for_run`（`ACPI_EVENT_FLAG_ENABLED`）；
  - `masked/unmasked` = `ACPI_EVENT_FLAG_MASKED`。
  所以“`EN` 是 ACPICA 软件标志”是错的；软件标志是 `enabled/disabled`。**[源码/固件]**
- `20_storm_timeline.txt` 的 `gpe6F_state` 大多数是 `STS enabled unmasked`，但在 `05:46:01 rel 28` 明确出现 `EN STS enabled unmasked`；`gpe6F` 计数全程 ~360/s，`gpe6E` ~21/s，`sci_total` ~377/s。**[实测-手机]**
- 正确解释：0x6F 是 **level-triggered**，且 `enable_for_run=1`（`enabled`）。`acpi_ev_gpe_dispatch` 在派发前 `acpi_hw_low_set_gpe(DISABLE)`（EN=0），执行 `_L6F`；`acpi_ev_finish_gpe` 清 PCH GPE status 后 `CONDITIONAL_ENABLE`（EN=1）。由于 GPIO 源仍持续断言，status 立即重置，循环以 ~360/s 继续。sysfs 多数时刻采样到 EN=0，是因为 GPE 在方法执行期间被禁用；偶发采样到 EN=1 才是“派发间隙”的真实状态。**[源码/固件][推测]**
- `09_gpe_samples` 里的 `STS disabled` 是 `enable_for_run` 的瞬态（`disable_for_dispatch` 或驱动调用），不是“GPE 永久未使能”；`20_storm_timeline` 的 `enabled` 占绝大多数。**[实测-手机][源码/固件]**
- `SUMMARY.txt` 的 `gpe6F +0/10s` 是 10s 窗口/脚本取数问题（与 `09_gpe_samples` 的 `DELTA10s gpe6F=+0` 同源），不是风暴消失；240s/176s 时间线证明 356–359/s。**[实测-手机]**
- **结论**：不能再用“固件使能、ACPICA 未使能”解释 0x6F；GPE 是 ACPICA 运行时使能的，风暴来自**持续电平源 + `_L6F/CAGS` 未能停源**。修复方向仍是 GPIO `GEN`/设备 wake，而不是清 PCH GPE enable。**[源码/固件][推测]**

### 3.5 “SD 读卡器/RP08” → **中高，但尚未证实**

- 支持：RP08 `00:1c.0` 是 RTS522A `57:00.0` 的根端口；`AL6F` 的 `PSW2` 分支正好 `Notify(RP08)`；SD 卡物理插入；RP08 `wakeup=enabled`。**[源码/固件][实测-手机]**
- 削弱：`57:00.0 PME-Enable+` 但 `PME-`；`57:00.0 power/wakeup=disabled`；PCIe PME MSI 计数约 1；`PME` 未断言。**[实测-手机]**
- 仍可能：**GPIO WAKE#/卡检测**是独立于 PCIe PME 的线，`PSW2` 可能持续断言；`CAGS`/`ISME` 受 `GEN`/pad 值影响。**[推测]**
- 决定性实验：**E2 物理拔 SD 卡**（不是逻辑 eject）；若风暴停止/显著下降 → RP08/读卡器/PSW2；若不变 → 其他 pad。**[计划]**

### 3.6 “`disabled` 瞬态来自 ACPICA 错误路径” → **无 AE 日志，暂不成立**

- `acpi-errors.txt` 只有：
  - `ACPI: Enabled 8 GPEs in block 00 to 7F`
  - `ACPI: EC: GPE=0x6e`
- dmesg/journal **没有** `AE_*`、`Aborting method`、`ACPI Error`。**[实测-手机]**
- `disabled` 更像 `disable_for_dispatch` 或某个驱动（`rtsx_pci`/`pcieport`）调用 `acpi_disable_gpe` 的瞬态，而不是 handler abort；EN 位在 dispatch 期间被清、`acpi_ev_finish_gpe` 再 conditional enable，不能据此认定“固件使能”。**[源码/固件][推测]**
- 若需最终确认，需 `acpi.debug_layer/level` 或 `acpidbg`；本轮工具不支持。**[计划]**

---

## 4. 根因候选（更新）

| 排名 | 候选 | 证据 | 待验证 |
|---|---|---|---|
| **1** | **GPIO pad 持续断言 + `ISME` 的 `GEN` 门控 / pad 不在 8 个 GNVS pad 内** | `CAGS` 只清 STS、不清 GEN；`ISME` 要求 `STS&GEN`；持续电平清 STS 会立刻重置；`AL6F` 只覆盖 8 pad | E2/E3 |
| **2** | **RP08/RTS522A/`PSW2` GPIO WAKE#** | RP08 根端口 + RTS522A；`PSW2→RP08`；SD 卡插入；RP08 wake enabled | E2 物理拔卡；E3 读 GNVS `PSW2`/GPIO STS/GEN |
| **3** | **`GADR`/`GINF`/`GPCH`/`LPCB`/GNVS 映射错误** | `CAGS`/`ISME` 依赖 `GADR`；`GPCH`/`GPCL` 包；`LPCB`；`GNVS 0x59AED000` | E3 只读 |
| **4** | **持续电平源 + `_L6F/CAGS` 未停源** | `20_storm_timeline` 偶发 `EN STS enabled`，计数 ~360/s；`CAGS` 只清 STS、不清 GEN；`AL6F` 只覆盖 8 pad；BIOS 8.60 | V8.90 对比；E2/E3；`GEN`/设备 wake |
| 5 | PCIe PME | PME-、MSI≈1、reader wake disabled | 低；E2 可排除 |
| 6 | EC 0x6E | 21/s、`EC: GPE=0x6e` | **[已排除]** |
| 7 | OS 差异 | Linux 356–359/s，macOS 300–345/s，AML 一致 | **[已排除]** |

---

## 5. E1/FACP 审计（回答“传统 I/O 与 ACPICA 状态不一致”）

- FACP：`GPE0_BLK=0x1860`、`X_GPE0=SystemIO 0x1860`、Byte、长度 0x20；GPE 0x6F = `0x186D` bit7 / `0x187D` bit7。**[源码/固件]**
- `GPEMASK`/`_L6F` 自屏蔽写 `0x187D`：**地址正确**；失败是 ACPICA `AcpiEvFinishGpe()` 在 level GPE 返回后按 `EnableMask` 重写 enable，或 `_INI` 在 auto-enable 之前。**[源码/固件]**
- `/dev/port` 的 `read_port()` 直接执行 `inb()`：不经过 `devmem_is_allowed()`/`CONFIG_STRICT_DEVMEM`/`request_region`，只受 `CAP_SYS_RAWIO`/lockdown 限制；`iomem=relaxed` 只影响 `/dev/mem`。单次静态读不能判断硬件死/活，需循环采样并与 `gpe6F` 计数同步。**[源码/固件]**
- `sysfs` 每个 GPE 文件只有**一行**：`EN`=硬件 enable 寄存器位（`ENABLE_SET`），`STS`=硬件 status 位（`STATUS_SET`），`enabled/disabled`=软件 `enable_for_run`。`gpe6F` 多数样本无 `EN` 是 `acpi_ev_gpe_dispatch` 派发前 disable 的窗口；`20_storm_timeline` 已出现 `EN STS enabled`，且计数 ~360/s。`EN` 缺失不等于未使能，也不能证明“固件使能”。**[源码/固件]**
- **GPIO STS 是另一层**：`CAGS` 写 `GADR(group,5)` 的 SystemMemory，不是 0x186D；E1 没有读 GPIO STS。要确认 pad，需 E3 的 GNVS/GPIO 只读采样。**[源码/固件]**

---

## 6. SD / RP08 / RTS522A 关联审计

| 证据 | 值 | 含义 |
|---|---|---|
| `00:1c.0` | RP08，D3，PME-Enable+，PME- | 根端口，wake enabled，PME 未断言 |
| `57:00.0` | RTS522A，D3，PME-Enable+，PME- | 读卡器，`power/wakeup=disabled`，PME 未断言 |
| `05_wakeup` | RP08 `*enabled`；PXSX/`rtsx_pci_sdmmc` `*disabled` | 根端口 wake 开，读卡器 wake 关 |
| `10_sd` | `/dev/mmcblk0p1` → `/mnt/sd` | SD 卡物理插入（OPENCORE） |
| `AL6F` | `PSW2 → Notify(RP08)` | `PSW2` 与 RP08 绑定 |
| `31_pci_wakeup` | `00:1c.0 enabled`；`57:00.0 disabled` | 根端口 wake 开，读卡器 wake 关 |
| `33_pme2` | PME MSI 计数 ≈1 | PCIe PME 没有风暴 |

**结论**：PCIe PME 路径不成立；**GPIO WAKE#/卡检测**路径仍成立。`PSW2` 可能就是 RP08 的 WAKE# GPIO；SD 卡插入可能让它持续断言。**E2 物理拔卡**是决定性实验；**E3 读 `PSW2`/GPIO STS/GEN** 是直接证据。

---

## 7. V8.90 BIOS 分析缺口

- 手机端实测 BIOS **8.60（2023-07-19）**、DSDT **20230620**。**[实测-手机]**
- 已知 `bios_v890.exe`（V8.90，2025-02-20）覆盖 G83/HR、HS、HU、HV、GCX83/P/U；另一个 OpenCode 窗口正在做 V8.90 逆向，但**结果不在本 SD 卡/工作区**。**[外部资料][缺口]**
- 需要：V8.90 的 DSDT/SSDT 中 `_L6F`/`AL6F`/`CAGS`/`ISME`/`GPCH`/`PSW2` 是否变化；若厂商修了 GEN/CAGS/GPIO 路由，BIOS 更新是最干净的根因修复（需用户决定；本轮不刷 BIOS）。**[计划]**
- 若拿不到该结果，可只读下载/解析 `bios_v890.exe` 的 DSDT，与 8.60 对比；不刷写。**[计划]**

---

## 8. 下一阶段实验（先只读/物理，不写寄存器）

### E2：物理拔 SD 卡（最高信息增益，无需改 EFI）

- 目的：验证 `RP08/RTS522A/PSW2` 是否源。
- 步骤（Linux Live，SD 卡物理拔出；4GB USB 启动）：
  1. 若 `/mnt/sd` 已挂载，先 `umount /mnt/sd`。
  2. 物理拔出 SD 卡。
  3. 运行只读采样：
     ```bash
     for i in $(seq 1 20); do
       cat /sys/firmware/acpi/interrupts/gpe6F
       sleep 1
     done
     ```
  4. 插回 SD 卡，重复采样。
- 判定：
  - 拔出后 `gpe6F` 增速降到 0 或只剩 0x6E 的 ~21/s → **RP08/读卡器/PSW2 是源**。
  - 仍 ~360/s → 源在别的 pad；进入 E3。
- 风险：物理操作；不影响 EFI；插回即可。**[计划]**

### E3：只读 GNVS/GPIO（E2 阴性时）

- `GNVS` 地址已确认：`OperationRegion (GNVS, SystemMemory, 0x59AED000, 0x0ABD)`（DSDT:668）。
- 目标字段：`PSWP/WLWK/WWKP/PSW2/P0WK..P3WK/CPRT/GEI0..2/GED0..2`；`GNVS` 是静态物理地址，可只读。
- 方法（需授权）：
  - Linux：`devmem 0x59AED000`/`/dev/mem` 只读；`iomem=relaxed` 已开；若 `CONFIG_STRICT_DEVMEM` 阻止，改用只读 kext/ACPI debug。
  - 或 macOS：只读 kext 映射 `0x59AED000`，读字段；不写。
- 计算：`GGRP/GNMB → GADR(GINF/GPCH/LPCB) → GPIO STS (GADR+0x05+...)/GEN (+0x20)`；只读确认哪个 pad 的 `STS/GEN`。
- 预期：`PSW2` 非零；对应 pad `STS=1`、`GEN=1` 或 `GEN=0`；若 `GEN=0` 则 `ISME` 为假，`CAGS` 不执行。**[计划]**

### E4：V8.90 BIOS 对比（并行）

- **官方变更记录**（`dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm`，2025-02-20）：V8.90 只列了“USB-C 端口扩展/有线 LAN 网络启动稳定性”“关机功耗控制改善”；EC/KBC 5.20→5.30；**没有**提到 GPE/GPIO/SD 读卡器/0x6F。**[实测-官方]**
- 因此 BIOS 更新**不太可能是针对性修复**；仍值得做 DSDT 对比，但不能把“刷 BIOS”当默认方案。
- **第一轮静态分析结果（2026-11-27 23:40，只读、未执行）**：
  - 15MB 载荷是 `RT_RCDATA`、名称 `CAB`、长度 `0xE5F4B0`，整体高熵、无 `_FVH/DSDT/SSDT`、不是 zlib/CAB/MSZIP；`inspect_uefi_firmware` 返回 `firmware_volumes: []`。**[观测]**
  - PE 启动路径确实有一个自定义 PRNG-XOR 解密器（4 字节种子 → 3 字 LCG 密钥流 → XOR → 20B 摘要折叠校验），但它服务的是 224B 的 `OPT` 资源，**不是**这 15MB；用 `OPT` 已复现并解出完整配置。**[观测]**
  - `OPT` 配置含 `cek=EE20C052B84BDB068347A1E829072EF0`（16B）；用该 `cek` 直接做 AES-128 ECB/CBC/CTR 或 PRNG-XOR，15MB 头部/尾部均无可识别结构，末块也无 PKCS#7 padding。密钥可能是 KDF/第二阶段子进程/驱动使用。**[观测+推断]**
  - `res_1_1_236291.bin` 位于 `.text`（RVA 0x2C102 / VA 0x42C102），是代码切片，**不是**独立 DLL/驱动资源；之前把它当资源是误判。**[观测]**
  - **未取得 V8.90 DSDT**，所以 `_L6F/AL6F/CAGS/ISME/GPCH/PSW2` 的 ACPI 对比**未执行**；不能声称 V8.90 改了或没改。**[未知]**
- **第二轮静态探针（2026-11-27 23:45，全部负结果）**：
  - `DoUpdate$162$ActRec`（VA 0x455E1B）没有直接代码指针；相邻 `0x402504` 是 `TInterfacedObject` 类型信息。`$162$ActRec` 是 Delphi 装饰化方法 RTTI 名，方法体只能经所属类 VMT 槽位间接定位，当前无法确定所属类。
  - 本 PE 的 RCDATA 只有 `CAB/DVCLAL/OPT/TINPUTBOX/TMSGBOXFORM`，**没有主窗体 DFM**；`ttbFlash` 字符串零命中。推断：带 `ttbFlashButton` 的主界面/刷写器在 15MB `CAB` 内，本 EXE 更像“包启动器”。
  - `CreateProcessW` 唯一调用点 `0x625A37`（`FUN_00625834`）是通用 `cmd.exe` 步骤执行器（`"cmd"` 常量 `0x62C5E8`，配合 `executing/curdir/in/show` 键）；未见把 `CAB`/`BIOS_Package` 作为参数的证据。`DeviceIoControl` 唯一调用点 `0x62446F`，句柄来源未解析。
  - 三个 0x10 对齐的启动缓冲区不是已确认的 PE DLL/驱动：资源名由运行时逐字符构造，后续尺寸判断（96/4/…）与任何 RCDATA 尺寸不匹配；`LoadLibraryW` 调用点未见与这些指针关联。更像 Delphi 运行时字符/字符串表初始化。
  - 全程序 PRNG `0x6077DC` 只有 4 个 xref：2 个在名称表初始化，2 个在已证实的 OPT 路径；**没有第二处用于大缓冲区**。`cek` 与 CAB 的直接关系未证实。
- **停止点**：按批准范围，不再做无依据的解密；15MB 未恢复，`_FVH/DSDT/SSDT` 未检出（是“未解包，无法判断”，不是“不存在”）；V8.90 的 ACPI 对比**未执行**。**[未知]**
- **只有外部数据才能继续**：已装 8.90 机器的 `%COMMONAPPDATA%\dynabook\BIOS_Package` 残留，或 SPI Flash 只读 dump（不写、不刷）；当前没有这些数据。**[计划]**
- **结论**：V8.90 不是当前可用的根因证据；不阻塞 E2/E3 和 GEN0 修复。**[计划]**

---

## 9. 修复方案（按证据，待 E2/E3 后选择）

### F1：若确认 RP08/RTS522A/PSW2

- **优先：禁用该 GPIO pad 的 GPE enable（`GEN=0`）**，而不是反复清 STS：
  - `GEN` 地址：`GADR(group,0x05) + (pin>>5)*4 + 0x20`；bit：`1 << (pin & 0x1F)`；用 `PSW2` 的 group/pin 计算。
  - 该写是**寄存器写**，需 E3 确认地址/位、用户授权、单变量、可回退；不先做 RW1C 盲写。
  - 保留读卡器数据功能；只去掉其 wake/GPE 事件。
  - 具体实现见 `FIX-DESIGN-GPE-0X6F.md`：保留 `_L6F→XL6F`，新增 `_L6F` 包装器复刻 `AL6F + P0L6..P3L6`，最后 `GEN0(PSW2)`；先用“去掉 GEN0 一行”的同一包装器做对照。
- 备选：禁用 RP08 根端口/读卡器 wake（`_PRW`/`_DSW`/`_S0W` 或 PCI PM），保留数据；但 `_PRW` 单独移除可能不够（固件仍使能 0x6F），需与 `GEN` 配合。

### F2：若确认其他 pad

- 同样对该 pad 做 `GEN=0`（或设备 wake 禁用）；不做全局 GPE 屏蔽。

### F3：修 `AL6F`/`CAGS` 的 gating

- 当前 `CAGS` 只在 `ISME` 为真时调用；`ISME` 要求 `STS&GEN`。
- 如果确认是 `GEN=0` 导致 `ISME` 假，单纯加 STS clear 无效；应清 `GEN` 或修正 `ISME` 的判据。
- 如果确认 pad 不在 8 个 GNVS pad 内，需在 `_L6F`/`AL6F` 增加该 pad 的 `ISME/CAGS/GEN` 处理；先只读确认 pad。

### F4：BIOS 8.90

- 若 V8.90 已修 `AL6F/CAGS/GEN/PSW2`，BIOS 更新是最干净的根因修复；本轮不刷写，等你决定。
- 若 V8.90 未修，回到 F1/F2。

### F5：硬屏蔽

- 当前 `_L6F→XL6F` 无 handler 是回退基线；不作为最终方案；最终验证需恢复 `_L6F` 并确认风暴消失。

---

## 10. 安全与验证

- **未确认前不写**：不做 RW1C、不做 `GEN=0`、不写 PCI/MMIO/IO；E2 只读；E3 只读；E4 只读。
- **保留回退**：`Backups/stable-hardmask-20261127-1938/`（config `469ccc87…`）；手机救援 <PHONE_UEFI> 未动；SD EFI 未动。
- **验证**：恢复 `_L6F`（去掉硬屏蔽）后，SCI <30/s、`gpe6F` 静止、`kernel_task` 空闲、功耗/温度正常；3 次 S3、冷启动/重启、显示/Metal/触摸板/电池/存储/USB/音频/网络回归；读卡器数据仍可用。
- **不把屏蔽当根治**：最终必须解释并处理真实源（pad/GEN/设备 wake）。

---

## 11. 给用户/另一个 AI 的问题

1. **E2 已批准**：三阶段插卡→拔卡→插回，每阶段 ≥60s（脚本默认 120s），拔卡前先 `umount`。
2. **V8.90 已确认此前未开始**：已从官方只读下载 `bios_v890.exe`（SHA256 `0da77645…`），静态分析中；禁止刷写。
3. **E3 已批准**：只读 GNVS/GPIO；E2 不能充分定因时直接继续，无需再次询问。
4. **若确认 PSW2/RP08**：用户接受“禁用读卡器 wake、保留读卡器数据”；实际底层寄存器写入仍需单独授权。
5. **S3 暂缓**：先根治 0x6F，再单独验证 `hostBridge.preventSleep`。

---

## 12. 一句话

**手机端做实了“Linux 同源 356–359/s”和“处理链不清源”，但把 `CAGS` 的 RW1C、E1 的 I/O 读取、`_PRW` 判断错了；更关键的是把 `09_gpe_samples` 的 `gpe6F`/`gpe6E` 两行误当成同一 GPE 的 STS/EN，得出“`EN` 缺失=固件使能”的错误解释。** 源码核实：`EN`=硬件 enable 位，`STS`=硬件 status 位，`enabled/disabled`=软件 `enable_for_run`；`20_storm_timeline` 已出现 `gpe6F ... EN STS enabled`，计数 ~360/s。风暴来自**持续电平源 + `_L6F/CAGS` 未停源**，不是“ACPICA 未使能”。现有最强候选仍是 **RP08/RTS522A/PSW2 的 GPIO 持续断言**；下一步用 **E2 物理拔卡** 和 **E3 只读 GNVS/GPIO** 证实，再决定是清 `GEN`、禁设备 wake，还是等 V8.90 BIOS。
