# B2 — E3b 数据可靠性审计（第二轮）

> 审计对象：`E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py`
> SHA256：`97caf41efa2395f05ccd274127602209255fd0b0c8b60c6835d926e089cfef13`（本地复算，与 `raw-data/.../script-sha256.txt` 一致）
> 数据：`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/`
> 方式：**未执行任何硬件读/写**；只做本地只读文件审计、`shasum -a 256 -c`、离线 Python 复算、`grep`、DSDT/AML 交叉核对、上游源码/文档对照。
> 未打开 `/dev/mem`，未写寄存器/sysfs/EFI/磁盘，未重启。本文只写本文件。
> 证据级别沿用 brief：**L1** 直接观测（文件/寄存器/URL + 行号）；**L2** 多源高置信推断；**L3** 假设（给出证伪条件）；**L4** 已排除（给出测试）。
> 本文把“代码事实”和“硬件结论”分开标注：代码行号是 L1；由代码/数据推出的硬件事实按 L1/L2/L3/L4 判。

---

## 0. 结论摘要

1. **产物完整性通过**：12/12 SHA256 OK；`e3b-pad` 与 `e3b-gnvs` 的 GNVS window 逐字节相同；时间戳、地址、DSDT hash、PCHS/LPCB 全部自洽。L1。
2. **GNVS 数据可直接用**：`gnvs.window.hex` 保存了 224 字节原始数据；我用离线脚本重算了 `decode` 中全部 22 个字段（含 7 个 GPIO descriptor、7 个 presence flag、`USTP`），**逐项一致**；GNVS 偏移与 DSDT `Field (GNVS,...)` 完全一致。L1。
3. **脚本的 pad 读路径本身是干净的**：`O_RDONLY` + `PROT_READ` + 页对齐 mmap、失败回退 `pread`；地址链 `LPCB + 0x6A0000 + 0x0A70 + 4*0x10` 与 DSDT `GPCL[14]`、`GADR/GPMV/GGPO/ISME`、Linux `pinctrl-tigerlake` 全部对得上；六个地址都在 `INT34C5:00 [0xfd6a0000-0xfd6affff]` 内。L1/L2。
4. **`PADCFG0=0x00080102` 是一个“配置值”，不是 reset 值**：它精确等于 coreboot `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)` 的 DW0 配置（`0x00080100`）加上只读的 `RXSTATE=1`。字段为 `PMODE=0 (GPIO), TXDIS=1, RXDIS=0, RXEVCFG=level, RXINV=0, GPIROUTSCI=1, RX=1, TX=0`。L1 值 + L2 语义。
5. **`GPIROUTSCI=1` 是本轮最重要的数据点**：如果它成立，GPP_E_4 不是“被动 strap”，而是**固件配置的 SCI 输入**；配合 `GPE_STS` bit4=1、`GPE_EN` bit4=1、level、RX=1，构成“level SCI 持续断言”的完整链路。L2（状态）/ L3（与 0x6F 风暴的因果）。
6. **`PADCFG1` 的解码是错的**：脚本把 bits 13/12:10/2/1/0 当成 TERM 字段；TGL 的实际布局是 `IRQ[7:0] / IOSTERM[9:8] / PULL[13:10] / IOSSTATE[17:14] / TOL[25]`。`0x30` 的真实含义是 `IRQ=0x30, PULL=none, IOSTERM=same, IOSSTATE=0`，不是“term=0”。**不影响** ACPI 归属结论，但必须修正解码。
7. **`HOSTSW_OWN=0x2080` 与 `PAD_OWN=0` 不矛盾，但 brief 的措辞需要修正**：`HOSTSW_OWN` bit4=0 → ACPI 拥有；`PAD_OWN` pin4=0 → **host 域（不是 CSME）**，不是“ACPI 拥有”。两者合起来是“host 域 + ACPI 拥有”，仍然自洽。L2。
8. **“手工 `/dev/mem` 返回 0xFFFFFFFF、脚本返回有效值”最可能不是读方法差异**：对同一个有效、已上电的 MMIO 寄存器，mmap/pread/dd/devmem 读到的是同一个值；全 1 是“无设备响应”的典型返回。差异只能来自**地址算错、读的是 PCI config/错误 BAR、不同 boot/电源态、或工具把错误打印成 0xFF**。L2/L3。
9. **strict devmem 不是全 1 的原因**：Linux `read_mem()` 在 `page_is_allowed()` 失败时返回 `-EPERM`，`mmap_mem_prepare()` 在 `range_is_allowed()` 失败时返回 `-EPERM`；不会返回全 1。**L4**（本轮直接对照 elixir 源码确认，见 §4）。
10. **`plausible` 判定过弱**：只在六个寄存器**全部**为 `0xFFFFFFFF` 时 false（L871–L873）；单个寄存器全 1 不会告警；`plausible=false` 也不改变 exit code（L966–L970）。本数据六个值都不是全 1，所以不影响本次结论，但它是**检测缺口**，不是“数据为真”的证明。L1 代码事实。
11. **PNVA 读失败会被误报成“target-not-in-gnvs-pins”**：`decode_desc(..., package_ok=(pchs == 2))` 在 `pchs=None` 时把 descriptor 标成 `valid=False`，`decode_target` 返回 False，最终 `conclusion` 仍是“target-not-in-gnvs-pins”（L756–L762）。本次 PNVA 成功（`pchs=2`），不影响本次；但这是结论语义缺陷。L1 代码事实。
12. **数据可信度分层**：GNVS/地址链/DSDT 身份 **可直接用（L1）**；pad 六个值是**单 boot、单方法、单次读数（L2，可用于分析，不可作为写前置）**；SCI→0x6F 的因果、手工全 1 的成因、板级网络是 **L3**；strict devmem / 宽度端序 / 缓存 / 脚本伪造 / `0xFFFFFFFF` 作为合法 PADCFG0 是 **L4**。

---

## 1. 审计范围、方法、只读声明

### 1.1 审计对象

- `scripts/e3b_gnvs_probe.py` 全文 991 行；重点：
  - `PhysReader` L296–L362
  - `check_nvs` L210–L220
  - `check_mmio` L223–L233
  - `decode_desc` L368–L399、`decode_target` L402–L407
  - GNVS 偏移表 L122–L140
  - pad gate/地址/读取 L831–L896
  - `plausible` L871–L873
  - `write_outputs` L973–L987、退出码 L966–L970
- 数据：`e3b-pad/e3b.{json,txt}`、`e3b-gnvs/e3b.{json,txt}`、`e3b-plan/e3b.json`、`iomem.txt`、`int34c5-resources.txt`、`cmdline.txt`、`t3-full-stdout.log`、`SHA256SUMS.txt`。

### 1.2 本地实际执行的只读检查

```bash
# 1) 12/12 哈希
cd E3B-INVESTIGATION/raw-data/e3b-20261128-102154
shasum -a 256 -c SHA256SUMS.txt

# 2) 本地脚本哈希
shasum -a 256 E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py

# 3) 离线复算 GNVS window（不碰 /dev/mem）
python3 - <<'PY'
import json,struct
d=json.load(open('e3b-pad/e3b.json'))
w=bytes.fromhex(d['gnvs']['window']['hex'])
for name,e in d['decode'].items():
    rel=e['offset']-0x3E0
    v=w[rel] if e['width']==1 else struct.unpack_from('<H' if e['width']==2 else '<I',w,rel)[0]
    assert v==e['value'], (name,v,e['value'])
print("all decode fields match")
PY

# 4) AML 偏移/常量核对（DSDT.aml）
python3 - <<'PY'
import hashlib
aml=open('DSDT.aml','rb').read()
print(hashlib.sha256(aml).hexdigest())
for off in (8869,38660,38670,7813,7823):
    print(hex(off), aml[off:off+12].hex(' '))
PY
```

以上均只读；未打开 `/dev/mem`。`shasum -c` 结果：**12/12 OK**（`cmdline.txt`、`e3b-gnvs/e3b.json`、`e3b-gnvs/e3b.txt`、`e3b-pad/e3b.json`、`e3b-pad/e3b.txt`、`e3b-plan/e3b.json`、`e3b-plan/e3b.txt`、`int34c5-resources.txt`、`iomem.txt`、`lsblk.txt`、`script-sha256.txt`、`t3-full-stdout.log`）。

### 1.3 本轮未做的事

- 未执行 `e3b_gnvs_probe.py`；未读任何硬件寄存器；未执行 §6 的对照实验；未重启；未改任何 EFI/ACPI/BIOS/SSDT。
- 未重新跑 `e3b` 脚本；所有“值”来自既有 JSON/txt 和 DSDT/AML 的离线复算。

---

## 2. 产物完整性、时间戳、地址、值

### 2.1 文件与哈希

| 文件 | SHA256（`SHA256SUMS.txt`） | 内容 | 本地校验 |
|---|---|---|---|
| `cmdline.txt` | `e1bef83c…` | `iomem=relaxed` | OK |
| `e3b-plan/e3b.json` | `9bf29122…` | plan-only | OK |
| `e3b-plan/e3b.txt` | `a904b5ee…` | plan-only | OK |
| `e3b-gnvs/e3b.json` | `d3369901…` | default GNVS | OK |
| `e3b-gnvs/e3b.txt` | `0657a93a…` | default GNVS | OK |
| `e3b-pad/e3b.json` | `8701c562…` | `--read-pad` | OK |
| `e3b-pad/e3b.txt` | `065207b5…` | `--read-pad` | OK |
| `t3-full-stdout.log` | `64788e13…` | GNVS stdout + write 行 | OK |
| `iomem.txt` | `f1350869…` | `/proc/iomem` | OK |
| `int34c5-resources.txt` | `e6ae7c83…` | INT34C5 windows | OK |
| `lsblk.txt` | `ec22eb68…` | block devices | OK |
| `script-sha256.txt` | `b5f065e9…` | 脚本 hash | OK |

`t3-full-stdout.log` 与 `e3b-gnvs/e3b.txt` 的差异是前者多了两行 `wrote /root/gpe-results/...`；这是因为 `write_outputs()` 在写完 txt 之后才 `print("wrote ...")`（L984–L985），而 txt 的 `lines` 缓冲里没有这两行。**不是数据不一致**。L1。

### 2.2 时间戳与“同 boot”

| 运行 | `timestamp_utc` | 来源 |
|---|---|---|
| plan | `2026-11-28T10:18:43.730483+00:00` | `e3b-plan/e3b.json:3` |
| pad | `2026-11-28T10:21:00.455172+00:00` | `e3b-pad/e3b.json:3`；`e3b-pad/e3b.txt:3` |
| gnvs | `2026-11-28T10:23:03.105371+00:00` | `e3b-gnvs/e3b.json:3`；`e3b-gnvs/e3b.txt:3` |

三次运行的 `host.kernel` 都是 `6.18.60-1-lts`，`host.cmdline` 都是 `... iomem=relaxed`（`e3b-pad/e3b.json:5-7`），DSDT hash 都是 `b97a49fa…b44c`（`:18-23`），`PCHS=2`、`LPCB=0xFD000000`、`GEI=[2,3,5]`、`GED=[0,0,0]` 一致（`:95-106`）。`e3b-pad` 与 `e3b-gnvs` 的 `addresses`、`decode`、`gnvs.window`、`pinr_pairs` 完全相同；`iomem` 的唯一差异是 pad 运行多了 `checks.gpp_e_4`（`:39-70`），这是预期差异，不是矛盾。L1。

> **注意**：JSON 里没有 `boot_id`、`uptime`、`dmesg`，所以“同 boot”只能由 kernel/cmdline/DSDT/地址一致来推断（L2）。如果将来要严格证明同 boot，必须记录 `/proc/sys/kernel/random/boot_id`（见 §6）。

### 2.3 地址十进制 ↔ 十六进制复核

| JSON 字段 | 十进制 | 十六进制 | 公式/来源 | 结论 |
|---|---:|---:|---|---|
| `addresses.gnvs_base` | 1504628736 | `0x59AED000` | AML `OperationRegion` | ✔ |
| `addresses.gnvs_len` | 2749 | `0x0ABD` | AML | ✔ |
| `addresses.pnva_base` | 1504865048 | `0x59B26B18` | AML `Name (PNVB)` | ✔ |
| `addresses.pnva_len` | 728 | `0x02D8` | AML `Name (PNVL)` | ✔ |
| `addresses.sanv_base` | 1504862360 | `0x59B26098` | AML `Name (SANB)` | ✔ |
| `addresses.sanv_len` | 444 | `0x01BC` | AML `Name (SANL)` | ✔ |
| `addresses.lpcb` | 4244635648 | `0xFD000000` | PNVA `LPCB` | ✔ |
| `gnvs.window.start` | 1504629728 | `0x59AED3E0` | `gnvs_base+0x3E0` | ✔ |
| `gnvs.window.len` | 224 | `0xE0` | `0x4C0-0x3E0` | ✔ |
| `padcfg.addr_padcfg0` | 4251585200 | `0xFD6A0AB0` | `LPCB+0x6A0000+0x0A70+4*0x10` | ✔ |
| `padcfg.addr_padcfg1` | 4251585204 | `0xFD6A0AB4` | `+4` | ✔ |
| `padcfg.addr_gpe_sts` | 4251582796 | `0xFD6A014C` | `LPCB+0x6A0000+0x14C` | ✔ |
| `padcfg.addr_gpe_en` | 4251582828 | `0xFD6A016C` | `STS+0x20` | ✔ |
| `padcfg.addr_hostsw_own` | 4251582652 | `0xFD6A00BC` | `LPCB+0x6A0000+0xBC` | ✔ |
| `padcfg.addr_pad_own` | 4251582528 | `0xFD6A0040` | `LPCB+0x6A0000+0x40` | ✔ |

