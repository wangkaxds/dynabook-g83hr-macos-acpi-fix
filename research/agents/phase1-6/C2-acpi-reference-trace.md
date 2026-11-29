# C2 — ACPI 完整引用追踪：GPP_E_4 / GPE 0x6F

> 范围：`Captures/SysReport-20261127-0451/ACPI/` 下全部 `.dsl` 与 `.aml`。
> 只读分析；未执行任何硬件寄存器写、未改 EFI/ACPI/BIOS、未重启。
> 证据等级：**L1 直接观测**（文件/行/字节偏移/URL）；**L2 高置信推断**（多源一致、路径闭合）；
> **L3 假设**（未证明，给出验证方法）；**L4 已排除**（给出测试）。

---

## 0. 结论（TL;DR）

1. **文本层：0 引用。** 14 个 `.dsl` 中，`0x0E0004`、`0x000E0004`、`0x090E0004`、`GPP_E_4`
   全部 0 命中；`0x0144` 的 8 处语义常量全部是 GPCL/GPCH 表的 GPE STS 偏移或 BIOS setup
   变量 ID，不是 pin 号（§2.2）。
2. **AML 字节层：0 引用。** 32 个 `.aml` 中，`04 00 0E 09`（LE `0x090E0004`）、
   `04 00 0E 00`（LE `0x000E0004`）及带 `DWordOp 0x0C` 前缀的形式均为 0；
   `04 0E` / `0E 04` 仅 1 处假阳性（SSDT-3 `0xFCD`，Package 长度字节）（§3）。
3. **GPIO 资源层：0 引用。** 25 个 `GpioIo`/`GpioInt` 模板的 pin list 只出现
   `0x0000`/`0xFFFF` 占位、`0x0008`、`0x008F`、`0x008D`、`0x0165`、`0x0001`；
   运行期 pin 由 `GNUM()` / `PINR()` 计算，所有输入值均不等于 `(group=14, pin=4)`（§4）。
4. **`PINR`：30 对全部核对，0 个命中。** 30 对 = 6 个 C 通道 × 4 + 6 个 F 通道 × 1，
   恰好覆盖 12 个 `_CRS`（`DSC0..5`、`FLM0..5`），**不覆盖全部 `_CRS`**；
   其余 `_CRS` 由 6 个 GNVS 描述符或静态 pin 提供，均无 E_4（§4.2/§4.3）。
5. **`0x6F`：是 `GGPE()` 的 fallback，不是 E_4 的引用。** 全表唯一语义 `0x6F` 是
   `DSDT.dsl:10440` 的 `Return (0x6F)`；`_L6F→AL6F/P0L6..P3L6` 只处理
   `PSWP/PSW2/WLWK/WWKP/P0WK..P3WK`，不含 E_4；表中没有 `GEN0` 方法（§5/§7）。
6. **运行时：不能完全排除，但 ACPI 命名空间本身没有路径。** 剩余未知只有三类：
   SANV `P0WK..P3WK`（E3b 未采样）、固件/SMM/EC/OS 直接 MMIO、运行时 AML overlay/补丁。
   E3b 已采样的 GNVS 全量 dword 扫描（逐字节、非对齐）0 命中（§6/§8）。

**一句话：ACPI 表里没有 GPP_E_4 的直接、间接或可计算引用；`0x6F` 是共享 GPE 的映射规则，
不能反过来证明“AML 在服务 E_4”。**

---

## 1. 覆盖范围与方法

### 1.1 文件

