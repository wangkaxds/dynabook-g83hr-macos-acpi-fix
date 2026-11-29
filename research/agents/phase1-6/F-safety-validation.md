# F — 安全性 / 性能 / 功能验证审计

> 范围：只读审计。未写入任何寄存器、未改 EFI/ACPI/BIOS、未重启、未运行 V8.90。
> 产物：本文件。命令分为“只读”与“未来授权后的设计”；本报告未执行任何硬件/EFI 写操作。
> 证据基线：E2/E3 bundle `<SD_VOLUME>/gpe-diag/e2e3-20261128-082059`（`shasum -a 256 -c SHA256SUMS` exit 0，34/34）；工作副本 `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/`；DSDT 反编译 `Captures/SysReport-20261127-0513/ACPI/DSDT.dsl`。

---

## 0. 结论摘要

1. **五个 E2/E3 脚本的“硬件只读”合规：PASS。** `gpe_e3_probe.py` 以 `os.O_RDONLY` 打开 `/dev/mem`，只用 `PROT_READ` 的 `mmap`/`pread`；`gpe_sampler.py` 只读 sysfs/proc；`gpe_e3_compare.py` 只读 JSON；`gpe_e2_three_phase.sh` 只做 SD 卸载 + 结果复制；`run_bc.sh` 只调用上述脚本。未发现 `pwrite`、`O_RDWR`、`PROT_WRITE`、`setpci` 写、`devmem` 写、`ioctl`、`reboot`。
2. **但 `check_addr()` 不能原样用于写路径。** 它只校验**起始地址**，不校验 `addr+size` 的每一页；对不在 `/proc/iomem` 且 `>=0x80000000` 的地址一律放行（“MMIO assumption”）；对 NVS 地址一律“ACPI NVS assumed”。读路径可以接受，写路径必须改成 `check_range()` + 命名区域校验。
3. **地址链本身成立，PNP 区域不是正确的校验器。** `LPCB=0xFD000000` + GPCL group 14 community `0x6A0000` + STS `0x14C` = `0xFD6A014C`；GEN `=0xFD6A016C`；bit4。`0xFD6A0000` 确实不在 PNP0C02 `0xFD000000–0xFD68FFFF` 内，但它在 `\_SB.GPI0._CRS` 的 `Memory32Fixed` 窗口（`LPCB+0x6A0000`, length `0x10000`）内，并被 Linux 资源 `INT34C5:00 [0xfd6a0000-0xfd6affff]` 认领。**校验 `GPI0._CRS`/`INT34C5:00`，不要校验 PNP0C02。**
4. **现有 `SSDT-G83-GEN0.dsl` 的目标是错的：`GEN0(\PSW2)` 清的是 PSW2（group 12 / GPP_F_4），不是实际候选 `0x000E0004`（group 14 / GPP_E_4 / gpio324）。** 按现设计写入既不能止住 0x6F，又可能误关 RP08 的 wake。**不可按现设计安装。**
5. **`0xFFFFFFFF` vs mmap 的矛盾未解释。** 同一窗口，直接 `/dev/mem` 读回 `0xffffffff`，E3 的 mmap 读回 `0x14`/`0x10010` 且在 A/B/C 三相稳定。写入前必须在**同一条 ACPI OperationRegion 路径**读回；`/dev/mem` 的读数不能作为唯一依据。
6. **回滚可行，但备份有缺口。** `469ccc87…` 的 `OC/` 备份 hash 已核（config `469ccc87…`、`OpenCore.efi 9ef21f9d…`）；但 stable 备份只有 `OC/`，没有 `BOOT/`，且 `SHA256SUMS` 自条目校验失败（175/176 OK）。写前必须做**完整 ESP**备份（含 `EFI/BOOT`），并先走 USB 测试 ESP，再动内置 ESP。
7. **性能上不能把 GPE 计数当 CPU%。** 352/s 可以是 0.7% CPU，也可以是 100%；必须测每次 dispatch 的 µs/cycles，并用 mask/unmask 或 macOS 硬屏蔽做 A/B。设计见 §6。
8. **功能回归必须覆盖全部 12 项**，且不能把“SD wake 可丢”的旧授权套到 GPP_E_4：E3 已排除 PSW2，GPP_E_4 的板级信号仍未知（默认 pin name 只是 `SATA_DEVSLP_0`）。见 §7。

---

## 1. 审计范围与方法

| 项 | 内容 |
|---|---|
| 审计对象 | `gpe_sampler.py`、`gpe_e3_probe.py`、`gpe_e3_compare.py`、`gpe_e2_three_phase.sh`、`run_bc.sh`；`Tools/` 同名副本与 SD 副本 SHA256 完全一致 |
| 附加对象（非 E3 主路径） | `Tools/linux-gpe-diag.sh`、`Tools/verify_gpe_fix.sh`；见 §2.5 |
| 方法 | 逐行静态审计；`ast.parse` 语法检查；`bash -n`；`grep` 写路径；`shasum`；`plistlib` 只读解析；DSDT 反编译交叉核对；Linux pinctrl 源码核对寄存器偏移 |
| 未做 | 未执行 E3 探针；未打开 `/dev/mem`；未运行 `powermetrics`/`perf`/`bpftrace`；未挂载/修改 EFI；未重启 |
| 脚本 hash | `gpe_sampler.py 6300b004…`、`gpe_e3_probe.py 91ce0d69…`、`gpe_e3_compare.py 3a72b218…`、`gpe_e2_three_phase.sh 31dccdf2…`（SD 与 `Tools/` 一致） |

---

## 2. 脚本只读合规审计

### 2.1 结论表

| ID | 检查 | 结果 | 证据 / 说明 |
|---|---|---|---|
| S-01 | `gpe_sampler.py` 只读 sysfs/proc | **PASS** | `open(path, "r")` L31；`/proc/interrupts` L67；无 `/dev/mem` |
| S-02 | `gpe_sampler.py` 输出只写 outdir | **PASS** | `samples.csv` L184、raw L193、`summary.txt` L224 |
| S-03 | `gpe_e3_probe.py` `/dev/mem` 只读 | **PASS** | `os.open(path, os.O_RDONLY)` L148 |
| S-04 | `gpe_e3_probe.py` mmap 只读 | **PASS** | `mmap.MAP_SHARED, mmap.PROT_READ` L177；无 `PROT_WRITE` |
| S-05 | 无 pwrite/ioctl/PCI 写/端口写 | **PASS** | 全文件仅 `os.pread` L181；无 `pwrite`/`ioctl`/`setpci`/`outb` |
| S-06 | 输出只写 outdir | **PASS** | `open(..., "w")` L362/389/430/436/444/640/660；均为结果文件 |
| S-07 | `check_addr()` 校验完整范围 | **FAIL（通用）** | 只检查 `addr`，不检查 `addr+size` L232–243；`read()` 可跨页 L166–191。本次 4 字节读未跨入 System RAM，但写路径不可复用 |
| S-08 | 未在 iomem 的 MMIO 处理 | **PARTIAL** | `addr >= 0x80000000` 直接放行 L239–242；不要求命名资源/`_CRS` |
| S-09 | NVS 地址校验 | **PARTIAL** | 未命中 iomem 时 “ACPI NVS assumed” L243；不要求落在 `ACPI Non-volatile Storage` |
| S-10 | `pad == 0` 语义 | **FAIL（正确性）** | `decode_pad(0)` 当作 group0/pin0，`zero` 标记未被调用方使用 L257–265、L285–318；导致 P0WK..P3WK 打印 group0 的 STS/GEN（本次 `0x220408`），易误读 |
| S-11 | `PCHS` 读失败处理 | **PARTIAL** | `pkg = GPCL if pchs == 2 else GPCH` L398–401；读失败/None 会静默选 GPCH |
| S-12 | `LPCB` 合法性 | **PARTIAL** | 只拒绝 `0`/`0xFFFFFFFF` L433；其它非法值若 `>=0x80000000` 仍会读 |
| S-13 | 页交叉算术 | **PASS** | `page = addr & ~0xFFF`、`off`、`n = min(size, 0x1000-off)`、循环 L170–190；`mmap` offset 页对齐 L176–178 |
| S-14 | mmap 失败回退 | **PARTIAL** | `pread` 回退 L180–187；错误信息只带 mmap 异常；mmap 成功但物理页无效可能 SIGBUS（无信号处理） |
| S-15 | 字段长度边界 | **PARTIAL** | `read_field` 不校验 `base+off+width` 是否在 GNVS/PNVA/SANV 声明长度内 L246–254；当前常量正确 |
| S-16 | 全表扫描限制在 `_CRS` | **PARTIAL** | 扫描 GPCL 全部 group（含 community `0x6B`/`0x6C`，L101–102、L90）；PCHS=2 的 `GPI0._CRS` 不含这两个窗口（DSDT 44619–44643）。本次读到 0，未崩溃，但不应作为通用做法 |
| S-17 | `gpe_e3_compare.py` 只读 | **PASS** | 仅 `open(path, "r")` L26；无设备访问 |
| S-18 | `gpe_e2_three_phase.sh` 硬件只读 | **PASS** | 仅 `umount`/`sync`/`cp` SD 结果 L45–72、L164–167；无 `/dev/mem`/PCI/sysfs 写/EFI 写 |
| S-19 | `gpe_e2_three_phase.sh` 错误处理 | **PARTIAL** | `set -u` 非 `-e`；`umount` 检查 L63；`run_e3` 失败继续 L107–109；可接受 |
| S-20 | `run_bc.sh` 只读 | **PASS** | 仅调用 sampler/probe L7–14；无硬件写 |
| S-21 | `run_bc.sh` 错误可见性/超时 | **PARTIAL** | `2>/dev/null` 隐藏错误；`while` 无超时 L4/L10；低风险 |
| S-22 | `--label`/`--outdir` 路径穿越 | **FAIL（低）** | `outdir = os.path.join(args.outdir, args.label)` L341；`--label ../..` 可写出 outdir。非硬件安全，但应校验 |
| S-23 | 无 EFI/磁盘/重启 | **PASS** | 五个脚本无 `dd`/`mkfs`/`bless`/`reboot`/`shutdown`/`nvram` 写 |
| S-24 | `gpe_sampler.py` 计数解析 | **PARTIAL** | `int(parts[0], 0)` L53；Python3 对前导 0 会 ValueError；sysfs 计数通常无前导 0，风险低 |

