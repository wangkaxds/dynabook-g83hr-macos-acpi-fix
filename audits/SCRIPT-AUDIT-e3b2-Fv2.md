# F v2 — 安全复审：`e3b2_readonly_probe.py`（最终版）

> 审计对象：`E3B-INVESTIGATION/scripts/e3b2_readonly_probe.py`
> 当前 SHA256：`e9271d3844cc4aa6a3689806a243146a3503a0b1ba8cbbde1f2cc5691dc2cb01`（`shasum -a 256` 已核对；写本报告后再次核对不变）
> 上一版审计：`E3B-INVESTIGATION/agents/F-e3b2-script-audit.md`，对象 `ce221ba6…`；本报告所有行号均针对当前 `e9271d38…`，不沿用旧行号。
> 方式：**未执行脚本**、未打开 `/dev/mem`、未读写任何寄存器/sysfs/EFI/ACPI/磁盘设备、未 mount/reboot。只做了逐行阅读、`ast.parse`（不执行）、`grep`、在纯 Python 中复现 `check_mmio`/`--outdir` guard/`--phase` regex，以及 DSDT/raw `iomem` 交叉核对；本报告是唯一写入。
> 证据等级：**L1 observed**（代码/文件行号）；**L2**（AST/grep 全覆盖推断）；**L3**（未验证的运行时假设）。

---

## 0. 总结论

| # | 检查项 | 结论 | 一句话 |
|---:|---|---|---|
| 1 | 硬件只读 | **PASS** | `/dev/mem` `O_RDONLY`、mmap `PROT_READ`、`pread`；无 `pwrite`/`os.write`/`ioctl`/`setpci`/`outb`/sysfs 写/EFI/ACPI 改/reboot/mount |
| 2 | `--plan-only` 先于 `/dev/mem` | **PASS** | `L524–L527` 在 `PhysReader()`（`L530`）之前 return；capture/method/sweep/sample 全在其后 |
| 3 | `check_mmio` RAM + INT34C | **PASS** | `L109–L110` 拒 System RAM；`L111–L113` 仍要求 INT34C5/6；`L114` 无 generic fallback；真实 raw iomem 测试通过、无 false refusal |
| 4 | `read_gpe_words` 只读 dword0 | **PASS** | `L359` `range(1)`；group 14 为 25 pads，dword0 覆盖 pads 0–24；DSDT/ brief 交叉核对一致 |
| 5 | `--outdir` realpath + `--phase` 消毒 | **FAIL（窄）** | realpath 与 phase 均已修；但 `L449` 只查 `"/dev/"`，**精确 `/dev` 不被拒绝**；含 `/efi`/`/boot`/`/system` 的路径已拒绝，挂载在 `/mnt/esp` 这类无关键词路径的 ESP 仍无法识别 |
| 6 | `PhysReader.u32` fallback / monotonic / CSV error | **PASS（有新的 provenance caveat）** | `L163–L168` fallback；`L382/L385` monotonic；`L558–L559` error 列；但 fallback 成功时不记录用了哪种方法 |
| 7 | `devmem`/`dd` 只读 | **PASS** | `L291` 仅 `addr + "32"`；`L304–L306` `if=/dev/mem` 无 `of=`；无 shell |
| 8 | false-valid / write path | **8a 写路径 PASS；8b false-valid PARTIAL** | 无硬件写路径；仍有 PADBAR 未读、方法 provenance、未捕获异常等证据完整性问题 |

**是否 safe for one read-only Linux run？**

> **YES — 就硬件安全而言可以。** 未发现任何硬件写路径；所有 MMIO 都是只读，结果只写 `--outdir`。  
> **条件：** 预期 boot（DSDT `b97a49fa…`、`iomem=relaxed`、`INT34C5:00` 覆盖 `0xFD6A0000–0xFD6AFFFF`）；先跑 `--plan-only`；`--outdir` 用 `<LINUX_OUT>/...` 这类绝对、root-owned 目录；**不要传 `--outdir /dev`**（见 §2.5 的窄缺口）；`--phase` 用 `[A-Za-z0-9._-]+`。  
> **若验收标准是“guard 必须拒绝 `/dev`”：** 这一项目前 **FAIL**，需在 `L449` 加 `low == "/dev"`（一行）后才算完全闭环；但这不构成硬件写风险，按计划用 `/root/...` 即可安全运行。

---

## 1. 上一版六个 PARTIAL 的闭环

| 上一版问题 | 上一版证据 | 当前状态 | 当前证据（`e9271d38…`） |
|---|---|---|---|
| `check_mmio` 不拒绝 System RAM overlay | 旧 `L104–L111` | **FIXED** | `L109–L110` `if any("System RAM" in n …): return False` |
| `read_gpe_words` 读 dword1–3 | 旧 `L345–L365`、`range(4)` | **FIXED** | `L357–L359` 注释 + `range(1)` |
| `--outdir` 不解析真实路径 | 旧 `L425–L434` 字符串检查 | **FIXED（主绕过已闭）** | `L442` `os.path.realpath(outdir)`；`L443–L452` 检查解析后的路径 |
| `--phase` 未消毒 | 旧 `L414`/`L539` | **FIXED** | `L434–L437` `re.fullmatch(r"[A-Za-z0-9._-]+", phase)` |
| `PhysReader` 无 pread fallback | 旧 `L136–L149` | **FIXED（新增 provenance caveat）** | `L163–L168` mmap 失败 → `u32_pread` |
| `sample` CSV 无 error 列 | 旧 `L540–L545` | **FIXED** | `L408` 行内 `error`；`L558–L559` keys 含 `error`；`L560–L563` 写入 |