| 文件 | 说明 | 证据 |
|---|---|---|
| `DSDT.aml` | 466,985 B；SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` | L1 |
| `DSDT.dsl` | 95,979 行；SHA256 `4ceb2fd923ace1106736de0ef88cbe035d9c1d0be8a55c4b3bd20f85cd52d4a7` | L1 |
| `SSDT-1..11.aml/.dsl` | 11 个 OEM SSDT：`CpuSsd`、`SaSsdt`、`IgfxSs`、`TcssSs`、`TglU_R`、`Ther_R`、`PtidDe`、`TbtTyp`、`UsbCTa`、`ADebTa`、`SYSTEM` | L1 |
| 其他 `.aml` | APIC/FACP/DMAR/NHLT/PTDT 等 17 个数据表；无 AML 方法 | L1 |

DSL 共 14 个（DSDT + 11 SSDT + APIC + FACP）；AML 共 32 个（含 RSDP/RSDT/XSDT）。

### 1.2 方法

1. **DSL 文本穷举**：`grep` 全部常量/名字变体；再用 Python 解析 `Package`、`Method`、
   `Field` 块，避免只看文本。
2. **AML 字节穷举**：Python 逐文件搜索 4/3/2 字节模式，记录文件偏移；对 `0x8C`/`0x8E`
   GPIO 描述符做区间解析，检查 `0x0144` 是否落在 pin list 内。
3. **调用图**：提取 `GNUM/INUM/GGPE/CAGS/ISME/SHPO/SGRA/SGWP/GGPO/GGIV/SGOV/PINR/GPPI/AGPN`
   的全部调用点与实参，回溯到 GNVS/SANV 字段或常量。
4. **数据面**：使用 `raw-data/e3b-20261128-102154/e3b-gnvs/e3b.json` 的运行时值；
   独立重算 GNVS 字段偏移（与 E3b 脚本的 `0x465/0x469/0x499/0x78B` 一致）。

### 1.3 证据等级约定

- **L1**：文件行号、AML 字节偏移、JSON 字段值直接可复现。
- **L2**：路径闭合（所有调用点/所有输入字段均已枚举，且运行时值已核对）。
- **L3**：未采样/未证明，给出 falsify 方法。
- **L4**：已用具体测试排除。

---

## 2. 文本级穷举

### 2.1 常量与名字

| 模式 | 搜索范围 | 命中 | 结论 | 等级 |
|---|---|---:|---|---|
| `0x0E0004`（含 `0x000E0004`/`0x090E0004`，忽略大小写/前导零） | 14 个 `.dsl` | **0** | 无 E_4 描述符 | L1 |
| `GPP_E_4` | 14 个 `.dsl` | **0** | 无板级网络名注释 | L1 |
| `0x0144` / `0x144` | 14 个 `.dsl` | 9 处文本（7 处 GPCL/GPCH + 1 处 setup ID + 1 处表头长度） | 均非 pin | L1（§2.2） |
| `0x6F` | 14 个 `.dsl` | 17 处（DSDT 16 + SSDT-9 1） | 仅 1 处语义 GPE 值 | L1（§2.3） |
| `_AEI`（忽略大小写） | 14 个 `.dsl` | **0** | 无 GPIO event list | L1 |
| `GEN0` | 14 个 `.dsl` | **0** | 无 OEM AML 清 GEN 方法 | L1 |

> 说明：`0x0E0004` 的搜索同时覆盖 `0x000E0004`、`0x090E0004`、`0x0e0004`；
> 结果为空，不是“只搜了一个写法”。

### 2.2 `0x0144` 的逐处分类

DSL 中 `0x0144`/`0x144` 共 9 处文本；语义上分三类：

| 文件:行 | 上下文 | 判定 | 等级 |
|---|---|---|---|
| `DSDT.dsl:9961` | `GPCL` 行 1 第 6 列 `0x0144` | GPE STS 寄存器偏移，不是 pin | L1 |
| `DSDT.dsl:10027` | `GPCL` 行 7 第 6 列 `0x0144` | 同上 | L1 |
| `DSDT.dsl:10082` | `GPCL` 行 12 第 6 列 `0x0144` | 同上 | L1 |
| `DSDT.dsl:10161` | `GPCH` 行 1 第 6 列 `0x0144` | 同上（GPCH 非活动表，见 §4.3） | L1 |
| `DSDT.dsl:10205` | `GPCH` 行 5 第 6 列 `0x0144` | 同上 | L1 |
| `DSDT.dsl:10271` | `GPCH` 行 11 第 6 列 `0x0144` | 同上 | L1 |
| `DSDT.dsl:10304` | `GPCH` 行 14 第 6 列 `0x0144` | 同上 | L1 |
| `DSDT.dsl:90743` | BIOS setup 包 `"FunctionButton", 0x0144, ...` | setup 变量 ID，不是 pin | L1 |
| `SSDT-11.dsl:12` | 表头注释 `Length 0x00000144 (324)` | 表长度，不是 pin | L1 |

AML 层的 `0B 44 01`（AML 整数 324）共 8 处，其中 7 处落在 `GPCL`/`GPCH` 包内，
1 处落在 `"FunctionButton"` 字符串之后；逐字节上下文见 §3.4。

### 2.3 `0x6F` 的逐处分类

`0x6F` 在 DSDT 中出现 16 次、SSDT-9 中 1 次；只有 **1 处**是 GPE/GPIO 语义：

| 文件:行 | 上下文 | 判定 | 等级 |
|---|---|---|---|
| `DSDT.dsl:10440` | `GGPE()` 的 `Return (0x6F)` | **唯一的 0x6F GPE fallback** | L1 |
| `DSDT.dsl:3031` | `Offset (0x6F)` | 结构体偏移 | L1 |
| `DSDT.dsl:76410` | `HCIS` 中 `Arg0 == 0x6F` 与 `HTMI` 比较 | Intel HID/thermal 事件码 | L1 |
| `DSDT.dsl:83006` | `HCA9` 的 `Case (0x6F)` | EC/PSC 定时器命令 | L1 |
| `DSDT.dsl:50360/50548/92818/92900/...` | Buffer 数据字节 | 数据，不是操作数 | L1 |
| `SSDT-9.dsl:373` | Buffer `0xDA,0x00,0x6F,0x00` | 数据 | L1 |

> 结论：全表没有第二个 `Return(0x6F)` 或 `_PRW` 的 `0x6F` 字面量；
> `_PRW` 的 GPE 首参只有 `0x69/0x6D/0x72`（§7.1）。

---

## 3. AML 字节级穷举

### 3.1 32-bit 描述符模式

对 32 个 `.aml` 全文搜索（从偏移 36 开始即 AML 字节码区；数据表也一并搜索）：

| 模式 | 含义 | 命中 | 证据 |
|---|---|---:|---|
| `04 00 0E 09` | LE `0x090E0004` | **0** | L1 |
| `04 00 0E 00` | LE `0x000E0004` | **0** | L1 |
| `0C 04 00 0E 09` | `DWordOp` + `0x090E0004` | **0** | L1 |
| `0C 04 00 0E 00` | `DWordOp` + `0x000E0004` | **0** | L1 |
| `09 0E 00 04` | BE `0x090E0004` | **0** | L1 |
| `00 0E 00 04` | BE `0x000E0004` | **0** | L1 |
| `0C 00 00 0E 09` | `DWordOp` + `0x090E0000` | **0** | L1 |
| `0C 00 00 0E 00` | `DWordOp` + `0x000E0000` | 1 | `DSDT.aml:0x555B1`，`VMD0._ADR`，不是 GPIO（§3.4） |

> 关键：E_4 的 32-bit 描述符在整个 AML 中**没有任何字节级存在**，包括 Buffer、
> Package、`_CRS`、`_DSM`、`_PRW` 和数据表。

### 3.2 16-bit / 3-byte 片段

| 模式 | 含义 | 命中 | 证据 |
|---|---|---:|---|
| `04 0E` | `0x0E04` 片段 | **0** | L1 |
| `0E 04` | `0x0E04` 片段 | **1**：`SSDT-3.aml:0xFCD` | L1，假阳性 |
| `0B 44 01` | AML WordOp `0x0144` | **8**（DSDT） | L1（§3.4） |
| `0C 44 01 00 00` | AML DWordOp `0x00000144` | **0** | L1 |
| `44 01` | 原始 324 字节对 | DSDT 50 处 | 均不在 GPIO 描述符区间（§3.3） |

`SSDT-3.aml:0xFCD` 上下文：

```
00000FA0: ... 12 49 04 0E 0C FF FF FF FF ...
```

`12 49` 是 `PackageOp` + 包长度，`04 0E` 是包内元素编码；SSDT-3 本身没有任何
`GpioIo/GpioInt`（§4.1）。判定：**假阳性**。

### 3.3 GPIO 描述符区间与 pin list

对 DSDT.aml 解析 `0x8C`（GpioIo）/`0x8E`（GpioInt）Large Resource 描述符：
共 82 个候选区间；逐个检查区间内是否出现 `44 01`、`04 0E`、`01 00 44 01`
（count=1, pin=324）：

- `44 01` 落在 GPIO 描述符区间内：**0**
- `04 0E` 落在 GPIO 描述符区间内：**0**
- `01 00 44 01`：**0**

因此，“AML 的某个 GpioIo/GpioInt pin list 静态包含 324”被排除（L1/L2）。

> 备注：`0x8D` 在本 DSDT 中不是 GpioInt（其字节命中都是字符串/数据），
> GpioInt 的 tag 是 `0x8E`；`0x8C` 是 GpioIo。该结论来自对 `0x874F`、`0x40B6F`、
> `0x5538E` 等真实描述符的字节结构核对。

### 3.4 `0x0144` 的 8 处 AML WordOp

`DSDT.aml` 中 `0B 44 01` 的偏移与上下文：

| 偏移 | 上下文（hex） | 判定 |
|---|---|---|
| `0xA0F4` | `0C 00 00 6E 00 0A 10 0B A0 08 0A B4 0A 30 0B 44 01 0A 20` | `GPCL` 行 1：`0x006E0000, 0x10, 0x08A0, 0xB4, 0x30, 0x0144, 0x20` |
| `0xA17B` | `0C 00 00 6D 00 0A 18 0B 80 07 0A B4 0A 24 0B 44 01 0A 80` | `GPCL` 行 7 |
| `0xA1EA` | `0C 00 00 6A 00 0A 19 0B 80 08 0A B4 0A 2C 0B 44 01 0B 20 01` | `GPCL` 行 12 |
| `0xA292` | `0C 00 00 6E 00 0A 14 0B 90 07 0A C4 0A 30 0B 44 01 0A 20` | `GPCH` 行 1 |
| `0xA2EA` | `0C 00 00 6D 00 0A 18 0B A0 07 0A C4 0A 30 0B 44 01 0A A0` | `GPCH` 行 5 |
| `0xA371` | `0C 00 00 6B 00 0A 18 0B D0 06 0A C4 0A 28 0B 44 01 0B 40 01` | `GPCH` 行 11 |
| `0xA3B6` | `0C 00 00 6A 00 0A 0A 0B 80 07 0A C4 0A 2C 0B 44 01 0B 80 01` | `GPCH` 行 14 |
| `0x6C1B7` | `... 46 75 6E 63 74 69 6F 6E 42 75 74 74 6F 6E 00 0B 44 01 0A 03 ...` | `"FunctionButton"` setup 变量 ID |

> 7 处 GPCL/GPCH 的 `0x0144` 都是第 6 列（GPE STS 偏移），不是第 2 列（pad 数）
> 或 pin list。`0x6C1B7` 是 BIOS setup 包，不是 ACPI GPIO。

### 3.5 `_AEI` 与 `Return(0x6F)`

| 模式 | 命中 | 证据 |
|---|---:|---|
| `5F 41 45 49`（`_AEI`） | **0 / 32 个 AML** | L1 |
| `A4 0A 6F`（`Return (0x6F)`） | **1 / DSDT.aml:0xA578** | L1 |
| `A4 0B 6F 00`（`Return (0x006F)` WordOp） | **0** | L1 |

`DSDT.aml:0xA578` 位于 `GGPE` 方法体内（DSL `10440`），与 §5.1 一致。

### 3.6 `PINR` 名字计数

`DSDT.aml` 中 `PINR` 名字（`50 49 4E 52`）共 **31** 次：
1 次方法定义（`DSDT.dsl:56167`）+ **30 次调用**（§4.2）。
这与 E3b 脚本的 “PINR() group/pin pairs checked: 30” 独立吻合。

---

## 4. GPIO 资源全表

### 4.1 25 个 `GpioIo`/`GpioInt` 模板

DSL 中 `GpioInt`/`GpioIo` 只出现在 DSDT；SSDT 中 **0** 个（L1）。
按消费者分组（行号为 `.dsl`）：

| 消费者 | 行号 | 资源 | pin 来源 | 运行期 pin | 判定 |
|---|---|---|---:|---:|---|
| `BTH0._CRS` | 56030/56036/56054 | GpioIo/GpioInt/GpioIo | `GNUM(GBTK)` / `GNUM(GBTI)` | 4 / 0 | 非 E_4 |
| `I2C0.TPD0._INI` | 63549 | GpioInt (ExclusiveAndWake) | `GNUM(GPDI)` | 20 | 非 E_4 |
| `I2C0.TPL1._INI` | 63698 | GpioInt (Exclusive) | `GNUM(GPLI)` | 337 | 非 E_4 |
| `I2C1.TPD0._INI` | 63888 | GpioInt (ExclusiveAndWake) | `GNUM(GPDI)` | 20 | 非 E_4 |
| `I2C1.TPL1._INI` | 64037 | GpioInt (Exclusive) | `GNUM(GPLI)` | 337 | 非 E_4 |
| `I2C2.TPD0._INI` | 64227 | GpioInt (ExclusiveAndWake) | `GNUM(GPDI)` | 20 | 非 E_4 |
| `I2C2.TPL1._INI` | 64376 | GpioInt (Exclusive) | `GNUM(GPLI)` | 337 | 非 E_4 |
| `I2C3.TPD0._INI` | 64566 | GpioInt (ExclusiveAndWake) | `GNUM(GPDI)` | 20 | 非 E_4 |
| `I2C3.TPL1._INI` | 64715 | GpioInt (Exclusive) | `GNUM(GPLI)` | 337 | 非 E_4 |
| `SPI1.FPNT._CRS` | 64950/64966/64975 | GpioIo/GpioInt/GpioIo | `GNUM(GFPS)`；`GNUM(GFPI)`；`GNUM(GFPI)` | 0 / 323 / 323 | 非 E_4 |
| `SPI2.FPNT._CRS` | 65138/65154/65163 | 同上 | 同上 | 0 / 323 / 323 | 非 E_4 |
| `SPI1.SPFD._CRS` | 73021/73030/73036/73045/73051/73060 | GpioIo ×5 + GpioInt | 静态 `0x8F`、`0x8D`、`0x165`、`0x0`、`0x1` | 非 324 | 非 E_4 |
| `DSC0..5._CRS` | 57058..57945 | GpioIo (OutputOnly) | `PINR(CnPm, CnGm)` | §4.2 | 非 E_4 |
| `FLM0..5._CRS` | 62002..62817 | GpioIo (OutputOnly) | `PINR(FnGP, FnGG)` | §4.2 | 非 E_4 |
| `PINR` 模板 | 56171 | GpioIo（`0xFFFF` 占位） | `CreateWordField(...,0x17)` | 动态 | 辅助模板 |
| `VPIN` 模板 | 56187 | GpioIo（`0xFFFF` 占位） | `Store(Arg0, PINV)` | 动态 | 辅助模板 |

**关键点：**
- 所有设备 `_CRS` 的 pin list 占位都是 `0x0000`、`0x0008` 或 `0xFFFF`；运行期由
  `GNUM()`（返回 pin 号）或 `PINR()`（返回 GpioIo 资源，pin=GINF(group,6)+pad）
  覆盖，不是静态 324。`FPNT` 的 `0x0008` 在 `SPIN` 字段上被 `GNUM(GFPS)` 覆盖
  （`DSDT.dsl:64982/64990`）。
- `SPFD` 是唯一带静态非零 pin 的设备（`0x8F/0x8D/0x165`），但都不是 324。
- `FPNT` 的指纹 IRQ 是 `GFPI=0x090E0003`（GPP_E_3），不是 E_4。
- `TPD0/TPL1` 的 IRQ 是 `GPDI=GPP_B_20` / `GPLI=GPP_E_17`，不是 E_4。

### 4.2 `PINR` 30 对（运行期值）

来源：`e3b-gnvs/e3b.json` → `pinr_pairs`；偏移由独立解析 `Field(GNVS)` 复核
（`C<i>P<j>` @ `0x499 + i*0x28 + j`，`C<i>G<j>` @ +4；`F<i>GP` @ `0x78B + i*0x1B`，
`F<i>GG` @ +1，16-bit）。

| 对 | pin | group | 对 | pin | group |
|---|---:|---:|---|---:|---:|
| C0P0/C0G0 | 0 | 0 | C3P0/C3G0 | 22 | 8 |
| C0P1/C0G1 | 0 | 0 | C3P1/C3G1 | 11 | 8 |
| C0P2/C0G2 | 0 | 0 | C3P2/C3G2 | 0 | 0 |
| C0P3/C0G3 | 0 | 0 | C3P3/C3G3 | 0 | 0 |
| C1P0/C1G0 | 13 | 7 | C4P0/C4G0 | 22 | 8 |
| C1P1/C1G1 | 15 | 7 | C4P1/C4G1 | 11 | 8 |
| C1P2/C1G2 | 0 | 0 | C4P2/C4G2 | 0 | 0 |
| C1P3/C1G3 | 0 | 0 | C4P3/C4G3 | 0 | 0 |
| C2P0/C2G0 | 22 | 8 | C5P0/C5G0 | 22 | 8 |
| C2P1/C2G1 | 11 | 8 | C5P1/C5G1 | 11 | 8 |
| C2P2/C2G2 | 0 | 0 | C5P2/C5G2 | 0 | 0 |
| C2P3/C2G3 | 0 | 0 | C5P3/C5G3 | 0 | 0 |
| F0GP/F0GG | 5 | 8 | F3GP/F3GG | 3 | 8 |
| F1GP/F1GG | 3 | 8 | F4GP/F4GG | 3 | 8 |
| F2GP/F2GG | 18 | 8 | F5GP/F5GG | 3 | 8 |

- `matches g14/pin4`: **0**（L1）。
- 这些是**静态调用全集**；实际 `DSC0..5` 的 PINR 调用还受 `CnGP`（pin 数）门控
  （例：`C0GP=0` → DSC0 不生成 GPIO 资源；`C1GP=2` → DSC1 只生成 2 个）。
  门控只会减少调用，不会引入 (14,4)。
- 30 对覆盖 **12 个 `_CRS`**（6 个 C 通道设备 + 6 个 F 通道设备），
  **不覆盖** `BTH0/TPD0/TPL1/FPNT/SPFD` 的 `_CRS`；后者由 §4.1/§4.3 覆盖。

### 4.3 `GNUM` 消费者与 GNVS 描述符

`GNUM(x)` = `GINF(GGRP(x), 6) + GNMB(x)`，即 `GPCL[group][6] + pin`。
`GINF` 在 `PCHS == PCHL` 时用 `GPCL`，否则用 `GPCH`（`DSDT.dsl:10377-10391`）。
本机 `PCHS=2`（PNVA，E3b JSON）、`PCHL=2`（`DSDT.dsl:9461`）→ **GPCL 活动**。

| 描述符字段 | GNVS off | 运行值 | 解码 | 消费者 |
|---|---:|---:|---|---|
| `GFPS` | 0x465 | `0x00000000` | pin 0（未设置） | `FPNT._CRS` GpioIo |
| `GFPI` | 0x469 | `0x090E0003` | **GPP_E_3**（323） | `FPNT._CRS` GpioInt / `_INI` SHPO |
| `WBBR` | 0x46D | `0x090B000A` | GPP_C_10（266） | 本 DSDT 未引用 |
| `GBTK` | 0x471 | `0x09000004` | GPP_B_4（4） | `BTH0._CRS` GpioIo / `_INI` SHPO |
| `GBTI` | 0x475 | `0x00000000` | 未设置 | `BTH0._CRS` GpioInt |
| `GPDI` | 0x479 | `0x09000014` | GPP_B_20（20） | `TPD0._INI` GpioInt |
| `GPLI` | 0x47D | `0x090E0011` | **GPP_E_17**（337） | `TPL1._INI` GpioInt |

`GPCL[14]`（`DSDT.dsl:10097-10106`）：

```
0x006A0000, 0x19(25 pads), 0x0A70, 0xBC, 0x40, 0x014C, 0x0140(base 320)
```

因此 `GNUM(0x090E0004)` 若被调用会得到 `0x140+4 = 0x144 = 324`；但**没有任何调用**
（§5）。`GPCH[14]` 是 `0x0A` pads、base `0x180`，但 `PCHS==PCHL` 使其不活动。

### 4.4 `SPFD` 的静态 pin

`SPFD._CRS`（`DSDT.dsl:73008-73075`）是唯一带静态 pin list 的设备：

- GpioIo Shared input: `0x008F`（143）
- GpioIo Exclusive output: `0x008D`（141）、`0x0165`（357）
- GpioIo（VGPO）: `0x0000`、`0x0001`
- GpioInt Edge ActiveLow Shared: `0x008F`（143）

无 324。`SPFD` 还受 `CVFS != 0` 门控（`DSDT.dsl:72990`），可能根本不存在。

---

## 5. Helper 调用图

### 5.1 `GGPE`（`DSDT.dsl:10431-10464`）

```
If (group/dword 不在 (GEI0,GED0)||(GEI1,GED1)||(GEI2,GED2))
    Return (0x6F)