> 统计：**PASS 11 / PARTIAL 10 / FAIL 3**。FAIL 均不是“硬件写”，但 S-07（范围校验）和 S-10（pad==0）会影响未来写路径的正确性；S-22 是低危路径穿越。PARTIAL 表示“本次输入下成立，但不能作为写路径的保证”。

**文件打开模式（逐项）：**

- `gpe_sampler.py`：L31 `open(path, "r")`（sysfs 计数）；`/proc/interrupts` L67 `open(..., "r")`；输出 L184/193/224 `open(..., "w")`（只写结果目录）。
- `gpe_e3_probe.py`：L148 `os.open("/dev/mem", os.O_RDONLY)`；L206 `open("/proc/iomem", "r")`；L181 `os.pread`（只读）；输出 L362/389/430/436/444/640/660 `open(..., "w")`。
- `gpe_e3_compare.py`：L26 `open(path, "r")`（JSON）。
- `gpe_e2_three_phase.sh`：无直接文件 `open`；只用 `findmnt`、`umount`、`sync`、`cp`（SD 结果）。
- `run_bc.sh`：无直接文件 `open`；只调用上述 Python 脚本。
- **未发现** `O_RDWR`、`O_WRONLY`（除结果输出）、`O_CREAT` 用于设备、`pwrite`、`ioctl`、`setpci` 写、`devmem` 写、`outb`、`reboot`。

### 2.2 四类专项结论

| 专项 | 结论 | 说明 |
|---|---|---|
| 地址校验 | **FAIL（通用）/ PASS（本次）** | `check_addr` 只查起始地址（F-1）；本次 GNVS/GPIO 4 字节读未越界；写路径必须 `check_range` + 命名区域 |
| 溢出 | **PASS** | Python 大整数，无 32 位回绕；`addr+size` 不做 32 位掩码；风险在范围而非溢出 |
| 对齐 | **PASS（读）/ 需断言（写）** | `mmap` offset 页对齐；`u32` 4 字节读；写 `GPE_EN` 必须 4 字节对齐，`PADCFG0` 按 `nregs*4` |
| 页交叉 | **PASS（机制）/ FAIL（校验）** | `read()` 的 `n = min(size, 0x1000-off)` 正确跨页；但 `check_addr` 不验证跨页范围 |
| 错误处理 | **PARTIAL** | mmap 失败回退 `pread`；字段错误收集；但 SIGBUS、短读、`--label` 路径、PCHS 读失败未硬失败 |

### 2.3 关键缺陷（会影响未来写路径）

**F-1 `check_addr()` 只校验起始地址。**  
`PhysReader.read(addr, size)` 可以跨页；`check_addr` 只对 `addr` 查 `/proc/iomem`。如果 `addr` 位于非 RAM 区域末尾、`size` 跨入 System RAM，读/写会越过允许范围。本次 GNVS 窗口、GPIO 4 字节读均未跨界，但任何写脚本必须新增：

```python
def check_range(addr, size, ranges, kind):
    for page in range(addr & ~0xFFF, (addr + size - 1) & ~0xFFF, 0x1000):
        ok, why = check_addr(page, ranges, kind)
        if not ok:
            return False, why
    return True, "all pages allowed"
```

**F-2 MMIO 放行条件过宽。**  
`addr >= 0x80000000` 且不在 `/proc/iomem` 就允许；这只说明“不是低内存”，不说明是 GPIO。写路径必须要求地址落在 `\_SB.GPI0._CRS` 的 `Memory32Fixed` 窗口内，且 `/proc/iomem` 名字为 `INT34C5:00`（或对应的 ACPI GPIO 资源）。

**F-3 `pad == 0` 被当成有效 pad。**  
`decode_pad` 设置了 `zero=True`，但 `read_pad_state` 不检查；P0WK..P3WK=0 时仍读 group0 的 STS/GEN。本次输出 `STS@0xfd6e0140=0x00220408` 是 group0 的寄存器，不是 P0WK。写路径若沿用此逻辑，可能误读/误写 group0。

**F-4 `PCHS` 读失败静默选 GPCH。**  
本机 `PCHS=2` 应选 GPCL；若读失败，`pkg=GPCH` 会得到另一套 community/offset，地址全错。写路径必须 `PCHS == 2` 硬失败。

**F-5 全表扫描越过 `_CRS`。**  
PCHS=2 的 `GPI0._CRS` 只有 `+0x6E0000/+0x6D0000/+0x6A0000/+0x690000` 四个 64K 窗口；GPCL 仍包含 `0x6B`/`0x6C` 行。扫描会读 `0xFD6B....`/`0xFD6C....`，不在任何声明的 GPIO 窗口内。本次未崩溃，但写路径必须只遍历 `_CRS` 窗口。

**F-6 mmap 的 SIGBUS 风险。**  
`mmap` 成功不代表物理页可访问；读无效 MMIO 可能 SIGBUS 直接杀进程。读路径可接受；写路径建议用 `pread` 或 ACPI OperationRegion，避免 mmap 写。

**F-7 `--label` 路径穿越。**  
低风险；建议 `re.fullmatch(r"[A-Za-z0-9._-]+", args.label)`。

**F-8 `gpe_sampler.py` `int(..., 0)`。**  
改为 `int(parts[0], 10)` 更稳；不影响本次结果。

### 2.4 只读合规的正面证据

- `gpe_e3_probe.py` 文件头明确“never writes”；代码中唯一的 `write` 是结果文件。
- 没有 `mmap.PROT_WRITE`、`os.O_RDWR`、`os.pwrite`、`fcntl.ioctl`、`subprocess`、`ctypes`。
- `gpe_e3_probe.py` 结束时打印 “No register was written.”；与代码一致。
- E2/E3 结果中 `No register was written` 出现于 `gpeA.log:157/372`。

### 2.5 附加脚本（非 E3 主路径，不作为 E3 证据）

| 脚本 | 问题 | 结论 |
|---|---|---|
| `Tools/linux-gpe-diag.sh` | L124 `mount -t debugfs`；L125/L167 `modprobe acpi_debugger/ec_sys`；L154 向 `/sys/kernel/debug/acpi/acpidbg` 写 `Evaluate ...`（AML 执行，可能触发方法副作用）；L237–248 仅文档化 mask test（未执行） | **不是严格只读**；不要用它替代 E3；如使用需单独授权 |
| `Tools/verify_gpe_fix.sh` | L39 `echo '<REDACTED-PASSWORD>' \| sudo -S` 硬编码 sudo 密码；L39 `spindump` 写 `/tmp` | **安全缺陷**：移除硬编码密码并轮换；该脚本只读硬件，但不应保留明文密码 |

