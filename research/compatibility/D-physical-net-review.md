# D — GPP_E_4 物理网络复核（E3b-3 之后）

> **只读**。未写任何硬件寄存器，未改 EFI/config/SSDT/ACPI/BIOS/EC/NVRAM，未重启/进入 Linux，
> 未拆机，未做万用表/continuity，未购买/登录付费资料，未做新的广泛网络检索。
> 唯一写入是本文件。结论只使用已有 raw data、phase3/phase4 文档和已收集的公开手册/parts list。
> 证据等级：**L1** 直接观测（raw 文件/寄存器/AML 行/官方文档原文）；**L2** 多源一致或
> 官方但非本机；**L3** 假设（给出反证方法）；**L4** 已排除/不支持（给出测试或互斥证据）。
> 本文所有**物理网络候选保持 L3**；L4 只用于已命名的 ACPI/功能路径，不用于“未文档化 sideband”。

## 0. 结论

1. **E3b-3 没有命名 GPP_E_4。** 它只增加了一个负相关：在标记为 fingerprint 的 15.0 s /
   300 样本窗口内，E4 的 `RX`、`STS4`、`GEN4` 均无变化，`gpe6F` 仍以 363.297/s 前进
   （`fingerprint/e3b3.txt:34-36`）。该窗口的 raw CSV 没有按键 marker，也没有 USB traffic 列
   （`fingerprint/samples/sample-fingerprint.csv:1`），所以这是“按压窗口内未观察到 E4 变化”，
   不是同步的 press-response 测量。

2. **指纹路径已经闭合到 USB WBDI `06CB:00D4`。** SPI `FPNT` 的 `_STA=0` 只表示 ACPI SPI
   指纹设备未被本 SKU 选中；它与 USB 指纹 SKU 的配置一致，不能用来推断 E4
   （`run/e3b3.txt:35`；`DSDT.dsl:64893-64944`；`phase4/A-fingerprint.md:239-312`）。
   `usb_candidate_bound=true` 是脚本对通用 USB 设备的绑定摘要，不是 fingerprint function
   driver；USB Remote Wakeup 是描述符能力，不等于已启用，也不等于 E4 参与
   （`run/capture/usb-06cb_00d4.txt:26-28`；`PHASE5-BRIEF.md:48-50`）。

3. **按压测试的作用是有限的、分变体的：**
   - 对“指纹模块存在 detect（低有效，传感器已连接）”变体：E4 持续高本身已经与该变体矛盾，
     按压测试不增加新信息。
   - 对“指纹按压驱动 E4（低有效脉冲）”变体：300 样本内无 `RX/STS/GEN` 变化，**削弱**该变体，
     但因无 marker、无 USB traffic、无 function driver，只能算“未确认”，不能排除。
   - 对“仅在睡眠/驱动使能后才有效的 wake sideband”变体：S0 下的按压测试**没有判别作用**，
     既不能确认也不能否证。
   - 对触摸屏、智能卡、SATA、strap、NC 候选：**没有判别作用**。

4. **没有候选因“不能排除”而升级。** 触摸屏 detect 有命名信号、`TPLT=0` 的配置对应和
   GPP_E 显示/触摸组的形态支持；智能卡 detect 也有命名信号。两者都仍是 L3，命名/形态支持
   不等于 E4 连通性。

5. **现有证据不能再收敛。** E4 只是一个稳定的 high 输入；所有“absent 低有效 detect / strap /
   NC 带上拉”的候选都预测同一个可观测状态。没有 schematic/boardview、FFC pinout/continuity
   或同 SKU presence/absence 对比，无法打破这个观测等价类；继续多采样本只会重复“高”。

---

## 1. E3b-3 的硬事实

> 以下 raw 路径均相对 `phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/`；DSDT 行号来自
> 同一 SHA256 的 `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl`。

### 1.1 机器与寄存器

| 项 | 观测 | 证据 |
|---|---|---|
| 机器 | dynabook G83/HR，SKU `PCR10N`，board `A010D/0001` A0，BIOS 8.60 | `run/e3b3.txt:29` |
| E4 | pin 230 / GPIO 324；`PADCFG0=0x00080102`，`PADCFG1=0x30` | `PIN-IDENTITY.md:7-23`；`run/e3b3.txt:52-54` |
| 方向 | `PMODE=0`（GPIO，不是 native）；`TXDIS=1`，`RXDIS=0` → 输入 | 同上 |
| 触发/路由 | `RXEVCFG=level`，`RXINV=0`，`SCI=1`，`IOAPIC=0` | 同上 |
| 电平 | `RX=1`；30 s × 599 样本全 1，零翻转 | `run/e3b3.txt:62-64` |
| 归属 | `HOSTSW_OWN bit4=0` → ACPI/firmware 持有；`PAD_OWN=0` → host domain | `PIN-IDENTITY.md:17-18`；`run/e3b3.txt:50` |
| 锁 | `PADCFGLOCK bit4=0`；`PADCFGLOCKTX bit4=1` | `run/e3b3.txt:50`；`PIN-IDENTITY.md:19-20` |
| GPE | `STS=0x14`（bit4=1，bit2=1）；`GEN=0x10010`（bit4=1，bit16=1） | `run/e3b3.txt:53-54` |
| 同组 | GPP_E 组 25 pads 扫描，只有 E4 同时 `STS&GEN=1`；E16 `GEN=1/STS=0` | `run/e3b3.txt:52-54` |

> **更正 `PIN-IDENTITY.md` 的两处措辞：**
> - `PIN-IDENTITY.md:9,41` 把 `SATA_DEVSLP_0` 称为“平台信号名/板级功能名”。它是 **Intel 原生
>   复用功能名**（Linux `pinctrl-tigerlake.c` pin 230），不是 Dynabook 板级网络名
>   （`phase3/B3-schematic-boardview.md:115-137`）。
> - `PAD_OWN=0` 是 **host domain**，不是“无 owner/未指定”；`HOSTSW_OWN bit4=0` 才是
>   ACPI 持有（`PHASE5-BRIEF.md:45-46`）。不要用 `PAD_OWN=0` 证明“NC/没人用”。

