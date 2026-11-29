# B — `soimy/dynabook-g83hs-acpi-fix` 独立审计

> **范围与安全声明**：只读/离线审计。没有编译、加载或运行仓库的硬件修改代码/安装脚本；
> 没有写任何寄存器、EFI/ACPI/BIOS/EC/config，没有重启、没有进入 Linux。只做了只读克隆、
> `git`/文本检查、GitHub API 读取和公开 ACPICA 源码核对。克隆位于
> `phase4/sources/soimy-dynabook-g83hs-acpi-fix/`，未修改。
>
> **证据级别**：**L1** 直接观察（文件/行号/git 元数据/本地原始读数）；**L2** 高置信推断
> （多源一致，或作者自报的实机摘要值）；**L3** 假设/未验证（写明证伪方法）；**L4**
> 已排除/与证据矛盾。未验证的判断标 `[INFERENCE]`。
>
> **本地基线**：dynabook G83/HR，`A010D/0001`，BIOS 8.60，DSDT OEM rev `0x20230620`；
> 当前 macOS 基线为 C（`_L6F→XL6F`），B1 仍为 NO-GO（`phase3/PHASE3-REPORT.md:11-42`）。

---

## 0. 结论（先看这里）

| # | 结论 | 级别 |
|---:|---|---|
| 1 | 审计对象是 `main` 的 `60c2af9909e46d0d44caf79f14fbec770bb59c2f`，commit 时间 **2026-11-18 23:10:59 +0800**，tree `5fee7d5e48557941122087eb07fe07ca9b0525c9`；24 个文件、工作区干净、只有 `main`、无 tag/release/issue；仓库 2026-11-15 创建，0 star/0 fork，单作者，无第三方复现。 | L1 |
| 2 | 所谓 “GPP_E4 精确修复” 不是 `_L6F` handler，也不是 CAGS：它把 **`GPP_E_GPI_GPE_EN` bit4 一次性清零**（GEN0 等价），通过 configfs 动态加载 SSDT 在表加载时执行；Python 只是加载器/读回校验器，systemd 负责生命周期。 | L1 |
| 3 | 精确地址是 `\LPCB + 0x006A014C`（STS）、`+0x20`（EN，即 `0xFD6A016C`）、`\LPCB + 0x006A0AB0`（PADCFG0）；guard 为 `LPCB==0xFD000000`、`GGPE(E4)==0x6F`、`(PADCFG0 & 0x06BE3F00)==0x00080100`；只写 `E4EN`，不写 PADCFG1/HOSTSW/PAD_OWN，不写 PCH GPE0 `0x6F`。 | L1 |
| 4 | `Field (… DWordAcc … Preserve)` 使 1-bit `E4EN` 写入变成 **32-bit read-modify-write**：总线层写整个 EN dword，逻辑上只改 bit4。Python 用 `after == before & ~0x10` / `before \| 0x10` 读回校验，E16/bit16 在兄弟机读回中被保留；但这不是原子操作，且不证明 E16 不会成为下一个源。 | L1/L2 |
| 5 | 仓库的实机证据是**自报摘要 JSON**，不是原始日志：`129.29→0→130.55`、`C3 0.23→50.47%`、安装后三次 10 s `0/0/0`；没有 `gpe6F` 原始计数文件、dmesg、acpidump、`_L6F` 反汇编、构建日志或编译后 AML。因此“兄弟机 GEN bit4 可写且有效”是 **L2**，不是 L1。 | L2 |
| 6 | 睡眠/唤醒：服务启动时 `apply` 清 bit4；睡眠前 `pause` 把 bit4 置 1（恢复固件策略）；唤醒后 `resume` 再清；服务停止 `ExecStopPost=restore` 置 1。它恢复的是 **bit4=1**，不是保存的完整 EN 快照；`PADCFG/PADCFG1/HOSTSW/PAD_OWN` 不保存也不恢复。 | L1/L2 |
| 7 | 失败/并发：`SIGTERM`/`SIGHUP` 有处理，`SIGKILL` 没有；owner 在写前落盘、`flock` 串行化本工具、configfs/`aml_debug_output` 有清理；但 32-bit RMW 非原子，睡眠服务与 6F mask 钩子的先后顺序未定义，两个工具用不同锁，没有多 CPU/并发压力测试。 | L3 |
| 8 | **未测**：E16、S3、wake loss、共享 0x6F 的其他消费者、macOS、BIOS 8.60/其他版本、G83/HR/HU/HV/板 revision、GEN 锁/写失败/部分写/断电回滚、`PADCFGLOCK`、`MISCCFG`、CAGS/STS、level vs latch、长时 awake soak、fresh boot。仓库自己的 `not_yet_verified` 只列了“其他唤醒方式/未来重启后的首次挂起”，并不完整。 | L1（缺失）/L3（影响） |
| 9 | 本地 G83/HR 8.60 的寄存器值与兄弟机一致：`PADCFG0=0x00080102`、`STS=0x14`、`GEN=0x10010`、`HOSTSW_OWN=0x2080`、`PAD_OWN=0`、`LPCB=0xFD000000`、`GGPE(E4)=0x6F`。**AML 内层 guard 在本地静态值上会通过**；但 Python 的 DMI/BIOS/DSDT rev guard 会拒绝本地（`G83/HR`/`8.60`/`0x20230620`）。不要绕过 guard 手动加载 AML。 | L2 |
| 10 | 兄弟机成功不是本地因果证明：G83/HS ≠ G83/HR，8.90 ≠ 8.60，DSDT `0x20240103` ≠ `0x20230620`；同一 `A010D/0001` 基板字符串不证明同一 PCB revision/population。兄弟机只证明“8.90 Linux 上 bit4 可写、清后 6F 降为 0”，不证明本地可写、macOS 可执行、E16/S3/wake 安全。 | L3 |
| 11 | **Phase-3 G3 至少一处说法需要更正**：G3 第 45 行称 “`soimy` README 说同机 macOS 也会出现，需要 OpenCore SSDT 补丁”。本仓库**所有 commit** 都没有 `macOS`/`OpenCore`/`Darwin` 字符串；该 macOS 说法属于派生的 G83/HU 仓库（G3 的 A2），不是本仓库。 | L1/L4 |
| 12 | 净判断：这是目前最强的 **Linux/G83/HS/8.90 兄弟机 GEN bit4 实证**，也是本地 B1 机制/可写性的重要旁证；但它不是 macOS 修复、不是本地 8.60 证明，也没有关闭 E16/S3/wake/shared-6F/失败回滚。**本机 B1 仍 NO-GO；不得直接移植安装器或裸 AML。** | L2/L3 |

**一句话**：仓库把“`GPI_GPE_EN` bit4 清零”做得比 G3 描述的更工程化（owner、读回、systemd 睡眠恢复、
单元测试），但它仍是 **Linux/configfs/systemd 的兄弟机方案**；它的寄存器 guard 在本地会通过，
而它的 Python guard 会拒绝本地——这个“guard 分裂”正是最危险的移植点。

---

## 1. 仓库 provenance 与文件清单

### 1.1 Git 元数据

| 项 | 值 | 来源 |
|---|---|---|
| URL | `https://github.com/soimy/dynabook-g83hs-acpi-fix` | 访问 2026-11-28 |
| 克隆路径 | `E3B-INVESTIGATION/phase4/sources/soimy-dynabook-g83hs-acpi-fix/` | 本地 |
| HEAD | `60c2af9909e46d0d44caf79f14fbec770bb59c2f` | `git rev-parse HEAD` |
| 分支 | `main`（`origin/HEAD -> origin/main`） | `git branch -a` |
| Commit date | `2026-11-18 23:10:59 +0800` | `git log -1` |
| Author | `Shen Yiming <<EMAIL>>` | `git log -1` |
| Subject | `Fix awake GPP_E4 ACPI interrupt storm` | `git log -1` |
| Tree | `5fee7d5e48557941122087eb07fe07ca9b0525c9` | `git rev-parse HEAD^{tree}` |
| 工作区 | clean（`git status --porcelain` 空） | L1 |
| Tags | 无 | `git tag -l` |
| 远程分支 | 仅 `origin/main` | L1 |
| 完整性 | `git fsck` 无错误；201 objects，115 KiB pack | L1 |

`git log -1` 摘要：

```text
60c2af9909e46d0d44caf79f14fbec770bb59c2f
2026-11-18 23:10:59 +0800
Shen Yiming <<EMAIL>>
Fix awake GPP_E4 ACPI interrupt storm

Limit the workaround to the confirmed GPIO event bit and restore the firmware
policy during system sleep. Record the reversible hardware test, the suspend
regression check, and the follow-up trace of the main EC.
```

GitHub API（`https://api.github.com/repos/soimy/dynabook-g83hs-acpi-fix`，访问 2026-11-28）：

| 字段 | 值 |
|---|---|
| `created_at` | `2026-11-15T14:47:35Z` |
| `pushed_at` | `2026-11-18T15:11:08Z` |
| `default_branch` | `main` |
| `size` | 131（KB 量级） |
| `stargazers_count` / `forks_count` | 0 / 0 |
| `open_issues_count` | 0 |
| `releases` | 0 |
| `license` | MIT |
| `archived` / `disabled` / `visibility` | false / false / public |

**含义**：仓库是 2026-11-15 新建、2026-11-18 最后一次推送的单作者项目；没有 issue/PR/release
可供交叉审查，也没有第三方 fork/复现。下面所有“实机验证”都是作者自报，不是独立复现（L2）。

### 1.2 文件清单（24 个）

