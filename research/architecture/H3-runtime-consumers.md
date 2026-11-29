# H3 — ACPI / runtime consumer investigation (GPP_E_4 / GPE 0x6F)

> **只读**。本轮未修改任何 ACPI/EFI/BIOS/SSDT 文件，未执行硬件寄存器写，未重启，未进入 Linux。
> 所有命令均为本地文件读取/解析；E3/E3b 数据来自既有 raw-data。
> 证据等级：**L1** 直接观测（文件/行/字节偏移/URL）；**L2** 高置信推断（多源闭合）；
> **L3** 假设（给出 falsifier）；**L4** 已排除（给出测试）。
>
> 范围：`Captures/SysReport-20261127-0451/ACPI/` 全部 `.dsl`/`.aml`、E3/E3b raw-data、
> `Backups/stable-hardmask-20261127-1938/OC/` 的 ACPI Add/Patch、以及 Linux/ACPICA 公开源码。
> 本报告延伸 C2（ACPI 引用追踪）与 H2（red team），不重复它们的全部内容；只修正与扩展
> “AML GPIO 描述符 / 动态 GPIO 号 / 运行时消费者”这条线。

---

## 0. 结论（TL;DR）

1. **正确的 `0x8C` 解析：DSDT 25 个 GPIO Connection 描述符（13 个 GpioIo / 12 个 GpioInt），
   11 个 SSDT 中 0 个。** 静态 pin 集合为 `{0x0000, 0xFFFF, 0x0008, 0x008F, 0x008D, 0x0165,
   0x0001}`，**没有 0x0144/324**。这与 DSL 的 13 个 `GpioIo` + 12 个 `GpioInt` 完全一致。
   H2 的“17 个（11 Int/6 Io）”不能复现；C2 的 tag 错误（把 `0x8E` 当 GpioInt）成立。
   **“无静态 324”结论不变，且覆盖面比 H2 更完整。**
2. **动态 GPIO 号：18 个 `GNUM`、30 个 `PINR`、30 个 `GPPI`、6 个 `AGPN` 调用点全部枚举；
   所有输入来自 7 个 GNVS 字段、30 个 PINR 对、或 `AGPN` 的 F* 对；无一个解析为 `(group=14,
   pin=4)`。** `GNUM(0x000E0004)` 若被调用会得到 324（`GPCL[14][6]=0x140`），但**没有调用**；
   `PINR(4,14)` 同理，没有调用。
3. **GNVS 全量 24-bit 扫描 `0x000E0004` = 0；PINR 30 对 0 命中。** SANV `P0WK..P3WK`
   在 E3 的 4 次运行中均为 0，`CPRT=0`、`HGMD=0`、`HGST=0`、`SGGP/P1GP/P2GP/P3GP=0`；
   **E3b 未采样 SANV，现有 E3b-2 脚本也没有 SANV 读取**（`grep` 0 命中），这是本轮之后
   唯一未关闭的 ACPI 数据面缺口。
4. **`_L6F` 全表 1 个，`_E6F` 0 个，`_AEI` 0 个，`GEN0` 0 个。** `_L6F` 调 `AL6F`，
   并在 `CPRT==1` 时调 `P0L6..P3L6`；`CPRT=0`。`AL6F` 只处理 `PSWP/WLWK/WWKP/PSW2`
   （E3 采样 `ISME=0`），不含 E4。OEM AML **没有清 E4 GEN 的路径**。
5. **`_PRW` 是“0x6F 为什么被使能”的合法来源，但不是 E4 的引用。** 全表 `GPRW` 首参：
   `0x69 ×83`、`0x6D ×11`、`0x72 ×1`、`GGPE(...) ×8`；**没有 0x6F 字面量**。8 个 `GGPE`
   调用只涉及 `PSWP/PSW2/WLWK/WWKP`（group 0x0B/0x0C，不在 `GEI=[2,3,5]`），因此返回
   `0x6F`。OSPM 为这些 **其它** wake pad 使能共享 GPE 0x6F；E4 只是同一 GPE 上多出来的
   一个 OR 源。这解释了“没有 E4 引用，0x6F 却是使能的”这一表面矛盾。
6. **`_DSM`：DSDT 136 个、SSDT 19 个；C2 的“没有任何 `_DSM` 返回 GPIO 资源”是错的。**
   8 个 `TPD0/TPL1._DSM` 通过 `TP7D()` 返回 `SBFB+SBFG`，其中 `SBFG` 是 GpioInt；
   但 pin 是 `GNUM(GPDI)=20` 或 `GNUM(GPLI)=337`，**不是 E4**。12 个 `DSC/FLM._DSM`
   用 `GPPI` 打包 C*/F* 对，全部不是 `(14,4)`。`_AEI` 在文本与 AML 字节层均为 0。
7. **`_CRS`：25 个 0x8C 描述符的静态 pin 均非 324；运行期 pin 由 `CreateWordField(...,0x17)`
   + `GNUM/PINR` 覆盖。** 覆盖点包括 `BTH0`（GBTI/GBTK）、`TPD0/TPL1`（GPDI/GPLI）、
   `FPNT`（GFPS/GFPI）、`DSC/FLM`（PINR）、`PINR/VPIN` 模板。全部输入已枚举，无 E4。
8. **运行时 AML overlay：稳定 config `469ccc87…` 的 8 个启用 Add SSDT、13 个启用 Patch
   均不引入 E4/0x8C 引用。** 在内存中应用这些 Patch 后：`_L6F` 0、`Return(0x6F)` 0、
   E4 字节模式 0；相关 Patch 均只匹配 1 次。禁用中的 `SSDT-G83-L6FHPME/L6FMASK/GPEMASK`
   不加载；旧 `SSDT-G83-GEN0.dsl` 未安装且目标是 PSW2，不是 E4。
9. **Linux `gpioinfo`/pinctrl/debugfs 的边界：**
   - ACPI pin **324** = Linux pinctrl pin **230** = gpiochip **line offset 324**
     = 动态全局 GPIO `base+324`。`pinmux-pins` 用 **230**，`gpioinfo` 用 **324**；
     在 `pinmux-pins` 里搜 324 是 false negative。
   - `pinmux-pins` 的 `UNCLAIMED` / `gpioinfo` 的 `unused` 只证明“采样时没有 Linux
     pinctrl/gpiolib consumer”，**不能证明**没有 ACPI/SMM/EC/固件消费者；`HOSTSW_OWN=0`
     的 ACPI pad 在 Linux 视图里仍可以是 UNCLAIMED。
   - `PAD_OWN=0` 允许 raw GPIO request（`intel_gpio_request_enable` 只查 PAD_OWN）；
     `HOSTSW_OWN=0` 只拒绝 GPIO IRQ（`intel_gpio_irq_type`）。
   - `/sys/firmware/acpi/interrupts/gpe6F` 的 `STS enabled unmasked` + 352/s 证明
     **ACPI GPE 0x6F 在派发**，不证明源是 E4（共享 GPE）。
10. **“无静态引用” ≠ “无运行时消费者”。** 前者是 L1/L2（表 + 动态数据 + overlay 均 0）；
    后者仍是 L3：SMM/EC/固件直接 MMIO、板级 net/strap、未观测的 raw GPIO driver、
    未来 driver、SANV boot-to-boot 变化，均未被只读证据排除。只读检查可以把
    “Linux/ACPI 可观测层”收窄到接近零，但不能关闭固件/SMM/板级层；最终闭合需要
    GEN0 写实验或硬件测量（本轮不做）。
11. **B1 状态不变：NO-GO。** 本报告没有发现 E4 的 ACPI 消费者，因而增强了“orphan”论据，
    但没有关闭 E16、GEN 写语义/锁、S3 重写、macOS 解释器、失败回滚、wake 损失等阻断项。

---

## 1. 方法与覆盖

### 1.1 文件与哈希（L1）