### 1.2 指纹 formal press

`fingerprint/e3b3.txt:31-36`：

- 采样：15.0 s @ 0.05 s，`n=300`，`valid=300`。
- `rx1=300`、`sts4_1=300`、`gen4_1=300`；`rx_changes=0`、`sts_falls=0`、`gen_changes=0`。
- `gpe6F_start=556625`，`gpe6F_end=562073`，`delta=5448`，`rate=363.297/s`，
  `advancing_samples=299`。
- 同一 boot 的 30 s baseline 为 360.805/s（`run/e3b3.txt:62-64`）。
- `fingerprint-VOID-markers-not-visible/` 是 **void run**，按 `PHASE5-BRIEF.md:17-18` 排除；
  本文不把它当第二次确认。
- brief 提到的独立 10 s `gpe6F` recheck 不在 raw 文件中；本文不使用
  （`PHASE5-BRIEF.md:23-24`）。

**raw 限制（L1）：** `fingerprint/samples/sample-fingerprint.csv` 的列只有
`t,phase,wall_utc,rx,tx,pmode,rxevcfg,rxinv,rxdis,txdis,sts4,gen4,hostsw4,padown2,padcfg0,padcfg1,sts,en,hostsw,padown,gpe6F,gpe6E,sci,pch_sts_6f,pch_en_6f,pch_sts_byte,pch_en_byte,pch_error,error`
（`sample-fingerprint.csv:1`）；**没有 press marker、没有 USB 事件、没有 USB traffic 计数**。
因此“formal press”是 run 级元数据，不是 raw 表中可独立对齐的按键时刻。

### 1.3 USB 指纹与绑定语义

`run/capture/usb-06cb_00d4.txt:2-39`：

- `ID 06cb:00d4 Synaptics, Inc.`，Full Speed 12 Mb/s。
- `bDeviceClass=255` vendor-specific；1 个 interface；3 个 endpoint（EP1 OUT bulk、EP1 IN bulk、
  EP3 IN interrupt）；`bInterfaceClass=255`。
- `bmAttributes=0xa0`：Bus Powered + **Remote Wakeup**；`MaxPower=100mA`。
- 没有 HID report descriptor；没有 product/manufacturer 字符串；serial `<USB_SERIAL>`。

`run/e3b3.txt:35`：

- `usb_candidate_present=true`，`usb_candidate_bound=true`；
- `spi_candidate_present=false`，`spi_candidate_bound=false`；
- `acpi_fpnt` 两个 `DUMY0000` 节点 `status="0"`，路径分别 `\_SB_.PC00.SPI1.FPNT` 和
  `\_SB_.PC00.SPI2.FPNT`，`driver=null`。

**绑定语义（L1/L2）：** `usb_candidate_bound=true` 来自通用 USB 设备驱动/枚举摘要，
不是 fingerprint function driver。`lsusb -t` 的 interface 0 driver 为 `[none]`
（`PHASE5-BRIEF.md:48-50`；`phase4/A-fingerprint.md:148-159`）。所以：
- “USB 设备存在并枚举”成立；
- “指纹功能被驱动/可用”不成立；
- “USB Remote Wakeup 已启用”不成立；描述符只说明设备**支持** remote wake，host 仍可通过
  `SET_FEATURE(DEVICE_REMOTE_WAKEUP)` 选择是否启用，且需要 function driver 参与。

### 1.4 `FPNT._STA=0` 的含义

`DSDT.dsl:64893-64944`（与 raw DSDT 同一 SHA256：`b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`）：

```
Device (FPNT) {
  _HID: FPTT==1..6 → FPC1011/FPC1020/VFSI6101/VFSI7500/EGIS0300/FPC1021；否则 DUMY0000
  _STA: if (FPTT != 0 && SPIP == 1) return 0x0F; else return 0
}
```

本机 `FPTT=0`（`DSDT.dsl:1030`；`phase3/C3-sibling-configs.md:135`），`SPIP` 来自 `SDS7=1`
（`phase4/A-fingerprint.md:247`；`DSDT.dsl:64889-64892`），所以 `_STA=0`、`_HID=DUMY0000`。这与
**USB WBDI 指纹 SKU** 的配置一致；它只关闭 ACPI SPI 指纹设备，不代表“没有指纹硬件”
（`phase4/A-fingerprint.md:18-26,239-312`；`phase4/00-STAGE0-FINAL.md:112-126`）。

`FPNT._CRS`（`DSDT.dsl:64946-65080`）只有：
- SPI1 serial bus；
- `GpioIo` 用 `GFPS`（`GFPS=0` → `GNUM(0)`）；
- `GpioInt`/`Interrupt` 用 `GFPI=GPP_E_3`；
- 没有 `_PRW`、没有 `_DSM`；
- **没有 E4**。

所以 `FPNT._STA=0` 既不创建也不清除 E4 的 SCI enable；E4 的配置来自固件 GPIO 表，不是
`FPNT._INI`（`phase4/A-fingerprint.md:304-312`）。

### 1.5 pinctrl/GPIO 的边界

补充捕获（不是原始 run capture；原始 GPIO capture 因 VFAT 冒号文件名失败，
`run/e3b3.txt:37-39`）：

- `capture/pinctrl-INT34C5-00-pins.txt:232`：
  `pin 230 (SATA_DEVSLP_0) 324:INT34C5:00 GPIO 0x00080102 0x00000030 0x00000000 [LOCKED tx, ACPI]`
- `capture/pinctrl-INT34C5-00-pinmux-pins.txt:233`：
  `pin 230 (SATA_DEVSLP_0): (MUX UNCLAIMED) (GPIO UNCLAIMED)`
- `capture/debugfs-gpio.txt:1` 只有 `gpiochip0: 360 GPIOs...` 头，没有 line 状态。
- `capture/pins-E4-E16-neighborhood.txt` 为 0 字节（空）。
- `gpioinfo` 在 raw tools 中不存在（`run/e3b3.txt:33`）。

