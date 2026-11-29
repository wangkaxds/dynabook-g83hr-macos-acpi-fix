# D — GNVS / 板级设备映射（Dynabook G83/HR，BIOS 8.60）

> 只读调查。未执行 E3b 脚本，未写任何寄存器/sysfs/EFI/磁盘，未重启。
> 依据：`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`（SHA256 `b97a49fa…b44c`）、
> `SSDT-5.dsl`、E2/E3 bundle（`<SD_VOLUME>/gpe-diag/e2e3-20261128-082059` 及其只读副本）。

## 0. 结论（先看这里）

1. **GNVS 偏移全部复核正确**：`GFPS 0x465`、`GFPI 0x469`、`GBTK 0x471`、
   `GBTI 0x475`、`GPDI 0x479`，另有 `GPLI 0x47D`。均为 32-bit、字节对齐；
   0x400–0x520 区间没有非字节对齐字段。E3 只 dump 了 GNVS 0x950 以后，**没有**
   读到这 5 个字段，所以“g14p4 属于触控/蓝牙/指纹”目前仍未被证实。
2. ACPI GPIO 描述符不是字面上的 `0x00GGRRRR`：AML 只看
   `group=(v>>16)&0xFF`、`pin=v&0xFFFF`，**bit31..24 被完全忽略**。
   本机 GNVS 实际值带 `0x09` tag（例：`PSWP=0x090C0005`）。因此 E3b 必须用
   `(v & 0x00FFFFFF) == 0x000E0004` 比较，不能直接比较 `0x000E0004`。
3. DSDT 中与这 6 个字段（含 `GPLI`）相关的 GpioInt/GpioIo 消费者有 4 类设备：
   `TPD0`（GPDI，4 个 I2C 实例）、`TPL1`（GPLI）、`BTH0`（GBTI/GBTK）、
   `SPI1/SPI2.FPNT`（GFPI/GFPS）；另有 `SPFD` 的字面 pin（不相关）。
   **没有任何一处直接写 group14/pin4**；是否间接引用完全取决于 6 个已知
   GPIO 字段（外加未被引用的 `WBBR`）的运行时值。E3b 是当前最直接的低风险手段。
4. 已读到的 GNVS 值中，`PSWP/PSW2/WLWK/WWKP` 分别是 g12p5、g12p4、g11p23、
   g11p9，**都不是 g14p4**；因此 WWAN/WLAN/SD/PCIe 的 ACPI wake pin 可以被
   排除为 g14p4。SD 读卡器另由 E2（拔卡无变化）独立排除。
5. 目前最值得注意的线索：E3 的 GNVS dump 里 `GPLR=0x090E0006`（g14p6，
   GPP_E_6），而 `GPLR` 在 SSDT-5 中是 `I2C1.TPL1`（TrackPoint）的
   reset/power 辅助 GPIO。说明 **GPP_E 本来就是本机设备 GPIO 在用的一组 pad**；
   `GPDI=0x000E0004`（g14p4）因此是合理的候选，但仍需 E3b 读取确认。

---

## 1. 证据等级