Else
    Return ((index - dword)*0x20 + pin)
```

- 运行值 `GEI=[2,3,5]`、`GED=[0,0,0]`（PNVA；E3b JSON `addresses.gei/ged`）。
- group 14 / dword 0 不在列表中 → `GGPE(0x090E0004)` **会**返回 `0x6F`。
- 但全部 8 个调用点的实参只有 `PSWP/PSW2/WLWK/WWKP`（`DSDT.dsl:8519/8533/8538/8550/8561/8572/8583/8594`）；
  **没有 E_4**。
- `GGPE` 还被 7 个 `PPRW()` 方法调用（`DSDT.dsl:8517-8598`），结果进入
  `GPRW(GGPE(x),4)` 的 `_PRW`。这是 ACPI 侧唯一产生 `0x6F` 的路径。

**地址对照（若调用存在会落到哪里）：**

- `GADR(14,2) + 4*0x10 = 0xFD000000 + 0x6A0000 + 0x0A70 + 0x40 = 0xFD6A0AB0`
  → E3b 观测的 `PADCFG0`（`0x00080102`）。
- `GADR(14,5) + 0*4 = 0xFD000000 + 0x6A0000 + 0x014C = 0xFD6A014C`
  → E3b 观测的 `GPI_GPE_STS`（bit4=1）。
- `GADR(14,3) + 0*4 = 0xFD000000 + 0x6A0000 + 0x00BC = 0xFD6A00BC`
  → E3b 观测的 `HOSTSW_OWN`。
- `GADR(14,5) + 0x20 + 0*4 = 0xFD6A016C` → `GPI_GPE_EN`（bit4=1）。

这些地址与 E3b 的观测一一对应，但调用图中**没有任何一个**以 E_4 为实参；
因此“地址对得上”不等于“AML 调用了它”。

**判定：** `0x6F` 是“非 direct group 的共享 GPE 映射”，不是 E_4 的引用。
`GGPE(E_4)=0x6F` 是**未被调用的可能性**，不能反推 AML 正在服务 E_4（L2）。

### 5.2 `SHPO` / `SGRA` / `SGWP` / `GGPO`

| Helper | 定义 | 调用点（实参） | E_4? |
|---|---|---|---|
| `SHPO` | 10705-10730 | `_INI`：`GBTI/GBTK/GPDI/GPLI/GFPI/GFPS`；SSDT-5：`WAKG/PSWP/WLWK/WWKP/PSW2`；SSDT-2：`P0WK..P3WK` | 否 |
| `SGRA` | 10748-10767 | `GPDI`（4 个 `_INI`）、`GPI1`（SSDT-5 PON/POFF）、`GPLI`（SSDT-5） | 否 |
| `SGWP` | 10769-10789 | **0 个调用点** | 否 |
| `GGPO` | 10732-10746 | **0 个调用点** | 否 |

`SHPO` 的语义是写 `HOSTSW_OWN`（`GADR(group,3)+dword*4`，bit `pin%32`），
不是写 `GEN`；`SGRA` 写 `PADCFG0` bit20（`Field` 偏移 20、宽度 1；具体字段名
按 PADCFG0 定义核对），也不是 `GEN`。
本表没有 `GEN0` 方法（§2.1），所以 **OEM AML 没有清 E_4 GEN 的路径**（L1/L2）。

### 5.3 `CAGS` / `ISME`

| Helper | 定义 | 调用点（实参） | E_4? |
|---|---|---|---|
| `CAGS` | 10791-10813 | `SSDT-5 AL6F`：`PSWP/WLWK/WWKP/PSW2`；`SSDT-2 P0L6..P3L6`：`P0WK..P3WK` | 否（PSWP 等已排除；P*WK 见 §6.4） |
| `ISME` | 10820-10850 | 同上 | 否（同上） |

`CAGS` 只清 `GPI_GPE_STS` 的对应 bit；`ISME` 读 `STS & GEN`。
`_L6F` 的调用链因此在 E_4 上没有 `CAGS`（L2；前提是 P*WK ≠ E_4，见 §6.4）。

### 5.4 `SGOV` / `GGIV`

| Helper | 定义 | 调用点（实参） | E_4? |
|---|---|---|---|
| `SGOV` | 10596-10615 | `P0WK..P3WK`（P*EW）、`GBTK`（BTRK）、`WLRS`、`BLST`、`PRST/WFCP/WBRS`（PDRC）等 | 否 |
| `GGIV` | 10555-10575 | `TPD1/TPD2`（TPD0 `_INI`）、SSDT-9 `0x0908000F`/`0x09020010` | 否 |

`SGOV` 写 `PADCFG0` bit0（输出值），不是 `GEN`。`GGIV` 读 `PADCFG0` bit1
（`Field` 偏移 1、宽度 1；具体字段名按 PADCFG0 定义核对）。

### 5.5 `PINR` / `GPPI` / `AGPN`

- `PINR`（56167-56181）：`GINF(Arg1,6)+Arg0` → `CreateWordField(GPIR,0x17,PINF)`，
  返回 **GpioIo**（pin 号，不是描述符）。30 个调用点 = §4.2。
- `GPPI`（56210-56220）：把 4 个字节拼成 dword，返回整数；不生成 ACPI 资源。
  30 个调用点：`DSC0..5._DSM` 的 `C*` 对 + `FLM0..5._DSM` 的 `F*` 对。
- `AGPN`（56539-56546）：`(group<<16)|pin` → `GNUM`；只在 `GPPI` 的 `F*` 路径调用
  （62055/62229/62376/62523/62670/62817），运行值 `F*GP/F*GG` 均非 (14,4)。

### 5.6 其他 helper

- `GPC0/SPC0/SRXO/GPC1/SPC1/GGII/SGII/GPMV`：`GPC0/SPC0/SPC1/GGII/SGII/GPMV`
  **0 个调用点**；`SRXO` 只用于 `GPLI`（4 处）；`GPC1` 只被 `INUM` 调用。
- 因此没有“直接写 PADCFG0 的 AML 常量路径”。

---

## 6. GNVS / SANV 数据面

### 6.1 GNVS 全量扫描

E3b 脚本 `scripts/e3b_gnvs_probe.py:779`：

```python
for off in range(0, len(whole) - 3):      # 逐字节，非 4 字节对齐
    v = u32(whole, off)
    if (v & 0x00FFFFFF) == 0x000E0004:
        hits.append(...)