| 路径 | 作用 | SHA256（前 16 位） |
|---|---|---|
| `README.md` | 英文主指南；根因、安装、验收、删除 | `7df59e357e974cbb…` |
| `README.zh-CN.md` | 中文镜像；技术主张与英文一致 | `f3f682f46f0b9cc7…` |
| `LICENSE` | MIT，Copyright 2026 Shen Yiming | `0fa2d0e864bc0463…` |
| `.gitignore` | 忽略 `build/`、`__pycache__`、`*.pyc` | `84fc43d5a4c0a60c…` |
| `acpi/SSDT-GPPE4.dsl` | GPP_E4 GEN bit4 的 SSDT 源码（read/disable/restore 三变体） | `c523d643a0cb30a3…` |
| `acpi/SSDT-CHRG.dsl` | 无地址 CHRG 命名空间补充（独立问题） | `96fb326664554dc6…` |
| `acpi/manifest.json` | CHRG AML/source hash、睡眠修复 hash、目标元数据 | `734d152c2733facc…` |
| `fix/gpp_e4_fix.py` | GPP_E4 加载器/读回/owner/睡眠动作 | `6b70cd6e3b7ab186…` |
| `fix/sleep_fix.py` | 6F mask/CHRG 的 pre/post 逻辑 | `7cef4bf367942daa…` |
| `fix/dynabook-gpp-e4.service` | 清醒态 oneshot；`ExecStopPost=restore` | `06b1a7c3d53a9e31…` |
| `fix/dynabook-gpp-e4-sleep.service` | 睡眠前 `pause`、唤醒后 `resume` | `7459e84637eda0dd…` |
| `scripts/build_ssdt.py` | 只构建 CHRG SSDT，离线 `acpiexec` 测试 | `644dad8b160b23d9…` |
| `scripts/install_gpp_e4_fix.py` | 构建/安装/状态/删除 GPP_E4 修复 | `d8d0496f662967b5…` |
| `scripts/install_sleep_fix.py` | 安装/检查/删除 CHRG+6F 睡眠修复 | `aed621398539e187…` |
| `tests/test_gpp_e4_fix.py` | owner/pause/resume/restore 的逻辑测试 | `404bd1165d76424d…` |
| `tests/test_sleep_fix.py` | mask 恢复/预存 mask/重复清理测试 | `d729cce8d08274d5…` |
| `tests/test_installer.py` | 安装器拒绝覆盖/失败回滚测试 | `a18a125f8afd71b6…` |
| `tests/fixtures/chrg_namespace.dsl` | 纯模拟 CHRG 命名空间 | `871b6f34aadb073e…` |
| `validation/awake-gpp-e4.json` | GPP_E4 实机摘要（无原始日志） | `434c5960b2ed2dda…` |
| `validation/verified.json` | 睡眠修复实机摘要（无原始日志） | `ee9fa8e0a9f24a7e…` |
| `omarchy/sym.auto-suspend/Service.qml` | 可选 Omarchy 电池闲置挂起插件 | `121bdaa39ccfe090…` |
| `omarchy/sym.auto-suspend/manifest.json` | 插件 manifest | `9a9ea0dd72511c1b…` |
| `prompts/repair.md` / `prompts/repair.zh-CN.md` | 给编码代理的修复提示词 | `0c8f93d36b73b805…` / `9469cdc8d36b7794…` |

我们读了上述全部文件；`acpi/`、`fix/`、`scripts/`、`tests/`、`validation/`、`README` 是核心，
`omarchy/`、`prompts/`、`LICENSE` 也逐行检查。**没有** `build/` 产物、没有 `.aml`、没有
DSDT/SSDT dump、没有原始 `gpe6F` 日志、没有 dmesg/acpidump/lspci、没有 iasl 构建日志。
仓库**没有 C 源码、Makefile、kernel module、udev rules**；硬件写入由 ASL 完成，Python 只负责
加载、读回和生命周期，systemd 负责睡眠钩子。

### 1.3 证据质量（比 G3 的概述更严格）

- **L1（文件事实）**：源码、行号、hash、git 元数据、仓库无 macOS 字符串。
- **L2（作者自报硬件结果）**：`validation/awake-gpp-e4.json` 的数值是“作者说测到了”，
  但没有原始计数器/日志/命令；只能算 L2。仓库的单元测试全部 mock 硬件
  （`tests/test_gpp_e4_fix.py:18` 把 `access` 替换为 `register_access`；
  `tests/test_sleep_fix.py:35-42` mock `GPE`/`boot_id`/`pmc`），不能提升到 L1。
- **L2/L3（AML 行为）**：`SSDT-GPPE4.dsl` 没有离线 `acpiexec` 测试；`scripts/build_ssdt.py`
  只对 CHRG 做模拟（`:52-69`），GPP_E4 只做 iasl 编译 + hash 校验
  （`scripts/install_gpp_e4_fix.py:25-31`）。因此 GPP_E4 的 AML 执行证据只有兄弟机自报，
  加上我们对源码/ACPICA 语义的静态核对。
- **hash 信任锚**：GPP_E4 的三个 AML hash 硬编码在 `fix/gpp_e4_fix.py:25-29`；
  `acpi/manifest.json` 只固定 CHRG 的 AML/source hash 和 `sleep_fix.py` hash
  （`:12-18`），**没有** `gpp_e4_fix.py` 的 hash。GPP_E4 的 Python 运行时本身不是
  hash-pinned；安装器只把当前源码复制并记录其 hash（`scripts/install_gpp_e4_fix.py:34-38`），
  没有与“已实机验证的 Python 版本”比对。AML 是硬锚，Python 逻辑不是。L1 事实 / L3 风险。
- **单一作者、无外部复现**：0 star/0 fork/0 issue；G83/HU 的派生仓库（G3 A2）不是独立验证。
  因此“兄弟机 GEN bit4 可写”最多 L2，不是 L1。

---

## 2. GPP_E_4 精确实现

> 先区分四个层次，后面所有结论都按这四层说：
>
> 1. **GPIO pad GPE 使能**：`GPP_E_GPI_GPE_EN` bit4（本仓库写的）。
> 2. **GPIO pad GPE 状态**：`GPP_E_GPI_GPE_STS` bit4（本仓库只读/记录，不 CAGS）。
> 3. **PCH 共享 GPE 0x6F**：`GPE0_EN/STS` 的 bit7（本仓库 awake 不写；睡眠修复用 sysfs mask）。
> 4. **ACPI handler**：`_L6F`/`AL6F`（本仓库不碰；本地 C 把它 rename 成 `XL6F`）。

### 2.1 地址与 AML 对象

| AML 对象 | 定义（`acpi/SSDT-GPPE4.dsl`） | 地址/宽度 | 本地值 | 说明 |
|---|---|---|---|---|
| `\LPCB` | `:4` `External (\LPCB, FieldUnitObj)` | 32-bit | `0xFD000000` | 本地 DSDT `:9520` 的 PNVA field；guard `:36` 要求精确等于 `0xFD000000` |
| `E4GR` | `:9` `OperationRegion (E4GR, SystemMemory, (\LPCB + 0x006A014C), 0x24)` | `0x24` bytes | — | 覆盖 STS `+0x00` 到 EN `+0x23` |
| `E4ST` | `:12` `E4ST, 32` | `+0x00`，32-bit，read | `0xFD6A014C = 0x00000014` | bit4=1（E4），bit2=1（E2 status-only） |
| `E4ER` | `:14` `Offset (0x20), E4ER, 32` | `+0x20`，32-bit，read | `0xFD6A016C = 0x00010010` | bit4=1（E4），bit16=1（E16） |
| `E4EN` | `:16-21` `Offset (0x20), , 4, E4EN, 1` | `+0x20` bit4，1-bit，write | 同上 | 唯一的硬件写对象 |
| `E4PR` | `:23` `OperationRegion (E4PR, SystemMemory, (\LPCB + 0x006A0AB0), 4)` | 4 bytes | — | PADCFG0 |
| `E4CF` | `:26` `E4CF, 32` | `+0x00`，32-bit，read | `0xFD6A0AB0 = 0x00080102` | guard 用 |
| `E4LG` | `:29-33` | — | — | `Store (…, Debug)` 日志，供 Python 解析 |
| `\GGPE` | `:5` `External (\_SB.GGPE, MethodObj)` | — | `GGPE(0x090E0004)=0x6F` | 固件 AML 的软件映射，不是 `MISCCFG` |

**本地地址核对（L1/L2）**：本地 E3b 读数 `PADCFG0 @0xfd6a0ab0`、`PADCFG1 @0xfd6a0ab4`、
`GPE STS @0xfd6a014c`、`GPE EN @0xfd6a016c`、`HOSTSW_OWN @0xfd6a00bc`、
`PAD_OWN @0xfd6a0040`（`raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:77-84`）。
仓库的 `LPCB + 0x006A014C` / `+0x20` / `+0x006A0AB0` 与本地 `GPCL[14]`/`GADR` 公式一致
（`phase3/PHASE3-REPORT.md:285-291`；`agents/H2-redteam.md:143-151`）。**地址层没有新争议**。

**没有访问的寄存器**：`PADCFG1`（`0xAB4`）、`HOSTSW_OWN`（`0xBC`）、`PAD_OWN`（`0x40`）、
`PADCFGLOCK`/`PADCFGLOCKTX`、`REVID`/`PADBAR`、`GPI_IS`/`GPI_IE`、PCH `0x186D`/`0x187D`
都不在 SSDT 的 `OperationRegion`/`Field` 里。它们的值/写保护不在本仓库的 guard 内。

### 2.2 Guard：它证明了什么、没证明什么

`acpi/SSDT-GPPE4.dsl:36-39`：

```asl
If (\LPCB == 0xFD000000)
{
    // Check the native GPE route and GPIO input/level/SCI configuration.
    If ((\_SB.GGPE (0x090E0004) == 0x6F) && ((E4CF & 0x06BE3F00) == 0x00080100))
    {
```

| 检查 | 代码 | 证明 | 不证明 |
|---|---|---|---|
| PCH base | `\LPCB == 0xFD000000` | 这是它认识的 TGL-LP LPCB 基址 | 不证明该 GPIO community 属于本板/未被重映射 |
| 2-tier 路由 | `GGPE(0x090E0004) == 0x6F` | 固件 AML 的 `GEI/GED` 软件映射把 E4 归到 0x6F | **不证明硬件 `MISCCFG` 路由**；`GGPE` 只是 DSDT 方法（本地 `DSDT.dsl:10431-10464`） |
| pad 配置 | `(E4CF & 0x06BE3F00) == 0x00080100` | `PMODE=0`、`TXDIS=1`、`RXDIS=0`、`ROUTE_SCI=1`、`RXEVCFG=level`、`RXINV=0`、其它 route 位为 0 | 不检查 `RXSTATE`（bit1）、`PADCFG1` 的 pull/INTSEL、`HOSTSW_OWN`、`PAD_OWN`、`PADCFGLOCK`、`STS` |
| `LPCB` 符号 | `External (\LPCB, FieldUnitObj)` | 本地 DSDT 确有 `LPCB` field（`:9520`） | 不证明其它 DSDT/OS 也有；macOS 符号解析未知 |

**关键推论**：