| 级别 | 内容 |
|---|---|
| **Level 1 — 直接观察** | DSDT/SSDT 行号与字段偏移；GPCL/GPCH 表；GpioInt/GpioIo 资源模板；E3 GNVS 0x950 窗口原始字节；E3 的 g14p4 STS/GEN 读数；Linux `pinctrl-tigerlake.c` 的 pin 230 = `SATA_DEVSLP_0`。 |
| **Level 2 — 高置信推断** | `GNUM/GGRP/GNMB` 的编码规则；`g14p4` 在 ACPI 侧没有被任何 `_CRS` 直接引用；0x6F 是 Intel 2-tier master GPE（EDK2 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER=0x6F`），GPP_E 的 pad 汇聚到它；E3 的单一 `STS=1 & GEN=1` 候选是 g14p4。 |
| **Level 3 — 假设** | g14p4 的板级物理信号（触控 IRQ / 蓝牙 IRQ / 指纹 IRQ / SATA DEVSLP / strap）；未直接观测“清 g14p4 STS 后 0x6F 立即消失”。 |
| **Level 4 — 已排除/不支持** | SD 卡插入状态作为稳态源（E2）；PSW2/AL6F 八个 pad 作为源（E3）；WWAN/WLAN/SD/PCIe 的 ACPI wake pin 等于 g14p4（GNVS 值不符）；`_L6F` 内部会清 g14p4（它不覆盖 group14）。 |

---

## 2. GNVS 块复核

### 2.1 字段表（`Field (GNVS, AnyAcc, Lock, Preserve)`，DSDT 669 行起）

| 字段 | 偏移 | 宽度 | DSDT 行 | 用途 |
|---|---:|---:|---:|---|
| `GFPS` | `0x465` | 32 bit | 1055 | `SPI1/SPI2.FPNT._CRS` 的 `GpioIo` 输出（fingerprint power/reset） |
| `GFPI` | `0x469` | 32 bit | 1056 | `FPNT._CRS` 的 `GpioInt`（fingerprint IRQ） |
| `WBBR` | `0x46D` | 32 bit | 1057 | 本 DSDT 中未被任何方法引用；E3b 也解码并纳入扫描 |
| `GBTK` | `0x471` | 32 bit | 1058 | `BTH0._CRS` 的 `GpioIo` 输出（BT kill） |
| `GBTI` | `0x475` | 32 bit | 1059 | `BTH0._CRS` 的 `GpioInt`（BT IRQ/wake） |
| `GPDI` | `0x479` | 32 bit | 1060 | `I2C0..I2C3.TPD0._CRS` 的 `GpioInt`（touchpad IRQ） |
| `GPLI` | `0x47D` | 32 bit | 1061 | `I2C0..I2C3.TPL1._CRS` 的 `GpioInt`（trackpoint IRQ） |

计算方式：从 669 行起逐字段累加位宽，遇到 `Offset (0x...)` 直接跳到该偏移；
0x400–0x520 区间内没有非字节对齐字段。`GFPS` 等字段虽然偏移不是 4 的倍数
（0x465 % 4 = 1），但仍是完整的 32-bit little-endian 值。

### 2.2 ACPI GPIO 编码

DSDT 中的解码方法（`Scope (_SB)`，10377–10429 行）：

```
GINF(group, idx) = GPCL[group][idx]           // PCHS == PCHL == 2
GGRP(v)          = (v >> 16) & 0xFF           // bits 23..16
GNMB(v)          =  v        & 0xFFFF         // bits 15..0
GNUM(v)          = GPCL[group][6] + GNMB(v)   // ACPI GPIO number
GADR(group, reg) = LPCB + GPCL[group][0] + GPCL[group][reg]
```

要点：

- **bit31..24 不参与解码**。本机 GNVS 值带 `0x09` tag，例如
  `PSWP=0x090C0005` → group 0x0C、pin 5；`GPLR=0x090E0006` → group 14、pin 6。
  tag 的语义未在 AML 中使用，不能拿它做匹配。
- `0x000E0004` 的逻辑含义是 **group 14、pin 4**；实际存储值可能是
  `0x090E0004`。E3b 用 24-bit mask 比较。
- `GNUM(0x000E0004)` = `GPCL[14][6] + 4` = `0x140 + 4` = **324**。
- `GADR(14, 2)` = `LPCB + 0x6A0000 + 0x0A70` = GPP_E 的 PADBAR；
  pad4 的 PADCFG0 = `+ 4*0x10` = `LPCB + 0x6A0AB0`。

### 2.3 GPCL[14]（DSDT 10097–10106 行）

```
{ 0x006A0000, 0x19, 0x0A70, 0xBC, 0x40, 0x014C, 0x0140 }
   community   pads  PADBAR  HOSTSW PADOWN GPE_STS  GPIO base
