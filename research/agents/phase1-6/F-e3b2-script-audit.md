# F — 安全审计：e3b2_readonly_probe.py（当前版本）

> 审计对象：`E3B-INVESTIGATION/scripts/e3b2_readonly_probe.py`
> 当前 SHA256：`ce221ba66ae45a659ec724f67e25abac329cb779148329deca7a9c288e598dba`（已核对）
> 先前版本：`fbdccd1c…bc28`；本报告已按当前版本重审，supersedes 旧 hash 的行号。
> 上下文：`E3B-INVESTIGATION/agents/E3B-ROUND2-BRIEF.md`、`raw-data/e3b-20261128-102154/`
> 方式：**未执行脚本**；仅静态审计、`ast.parse`、`grep`、DSDT/上下文交叉核对。未打开 `/dev/mem`、未写任何寄存器/sysfs/EFI/磁盘设备（仅写本审计文件）、未重启、未 mount。
> 说明：`raw-data/e3b-20261128-102154/` 是上一版 E3b（`97caf41e…`）的输出；不是本脚本运行结果。本报告只把 raw data 当作预期 INT34C 窗口/期望值的上下文。

---

## 0. 总结论

| 项目 | 结论 | 一句话 |
|---|---|---|
| 1. 硬件只读 | **PASS** | `/dev/mem` `O_RDONLY`；mmap `PROT_READ`；`pread`；无 `pwrite`/`os.write`/`ioctl`/`setpci`/`devmem` 写/`outb`/sysfs 写/EFI/ACPI 改/reboot/mount |
| 2. `--plan-only` 先于 `/dev/mem` | **PASS** | `L506–L509` 在 `PhysReader()`（`L512`）之前 return |
| 3. Fail-closed | **PARTIAL** | DSDT hash、`iomem=relaxed`、六地址 INT34C5/6 覆盖、无 generic fallback 均 PASS；但 `check_mmio()` 不拒绝 System RAM overlay，`read_gpe_words()` 读了超出 25-pad 组的 dword1–3 |
| 4. 地址/位解码 | **PASS（除 §7 的 dword 范围）** | PADCFG0/1、STS/EN、HOSTSW、PADOWN 地址正确；PADCFG1 字段与 RX/TX/PMODE 解码符合 TGL-LP |
| 5. `devmem`/`dd` 方法对比 | **PASS（有 caveat）** | `devmem` 只传 address+width，无 value；`dd if=/dev/mem bs=4 count=1 skip=addr//4`，无 `of`；输出解析安全 |
| 6. 输出路径 | **PARTIAL** | 新 `--outdir` guard（`L425–L434`）拦住 `/`、空、`/efi`、`/boot`、`/system`、`/dev/`；但只查字符串，**不解析真实路径**：相对 `EFI`、`.`、symlink 可绕过；`--phase` 仍未消毒 |
| 7. False-valid/write bug | **无 write bug；有 false-valid 风险** | `read_gpe_words()` dword1–3 超出组；`check_mmio()` 缺 System RAM 拒绝；`sample` CSV 无 error 列。`finish()` JSON 顺序本身正确；page cache 是 live mmap，不是陈旧数据缓存 |

**是否可做一次只读 Linux 运行：**

> **YES — 可以做一次只读运行**，前提是：预期 boot、**绝对路径的安全 outdir**（如 `/root/gpe-results/e3b2-run`）、安全 `--phase`、先 `--plan-only` 预检；并且不要把 `read_gpe_words()` 的 dword1–3 当作 GPP_E 组数据。  
> **没有硬件写路径。** `--outdir` guard 是字符串检查，不是 `realpath`；相对 `EFI`/`.`/symlink 可绕过。运行前用绝对路径并避免 symlink。

---

## 1. 硬件只读

