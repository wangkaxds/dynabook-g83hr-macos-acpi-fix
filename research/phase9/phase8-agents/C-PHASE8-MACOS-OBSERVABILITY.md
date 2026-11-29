# C — Phase 8: macOS 侧可观测性（SSDT 加载 / `_INI` / `E4RS` / `GEN.bit4`）
> **只读产出。** 未安装、未改 EFI/config/NVRAM、未重启、未加载/执行 AML、未做硬件/MMIO/PCI/EC 写。
> 所有命令均为用户态只读；`sudo` 不可用（需密码）。未记录序列号/UUID。
> 证据级别：**L1** 本机实测；**L2** 规格/源码；**L3** 本机推断；**L4** 已排除。

## 0. 结论（先给）
1. **二元答案：NO。** 本机 macOS 26.7.3 / OpenCore 1.0.8 上，**没有任何只读命令能读 `\_SB.E4RS`，
   也没有任何只读命令能读 `GPI_GPE_EN.bit4`**。ACPI Name 不进 IORegistry；MMIO 无用户态通道。
2. 今天连“候选 SSDT 是否加载”都不能验证为“已加载”：本 boot **没有加载候选**
   （`IOACPIPlane` 219 节点无 `E4MK`/`GABF001`；C 配置 Add 列表无该文件）。
3. **未来 boot 可精确证明 SSDT 加载**：AppleACPIPlatform 在 boot 时把所有 ACPI 表打印进统一日志，
   含 OpenCore 注入的 SSDT（本 boot 19 张 SSDT，其中 8 张来自 OpenCore：
   `PWRWAKE/RPWAKE/DEEPIDLE/BRKEY6/XSPNLF/I2C0ADR/SsdtEC/CpuPlug`）。
   候选 boot 后可直接 grep 到 `SSDT 0x… 00030A (v02 G83HR E4INI 00000001 INTL 20260930)`
   （长度以 AML 头 `length` 为准；本文快照为 778 B=0x30A，brief 的 768 B 已过期）。
   **这只证明表被加载/解析，不证明 `_INI` 执行。**
4. 今天可观测的间接信号：`ACPI Statistics`（`GpeLastDispatched`/`MethodCount`/`GpeCount`）、
   `acpi-wake-gpe` 直方图、`pmset` 睡眠史、boot 日志中的 ACPICA `ACPI Error/Warning`。
   它们能判 **0x6F storm**/回归，不能判 GEN 位。
5. **`_INI`/`E4RS` 的最小未来观测法**：**无硬件访问的 `_STA` oracle SSDT + `ioreg`**。
   本机已有活证据：OpenCore 注入的 `EC`（`_STA`=15）与 `PNLF`（`_STA`=11）都是以方法形式
   在 boot 时被求值并按原值发布。先用 `TST0._INI → TST1._STA` 纯探针验证 `_INI`/顺序
   （零硬件写），再把 oracle 挂到 `\_SB.E4RS`。需一次重启 + 一个 SSDT + 一条 Add；不装 kext。
6. **NO-GO**：签名 helper/kext（安装未授权）、`/dev/mem`、dtrace 内核内存、boot-arg 开 ACPI debug
   （未发现支持）、仅靠 OpenCore 文件日志（不记录 AML 执行）。