```

- `whole = GNVS[0x59AED000 .. +0xABD]`，2749 B。
- 结果：`e3b-gnvs/e3b.json` → `target_scan: []`，`e3b.txt` 第 73 行
  “0 hit(s)”。
- 该扫描覆盖 `PSWP(0x95B)`、`PSW2(0x961)`、`WLWK(0x9A3)`、`WWKP(0x970)`、
  `GPLR(0x978)`、`GPI1(0x97C)` 等所有 32-bit 字段，以及未命名/保留字节。
- 结论：**GNVS 中没有任何 32-bit 值等于 `0x??0E0004`**（L1，运行时快照）。

### 6.2 AML 不写这些 GNVS 字段

对 `GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI/GPLR/GPI1/PSWP/PSW2/WLWK/WWKP/P0WK..P3WK/C*P*/F*GP`
搜索 `Store (..., FIELD)` / `Index(..., FIELD)` 写入：**0**（L1）。
这些值是 BIOS 在把 ACPI 交给 OS 前写入的；AML 只读。

### 6.3 `PINR` 8-bit 对

E3b 脚本 `scripts/e3b_gnvs_probe.py:794-821` 读取 30 对：
`C<i>P<j>` @ `0x499+i*0x28+j`，`C<i>G<j>` @ +4；`F<i>GP` @ `0x78B+i*0x1B`，
`F<i>GG` @ +1（16-bit）。
独立解析 `Field(GNVS)` 复核了这些偏移（总长 0xABD 与 OperationRegion 长度一致）。
结果见 §4.2：**0 个 (14,4)**。

### 6.4 SANV：唯一未采样的 ACPI 变量

`SANV` 基址 `0x59B26098`，长度 `0x1BC`（`DSDT.dsl:561-666`）。E3b 只解码了
`CPRT=0`、`HGMD=0`；以下字段**没有原始字节**：

| 字段 | SANV off | 绝对地址 | 用途 | 当前值 |
|---|---:|---:|---|---|
| `CPRT` | 0x18C | 0x59B26224 | `_L6F` 的 P*L6 总门控 | **0**（L1） |
| `HGMD` | 0x88 | 0x59B26120 | `AL6F` 的 PSWP 门控 | **0**（L1） |
| `SGGP` | 0x8A | 0x59B26122 | PEG0 wake 模式 | 未知 |
| `P1GP` | 0x97 | 0x59B2612F | PEG1 wake 模式 | 未知 |
| `P2GP` | 0xA4 | 0x59B2613C | PEG2 wake 模式 | 未知 |
| `P3GP` | 0xB1 | 0x59B26149 | PEG3 wake 模式 | 未知 |
| `P3WK` | 0xBE | 0x59B26156 | PEG3 wake GPIO 描述符 | 未知 |
| `P0WK` | 0x101 | 0x59B26199 | PEG0 wake GPIO 描述符 | 未知 |
| `P1WK` | 0x105 | 0x59B2619D | PEG1 wake GPIO 描述符 | 未知 |
| `P2WK` | 0x109 | 0x59B261A1 | PEG2 wake GPIO 描述符 | 未知 |

**影响分析：**
- 若 `P0WK..P3WK` 中任何一个等于 E_4：
  - `P0L6..P3L6`（SSDT-2 1517-1557）会 `ISME`/`SHPO`/`CAGS` E_4；但这些方法被
    `_L6F` 的 `CPRT==1` 门控，而 **CPRT=0** → 当前不执行（L2）。
  - `P0EW..P3EW`（SSDT-2 1612-1824）会在 PEG 电源切换时 `SGOV/SHPO` E_4；
    还需 `WKEN` 与 `SGGP/P1GP/...==1`，且 PEG 设备存在。当前未观测到该路径
    运行；它也不会 `CAGS`，不能解释 STS 被清（L3）。
- 因此 SANV 是“运行时引用”的**唯一 ACPI 数据缺口**；概率低，但必须用只读读取关闭
  （§9.1）。

### 6.5 `GPLR` / `GPI1` / `PSWP` 等

- `GPLR` @ 0x978、`GPI1` @ 0x97C、`PSWP` @ 0x95B、`PSW2` @ 0x961、
  `WLWK` @ 0x9A3、`WWKP` @ 0x970：全部在 GNVS 内，已被 §6.1 的逐字节扫描覆盖。
- 扫描只能证明“不等于 E_4”，不能给出具体值（E3b 未解码这些字段）。
- D 报告称 `GPLR=0x090E0006`（GPP_E_6），但该值不在本次 E3b JSON 中；
  本报告只采用“≠E_4”这一可复现结论（L1），不把 D 的数值当独立证据。

---

## 7. `_PRW` / `_L6F` / `_DSM` / `_STA` / `_INI`

### 7.1 `_PRW`

全部 `_PRW`（DSDT + SSDT-2/4）都是 `GPRW(...)` 或 `PPRW()`：

| 例子 | 文件:行 | 返回 |
|---|---|---|
| `AWAC._PRW` | DSDT:9289 | `GPRW(0x72, 4)` |
| `GLAN._PRW` | DSDT:12431 | `GPRW(0x6D, 4)` |
| `XHCI._PRW` | DSDT:12528 | `GPRW(0x6D, DUWS)` / `GPRW(0x6D, 4)` |
| `PXSX._PRW`（RP01） | DSDT:14064 | `PPRW()` 或 `GPRW(0x69,4)` |
| `SSDT-2` PXSX | SSDT-2:372 等 | `GPRW(0x69,4)` |

- 全表 `GPRW(0x..)` 首参统计：**0x69 ×83、0x6D ×11、0x72 ×1**；**没有 0x6F**（L1）。
- 7 个 `PPRW()` 定义（`DSDT.dsl:8517-8598`）返回
  `GPRW(GGPE(PSWP/PSW2/WLWK/WWKP),4)`；由于这些 descriptor 的 group 不在
  `GEI={2,3,5}`，`GGPE` 会返回 `0x6F`。这是 ACPI 侧唯一“0x6F 进入 `_PRW`”的路径。
- 它只涉及 WiFi/WWAN wake pin，不涉及 E_4（L2）。

### 7.2 `_L6F`（`DSDT.dsl:28729-28770`）

```
_L6F:
  If (CondRefOf(\_GPE.AL6F)) AL6F()
  If (CPRT == 1) {
      If (SGGP == 1) P0L6()
      If (P1GP == 1) P1L6()
      If (P2GP == 1) P2L6()
      If (P3GP == 1) P3L6()
  }