---

## 3. 寄存器访问路径审计：GPP_E_4

### 3.1 地址链（全部可复算）

| 项 | 值 | 来源 |
|---|---:|---|
| `PCHS` | `0x2` | E3 JSON / `e3.txt`；`PCHL=2`、`PCHH=1`（DSDT 15703/15711） |
| `LPCB` | `0xFD000000` | PNVA+0x9C（E3 JSON） |
| GPCL[14] community | `0x6A0000` | `gpe_e3_probe.py` L99；DSDT GPCL |
| GPCL[14] pad_count / STS off / GPIO base | `0x19` / `0x14C` / `0x140` | 同上 |
| STS | `0xFD6A014C` | `LPCB + 0x6A0000 + 0x14C` |
| GEN | `0xFD6A016C` | `STS + 0x20`（DSDT `Field` offset 0x20） |
| bit / mask | `4` / `0x00000010` | `pin=4`, `dword=0`, `bit=4` |
| 当前 STS | `0x00000014`（bit2、bit4） | E3 A/B/C 一致 |
| 当前 GEN | `0x00010010`（bit4、bit16） | E3 A/B/C 一致 |
| GPIO 号 | `324` = `0x140 + 4` | E3 candidate |
| Linux pin | `230` = GPP_E_4 | `pinctrl-tigerlake.c` `tgllp_community4_gpps`（GPP_E 226–250, gpio_base 320） |
| 默认 pin name | `SATA_DEVSLP_0` | 同上（只是默认名，不是板级网表证明） |

DSDT 依据：
- `GINF`/`GADR`：`DSDT.dsl:17255–17342`；`GADR(g,5) = GINF(g,0) + LPCB + GINF(g,5)`。
- `CAGS`（STS RW1C，只写 STS，不写 GEN）：`DSDT.dsl:18246–18320`。
- `ISME`（读 `STSX & GENX`，按 bit 返回）：`DSDT.dsl:18325–18401`。

### 3.2 为什么“PNP 区域外”不是问题

`/proc/iomem` 的 `pnp 00:03 [0xfd000000-0xfd68ffff]` 与 DSDT `\_SB.PRRE`（PNP0C02, `_UID "PCHRESV"`）的 `SBR0` 完全匹配：`LPCB + 0x0`，长度 `0x690000`，即 `0xFD000000–0xFD68FFFF`（`DSDT.dsl:20536–20632`）。它**故意在 +0x68FFFF 结束**，因为 GPIO community 窗口从 +0x690000 开始，由 `\_SB.GPI0._CRS` 单独声明：

- `GPI0._HID`：若 `GPHD == 1` → `PNP0C02`；否则 `PCHS == PCHH` → `INT34C6`；否则 `INT34C5`（`DSDT.dsl:44431–44467`）。本机 Linux 实际绑定 `INT34C5:00`，故走 `INT34C5` 分支。
- 本机 `PCHS=2`、`PCHH=1` → `INT34C5`；`_CRS` 走 `Else` 分支 `RBFL`，声明四个 `Memory32Fixed`：
  - `LPCB + 0x6E0000`、`+0x6D0000`、`+0x6A0000`、`+0x690000`，每个 `0x10000`（`DSDT.dsl:44619–44643`）。
- 所以 `0xFD6A0000–0xFD6AFFFF` 是 `GPI0` 的 community 2 窗口，`0xFD6A014C/0xFD6A016C` 在窗口内。
- Linux `INT34C5:00 [0xfd6a0000-0xfd6affff]` 是内核 pinctrl 驱动对同一 `_CRS` 资源的认领；E3 JSON 的 `pads.PSW2.region` 即此值（`gpe-results/A-inserted/e3.json`）。

**结论：** PNP0C02 是 PCHRESV 的保留区，不是 GPIO 的校验器；正确的地址证明是 `GPI0._CRS` + `INT34C5:00` + `GADR` 复算。E3 脚本对 `LPCB` 打印 `pnp 00:03`，对 pad 的 JSON `region` 打印 `INT34C5:00`；两者不矛盾。

### 3.3 `0xFFFFFFFF` vs mmap 的矛盾

- **观察 [L1]**：E3 的 `PhysReader` 优先 mmap，A/B/C 三相和 smoke 都得到 `STS=0x14`、`GEN=0x10010`；`E2E3_SUMMARY.md:65` 记录“直接 `/dev/mem` 读该窗口返回 `0xffffffff`”。
- **可能原因 [L3，未证实]**：
  1. 读取地址/宽度不同（漏加 `LPCB`、读 `STS` vs `GEN`、32 vs 64 位、读 `0xFD6A0150` 等未实现 dword）；
  2. GPIO community 当时处于 D3/未供电，mmap 后续被 pinctrl 驱动/访问唤醒；
  3. `/dev/mem` 的 `pread` 路径（`xlate_dev_mem_ptr`/`ioremap`）与 mmap 路径行为不同；
  4. 读取发生在不同 boot（无 `iomem=relaxed` 或驱动未绑定）。
- **影响**：同一地址两种路径读数不一致，说明“读回”必须使用**与写入相同**的路径。若未来用 ACPI OperationRegion 写，必须先用同一 OperationRegion 读；若读回 `0xFFFFFFFF`，立即中止。
- **不要**用 `/dev/mem` 写来“绕过”这个矛盾。

### 3.4 写语义（必须确认，不可假设）

| 寄存器 | 语义 | 本次值 | 写规则 |
|---|---|---|---|
| GPIO `GPE_STS` `0xFD6A014C` | RW1C（写 1 清） | `0x14` | 只写目标 bit `0x10`；保留 bit2；绝不写 `0xFFFFFFFF` |
| GPIO `GPE_EN` `0xFD6A016C` | 32-bit RW（使能；语义需读回验证，见下） | `0x10010` | 32-bit RMW，清 bit4，保留 bit16 及其它位；不要字节写 |
| GPE block STS `0x186D` bit7 | RW1C | 见 `/sys/.../gpe6F` | 不要作为本次修复目标 |
| GPE block EN `0x187D` bit7 | RW | 见 `/sys/.../gpe6F` | 不要写；这是全局 GPE 使能，不是 GPIO 源门控 |
| GPIO `GPI_IS` `0xFD6A010C` | RW1C（GPIO 中断状态） | 未读 | 与 GPE_STS 不同；不要混用 |
| GPIO `GPI_IE` `0xFD6A012C` | RW（GPIO 中断使能） | 未读 | 与 GPE_EN 不同；不要混用 |

说明：
- `CAGS` 只写 `STSX`（RW1C），不写 `GENX`；`ISME` 只读 `STSX & GENX`。所以“清 GEN”不是 OEM AML 的行为，是我们新增的写，必须自己保证语义。
- `GEN` 的“32-bit RW”不是 DSDT 直接观察到的（DSDT 只读 `GENX`，不写）；它是 Intel GPIO 常规语义 + 当前 `GEN=0x10010`/bit4 使能行为的推断。写前必须读回验证；若 bit4 写不进去，不要换 8/16 位重试。
- `GEN` bit16 当前为 1（GPP_E_16），STS bit16=0；RMW 必须保留。`STS` bit2 当前为 1（GPP_E_2，status-only），清 bit4 时不能顺手清 bit2。
- 若 `GEN` 是 level 源的门控：先清 GEN，再清 STS；若先清 STS，源仍断言会立刻重置。清 GEN 后 STS 可能仍为 1，需要一次 RW1C `0x10`。
- 若写后 `GEN` 读回 bit4 仍为 1：不要换字节/字宽重试；说明寄存器锁定/地址错/电源态错，停止并回滚。

### 3.5 `SSDT-G83-GEN0.dsl` 的缺陷（关键）