**结论：** 六个问题中五个已完整闭环；`--outdir` 的 realpath 修复有效，但仍残留一个**精确 `/dev`** 的窄缺口（见 §2.5）。**没有因为修复引入硬件写路径。**

---

## 2. 逐项审计

### 2.1 硬件只读（item 1）— PASS

| # | 检查 | 结果 | 证据 |
|---:|---|---|---|
| 1.1 | `/dev/mem` 以 `O_RDONLY` 打开 | **PASS** | `L122` `os.open(path, os.O_RDONLY)`；AST 显示全文件唯一 `os.open` |
| 1.2 | mmap 只读 | **PASS** | `L146–L148` `mmap.MAP_SHARED, mmap.PROT_READ`；无 `PROT_WRITE`/`ACCESS_WRITE` |
| 1.3 | 读取只用 `pread` | **PASS** | `L158` `os.pread(self.fd, 4, addr)`；长度校验 `L159–L160` |
| 1.4 | 无 `pwrite`/`os.write` | **PASS** | `grep` 无命中；唯一 `f.write` 是 `L561/L563/L583`（结果文件） |
| 1.5 | 无 `ioctl`/`fcntl` | **PASS** | `grep` 无命中；外部 `gpioinfo` 的只读查询见 caveat |
| 1.6 | 无 `setpci`/`outb`/`devmem` 写 | **PASS** | `grep` 无命中；`devmem` 见 §2.7 |
| 1.7 | 无 `O_RDWR`/`O_WRONLY`/`O_CREAT` 打开设备 | **PASS** | 设备只用 `os.O_RDONLY`；`open("w")` 仅 `L560/L582/L584`，路径来自 `outdir` |
| 1.8 | 无 sysfs 写 | **PASS** | sysfs/debugfs 全部经 `read_text` `L66–L71`；调用点 `L223–L238`；`COUNTERS` `L55–L59` 经 `parse_counter` `L171–L178` → `read_text` |
| 1.9 | 无 EFI/ACPI 改 | **PASS** | DSDT 只读 `L472–L486`；无 efivarfs、无 ACPI 表写 |
| 1.10 | 无 reboot/mount/umount | **PASS** | 全文件 `grep` 无命中（`14-NEXT-EXPERIMENT-PLAN.md` 里的 mount/poweroff 是运行计划的外围命令，不属于本脚本） |
| 1.11 | 子进程无 shell | **PASS** | `subprocess.run` `L243/L251/L292/L304` 全部 list 参数、无 `shell=True`；无命令注入 |
| 1.12 | 结果写只在 `--outdir` | **PASS（除 §2.5 的 `/dev` 缺口）** | `L557` `csv_path=os.path.join(outdir,…)`；`L579–L580` `txt/js`；`L560/L582/L584` |

**写打开/写入的完整清单（AST 枚举）：**

| 行号 | 调用 | 说明 |
|---:|---|---|
| `L68` | `open(path, "r", errors="replace")` | 只读文本 |
| `L76` | `open(path, "rb")` | 只读 DSDT 哈希 |
| `L560` | `open(csv_path, "w")` | 结果 CSV |
| `L582` | `open(txt, "w")` | 结果文本 |
| `L584` | `open(js, "w")` | 结果 JSON |
| `L561`/`L563`/`L583` | `f.write(...)` | 仅上述结果文件 |

**Caveats（不改变 PASS）：**

- `capture_system` 会执行外部 `gpioinfo`（`L250–L259`）。`gpioinfo` 无参数时只做 chip/line 查询，libgpiod 内部可能用只读 ioctl；脚本本身不调用 `ioctl`。若要求“零外部工具”，用 `--skip-capture`。
- `dmesg`（`L243–L249`）只读内核 ring buffer；无 `-c`/`--clear`。
- `dd`/`devmem` 是子进程，均由 PATH 解析；见 §2.7 的环境假设。
- `mmap(MAP_SHARED, PROT_READ)` 是只读映射；代码没有任何 store。

### 2.2 `--plan-only` 先于 `/dev/mem`（item 2）— PASS

| 检查 | 结果 | 证据 |
|---|---|---|
| 参数定义 | **PASS** | `L425` `ap.add_argument("--plan-only", action="store_true")` |
| plan-only 分支在 `PhysReader()` 之前 | **PASS** | `L524–L527` return；`L530` `reader = PhysReader()` |
| plan-only 不执行 capture/method/sweep/sample | **PASS** | `L532–L570` 全部在 `L527` return 之后 |
| plan-only 不执行 `devmem`/`dd` | **PASS** | `method_compare` `L539` 在 return 之后 |
| plan-only 仍做 DSDT/iomem/INT34C 检查 | **PASS** | `L472–L522` 在 `L524` 之前 |
| plan-only 仍写结果 | **PASS（预期）** | `L527` → `finish` `L578–L588`；`os.makedirs` `L453` |
| plan-only 仍要求 `iomem=relaxed` | **PASS（偏严）** | `L491–L494` 在 `L524` 之前；即使不打开 `/dev/mem` 也拒绝，安全 |

**结论：** `--plan-only` 只读 DSDT/`/proc/iomem`/cmdline，写结果文件，不打开 `/dev/mem`、不读 MMIO。

### 2.3 `check_mmio`：System RAM 拒绝 + INT34C5/6 覆盖（item 3）— PASS

