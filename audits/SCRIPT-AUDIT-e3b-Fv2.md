# F — 复审：E3b GNVS/PADCFG probe（patched）

> 审计对象：`E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py`
> 新 SHA256：`97caf41efa2395f05ccd274127602209255fd0b0c8b60c6835d926e089cfef13`（已核对）
> 旧脚本 SHA256：`243a882b…a483a`；旧审计：`agents/F-e3b-script-audit.md`
> 方式：**未执行脚本**；仅静态审计、`ast.parse`、`grep`、DSDT 交叉核对。未打开 `/dev/mem`、未写任何寄存器/sysfs/EFI/磁盘设备（仅写本审计文件）、未重启。
> 结论前置：**四个补丁均正确落地；硬件只读仍为 PASS；`--read-pad` 现在可以在“预期 boot”上批准做一次只读运行。** 剩余问题都是非阻断的取数/输出 caveat，不是写安全阻断。

---

## 0. 总结论

| 项目 | 结论 | 说明 |
|---|---|---|
| 1. 硬件只读 | **PASS** | `O_RDONLY`、`PROT_READ`；无 `pwrite`/`os.write`/`ioctl`/`setpci`/`devmem` 写/`outb`/sysfs 写/EFI/磁盘设备写/reboot |
| 2.1 `check_mmio()` 要求 `INT34C5/6` | **PASS** | `L223–L234`；无 generic non-RAM fallback；`L231` 要求覆盖；`L233` 拒绝 |
| 2.2 `decode_target()` 检查 `valid` | **PASS** | `L402–L407`；`valid` 先于 `set` |
| 2.3 `rxpadstsel` bit29 + `pmode &0x7` | **PASS（有 note）** | `L428` bit29；`L437` 3-bit；TGL-LP 3-bit PMODE，符合 coreboot TGL 配置；不是回归 |
| 2.4 Pad gate `LPCB == 0xFD000000` | **PASS** | `L834–L835` 精确检查；`L836–L837` 的 range/alignment 变为冗余但无害 |
| 3. GNVS/default 回归 | **PASS** | `decode_target` 变更只影响 GNVS 判定，且更严格；`check_mmio`/LPCB/pmode/rxpadstsel 只影响 pad |
| 4. `--plan-only` | **PASS** | `L647–L651` 在 `PhysReader`（`L654`）之前 return；不打开 `/dev/mem`；但仍不读 PNVA/LPCB |
| 5. `--read-pad` | **APPROVED（只读）** | 预期 boot 上 `PCHS=2`、`LPCB=0xFD000000`、`/proc/iomem` 有 `INT34C5:00` 时，六个地址均通过 `INT34C` 检查；只读六个 4 字节 MMIO 寄存器 |
| 6. 新/残留 bug | **无新硬件写 bug** | 新代码无写路径；残留：`plausible` 仅全 6 个 all-ones、输出失败不改 exit code、`check_mmio` docstring 陈旧、range/alignment 死代码、parser bounds |

**`--read-pad` 是否批准做一次只读运行：**

> **YES — 批准（只读）。** 在预期 boot（DSDT `b97a49fa…b44c`、`PCHS==2`、`LPCB==0xFD000000`、`/proc/iomem` 的 `INT34C5:00 [0xFD6A0000–0xFD6AFFFF]` 覆盖）下，`--read-pad` 只读六个固定 4 字节寄存器，不写任何寄存器；如果任一 gate 失败，脚本会跳过 pad，不会强行读。  
> **但“批准运行”不等于“因果证明”**：它证明 pad 的寄存器状态，不证明清 g14p4 就能止住 0x6F；后者需要写实验（未授权）。

---

## 1. 硬件只读复审