| 缺陷 | 证据 | 后果 |
|---|---|---|
| `GEN0(\PSW2)` 目标错 | `SSDT-G83-GEN0.dsl:126`；`PSW2=0x090C0004` → group 12 / GPP_F_4；实际候选 `0x000E0004` → group 14 / GPP_E_4 | 清错 pad；0x6F 不停；可能误关 RP08 wake |
| 无 `LPCB` 校验 | `GEN0` 只检查 `(Local3 & 0xFFFF) != 0xFFFF`（L71） | `LPCB=0` 时可能算到低内存地址；`LPCB=0xFFFFFFFF` 只靠低 16 位判断，保护不足 |
| 无范围/对齐校验 | 无 `GPI0._CRS` 检查；无 `Local3 & 3` 检查 | 可能对非 GPIO 窗口做 RMW |
| 无 `0xFFFFFFFF` 防护 | 直接 `And(GENX, ..., GENX)` L83 | 读到全 1 会把 `0xFFFFFFEF` 写回，破坏寄存器 |
| 无读回/验证 | 写后不读 `GENX`/`STSX` | 无法知道写是否生效、bit16 是否保留 |
| 不清 STS | 只清 GEN | 若 STS 已置位且 GPE block EN=1，SCI 可能仍挂起；需要一次 RW1C |
| 保留 STSX 字段但未用 | L77 定义 `STSX`，L83 只用 `GENX` | 设计不完整 |
| 目标编码未参数化 | `\PSW2` 是 GNVS 字段，不是候选 pad | 应使用 `0x000E0004` 或命名常量，并在注释写明推导 |

**建议：** 在任何安装前，把 `GEN0` 改为 `GEN0(0x000E0004)`；加 `LPCB == 0xFD000000`、`GADR` 范围、4 字节对齐、`GENX != 0xFFFFFFFF`、写后读回、保留 bit16、STS 清理与回滚。或者更稳妥：先只做**只读** SSDT（读 `GENX` 并输出/记录），验证 ACPI 路径与 `/dev/mem`/E3 一致；再考虑写。

---

## 4. 未来写入前的安全清单（单独授权后）

> 以下全部是“未来”步骤；本审计不执行。每一项都必须有输出/截图/哈希，任一项失败即 **STOP**。

### 4.1 Gate 0 — 授权与范围

- [ ] 用户**单独**授权“对 GPP_E_4 的 GPIO `GPE_EN` bit4 做一次 32-bit RMW”。
- [ ] 明确目标不是 PSW2；不是 SD 读卡器 wake；不是 BIOS/EC。
- [ ] 先在 **USB 测试 ESP** 上验证，不动内置 ESP。
- [ ] 已做完整 ESP 备份（§5）。
- [ ] 已记录“不写”基线（§5.4）。

### 4.2 Gate 1 — 固件/地址身份

| 检查 | 命令（只读） | 期望 | 失败动作 |
|---|---|---|---|
| DSDT hash | `sha256sum /sys/firmware/acpi/tables/DSDT` | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` | STOP |
| BIOS | `dmidecode -s bios-version` | `8.60` | STOP |
| 内核参数 | `cat /proc/cmdline` | 含 `iomem=relaxed` | 只读可继续，写 STOP |
| `PCHS` | E3 或 `PNVA+0x00` | `2` | STOP |
| `LPCB` | E3 或 `PNVA+0x9C` | `0xFD000000` | STOP |
| `GADR(14,5)` | `LPCB + 0x6A0000 + 0x14C` | `0xFD6A014C` | STOP |
| `GADR(14,5)+0x20` | 上值 + 0x20 | `0xFD6A016C` | STOP |
| `_CRS` 窗口 | DSDT `GPI0._CRS` / `cat /proc/iomem` | `INT34C5:00 [0xfd6a0000-0xfd6affff]` 包含两地址 | STOP |
| P2SB BAR0 | `lspci -s 00:1f.1 -xxx` 读 0x10；或 `setpci -s 00:1f.1 10.l` | `0xFD000000`；若设备隐藏则记录并用 `_CRS` | STOP if mismatch |

### 4.3 Gate 2 — 归属、锁、电源、pad 模式

| 检查 | 地址/命令（只读） | 期望/判据 | 失败动作 |
|---|---|---|---|
| `PADCFGLOCK` (GPP_E, bit4) | `0xFD6A0098` bit4 | `0`（未锁）；`1` → 视为 STOP，先查 GPE_EN 是否同锁 | STOP |
| `PADCFGLOCKTX` | `0xFD6A009C` bit4 | 记录；`1` 表示 TX 锁 | 记录 |
| `PAD_OWN` (pin4) | `0xFD6A0040` bits 19:16 | 记录；0=host，非0=ACPI/其他 | 若与预期不符 STOP |
| `HOSTSW_OWN` (GPP_E bit4) | `0xFD6A00BC` bit4 | 记录；确认 ACPI/host 归属 | 不明确 STOP |
| `PADCFG0.PMODE` | `PADBAR + (230-171)*nregs*4`；bits 13:10；`nregs` 由 REVID/debounce 决定（TGL-LP 通常 4；先用 debugfs `pinconf-pins` 或 `REVID` 确认） | `0`（GPIO mode）；非0 → 先查 pin function | STOP |
| `PADCFG0.GPIROUTSCI` | 同上 bit19 | 记录；应为 1（SCI 路由） | 0 时 STOP 并解释 |
| `PADCFG0.RXEVCFG` | 同上 bits 26:25 | 记录 level/edge；与 level 风暴一致 | 不一致 STOP |
| GPIO 电源态 | `cat /sys/bus/platform/devices/INT34C5:00/power/runtime_status` | `active`；`suspended` → 先正常唤醒 | STOP |
| P2SB 锁 | PCI 00:1f.1 offset `0xE0` bit1 (`P2SB_E0_MASKLOCK`) | `0`；`1` 记录并评估是否影响 MMIO 写 | 不明确 STOP |
| GPIO SAI/RWAC | 若平台实现，读 SAI lock group（coreboot `GPIO_SAI_*`） | `SAI_HOSTIA_POSTBOOT` 未置位/允许 host 写 | 不明确 STOP |

> 说明：`PADCFGLOCK` 锁的是 pad configuration，不一定锁 `GPE_EN`；不能因为 `PADCFGLOCK=1` 就断言 GEN 可写，也不能因为 `=0` 就断言可写。必须读回验证。`P2SB` 锁主要影响 sideband/SBREG 访问；ACPI `_CRS` 的 SystemMemory 窗口是直接 MMIO，但固件仍可能锁 GPIO 寄存器。**不确定就不写。**

### 4.4 Gate 3 — 读路径一致性

- [ ] 用 mmap 读 `0xFD6A014C`/`0xFD6A016C`，连续 10 次、1s 间隔；`GEN` 应稳定 `0x00010010`，`STS` bit4 应稳定 1。
- [ ] 用 `os.pread` 读同一对地址；值与 mmap 比较。
- [ ] 用 `devmem 0xFD6A014C 32` / `devmem 0xFD6A016C 32`（只读）比较；记录 stdout/errno。
- [ ] 若任一返回 `0xFFFFFFFF` 或三者不一致：**STOP**；先解决电源态/路径问题。
- [ ] 若做 ACPI 只读 SSDT：读 `GENX` 并与上述值比较；不一致 STOP。
- [ ] 读 GPE block：`/sys/firmware/acpi/interrupts/gpe6F` 至少 5 次；`0x186D`/`0x187D` 用 `/dev/port` 只读多次；不要把单次 `disabled` 当“已停”。

### 4.5 Gate 4 — 写序列（只在全部 Gate 通过后）

1. 读 `GEN` 原值 `G0`（期望 `0x00010010`）；读 `STS` 原值 `S0`（期望 `0x14`）；读 `gpe6F` 计数 `C0`。
2. 计算 `G1 = G0 & 0xFFFFFFEF`；断言 `G1` 与 `G0` 只差 bit4；断言 `(addr & 3) == 0`。
3. **32-bit** 写 `GEN = G1`；只写一次。
4. 立即读回 `GEN`：
   - 必须 `== G1`；
   - 必须 `G1 & 0x00010000 == G0 & 0x00010000`（bit16 保留）；
   - 若 `0xFFFFFFFF` 或 bit16 变化 → 立即写回 `G0`，STOP。
5. 读 `STS`；若 bit4=1，写 `STS = 0x10`（RW1C，仅 bit4）；读回；期望 bit4=0（若源仍断言会回 1，说明 GEN 未生效）。
6. 等 100ms，再读 `GEN`/`STS`；等 10s，读 `gpe6F` 计数 `C1`。
7. 成功判据：`GEN` bit4=0、bit16 保留；`STS` bit4=0；`C1-C0 == 0`（或 <1）；无 ACPI error。
8. 失败：写回 `G0`；读回确认；若写回也失败/系统挂起 → 冷启动（见 §5.5），恢复配置。
9. 不做“换 8/16 位重试”；不做“清 GPE block EN”；不做“写 STS 0xFFFFFFFF”。

### 4.6 绝不写入清单

- `PSW2` 的 GEN（group 12 / GPP_F_4）——除非重新证明它是源（E3 已排除）。
- `PADCFG0/1/2`、`HOSTSW_OWN`、`PAD_OWN`、`GPI_IE`、`GPI_IS`。
- GPE block `0x187D` bit7（全局 EN）、`0x186D` bit7（除非单独授权清 STS）。
- EC、PCI config、SPI/BIOS、EFI 变量、NVMe/SD 数据。
- 任何 `devmem` 写、`setpci` 写、`echo > /sys/...`（mask test 也需单独授权）。

---

## 5. 回滚方案：稳定 config `469ccc87…`

### 5.1 现有基线清单（已核对）

| 资产 | 路径 | SHA256 / 状态 |
|---|---|---|
| 稳定 config | `Backups/stable-hardmask-20261127-1938/OC/config.plist` | `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893` |
| 稳定 OpenCore | 同目录 `OC/OpenCore.efi` | `9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4` |
| 稳定 OC 树 | 同目录 `OC/`（ACPI/Drivers/Kexts/Resources） | `SHA256SUMS` 176 条，175 OK；`./SHA256SUMS` 自条目 FAIL（自校验条目问题，不影响 config/OC） |
| 完整 ESP 基线（较旧） | `Baseline-Working-Display/20261127-0213/EFI` | config `a1913441…`；含 `EFI/BOOT`；完整备份，可作兜底 |
| WEX-off 回退 | `Backups/internal-verified-config.plist` | `81770ca8…` |
| 手机救援 EFI | `/Volumes/<PHONE_UEFI>/EFI` | 未改动；WEX off；不要修改 |
| SD 第二份 | `<SD_VOLUME>/Backups/Baseline-Working-Display-20261127-0213/` | 与完整基线对应 |

**缺口：** stable-hardmask 备份只有 `OC/`，没有 `BOOT/`。如果 `BOOT/BOOTx64.efi` 损坏，单靠该备份不能完整恢复。**写前必须新建完整 ESP 备份（含 `EFI/BOOT` 和 `EFI/OC`）。**

### 5.2 写前备份（只读挂载 + 复制，不写硬件）

```bash
# 1) 识别内部 ESP；只读挂载
diskutil list
sudo diskutil mount readOnly disk0s1
ls -la <ESP>/EFI
shasum -a 256 <ESP>/EFI/OC/config.plist
# 期望 469ccc87...