| # | 检查 | 结果 | 证据（当前行号） | 说明 |
|---|---|---|---|---|
| 1.1 | `/dev/mem` `O_RDONLY` | **PASS** | `L119` `os.open(path, os.O_RDONLY)` | 仅此一处打开 `/dev/mem` |
| 1.2 | mmap `PROT_READ` | **PASS** | `L143–L145` `mmap.MAP_SHARED, mmap.PROT_READ` | 无 `PROT_WRITE` |
| 1.3 | `pread` 只读 | **PASS** | `L155` `os.pread(self.fd, 4, addr)` | 长度检查 `L156–L157` |
| 1.4 | 无 `O_RDWR`/`O_WRONLY`/`O_CREAT` 用于设备 | **PASS** | `grep` 无命中；`L542/L564/L566` 仅结果文件 | 输出文件不是设备 |
| 1.5 | 无 `pwrite`/`os.write`/`ioctl`/`fcntl` | **PASS** | 唯一 `write` 是 `L543/L545/L565/L567` 的 `f.write` | 无硬件写 |
| 1.6 | 无 `setpci`/`devmem` 写/`outb` | **PASS** | 无这些调用；`devmem` 只读见 §5 | 无 PCI/IO 写 |
| 1.7 | 无 sysfs 写 | **PASS** | `read_text` `L65–L70` 只 `open(...,"r")`；`capture_system` `L204–L250` 只读 | 无 `echo > /sys` |
| 1.8 | 无 EFI/ACPI 改 | **PASS** | DSDT 只读 `L454–L468`；无 SSDT/EFI 写 | 只读 ACPI 表 |
| 1.9 | 无 reboot/mount | **PASS** | 全文件无 `reboot`/`poweroff`/`mount`/`umount` | 无系统状态改变 |
| 1.10 | 无 `GEN0`/`CAGS`/RW1C/GPE 写 | **PASS** | 所有 MMIO 调用是 `u32_mmap`/`u32_pread`；无写 | 只读 |
| 1.11 | 子进程无 shell | **PASS** | `subprocess.run` `L233/L241/L282/L294` 全部 list 参数、无 `shell=True` | 无命令注入 |
| 1.12 | `devmem` 无 value 参数 | **PASS（有 caveat）** | `L278–L282` `cmd += [hex(addr), "32"]`；`busybox devmem` 时 `L279–L280` 加 applet | 只读；见 §5 |

**结论：PASS。** 未发现硬件写路径。`subprocess` 只产生 `dmesg`、`gpioinfo`、`devmem`、`dd` 四个只读命令。

---

## 2. `--plan-only` 先于 `/dev/mem`

| 检查 | 结果 | 证据 |
|---|---|---|
| `--plan-only` 参数 | **PASS** | `L413` |
| plan-only 分支在 `PhysReader()` 之前 | **PASS** | `L506–L509`；`reader = PhysReader()` 在 `L512` |
| plan-only 不调用 `capture_system`/`devmem`/`dd` | **PASS** | `capture_system` 在 `L514–L518`；plan-only 已 return |
| plan-only 仍做 DSDT/iomem/INT34C 检查 | **PASS** | `L454–L504` 在 `L506` 之前 |
| plan-only 仍写结果 | **PASS（预期）** | `finish()` `L560–L570`；`os.makedirs` `L435` |
| `--plan-only` 仍要求 `iomem=relaxed` | **PASS（偏严）** | `L470–L476` 在 `L506` 之前；没有 `/dev/mem` 也会拒绝；安全但保守 |
| 不安全 `--outdir` 在 plan-only 前被拒 | **PASS** | guard `L425–L434`；plan-only 不会写不安全路径 |

**结论：PASS。** `--plan-only` 不会打开 `/dev/mem`，不会读 MMIO；只读 DSDT/`/proc/iomem`/cmdline 并写结果。

---

## 3. Fail-closed

