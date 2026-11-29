# A — Dynabook G83/HR 指纹读取器身份与连接（Phase 4，只读）

> **只读**。没有写任何硬件寄存器，没有改 EFI/config.plist/SSDT/ACPI/BIOS/EC，没有改电源管理，
> 没有重启/进入 Linux，没有安装 kext，没有运行第三方硬件代码，没有执行任何安装器/EULA。
> 本机 macOS 26.7.3（25G342），Dynabook G83/HR（SMBIOS 被 OpenCore 伪装为 MacBookPro16,2；
> 机型身份沿用 phase-3 的 DSDT/DMI 证据）。所有 URL 访问日期：**2026-11-28**。
> 证据等级：**L1** 直接观测（本机命令/寄存器/AML 行/官方文档原文）；**L2** 多源高置信；
> **L3** 假设（给出反证方法）；**L4** 已排除/不支持。

## 0. 结论（先看这里）

| 问题 | 结论 | 级别 |
|---|---|---|
| 制造商 | **Synaptics Incorporated**（USB VID `0x06CB`） | L1/L2 |
| 型号/家族 | **Synaptics SecurePad 类集成指纹（Natural ID/Clear ID 世代未定），USB WBDI**；确切 sensor die/part number 未暴露 | L2（家族）/L3（确切型号） |
| 传输 | **USB 2.0 Full-Speed（12 Mb/s）**，位于 `XHCI@14000000`（PCI `00:14.0`，`8086:A0ED`）的 **HS07 / port 7**；不是 SPI，也不是指纹 I2C | **L1** |
| 独立设备节点？ | **是**：`IOUSBHostDevice@14700000`，VID:PID `06CB:00D4`，serial `<USB_SERIAL>`；ACPI 没有可用的指纹设备节点（`FPNT` 存在但 `_STA=0`），只有通用 `HS07` 端口节点 | **L1** |
| `FPTT=0` / `FPNT._STA=0` | **只关闭 ACPI SPI 指纹设备**（FPC/EGIS/VFSI 选项），不是“没有指纹硬件”；本机实际走 USB | **L1/L2** |
| 是否 USB WBF/WBDI？ | **是**：官方 G83/HR Windows 包为 “Synaptics WBF FP Reader”；Windows ID `USB\VID_06CB&PID_00D4` 对应 `synaWudfBioUsbUwp.inf`（WBDI 驱动族） | **L1/L2** |
| 是否 I2C sideband？ | 触摸板是 I2C（Synaptics `06CB:CE46`）；指纹主传输不是 I2C。指纹 FFC 上是否存在 detect/wake 辅助线：**未证明（L3）** | L2/L3 |
| 是否 SPI FPC？ | **本机不是**：`FPTT=0`，SPI `FPNT` 不枚举；USB 设备才是实际传感器 | L2/L4 |
| GPP_E_4 是否指纹？ | **不是**指纹的数据 IRQ/reset/power；作为指纹 detect/wake 辅助线仅剩 **L3 弱假设** | L3/L4 |

**一句话：** 本机指纹是 **Synaptics SecurePad 类、USB WBDI、VID:PID `06CB:00D4`** 的独立 USB 设备，
挂在 PCH xHCI `00:14.0` 的内部 `HS07` 端口；ACPI 的 `FPNT` 是另一条被 `FPTT=0` 关闭的 SPI 指纹路径，
与这个 USB 传感器无关。`GFPI=GPP_E_3` 是那条 SPI 路径的休眠 IRQ，`GFPS=0` 是未设置，二者都不是 E4。

---

## 1. 证据等级与本轮方法

| 级别 | 本轮用法 |
|---|---|
| **L1** | 本机 `ioreg`/`system_profiler`/`kextstat`/`log show` 的原始属性；DSDT/SSDT 行号；E3b GNVS/pad 快照；官方页面/维修手册原文 |
| **L2** | 本机 USB ID + 官方驱动包 + 第三方 ID 数据库 + 兄弟机记录的多源闭合；`FPTT`/`_STA` AML 逻辑 |
| **L3** | 物理 FFC pinout、USB 对是否走指纹 FFC、E4 是否辅助 detect/wake、确切 SecurePad 世代 |
| **L4** | E4 作为指纹数据 IRQ/reset/power；SPI FPC 作为本机实际传感器；macOS 已有指纹驱动 |

本轮只做：本机 macOS 只读命令、公开网页/PDF、离线 DSDT/SSDT/GNVS 读取。
没有 Linux 启动、没有 `/dev/mem`、没有 GPIO/I2C 写、没有安装任何驱动。

---

## 2. 本机观测（L1）

### 2.1 macOS 枚举到的 USB 设备

`system_profiler SPUSBHostDataType`（2026-11-28，本机 live）：

```
USB:

    USB 3.1 Bus:
      Location ID: 0x14000000
      Connection Type: Built-in
      PCI Vendor ID: 0x8086
      PCI Device ID: 0xa0ed
      PCI Device Revision: 0x0020
      Driver: AppleUSBXHCIPCI

        Unnamed Device:
          Location ID: 0x14700000
          Connection Type: Built-in
          Serial Number: <USB_SERIAL>
          Link Speed: 12 Mb/s
          USB Vendor ID: 0x06cb
          USB Product ID: 0x00d4
          USB Product Version: 0x0000
          Power Allocated: 0.5 W (100 mA)
```

`ioreg -r -n "IOUSBHostDevice@14700000" -l -w 0`（节选，L1）：