# 2) 完整复制（保留 xattr/resource fork）
TS=$(date +%Y%m%d-%H%M%S)
DEST="$HOME/Documents/Hackintosh-Diagnostics/Backups/pre-gen0-$TS"
mkdir -p "$DEST"
sudo ditto <ESP>/EFI "$DEST/EFI"

# 3) 生成/校验 manifest（排除 manifest 自身）
cd "$DEST"
find EFI -type f -print0 | xargs -0 shasum -a 256 > SHA256SUMS
shasum -a 256 -c SHA256SUMS

# 4) 第二份到 SD（只写 SD 的 gpe-diag/，不碰 EFI/）
mkdir -p <SD_VOLUME>/gpe-diag/backups/pre-gen0-$TS
ditto "$DEST/EFI" "<SD_VOLUME>/gpe-diag/backups/pre-gen0-$TS/EFI"
```

> 不要把 `OC` 备份到 ESP 自身；ESP 只有 64MB，放不下两份。备份放 Mac 工作区 + SD。

### 5.3 硬屏蔽保持（不可在第一次实验删除）

稳定 config 中与 0x6F 相关的三组 patch 必须保持 `Enabled=true`：

| Patch | Find/Replace 要点 | 作用 |
|---|---|---|
| `GGPE fallback 0x6F -> 0x69` | `A4 0A 6F A1` → `A4 0A 69 A1` | 非直接 pad 的 `GGPE` 返回 0x69，macOS 走 `_L69` |
| `_L6F -> XL6F` | `14 4F 08 5F 4C 36 46 00` → `14 4F 08 58 4C 36 46 00` | OEM `_L6F` 退出，给新 `_L6F` 让位 |
| RP03/04/05/08 `_PRW -> XPRW` | 四个 patch | 抑制 macOS GPIO wake |

验证命令（只读）：

```bash
python3 - <<'PY'
import plistlib
p='<HOME>/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC/config.plist'
d=plistlib.load(open(p,'rb'))
for e in d['ACPI']['Patch']:
    c=e.get('Comment','')
    if any(k in c for k in ('_L6F','GGPE','_PRW')):
        print(e.get('Enabled'), c)
PY
```

- 新增 `SSDT-G83-GEN0.aml` 时，**不要**删除 `_L6F→XL6F`；否则会出现两个 `_L6F` 或 OEM handler 重新接管。
- 不要重命名 `AL6F`；`GEN0` 只调用 `AL6F`，不需要改它。
- `SSDT-G83-GPEMASK`、`L6FHPME`、`L6FMASK` 保持禁用（当前 config 即如此）。
- 改完后 `ocvalidate` 必须通过；config hash 记录为新值，旧值 `469ccc87…` 保留在备份。

### 5.4 “不写”基线（no-write baseline）

在当前稳定 config 下、**不做任何寄存器写/不加新 SSDT**，采集：

```bash
mkdir -p Captures/baseline-$(date +%Y%m%d-%H%M%S)
cd Captures/baseline-*
# ACPI 计数（只读）
ioreg -lw0 -n AppleACPIPlatformExpert > ioreg-acpi.txt
# 60s 采样
for i in $(seq 1 60); do
  ioreg -lw0 -n AppleACPIPlatformExpert | grep -o '"ACPI Statistics" = {[^}]*}' | head -1
  sleep 1