| 检查 | 结果 | 证据 | 说明 |
|---|---|---|---|
| DSDT 存在 | **PASS** | `L454–L459` | 无 DSDT → `refused:no-dsdt` |
| DSDT SHA256 | **PASS** | `L460–L468`；`EXPECTED_DSDT` `L36` | 不匹配 → `refused:dsdt-mismatch`，不打开 `/dev/mem` |
| `iomem=relaxed` | **PASS** | `L470–L476` | 缺失 → `refused:no-iomem-relaxed` |
| `/proc/iomem` 解析 | **PASS** | `parse_iomem` `L81–L96`；`covering` `L99–L101` | 解析失败 → ranges 空 → checks 失败 |
| 六目标地址 INT34C5/6 覆盖 | **PASS** | `checks` `L486–L504`；`check_mmio` `L104–L111` | 每个地址都检查 |
| 无 generic non-RAM fallback | **PASS** | `L108–L111` | 只接受名字含 `INT34C5/6` 的覆盖区间；否则 `False` |
| 实际 MMIO 读前有 check | **PASS（除 sample 复用）** | `method_compare` `L263`；`sweep_group` `L321–L324`；`read_gpe_words` `L352–L353`；target 已在 `L486–L496` 检查；`sample` 读已检查的 `TARGET_*` `L377–L381` | 无盲读 |
| **System RAM overlay 拒绝** | **FAIL / PARTIAL** | `check_mmio` `L104–L111` 没有 `is_ram`/`System RAM` 检查 | 若 `/proc/iomem` 的 `INT34C5/6` 区间与 `System RAM` 重叠，仍会接受；上一版 e3b 有 `is_ram_name`，本版丢失 |
| 越界 dword | **FAIL / PARTIAL** | `read_gpe_words` `L345–L365`，尤其 `L347` `range(4)`；`PAD_COUNT=25` `L46` | group 14 只有 25 pads → 只有 dword0；dword1–3 不是该组数据 |

**结论：PARTIAL。** DSDT hash、`iomem=relaxed`、INT34C 覆盖、无 generic fallback 都成立；但 `check_mmio` 少了 System RAM 拒绝，`read_gpe_words` 读了超出组的 dword。两者都不写硬件。

**建议：**

```python
# check_mmio: reject System RAM overlay before INT34C match
if any("system ram" in n.lower() for _, _, n in matches):
    return False, "REFUSE: System RAM overlay"
```

```python
# read_gpe_words: only defined dwords for the group
dwords = (PAD_COUNT + 31) // 32   # 25 pads -> 1
for dword in range(dwords):
    ...
```

---

## 4. 地址与位解码

### 4.1 常量/地址

| 常量 | 值 | 行号 | 结果 |
|---|---:|---:|---|
| `LPCB` | `0xFD000000` | `L37` | PASS（与 E3/PNVA 一致） |
| `COMM` | `0x6A0000` | `L38` | PASS |
| `GROUP`/`PIN` | `14`/`4` | `L39–L40` | PASS |
| `PADCFG_BASE` | `0x0A70` | `L41` | PASS |
| `HOSTSW_BASE` | `0x0BC` | `L42` | PASS |
| `PADOWN_BASE` | `0x040` | `L43` | PASS |
| `GPE_STS_BASE` | `0x14C` | `L44` | PASS |
| `GPE_EN_BASE` | `0x16C` | `L45` | PASS |
| `PAD_COUNT` | `25` | `L46` | PASS |
| `TARGET_PADCFG0` | `0xFD6A0AB0` | `L47` | PASS |
| `TARGET_PADCFG1` | `0xFD6A0AB4` | `L48` | PASS |
| `TARGET_STS` | `0xFD6A014C` | `L49` | PASS |
| `TARGET_EN` | `0xFD6A016C` | `L50` | PASS |
| `TARGET_HOSTSW` | `0xFD6A00BC` | `L51` | PASS |
| `TARGET_PADOWN` | `0xFD6A0040` | `L52` | PASS |