```
+-o IOUSBHostDevice@14700000
  | {
  |   "idVendor" = 1739                 // 0x06CB Synaptics
  |   "idProduct" = 212                 // 0x00D4
  |   "bcdDevice" = 0
  |   "bcdUSB" = 512                    // 0x0200 = USB 2.0
  |   "bDeviceClass" = 255              // 0xFF vendor-specific
  |   "bDeviceSubClass" = 16            // 0x10
  |   "bDeviceProtocol" = 255           // 0xFF
  |   "bNumConfigurations" = 1
  |   "iManufacturer" = 0
  |   "iProduct" = 0
  |   "iSerialNumber" = 1
  |   "kUSBSerialNumberString" = "<USB_SERIAL>"
  |   "UsbLinkSpeed" = 12000000
  |   "locationID" = 342884352          // 0x14700000
  |   "UsbDeviceSignature" = <cb06d4000000636535633066666233363436ff10ffff0000>
  | }
  +-o IOUSBHostInterface@0
      {
        "bInterfaceClass" = 255          // 0xFF
        "bInterfaceSubClass" = 0
        "bInterfaceProtocol" = 0
        "bNumEndpoints" = 3
        // 无 HID report descriptor；无子 IOService/驱动
      }
```

要点：

- **一个接口、3 个 endpoint、vendor-specific class 0xFF/0x10/0xFF**，没有 HID report descriptor。
  这不像 HID 触摸板，符合 WBDI 指纹的 command/response/event 端点形态（L2）。
- 设备**没有 manufacturer/product 字符串**，所以 `system_profiler` 显示 “Unnamed Device”；
  但 VID/PID/serial 可读，说明 macOS **在 USB 层已经枚举**，只是没有函数驱动。
- 父控制器是 `XHCI@14000000` = PCI `00:14.0` = `8086:A0ED`（`Captures/.../PCI/PCIInfo.txt:25-27`），
  端口是 `HS07@14700000`（port 7）。另一个 xHCI `TXHC@0d000000`（`00:0D.0`，`9A13`）没有设备。

### 2.2 端口映射

- `UTBMap.kext/Contents/Info.plist`：`XHCI` 的 `HS07` 为 `port = 0x07000000`、
  `UsbConnector = 255`（proprietary/internal），与 `system_profiler` 的 “Built-in” 一致。
- ACPI `SSDT-9.dsl:381-394` 给 `HS07` 加了 `_UPC`/`_PLD`：
  - `_UPC` 返回 `UPCP = {0xFF, 0xFF, 0, 0}`（connectable=0xFF，connector type=0xFF proprietary）；
  - `_PLD` 返回通用 `PLDP`，不是设备专用位置；
  - 没有 `_HID`/`_CRS`/`_DSM` 指纹描述。
- 结论：HS07 是**内部/专有 USB 端口**，固件只把它当通用端口，不给设备身份（L1/L2）。

### 2.3 触摸板是 Synaptics I2C，指纹是另一个 USB function

`ioreg -r -n VoodooI2CHIDDevice -l -w 0`（L1）：

```
"VendorID" = 1739        // 0x06CB Synaptics
"ProductID" = 52806      // 0xCE46
"Transport" = "I2C"
"HIDDescriptor" = {"VendorID"=1739,"ProductID"=52806,...}
```

`VoodooI2CPrecisionTouchpadHIDEventDriver` 同样是 `VendorID=1739`、`ProductID=52806`、
`Transport=I2C`。`AppleMultitouchDevice` 的 `VendorID=1452` / `Product="Magic Trackpad 2"` /
`SerialNumber="Voodoo Magic Trackpad 2 Simulator"` 是 VoodooInput 的模拟层，不是真实触摸板 ID；
真实触摸板 ID 取 `VoodooI2CHIDDevice` 的 `06CB:CE46`。

因此（同一 ClickPad 组件的判断依据：用户确认 + 维修手册 FFC 拓扑 + 两侧同为 Synaptics）：

- **触摸板半是 Synaptics I2C HID `06CB:CE46`**；
- **指纹半是独立 USB WBDI `06CB:00D4`**；
- 二者不是同一个 USB composite function；USB 设备只有 1 个 vendor-specific 接口，
  没有 HID 接口，也没有 `MI_00` 子设备。

这符合 Synaptics SecurePad 的“single- or dual-system interface”设计（触摸板 I2C + 指纹 USB 的双接口形态），
但“G83/HR 具体是 SecurePad 哪一代”仍是 L3（见 §3）。

### 2.4 macOS 没有观察到指纹驱动/生物识别服务

- `kextstat` 中没有 Synaptics/WBDI/AppleBiometric 指纹驱动；只有 VoodooI2C/VoodooGPIO/
  VoodooSMBus/AppleMultitouchDriver（触摸板）。
- `log show --last boot` 过滤 `Synaptics|06cb|fingerprint|biometric|WBDI`：**无输出**。
- `nvram -p` 过滤 fingerprint/biometric/06cb/synap：**无输出**。
- `IOUSBHostInterface@0` 没有子 `IOService`；`IOUSBHostDevice` 只是被通用 USB host 栈匹配。
- `ioreg -p IOACPIPlane` 有 `SPI1@1e0003`/`SPI2@120006`，**没有 `FPNT` 子节点**；
  与 `FPNT._STA=0` 一致。

**结论：macOS 能在 USB 层枚举这个设备，但不能把它作为指纹设备使用；没有函数驱动、没有生物识别服务、
没有可用的 ACPI 指纹节点。**（L1）

---

## 3. 公共身份交叉核对（L2）

### 3.1 官方 Dynabook G83/HR

`https://dynabook.com/assistpc/download/windows10/navigate/dynabook/g83hr/2004/64bit/g83hrread1064.htm`
（访问 2026-11-28）明确列出：

| 名称 | 版本 | 大小 | 注意事项 |
|---|---|---|---|
| **Synaptics WBF FP Reader** | `6.0.8.1125` | 2.28 MB | **指紋センサー搭載モデル用**（指纹传感器搭载机型用） |
| 文件 | `TCH0813700A.exe` | | |