1. **Guard 是“寄存器形态” guard，不是“所有权/来源” guard**。它不读
   `HOSTSW_OWN`/`PAD_OWN`，所以在一个 host-owned 或 CSME-owned 的 pad 上也可能通过；
   本地恰好是 `HOSTSW_OWN=0x2080`（bit4=0）、`PAD_OWN=0`（`e3b.txt:82-83`），但这不是
   仓库代码证明的，是本地事实。
2. **Guard 不检查 `E4ST` bit4**。它记录 `status`（`:42`），但 Python 只要求
   `before/status/after` 三个日志都存在（`fix/gpp_e4_fix.py:104-106`），
   **不比较 `status` 的 bit4**。因此即使 E4 当前没有断言，它也会清 GEN；
   这本身无害，但也说明“清 bit4 成功”不等于“E4 是 6F 的源”。
3. **Guard 不检查 6F 速率**。`apply` 成功后只校验 EN 读回
   （`fix/gpp_e4_fix.py:128-131`）；如果 6F 是别的 pad/别的源驱动的，脚本仍会报告
   `e4_enabled:false`。真正的“129→0”来自人工 10 s 采样，不是工具的成功判据。
4. **`GGPE` 不是 `MISCCFG`**。本地 H2 明确把“硬件路由未读”列为因果缺口
   （`agents/H2-redteam.md:178-185`）。兄弟机的 129→0 A/B 是强经验证据，但不是
   `MISCCFG` 读回证明。

**本地静态值是否通过 AML guard？** 是（L2，静态推断）：

- `LPCB=0xFD000000`（`e3b-pad/e3b.json` `addresses.lpcb=4244635648`）；
- `PADCFG0=0x00080102`，`& 0x06BE3F00 = 0x00080100`（`e3b.txt:78`）；
- `GGPE(0x090E0004)=0x6F`（`agents/H2-redteam.md:93-94`；`phase3/PHASE3-REPORT.md:285-291` 的因果链）。

这意味着：**如果绕过 Python、把 `GPPE4-disable.aml` 直接写进本地 Linux 的 configfs，
AML 内层 guard 很可能通过并真的清 bit4**。这正是不能“只拿裸 AML 来试”的原因；
本地写入仍需单独授权和完整前置检查（B1 目前 NO-GO）。

### 2.3 位操作与 32-bit read-modify-write

`acpi/SSDT-GPPE4.dsl:43-48`：

```asl
#ifdef E4_DISABLE
    Store (Zero, E4EN)
#endif
#ifdef E4_RESTORE
    Store (One, E4EN)
#endif
```

- `E4EN` 是 `E4GR` 内的 **1-bit field**，位于 `+0x20` 的 bit4。
- `Field` 的访问规则是 `DWordAcc`（4-byte access）+ `NoLock` + `Preserve`。
- ACPICA 对 `Preserve` 的实现是：读取包含该 field 的整个 access unit（这里是 32-bit dword），
  用 mask 合并新值，再写回整个 dword。见 ACPICA
  `source/components/executer/exfldio.c:611-633`（master，访问 2026-11-28）：
  `AML_FIELD_UPDATE_PRESERVE` 分支先 `AcpiExFieldDatumIo(... ACPI_READ)`，再
  `MergedValue |= (CurrentValue & ~Mask)`，最后 `ACPI_WRITE`。
- 因此总线层实际发生的是 **`0xFD6A016C` 的 32-bit read + 32-bit write**，mask=`0x00000010`；
  逻辑上 bit4 变为 0/1，其他位按读回值写回。它不是单比特 `OUT`/`IN`，也不是
  “只写 bit4、其它位完全不触碰”的硬件原子操作。
- 同一 `E4GR` 里还有 `E4ST`（STS）和 `E4ER`（EN）两个 32-bit 读 field；`E4EN` 与 `E4ER`
  重叠。读 `E4ER` 是 32-bit 读；写 `E4EN` 是 32-bit RMW。没有写 `E4ST`。

**Python 的读回校验**（`fix/gpp_e4_fix.py:128-131`）：

```python
before = result['before']
expected = {'read': before, 'disable': before & ~MASK, 'restore': before | MASK}[mode]
if result['after'] != expected:
    raise RuntimeError(...)
```

- `MASK = 1 << 4`（`:24`）。
- `disable` 期望 `before & ~0x10`；`restore` 期望 `before | 0x10`。
- 这能证明“在本次读回里，除 bit4 外的位没有变”；不能证明“写是原子的”或
  “别的 agent 不会在 read 和 write 之间改其它位”。
- 如果寄存器有 W1C/只读位，32-bit 写回可能产生副作用；`GPI_GPE_EN` 在 Intel TGL
  是每 pad 的 RW 使能位（L2，来自 sibling 读回与 EDK2/Linux 语义），但没有本仓库的
  `PADCFGLOCK`/W1C 读回证据。**理论风险，标 L3**。
- `restore` 不是“恢复保存的原值”，而是“把 bit4 置 1”。`tests/test_gpp_e4_fix.py:38-40`
  明确显示：当前 `0x10080`（另一个 owner 改了 bit7）经 `restore` 变成 `0x10090`，
  即 `OR 0x10`，不是恢复 `0x10010`。所以：
  - 若原 bit4=1（本工具接管的唯一情况），`restore` 等价于恢复 bit4；
  - 若别的工具把 bit4 清 0，`restore` 会把它重新置 1（覆盖别的 owner）；
  - 若别的位变了，`restore` 保留当前值，不恢复原快照。
  这与 README `:93` 的“restores the original bit”在 bit4 语义上一致，但不是完整 EN 恢复。

### 2.4 GEN0 vs CAGS vs PCH 0x6F mask

| 机制 | 本仓库 | 本地 B1 | 说明 |
|---|---|---|---|
| **GEN0**：清 `GPI_GPE_EN` bit4 | **是**，SSDT 顶层 `Store(Zero,E4EN)`，表加载时一次 | 是，`GEN0(0x000E0004)` 在 `_L6F` wrapper 内按需调用 | 本仓库是“开机后一次清、awake 期间保持”；B1 是“每次 `_L6F` 清” |
| **CAGS**：清 `GPI_GPE_STS` bit4（W1C） | **否**；`E4ST` 只读/记录（`:42`） | 可选；B1 设计里有 CAGS | 本仓库不处理 STS；若 STS 仍为 1，睡眠前 `pause` 重新使能 GEN 会立刻再触发 0x6F |
| **PCH GPE0 0x6F EN/STS** | **否**（awake 不碰）；睡眠修复用 sysfs `mask`/`unmask` 6F | 否；C 用 `_L6F→XL6F` | 本仓库 awake 时让共享 0x6F 保持 enabled/unmasked；睡眠时由 `sleep_fix` 全局 mask |
| **`_L6F` handler** | **否**；不定义/不替换 | B1 是 `_L6F` wrapper | 本仓库不依赖 `_L6F` 执行；它把 E4 从 OR 中移除 |
| **`PADCFG0`/`PADCFG1`/`HOSTSW`/`PAD_OWN`** | 只读 `PADCFG0`；其余不访问 | B1 也不写 | 不改变 pin mux/pull/ownership |
| **`E16`/bit16** | 保留（读回校验），不处理 | B1a 保留 bit16；H2 认为不足 | 两者都没有 E16 的 PADCFG/STS/所有权数据 |

**结论**：本仓库是 **GEN0 等价的一次性 bit4 清除**，不是 CAGS，也不是 PCH GPE mask；
它和本地 B1 的“GEN0”在寄存器层同型，但部署层完全不同（configfs/systemd vs OpenCore SSDT/`_L6F`）。

### 2.5 加载器、动作与“一次性”语义

`fix/gpp_e4_fix.py` 的核心流程：

1. `main()` 要求 root，参数是 `apply|pause|resume|restore|status`
   （`:157-160`）；`SIGTERM`/`SIGHUP` 转 `InterruptedError`（`:153-154`）。
2. 打开 `/run/dynabook-gpp-e4/lock` 并 `flock(LOCK_EX)`（`:166-167`）；先
   `restore_debug()`（`:168`）；`pause/resume/restore` 在无 owner/group 时直接返回
   （`:169-170`）。
3. `verify_machine()`（`:171`）检查 DMI/BIOS/DSDT/iomem/GPE 状态（见 §3.1）。
4. `read_payloads()` 从安装目录读 `GPPE4-{read,disable,restore}.aml`，逐个比对
   `AML_HASHES`（`:25-29`、`:50-55`）。
5. 如果 `/sys/kernel/config` 不存在，`modprobe acpi_configfs`（`:173-174`）。
6. `cleanup_group(payloads)` 清理同名的旧 configfs group（`:175`）。
7. `change(action, payloads)`（`:176`）：
   - `status` → `access('read')`；
   - `apply` → 若未 owner，先 `access('read')`；若 bit4=0，直接返回（不接管）；
     否则写 `OWNER`（boot_id），再 `access('disable')`；
   - `pause` → 若 owner，`access('restore')`（置 1）；
   - `resume` → 若 owner，`access('disable')`（清 0）；
   - `restore` → 若 owner，`access('restore')`（置 1），然后删 `OWNER`。
8. `access(mode)`（`:109-132`）：
   - 打开 `/dev/kmsg`，`lseek` 到末尾；
   - `GROUP.mkdir()`（固定名 `dynabook_gpp_e4`）；
   - 保存/打开 `aml_debug_output`；
   - 把 AML 写进 `GROUP/aml`（configfs 触发表加载，AML 顶层 `If` 执行）；
   - 从 `/dev/kmsg` 解析 `GPPE4FIX before/status/after 0x…`；
   - `finally` 恢复 `aml_debug_output`、`GROUP.rmdir()`；
   - 校验 `after` 与期望值。
9. 打印 JSON：`action`、`owned`、`e4_enabled`、`before/status/after`（`:177-180`）。

**重要语义**：

- AML 的 `If`/`Store` 是 **表加载时执行一次**，不是常驻 handler；`access` 结束后
  `GROUP.rmdir()` 卸载表（`:125`）。硬件 bit 保持最后写入的状态，但没有任何 AML
  继续“看守”它。
- 因此 `apply` 是 **one-shot**：如果之后 firmware/S3/另一个工具把 bit4 重新置 1，
  服务不会自动发现/重清，除非 `resume`/`restart`/`apply` 再跑一次。