对应 JSON 行号：`e3b-pad/e3b.json:81-108`（addresses）、`:118-123`（window/osys）、`:340-381`（padcfg）。全部对得上。L1。

### 2.4 GNVS window 的逐字段复算

`gnvs.window.hex` 长度 448 个 hex 字符 = **224 字节**；我按 `window.start=0x59AED3E0` 为基准，逐字段重算 `decode`：

| 字段 | offset | width | JSON 值 | 复算 | 结果 |
|---|---:|---:|---:|---:|---|
| SDS0 | 0x3FB | 1 | 0x01 | 0x01 | ✔ |
| SDS1 | 0x3FC | 1 | 0x02 | 0x02 | ✔ |
| SDS2 | 0x3FD | 1 | 0x00 | 0x00 | ✔ |
| SDS3 | 0x3FE | 1 | 0x00 | 0x00 | ✔ |
| SDS7 | 0x402 | 1 | 0x01 | 0x01 | ✔ |
| SDS8 | 0x403 | 1 | 0x00 | 0x00 | ✔ |
| SDS9 | 0x404 | 1 | 0x01 | 0x01 | ✔ |
| TPLT | 0x406 | 1 | 0x00 | 0x00 | ✔ |
| TPLM | 0x407 | 1 | 0x01 | 0x01 | ✔ |
| TPDT | 0x40C | 1 | 0x01 | 0x01 | ✔ |
| TPDM | 0x40D | 1 | 0x01 | 0x01 | ✔ |
| FPTT | 0x412 | 1 | 0x00 | 0x00 | ✔ |
| FPTM | 0x413 | 1 | 0x01 | 0x01 | ✔ |
| SDM9 | 0x437 | 1 | 0x00 | 0x00 | ✔ |
| USTP | 0x43B | 1 | 0x00 | 0x00 | ✔ |
| GFPS | 0x465 | 4 | 0x00000000 | 0x00000000 | ✔ |
| GFPI | 0x469 | 4 | 0x090E0003 | 0x090E0003 | ✔ |
| WBBR | 0x46D | 4 | 0x090B000A | 0x090B000A | ✔ |
| GBTK | 0x471 | 4 | 0x09000004 | 0x09000004 | ✔ |
| GBTI | 0x475 | 4 | 0x00000000 | 0x00000000 | ✔ |
| GPDI | 0x479 | 4 | 0x09000014 | 0x09000014 | ✔ |
| GPLI | 0x47D | 4 | 0x090E0011 | 0x090E0011 | ✔ |

另外，window 内 `0x499..0x4A0` 的 `C0P0..C0G3` 复算为 `0,0,0,0`，与 JSON `pinr_pairs` 的 C0 四项一致（`e3b-pad/e3b.json:397-421`）。window 内按 `(v & 0x00FFFFFF)==0x000E0004` 扫描同样 0 hit。L1。

> **不能从 artifact 复算的部分**：`gnvs.whole_len=2749`、`gnvs.osys=0x07DF`、`target_scan`（全 GNVS 扫描）、`pinr_pairs`（0x499/0x78B 之后的大部分）——JSON 只保存了 224 字节 window，没有保存 whole region。它们是**脚本输出（L1 artifact）**，但若要独立复核，必须重读 whole region（见 §7）。L2。

### 2.5 DSDT/AML 偏移复核

| 对象 | DSDT.dsl 行 | AML 偏移 | AML 字节 | 结论 |
|---|---|---:|---|---|
| `OperationRegion (GNVS, SystemMemory, 0x59AED000, 0x0ABD)` | 668 | `0x22A5` | `5b 80 47 4e 56 53 00 0c 00 d0 ae 59 0b bd 0a` | ✔ |
| `Name (PNVB, 0x59B26B18)` | 9462 | `0x9704` | `08 50 4e 56 42 0c 18 6b b2 59` | ✔ |
| `Name (PNVL, 0x02D8)` | 9463 | `0x970E` | `08 50 4e 56 4c 0b d8 02` | ✔ |
| `Name (SANB, 0x59B26098)` | 459 | `0x1E85` | `08 53 41 4e 42 0c 98 60 b2 59` | ✔ |
| `Name (SANL, 0x01BC)` | 460 | `0x1E8F` | `08 53 41 4e 4c 0b bc 01` | ✔ |

`DSDT.aml` SHA256 = `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`，与脚本 `EXPECTED_DSDT_SHA256`（L57–L60）和 JSON `dsdt.sha256`（`e3b-pad/e3b.json:20`）一致。L1。

GNVS 字段偏移也与 DSDT `Field (GNVS,...)` 一致：
- `Offset (0x3FA)` → `APPE` 0x3FA、`SDS0` 0x3FB … `SDS9` 0x404（L1008–L1019）；
- `Offset (0x465)` → `GFPS` 0x465、`GFPI` 0x469、`WBBR` 0x46D、`GBTK` 0x471、`GBTI` 0x475、`GPDI` 0x479、`GPLI` 0x47D（L1054–L1061）；
- `SDM9` 0x437、`USTP` 0x43B（L1049/L1053）。
脚本 L122–L140 的表全部正确。L1。

PNVA 字段偏移也正确：`PCHS` 0x00、`DSPM` 0x98、`LPCB` 0x9C、`GEI0..2` 0xA0..0xA2、`GED0..2` 0xA3..0xA5（DSDT `Field (PNVA,...)`，L9464 起）。脚本 L687–L690 正确。SANV `CPRT` 0x18C、`HGMD` 0x88（DSDT L640/L517）也正确；脚本 L703–L707 正确。L1。

---

## 3. 代码逐段审计

### 3.1 `PhysReader`（L296–L362）

```python
296  class PhysReader:
299      def __init__(self, path="/dev/mem", enabled=True):
308          self.fd = os.open(path, os.O_RDONLY)
326      def read(self, addr, size):
331          page = addr & ~0xFFF
332          off = addr - page
333          n = min(size, 0x1000 - off)
336          self.pages[page] = mmap.mmap(
337              self.fd, 0x1000, mmap.MAP_SHARED,
338              mmap.PROT_READ, offset=page,
339          )
342          data = os.pread(self.fd, n, addr)
349          out.extend(self.pages[page][off:off + n])
```

**正确性**：

- `O_RDONLY`（L308）+ `PROT_READ`（L338）+ `MAP_SHARED`（L337），没有 `PROT_WRITE`/`O_RDWR`。L1。
- 页对齐：`page = addr & ~0xFFF`、`off = addr - page`、`mmap(..., offset=page)`，`off` 只用于切片；正确。L1。
- 跨页：`n = min(size, 0x1000 - off)`，循环推进 `addr/size`；正确。L1。
- mmap 失败回退 `os.pread(fd, n, addr)`（L342），检查 `len(data) != n` 后抛错；正确。L1。
- 缓存按 page 键；同一页的多个寄存器复用同一映射；正确。L1。

**风险/缺口**：

1. **不记录读方法**：JSON 没有 `mmap` vs `pread` 字段。`errors: []` 只能说明“没有异常”，不能说明 mmap 成功。本次所有读都在单页内，**多页路径和 pread 回退都未被数据触发**。这是 provenance 缺口，不是数据错误。L1。
2. **`mmap` 的 `SIGBUS`/`OverflowError` 未捕获**：`except (OSError, ValueError)`（L340）不覆盖 `SIGBUS`；32 位 Python 的 `OverflowError` 也不覆盖。目标地址 `0xFD6A0000` 在 64 位下没问题；本机 `x86_64`，不触发。F-v2 N7 已提。L1。
3. **`close()` 吞异常**（L312–L324）：不影响数据，只影响资源释放。L1。
4. **`mmap` 映射的是物理页，不保证寄存器“已上电”**：如果设备在 D3/未响应，映射仍成功，读回全 1。这不是 `PhysReader` 的 bug，而是“全 1 解释”的关键（见 §4）。L2。
5. **`pread` 回退读的是 `n` 字节（页内剩余），不是整个 `size`**：循环会继续，正确；但若 `pread` 只返回部分（例如跨 hole），`len(data) != n` 会抛错，不会静默补 0。L1。

**结论**：`PhysReader` 没有“伪有效数据”的代码路径；它读什么地址就返回什么。L1。

### 3.2 `check_mmio`（L223–L233）

```python
223  def check_mmio(addr, size, ranges):
225      matches = covering_ranges(addr, size, ranges)
227      if not matches:
228          return False, "not listed in /proc/iomem; refusing MMIO read"
229      if any(is_ram_name(n) for _, _, n in matches):
230          return False, "REFUSE: System RAM overlay"
231      for s, e, n in matches:
232          if ("INT34C5" in n or "INT34C6" in n) and s <= addr and addr + size - 1 <= e:
233              return True, f"{n} [{s:#x}-{e:#x}]"
234      return False, "REFUSE: no covering INT34C5/INT34C6 range"
```

- 六个 pad 地址都落在 `fd6a0000-fd6affff : INT34C5:00`，`check_mmio` 全部返回 `ok:true`（`e3b-pad/e3b.json:39-70`）。L1。
- 拒绝 System RAM overlay（L229）；对本次 NVS/MMIO 都正确。L1。
- **docstring 仍写“Require a non-RAM /proc/iomem range”**（L224），与实现（要求 INT34C5/6）不一致；F-v2 N1。L1。
- **不校验 `GPI0._CRS` 的具体窗口**：只按 iomem 名字放行。对本次 `INT34C5:00` 足够；但如果 DSDT 的 community 映射不同、而地址恰好落在另一个 INT34C5 窗口，仍会放行。脚本的地址由 `GPCL` + `LPCB` 硬编码，DSDT hash 已绑定，风险低。L2。
- `s <= addr`/`addr+size-1 <= e` 与 `covering_ranges` 重复；无害。L1。

**结论**：对本次六个地址，`check_mmio` 是充分的；它不是“寄存器语义正确”的证明，只是“地址在 GPIO 资源内”的证明。L2。

### 3.3 `check_nvs`（L210–L220）

- `covering_ranges` 要求整个 `[addr, addr+size-1]` 被一个 `/proc/iomem` 范围覆盖；`any(is_ram_name)` 拒绝 RAM；`is_nvs_name` 要求名字含 “acpi” + (“non-volatile”/“nvs”) 或 “acpi nvs”。L1。
- 本次 GNVS/PNVA/SANV 都被 `ACPI Non-volatile Storage [0x59aaf000-0x59b6afff]` 覆盖（`e3b-pad/e3b.json:27-38`），没有 RAM overlay。L1。
- `nvs_ranges` 保存了完整 NVS 范围（`:72-78`），可用于复核。L1。
- 如果 `/proc/iomem` 有重叠范围且其中一个是 RAM，`check_nvs` 会拒绝；这是 fail-closed 的正确方向。L1。

**结论**：GNVS/PNVA/SANV 的地址合法性是 L1；读数本身是 `/dev/mem` 只读。L1。

### 3.4 AML 解析（L240–L289、L563–L579）

- `_aml_termarg_const` 支持 `0x00/0x01/0x0A/0x0B/0x0C/0x0E`（L244–L255）；本 DSDT 的 `GNVS` 用 `0x0C` + `0x0B`，`PNVB/SANB` 用 `0x0C`，`PNVL/SANL` 用 `0x0B`；全部覆盖。L1。
- `parse_opregion_const` 找 `0x5B 0x80 + name`（L261），检查 `SystemMemory`（L268），解析 base/len（L271–L272）；对 `GNVS` 在 AML `0x22A5` 处命中，base/len 正确。L1。
- `parse_name_const` 找 `0x08 + name`（L280），解析 termarg；对 `PNVB/PNVL/SANB/SANL` 命中正确。L1。
- **bounds**：`space = aml[p]`（L266）没有 bounds 检查；`struct.error` 未捕获（L253/L255）。DSDT hash 绑定，合法表不触发；这是健壮性缺口，不是数据错误。F-v2 N6。L1。
- **`parse_name_const` 取第一个匹配**：如果同名 `Name` 在别处出现，可能取错；本 DSDT 的 `PNVB` 在 0x9704、`SANB` 在 0x1E85，都是唯一/首个正确位置；`matches_known_constants` 全是 true（`e3b-pad/e3b.json:90-94`）。L1。
- **parsed 值与 known 常量不一致时只 WARNING，不拒绝**（L612–L616）：如果 parser 取到错误但仍在 NVS 内的地址，可能会读错。DSDT hash 绑定 + NVS 检查降低了风险；建议改为“不一致则 refuse”，或至少要求 parsed 值同时通过 `check_nvs` 且与 known 常量一致。L2。