```

- `[3]=0xBC` = **HOSTSW_OWN**（每 pad 1 bit，1=host/OS 所有；`SHPO/GHPO` 读写它）。
- `[4]=0x40` = **PAD_OWN**（`GGPO` 读它；本 DSDT 按 2 bit/pad 取，现代 Linux 按 4 bit/pad）。
- `[5]=0x014C` = **GPI_GPE_STS**；`+0x20=0x016C` = **GPI_GPE_EN**（`ISME` 的 `GENX`）。
- `[6]=0x0140` = ACPI GPIO number base（不是寄存器偏移）。

- community `0x6A0000` 与 `GPI0._CRS` 的 `CMH4 = LPCB + 0x006A0000`
  （DSDT 22251–22252）一致；Linux `pinctrl-tigerlake` 中该窗口是
  GPP_C/GPP_F/HVCMOS/GPP_E/JTAG 所在 community。
- `pads=0x19=25`，pin 4 在范围内。
- `GPIO base=0x140=320`，所以 ACPI GPIO 324 = 320+4 = GPP_E_4。
  注意：**324 是 ACPI GPIO 编号（`GNUM` 的返回值），不是 Linux global GPIO 编号**；
  Linux pinctrl 的 pin index 是 230，gpiochip 的全局编号由内核动态分配。
- Linux pin 表：GPP_E 的 pin index 从 226 开始，`226+4=230`；
  `PINCTRL_PIN(230, "SATA_DEVSLP_0")`。**这是 SoC 默认 pin 名，不是板级网络名。**

---

## 3. GpioInt/GpioIo 消费者逐项分析

> 所有 `GpioInt/GpioIo` 都在 DSDT；SSDT 中没有 GPIO 资源模板。

### 3.1 `TPD0` — I2C HID 触控板（4 个实例）

| 项 | 内容 |
|---|---|
| 设备 | `\_SB.PC00.I2C0.TPD0`、`I2C1.TPD0`、`I2C2.TPD0`、`I2C3.TPD0` |
| DSDT | I2C0：63537–63684；I2C1：63876–64023；I2C2：64215–64362；I2C3：64554–64701 |
| 资源 | `GpioInt (Level, ActiveLow, ExclusiveAndWake, PullDefault, 0, "\\_SB.GPI0")` |
| 引脚 | `_INI` 中 `INT1 = GNUM(GPDI)`（63569、63908、64247、64586） |
| 备用 | 若 `OSYS < 0x07DC` 或 `TPDM != 0`，返回 `Interrupt(Level, ActiveLow, ExclusiveAndWake)`，中断号 `INUM(GPDI)` |
| 存在条件 | `_STA`：`TPDT != 0` 且 `I2CN & 1`；每条 I2C 总线一个 bitmask（`SDS0..SDS3`），bit0=TPD0、bit1=TPL1 |
| 唤醒 | `_S0W=3`；`ExclusiveAndWake` 表示该 GPIO 可唤醒；但 TPD0 **没有 `_PRW`**，唤醒走 GPIO GPE 路径，不走 `_PRW` |
| 作用 | 触控板中断/唤醒；`_INI` 还会按 `TPDM` 调 `SHPO/SGRA/SGII/GRXE` 配置 pad |

**关键点**：`GPDI` 是 4 个 TPD0 共用的一个 GNVS 字段；实际只有 `SDSx` 置位的
那一条 I2C 总线上的 TPD0 会启用。若 `GPDI=0x090E0004`，则触控板 IRQ 就是
g14p4，且是 **Level/ActiveLow** 输入。

> 注意：`TPD0._INI` 的 `SHPO(GPDI,1)` 写的是 **HOSTSW_OWN**（host/OS 所有权），
> 不是 `GPI_GPE_STS`；GPIO 中断的 ack 走 `GPI_IS`（community+0x100），
> 与 GPE STS（community+0x140）是两条路。因此“触控板 IRQ 正常工作”与
> “GPI_GPE_STS bit4 仍锁存”可以同时成立。这一条对 H1（设备 IRQ）很关键。

### 3.2 `TPL1` — TrackPoint（4 个实例）

| 项 | 内容 |
|---|---|
| 设备 | `I2C0..I2C3.TPL1` |
| 资源 | `GpioInt (Level, ActiveLow, Exclusive, ...)`（63698、64037、64376、64715） |
| 引脚 | `GNUM(GPLI)`（63723 等） |
| 唤醒 | `Exclusive`（不是 `ExclusiveAndWake`），`_S0W=4`；**不是唤醒源** |
| 作用 | TrackPoint 中断；SSDT-5 的 `PON/POFF` 还会用 `GPLP/GPLR`（power/reset） |

### 3.3 `BTH0` — UA00 蓝牙

| 项 | 内容 |
|---|---|
| 设备 | `\_SB.PC00.UA00.BTH0`，`_HID="INT33E1"`（DSDT 56006–56090） |
| 资源 1 | `GpioIo (Exclusive, ..., OutputOnly)`，引脚 `GNUM(GBTK)`（56030–56046）→ BT kill |
| 资源 2 | `GpioInt (Edge, ActiveLow, ExclusiveAndWake, ...)`，引脚 `GNUM(GBTI)`（56036–56046）→ BT IRQ/wake |
| 备用 | `SDM9 != 0` 时用 `Interrupt(Edge, ActiveLow, ExclusiveAndWake)`，中断号 `INUM(GBTI)` |
| 存在条件 | `_STA`：`SDS9 == 2`（56079–56087） |
| 唤醒 | `_S0W=2`；`ExclusiveAndWake`；没有 `_PRW`，同样走 GPIO GPE |
| `_INI` | `SHPO(GBTI,1)`、`SHPO(GBTK,1)`（56015–56019）设置 HOSTSW_OWN（host 所有权），不是清 GPE 状态 |

**关键点**：`GBTI` 是 **Edge/ActiveLow** 输入；即使它等于 g14p4，边沿触发本身
不应造成 level GPE 风暴，除非硬件 GPE 被配置成 level（PCH GPIO GPE 的
RXEVCFG 由 PADCFG0 决定，不一定跟随 ACPI 的 Edge 描述）。`GBTK` 是输出，
若等于 g14p4，则风暴来自“输出被驱动到某个电平 + GPE 被使能”，不是设备 IRQ。

### 3.4 `SPI1/SPI2.FPNT` — 指纹

| 项 | 内容 |
|---|---|
| 设备 | `\_SB.PC00.SPI1.FPNT`（64893–65072）、`SPI2.FPNT`（65081–65261） |
| 资源 1 | `GpioIo (Exclusive, ..., OutputOnly)`，引脚 `GNUM(GFPS)` → power/reset |
| 资源 2 | `GpioInt (Level, ActiveLow, ExclusiveAndWake, ...)`，引脚 `GNUM(GFPI)` → fingerprint IRQ |
| 资源 3 | `GpioIo (Exclusive, ..., InputOnly)`，引脚 `GNUM(GFPI)`（某些 FPTT 组合） |
| 备用 | `Interrupt(Level, ActiveLow, ExclusiveAndWake)`，中断号 `INUM(GFPI)` |
| 触发调整 | `FPTT==2/6` 时改为 Edge/High；`FPTT==4` 只改 `ILVL/ITRG` |
| 存在条件 | `_STA`：`FPTT != 0` 且 `SPIP == 1`；SPI1 的 `SPIP=SDS7`，SPI2 的 `SPIP=SDS8` |
| 唤醒 | `ExclusiveAndWake`；FPNT 没有 `_S0W`，也没有 `_PRW`；唤醒只能走 GPIO GPE 路径 |
| `_INI` | `SHPO(GFPI,1)`、`SHPO(GFPS,1)` 设置 HOSTSW_OWN（host 所有权），不是清 GPE 状态 |

**关键点**：`GFPS` 是输出，`GFPI` 是输入 IRQ。两者都可能等于 g14p4，但
物理机制完全不同：前者是“输出电平触发 GPE”，后者是“传感器把 IRQ 拉低”。

### 3.5 其他 GpioInt/GpioIo

- `\_SB.PC00.SPI1.SPFD`（Intel SPI OED/CVF，72994–73080）：字面引脚
  `0x008F`、`0x008D`、`0x0165`，均不是 `0x0144`。
- `\_SB.PC00.PINR(pin, group)`（56167–56181）被 camera/PMIC 类动态方法
  （如 `DSC0`，57043 起）调用；它用两个 8-bit GNVS 字段，而不是 32-bit 描述符。
- 没有其他设备直接引用 group14/pin4。

### 3.6 `GGPE` / 2-tier master GPE 0x6F

**0x6F 是 Intel PCH 的 2-tier master GPE，不是某个 pad 的专属 GPE。**
EDK2 TGL 头文件定义 `PCH_GPIO_2_TIER_MASTER_GPE_NUMBER = 0x6F`，
注释说明所有映射到 2-tier 的 GPIO group 共用一个 master GPE_111（0x6F）。
GPP_E 不在 `GEI0..2/GED0..2 = (2,0),(3,0),(5,0)` 的 3 个 direct 表项里，
因此属于 2-tier；其 pad 的 `GPI_GPE_EN & GPI_GPE_STS` 会汇聚到 0x6F。
这是 Agent A/B 已交叉核实的架构事实（L1/L2）。

`GPI_GPE_EN` 没有 AML 写者（`CAGS` 只清 STS，`ISME` 只读 STS&GEN），
Linux `pinctrl-intel` 也不写 `GPI_GPE_EN`；GEN bit4=1 更像固件
（BIOS/FSP/ME/SMM）在 boot 时置的（Agent B 的结论，L2）。

注意两层 enable 不要混淆：PCH GPE0 的 `EN`（0x187D bit7）由 ACPICA 在
`_L6F` handler 的生命周期内管理（Agent C 的结论）；GPIO 侧的
`GPI_GPE_EN`（0xFD6A016C bit4）是另一层，固件置的。E3 采样到的
`EN=0` 是 ACPICA dispatch 窗口，不是“未使能”。

`GGPE(v)`（DSDT 10431–10464）的 0x6F 回退是同一架构的 AML 侧表现：
任何非 direct group 都返回 0x6F。**但是**：DSDT 在 8513–8594 行按 GNVS
条件创建的 `RP03/04/05/08.PPRW` 并没有被任何 `_PRW` 调用
（SSDT 中所有 `_PRW` 都返回硬编码的 `GPRW(0x69/0x6D,4)`），
所以“`_PRW` → GGPE → 0x6F”不是本机 0x6F 使能的证据。

仍未直接观测的是：清 g14p4 的 GPIO GPE STS 后 0x6F 是否立即消失。
这需要写寄存器（RW1C），未获授权；因此“g14p4 是当前唯一
`STS=1 & GEN=1` 的非 direct pad”是强证据，但不是写寄存器级的因果证明。

> 注意：以上是**原始固件表**的结论；macOS 侧 OpenCore 可能注入/重命名
> `_PRW`（配置里有 RP03/04/05/08 `_PRW→XPRW`），patched tables 需另核。
> macOS 侧 `GGPE 0x6F→0x69` 补丁与 Linux 的 0x6F 机制不能直接互推。

---

## 4. group14 / pin4 / gpio324 搜索

### 4.1 所有 DSDT/SSDT 文本

| 搜索 | 结果 |
|---|---|
| 字面 `0x000E0004` / `0x090E0004` | **0 处** |
| 字面 `0x144` 作为 pin list 值 | 只在 GPCL/GPCH 的寄存器/基址常量中出现；没有作为 GpioInt/GpioIo pin list 值 |
| `PINR(4, 14)` | 无；`PINR` 的实参都是 GNVS 字段 |
| SSDT 中的 `GpioInt/GpioIo` | **0 处**（全部在 DSDT） |
| `GGPE(0x000E0004)` | 无；`GGPE` 只在 `PPRW` 方法里被 PSWP/PSW2/WLWK/WWKP 调用，而 `PPRW` 未被任何 `_PRW` 引用（见 3.6） |

### 4.2 间接引用：GNVS 运行时值

E3 已 dump 的 GNVS 0x950–0x9E0 可解出以下值（Level 1；
`GPLP/GPLR/GPI1/TPP1/TPR1` 由 E3 raw hexdump 0x970 行手工解码）：

| 字段 | 原始值 | group/pin | ACPI GPIO | 用途 |
|---|---|---:|---:|---|
| `PSWP` | `0x090C0005` | g12p5 | 293 | RP05/RP21 wake |
| `PSW2` | `0x090C0004` | g12p4 | 292 | RP08/RP01 / SD reader |
| `WLWK` | `0x090B0017` | g11p23 | 279 | RP03 wake |
| `WWKP` | `0x090B0009` | g11p9 | 265 | RP04/RP09 wake |
| `GPLP` | `0x0907000E` | g7p14 | 142 | I2C1 TPL1 power |
| `GPLR` | **`0x090E0006`** | **g14p6** | **326** | I2C1 TPL1 reset |
| `GPI1` | `0x090C0012` | g12p18 | 306 | I2C0/2 TPD0 power |
| `TPP1` | `0x090C0007` | g12p7 | 295 | I2C0/2 TPD0 power |
| `TPR1` | `0x090C0011` | g12p17 | 305 | I2C0/2 TPD0 reset |

> `GPLR=g14p6` 说明固件确实把 GPP_E 的 pad 分配给 `I2C1.TPL1` 的 reset/power；
> 这提高了 `GPDI=g14p4` 的可信度，但仍不是证明。**E3 没有读 0x465–0x47D。**
> 表中 GPLP/GPLR、GPI1/TPP1/TPR1 的 “power/reset” 角色是按 SSDT-5 的
> `PON/POFF` 调用顺序推测，未在注释中标注；不影响 g14p4 的判定。
>
> E3 还看到 g14 bit16 `GEN=1, STS=0`（GPP_E_16，SoC 名 `ISH_GP_7`）：
> 已使能但未断言，不是当前源；E3b 的 pad 读只碰 pin4，不碰 bit16。

### 4.3 手机数据

对 `<SD_VOLUME>/gpe-diag/e2e3-20261128-082059` 全目录搜索
`touchpad|bluetooth|fingerprint|wwan|sata|devslp|gpp_e|group14|0x144|324`：

- 只有 E3 自己的 `e3.txt/e3.json` 和 `E2E3_SUMMARY.md` 提到 `gpio 324`；
- 没有任何 pin 名、设备名、`lspci`、`pinmux-pins`、`dmesg` 或 GNVS 0x460 窗口；
- `gpeA.log` 只有 GPE 计数。

**结论：手机数据不足以完成设备映射；E3b 是必要的。**

---

## 5. 候选对比

| 候选 | ACPI 字段 | 当前已知值 | 资源类型 | 若匹配的确认证据 | 若匹配的排除/反证 | 当前状态 |
|---|---|---|---|---|---|---|
| 触控板 IRQ | `GPDI` | **未知** | GpioInt Level/ActiveLow/ExclusiveAndWake | `GPDI & 0xFFFFFF == 0x000E0004`；`SDS0..3` 有置位；PADCFG0 `PMODE=0`、`RXEVCFG=level`、`RX=0`；i2c-hid 已绑定 | `GPDI` 不是 g14p4；`SDS0..3` 全 0；PADCFG0 `PMODE!=0` | **首要待测**（GPLR=g14p6 使其 plausible） |
| TrackPoint IRQ | `GPLI` | **未知** | GpioInt Level/ActiveLow/Exclusive（非 wake） | `GPLI` 匹配；`SDSx` 对应位；PADCFG0 输入低 | `GPLI` 不是 g14p4；`Exclusive` 不支持 wake | 次要 |
| 蓝牙 IRQ/wake | `GBTI` | **未知** | GpioInt Edge/ActiveLow/ExclusiveAndWake | `GBTI` 匹配；`SDS9==2`；PADCFG0 `PMODE=0`；BT 驱动已绑定 | `GBTI` 不是 g14p4；`SDS9!=2`；Edge 不应产生 level 风暴 | 次要 |
| 蓝牙 kill | `GBTK` | **未知** | GpioIo OutputOnly | `GBTK` 匹配；PADCFG0 `TX=1`、`PMODE=0` | `GBTK` 不是 g14p4；输出 pin 不产生设备 IRQ，但 TX 电平仍可使 GPE STS 置位 | 低 |
| 未引用字段 | `WBBR` | **未知** | 未知（DSDT 无消费者） | `WBBR` 匹配；且 `target_scan` 无其他命中 | `WBBR` 不是 g14p4 | 低（可能是保留/驱动侧） |
| 指纹 IRQ | `GFPI` | **未知** | GpioInt Level/ActiveLow/ExclusiveAndWake | `GFPI` 匹配；`FPTT!=0`；`SDS7/8` 对应；PADCFG0 输入低 | `GFPI` 不是 g14p4；`FPTT==0`；指纹未供电 | 中等（SPI1 在 GPP_E community） |
| 指纹 power/reset | `GFPS` | **未知** | GpioIo OutputOnly | `GFPS` 匹配；`FPTT!=0`；PADCFG0 `TX=1`、`PMODE=0` | `GFPS` 不是 g14p4；输出 pin 不产生设备 IRQ，但 TX 电平仍可使 GPE STS 置位 | 中等 |
| WWAN wake | `WWKP` | `0x090B0009`（g11p9） | GpioInt via `_PRW` | — | **值已不是 g14p4** | **Level 4 排除** |
| WLAN wake | `WLWK` | `0x090B0017`（g11p23） | GpioInt via `_PRW` | — | **值已不是 g14p4** | **Level 4 排除** |
| SD reader | `PSW2` | `0x090C0004`（g12p4） | GpioInt via `_PRW` | — | **值已不是 g14p4**；E2 拔卡无变化 | **Level 4 排除** |
| PCIe RP wake | `PSWP` | `0x090C0005`（g12p5） | GpioInt via `_PRW` | — | **值已不是 g14p4** | **Level 4 排除** |
| SATA DEVSLP / strap | 无 ACPI 消费者 | — | 无 | 六个已知 GPIO 字段（+`WBBR`）都不匹配；PADCFG0 `PMODE=1`（native function；该 pin 的 SoC 名为 `SATA_DEVSLP_0`）；HOSTSW_OWN bit4=0 / PAD_OWN=ACPI 或 native | 任一字段匹配；`PMODE=0` 且驱动已绑定 | **若 E3b 全不匹配，则升级为首选** |
| 其他板级信号（传感器/开关） | 无 ACPI 消费者 | — | 无 | 六个已知 GPIO 字段（+`WBBR`）都不匹配；PADCFG0 为 native/GPIO 且无消费者 | 任一 ACPI 字段匹配 | 备选 |

> “排除”只针对该设备在 **ACPI 中描述的那一个 wake/IRQ pin**；不排除该设备还有
> 另一个未在 ACPI 中描述的板级信号落在 g14p4。
>
> 另一个关键点：设备 IRQ 正常工作 ≠ GPE 风暴消失。GPIO 中断 ack 走
> `GPI_IS`（+0x100），GPE 状态是 `GPI_GPE_STS`（+0x140），两条路独立；
> 触控板/指纹/BT 驱动即使正常 ack IRQ，也不会清 `GPI_GPE_STS`。

---

## 6. E3b 只读探针设计

脚本：`E3B-INVESTIGATION/scripts/e3b_gnvs_probe.py`（未执行；仅做语法/纯函数校验）。
SHA256：`243a882bf10f790f9c3e24026b6e630b503406802bae338e0a6074a6138a483a`
（本报告生成时；若脚本再改，交接前重新计算）。

### 6.1 地址可信链（不盲用旧绝对地址）

1. 读 `/sys/firmware/acpi/tables/DSDT`，计算 SHA-256；
   必须等于 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`，
   否则 **refuse**（退出码 2），不读任何地址。
