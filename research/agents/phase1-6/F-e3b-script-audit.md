# F — 独立安全审计：E3b GNVS/PADCFG probe

> 审计对象：`E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py`
> SHA256：`243a882bf10f790f9c3e24026b6e630b503406802bae338e0a6074a6138a483a`（已核对）
> 设计报告：`E3B-INVESTIGATION/agents/D-gnvs-device-mapping.md`
> SHA256：`a8e7d5d7a79bdf5cfa5d9df8225a63956777aa504e4850e32f2d2a6c3535fc73`（已核对）
> 方式：**未执行脚本**；仅静态审计、`ast.parse`、`grep`、DSDT 反编译交叉核对。未打开 `/dev/mem`、未写任何寄存器/sysfs/EFI/磁盘设备（仅写本审计文件）、未重启。
> 结论前置：**脚本对硬件是只读的，默认运行安全；`--read-pad` 在本机预期 boot 上也安全，但“精确 GPP_E_4 地址 fail-closed”尚未完全实现，修好前不要把 pad 读数当权威。**

---

## 0. 总结论

| 项目 | 结论 | 一句话 |
|---|---|---|
| 1. 硬件只读 | **PASS** | `O_RDONLY`、`PROT_READ`；无 `pwrite`/`os.write`/`ioctl`/`setpci`/写寄存器/写 sysfs/EFI/磁盘/reboot |
| 2. 地址可信链 | **PARTIAL / FAIL（pad 精确性）** | DSDT hash、AML 解析、GNVS/PNVA/SANV 的 NVS 检查均 PASS；pad 的 `check_mmio()` 只要求“任意非 RAM 范围”，不要求 `INT34C5/6`，与 D 报告“fail closed”不一致 |
| 3. 地址安全 | **PASS（有 caveat）** | 4 字节对齐、页交叉、GNVS/PNVA/SANV 全区间校验、无盲扫；GPP_E_4 六个地址公式正确；`check_mmio` 是唯一弱点 |
| 4. 输出路径 | **PASS（有 hardening 建议）** | 只写 `<outdir>/e3b.json`/`e3b.txt`；无 `--label`；`--outdir` 是操作者输入，若指向 EFI/磁盘会写那里，建议限制 |
| 5. 特殊语义 | **PASS** | 只读 STS/EN/PADCFG/HOSTSW/PADOWN；无 RW1C/GPE 写、无 `GEN0`/`CAGS` |
| 6. 阻断性缺陷 | **无硬件写阻断** | 默认运行安全；`--read-pad` 在本机预期 boot 安全；但地址精确性需修 `check_mmio()`/`decode_target()` 后才可把 pad 结果当权威 |

**是否可做一次只读 Linux 运行：**

- **默认运行（无 `--read-pad`）：YES。** 只读 GNVS/PNVA/SANV（全部经 NVS 全区间校验），不碰 MMIO；只写 `e3b.txt/json`。
- **`--plan-only`：YES。** 不打开 `/dev/mem`；只读 DSDT/`/proc/iomem`/cmdline 并写结果。
- **`--read-pad`：YES（仅在本机预期 boot，`LPCB=0xFD000000`、`PCHS=2`、`/proc/iomem` 有 `INT34C5:00` 时）。** 它只读六个 4 字节 MMIO 寄存器；但 `check_mmio()` 的 fallback 不是严格 fail-closed，若 `LPCB` 异常可能读别的非 RAM MMIO 范围（读副作用/SIGBUS 风险）。修好前建议仍可跑，但把 pad 值标为“待复核”。
- **不可在未授权情况下做任何写**；本审计不构成写授权。

---

## 1. 硬件只读审计（逐项）