这只能证明 **采样时没有 Linux pinctrl/gpiolib consumer**；不能排除 ACPI/SMM/EC/firmware
持有或消费（`PHASE5-BRIEF.md:52-53`）。

---

## 2. 按压测试能说明什么、不能说明什么

### 2.1 观测本身

- E4 在 300 个样本中一直是 `RX=1`、`STS4=1`、`GEN4=1`；没有一次 `RX` 变化或 `STS` 回落。
- `gpe6F` 在 299/300 个样本间前进；速率与 baseline 同带（363.297/s vs 360.805/s）。
- 因为源已经是持续高，`gpe6F` 的速率是 OS/GPE 派发环的结果，不是 E4 物理信号频率
  （`04-INTERRUPT-MECHANISM.md:69`）。**有信息量的是“没有 RX/STS 转变”，不是“速率没变”。**

### 2.2 假设-预测矩阵

| 对 E4 的假设 | 按压时应预测 | 实际 | 逻辑结果 |
|---|---|---|---|
| 指纹模块存在 detect（低有效；传感器已连接） | E4 稳态低 | E4 稳态高 | **与该特定假设矛盾**（与按压无关） |
| 指纹按压 detect/wake（低有效；S0 下有效） | E4 出现低脉冲/`STS` 变化 | 无 `RX`/`STS` 变化 | **削弱**；但因无 marker/驱动，不能排除 |
| 指纹 wake-only sideband（只在睡眠/驱动使能后有效） | S0 按压不必变化 | 无变化 | **无判别作用**；未测试 |
| 指纹 reset/power enable | 输出驱动 | E4 是输入 | **L4**（当前配置） |
| 无关的静态 high 网络（其他 absent detect/strap/NC） | 不必变化 | 无变化 | **一致但非判别** |

### 2.3 为什么不能把“无变化”当成“排除”

1. **没有 press marker。** raw CSV 只有 15 s 时间序列；按键开始/结束没有独立时间戳。
2. **没有 USB traffic。** 没有 `usbmon`/event 计数；无法证明传感器在按压时产生了任何事件。
3. **没有 function driver。** interface driver `[none]`；remote wake 未必启用；传感器可能处于
   未配置/低功耗状态，按压不一定被设备识别。
4. **采样间隔 50 ms。** 长按（人类按压通常 >100 ms）会被捕获；短于 50 ms 的脉冲可能漏掉。
5. **`STS` 是 sticky。** 即使 E4 短暂变低又变高，`STS` 也可能保持置位；`sts_falls=0` 不能单独
   证明“从未有过低脉冲”。直接 `RX` 样本更可靠，但仍受 50 ms 间隔限制。
6. **源已经持续高。** 如果 sideband 是“在高电平上叠加脉冲”或在睡眠态才驱动，S0 的
   level-high 观测无法区分。

### 2.4 对“削弱 vs 仅未确认”的回答

- **指纹按压驱动 E4**：**削弱**。300 样本、15 s 窗口内没有任何 `RX/STS/GEN` 变化；这是对该
  变体的负相关。但因 2.3 的限制，不能写成“排除”。
- **指纹 wake-only sideband**：**仅未确认**。S0 按压测试不覆盖睡眠态，也不覆盖 remote wake
  使能后的行为；它既没有支持也没有否证。
- **指纹模块存在 detect**：**已被电平方向矛盾**（前提是传感器已连接且该 detect 就是 E4）。
  按压测试不改变这个判断。
- **其他候选**：**没有判别作用**。测试是 fingerprint press，不涉及触摸屏、智能卡、SATA、
  strap 或 NC。

---

## 3. 候选复核

### 3.1 修订后的候选表（全部保持 L3）

> 级别是证据等级，不是概率；没有“不能排除所以升级”。D1–D9 只是索引，不是排序或优先级。
> 旧编号对应 `phase3/CANDIDATE-TABLE.md:32-45` 与 `phase3/C3-sibling-configs.md:313-324`；
> `phase3/CANDIDATE-TABLE.md` 本身未改，本表是 phase5 的修订版。