| 文件 | SHA256 / 说明 |
|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.aml` | `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` |
| `DSDT.dsl` | 95,979 行；由上述 AML 反编译 |
| `SSDT-2.aml` | `af5492179a2282baae1a09bda58fd787cad9ecbd55d25f2a843b23c8b4a7deb2` |
| `SSDT-5.aml` | `0f2fbcb535d9abc9aeaa408e45f446c60f7bc2d8d518973478bcf4334a97c3ae` |
| 稳定 config | `Backups/stable-hardmask-20261127-1938/OC/config.plist`，SHA256 `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893` |
| E3b GNVS raw | `raw-data/e3b-20261128-102154/e3b-gnvs/e3b.json` / `e3b.txt` |
| E3 raw | `raw-data/e2e3-20261128-082059/gpe-results/{A-inserted,B-removed,C-returned,smoke}/e3.txt` |

### 1.2 本轮实际执行的只读操作

1. 用 Python 按 ACPICA `AML_RESOURCE_GPIO` 布局重新解析全部 `.aml` 的 `0x8C` 描述符
   （tag、RevisionId、ConnectionType、PinTableOffset、ResSourceOffset、隐式 pin count）。
2. 用 Python 从 `.dsl` 提取 `GNUM/PINR/GPPI/AGPN/SHPO/CAGS/ISME/SGOV/GPRW` 的全部调用点
   与实参（括号平衡，不依赖单行 grep）。
3. 从 E3b JSON 重算 GNVS 字段、PINR 30 对、whole-region scan；从 E3 raw 读取 SANV。
4. 字节级搜索 `04 00 0E 09`、`04 00 0E 00`、`0C 04 00 0E 09`、`5F 41 45 49`（`_AEI`）、
   `A4 0A 6F`（`Return(0x6F)`）、`5F 4C 36 46`（`_L6F`）、`5F 45 36 46`（`_E6F`）。
5. 解析稳定 config 的 ACPI Add/Patch；在内存中顺序应用启用的 Patch，验证匹配次数与结果。
6. 读取 ACPICA/Linux 源码（GitHub raw，访问日期 2026-11-28）确认：
   `AML_RESOURCE_GPIO` 布局、`ACPI_RSC_COUNT_GPIO_PIN` 的隐式 pin count、
   `acpi_ev_initialize_gpe_block` 的“有 `_Lxx/_Exx` 就自动使能”、
   `intel_gpio_request_enable`/`intel_gpio_irq_type`/`intel_pad_acpi_mode`、
   `pinctrl-tigerlake` 的 pin 230 / GPIO base 320 / gpiochip line offset 324。

### 1.3 不做的事

- 不写任何 ACPI/GPIO/GPE 寄存器；不执行 `GEN0`/`CAGS`/`SHPO`/`devmem` 写；
- 不安装/删除 SSDT，不改 `config.plist`，不重启，不进入 Linux；
- 不把 sibling 机型当同一块板，不从 pin 的 NF1 名推断板级 net。

---

## 2. 正确的 AML GPIO Connection（`0x8C`）扫描

### 2.1 布局（L1，ACPICA）

ACPICA `source/include/amlresrc.h`（访问 2026-11-28）中，GpioInt/GpioIo 共用
`AML_RESOURCE_GPIO`，packed 布局为：

| 偏移 | 字段 |
|---:|---|
| +0 | `DescriptorType = 0x8C` |
| +1..2 | `ResourceLength`（16-bit LE，**不含** 3 字节 header） |
| +3 | `RevisionId`（必须 1） |
| +4 | `ConnectionType`（0=Interrupt，1=I/O） |
| +5..6 | `Flags` |
| +7..8 | `IntFlags`（Int）/ `PinConfig`（Io） |
| +9 | `PinConfig` |
| +10..11 | `DriveStrength` |
| +12..13 | `DebounceTimeout` |
| **+14..15** | **`PinTableOffset`** |
| +16 | `ResSourceIndex` |
| **+17..18** | **`ResSourceOffset`**（pin list 结束 / source string 开始） |
| +19..20 | `VendorOffset` |
| +21..22 | `VendorLength` |
| +PinTableOffset | **第一个 pin word**（不是 count） |

关键点：**AML 里没有显式的 PinCount word**。ACPICA `rsmisc.c:168-178`
（`ACPI_RSC_COUNT_GPIO_PIN`）用
`ItemCount = ResSourceOffset - PinTableOffset; count = ItemCount / 2`
推导 pin 数。`rsserial.c:86-91` 对 `Gpio` 使用同一规则。因此：

```
pin_count = (ResSourceOffset - PinTableOffset) / 2
pins[i]   = u16le(descriptor + PinTableOffset + 2*i)
```

H2 说的“pin table offset at +14”是对的；C2 的 `gpio_desc_scan.py`/`gpio_spans2.py`
既用错 tag，也把 `+4` 当单字节 flags、没有用 `ResSourceOffset` 推 pin 数。
本报告用上述布局重算。

### 2.2 结果（L1）

对 `Captures/SysReport-20261127-0451/ACPI/*.aml` 从偏移 36（表头后）扫描：

| 文件 | `0x8C` 描述符 | GpioIo (ctype=1) | GpioInt (ctype=0) |
|---|---:|---:|---:|
| `DSDT.aml` | **25** | **13** | **12** |
| `SSDT-1..11.aml` | **0** | 0 | 0 |

DSDT 的 25 个描述符（偏移为 `DSDT.aml` 文件偏移）：

| 偏移 | 类型 | 静态 pin | 长度 |
|---:|---|---:|---:|
| `0x40AED` | Io | `0x0000` | 35 |
| `0x40B10` | Int | `0x0000` | 35 |
| `0x40B94` | Io | `0x0000` | 35 |
| `0x40D36` | Io | `0xFFFF` | 35 |
| `0x40D8B` | Io | `0xFFFF` | 55 |
| `0x49134` | Int | `0x0000` | 35 |
| `0x495C1` | Int | `0x0000` | 35 |
| `0x49951` | Int | `0x0000` | 35 |
| `0x49DDE` | Int | `0x0000` | 35 |
| `0x4A16F` | Int | `0x0000` | 35 |
| `0x4A5FC` | Int | `0x0000` | 35 |
| `0x4A98D` | Int | `0x0000` | 35 |
| `0x4AE1A` | Int | `0x0000` | 35 |
| `0x4B24D` | Io | `0x0008` | 35 |
| `0x4B28F` | Int | `0x0000` | 35 |
| `0x4B2BD` | Io | `0x0000` | 35 |
| `0x4B5F7` | Io | `0x0008` | 35 |
| `0x4B639` | Int | `0x0000` | 35 |
| `0x4B667` | Io | `0x0000` | 35 |
| `0x5535F` | Io | `0x008F` | 35 |
| `0x5538E` | Io | `0x008D` | 35 |
| `0x553B1` | Io | `0x0165` | 35 |
| `0x553E0` | Io | `0x0000` | 55 |
| `0x55417` | Io | `0x0001` | 55 |
| `0x5545A` | Int | `0x008F` | 35 |

**静态 pin 324（`0x0144`）命中：0。**

计数交叉验证（L1）：

- DSL 中 `grep -c "GpioIo"` = **13**，`grep -c "GpioInt"` = **12**；
- AML `0x8C` 描述符 = **25**；完全一致。
- `0x8D`（PinFunction）在 DSDT 39 个、SSDT-4 1 个、PTDT 1 个；
  `0x8E`（SerialBus）在 DSDT 67 个、NHLT 4 个。它们不是 GPIO Connection。
- 所以 C2 §3.3 的“82 个 8C/8E 候选区间、0x8E=GpioInt”不成立；H2 的 tag 纠正正确。
- H2 的“17 个（11 Int/6 Io）”与 DSL 的 25 个不一致；用上述布局重算无法得到 17。
  这是**计数修正**，不改变“无静态 324”的结论。H2 的 `+14` pin table offset 说法正确，
  但它可能没有接受全部 `rev=1/ctype=0|1` 模板或没有用隐式 pin count。

### 2.3 静态 pin 与运行期 pin 的关系（L1/L2）

25 个描述符中，16 个静态 pin 是 `0x0000`，2 个 `0xFFFF`，2 个 `0x0008`，其余
`0x008F/0x008D/0x0165/0x0001`。这些不是最终 pin：

- `CreateWordField (<buf>, 0x17, <field>)` 把 pin word 改写为 `GNUM(...)`/`PINR(...)`；
  `0x17 = 23` 正好是描述符的 `PinTableOffset`（对 buffer 起点偏移）。
- 例：`DSDT.dsl:56043-56046`（BTH0 SBFG 的 `CreateWordField(SBFG,0x3C,...)`/
  `0x5F`，对应描述符偏移 `0x25+0x17`）；`DSDT.dsl:63565/63569`（TPD0 SBFG `0x17`）；
  `DSDT.dsl:56178`（PINR `CreateWordField(GPIR,0x17,PINF)`）。
- `DSDT.aml:0x5538E` 的字节 `... 17 00 00 19 00 23 00 00 00 8d 00 5c...`：
  `PinTableOffset=0x17`、`ResSourceOffset=0x19`、pin=`0x008D`、source string 从 +25 开始；
  这与 `SPFD.GBUF` 的 DSL `{0x008D}` 一致，证明布局解析正确。

结论：**静态 0x8C pin list 中没有 324；运行期是否出现 324，必须看 `GNUM/PINR/GPPI`
的数据流（下一节）。**

---

## 3. 动态 GPIO 号：GNUM / PINR / GGRP / GNMB / GNVS / SANV

### 3.1 helper 语义（L1）

`DSDT.dsl`：

| 方法 | 行 | 语义 |
|---|---:|---|
| `GINF(Arg0,Arg1)` | 10377-10391 | `PCHS==PCHL` → `GPCL[Arg0][Arg1]`，否则 `GPCH[...]` |
| `GADR(Arg0,Arg1)` | 10401-10406 | `GINF(group,0)+LPCB + GINF(group,Arg1)` |
| `GNUM(Arg0)` | 10408-10413 | `GINF(GGRP(Arg0),6)+GNMB(Arg0)` |
| `GGRP(Arg0)` | 10420-10424 | `(Arg0 & 0x00FF0000) >> 16` |
| `GNMB(Arg0)` | 10426-10429 | `Arg0 & 0xFFFF` |
| `GGPE(Arg0)` | 10431-10464 | direct `(GEI,GED)` 表命中 → `(index-dword)*0x20+pin`；否则 `Return(0x6F)`（10440） |
| `PINR(Arg0,Arg1)` | 56167-56181 | `GINF(Arg1,6)+Arg0`，写入 `GpioIo` pin |
| `GPPI(Arg0..3)` | 56210-56220 | 4 字节打包成 dword（整数，不是资源） |
| `AGPN(Arg0,Arg1)` | 56539-56546 | `GNUM((Arg1<<16)|Arg0)` |

`GPCL[14]`（`DSDT.dsl:10097-10106`）：

```
0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140
```

即 `GINF(14,6) = 0x0140 = 320`。因此：

```
GNUM(0x090E0004) = 320 + 4 = 324
GNUM(0x000E0004) = 324（GGRP=14, GNMB=4）
PINR(4,14)       = 324
```

但这些表达式**只在被调用时**才成为引用。下面枚举全部调用点。

`PCHS=2`（E3b PNVA `0x59B26B18`）、`PCHL=2`（`DSDT.dsl:9461`）→ **GPCL 活动**，
`GPCH` 不活动。`GEI=[2,3,5]`、`GED=[0,0,0]`（E3b JSON）。

### 3.2 `GNUM` 全部 18 个调用点（L1）

来源：括号平衡解析全部 `.dsl`；行号为 `.dsl`。

| 行 | 实参 | 运行值 → (pin,group) / 备注 |
|---:|---|---|
| 56045 | `GBTI` | 0 → (0,0) |
| 56046 | `GBTK` | `0x09000004` → (4,0) |
| 56068 | `GBTK` | 同上 |
| 56543 | `Local0`（在 `AGPN` 内 = `(Arg1<<16)|Arg0`） | F* 对，见 §3.4 |
| 63569 | `GPDI` | `0x09000014` → (20,0) |
| 63723 | `GPLI` | `0x090E0011` → (17,14) → 337 |
| 63908 | `GPDI` | (20,0) |
| 64062 | `GPLI` | (17,14) |
| 64247 | `GPDI` | (20,0) |
| 64401 | `GPLI` | (17,14) |
| 64586 | `GPDI` | (20,0) |
| 64740 | `GPLI` | (17,14) |
| 64990 | `GFPS` | 0 → (0,0) |
| 64991 | `GFPI` | `0x090E0003` → (3,14) → 323 |
| 64993 | `GFPI` | 同上 |
| 65178 | `GFPS` | (0,0) |
| 65179 | `GFPI` | (3,14) |
| 65181 | `GFPI` | (3,14) |

**没有一个实参是 `(4,14)` 或 `0x000E0004`。** `GNUM(0x0E0004)` 这条“可计算到 324”的路径
没有被任何调用点使用。L1/L2。

### 3.3 `PINR` 30 对（L1）

`DSDT.dsl` 30 个调用点（57058..57945 的 `C0..C5`、62002..62764 的 `F0..F5`）。
E3b JSON `pinr_pairs` 的 30 对去重后只有 8 个不同的 `(pin,group)`：

| `(pin,group)` | 出现 | 消费者 |
|---|---|---|
| `(0,0)` | C0P0..3、C1P2/3、C2..C5 P2/3 等 | 占位/门控关闭 |
| `(13,7)` | C1P0 | DSC1 |
| `(15,7)` | C1P1 | DSC1 |
| `(22,8)` | C2..C5 P0 | DSC2..5 |
| `(11,8)` | C2..C5 P1 | DSC2..5 |
| `(5,8)` | F0GP | FLM0 |
| `(3,8)` | F1/F3/F4/F5GP | FLM1/3/4/5 |
| `(18,8)` | F2GP | FLM2 |

**0 个 `(4,14)`。** 这与 E3b `pinr_pairs` 的 `is_target: false` 全部 30 项一致（L1）。

门控：`C0GP=0` → DSC0 不生成；`C1GP=2` → DSC1 只用前 2 对；其余按 `C*GP`。门控只会
减少调用，不会引入 `(14,4)`。

### 3.4 `GPPI` / `AGPN`（L1）

- `GPPI` 30 个调用点：
  - C0..C5 `_DSM`：`GPPI(C*Fj, (0x20*C*Gj)+C*Pj, C*Ij, C*Aj)`；输入即 §3.3 的 C* 对；
  - F0..F5 `_DSM`：`GPPI(0x04, And(AGPN(F*GP,F*GG),0xFF), ...)`；输入即 §3.3 的 F* 对。
- `AGPN` 6 个调用点：`AGPN(F0GP,F0GG)`..`AGPN(F5GP,F5GG)`；`AGPN` 内 `GNUM((group<<16)|pin)`。
- `GPPI` 返回的是**整数**（pin descriptor info），不是 ACPI GPIO 资源；但即便只看整数，
  也没有 `(14,4)`。

### 3.5 GNVS 字段与 whole-region scan（L1）

E3b `e3b-gnvs/e3b.txt:44-51` / JSON `decode`：

| 字段 | 值 | 解码 | 是否 E4 |
|---|---:|---|---|
| `GFPS` | 0 | 未设置 | 否 |
| `GFPI` | `0x090E0003` | GPP_E_3 (323) | 否 |
| `WBBR` | `0x090B000A` | GPP_C_10 | 否（本 DSDT 未引用） |
| `GBTK` | `0x09000004` | GPP_B_4 (4) | 否 |
| `GBTI` | 0 | 未设置 | 否 |
| `GPDI` | `0x09000014` | GPP_B_20 (20) | 否 |
| `GPLI` | `0x090E0011` | GPP_E_17 (337) | 否 |

- E3b whole-GNVS 扫描（逐字节、非对齐，`(v & 0x00FFFFFF)==0x000E0004`）：
  `target_scan: []`，0 hit（`e3b-gnvs/e3b.txt:73`）。这覆盖所有 GNVS 32-bit 字段，
  包括 `PSWP/PSW2/WLWK/WWKP/GPLR/GPI1`。
- `PINR` 30 对 0 hit（`e3b.txt:75`）。
- 结论：**GNVS 中没有任何 32-bit 值等于 `0x??0E0004`**。L1（该快照）。

### 3.6 SANV `P0WK..P3WK`（唯一未关闭的 ACPI 数据缺口）

`SANV`：`OperationRegion` `DSDT.dsl:461-462`，`SANB=0x59B26098`、`SANL=0x1BC`；
`Field` 462-666。字段偏移（独立按 bit 宽度重算，与 C2 一致）：

| 字段 | 偏移 | 绝对地址 | E3 值 |
|---|---:|---:|---:|
| `HGMD` | 0x088 | 0x59B26120 | 0 |
| `SGGP` | 0x08A | 0x59B26122 | 0 |
| `P1GP` | 0x097 | 0x59B2612F | 0 |
| `P2GP` | 0x0A4 | 0x59B2613C | 0 |
| `P3GP` | 0x0B1 | 0x59B26149 | 0 |
| `P3WK` | 0x0BE | 0x59B26156 | 0 |
| `P0WK` | 0x101 | 0x59B26199 | 0 |
| `P1WK` | 0x105 | 0x59B2619D | 0 |
| `P2WK` | 0x109 | 0x59B261A1 | 0 |
| `CPRT` | 0x18C | 0x59B26224 | 0 |
| `HGST` | 0x1B6 | 0x59B2624E | 0 |

E3 的 4 次运行（A/B/C/smoke，`raw-data/e2e3-.../gpe-results/*/e3.txt`）全部为 0（L1，
同一 boot）。**E3b 没有采样 SANV**；`scripts/e3b2_readonly_probe.py` 也没有 SANV 读取
（`grep -n "SANV"` 0 命中）。因此：

- 当前 boot（E3b）的 `P0WK..P3WK` **未知**，不能把 E3 的 0 当作 E3b 的结论；
- 但即使某个 `PnWK == 0x000E0004`：
  - `P0L6..P3L6` 受 `_L6F` 的 `CPRT==1` 门控，而 `CPRT=0`（E3）→ 当前不执行；
  - `P0EW..P3EW` 整个 `Scope` 受 `HGMD==2 && HGST==1` 门控（`SSDT-2.dsl:1561`），
    当前 `HGMD=0/HGST=0` → **方法根本不存在**；
  - 所以 SANV 缺口当前不会产生 E4 消费者，但它是 boot-to-boot 唯一未被读的 ACPI 数据面，
    必须用只读读取关闭（§7.2）。

### 3.7 动态追踪结论

**L2：在当前可枚举的 ACPI 数据面（GNVS 7 字段、30 个 PINR 对、6 个 F* AGPN 对、
GPPI 30 个调用、18 个 GNUM 调用）中，没有任何输入解析为 `(group=14, pin=4)`。
`GNUM(0x0E0004)`/`PINR(4,14)` 是“可计算但未被调用”的路径。**

---

## 4. `_L6F` / `AL6F` / `_PRW` / `_DSM` / `_AEI` / `_CRS`

### 4.1 `_L6F` 与 `AL6F`（L1/L2）

`_L6F`：`DSDT.dsl:28729-28770`；AML 方法起点 `DSDT.aml:0x1E049`（`_L6F` name 在
`0x1E04C`；模式 `14 4F 08 5F 4C 36 46 00` 唯一命中）。全表 `_E6F` = 0；`_AEI` = 0
（文本与 AML 字节 `5F 41 45 49` 均 0）。

逻辑：

```
_L6F:
  If (CondRefOf(\_GPE.AL6F)) AL6F()
  If (CPRT == 1) {
      If (SGGP==1) P0L6()
      If (P1GP==1) P1L6()
      If (P2GP==1) P2L6()
      If (P3GP==1) P3L6()
  }