| # | 检查 | 结果 | 证据（脚本行号） | 说明 |
|---|---|---|---|---|
| 1.1 | `/dev/mem` 以 `O_RDONLY` 打开 | **PASS** | `L309` `os.open(path, os.O_RDONLY)` | 仅此一处打开 `/dev/mem` |
| 1.2 | mmap 为 `PROT_READ` | **PASS** | `L337–L340` `mmap.MAP_SHARED, mmap.PROT_READ` | 无 `PROT_WRITE` |
| 1.3 | 无 `O_RDWR`/`O_WRONLY`/`O_CREAT` 用于设备 | **PASS** | `L309`；`L976/L978` 仅输出文本/JSON | 输出 `open(...,"w")` 是结果文件，不是设备 |
| 1.4 | 无 `pwrite`/`os.write`/`ioctl`/`fcntl` | **PASS** | `grep` 无命中；唯一 `write` 是 `L977/L980` 的 `f.write` | 无硬件写 |
| 1.5 | 无 `setpci`/`devmem` 写/`outb` | **PASS** | 全文件无这些调用 | 无 PCI/IO 端口写 |
| 1.6 | 无 sysfs 写 | **PASS** | `L924–L958` 只 `open(...,"r")` 读 `status/hid/path` | 无 `echo > /sys`、无 `store` |
| 1.7 | 无 EFI 变量/EFI 分区/磁盘设备写 | **PASS** | 只读 `L534` DSDT；输出 `L976/L978` 到 `--outdir` | 见 §4 的 outdir hardening |
| 1.8 | 无 `reboot`/`poweroff`/`shutdown` | **PASS** | 全文件无这些调用 | 无重启 |
| 1.9 | 无 `subprocess`/`os.system`/`ctypes`/shell | **PASS** | 全文件无这些 import/调用 | 无外部命令 |
| 1.10 | 无 `GEN0`/`CAGS`/RW1C/GPE 写 | **PASS** | `L862–L867` 只 `reader.u32(...)`；无写 | 只读 STS/EN/PADCFG/HOSTSW/PADOWN |
| 1.11 | `--plan-only` 不打开 `/dev/mem` | **PASS** | `L646–L650` 在 `PhysReader`（`L653`）之前 return | 只读 DSDT/iomem/cmdline |
| 1.12 | `--read-pad` 默认关闭 | **PASS** | `L469–L470` `action="store_true"`；`L830` 判断 | 默认不碰 MMIO |

**结论：** 第 1 项 **PASS**。没有发现任何硬件写路径；脚本的“只读”声明与代码一致。

---

## 2. 地址可信链审计

### 2.1 DSDT SHA256

| 检查 | 结果 | 证据 |
|---|---|---|
| 读取 `/sys/firmware/acpi/tables/DSDT` 并计算 SHA-256 | **PASS** | `L534–L536` `open(...,"rb")` + `hashlib.sha256(aml)` |
| 与 `b97a49fa…b44c` 比较 | **PASS** | `L57–L60` 常量；`L545` 比较 |
| 不匹配/不可读时拒绝 | **PASS** | `L550–L560` 返回 2，且不打开 `/dev/mem` |
| 同一份 AML 用于后续解析 | **PASS** | `aml` 在 `L535` 读入，`L562–L566` 直接解析同一变量 |

**结论：PASS。** 这是脚本最强的信任根。

### 2.2 GNVS/PNVA/SANV 基址解析

| 检查 | 结果 | 证据 |
|---|---|---|
| 解析 `OperationRegion(GNVS, SystemMemory, base, len)` | **PASS** | `L562` `parse_opregion_const(aml, b"GNVS")`；实现 `L260–L276` |
| 解析 `Name(PNVB/PNVL/SANB/SANL, const)` | **PASS** | `L563–L566`；实现 `L279–L290` |
| 解析值优先，常量仅 fallback | **PASS（有 note）** | `L573–L578` 使用 `gnvs_parsed`/`pnvb` 等；fallback `L65–L70` |
| 解析值与已知常量不同时警告 | **PASS** | `L598–L615`；`gnvs_source`/`pnva_source`/`sanv_source` 写入 JSON（`L580–L590`） |
| GNVS/PNVA/SANV 整个区间在 `/proc/iomem` 的 ACPI NVS 内 | **PASS** | `L627–L639`；`check_nvs()` `L210–L220`；`covering_ranges()` `L194–L197` |
| 若不在 NVS / 有 System RAM overlap 则拒绝 | **PASS** | `L641–L644` 返回 2；`check_nvs` `L213–L218` |

**结论：PASS。** `check_nvs` 使用 `addr..addr+size-1` 全区间，不是只查起始地址；`System RAM` 直接拒绝；`/proc/iomem` 不可读时 `ranges=[]` 也会失败关闭。