| ID（旧） | 候选 | Support（E3b-3 后） | Against | Missing | E3b-3 press effect | Level |
|---|---|---|---|---|---|---|
| **D1**（#3 / C1） | 触摸屏 detect / 辅助 input（`TPNLDT-P3N` 类） | X30L-J `CN5390` 有命名低有效 `TPNLDT-P3N`；本机 `TPLT=0`（无触摸面板）；GPP_E 是显示/触摸组；`TPL1` IRQ=E17、reset=E6；E4 input/level-high/SCI 与“无面板→低有效 detect 高”形态一致 | E4 不在 `TPL1._CRS`；`TPNLDT` 可能只到 EC；X30L-J 是兄弟板，PCR10N 的 CN5390 连通性未证；E4 高也与其他 absent 网络/strap/NC 一致 | E4↔CN5390 `TPNLDT` continuity；boardview；触摸 vs 非触摸同 SKU E4；EC GPIO map | 无判别作用（测试是 fingerprint，且本机无触摸面板） | **L3 — 命名+配置形态支持，无连通性** |
| **D2**（#1 / C2） | 指纹 FFC sideband（detect/wake） | 指纹物理存在且为 USB WBDI `06CB:00D4`；G83 系列服务手册有独立 fingerprint FFC（系列级）；USB 描述符有 Remote Wakeup 能力；E4 input/high 不矛盾 | 传感器已连接时，低有效模块 detect 应低、E4 却高；E4 不在 `FPNT._CRS`；`GFPI=E3`、`GFPS=0`；按压无变化；USB 自带 connect/remote wake；无 function driver | FFC pinout；E4↔FFC continuity；FFC 是否带 detect/wake；remote wake 使能；睡眠态测试；有/无指纹同 SKU | **削弱 press-driven 变体；仅未确认 wake-only；模块 detect 已被电平矛盾** | **L3 — presence/name only** |
| **D3**（#11 / C3） | 智能卡 detect / 未装 CN2170（`SCRMDL-P3N`） | X30L-J `CN2170` 有命名低有效 `SCRMDL-P3N`；本机 SMBIOS 无 smart card；无卡→低有效 detect 高，E4 高 | PCR10N 是否保留/贴装 CN2170 未知；smart card 可能走 EC/USB；E4 不在 ACPI smart-card 路径；GPP_E 不是 smart-card 簇 | boardview/主板照片；CN2170 population；E4↔`SCRMDL` continuity；smart-card SKU 对比 | 无判别作用 | **L3 — 命名信号，population 未知** |
| **D4**（#2 / C7） | `SATA_DEVSLP_0` 残留 / SATA strap | Intel NF1 默认名；E4 input/high；本机 NVMe-only、无 SATA controller；固件表可能保留未用 SATA pad | `PMODE=0` 证明 native 功能未选中；无 `00:17.0`；E4 是 input；SCI/level/GEN 更像事件输入；名字不是板级 net | 板级 net；M.2 DEVSLP continuity；BIOS GPIO 表；同族 SATA 机（未发现） | 无判别作用 | **L3 — name only** |
| **D5**（#9 / C6） | Board ID / 存储/端口配置 strap | E4 input/no-pull/high；同型号有电池 S/L（1/2 USB-C）与多机型固件；适合 boot strap 读取 | `PAD_CFG_GPI_SCI` 不是 strap 宏；SCI/GEN 常开更像事件；无 board ID 电阻/BIOS 表证据；无配置相关性 | board ID 电阻图；BIOS GPIO 表；电池 S/L 或 GCX83 对比 | 无判别作用；静态 high 一致但非判别 | **L3 — 结构假设，无正证据** |
| **D6**（#10 / C9） | NC / 未用 | 无 ACPI consumer；pinctrl `UNCLAIMED`；no pull；稳定 high 可由外部上拉/悬空解释 | 显式 `SCI/level/GEN` 配置不像随机 NC；无正证据；`PAD_OWN=0` 不能证明 NC | boardview/BOM；pad continuity；同 SKU 对比 | 无变化与 NC 一致，但不能证明 NC | **L3 — 默认桶** |
| **D7**（C5；phase3 #12 桶） | 摄像头 detect（`CAMDET-P3N`） | X30L-J `CN5390` 有命名 `CAMDET-P3N`；摄像头为选件；低有效 absent→高 | 本机摄像头是否存在未验证；若存在，低有效 detect 应低，与 E4 高矛盾；摄像头 detect 多到 EC/USB；E4 不在 ACPI 路径 | 摄像头 presence；E4↔`CAMDET` continuity；boardview | 无判别作用 | **L3 — 命名信号，presence 未证** |
| **D8**（#8 / C4） | LTE/WWAN detect（CN2610） | G83 有 LTE 选件；X30L-J 有 `CN2610 M.2 (3G)`；本机无 WWAN；无模块→低有效 detect 高 | 无 SIM slot；WWAN wake 是 `WWKP/WBBR`（C9/C10）；E4 不在 WWAN ACPI 路径；LTE 模块 power/reset 是输出 | CN2610 population；E4 continuity；LTE SKU 对比 | 无判别作用 | **L3 — 配置对应，无连通性** |
| **D9**（C8；phase3 #12 桶） | USB4/TB retimer alert/control | 同型号有 1/2 个 USB-C 配置；retimer alert 可为 input；Starbook RPL 有 GPP_E4 retimer 先例（不同 OEM 板） | 先例是不同板；E4 是 input/SCI，不是 output；TB4 全系都有；无 retimer 贴装/走线证据 | retimer population；boardview；1 口 vs 2 口 E4 | 无判别作用 | **L3 — cross-model analogy only** |

> **所有 D1–D9 都是 L3。** 没有任何一行因为“E3b-3 不能排除”而升级；也没有任何一行因为
> “指纹是 USB”而被排除（指纹只是 D2 的一个变体，不是所有 sideband 的全部）。
> D4 行的 L3 只指“残留/strap/NC”变体；native SATA 功能本身是 L4（§3.5）。

### 3.2 触摸屏 detect（D1）

**支持（按证据类型分开）：**

- **配置对应（L1/L2）：** 本机 `TPLT=0`，DSDT 不枚举 `TPL1` 触摸面板；`TPLT` 是 GNVS
  presence/type 字段，不是 pad 测量（`DSDT.dsl:1007-1037`；`phase3/C3-sibling-configs.md:130-135`）。
- **命名信号（L2 兄弟板文档）：** X30L-J 服务手册的 LCD harness `CN5390` 有
  `TPNLDT-P3N`（touch panel detect，低有效）。这是连接器信号名，不是 PCR10N 的 net name
  （`phase3/C3-sibling-configs.md:328-361`；`phase3/B3-schematic-boardview.md:84-110`）。
- **拓扑形态（L2/L3）：** GPP_E 是显示/触摸组；C3 把 `TPL1` 解释为触摸面板，IRQ=`GPLI`
  =GPP_E_17、reset=`GPLR`=GPP_E_6（`phase3/C3-sibling-configs.md:150-157`）。该解释本身是
  L2/L3，且不包含 E4。
- **不裁剪机制（L1）：** DSDT 在 `TPLT=0` 时仍给 `GPLI` 赋值 E17；说明固件表不是完全按
  presence 清零（`phase3/C3-sibling-configs.md:277-288`）。E4 可能是同一类“保留 entry”。
- **电平形态（mechanism inference，L2/L3）：** 无触摸面板 → 低有效 detect 被板级上拉为高；
  E4 是 level-high SCI；如果固件把这条低有效信号当 active-high SCI，就会持续断言。
  这解释 storm 的**机制**，但不证明 E4 就是 `TPNLDT`。

**反对：**