同页没有列出独立的 Synaptics 触摸板驱动（G83/HR 触摸板走 Windows inbox I2C HID），
这进一步说明该 Synaptics 驱动对应的是**指纹**，不是触摸板。

官方 G83/HR 规格页 `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/spec.html`
（访问 2026-11-28）列出 `指紋センサー あり +5,000円` 选项；产品页
`https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch.html`
写明“**クリックパッド上に配置した指紋センサー**”（配置在 ClickPad 上的指纹传感器）。
这与用户“ClickPad 有物理指纹 sensor”一致。

### 3.2 06CB:00D4 的公共 ID

| 来源 | 内容 | 与本案关系 |
|---|---|---|
| DriverPack `https://driverpack.io/en/hwids/USB%5CVID_06CB%26PID_00D4`（2026-11-28） | `USB\VID_06CB&PID_00D4` = **Synaptics UWP WBDI**；INF `synaWudfBioUsbUwp.inf`；有 **Toshiba** repack | 直接证明 00D4 是 Synaptics WBDI 指纹，且与 Toshiba/Dynabook 有关 |
| Treexy `https://treexy.com/products/driver-fusion/database/biometrics/synaptics/uwp`（2026-11-28） | “Synaptics UWP biometric”；Hardware ID 列表包含 `USB\VID_06CB&PID_00D4` | 同上 |
| linux-hardware `https://linux-hardware.org/?id=usb%3A06cb-00d4`（2026-11-28） | `06cb:00d4` = **Synaptics UWP WBDI**；出现在 **Dynabook PORTEGE X30L-J**、X30W-J、X40-J、X50-G、TECRA A50-J/X40-F、X30L-K 等；页面共 46 个 probe，LKDDb 未找到 Linux 驱动，页面可见条目均为 failed | X30L-J 与 G83/HR 同 `A010D/0001` 板族（phase-3 A3/C3），是**同族兄弟机**的直接旁证 |
| DrvHub `https://www.drvhub.net/laptops/dynabook/g83-hu`、`.../portege-x30w-j`、`.../portege-x30l-k`（2026-11-28） | 这些 Dynabook 机型都列 `Synaptics UWP WBDI 6.1.36.1125`，Hardware ID `USB\VID_06CB&PID_00D4` | G83/HU 与 G83/HR 同代同族；X30W/X30L 同代 |
| GitHub synaTudor issue #53 `https://github.com/Popax21/synaTudor/issues/53`（2026-11-28） | Dynabook **X30W 1145G7**，`06cb:00d4`，描述为 **“Synaptics SecurePad (Optical Fingerprint + Glass Touchpad)”** | 把 00D4 与 SecurePad/光学指纹模块直接关联；但 X30W 不是 G83/HR，属于同代兄弟 |
| Synaptics SecurePad 产品页 `https://www.synaptics.com/products/touchpad-family/securepad-product`（2026-11-28） | SecurePad 把 **Natural ID** 指纹集成进 ClickPad/ForcePad/TouchPad；支持 single/dual-system interface、single composite driver | 解释“触摸板 + 指纹同一模块、不同总线”的形态 |

**型号判断：**

- **制造商**：Synaptics（VID `06CB`），L1/L2。
- **产品族**：**Synaptics SecurePad 类集成指纹，USB WBDI**（Natural ID 还是 Clear ID 光学世代未定，L3）。
- **确切 sensor die/part number**：**未知**。USB descriptor 只有 VID/PID/bcdDevice=0，
  没有 product string；公开数据库只写 “Synaptics UWP WBDI”；没有把 `00D4` 映射到 FS7605/FS7606 的
  可靠公开资料（HP 的 FS7600/FS7605 发布文档列的是 `00C0/00C4/00DF/00D8/00E9/00F0/0103/0104` 等，
  不含 `00D4`）。**不要把 00D4 说成 FS7605/FS7606。**
- **X30W 的 “SecurePad (Optical Fingerprint + Glass Touchpad)”** 是 L2/L3 旁证；
  G83/HR 是否同一代 SecurePad、是否光学式，仍未被本机拆机/part number 证明（L3）。

### 3.3 维修手册：指纹 FFC 与 ClickPad FFC 是分开的

Dynabook G83 系列维修手册（WEEE 选择性处理摘录，41 页）
`https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/ST_G83_Jp_r01.pdf`
（访问 2026-11-28；本地临时提取文本，未改仓库）：

- §1.18.1（PDF p.17-18）：
  “スピーカーハーネス、3G/LTE(4G)ハーネス、キーボードFPC、**指紋センサー(Fingerprint)FFC**、
  **クリックパッドFFC**、キーボードバックライトハーネスをシステム基板から外す”
  → 系统板上有**两根独立 FFC**：指纹 FFC 与 ClickPad FFC。
- §1.23.1（PDF p.25）：
  “**クリックパッドFFC、指紋センサーFFC**とアキュポイントFPCを**クリックパッドのコネクタ**から外す”
  → 两根 FFC 都连接到 ClickPad 连接器；指纹传感器属于 ClickPad 组件。
- §1.23.2（PDF p.28）：重新连接 “クリックパッドFFC、指紋センサーFFC とアキュポイントFPC”。

这把 phase-3 C3 的“指纹 FFC 是独立 FFC”从 L2/L3 提升为**官方文档 L1/L2（系列级）**；
但手册是 G83 系列，不是 PCR10N 单板，且没有 FFC pinout/board net，所以**不能**据此命名 E4。

### 3.4 UEFI 固件里的指纹驱动

`Captures/SysReport-20261127-0451/Drivers/DriverImageNames.txt:30-31`（L1 文件；采集方法未记录）：

```
FocalTech FP Driver
Synaptics Toshiba Fingerprint Driver
```