DSDT 交叉核对：`GADR(group,2)+pin*0x10`（PADCFG0）、`GADR(group,3)`（HOSTSW）、`GADR(group,4)`（PADOWN）、`GADR(group,5)`（GPE STS）；与本机 DSDT 一致（前一轮已核）。

### 4.2 PADCFG0

| 字段 | 脚本 | 结果 |
|---|---|---|
| TX | `v & 1` `L174` | PASS（bit0） |
| RX | `(v >> 1) & 1` `L175` | PASS（bit1） |
| TX disable | `(v >> 8) & 1` `L176` | PASS |
| RX disable | `(v >> 9) & 1` `L177` | PASS |
| PMODE | `(v >> 10) & 0x7` `L178` | PASS（TGL-LP 3-bit；Linux 通用 4-bit mask 含 bit13，但 TGL-LP 模式 0–7） |
| route SCI/SMI/NMI/IOAPIC | bits 19/18/17/20 `L179–L182` | PASS |
| RXEVCFG | bits 26:25 `L183–L186` | PASS |
| RXINV | bit23 `L187` | PASS |
| RXRAW1 | bit28 `L188` | PASS |
| RXPADSTSEL | bit29 `L189` | PASS |
| RESET | bits31:30 `L190` | PASS |

**结论：PASS。** RX=bit1、TX=bit0、PMODE 3-bit、`rxpadstsel` bit29 都符合 TGL-LP。

### 4.3 PADCFG1

| 字段 | 脚本 | 结果 |
|---|---|---|
| IRQ | `v & 0xFF` `L197` | PASS（0:7） |
| IOSTERM | `(v >> 8) & 0x3` `L198` | PASS（8:9） |
| PULL | `(v >> 10) & 0xF` `L199` | PASS（10:13） |
| IOSSTATE | `(v >> 14) & 0xF` `L200` | PASS（14:17） |

**结论：PASS。** 与任务给定的 TGL-LP 字段一致。

### 4.4 HOSTSW/PADOWN/GPE

| 检查 | 结果 | 证据 |
|---|---|---|
| `HOSTSW_OWN` 地址 | **PASS** | `L51`/`L317` |
| `HOSTSW_OWN` bit | **PASS** | `L332` `(hv >> pin) & 1` |
| `PAD_OWN` 地址 | **PASS** | `L52`/`L318` `+ (pin>>3)*4` |
| `PAD_OWN` 2-bit | **PASS** | `L336` `(pin & 7)*4`；本 DSDT 2-bit |
| `GPE STS/EN` 地址 | **PASS** | `L49–L50`/`L348–L349` |
| `STS4`/`GEN4` | **PASS** | `L387–L388` |
| `sample` `padown2` | **PASS** | `L390` |

**注意：** `read_gpe_words()` 的 `dword=1..3` 不是 group 14 的数据（25 pads 只有 dword0）。见 §7。

---

## 5. 方法对比（`devmem`, `dd`）

| 检查 | 结果 | 证据 | 说明 |
|---|---|---|---|
| `devmem` 无 value 参数 | **PASS（有 caveat）** | `L278–L282` `cmd += [hex(addr), "32"]` | busybox `devmem ADDRESS [WIDTH [VALUE]]` → 只读；若 `devmem` 不是 busybox/兼容工具，先用 `--help` 确认 `32` 是 width 而非 value |
| `devmem` 输出解析 | **PASS** | `L283–L287` 仅存 `cmd/rc/out` 字符串 | 无 `eval`/无解析写 |
| `dd` 只读 | **PASS** | `L294–L298` `if=/dev/mem`，无 `of=` | 只读 |
| `dd skip` 算术 | **PASS** | `L296` `skip={addr // 4}`；`bs=4`, `count=1` | offset = `skip*4 = addr`（地址 4 字节对齐）；若 addr 非对齐会截断，但本脚本地址均对齐 |
| `dd` 输出解析 | **PASS** | `L299–L302` 仅当 4 字节时 `u32` | 短读记录字符串 |
| 子进程无 shell | **PASS** | `L282/L294` list 参数、无 `shell=True` | 无命令注入 |
| `dmesg`/`gpioinfo` | **PASS（有 caveat）** | `L233–L239`/`L240–L249` | 只读；`dmesg`/`gpioinfo` 无 timeout，可能挂起；`dmesg` 缺失会抛异常（见 §7） |