## 1. 本机基线（2026-11-28，boot 16:01:40，采样 uptime ≈3h20m）
| 项 | 观测值 | 来源 |
|---|---|---|
| OS / kernel | macOS 26.7.3 (25G342)，Darwin 25.6.0 x86_64，MacBookPro16,2 | `sw_vers`/`uname` |
| OpenCore | 1.0.8，REL 构建（binary 含 `REL-XXX-YYYY-MM-DD`）；运行配置 C `469ccc87…` | 备份 config/EFI |
| `ACPI Statistics` @19:14:29 | `GpeLastDispatched=110, MethodCount=274933, SciCount=251218, GpeCount=251218, FixedEventCount=0` | `ioreg -n AppleACPIPlatformExpert -r -d 1 -l` |
| `ACPI Statistics` @19:22:04 | `GpeLastDispatched=110, MethodCount=285493, SciCount=261043, GpeCount=261043` | 同上 |
| 速率（455 s 差分） | Method **≈23.2/s**，GPE/SCI **≈21.6/s**；`GpeLastDispatched` 恒为 **110=0x6E** | 同上 |
| `acpi-wake-gpe` | **50×105(0x69)、7×109(0x6D)、1×110(0x6E)、0×0x6F**，共 58 设备 | `ioreg -p IOACPIPlane -l` |
| 睡眠/唤醒 | boot 以来 **0 次** | `pmset -g log` |
| 0x6F storm | **无**（last 从未 111，GPE 速率平稳） | 同上 |
| 候选加载 | **否**：`E4MK` 0、`GABF001` 0；C 配置 Add 无候选 | `ioreg`/config |
| `GPI_GPE_EN` | **不可读**（无用户态 MMIO，见 §4） | §4 |
| ACPI debug sysctl | `debug.acpi_flags/_layer/_level = 0` | `sysctl` |
| OpenCore Debug | `AppleDebug=false, ApplePanic=false, DisplayLevel=0, Target=0, LogModules="", SysReport=false`；`Misc/Serial` 全 false | C 备份 config |
| boot-args | 含 `-v keepsyms=1 debug=0x100 …`，**无 `acpi*` token** | `ioreg -p IODeviceTree` |
| boot 日志 | **可检索**：16:00–16:06 约 300 万行，ACPI 相关 2432 行；含 19 张 SSDT 表转储 | `/usr/bin/log show` |

> `GpeLastDispatched=110` 只是最后被 dispatch 的 GPE 号；0x6F 需被使能**且**有断言才出现。

## 2. macOS 用户态能看到什么
### 2.1 IORegistry（L1）
- `IOACPIPlane` 只枚举 `IOACPIPlatformDevice`（本机 219 个），发布设备属性，不是命名空间对象。
- 属性计数：`_STA` 191、`_ADR` 145、`_UID` 28、`name`（来自 `_HID`）、`compatible`；
  **`_HID`/`_CRS`/`_PRW`/`_DSM`/`_INI` 均 0**。Name（如 `E4RS`）根本没有节点。
- `E4RS` 全平面命中 **0**（`ioreg -l -w0 | grep -c E4RS`）。

### 2.2 活证据：OpenCore 注入的 SSDT 设备（L1）
`E4MK` 若加载，会像现有 SSDT 设备一样出现在 `\_SB` 下：

| 节点 | SSDT | AML `_STA` | ioreg |
|---|---|---|---|
| `_SB.EC` | `SSDT-EC-USBX-Laptop.aml` | `If(_OSI("Darwin")) Return(0x0F)` | `name=ACID0001`，`_STA`=**15** |
| `PNLF` | `SSDT-PNLF-XSPNLF.aml` | `If(_OSI("Darwin")) Return(0x0B)` | `name=APP0002`，`_UID`=`"19"`，`_STA`=**11** |

→ **L1 证明**：OpenCore 注入 SSDT 的 Device 会被枚举；其 `_STA` **方法**在 boot 时执行
（`_OSI("Darwin")` 为真）；整数返回被原样发布（0x0F→15、0x0B→11）。
本机 `_STA` 直方图确有 14×11、29×15、148×`0xFFFFFFFFFFFFFFFF`（无 `_STA` 的设备）。
这是 oracle 可行的直接依据。

### 2.3 Boot 日志的 ACPI 表转储（L1，关键）
AppleACPIPlatform 在 boot 时打印每张表，含 OpenCore 添加的 SSDT：

```
SSDT 0x… 00005D (v02 G83FIX PWRWAKE  00000001 INTL 20250807)
SSDT 0x… 00008E (v02 LOCAL  XSPNLF   00000000 INTL 20200925)
SSDT 0x… 00014F (v02 DRTNIA SsdtEC   00001000 INTL 20190509)
…（共 8 张 OpenCore SSDT，与 C 配置 8 个启用的 Add 一一对应）
```

候选预期行（OEM `G83HR`，Table `E4INI`，rev 1；长度以实际 AML 头为准）：

```
SSDT 0x… 00030A (v02 G83HR E4INI 00000001 INTL 20260930)
```

> 快照：2026-11-28 19:24 的 `build/SSDT-G83HR-E4INI.aml` = 778 B（0x30A），
> SHA256 `62e665ec…`；brief 的 768 B/`423a1dba…` 已过期。部署前用 `xxd -l 36` 核对
> `length` 字段，避免用死数字匹配日志。