这是 UEFI 驱动名（`DriverImageNames` 列表），说明固件同时带 **FocalTech** 与 **Synaptics Toshiba** 指纹预启动驱动。
它与“本机实际是 Synaptics USB 指纹”一致；也说明 `FPTT=0` 不是“固件没有指纹支持”，
而是 SPI `FPNT` 这一条路径被配置为 0。该文件采集方法未记录，只作旁证（L2）。

---

## 4. `FPTT=0` / `FPNT._STA=0` 到底是什么意思（L1/L2）

### 4.1 GNVS 字段

E3b Linux 只读快照 `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt:53-67`：

| 字段 | 偏移 | 值 | 含义 |
|---|---:|---:|---|
| `SDS7` | 0x402 | **1** | SPI1 controller present/enabled |
| `SDS8` | 0x403 | **0** | SPI2 disabled |
| `FPTT` | 0x412 | **0** | SPI fingerprint type = none |
| `FPTM` | 0x413 | **1** | 选择 Interrupt resource（不是 GpioInt） |
| `GFPS` | 0x465 | **0** | SPI fingerprint reset/power GpioIo = unset |
| `GFPI` | 0x469 | **0x090E0003** | GPP_E_3（ACPI 323 / Linux 229） |

### 4.2 `_HID` 与 `_STA`

`Captures/SysReport-20261127-0451/ACPI/DSDT.dsl:64893-64944`：

```
Device (FPNT) {
  Method (_HID) {
    If (FPTT == 1) Return ("FPC1011")
    If (FPTT == 2) Return ("FPC1020")
    If (FPTT == 3) Return ("VFSI6101")
    If (FPTT == 4) Return ("VFSI7500")
    If (FPTT == 5) Return ("EGIS0300")
    If (FPTT == 6) Return ("FPC1021")
    Return ("DUMY0000")
  }
  Method (_STA) {
    If (LAnd (LNotEqual (FPTT, Zero), LEqual (SPIP, One))) Return (0x0F)
    Return (Zero)
  }
}
```

`SPIP` 来自 `SDS7`（`DSDT.dsl:64889-64892`），本机 `SDS7=1`。因此：

- `FPTT=0` → `_HID` 返回 `"DUMY0000"`；
- `_STA` 条件 `FPTT != 0 && SPIP == 1` 为假 → **`_STA=0`**；
- macOS `IOACPIPlane` 没有 `FPNT` 子节点，与此一致。

**这不是硬件 presence detect。** `FPTT` 是 BIOS/GNVS 的 **SPI 指纹传感器类型选择**：
0=none，1=FPC1011，2=FPC1020，3=VFSI6101，4=VFSI7500，5=EGIS0300，6=FPC1021。
它不描述 USB 指纹；USB 指纹由 USB PnP 独立枚举。`FPTT=0` 也可能反映 BIOS Setup 的
“SPI 指纹关闭/未选”，但无论哪种，都**不能推出“没有指纹硬件”**。

### 4.3 `_CRS`：只有 SPI + GFPS + E3，没有 E4

`DSDT.dsl:64946-65070`：

| 资源 | 内容 | 与 E4 关系 |
|---|---|---|
| SPI1 serial bus | `SPIM(SPIX, ...)`，SPIX=7 | 无 |
| `GpioIo` BBUF | 初值 pin `0x0008`，随后 `Store(GNUM(GFPS), SPIN)` | `GFPS=0` → `GNUM(0)=0`（GPP_A_0），**不是 E4** |
| `GpioInt` GBUF | `GNUM(GFPI)` = **GPP_E_3**，level/active-low（部分 FPTT 为 edge） | **E3，不是 E4** |
| `Interrupt` IBUF | `INUM(GFPI)`，本机 `FPTM=1` 时选用 | **E3 路径，不是 E4** |
| `_PRW` | **不存在**（64893-65085 无 `_PRW`） | 无 |
| `_DSM` | **不存在**（同范围无 `_DSM`） | 无 |

> **对 phase-3 的更正：** D3/CANDIDATE-TABLE 说“E4 不在 `FPNT._CRS`/`_PRW`/`_DSM`”，
> 但本机 `FPNT` 实际上**根本没有 `_PRW` 和 `_DSM`**；只有 `_HID/_INI/_STA/_CRS`。
> 这不是语义差异，但引用时应写“无 `_PRW`/`_DSM`”，不要写成“有但未包含 E4”。

`_INI`（`DSDT.dsl:64930-64934`）只做：

```
SHPO (GFPI, One)
SHPO (GFPS, One)
```

`SHPO` 写 `HOSTSW_OWN`（ownership），不写 `GPI_GPE_EN`，也不创建 GPE。即使 `_INI` 在 `_STA=0`
时被跳过，也不影响 E4；E4 的 SCI enable 来自固件 GPIO 表，不是 `FPNT`。

---

## 5. GPP_E_4 评估：它是不是指纹信号？

### 5.1 E4 的固定事实（沿用 phase-3，L1）

`E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:77-84`：

```
PADCFG0 = 0x00080102   // GPIO input, TX off, RX=1, level, active-high, SCI
PADCFG1 = 0x00000030   // INTSEL=48, no pull
GPE STS = 0x00000014   // bit4=1
GPE EN  = 0x00010010   // bit4=1 (+bit16)
HOSTSW_OWN = 0x00002080 // bit4=0 ACPI-owned
PAD_OWN = 0
PMODE=0 RXEVCFG=level RXINV=0 RXDIS=0 TXDIS=1 RX=1 TX=0 SCI=1
```

E4 是 **ACPI-owned、level-active-high、SCI、input、no pull、RX=1** 的 orphan 输入；
没有静态 ACPI consumer（phase-3：`_AEI` 0、`_CRS`/`PINR`/GNVS 无 324、`_L6F` 不处理 E4）。

### 5.2 逐项判断