```

- `CPRT=0`（E3）→ `P0L6..P3L6` 全部跳过（L1/L2）。
- `AL6F`（`SSDT-5.dsl:2905-2946`）只处理：
  - `PSWP`（且 `HGMD != 2`）
  - `WLWK`
  - `WWKP`
  - `PSW2`
  每个都是 `ISME → SHPO(...,1) → Notify → CAGS`；**没有 E4**。
- E3 采样：四个 pad 的 `ISME=0/5`（`e3.txt:47-50,77-80`）；且它们的 group 是 0x0B/0x0C，
  不是 14。E3b whole-region scan 也 0 命中。因此 `AL6F` 不可能 `CAGS(E4)`。
- `CAGS` 只写 `GPI_GPE_STS`（`DSDT.dsl:10791-10813`，`Store(Local2, STSX)`）；
  `ISME` 只读 `STS&GEN`（`DSDT.dsl:10820-10850`）；`SHPO` 写 `HOSTSW_OWN`
  （`DSDT.dsl:10705-10730`）。OEM AML 没有 `GEN0`（`grep GEN0` 0），也没有写
  `GPI_GPE_EN` 的 `Field`。**没有 AML 清 E4 GEN 的路径。** L1/L2。

**运行时含义：** Linux ACPICA 的 `acpi_ev_initialize_gpe_block()`
（`drivers/acpi/acpica/evgpeblk.c:405-490`，访问 2026-11-28）会**自动使能所有带
`_Lxx/_Exx` 方法且未标记 wake 的 GPE**。因此 OEM `_L6F` 的存在本身就会使能 GPE 0x6F；
`_L6F` 是 **GPE 0x6F 的消费者**，但它不服务 E4。macOS 的 C 把 `_L6F` 改名为 `XL6F`
后没有方法，自动使能路径消失——这是“抑制”而不是“修复”。（macOS 解释器行为 L3，
见 13 §8.2。）

### 4.2 `_PRW`：0x6F 的合法使能来源，不是 E4 引用（L1/L2）

全表 `GPRW` 调用 103 个，首参统计：

| 首参 | 数量 |
|---|---:|
| `0x69` | 83 |
| `0x6D` | 11 |
| `0x72` | 1 |
| `GGPE(PSWP)` | 2 |
| `GGPE(PSW2)` | 2 |
| `GGPE(WLWK)` | 2 |
| `GGPE(WWKP)` | 2 |

**没有 `0x6F` 字面量。** L1。

`PPRW` 7 个定义（`DSDT.dsl:8517-8598`）在 RP01/03/04/05/08/09/21 的 `_PRW` 中被
`CondRefOf` 调用；实际由 GNVS 条件启用的（E3 值）：

| 设备 | GNVS 条件 | PPRW 返回 | 运行 |
|---|---|---|---|
| RP05 | `PSWP=0x090C0005`, `RPNB=5` | `GPRW(GGPE(PSWP),4)` | `GGPE` → **0x6F** |
| RP08 | `PSW2=0x090C0004`, `RPN2=8` | `GPRW(GGPE(PSW2),4)` | **0x6F** |
| RP03 | `WLWK=0x090B0017`, `WLRP=3` | `GPRW(GGPE(WLWK),4)` | **0x6F** |
| RP04 | `WWKP=0x090B0009`, `WWRP=4` | `GPRW(GGPE(WWKP),4)` | **0x6F** |

原因：`GGPE` 的 direct 表是 `GEI=[2,3,5]`、`GED=[0,0,0]`；这些 pad 的 group 是 0x0B/0x0C，
不在表内 → `Return(0x6F)`（`DSDT.dsl:10440`）。因此 OSPM 为 **WiFi/WWAN/SD wake** 使能
共享 GPE 0x6F。

> 补充：`PPRW` 的定义还受 `RPNB/RPN2/WLRP/WWRP` 条件控制；若另一个 boot 的 GNVS 把这些
> 值改成 RP01/RP09/RP21 的条件，其它 `_PRW` 也可能定义并返回 0x6F/0x69。它们仍然只使用
> `PSWP/PSW2/WLWK/WWKP` 四个 pad，不会引入 E4（L3 boot-to-boot，需 E3b-2 重读 GNVS）。

**这是理解“0x6F 使能但没有 E4 引用”的关键：**
0x6F 是共享的 2-tier GPIO GPE（coreboot GPE0 bitmap `GPIO_TIER_2 = 96 + 15 = 111`；
13 §6，L1/L2）；它的合法消费者是 `PSWP/PSW2/WLWK/WWKP` 四个 wake pad，
不是 E4。E4 只是同一 GPE 上多出来的第五个 OR 源。`_L6F` 只清那四个 pad 的 STS；
E4 的 STS 永远没人清 → 清 PCH STS 后立刻 re-latch → 352/s。L2。

macOS 稳定 config 对这条路径做了三件事（§5）：
`#16-#19 _PRW→XPRW`（去掉四个 `_PRW`）、`#20 GGPE 0x6F→0x69`（fallback 改到 0x69）、
`#21 _L6F→XL6F`（去掉 handler）。这三者都不引用 E4。