- `status` **不是纯只读**：它会 `GROUP.mkdir()`、写 `aml`、临时打开
  `aml_debug_output`（`:113-119`）。它不写 `E4EN`（`read` 变体没有 `E4_DISABLE`/`E4_RESTORE`），
  但会加载/卸载一个 SSDT 并改内核参数。L1。
- 裸 AML 比 Python 更宽松：AML 只检查 `LPCB`/`GGPE`/`PADCFG0`；Python 才检查
  DMI/BIOS/DSDT/iomem/GPE 状态。**不要绕过 Python 直接加载 AML**（见 §6）。

---

## 3. 睡眠/唤醒、生命周期与失败路径

### 3.1 Python 的机器 guard（强，但只覆盖它认识的机器）

`fix/gpp_e4_fix.py:33-47`：

| 检查 | 期望 | 本地 G83/HR 8.60 | 结果 |
|---|---|---|---|
| `product_name` | `dynabook G83/HS` | `dynabook G83/HR` | **拒绝** |
| `board_name` | `A010D/0001` | `A010D/0001` | 通过 |
| `bios_version` | `Version 8.90` | `Version 8.60` | **拒绝** |
| DSDT OEM ID | `TOSHIB` | `TOSHIB` | 通过 |
| DSDT OEM Table ID | `A010D` | `A010D` | 通过 |
| DSDT OEM rev | `0x20240103` | `0x20230620` | **拒绝** |
| DSDT compiler | `INTL 0x20191018` | `INTL 0x20191018` | 通过 |
| DSDT checksum | `sum(dsdt) % 256 == 0` | 通过（本地 DSDT 有效） | 通过 |
| `/proc/iomem` | `fd6a0000-fd6affff : INT34C5:00` | 本地有 INT34C5 窗口 | 通过 |
| `gpe6F` | 不含 `invalid` | 本地 OEM Linux 为 `STS enabled unmasked` | 通过（OEM ACPI） |
| `gpe6E` | 含 `unmasked` | 本地 EC 6E unmasked | 通过 |

`fix/sleep_fix.py:62-75` 的 `native_info()` 同样检查 `product_name`/`bios_version`/
DSDT OEM rev/compiler/checksum、`gpe6F` not invalid、`gpe6E` unmasked；`scripts/install_sleep_fix.py:75-80`
另外要求 `[s2idle]`。

**结论**：Python 层是 **G83/HS + 8.90 + DSDT 0x20240103** 的硬 guard；本地会被三处拒绝
（型号/BIOS/DSDT rev）。这是安全特性，不是 bug；但也意味着**本仓库不是本地 8.60 的可执行修复**。
AML 层没有 DMI/DSDT rev 检查；它只认 `LPCB`/`GGPE`/`PADCFG0`。这个“Python 严、AML 松”的分裂
是移植时最需要警惕的地方。

### 3.2 生命周期表

| 阶段 | 动作 | 代码 | 硬件效果 | 是否恢复原值 |
|---|---|---|---|---|
| 服务启动（boot/multi-user） | `apply` | `dynabook-gpp-e4.service:9` → `gpp_e4_fix.py:138-144` | 若 bit4=1：写 owner，清 bit4=0；若已 0：不接管、不写 | 不适用（尚未改） |
| 睡眠前 | `pause` | `dynabook-gpp-e4-sleep.service:11` → `gpp_e4_fix.py:145-147` | 若 owner：置 bit4=1（恢复固件策略） | 只恢复 bit4=1，不恢复完整 EN 快照 |
| 唤醒后 | `resume` | `dynabook-gpp-e4-sleep.service:12` → `gpp_e4_fix.py:147` | 若 owner：清 bit4=0（重新应用修复） | 不适用（重新禁用） |
| 服务停止 | `ExecStopPost=restore` | `dynabook-gpp-e4.service:10` → `gpp_e4_fix.py:145-150` | 若 owner：置 bit4=1，删 owner | 只恢复 bit4=1 |
| 安装/卸载 | `runtime('restore')` | `scripts/install_gpp_e4_fix.py:102` | 若 owner：置 bit4=1 | 只恢复 bit4=1 |
| 错误/异常 | `access` 的 `finally` + `ExecStopPost` | `gpp_e4_fix.py:121-126`、`:89-95` | 恢复 `aml_debug_output`、删 group；若已写则 owner 留待 restore | 取决于错误发生点；读回失败时写已发生 |
| `SIGTERM`/`SIGHUP` | `InterruptedError` | `gpp_e4_fix.py:153-154` | `finally` 清理；异常退出 | 同上 |
| `SIGKILL` | 无处理 | — | 锁释放；configfs group/`aml_debug_output` 可能残留；bit 保持最后状态 | 无自动恢复；下次运行/重启处理 |
| 重启/断电 | `/run` 清空；寄存器复位 | — | 新 boot 由服务重新 `apply` | 不依赖旧状态；但 `fresh_boot_tested:false` |
| `acpi_configfs` 模块卸载 | 表可能被移除 | — | bit 保持最后写入值 | 无自动 restore |

**“模块 load/unload”**：这不是 kernel module；是 configfs 动态 SSDT。`access` 每次
`GROUP.mkdir()` → 写 `aml` → `GROUP.rmdir()`；表不常驻。`acpi_configfs` 模块只在
`/sys/kernel/config` 不存在时 `modprobe`（`:173-174`）。`sleep_fix` 的 `SSDT-CHRG` 则是
加载后保留在 configfs group 里（`fix/sleep_fix.py:87-98`），直到 `--remove`
（`scripts/install_sleep_fix.py:138-141`）；这与 GPP_E4 的一次性表不同。

### 3.3 睡眠顺序与竞态（新增发现）

`fix/dynabook-gpp-e4-sleep.service`：

```ini
After=dynabook-gpp-e4.service
Before=sleep.target
PartOf=sleep.target
StopWhenUnneeded=yes

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=... gpp_e4_fix.py pause
ExecStopPost=... gpp_e4_fix.py resume
```

`fix/sleep_fix.py` 的 6F mask 由 `system-sleep` 钩子
（`scripts/install_sleep_fix.py:45` 安装的 `/usr/lib/systemd/system-sleep/90-dynabook-gpe6f`）
在 `systemd-suspend.service` 的 pre/post 阶段执行。两者的关系：

- `dynabook-gpp-e4-sleep.service` 是 `Before=sleep.target`；
- `systemd-suspend.service` 也是 `Before=sleep.target`，并运行 `system-sleep` 钩子；
- **两者之间没有 `Before=`/`After=` 约束**。

因此有两种可能顺序（L3，未在仓库中测量）：

1. **6F mask 先**：先 `mask 6F`，再 `pause` 置 bit4=1。睡眠期间 6F 已屏蔽，安全。
2. **pause 先**：先置 bit4=1，再 `mask 6F`。如果 `E4ST` 仍为 1（本仓库不 CAGS），
   在这段窗口里 0x6F 会立刻重新触发（352/s 或 129/s 的软件环），可能造成睡眠入口的
   CPU 活动/延迟，极端情况下在 mask 生效前触发 SCI/唤醒。窗口可能只有毫秒级，但没有
   `pause`/`mask` 的时间戳证据。

唤醒侧对称：

1. **resume 先**：先清 bit4，再 unmask 6F；安全。
2. **unmask 先**：先恢复 6F，再清 bit4；窗口内 E4 仍使能，可能立刻风暴。

仓库的 `validation/awake-gpp-e4.json:29-39` 只记录
`e4_enabled_before_sleep:true`、`e4_enabled_after_resume:false`、
`shared_6f_mask_restored:true`，**没有** `pause`/`mask`/`resume`/`unmask` 的时间戳或
窗口内 `gpe6F` 计数。所以“睡眠恢复流程正确”是 L2，顺序竞态是 L3。

### 3.4 Crash/kill、错误与回滚

**做得好的部分（L1/L2）**：

- `OWNER` 在写 bit4 **之前**落盘（`fix/gpp_e4_fix.py:139-144`），所以即使写后读回丢失，
  仍能 `restore`；`tests/test_gpp_e4_fix.py:51-65` 覆盖“lost readback”。
- `OWNER` 带 boot_id；跨 boot 的 owner 不会误恢复（`owned()` `:67-71`；
  `tests/test_gpp_e4_fix.py:67-73`）。
- `apply` 若发现 bit4 已 0，不接管、不写（`:140-142`；`tests/test_gpp_e4_fix.py:43-49`），
  避免把别人的 disable 当成自己的。
- `access` 的 `finally` 恢复 `aml_debug_output` 并删 configfs group（`:121-126`）；
  `main` 每次启动先 `restore_debug()`（`:168`），能清理上次崩溃留下的 debug 状态。
- `restore` 只在 owner 存在时动作；`restore` 成功后删 owner（`:145-150`）。
- `tests/test_sleep_fix.py` 覆盖取消/失败挂起后的 mask 恢复、预存 mask 保留、重复清理、
  跨 boot 不误 unmask（`:55-83`）。
- `tests/test_installer.py` 覆盖改源码拒绝、已有文件不覆盖、失败自检回滚、被修改安装不执行
  （`:44-93`）。

**不足/未测（L3）**：

1. **`SIGKILL`**：没有 handler；`finally` 不会执行。可能留下：
   - configfs group（`dynabook_gpp_e4`）残留；
   - `aml_debug_output=1` 残留（下次 `main` 的 `restore_debug()` 会恢复，但如果不再运行就一直 1）；
   - bit4 已清且 owner 存在（下次 restore 可恢复）；或 bit4 未变但 owner 存在（apply 在写前中断）。
   仓库没有 kill -9/断电测试。
2. **32-bit RMW 非原子**：`DWordAcc/Preserve` 是 read→merge→write；如果 SMM/EC/另一 CPU
   在中间改 bit16/其它位，写回会覆盖；读回会报错，但**写已经发生**。`restore` 只置 bit4，
   不会恢复被覆盖的其它位。没有并发压力测试。
3. **写失败/锁**：没有读 `PADCFGLOCK`/`PADCFGLOCKTX`；如果 GEN bit4 被锁，写可能无效；
   `access` 的读回会 mismatch 并 raise，但不会自动重试/回滚其它位。兄弟机证明 8.90 可写，
   不等于本地 8.60 可写，也不等于锁位为 0。
4. **configfs/AML 残留**：`cleanup_group` 只接受“内容等于三份已知 payload 之一”的 group
   （`:74-85`）；如果上次 `aml` 写入被截断/损坏，group 内容不匹配，`cleanup_group` 会
   raise，工具被卡住，需要人工 `rmdir`。没有测试。