→ **表已加载/解析的精确证据**（含长度/OEM/ID），比 ioreg 节点更直接；
→ **不证明** `_INI`：boot 日志默认没有 `Executed %u _INI methods`（ACPICA debug layer 输出，
`debug.acpi_layer=0`）。

### 2.4 工具/接口（L1）
- `acpidump`/`iasl`/`acpidbg`/`acpiexec` 不在 PATH；`xcrun --find acpidump` 失败。
  `iasl` 在 `<HOME>/Documents/Hackintosh-Diagnostics/Tools/acpica/acpica-unix-20260930/generate/unix/bin/iasl`
  （20260930）——本机既有，不算安装。
- `/dev/mem`、`/dev/kmem` 不存在。`AppleACPIPlatformUserClient` 类存在但**实例 0**，
  无公开命名空间读取 API/selector。
- 内核符号 `getACPITableData`/`readAddressSpace`/`evaluateObject` 都是内核 API，不暴露用户态。
- SIP `Custom Configuration`：Kext Signing/Filesystem Protections disabled，
  但 **Debugging/DTrace Restrictions enabled**；`sudo` 需密码 → 无 root。
- `debug.acpi_*` 默认 0；`acpi_layer` 在 KC 仅 2 处（sysctl 名/符号），无 `acpi_layer=` 字面量，
  无独立 boot-arg 解析证据 → **未发现 boot 前开启手段 [L3]**；post-boot 也赶不上 `_INI`。
- KC 含 ACPICA nsinit 字符串：`AcpiInitializeObjects 1|2`、`Executed %u _INI methods`、
  `during %s._INI execution`、`Initializing Device`、`Initializing General Purpose Events`。
  代码路径存在（L1 字符串），默认只输出 error/warning。
- boot 日志实见：`GPE _L73 has no implementation`、`ACPI Warning: \_GPE: …`、
  `Executed 72 blocks of module-level executable AML code`、多条 `ACPI Error`（`_Q01`/`_REG`
  的 `AE_NOT_FOUND`）。→ 方法执行**失败**有 error，**成功**静默。

## 3. 逐条排除
| 路径 | 结果 | 证据 |
|---|---|---|
| `ioreg` 找 `E4RS` | 不存在 | 全平面 0；Name 不枚举 |
| `ioreg` 找 `E4MK` | 不存在（候选未加载） | 0 节点；C 配置无该文件 |
| `ioreg` 找 GEN/GPIO 值 | 无 | VoodooGPIO 无 user client/sysctl/pin 属性；PCI 不暴露 BAR MMIO |
| `/dev/mem` 读 `0xFD6A016C` | 无设备 | No such file |
| sysctl 读命名空间 | 无此 sysctl | 只有 3 个 debug 开关 |
| `AppleACPIPlatformUserClient` | 0 实例，无 API | IOKitDiagnostics=0 |
| dtrace/lldb 读内核内存 | 被限制 | SIP Debugging/DTrace Restrictions + 无 root |
| boot 日志取 SSDT 加载 | **可用** | 8 张 OpenCore SSDT 在表转储中 |
| boot 日志取 `_INI` | 默认无 | 无 `Executed %u _INI methods` |
| 运行中加载 AML | 无 API | macOS 无 table load 用户接口 |

## 4. 二元问题的明确回答
**Q: 不装 kext/helper、不重启，能读 `\_SB.E4RS` 或 `GPI_GPE_EN.bit4` 吗？** **A: 不能。**

- `E4RS` 是 ACPI **Name**（`Name (E4RS, 0xFFFF)`），不是 Device；macOS 只发布 Device 属性
  （`_STA`/`_UID`/`_ADR`/`name`），无命名空间读取接口。
- `GPI_GPE_EN`（`E4ER`）在 `LPCB+0x6A016C` MMIO（region base 0x6A014C）；无 `/dev/mem`，
  VoodooGPIO 无导出；读它需内核驱动/调试。
- 即使候选已加载也一样；今天候选**未加载**。只能间接观测（`ACPI Statistics`/`acpi-wake-gpe`/
  `pmset`/boot 日志）：判“表加载/storm/回归”，不判 `E4RS`/寄存器值。