### 4.3 `_DSM`（L1；修正 C2 的一个说法）

数量：DSDT **136** 个；SSDT **19** 个（SSDT-2 4、SSDT-3 1、SSDT-4 12、SSDT-6 1、
SSDT-10 1）。与 C2 一致。

C2 §7.4 说“没有任何 `_DSM` 返回 `GpioInt/GpioIo` 资源”。**这句是错的。**
8 个 `TPD0/TPL1._DSM`（I2C0..I2C3 × 2）在 `TP7G` UUID 下返回：

```
Return (TP7D (Arg0, Arg1, Arg2, Arg3, SBFB, SBFG))
```

`TP7D`（`DSDT.dsl:63253-63275`）在 `Arg2==1` 时
`Return (ConcatenateResTemplate (Arg4, Arg5))`，即 `SBFB`（I2C）+ `SBFG`（GpioInt）。
`SBFG` 就是 §2 的 0x8C GpioInt 模板；其 pin 在 `_INI` 里被
`Store(GNUM(GPDI), INT1)` / `Store(GNUM(GPLI), INT1)` 覆盖（`DSDT.dsl:63565-63569`、
`63714-63723`）。运行值是 **20（GPP_B_20）** 或 **337（GPP_E_17）**，不是 E4。

其余 `_DSM`：

- 12 个 `DSC0..5/FLM0..5._DSM` 用 `GPPI` 打包 C*/F* 对（§3.3/§3.4），是整数；
- 其余 `_DSM` 没有 `GNUM/PINR/GPPI/AGPN/Gpio/0x6F/GPRW/GGPE/SHPO/CAGS/ISME/SGOV` 关键字。

**结论：`_DSM` 确实有 GPIO 资源消费者，但只指向 GPDI/GPLI（20/337），没有 E4。**
C2 的“无 E4”结论不变，但“无 GPIO 资源”应更正。

### 4.4 `_AEI` 与 `_CRS`

- `_AEI`：14 个 DSL 文本 0；32 个 AML 字节 `5F 41 45 49` 0。**没有 GPIO event list。**
  L1。
- `_CRS`：25 个 0x8C 描述符（§2）；运行期 pin 覆盖点：
  - `BTH0._CRS`：`Store(GNUM(GBTI),INT3)` / `Store(GNUM(GBTK),KIL3)`
    （`DSDT.dsl:56043-56046`）→ 0 / 4；
  - `TPD0._INI`（`_CRS` 返回 SBFG）：`Store(GNUM(GPDI),INT1)`（63569）→ 20；
  - `TPL1._INI`：`Store(GNUM(GPLI),INT1)`（63723）→ 337；
  - `FPNT._CRS`：`GNUM(GFPS)`/`GNUM(GFPI)`/`GNUM(GFPI)`（64990-64993）→ 0/323/323；
  - `PINR`：`GINF(Arg1,6)+Arg0`（56178），30 对见 §3.3；
  - `VPIN`：`Store(Arg0,PINV)`（56194），只用于 XHCI VGPO 的 0/1。
  全部不等于 324。L1/L2。