**GNVS 偏移核对（独立）**：`GNVS_FIELDS` 的 `GFPS 0x465`、`GFPI 0x469`、`WBBR 0x46D`、`GBTK 0x471`、`GBTI 0x475`、`GPDI 0x479`、`GPLI 0x47D` 与 DSDT `Offset(0x465)` 起的字段（`DSDT.dsl:1749–1761`）一致；`SDS0 0x3FB`、`SDS1 0x3FC`、`SDS2 0x3FD`、`SDS3 0x3FE`、`SDS7 0x402`、`SDS8 0x403`、`SDS9 0x404`、`TPLT 0x406`、`TPLM 0x407`、`TPDT 0x40C`、`TPDM 0x40D`、`FPTT 0x412`、`FPTM 0x413`、`SDM9 0x437`、`USTP 0x43B` 与 `Offset(0x3FA)` 起的字段（`DSDT.dsl:1702–1748`）一致；`GNVS_WINDOW 0x3E0..0x4C0` 覆盖全部读取字段。**PASS。**

**Note（非阻断）：** 解析失败时用 fallback 常量。因为 DSDT hash 已验证，常量与这份 AML 绑定，安全；但建议在文本输出明确打印“fallback used”，而不只是 `gnvs_source`。`parse_opregion_const` 的 `space = aml[p]`（`L267`）没有先做 bounds check；`_aml_termarg_const` 的 `struct.unpack_from`（`L253/L256`）可能抛 `struct.error`，而调用方只捕 `(IndexError, ValueError)`（`L274/L288`）。合法 DSDT 下不会发生；属于健壮性，不是安全问题。

### 2.3 Pad MMIO 地址可信链（关键发现）

| 检查 | 结果 | 证据 |
|---|---|---|
| `PCHS==2` 才做 pad 读 | **PASS** | `L832` `elif pnva_ok and pchs == 2:` |
| `TARGET_PIN` 在 `GPCL[14]` pad_count 内 | **PASS** | `L835` `TARGET_PIN >= GPCL[TARGET_GROUP][1]` |
| `LPCB` 页对齐且在合理范围 | **PASS（弱）** | `L833` `0xE0000000 <= lpcb <= 0xFFFFFFFF` 且 `(lpcb & 0xFFF)==0` |
| 每个 pad 地址 `check_mmio(addr,4,ranges)` | **PASS（弱）** | `L857`；`check_mmio()` `L223–L234` |
| `check_mmio` 要求 `INT34C5/6` | **FAIL / PARTIAL** | `L230–L232` 优先 `INT34C`，但 `L233–L234` 在无 `INT34C` 时返回 `matches[0]`，任何非 RAM 范围都放行 |
| 无覆盖范围或在 System RAM 时 skip | **PASS** | `L225–L229` 返回 False；`L861` `all(...)` 失败则跳过 |
| 与 D 报告 L360–L363 的 fail-closed 承诺一致 | **FAIL（设计/实现不一致）** | D 报告说“若该窗口未列出或落在 System RAM，pad 段整体跳过”；代码 `L233–L234` 在无 `INT34C` 时仍接受 `matches[0]` |

**结论：PARTIAL / FAIL（pad 地址精确性）。** 在本机预期 boot 上，`/proc/iomem` 有 `INT34C5:00 [0xfd6a0000-0xfd6affff]`，`check_mmio` 会命中 `INT34C`，所以读的是正确窗口；但代码没有**强制**要求 `INT34C`，也没有验证 `GPI0._CRS` 的 `Memory32Fixed` 窗口。若 `PNVA` 读到的 `LPCB` 异常但落在另一个非 RAM 范围（例如 `0xFE000000` 的 MMIO），`check_mmio` 仍会放行并读取，可能得到无意义值，极端情况下触发读副作用或 SIGBUS。

**建议（非阻断，但应在把 pad 值当权威前修）：**

```python
# 只接受 GPIO 控制器窗口，而不是任意非 RAM 范围
for s, e, n in matches:
    if ("INT34C5" in n or "INT34C6" in n) and s <= addr and addr + 4 - 1 <= e:
        return True, f"{n} [{s:#x}-{e:#x}]"
return False, "REFUSE: no covering INT34C5/INT34C6 range"
```

同时把 `LPCB` 的检查从“范围 + 对齐”收紧为 `lpcb == 0xFD000000`（或与 `GPI0._CRS` 的 `CMH4` 比较）；这不影响只读安全，但让“精确 GPP_E_4”成立。