```

- `CPRT=0`（§6.4）→ **P0L6..P3L6 全部跳过**（L1/L2）。
- `AL6F` 仍会被调用（`CondRefOf` 为真，SSDT-5 2905-2946）。
- `AL6F` 只处理：
  - `PSWP`（且 `HGMD != 2`）
  - `WLWK`
  - `WWKP`
  - `PSW2`
  每个都是 `ISME → SHPO(...,1) → Notify → CAGS`；**没有 E_4**。
- 全表 `_L6F` 只有 1 个；`_E6F` 0 个（L1）。

### 7.3 `P0L6..P3L6`（SSDT-2:1517-1557）

- 每个方法：`If (ISME(PnWK)) { SHPO(PnWK,1); Notify(PEGn,2); CAGS(PnWK) }`。
- 不含 E_4 字面量；唯一可能的 E_4 来自 `PnWK` 的 SANV 值（§6.4）。
- 由于 `CPRT=0`，当前 `_L6F` 不会调用它们（L2）。

### 7.4 `_DSM`

- DSDT 共 136 个 `_DSM`；SSDT 共 19 个。
- 关键字（`GGPE/GPRW/_PRW/Gpio/GNUM/PINR/SHPO/CAGS/ISME/0x6F/...`）只在
  `DSC0..5._DSM` / `FLM0..5._DSM` 命中 **30 个 `GPPI` 调用**（C*/F* 对）；
  其余 `_DSM` 0 命中（L1）。
- 没有任何 `_DSM` 返回 `GpioInt/GpioIo` 资源，也没有 `_DSM` 引用 `_PRW`/`0x6F`。
- `DSC0._DSM`（57124-57170）的 `GPPI(C0F0, (0x20*C0G0)+C0P0, ...)` 是**整数**
  （pin 描述符信息），不是 ACPI 资源；运行值 C0P0/C0G0 非 (4,14)。

### 7.5 `_STA` / `_INI`

- `_STA`：无任何 GPIO helper 调用（L1）。
- `_INI`：只有
  - `BTH0`：`SHPO(GBTI/GBTK,1)`
  - `TPD0`（4 个）：`GNUM(GPDI)`、`SHPO(GPDI,1)`、`SGRA(GPDI,1)`、`GGIV(TPD1/TPD2)`
  - `TPL1`（4 个）：`GNUM(GPLI)`、`SHPO(GPLI,1)`
  - `FPNT`（2 个）：`SHPO(GFPI/GFPS,1)`
  全部是 GNVS 描述符，非 E_4（L1）。
- `GPI0` 设备本身只有 `_HID/_CRS/_STA`，**没有 `_AEI`、没有 `_DSM`、没有 `_INI`**
  （`DSDT.dsl:22192-22306`）。

---

## 8. 结论分层

| 等级 | 结论 | 依据 |
|---|---|---|
| **L1** | 14 个 DSL / 32 个 AML 中没有 `0x0E0004`、`0x000E0004`、`0x090E0004`、`GPP_E_4` 的文本或字节模式 | §2.1/§3.1 |
| **L1** | 没有 `_AEI`；没有 `GpioInt/GpioIo` pin list 含 324；没有 `Return(0x6F)` 第二处 | §3.3/§3.5 |
| **L1** | 25 个 GPIO 模板的 pin 来源全部是 6 个被使用的 GNVS 描述符（`WBBR` 未引用）、30 个 PINR 对、或静态 `0x8F/0x8D/0x165/0/1` | §4.1/§4.2 |
| **L2** | 所有 ACPI 可计算输入在 E3b 快照下均不解析为 (14,4)；`GGPE(E_4)` 没有被调用 | §4/§5/§6 |
| **L2** | `_L6F` 的 AL6F/P*L6 列表不含 E_4；`CPRT=0` 使 P*L6 不执行；AML 没有 `GEN0`，因此 ACPI 没有清 E_4 GEN 的路径 | §5/§7 |
| **L3** | SANV `P0WK..P3WK` 可能等于 E_4；若等于，P*EW 路径可能在 PEG 电源切换时写 E_4 的 PADCFG0（不是 CAGS） | §6.4；需 §9.1 读取 |
| **L3** | 固件/SMM/EC/OS 驱动可能直接写 E_4 的 PADCFG/GEN，绕过 ACPI；本追踪不能排除 | §8.1 |
| **L3** | 运行时 AML overlay/补丁（OpenCore）可能引入 OEM 表中没有的 E_4 引用 | §8.1；需 §9.4 |
| **L4** | “ACPI 表中存在 E_4 的直接/间接引用” | §2/§3/§4/§5 的穷举均为 0 |

### 8.1 不能证明“不存在运行时引用”的部分

本报告的“无引用”限定为 **ACPI 命名空间 + 捕获的 OEM 表 + E3b 快照的 GNVS/SANV 可读字段**。
以下不在该范围内：

1. **SANV `P0WK..P3WK`**：未被 E3b 采样；若等于 E_4，SSDT-2 的 P*EW 路径可在
   PEG 电源切换时写 E_4 的 `PADCFG0`（`SGOV`）和 `HOSTSW_OWN`（`SHPO`）。
   它不调用 `CAGS`，所以即使发生也不能解释 STS 被清；但必须读取关闭。
2. **固件/SMM/EC**：BIOS 在 boot 时可直接写 GPIO MMIO；SMM 可在运行时写。
   ACPI 追踪无法看到 SMM 代码。
3. **OS 驱动**：Linux `pinctrl-tigerlake` / `gpio` 驱动可在没有 ACPI 引用的前提下
   配置任意 pad；本追踪不能排除。
4. **运行时 AML**：OpenCore 可能 drop/rename/patch 表；当前捕获是 OEM 表
   （DSDT SHA 与预期一致），但运行时若加载了额外 SSDT，需要重新枚举。
5. **未捕获的 SSDT**：本目录有 11 个 SSDT，XSDT 有 28 个表项；若运行时少了/多了表，
   需要 `acpidump` 重新确认。

### 8.2 什么会 falsify 本结论

- 在 `Captures/.../ACPI/` 之外发现一个未捕获的 SSDT，含 `GPP_E_4`/`0x090E0004`。
- 运行时 `/sys/firmware/acpi/tables/dynamic/` 出现含 E_4 的 overlay。
- 读取 SANV `P0WK..P3WK` 得到 `0x090E0004` 或 `0x000E0004`。
- 在 AML 中发现本报告未覆盖的编码（例如把 descriptor 拆成两个 16-bit 存储再拼接）；
  目前未发现这种代码路径。
- 运行时 GNVS 被 SMM 改成 `PSWP=E_4`（E3b 快照为 0 命中；需二次读取）。

---

## 9. 只读验证建议（不执行硬件写）

### 9.1 读取 SANV `P0WK..P3WK`（最高优先级）

在 Linux rescue 环境用现有 `e3b_gnvs_probe.py` 的 `/dev/mem` 只读 reader，或独立脚本：

```python
import mmap, os, struct
SANV = 0x59B26098
fields = {"P3WK":0x0BE, "P0WK":0x101, "P1WK":0x105, "P2WK":0x109,
          "CPRT":0x18C, "SGGP":0x08A, "P1GP":0x097, "P2GP":0x0A4, "P3GP":0x0B1}