| # | 检查 | 结果 | 证据（新行号） | 说明 |
|---|---|---|---|---|
| 1.1 | `/dev/mem` `O_RDONLY` | **PASS** | `L308` `os.open(path, os.O_RDONLY)` | 仅此一处打开 `/dev/mem` |
| 1.2 | mmap `PROT_READ` | **PASS** | `L336–L339` `mmap.MAP_SHARED, mmap.PROT_READ` | 无 `PROT_WRITE` |
| 1.3 | `pread` 只读回退 | **PASS** | `L342` `os.pread(self.fd, n, addr)` | 只读 |
| 1.4 | 无 `O_RDWR`/`O_WRONLY`/`O_CREAT` 用于设备 | **PASS** | `grep` 无命中；`L979/L981` 仅输出 `e3b.txt/json` | 结果文件不是设备 |
| 1.5 | 无 `pwrite`/`os.write`/`ioctl`/`fcntl` | **PASS** | 唯一 `write` 是 `L980/L983` 的 `f.write` | 无硬件写 |
| 1.6 | 无 `setpci`/`devmem` 写/`outb` | **PASS** | 全文件无这些调用 | 无 PCI/IO 写 |
| 1.7 | 无 sysfs 写 | **PASS** | `L927–L961` 只读 `status/hid/path` | 无 `echo > /sys` |
| 1.8 | 无 EFI/磁盘设备写/reboot | **PASS** | 只读 DSDT `L535`；输出 `L979/L981` 到 `--outdir` | 见 §5 outdir caveat |
| 1.9 | 无 `subprocess`/`os.system`/`ctypes` | **PASS** | 全文件无 | 无外部命令 |
| 1.10 | 无 `GEN0`/`CAGS`/RW1C/GPE 写 | **PASS** | `L865–L870` 只 `reader.u32(...)` | 只读 STS/EN/PADCFG/HOSTSW/PADOWN |
| 1.11 | `--plan-only` 不打开 `/dev/mem` | **PASS** | `L647–L651` 在 `L654` 之前 return | 只读 DSDT/iomem/cmdline |
| 1.12 | `--read-pad` 默认关闭 | **PASS** | `L470` `action="store_true"`；`L831` 判断 | 默认不碰 MMIO |

**结论：硬件只读 PASS。** 新补丁没有引入任何写路径。

---

## 2. 四个补丁逐项验证

### 2.1 `check_mmio()` 要求 `INT34C5/INT34C6`

新代码（`L223–L234`）：

```python
def check_mmio(addr, size, ranges):
    matches = covering_ranges(addr, size, ranges)
    if not matches:
        return False, "not listed in /proc/iomem; refusing MMIO read"
    if any(is_ram_name(n) for _, _, n in matches):
        return False, "REFUSE: System RAM overlay"
    for s, e, n in matches:
        if ("INT34C5" in n or "INT34C6" in n) and s <= addr and addr + size - 1 <= e:
            return True, f"{n} [{s:#x}-{e:#x}]"
    return False, "REFUSE: no covering INT34C5/INT34C6 range"
```

| 检查 | 结果 | 说明 |
|---|---|---|
| 无 generic non-RAM fallback | **PASS** | `L233` 明确 `return False`；没有 `matches[0]` |
| 要求覆盖且非 RAM | **PASS** | `L225–L229`；`L231` 再次检查 `s/end`（冗余但无害） |
| 要求 `INT34C5`/`INT34C6` 名字 | **PASS** | `L231` 子串；`/proc/iomem` 的 `INT34C5:00` 会命中 |
| 失败时 pad 整体跳过 | **PASS** | `L864` `if all(c["ok"] ...)`；任一 false 则跳过 |
| 在预期 boot 上是否命中 | **PASS（预期）** | E3 JSON 已见 `INT34C5:00 [0xfd6a0000-0xfd6affff]`；六个地址都在该窗口内 |

**结论：PASS。** 上一轮的 C1 已修复。唯一非阻断问题是 docstring `L224` 仍写“Require a non-RAM range”，与实现（要求 INT34C）不一致；只影响文档。

### 2.2 `decode_target()` 检查 `valid`

新代码（`L402–L407`）：