### 2.4 `PCHS==2` 与 GNVS decode

| 检查 | 结果 | 证据 |
|---|---|---|
| Pad 读硬性要求 `PCHS==2` | **PASS** | `L832` |
| GNVS `decode_desc` 在 `PCHS!=2` 时标记 `valid=False` | **PASS** | `L379–L382` |
| `decode_target` 只在 `valid` 时判 target | **FAIL（非阻断）** | `L403–L406` 只检查 `set`，没有检查 `valid` |
| 结果 | 在 `PCHS!=2` 时，`GFPS/GFPI/...` 仍可能被标成 `is_target=True`，并输出 `target-used-by:...` | 本机 `PCHS=2`，不影响；但这是逻辑缺口 |

**建议：** `decode_target` 加 `if not info.get("valid"): return False`。这样 `PCHS!=2` 时不会误报“target used by”。

---

## 3. 地址安全审计

### 3.1 精确地址（已按 DSDT 复算）

`LPCB` 预期 `0xFD000000`；GPP_E_4 = group 14 / pin 4。

| 寄存器 | 公式 | 预期地址 | 脚本行 |
|---|---|---:|---:|
| `PADCFG0` | `LPCB + 0x6A0000 + GPCL[14][2] + 4*0x10` = `LPCB+0x6A0AB0` | `0xFD6A0AB0` | `L839` |
| `PADCFG1` | `PADCFG0 + 4` | `0xFD6A0AB4` | `L840` |
| `GPE_STS` | `LPCB + 0x6A0000 + GPCL[14][5]` = `LPCB+0x6A014C` | `0xFD6A014C` | `L841` |
| `GPE_EN` | `GPE_STS + 0x20` | `0xFD6A016C` | `L842` |
| `HOSTSW_OWN` | `LPCB + 0x6A0000 + GPCL[14][3]` = `LPCB+0x6A00BC` | `0xFD6A00BC` | `L845` |
| `PAD_OWN` | `LPCB + 0x6A0000 + GPCL[14][4]` = `LPCB+0x6A0040` | `0xFD6A0040` | `L848` |

DSDT 交叉核对：
- `GADR(group,2) + pin*0x10` 用于 PADCFG0：`DSDT.dsl:17524`、`18172`（以及 `L18428` 等）。
- `GADR(group,3)` 用于 HOSTSW_OWN：`DSDT.dsl:18016`（`GHPO`）和 `18064`（`SHPO`）。
- `GADR(group,4)` 用于 PAD_OWN：`DSDT.dsl:18121`（`GGPO`）。
- `GADR(group,5)` 用于 GPE STS：`DSDT.dsl:18365`（`ISME`）；`+0x20` 是 `GENX`。
- `GPCL[14]` 行：`[0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140]`（脚本 `L97`；DSDT `L16818` 附近）。

**结论：精确地址公式 PASS。** 六个地址都在 `LPCB+0x6A0000` 的 64K GPIO 窗口内；`PADCFG0` 0x0AB0、`PADCFG1` 0x0AB4、GPE 0x14C/0x16C、HOSTSW 0xBC、PADOWN 0x40 均 4 字节对齐。

### 3.2 对齐、页交叉、范围

| 检查 | 结果 | 证据 / 说明 |
|---|---|---|
| 4 字节对齐 | **PASS（by construction）** | 六个地址都是 4 的倍数；脚本没有显式 `addr & 3` 断言，但常量/公式保证 |
| 页交叉 | **PASS** | `PhysReader.read()` `L331–L352`：`page=addr&~0xFFF`、`n=min(size,0x1000-off)`、循环；GNVS/PNVA/SANV 的 `check_nvs` 是全区间 |
| GNVS/PNVA/SANV 范围校验 | **PASS** | `check_nvs()` `L210–L220`；`covering_ranges()` `L194–L197`；`L627–L639` |
| Pad 4 字节范围校验 | **PASS（弱）** | `L857` `check_mmio(addr,4,ranges)`；但 `check_mmio` 的范围选择弱（§2.3） |
| 无盲扫 | **PASS** | GNVS whole scan `L775–L784` 只在已校验的 GNVS 内逐字节；没有 MMIO blind scan；pad 是固定六个地址 |
| `GNVS` 窗口边界 | **PASS** | `GNVS_WINDOW_START=0x3E0` `L72`；`END=0x4C0` `L73`；字段最大 `GPLI 0x47D+4=0x481`，在窗口内 |
| `GNVS` whole 边界 | **PASS** | `reader.read(gnvs_base, gnvs_len)` `L767`；`range(0,len-3)` `L778`；`u32` 不越界 |
| `PNVA`/`SANV` 读长 | **PASS** | `PNVA 0xA8` `L685` < `PNVA_LEN 0x2D8`；`SANV 0x1BC` `L702` = `SANV_LEN`；均先经 `check_nvs` |
| `PADCFG0`/`PADCFG1` 读长 | **PASS** | 各 4 字节；`PADCFG0` 在 16 字节 pad 块内；`PADCFG1` +4 |
| `HOSTSW/PADOWN` 读长 | **PASS** | 各 4 字节；`HOSTSW` bit4、`PADOWN` bit4/2-bit 解码 |