| 假设 | 支持 | 反对 | 级别 |
|---|---|---|---|
| **指纹数据 IRQ** | 无 | 指纹是 USB；数据/事件走 xHCI MSI/PCIe，不走 GPIO；E4 是 input/SCI，不是 USB IRQ | **L4** |
| **指纹 reset** | 无 | reset 是输出；E4 是 input；SPI FPNT 的 reset 是 `GFPS`（0/unset），不是 E4 | **L4** |
| **指纹 power-control** | 无 | power enable 是输出；E4 是 input；USB 端口供电由 xHCI/port power 管理 | **L4** |
| **指纹 ACPI IRQ** | 无 | `FPNT._CRS` 的 IRQ 是 `GFPI=GPP_E_3`，不是 E4；且 `_STA=0`，`_CRS` 不评估 | **L4** |
| **指纹 ACPI reset** | 无 | `GFPS=0`，不是 E4 | **L4** |
| **指纹 detect/wake sideband** | 指纹有独立 FFC（维修手册）；FFC 可能带 detect/wake；E4 input/level/high 形态不矛盾 | E4 不在任何 ACPI 指纹资源；USB 自身有 connect/remote wake，额外 detect 冗余；无 FFC pinout/boardview；无 SKU 对比 | **L3（弱）** |
| **触摸屏 detect**（`TPNLDT-P3N`） | C3 的命名+形态最强；本机 `TPLT=0`（无触摸屏），低有效 detect 可 idle-high；E4 input/high/SCI 形态匹配 | E4 不在 `TPL1._CRS`；无 E4↔`TPNLDT` 连通性；触摸 detect 可能只到 EC | **L3** |
| **Smart-card detect**（`SCRMDL-P3N`/CN2170） | G83/HR 有 smart-card 选项；本机 SMBIOS 无 smart card；低有效 detect 可 idle-high | CN2170 是否贴装未知；E4 不在 ACPI smart-card 路径；可能走 EC/USB | **L3** |
| **SATA_DEVSLP_0 残留 / board strap / NC** | 默认 NF1 名；E4 input/high；固件表可能不裁剪 | 本机 NVMe-only、无 SATA controller；`PMODE=0` 不是 native；无 strap 电阻/BIOS 表 | **L3（弱）** |
| **ClickPad detect** | ClickPad 存在 | 若 detect 低有效且 ClickPad 存在，E4 应为低，但 E4 是高；无 E4↔ClickPad 证据 | **L3/L4** |

### 5.3 排序更新

phase-3 Stage-0 把“指纹辅助网”排到 #1，理由是“ClickPad 指纹物理存在 + GPP_E 是指纹 SPI1 组 +
E4 紧邻 `GFPI=E3`”。本轮把“指纹 = USB”确认后，这个理由大幅削弱：

- `GFPI=E3` 是 **SPI FPNT** 的 IRQ，但 `FPTT=0`/`_STA=0`，这条路径**不枚举**；
- E4 不在 `FPNT._CRS`，也不在 `_PRW`/`_DSM`（后者不存在）；
- 实际指纹是 USB，数据/reset/power 都不需要 E4；
- 只剩“指纹 FFC 上的未文档化 detect/wake”这一条 L3 弱假设。

**当前排序（全部 L3，不是概率）：**

1. **触摸屏 detect / 辅助 input**（`TPNLDT-P3N`；本机无触摸屏，idle-high 形态匹配）；
2. **指纹 detect/wake sideband**（独立指纹 FFC 可能存在，但无 pinout；USB 使 detect 冗余）；
3. **Smart-card detect**（`SCRMDL-P3N`/CN2170；本机无 smart card）；
4. **SATA_DEVSLP 残留 / board strap / NC**（默认名/配置 strap，无正证据）。

**没有任何候选被板级连通性证明；E4 的物理 net 仍是未知（L3）。**

---

## 6. 物理拓扑：ClickPad、两根 FFC、USB 路径

官方维修手册（G83 系列）给出的 topology：

```
ClickPad 组件
 ├─ クリックパッド FFC  → 系统板（触摸板 I2C：SDA/SCL/IRQ B20/reset 等）
 ├─ 指紋センサー FFC    → 系统板（指纹；本机为 USB 06CB:00D4）
 ├─ アキュポイント FPC  → 系统板（部分机型）
 └─ デュアルボタン FPC  → ClickPad 连接器
```

- 指纹 FFC 与 ClickPad FFC **是两根独立 FFC**（维修手册 §1.18.1/§1.23.1，L1/L2 系列级）。
- 本机 USB 指纹 `06CB:00D4` 在 HS07；USB D+/D− 必须从 ClickPad 的指纹 FFC（或同路径）到系统板。
  **具体哪两根 pin 是 USB、FFC 是否还带 detect/wake：未知（L3）**；没有 boardview/continuity。
- 触摸板半是 I2C HID `06CB:CE46`（本机 L1），与指纹 USB 是同一 ClickPad 组件的两个 logical function；
  这符合 SecurePad 的 dual-system interface，但“G83/HR 具体 module 世代”仍是 L3。
- E4 不在触摸板 `TPD0._CRS`（IRQ=B20），也不在指纹 `FPNT._CRS`（IRQ=E3）；
  因此 E4 **不是**这两个 ACPI-described interface 的一部分。若 E4 在指纹 FFC 上，它只能是
  未文档化的辅助线（detect/wake/reset 之一；reset 因 input 方向已排除）。

---

## 7. macOS 能做什么、不能做什么