```python
def decode_target(info):
    if not info.get("valid"):
        return False
    if not info.get("set"):
        return False
    return info["group"] == TARGET_GROUP and info["pin"] == TARGET_PIN
```

| 检查 | 结果 | 说明 |
|---|---|---|
| `valid` 先于 `set` | **PASS** | `L403–L404` |
| `set` 后判 group/pin | **PASS** | `L405–L407` |
| `value=0`/`0xFFFFFFFF`（`set=False`） | **PASS** | `decode_desc` 返回无 `valid` 的 dict；`L403` 先返回 False |
| `PCHS != 2`（`valid=False`） | **PASS** | `decode_desc` `L379–L382` 标 `valid=False`；`decode_target` 不再误报 |
| 有效 descriptor | **PASS** | `valid=True`、`set=True`；group14/pin4 判 True |
| 对 default GNVS 结论的影响 | **PASS** | 有效字段结论不变；`PCHS!=2` 时从“可能误报”变为“正确拒绝” |

**结论：PASS。** 上一轮的 C2 已修复。

### 2.3 `rxpadstsel` bit29 + `pmode` 3-bit

新代码（`L423–L442`）：

```python
"rxraw1":       (v >> 28) & 0x1,
"rxpadstsel":   (v >> 29) & 0x1,
...
"pmode":        (v >> 10) & 0x7,
```

| 检查 | 结果 | 说明 |
|---|---|---|
| `rxpadstsel` 改为 bit29 | **PASS** | `L428`；coreboot `PAD_CFG0_RXPADSTSEL_MASK = 1 << 29` |
| `rxraw1` 仍 bit28 | **PASS** | `L427`；不是回归 |
| `pmode` 3-bit | **PASS（有 note）** | `L437` `&0x7`；TGL-LP PMODE 为 3 bits（bits 12:10） |
| `pmode` 与 Linux 4-bit mask 的差异 | **Note** | Linux `pinctrl-intel` 用 `GENMASK(13,10)` 4-bit 通用掩码；TGL-LP 有效模式 0–7，bit13 不是模式位。3-bit 对 TGL-LP 正确；若 EDS 说 4-bit，只会影响 mode 8–15，且 raw `PADCFG0` 仍在 JSON 中 |
| 与 `rxevcfg`/`rxinv`/`gpioutsci` 的位重叠 | **PASS** | `pmode` 12:10；`rxpadstsel` 29；`rxevcfg` 26:25；无重叠 |

**结论：PASS。** `rxpadstsel` 修正正确；`pmode` 3-bit 对 TGL-LP 正确，且不是安全回归。若后续要兼容 4-bit PMODE SoC，建议同时输出 `pmode_4bit = (v >> 10) & 0xF` 作为诊断，而不是替换 3-bit。

### 2.4 Pad gate `LPCB == 0xFD000000`

新代码（`L831–L839`）：

```python
elif pnva_ok and pchs == 2:
    if lpcb is None or lpcb != 0xFD000000:
        out(... "!= expected 0xFD000000")
    elif not (0xE0000000 <= lpcb <= 0xFFFFFFFF) or (lpcb & 0xFFF):
        out(... "implausible")
    elif TARGET_PIN >= GPCL[TARGET_GROUP][1]:
        out(... "outside GPCL pad count")
    else:
        ...
```

| 检查 | 结果 | 说明 |
|---|---|---|
| 精确 `LPCB == 0xFD000000` | **PASS** | `L834–L835`；不再接受任意 0xE0000000–0xFFFFFFFF |
| 仍保留 range/alignment | **PASS（冗余）** | `L836–L837` 在 exact 之后永远为真/无害；可删除但不必 |
| `PCHS==2` 硬门 | **PASS** | `L833` |
| pin 在 pad_count 内 | **PASS** | `L838–L839`；target 4 < 25 |
| 失败时 skip | **PASS** | 不会读 pad；`--read-pad` 最终 `padcfg=None` → exit 3（`L968–L969`） |
| 对预期 boot 的影响 | **PASS** | E3 `LPCB=0xFD000000`、`PCHS=2`；gate 通过 |