2. 从同一份 AML 解析：
   - `OperationRegion (GNVS, SystemMemory, 0x59AED000, 0x0ABD)` 的两个常量；
   - `Name (PNVB, 0x59B26B18)` / `Name (PNVL, 0x02D8)`；
   - `Name (SANB, 0x59B26098)` / `Name (SANL, 0x01BC)`。
   解析值优先；常量只作 fallback。若解析值与已知值不同，打印 WARNING 并以解析值为准。
3. 读 `/proc/iomem`，要求 GNVS/PNVA/SANV 的整个区间落在
   `ACPI Non-volatile Storage` 范围内，且不是 `System RAM`；否则 refuse。
4. 读 PNVA：`PCHS @0x00`、`LPCB @0x9C`、`GEI0..2 @0xA0..0xA2`、
   `GED0..2 @0xA3..0xA5`。要求 `PCHS==2`（才可用 GPCL；否则跳过 pad 读）、
   `LPCB` 页对齐且在 `0xE0000000..0xFFFFFFFF`。
5. 读 SANV 的 `CPRT @0x18C`，确认仍为 0（`_L6F` 不进入 `P*L6`）。

### 6.2 访问方式

- `/dev/mem` 只用 `os.open(path, os.O_RDONLY)`；
- `mmap.mmap(fd, 0x1000, mmap.MAP_SHARED, mmap.PROT_READ, offset=page)`；
- 失败时退回 `os.pread`（仍然只读）；
- 不写任何寄存器、sysfs、EFI、PCI config 或磁盘设备；不重启；
- 只写 `<outdir>/e3b.json` 和 `<outdir>/e3b.txt`；
- pad 段默认关闭，只有 `--read-pad` 才执行；MMIO 读可能与 pinctrl 驱动并发，
  必要时重复采样（只读重复不改变状态）。