5. **`GROUP.rmdir()` 失败**：`access` 的 `finally` 调用 `cleanup_group`；如果表仍被引用/
   rmdir 失败，异常会传播；bit 已写，owner 可能已写。没有测试。
6. **`read_receipt` 丢消息**：从 `/dev/kmsg` 非阻塞读到 EAGAIN 就停（`:94-106`）；
   如果 AML 日志延迟/被 rate-limit，可能缺 `before/status/after`，工具报错。没有测试。
7. **`aml_debug_output` 全局竞态**：如果另一个进程同时改这个参数，`restore_debug` 可能
   覆盖它；没有锁。低风险，L3。
8. **systemd 单元失败/顺序**：如 §3.3；没有 `Before=systemd-suspend.service` 或
   `After=` 约束；没有失败重试；`ExecStopPost` 是否在 `SIGKILL`/unit failure 时可靠执行
   未在仓库中测试。
9. **安装回滚的边缘**：`install_gpp_e4_fix.install()` 在写 record 后 `verify_record()`；
   如果此时某个文件缺失/被改，`except` 调 `remove()`，而 `remove()` 又先 `verify_record()`，
   可能再次失败，留下部分文件；没有测试。硬件层面无影响，但清理不干净。
10. **完整 EN 恢复**：没有保存 `before` 的完整 32-bit 值；`restore` 是 `OR 0x10`。
    如果别的 agent 改了 bit16/其它位，`restore` 不会恢复。`tests/test_gpp_e4_fix.py:38-40`
    的 `0x10090` 就是证明。

### 3.5 多 CPU/线程与锁

- `gpp_e4_fix.py` 用 `/run/dynabook-gpp-e4/lock` + `flock` 串行化自己的
  `apply/pause/resume/restore/status`（`:166-167`）；`sleep_fix.py` 用
  `/run/dynabook-sleep/lock`（`:166-167`）。**两个工具不共享锁**。
- `gpp_e4_fix` 的硬件操作是全局 MMIO，不是 per-CPU 状态；`flock` 只防止本工具的多进程
  并发，不防 SMM/EC/firmware/其它驱动。
- 32-bit RMW 没有硬件原子性；多 CPU 上如果另一个 agent 同时改 EN，可能丢更新；
  读回只能检测，不能阻止。
- `aml_debug_output` 是全局 sysfs 参数；多进程同时用会互相覆盖。
- 没有 CPU affinity/多线程测试；没有“apply 与 pause 并发”“pause 与 6F mask 并发”的测试。
  systemd 通常串行，但没有显式 `Conflicts`/`Before` 保证。

### 3.6 它假设了什么（BIOS/board/OS）

| 假设 | 证据 | 本地是否成立 |
|---|---|---|
| 机器是 `dynabook G83/HS` | `gpp_e4_fix.py:35`、`README.md:5` | 否（G83/HR） |
| 基板 `A010D/0001` | `gpp_e4_fix.py:36`、`manifest:4` | 是（字符串） |
| BIOS `Version 8.90` | `gpp_e4_fix.py:36`、`sleep_fix.py:65` | 否（8.60） |
| DSDT OEM rev `0x20240103` | `gpp_e4_fix.py:42`、`manifest:7` | 否（0x20230620） |
| `LPCB==0xFD000000` | `SSDT-GPPE4.dsl:36` | 是（L1） |
| `GGPE(E4)==0x6F` | `SSDT-GPPE4.dsl:39` | 是（L2） |
| `PADCFG0` 形态 | `SSDT-GPPE4.dsl:39` | 是（L1） |
| GEN bit4 可写/未锁 | 兄弟机实测；未读 `PADCFGLOCK` | **未证**（本地 B1 NO-GO） |
| 保留 bit16 就够 | `gpp_e4_fix.py:129` | **未证**（E16 未表征） |
| E4 是 6F 的唯一/主要源 | 兄弟机 129→0；本地只扫过 GPCL 18 组 | 本地 L3 |
| 共享 0x6F 只服务已知 PCIe/PEG | `README.md:60`、`prompts/repair.md:63` | 未枚举 |
| EC 是 0x6E 且必须 unmasked | `gpp_e4_fix.py:46`、`sleep_fix.py:72` | 是（本地 EC 6E） |
| 系统是 Linux + systemd + configfs | `fix/*.service`、`gpp_e4_fix.py:21` | 否（macOS） |
| ACPICA `Preserve` = 32-bit RMW | ACPICA `exfldio.c:611-633` | 是（Linux ACPICA） |
| 表加载时执行顶层 AML | 设计 + 兄弟机日志 | Linux 是；macOS 未知 |
| `s2idle` | `sleep_fix.py:104`、`install_sleep_fix.py:78` | 本地是 S0ix，但 macOS 无 `mem_sleep` |

---

## 4. 仓库**没有**测试/没有证明什么

> 这一节只列“仓库内没有证据”的项；有些是作者明确承认，有些是完全没有提及。
> “未测”本身是 L1（文件里没有）；其影响是 L3（未验证）。

| # | 未测项 | 仓库内证据 | 影响 |
|---:|---|---|---|
| 1 | **E16/bit16** | `SSDT-GPPE4.dsl:39-49` 不读 E16 PADCFG/STS；`gpp_e4_fix.py:129` 只要求 bit16 保留；`validation/awake-gpp-e4.json:14-16` 显示 `GEN=0x10010→0x10000`；README 无 E16 | 保留 bit16 只保证“不被本修复清掉”，不保证 E16 不会断言；E16 一旦 `STS&GEN=1`，0x6F 仍可风暴。B1a 同型缺口 |
| 2 | **S3 vs S0ix** | `validation/verified.json:110` `s3_power_comparison_performed:false`；`README.md:146` “not a measured S3 comparison”；`sleep_fix.py:104` 要求 `[s2idle]` | S3 下 GPIO community 可能掉电/重初始化；GEN 可能被固件重写；`pause/resume` 无 `_WAK` hook；没有 S3 测试 |
| 3 | **Wake loss** | `validation/awake-gpp-e4.json:17` `board_signal_identified:false`；`README.md:93` “physical function … unknown”；`README.md:146` 其他唤醒方式未验证 | 不知道 E4 是否连到 wake/IRQ/strap；awake 清 GEN 会压制 E4 的 ACPI 通知；睡眠前虽恢复 bit4，但无法证明 E4 wake 仍可用/是否被需要 |
| 4 | **共享 0x6F 的其他消费者** | `README.md:60` “PCIe/PEG wake through 6F is restricted during sleep”；`prompts/repair.md:63` 明确 tradeoff；无设备枚举 | 睡眠 `mask 6F` 会屏蔽所有 0x6F 源，不只 E4；可能丢失 NVMe/PCIe/PEG 等 wake；仓库没有列出/测试 |
| 5 | **macOS** | 所有 commit 无 `macOS`/`OpenCore`/`Darwin` 字符串；`fix/*.service`、configfs、`/dev/kmsg`、`aml_debug_output` 都是 Linux | AppleACPIPlatform 是否执行顶层 AML、是否能解析 `\LPCB`/`\GGPE`、是否允许 SystemMemory 写、是否在 boot 后重新使能 GEN，全部未知；没有 macOS 补丁 |
| 6 | **BIOS 版本** | `gpp_e4_fix.py:35-38` 精确 8.90；`README.md:5,40`；无 8.60/8.80/8.70 | 本地 8.60 被拒绝；8.90 在兄弟机仍受影响（G3），所以 8.90 不是修复；8.60 的 GEN 可写性未证 |
| 7 | **板 revision/型号** | `gpp_e4_fix.py:35-36` 精确 G83/HS + A010D/0001；`README.md:91`；无 G83/HR/HU/HV/X30L-J | 同一 `A010D/0001` 字符串不证明同一 PCB revision/population；本地 G83/HR 不在支持列表 |
| 8 | **失败回滚（硬件）** | 有 owner/readback/ExecStopPost/单元测试；但没有 GEN 锁/写失败/部分写/断电/kill -9 注入 | 写失败/被锁时，读回会 raise，但写已发生；`restore` 只置 bit4，不恢复其它位；没有“失败即回 C”的自动机制 |
| 9 | **`PADCFGLOCK`/`PADCFGLOCKTX`** | 未读；`gpp_e4_fix.py` 无 lock register | 不知道 GEN bit4 是否被 PADCFG 锁影响；兄弟机可写≠本地可写 |
| 10 | **`MISCCFG`/硬件路由** | 未读；guard 用 `GGPE` 软件映射；本地 H2 也指出这个缺口 | `GGPE(E4)=0x6F` 是 AML 映射，不证明硬件 2-tier 路由；兄弟机 129→0 是经验证据，不是路由读回 |
| 11 | **CAGS/STS** | `E4ST` 只读/记录；无 `Store` 到 STS | STS bit4 可能保持 1；睡眠前 `pause` 重新使能 GEN 时会立刻再触发 0x6F；没有测试/讨论 |
| 12 | **level vs latch / 极性** | guard 检查 `RXEVCFG=level`、`RXINV=0`；无高频 RX 采样；`validation` 只写 “level-high” | 不能区分“持续高”与“一次性锁存”；如果是 latch，清 GEN 仍能停 6F，但对 wake/功能判断不同；active-low 情况被 guard 排除，未测试 |
| 13 | **长时 awake soak** | 10 s 窗口 + 安装后 3×10 s；无小时级 awake 采样 | 不能证明 E4 之外没有其它 0x6F 源在稍后出现；不能证明 `gpe6F=0` 持久 |
| 14 | **6F 速率作为成功判据** | `gpp_e4_fix.py` 只校验 EN 读回；`status` 只打印 `e4_enabled`；无 `gpe6F` 读取 | `e4_enabled:false` 不代表 6F 已停；如果源不是 E4，工具仍“成功” |
| 15 | **Fresh boot** | `validation/awake-gpp-e4.json:44` `fresh_boot_tested:false`；`enabled_at_boot:true` | `systemctl enable` 后的首次启动顺序、configfs mount、服务启动时机未实测 |
| 16 | **其他物理唤醒方式** | `validation/verified.json:54-57` `not_yet_verified`；`README.md:146` | 只测了合盖/开盖（EC 6E）和一次疑似鼠标唤醒；E4/6F 相关 wake 未测 |
| 17 | **多 CPU/并发** | 无 affinity/并发测试；两个工具不同锁 | 32-bit RMW 可能丢更新；`pause`/`mask` 顺序竞态；`aml_debug_output` 全局竞态 |
| 18 | **完整 EN 快照恢复** | `restore` 是 `Store(One,E4EN)`；`tests/test_gpp_e4_fix.py:38-40` 显示 OR | 不是“保存 before、恢复 before”；只恢复 bit4=1；其它位保留当前值 |
| 19 | **物理网络/E4 功能** | `board_signal_identified:false`；无 boardview/continuity | 无法判断清 E4 会丢失什么功能；本地候选 #1（指纹辅助）仍是 L3 |