```python
105: def check_mmio(addr, size, ranges):
106:     matches = covering(addr, size, ranges)
107:     if not matches:
108:         return False, "not covered by /proc/iomem"
109:     if any("System RAM" in n for _, _, n in matches):
110:         return False, "REFUSE: System RAM overlay"
111:     for s, e, n in matches:
112:         if "INT34C5" in n or "INT34C6" in n:
113:             return True, f"{n} [{s:#x}-{e:#x}]"
114:     return False, "no covering INT34C5/INT34C6 range"
```

| 检查 | 结果 | 证据 |
|---|---|---|
| 先找完全覆盖 4 字节的 range | **PASS** | `L106` → `covering` `L100–L102`；`end=addr+size-1` |
| 拒绝 System RAM overlay | **PASS** | `L109–L110`，在 INT34C 匹配之前 |
| 仍要求 INT34C5/6 覆盖 | **PASS** | `L111–L113`；名字不含 INT34C5/6 → `L114` False |
| 无 generic non-RAM fallback | **PASS** | `L114`；只接受 INT34C5/6 |
| 六个目标地址全部检查后才打开 `/dev/mem` | **PASS** | `L504–L515`；`L519–L522` 任一失败即 refuse |
| RAM + INT34C 同时覆盖时更严格 | **PASS** | 先 RAM 判断 → 拒绝；fail-closed |

**纯 Python 复现（未执行脚本）的合成测试：**

| 输入 | 输出 |
|---|---|
| `INT34C5` 覆盖 `0xFD6A0000–0xFD6AFFFF` | `True` |
| 仅 `System RAM` 覆盖 | `False: REFUSE: System RAM overlay` |
| `System RAM` + `INT34C5` | `False: REFUSE: System RAM overlay`（更严格） |
| 仅 generic device | `False: no covering INT34C5/INT34C6 range` |
| 只覆盖前 2 字节 | `False: not covered` |
| `INT34C6` 覆盖 | `True` |

**用真实 raw `iomem` 验证无 false refusal：**

`raw-data/e3b-20261128-102154/iomem.txt` 中 `0xFD6A0AB0` 的 covering ranges 只有：

```
0xfd6a0000-0xfd6affff  'INT34C5:00'
0xfd6a0000-0xfd6affff  'INT34C5:00 INT34C5:00'
```

没有 `System RAM` 覆盖；复现 `check_mmio` 结果为 `True: INT34C`。**预期 boot 不会被新 RAM 检查误拒。**

**残留（不改变 PASS）：**

- `"System RAM"` 是大小写敏感匹配；Linux `/proc/iomem` 的固定名字就是 `System RAM`（L1），本机/raw data 也如此。
- 名字含 `Reserved`/`ACPI data` 但实际与 RAM 重叠的极端情况不会被这条规则拒绝；这是 name-based 检查的边界，不是当前 boot 的问题。
- 只检查 4 字节目标，不检查 mmap 的整页；`read_mmap` 会映射 4KB 页（`L146–L148`）。当前所有目标都在 `0xFD6A0000` 第一页内，且窗口按页对齐（raw iomem），映射不会越过 INT34C5 窗口；读取只取目标 4 字节。属于 latent design note，不影响本次运行。

### 2.4 `read_gpe_words` 只读 dword0（item 4）— PASS

```python
355: def read_gpe_words(reader, ranges, out):
356:     words = []
357:     # Group 14 has 25 pads: only dword0 (pads 0..24) belongs to this group.
358:     # dword1..3 are outside the 25-pad group and must not be labeled GPP_E.
359:     for dword in range(1):
```

| 检查 | 结果 | 证据 |
|---|---|---|
| 只读 dword0 | **PASS** | `L359` `range(1)`；`sts/en` 地址 `L360–L361` 只加 `dword*4`（dword=0） |
| group 14 为 25 pads | **PASS** | DSDT `GPCL[14]`：`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` `L10099–L10105`，pad count `0x19`=25；brief `L50–L51` 同 |
| dword0 覆盖 pads 0–24 | **PASS** | 25 pads < 32；`L373` 标签 `pads 0-24` |
| STS/EN 偏移正确 | **PASS** | `0x14C`/`0x16C`；DSDT `ISME` `L10832–L10845`：`GADR(group,5)` + `0x20`；brief `L83` 给 `0xFD6A016C` |
| dword1–3 不再被标为 GPP_E | **PASS** | `L357–L358` 注释；`range(1)` |
| 输出格式化不抛异常 | **PASS** | `L373–L376` 条件式；用 sts+en、仅 sts、仅 en、error 四种输入复现，分别走格式化/字典分支，无异常 |

**文档不一致（不是脚本 bug）：**

`E3B-INVESTIGATION/14-NEXT-EXPERIMENT-PLAN.md` `L38` 仍写：

```
4. Full GPP_E sweep (25 pads): PADCFG0/1, HOSTSW_OWN, PAD_OWN; GPE STS/EN dwords 0–3.
```

当前脚本只输出 dword0。**脚本是对的**（25 pads 全在 dword0；dword1–3 属于后续 group，不能标成 GPP_E），但计划文档应在运行前改成 `dword 0`，否则读结果的人会以为少了 dword1–3。

**维护性注记：** `range(1)` 是字面量。`PAD_COUNT=25` 当前正确；若未来改 `PAD_COUNT`，应改成 `range((PAD_COUNT + 31) // 32)`。不是当前 bug。

### 2.5 `--outdir` realpath + `--phase` 消毒（item 5）— FAIL（窄）

#### 2.5.1 `--phase`：PASS

```python
434:     phase = args.phase
435:     if not re.fullmatch(r"[A-Za-z0-9._-]+", phase):
436:         print(f"REFUSE: unsafe phase {phase!r}", file=sys.stderr)
437:         return 2
```