- E4 不在 `TPL1._CRS`；`TPL1` 的资源是 I2C + `GPLI`/`GPLR`，没有 E4。
- `TPNLDT` 可能只到 EC；EC 用它在 POST 时设置 `TPLT`，PCH 侧不需要这条线。
- X30L-J 是海外同型；`A010D/0001` ↔ `FCRYSY2` 未证明（`phase3/B3-schematic-boardview.md:71-76`）。
  PCR10N 是否保留 CN5390 的同一 pin/population 未知。
- E4 高与“无触摸面板”一致，但也与任何 absent 设备/strap/NC 一致；不是唯一解释。

**缺失：** E4↔`CN5390` `TPNLDT` 的 continuity；PCR10N boardview/connector pinout；触摸与非触摸
同 SKU 的 E4 读数；EC GPIO map（判断 detect 是否只到 EC）。

**按压测试：** 无判别作用。测试是 fingerprint press；本机没有触摸面板可交互。

**升降级条件：** 若 E4↔`TPNLDT` 连通，或触摸机 E4 低/非触摸机高 → 可从 L3 升到 L2；
若触摸机 E4 仍高，或 continuity 不连通 → 该候选被否证。

### 3.3 指纹 FFC sideband（D2）

**支持：**

- **物理/传输（L1）：** 指纹是 Synaptics USB WBDI `06CB:00D4`，HS07/port 7，12 Mb/s，
  1 个 vendor-specific interface、3 endpoints；不是 SPI/I2C（`phase4/A-fingerprint.md:14-26,44-160`；
  `run/capture/usb-06cb_00d4.txt:2-39`）。
- **独立 FFC（L1/L2 系列级）：** G83 服务手册描述 ClickPad FFC 与 fingerprint FFC 是两根
  独立 FFC（`phase4/A-fingerprint.md:206-222`；`phase4/00-STAGE0-FINAL.md:112-126`）。
- **Remote Wakeup 能力（L1）：** USB 配置 `bmAttributes=0xa0`，含 Remote Wakeup
  （`run/capture/usb-06cb_00d4.txt:26-28`）。这给“指纹有 wake 需求”提供了一条 USB 原生路径，
  但不能证明 E4 参与。
- **电气形态（L3）：** E4 是 input/level/high/SCI；如果 FFC 上有一条未文档化的 detect/wake
  辅助线，E4 的形态不矛盾。

**反对：**

- **电平方向：** 传感器已连接并枚举；如果 E4 是“模块存在 detect（低有效）”，应读到低，
  实际是高。这个特定变体被矛盾，不是“未确认”。
- **ACPI 资源：** E4 不在 `FPNT._CRS`；`GFPI=GPP_E_3` 是 SPI FPNT 的 IRQ，`GFPS=0` 是未设置；
  `FPNT` 没有 `_PRW/_DSM`（`DSDT.dsl:64893-65085`；`phase4/A-fingerprint.md:287-312`）。
- **按压测试：** 300 样本内无 E4 变化；如果是“按压时拉低”的 sideband，这削弱该变体。
- **冗余：** USB 设备本身有 connect 和 Remote Wakeup；额外的 GPIO detect/wake 不是必需。
- **无 function driver：** interface driver `[none]`；remote wake 未必启用；按压可能没有被
  传感器当成事件。因此“无变化”不能排除“驱动/睡眠门控”的 sideband。

**缺失：** FFC pinout（是否只有 USB D+/D−/VBUS/GND，还是还有 detect/wake）；E4↔FFC continuity；
remote wake 是否被 host 使能；S0ix/S3 下的 wake 测试；有/无指纹同 SKU 的 E4/`GFPS` 对比。

**按压测试的准确结论：** **削弱 press-driven 变体；仅未确认 wake-only 变体；模块 presence
变体已被电平方向矛盾。** 不能写成“按压无变化 ⇒ E4 不是指纹”。

**升降级条件：** FFC pinout 显示只有 USB 四线 → D2 被排除；FFC 有 detect/wake 且 continuity
到 E4 → 升到 L2；指纹机/非指纹机 E4 差异 → 支持；所有 SKU 都高 → 削弱。

### 3.4 智能卡 detect（D3）

**支持：**

- X30L-J 服务手册的 `CN2170 SmartCard slot (10-pin)` 有 `SCRMDL-P3N`（低有效 detect）
  （`phase3/C3-sibling-configs.md:392-415`；`phase3/B3-schematic-boardview.md:84-110`）。
- 本机 SMBIOS 端口表没有 smart card（`phase3/C3-sibling-configs.md:107,231`）。
- 无卡/无槽 → 低有效 detect 被上拉为高；E4 是 level-high SCI，形态一致。

**反对：**

- PCR10N 是否保留 CN2170 footprint、是否贴装，未知；如果板上没有连接器，E4 不可能连它。
- Smart card 可能走 EC/USB，不到 PCH；`SCRMDL` 可能只到 EC。
- E4 不在任何 ACPI smart-card 路径；GPP_E 不是 smart-card 簇。
- E4 高与触摸屏/其他 absent detect 同样一致；不是唯一解释。

**缺失：** 主板照片/boardview；CN2170 population；E4↔`SCRMDL` continuity；带/不带 smart card
的同 SKU 对比。

**按压测试：** 无判别作用。

**升降级条件：** CN2170 不存在/不连通 → 排除；存在且 continuity 到 E4 → L2；带卡/无卡 E4
差异 → 支持。

### 3.5 `SATA_DEVSLP_0` 残留 / SATA strap（D4）

**支持：**

- `SATA_DEVSLP_0` 是 TGL-LP 的 NF1 默认名（Linux pin 230）；E4 当前是 GPIO input/high。
- 本机 NVMe-only，无 `00:17.0` SATA controller；固件表可能保留未用 SATA pad 的配置。
- 如果板上有未贴装/未连接的 SATA 相关 net，可能被上拉为高。

**反对：**

- `PMODE=0` 证明 **native SATA 功能没有被选中**；所以不能把 `SATA_DEVSLP_0` 当成本机
  正在使用的功能。