done > acpi-stats-60s.txt
# 功耗/温度/风扇（read-only; powermetrics 需要 root）
sudo powermetrics --samplers cpu_power -n 60 -i 1000 -o powermetrics-60s.txt
# 若平台支持 smc sampler：sudo powermetrics --samplers smc -n 1
# 若 smc 不可用：sudo powermetrics -A -n 1 -i 1000，或 ioreg -rn AppleSMC
# 断言/睡眠/电池
pmset -g log > pmset-log.txt
pmset -g assertions > pmset-assertions.txt
pmset -g batt > pmset-batt.txt
# CPU/kernel_task
top -l 3 -s 1 -n 10 -o cpu -stats pid,command,cpu,time > top.txt
sudo spindump -notarget 1 -o spindump.txt
# 硬件清单
system_profiler SPDisplaysDataType SPPowerDataType SPAudioDataType SPUSBDataType SPBluetoothDataType SPAirPortDataType SPStorageDataType > system-profiler.txt
kextstat | grep -Ei 'WhateverXe|Voodoo|AppleALC|AirportItlwm|Realtek|IntelBluetooth|S0ix' > kexts.txt
find . -maxdepth 1 -type f -print0 | xargs -0 shasum -a 256 > SHA256SUMS
```

判据：SCI 约 24–29/s（0x6E only）；`gpe6F` 静止；package power ~5.75W、49°C 量级（HANDOFF 记录）；`kernel_task` 空闲；功能矩阵全过。任何显著偏差先查环境，不要开始写实验。

### 5.5 变更/回滚流程

1. **USB 测试 ESP 优先**：把完整 `EFI/` 复制到 USB 的 FAT32 ESP，改 USB 的 `config.plist`，从 USB 启动测试；内部 ESP 不动。
2. **单变量**：第一步只加“无 GEN0 的 `_L6F` 包装器”做对照（Step 1），确认 0x6F 是否复现；不复现则不要加 GEN0，先查 `GGPE` patch。
3. **第二步**才加修正后的 `GEN0(0x000E0004)`；仍只动 USB ESP。
4. 通过后才复制到内部 ESP；复制前再做一次完整 ESP 备份。
5. **回滚触发**：无法启动/黑屏/panic、Wi-Fi/BT/触控/SD/音频/USB/显示任一功能丢失、睡眠唤醒失败、0x6F 更严重、温度/功耗明显恶化、`ocvalidate` 失败。
6. **回滚步骤**：
   ```bash
   # 从救援 EFI 启动 macOS 后
   diskutil list
   sudo diskutil mount disk0s1
   BACKUP="$(ls -dt "$HOME/Documents/Hackintosh-Diagnostics/Backups"/pre-gen0-* | head -1)"
   sudo mv <ESP>/EFI/OC "<ESP>/EFI/OC.bad-$(date +%Y%m%d-%H%M%S)"
   sudo ditto "$BACKUP/EFI/OC" <ESP>/EFI/OC
   sudo sync
   shasum -a 256 <ESP>/EFI/OC/config.plist   # 必须 469ccc87...
   ```
   若 `BOOT` 也损坏，从完整 ESP 备份恢复整个 `EFI/`；若内置 ESP 不可挂载，用手机 `<PHONE_UEFI>` 救援 EFI 或 USB 救援。
7. **GEN 写的回滚**：写回原值 `0x00010010`；若系统挂起/写不进去，**冷启动**（关机再开）让固件重新初始化 PCH GPIO；不要只做 warm reboot 就假设已恢复。
8. **验证**：恢复后重新采集 §5.4 基线；config hash、`ocvalidate`、功能矩阵三项都过才算回滚完成。

### 5.6 回滚目标优先级

| 场景 | 目标 |
|---|---|
| 只改 config，未改 ACPI | 恢复 `OC/config.plist`（`469ccc87…`） |
| 加了 SSDT/config | 恢复整个 `OC/`（stable-hardmask 备份） |
| `BOOT`/`OpenCore.efi` 损坏 | 恢复完整 `EFI/`（`Baseline-Working-Display` 或新完整备份） |
| 显示/WEX 回退 | `Backups/internal-verified-config.plist`（`81770ca8…`，WEX off） |
| 内置 ESP 不可用 | 手机 `<PHONE_UEFI>` / USB 救援 EFI |

---

## 6. 性能测量设计（不把 GPE 计数当 CPU%）

### 6.1 原则

1. **计数 ≠ 成本**：352 GPE/s 只说明 dispatch 次数；CPU% 取决于每次 handler 的时间。必须测 `µs/dispatch` 或 `cycles/dispatch`。
2. **A/B 对照**：同一机器、同一负载、同一亮度/电源/外设；对比 (a) Linux 未打补丁风暴、(b) Linux `gpe6F` mask（需单独授权，内核状态，非硬件写）、(c) macOS `469ccc87` 硬屏蔽。
3. **统计**：每项 3 次 × 10–60s；报告 median/IQR；不要用单次采样。
4. **归因**：先确认 `SCI ≈ gpe6F + gpe6E + others`；若 SCI 远大于 GPE，查 EC/AML/其他中断。
5. **不要**用 `powermetrics` 的估计功率做跨设备比较；只做同机 A/B。

### 6.2 指标与命令

| 指标 | macOS（只读） | Linux（只读） | 采样 | 备注 |
|---|---|---|---|---|
| GPE 0x6F rate | `ioreg -lw0 -n AppleACPIPlatformExpert` 的 `GpeCount`/`SciCount` | `cat /sys/firmware/acpi/interrupts/gpe6F` | 1 Hz × 120s | delta/dt；不比较跨 boot 原始计数 |
| SCI rate | 同上 `SciCount` | `cat /sys/firmware/acpi/interrupts/sci` | 1 Hz | `sci` 可能含 0x6E/其他 |
| CPU idle / kernel_task | `top -l 3 -s 1 -n 10 -o cpu`; `spindump`; `powermetrics --samplers tasks` | `mpstat -P ALL 1`; `pidstat -u 1`; `perf stat` | 1–10s | 同负载 |
| Package power | `sudo powermetrics --samplers cpu_power -n 60 -i 1000` | `turbostat --show PkgWatt,CPU%c1,CPU%c6,CPU%c7,Busy%,Bzy_MHz --interval 1 -- sleep 10` | 1s | macOS 为估计值 |
| C-state residency | `powermetrics -A`（package C-state/interrupt 频率）；`pmset -g therm` | `turbostat`；`cpupower idle-info` | 1s | 字段名随版本变，记录原始输出 |
| Temp/fan | `sudo powermetrics --samplers smc`; `--samplers thermal` | `sensors`; `/sys/class/thermal/thermal_zone*/temp` | 1s | fan 可能 0 |
| Battery | `pmset -g batt`; `ioreg -rn AppleSmartBattery -w0` | `upower -d`; `/sys/class/power_supply/BAT0/uevent` | 10s | 固定 AC/电池状态 |
| Handler cost | `spindump`/`sample kernel_task`; `dtrace` fbt（若 SIP 允许） | `bpftrace`/`ftrace`/`perf` | 10s | 见 §6.3 |
| Interrupt rate | `powermetrics -A` 的 interrupt 频率 | `/proc/interrupts` SCI 行 | 1s | 与 GPE 对照 |

> macOS 的 `powermetrics` 需要 root；`-A` 用于发现当前版本可用字段（字段名随版本变化，记录原始输出）。Linux 的 `perf`/`bpftrace`/`trace-cmd` 可能未安装；按可用工具降级，不要为了装工具改系统。

### 6.3 实际 handler 成本（不执行，仅设计）

**Linux（推荐顺序）：**

```bash
# 0) 先确认符号/事件存在（只读）
# tracefs 也可能挂在 /sys/kernel/debug/tracing；两者任一存在即可
grep -E 'acpi_ev_gpe_dispatch|acpi_ev_gpe_detect|acpi_hw_clear_gpe|acpi_os_read_port' \
  /sys/kernel/tracing/available_filter_functions 2>/dev/null \
  || grep -E 'acpi_ev_gpe_dispatch|acpi_ev_gpe_detect|acpi_hw_clear_gpe|acpi_os_read_port' \
  /sys/kernel/debug/tracing/available_filter_functions 2>/dev/null
ls /sys/kernel/tracing/events/acpi 2>/dev/null || ls /sys/kernel/debug/tracing/events/acpi 2>/dev/null

# 1) bpftrace：每次 dispatch 的 ns 分布（需要 root；不写硬件）
sudo bpftrace -e '
kprobe:acpi_ev_gpe_dispatch { @start[tid] = nsecs; }
kretprobe:acpi_ev_gpe_dispatch /@start[tid]/ {
  @ns = hist(nsecs - @start[tid]);
  delete(@start[tid]);
}'

# 2) perf：总 cycles / dispatch
sudo perf stat -a -e cycles,instructions,irq:softirq_entry,irq:irq_handler_entry -- sleep 10
sudo perf record -a -g -e cycles -e irq:softirq_entry -- sleep 10
sudo perf report --stdio --sort comm,dso,symbol

# 3) ftrace function_graph（相对成本；会扰动时序）
cd /sys/kernel/tracing
echo function_graph > current_tracer
echo acpi_ev_gpe_dispatch > set_graph_function
echo 1 > tracing_on; sleep 10; echo 0 > tracing_on
cat trace > /tmp/gpe-ftrace.txt

# 4) 系统级
sudo turbostat --show PkgWatt,CPU%c1,CPU%c6,CPU%c7,Busy%,Bzy_MHz --interval 1 -- sleep 10
mpstat -P ALL 1 10
pidstat -u 1 10
```

**macOS：**

```bash
# 采样内核栈；统计落在 ACPI/SCI 路径的样本
sudo spindump -notarget 1 -o /tmp/spindump.txt
sudo sample kernel_task 10 1 -file /tmp/kernel_task.txt
sudo powermetrics --samplers tasks -n 10 -i 1000 -o /tmp/tasks.txt