### 6.3 读取内容

| 区域 | 地址 | 宽度 | 说明 |
|---|---|---:|---|
| GNVS window | `GNVS+0x3E0 .. +0x4C0` | 0xE0 | 覆盖 SDS0..9、TPDT/M、TPLT/M、FPTT/M、SDM9 和 GPIO 字段（含 `WBBR`） |
| GNVS whole | `GNVS .. +0xABD` | 0xABD | 用于 24-bit 掩码扫描 + `PINR()` 8-bit group/pin 对 |
| PNVA | `PNVA .. +0xA8` | 0xA8 | PCHS/LPCB/GEI/GED |
| SANV | `SANV .. +0x1BC` | 0x1BC | CPRT/HGMD |
| PADCFG0 | `LPCB+0x6A0AB0` | 4 | 可选；GPP_E_4 的 PADCFG0 |
| PADCFG1 | `LPCB+0x6A0AB4` | 4 | 可选；终止/上拉 |
| GPE STS | `LPCB+0x6A014C` | 4 | 可选；GPCL[14][5] + dword0 |
| GPE EN | `LPCB+0x6A016C` | 4 | 可选；STS+0x20，`ISME` 的 GENX |
| HOSTSW_OWN | `LPCB+0x6A00BC` | 4 | 可选；bit4=1 表示 host/OS 所有，0 表示 ACPI/固件所有 |
| PAD_OWN | `LPCB+0x6A0040` | 4 | 可选；pad owner（本 DSDT 按 2 bit/pad 读，现代 Linux 4 bit/pad） |