**结论**：本次 AML 解析的五个偏移/值全部正确；脚本的地址链不是“猜的”。L1。

### 3.5 `decode_desc` / `decode_target`（L368–L407）

- `decode_desc` 把 `0`/`0xFFFFFFFF` 都当成 `set=False`（L371–L373）；对 target 判定是 fail-safe（不会误报），但会把“被擦除/损坏的 descriptor”标成“unset”，而不是“invalid”。L1。
- `tag=(v>>24)&0xFF`、`group=(v>>16)&0xFF`、`pin=v&0xFFFF`（L374–L376）；与 DSDT 的 `GGRP/GNMB`（L10420/L10426）一致。L1。
- `package_ok=(pchs==2)`；`group >= len(GPCL)` 拒绝；`row[6] != 0xFFFF` 才算 `acpi_gpio`；`GROUP_INFO` 给 Linux pin。L1。
- `decode_target` 先查 `valid` 再查 `set`（L403–L405），修复了上一轮“PCHS!=2 误报”的问题。L1。
- **GPCL 表包含非 LP 组**：`GPCL[16]/[17]` 在 `0x6B0000`，`GPCL[5]` 在 `0x6C0000`，但 LP 的 `GPI0._CRS`（`RBFL` 分支，DSDT L22288–L22295）只声明 `0x6E/0x6D/0x6A/0x69` 四个窗口；`0x6B/0x6C` 不在 `_CRS` 内。`decode_desc` 对这些组仍会 `valid=True`（如果 GNVS descriptor 用 group 16/17），并算出 `community=0x6B0000`，但该地址不在 `_CRS`。本次没有 descriptor 用 group 16/17；不影响结论，但这是一个**数据模型缺口**。L1/L2。
- **PNVA 读失败误报**：`pchs=None` → `package_ok=False` → 所有 descriptor `valid=False` → `decode_target` False → `conclusion="target-not-in-gnvs-pins"`（L756–L762）。本次 `pchs=2`，不影响；但结论语义应区分“未使用”与“无法验证”。L1。

**结论**：本次七个 descriptor 的解码正确；`decode_target` 的 target 判定正确；GPCL 的非 LP 组和 PNVA 失败语义是 minor 缺口。L1/L2。

### 3.6 GNVS 偏移表（L122–L140）

已逐项与 DSDT `Field (GNVS,...)` 对齐（§2.5）；全部正确。`GFPS` 0x465、`GFPI` 0x469、`WBBR` 0x46D、`GBTK` 0x471、`GBTI` 0x475、`GPDI` 0x479、`GPLI` 0x47D。L1。

### 3.7 pad 地址链（L842–L851）

```python
842  padcfg0_addr = lpcb + 0x6A0000 + 0x0A70 + TARGET_PIN * 0x10
843  padcfg1_addr = padcfg0_addr + 4
844  gpe_sts_addr = lpcb + 0x6A0000 + 0x014C
845  gpe_en_addr = gpe_sts_addr + 0x20
848  hostsw_addr = lpcb + 0x6A0000 + 0xBC
851  padown_addr = lpcb + 0x6A0000 + 0x40
```

**DSDT 交叉核对**：

- `GPCL[14] = [0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140]`（`DSDT.dsl:10097-10106`；`0x0A70` L10101、`0xBC` L10102、`0x40` L10103、`0x014C` L10104、`0x0140` L10105）。
- `PADCFG0 = GADR(g,0x02) + pin*0x10`：`GADR` = `LPCB + community + row[2]`（`GADR` L10401–L10406；`GPMV/SPMV/GPC0` 的 `Multiply(Local1,0x10)` 见 DSDT L10640 附近）。→ `0xFD6A0AB0`。L1。
- `GPE_STS = GADR(g,0x05) + (pin>>5)*4`；`ISME` 用 `STSX` + `Offset(0x20)` + `GENX`（`DSDT.dsl:10820-10847`）。pin=4 → dword 0、bit4；`0xFD6A014C`/`0xFD6A016C`。L1。
- `HOSTSW_OWN = GADR(g,0x03) + (pin>>5)*4`，bit `pin&0x1F`（`SHPO` L10705–L10729；`GHPO` L10690）。pin=4 → `0xFD6A00BC` bit4。L1。
- `PAD_OWN = GADR(g,0x04) + (pin>>3)*4`，shift `(pin&7)*4`（`GGPO` L10732–L10746）。pin=4 → `0xFD6A0040` shift 16（2-bit 读法）。L1。
- **Linux 侧**：`TGL_LP_PAD_OWN=0x020`、`TGL_LP_HOSTSW_OWN=0x0B0`、`TGL_LP_GPI_IS=0x100`、`TGL_LP_GPI_IE=0x120`（`pinctrl-tigerlake.c`）；`intel_pad_acpi_mode()` 用 `hostown_offset + padgrp->reg_num*4`，GPP_E 的 `reg_num=3` → `0xB0+12=0xBC`；`intel_pad_owned_by_host()` 用 `padgrp->padown_num*4 + (padno_in_group>>3)*4`，GPP_E 的 `padown_num=3+4+1=8` → `0x20+32=0x40`；与 DSDT 完全一致。L2。
- **PADBAR/stride**：Linux `intel_pinctrl_probe()` 读 `REVID`；`revision >= 0x092` 时置 `PINCTRL_FEATURE_DEBOUNCE`，`intel_get_padcfg()` 的 `nregs=4` → pad stride `0x10`；否则 `nregs=2` → stride `0x8`。TGL-LP 的 `REVID` 预期 ≥ `0x092`，与 DSDT/EDK2 的 `S_PADCFG=0x10` 一致；`0xAB0` 正确。**但**这一点应在现场用 `REVID` 复核（见 §6），因为如果 revision < 0x092，脚本的 `0xAB0` 会变成 `0xA90`。L2/L3。

**结论**：地址链是本次数据最可靠的部分；六个地址全部 4 字节对齐、全部在 `INT34C5:00` 的 64 KiB 窗口内。L2。

### 3.8 `decode_padcfg0`（L423–L442）

| 位 | 字段 | 脚本行 | 值 | 语义 | 来源 |
|---:|---|---:|---:|---|---|
| 31:30 | `padrstcfg` | L426 | 0 | PWROK/RSMRST 类（社区相关） | Linux/coreboot/EDK2 |
| 29 | `rxpadstsel` | L428 | 0 | RX pad status select | coreboot/Zephyr |
| 28 | `rxraw1` | L427 | 0 | RX raw override | Linux/coreboot |
| 27 | （未解码） | — | 0 | NAFVWE/保留 | coreboot mask |
| 26:25 | `rxevcfg` | L429–L431 | 0 | level | Linux/coreboot/EDK2 |
| 24 | `pregfrxsel`（未解码） | — | 0 | pre-glitch filter | Linux |
| 23 | `rxinv` | L432 | 0 | 不反相（active high） | Linux/coreboot/EDK2 |
| 22:21 | `rxtencfg`（未解码） | — | 0 | RX/TX enable cfg | coreboot |
| 20 | `gpioutioapic` | L433 | 0 | 不路由 IOAPIC | Linux/coreboot/EDK2 |
| 19 | `gpioutsci` | L434 | **1** | **路由 SCI** | Linux/coreboot/EDK2 |
| 18 | `gpioutsmi` | L435 | 0 | 不路由 SMI | Linux/coreboot/EDK2 |
| 17 | `gpioutnmi` | L436 | 0 | 不路由 NMI | Linux/coreboot/EDK2 |
| 13:10 | `pmode` | L437 | 0 | GPIO（非 native） | EDK2 3-bit / Linux 4-bit |
| 9 | `gpiorxdis` | L438 | 0 | RX 使能 | Linux/coreboot |
| 8 | `gpiotxdis` | L439 | 1 | TX 关闭（输入） | Linux/coreboot |
| 1 | `gpiorxstate` | L440 | 1 | 输入高 | Linux/coreboot |
| 0 | `gpiotxstate` | L441 | 0 | TX 未驱动 | Linux/coreboot |

- **PMODE 宽度**：EDK2 Tigerlake `B_GPIO_PCR_PAD_MODE = BIT12|BIT11|BIT10`（3 bits），Linux `PADCFG0_PMODE_MASK = GENMASK(13,10)`（4 bits）。对 `0x00080102`，两种解释都是 0；不影响本次。建议同时输出 `pmode3=(v>>10)&7` 和 `pmode4=(v>>10)&0xF`。L2。
- **`0x00080102` 的配置部分**是 `0x00080100`：`PAD_FUNC(GPIO)=0`、`PAD_RESET(PWROK)=0`、`PAD_BUF(TX_DISABLE)=0x100`、`PAD_IRQ_CFG(SCI,LEVEL,NONE)=0x80000`、`PAD_PULL(NONE)=0`、`PAD_IOSSTATE(TxDRxE)=0`；加上只读 `RXSTATE=0x2`（输入高）。这与 coreboot `PAD_CFG_GPI_SCI(pad, NONE, PWROK, LEVEL, NONE)` 的展开**逐位一致**。L2。
- **`RX=1` 的有效性**：`RXDIS=0`，所以 bit1 是有效输入采样；但**单次采样**不能证明“持续高”。`TX=0` 在 `TXDIS=1` 时不是驱动值。脚本打印 `TX=0` 没有限定，容易误读。L2。
- **`PADRSTCFG=0`**：不是“全局 reset 值”；它是“power-good/RSMRST 类”的 pad reset 配置，具体名取决于社区 reset map（EDK2 说 0=POW_GOOD；coreboot JSL 的 COM1+ 用 0=RSMRST）。无论哪种，都是“电源/恢复复位”，不是 PLTRST；对一个固件 SCI 输入是合理的。L2。
- **`0x00080102` 不是 reset 值**：SCI 路由位是固件有意设置的；全局 reset 不会给某个 pad 单独置 SCI。L2。

### 3.9 `decode_padcfg1`（L445–L453）——**错误**

```python
445  def decode_padcfg1(v):
446      return {
447          "raw": v,
448          "term_up": (v >> 13) & 0x1,
449          "term": (v >> 10) & 0x7,
450          "term_20k": (v >> 2) & 0x1,
451          "term_5k": (v >> 1) & 0x1,
452          "term_1k": v & 0x1,
453      }
```

TGL 的实际 `PADCFG1` 布局（coreboot `intelblocks/gpio_defs.h`）：

| 位 | 字段 | 掩码 |
|---:|---|---|
| 7:0 | `IRQ`/`INTSEL` | `PAD_CFG1_IRQ_MASK (0xff<<0)`；EDK2 `B_GPIO_PCR_INTSEL 0x7F` |
| 9:8 | `IOSTERM` | `PAD_CFG1_IOSTERM_MASK (0x3<<8)` |
| 13:10 | `PULL` | `PAD_CFG1_PULL_MASK (0xf<<10)` |
| 17:14 | `IOSSTATE` | `PAD_CFG1_IOSSTATE_MASK (0xf<<14)` |
| 25 | `TOL` | `PAD_CFG1_TOL_MASK (1<<25)` |

`0x00000030` 的正确解码：

```text
IRQ/INTSEL = 0x30 (48)
IOSTERM    = 0 (same)
PULL       = 0 (none)
IOSSTATE   = 0 (TxLASTRxE)
TOL        = 0 (3.3 V / default)
```

脚本的 `term_up=0, term=0, term_20k=0, term_5k=0, term_1k=0` 是**错误字段**；虽然数值 0 与 `PULL=0` 巧合一致，但 `PADCFG1` 的 “term” 不是脚本说的那些位。**影响**：
- 不能据此说“termination=0”是脚本正确解码；正确的说法是 `PULL=none`（coreboot 语义），`IRQ=0x30` 是 INTSEL，不是 pull。
- 不影响 `HOSTSW_OWN/PAD_OWN` 的 ACPI 归属结论；也不影响 `PADCFG0` 的 SCI 结论。
- 建议把 `decode_padcfg1` 改成上面的字段，并在 JSON 里保留 raw。L1/L2。

### 3.10 pad 读取段与 `plausible`（L853–L896）