**结论：PASS（方法对比只读）。** `devmem` 只传 address+width；`dd` 只读、skip 算术正确；输出只存字符串/`u32`，无 eval。

---

## 6. 输出路径（含新 `--outdir` guard）

### 6.1 新 guard 的实现

`L422–L435`：

```python
outdir = args.outdir or (
    "/root/gpe-results/e3b2-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
)
low = outdir.lower()
if (
    low in ("/", "")
    or "/efi" in low
    or "/boot" in low
    or "/system" in low
    or "/dev/" in low
):
    print(f"REFUSE: unsafe outdir {outdir!r}", file=sys.stderr)
    return 2
os.makedirs(outdir, exist_ok=True)
```

| 检查 | 结果 | 说明 |
|---|---|---|
| 拒绝 `/` | **PASS** | `L427` |
| 拒绝空字符串 | **PASS（实际由默认值替代）** | `L422` `args.outdir or default`；`L427` 的 `""` 分支通常不可达，但默认安全 |
| 拒绝含 `/efi`（大小写不敏感） | **PASS** | `L428` |
| 拒绝含 `/boot` | **PASS** | `L429` |
| 拒绝含 `/system` | **PASS** | `L430` |
| 拒绝含 `/dev/` | **PASS** | `L431` |
| guard 在 `os.makedirs` 之前 | **PASS** | `L425–L434`；`L435` |
| guard 失败不写结果 | **PASS** | `return 2` `L434`；不调用 `finish` |
| guard 对绝对 `<ESP>` | **PASS** | 小写含 `/efi`；拒绝 |
| **guard 对相对路径 `EFI`** | **FAIL（绕过）** | `low="efi"` 不含 `/efi`；`os.makedirs("EFI")` 相对 CWD；若 CWD=`/Volumes`，写入 ESP |
| **guard 对 `--outdir .`** | **FAIL（绕过）** | `low="."`；若 CWD 在 EFI 挂载点，写入当前目录 |
| **guard 对 symlink** | **FAIL（绕过）** | `--outdir /tmp/link` 指向 `<ESP>`，字符串不含 `/efi`；`os.makedirs`/`open` 跟随 symlink |
| **guard 对 `..` 解析** | **PARTIAL** | `/tmp/..<ESP>` 字符串仍含 `/efi`，会被拒绝；但 `/tmp/link` 不解析 |
| **guard 对 `<VOLUME> HD`** | **PARTIAL** | 不含 `/system`，不会被拒；若指系统卷根，可写两个结果文件；不是 EFI，但仍是磁盘写 |
| `--phase` 未消毒 | **PARTIAL** | `L414`/`L539` `sample-{args.phase}.csv`；可含 `/`、逗号、换行；`sample-` 前缀降低直接 `../` 概率，但仍可能写已有子目录/破坏 CSV |

**结论：PARTIAL。** guard 对**字面绝对路径**有效，符合“拒绝 `/`、空、`/efi`、`/boot`、`/system`、`/dev/`”的字面要求；但它是**字符串前缀/子串检查，不是解析真实路径**，相对 `EFI`、`.`、symlink 可绕过。要真正 fail-closed，应做：

```python
real = os.path.realpath(os.path.abspath(outdir))
low = real.lower()
# then check real == "/" or low.startswith(("/efi", "/boot", "/system", "/dev/"))
```

### 6.2 固定输出