**仓库自己承认的缺口**（`README.md:146`、`validation/verified.json:54-57`）只有
“其他物理唤醒方式”和“未来重启后的首次挂起”；**没有**列出 E16、S3、共享 6F、macOS、
BIOS/board 版本、失败回滚。我们的清单比仓库自述更完整。

---

## 5. 与本地 G83/HR 事实的对比

### 5.1 事实表

| 事实 | 兄弟机（仓库目标） | 本地 G83/HR | 相同？ | 证据 |
|---|---|---|---|---|
| 销售型号 | `dynabook G83/HS` | `dynabook G83/HR` | 否 | 仓库 `README.md:5`；本地 `phase3/A3-board-identity.md:53,67` |
| 基板字符串 | `A010D/0001` | `A010D/0001` | 字符串相同 | 仓库 `gpp_e4_fix.py:36`；本地 A3 |
| BIOS / EC | 8.90 / 未给 | 8.60 / 5.20 | 否 | 仓库 `README.md:5`；本地 A3 `:53` |
| DSDT OEM rev | `0x20240103` | `0x20230620` | 否 | 仓库 `gpp_e4_fix.py:42`、`manifest:7`；本地 `Captures/.../DSDT.dsl:15-21` |
| DSDT compiler | `INTL 0x20191018` | `INTL 0x20191018` | 是 | 仓库 `gpp_e4_fix.py:42`；本地 DSDT 头 |
| `LPCB` | 期望 `0xFD000000` | `0xFD000000` | 是 | 仓库 `SSDT-GPPE4.dsl:36`；本地 `e3b.json` `addresses.lpcb` |
| `PADCFG0` | 仓库未直接给值；guard 固定 masked 位 | `0x00080102` | 本地满足 | 仓库 `SSDT-GPPE4.dsl:39`；本地 `e3b.txt:78` |
| `PADCFG1` | 仓库未读 | `0x00000030` | 未知 | 本地 `e3b.txt:79` |
| `GPI_GPE_STS` | `0x00000014` | `0x00000014` | 是 | 仓库 `validation/awake...:14`；本地 `e3b.txt:80` |
| `GPI_GPE_EN` | `0x00010010` → 修复后 `0x00010000` | `0x00010010` | 是（修复前） | 仓库 `validation/awake...:15-16`；本地 `e3b.txt:81` |
| `HOSTSW_OWN` | 仓库未读 | `0x00002080`（bit4=0） | 未知 | 本地 `e3b.txt:82` |
| `PAD_OWN` | 仓库未读 | `0`（host domain） | 未知 | 本地 `e3b.txt:83` |
| `GGPE(E4)` | `0x6F` | `0x6F` | 是 | 仓库 `validation/awake...:12`；本地 `agents/H2-redteam.md:93-94` |
| `_L6F` 是否漏 E4 | README 说漏；仓库无 `_L6F` 文本 | 本地 `_L6F/AL6F` 漏 E4；`CPRT=0` | 本地是；兄弟是自报 | 仓库 `README.md:13-15`；本地 `DSDT.dsl:28729`；`agents/H2-redteam.md:161-169`（其引用 `SSDT-5.dsl:2905-2946`） |
| 6F 速率 | 129/s | 352/s | 否（软件环速度不同） | 仓库 `validation/awake...:22`；本地 `PHASE3-REPORT:285-291` |
| E16 | 兄弟机未给 E16 STS；`GEN bit16=1` | `GEN=1/STS=0` | 当前值部分可比 | 仓库 `GEN=0x10010`；本地 `e3b.txt:81`、H2 |
| 板级信号 | `board_signal_identified:false` | 未知（候选 #1 指纹辅助，L3） | 都未知 | 仓库 `validation/awake...:17`；本地 `phase3/CANDIDATE-TABLE.md` |
| OS/睡眠 | Omarchy Linux 7.2.15，s2idle | macOS（C 基线）；Linux rescue 6.18.60 | 否 | 仓库 `README.md:5`；本地 `phase3/PHASE3-REPORT.md:183-261` |
| 修复结果 | 6F 129→0，C3 0.23→50.47% | 未做 GEN0 | — | 仓库 `validation/awake...:19-28`；本地 B1 NO-GO |

### 5.2 不要混淆“同基板字符串”与“同板/同 ACPI”

- `A010D/0001` 是共享基板/项目字符串，G83/HR、HS、HU、HV、X30L-J 都出现；A3 已明确
  它不是唯一 PCB 料号/FRU（`phase3/A3-board-identity.md:28,198-200`）。
- 兄弟机 DSDT `0x20240103`（2024-01-03）与本地 `0x20230620`（2023-06-20）**不同**；
  BIOS 8.60 vs 8.90；同一 `TOSHIB/A010D` OEM ID/Table ID 只说明同一项目族，不说明
  逐字节相同。仓库自己的 Python guard 就要求 `0x20240103`，即作者也认为 DSDT 版本重要。
- 兄弟机 `GPP_E4` 的 129/s 与本地 352/s 是软件 dispatch 速度差异，不是机制差异
  （本地 H2 已把 352/s 解释为 ACPICA 软件环；`phase3/PHASE3-REPORT.md:293-298`）。
  速率不同不削弱“同一 level GPE 机制”的判断，但也不能把 129 当成 352 的证明。

### 5.3 兄弟机成功证明了什么/没证明什么

**证明了（L2，作者自报 + 寄存器值自洽）**：

- G83/HS 8.90 上 `GPP_E4` 是 level-high GPIO input→SCI，guard 形态与本地一致；
- `GPI_GPE_EN` bit4 在 8.90 上**可写**，清 bit4 后 10 s 窗口 `gpe6F` 129.29→0，
  恢复后 130.55；三次安装后 10 s 均 0；
- 读回 `0x10010→0x10000` 说明 bit16 保留；CPU0 `C3_ACPI` 0.23→50.47%；
- `6E` 仍约 36/s，未被动；`gpe6E/gpe6F` 在 awake 时 unmasked；
- `stop`/`remove` 恢复 bit4；有 owner/readback/单元测试。

**没有证明（L3）**：

- 不是 G83/HR、不是 8.60、不是本地 DSDT `0x20230620`；
- 没有 macOS/AppleACPIPlatform 执行证据；
- 没有 E16 触发测试；没有 S3；没有 E4 特定 wake loss；没有共享 6F 设备枚举；
- 没有失败注入（GEN 锁/写失败/部分写/断电/kill -9）；
- 没有识别 E4 的物理网络（作者明确 `false`）；
- 没有原始日志/寄存器 dump；没有第三方复现。

**因此**：兄弟机成功把 B1 的“地址/bit/可写性”从 L3 提升到“兄弟机 L2”，但没有把
本地 B1 提升到 GO。B1 的阻断项（E16、GEN 锁/S3、macOS 解释器、失败回滚、物理网络）
仍然成立（`phase3/PHASE3-REPORT.md:39-42`；`13-E3B-COMPREHENSIVE-AUDIT.md:39-42`）。

### 5.4 本地 C 基线、`gpe6F` 与仓库 guard 的冲突

- 本地 macOS 基线 C 是 `_L6F→XL6F`，没有 `_L6F` handler；OEM `0x6F` 仍可能因其他
  `_PRW` 用户而 enabled（H3）。仓库的 `verify_machine()` 要求 `gpe6F` 文本不含 `invalid`
  （`fix/gpp_e4_fix.py:46`）。在 C 下，`_L6F` 被 rename 后 sysfs 的 `gpe6F` 是否仍
  `enabled/unmasked`、还是 `invalid`，**本地没有 Linux+C 的实测**；如果没有，仓库连
  `status`/`apply` 的 guard 都过不了。L3，需本地验证。
- 仓库的 awake 修复本身**不依赖 `_L6F`**（它清 GEN，不装 handler），所以机制上它可以
  与 C 共存；但它的 Python guard 依赖 `gpe6F` 状态。移植时不能简单把 guard 删掉。
- 本地 C 的 `_PRW` removal 与仓库的 6F 睡眠 mask 是两条不同路线：C 移除 RP03/04/05/08
  的 `_PRW`；仓库在睡眠时全局 mask 6F。两者都减少 6F wake，但机制/代价不同，不能
  互相证明。

### 5.5 Phase-3 G3 的三处更正

1. **macOS 说法**：G3 `:45` 写 “`soimy` README 说同机 macOS 也会出现，需要 OpenCore
   SSDT 补丁”。本仓库 `git log -S macOS`/`git grep` 在所有 commit 都没有
   `macOS`/`OpenCore`/`Darwin`。该说法实际属于 G3 的 A2（`kdjsf049/dynabook-gpe6f-fix`，
   `phase3/G3-public-cases.md:328`）。**本仓库是纯 Linux 方案，不应被引用为 macOS 证据。**
2. **“raw registers”措辞**：G3 `:240` 称 A1 是“唯一有原始寄存器 + 实测 GEN0 的公开案例”。
   仓库确实有 `group_status`/`native_group_enable`/`awake_repair_group_enable` 等
   **解码值**，但没有原始寄存器 dump、`gpe6F` 原始计数文件、`_L6F` 反汇编或 dmesg。
   更准确的表述是“有解码后的寄存器摘要 + 自报 10 s 采样”，不是 raw dump。L2。
3. **“失败回滚”措辞**：G3 `:316` 说“只有读回和 restore，没有 GEN 写失败/被锁场景”。
   这基本正确，但仓库比 G3 描述的多了 owner/boot_id/ExecStopPost/单元测试；应说
   “有逻辑级恢复，但没有硬件失败注入”。这是对仓库的公平更正。

---

## 6. Safe / unsafe to port 表

> “移植”在这里指搬到**本地 G83/HR macOS**，不是搬到另一台 Linux 兄弟机。
> 当前本地 B1 仍是 NO-GO；下表不是写入授权。