```python
853  checks = {}
854  for label, addr in (...):
860      ok_m, why_m = check_mmio(addr, 4, ranges)
864  if all(c["ok"] for c in checks.values()):
865      cfg0 = reader.u32(padcfg0_addr)
866      cfg1 = reader.u32(padcfg1_addr)
867      sts = reader.u32(gpe_sts_addr)
868      en = reader.u32(gpe_en_addr)
869      hostsw = reader.u32(hostsw_addr)
870      padown = reader.u32(padown_addr)
871      plausible = not all(x == 0xFFFFFFFF
872                          for x in (cfg0, cfg1, sts, en, hostsw, padown))
```

**正确性**：
- 六个 `check_mmio` 全部通过才读；任一失败跳过整组（L864/L918–L920）。fail-closed。L1。
- 六个读都是 4 字节、地址对齐；`reader.u32` 用 `struct.unpack_from("<I")`（L167–L168），小端；x86 正确。L1。
- pin4 的 bit/字段：`gpe_sts_bit=(sts>>4)&1`、`gpe_en_bit=(en>>4)&1`、`hostsw_own_bit=(hostsw>>4)&1`、`pad_own_2bit=(padown>>((4&7)*4))&3`、`pad_own_4bit=(padown>>16)&0xF`。L1。

**缺陷**：
1. **`plausible` 只在六个全 1 时 false**（L871–L873）。单个寄存器全 1（例如只有 `PADCFG0=0xFFFFFFFF`）不会告警；交换/重复页也不会告警。应改为逐寄存器 `!= 0xFFFFFFFF`，并检查保留位（见 §5.5）。L1。
2. **`plausible=false` 不改变 `padcfg` 的存在**，也不改变 exit code（L966–L970）：`padcfg` 仍是一个 dict，`exit 0`。如果消费方只看 `padcfg` 或只看 exit code，会把不可用数据当可用。F-v2 N4/N12。L1。
3. **`plausible=false` 的警告文本把“strict /dev/mem”列为原因**（L916）：“all-ones read; strict /dev/mem or wrong address”。这与 A/F 的 L4 矛盾：strict devmem 返回 `-EPERM`，不会返回全 1。应改成“no device response / wrong address / device not powered”；不要提 strict devmem。L1/L2。
4. **没有重复读/稳定性标记**：六个值各读一次；`GPE_STS` 和 `PADCFG0.RXSTATE` 是动态的，单次采样不能证明稳定。JSON 没有 `sample_count`/`timestamp_per_read`。L1。
5. **没有保留位检查**：对 25-pad 的 GPP_E，`STS/EN/HOSTSW` 的 bits 25–31 应为 0；本次 `0x14/0x10010/0x2080` 都没有保留位，**这比 `!=0xFFFFFFFF` 更强**，说明六个数不是随机坏读。脚本没有把这个检查写进 `plausible`；建议加。L2。
6. **`padcfg` 的 JSON 没有 `read_method`、`source_address_proof`、`revid`/`padbar`**：无法从 JSON 判断 mmap/pread、无法确认 PADBAR/revision。见 §6。L1。

### 3.11 输出与退出码（L966–L987）

```python
966  if result["conclusion"].startswith("refused"):
967      return 2
968  if args.read_pad and result["padcfg"] is None:
969      return 3
970  return 0
973  def write_outputs(outdir, result, lines):
978      result["safety"]["files_written"] = [txt, js]
979      with open(txt, "w", encoding="utf-8") as f:
981      with open(js, "w", encoding="utf-8") as f:
984      print(f"wrote {txt}")
985      print(f"wrote {js}")
986  except OSError as exc:
987      print(f"ERROR: cannot write outputs: {exc}", file=sys.stderr)
```

- `plausible=false` → 仍然 `exit 0`（只要 `padcfg` 不是 None）。L1。
- `write_outputs` 失败只打印 stderr，不改变 exit code；可能 exit 0 但没有文件。F-v2 N5。L1。
- `result["safety"]["files_written"]` 在写之前就设置；如果写失败，JSON 也不会存在；但 txt 可能已经写了。L1。
- **`target_scan=[]` 的歧义**：初始化为 `[]`（L500）；如果 `whole` 读失败或 `--skip-scan`，它保持 `[]`，与“扫描 0 hit”无法区分。本次 txt 明确打印 “0 hit(s)”，且 `whole_len=2749`，所以扫描跑了；但 JSON 单独看无法区分。建议加 `target_scan_ran: true/false`。L1。
- **`errors=[]` 的歧义**：只表示没有异常；不表示 mmap 成功、不表示 pread 没被用。建议加 `read_method`/`mmap_fallback`。L1。
- **`conclusion` 的范围**：`"target-not-in-gnvs-pins"` 只覆盖七个 GNVS descriptor，不是“整个 ACPI 命名空间未使用”；JSON 没有 `conclusion_scope`。txt 的措辞是正确的（“none of GFPS/... is GPP_E_4”）。建议在 JSON 里写清 scope。L1。

### 3.12 代码审计结论

- **没有发现“脚本伪造/计算出一个看似合理值”的路径**；`PhysReader` 读什么地址返回什么，地址链由 DSDT/PNVA/GPCL 绑定，六个值都通过 `INT34C5` gate。L2。
- **发现的实际缺陷**：`decode_padcfg1` 字段错误；`plausible` 过弱且不影响 exit；`plausible=false` 仍保留 `padcfg`；warning 文本错误归因 strict devmem；PNVA 失败误报 conclusion；`target_scan`/`errors` 的 provenance 歧义；`GPCL` 含非 LP 组；`parse_name_const` 不一致只 WARNING。L1。
- **没有数据可靠性阻断级代码 bug**：本次六个值的地址、宽度、端序、位偏移都与 DSDT/上游一致。L2。

---

## 4. 为什么“手工 `/dev/mem` 读目标窗口”返回 `0xFFFFFFFF`，脚本却返回有效值

### 4.1 物理原则（先给结论）

对**同一个物理地址、同一个已上电且已解码的 MMIO 寄存器**，`mmap(PROT_READ)`、`pread(/dev/mem)`、`dd if=/dev/mem`、`busybox devmem` 最终都是 CPU 对同一地址的 load；x86 的 UC 映射不会因为“用了哪个工具”而返回不同数据。**读方法本身不能把 `0x00080102` 变成 `0xFFFFFFFF`。** L2。

`0xFFFFFFFF` 在 x86 上的典型含义是：**该物理地址没有设备响应**（PCI master abort / 未实现 MMIO / 设备被 hide / BAR 未使能 / 设备在 D3）。这也是 Linux `pinctrl-intel` 自己的判据：`intel_pinctrl_probe()` 读 `REVID`，`if (value == ~0u) return -ENODEV;`——**全 1 = device not present**。L1（源码）/ L2（硬件含义）。

因此，手工读与脚本读的差异，只能是以下三类之一：

1. **手工读的不是同一个地址**（地址/offset/页/单位/地址空间错）；
2. **手工读的不是同一个 boot/电源态**（设备当时未上电/被 hide/在 D3）；
3. **手工工具把错误打印成了 0xFF**（工具 bug，不是内核返回全 1）。

“读方法不同”本身不是解释；“strict devmem”也不是（见 4.3）。

### 4.2 可能性清单（逐项排除/保留）

| # | 可能性 | 证据/推理 | 判定 | 需要什么来证实/证伪 |
|---:|---|---|---|---|
| 1 | **地址或 offset 算错** | 漏加/重复加 `LPCB`、重复加 community、漏加 `PADBAR 0xA70`、pin 偏移用 `0x8` 而不是 `0x10`、dword/byte 混用、group/community 选错。全 1 是未响应地址的典型值。 | **保留（最可能之一）** L3 | 取回手工命令；按 §6 在“正确地址”和“手工地址”各读一次；`REVID/PADBAR` 对照 |
| 2 | **读取宽度/端序** | 1/2/8 字节、大小端。`0x00080102` 读 8 字节会得到 `0x0000003000080102`，读 1 字节得到 `0x02`；**不会**变成全 1。 | **L4**（作为全 1 的唯一原因） | 用 4 字节小端复读；`dd bs=1 count=4` 对照 |
| 3 | **mmap vs pread vs devmem/dd** | 四者最终都读同一物理地址；差异只能来自工具/offset/错误处理，不是“方法物理”。 | **L4**（方法本身）；**L3**（工具/offset 语义，归入 #1） | §6 四路对照 |
| 4 | **页对齐** | mmap 非页对齐 offset 会 `EINVAL`；dd 页偏移错会读错页。**页偏移错是 #1 的子集**；mmap 对齐错本身不会返回全 1。 | **L4**（单独）；**L3**（作为地址错的一部分） | mmap 用 `addr & ~0xFFF`；dd 用 byte skip |
| 5 | **`/dev/mem` 限制 / `iomem=relaxed`** | Linux `read_mem()` 在 `page_is_allowed()` 失败时 `return -EPERM`；`mmap_mem_prepare()` 在 `range_is_allowed()` 失败时 `return -EPERM`。**不会返回全 1**。`iomem=relaxed` 只放宽 `iomem_is_exclusive`。 | **L4**（strict devmem 产生全 1） | 直接看 §4.3 的内核源码；在 `cmdline` 有/无 `iomem=relaxed` 的 boot 上试读，记录 errno |
| 6 | **PCI config / 错误 BAR** | P2SB `00:1f.1` 被 BIOS hide；config 读返回 `0xFFFFFFFF`。如果手工流程先读 P2SB BAR（`setpci`/`lspci`/ECAM），再拿这个值算 GPIO 地址，就会得到全 1 的“基址”。 | **保留（最可能之一）** L3 | `lspci -nn -s 00:1f.1` 是否出现；`setpci -s 00:1f.1 0x10.l` 是否 `ffffffff`；`ls /sys/bus/pci/devices/0000:00:1f.1` |
| 7 | **设备 D3 / 未上电** | 若 GPIO community/P2SB 在 D3，读回全 1。rescue Linux 里 pinctrl 驱动绑定后通常是 D0；但手工读可能发生在驱动 probe 之前（initramfs/早期 boot）或另一个 boot/OS。 | **保留（条件性）** L3 | 记录 `boot_id`/`uptime`/`dmesg` 中 pinctrl probe 时间；`runtime_status`/`control`；同 boot 复读 |
| 8 | **缓存** | `/dev/mem` 的 MMIO 映射是 UC；缓存不会把有效值变成全 1；陈旧缓存只会返回旧值。 | **L4** | 同地址重复读、mmap/pread 对照；全 1 不会因 cache 出现 |
| 9 | **脚本伪有效数据** | 脚本没有“造值”路径；地址链有 DSDT hash/PCHS/LPCB/INT34C5 四道 gate；六个值符合 `PAD_CFG_GPI_SCI` 宏的逐位展开；GNVS window 两次运行逐字节相同。 | **L4**（伪造）；**L3**（读到一个“错误但恰好合理”的地址，概率低） | §6 四路对照 + REVID/PADBAR；若四路一致，伪数据排除 |
| 10 | **`plausible` 只拒绝全 1 的缺陷** | 只影响“检测”，不是“成因”。本次六个值都不是全 1，所以它没有“放过”本次数据；但它会放过单个全 1/交换页。 | **L1 代码事实**；**不是本次差异的原因** | 改进判定（逐寄存器 + 保留位 + REVID/PADBAR） |
| 11 | **手工命令实际读的是别的地址** | 手工命令/boot 未记录；可能漏 `LPCB`、重复加 community、`dd bs=4 skip=$((0xFD6A0AB0))` 把字节偏移当块偏移、读 ECAM/PCI config、读 `/dev/port`、读别的 BAR。 | **保留（最可能）** L3 | 取回 shell history/命令；按命令复现；§6 |
| 12 | **不同 boot / 不同机器 / 不同地址空间** | 地址 `0xFD6A0AB0` 依赖 `LPCB=0xFD000000` 和 community `0x6A0000`；换机器/换 BIOS/换 boot 可能不同。手工读若在另一台机器或另一个 boot，完全可能全 1。 | **保留** L3 | `boot_id`、`uptime`、`dmesg`、机器型号、命令历史 |
| 13 | **工具把错误打印成 0xFF** | 例如某个脚本预填 0xFF 缓冲、忽略 `pread` 短读、或 `devmem` 包装脚本在 `mmap` 失败后打印全 1。内核本身不会。 | **保留（低概率）** L3 | 检查工具源码/版本；用原始 `od`/`hexdump` 复读；记录 stderr/errno |

### 4.3 三个最具体的“全 1”场景（按可能性排序）

#### 场景 A：`dd` 的 `skip` 单位错（块 vs 字节）

如果手工命令是：

```bash
dd if=/dev/mem bs=4 skip=$((0xFD6A0AB0)) count=1 2>/dev/null | od -An -tx4
```

`skip` 的单位是 **`bs` 块**，实际字节偏移是 `0xFD6A0AB0 * 4 = 0x3F5A82AC0`（≈15.8 GiB）。本机 `/proc/iomem` 的 RAM 顶部是 `0x3977FFFFF`（≈14.4 GiB），再往上是 `0x398000000–0x3FFFFFFFF` 的**未列出空洞**，然后才是 `0x4000000000` 的 PCI 窗口。`0x3F5A82AC0` 正落在未映射空洞里 → 读回 `0xFFFFFFFF`。**这与“手工 dd 返回全 1、脚本 mmap 正常”完全吻合**。L3，但可用命令历史直接证实/证伪。