## 5. 信号能证明/不能证明什么
| 信号（未来 boot） | 能证明 | 不能证明 |
|---|---|---|
| boot 日志 `SSDT … G83HR E4INI` | 表被 OpenCore 加入并被 ACPICA 加载/解析（长度/OEM/ID） | `_INI` 执行、`E4RS` 值、GEN 位 |
| `E4MK` 节点（`name=GABF001`,`_STA=15`） | AppleACPIPlatform 枚举了该 Device | `_INI` 执行、`E4RS` 值 |
| oracle `_STA`（15/11 编码） | `_INI` 在 oracle `_STA` 前执行；`E4RS` 类别/位模式 | 独立 GEN 值；readback 后改写 |
| `ACPI Statistics` + `GpeLastDispatched` | 窗口内有无 0x6F dispatch/storm | GEN=0（E4 可能未断言/已被固件清） |
| `acpi-wake-gpe` 直方图 | `_PRW`→GPE 映射；未新增 0x6F wake | GPE enable 状态 |
| `pmset -g log` | 睡眠/唤醒次数、wake 原因 | resume 后 GEN 是否被重写 |
| boot 日志 `ACPI Error … E4MK._INI` | `_INI` 执行**失败**（解析/访问错误） | 成功路径；`Return(0x06)` 等静默失败 |
| OpenCore 文件日志 | OpenCore 表插入**错误**（OCA 只有错误串） | 表成功加载、AML 执行 |
| `kernel_task` CPU/load | storm 副作用 | 具体寄存器 |

## 6. 最小未来观测法（按代价/风险）
### A. 纯探针 SSDT（先做；零硬件访问）
用本机既有 `iasl` 编一张不碰硬件的 SSDT：

```asl
Scope (\_SB) {
  Device (TST0) {
    Name (_HID, "GABF010")
    Method (_STA) { Return (0x0F) }
    Name (TSTV, 0)
    Method (_INI) { Store (0x42, TSTV) }
    Device (TST1) {
      Name (_HID, "GABF011")
      Method (_STA) { If (LEqual (\_SB.TST0.TSTV, 0x42)) { Return (0x0F) } Return (0x0B) }
    }
  }
}
```

- 读 `ioreg -p IOACPIPlane -l -w0` 的 `TST1._STA`：**15=`_INI` 在子 `_STA` 前执行；11=未执行/反序**。
- 证明 macOS 是否执行注入 SSDT 的 `_INI` + 父子顺序；代价：一次重启 + 一个 SSDT + 一条 Add；
  风险低（无 MMIO/`_PRW`/`_L6F`）；回滚=删文件/条目。先在测试 ESP 做。

### B. Layer 1 oracle（A 通过后）
在 `E4MK` 下挂 5 个探针（`Scope (\_SB.E4MK)` + `External`），每个 `_STA` 按 `E4RS` 一位
返回 **0x0F/0x0B**（15/11，均为本机已见合法值）：

```asl
External (\_SB.E4MK, DeviceObj)
External (\_SB.E4RS, IntObj)
Scope (\_SB.E4MK) {
  Device (E4B0) { Name(_HID,"GABF020")
    Method(_STA){ If (LAnd (\_SB.E4RS, 0x01)) { Return (0x0F) } Return (0x0B) } }
  /* E4B1..E4B4 掩码 0x02/0x04/0x08/0x10 */
}
```

- 5 个 `_STA` → `E4RS & 0x1F`；`0x1F` 对应 `0xFFFF`（`_INI` 未跑）或越界码。
- 证明 `_INI` 执行 + `E4RS` 精确值（0x00–0x12）；`0`=成功路径。
- **不能**证明 GEN bit4 独立值、bit16/其它位、readback 后改写。
- 代价：~200 B SSDT + 一条 Add + 一次重启；无安装；风险低，但需 A/B 审计与用户批准。

### C. OpenCore 文件日志（次要）
现状 `Target=0`；G 计划 `Target=67` 写测试 ESP。binary 含 `OCL:`/`%s-…txt`/`OpenCore` → REL 也有
文件日志代码 [L3，未实测]。但 `OCA:` 只有错误串，无成功/AML 记录 → 不能证明加载或 `_INI`；
代价 config 变更 + ESP 写，风险配置漂移。

### D. UEFI Shell / 自定义 EFI app
Shell 无命名空间/AML 读取；自定义 app 只能在 macOS 启动前读 MMIO，读不到 `_INI` 后 GEN/`E4RS`。
**无价值，NO-GO。**

### E. Linux 只读启动
可在 Linux 读 GEN（E3b 基线 `EN=0x10010`），但那是 Linux 状态，不证明 macOS `_INI`/`E4RS`；
重启会重初始化。只能做启动前基线。