| 检查 | 结果 | 证据 |
|---|---|---|
| `e3b2.txt/json` 在 `<outdir>` | **PASS** | `finish` `L560–L567` |
| `<outdir>/sample-<phase>.csv` | **PASS（默认）/ PARTIAL（phase）** | `L539–L546` |
| 无 `--label` | **PASS** | 无该参数 |
| `--outdir` 默认 | **PASS** | `L422–L424` `/root/gpe-results/e3b2-<ts>` |
| 写失败处理 | **PARTIAL** | `finish` `L564–L567` 无 try；CSV `L542` 无 try | 输出失败异常/丢证据；不写硬件 |

**运行建议：**
- 用**绝对**路径，如 `--outdir /root/gpe-results/e3b2-run`；不要用 `.`、`EFI`、symlink。
- `--phase snapshot` 或 `[A-Za-z0-9._-]+`；不要 `/`/`..`/逗号/换行。
- 运行后确认 `e3b2.txt/json` 与 CSV。
- 若 `--outdir` 指向 `<VOLUME> HD`，guard 不会拒绝；不要这样做。

---

## 7. False-valid / write bug 检查

### 7.1 无 write bug

- `PhysReader` `os.open(O_RDONLY)` `L119`；mmap `PROT_READ` `L143–L145`；`pread` `L155`。
- `u32_mmap` `L151–L152`；`u32_pread` `L154–L158`；只读。
- `f.write` 只在 `L543/L545/L565/L567`（CSV/txt/json）；输出。
- `subprocess` 的 `dmesg`/`gpioinfo`/`devmem`/`dd` 都是只读（`devmem` no value、`dd if=`）。
- **无 `pwrite`/`os.write`/`ioctl`/`setpci`/`outb`/sysfs 写/EFI 写/reboot/mount。**

### 7.2 False-valid 风险

| # | 问题 | 结果 | 证据 | 影响 |
|---|---|---|---|---|
| V1 | `read_gpe_words()` 读 dword0–3 | **FAIL** | `L345–L365`；`PAD_COUNT=25` `L46`；`range(4)` `L347` | group 14 只有 25 pads → 只有 dword0；dword1–3 不是该组 GPE 数据，若非零会被误报为“GPE dword1–3”。建议 `(PAD_COUNT+31)//32` 或标记 `outside_pad_count` |
| V2 | `check_mmio()` 缺 System RAM 拒绝 | **PARTIAL** | `L104–L111` | 若 `INT34C5/6` 区间与 `System RAM` 重叠，仍接受；上一版有 `is_ram_name`，本版丢了。预期 boot 不触发，但 fail-closed 不完整 |
| V3 | `sample` CSV 无 error 列 | **PARTIAL** | `sample` 行 `error` `L396`；CSV keys `L540–L541`；写 `L543–L545` | 若某次 `u32_mmap` 失败，CSV 该行相关列为空，无错误标记；`sample_summary`（`L547–L552`）也无 `error_count`；可能看起来像“有效但缺值” |
| V4 | 无 `plausible` 判定 | **PARTIAL** | 无 `plausible` 逻辑；`target`/`sweep` 直接解码 | 全 `0xFFFFFFFF` 会被当成正常 raw 值（除 `dd`/`devmem` 字符串）；建议对 `0xFFFFFFFF` 加 `implausible` 标志 |
| V5 | `--phase` 未消毒 | **PARTIAL** | `L414`/`L539` | 输出文件名/路径；见 §6 |
| V6 | `PhysReader` open 失败未捕获 | **PARTIAL** | `L119`；`main` `L512` | `/dev/mem` 缺失/锁定 → 未捕获异常，`finish()` 不执行，无 JSON；只读安全，但无 fail-closed 报告 |
| V7 | `read_mmap` 无 pread fallback | **PARTIAL** | `L136–L149`；`u32_pread` 仅 `L155` 供 `method_compare` | 若 mmap 失败，target/sweep/sample 可能抛异常；`method_compare` 有 pread，但主路径没有 fallback。上一版 e3b 有 fallback |
| V8 | `capture_system` `dmesg` 无 try/timeout | **PARTIAL** | `L233–L239` | `dmesg` 缺失 → 未捕获异常；无 timeout；只读安全 |
| V9 | `target` 快照无 try | **PARTIAL** | `L527–L536` | 任一 `u32_mmap` 失败 → 异常，`finish()` 不执行；只读安全 |
| V10 | `finish` 无 try | **PARTIAL** | `L560–L570` | 输出失败异常；无硬件写；证据可能丢失 |