# 若 SIP 允许且符号存在（先 dtrace -l | grep -i gpe）
sudo dtrace -n '
fbt::acpi_ev_gpe_dispatch:entry { self->ts = timestamp; }
fbt::acpi_ev_gpe_dispatch:return /self->ts/ {
  @ns = quantize(timestamp - self->ts);
}'
```

**分析公式：**

```
gpe_rate      = Δgpe6F / Δt
sci_rate      = Δsci   / Δt
handler_us    = Δcycles / Δgpe6F / cpu_freq_MHz      # 或 bpftrace p50
cpu_percent   = handler_us * gpe_rate / 1e4          # µs/s -> %
cycles_per_gpe= Δcycles / Δgpe6F
```

- 如果 352/s 下 `handler_us ≈ 20µs`，CPU ≈ 0.7%；如果 `≈ 2.8ms`，CPU ≈ 100%。**这就是为什么不能把计数当 CPU%。**
- 同时报告 `p50/p95/max`；长尾可能来自 AML/EC 重试。
- 用 mask/unmask（未来授权）测“去掉 0x6F 后的差值”，比绝对值更可靠。
- macOS 硬屏蔽基线已经去掉 0x6F；要测风暴成本，需 Linux 未打补丁或临时恢复 `_L6F` 的测试 ESP（单独实验）。

### 6.4 采集模板

建议每次运行生成 `perf-<label>.json`：

```json
{
  "label": "linux-storm|linux-masked|macos-469ccc87",
  "boot": "...",
  "duration_s": 120,
  "gpe6F_rate": 352.06,
  "gpe6E_rate": 20.88,
  "sci_rate": 372.11,
  "handler_us_p50": null,
  "handler_us_p95": null,
  "cpu_percent_handler": null,
  "package_power_w": null,
  "cpu_temp_c": null,
  "fan_rpm": null,
  "c_state_c6_pct": null,
  "kernel_task_cpu_pct": null,
  "notes": "same workload; display on; Wi-Fi associated; SD inserted; AC"
}
```

---

## 7. 功能回归矩阵

> 每次 config/SSDT/寄存器实验前后各跑一遍；同一顺序、同一外设。失败即回滚（§5.5）。

| # | 功能 | 测试 | 通过判据 | 命令/观察 | 回滚触发 |
|---|---|---|---|---|---|
| 1 | 触控板 | 移动/点击/双指滚动/三指手势 | 无跳变、无丢失、手势正常 | `ioreg -l \| grep -i VoodooRMI`; 系统设置→触控板 | 触控板失效/卡顿 |
| 2 | 蓝牙 | 开/关、扫描、配对、音频 | 控制器出现、可配对、音频不断 | `system_profiler SPBluetoothDataType`; `log show --predicate 'subsystem == "com.apple.bluetooth"'` | 无法发现/配对 |
| 3 | Wi-Fi | 关联、ping、吞吐 | 关联稳定、无断流 | `system_profiler SPAirPortDataType`; `ping -c 20 1.1.1.1`; `networkQuality -s` | 无法关联/掉线 |
| 4 | 指纹 | 设备枚举/驱动 | 若硬件无驱动，记录“未支持/无变化”；不得新增 panic | `ioreg -l \| grep -i fingerprint`; `system_profiler` | 新增 panic/设备异常 |
| 5 | SD 读卡器 | 插入/挂载/读写/弹出 | 挂载、读写、弹出正常；wake 行为记录 | `diskutil list`; `system_profiler SPStorageDataType` | 不识别/读写失败 |
| 6 | 内置存储 | 卷校验、SMART（若可用） | 无错误、容量正常 | `diskutil verifyVolume /`; `smartctl -a disk0`（若装） | 卷错误/掉盘 |
| 7 | USB | 每个口插 USB2/3 设备、热插拔 | 枚举、速率、热插拔正常 | `system_profiler SPUSBDataType`; `ioreg -p IOUSB` | 口失效/掉设备 |
| 8 | 音频 | 扬声器/耳机/麦克风 | 输出/输入正常、无爆音 | `system_profiler SPAudioDataType`; `log show` AppleHDA | 无输出/无输入 |
| 9 | 显示/Metal | 内屏、亮度、外接、Metal | Metal 2、1536MB、30-bit、无 link loss | `system_profiler SPDisplaysDataType`; `ioreg -l \| grep WEXSharpOptionalRateIndex`; `log show \| grep "Link loss"` | 黑屏/link loss |
| 10 | 睡眠/唤醒 | `pmset sleepnow` + 唤醒 ×3 | 无 panic/黑屏；记录 `hostBridge.preventSleep` | `pmset -g log`; `pmset -g assertions` | 睡死/唤醒失败 |
| 11 | 冷启动/重启 | 冷启动 ×3、重启 ×3 | OpenCore 菜单、macOS 启动、无 panic | `log show --last 10m --predicate 'eventMessage CONTAINS "panic"'`; 目视 | 无法启动/panic |
| 12 | 整体功耗/温度 | 空闲 10min | 与基线 ±0.5W/±3°C 内 | `powermetrics`; `pmset -g therm` | 明显恶化 |

补充：
- **不能**把“SD wake 可丢”的旧授权套到 GPP_E_4。E3 已排除 PSW2；GPP_E_4 可能是 SATA DEVSLP、触控/蓝牙/传感器/strap。写入前必须由 Agent A/G 确认板级信号，否则功能回归无法定义“预期”。
- 睡眠：`hostBridge.preventSleep` 是独立问题；0x6F 修复不等于 S3 修复（HANDOFF 已记录）。
- 指纹：若硬件/驱动不存在，记录“未支持/无变化”；不要把它作为阻断项，但不得新增 panic。

---

## 8. 证据等级与未决风险

### 8.1 等级定义

| 等级 | 含义 | 本报告示例 |
|---|---|---|
| **L1 观察** | 直接测量/文件/命令输出，可复现 | E2 A/B/C 352.4/s；E3 `STS=0x14`/`GEN=0x10010`；DSDT `_CRS`；config hash |
| **L2 推导** | 由 L1 按明确规则推出 | `GADR=0xFD6A014C`；GPP_E_4/gpio324；PNP 区域与 `_CRS` 不冲突；脚本只读结论 |
| **L3 假设** | 需要额外实验/板级资料 | GPP_E_4 的物理信号；GEN 清位能否止住风暴；`0xFFFFFFFF` 原因；睡眠影响 |
| **L4 排除/不支持** | 已有证据否定 | SD 插入状态是稳态源；PSW2/AL6F 8 pad 是源；把 `/dev/mem` 直接读当作唯一可靠来源；GPE 计数=CPU% |

### 8.2 未决风险（按影响排序）

1. **板级信号未知**：GPP_E_4 默认名 `SATA_DEVSLP_0`，不等于实际网表。可能是 SATA DEVSLP、触控、蓝牙、指纹、传感器或 strap。未确认前写入可能关错 wake/功能。
2. **GEN 写语义/锁未知**：`PADCFGLOCK` 不一定锁 `GPE_EN`；`GPE_EN` 是否 RW、是否有 SAI/RWAC 限制、P2SB 锁是否影响，均未在本机读回验证。
3. **ACPI 写路径未验证**：macOS `SystemMemory` OperationRegion 写与 `/dev/mem` mmap 是不同路径；`GEN0` 没有读回。必须先做只读 ACPI 读回。
4. **`GEN0(\PSW2)` 目标错误**：现设计清 GPP_F_4，不是 GPP_E_4。不可安装。
5. **0xFFFFFFFF 矛盾**：直接读与 mmap 不一致；可能是 D3/路径/宽度。写前必须同路径读回。
6. **清 GEN 后 STS 可能仍置位**：若 GPE block EN=1，SCI 可能仍挂起；需要一次 RW1C `0x10`，且不能清 bit2。
7. **清 GEN 可能不够**：如果 0x6F 还由其他 pad/直接 GEI/GED/EC 源驱动，清 GPP_E_4 不会停风暴；E3 只证明“当前唯一 STS&GEN 候选”，不证明唯一源。
8. **`_L6F` 包装器副作用**：`AL6F` 会处理 PSWP/WLWK/WWKP/PSW2；当前这些 pad 的 ISME=0，理论无写，但 wrapper 重新启用 0x6F handler，可能改变 ACPICA 的 GPE enable 状态。
9. **`GGPE` patch 干扰**：macOS 0x6F 已被路由到 0x69；恢复 `_L6F` 后风暴未必复现。必须先做“无 GEN0 的 wrapper”对照，不能把“未复现”误判为已修复。
10. **S3 独立**：`hostBridge.preventSleep` 未解决；0x6F 修复不保证睡眠。
11. **回滚备份缺口**：stable 备份只有 `OC/`，无 `BOOT/`；`SHA256SUMS` 自条目失败。写前必须完整 ESP 备份。
12. **E3 扫描越界**：GPCL 的 `0x6B/0x6C` community 不在 PCHS=2 的 `_CRS` 内；本次读到 0，但不应在写脚本中复用。
13. **`pad==0` 误读**：P0WK..P3WK 的 STS/GEN 是 group0 的值；任何基于 E3 输出的自动化判断要跳过 `zero`。
14. **性能归因**：`powermetrics` 功率是估计值；`spindump` 是采样；`ftrace` 会扰动。所有结论用 A/B 和多次统计。
15. **旧授权失效**：用户曾接受“禁读卡器 wake、保留数据”，但那是 PSW2 假设；GPP_E_4 不是 PSW2，需重新授权。

---

## 9. 给 Agent G 的判别性检查（3–5 个）

> 默认全部只读；G-3 的 `acpidbg` 是可选、非严格只读（写 debugfs），需单独授权。不要写寄存器、不要改 EFI、不要重启。

### G-1 解决 `0xFFFFFFFF` vs mmap 的矛盾（最高优先）

在同一 Linux rescue boot、同一时刻，对 `0xFD6A014C` 和 `0xFD6A016C` 做三路读：

```bash
# (a) busybox devmem（只读）
devmem 0xFD6A014C 32; devmem 0xFD6A016C 32
# (b) /dev/mem pread（只读）
python3 - <<'PY'
import os,struct
fd=os.open('/dev/mem',os.O_RDONLY)
for a in (0xFD6A014C,0xFD6A016C):
    b=os.pread(fd,4,a)
    print(hex(a), b.hex(), hex(struct.unpack('<I',b)[0]) if len(b)==4 else 'short')