**可选 pad 读的地址推导**（DSDT 10466–10497、10791–10845）：

```
PADCFG0 = LPCB + GPCL[14][0] + GPCL[14][2] + pin*0x10
        = LPCB + 0x6A0000 + 0x0A70 + 4*0x10
        = 0xFD6A0AB0        (LPCB=0xFD000000)
PADCFG1 = PADCFG0 + 4       = 0xFD6A0AB4
GPE STS = LPCB + 0x6A0000 + 0x014C = 0xFD6A014C
GPE EN  = GPE STS + 0x20           = 0xFD6A016C
HOSTSW_OWN = LPCB + 0x6A0000 + 0x00BC = 0xFD6A00BC
PAD_OWN    = LPCB + 0x6A0000 + 0x0040 = 0xFD6A0040
```

安全性论证：

- 这些地址都在 `GPI0._CRS` 声明的 `LPCB+0x006A0000`、长度 0x10000 的
  Memory32Fixed 窗口内（DSDT 22251–22252）；
- `/proc/iomem` 中该窗口应显示为 `INT34C5:xx`（E3 对 0x6E 窗口已见同名资源）；
  若该窗口未列出或落在 `System RAM`，pad 段整体跳过（fail closed）；
- 每个读都是 4 字节对齐、4 字节宽，位于 pad 的 16 字节 PADCFG 块内；
- 不读 clear-on-read 寄存器；GPE STS/EN、PADCFG0/1 均为普通状态/配置寄存器；
- 若读数全为 `0xFFFFFFFF`，标记 `plausible=false`，不当作数据。