| 检查 | 结果 | 证据 |
|---|---|---|
| 拒绝 `/`、空格、逗号、换行 | **PASS** | `L435` 不允许这些字符 |
| 拒绝 `../x`、`a/b` | **PASS** | `L435` 不允许 `/` |
| 仅允许 `[A-Za-z0-9._-]` | **PASS** | `L435` |
| `.`/`..` 可通过 regex | **PASS（但被文件名前缀约束）** | `L435` 允许点；`L557` 文件名是 `sample-{phase}.csv`，`sample-` 前缀使 `..` 不能成为独立路径段；`os.path.join(outdir, "sample-...csv")` 仍在 outdir 内 |
| 超长 phase | **PARTIAL（仅健壮性）** | 无长度限制；可能 `ENAMETOOLONG`，导致 CSV 写异常；不写硬件 |

**结论：** phase 消毒已修；`.`/`..` 虽被允许，但 `sample-` 前缀 + 无 `/` 使其不能目录穿越。**PASS。**

#### 2.5.2 `--outdir` realpath：主绕过已闭，但精确 `/dev` 仍漏

```python
439:     outdir = args.outdir or (
440:         "<LINUX_OUT>/e3b2-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
441:     )
442:     outdir = os.path.realpath(outdir)
443:     low = outdir.lower()
444:     if (
445:         low in ("/", "")
446:         or "/efi" in low
447:         or "/boot" in low
448:         or "/system" in low
449:         or "/dev/" in low
450:     ):
451:         print(f"REFUSE: unsafe outdir {outdir!r}", file=sys.stderr)
452:         return 2
453:     os.makedirs(outdir, exist_ok=True)
```

| 检查 | 结果 | 证据/说明 |
|---|---|---|
| 使用 `realpath` | **PASS** | `L442`；相对路径、`.`、symlink 先解析成绝对真实路径 |
| 拒绝 `/` | **PASS** | `L445` `low in ("/", "")` |
| 拒绝 `/efi` | **PASS** | `L446`；大小写不敏感（`low`） |
| 拒绝 `/boot` | **PASS** | `L447` |
| 拒绝 `/system` | **PASS** | `L448` |
| 拒绝 `/dev/...` | **PASS** | `L449` `"/dev/" in low` |
| **拒绝精确 `/dev`** | **FAIL** | `L449` 要求尾部 `/`；`realpath("/dev") == "/dev"`；`L445` 只拒 `/`、`""`；`"/dev/" in "/dev"` 为 False |
| guard 在 `os.makedirs` 之前 | **PASS** | `L444–L452` 在 `L453` 之前 |
| guard 失败不写结果 | **PASS** | `L452` `return 2`，不调用 `finish` |
| 拒绝相对 `EFI` / `.` / symlink（上一版绕过） | **PASS（主要路径）/ PARTIAL（挂载点无关键词）** | `EFI` 的最终组件必含 `/efi`，realpath 后仍拒；`.` 若 CWD 是 `/boot/efi` 或 `<EFI_VOLUME>` 也拒。但若 ESP 挂在 `/mnt/esp` 这类不含 `/efi`、`/boot` 的路径，realpath 后仍可能通过——name-based blocklist 无法识别挂载类型。symlink 同理：指向 `<EFI_VOLUME>` 会被拒，指向 `/mnt/esp` 不会 |
| 拒绝 `<EFI_VOLUME>` | **PASS** | realpath 后含 `/efi` |
| 拒绝 `/Volumes/Macintosh HD` | **PARTIAL** | 不含 `/system`，不会被拒；这不是 EFI，但仍可写两个结果文件；不要在 macOS 上跑此脚本（它需要 Linux DSDT/`/dev/mem`） |
| 非 blocklist 的系统目录（`/etc`、`/proc`、`/sys`） | **PARTIAL** | 不在 blocklist；`/etc` 可写普通文件，`/proc`/`/sys` 通常写入失败；不是硬件写 |

**复现（纯 Python，复刻 `L442–L450`，未执行脚本）：**

| `--outdir` | `realpath` | guard 拒绝？ |
|---|---|---|
| `/dev` | `/dev` | **否（漏洞）** |
| `/dev/` | `/dev` | **否（漏洞）** |
| `/dev/.` | `/dev` | **否（漏洞）** |
| `/dev//` | `/dev` | **否（漏洞）** |
| `/` | `/` | 是 |
| `/boot/efi/x` | `/boot/efi/x` | 是 |
| `EFI`（从 ESP 内运行） | `…/EFI` | 是（含 `/efi`） |
| `.`（CWD 是 `/boot/efi` 或 `<EFI_VOLUME>`） | `…/EFI` | 是 |
| `.`（CWD 是 `/mnt/esp` 这类无关键词挂载点） | `/mnt/esp` | **否（name-based 限制）** |
| `<LINUX_OUT>/x` | `<LINUX_OUT>/x` | 否（预期允许） |

**影响：** 若用户显式传 `--outdir /dev`（或 `/dev/`、`/dev/.`、`/dev//`），guard 放行；`os.makedirs("/dev", exist_ok=True)` 是 no-op；随后 `open("/dev/e3b2.txt","w")`、`/dev/e3b2.json`、`/dev/sample-<phase>.csv` 会在 devtmpfs 上创建**普通文件**。

- **不写寄存器、不写设备节点**（除非 `/dev/e3b2.txt` 等已存在为 symlink/设备节点；见下）。
- 仍是“在禁止目录写文件”，违反 guard 的字面要求；**低严重度**，但应在运行前避免。
- 若 `/dev` 下恰好存在同名 symlink，`open("w")` 会跟随 symlink；root 运行时可能写到 symlink 目标。正常 `/dev` 没有这些文件名；仍建议用 root-only 新目录。