| 能力 | 结果 | 级别 |
|---|---|---|
| USB 枚举 VID/PID/serial/port | **能**（`06CB:00D4`，HS07，12 Mb/s） | L1 |
| 读取 USB descriptor/接口/endpoint 数 | **能**（1 interface，class 0xFF，3 endpoints） | L1 |
| 绑定指纹函数驱动 | **不能**（无 kext；interface 无子 IOService） | L1 |
| 暴露为生物识别设备/Windows Hello 类服务 | **不能**（未观察到 Apple/Synaptics 指纹驱动或生物识别服务） | L1/L2 |
| 读取 ACPI `FPNT` | **不可用**（`_STA=0`，IOACPIPlane 无 FPNT） | L1 |
| 读取 E4 GPIO 寄存器/STS | **不能**（无 `/dev/mem`、无 GPIO 用户态接口；VoodooGPIO 不暴露 pin 状态） | L1 |
| 证明/否证 E4 是指纹 sideband | **不能**（需 Linux/boardview/continuity） | L3 |

因此，**“macOS 不能枚举”这个说法不准确**：macOS 能枚举 USB 设备，但不能把它当指纹用。
本报告的所有 E4 结论仍来自 phase-3 的 Linux 只读快照与 AML，不是 macOS 的 GPIO 读。

---

## 8. 如果要在 Linux 上只读确认，具体查什么

> 以下全部只读；不要 `fprintd-enroll`（写生物模板）、不要 `i2cset`/`gpioset`/`devmem` 写、
> 不要 `usb_modeswitch`、不要绑定/卸载驱动。`lsusb -v` 可能需要 root，仍是只读。

### 8.1 设备身份/传输

| 命令 | 期望/判据 |
|---|---|
| `lsusb -v -d 06cb:00d4` | `idVendor 0x06cb`、`idProduct 0x00d4`、`bDeviceClass 0xff`、`bDeviceSubClass 0x10`、`bDeviceProtocol 0xff`、`bNumConfigurations 1`、接口 class `0xff`、**3 endpoints**、`iSerialNumber` 字符串 `<USB_SERIAL>`。若出现 HID class/ report descriptor，则与 macOS 观测矛盾，需复查。 |
| `lsusb -t` | 找到 `06cb:00d4` 所在 bus/port；对应 xHCI `00:14.0` 的 port 7（HS07）。确认不是外部 USB-A/C 口。 |
| `usb-devices` | 打印 interface/endpoint 摘要；确认 1 interface、3 endpoints、vendor-specific。 |
| `udevadm info -a -n /dev/bus/usb/<bus>/<dev>` | 读取 sysfs `idVendor/idProduct/bInterfaceClass/bNumEndpoints`；确认无 HID。 |
| `cat /sys/bus/usb/devices/<...>/idVendor` 等 | 交叉核对 sysfs 值。 |
| `lspci -nn -s 00:14.0`；`lspci -vv -s 00:14.0` | `8086:a0ed` xHCI；driver `xhci_hcd`；确认指纹设备挂在该控制器。 |
| `dmesg | grep -i -E 'usb|06cb|synaptics|i2c_hid|hid-multitouch'` | 查看枚举日志；Synaptics WBDI 预计**不绑定**任何驱动（linux-hardware 的 46 个 probe 无内核驱动，可见条目均为 failed）。 |

### 8.2 ACPI / GPIO / GPE

| 命令 | 期望/判据 |
|---|---|
| `acpidump -b` + `iasl -d dsdt.dat`（或 `cat /sys/firmware/acpi/tables/DSDT > /tmp/dsdt.aml` + `iasl -d`） | 确认 `Device (FPNT)`、`_STA`、`_CRS`、`FPTT`/`GFPI`/`GFPS`；确认 `FPNT` 无 `_PRW`/`_DSM`；确认 E4 不在 `_CRS`。 |
| `gpiodetect` | 列出 intel-gpio community；确认 Tiger Lake-LP GPIO。 |
| `gpioinfo` | 查 line offset **324**（E4）与 **323**（E3）；看 `unused`/`input`/consumer。注意 `gpioinfo` 用 line offset 324，不是 Linux pin 230。 |
| `pinctrl` / `cat /sys/kernel/debug/pinctrl/*/pinmux-pins` | 查 **pin 230**（E4）；不要搜 324（`pinmux-pins` 用 pin 号，搜 324 会假阴性）。 |
| `cat /sys/kernel/debug/gpio`（若存在） | 读取 GPIO line 状态；只读。 |
| `cat /sys/firmware/acpi/interrupts/gpe6F`（或 `grep -i gpe6f /sys/firmware/acpi/interrupts/*`） | 读取 GPE 0x6F 计数；确认是否 storm/是否随指纹动作变化。只读。 |
| `cat /sys/firmware/acpi/interrupts/gpe6E` | 对照 EC GPE 0x6E；排除 EC 路径。 |

### 8.3 触摸板 / I2C / HID / serio

| 命令 | 期望/判据 |
|---|---|
| `i2cdetect -l` | 列出 I2C adapter；找到触摸板所在 bus（Tiger Lake I2C0/I2C1）。 |
| `i2cdetect -y -r <bus>` | **只读 `-r`**；查看触摸板地址（不要用默认写模式）。仅在已知触摸板 bus 上使用；不确定时不要扫。 |
| `libinput list-devices` | 确认 `TOSB1000`/`06CB:CE46` 触摸板是 I2C HID；指纹不应出现在 input 设备列表。 |
| `cat /proc/bus/input/devices` | 查看 Bus/Vendor/Product；触摸板 `Bus=0018 Vendor=06cb Product=ce46` 类。 |
| `evtest`（只读选择设备） | 看触摸板事件；不要抓指纹（无 input 节点）。 |
| `ls -l /dev/hidraw*` + `udevadm info -a -n /dev/hidrawX` | 指纹预计**没有** hidraw（vendor-specific，无 HID）；触摸板可能有 hidraw。 |
| `ls /sys/bus/serio/devices` | 若存在 PS/2 触摸板/键盘，确认不是本机指纹；G83 触摸板是 I2C HID，不应占 serio。 |

### 8.4 可选（只读）