**结论：PASS。** 上一轮的 C4 已修复；gate 变严格是 fail-closed 的正确方向。

---

## 3. 回归分析

| 区域 | 是否受补丁影响 | 结论 |
|---|---|---|
| GNVS/PNVA/SANV 读取 | 否 | `check_mmio` 只用于 pad；`check_nvs` 不变；`L627–L645` 不变 |
| `decode_target()` | 是（更严格） | 有效字段结论不变；`PCHS!=2` 不再误报；无回归 |
| `check_mmio()` | 是（pad only） | 只影响 `--read-pad`；在预期 boot 上通过；失败时 skip |
| `LPCB` gate | 是（pad only） | 更严格；预期 boot 通过；异常时 skip |
| `pmode`/`rxpadstsel` | 是（pad JSON only） | 不影响 GNVS/default；不写硬件 |
| `--plan-only` | 否 | 仍不打开 `/dev/mem`；但仍不读 PNVA/LPCB |
| default GNVS | 否 | 仍只读 NVS；无 MMIO |
| `--read-pad` | 是 | 现在通过 INT34C + exact LPCB 双门；只读六个寄存器 |

**结论：无回归。** 补丁只收紧 pad 读取门禁/解码，不改变默认 GNVS 路径。

---

## 4. `--read-pad` 批准判定

### 4.1 预期 boot 的 gate 通过情况

| Gate | 预期值 | 来源 | 结果 |
|---|---|---|---|
| DSDT SHA256 | `b97a49fa…b44c` | E3 / handoff | PASS（脚本 `L534–L561`） |
| `PCHS` | `2` | E3 JSON | PASS（`L833`） |
| `LPCB` | `0xFD000000` | E3 JSON | PASS（`L834`） |
| `/proc/iomem` 覆盖 | `INT34C5:00 [0xFD6A0000–0xFD6AFFFF]` | E3 JSON `pads.PSW2.region` | PASS（`L860`） |
| `TARGET_PIN` | 4 < 25 | GPCL[14] | PASS（`L838`） |
| 六个地址在 INT34C 窗口 | `0xFD6A0AB0`/`0AB4`/`014C`/`016C`/`00BC`/`0040` | 公式/DSDT | PASS（`L842–L851`、`L860`） |

### 4.2 六个地址复核

| 寄存器 | 公式 | 预期地址 | 行号 |
|---|---|---:|---:|
| `PADCFG0` | `LPCB + 0x6A0000 + 0x0A70 + 4*0x10` | `0xFD6A0AB0` | `L842` |
| `PADCFG1` | `PADCFG0 + 4` | `0xFD6A0AB4` | `L843` |
| `GPE_STS` | `LPCB + 0x6A0000 + 0x014C` | `0xFD6A014C` | `L844` |
| `GPE_EN` | `GPE_STS + 0x20` | `0xFD6A016C` | `L845` |
| `HOSTSW_OWN` | `LPCB + 0x6A0000 + 0x00BC` | `0xFD6A00BC` | `L848` |
| `PAD_OWN` | `LPCB + 0x6A0000 + 0x0040` | `0xFD6A0040` | `L851` |

与 DSDT 交叉核对：
- `GADR(group,2) + pin*0x10`：`DSDT.dsl:17524`、`18172`、`18428`。
- `GADR(group,3)`：`18016`（`GHPO`）、`18064`（`SHPO`）。
- `GADR(group,4)`：`18121`（`GGPO`）。
- `GADR(group,5)`：`18365`（`ISME`）；`+0x20` 为 `GENX`。
- `GPCL[14] = [0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140]`。

**结论：地址精确，全部 4 字节对齐，全部在 0xFD6A0000 的 64K 窗口内。**

### 4.3 批准结论

**`--read-pad` 批准用于一次只读运行**，条件：