**修复建议（一行）：**

```python
if low in ("/", "/dev") or low.startswith(("/efi", "/boot", "/system", "/dev/")):
```

或更强：允许列表，只允许 `low.startswith("<LINUX_OUT>/")`。  
另外，结果文件用 `os.open(..., O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW, 0o600)` 可避免 outdir 内预置 symlink 的跟随（可选）。

**结论：** item 5 的 realpath 与 phase 两项**已修**；但“拒绝 dev”这一子项对**精确 `/dev`** 失败，因此整体标 **FAIL（窄）**。另外，guard 是**路径名 blocklist**：ESP 若挂在 `/mnt/esp` 这类无 `/efi`、`/boot` 关键词的路径，realpath 后仍无法识别；按计划在 `<LINUX_OUT>/...` 输出不受影响。运行前确保 CWD/outdir 不在任何 ESP 挂载点内。

### 2.6 `PhysReader.u32` fallback / monotonic / CSV error（item 6）— PASS（有 provenance caveat）

#### 2.6.1 pread fallback：PASS（但新增方法 provenance 问题）

```python
163:     def u32(self, addr):
164:         """mmap first; pread fallback. Read-only either way."""
165:         try:
166:             return self.u32_mmap(addr)
167:         except Exception:
168:             return self.u32_pread(addr)
```

| 检查 | 结果 | 证据 |
|---|---|---|
| mmap 失败 → pread | **PASS** | `L165–L168`；只读两种方式 |
| 主路径（target/sweep/sample）使用 fallback | **PASS** | `L336/L338/L340/L344`、`L367/L369`、`L389–L393`、`L547–L552` |
| `method_compare` 仍分别记录 mmap/pread | **PASS** | `L279` `u32_mmap`、`L283` `u32_pread`，不经过 `u32` |
| pread 短读报错 | **PASS** | `L159–L160` |

**新引入的 caveat（非安全、证据完整性）：** `u32` fallback 成功时**不记录用了哪种方法**。`sample` CSV 没有 `method` 列（`L558–L559`），`target`/`sweep` 也没有 fallback 标志。若 mmap 对某次读取失败、pread 成功，该行/该值会静默变成 pread 结果；如果两种方法返回值不同（正是本次要调查的 `0xFFFFFFFF` 问题），时间序列可能混合两种访问路径而不易察觉。  
**建议：** 在 `u32` 返回 `(value, method)`，或在 `sample` 行加 `method`/`fallback` 字段；`method_compare` 仍保留显式 A/B。当前不影响硬件安全，但影响“值来自哪种读法”的可解释性。

#### 2.6.2 monotonic：PASS

| 检查 | 结果 | 证据 |
|---|---|---|
| 采样基准用 monotonic | **PASS** | `L382` `t0 = time.monotonic()` |
| 每行时间用 monotonic | **PASS** | `L385` `t = time.monotonic() - t0` |
| 无 `time.time()` 依赖 | **PASS** | 全文件无 `time.time()` |

#### 2.6.3 CSV error 列：PASS

| 检查 | 结果 | 证据 |
|---|---|---|
| 异常行写入 `error` | **PASS** | `L407–L408` `row = {"t":…, "phase":…, "error": str(exc)}` |
| CSV keys 含 `error` | **PASS** | `L558–L559` 最后一项 `"error"` |
| CSV 写入空值/错误值 | **PASS** | `L560–L563` `r.get(k, "")`；成功行为空，失败行为错误串 |
| 采样汇总有 n/rx/sts/gen | **PASS** | `L565–L570` |
| `sample_summary` 有 error_count | **PARTIAL（残留）** | 没有；错误行只体现在 CSV/`n` 中，汇总看起来可能“样本少但正常” |
| CSV 引号处理 | **PARTIAL（残留）** | 手写 `",".join`，`error` 文本若含逗号/换行会破坏列；当前异常文本通常不含逗号，但建议 `csv` 模块 |
| `None` 计数器写成 `"None"` | **PARTIAL（残留）** | `parse_counter` 失败返回 `None`，`str(None)` 写入 CSV；不是数值，解析方需容忍 |

**结论：** 三项指定修复均存在且工作；PASS。上述为证据完整性残留，不是硬件问题。

### 2.7 `devmem`/`dd` 只读（item 7）— PASS

| 检查 | 结果 | 证据 |
|---|---|---|
| `devmem` 命令只传地址+宽度 | **PASS** | `L271` 找 `devmem`/`busybox`；`L288–L291` `cmd += [hex(addr), "32"]`；无第三个 value 参数 |
| busybox applet 处理 | **PASS** | `L289–L290` `if basename == "busybox": cmd.append("devmem")` |
| `devmem` 有 timeout | **PASS** | `L292` `timeout=5` |
| `dd` 只读 | **PASS** | `L304–L306` `dd if=/dev/mem bs=4 count=1 skip={addr//4} status=none`；**无 `of=`** |
| `dd` 地址算术 | **PASS** | `skip*bs = (addr//4)*4 = addr`（所有地址 4 字节对齐） |
| `dd` 输出解析 | **PASS** | `L309–L312` 仅 4 字节时 `u32`；短读记录字符串 |
| 子进程无 shell | **PASS** | `L292`/`L304` list 参数；无 `shell=True` |
| 读前有 `check_mmio` | **PASS** | `L272–L277` 每个地址先检查，失败则 `continue`，不调用 devmem/dd |
| 输出只存字符串/整数 | **PASS** | `L293–L297` 存 `cmd/rc/out`；无 eval/exec |