### 7.3 `finish()` JSON 顺序

| 检查 | 结果 | 说明 |
|---|---|---|
| `conclusion` 在 `finish` 前设置 | **PASS（已处理路径）** | `L458/465/475/503/508/556` 设置；对应 `L459/467/476/504/509/557` 调用 |
| `files_written` 在 `json.dump` 前加入 | **PASS** | `L563` `+= [txt, js]`；`L567` `json.dump` |
| CSV 先加入 `files_written` | **PASS** | `L546` 在 `sample` 内；`finish` `L563` 追加 |
| JSON 可序列化 | **PASS** | `system`/`methods`/`sweep`/`target` 都是字符串/整数/列表/dict |
| 未处理异常路径 | **PARTIAL** | `PhysReader` open、`capture_system`、`target`、CSV 写失败、`finish` 写失败都会跳过 `finish`；无 JSON/结论 |

**结论：`finish()` 的 JSON 顺序本身正确；问题在“异常路径不调用 finish”，不是顺序。**

### 7.4 Page cache

`PhysReader.read_mmap()` `L136–L149` 缓存的是 **mmap 对象**，不是字节快照：

```python
if page not in self.pages:
    self.pages[page] = mmap.mmap(...)
out.extend(self.pages[page][off:off+n])
```

- 每次 `self.pages[page][off:off+n]` 都从 live mapping 读取；**不会**因为缓存而返回旧 STS/EN/RX 值。**PASS。**
- 但 `read_mmap` **没有 pread fallback**（V7）；如果 mmap 失败，target/sweep/sample 会异常。
- `close()` `L122–L134` 关闭所有 pages；PASS。

### 7.5 采样/CSV

- `sample` 读取 `TARGET_*` `L377–L381`；这些地址已在 `L486–L496` 检查；PASS。
- `rx/tx` `L385–L386`；`sts4/gen4` `L387–L388`；`hostsw4/padown2` `L389–L390`；PASS。
- `COUNTERS` `L54–L58`；`parse_counter` `L161–L168`；PASS。
- `t0=time.time()` `L370`，不是 monotonic；时钟跳变会扭曲 `t`；非阻断。
- CSV `L539–L546`：`keys` `L540–L541`；写 `L543–L545`；**无 error 列**（V3）；`--phase` 路径（V5）。

---

## 8. 关键行号索引（当前版本）