### 6.4 输出与判定

`e3b.json` 字段：

```
schema, timestamp_utc, host{kernel,arch,cmdline}, safety{...},
dsdt{sha256,expected,match},
iomem{nvs_ranges,checks{gnvs,pnva,sanv,gpp_e_4}},
addresses{gnvs_base,...,pchs,lpcb,gei,ged,sanv_cprt},
gnvs{window{start,len,hex},whole_len,osys},
decode{GFPS,GFPI,WBBR,GBTK,GBTI,GPDI,GPLI,...},
target_scan[], pinr_pairs[],
padcfg{padcfg0,padcfg1,gpe_sts,gpe_en,hostsw_own,pad_own,plausible},
sysfs{...}, conclusion, errors[]
```

判定：

- `conclusion = "target-used-by:GPDI"` 等：对应字段的 `(v & 0xFFFFFF) == 0x000E0004`；
- `conclusion = "target-not-in-gnvs-pins"`：六个已知 GPIO 字段
  （外加 `WBBR`）都不匹配；
  结合 `target_scan` / `pinr_pairs` 为空，可把 g14p4 归为 ACPI 未描述信号；
  `target_scan` 是逐字节扫描，命中在六个已知字段之外时只能当线索，
  需要人工核对字段边界（可能是相邻字节拼出的巧合）。
- `conclusion = "refused:dsdt-mismatch" / "refused:address-not-nvs"`：
  不产生任何硬件结论。