正确的两种写法：

```bash
# 字节偏移（推荐，最不容易错）
dd if=/dev/mem bs=1 skip=$((0xFD6A0AB0)) count=4 2>/dev/null | od -An -tx1

# 块偏移（skip 必须是 addr/bs）
dd if=/dev/mem bs=4 skip=$((0xFD6A0AB0/4)) count=1 2>/dev/null | od -An -tx4
```

#### 场景 B：读的是 P2SB 的 PCI config / 错误 BAR

P2SB `00:1f.1` 被 BIOS hide 时：

```bash
lspci -nn -s 00:1f.1          # 可能完全没有输出
setpci -s 00:1f.1 0x10.l      # 可能 ffffffff（只读，不是写）
```

如果手工流程用 `setpci`/`lspci`/ECAM 读 BAR，得到 `0xFFFFFFFF`，再把它当 GPIO base 去算地址，就会读到一个由全 1 基址派生的无效地址。**正确做法**是用 DSDT/PNVA 的 `LPCB=0xFD000000`（脚本就是这么做的），不要用被 hide 的 P2SB config BAR。L3。

#### 场景 C：页/community 偏移错，落到保留 PNP 区

`/proc/iomem` 的 `pnp 00:03` 覆盖：

```text
fd000000-fd68ffff : pnp 00:03
fd6b0000-fd6cffff : pnp 00:03
fd6f0000-fdffffff : pnp 00:03
```

GPIO 窗口是 `fd690000`、`fd6a0000`、`fd6d0000`、`fd6e0000` 四个 64 KiB 块。若手工读把页/community 多加了一个 `0x10000`（例如 `0xFD6B0AB0`、`0xFD6C0AB0`、`0xFD6F0AB0`），就落到 PNP0C02 保留区，**很可能**返回全 1（不保证每个 offset 都未实现，但至少不在 INT34C5 资源内）。L3。

> 注意：如果手工命令是 `dd bs=4 skip=0xFD6A0AB0`，场景 A 比场景 C 更具体、更容易复现；如果是 `setpci`/ECAM，场景 B；如果是 `mmap`/`devmem` 但地址算错，场景 C 或 #1。

### 4.4 必须先取回的第一手信息

手工读的**命令、boot、地址、宽度、工具版本**都没有进 raw data。审计只能做到“排除方法本身”，不能在没有命令的情况下判定具体是哪一种。**下一步第一件事**（只读）：

```bash
# 1) shell 历史（只读）
history 2>/dev/null | grep -Ei 'devmem|/dev/mem|dd .*skip|hexdump|fd6a|setpci|lspci' | tail -50
grep -Ei 'devmem|/dev/mem|dd .*skip|hexdump|fd6a|setpci|lspci' \
  <HOME>/.bash_history /root/.bash_history 2>/dev/null | tail -50

# 2) 当前 boot 身份（只读）
cat /proc/sys/kernel/random/boot_id
cat /proc/cmdline
uptime
uname -a
dmesg | grep -Ei 'pinctrl|INT34C5|gpio' | tail -30

# 3) P2SB 可见性（只读；不要写）
lspci -nn -s 00:1f.1
setpci -s 00:1f.1 0x10.l 2>&1
ls -l /sys/bus/pci/devices/0000:00:1f.1 2>&1
```

**安全检查**：如果历史里出现 `devmem <addr> <width> <value>`（带第三个参数）或 `dd ... of=/dev/mem`，那不是“读”，而是**写**；立即停止数据可靠性讨论，转为写事件评估（是否需要回滚/重启）。这是本轮必须先确认的。L1 操作要求。

---

## 5. 寄存器语义核对

### 5.1 `PADCFG0=0x00080102`

**结论**：这是一个**合法的、固件有意配置的 GPI_SCI 输入**，不是 reset 值，也不是 native SATA DEVSLP。L2。

- 配置位（去掉只读 RXSTATE）：`0x00080100` = `PAD_FUNC(GPIO) | PAD_RESET(PWROK) | PAD_BUF(TX_DISABLE) | PAD_IRQ_CFG(SCI, LEVEL, NONE) | PAD_PULL(NONE) | PAD_IOSSTATE(TxDRxE)`。与 coreboot `PAD_CFG_GPI_SCI` 宏逐位一致。L2。
- `PMODE=0` → GPIO 模式，**不是** NF1（SATA DEVSLP0 会是 PMODE=1）。因此“native SATA DEVSLP strap”是 **L4**；但“GPIO strap / 板级信号”仍可能（L3）。L2/L4。
- `GPIROUTSCI=1` + `RXEVCFG=level` + `RXINV=0` + `RX=1` + `GPE_EN` bit4=1 + `GPE_STS` bit4=1 → **level SCI 当前断言**。L2（状态）。
- `TXDIS=1`、`RXDIS=0` → 纯输入；`TX=0` 不是驱动值。L2。
- `PADRSTCFG=0` → power-good/RSMRST 类；不是 PLTRST。对固件 SCI 输入合理。L2。
- **单次 `RX=1` 不能证明持续高**：352 Hz 翻转也会在采样点为 1；C 的 352/s 既可用“持续高 + level 反复重触发”解释，也可用“信号以 352 Hz 翻转”解释。要区分，需要高频采样（C/G 的实验），不是本脚本的六次单读。L3。

### 5.2 `PADCFG1=0x00000030`

- 正确解码：`IRQ/INTSEL=0x30 (48)`、`IOSTERM=0 (same)`、`PULL=0 (none)`、`IOSSTATE=0 (TxLASTRxE)`、`TOL=0`。L2。
- **`PULL=none`** 是一个真实的板级信息：该输入没有内部上/下拉；RX=1 说明外部有驱动或板上有外部拉高。这不是脚本打印的 “term=0”；脚本的字段是错的。L2。
- `IRQ=0x30` 对 SCI 路由无意义（`GPIROUTIOAPIC=0`）；它不是 pull。L2。

### 5.3 `HOSTSW_OWN=0x2080` 与 `PAD_OWN=0`

- `HOSTSW_OWN` bit4=0 → `intel_pad_acpi_mode()` 返回 true → **ACPI/固件拥有**；bit7/bit13=1 → E_7/E_13 由 GPIO driver 拥有。L2。
- `PAD_OWN` pin4 字段=0 → `intel_pad_owned_by_host()` 返回 true → **host 域（不是 CSME）**。L2。
- **两者不矛盾**：PAD_OWN 是 “host vs CSME”；HOSTSW_OWN 是 “ACPI vs driver”。E_4 是 “host 域 + ACPI 拥有”。L2。
- **修正 brief §3**：原文“`PAD_OWN` 2-bit field for pin4 = 0 → ACPI owns”不准确。正确说法是：`PAD_OWN=0` 表示 host（不是 CSME）；ACPI 归属来自 `HOSTSW_OWN` bit4=0。最终“ACPI owns”结论仍成立，但依据要改。L2。
- **OS driver 不能用它做 GPIO IRQ**：`intel_gpio_irq_type()` 在 `intel_pad_acpi_mode()` 为 true 时返回 `-EPERM`（“pin N cannot be used as IRQ”）。这与 GNVS 没有 E_4 descriptor、`sysfs` 没有 E_4 consumer 一致。L2。
- `HOSTSW_OWN=0x2080` 的 bits 25–31（保留）为 0；`PAD_OWN=0` 的字段 0；都通过“保留位为零”的 sanity check。L2。

### 5.4 `GPE_STS=0x14` / `GPE_EN=0x10010`

- `GPE_STS` bit4=1（E_4 pending）、bit2=1（E_2 pending）；`GPE_EN` bit4=1（E_4 enabled）、bit16=1（E_16 enabled）。L1 值。
- **E_2**：STS=1 但 EN=0 → pending but masked；不会单独产生 SCI。L2。
- **E_16**：EN=1 但 STS=0 → enabled but idle；是一个“已使能但当前未断言”的候选。脚本只打印 `gpe_en_bit`（bit4），没有打印 bit16；raw `0x10010` 保留了它。**因此“E_4 是唯一候选”只在“STS&EN 同时为 1”的意义上成立；E_16 是第二个 enabled pad，E_2 是第二个 pending pad。** L2/L3。
- `GPE_STS` 是 W1C；读不清除。`CAGS` 写 `1<<bit` 清除（DSDT L10791–L10815）；`ISME` 读 `STSX & GENX`（L10820–L10847）。L1 DSDT。
- `GPE_EN` 的 `+0x20` 是 DSDT 自己的 `Offset(0x20)`；不是脚本猜的。L1。
- **`0x6F` 是 2-tier master GPE**：EDK2 Tigerlake `GpioRegs.h` 有 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`；DSDT 的 `GGPE()` 对不在 `GEI/GED` 的组返回 `0x6F`（A 的报告也引用了）。因此 group 14 的 GPIO GPE 汇总到 0x6F 是**固件约定**，L2。L3 的部分是“E_4 就是当前 0x6F 的源”——需要写实验/全组扫描，不是本数据能证明的。

### 5.5 `0xFFFFFFFF` 是否可能是某个真实寄存器的合法值？

| 寄存器 | `0xFFFFFFFF` 是否合法/合理 | 说明 |
|---|---|---|
| `PADCFG0` | **不合法/不合理** | `PADRSTCFG=3`（GPP 保留）、`PMODE=15`、`RXEVCFG=3`、`RXINV=1`、IOAPIC/SCI/SMI/NMI 全 1、`RXDIS=TXDIS=1`；语义荒谬。**L4** 作为“真实 PADCFG0”。 |
| `PADCFG1` | 位模式合法，但不合理 | `IRQ=0xFF`、`IOSTERM=3`、`PULL=0xF`（native）、`IOSSTATE=0xF`（ignore）、`TOL=1`；不是不可能的编码，但不是正常配置。**L3**。 |
| `GPE_STS` | 位模式合法（全 pending），但不合理 | GPP_E 只有 25 pad；bits 25–31 是保留，全 1 会置保留位；25 个 pad 同时 pending 也不现实。**L3/L4**。 |
| `GPE_EN` | 位模式合法（全 enabled），但不合理 | 全 1 会 enable 保留位；会造成全组风暴。**L3**。 |
| `HOSTSW_OWN` | 位模式合法（全 driver-owned），但不合理 | 与 `PAD_OWN=0`/GNVS 无 consumer 矛盾；bits 25–31 保留。**L3**。 |
| `PAD_OWN` | 不合理 | 所有 4-bit 字段=0xF（保留编码）；**L3/L4**。 |
| 六个全 `0xFFFFFFFF` | **不是任何一致的寄存器状态** | 典型“总线无响应”签名；Linux 自己用 `REVID==~0u` 判 device not present。**L2/L4**。 |

**结论**：`0xFFFFFFFF` 可以是某些状态/使能寄存器的**位模式合法值**，但不是这组寄存器的**合理 live 值**；对 `PADCFG0` 更是**语义不合法**。脚本的 `plausible` 只在六个全 1 时拒绝，太粗；应逐寄存器 + 保留位 + `REVID/PADBAR`。L2。

---

## 6. 只读方法对照实验（设计，不执行）

> 本轮**不执行**。以下脚本/命令只读；不得带 `devmem` 的 value 参数，不得 `dd of=/dev/mem`，不得 `setpci ... =`，不得写 sysfs/EFI/磁盘，不得重启。

### 6.1 目标与约束

**目标**：

1. 在同一 boot、同一时刻，用 **mmap / pread / devmem / dd** 四条路径读**六个目标地址** + **对照寄存器**，比较是否逐位一致。
2. 用 `REVID`/`PADBAR` 判断“GPIO community 是否响应、PADBAR 是否 0x700”；用 `GNVS OSYS` 判断“/dev/mem 路径是否正常”。
3. 用 `pinconf-pins`/`pinmux-pins` 读**内核驱动自己的视图**，与脚本的 `PADCFG0/HOSTSW` 解码对照。
4. 用 `lspci`/`setpci` 判断 `00:1f.1`（P2SB）是否被 hide，验证“P2SB config = 全 1”这一候选。
5. 记录 `boot_id`/`uptime`/`cmdline`/DSDT hash，证明“同 boot”；如果与 E3b 不同 boot，结论只能作参考。

**约束**：

- 同一 boot；不重启；不卸载/绑定驱动；不写任何寄存器；不写 sysfs/EFI/磁盘；只写 `agents/scratch/B2/` 下的日志/JSON。
- 每个地址每个方法重复 3 次、间隔 1 s；记录原始字节、stderr、errno、exit code、时间戳。
- 先读对照，再读目标；先静态寄存器，再动态寄存器（`GPE_STS`/`PADCFG0.RXSTATE`）。
- 如果任何方法返回全 1，不立即下结论；先看对照是否也全 1。

### 6.2 地址与对照寄存器

| 标签 | 地址 | 期望（本 boot 的 E3b 值） | 说明 |
|---|---:|---:|---|
| `PADCFG0` | `0xFD6A0AB0` | `0x00080102`（低 2 位是 live RX/TX；配置掩码 `0xFFFFFFFC` 期望 `0x00080100`） | 目标 |
| `PADCFG1` | `0xFD6A0AB4` | `0x00000030` | 目标 |
| `GPE_STS` | `0xFD6A014C` | `0x00000014`（bit4 期望 1；bit2 可能动态） | 目标 |
| `GPE_EN` | `0xFD6A016C` | `0x00010010` | 目标 |
| `HOSTSW_OWN` | `0xFD6A00BC` | `0x00002080` | 目标 |
| `PAD_OWN` | `0xFD6A0040` | `0x00000000` | 目标 |
| `REVID` | `0xFD6A0000` | **`!= 0xFFFFFFFF`**；`(v>>16)&0xFFFF >= 0x092`（决定 pad stride `0x10`） | **对照 1（最强）**；Linux 用全 1 判 device not present |
| `PADBAR` | `0xFD6A000C` | 低 16 位 `0x0700`（coreboot TGL `PAD_CFG_BASE=0x700`；DSDT `GPCL[11][2]=0x700`） | **对照 2**；验证 pad base |
| `GNVS_OSYS` | `0x59AED000` | 低 16 位 `0x07DF` | **对照 3**（不同区域，验证 /dev/mem 路径） |
| `GPI_IS`（可选） | `0xFD6A0104` | 记录；E_4 的 GPIO driver IRQ status（padno 59 → dword 1，bit 27） | 区分 GPIO IRQ 与 GPE SCI |
| `GPI_IE`（可选） | `0xFD6A0124` | 记录；E_4 的 GPIO driver IRQ enable | 同上 |

> `REVID/PADBAR` 是本次设计的关键：它们能区分“community 不响应”（全 1）和“只有目标 offset 错”（目标全 1、对照正常）。如果只看六个目标，无法区分这两种。

### 6.3 四种方法（精确命令）

#### (a) mmap（与脚本同路径）

```python
import os, mmap, struct
def read4_mmap(addr):
    fd = os.open('/dev/mem', os.O_RDONLY)
    try:
        page = addr & ~0xFFF
        off = addr - page
        m = mmap.mmap(fd, 0x1000, mmap.MAP_SHARED, mmap.PROT_READ, offset=page)
        try:
            return struct.unpack('<I', m[off:off+4])[0]
        finally:
            m.close()
    finally:
        os.close(fd)