| 项目 | 对本地 G83/HR 的判定 | 原因 | 证据 |
|---|---|---|---|
| 直接运行仓库安装器/`systemd` 单元 | ❌ **不安全/不适用** | Python guard 拒绝 `G83/HR`/`8.60`/DSDT `0x20230620`；`systemd`/configfs 是 Linux；macOS 无这些 | `gpp_e4_fix.py:35-43`；`fix/*.service` |
| 绕过 Python，把 `GPPE4-disable.aml` 写入本地 Linux configfs | ❌ **不安全（需单独授权）** | AML 内层 guard 在本地静态值上会通过（L2），很可能真的清 bit4；没有本地 GEN 可写/锁/E16/wake 闭合；B1 NO-GO | `SSDT-GPPE4.dsl:36-48`；本地 `e3b.txt:78-81`；`PHASE3-REPORT:39-42` |
| 复用地址/bit 数学（`+0x6A014C`、`+0x20`、bit4） | ✅ **可参考（只读）** | 与本地 E3b 地址/值一致；可用于只读核对，不等于写入安全 | 仓库 `SSDT-GPPE4.dsl:9-27`；本地 `e3b.txt:77-84` |
| 复用 32-bit RMW + 读回 + owner 模式 | ⚠️ **可参考，需本地改造** | 模式合理（读回校验、owner 先写、boot_id），但 RMW 非原子；本地需加 `PADCFGLOCK`/并发/失败检查 | `gpp_e4_fix.py:109-150`；ACPICA `exfldio.c:611-633` |
| 把 `Store(One,E4EN)` 当“恢复原值” | ❌ **不安全/语义错误** | 它只置 bit4=1，不是完整 EN 快照；别的位/别的 owner 不恢复；测试 `0x10090` 已证明 | `SSDT-GPPE4.dsl:46-48`；`tests/test_gpp_e4_fix.py:38-40` |
| 移植 `sleep_fix.py` 的 6F mask | ❌ **不适用 macOS；Linux 也需枚举** | 依赖 `/sys/firmware/acpi/interrupts/gpe6F` 与 systemd；会全局屏蔽所有 0x6F 源；本地 C 的代价未测 | `sleep_fix.py:15-23,101-153`；`prompts/repair.md:63` |
| 移植 CHRG SSDT | ⚠️ **条件/独立问题** | 地址-free，不碰 GPE；只有本地确实出现 `_Q01`→`CHRG` `AE_NOT_FOUND` 才相关；不是 GPP_E4 修复 | `SSDT-CHRG.dsl:1-18`；本地 DSDT `:94563` 有 `Notify(CHRG)`，但 CHRG 可能已存在 |
| 保留 bit16 就认为 E16 安全 | ❌ **不安全** | E16 未表征；`GEN bit16=1` 保留只保证不被本修复清掉；E16 断言仍可驱动 0x6F | `validation/awake...:14-16`；`gpp_e4_fix.py:129`；本地 H2 |
| 用兄弟机 8.90 成功当本地证明 | ❌ **不安全** | G83/HS≠G83/HR，8.90≠8.60，DSDT `0x20240103`≠`0x20230620`；无本地写测试/macOS | 仓库 `gpp_e4_fix.py:35-43`；本地 A3/DSDT 头 |
| 用仓库的 macOS/OpenCore 补丁 | ❌ **不存在** | 仓库所有 commit 无 macOS/OpenCore；没有 SSDT/kext/ACPI patch | `git grep` 全历史；G3 `:45` 更正 |
| 用 `gpe6F=0` 作为 apply 成功判据 | ❌ **不安全/工具不验证** | `apply` 只校验 EN 读回；`status` 只打印 `e4_enabled`；6F 可能是别的源 | `gpp_e4_fix.py:128-131,177-180` |
| 把 `PADCFG0` guard 当所有权证明 | ⚠️ **条件** | 它不读 `HOSTSW_OWN`/`PAD_OWN`/`PADCFGLOCK`；本地恰好 ACPI-owned，但代码不保证 | `SSDT-GPPE4.dsl:39`；本地 `e3b.txt:82-83` |
| 复用 `LPCB`/`GGPE` external | ✅ **可参考（本地 OEM ACPI）** | 本地 DSDT 有 `LPCB` field（`:9520`）和 `GGPE`（`:10431`），值匹配；macOS 符号解析未知 | 本地 DSDT；仓库 `SSDT-GPPE4.dsl:4-5` |
| 复用 systemd 睡眠顺序 | ❌ **不安全** | `pause` 与 6F mask 都是 `Before=sleep.target`，无相互顺序；有风暴窗口；无时间戳证据 | `dynabook-gpp-e4-sleep.service:3-5`；`sleep_fix.py:101-127` |
| 在本地 C 下复用 `gpe6F` guard | ⚠️ **条件/未知** | C 把 `_L6F` rename 成 `XL6F`；sysfs `gpe6F` 可能 `invalid`；仓库 guard 会拒绝；需 Linux+C 实测 | `gpp_e4_fix.py:46`；本地 C 基线 `PHASE3-REPORT:11-20` |
| 长期 awake 禁用 E4 | ❌ **不安全（功能未知）** | E4 物理网络未识别；可能是 wake/IRQ/strap；awake 通知被压制；没有本地功能测试 | `validation/awake...:17`；`README.md:93` |
| 把仓库的 `sleep_fix` 与 C 叠加 | ⚠️ **条件/未测** | C 已改 `_PRW`/`_L6F`；仓库 6F mask 是另一条路线；叠加的代价/冲突未测 | `README.md:60`；本地 C |

---

## 7. 本地必须验证什么（按优先级）

> **当前状态：B1 NO-GO。** 下面 P0 全是只读；P1 是写入，必须另行授权，且只能在 P0
> 闭合后做。不要用仓库的安装器/裸 AML 作为“先试一下”。

### P0 — 只读（不写寄存器、不装 SSDT、不改 EFI/ACPI）

1. **本地 ACPI/DSDT 与兄弟机的差异**
   - 重新确认本地 DSDT 头：OEM `TOSHIB/A010D/0x20230620`、compiler `INTL/0x20191018`
     （`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:15-21`）。
   - 对比 8.60 与 8.90 的 DSDT/SSDT（若拿到 8.90 dump）：`GPCL[14]`、`GGPE`、`_L6F`、
     `AL6F`、`GNVS`/`SANV`、`PADCFG` 表项是否逐字节相同。仓库的 guard 只接受
     `0x20240103`，本地是 `0x20230620`；不要假设“同 A010D 就同 ACPI”。
2. **完整 GPP_E sweep + E16/E2**
   - 读 GPP_E 25 个 pad 的 `PADCFG0/1`、`PAD_OWN`（`0x40/0x44/0x48/0x4C`）、
     `HOSTSW_OWN`、`GPI_GPE_STS/EN`；多次采样。
   - 重点 E16：`PADCFG0/1`、`PAD_OWN`、`HOSTSW`、`STS`、`GEN`；确认它是否可能断言。
   - E2：`STS=1/GEN=0`；如果未来 GEN bit2 被置 1，会成为第二个源。
   - `PADCFGLOCK`/`PADCFGLOCKTX`、`REVID`/`PADBAR`。
3. **硬件路由与 6F**
   - 读 `MISCCFG @0xFD6A0010` 的 bits 11:8/15:12/19:16；与 `GEI/GED` 对比。
   - 读 PCH `GPE0_STS/EN` `0x186D/0x187D` 的 0x6F bit7（只读 `inb`）。
   - 读 `GPI_IS/GPI_IE`（GPP_E 组 `0x10C/0x12C`）。
   - 高频采样 `PADCFG0.RX`、`STS bit4`、`GEN bit4`、PCH `0x186D/0x187D`、`gpe6F` 计数，
     区分“持续高”与“一次性锁存”，并确认 6F 是否只由 E4 驱动。
4. **6F 其他源/共享消费者**
   - 枚举 `_PRW`/`GPRW`/`GGPE` 的 0x6F 用户（本地 H3 已知 PSWP/PSW2/WLWK/WWKP；
     `CPRT=0`、`P0WK..P3WK=0`）。
   - 如果移植睡眠 6F mask：列出会丢失哪些 wake（PCIe/PEG/NVMe/…），并在本地睡眠测试
     中记录 `gpe6F` 计数、S0ix residency、唤醒源。
5. **E4 物理网络/功能**
   - 需要 boardview/continuity/高分辨率照片；本地候选 #1 是指纹辅助（Stage 0 指纹存在），
     但仍是 L3；仓库 `board_signal_identified:false` 没有新证据。
   - 确认 E4 是否是 wake/IRQ/strap/NC；如果是 live wake，清 GEN 的功能代价必须量化。
6. **睡眠顺序**
   - 如果本地 Linux 测试：记录 `pause`、`mask 6F`、`resume`、`unmask 6F` 的时间戳；
     在睡眠入口/出口各采样 `gpe6F`；确认没有“bit4=1 且 6F unmasked”的窗口。
   - 当前本地 macOS 没有这套 systemd 机制；如果设计 macOS 版本，需要 `_PTS`/`_WAK`
     或 kext 的等价顺序，并单独验证。
7. **macOS/AppleACPIPlatform**
   - 只读/可回滚地验证：OpenCore 加载一个**只读** SSDT（只读 `LPCB`/`GGPE`/`E4ST`/
     `E4ER`/`E4CF`，不写）是否能被 AppleACPIPlatform 执行；`\LPCB`/`\GGPE` 是否能解析；
     `Debug`/日志是否可见；`0x6F` 是否 enabled；boot 后 GEN 是否被 macOS 重写。
   - 不要直接加载 `E4_DISABLE` 变体；不要在没有读回/恢复路径的情况下写。
8. **失败/回滚**
   - 在本地 Linux 只读/授权测试中注入：GEN 写被锁/忽略、读回 mismatch、SIGKILL、
     configfs rmdir 失败、`aml_debug_output` 残留、systemd unit failure、断电。
   - 检查 `restore` 只置 bit4 的语义是否足够；是否需要保存完整 EN 快照（本地新设计）。
   - 完整 ESP/USB 测试备份；B1 写前检查表仍未满足。
9. **BIOS/board**
   - 8.60 vs 8.90 的 ACPI 差异；G83/HR vs HS 的 DSDT/GPIO 表；不要用“同 A010D”替代。
   - 如果考虑升级 BIOS 到 8.90：8.90 在兄弟机仍受影响（G3），不是修复；升级是独立的
     固件操作，另有风险，不在本审计范围。