- 本机没有 SATA controller/设备；没有 M.2 DEVSLP 走线证据。
- E4 是 input，且 `PMODE=0` 已证明 native 功能未选中；当前配置不支持“E4 正在驱动 DEVSLP”这一说法。
- `SCI/level/GEN` 常开更像事件输入，不像一个被读取的 strap；但没有 BIOS 表，不能定论。
- 默认 pin 名不是板级 net 名（`phase3/B3-schematic-boardview.md:115-137`）。

**缺失：** 板级 net；M.2 connector DEVSLP continuity；BIOS GPIO 表；同族 SATA 机型（未发现）。

**按压测试：** 无判别作用。

**级别：** L3（name only）。**“native SATA DEVSLP 功能”是 L4**；只保留“未用 SATA pad 的
strap/NC 残留”这一 L3 变体。

### 3.6 NC / 未用（D6）

**支持：**

- 没有捕获到的 ACPI consumer；`pinmux` 显示 `UNCLAIMED`；`PADCFG1` 无内部 pull；稳定 high
  可由外部上拉或悬空解释。
- 固件 GPIO 表可能给未用 pad 一个默认 `GPI_SCI` 配置，尤其当表是多 SKU 共用时。

**反对：**

- 显式 `SCI=1`、`level`、`GEN=1` 不像“随机 NC”；更像是某个事件输入。
- 没有 boardview/BOM 证明该 pad 没有连接。
- `PAD_OWN=0` 是 host domain，不是“无连接/无 owner”。

**缺失：** boardview/BOM；pad continuity；同 SKU 对比。

**按压测试：** 无变化与 NC 一致，但任何静态 high 候选都一致；不能证明 NC。

**级别：** L3（默认桶）。

### 3.7 其他候选（D5、D7、D8、D9）

- **Board ID / 存储/端口 strap（D5）：** E4 input/no-pull/high、ACPI-owned、SCI/GEN；同型号有
  电池 S/L（1/2 USB-C）和多机型固件。反证是 `GPI_SCI` 不是 strap 宏、SCI/GEN 常开、无电阻/
  BIOS 表。按压无判别。L3。
- **摄像头 detect（D7）：** `CAMDET-P3N` 是命名低有效信号；但本机摄像头 presence 未验证。
  若摄像头存在且 detect 低有效，E4 高会矛盾；若不存在，E4 高一致。无 continuity。L3。
- **LTE/WWAN（D8）：** `CN2610`/LTE 选件存在；本机无 WWAN、无 SIM slot；E4 不在
  `WWKP/WBBR` 路径。无 CN2610 population/continuity。L3。
- **USB4/TB retimer（D9）：** 只有不同 OEM 板的 Starbook RPL GPP_E4 retimer 先例；本机
  TB4 全系都有，E4 是 input，不是 output。属于 cross-model analogy，L3，不作为正候选。

### 3.8 L4：已命名的 ACPI/功能路径

> L4 只排除“该设备在 ACPI/GNVS 中描述的那个信号”；不排除该设备还有另一个未描述的板级
> sideband 落在 E4（那种情况归 D1/D2/D3/D6）。

| 设备/信号 | 为什么不是 E4 | 证据 |
|---|---|---|
| 触摸板 IRQ（`GPDI`） | `GPDI=GPP_B_20`；`TPD0._CRS` 使用它；TPD0 present | `phase3/C3-sibling-configs.md:448`；`DSDT.dsl:63537` |
| 触摸面板 IRQ/reset（`GPLI`/`GPLR`） | `GPLI=GPP_E_17`、`GPLR=GPP_E_6`；E4 不在 `TPL1._CRS` | `phase3/C3-sibling-configs.md:150-157,449`；`DSDT.dsl:63686-63740` |
| 指纹 IRQ（`GFPI`） | `GFPI=GPP_E_3`；`FPNT._CRS` 使用它；`FPTT=0`/`_STA=0` | `phase4/A-fingerprint.md:287-312`；`DSDT.dsl:64893-65085` |
| 指纹 power/reset（`GFPS`） | `GFPS=0`；`GpioIo OutputOnly`；E4 是 input | 同上 |
| BT IRQ/kill（`GBTI`/`GBTK`） | `GBTI=0`、`GBTK=GPP_B_4`；BT 是 USB | `phase3/C3-sibling-configs.md:451` |
| WLAN wake（`WLWK`） | `WLWK=GPP_C_23`；无 E4 引用 | `phase3/C3-sibling-configs.md:452` |
| WWAN wake（`WWKP`/`WBBR`） | `WWKP=GPP_C_9`、`WBBR=GPP_C_10`；无 WWAN | `phase3/C3-sibling-configs.md:453` |
| SD reader（`PSW2`） | `PSW2=GPP_F_4`；RTS522A PCIe | `phase3/C3-sibling-configs.md:454` |
| EC SCI | EC `_GPE=0x6E`；0x6E 与 0x6F 分离 | `phase3/C3-sibling-configs.md:455` |
| USB-C PD/UCSI | UCSI `USBC000` 是 EC-backed；无 E4 GPIO | `phase3/C3-sibling-configs.md:456` |
| Native SATA | `PMODE=0`；无 `00:17.0`；NVMe only | `phase3/C3-sibling-configs.md:457` |

> **ClickPad 简单低有效 detect** 不在上表：ClickPad 存在，若它是低有效 detect，E4 应为低；
> 实际 E4 高，所以“简单低有效 ClickPad detect”这个信号被矛盾（L3/L4；
> `phase4/A-fingerprint.md:348`）。但“ClickPad 还有
> 另一个未文档化 sideband 落在 E4”仍不能被排除；它没有正证据，归 D6 的默认桶，不单列候选。

---

## 4. 为什么现有证据不能进一步收敛

### 4.1 观测等价类

当前能观测到的 E4 事实是：

- `RX=1`（稳定高，无翻转）；
- `STS4=1`、`GEN4=1`；
- `gpe6F` 持续前进；
- 没有捕获到的 ACPI consumer；
- `PMODE=0`、no pull、level、active-high、SCI、ACPI-owned。