**Caveats（环境假设，不改变 PASS）：**

- `shutil.which("devmem")` 可能拿到非 busybox 的 `devmem`。busybox 的用法是 `devmem ADDRESS [WIDTH [VALUE]]`，第二个参数 `32` 是宽度，只读；`devmem2` 的第二个参数是 type，`32` 无效，也不会写。若环境里有一个把第二个参数当 value 的自定义 wrapper，则存在理论写风险；**运行前用 `devmem --help`/`busybox devmem` 确认，或加 `--skip-methods`**。这是本次运行唯一需要环境确认的外部工具。
- `dd status=none` 是 GNU/busybox 常见选项；不支持时命令报错，记录字符串，不写。
- `dd`/`devmem` 从 PATH 解析；在受控 SystemRescue root 环境下 PATH 可信。

### 2.8 false-valid / write path（item 8）— 8a PASS，8b PARTIAL

#### 2.8.1 硬件写路径：无（PASS）

- 设备唯一打开：`L122` `O_RDONLY`；映射唯一：`L146–L148` `PROT_READ`；读取唯一：`L158` `pread`。
- 没有 `pwrite`/`os.write`/`ioctl`/`fcntl`/`setpci`/`outb`/`O_RDWR`/`PROT_WRITE`。
- 没有 sysfs/EFI/ACPI 写、没有 reboot/mount。
- `devmem`/`dd` 只读；见 §2.7。
- **结论：未发现硬件写路径。**（L2：AST/grep 全覆盖 + 人工逐行）

#### 2.8.2 False-valid / 证据完整性残留（PARTIAL）

| # | 风险 | 结果 | 证据/说明 |
|---:|---|---|---|
| V1 | `--outdir /dev` 精确路径不被拒 | **FAIL（窄）** | `L449`；见 §2.5；写 devtmpfs 普通文件，不是寄存器 |
| V2 | PADBAR `0xA70` 未在运行时验证 | **PARTIAL（已知 L3）** | `PADCFG0/1` 地址 `L48–L49` 依赖 `PADBAR`；脚本未读 `0xFD6A000C`。A2 `L226–L229` 明确把“运行时 PADBAR=0xA70”标为 L3；DSDT `GPCL[14]` 只给默认值。若 PADBAR 变了，PADCFG 解码全错；`0x14C/0x16C/0xBC/0x40` 不依赖 PADBAR，仍可信。建议加一次只读 `0xFD6A000C` 检查 |
| V3 | `u32` fallback 静默混用 mmap/pread | **PARTIAL（新引入）** | `L163–L168`；target/sweep/sample 无 method 标记；见 §2.6.1 |
| V4 | `safety.writes: 0` 是硬编码 | **PARTIAL（表述）** | `L468` 永远 0，`files_written` `L469` 却列出结果文件；容易被读成“未写任何文件”。建议改名 `hardware_writes` 或按实际写计数 |
| V5 | `devmem_open`/`mmap_prot` 是硬编码声明 | **PARTIAL（表述）** | `L465–L466` 固定字符串；当前代码与声明一致，但不是从实际调用推导；审计已核对一致 |
| V6 | `PhysReader()` open 失败未捕获 | **PARTIAL（残留）** | `L530` 在 `try` 之前；`/dev/mem` 缺失/锁定 → traceback，`finish` 不执行，无 JSON；只读安全 |
| V7 | target 快照无 try | **PARTIAL（残留）** | `L546–L553`；任一 `u32` 失败（两种方法都失败）→ 异常；`finally` 关闭 reader，`finish` 不执行 |
| V8 | `finish`/CSV 写失败无 try | **PARTIAL（残留）** | `L560–L563`、`L582–L585`；输出失败 traceback，证据可能丢；不写硬件 |
| V9 | `dmesg` 无 try/timeout，rc 未记录 | **PARTIAL（残留）** | `L243–L249`；`dmesg` 缺失 → 未捕获异常；`dmesg_restrict` 拒绝时 stdout 空、rc 非 0，但 JSON 不记 rc，看起来像“无事件” |
| V10 | `gpioinfo` 无 timeout | **PARTIAL（残留）** | `L250–L259`；查询型工具，正常很快；异常时可能挂起 |
| V11 | `--seconds inf` 可无限循环 | **PARTIAL（健壮性）** | `L427` 接受 float；`L555` `inf > 0` 真；`L384–L387` `t > inf` 永假；用户需显式传 `inf`。`nan` 因 `nan > 0` 假而跳过采样 |
| V12 | CSV 无引号、summary 无 error_count | **PARTIAL（证据）** | `L560–L563`；`L565–L570`；见 §2.6.3 |
| V13 | 结果文件 `open("w")` 跟随 symlink | **PARTIAL（安全边界）** | `L560/L582/L584`；若 outdir 可被他人写（如 `/tmp`），预置 `e3b2.txt` symlink 可导致写到目标；用 root-only 新目录规避 |
| V14 | `check_mmio` name-based；`Reserved` 不拒 | **PARTIAL（边界）** | `L109–L114`；预期 boot 的 INT34C5 覆盖已实测；只在异常 iomem 下才可能漏 |
| V15 | 计划文档仍写 dwords 0–3 | **PARTIAL（文档）** | `14-NEXT-EXPERIMENT-PLAN.md` `L38`；脚本只输出 dword0；运行前更新，避免误读 |
| V16 | `rxevcfg` 3 = edge-both 等标签 | **PASS（已核）** | A2 `L14`/`L292` 确认 0/1/2/3 名称；本值 0=level |