1. 运行于预期 boot：DSDT hash `b97a49fa…b44c`、`PCHS==2`、`LPCB==0xFD000000`。
2. `/proc/iomem` 有 `INT34C5:00`（或 `INT34C6`）覆盖 `0xFD6A0000–0xFD6AFFFF`。
3. 运行目录在普通文件系统；输出 `e3b.txt/json` 成功写入。
4. 读取后检查 `plausible` 与原始值；全 `0xFFFFFFFF` 或 `plausible=false` 视为不可用。
5. 只读；不据此做任何写/清 STS/清 GEN。

**不批准**：把它当作“清 g14p4 会止住 0x6F”的因果证明；这需要写实验，未授权。也不批准在非预期 DSDT/LPCB 上强行 `--read-pad`。

---

## 5. `--plan-only` / default GNVS 行为

| 模式 | 行为 | 结论 |
|---|---|---|
| `--plan-only` | `L647–L651` 在 `PhysReader` 之前 return；只读 DSDT/iomem/cmdline，写 `e3b.txt/json`；**不读 PNVA/PCHS/LPCB** | **PASS（不碰 `/dev/mem`）**；但不要把它当作 pad gate 预检；它没有 LPCB/PCHS 运行时值 |
| default（无 `--read-pad`） | 打开 `/dev/mem`，读 GNVS window/whole、PNVA、SANV；全部经 `check_nvs` 全区间；不读 pad；写结果 | **PASS**；只读 NVS，无 MMIO；可用于预检 PNVA/PCHS/LPCB 的实际值 |
| `--read-pad` | 在 default 基础上读六个 MMIO 寄存器；需 `PCHS==2`、`LPCB==0xFD000000`、INT34C 覆盖 | **APPROVED（只读）**；见 §4 |

**建议**：若要先确认 pad gate，运行 default（无 `--read-pad`），看打印的 `PNVA: PCHS=… LPCB=…`；再决定是否 `--read-pad`。`--plan-only` 只适合确认 DSDT/NVS 地址链。

---

## 6. 新/残留 bug 与非阻断 caveat

| # | 项目 | 级别 | 位置 | 说明 |
|---|---|---|---|---|
| N1 | `check_mmio` docstring 仍写“Require a non-RAM range” | **文档小 bug** | `L224` | 实现已要求 `INT34C`；更新注释即可 |
| N2 | `check_mmio` 的 `s <= addr`/`end <= e` 与 `covering_ranges` 重复 | **冗余** | `L231` | 无害；可简化 |
| N3 | exact LPCB 后的 range/alignment 分支不可达 | **死代码** | `L836–L837` | 无害；可删 |
| N4 | `plausible` 仅当六个全 `0xFFFFFFFF` 才 false | **PARTIAL** | `L871–L873` | 单个寄存器全 1 不会告警；建议 `any(...)` 或逐寄存器；`plausible=false` 仍会 exit 0（`L966–L970`），需人工核对 |
| N5 | `write_outputs` 失败不改变 exit code | **PARTIAL** | `L986–L987`；`L966–L970` | 输出失败可能仍返回 0；运行后确认 `e3b.txt/json` 存在 |
| N6 | `parse_opregion_const` 的 `space = aml[p]` 无 bounds；`struct.error` 未捕获 | **健壮性（旧）** | `L266`；`L253/L255`；`L273/L287` | DSDT hash 绑定；合法表不触发；非安全 |
| N7 | `PhysReader.read` mmap 可能 SIGBUS | **健壮性（旧）** | `L336–L344` | 现在 `check_mmio` 严格 INT34C + exact LPCB，风险大幅降低；默认不跑 pad |
| N8 | `--plan-only` 不读 PNVA/LPCB | **使用限制（旧）** | `L647–L651` | 不能预检 pad gate；用 default 预检 |
| N9 | `PAD_OWN` 2-bit vs 4-bit | **语义 caveat** | `L892–L894` | 本 DSDT 用 2-bit；`pad_own_4bit` 是 Linux 语义；判定用 2-bit |
| N10 | `pmode` 3-bit | **Note** | `L437` | 对 TGL-LP 正确；若 EDS 4-bit，仅 mode 8–15 的解码差异；raw 值仍在 |
| N11 | `--outdir` 任意路径 | **操作者 caveat** | `L463`；`L975–L981` | 若指向 EFI/磁盘，会写两个结果文件；用普通目录 |
| N12 | `plausible=false` 不使 `padcfg=None` | **PARTIAL** | `L871–L896`；`L968` | 全 1 时仍 `padcfg` 非 None，exit 0；需人工判为不可用 |