- `GPI0` 设备本身（`DSDT.dsl:22192-22306`）只有 `_HID/_CRS/_STA`，没有
  `_AEI/_DSM/_INI`；`_CRS` 只返回 4 个 memory range（GPP_E community 0x6A0000 在其中）。
  它不消费任何 pin。

---

## 5. 运行时 AML overlay（macOS stable config vs Linux OEM）

### 5.1 稳定 config（L1）

`Backups/stable-hardmask-20261127-1938/OC/config.plist` SHA256 `469ccc87…`。

**启用的 Add（8 个）**：

| Path | 作用 | 是否含 E4/0x8C |
|---|---|---|
| `SSDT-PLUG-DRTNIA.aml` | CPU power | 否 |
| `SSDT-EC-USBX-Laptop.aml` | EC/USBX | 否 |
| `SSDT-I2C0ADR.aml` | I2C0 `_ADR` | 否 |
| `SSDT-PNLF-XSPNLF.aml` | 背光 | 否 |
| `SSDT-G83-Brightness.aml` | 亮度键 | 否 |
| `SSDT-DEEPIDLE.aml` | S0ix | 否 |
| `SSDT-G83-RPWAKE.aml` | 非 Darwin 恢复 `_PRW` | 否（只 `XPRW`） |
| `SSDT-G83-PWRWAKE.aml` | Darwin `PWRB._PRW`=0x6E | 否（0x6E） |

**禁用的 Add**：`SSDT-PNLF-TGL.aml`、`SSDT-G83-GPEMASK.aml`、`SSDT-G83-L6FHPME.aml`、
`SSDT-G83-L6FMASK.aml`。它们不加载。

**启用的 Patch（13 个）** 中与 GPE 相关的：

| # | Comment | Find/Replace 结果 | 匹配次数 |
|---:|---|---|---:|
| 16 | RP03 `_PRW→XPRW` | `_PRW` → `XPRW` | 1 |
| 17 | RP04 `_PRW→XPRW` | 同上 | 1 |
| 18 | RP05 `_PRW→XPRW` | 同上 | 1 |
| 19 | RP08 `_PRW→XPRW` | 同上 | 1 |
| 20 | `GGPE` fallback `0x6F→0x69` | `Return(0x6F)` → `Return(0x69)` | 1 |
| 21 | `_L6F→XL6F` | `_L6F` → `XL6F` | 1 |

在内存中顺序应用全部启用 Patch 后（不写文件）：

```
_L6F 名字计数: 0
Return(0x6F) 字节 a4 0a 6f: 0
XL6F: 1
E4 字节模式 04 00 0E 09 / 04 00 0E 00: 0
```

L1（config + OEM DSDT + 内存替换）。**运行时 macOS DSDT 没有 `_L6F`，也没有 0x6F
fallback；没有任何 E4 引用。** L2（假设 OpenCore 按 config 应用；稳定 config 是当前基线）。

补充：

- `SSDT-G83-RPWAKE.aml` 在非 Darwin 分支定义 `_PRW → XPRW`；在 Darwin 分支不定义
  （字节 `a0 43 08 92 5f 4f 53 49 0d 44 61 72 77 69 6e 00` = `If (LNot(_OSI("Darwin")))`）。
- `SSDT-G83-PWRWAKE.aml` 在 Darwin 下定义 `PWRB._PRW = Package{0x6E, 3}`（GPE 0x6E），
  不是 0x6F。
- 禁用的 `SSDT-G83-L6FHPME/L6FMASK` 含 `_L6F`（external）和 `XL6F`，但 `Enabled=false`；
  `SSDT-G83-GPEMASK` 直接写 `0x187D`，也 `Enabled=false`。
- 旧 `Sources/ACPI/SSDT-G83-GEN0.dsl` 是 **DESIGN ONLY, NOT INSTALLED**，目标是
  `PSW2`（GPP_F_4），不是 E4；不在 `OC/ACPI`，不在 Add 列表。**不要安装。**

### 5.2 Linux E3/E3b 的 namespace（L1/L2）

- E3/E3b 都报告 `/sys/firmware/acpi/tables/DSDT` SHA256 `b97a49fa…`，即 **OEM DSDT**，
  不是 macOS Patch 后的 DSDT。L1。
- E3b cmdline 是 SystemRescue UDisk（`archisolabel=RESCUE1303`），不是 OpenCore 的
  macOS 引导；因此 Linux 的 `_L6F` 存在，GPE 0x6F 被 ACPICA 自动使能。
  （“直接 UEFI 引导/未经过 OC”是 L2 推断；DSDT hash 是 L1。）
- 因此 **Linux 的 352/s 观测对应 OEM namespace**；macOS C 的抑制对应 Patch 后 namespace。
  两者不能混用。L2。
- Linux 运行时是否还有 OC 注入的 SSDT 未记录；E3b-2 应盘点
  `/sys/firmware/acpi/tables/dynamic/`（§7.2）。

### 5.3 macOS 侧运行时线索（L1 字符串 / L3 解释）

`phase3/sources/macos-gpe-runtime.txt`：

```
"ACPI Statistics" = {"GpeLastDispatched"=110,"MethodCount"=423122,
                     "SciCount"=345394,"GpeCount"=345289,"FixedEventCount"=0}
"Last wake source" = "GPE 0x6e (EC), GPE 0x6f"
"Wake GPEs armed during halt" = "GPE 0x69, GPE 0x6d, GPE 0x6e (EC)"
```

- `VoodooGPIOTigerLakeLP` 绑定 `INT34C5`，`VoodooI2C` 管理 `TPD0`；这是 macOS 的
  GPIO controller 消费者，但 ioreg 没有给出“它是否 claim pin 324”的 per-pin 证据。
- `Last wake source` 含 0x6F，但 `Wake GPEs armed during halt` 不含 0x6F；计数器是
  cumulative，不是当前速率。**不能**据此说 0x6F 当前被 arm 或 C 无效。L3。
- 这条线索只说明 macOS ACPI 曾经把 0x6F 当作 wake source；与“E4 消费者”无直接关系。

---

## 6. Linux `gpioinfo` / pinctrl / debugfs：能证明什么，不能证明什么

### 6.1 编号映射（L1，Linux 源码）

`drivers/pinctrl/intel/pinctrl-tigerlake.c`（访问 2026-11-28）：

```
PINCTRL_PIN(230, "SATA_DEVSLP_0")          // TGL-LP pin 230
INTEL_GPP(3, 226, 250, 320)                // GPP_E: pins 226..250, gpio_base 320
```

`drivers/pinctrl/intel/pinctrl-intel.c`：

- `intel_gpio_to_pin(offset)`：`pin = grp->base + offset - grp->gpio_base`；
  offset 324 → pin 226 + 4 = **230**。
- `gpiochip.ngpio = max(grp->gpio_base + grp->size)`；`gpiochip.base = -1`（动态）。
- 因此：
  - **ACPI pin / Intel GPIO number = 324**（GPP_E_4）；
  - **Linux pinctrl pin = 230**（`pinmux-pins`、`pinconf-pins` 用这个）；
  - **gpiochip line offset = 324**（`gpioinfo`、`/sys/kernel/debug/gpio` 用这个；
    因为 GPP_E 的 `gpio_base=320`，line 324 正好对应 pin 230）；
  - **全局 GPIO 号 = 动态 base + 324**（不要用固定 `/sys/class/gpio/gpio324`）。
- TGL-LP `tgllp_pins` 共 277 个 pinctrl pin；`gpiochip` ngpio 最大到 360（有 hole）。
  这就是“pins 只导出 277 个”的来源；pin 230 在 277 之内，**不是缺失**。
- E2E3 summary 说“pinmux-pins 未列出 324”是**方法错误**：`pinmux-pins` 列的是
  `pin 230 (SATA_DEVSLP_0)`，不是 324。应搜 `pin 230` / `SATA_DEVSLP_0`。

### 6.2 各项检查的能力边界