所有“静态 high”候选都产生同一组观测：

- absent 设备的低有效 detect（触摸屏、智能卡、WWAN、摄像头）；
- board ID / storage strap；
- NC + 外部上拉；
- 未使用的 SATA pad 残留。

按压测试只排除了其中一个子集：**“按压时把 E4 拉低并持续 >50 ms”**。它没有排除
“静态 high”“睡眠时才动”“由 EC/驱动门控”的子集。因此当前候选集是一个**观测等价类**，
不是“谁更像”的排序问题。

### 4.2 ACPI/公开文档的边界

- **ACPI/DSDT/GNVS 不是 netlist。** E4 不在捕获到的 `_CRS/_PRW/_DSM/GNVS/PINR` 中，只能证明
  “没有 ACPI-described consumer”，不能证明“没有板级网络”（`phase3/B3-schematic-boardview.md:139-151`；
  `phase3/C3-sibling-configs.md:290-302`）。
- **默认 pin 名不是板级 net 名。** `SATA_DEVSLP_0` 是 Intel NF1 名；`PMODE=0` 说明 native 功能
  未选中。不能把默认名当 board net。
- **公开手册只到连接器级。** X30L-J 服务手册 Appendix B 是 connector layout，Appendix C 是
  connector pin assignment；没有元件级 net name（`phase3/B3-schematic-boardview.md:84-110`）。
- **没有 PCR10N/A010D 的公开 schematic/boardview。** B3 的检索没有命中；`A010D/0001` ↔
  `FCRYSY2` 也未证明（`phase3/B3-schematic-boardview.md:71-76,153-162`）。
- **parts list 不能提供 FFC pinout。** 已收集的 `PL_G83_Jp_r01.pdf` p.1 列了
  `GDM900004127 HAR FFC SYS - CLICK PAD` 和 ClickPad 组件，但没有 fingerprint FFC 行；
  这不能证明“没有 fingerprint FFC”，只证明这份 parts list 不能给出 pinout。
- **X30L-J 的 `TPNLDT`/`SCRMDL`/`CAMDET` 是兄弟板连接器信号名，不是 PCR10N 的 net name。**
  只能作为 L2 文档支持，不能直接移植。

### 4.3 三种缺失证据分别能解决什么

| 缺失证据 | 能解决 | 不能解决 |
|---|---|---|
| **Schematic/boardview（PCR10N/A010D 或已证明的 FCRYSY2 修订）** | E4 的 net name、连接器 pin、上拉/下拉、population、到 EC/PCH 的路径 | 单独不能证明该信号是 detect 还是 wake；仍需功能/睡眠测试 |
| **FFC pinout + continuity（指纹 FFC、CN5390、CN2170、M.2 DEVSLP）** | E4 是否连到指纹 FFC / `TPNLDT` / `SCRMDL` / DEVSLP；是否只到 EC | 不能单独证明功能（wake vs detect）；需要 SKU/睡眠对比 |
| **同 SKU presence/absence 对比（触摸/非触摸、指纹/无指纹、smart-card/无、电池 S/L）** | E4 是否随选件变化；若全高则支持共同 strap/NC | 不能给出 net name；不同 SKU 的板 revision/BIOS 可能混淆 |
| **BIOS GPIO 表 / EC GPIO map** | 固件为什么给 E4 配 SCI、是否按 SKU 条件化；detect 是否只到 EC | 不能给出板级 net name；BIOS 表可能不可读/加密 |
| **睡眠态 fingerprint wake 测试** | wake-only sideband 是否存在（相关性） | 不能命名 net；无 driver 时可能不可测 |

### 4.4 为什么兄弟机不能替代同 SKU 对比

- `A010D/0001` 是 SMBIOS baseboard string / DSDT OEM Table ID；`FCRYSY2` 是服务/PCBA 代码。
  两者不是已证明的同一标识层（`phase3/B3-schematic-boardview.md:71-76`）。
- G83/HR、HS、HU 可能上报同一 baseboard string，但 PCB revision、贴装、连接器 population
  未验证；G83/HV 未验证；GCX83/P 与 G83/HS 的“主板互换”只证明机械/供电兼容，不是
  net-level 相同（`phase3/C3-sibling-configs.md:187-202`）。
- BIOS 8.60 vs 8.90、DSDT OEM revision `0x20230620` vs `0x20240103`；不能假设同一张 GPIO 表
  （`phase4/F-redteam.md:107-126`）。
- 因此 X30L-J/G83/HS 的 E4 读数只能提供**跨型号类比**；只有同 SKU、不同选件的 presence/
  absence 对比才能把“E4 随该选件变化”变成证据。

### 4.5 为什么继续采样本/读寄存器不会收敛

- E4 已经是稳定 high；再采 300/600/3000 个样本只会重复“高”，不会区分候选。
- `gpe6F` 速率是 OS 派发环，不是物理信号频率；速率变化不能命名 net。
- 没有 GPIO consumer/function driver，无法对候选信号做独立 toggle；设备交互只能做相关性。
- 触摸屏/智能卡/LTE 在本机不可用；指纹是唯一可对候选 sideband 做按压干预的设备，但已做且结果无变化。
- 因此剩余不确定性是**证据缺口**，不是推理缺口；同一批数据上再做推理不会产生新信息。

---

## 5. 对 B1/C 的影响

- **C 仍是唯一可部署基线；B1 仍 NO-GO。** 本文没有发现任何能提升 E4 物理身份的证据，也没有
  发现能关闭 E16/level/latch/GEN-lock/S0ix/macOS/rollback 任一门的证据。
- **命名 E4 不是 C 的前提。** C 是全局 mask，不依赖 E4 的板级名字；但 B1 的 wake-loss/owner
  评估仍受“E4 物理 net 未知”影响。
- **没有候选升级。** 触摸屏 detect、指纹 sideband、智能卡 detect、SATA 残留/strap、NC 全部
  保持 L3；不要因为按压测试“不能排除”而把任何一个写成 L2。