| 命令 | 用途 |
|---|---|
| `fwupdmgr get-devices --show-all` | 看是否把 06CB:00D4 列为 fingerprint/UEFI device；**不要** `update`/`install`。 |
| `fprintd-list $USER` | 只读查询；预计 “no devices” 或空（无 Linux 驱动）。**不要** `fprintd-enroll`。 |
| `usbmon`（只读抓包） | 若要在触摸指纹时看 USB 是否有 traffic；需要 root，且只读。 |
| `watch -n1 'cat /sys/firmware/acpi/interrupts/gpe6F'` + 手指触摸 | 相关性测试：E4/GPE 是否随触摸变化；只能相关，不能命名 net。 |

### 8.5 这些检查能回答/不能回答什么

- **能**：确认 VID/PID、接口/endpoint、USB port、xHCI、ACPI `FPNT` 状态、GPIO 324/pin 230 是否有 consumer、
  GPE 0x6F 计数、触摸板 I2C 地址。
- **不能**：确认 E4 连到指纹 FFC 的哪一根 pin；不能仅凭 `gpioinfo` 的 `unused` 排除 ACPI/SMM/EC 消费者；
  不能把“指纹触摸时 GPE 变化”直接当成 E4 连通性（可能是 USB/EC 的其他路径）。

---

## 9. 什么会改变结论

1. **Boardview/continuity**：若 E4 被证明连到指纹 FFC 的 detect/wake/reset pin，则“指纹 sideband”从 L3 弱
   升为 L2/L1；若连到 `TPNLDT`/`SCRMDL`，则触摸屏/smart-card 候选被命名。
2. **同 SKU 指纹有无对比**：一台无指纹的 G83/HR（或同板）读 E4 电平/STS；若指纹机与非指纹机不同，
   支持“指纹 detect”；若都高，则削弱。
3. **Linux 交互测试**：`gpioinfo`/`pinctrl`/`gpe6F` 在手指触摸指纹时是否变化；变化只能相关，
   还需 FFC pinout 才能命名。
4. **Windows 只读资源转储**：`pnputil /enum-devices /connected /resources` 若显示指纹设备有 GPIO 资源，
   则“USB-only”结论要改；若没有（预期），则加强。
5. **官方 INF/二进制审计**：若 `TCH0813700A.exe`/`synaWudfBioUsbUwp.inf` 明确列出 00D4 为 USB WBDI
   （目前公开 ID 已指向），则 transport 结论更硬；若发现 SPI/I2C 变体，则要区分 SKU。
6. **服务手册/boardview 命名 E4**：若 E4 的 board net 是 `FP_DET`/`TPNLDT`/`SCRMDL`/`SATA_DEVSLP`，
   直接命名；目前没有公开件。
7. **拆机照片/FFC pinout**：若指纹 FFC 只有 USB D+/D−/VBUS/GND，没有 detect，则“指纹 sideband”被排除；
   若有一根到 E4，则被证实。
8. **BIOS Setup/GPIO 表**：若 Setup 有 “Fingerprint” 开关或 GPIO 表把 E4 配成某个可选设备，
   可解释 `FPTT=0` 与 E4 SCI 的关系；目前没有可读表。
9. **若发现本机指纹其实是 composite USB 触摸板+指纹，且触摸板也走 USB**：则“触摸板 I2C + 指纹 USB”
   的双接口判断要改；但本机 TPD0 是 active I2C，且 USB 设备无 HID 接口，当前不支持这种改判。
10. **若 macOS 绑定到某个指纹驱动**（当前没有）：则“macOS 不能用”结论要改；本轮没有安装 kext。

---

## 10. 一句话结论

**本机 ClickPad 的物理指纹是 Synaptics SecurePad 类、USB WBDI、VID:PID `06CB:00D4` 的独立 USB 设备
（HS07/port 7，xHCI `00:14.0`），不是 ACPI `FPNT` 的 SPI FPC/EGIS/VFSI 路径；`FPTT=0`/`FPNT._STA=0`
只关闭那条 SPI 指纹设备，`GFPI=E3`/`GFPS=0` 也不是 E4。E4 不是指纹的数据 IRQ/reset/power；
它作为指纹 FFC 上未文档化的 detect/wake 辅助线仍是一个 L3 弱假设，但没有 boardview/continuity/SKU 对比
可以证明。E4 的物理 net 仍未知，当前最合理的剩余候选是触摸屏 detect、smart-card detect、指纹 sideband
和 board strap，全部 L3；不要因为“指纹物理存在”就把 E4 说成指纹 IRQ。**

---

## 11. 文件、命令、URL

### 11.1 本机命令（全部只读）

```text
system_profiler SPHardwareDataType
system_profiler SPUSBHostDataType
system_profiler SPSPIDataType
ioreg -l -w 0
ioreg -p IOUSB -l -w 0
ioreg -r -n "IOUSBHostDevice@14700000" -l -w 0
ioreg -r -n "IOUSBHostInterface@0" -l -w 0
ioreg -p IOACPIPlane -l -w 0
ioreg -r -n VoodooI2CHIDDevice -l -w 0
ioreg -r -n VoodooI2CPrecisionTouchpadHIDEventDriver -l -w 0
ioreg -r -n AppleMultitouchDevice -l -w 0
kextstat
log show --last boot --style compact --predicate 'eventMessage CONTAINS[c] "Synaptics" OR ...'
nvram -p
pmset -g
plutil -p ".../UTBMap.kext/Contents/Info.plist"
```

### 11.2 本地文件/行号