**没有新的硬件写 bug。** N1–N12 都不影响“只读运行安全”；N4/N5/N12 影响“结果权威性/证据完整性”，运行后需检查原始值/输出文件。

---

## 7. 行号索引（新脚本）

| 功能 | 行号 |
|---|---|
| `check_mmio` | `L223–L234` |
| `check_mmio` docstring | `L224` |
| `check_mmio` INT34C | `L230–L232` |
| `check_mmio` 拒绝 | `L233` |
| `PhysReader` | `L296–L353` |
| `os.open O_RDONLY` | `L308` |
| `mmap PROT_READ` | `L336–L339` |
| `os.pread` | `L342` |
| `decode_target` | `L402–L407` |
| `decode_padcfg0` | `L423–L442` |
| `rxpadstsel` bit29 | `L428` |
| `pmode` 3-bit | `L437` |
| DSDT hash/refuse | `L534–L561` |
| parse GNVS/PNVA/SANV | `L563–L579` |
| NVS checks/refuse | `L627–L645` |
| `--plan-only` return | `L647–L651` |
| GNVS window | `L662–L675` |
| PNVA | `L684–L698` |
| SANV | `L701–L710` |
| GNVS decode | `L713–L761` |
| GNVS whole scan | `L763–L791` |
| PINR | `L793–L827` |
| pad gate | `L831–L839` |
| exact LPCB | `L834–L835` |
| dead range/align | `L836–L837` |
| pad addresses | `L842–L851` |
| `check_mmio` six | `L853–L864` |
| pad reads | `L865–L870` |
| `plausible` | `L871–L873` |
| pad output | `L874–L917` |
| sysfs inventory | `L927–L961` |
| `reader.close` | `L963` |
| `write_outputs` | `L964` |
| exit codes | `L966–L970` |
| `write_outputs` body | `L973–L987` |
| output opens | `L979/L981` |

---

## 8. 最终判定

- **硬件只读：PASS。** `O_RDONLY`/`PROT_READ`；无写寄存器/sysfs/EFI/磁盘设备/reboot。
- **四个补丁：PASS。**
  - `check_mmio` 严格 `INT34C5/6`，无 generic fallback；
  - `decode_target` 先查 `valid`；
  - `rxpadstsel` bit29；`pmode` 3-bit（TGL-LP 正确）；
  - `LPCB == 0xFD000000` 精确门。
- **回归：PASS。** 默认 GNVS 路径未受负面影响；`decode_target` 更严格；pad 解码只影响 JSON。
- **`--read-pad`：APPROVED（只读）。** 在预期 boot 的 `PCHS=2`/`LPCB=0xFD000000`/`INT34C5:00` 覆盖下，六个固定地址均通过；只读六个 4 字节寄存器。若 gate 失败则跳过，不会强行读。
- **剩余非阻断 caveat：** `plausible` 仅全 6 个 all-ones、输出失败不改 exit、`PAD_OWN` 2-bit vs 4-bit、`pmode` 3-bit 说明、docstring/死代码、`--plan-only` 不预检 PNVA。
- **不批准：** 任何写/清 STS/清 GEN/`GEN0`/`CAGS`；也不把 `--read-pad` 当因果证明。

**一句话：补丁把上一轮的四个 address-trust/correctness 缺口都修好了；现在 `--read-pad` 可以做一次只读运行，但读完后仍要检查 `plausible`/原始值和输出文件，且不要把它当成“清 g14p4 能止住 0x6F”的证明。**