**结论：地址安全 PASS（有 §2.3 的 pad 范围校验弱点）。** 页面交叉由 reader 正确处理；没有发现越界读；没有盲扫 MMIO。

### 3.3 PADCFG 解码正确性

| 字段 | 脚本 | 正确性 |
|---|---|---|
| `padrstcfg` bits31:30 | `L425` | 正确 |
| `rxraw1` bit28 | `L426` | 正确 |
| `rxpadstsel` bit21 | `L427` | **错误**：应为 bit29（coreboot `PAD_CFG0_RXPADSTSEL_MASK = 1<<29`） |
| `rxevcfg` bits26:25 | `L428` | 正确 |
| `rxinv` bit23 | `L431` | 正确 |
| `gpioutioapic` bit20 | `L432` | 正确 |
| `gpioutsci` bit19 | `L433` | 正确 |
| `gpioutsmi` bit18 | `L434` | 正确 |
| `gpioutnmi` bit17 | `L435` | 正确 |
| `pmode` bits13:10 | `L436` | 正确 |
| `gpiorxdis` bit9 / `gpiotxdis` bit8 | `L437–L438` | 正确 |
| `gpiorxstate` bit1 / `gpiotxstate` bit0 | `L439–L440` | 正确 |
| `PADCFG1` `term_up` bit13 / `term` bits12:10 / `term_*` bits2:0 | `L444–L452` | 正确 |

**结论：`rxpadstsel` 解码错误是唯一发现的 PADCFG 字段错误，且不影响本报告关心的 `PMODE/RXEVCFG/RXINV/RX/TX/SCI`。** 但仍应修正，避免 JSON 里出现错误字段。

### 3.4 `plausible` 判定

`L868–L870`：

```python
plausible = not all(x == 0xFFFFFFFF for x in (cfg0, cfg1, sts, en, hostsw, padown))
```

- 只有**六个全为** `0xFFFFFFFF` 才 `plausible=False`。
- 若只有一个寄存器（例如 `PADCFG1`）为 `0xFFFFFFFF`，仍 `plausible=True`；可能把坏读当数据。
- 建议：`any(x == 0xFFFFFFFF for x in ...)` 或逐寄存器 `plausible`；至少把 `PADCFG0`/`GPE_STS` 单列。

**非阻断。**

---

## 4. 输出路径安全

| 检查 | 结果 | 证据 |
|---|---|---|
| 只写 `e3b.txt`/`e3b.json` | **PASS** | `L970–L980`；`txt = os.path.join(outdir,"e3b.txt")` `L973`；`js = ... "e3b.json"` `L974`；`open` `L976/L978` |
| 无 `--label` 写路径 | **PASS** | 无 `--label` 参数；固定文件名 |
| 无路径穿越 | **PASS（文件名固定）** | `os.path.join(outdir, "e3b.txt"/"e3b.json")`；`outdir` 是操作者输入，不是不可信 label |
| `os.makedirs(outdir)` | **PASS（预期）** | `L972`；创建输出目录 |
| `--outdir` 任意路径 | **PARTIAL / hardening** | `L462` 默认 `.`；若以 root 运行并传 `--outdir <ESP>/EFI`，会向 ESP 写两个结果文件。不是脚本遍历，但属于“EFI/磁盘写”的操作者风险 |
| 写失败处理 | **PARTIAL** | `L983–L984` 捕获 `OSError` 并打印，但调用方仍可能返回 0/2/3；证据可能丢失 |