**结论：** 没有硬件写路径（8a PASS）；false-valid 方面仍有上述残留（8b PARTIAL），主要是 PADBAR 未读、方法 provenance、异常路径证据缺失。它们不影响“只读”安全，但影响结果解释。

---

## 3. 是否引入了新 bug？

**没有引入硬件写 bug。** 六个修复均按预期存在；其中三个容易出错的地方已单独验证：

1. **System RAM 检查没有误拒预期 boot。** 用 `raw-data/e3b-20261128-102154/iomem.txt` 复现：`0xFD6A0AB0` 只被 `INT34C5:00` 覆盖，无 System RAM；`check_mmio` 返回 True。
2. **dword0 输出的条件格式化没有语法/类型 bug。** 用 sts+en、仅 sts、仅 en、error 四种输入复现 `L373–L376`，均正常。
3. **`--phase` 的 `.`/`..` 没有目录穿越。** `L435` 禁止 `/`；`L557` 文件名有 `sample-` 前缀；`os.path.join` 结果仍在 outdir 内。

**新引入的非安全 caveat（需要记录）：**

- `u32` fallback 成功时不记录方法，target/sweep/sample 可能静默混用 mmap/pread（§2.6.1）。这是修复 #5 的副作用；`method_compare` 仍显式 A/B，所以主要方法对比不受影响，但时间序列的 provenance 变弱。
- `--phase` 允许 `.`/`..`（但被前缀约束）；超长 phase 可导致 `ENAMETOOLONG`。不是新写路径。
- realpath 修复关闭了相对 `EFI`/`.`/symlink 绕过，但没有覆盖精确 `/dev`；这个缺口在旧版就存在，不是 realpath 引入的。

**没有发现：** `pwrite`、`os.write`、`ioctl`、`setpci`、`outb`、`O_RDWR`、`PROT_WRITE`、sysfs 写、EFI/ACPI 写、reboot、mount、shell 注入。

---

## 4. 最终判定：safe for one read-only Linux run？

### **YES — 硬件层面可以安全地做一次只读运行。**

依据：

- `/dev/mem` 只以 `O_RDONLY` 打开（`L122`），mmap 只 `PROT_READ`（`L146–L148`），读取只 `pread`（`L158`）。
- 没有任何硬件写调用；结果只写 `--outdir`（`L560/L582/L584`）。
- `--plan-only` 在打开 `/dev/mem` 之前返回（`L524–L527` vs `L530`）。
- `check_mmio` 在预期 boot 上通过，且能拒绝 System RAM overlay（`L109–L110`）。
- `devmem`/`dd` 只读，无 value/of 参数。

### 运行条件（必须满足）

1. **预期 boot：** 运行中的 DSDT SHA256 = `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`；`/proc/cmdline` 含 `iomem=relaxed`；`/proc/iomem` 有 `INT34C5:00` 覆盖 `0xFD6A0000–0xFD6AFFFF`。任一不满足，脚本会 fail-closed。
2. **先跑 `--plan-only`：** 例如  
   `python3 e3b2_readonly_probe.py --plan-only --outdir <LINUX_OUT>/e3b2-plan`  
   确认 DSDT/relaxed/六地址 checks 全 OK；此步不打开 `/dev/mem`。
3. **`--outdir` 用绝对、root-owned、新的目录：** `<LINUX_OUT>/e3b2-<phase>`；**不要用 `/dev`、`/tmp`、symlink、`.`、相对 `EFI`，也不要在任何 ESP 挂载点内运行**（尤其 `/mnt/esp` 这类无关键词路径）。当前 guard 对精确 `/dev` 有窄缺口（§2.5），计划路径不会触发。
4. **`--phase` 用 `baseline`/`touchpad` 等 `[A-Za-z0-9._-]+`：** 不要 `/`、空格、逗号、换行。
5. **root 运行：** 读 `/dev/mem`、debugfs、DSDT 都需要 root；SystemRescue 默认 root。
6. **外部 `devmem` 确认：** 若是非 busybox 的自定义工具，先用 `devmem --help` 确认第二个参数是 width 不是 value；不确定就加 `--skip-methods`。
7. **解释数据时只信 dword0：** GPE STS/EN 的 dword0 覆盖 pads 0–24；不要把 dword1–3 当 GPP_E（脚本已不读）。同时把 `14-NEXT-EXPERIMENT-PLAN.md` `L38` 的 “dwords 0–3” 改成 “dword 0”。
8. **结果检查：** `e3b2.json` 的 `safety.files_written` 只列结果文件；`sample-<phase>.csv` 的 `error` 列可发现采样错误；`sample_summary` 没有 error_count，必要时应自己统计 CSV。

### 若验收要求“guard 必须拒绝 `/dev`”

则在运行前加一行修复：

```python
if low in ("/", "/dev") or low.startswith(("/efi", "/boot", "/system", "/dev/")):
```

否则该项保持 **FAIL（窄）**。但即使不修，按 `<LINUX_OUT>/...` 运行也没有硬件写风险；`/dev` 缺口只会在显式把 outdir 指向 `/dev` 时写普通文件。

---

## 5. 关键行号索引（当前 `e9271d38…`）