os.close(fd)
PY
# (c) /dev/mem mmap PROT_READ
python3 - <<'PY'
import os,mmap,struct
fd=os.open('/dev/mem',os.O_RDONLY)
for a in (0xFD6A014C,0xFD6A016C):
    p=a & ~0xFFF; o=a-p
    m=mmap.mmap(fd,0x1000,mmap.MAP_SHARED,mmap.PROT_READ,offset=p)
    print(hex(a), hex(struct.unpack('<I',m[o:o+4])[0])); m.close()
os.close(fd)
PY
# 同时记录电源态
cat /sys/bus/platform/devices/INT34C5:00/power/runtime_status 2>/dev/null
cat /sys/bus/platform/devices/INT34C5:00/power/control 2>/dev/null
```

**判据**：三路一致且值合理（`STS` bit4=1、`GEN` bit4/bit16=1，非 `0xFFFFFFFF`）→ `/dev/mem` 路径可用于只读；任一路 `0xFFFFFFFF` 或值不合理 → 记录并停止任何写计划；若 mmap 一致而 pread/devmem 不一致，说明路径/电源态问题，写必须走 ACPI `_CRS` 并同路径读回。

### G-2 确认 pad 映射、锁、归属、模式

只读读以下地址（用上面的 pread/mmap 脚本）：

| 地址 | 寄存器 | 检查 |
|---|---|---|
| `0xFD6A000C` | `PADBAR` | 记录；用于算 `PADCFG0` |
| `0xFD6A0098` | `PADCFGLOCK` (GPP_E) bit4 | 0=未锁；1=锁 |
| `0xFD6A009C` | `PADCFGLOCKTX` bit4 | 记录 |
| `0xFD6A0040` | `PAD_OWN` pin4 bits19:16 | 0=host；非0=ACPI/其他 |
| `0xFD6A00BC` | `HOSTSW_OWN` GPP_E bit4 | 记录 |
| `0xFD6A010C` | `GPI_IS` GPP_E | 记录（GPIO 中断状态） |
| `0xFD6A012C` | `GPI_IE` GPP_E | 记录（GPIO 中断使能） |
| `0xFD6A014C` | `GPE_STS` bit4 | 应为 1 |
| `0xFD6A016C` | `GPE_EN` bit4/bit16 | 应为 `0x00010010` |

同时：

```bash
grep -E 'pin 230|gpio-324|SATA_DEVSLP_0' /sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins 2>/dev/null
grep -E 'pin 230|gpio-324|SATA_DEVSLP_0' /sys/kernel/debug/pinctrl/INT34C5:00/pinconf-pins 2>/dev/null
grep -E 'gpio-324|SATA_DEVSLP_0' /sys/kernel/debug/gpio 2>/dev/null
```

**判据**：pin 230 ↔ gpio324 ↔ GPP_E_4 ↔ `0x000E0004` 必须闭环；`PADCFGLOCK=0`、`PMODE=0`（GPIO）、`runtime_status=active` 才进入写评估。任一不符，先解释再谈写。

### G-3 用 ACPI 路径复算地址（只读优先）

- 从 DSDT 复算 `GADR(0x0E,0x05)`：`GINF(14,0)=0x6A0000`、`GINF(14,5)=0x14C`、`LPCB=0xFD000000` → `0xFD6A014C`；`+0x20` → `0xFD6A016C`。
- 若现场允许 `acpidbg`（注意：写 debugfs，非严格只读，需单独授权），评估：
  ```
  Evaluate \_SB.GADR (0x0E, 0x05)
  Evaluate \_SB.GADR (0x0E, 0x00)
  ```
  期望 `0xFD6A014C` / `0xFD6A0000`。若不允许 `acpidbg`，用只读 SSDT/AML 反编译 + `/proc/iomem` 交叉即可。
- 检查 `\_SB.GPI0._CRS` 是否包含 `LPCB+0x6A0000`（已由 DSDT 44639 证明）；`/proc/iomem` 是否有 `INT34C5:00`。

**判据**：ACPI 路径算出的地址与 `/dev/mem`/E3 一致；不一致 → 停止写，先查 LPCB/`PCHS`/`_CRS`。

### G-4 读 GNVS `0x465..0x47D`，尝试定位 GPP_E_4 的板级用途

E3 未 dump 这段；只读读取并解码：

```bash
python3 - <<'PY'
import os,struct
GNVS=0x59AED000
fd=os.open('/dev/mem',os.O_RDONLY)
for name,off in [('GFPS',0x465),('GFPI',0x469),('WBBR',0x46D),
                 ('GBTK',0x471),('GBTI',0x475),('GPDI',0x479),('GPLI',0x47D)]:
    b=os.pread(fd,4,GNVS+off)
    print(f'{name} {GNVS+off:#x} {b.hex()} {struct.unpack("<I",b)[0]:#010x}')
os.close(fd)
PY
```

**判据**：如果 `GBTK/GBTI/GPDI` 等出现 `0x000E0004`，可把 GPP_E_4 关联到对应设备（蓝牙/触控等）；如果没有，仍不能排除 strap/EC。此检查只缩小范围，不证明物理网表。

### G-5 验证 GEN/STS 稳定性与 GPE block 状态（写前最后一道）

- 1s ×10 读 `0xFD6A016C`/`0xFD6A014C`：`GEN` 应稳定 `0x00010010`；若自发变化，说明固件/OS 在改，写入会竞争 → 停止。
- 读 `/sys/firmware/acpi/interrupts/gpe6F` 10 次；确认计数持续增长（风暴仍在），且 flags 不是永久 `disabled`。
- 用 `/dev/port` 只读多次读 `0x186D`/`0x187D`（bit7），记录 STS/EN；单次 `disabled` 是 ACPICA dispatch 窗口，不要据此判断“已停”。
- 若 `GEN` 稳定、`STS` bit4 稳定 1、`gpe6F` 稳定 ~352/s、`PADCFGLOCK=0`、`PMODE=0`、`active`，才具备“最小可逆写实验”的条件；否则只做只读追踪。

**判据**：上述全部满足 → 可以进入 §4.5 的写序列（仍需用户单独授权）；任一不满足 → 不写，回到 Agent A/G 的只读定位。

---

## 10. 一句话

**脚本的“只读”是干净的，地址链也是成立的；但 `GEN0(\PSW2)` 是错的，`check_addr()` 不能用于写，`0xFFFFFFFF` 矛盾未解。任何未来写都必须先证明 GPP_E_4 的板级信号、锁/归属/电源态和 ACPI 同路径读回，再以 32-bit RMW 只清 bit4、保留 bit16、清一次 STS，并准备好 `469ccc87…` 的完整 ESP 回滚。**

---

### 附：本报告引用的关键文件

| 文件 | 用途 |
|---|---|
| `E3B-INVESTIGATION/raw-data/e2e3-20261128-082059/tools/gpe_e3_probe.py` | 只读实现、`check_addr`、pad 解码 |
| `.../tools/gpe_sampler.py` | GPE/SCI 采样 |
| `.../tools/gpe_e2_three_phase.sh`、`run_bc.sh` | E2 编排 |
| `.../gpe-results/A-inserted/e3.json`、`B-removed/e3.json`、`C-returned/e3.json` | 候选/寄存器/region |
| `Captures/SysReport-20261127-0513/ACPI/DSDT.dsl` | `GINF/GADR/ISME/CAGS`、`GPI0._CRS`、`PRRE._CRS` |
| `FIX-DESIGN-GPE-0X6F.md`、`Sources/ACPI/SSDT-G83-GEN0.dsl` | 现有写设计（目标错误） |
| `Backups/stable-hardmask-20261127-1938/` | `469ccc87…` 回滚基线 |
| `HANDOFF.md` | 当前 macOS 状态/硬屏蔽 |
| Linux `pinctrl-tigerlake.c` / `pinctrl-intel.c` / coreboot `p2sb.h` | `PADCFGLOCK`/`PAD_OWN`/`HOSTSW_OWN`/`P2SB_E0` 偏移 |