```

#### (b) pread（/dev/mem read 路径）

```python
import os, struct
def read4_pread(addr):
    fd = os.open('/dev/mem', os.O_RDONLY)
    try:
        b = os.pread(fd, 4, addr)
        if len(b) != 4:
            raise OSError(f'short pread: {len(b)}')
        return struct.unpack('<I', b)[0]
    finally:
        os.close(fd)
```

#### (c) `devmem`（BusyBox 或 busybox applet；只读，不带 value）

```bash
devmem 0xFD6A0AB0 32
devmem 0xFD6A0AB4 32
devmem 0xFD6A014C 32
devmem 0xFD6A016C 32
devmem 0xFD6A00BC 32
devmem 0xFD6A0040 32
devmem 0xFD6A0000 32    # REVID
devmem 0xFD6A000C 32    # PADBAR
devmem 0x59AED000 32    # GNVS OSYS
```

如果 `command -v devmem` 为空，记录 `unavailable`，**不要**用 `busybox devmem` 的写模式替代。

#### (d) `dd`（两种 skip 语义都要跑，专门抓“块 vs 字节”错误）

```bash
# d1: byte skip（推荐；GNU dd 的 iflag=skip_bytes 更明确）
dd if=/dev/mem iflag=skip_bytes,count_bytes skip=$((0xFD6A0AB0)) count=4 2>/dev/null | od -An -tx1

# d2: block skip（skip 必须是 addr/4）
dd if=/dev/mem bs=4 skip=$((0xFD6A0AB0/4)) count=1 2>/dev/null | od -An -tx4

# d3: 故意错误用法（只用于对照，不用于取数；不要把它当读数）
# 这会把字节偏移当块偏移，落到 ~15.8 GiB 的空洞，预期 0xFFFFFFFF
dd if=/dev/mem bs=4 skip=$((0xFD6A0AB0)) count=1 2>/dev/null | od -An -tx4
```

> `d3` 是**诊断对照**：如果 `d3` 返回 `0xFFFFFFFF` 而 `d1/d2` 返回 `0x00080102`，就证明“手工 dd 的 skip 单位错”足以解释手工全 1。**不要把 `d3` 当目标读数。**

#### (e) 内核 pinctrl 视图（独立于 `/dev/mem` 的路径）

```bash
cat /sys/kernel/debug/pinctrl/INT34C5:00/pinconf-pins 2>/dev/null | grep -iE 'pin 230|GPP_E_?0?4|E_04'
cat /sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins 2>/dev/null | grep -iE 'pin 230|GPP_E_?0?4|E_04'
cat /sys/kernel/debug/gpio 2>/dev/null | grep -iE 'gpio-324|GPP_E_?0?4|E_04'
cat /sys/bus/platform/devices/INT34C5:00/power/runtime_status 2>/dev/null
cat /sys/bus/platform/devices/INT34C5:00/power/control 2>/dev/null
```

期望：
- `pinmux-pins` 对 pin 230 显示 `UNCLAIMED`（或没有 `GPIO` consumer），与 GNVS 无 E_4 descriptor 一致。
- `pinconf-pins` 的 config 与 `0x00080102` 的 `PMODE/TXDIS/RXSTATE` 一致（具体格式因内核版本而异；记录原文）。
- `runtime_status` 记录；如果 `active`，支持当前 D0；如果 `suspended`，需要先解释再读。

#### (f) P2SB 可见性（验证“P2SB config = 全 1”）

```bash
lspci -nn -s 00:1f.1
setpci -s 00:1f.1 0x10.l 2>&1
ls -l /sys/bus/pci/devices/0000:00:1f.1 2>&1
```

期望：
- 如果 `00:1f.1` 不出现/`setpci` 返回 `ffffffff`，说明 P2SB 被 hide；这支持“手工读 P2SB BAR → 全 1”的候选。
- 如果 `00:1f.1` 出现且 BAR=0xFD000000，说明 P2SB 可见；候选 B 减弱。

### 6.4 一键脚本（设计，不执行）

```python
#!/usr/bin/env python3
# read-only method comparison for E3b; no writes, no reboot.
# Run as root in the SAME boot; writes only under agents/scratch/B2/.
import json, mmap, os, re, struct, subprocess, sys, time

TARGETS = {
    "PADCFG0":    0xFD6A0AB0,
    "PADCFG1":    0xFD6A0AB4,
    "GPE_STS":    0xFD6A014C,
    "GPE_EN":     0xFD6A016C,
    "HOSTSW_OWN": 0xFD6A00BC,
    "PAD_OWN":    0xFD6A0040,
    "REVID":      0xFD6A0000,   # control
    "PADBAR":     0xFD6A000C,   # control
    "GNVS_OSYS":  0x59AED000,   # control
}
EXPECTED = {
    "PADCFG0": 0x00080102, "PADCFG1": 0x00000030,
    "GPE_STS": 0x00000014, "GPE_EN": 0x00010010,
    "HOSTSW_OWN": 0x00002080, "PAD_OWN": 0x00000000,
}
METHODS = ("mmap", "pread", "devmem", "dd_bytes", "dd_blocks")

def read_mmap(addr):
    fd = os.open("/dev/mem", os.O_RDONLY)
    try:
        page = addr & ~0xFFF
        off = addr - page
        m = mmap.mmap(fd, 0x1000, mmap.MAP_SHARED, mmap.PROT_READ, offset=page)
        try:
            return m[off:off+4]
        finally:
            m.close()
    finally:
        os.close(fd)

def read_pread(addr):
    fd = os.open("/dev/mem", os.O_RDONLY)
    try:
        return os.pread(fd, 4, addr)
    finally:
        os.close(fd)

def run(cmd):
    p = subprocess.run(cmd, capture_output=True)
    return p.returncode, p.stdout, p.stderr

def read_devmem(addr):
    rc, out, err = run(["devmem", hex(addr), "32"])
    if rc != 0:
        return rc, out, err
    m = re.search(rb"0x[0-9a-fA-F]+", out)
    if not m:
        return 127, out, b"no hex in devmem output"
    return 0, struct.pack("<I", int(m.group(0), 16)), err

def read_dd_bytes(addr):
    rc, out, err = run(["dd", "if=/dev/mem", "iflag=skip_bytes,count_bytes",
                        f"skip={addr}", "count=4"])
    return rc, out, err

def read_dd_blocks(addr):
    if addr % 4:
        return 126, b"", b"addr not 4-byte aligned"
    rc, out, err = run(["dd", "if=/dev/mem", "bs=4", f"skip={addr//4}", "count=1"])
    return rc, out, err

READERS = {
    "mmap": read_mmap, "pread": read_pread, "devmem": read_devmem,
    "dd_bytes": read_dd_bytes, "dd_blocks": read_dd_blocks,
}

def u32(b):
    return struct.unpack("<I", b)[0] if len(b) == 4 else None