### 6.5 运行方式（供后续授权后使用）

```
# 只做地址/哈希检查，不打开 /dev/mem：
python3 e3b_gnvs_probe.py --outdir . --plan-only

# 完整只读（GNVS 段默认读；pad 段需显式开启）：
python3 e3b_gnvs_probe.py --outdir /root/e3b-results
python3 e3b_gnvs_probe.py --outdir /root/e3b-results --read-pad
```

> 本次调查**没有执行**该脚本；只做了 `ast.parse` 和纯函数单测
> （GNVS/PNVA/SANB 解析、`decode_desc(0x090E0004)`）。

---

## 7. 未解决项

1. **GNVS 六个已知 GPIO 字段（+`WBBR`）的运行时值未知**：`GFPS/GFPI/WBBR/GBTK/GBTI/GPDI/GPLI`
   是否等于 `0x090E0004`，只能由 E3b 回答。
2. **g14p4 的物理网络未知**：默认 pin 名 `SATA_DEVSLP_0` 只是 SoC 功能名；
   Dynabook 板级原理图不可得。
3. **因果判决未做**：2-tier 架构支持 g14p4 汇聚到 PCH GPE 0x6F，
   E3 也看到唯一 `STS=1 & GEN=1` 的非 direct 候选；但
   “清 g14p4 的 GPIO GPE STS 后 0x6F 立即消失”需要写寄存器，未授权。
4. **GPE 0x6F 的 EN=0 是采样伪像（Agent C 已解释）**：ACPICA 在
   `acpi_ev_gpe_dispatch()` 派发前主动关 EN，1 Hz 采样多落在关闭窗口；
   `gpe6F` 计数在涨就证明检测瞬间 `STS & EN` 为 1。不要再把 EN=0
   当作“未使能/固件未使能”的证据。
5. **PADCFG0 的 PMODE/RXSTATE/TXSTATE 未知**：无法判断 g14p4 是输入、
   输出还是 native function；这是区分“设备 IRQ 拉低”与“输出/strap”的关键。
6. **`GPLR=0x090E0006` 只证明 GPP_E 被设备 GPIO 使用，不证明 GPDI=g14p4**；
   不要把它当成结论。

---

## 8. 给 Agent G 的 3–5 个判别性检查

1. **先跑 E3b 的 GNVS 段（可 `--plan-only` 先验地址，再完整只读）**：
   看 `GPDI/GBTI/GFPI/GFPS/GBTK/GPLI`（以及未被引用的 `WBBR`）是否有且仅有一个等于
   `0x090E0004`。这是最直接把“设备候选”从假设变成 Level 1 的检查。
   同时看 `target_scan` 和 `pinr_pairs` 是否为空。
2. **读 PADCFG0 的 `PMODE/RXEVCFG/RXINV/RX/TX`**：
   - `PMODE=1` → native function（该 pin 的 SoC 名为 `SATA_DEVSLP_0`），
     强烈支持 “SATA DEVSLP/strap” 而非设备 GPIO；
   - `PMODE=0` 且 `RX=0`、`RXEVCFG=level` → 输入被拉低，支持设备 IRQ 卡死；
   - `PMODE=0` 且 `TX=1` → 输出被驱动高，支持 GFPS/GBTK 型输出触发 GPE。
3. **同一时刻对比四组状态**：GPIO GPE STS bit4（0xFD6A014C）、
   GPE EN bit4（0xFD6A016C）、HOSTSW_OWN bit4（0xFD6A00BC，
   1=host/OS 所有）、PCH GPE0 EN byte 0x187D bit7（`/dev/port`，只读），
   以及 `/sys/firmware/acpi/interrupts/gpe6F` 的计数/flags。
   如果 STS bit4 与 gpe6F 计数同步翻转，而 HOSTSW_OWN bit4 不变，
   则“pad→GPE 0x6F”链路得到强支持。EN=0 的采样伪像已由 Agent C 解释，
   重点看 pad 侧 STS 与计数的相关性，而不是单次 EN 读数。
4. **读只读的 ACPI 设备清单**：`/sys/bus/acpi/devices/*/{hid,status,path}`
   中 `TOSB1000`/`PNP0C50`（TPD0）、`INT33E1`（BTH0）、`INTC1058`（FPNT）
   是否为 status 15；再对照 `SDS0..3/SDS7/8/SDS9/FPTT`。
   若候选设备根本不存在，则即使其 GNVS 字段等于 g14p4，也只能是
   “固件残留配置”，不是活跃设备。
5. **只读 pin ownership**：若 debugfs 可用，读
   `/sys/kernel/debug/pinctrl/*/pinmux-pins`，找 pin 230
   （`SATA_DEVSLP_0`，ACPI GPIO 324）的 owner。若显示被某个 driver 持有，
   则支持设备 IRQ；若显示 native function 或无 owner，则支持 SATA/strap。
   不要写任何 pinmux 文件。