with open("/dev/mem","rb") as f:
    m = mmap.mmap(f.fileno(), 0x2000, offset=SANV & ~0xFFF, access=mmap.ACCESS_READ)
    base = SANV & 0xFFF
    for n,o in fields.items():
        v = struct.unpack_from("<I", m, base+o)[0] if o+4 <= 0x2000-base else None
        print(n, hex(v) if v is not None else "out")
```

判定：若任一 `PnWK & 0x00FFFFFF == 0x000E0004`，则 §8 的 L3 升级为“存在 ACPI
数据面引用”；否则关闭该缺口。

### 9.2 AML 字节搜索（可重复）

```python
import glob, os
pats = {
 "0x090E0004_LE": bytes.fromhex("04000e09"),
 "0x000E0004_LE": bytes.fromhex("04000e00"),
 "DWordOp_090E0004": bytes.fromhex("0c04000e09"),
 "DWordOp_000E0004": bytes.fromhex("0c04000e00"),
 "0E04_frag": bytes.fromhex("040e"),
 "0144_wordop": bytes.fromhex("0b4401"),
 "_AEI": b"_AEI",
}
for f in sorted(glob.glob("*.aml")):
    b=open(f,"rb").read()
    for n,p in pats.items():
        i=b.find(p)
        while i!=-1:
            print(f"{os.path.basename(f)} {n} @0x{i:X}")
            i=b.find(p,i+1)