10. **本地 C 的 `gpe6F` 状态**
    - 在 Linux + C（或 macOS 的 ACPI 视图）确认 `gpe6F` 是否 `invalid`；仓库的
      `verify_machine` 依赖它。若 `invalid`，任何移植都必须重新设计 guard，而不是删掉。

### P1 — 写入（必须单独授权；当前不做）

11. **单 bit GEN0 的本地受控测试**
    - 仅在 P0 完成后：读回 `GEN=0x10010`、`PADCFG0`、`PADCFGLOCK`、E16 状态；
      写 bit4=0；读回 `0x10000`；测 `gpe6F` 前后；恢复 bit4=1；再读回。
    - 成功判据应是 **GEN bit4=0 且 `gpe6F` 速率下降/为 0**，不是 `STS=0`。
    - 如果 E16 `STS=1` 或其它 `STS&GEN=1`，单 bit 方案不足。
12. **睡眠/wake**
    - 先只读记录；写入测试需单独授权；覆盖 S0ix 与（如果使用）S3；
      记录 `pause`/`mask`/`resume`/`unmask` 顺序；确认 E4 wake 是否丢失。
13. **macOS**
    - 任何 OpenCore SSDT 写入都必须先有只读执行证据、符号解析、GEN 读回、恢复路径；
      当前没有 macOS 证据，B1 仍 NO-GO。

---

## 8. 关键证据索引（claim → level → exact reference）

| 主张 | 级别 | 证据 |
|---|---|---|
| 仓库 HEAD/分支/日期/tree | L1 | `git rev-parse HEAD`、`git log -1`、`git rev-parse HEAD^{tree}` |
| 24 个文件、无 build/AML/raw logs | L1 | `git ls-tree -r -l HEAD`；`.gitignore` `/build/` |
| 仓库无 macOS/OpenCore/Darwin | L1 | `git grep -i` 所有 commit；`README.md`/`README.zh-CN.md` 全文 |
| 0 star/0 fork/0 issue/0 release | L1 | GitHub API，访问 2026-11-28 |
| SSDT 地址/字段 | L1 | `acpi/SSDT-GPPE4.dsl:9-27` |
| guard 三项 | L1 | `acpi/SSDT-GPPE4.dsl:36-39` |
| disable/restore 写 bit4 | L1 | `acpi/SSDT-GPPE4.dsl:43-48` |
| 1-bit field + DWordAcc/Preserve | L1 | `acpi/SSDT-GPPE4.dsl:10,16,24` |
| `Preserve` = 32-bit RMW | L1/L2 | ACPICA `exfldio.c:611-633`（master，2026-11-28） |
| Python 读回 `before & ~0x10` / `before \| 0x10` | L1 | `fix/gpp_e4_fix.py:128-131` |
| owner 先写、boot_id、restore | L1 | `fix/gpp_e4_fix.py:67-71,139-150` |
| `apply` 已 0 不接管 | L1 | `fix/gpp_e4_fix.py:140-142`；`tests/test_gpp_e4_fix.py:43-49` |
| restore 是 OR bit4，不是快照 | L1 | `tests/test_gpp_e4_fix.py:38-40` |
| 睡眠前 pause 置 1、唤醒后 resume 清 0 | L1 | `fix/dynabook-gpp-e4-sleep.service:3-12`；`gpp_e4_fix.py:145-147` |
| 服务停止 restore | L1 | `fix/dynabook-gpp-e4.service:10` |
| 6F mask pre/post + 保留预存 mask | L1 | `fix/sleep_fix.py:101-153`；`tests/test_sleep_fix.py:55-83` |
| 6F mask 全局、非 E4 专属 | L1 | `fix/sleep_fix.py:15-16`；`README.md:60`；`prompts/repair.md:63` |
| DMI/BIOS/DSDT guard | L1 | `fix/gpp_e4_fix.py:33-47`；`fix/sleep_fix.py:62-75` |
| 兄弟机 `GEN=0x10010`、`STS=0x14`、`board_signal_identified:false` | L2（自报） | `validation/awake-gpp-e4.json:9-17` |
| 兄弟机 129.29→0→130.55、C3 0.23→50.47 | L2（自报） | `validation/awake-gpp-e4.json:19-28`；`README.md:91` |
| 兄弟机安装后 3×10 s 0/0/0 | L2（自报） | `validation/awake-gpp-e4.json:40-51` |
| 兄弟机 fresh boot 未测 | L1（自述） | `validation/awake-gpp-e4.json:44` |
| 兄弟机 S3 未测 | L1（自述） | `validation/verified.json:110`；`README.md:146` |
| 兄弟机其他 wake 未测 | L1（自述） | `validation/verified.json:54-57`；`README.md:146` |
| 兄弟机 sleep `e4_enabled_before_sleep:true`/`after_resume:false` | L2（自报） | `validation/awake-gpp-e4.json:29-39` |
| 兄弟机 6E ~36/s | L2（自报） | `validation/awake-gpp-e4.json:52-75`；`README.md:103` |
| 本地 `PADCFG0=0x00080102`、`STS=0x14`、`GEN=0x10010`、`HOSTSW=0x2080`、`PAD_OWN=0` | L1 | `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:77-84` |
| 本地 `LPCB=0xFD000000` | L1 | `e3b-pad/e3b.json` `addresses.lpcb`；`DSDT.dsl:9520` |
| 本地 `GGPE(E4)=0x6F` | L1/L2 | `agents/H2-redteam.md:93-94`；`phase3/PHASE3-REPORT.md:285-291` |
| 本地 `_L6F` 漏 E4；`AL6F` 只处理 PSWP/WLWK/WWKP/PSW2；`CPRT=0` | L1/L2 | `DSDT.dsl:28729`；`agents/H2-redteam.md:161-169`（引用 `SSDT-5.dsl:2905-2946`） |
| 本地 DSDT OEM rev `0x20230620` | L1 | `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:15-21` |
| 兄弟机 DSDT OEM rev `0x20240103` | L1 | `fix/gpp_e4_fix.py:42`；`acpi/manifest.json:7` |
| 本地 BIOS 8.60、G83/HR | L1 | `phase3/A3-board-identity.md:53,67`；`phase3/PHASE3-REPORT.md:54-58` |
| 本地 C 基线、B1 NO-GO | L1/L2 | `phase3/PHASE3-REPORT.md:11-42`；`13-E3B-COMPREHENSIVE-AUDIT.md:39-42` |
| 本地 352/s 是软件环 | L2 | `phase3/PHASE3-REPORT.md:285-298`；`agents/H2-redteam.md:170-175` |
| 本地 E16 `GEN=1/STS=0` | L1 | `e3b.txt:80-81`；`agents/H2-redteam.md:386-395` |
| 兄弟机 `_L6F` 漏 E4 是自报，无 AML 文本 | L2 | `README.md:13-15`；仓库无 DSDT/`_L6F` |
| `gpp_e4_fix.py` 未 hash-pinned | L1 | `scripts/install_gpp_e4_fix.py:34-38`；`acpi/manifest.json` 无该 hash |
| `status` 会加载 read SSDT/改 `aml_debug_output` | L1 | `fix/gpp_e4_fix.py:109-132`；`change` `:136-137` |
| 睡眠顺序未定义 | L3 | `dynabook-gpp-e4-sleep.service:3-5`；`sleep_fix.py` 由 `systemd-suspend` 钩子调用，无相互 `Before/After` |
| 32-bit RMW 非原子/多 CPU 未测 | L3 | `DWordAcc/Preserve` + 无并发测试 |
| macOS 行为未知 | L3 | 无 macOS 代码/测试；`configfs`/`systemd`/`/dev/kmsg` 仅 Linux |
| G3 的 macOS 说法不成立 | L1/L4 | 全历史无 macOS；G3 `:45` vs `:328` |

---

## 9. 总结

1. **仓库做对了什么**：它把 “GPP_E4 的 `GPI_GPE_EN` bit4 清零” 做成了可回滚的
   Linux 运行时方案——精确地址、AML guard、32-bit 读回、owner/boot_id、systemd
   睡眠恢复、单元测试、自报实机 A/B。对本地 B1 的“地址/bit 可写性”是重要的兄弟机
   旁证（L2）。
2. **它没有做什么**：没有 macOS；没有 E16/S3/wake/共享 6F 的闭合；没有本地 8.60/
   G83/HR；没有硬件失败注入；没有物理网络识别；没有原始日志。它不是本地修复，
   也不是 B1 的 GO 依据。
3. **最危险的移植点**：AML guard 在本地静态值上会通过，而 Python guard 会拒绝本地。
   绕过 Python 直接加载裸 AML，等于跳过作者为 G83/HS/8.90 写的 DMI/DSDT 保护；
   这是“能跑”与“该跑”的分界。**不要这样做。**
4. **本地下一步**：先完成 §7 P0 的只读闭合（E16、PADCFGLOCK、MISCCFG、PCH 0x6F、
   6F 其他源、物理网络、macOS 只读执行、睡眠顺序），再谈任何写入。当前 **B1 仍
   NO-GO**；C 仍是 macOS 基线。
5. **对 Phase-3 的更正**：本仓库没有 macOS/OpenCore 内容；G3 `:45` 的说法应归到
   G83/HU 派生仓库。G3 的“raw registers”应降为“解码后的摘要值 + 自报采样”。

---

## 10. 审计限制

- 没有编译 `SSDT-GPPE4.dsl`（任务禁止编译项目硬件代码），因此三个 AML hash
  `7a88d2f6…`/`21aa4ebd…`/`10916ab8…`（`fix/gpp_e4_fix.py:25-29`）**未被本审计独立复算**；
  源码级审计是 L1，编译产物是 L2/L3。
- 没有运行仓库的单元测试（会 import 硬件修改模块）；只做了静态阅读。
- 没有在本地 Linux/macOS 上加载/执行任何 SSDT；没有写寄存器；没有复现兄弟机。
- 本地寄存器值来自 Phase-3 的只读 E3b 快照（SystemRescue Linux 6.18.60）；
  “当时的硬件状态”是 L2，“现在的硬件仍相同”是 L3。
- 没有拿到兄弟机的原始 `gpe6F` 计数、dmesg、acpidump、`_L6F` 文本；所有兄弟机
  硬件结论按 L2 处理。
- GitHub API 只读取了仓库元数据/issues/releases；没有登录、没有写、没有 fork。