| 文件 | 用途/行号 |
|---|---|
| `Captures/SysReport-20261127-0451/ACPI/DSDT.dsl` | `FPNT` 64893-65085；`_HID` 64895-64927；`_INI` 64930-64934；`_STA` 64936-64944；`_CRS` 64946-65080；`FPTT` 1030；`GFPS/GFPI` 1055-1056；`GNUM` 10408-10413；`GINF` 10377-10387；`GPCL[0]` 9941-9951 |
| `Captures/SysReport-20261127-0451/ACPI/SSDT-9.dsl` | `HS07` scope 381-394；`UPCP` 144-150；`PLDP` 214-222 |
| `Captures/SysReport-20261127-0451/PCI/PCIInfo.txt` | xHCI `00:14.0` = `8086:A0ED`，25-27 |
| `Captures/SysReport-20261127-0451/Drivers/DriverImageNames.txt` | `FocalTech FP Driver`/`Synaptics Toshiba Fingerprint Driver`，30-31 |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-gnvs/e3b.txt` | `SDS7/SDS8/FPTT/FPTM` 58-66；`GFPS/GFPI` 45-46；0-hit/PINR 69-75 |
| `E3B-INVESTIGATION/raw-data/e3b-20261128-102154/e3b-pad/e3b.txt` | E4 pad 77-84；status 15 设备 86-88 |
| `E3B-INVESTIGATION/phase3/PHASE3-REPORT.md` | E4/0x6F 基线、C 基线 |
| `E3B-INVESTIGATION/phase3/CANDIDATE-TABLE.md` | 候选表/Stage-0 排序 |
| `E3B-INVESTIGATION/phase3/D3-windows-drivers.md` | Windows ID/驱动背景（其 `_PRW/_DSM` 措辞需按本文 §4.3 更正） |
| `E3B-INVESTIGATION/phase3/sources/macos-runtime-note.md` | Stage-0 macOS 观测 |
| `E3B-INVESTIGATION/phase3/sources/PL_G83_Jp_r01.pdf` | G83 parts list（只有 ClickPad/FFC，无指纹 part number） |

### 11.3 URL（访问日期均为 2026-11-28）

| URL | 用途 |
|---|---|
| `https://dynabook.com/assistpc/download/windows10/navigate/dynabook/g83hr/2004/64bit/g83hrread1064.htm` | G83/HR 官方 Windows 模块页：Synaptics WBF FP Reader 6.0.8.1125 / TCH0813700A.exe，“指紋センサー搭載モデル用” |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch.html` | G83/HR 产品页：“クリックパッド上に配置した指紋センサー”；指纹选件 |
| `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/spec.html` | G83/HR 规格页：`指紋センサー あり +5,000円`；ClickPad |
| `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/ST_G83_Jp_r01.pdf` | G83 系列维修手册 WEEE 摘录（41 页）：§1.18.1 p.17-18、§1.23.1 p.25、§1.23.2 p.28；独立指纹 FFC 与 ClickPad FFC |
| `https://dynabook.com/pc/env/products/pc/Service_information_of_models_for_Japan/dynabook_g83/MM_G83_Jp_r01.pdf` | G83 系列完整维修手册（B3 引用；本轮未重新下载） |
| `https://github.com/Popax21/synaTudor/issues/53` | Dynabook X30W，`06cb:00d4`，“Synaptics SecurePad (Optical Fingerprint + Glass Touchpad)” |
| `https://www.synaptics.com/products/touchpad-family/securepad-product` | SecurePad：Natural ID 指纹集成进 ClickPad；single/dual-system interface |
| `https://linux-hardware.org/?id=usb%3A06cb-00d4` | `06cb:00d4` = Synaptics UWP WBDI；Dynabook X30L-J/X30W-J/X40-J 等；46 probes，LKDDb 无驱动，可见条目 failed |
| `https://driverpack.io/en/hwids/USB%5CVID_06CB%26PID_00D4` | `USB\VID_06CB&PID_00D4` = Synaptics UWP WBDI；`synaWudfBioUsbUwp.inf`；Toshiba repack |
| `https://treexy.com/products/driver-fusion/database/biometrics/synaptics/uwp` | Synaptics UWP biometric；ID 列表包含 00D4 |
| `https://www.drvhub.net/laptops/dynabook/g83-hu` | G83/HU 列 `USB\VID_06CB&PID_00D4` Synaptics UWP WBDI 6.1.36.1125 |
| `https://www.drvhub.net/laptops/dynabook/portege-x30w-j` | X30W-J 列同一 ID |
| `https://www.drvhub.net/laptops/dynabook/portege-x30l-k` | X30L-K 列同一 ID |
| `https://support.hp.com/soar-attachment/975/col102832-ob-306499-1-ob-306499-1_sp144777_releasedoc.html` | HP FS7600/FS7605 发布文档：不同 PID（00C0/00C4/00DF/00D8/00E9/00F0/0103/0104），不含 00D4；用于“不要猜 FS7605/FS7606” |

### 11.4 明确未做

- 未下载/执行 `TCH0813700A.exe`、`TCH0787800B.exe` 或任何 Dynabook 安装器；未接受 EULA。
- 未启动 Linux、未运行 `lsusb`/`lspci`/`gpioinfo` 等 Linux 命令（本轮只有 macOS + 离线文件 + 公开网页）。
- 未写任何 GPIO/I2C/PCI/EC/ACPI/EFI/NVRAM；未改 `pmset`；未重启。
- 未安装 kext、未运行第三方硬件代码。
- 未拆机、未做万用表/continuity；FFC pinout 与 E4 连通性仍未知。

---

## 12. 底部一句话

**指纹身份已经闭合到“Synaptics USB WBDI `06CB:00D4`、HS07/port 7、SecurePad 类 ClickPad 集成传感器”，
`FPTT=0`/`FPNT._STA=0` 只是关闭了另一条 SPI 指纹路径；因此 E4 不是指纹的数据 IRQ/reset/power，
指纹 auxiliary 只剩 L3 弱假设，E4 的物理 net 仍未命名——下一步最有价值的是 FFC pinout/boardview
或“有指纹/无指纹”同 SKU 的 E4 对比，而不是继续从 ACPI 猜。**