**结论：PASS（按“只写 `<outdir>` 固定文件”定义）；建议：**
- 拒绝 `outdir` 位于 `<ESP>`、`/sys`、`/proc`、`/dev` 或块设备；或要求 `--outdir` 在一个普通目录下。
- `write_outputs()` 返回 bool/抛异常，让 `main` 在输出失败时返回非零（例如 2/3），避免“跑完但没证据”。

---

## 5. 特殊语义审计

| 检查 | 结果 | 证据 |
|---|---|---|
| 不写 `GPE_STS`（无 RW1C） | **PASS** | `L864` 只 `reader.u32(gpe_sts_addr)`；无写 |
| 不写 `GPE_EN` | **PASS** | `L865` 只读；无写 |
| 不写 `PADCFG0/1`、`HOSTSW_OWN`、`PAD_OWN` | **PASS** | `L862–L867` 全部 `reader.u32` |
| 不调用 `GEN0`/`CAGS`/AML 写 | **PASS** | 全文件无这些；只读 ACPI 表 |
| 不写 sysfs | **PASS** | `L924–L958` 只读 `status/hid/path` |
| 不写 PCI config/EC | **PASS** | 无 `setpci`/`/dev/port`/`ec_sys` |
| 不写 EFI/磁盘/reboot | **PASS** | 仅输出 `L976/L978`；无 reboot |

**结论：PASS。** 脚本不会改变 GPE 状态，也不会清 STS；它只读取。

---

## 6. 阻断性缺陷与非阻断修正

### 6.1 阻断性缺陷

**没有发现会让“只读运行”变得不安全的硬件写缺陷。** 脚本不写寄存器、sysfs、PCI、EFI、磁盘，也不重启。

但有两个 **“精确地址 fail-closed”** 级别的缺口，必须在把 pad 读数当权威前修：

1. **`check_mmio()` 不要求 `INT34C5/6`**（`L223–L234`，尤其 `L233–L234`）。它接受任意非 RAM 范围；`--read-pad` 时若 `LPCB` 异常，可能读别的 MMIO。本机预期 boot 有 `INT34C5:00`，所以实际会命中；但代码没有 fail closed。
2. **`decode_target()` 不检查 `valid`**（`L403–L406`）。`PCHS != 2` 时 `decode_desc` 已标 `valid=False`，但 `decode_target` 仍可能返回 True，导致 `target-used-by` 误报。本机 `PCHS=2`，不影响本次；但违反“PCHS==2 hard requirement for GPCL”的严格语义。

### 6.2 非阻断修正（按优先级）

| # | 修正 | 位置 | 原因 |
|---|---|---|---|
| C1 | `check_mmio` 要求 `INT34C5`/`INT34C6` 覆盖，或精确匹配 `GPI0._CRS` 的 `LPCB+0x6A0000` 64K 窗口 | `L223–L234`、`L857` | 让 pad 地址真正 fail closed；D 报告 `L360–L363` 的承诺 |
| C2 | `decode_target` 加 `if not info.get("valid"): return False` | `L403–L406` | 防止 `PCHS!=2` 时误报 |
| C3 | `rxpadstsel` 改为 bit29 | `L427` | 当前 bit21 是 `RXTENCFG` 位；会误导 JSON |
| C4 | `LPCB` 检查从范围收紧为 `0xFD000000` 或 `GPI0._CRS` | `L833` | 目前 `0xE0000000..0xFFFFFFFF` 太宽 |
| C5 | `plausible` 改为 `any` 或逐寄存器 | `L868–L870` | 单个 `0xFFFFFFFF` 目前不会触发警告 |
| C6 | `write_outputs` 返回失败并让 `main` 非零退出；限制 outdir | `L970–L984`、`L462` | 输出失败不应静默；避免写 EFI/磁盘 |
| C7 | `--plan-only` 明确它不验 `PCHS/LPCB`；或增加只读 PNVA 检查 | `L646–L650` | 目前 plan-only 只验 NVS，不验 pad 地址链 |
| C8 | `parse_opregion_const`/`_aml_termarg_const` 增加 bounds/`struct.error` 处理 | `L241–L290` | 合法 DSDT 不会触发；健壮性 |
| C9 | `read` 对 pad 用 `pread` 或捕获 SIGBUS | `L337–L345` | MMIO 无效页可能 SIGBUS；默认不跑 pad |
| C10 | `--read-pad` 前打印/记录 `INT34C` 资源名 | `L857` | 便于复核“读的是 GPIO 窗口” |