def main():
    if os.geteuid() != 0:
        sys.exit("run as root (read-only)")
    boot = open("/proc/sys/kernel/random/boot_id").read().strip()
    cmdline = open("/proc/cmdline").read().strip()
    outdir = os.path.join(os.path.dirname(__file__), "..", "scratch", "B2")
    os.makedirs(outdir, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    log = {"boot_id": boot, "cmdline": cmdline, "utc": stamp, "rows": [], "notes": []}
    # same-boot check
    if "iomem=relaxed" not in cmdline:
        log["notes"].append("WARNING: iomem=relaxed absent")
    for rep in range(3):
        for name, addr in TARGETS.items():
            for method in METHODS:
                t0 = time.monotonic_ns()
                try:
                    rc, data, err = READERS[method](addr)
                    val = u32(data)
                    row = {"rep": rep, "name": name, "addr": hex(addr),
                           "method": method, "rc": rc, "len": len(data),
                           "value": None if val is None else hex(val),
                           "stderr": err.decode("utf-8", "replace")[:200],
                           "ns": time.monotonic_ns() - t0}
                except Exception as e:
                    row = {"rep": rep, "name": name, "addr": hex(addr),
                           "method": method, "rc": -1, "len": 0,
                           "value": None, "stderr": repr(e),
                           "ns": time.monotonic_ns() - t0}
                log["rows"].append(row)
                print(row)
        time.sleep(1)
    path = os.path.join(outdir, f"method-compare-{boot[:8]}-{stamp}.json")
    with open(path, "w") as f:
        json.dump(log, f, indent=2)
    print("wrote", path)

if __name__ == "__main__":
    main()
```

**说明**：
- 脚本只 `os.open("/dev/mem", os.O_RDONLY)`、`mmap(PROT_READ)`、`os.pread`、`subprocess` 调 `devmem`/`dd`（只读）。
- 不写任何寄存器；`devmem` 永远不带 value；`dd` 永远 `if=/dev/mem`，没有 `of=`。
- 输出只写 `agents/scratch/B2/`；如果该目录不可写，脚本会失败，不会写别处。
- 每个值重复 3 次；`GPE_STS`/`PADCFG0` 的动态位可能出现差异，按“配置掩码”比较。
- 如果 `devmem` 不存在，`rc=127`，记录 `unavailable`，不替代。

### 6.5 执行步骤（将来执行时）

1. **先取证**：`history`/`.bash_history` 找手工命令；确认它没有写（`devmem ... value` / `dd of=/dev/mem`）。如果发现写，停止并评估。
2. **同 boot 检查**：`boot_id`、`uptime`、`cmdline`、`DSDT sha256` 与 E3b 的 `b97a49fa…b44c` 对比；如果不同 boot，记录，但仍可做“方法一致性”对照。
3. **P2SB 可见性**：`lspci`/`setpci`/`ls`；记录 `00:1f.1` 是否存在、BAR 是否全 1。
4. **对照先读**：`REVID`、`PADBAR`、`GNVS_OSYS`；如果 `REVID==0xFFFFFFFF` 或 `PADBAR` 不正常，停止目标读，先解释 community 状态。
5. **目标六读**：每个方法、每个地址、3 次；记录 raw/stderr/rc。
6. **内核视图**：`pinconf-pins`/`pinmux-pins`/`runtime_status`；记录原文。
7. **比较**：按 §6.6 的矩阵判读；把结果写到 `agents/scratch/B2/method-compare-<boot>-<ts>.json`。
8. **不改任何东西**；不重启；不卸载驱动。

### 6.6 预期与判据

**预期（如果 E3b 的 pad 值是真的、且 community 在当前 boot 正常）**：

| 项 | 预期 |
|---|---|
| `REVID` | `!= 0xFFFFFFFF`；`(v>>16)&0xFFFF >= 0x092` |
| `PADBAR` | 低 16 位 `0x0700` |
| `GNVS_OSYS` | 低 16 位 `0x07DF` |
| `PADCFG0` | 配置掩码 `0xFFFFFFFC == 0x00080100`；bit1 可能 0/1（live RX） |
| `PADCFG1` | `0x00000030` |
| `GPE_STS` | bit4=1；bit2 可能 0/1（动态） |
| `GPE_EN` | `0x00010010` |
| `HOSTSW_OWN` | `0x00002080` |
| `PAD_OWN` | `0x00000000` |
| 四种方法 | 对静态寄存器逐位一致；`GPE_STS`/`PADCFG0.bit1` 的动态差异应能被“同一秒内的不同采样”解释 |
| `pinmux-pins` | pin 230 `UNCLAIMED`（或没有 GPIO consumer） |
| `pinconf-pins` | 与 `PADCFG0` 的 `PMODE=0/TXDIS=1/RX=1` 一致 |
| `lspci/setpci` | `00:1f.1` 可能不可见/`ffffffff`（支持 P2SB hide 候选） |

**失败判据（硬停）**：

1. `REVID == 0xFFFFFFFF` → community 不在当前 boot 响应；六个目标全部不可用；不要用 E3b 的 pad 值。
2. `PADBAR` 不是 `0x700`（或全 1）→ pad base 不对；`0xAB0` 的地址链需要重算；不要用。
3. 任一目标在某个方法返回全 1，而 `REVID/PADBAR` 正常 → 该目标的 offset/寄存器不对；不要用该值。
4. 静态寄存器（PADCFG0 配置掩码、PADCFG1、HOSTSW、PAD_OWN）在四种方法之间不一致 → 工具/offset 问题；先解决，不要取数。
5. `GNVS_OSYS` 低 16 位 != `0x07DF` → /dev/mem 或 GNVS 地址不对（或 GNVS 被改）；不要用本次 GNVS/ pad 值。
6. 任何方法返回 `EPERM`/`EIO`/短读/`SIGBUS` → 该方法无效；不要用“0xFF 填充”替代。
7. `pinconf-pins`/`pinmux-pins` 与 raw 解码矛盾（在考虑内核解码差异后）→ 地址/解码错；不要用。
8. 任何命令带 `devmem ... <value>` 或 `dd of=/dev/mem` → **写**；立即停止，转安全评估。

### 6.7 解释矩阵

| 观察 | 结论 | 对 E3b 数据的影响 |
|---|---|---|
| 四方法 + 对照全部一致，`REVID/PADBAR` 正常 | 脚本值 method-independent；手工全 1 是手工地址/工具错 | pad 值升到 **L1（本 boot）**；可用于分析；写前仍需重复/同路径 |
| `dd d3`（块 skip 错）全 1，`d1/d2` 正常 | 手工命令的 `dd` skip 单位错 | 手工全 1 被解释；脚本值不受影响 |
| `devmem` 全 1，mmap/pread 正常 | devmem 工具/32 位 offset 问题 | 脚本值不受影响；devmem 结果不可用 |
| `mmap/pread` 全 1，`devmem/dd` 正常 | mmap 路径/映射问题（或 D3） | 需要解释；脚本的 mmap 值可疑 |
| `REVID/PADBAR` 全 1，目标全 1 | community 不响应（D3/BAR/hide/错 boot） | 脚本值只在其 boot 有效；当前 boot 不可用 |
| `REVID/PADBAR` 正常，单个目标全 1 | 该 offset 错/未实现 | 只有该值不可用；其他值可保留 |
| 四方法一致，但与 E3b 值不同 | 硬件状态变了（boot/固件/驱动） | 用当前 boot 的值；E3b 只作历史 |
| `pinmux` 显示 `UNCLAIMED`，`HOSTSW` bit4=0 | 无 OS driver；ACPI 拥有 | 支持 GNVS 结论；不证明 0x6F 源 |
| `pinconf` 显示不同 `PADCFG0` | 脚本值 stale/错 | 以 `pinconf` + 四方法为准；重跑脚本 |

---

## 7. 数据可信度结论（L1/L2/L3/L4）

### 7.1 可直接用（L1/L2，不需要再读硬件）

| # | 值/结论 | 级别 | 依据 | 备注 |
|---:|---|---|---|---|
| 1 | DSDT SHA256 `b97a49fa…b44c` | **L1** | 本地 `DSDT.aml` 复算；`e3b-pad/e3b.json:20` | 所有地址/偏移的根 |
| 2 | GNVS/PNVA/SANV base/len | **L1** | AML `0x22A5/0x9704/0x970E/0x1E85/0x1E8F`；DSDT L668/L9462/L459 | 与 known 常量全匹配 |
| 3 | `PCHS=2`、`LPCB=0xFD000000`、`GEI=[2,3,5]`、`GED=[0,0,0]` | **L1** | JSON `:95-106`；PNVA Field | — |
| 4 | NVS range `0x59AAF000-0x59B6AFFF` | **L1** | `iomem.txt:18`；JSON `:72-78` | — |
| 5 | GNVS window 的 22 个字段值 | **L1** | `gnvs.window.hex` `:120`；§2.4 复算 | 原始字节保留 |
| 6 | 七个 GPIO descriptor 的 group/pin 解码（GFPI=E_3、WBBR=C_10、GBTK=B_4、GPDI=B_20、GPLI=E_17） | **L1 值 + L2 语义** | JSON `:201-334`；DSDT `GPCL` L9941–L10140；Linux `pinctrl-tigerlake` | `acpi_gpio`/`linux_pin` 是 L2 |
| 7 | “七个 GNVS descriptor 中没有 E_4” | **L1/L2** | JSON `decode` + `target_scan=[]`；window 复算 | 只覆盖七个字段/GNVS，不是全 ACPI |
| 8 | `HOSTSW_OWN` bit4=0 → ACPI 拥有 | **L2** | JSON `:377`；Linux `intel_pad_acpi_mode`；coreboot `gpio_configure_owner` | — |
| 9 | `PAD_OWN` pin4=0 → host（不是 CSME） | **L2** | JSON `:379-380`；Linux `intel_pad_owned_by_host`；coreboot Gerrit 83315 | **修正 brief 的“PAD_OWN=0→ACPI”** |
| 10 | `PADCFG0` 的 `PMODE=0, TXDIS=1, RXDIS=0, RX=1, level, RXINV=0, SCI=1` | **L2** | JSON `:346-363`；Linux/coreboot/EDK2 bit defs；`PAD_CFG_GPI_SCI` 宏 | 单次采样；RX 是 live |
| 11 | `PADCFG0=0x00080102` 是 GPI_SCI 配置、不是 reset/native SATA | **L2** | 同上 + coreboot 宏逐位匹配 | — |
| 12 | `PADCFG1=0x30` 的正确语义：`IRQ=0x30, PULL=none, IOSTERM=same, IOSSTATE=0` | **L2** | coreboot `PAD_CFG1_*`；EDK2 `B_GPIO_PCR_TERM` | **脚本的 term 字段是错的** |
| 13 | `GPE_STS` bit4=1、`GPE_EN` bit4=1、`+0x20` 语义 | **L1 值 + L2 语义** | JSON `:372-375`；DSDT `ISME` L10820–L10847；`CAGS` L10791 | — |
| 14 | `GPE_EN` bit16=1、`GPE_STS` bit2=1 | **L1** | raw `0x10010`/`0x14` | 第二个 enabled/pending pad，不是 E_4 |
| 15 | `0x6F` 是 2-tier master GPE（group 14 非 direct） | **L2** | EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`；DSDT `GGPE()`；A/B 报告 | 这是固件约定，不是硬件文档级“唯一源” |

### 7.2 必须复核（L2/L3；用于写决策前）

| # | 值/结论 | 当前级别 | 为什么必须复核 | 复核方法 |
|---:|---|---|---|---|
| 1 | 六个 pad 值（PADCFG0/1、STS、EN、HOSTSW、PAD_OWN） | **L2（单 boot/单方法/单次）** | 手工全 1 未解释；没有第二路径；`GPE_STS`/`RX` 是动态的 | §6 四方法 + `REVID/PADBAR` + 3 次重复 |
| 2 | `PADCFG0.SCI=1` 的硬件真实性 | **L2** | 位定义多源一致，但没有 `pinconf`/第二路径；这是最关键的因果位 | `pinconf-pins` + 四方法；如果 `pinconf` 显示不同，以 `pinconf` 为准 |
| 3 | `PADCFG1` 的 `PULL=none` | **L2** | 脚本解码错；正确字段是 coreboot 的 PULL[13:10]；raw 0x30 需要现场复读 | 四方法读 `0xFD6A0AB4`；确认 `0x30` |
| 4 | “E_4 是 0x6F 的当前唯一源” | **L3** | 只读了 group 14 的 6 个寄存器；E_2 pending、E_16 enabled；其他 17 组未扫 | 全组 `GPE_STS/GPE_EN` 扫（只读）+ 高频相关（C/G 的设计） |
| 5 | “level SCI 持续断言 → 352/s” | **L3** | 单次 RX=1；352 Hz 翻转也符合 | 高频 `PADCFG0.RXSTATE` + `GPE_STS` + `gpe6F` 采样（C 的 G-1/G-2） |
| 6 | `gnvs.osys=0x07DF` | **L2** | 不在 window；JSON 只存了数值 | 重读 `0x59AED000` 4 字节；低 16 位 |
| 7 | 全 GNVS 0 hit / PINR 0 match | **L2** | whole region 未存；PINR 值未存 | 重读 whole region（2749 字节），重跑扫描；或信任脚本 + txt |
| 8 | `GNVS`/`PNVA`/`SANV` 的读取路径 | **L1/L2** | `/dev/mem` 只读；没有 mmap/pread 方法记录 | `read_method` 字段；四方法对照（NVS 地址也可做） |
| 9 | `HOSTSW_OWN/PAD_OWN` 的位/字段 packing | **L2** | 与 Linux/DSDT 一致；但没有 `pinconf` 交叉 | `pinconf-pins` + `gpioinfo`；四方法 |
| 10 | 手工全 1 的具体成因 | **L3** | 命令/boot 未记录 | §4.4 取证 + §6 矩阵 |

### 7.3 假设（L3；不要当事实用）

| # | 假设 | 支持 | 证伪 |
|---:|---|---|---|
| 1 | E_4 是当前 0x6F 风暴的源 | SCI=1 + level + RX=1 + STS/EN bit4=1 + `GGPE()` 0x6F 回落；C 的 352/s | 清 `GPE_EN` bit4（写实验，未授权）后风暴停；或全组扫描发现另一个 STS&EN；或高频采样显示 RX 不相关 |
| 2 | 手工全 1 来自 `dd` 的 skip 单位错 | 17GB 空洞 → 全 1；与脚本 mmap 正常吻合 | 取回命令，若不是 `bs=4 skip=addr`，则不成立 |
| 3 | 手工全 1 来自 P2SB config/BAR | 00:1f.1 被 hide 时 config=全 1；A 的 macOS PCI 列表也没有 0:31.1 | `lspci/setpci` 显示 00:1f.1 可见且 BAR=0xFD000000，则不成立 |
| 4 | 手工全 1 来自不同 boot/D3 | 手工 boot 未知；驱动 probe 前可能 D3 | `boot_id`/`dmesg`/`runtime_status` 证明同 boot D0，则不成立 |
| 5 | 板级网络是“固件 SCI 输入”，不是被动 strap | PMODE=0 + SCI=1 + EN=1；`PAD_CFG_GPI_SCI` 宏 | 原理图/板级文档；或 `pinconf` 显示不同；或 BIOS GPIO 表显示别的用途 |
| 6 | `PULL=none` 是板级外部拉高 | raw `0x30` 的 PULL=0；RX=1 | 读板/原理图；或改 pull 后 RX 不变（写实验，未授权） |

### 7.4 已排除（L4；给出测试）

| # | 说法 | 排除依据 | 测试/来源 |
|---:|---|---|---|
| 1 | strict devmem 导致 `0xFFFFFFFF` | Linux `read_mem()` → `-EPERM`；`mmap_mem_prepare()` → `-EPERM`；不会返回全 1 | elixir `drivers/char/mem.c`（2026-11-28）；A/F 的报告也一致 |
| 2 | 读取宽度/端序导致全 1 | `0x00080102` 的 1/2/8 字节读分别得到 `0x02`/`0x0102`/`0x0000003000080102`，没有全 1 | §6 的 d1/d2 对照 |
| 3 | 缓存导致全 1 | `/dev/mem` MMIO 是 UC；cache 只会旧值，不会全 1 | 同地址重复读；mmap/pread 对照 |
| 4 | 脚本伪造数据 | 无造值路径；地址链四道 gate；值匹配 `PAD_CFG_GPI_SCI`；两次 window 逐字节相同 | 代码审计 + §6 |
| 5 | `0xFFFFFFFF` 是合法/合理的 `PADCFG0` | `PADRSTCFG=3`（GPP 保留）、`PMODE=15`、四路 route 全 1、RX/TX 全 dis；语义荒谬 | §5.5 |
| 6 | E_4 是 native SATA DEVSLP | `PMODE=0`（GPIO），不是 NF1 | §5.1；coreboot/EDK2 位定义 |
| 7 | `0x00080102` 是 reset 值 | SCI 路由位是固件有意设置；全局 reset 不会单独给一个 pad 置 SCI | `PAD_CFG_GPI_SCI` 宏匹配；§5.1 |
| 8 | `PAD_OWN=0` 单独证明 ACPI 拥有 | PAD_OWN 是 host vs CSME；ACPI 归属看 HOSTSW_OWN | coreboot Gerrit 83315；§5.3 |
| 9 | “手工读的是同一个地址，只是方法不同” | 同一有效 MMIO 地址，四方法数据应一致；全 1 只能是无响应/错地址/错 boot | §4.1；§6 |

---

## 8. 与既有报告的差异/修正

| 来源 | 说法 | 本审计的判断 |
|---|---|---|
| brief §3 | “`PAD_OWN` 2-bit field for pin4 = 0 → ACPI owns” | **修正**：`PAD_OWN=0` = host（不是 CSME）；ACPI 归属来自 `HOSTSW_OWN` bit4=0。最终“ACPI owns”仍成立，但依据要改。L2 |
| brief §3 | “Script decode: PMODE=0, ..., SCI=1. This decode is not independently verified.” | **已独立核对**：PMODE/TX/RX/RXEVCFG/RXINV/SCI 的位定义与 Linux/coreboot/EDK2 一致；`0x00080102` 精确匹配 `PAD_CFG_GPI_SCI` 宏。SCI=1 是 L2。L2 |
| brief §3 | “verify PADCFG1 fields” | **确认脚本错误**：实际是 `IRQ[7:0]/IOSTERM[9:8]/PULL[13:10]/IOSSTATE[17:14]/TOL[25]`；`0x30` = `IRQ=0x30, PULL=none`。L2 |
| A §7.2 #4 | “D3 基本可排除，因为 E3 mmap 得到可信值” | **不完全排除**：只有“手工读与脚本同 boot”时 D3 才可排除；手工 boot 未记录，D3/早期 boot 仍是 L3。L3 |
| A §7.2 #2 | 手工读的是 P2SB config（0:31.1） | **保留为 L3 候选**；A 的推理正确，但需要 `lspci/setpci` 现场证据。L3 |
| F-v2 N4/N12 | `plausible` 过弱；`plausible=false` 仍 exit 0 | **同意**；本审计补充“逐寄存器 + 保留位 + REVID/PADBAR”的具体判据。L1 |
| F-v2 §2.3 | PMODE 3-bit 对 TGL-LP 正确 | **基本同意**（EDK2 3-bit；Linux 4-bit mask）；对 `0x00080102` 无影响。建议同时输出 3/4-bit。L2 |
| G-redteam line 22 | “`0xFFFFFFFF` 是另一条 strict-devmem 读取路径的产物” | **不同意**：strict devmem 返回 `-EPERM`，不是全 1；G 的这句与 A/F/E 的 L4 矛盾。全 1 更可能是错地址/P2SB config/D3/错 boot。L4 |
| 本轮 `raw-data/E3B-VERIFY-20261128.md` §6.1 | `PADCFG1` 布局错误；单次 RX=1 不能证明持续 | **同意**；本审计独立用 coreboot/EDK2 复核，并补充 `PAD_OWN` 语义修正。L2 |

---

## 9. 本审计的证伪条件

1. **取回手工命令**，如果它确实是 `devmem 0xFD6A0AB0 32` / `dd bs=1 skip=0xFD6A0AB0 count=4`（正确地址、正确宽度、只读），且在**同一 boot、同一时刻**仍返回 `0xFFFFFFFF`，而 §6 的四方法返回有效值 → 我的“地址/工具错”结论错；需要转向“D3/设备状态/工具差异”并重新审计 `PhysReader`。
2. **§6 显示四方法在目标地址全部全 1，而 `REVID/PADBAR` 正常** → 脚本的 `0xAB0` 地址链错（PADBAR/stride/社区），E3b 的 pad 值不可用；我的“地址链正确”结论被证伪。
3. **§6 显示 `REVID == 0xFFFFFFFF`** → 当前 boot 的 community 不响应；E3b 的 pad 值只在其 boot 有效；我的“pad 值 L2”需要降级为“仅历史”。
4. **`pinconf-pins` 显示 `PADCFG0` 的 `PMODE/TXDIS/RX` 与 `0x00080102` 不一致** → 脚本值 stale/错；我的“值 L2”被证伪。
5. **全组扫描发现另一个 `GPE_STS & GPE_EN` 同时为 1 的 pad** → “E_4 是唯一候选”被证伪；SCI→0x6F 的因果需要重排。
6. **DSDT hash/BIOS 版本不同** → 所有 GNVS/GPCL 偏移失效；本次审计只对 `b97a49fa…b44c` 有效。
7. **手工历史显示 `devmem ... <value>` 或 `dd of=/dev/mem`** → 这不是“读差异”，而是写事件；数据可靠性结论要让位于安全/回滚评估。

---

## 10. 附录

### 10.1 本次审计实际运行的只读命令（摘要）

```bash
# 哈希
cd E3B-INVESTIGATION/raw-data/e3b-20261128-102154 && shasum -a 256 -c SHA256SUMS.txt
shasum -a 256 E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py

# 离线复算（不碰 /dev/mem）
python3 - <<'PY'
import json,struct
d=json.load(open('e3b-pad/e3b.json'))
w=bytes.fromhex(d['gnvs']['window']['hex'])
for name,e in d['decode'].items():
    rel=e['offset']-0x3E0
    v=w[rel] if e['width']==1 else struct.unpack_from('<H' if e['width']==2 else '<I',w,rel)[0]
    assert v==e['value'], (name,v,e['value'])
print('all decode fields match')
PY

# AML 偏移
python3 - <<'PY'
import hashlib
aml=open('DSDT.aml','rb').read()
print(hashlib.sha256(aml).hexdigest())
for off in (8869,38660,38670,7813,7823):
    print(hex(off), aml[off:off+12].hex(' '))
PY

# 代码/DSDT 行号
grep -n "Method (GADR\|Method (GGRP\|Method (GNMB\|Method (GHPO\|Method (SHPO\|Method (GGPO\|Method (CAGS\|Method (ISME" DSDT.dsl
grep -n "0x0A70\|0x14C\|0xBC\|CML4" DSDT.dsl
```

### 10.2 行号索引

| 功能 | 脚本行 |
|---|---|
| `PhysReader` | L296–L362 |
| `os.open O_RDONLY` | L308 |
| `read()` 页计算 | L331–L333 |
| `mmap(PROT_READ)` | L336–L339 |
| `pread` 回退 | L342–L348 |
| `check_nvs` | L210–L220 |
| `check_mmio` | L223–L233 |
| `parse_opregion_const` | L259–L275 |
| `parse_name_const` | L278–L289 |
| `decode_desc` | L368–L399 |
| `decode_target` | L402–L407 |
| `decode_padcfg0` | L423–L442 |
| `decode_padcfg1` | L445–L453 |
| `plausible` | L871–L873 |
| pad gate | L831–L839 |
| pad 地址 | L842–L851 |
| `check_mmio` 六地址 | L853–L862 |
| pad 读取 | L865–L870 |
| pad JSON | L874–L896 |
| warning 文本 | L916 |
| `write_outputs` | L973–L987 |
| exit codes | L966–L970 |
| GNVS window | L662–L676 |
| PNVA | L686–L699 |
| SANV | L703–L711 |
| whole scan | L765–L792 |
| PINR | L795–L828 |

| 对象 | DSDT.dsl 行 |
|---|---|
| `OperationRegion (GNVS...)` | 668 |
| GNVS Field (`SDS0`/`GFPS`...) | 1008–1061 |
| `Name (PNVB/PNVL)` | 9462–9463 |
| `Name (SANB/SANL)` | 459–460 |
| `OperationRegion (PNVA...)` | 9464 |
| PNVA `LPCB`/`GEI/GED` | 9521–9530 附近 |
| SANV `CPRT`/`HGMD` | 640/517 |
| `GPCL` 包 | 9941 |
| `GPCL[14]` | 10097–10106 |
| `GINF` | 10377 |
| `GADR` | 10401 |
| `GGRP` | 10420 |
| `GNMB` | 10426 |
| `GHPO` | 10690 |
| `SHPO` | 10705 |
| `GGPO` | 10732 |
| `CAGS` | 10791 |
| `ISME` | 10820 |
| `GPI0._CRS` `CML4` | 22288–22289 |

### 10.3 参考（2026-11-28 访问）

- Linux `pinctrl-intel.c`：`https://github.com/torvalds/linux/blob/master/drivers/pinctrl/intel/pinctrl-intel.c`
  - `intel_get_padcfg()`、`intel_pad_owned_by_host()`、`intel_pad_acpi_mode()`、`intel_pinctrl_probe()`（`REVID == ~0u → -ENODEV`；`revision >= 0x092 → DEBOUNCE → nregs=4`；`PADBAR`）。
- Linux `pinctrl-intel.h`：`https://github.com/torvalds/linux/blob/master/drivers/pinctrl/intel/pinctrl-intel.h`
  - `PADCFG0_RXEVCFG_MASK GENMASK(26,25)`、`PADCFG0_RXINV BIT(23)`、`PADCFG0_GPIROUTSCI BIT(19)`、`PADCFG0_PMODE_MASK GENMASK(13,10)`、`PADCFG0_GPIOTXDIS BIT(8)`、`PADOWN_BITS 4`。
- Linux `pinctrl-tigerlake.c`：`https://github.com/torvalds/linux/blob/master/drivers/pinctrl/intel/pinctrl-tigerlake.c`
  - `TGL_LP_PAD_OWN 0x020`、`TGL_LP_HOSTSW_OWN 0x0B0`、`TGL_LP_GPI_IS 0x100`、`TGL_LP_GPI_IE 0x120`；`INT34C5` 匹配；GPP_E 226–250、gpio_base 320。
- coreboot `gpio_defs.h`：`https://github.com/coreboot/coreboot/blob/main/src/soc/intel/common/block/include/intelblocks/gpio_defs.h`
  - `PAD_CFG0_*`、`PAD_CFG1_IRQ/IOSTERM/PULL/IOSSTATE/TOL`、`PAD_CFG_GPI_SCI` 宏。
- coreboot `gpio.c`：`https://github.com/coreboot/coreboot/blob/main/src/soc/intel/common/block/gpio/gpio.c`
  - `gpio_configure_owner()`：`HOSTSW_OWN` 1=driver、0=ACPI。
- coreboot Gerrit 83315：`https://review.coreboot.org/c/coreboot/+/83315`
  - `PAD_OWN` = host vs CSME；`HOSTSW_OWN` = ACPI vs driver。
- EDK2 TigerlakeSiliconPkg `GpioRegs.h`（patch V3 03/40，2021-02-04）：`https://www.mail-archive.com/devel@edk2.groups.io/msg27348.html`
  - `B_GPIO_PCR_RX_SCI_ROUTE BIT19`、`B_GPIO_PCR_PAD_MODE BIT12|BIT11|BIT10`、`B_GPIO_PCR_TERM BIT13|BIT12|BIT11|BIT10`、`B_GPIO_PCR_INTSEL 0x7F`、`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER 0x6F`。
- Linux `drivers/char/mem.c`：`https://elixir.bootlin.com/linux/latest/source/drivers/char/mem.c`
  - `read_mem()`：`err = -EPERM; if (!page_is_allowed(...)) goto failed;`；`mmap_mem_prepare()`：`if (!range_is_allowed(...)) return -EPERM;`。

---

### 10.4 一句话总结

**E3b 的 GNVS/地址链是 L1 可信的；pad 六个值是“单 boot、单方法、单次”的 L2 观测，方向自洽且精确匹配 `PAD_CFG_GPI_SCI`，但在任何写决策前必须用 §6 的四方法 + `REVID/PADBAR` 复核。手工 `0xFFFFFFFF` 最可能是“读错了地址/读了 P2SB config/不同 boot”，不是读方法差异；strict devmem、宽度端序、缓存、脚本伪造、`0xFFFFFFFF` 作为合法 PADCFG0 均已排除。**