- **若未来拿到 boardview/continuity/同 SKU 对比，先更新本表，再讨论 B1。** 物理网络命名本身
  不等于 wake 功能；即使命名，也仍需 sleep/wake 测试。

---

## 6. 引用

### 6.1 Raw data（L1）

| 文件/位置 | 用途 |
|---|---|
| `phase5/raw-data/e3b3-<BOOT_ID>-20261128T233316Z/run/e3b3.txt:29` | 机器/BIOS 身份 |
| `.../run/e3b3.txt:33-39` | tools；GPIO capture 失败；`gpioinfo` 缺失 |
| `.../run/e3b3.txt:35` | USB/SPI 候选摘要；`DUMY0000` `_STA=0` |
| `.../run/e3b3.txt:50-54` | 控制寄存器、E4/E16、GPE dword |
| `.../run/e3b3.txt:62-64` | 30 s baseline，599 样本，360.805/s |
| `.../fingerprint/e3b3.txt:31-36` | E4 snapshot；15 s/300 样本；363.297/s |
| `.../fingerprint/samples/sample-fingerprint.csv:1` | CSV 列；无 press marker/USB traffic |
| `.../run/capture/usb-06cb_00d4.txt:2-39` | USB 描述符；Remote Wakeup |
| `.../PIN-IDENTITY.md:7-23` | E4 寄存器/电平/STS/GEN（注意 `SATA_DEVSLP_0` 与 `PAD_OWN` 措辞需更正） |
| `.../PIN-IDENTITY.md:41-46` | 原文的“板级功能名”说法；本文 §1.1 更正 |
| `.../capture/pinctrl-INT34C5-00-pins.txt:232` | pin 230 / GPIO 324；`LOCKED tx, ACPI` |
| `.../capture/pinctrl-INT34C5-00-pinmux-pins.txt:233` | `MUX UNCLAIMED` / `GPIO UNCLAIMED` |
| `.../capture/debugfs-gpio.txt:1` | 只有 gpiochip 头 |
| `.../capture/pins-E4-E16-neighborhood.txt` | 0 字节（空） |
| `.../fingerprint-VOID-markers-not-visible/` | void run；按 brief 排除 |

### 6.2 Phase 3/4 文档（L1/L2/L3）

| 文件/位置 | 用途 |
|---|---|
| `phase5/PHASE5-BRIEF.md:8-24,43-64` | 导入数据、已知 overclaim/trap |
| `phase3/CANDIDATE-TABLE.md:9-15,32-45,58-65` | 旧候选表、固定事实、当前 statement |
| `phase3/C3-sibling-configs.md:130-181` | GNVS presence、E4 约束 |
| `phase3/C3-sibling-configs.md:277-302` | 固件不裁剪/部分裁剪；E4 不在 ACPI |
| `phase3/C3-sibling-configs.md:313-324` | C1–C10 候选 |
| `phase3/C3-sibling-configs.md:328-361` | C1 触摸屏 detect |
| `phase3/C3-sibling-configs.md:363-390` | C2 指纹辅助 |
| `phase3/C3-sibling-configs.md:392-415` | C3 智能卡 |
| `phase3/C3-sibling-configs.md:417-442` | C6 board strap |
| `phase3/C3-sibling-configs.md:444-462` | L4 已知路径 |
| `phase3/B3-schematic-boardview.md:71-76` | `A010D/0001` ↔ `FCRYSY2` 未证 |
| `phase3/B3-schematic-boardview.md:84-110` | X30L-J 服务手册 connector-only |
| `phase3/B3-schematic-boardview.md:115-137` | `SATA_DEVSLP_0` 是 native 名 |
| `phase3/B3-schematic-boardview.md:139-162` | ACPI/文档没有 net name |
| `phase3/B3-schematic-boardview.md:190-216` | 为什么公开资料没有 net |
| `phase4/A-fingerprint.md:14-26` | 指纹身份/传输结论 |
| `phase4/A-fingerprint.md:44-160` | USB 枚举/接口/无驱动 |
| `phase4/A-fingerprint.md:206-222` | 服务手册：独立 fingerprint FFC |
| `phase4/A-fingerprint.md:239-312` | `FPTT`/`FPNT._STA`/`_CRS`；无 E4 |
| `phase4/A-fingerprint.md:316-367` | E4 逐项评估/排序 |
| `phase4/F-redteam.md:88-101` | 指纹 presence ≠ E4 connectivity |
| `phase4/F-redteam.md:107-126` | sibling 边界/BIOS 差异 |
| `phase4/00-STAGE0-FINAL.md:112-126` | Stage-0 指纹 correction |
| `04-INTERRUPT-MECHANISM.md:69` | 352/s 是 OS/workqueue 环，不是硬件频率 |

### 6.3 已收集的公开文档（不再做新检索）

| 来源 | 用途 |
|---|---|
| `phase3/sources/PL_G83_Jp_r01.pdf` p.1 | ClickPad/`HAR FFC SYS - CLICK PAD`；无 fingerprint FFC 行；不能提供 pinout |
| G83 系列服务手册 WEEE 摘录 `ST_G83_Jp_r01.pdf`（A-fingerprint 引用） | §1.18.1/§1.23.1/§1.23.2：ClickPad FFC 与 fingerprint FFC 分开；无 pinout |
| X30L-J 服务手册 960-943 Rev 01（B3 H1；manualslib 页 138/140/142） | connector layout/pin assignment；`CN5390 TPNLDT-P3N`、`CN2170 SCRMDL-P3N`、`CN2610 M.2 (3G)`；无 net name |
| Linux `pinctrl-tigerlake.c`（B3 H17） | pin 230 `SATA_DEVSLP_0`；GPP_E 范围 226–250，GPIO base 320 |
| Intel 500 系列 PCH 数据手册 “Native Function and TERM Bit Setting”（B3 H16） | NF/TERM 定义；不是板级 net |

---

*End of D. Read-only; no hardware/EFI/ACPI/BIOS/EC change; no reboot; no disassembly; no new
broad web search; no new hardware sampling.*