**说明：** C1–C5 不影响“只读安全”，但影响“结果可信”。C6 是输出完整性。C7 是使用说明。C8–C9 是健壮性。

---

## 7. 只读运行结论

| 运行方式 | 结论 | 理由 |
|---|---|---|
| `--plan-only` | **SAFE** | 不打开 `/dev/mem`；只读 DSDT/iomem/cmdline；写 `e3b.txt/json` |
| 默认（无 `--read-pad`） | **SAFE** | 只读 GNVS/PNVA/SANV，全部经 NVS 全区间校验；无 MMIO |
| `--read-pad`（本机预期 boot） | **SAFE，但结果待复核** | 六个地址精确、4 字节对齐、`check_mmio` 在本机会命中 `INT34C5:00`；无写；但 C1/C2 未修，不能把 pad 值当权威 |
| 任意写/`GEN0`/`CAGS`/RW1C | **不允许** | 脚本本身没有这些路径；本审计不授权任何写 |

**最终判定：**

- **硬件只读：PASS。**
- **地址可信链：PARTIAL / FAIL（pad exactness）。**
- **地址安全：PASS（有 C1/C4 caveat）。**
- **输出路径：PASS（有 C6 hardening）。**
- **特殊语义：PASS。**
- **是否可做一次只读 Linux 运行：YES。** 默认运行和 `--read-pad` 在本机预期 boot 上都不会写硬件；建议先跑默认/`--plan-only`，再决定是否 `--read-pad`；修 C1/C2 后再把 pad 结果当精确证据。

---

## 8. 关键行号索引

| 功能 | 行号 |
|---|---|
| `EXPECTED_DSDT_SHA256` | `L57–L60` |
| fallback bases | `L65–L70` |
| `GNVS_WINDOW_START/END` | `L72–L73` |
| `GPCL` | `L82–L101` |
| `GROUP_INFO` | `L105–L118` |
| `GNVS_FIELDS` | `L122–L140` |
| `TARGET_*` | `L142–L145` |
| `parse_iomem` | `L179–L191` |
| `covering_ranges` | `L194–L197` |
| `is_nvs_name` / `is_ram_name` | `L200–L207` |
| `check_nvs` | `L210–L220` |
| `check_mmio` | `L223–L234` |
| AML parsers | `L241–L290` |
| `PhysReader` | `L297–L353` |
| `os.open O_RDONLY` | `L309` |
| `mmap PROT_READ` | `L337–L340` |
| `os.pread` | `L343` |
| `decode_desc` | `L369–L400` |
| `decode_target` | `L403–L406` |
| `decode_padcfg0` | `L422–L441` |
| `rxpadstsel`（错误 bit21） | `L427` |
| `decode_padcfg1` | `L444–L452` |
| `--outdir` / `--plan-only` / `--read-pad` | `L462–L470` |
| DSDT hash/refuse | `L534–L560` |
| parse GNVS/PNVA/SANV | `L562–L578` |
| NVS checks/refuse | `L627–L644` |
| plan-only return | `L646–L650` |
| GNVS window read | `L662–L675` |
| PNVA read | `L684–L698` |
| SANV read | `L701–L710` |
| GNVS decode | `L713–L761` |
| GNVS whole scan | `L763–L791` |
| PINR pairs | `L793–L827` |
| pad gate/LPCB | `L829–L848` |
| pad `check_mmio` / reads | `L850–L867` |
| `plausible` | `L868–L870` |
| pad output | `L871–L914` |
| sysfs inventory | `L923–L958` |
| `reader.close` / outputs | `L960–L961` |
| exit codes | `L963–L967` |
| `write_outputs` | `L970–L984` |

---

## 9. 一句话

**脚本的硬件路径是干净的（O_RDONLY + PROT_READ，无任何写），默认运行和本机 `--read-pad` 都可安全地做一次只读采集；但 `check_mmio()` 对 pad 地址不是严格 fail-closed，`decode_target()` 未检查 `valid`，且 `rxpadstsel` 解码 bit 错误——修好这三处之前，pad 读数只能算“待复核数据”，不能当 GPP_E_4 地址/状态的权威证据。**