| 检查 | 读什么 | 能证明 | 不能证明 |
|---|---|---|---|
| `gpioinfo`（line **324**） | gpiolib line 324 的 name/consumer/direction | 采样时是否有 Linux gpiolib consumer；line 324 是否被 request | ACPI/HOSTSW 归属；SMM/EC/固件；未来 request；固定全局号 |
| `pinmux-pins`（pin **230**） | pinctrl pin 230 的 `mux_owner`/`gpio_owner` | 是否有 Linux pinctrl/gpiolib owner；`UNCLAIMED` = 采样时无 Linux owner | ACPI 归属（`HOSTSW=0` 仍可 UNCLAIMED）；SMM/EC/固件；共享 GPE 源 |
| `pinconf-pins` | pin 230 的 PADCFG 配置 | PMODE/pull/trigger/drive 是否与 raw 一致 | ownership、GPE enable、运行时源 |
| `/sys/kernel/debug/gpio` | gpiochip lines/consumers | 同 `gpioinfo` | 同 `gpioinfo` |
| `/proc/interrupts`（INT34C5） | GPIO IRQ 计数 | 是否有 GPIO IRQ 在跑 | SCI 路由的 GPE 不走 GPIO IRQ；IRQ48 选择子不是证明 |
| `/sys/firmware/acpi/interrupts/gpe6F` | count + flags | ACPI GPE 0x6F 是否 enabled/unmasked、是否在派发 | 源是哪个 pad；E4 是否高；handler 是否清 |
| `GPI_IS`/`GPI_IE`（0xFD6A010C/0x12C） | GPIO IRQ status/enable | GPIO IRQ tier 是否也 enabled/asserted | GPE/SCI 源 |
| `dmesg` | driver 消息 | claim/reject 的正面证据 | “没有消息”不是“没有消费者” |

### 6.3 关键语义（L1，Linux 源码）

- `intel_gpio_request_enable()`（`pinctrl-intel.c:544-556`）：
  ```c
  if (!intel_pad_owned_by_host(pctrl, pin))
      return -EBUSY;
  ```
  只检查 **PAD_OWN**；`PAD_OWN=0` → 通过。若 `PMODE=0` 已 GPIO，直接 `return 0`；
  不检查 `HOSTSW_OWN`。
- `intel_gpio_irq_type()`（`:1200-1220`）：
  ```c
  if (intel_pad_acpi_mode(pctrl, pin)) {
      dev_warn(..., "pin %u cannot be used as IRQ\n", pin);
      return -EPERM;
  }
  ```
  才检查 **HOSTSW_OWN**；`HOSTSW_OWN=0` → IRQ 被拒。
- `intel_gpio_set_direction()` 不检查 ACPI 模式；request 后 driver 可以改方向。
- 所以：**“gpioinfo unused / pinmux UNCLAIMED”不能推出“没有驱动能 claim”**；
  只推出“采样时没有 Linux driver 已经 claim”。H2 的这条纠正继续成立。

### 6.4 `gpe6F` flags（L1）

E3 raw：`gpe6F: STS enabled unmasked`（`summary.txt`，A-inserted；121 samples）。
Linux `drivers/acpi/sysfs.c:700-730` 的 flags 语义：

- `STS` = `ACPI_EVENT_FLAG_STATUS_SET`；
- `enabled` = `ACPI_EVENT_FLAG_ENABLED`（GPE 已使能）；
- `unmasked` = 未 `ACPI_EVENT_FLAG_MASKED`。

所以它证明：**ACPI GPE 0x6F 处于 enabled/unmasked 且 STS 置位，正在被 ACPICA 派发。**
它**不**证明 E4 是源（0x6F 是共享 GPE），也不证明 PCH GPE0 EN bit 的状态
（E3 summary 的 `0x187D bit7=0` 不在 raw-data 中，且与 `gpe6F` 派发存在表面矛盾；
13 §6 已把 PCH STS/EN 直接读取列为未完成，T1 处理）。

### 6.5 这些检查的组合判读

| 观察 | 判读 | 行动 |
|---|---|---|
| `pinmux-pins` pin 230 `GPIO <consumer>` 或 `gpioinfo` line 324 `used` | **存在 Linux gpiolib consumer** | 停止 B1；先定性 driver；不要 GEN0 |
| `pinmux-pins` pin 230 `device <name>` | Linux pinctrl 选了 native function | 与 PADCFG0 PMODE=0 冲突；复核 pinconf/原始寄存器 |
| `pinmux-pins` pin 230 `UNCLAIMED` + `gpioinfo` 324 `unused` + 无 INT34C5 IRQ | 采样时无 Linux consumer | 支持 orphan；**不等于**无 ACPI/SMM/EC/固件 |
| `GPI_IE` bit4=1 / `GPI_IS` bit4=1 | GPIO IRQ tier 也 enabled/asserted | 可能有第二条 IRQ 路径；先查 `_PRW`/driver |
| `gpe6F` ~352/s + `_L6F` 无 E4 | ACPI GPE 派发环 | 支持“共享 GPE + 无 E4 handler”机制；仍需 T2 判 level/latch |
| `pinconf-pins` 与 raw `PADCFG0=0x00080102`/`PADCFG1=0x30` 不一致 | 访问路径/地址/采样问题 | 停；先做方法对比（T1） |

---

## 7. “无静态引用” vs “无运行时消费者”

### 7.1 两个命题的边界

| 命题 | 证据 | 等级 |
|---|---|---|
| **无静态引用**：捕获的 OEM ACPI 表（DSDT+11 SSDT）中没有 `0x090E0004/0x000E0004/GPP_E_4` 的文本/字节/0x8C pin | §2/§3；C2 §2/§3；H2 §2.3 | **L1** |
| **无动态 ACPI 数据引用**：GNVS 7 字段、30 PINR 对、whole-region scan、SANV(E3) 均不解析为 `(14,4)` | §3.3-§3.6；E3b JSON；E3 raw | **L1**（快照） / **L2**（当前 boot 推断） |
| **无运行时 AML overlay**：稳定 config 的 8 Add + 13 Patch 不引入 E4；Patch 后 `_L6F`/`Return(0x6F)` 为 0 | §5.1；config hash；内存替换 | **L1/L2** |
| **无运行时消费者** | 未观察到；但不能由表搜索推出 | **L3**（仍然开放） |

**逻辑关系：** “无静态引用”只覆盖 ACPI 命名空间与捕获的数据面；它不能推出
“无运行时消费者”。反例路径：

1. **SMM/固件直接 MMIO**：SMM 可以在运行时写 GPIO PADCFG/GEN，ACPI 表看不到；
2. **EC/板级信号**：EC 或板级 net 可以把 E4 拉高，与软件消费者无关；
3. **OS driver raw GPIO**：Linux `PAD_OWN=0` 允许 request；ACPI 表不需要引用；
4. **未来 driver/设备 probe**：采样时无 owner，不代表之后没有；
5. **SANV boot-to-boot 变化**：E3b 未读；若某 boot `PnWK=E4` 且 `CPRT=1`，
   `P0L6..P3L6` 会成为 ACPI 消费者（当前 E3 `CPRT=0`）；
6. **未捕获的 SSDT/dynamic overlay**：E3b 未盘点 `dynamic/`。

### 7.2 只读检查建议（E3b-2 增量）

现有 `scripts/e3b2_readonly_probe.py`（SHA256 `e9271d38…`）已经捕获：
`pinctrl_pins/mux/conf`、`debug_gpio`、`interrupts`、`dmesg`、`gpe6F/gpe6E/sci`、
pad sweep、method comparison。**它缺以下项**（`grep` 0 命中）：

1. **SANV**：`CPRT/HGMD/SGGP/P1GP/P2GP/P3GP/P0WK..P3WK/HGST`（地址见 §3.6）。
   判据：任一 `PnWK & 0x00FFFFFF == 0x000E0004` → ACPI 数据面引用；`CPRT==1` →
   `P0L6..P3L6` 可执行；`HGMD==2 && HGST==1` → `P0EW..P3EW` 存在。
2. **运行时 ACPI 表盘点**：
   ```bash
   ls -l /sys/firmware/acpi/tables/
   ls -l /sys/firmware/acpi/tables/dynamic/ 2>/dev/null
   acpidump -b -o /tmp/acpi && ls /tmp/acpi
   ```
   对比 DSDT SHA `b97a49fa…`；对每个运行时表搜 `04 00 0E 09`、`04 00 0E 00`、
   `0x8C` pin 324。若出现 E4 → “orphan” FALSE，停止 B1。
3. **`gpioinfo` 的 line 324**：当前脚本的过滤是
   `if "INT34C" in l or "gpio" in l.lower()`；`gpioinfo` 的 line 324 行通常写作
   `line 324: "SATA_DEVSLP_0" unused ...`，**不含** “INT34C”/“gpio”，会被过滤掉。
   改为：
   ```bash
   gpioinfo | sed -n '/^gpiochip/p;/line 324/p'
   ```
   或保存完整 `gpioinfo`。判据：`used` + consumer → Linux consumer；`unused` → 无。
4. **`pinmux-pins` 的 pin 230**：脚本保存全量，但 20,000 字符上限可能截断；
   直接 `grep -E 'pin 230|SATA_DEVSLP_0'`。判据：`GPIO <consumer>` → Linux consumer；
   `UNCLAIMED` → 无 Linux owner。