```

预期：`0x090E0004_LE`、`0x000E0004_LE`、`DWordOp_*`、`_AEI` 均为 **0**；
`0144_wordop` 在 DSDT 有 8 处（§3.4）；`0E04_frag` 仅 SSDT-3 `0xFCD`。

### 9.3 `_AEI` / GPIO 描述符解析

- 搜 `5F 41 45 49`（`_AEI`）应为 0。
- 解析 `0x8C`/`0x8E` Large Resource：pin table offset 在描述符内，pin count + 2B/pin；
  检查是否含 324。
- 本报告脚本：`E3B-INVESTIGATION/agents/scratch/C2/aml_scan.py`、
  `gpio_spans2.py`（只读，输出偏移）。

### 9.4 运行时 ACPI 表盘点

在 Linux 上：

```bash
ls -l /sys/firmware/acpi/tables/
ls -l /sys/firmware/acpi/tables/dynamic/ 2>/dev/null
sudo acpidump -b -o /tmp/acpi && ls /tmp/acpi
```

对比 DSDT SHA256 与 `b97a49fa...`；确认没有额外的 SSDT overlay 含 E_4。

### 9.5 GNVS/SANV 二次读取

用 §9.1 的 reader 读取完整 GNVS `0xABD` 与 SANV `0x1BC` 两次（间隔数秒），
逐字节 diff；若 `PSWP/PSW2/WLWK/WWKP` 或 `P0WK..P3WK` 变化，说明 SMM/BIOS 在
运行时写入，需要重新评估。

### 9.6 不建议的动作

- 不执行 `GEN0(0x000E0004)`、`CAGS(0x000E0004)`、`SHPO(0x000E0004)`。
- 不写 PADCFG/GPI_GPE_STS/GPI_GPE_EN。
- 不安装新 SSDT、不改 EFI/config.plist、不重启。

---

## 10. 与既有报告的一致/差异

| 报告 | 一致 | 补充/差异 |
|---|---|---|
| **B（ACPI call chain）** | `_L6F→AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2`；`CAGS` 只清 STS；`SHPO` 写 HOSTSW_OWN；无 OEM AML 写 GEN | 本报告补充：**全表无 `GEN0`**；`_L6F` 的 `P*L6` 受 `CPRT==1` 门控而 **CPRT=0**；`_AEI` 为 0；GPIO 资源全表 0 个 E_4 |
| **D（GNVS/device mapping）** | `PINR` 30 对；`g14p4` 未被任何 `_CRS` 直接引用；`GGPE` fallback 0x6F | 本报告补充：30 对覆盖 **12 个 `_CRS`** 而非全部；GNVS 全量扫描是逐字节（非对齐）；**SANV `P0WK..P3WK` 未采样**是新的缺口 |
| **Brief §3** | `PINR` 30 对、`group=14,pin=4` 0 命中；GNVS 全量 0 命中 | 本报告独立复核了偏移（`0x499/0x78B`）与 AML 名字计数（31 = 1+30）；补充 `0x0144` 的 8 处 AML 上下文分类 |
| **A（GPIO mapping）** | `GPCL[14]` base 320、25 pads、GPE STS 0x14C | 本报告补充 `GPCH[14]` 为非活动备选（10 pads/base 0x180），`PCHS=PCHL=2` 使 GPCL 活动 |

---

## 附录 A：关键行号/偏移索引

| 项目 | 位置 |
|---|---|
| `GINF` | `DSDT.dsl:10377-10391` |
| `GADR` | `DSDT.dsl:10401-10406` |
| `GNUM` | `DSDT.dsl:10408-10413` |
| `INUM` | `DSDT.dsl:10415-10418` |
| `GGRP`/`GNMB` | `DSDT.dsl:10420-10429` |
| `GGPE` / `Return(0x6F)` | `DSDT.dsl:10431-10464` / `10440`；AML `0xA578` |
| `SHPO` | `DSDT.dsl:10705-10730` |
| `SGRA` | `DSDT.dsl:10748-10767` |
| `SGWP`（0 调用） | `DSDT.dsl:10769-10789` |
| `GGPO`（0 调用） | `DSDT.dsl:10732-10746` |
| `CAGS` | `DSDT.dsl:10791-10813` |
| `ISME` | `DSDT.dsl:10820-10850` |
| `SGOV` | `DSDT.dsl:10596-10615` |
| `GGIV` | `DSDT.dsl:10555-10575` |
| `PINR` | `DSDT.dsl:56167-56181`；AML 名字 31 次 |
| `GPPI` | `DSDT.dsl:56210-56220` |
| `GPCL` / `GPCL[14]` | `DSDT.dsl:9941-10140` / `10097-10106` |
| `GPCH[14]` | `DSDT.dsl:10298-10306` |
| `PCHL` | `DSDT.dsl:9461` |
| `_L6F` | `DSDT.dsl:28729-28770`；AML `0x1E04C` |
| `AL6F` | `SSDT-5.dsl:2905-2946` |
| `P0L6..P3L6` | `SSDT-2.dsl:1517-1557` |
| `P0EW..P3EW` | `SSDT-2.dsl:1612-1824` |
| `GPRW` | `DSDT.dsl:25750-25768` |
| `PPRW` 定义 | `DSDT.dsl:8517-8598` |
| `GPI0` | `DSDT.dsl:22192-22306`（仅 `_HID/_CRS/_STA`） |
| `GPI0._CRS` group14 基址 | `DSDT.dsl:22252`（`LPCB+0x6A0000`） |

## 附录 B：E3b 运行时值引用

- GNVS 字段值：`raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt:44-51`；
  JSON `decode`。
- `target_scan: []`：`e3b-gnvs/e3b.json`；文本 `e3b.txt:73`。
- PINR 30 对：`e3b-gnvs/e3b.json` → `pinr_pairs`；文本 `e3b.txt:75`。
- `GEI=[2,3,5]`、`GED=[0,0,0]`：`e3b-gnvs/e3b.json` → `addresses.gei/ged`。
- `CPRT=0`、`HGMD=0`：`e3b.txt:42`。
- DSDT SHA256：`e3b.txt:8-9`；与本地 `DSDT.aml` 一致。

## 附录 C：可复现命令（只读）

```bash
cd Captures/SysReport-20261127-0451/ACPI
grep -n -i -E "0x0*0?E0004|0x090E0004" *.dsl                    # 0
grep -n -i "GPP_E_4" *.dsl                                      # 0
grep -n -i "_AEI" *.dsl                                         # 0
grep -n -E "0x0*144\b" *.dsl                                    # 7 GPCL/GPCH + 1 setup + 1 header
grep -n -E "0x0*6F\b" *.dsl                                     # 仅 10440 为 GPE 语义
python3 ../../../E3B-INVESTIGATION/agents/scratch/C2/aml_scan.py
python3 ../../../E3B-INVESTIGATION/agents/scratch/C2/gpio_spans2.py
```

> 脚本路径相对于 `Captures/SysReport-20261127-0451/ACPI/`；实际绝对路径见
> `E3B-INVESTIGATION/agents/scratch/C2/`。

---

**报告结束。** 本报告只读，未修改任何 ACPI/EFI/BIOS 文件，未执行硬件寄存器写。