| 功能 | 行号 |
|---|---|
| `EXPECTED_DSDT` / 地址常量 | `L36–L52` |
| `COUNTERS` | `L54–L58` |
| `read_text` | `L65–L70` |
| `sha256_file` | `L73–L78` |
| `parse_iomem` | `L81–L96` |
| `covering` | `L99–L101` |
| `check_mmio` | `L104–L111` |
| `PhysReader` | `L114–L158` |
| `os.open O_RDONLY` | `L119` |
| `read_mmap` | `L136–L149` |
| mmap `PROT_READ` | `L143–L145` |
| `u32_pread` | `L154–L158` |
| `parse_counter` | `L161–L168` |
| `decode_padcfg0` | `L171–L191` |
| TX/RX | `L174–L175` |
| PMODE 3-bit | `L178` |
| RXPADSTSEL bit29 | `L189` |
| `decode_padcfg1` | `L194–L201` |
| `capture_system` | `L204–L250` |
| `dmesg` subprocess | `L233–L239` |
| `gpioinfo` subprocess | `L240–L249` |
| `method_compare` | `L253–L309` |
| `devmem` no value | `L278–L282` |
| `dd` read / skip | `L294–L302` |
| `sweep_group` | `L312–L342` |
| `read_gpe_words` | `L345–L365` |
| `sample` | `L368–L407` |
| target reads | `L377–L381` |
| `main` | `L410–L557` |
| `--phase`/`--outdir` | `L414`/`L412` |
| outdir default | `L422–L424` |
| outdir guard | `L425–L434` |
| `os.makedirs` | `L435` |
| DSDT hash | `L454–L468` |
| `iomem=relaxed` | `L470–L476` |
| checks | `L486–L504` |
| `--plan-only` return | `L506–L509` |
| `PhysReader()` | `L512` |
| capture/method/sweep | `L514–L526` |
| target snapshot | `L527–L536` |
| sample/CSV | `L537–L552` |
| `finally close` | `L553–L554` |
| `finish` | `L560–L570` |
| files_written/json | `L563–L567` |

---

## 9. 最终判定

### 是否 safe for one read-only Linux run？

**YES — 可以做一次只读运行**，但按以下条件：

1. 预期 boot：DSDT `b97a49fa…b44c`；`iomem=relaxed`；`/proc/iomem` 有 `INT34C5:00` 覆盖 `0xFD6A0000–0xFD6AFFFF`。
2. 先跑 `--plan-only`；确认 DSDT/INT34C 检查全部 OK。`--plan-only` 不会打开 `/dev/mem`。
3. **`--outdir` 用绝对路径**（如 `/root/gpe-results/e3b2-run`），不要用 `.`、相对 `EFI`、symlink 或 `<VOLUME>/*`；guard 只查字符串，不能解析 symlink/相对路径。
4. `--phase` 用 `snapshot` 或 `[A-Za-z0-9._-]+`；不要 `/`、`..`、逗号、换行。
5. 若要避免 `devmem` 变体风险，使用 `--skip-methods`；若要避免 `dmesg`/`gpioinfo` 缺失，使用 `--skip-capture`；若要避开 dword1–3 false-valid，使用 `--skip-sweep` 或只信 dword0。
6. 读后检查 `e3b2.txt/json`/CSV 是否写入；`finish` 无 try。
7. **不要把 `read_gpe_words()` 的 dword1–3 当作 GPP_E 组数据**；只信 dword0（25 pads）。
8. `check_mmio` 缺 System RAM 拒绝；预期 boot 不触发，但 fail-closed 不完整。

### 主要 PASS/FAIL

- **PASS：** 硬件只读；`--plan-only` 先于 `/dev/mem`；DSDT hash；`iomem=relaxed`；INT34C 覆盖；无 generic fallback；PADCFG0/1、STS/EN、HOSTSW、PADOWN 地址；PADCFG1 字段；RX/TX/PMODE；`devmem` 无 value；`dd` skip；`finish` JSON 顺序；page cache live；outdir guard 对字面绝对路径。
- **PARTIAL/FAIL：**
  - outdir guard 不解析 `realpath`：相对 `EFI`、`.`、symlink 绕过；
  - `check_mmio` 无 System RAM 拒绝（fail-closed 缺口）；
  - `read_gpe_words` dword1–3 超出 25-pad 组（false-valid）；
  - `PhysReader` open/mmap 无统一异常处理/无 pread fallback；
  - `sample` CSV 无 error 列；
  - `--phase` 未消毒；
  - `finish`/CSV 写失败无 try。

**没有发现任何硬件写路径；没有发现 `devmem` 带 value、`dd` 带 `of=`、`pwrite`/`os.write`/`ioctl`/`setpci`/`outb`/sysfs 写/EFI 写/reboot/mount。**