5. **`GPI_IS/GPI_IE`**：`0xFD6A010C`/`0xFD6A012C`（GPP_E，group 3）bit4；
   判据：`GPI_IE` bit4=1 → GPIO IRQ tier 也使能；`GPI_IS` bit4=1 → GPIO IRQ 也置位。
6. **`dmesg`**：保留 `intel_gpio_irq_type` 的 “cannot be used as IRQ” 正面证据；
   不要用“没有消息”作否定证据。
7. **可选只读 trace**：`perf`/`tracefs` kprobe `acpi_ev_gpe_dispatch`、`intel_gpio_irq_handler`
   可确认 GPE/IRQ 路径，但仍看不到 SMM；不必需。

这些检查能关闭的：
- SANV 数据面（第 1 项）；
- 运行时 overlay（第 2 项）；
- Linux gpiolib/pinctrl consumer（第 3/4/5 项）；
- ACPI GPE 派发状态（已有 `gpe6F`）。

这些检查**不能**关闭的：
- SMM/固件直接 MMIO；
- EC/板级 net/strap；
- macOS/Windows-only driver；
- 未来 driver；
- “pad 就是 0x6F 源”的最终证明（共享 GPE）。

**最终闭合只能靠：** 受控的 `GEN0(0x000E0004)` 写实验（观察 `gpe6F` 是否停）
或硬件测量（示波器/板级探针）。两者都超出本轮只读边界；B1 仍 NO-GO。

### 7.3 判据表（只读）

| 只读观察 | 判读 | 对 B1 的影响 |
|---|---|---|
| `pinmux-pins` pin 230 `GPIO <name>` / `gpioinfo` line 324 `used` | Linux consumer 存在 | 停 B1；先定性 |
| pin 230 `UNCLAIMED` + line 324 `unused` + 无 INT34C5 IRQ | 无 Linux consumer（采样时） | 支持 orphan；不证明 |
| SANV `PnWK & 0xFFFFFF == 0x000E0004` | ACPI 数据面引用 | 若 `CPRT=1`，ACPI 可能消费 E4；停 |
| `dynamic/` 出现含 E4 的表 | 运行时 overlay 引用 | orphan FALSE；停 |
| `GPI_IE` bit4=1 / `GPI_IS` bit4=1 | GPIO IRQ tier 活跃 | 可能第二条路径；先查 |
| `gpe6F` 仍 ~352/s + 无 Linux owner + 无 ACPI E4 | 共享 GPE + 无 E4 handler | 机制支持；仍需 T2/T5 |
| `pinconf-pins` 与 raw 不一致 | 数据/地址问题 | 停；先 T1 |

---

## 8. L1–L4 账本

### 8.1 L1（直接观测）

- DSDT/SSDT/config 的 SHA256；行号；AML 偏移。
- **25 个 0x8C 描述符（13 Io/12 Int）**；11 SSDT 中 0；静态 pin 集合无 324。
- `0x8D` PinFunction 39+1+1；`0x8E` SerialBus 67+4；不是 GPIO。
- `_AEI` 文本/AML 0；`_L6F` 1；`_E6F` 0；`GEN0` 0；`Return(0x6F)` 1（`0xA578`）。
- 18 个 `GNUM`、30 个 `PINR`、30 个 `GPPI`、6 个 `AGPN` 调用点及实参。
- GNVS 7 字段值；whole-region `target_scan=[]`；PINR 30 对 0 命中。
- SANV E3 值（`P0WK..P3WK=0`、`CPRT=0`、`HGMD=0`、`HGST=0`、`SGGP/P1GP/P2GP/P3GP=0`）。
- `GPRW` 首参 83×0x69 / 11×0x6D / 1×0x72 / 8×GGPE；无 0x6F 字面量。
- `_DSM` 136 DSDT + 19 SSDT；8 个 TPD0/TPL1 `_DSM` 返回 SBFG（TP7D）。
- config `469ccc87…`；8 个启用 Add；13 个启用 Patch；Patch 匹配次数；内存替换后计数。
- Linux `PINCTRL_PIN(230,"SATA_DEVSLP_0")`、`INTEL_GPP(3,226,250,320)`、
  `gpiochip.base=-1`、`intel_gpio_request_enable` 只查 PAD_OWN、
  `intel_gpio_irq_type` 查 HOSTSW、`gpe6F` flags。
- ACPICA `acpi_ev_initialize_gpe_block` 自动使能有 `_Lxx/_Exx` 的 GPE；
  `ACPI_RSC_COUNT_GPIO_PIN` 的隐式 pin count。

### 8.2 L2（高置信推断）

- 当前 ACPI 可计算输入无一解析为 `(14,4)`；`GNUM(0x0E0004)`/`PINR(4,14)` 未被调用。
- 0x6F 是共享 2-tier GPE；`_PRW` 的 8 个 `GGPE` 调用为四个非 E4 wake pad 使能 0x6F；
  E4 是额外的 OR 源。
- `_L6F`/`AL6F` 不含 E4；OEM AML 无 GEN 写；Linux `_L6F` 存在 → ACPICA 自动使能 0x6F；
  macOS C 改名后无 handler。
- 352/s 是 OS/ACPICA 派发环，不是硬件信号频率。
- 稳定 config 的 Patch/Add 不引入 E4；macOS runtime 无 `_L6F`/`Return(0x6F)`。
- Linux `pinmux-pins` pin 230 / `gpioinfo` line 324 的消费者边界；`PAD_OWN=0` 允许 raw
  request、`HOSTSW=0` 只拒绝 IRQ。

### 8.3 L3（假设；给 falsifier）

| 假设 | Falsifier（只读优先） |
|---|---|
| SMM/固件运行时写 E4 PADCFG/GEN | SMM trace/固件反汇编不可得；GEN0 写实验（非只读）可观察 |
| EC 或板级 net 持续拉高 E4 | 设备交互矩阵（T3）、示波器/板级探针；只读寄存器无变化 |
| 存在未观测的 Linux raw GPIO driver | `pinmux-pins` pin 230 `GPIO <name>` / `gpioinfo` line 324 `used` |
| 存在 macOS/Windows-only driver | macOS `ioreg`/VoodooGPIO per-pin；Windows 驱动/ACPI trace（不可得） |
| SANV `PnWK` 在 E3b boot 变为 E4 | 读 SANV；`PnWK & 0xFFFFFF == 0x000E0004` |
| 运行时 dynamic SSDT 含 E4 | `dynamic/` + `acpidump` 全表搜索 |
| PCH GPE0 EN 0x6F 状态与 `gpe6F` 矛盾 | T1 直接读 `0x186D/0x187D`，多方法对比 |
| macOS 0x6F 当前仍被 arm | 受控 sleep/wake + `ioreg` 前后对比（非本轮） |

### 8.4 L4（已排除）

- “捕获的 OEM ACPI 表中有 E4 的直接/间接/可计算引用”——§2/§3/§4 穷举为 0。
- “AML 写 E4 的 `GPI_GPE_EN`/GEN”——`GEN0` 0，`ISME` 只读，`CAGS` 只写 STS。
- “`_PRW` 中有 0x6F 字面量”——0；只有 `GGPE` fallback。
- “`_AEI` 是消费者”——0。
- “C2 的 `0x8E` 是 GpioInt”——0x8E 是 SerialBus；0x8C 才是 GPIO。
- “`gpioinfo unused` 证明没有 ACPI 消费者”——false；`HOSTSW=0` 的 pad 仍可 unused。
- “H2 的 17 个 0x8C 描述符是完整计数”——不成立；正确 25。
- “`_DSM` 不返回 GPIO 资源”——不成立；8 个 TPD0/TPL1 `_DSM` 返回 SBFG（非 E4）。

---

## 9. 对既有报告的修正与对 B1 的影响

### 9.1 修正

| # | 报告 | 修正 | 影响 |
|---:|---|---|---|
| H3-1 | H2 §2.3.2 说正确 `0x8C` parse 是 17 个（11 Int/6 Io） | 正确是 **25 个（13 Io/12 Int）**，与 DSL 的 13+12 一致；H2 的 17 不可复现 | 不改变“无静态 324”；覆盖面更完整 |
| H3-2 | C2 §7.4 说“没有任何 `_DSM` 返回 GpioInt/GpioIo 资源” | **8 个 TPD0/TPL1 `_DSM`** 通过 `TP7D` 返回 `SBFB+SBFG`；pin=GPDI(20)/GPLI(337) | 不改变“无 E4”；但 `_DSM` 资源面需重新表述 |
| H3-3 | C2 §3.3 的 82 个 8C/8E 区间 / 0x8E=GpioInt | 0x8C 才是 GPIO；0x8E 是 SerialBus；C2 的 descriptor 层证据无效 | 已在 13/H2 记录；本报告用正确布局重做 |
| H3-4 | E2E3 summary “pinmux-pins 未列出 324” | `pinmux-pins` 用 pin **230**；324 是 ACPI/GPIO 号、`gpioinfo` line offset。搜 324 是 false negative | 下一轮 pinctrl 检查必须搜 230 |
| H3-5 | 13 §3.2 “正确 0x8C parse 0 static 324；runtime GNUM/PINR still need full check” | 本轮完成 GNUM/PINR/GPPI/AGPN 全量；无 `(14,4)`；SANV 是唯一剩余数据缺口 | 13 的 L2 可升级为“GNVS/PINR 全量已核对”；SANV 仍需读 |
| H3-6 | E3b-2 脚本“覆盖 pinctrl/gpioinfo” | `gpioinfo` 过滤会漏掉 line 324；脚本无 SANV/dynamic/GPI_IS/IE | 需按 §7.2 增量修改后才算“关闭运行时缺口” |