### F. 签名 helper / kext
可精确读 GEN/`E4RS`，但需安装/注入、config 变更、可能关 SIP/签名 → **未授权，NO-GO。**

### G. `Store(E4RS, Debug)` + debug layer
只能 root post-boot 打开，`_INI` 已跑完；无 boot-arg 提前开；输出是否进日志未验证 → 非主路径。

## 7. 候选 boot 的最小观测计划（需用户批准重启）
**Boot 前：** 记录 §1 基线 + EFI/config 哈希；确认 Add 顺序（候选在前、oracle 在后）；
测试 ESP 先跑 §6A，`TST1._STA=15` 才继续，11 则停止。

**Boot 后 2 分钟内：** ① `log show --start "<boot>" | grep "(AppleACPIPlatform)" | grep "SSDT 0x"`
查 `v02 G83HR E4INI 00000001`（长度用 AML 头实际值）；② `ioreg -p IOACPIPlane -l -w0 > ioreg-after.txt`
查 `E4MK` 与 5 个 oracle `_STA`；③ 1 Hz 采样 10 分钟 `ACPI Statistics`（last/速率）；
④ `acpi-wake-gpe` 直方图 + `pmset -g log | tail` + boot 日志 `ACPI Error … E4MK._INI`
（无 error ≠ 成功）；⑤ sleep/wake 后重复 ③④ 十分钟。

**判定：** 日志有 `G83HR E4INI` = 表已加载；`E4MK` 出现 = 设备已枚举；oracle 位模式 = `E4RS`
（`0`=成功，`0x1F`=未跑/0xFFFF）；`GpeLastDispatched=111` 且 GpeCount 速率远高于基线 = storm
（失败/回滚）；速率 ~20–25/s 且 last=110 = 窗口内无 storm（≠GEN=0）；resume 后 111 = GEN 被重写。
**不能证明：** GEN bit4/bit16 独立值；readback 后/resume 后改写；写入瞬间非目标位；`E4RS`
独立于候选代码（oracle 只是转述）。

## 8. 仍然 UNKNOWN
1. `_INI` 是否执行、与子 `_STA` 的顺序（需 §6A）。
2. `E4RS` 实际值（未来 oracle）；GEN bit4/bit16 独立值（无 MMIO）。
3. `_INI` readback 后、sleep/resume 后 GEN 是否被固件重写。
4. Apple ACPICA debug 输出是否进日志（无法 boot 前开启）。
5. `_UID` 为 Method 时是否被求值/发布（只验证了 Name→字符串）。
6. REL OpenCore `Target=67` 是否实际写文件；长时间稳定性（本基线 3h20m、0 睡眠）。

## 9. 复现命令（只读）
```sh
sw_vers; uname -a; sysctl kern.boottime; uptime
ioreg -n AppleACPIPlatformExpert -r -d 1 -l -w0 | grep -o '"ACPI Statistics" = {[^}]*}'
ioreg -p IOACPIPlane -l -w0 | grep -o '"acpi-wake-gpe" = [0-9]*' | sort | uniq -c
pmset -g log | tail -3; sysctl debug.acpi_flags debug.acpi_layer debug.acpi_level
ioreg -p IOACPIPlane -w0 | grep -c '+-o'                 # 219
ioreg -l -w0 | grep -c 'E4RS'                            # 0
ioreg -p IOACPIPlane -l -w0 | grep -B4 -A2 'ACID0001'    # EC: name/_STA
ioreg -p IOACPIPlane -l -w0 | grep -B4 -A2 '"APP0002"'   # PNLF: name/_STA/_UID
T0="2026-11-28 16:00:00"; T1="2026-11-28 16:06:00"
/usr/bin/log show --start "$T0" --end "$T1" --style compact \
  | grep "(AppleACPIPlatform)" | grep -E "SSDT 0x|ACPI Error"
grep -i -c acpi /var/log/system.log                      # 0
```

> 一句话：今天**无解**；未来 boot 先用 **boot 日志 SSDT 转储**证明表加载，再用**纯 `_STA`
> oracle SSDT + ioreg** 证明 `_INI`/读 `E4RS`；GEN 独立读数必须靠 kext（**NO-GO**），
> 本轮只能接受“候选自报 + 无 storm”的弱证据。