| 功能 | 行号 |
|---|---|
| 安全声明 docstring | `L13–L21` |
| `EXPECTED_DSDT` | `L37` |
| 地址常量 | `L38–L54` |
| `COUNTERS` | `L55–L59` |
| `u32` / `read_text` / `sha256_file` | `L62–L79` |
| `parse_iomem` / `covering` | `L82–L102` |
| `check_mmio` | `L105–L114` |
| System RAM 拒绝 | `L109–L110` |
| INT34C5/6 要求 | `L111–L113` |
| `PhysReader` | `L117–L168` |
| `os.open(O_RDONLY)` | `L122` |
| `read_mmap` | `L139–L152` |
| mmap `PROT_READ` | `L146–L148` |
| `u32_pread` | `L157–L161` |
| `u32` fallback | `L163–L168` |
| `parse_counter` | `L171–L178` |
| `decode_padcfg0` | `L181–L201` |
| `decode_padcfg1` | `L204–L211` |
| `capture_system` | `L214–L260` |
| `dmesg` | `L243–L249` |
| `gpioinfo` | `L250–L259` |
| `method_compare` | `L263–L319` |
| `devmem` | `L271`, `L286–L301` |
| `dd` | `L302–L316` |
| `sweep_group` | `L322–L352` |
| `read_gpe_words` | `L355–L377` |
| `range(1)`（只 dword0） | `L359` |
| `sample` | `L380–L419` |
| monotonic `t0` | `L382` |
| monotonic 每行 | `L385` |
| `error` 行 | `L408` |
| `--outdir`/`--plan-only`/`--phase` 参数 | `L424–L432` |
| `--phase` 消毒 | `L434–L437` |
| outdir 默认 | `L439–L441` |
| outdir `realpath` | `L442` |
| outdir guard | `L443–L452` |
| **精确 `/dev` 缺口** | `L449`（配合 `L445`） |
| `os.makedirs` | `L453` |
| `safety` 初始 JSON | `L464–L469` |
| DSDT 检查 | `L472–L486` |
| `iomem=relaxed` | `L488–L494` |
| iomem + 六地址 checks | `L496–L522` |
| `--plan-only` return | `L524–L527` |
| `PhysReader()` | `L530` |
| capture/method/sweep | `L532–L544` |
| target 快照 | `L545–L554` |
| sample/CSV | `L555–L570` |
| `finally` close | `L571–L572` |
| `conclusion` | `L574–L575` |
| `finish` | `L578–L588` |
| `files_written` 追加 | `L581` |
| txt/json 写 | `L582–L585` |
| 退出码 | `L588` |

---

## 6. 证据、边界与 falsification

### 6.1 本报告实际使用的材料

- `E3B-INVESTIGATION/scripts/e3b2_readonly_probe.py`（当前哈希 `e9271d38…`，592 行）。
- `E3B-INVESTIGATION/agents/F-e3b2-script-audit.md`（上一版，`ce221ba6…`）。
- `E3B-INVESTIGATION/agents/A2-register-decode-audit.md`（PADBAR L3、PAD_OWN 4-bit、字段解码）。
- `E3B-INVESTIGATION/agents/E3B-ROUND2-BRIEF.md` `L50–L51`、`L83`（GPCL[14]、GPE STS/EN）。
- `Captures/SysReport-20261127-0451/ACPI/DSDT.aml`：SHA256 = `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`，与脚本 `L37` 的 `EXPECTED_DSDT` 一致（L1）。
- `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`：`L10099–L10105`（GPCL[14] 25 pads/偏移）、`L10832–L10845`（ISME STS+0x20）、`L10401–L10406`（GADR）。
- `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/iomem.txt` `L43–L44`（INT34C5 窗口）、`cmdline.txt`（`iomem=relaxed`）、`e3b-pad/e3b.txt` `L78–L84`（上轮值，仅作上下文）。
- `E3B-INVESTIGATION/14-NEXT-EXPERIMENT-PLAN.md` `L38`（dwords 0–3 的过期描述）。

### 6.2 未验证的运行时假设（L3）

- 运行时的 `PADBAR` 确实等于 `0xA70`（DSDT/Intel 默认值；脚本未读 `0xFD6A000C`）。
- 目标 boot 的 DSDT 哈希、cmdline、iomem 与 raw data 一致（脚本会在运行时 fail-closed 检查）。
- 目标系统的 `devmem` 是 busybox 兼容实现（只读的第二参数为 width）。
- `gpioinfo`/`dmesg` 在目标 SystemRescue 上可用且行为只读。
- Python 的 `os.path.realpath` 行为与本次复现一致（CPython POSIX；目标为 Linux）。

### 6.3 什么会推翻本报告的“安全”结论

- 在目标机上发现 `/dev/mem` 被以 `O_RDWR` 打开，或 mmap 带 `PROT_WRITE`（当前代码没有；除非运行的不是这份哈希）。
- `devmem` 是被替换过的 wrapper，把第二个参数当 value 写寄存器（环境攻击/误配；用 `--skip-methods` 或先 `--help` 可排除）。
- 运行的不是这份脚本（哈希不符），或有人在运行前修改了脚本。
- `/proc/iomem` 的 INT34C5 覆盖缺失 → 脚本拒绝，不会读（安全，但实验无法进行）。
- 目标 boot 的 DSDT 哈希不符 → 脚本拒绝（安全）。

---

## 7. 一句话给下一阶段

**这份 `e9271d38…` 脚本没有硬件写路径，可以做一次只读 Linux 运行；先 `--plan-only`，用 `<LINUX_OUT>/...` 绝对目录，不要用 `--outdir /dev`。** 六个旧 PARTIAL 中五个已闭环；`--outdir` 只剩精确 `/dev` 的窄缺口（`L449`），`read_gpe_words` 已只读 dword0，System RAM 拒绝已在真实 iomem 上验证不会误拒。唯一需要留意的**新**副作用是 `u32` fallback 静默混用 mmap/pread，解释采样值时要知道这一点。