### 9.2 对 B1 的影响

- **正面**：没有找到 E4 的 ACPI 静态/动态数据消费者；`_L6F`/`AL6F` 不服务 E4；
  macOS overlay 也不引入 E4。这增强了“E4 是 orphan GPE”的论据。
- **不改变 NO-GO**：以下阻断项仍未关闭：
  1. E16 `GEN=1/STS=0` 的第二 orphan；
  2. GEN 写语义/锁（`PADCFGLOCK/TX` 未读）；
  3. S3/重启是否重写 GEN；
  4. macOS ACPI 解释器是否执行 wrapper；
  5. 失败回滚；
  6. wake 损失（板级 net L3）；
  7. #20 与 `_PRW` 的 confounder；
  8. 只读检查尚未运行（E3b-2 未执行）。
- B1 的“只清 E4 GEN”在逻辑上仍然是精准的；但“没有消费者”只到 L2/L3，
  不能作为唯一安全依据。**继续 C 基线。**

---

## 10. 复现命令（只读）

### 10.1 正确的 `0x8C` 解析（核心逻辑）

```python
import struct

def parse_gpio(buf, off):
    if buf[off] != 0x8C:
        return None
    paylen = buf[off+1] | (buf[off+2] << 8)
    total = 3 + paylen
    if paylen < 20 or off + total > len(buf):
        return None
    if buf[off+3] != 1 or buf[off+4] not in (0, 1):   # rev=1; Int/Io
        return None
    pintab = struct.unpack_from("<H", buf, off+14)[0]
    resoff = struct.unpack_from("<H", buf, off+17)[0]
    if not (23 <= pintab <= resoff <= total) or (resoff - pintab) % 2:
        return None
    cnt = (resoff - pintab) // 2
    pins = list(struct.unpack_from("<%dH" % cnt, buf, off+pintab)) if cnt else []
    return {"type": "Int" if buf[off+4] == 0 else "Io",
            "len": total, "pintab": pintab, "resoff": resoff, "pins": pins}
```

对 `DSDT.aml` 从 `off=36` 扫描，命中 25 个；对 `SSDT-*.aml` 命中 0 个；
`0x144` 不在任何 `pins` 中。

### 10.2 字节搜索（期望值）

```bash
cd Captures/SysReport-20261127-0451/ACPI
python3 - <<'EOF'
pats = {
 "LE_090E0004": bytes.fromhex("04000e09"),
 "LE_000E0004": bytes.fromhex("04000e00"),
 "DWord_090E0004": bytes.fromhex("0c04000e09"),
 "DWord_000E0004": bytes.fromhex("0c04000e00"),
 "_AEI": b"_AEI",
 "ret_0x6F": bytes.fromhex("a40a6f"),
 "L6F": b"_L6F",
 "E6F": b"_E6F",
}
for f in __import__("glob").glob("*.aml"):
    b = open(f, "rb").read()
    for n, p in pats.items():
        c = b.count(p)
        if c:
            print(f, n, c, [hex(i) for i in range(len(b)) if b.startswith(p, i)][:8])
EOF
```

期望：`LE_*`/`DWord_*`/`_AEI`/`_E6F` 0；`_L6F` 仅 `DSDT.aml` 1；
`ret_0x6F` 仅 `DSDT.aml` 1（`0xA578`）。

### 10.3 运行时只读检查（E3b-2 增量，未执行）

```bash
# 1) SANV（只读 /dev/mem；地址见 §3.6）
#    P0WK 0x59B26199, P1WK 0x59B2619D, P2WK 0x59B261A1, P3WK 0x59B26156,
#    CPRT 0x59B26224, HGMD 0x59B26120, HGST 0x59B2624E
# 2) 运行时表
ls -l /sys/firmware/acpi/tables/ /sys/firmware/acpi/tables/dynamic/ 2>/dev/null
acpidump -b -o /tmp/acpi && ls /tmp/acpi
# 3) Linux 消费者
gpioinfo | sed -n '/^gpiochip/p;/line 324/p'
grep -E 'pin 230|SATA_DEVSLP_0' /sys/kernel/debug/pinctrl/INT34C5:00/pinmux-pins
grep -E 'pin 230|SATA_DEVSLP_0' /sys/kernel/debug/pinctrl/INT34C5:00/pinconf-pins
cat /sys/kernel/debug/gpio
grep -i int34c /proc/interrupts
# 4) GPE/IRQ
cat /sys/firmware/acpi/interrupts/gpe6F
# 5) dmesg 正面证据
dmesg | grep -iE 'int34c|gpio|acpi.*gpe|cannot be used as IRQ'
```

不要执行：`GEN0`、`CAGS`、`SHPO`、`devmem` 写、`gpioset`、`gpiohog`、
`echo ... > /sys/firmware/acpi/interrupts/*`、任何 SSDT/EFI 修改。

---

## 11. 参考（访问日期 2026-11-28）

| 来源 | 用途 |
|---|---|
| ACPICA `source/include/amlresrc.h` L389-410 | `AML_RESOURCE_GPIO` 布局（0x8C；ConnectionType 0=Int/1=Io；PinTableOffset +14；ResSourceOffset +17） |
| ACPICA `source/components/resources/rsmisc.c` L168-178 | `ACPI_RSC_COUNT_GPIO_PIN`：`count=(ResSourceOffset-PinTableOffset)/2`，隐式 pin count |
| ACPICA `source/components/resources/rsserial.c` L86-91 | `Gpio` 使用 `ACPI_RSC_COUNT_GPIO_PIN` |
| ACPICA/Linux `drivers/acpi/acpica/evgpeblk.c` L405-490 | 有 `_Lxx/_Exx` 的 GPE 自动使能（`ACPI_GPE_AUTO_ENABLED`） |
| Linux `drivers/acpi/sysfs.c` L700-730 | `gpe6F` flags：`EN/STS/enabled/unmasked` |
| Linux `drivers/pinctrl/intel/pinctrl-tigerlake.c` L276-280, L378 | `PINCTRL_PIN(230,"SATA_DEVSLP_0")`；`INTEL_GPP(3,226,250,320)` |
| Linux `drivers/pinctrl/intel/pinctrl-intel.c` L196-245, L544-556, L1200-1220 | `PAD_OWN`/`HOSTSW_OWN`；request 只查 PAD_OWN；IRQ 查 ACPI 模式；`gpiochip.base=-1` |
| Linux `drivers/pinctrl/pinmux.c` L619-670 | `pinmux-pins` 的 `UNCLAIMED`/`GPIO <owner>` 格式 |
| 本地 `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `GINF/GNUM/GGPE/GPCL`、`_L6F/AL6F`、`_PRW`、`_DSM/_CRS` |
| 本地 `SSDT-2.dsl` / `SSDT-5.dsl` | `P0L6..P3L6`、`P0EW..P3EW`、`AL6F` |
| 本地 `raw-data/e3b-20261128-102154/e3b-gnvs/e3b.json` | GNVS/PINR/whole scan |
| 本地 `raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt` | SANV、8 pads、candidate |
| 本地 `Backups/stable-hardmask-20261127-1938/OC/config.plist` | Add/Patch、stable config hash |
| `phase3/sources/macos-gpe-runtime.txt` | macOS ACPI/VoodooGPIO 字符串（L1/L3） |

---

## 12. 一句话总结

**ACPI 表里没有 GPP_E_4 的静态、动态数据或 overlay 引用；GPE 0x6F 是 `_PRW` 为
WiFi/WWAN/SD wake 合法使能的共享 GPE，`_L6F` 只服务那四个 pad，E4 是额外的 OR 源。
Linux 的 `gpioinfo`/pinctrl 只能排除“采样时的 Linux consumer”，不能排除
SMM/EC/固件/板级 net；因此“无静态引用”是 L1/L2，“无运行时消费者”仍是 L3。
只读 E3b-2 增量（SANV + dynamic 表 + pin 230/line 324 + GPI_IS/IE）可以把可观测层
收窄；最终闭合仍需 GEN0 写实验或硬件测量，B1 继续 NO-GO。**

---

*End of H3. Read-only; no ACPI/EFI/BIOS/SSDT change; no hardware register write; no reboot.*
