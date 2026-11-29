# J3 — 独立红队与证据审计（Phase 3）

> **只读**。未打开 `/dev/mem`/`/dev/port`，未读写任何寄存器/sysfs，未执行项目探针或修复脚本，
> 未改 EFI/config/SSDT/BIOS/EC，未重启，未拆机。只做了本地文件读取、文本比较、公开 URL 只读访问。
> 未修改任何其他报告；本文件是唯一写入。
>
> **数据基线**：`raw-data/e3b-20261128-102154/`（`shasum -a 256 -c` = 12/12 OK）；
> `raw-data/e2e3-20261128-082059/`；`Captures/SysReport-20261127-0451/ACPI/DSDT.aml`
> SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c`；
> `scripts/e3b_gnvs_probe.py` SHA256 `97caf41e…`（与 `script-sha256.txt` 一致）；
> `scripts/e3b2_readonly_probe.py` SHA256 `e9271d38…`。
> 公开 URL 访问日期：2026-11-28。
>
> **判定方法**：每条主张独立对照原始文件/寄存器/公开源码。**不采用报告数量或多数票**；
> 与 H2/13 一致的地方，我重新核对底层证据；不一致的地方，我给出具体行号、数值或反证。
>
> **证据等级**：**L1** 直接观测（文件/行号/字节/URL 原文）；**L2** 高置信（多源且路径闭合）；
> **L3** 假设（给反证）；**L4** 已排除/不支持（给测试）。

---

## 0. 结论（先看这里）

**总判定：机制故事是可信的 L2；“E4 就是 0x6F 当前源、板级网络是某个具名设备、B1 可安全部署”
仍分别停在 L3/NO-GO。C 是唯一可部署基线，但“C 的实际代价为零”尚未证明。**

| 维度 | 判定 | 一句话 |
|---|---|---|
| 芯片侧身份 / 寄存器解码 | **PASS（L1/L2）** | 地址、位域、GPCL[14]、324/230 均可复核；`PADBAR`/`PADCFG1`/`PAD_OWN` 有报告间错误，已逐项纠正 |
| 板级物理网络 | **UNCERTAIN（L3）** | 无公开 schematic/boardview；`SATA_DEVSLP_0` 是 SoC 默认名，不是 net；候选排序不是证据 |
| “唯一 STS&GEN 源” | **PASS（限定）/ UNCERTAIN（绝对）** | 13 个有 GPE STS 的声明组中只有 E4；5 个组因 `sts_off=0xFFFF` 被跳过；未读 `MISCCFG`/PCH 0x6F |
| E4→0x6F 因果 | **UNCERTAIN（L3）** | 有强外部同机制案例（G3: G83/HS），但本机无同 boot 清源实验；`MISCCFG`、PCH `0x6F` STS/EN 未读 |
| “无 ACPI 引用 ⇒ 无运行时消费者” | **FAIL** | 表搜索不是运行时全集；SMM/EC/driver/dynamic SSDT 未排除 |
| “没有驱动能认领” | **FAIL** | Linux `intel_gpio_request_enable()` 只查 `PAD_OWN`；`PAD_OWN=0` 允许 raw GPIO request，只有 IRQ 被拒 |
| B1（GEN0）地址/bit | **PASS（L1/L2）** | `GADR(14,5)=0xFD6A014C`，GEN=+0x20=`0xFD6A016C`，mask `0x10` |
| B1 安全/可部署 | **FAIL（NO-GO）** | E16、S3、macOS、失败回滚、#20、wake 损失未关闭；G3 只部分关闭“GEN 可写” |
| C 基线 | **PASS（可逆、无硬件写）** | 但“代价为零”是 **UNCERTAIN**：macOS `Last wake source` 含 0x6F，halt-armed 集合不含 0x6F |
| 下一路线 | **Stage 0/1 GO；一次只读 boot 条件 GO；B1/8.90/拆机 NO-GO** | 先零成本证据，再决定是否值得为 B1 进 Linux |

**本报告新增/纠正的 10 个要点（详见 §4）：**

1. `PCR10N` 不是 board，是 SMBIOS Type 1 **SKU/VCCI 平台 Part No**；board product 是 `A010D/0001`，PCB 家族是 `FCRYSY*`。brief 已由 A3 修正；D2 仍写“board PCR10N”。
2. `TPL1` 不是 TrackPoint，是 **触摸面板**（`_HID` ATML3432/ELAN2097/NTRG0001/WCOM5113，`_CRS` GpioInt，`_STA` 由 `TPLT` 决定）。D2 §5.5/§5.13 的“TrackPoint / 本机 DSDT 没有触摸设备”是错的；C3 的 C1 方向正确。
3. “18 个 GPCL 组被采样”不准确：**13 个被扫、5 个因 `sts_off=0xFFFF` 跳过**（`gpe_e3_probe.py:489-490`）。
4. `PADBAR=0xA70` 的错误仍在 F v2 审计里（`F-e3b2-script-audit-v2.md:350,500`）；正确期望是 `0x700`，`0xA70` 是 `GPCL[14][2]`。
5. E3b 是否“另一个 boot”**没有证据**：raw/脚本没有 `boot_id`/`uptime`；08:06 的 E3 与 10:21 的 E3b 可能是同一 boot。
6. E3b-2 脚本 `e9271d38…` **不包含** 14 计划声称的 `MISCCFG`/`PADBAR`/`REVID`/`PADCFGLOCK`/`GPI_IS/IE`/`/dev/port`/`0x8C` parser/`SANV`（grep 全 0）。I3 已指出，我独立复核。
7. 旧 `SSDT-G83-GEN0.dsl` 不只是 no-op：它定义 `_L6F`；若 macOS 的 auto-enable 前提成立，安装它会**重新使能 0x6F**，而 `GEN0(PSW2)` 又不修 E4。它是回归风险，不只是无效。
8. macOS `Last wake source = GPE 0x6e (EC), GPE 0x6f`，但 `Wake GPEs armed during halt = 0x69/0x6d/0x6e`（无 0x6F）。C 是否丢失 0x6F wake **未证明**；这是 C 代价的核心反证点。
9. `PAD_OWN` 字段宽度报告间冲突：A2/B2/H2 说 4 bit/pad，F3 引 Intel TGL-LP Vol2 说 2 bit/pad。E4 的 0 不受影响，但 E16 的 PAD_OWN 地址（0x44 vs 0x48）未定；T1 必须两个都读。
10. H3 的 0x8C 解析是 **25 个（13 Io/12 Int）**，不是 H2 的 17；11 个 SSDT 中 0。结论“无静态 324”不变且覆盖更完整。

---

## 1. 我读了什么、没有做什么

### 1.1 读了

- 本地原始：`e3b-pad/e3b.txt`、`e3b-pad/e3b.json`、`e3b-gnvs/e3b.txt`、`e3b-plan/e3b.txt`、
  `iomem.txt`、`t3-full-stdout.log`；`e2e3-…/gpe-results/{A,B,C,smoke}/samples.csv`、`summary.txt`、`e3.txt`、`e3.json`。
- ACPI：`DSDT.dsl`（GPCL/GGPE/CAGS/ISME/_L6F/GNUM/PINR/TPL1/TPD0/EC）、`SSDT-5.dsl`（AL6F）、`FACP-1.dsl`。
- SMBIOS：`DataV1.bin`/`DataV3.bin` strings（`PCR10N`、`A010D/0001`、`Version A0`、`A6G9HREAD521`）。
- 稳定 config：`Backups/stable-hardmask-20261127-1938/OC/config.plist`（#21 `_L6F→XL6F`、#16–#19 `_PRW→XPRW`、#20、ACPI Add 的 Enabled 状态）。
- 旧修复：`Sources/ACPI/SSDT-G83-GEN0.dsl`。
- 报告：`13-E3B-COMPREHENSIVE-AUDIT.md`、`agents/H2-redteam.md`、A2/B2/C2/D2/E2b/F2/G2、
  `F-e3b2-script-audit-v2.md`、`14-NEXT-EXPERIMENT-PLAN.md`、`E3B2-LINUX-HANDOFF.md`、
  `phase3/{PHASE3-BRIEF,A3,B3,C3,F3,G3,I3,PHASE3-REPORT,CANDIDATE-TABLE,EVIDENCE-INDEX}.md`、
  `phase3/sources/macos-gpe-runtime.txt`、`pmset-wake-tail.txt`、`g83hs-efi/`。
- 公开源码/文档：Linux v6.12 `pinctrl-intel.c`/`pinctrl-tigerlake.c`、ACPICA `amlresrc.h`/`rsinfo.c`、
  coreboot TGL `gpio_defs.h`/common `gpio_defs.h`、EDK2 TGL patch（msg27240/msg27601）、
  dynabook 官方 G83/HR 规格页与 BIOS 8.60/8.90 页面。

### 1.2 独立复核（不是引用）

- 12/12 SHA256；DSDT/脚本 hash；SMBIOS strings；`GPCL[14]` 行号与 7 字段；
  `GADR/GNUM/GGPE/CAGS/ISME/_L6F` 行号；`AL6F` 的四个 pad；EC `_GPE=0x6E`。
- 六个寄存器值与位域（`0x80102`/`0x30`/`0x14`/`0x10010`/`0x2080`/`0`）。
- 地址算术：`0xFD000000+0x6A0000+0xA70+4*0x10=0xFD6A0AB0`；STS `+0x14C`；GEN `+0x20`；HOSTSW `+0xBC`；PAD_OWN `+0x40`。
- A/B/C `e3.json` 归一化 `label/time` 后逐字节相同；`samples.csv` 的 flags 分布；
  `gpe6F` 稳态速率（A 352.06、B 稳态 352.4、C 稳态 352.3）；`gpe6E` ~20.9/s；`sci` ~372/s。
- ACPICA tag：0x0C=GPIO、0x0D=PinFunction、0x0E=SerialBus（`rsinfo.c:102-104`）。
- Linux `intel_pad_owned_by_host()` 读 `PAD_OWN`；`intel_pad_acpi_mode()` 读 `HOSTSW_OWN`；
  `intel_gpio_request_enable()` 只查 `PAD_OWN`；`intel_gpio_irq_type()` 才查 ACPI mode。
- EDK2 `B_GPIO_PCR_INTSEL=0x7F`、`GPP_E_PADCFG_OFFSET=0xA70`、`PCH_GPIO_2_TIER_MASTER_GPE_NUMBER=0x6F`。
- coreboot `PAD_CFG_BASE=0x700`、`GPP_E4_IRQ=0x30`、`GPI_GPE_STS_0=0x140`、`GPI_GPE_EN_0=0x160`。
- `TPL1` 的 `_HID`/`_CRS`/`_STA`；`TPD0` 的 `_HID`/`_STA`；`GPLI/GPLR` 的消费者。
- 官方 BIOS 页面（G83/HR 支持列表、8.90/8.60 release notes、**不可降级**声明）；
  dynabook G83/HR 规格页（指纹/触摸/LTE 可选）。
- RVP 表（msg27601）：GPP_E3 FPS_INT、GPP_C23 WIFI_WAKE_N、GPP_F5 X4 wake、GPP_F4 X1 wake、GPP_B4 SATA_DIRECT_PWREN；**无 GPP_E4**。

### 1.3 没有做

- 没有打开 `/dev/mem`、`/dev/port`，没有 `devmem`/`dd if=/dev/mem`/`setpci`/`inb/outb`。
- 没有写 `GEN`/`STS`/`CAGS`/`PADCFG`/`HOSTSW`，没有装 SSDT，没有改 config，没有重启/挂起。
- 没有执行 `e3b_gnvs_probe.py`、`e3b2_readonly_probe.py`、`gpe_e3_probe.py` 或任何仓库脚本。
- 没有购买/登录/绕过任何付费文档；没有运行下载的 exe/CAB；没有拆机。
- 没有引用“多数报告都这么说”作为理由。

---

## 2. 逐条判定表

> `PASS*` = 限定表述成立，但原报告的措辞/计数/标签需要收窄。`FAIL*` = 结论方向对，但理由/标签错误。

| # | 被审计主张 | 判定 | 关键证据 | 反证 / 影响 |
|---:|---|---|---|---|
| 1 | 机器是 dynabook G83/HR，BIOS 8.60（2023-07-19），TGL-LP i7-1165G7 | **PASS** | `DataV1.bin` strings：`dynabook G83/HR`、`Version 8.60`、`A6G9HREAD521`；DSDT hash 匹配；DSDT/PCIInfo 为 TGL-LP 平台 | 无 |
| 2 | “board string `PCR10N`” | **FAIL** | SMBIOS Type 1 SKU=`PCR10N`（offset 0x5A）；Type 2 Baseboard Product=`A010D/0001`（0xA7）；A3 §1.3–1.4；DSDT OEM Table ID=`A010D` | 检索/兄弟匹配的 key 错；brief 已改，D2 仍错 |
| 3 | G83/HS 是“同一块板”，可当本机 control | **UNCERTAIN（L3）** | `A010D/0001` 是共享 baseboard 字符串（A3 §0 #5）；G83/HS EFI 无 OEM DSDT/SSDT dump；B3 §2.1 明确“未证明同一修订” | 需 DSDT/SSDT hash + BIOS 分支 + PCB revision；不能把 sibling 当 identical |
| 4 | `TPL1` 是 TrackPoint IRQ/reset | **FAIL** | `TPL1` 的 `_HID` 是 ATML3432/ELAN2097/NTRG0001/WCOM5113（触摸控制器），`_CRS` 有 GpioInt，`_STA` 由 `TPLT` 决定（DSDT:63686,63730,63845） | 它是**触摸面板**，不是 TrackPoint；D2 §5.5 标签错 |
| 5 | “本机 DSDT/SSDT 没有触摸设备” | **FAIL** | `TPL1` 就是触摸面板设备（4 组 I2C0–3），只是 `TPLT=0`、`_STA=0`；`TPD0` 是 clickpad | D2 §5.13 的排除理由错；触摸面板 **detect** 仍是 L3 候选（C3 C1） |
| 6 | `SATA_DEVSLP_0` 是板级网络名 | **FAIL** | Linux `pinctrl-tigerlake.c:289` pin230 默认名；`PADCFG0.PMODE=0`；无 `00:17.0` SATA（PCIInfo mass storage 只有 NVMe） | 只是 SoC NF1 名；B3/D2 已正确区分 |
| 7 | GPP_E_4 = group14/pin4/GPIO324/Linux230；PADCFG0 0xFD6A0AB0、STS 0x14C、GEN 0x16C、HOSTSW 0xBC、PAD_OWN 0x40 | **PASS** | DSDT `GPCL[14]` 10097–10106；`GADR/GNUM`；Linux `INTEL_GPP(3,226,250,320)`；EDK2 偏移；raw 六值 | 无；地址链独立复算 |
| 8 | `PADBAR=0xA70` | **FAIL** | PADBAR 是 community+0xC，期望 `0x700`；`0xA70` 是 `GPCL[14][2]`（`0x700+0x180+0x190+0x60`）；coreboot `PAD_CFG_BASE 0x700` | F v2 `:350,500` 仍重复此错；目标 `0xAB0` 不受影响 |
| 9 | `PADCFG1=0x30` 是 TERM/pull | **FAIL** | `B_GPIO_PCR_INTSEL=0x7F`（bits 6:0）→ 0x30=48；coreboot `GPP_E4_IRQ 0x30`；`TERM[13:10]=0` | 无 pull 的结论碰巧对；脚本 `term_*` 标签错 |
| 10 | `PAD_OWN=0` = ACPI-owned | **FAIL** | `PAD_OWN=00` = host domain（ACPI 或 GPIO driver mode）；ACPI mode 由 `HOSTSW_OWN bit4=0` 证明；Linux 两函数分开 | D2/F2 标签错；A2/B2/H2 正确；不改最终 “ACPI-owned” 结论 |
| 11 | 18 个 GPCL 组被采样 | **FAIL** | GPCL 18 项；`gpe_e3_probe.py:489-490` 跳过 `sts_off==0xFFFF`；实际 13 扫、5 跳过（g4,g13,g15,g16,g17） | 限定结论仍成立；计数必须改成 13/5 |
| 12 | 正确 0x8C parse 找到 17 个 descriptor（11 Int/6 Io），无静态 324 | **FAIL*** | ACPICA 0x0C=GPIO/0x0D=PinFunction/0x0E=SerialBus；H3 独立解析 DSDT 得 **25 个（13 Io/12 Int）**，与 DSL 的 13 `GpioIo` + 12 `GpioInt` 完全一致；H2 的 17 不能复现 | 计数错；结论“无静态 324”由 H3 的 25 个完整集合独立支持；11 个 SSDT 中 0 个 |
| 13 | 无静态 324 | **PASS** | DSL `0x0E0004/0x090E0004/GPP_E_4` 0 命中；AML 字节 0；`0x144` 命中都是 GPCL/功能键，不是 descriptor | runtime `GNUM/PINR` 仍需跑；不等于无 runtime consumer |
| 14 | “无 ACPI 引用 ⇒ 无运行时消费者” | **FAIL** | C2 自己的 5 类缺口：SANV、SMM/EC 直接 MMIO、OS driver、dynamic AML、未捕获 SSDT；Linux raw GPIO request 可通过 | 只能写“捕获的 ACPI 表中无 g14p4 引用” |
| 15 | E3 A/B/C 是三次独立验证 | **FAIL** | `e3.json` 归一化 `label/time` 后 A=B=C 完全一致；samples/summary 不同，但寄存器快照是同一静态状态 | “插卡/拔卡/插回”是同一快照重复；H2/G-redteam 已纠正 |
| 16 | E3b 是“另一个 boot”的复核 | **UNCERTAIN** | raw/脚本无 `boot_id`/`uptime`；E3 08:06、E3b 10:21，可能同一 live session；`e3b` 时间戳只证明顺序 | 下次必须记录 `boot_id`；否则只能算“另一次读” |
| 17 | 352/s 是 OS/ACPICA 派发环，不是硬件频率 | **PASS*** | `gpe6F` 稳态 A 352.06、B 352.4、C 352.3；`EN=0` 91.2%；周期 2.84 ms；`EN=1/STS=0` 0%；G3 sibling 129/s（同机制、不同软件速度） | 374 含 11 个 smoke 样本；3.7% `STS disabled` 集中在 B/C 前 5–9 s 过渡，不是稳态占空比 |
| 18 | pad 是持续高 | **UNCERTAIN（L3）** | 单次 `RX=1`；`STS` 是 W1C sticky；模型 A（持续高）与 B（一次性 latch）在 1 Hz 统计上同构 | 20 Hz RX 采样可区分；10 kHz 只有在 20 Hz 矛盾时才需要 |
| 19 | E4 是 0x6F 的当前源 | **UNCERTAIN（L3）** | 13 个声明组中唯一 `STS&GEN=1`；`0x6F` 是 2-tier master；G3 sibling 同 pad 清 GEN 后 129→0 | `MISCCFG`、PCH `0x6F` STS/EN 未读；无本机同 boot 清源实验 |
| 20 | 0x6F 与 0x6E 是分开的 | **PASS** | EC `_GPE=0x6E`（DSDT:93322）；`gpe6E` 20.9/s、`gpe6F` 352/s；`sci` 372/s ≈ 两者之和 | 0x6E 的 20.9/s 本身未解释；是潜在 confounder，不是 E4 源 |
| 21 | 公开 RVP 表无 GPP_E4；GNVS 表非 presence 条件 | **PASS*** | msg27601 有 E3/C23/F5/F4/B4，无 E4；`FPTT=0` 但 `GFPI=E3`、`TPLT=0` 但 `GPLI=E17`、`SDS9=1` 但 `GBTK=B4` | “未按 SKU 裁剪”是 L2/L3 推断；`GFPS=0` 说明是**部分**裁剪，不是完全不裁剪 |
| 22 | BIOS 8.90 可能修复 | **UNCERTAIN / 低期望** | 官方 release notes 只提 USB-C LAN boot、关机功耗；EC 5.30 是 F2 对 `InternalName` 的 L2 推断；无 8.90 ACPI/SPI dump；G3 的 G83/HS **BIOS 8.90** 仍需 GPP_E4 修复 | 官方页面明写“更新后不能回退”；不是可试验项 |
| 23 | B1 的地址/bit 精确 | **PASS** | `GGRP=14`、`GNMB=4`、`GADR(14,5)=0xFD6A014C`、GEN=+0x20=0xFD6A016C、mask 0x10；DSDT 10401–10405/10837–10847 | 精确不等于安全 |
| 24 | B1 安全/可部署 | **FAIL（NO-GO）** | E16 `GEN=1/STS=0`；GEN 写语义/锁/RW1C 未在本机证；S3 未测；macOS 解释器未证；失败回滚缺失；#20 混淆；wake 未命名 | G3 仅在 G83/HS 8.90 Linux 上部分证明 GEN 可写；本机/macOS 仍未证 |
| 25 | 旧 `GEN0(PSW2)` 只是 no-op | **FAIL*** | `PSW2=GPP_F_4`，STS/GEN=0 → GEN0 确实无效；但 DSL 同时定义 `_L6F`（`SSDT-G83-GEN0.dsl:98-126`） | 若 macOS 因 `_L6F` 存在而 auto-enable 0x6F，安装它是**回归**，不是 no-op |
| 26 | C 安全/可逆 | **PASS*** | 只改 config/SSDT；无硬件写；删 SSDT/恢复 config + 重启可逆 | “代价为零”未证：macOS `Last wake source` 含 0x6F，halt-armed 不含 0x6F |
| 27 | B1 回滚完整 | **FAIL** | `Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，无 `EFI/BOOT`；无 USB test ESP/回滚演练 | 对 config-only 变更，OC 备份够恢复配置；对 boot 失败，不够 |
| 28 | E3b-2 一次 run 关闭 T1 | **FAIL** | `e3b2_readonly_probe.py` grep：`MISCCFG/PADCFGLOCK/REVID/PADBAR/GPI_IS/GPI_IE/dev/port/0x8C/SANV` 全 0；14 计划却声称覆盖 | 需扩展脚本并重新审计，或加只读 `devmem` 控制读 |
| 29 | 现在值得为 E3b-2 重启进 Linux | **UNCERTAIN** | 只读、15–20 min、可关 E16/consumer/level/latch/method；不能命名 net、不能证明 B1 | 若 C 可接受且不要 B1，Stage 0/1 零成本证据优先（I3） |
| 30 | 需要 10 kHz 高频采样 | **FAIL*** | 20 Hz × 30 s 足以区分“持续高/latch/随机”；10 kHz 只增加细节 | 只有 20 Hz 结果自相矛盾时才升级；不要为新工具单独 boot |

---

## 3. 按挑战面逐项审计

### 3.1 错误的板型/型号匹配；兄弟板被当成 identical

**结论：PASS 的部分是“机器是 G83/HR、BIOS 8.60、i7-1165G7”；FAIL 的部分是“board=PCR10N”和“G83/HS 可当 control”。**

- `PCR10N` 是 SMBIOS Type 1 **SKU**（offset 0x5A），不是 board product。`A6G9HREAD521` 是 Type 1 **Version/销售型番**。Type 2 Baseboard Product 是 `A010D/0001`，Version `A0`。DSDT/FACP OEM Table ID 是 `A010D`。
  - 证据：`DataV1.bin` strings 顺序 `<SERIAL>`、`PCR10N`、`A010D/0001`、`Version A0`；A3 §1.3–1.4；F2 §1.1。
  - 影响：任何以 `PCR10N` 为 key 的 boardview/FRU 检索都偏了；应同时用 `A010D/0001`、`FCRYSY*`、`G83/HR`、`A6G9HREAD521`。
- `A010D/0001` 是**共享 baseboard 字符串**，出现在 G83/HR、HS、HU、HV、X30L-J、GCX83/PLE 等；它不是唯一主板料号，也不证明 PCB revision/贴装相同（A3 §0 #5/#9）。
- G83/HS EFI（`xiananliu/g83-11gen-hackintosh-tahoe-efi`）是**同系列社区 workaround**，没有 OEM DSDT/SSDT dump，也没有 `_L6F`/GPP_E4 patch。它能说明“RP03/04/05/08 `_PRW` 抑制”是常见做法，不能证明本机 E4 的板级网络或 B1 行为。
- **最严重的标签错误**：D2 把 `TPL1` 当 TrackPoint。`TPL1` 的 `_HID` 是 ATML3432/ELAN2097/NTRG0001/WCOM5113（触摸控制器），`_CRS` 有 GpioInt，`_STA` 由 `TPLT` 决定。它是**触摸面板**，不是 TrackPoint。D2 §5.13 的“本机 DSDT/SSDT 没有触摸设备”因此也是错的；`TPL1` 就是触摸面板设备（absent）。
  - 影响：D2 的“TrackPoint L4”应改为“触摸面板 IRQ/reset（E17/E6），不是 E4”；“触摸屏 IRQ/wake”不应因“没有设备”而排除，触摸面板 **detect** 仍是 L3 候选（C3 C1）。C3 的 C1 方向比 D2 的 fingerprint-first 更符合 DSDT。
- **判定**：机器身份 PASS；“board=PCR10N” FAIL；兄弟板 identical UNCERTAIN/L3；`TPL1` 标签 FAIL。

### 3.2 native pin function 与真实板级 net 混淆

**结论：PASS（区分正确）；FAIL（任何把 `SATA_DEVSLP_0` 当 net 的措辞）。**

- `PADCFG0.PMODE=0` → GPIO，不是 native SATA；无 `00:17.0` SATA controller；PCI mass storage 只有 NVMe。`SATA_DEVSLP_0` 只是 Linux `pinctrl-tigerlake.c:289` 的 SoC 默认功能名。B3 §4.1、D2 §4.2、F3 §0 #3/#4 都正确区分。
- 但 D2 的候选表仍把“SATA_DEVSLP_0 残留”列为 #2，理由是“名字证据最强”。这是**名字**，不是 net；它不能解释 SCI/GEN 使能。保留为 L3 可以，但不能当“最可能”。
- `PADCFG1=0x30` 是 `INTSEL=48`/无 pull，不是“pull 设置”；它是 PADCFG1 的复位默认值（F3 §0 #5）。这也不命名 net。
- **判定**：native vs net 的区分 PASS；`SATA_DEVSLP_0` 作为 net 的暗示 FAIL/L3。

### 3.3 不可靠的维修文档 / 不可验证 URL

**结论：B3 的负证据 PASS；D2 的服务手册 L1 标签过强。**

- 官方 G83/HR 规格页（`https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/spec.html`）可访问，确认指纹/触摸/LTE 是**机型可选**，不是本 SKU 实际配置。PASS。
- 官方 BIOS 页面（`https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm`）可访问，确认：
  - 支持列表含 `dynabook G83/HR（A6G9HR******）`，本机 `A6G9HREAD521` 匹配；
  - 8.90 release notes 只提 USB-C 端口扩展/RGB LAN 有线 LAN 启动稳定性、关机功耗；8.60 提稳定性/供电/充电 + SA-00688/00717；
  - **“BIOS 更新后不能回到旧版本”**（日文原文）。
  - 这三条都支持 F2 的“不能声称 8.90 修复”和我的“8.90 不是可试验项”。
- G83 服务手册 `MM_G83_Jp_r01.pdf` 可访问（HTTP 200，6,034,186 B），但它是 **G83 系列**手册，B3 §3.1 明确“未逐型号列出 PCR10N”；D2 §2.6 把“指纹 FFC 从 clickpad 到主板”标为 L1，证据级别过强，最多 L2（系列级），且没有本机丝印/照片。
- Badcaps 的 “specification for upgrade or repair” 页面是自动生成空壳；VinaFix/BiosVip 是 BIOS dump，不是 schematic/boardview。B3 §6 的假命中表 PASS。
- **判定**：URL 可访问性 PASS；文档内容对本机的适用性多为 L2/L3，不是 L1；D2 的 L1 标签应降级。

### 3.4 GPIO 编号 / 地址错误

**结论：核心地址 PASS；三个报告间错误必须修。**

1. **`PADBAR`**：PADBAR 是 community+0x00C，期望低 16 位 `0x700`；`0xA70` 是 `GPCL[14][2]`（GPP_E 组 PADCFG 偏移）。`0xFD6A0AB0` 仍正确。
   - A2 的“PADBAR=0xA70”错；F v2 仍在 `:350,500` 重复；13/H2 已纠正。下次应读 `PADBAR & 0xFFFF == 0x700` + `GPCL[14][2]==0xA70` + `REVID != 0xFFFFFFFF` 三项。
2. **`PADCFG1=0x30`**：`TERM[13:10]=0`（无 pull）；`INTSEL` 的字段解释报告间不完全一致（A2/F3 说 `INTSEL[6:0]=0x30=48`；E3 说 INTSEL/IOSSTATE 是保留位、0x30 是 `GpioTermNone` 的复位默认）。两种解释都同意：**0x30 不是 pull/ownership，是复位默认值**。老脚本的 `term_20k/5k/1k` 标签错；raw 0x30 保存正确。
3. **`PAD_OWN`**：`PAD_OWN=0` 是 host domain，不是 ACPI。ACPI mode 由 `HOSTSW_OWN bit4=0` 证明。D2/F2 的“PAD_OWN=0 → ACPI”是标签错误；A2/B2/H2 正确。
4. **`PAD_OWN` 字段宽度**：A2/B2/H2 说 4 bit/pad（Linux `PADOWN_BITS=4`，pin16 在 0x48）；F3 引 Intel TGL-LP Vol2 §27.4.7 说 2 bit/pad（bits[1:0]，bits[3:2] reserved；pin16 在 0x44）。E4 的 0 不受影响，但 E16 的 PAD_OWN 地址未定。**T1 必须 0x44/0x48 都读**，用相邻已知 ownership 位判 packing；不要只读一个。
5. **GPCL 计数**：18 项声明，13 项有 GPE STS 被扫，5 项 `sts_off=0xFFFF` 被跳过。E3 输出只打印非零组（g0/g7/g11/g14），所以“18 组都采样”是错的。限定结论“在 13 个有 STS 的声明组中只有 E4 `STS&GEN=1`”成立。
6. **0x8C descriptor 计数**：H3 独立解析 DSDT 得 **25 个（13 Io/12 Int）**，与 DSL 的 13 `GpioIo` + 12 `GpioInt` 一致；H2 的 17 不能复现。11 个 SSDT 中 0 个。完整集合的静态 pin 为 `{0x0000, 0xFFFF, 0x0008, 0x008F, 0x008D, 0x0165, 0x0001}`，**无 0x0144/324**。结论“无静态 324”比 H2 更完整；不要引用 17。
7. **`GPCL[14][6]=0x0140`** 是 ACPI GPIO base 320，不是 GPE EN。GPE EN 由 `STS+0x20` 得到（`ISME` 的 `Offset(0x20)`）。A2/E3b-causal 正确；不要把它当 EN。
- **判定**：地址/位域核心 PASS；`PADBAR`/`PADCFG1`/`PAD_OWN` 标签 FAIL；`PAD_OWN` 宽度 UNCERTAIN。

### 3.5 相关 vs 因果；单样本 vs 持续

**结论：352/s 是软件环 PASS；E4→0x6F 因果 UNCERTAIN；持续高 UNCERTAIN；E3 A/B/C 不独立 FAIL；E3b boot 独立性 UNCERTAIN。**

- **E3 A/B/C**：归一化 `label/time` 后 `e3.json` 完全一致；121+121+121 个 samples 不同，但寄存器快照是同一静态状态。所谓“插卡/拔卡/插回三相都只有 g14p4”不是三个独立样本。FAIL。
- **E3b**：`10:21` 的 pad 读与 `10:23` 的 GNVS 读是同一 live session；与 `08:06` 的 E3 是否同一 boot **未知**（无 `boot_id`/`uptime`）。H2 的“另一个 boot”是无证据假设。若同一 boot，E3b 只是重复读；若不同 boot，才是跨 boot 复核。**UNCERTAIN**。
- **352/s**：A 相 352.06/s；B/C 前 10 s 有 183/17/s 过渡，稳态 352.4/352.3/s；`EN=0` 91.2%；周期 2.84 ms；`EN=1/STS=0` 0%。这是软件派发环的强证据。PASS*。
- **374 样本**：3×121 + 11 smoke = 374；`STS disabled` 14 个全部在 B/C 前 5–9 s 过渡，不是稳态占空比。报告应写“A/B/C 稳态窗口 91.5/5.5/0”，或明确 smoke/过渡的纳入。小问题，不改结论。
- **level vs latch**：单次 `RX=1` 只能偏 A；`STS` 是 W1C sticky，模型 A（持续高）与 B（一次性 latch）在 1 Hz 统计上同构。UNCERTAIN。20 Hz RX 采样可区分；10 kHz 不是必需。
- **E4→0x6F**：13 个有 STS 的声明组中只有 E4 `STS&GEN=1`；0x6F 是共享 2-tier master；G3 的 G83/HS 同 pad 清 GEN 后 129→0。这些是强收敛证据，但不是本机同 boot 因果：`MISCCFG`、PCH `0x6F` STS/EN 未读；没有本机清 GEN 后 `gpe6F` 停止的观测。UNCERTAIN/L3。
- **0x6E**：20.9/s 稳定，`sci` 372/s ≈ `gpe6F` 352 + `gpe6E` 21。0x6F/0x6E 分开 PASS；但 0x6E 的 20.9/s 本身未解释，是潜在 confounder，不是 E4 源。
- **0x6F 为什么被使能（H3）**：全表 8 个 `GPRW(GGPE(...),4)` 只涉及 PSWP/PSW2/WLWK/WWKP（group 0x0B/0x0C，不在 `GEI=[2,3,5]`），因此 `GGPE()` 返回共享 0x6F；OSPM 为这些**其它** wake pad 使能 0x6F，E4 只是同一 GPE 上多出来的一个 OR 源。这解决了“没有 E4 引用、0x6F 却是使能的”表面矛盾，也说明 **0x6F 的使能不是 E4 专属**。C 屏蔽 0x6F 会连同这些其它 wake pad 一起屏蔽；B1 恢复 `_L6F`/`_PRW` 会重新使能它们，正是 #20/#16–#19 的混淆来源。
- **判定**：相关/因果分层 PASS；E3 独立性 FAIL；E3b boot 独立性 UNCERTAIN；持续高 UNCERTAIN。

### 3.6 “没有证据”被当成“证明不存在”

**结论：多次 FAIL；报告在文字上大多承认，但结论表仍有升级。**

- “无 ACPI 引用 ⇒ 无运行时消费者”：FAIL。C2 自己列了 5 类缺口（SANV、SMM/EC 直接 MMIO、OS driver、dynamic AML、未捕获 SSDT）；Linux raw GPIO request 可通过 `PAD_OWN=0`；macOS VoodooGPIO 是否 claim pin 324 未查。正确表述是“捕获的 ACPI 表中无 g14p4 引用”，不是“无消费者”。
- “无公开 schematic ⇒ 无板级网络/无设备”：FAIL。B3 §0 #1/#2 明确“没找到 = L1 检索结果；‘不存在’只能算 L3”。正确。
- “GNVS 0 hit ⇒ E4 无设备”：报告大多承认 GNVS 不是 presence 表；但 D2 的候选排序仍把“指纹辅助”排 #1，理由是“拓扑最自然”。这是 L3 猜测，不是证据。C3 的 C1（触摸面板 detect）有 `TPNLDT-P3N` 连接器信号名，反而更有命名证据；两者都仍是 L3。
- “没有驱动能认领”：FAIL。Linux `intel_gpio_request_enable()` 只查 `PAD_OWN`；`PAD_OWN=0` 允许 raw GPIO request，只有 `intel_gpio_irq_type()` 因 ACPI mode 拒绝 IRQ。正确表述是“mainline Linux 不会把它当 IRQ；普通 GPIO request 可以；未观测到 consumer”。
- **运行时检查的编号陷阱（H3）**：ACPI pin 324 = Linux pinctrl pin 230 = gpiochip line offset 324。`pinmux-pins` 用 **230**，`gpioinfo` 用 **324**；在 `pinmux-pins` 里搜 324 是 false negative。`UNCLAIMED`/`unused` 只证明“采样时没有 Linux pinctrl/gpiolib consumer”，不能证明没有 ACPI/SMM/EC/固件消费者（`HOSTSW_OWN=0` 的 ACPI pad 在 Linux 视图里仍可 UNCLAIMED）。
- **`_DSM`（H3）**：DSDT 136 个/SSDT 19 个 `_DSM`；8 个 `TPD0/TPL1._DSM` 通过 `TP7D()` 返回 `SBFB+SBFG`，其中 `SBFG` 是 GpioInt，但 pin 是 `GNUM(GPDI)=20` 或 `GNUM(GPLI)=337`，**不是 E4**。`_AEI` 文本/AML 均 0。C2 的“没有任何 `_DSM` 返回 GPIO 资源”是错的，但“没有 E4”仍成立。
- **Windows（D3）**：没有找到公开的 G83/HR Windows 包/INF/ACPI ID 声明、请求或消费 GPIO 324/GPP_E_4；Intel Serial IO 是控制器驱动，拥有 64 KB MMIO 窗口不等于消费该 pin；GPE 0x6F 的 handler 是 OEM AML，不是 Windows 驱动。L2 仅限“公开包/INF 层”；运行时/未文档化内核驱动仍是 L3。
- “E16 不是当前源”：PASS（当前 `STS=0`）；“E16 不会成为源”：FAIL（`GEN=1`、ACPI-owned、无 handler；一旦断言就是第二源）。
- **判定**：文字层面多数 PASS；结论表/候选排序有 FAIL 级升级。

### 3.7 BIOS 逆向解释

**结论：F2 的“不能声称 8.90 修复”PASS；RVP 表匹配 PASS；G3 的 sibling 8.90 证据强化“8.90 不是修复”。**

- F2 对 8.60/8.90 updater 只做 PE 静态解析，未执行；CAB 熵 8.0、无 `MSCF/_FVH/DSDT/SSDT/MZ`；没有 8.90 ACPI/SPI dump。PASS。
- RVP 表（msg27601）确有 `GPP_E3 FPS_INT`、`GPP_C23 WIFI_WAKE_N`、`GPP_F5 X4 wake`、`GPP_F4 X1 wake`、`GPP_B4 SATA_DIRECT_PWREN`；**无 GPP_E4**。F2 的“pin 编号匹配、不是完整 pad 属性复制”L2 成立。PASS。
- “GNVS/GPIO 表未按 SKU 裁剪”是 L2/L3 推断：`FPTT=0` 但 `GFPI=E3`、`TPLT=0` 但 `GPLI=E17`、`SDS9=1` 但 `GBTK=B4`、无 WWAN 但 `WBBR=C10`；但 `GFPS=0` 说明是**部分**裁剪。报告应写“部分保留、部分清零”，不是“完全不裁剪”。PASS*。
- **E3 的机制补充（L2）**：EDK2 `GpioSetPadConfig()` 对 `GpioIntSci` 表项先写 `PADCFG0/1`、`HOSTSW_OWN`，再写 `GPI_GPE_EN`；`PADCFG0=0x80102` + `GEN bit4=1` 正是该表项的标准输出。这支持“同一 GPIO 表项同时配置 SCI 和 GEN”，不是随机/未初始化值；但它不命名 net，也不证明该表项是“忘了裁剪”。
- **8.90 不是修复**：G3 的 G83/HS（A010D/0001，**BIOS 8.90**）仍有 GPP_E4 storm，需清 GEN；kdjsf049 的 G83/HU **BIOS 8.60** 也有 ~300/s。这 falsify “升 8.90 就好”。官方页面还明写**不可降级**。因此 8.90 更新是**单向、无证据、不是实验**。NO-GO。
- **判定**：F2 的谨慎 PASS；8.90 修复假设 UNCERTAIN/低期望；8.90 作为实验 NO-GO。

### 3.8 B1 / 修复副作用与缺失回滚

**结论：地址/bit PASS；安全性 FAIL/NO-GO。G3 部分关闭“GEN 可写”，但没关闭本机/macOS/S3/E16/rollback。**

- **E16**：`GEN=0x10010` bit16=1、`STS=0x14` bit16=0、`HOSTSW_OWN=0x2080` bit16=0。E16 = Linux pin 242 = `ISH_GP_7`。B1a 保留 bit16，只清 E4；若 E16 以后断言，`_L6F` 只清 E4，E16 仍会驱动 0x6F。B1b 清 bit16 会丢 E16 wake；B1c 需 E16 owner；B1d 保持 C。**E16 未定性前 B1a 不应部署。**
- **GEN 写语义/锁/RW1C**：本机未测。G3 的 G83/HS 8.90 Linux 实测 bit4 可写、读回、只影响 bit4、可恢复（129.29→0→130.55/s）。这是强外部证据，但**不是本机 8.60/macOS**；`PADCFGLOCK/TX`、`REVID` 未读；RW1C 风险未排除。
- **S3/重启**：未测。G3 的 A1 是 awake-only；sleep 用单独 mask，不是永久 GEN0。B1 若永久清 GEN，S3 后固件可能重写；无 `_WAK` hook。**未关闭。**
- **macOS 解释器**：所有 auto-enable/dispatch 证据是 Linux ACPICA；G3 明确“无公开 macOS GEN0 案例”；A5 的 macOS 方案是 `_PRW` 抑制，不是 GEN0。B1 的 wrapper 是否执行、0x6F 是否 auto-enable **L3**。
- **失败回滚**：若 GEN0 写失败/锁/值不符，wrapper 3 次后停止，但 `_L6F` 仍在、0x6F 仍使能；风暴继续。用户必须删 SSDT/重启。**失败的 B1 比 C 更糟**（C 无 handler，0x6F 不派发）。
- **#20**：`GGPE 0x6F→0x69` 在 `_PRW` 改名后是死代码；B1 若恢复 OEM `_PRW`，#20 会把 GPE 号改成 0x69，污染测试。G2 §3.5 正确。
- **旧 `GEN0(PSW2)`**：`PSW2=GPP_F_4`，STS/GEN=0 → GEN0 无效；但 DSL 同时定义 `_L6F`。若 macOS 因 `_L6F` 存在而 auto-enable 0x6F，安装它是**回归**，不是 no-op。**不要安装。**
- **备份**：`Backups/stable-hardmask-20261127-1938/` 只有 `OC/`，无 `EFI/BOOT`；无 USB test ESP/回滚演练。对 config-only 变更，OC 备份够恢复配置；对 boot 失败，不够。**FAIL。**
- **判定**：地址/bit PASS；安全/回滚 FAIL；B1 写（含 T4a no-op）NO-GO。

### 3.9 实验成本/收益与不必要的重启

**结论：E3b-2 不是默认下一步；Stage 0/1 零成本证据优先；一次合并只读 boot 条件 GO；6 phase/10 kHz 是过度设计。**

- **脚本覆盖缺口**：`e3b2_readonly_probe.py` `e9271d38…` grep：`MISCCFG`/`PADCFGLOCK`/`REVID`/`PADBAR`/`GPI_IS`/`GPI_IE`/`dev/port`/`0x8C`/`SANV` 全 0。14 计划却声称覆盖。**“跑 E3b-2 = 关闭 T1”是错的。** 它只覆盖 GPP_E 25-pad sweep、GPE dword0、method comparison、pinctrl/debugfs/IRQ/dmesg/gpioinfo、20 Hz 采样。
- **E3b-2 能回答**：E16 PADCFG/ownership、runtime consumer、level/latch、method、GPP_E sweep。**不能回答**：MISCCFG/PCH 0x6F、全组第二源、SANV/dynamic ACPI、物理网络、B1 因果。
- **成本**：一次 Linux boot + 15–20 min 用户时间；只读；SIGBUS/dmesg 挂起是主要运行时风险。若 C 可接受且用户不要 B1，这次 boot 的信息不改变决策。**条件 GO，不是默认 GO。**
- **Stage 0 零成本**：用户访谈（C 是否造成实际损失、是否需要 SD/RP/WiFi wake、clickpad 是否有指纹 sensor、SIM/LTE、手动 `/dev/mem` 命令）+ macOS `ioreg`/`pmset`/`log`。这些直接决定“是否值得 B1”。**GO。**
- **Stage 1 公开**：C3/D3/E3/F3/G3/H3 的 sibling ACPI/Windows driver/BIOS strings/public cases。零硬件风险；可能命名 net 或找到 consumer。**GO。**
- **不必要的重启**：6 个 phase 逐项重跑、10 kHz 新工具、S3/reboot 持久性测试（在 B1 其他门未过前）都是过度设计。一次合并 baseline + 可选 4×10 s 交互即可。**NO-GO。**
- **8.90 更新**：不可降级 + 无证据 + sibling 8.90 仍受影响 → **NO-GO**。
- **拆机/万用表**：能命名 net，但需拆机/保修风险/板级技能；最后手段，不是下一 route。**NO-GO now。**
- **判定**：成本/收益分析 PASS（I3 的方向正确）；“默认 E3b-2” FAIL；10 kHz/6 phase/8.90/拆机 NO-GO。

---

## 4. 新发现与报告间不一致（按严重度）

### 4.1 `TPL1` 是触摸面板，不是 TrackPoint（高）

- `TPL1` 设备：`DSDT.dsl:63686`；`_HID` 由 `TPLT` 选择 `ATML3432`（63730）、`ELAN2097`（63750）、`NTRG0001`（63759）、`WCOM5113`（63777）；`_CRS` 有 `GpioInt` 用 `GNUM(GPLI)`（63721）；`_STA` 用 `TPLT`（63845）。
- 这些是触摸控制器 HID，不是 TrackPoint。`GPLI=E17`/`GPLR=E6` 是触摸面板 IRQ/reset，不是 TrackPoint。
- D2 §5.5 的“TrackPoint IRQ/reset L4”标签错；D2 §5.13 的“本机 DSDT/SSDT 没有触摸设备”错。C3 §5.1 C1 的“触摸屏 IRQ=E17、reset=E6”正确。
- 影响：E4 不是触摸面板 IRQ/reset（E17/E6）仍成立；但触摸面板 **detect** 是 L3 候选（C3 C1），不能因“没有触摸设备”排除。D2 的 fingerprint-first 排序被削弱；C3 的 touch-detect-first 更有 DSDT/连接器证据，但仍无 E4 连通性。
- 报告间：PHASE3-REPORT 13:58 版已把 `TPL1` 改为“触摸面板 IRQ/reset（不是 TrackPoint）”（§197/§230-231），这点已与 DSDT 一致；D2 §5.5/§5.13 仍是旧标签，需要单独修。`GPLR` 在 `SSDT-5.dsl:2646,2659` 的 `PON/POFF` 中被用作 `SGOV` 输出，进一步支持它是触摸面板的 power/reset，不是 TrackPoint。

### 4.2 `PCR10N` 字段对调（高；brief 已修，D2 未修）

- `PCR10N` = Type 1 SKU/VCCI 平台 Part No；`A6G9HREAD521` = Type 1 Version/销售型番；`A010D/0001` = Type 2 Baseboard Product；`FCRYSY*` = PCB 家族。
- A3 §0 #3/#4 明确“brief 的 board string PCR10N; SKU A6G9HREAD521 把两个字段对调”。PHASE3-BRIEF 已于 13:48 修正；D2 仍写“board PCR10N”；E3 报告头部仍写“board string PCR10N, SKU A6G9HREAD521”（E3 的字段对调未修，D3 已正确）。
- 影响：boardview/FRU 检索、兄弟板匹配、parts list 查询的 key 都应以 `A010D/0001`/`FCRYSY*` 为主，`PCR10N` 只是平台/SKU。

### 4.3 18 → 13/5 GPCL 组（中）

- `GPCL` 18 项；`gpe_e3_probe.py:489-490` 跳过 `comm==0xFFFF or sts_off==0xFFFF or pad_count==0`。实际扫 13 项，跳过 5 项（g4/g13/g15/g16/g17）。
- 13/H2 的“18 个 GPCL 组”不准确。限定结论仍成立；应写“18 声明，13 有 GPE STS 被扫，5 无 STS 跳过”。
- 影响：如果 `MISCCFG` 把某个被跳过组路由到 0x6F，扫描看不到；T1 应读 `MISCCFG`，不要只重复 E3。

### 4.4 `PADBAR` 错误仍在 F v2（中）

- F v2 `:350` 说“PADBAR 0xA70 未在运行时验证”；`:500` 说“运行时 PADBAR 确实等于 0xA70”。这是 A2 的错误，H2/13 已纠正为 `0x700`。
- 影响：F v2 的“PADBAR 变了，PADCFG 解码全错”警告方向不对；正确检查是 `PADBAR & 0xFFFF == 0x700` + `GPCL[14][2]==0xA70` + `REVID != 0xFFFFFFFF`。下次 run 的 handoff 应改。

### 4.5 E3b 不是已证的“另一个 boot”（中）

- raw/脚本没有 `boot_id`/`uptime`；E3 08:06、E3b 10:21 的时间差不能证明 reboot。`t3-full-stdout.log` 实际是 10:23 的 GNVS run，不是 T3。
- 影响：E3b 的“重复确认”最多是同一 boot 的重复读，或未证的第二 boot。T1 必须记录 `boot_id`/`uptime`；否则“跨 boot 持久”是 L3。

### 4.6 E3b-2 脚本与 14 计划不一致（高）

- `e3b2_readonly_probe.py` 不含 `MISCCFG`/`PADCFGLOCK`/`REVID`/`PADBAR`/`GPI_IS`/`GPI_IE`/`/dev/port`/`0x8C`/`SANV`；14 计划 `§2` 却把这些列为脚本内容。
- 影响：F v2 的 YES 是**安全**结论，不是**覆盖**结论。Stage 2 要么扩展脚本并重新审计（F v3），要么加只读 `devmem` 控制读；不要声称“一次 run 关闭 T1”。

### 4.7 旧 `GEN0(PSW2)` 是回归风险，不只是 no-op（中）

- `SSDT-G83-GEN0.dsl:98-126` 定义 `_L6F`，最后 `\_SB.GEN0(\PSW2)`；`PSW2=GPP_F_4`，STS/GEN=0，所以 GEN0 无效。
- 但 `_L6F` 的存在可能让 macOS auto-enable 0x6F（B1 的前提）；若成立，安装旧 SSDT 会**重新引入风暴**，而 GEN0 不修。13 §8.4 只说“no-op，do not install”，应加“它会重新安装 `_L6F`，是回归风险”。
- 影响：任何“试试旧 SSDT”的想法都必须禁止；它不是无害的。

### 4.8 macOS `Last wake source` 含 0x6F，但 halt-armed 不含（高，C 代价）

- `phase3/sources/macos-gpe-runtime.txt`：
  - `"Last wake source" = "GPE 0x6e (EC), GPE 0x6f"`
  - `"Wake GPEs armed during halt" = "GPE 0x69, GPE 0x6d, GPE 0x6e (EC)"`
  - `"EC wake" = "... EC GPE 0x6e (EC), enable at I/O 0x187d bit 6"`
- 这是矛盾：如果 0x6F 是 last wake source，它应在某个 wake 时被 enable；但 halt-armed 集合没有 0x6F。可能是旧 boot/config 的残留，也可能是 C 之前的事件。**未证明 C 代价为零。**
- 影响：I3/PHASE3-REPORT 的“C 代价可能为零”应降为 L3；先问用户“C 后有没有 wake 失效”，再做受控 sleep/wake（S3，需单独授权）。不要用“config 已改名 `_PRW`”直接推出“零代价”。

### 4.9 `PAD_OWN` 字段宽度冲突（中）

- A2/B2/H2：4 bit/pad（Linux `PADOWN_BITS=4`，pin16 在 0x48）。
- F3：Intel TGL-LP Vol2 §27.4.7 说 2 bit/pad（bits[1:0]，bits[3:2] reserved；pin16 在 0x44）。
- E4 的 `PAD_OWN=0` 在两种 packing 下都是 host；但 E16 的 PAD_OWN 地址/值未定。
- 影响：T1 读 E16 时必须 0x44/0x48 都读，并用相邻 pin 的已知 ownership 判断哪个 packing 正确；不要只读一个地址。

### 4.10 `0x8C` 17 vs 25：H2 计数不完整（中）

- DSDT 有 12 `GpioInt` + 13 `GpioIo` = 25 个模板；H3 独立解析 AML 得 **25 个（13 Io/12 Int）**，与 DSL 完全一致；11 个 SSDT 中 0 个。H2 的“17（11 Int/6 Io）”不能复现。
- 25 个静态 pin 集合为 `{0x0000, 0xFFFF, 0x0008, 0x008F, 0x008D, 0x0165, 0x0001}`，**无 0x0144/324**。H3 还枚举了 18 `GNUM`、30 `PINR`、30 `GPPI`、6 `AGPN`，全部输入来自 7 个 GNVS 字段/30 个 PINR 对/F* 对，无 E4。
- 影响：brief/13 的“17 descriptors”应改成 H3 的 25；结论“无静态 324”不变且更强。不要用 17 作为“完整覆盖”的证据。

### 4.11 B1 wrapper 应调用 `XL6F`，而不是复刻 OEM 链（设计建议）

- 当前 config #21 把 OEM `_L6F` 改名为 `XL6F`（config.plist:937-963）。G2 §4.1 的 B1 wrapper 选择“复刻 AL6F + P0L6..P3L6”；更安全的是 `If (CondRefOf(\_GPE.XL6F)) { XL6F() }; GEN0(...)`，直接保留 OEM 行为，避免 BIOS 更新/分支遗漏导致的行为漂移。
- 这不是当前 NO-GO 的理由，但是未来 B1 设计应修的缺陷。

---

## 5. 反证实验（F1–F10）

> 以下实验均未执行。F1–F6 是只读；F7 是用户级/日志；F8 是公开数据；F9/F10 需单独授权（写/挂起）。
> 任何 `devmem <addr> <width> <value>`、`dd of=/dev/mem`、`setpci ...=` 都是写，立即停止。

### F1 — 同 boot 的 pad + 速率 + 身份（最高优先级，只读）

**目的**：把“E4 状态”和“352/s”从跨 boot 相关变成同 boot 观测；证明/否证 E3b 是另一 boot。

**步骤**（一次 Linux boot）：
1. `cat /proc/sys/kernel/random/boot_id`、`cat /proc/uptime`、`date -u`、`cat /proc/cmdline`。
2. DSDT SHA256 必须 `b97a49fa…b44c`；`iomem=relaxed`；INT34C5 覆盖 `0xFD6A0000–0xFD6AFFFF`。
3. 读六地址：`0xFD6A0AB0/AB4/014C/016C/00BC/0040`；读 `gpe6F/gpe6E/sci` 60 s。
4. 记录 `REVID @0xFD6A0000`、`PADBAR @0xFD6A000C`（低16位 `0x700`）。

**通过**：同一 boot 内 `PADCFG0=0x80102`、`STS bit4=1`、`GEN bit4=1`，`gpe6F` 稳态 ~352/s；
`REVID != 0xFFFFFFFF`；`PADBAR & 0xFFFF == 0x700`。
**否证**：任一不匹配 → 地址/状态不可信；`gpe6F` 不随 E4 状态 → 因果链断。
**风险**：只读；SIGBUS on bad address。**回滚**：无。

### F2 — E16 定性（只读）

**目的**：决定 B1a/B1b/B1c/B1d；E16 是活功能/wake 还是同型孤儿。

**步骤**：读 E16（pin16）`PADCFG0/1`、`HOSTSW_OWN bit16`、`PAD_OWN @0x44 和 @0x48`、`STS/GEN bit16`；
10 s 20 Hz 采样；查 `pinmux-pins` pin 242。

**通过（孤儿）**：GPIO input/no SCI/`STS=0`/`GEN=1`；pinmux `UNCLAIMED`/ACPI；PAD_OWN host。
**否证**：native ISH/SCI/活 wake/GPIO IRQ → B1a/B1b 不能做；保持 C 或设计 handler。
**风险**：只读。**回滚**：无。

### F3 — `MISCCFG` + PCH GPE0 0x6F + 锁（只读）

**目的**：验证 group14→0x6F 的硬件路由，补 E3/E3b 最大缺口。

**步骤**：
1. `MISCCFG @0xFD6A0010`；解析 bits 11:8/15:12/19:16；期望 `2/3/5`（或 F3 的复位 `2/3/4`，只要不含 0xC）。
2. `0x186D`/`0x187D` 读 byte（`/dev/port` O_RDONLY，若审计通过）；记录 bit7。
3. 同 10 s 读 `GPI_GPE_STS/EN` g14 d0 + `gpe6F` 计数。
4. `REVID`/`PADBAR`/`PADCFGLOCK @0x98`/`PADCFGLOCKTX @0x9C`/`GPI_IS @0x10C`/`GPI_IE @0x12C`。

**通过**：`MISCCFG` 不含 0xC；PCH `0x186D bit7=1` 与 GPIO `STS&GEN bit4=1` 同步；`PADCFGLOCK bit4=0`（或记录）。
**否证**：`MISCCFG` 含 0xC → E4 direct-routed，0x6F 因果链需重做，停 B1；
PCH `0x6F STS=0` 而 GPIO `STS&GEN=1` → OR/路由不成立；
PCH `0x6F STS=1` 但 GPIO 无候选 → 另一个 0x6F 源，B1 不足。
**风险**：`/dev/port` 是新路径；先做一行审计；只读。**回滚**：无。

### F4 — level vs latch（只读，20 Hz）

**目的**：区分持续高、一次性 latch、floating/脉冲。

**步骤**：20 Hz × 30 s 读 `PADCFG0.RX bit1`、`STS bit4`、`GEN bit4`、`gpe6F`；再 30 s 静置。
**通过（持续高）**：RX=1 ≥99%；STS=1；`gpe6F` ~352/s → GEN0 必要。
**否证**：RX 多数 0 而 STS=1 → latch；CAGS-only 可能够。
RX 随机翻转 → floating；根修是 pad pull/BIOS，GEN0 只抑制。
RX 仅某 phase 变 → 活设备；B1 可能丢 wake，需 handler。
**注意**：20 Hz 足够区分 a/b/c；10 kHz 只在 20 Hz 自相矛盾时做。**风险**：只读。**回滚**：无。

### F5 — runtime consumer（只读）

**目的**：找 driver/IRQ/ACPI consumer；验证“orphan”是否成立。

**步骤**：`pinctrl` 的 `pins`/`pinmux-pins`/`pinconf-pins`（**pinmux 搜 230**）、`/sys/kernel/debug/gpio`（**line 324**）、`/proc/interrupts`、过滤 `dmesg`、`gpioinfo`（**搜 324**）；检查 `HOSTSW_OWN bit4=1`。不要用 324 搜 `pinmux-pins`（false negative），也不要用 230 搜 `gpioinfo`。
**通过（orphan）**：pinmux `UNCLAIMED`/ACPI；无 IRQ；无 driver；HOSTSW bit4=0。
**否证**：任一 driver claim pin 324、`HOSTSW_OWN bit4=1`、GPIO IRQ 在用 → B1 可能破坏活设备；停。
**风险**：只读；不要 `gpioset`/request 线。**回滚**：无。

### F6 — 正确的 0x8C parser + runtime `GNUM/PINR/SANV`（只读）

**目的**：关闭“无 ACPI 消费者”的缺口；修正 C2 的 tag 错误。

**步骤**：
1. 用 tag `0x8C`、ConnectionType@+4（0=Int/1=Io）、pin table offset@+14 解析 DSDT/SSDT；搜索 pin 324/`0x0E0004`。H3 已做：DSDT 25 个（13 Io/12 Int），11 SSDT 0，静态 pin 无 324；T1 只需复算/确认。
2. 读 SANV `CPRT/HGMD/SGGP/P1GP/P2GP/P3GP/P0WK..P3WK`（当前 boot）；这是 H3 之后唯一未关闭的 ACPI 数据面缺口。
3. 列 `/sys/firmware/acpi/tables/dynamic/` 并 hash；检查 OpenCore ACPI Add/Patch 的运行时表集合。
4. 搜 `_AEI`、`Return(0x6F)`、`0x090E0004`、`CreateWordField` 的数据流；H3 已枚举 18 `GNUM`/30 `PINR`/30 `GPPI`/6 `AGPN`，无 E4。

**通过**：无静态/运行时 324；SANV `P0WK..P3WK=0`；无 dynamic consumer。
**否证**：任何表/overlay/SANV 出现 E4 → orphan 假；B1 不安全。
**风险**：只读。**回滚**：无。

### F7 — C 的实际代价（零成本 + 受控 wake）

**目的**：回答“C 是否造成任何实际损失”；解决 macOS `Last wake source` 的 0x6F 矛盾。

**步骤（零成本）**：用户访谈：
1. C 之后有没有 SD/RP/WiFi/蓝牙 wake 失效？
2. 是否需要 SD 读卡器/RP03/04/05 wake？
3. clickpad 是否有指纹 sensor？SIM/LTE/WWAN？
4. 手动 `/dev/mem` 打印 `0xFFFFFFFF` 的确切命令/时间？
5. 有没有 Windows install/original driver 可离线查？

**步骤（受控，需单独授权）**：一次 sleep/wake，记录 `pmset -g log` 的 wake reason、`gpe6F`/`gpe6E` 计数、E4 状态；对比 C 前后。
**通过**：无 wake 损失 → C 代价 ~0；B1 收益低。
**否证**：任一 wake 失效 → C 代价真实；B1/D 有明确收益，但仍需 E16/S3/macOS 门。
**风险**：sleep 可能失败/数据丢失；需人工在场。**回滚**：强制断电/重启；C 基线。

### F8 — 同 baseboard sibling 的 ACPI 对比（公开，零硬件）

**目的**：把“G83/HS 同板族”从 L3 升到 L2/L3；找 E4 的配置差异。

**步骤**：找 G83/HS、HU、HV、X30L-J 的 DSDT/SSDT/BIOS dump（公开/用户提供），比较：
1. DSDT/FACP OEM Table ID、BIOS 版本、`GPCL[14]`、`PADCFG0`/`STS`/`GEN`；
2. `_L6F`/`AL6F`、GNVS `GFPS/GFPI/GPLI/GPLR/TPLT/FPTT`；
3. E4 是否随触摸/指纹/LTE 配置变化。
**通过**：同 baseboard 同 BIOS 分支、E4 配置相同 → 支持“generic table”；触摸机 E4 低 → 支持 C1。
**否证**：不同配置 E4 相同且都 storm → “选件 detect”弱；E4 随配置变 → 强候选。
**风险**：零硬件；不要买/绕过付费。**回滚**：无。

### F9 — B1 控制 cell（需单独授权；仅在 F1–F8 都过后）

**目的**：证明 macOS 上 `_L6F` wrapper 会被执行、0x6F 会被 auto-enable；区分“wrapper 无效”与“GEN0 无效”。

**步骤**：USB test ESP；恢复 OEM `_PRW`；禁用 #20；保留 #21；安装 wrapper **不带 GEN0**；观察 `gpe6F`。
**通过**：风暴复现 → macOS 解释器路径成立；再加 GEN0 才是有效测试。
**否证**：风暴不复现 → macOS 不 auto-enable 0x6F；B1 的“wrapper 会被执行”前提假，停。
**风险**：可能重新引入风暴；必须 USB test ESP/回滚。**回滚**：拔 USB/恢复内部 ESP/C。

### F10 — 写语义 / 完整 B1（需单独授权；不是下一 route）

**目的**：证明 GEN RW/未锁/RW1C；清 bit4 停风暴；E16 不炸。

**步骤**：F9 通过后，T4a no-op RMW `0x10010` 读回；T4b 清 bit4 读回 `0x10000`；观察 `gpe6F`/E16。
**通过**：读回 `0x10010`→`0x10000`；`gpe6F` 下降；E16 不变。
**否证**：读回变化/锁/风暴不停 → 停；恢复。
**风险**：硬件写；锁/RW1C/wake 丢失/E16 风暴。**回滚**：重启让 BIOS 恢复；删 SSDT；恢复完整 ESP。

### F11 — 板级连通性（最后手段；需拆机授权）

**目的**：命名 E4 net；验证 `TPNLDT-P3N`/指纹 FFC/`SCRMDL`/M.2 DEVSLP。
**步骤**：断电拆底盖；万用表测 E4 测试点到候选连接器；读丝印 `FCRYSY?`/`A010D`。
**通过**：E4↔某具名信号连通 → net 命名；否则 NC/strap。
**风险**：保修/静电/装配；不是只读软件。**回滚**：复原；无软件状态改变。

---

## 6. GO / NO-GO（下一路线）

### 6.1 我的判定

| 路线 | 判定 | 条件/理由 |
|---|---|---|
| **Stage 0：用户访谈 + 目视 + macOS 日志** | **GO（现在）** | 零成本；直接决定 C 是否够、是否需要 B1；解决 0x6F wake 矛盾 |
| **Stage 1：C3/D3/E3/F3/G3/H3 公开数据** | **GO（现在，与 Stage 0 并行）** | 零硬件；可能命名 net/找 consumer；B3 已证明无公开 boardview，但 sibling ACPI/Windows driver/BIOS strings 仍有价值 |
| **Stage 2：一次合并只读 Linux boot（F1–F6）** | **条件 GO** | 仅当 Stage 0/1 后用户仍要 B1/精准修复，且 E16/consumer/level 未决；一次 boot，15–20 min；脚本 + 只读 `devmem` 控制；记录 `boot_id`；不跑 6 phase；不 10 kHz |
| **Stage 3：S3/写语义/B1** | **NO-GO（现在）** | E16/S3/macOS/rollback/#20/wake 未关闭；G3 只部分关闭“GEN 可写”；需单独授权、完整 ESP/USB test、回滚演练 |
| **BIOS 8.90 更新** | **NO-GO** | 官方不可降级；release notes 无 GPIO/GPE；sibling 8.90 仍受影响；不是实验 |
| **旧 `GEN0(PSW2)` SSDT** | **NO-GO（永不安装）** | GEN0 无效；定义 `_L6F`，可能重新引入风暴；回归风险 |
| **拆机/万用表/board rework** | **NO-GO（现在）** | 保修/装配/板级技能；最后手段；先做 Stage 0/1 |
| **10 kHz 新工具 / 6 phase 重跑** | **NO-GO** | 20 Hz 足够；一次 baseline + 可选 4×10 s 交互足够 |

### 6.2 为什么不是“GO B1”（即使 G3 有 sibling 成功案例）

G3 的 G83/HS 8.90 Linux 案例确实证明：
- 同 pad、同 `STS=0x14`/`GEN=0x10010`/`PADCFG0` 掩码；
- 清 GEN bit4 后 `gpe6F` 129.29→0，恢复→130.55；`C3_ACPI` 0.23→50.47%。
这是 **B1 机制在 sibling 上有效** 的强 L2 证据，部分关闭“GEN 不可写”的风险。

但它**不**证明：
1. 本机 8.60 的 GEN 写语义/锁相同（虽概率高）；
2. macOS AppleACPIPlatform 会执行 wrapper/auto-enable 0x6F（G3 明确无 macOS GEN0 案例；A5 用 `_PRW` 抑制）；
3. E16（同 `GEN=0x10010` bit16=1）不会在未来风暴（G3 未测 E16）；
4. S3/reboot 后 GEN 不被固件重写（G3 是 awake-only + sleep mask，不是永久 GEN0）；
5. 失败回滚（G3 有读回/restore，不是锁/失败模式证明）；
6. #20/`_PRW` 混淆（G3 未涉及本机 config）；
7. 本机板级 net/wake（G3 的 G83/HS 也未命名）。

因此：**G3 把“B1 机制不成立”的风险降低，但没有把“本机现在可安全写”的门打开。** 当前 B1 写仍 NO-GO；G3 支持的是“如果用户要精准修复，未来可在本机做一次受控 GEN0 验证（F9/F10），但需单独授权和上述门”。

### 6.3 进入 B1 授权请求的最低门（全部满足，缺一不可）

1. **F1 PASS**：同 boot 六值 + `REVID`/`PADBAR` 正常；`gpe6F` 与 E4 同步。
2. **F2 PASS**：E16 定性为“非活 wake/非 native”；或明确选择 B1b/B1c 并接受代价。
3. **F3 PASS**：`MISCCFG` 不含 0xC；PCH `0x6F STS/EN` 与 GPIO `STS&GEN` 同步；`PADCFGLOCK` 记录。
4. **F4 PASS**：持续高（或 latch/floating 的明确模型）；决定 GEN0 vs CAGS-only。
5. **F5 PASS**：无 driver/IRQ consumer；HOSTSW bit4=0。
6. **F6 PASS**：无 ACPI/dynamic/SANV consumer；正确 0x8C parser 无 324。
7. **F7 PASS**：用户明确接受 wake 损失，或证明无 wake 损失；macOS 0x6F 矛盾解决。
8. **F9 PASS**：macOS wrapper-without-GEN0 能复现风暴；`_L6F` 被执行；0x6F auto-enable 成立。
9. **F10**：GEN RW/未锁/非 RW1C；bit4 清、bit16 留；`gpe6F` 下降。
10. **备份/回滚**：完整 ESP（含 `EFI/BOOT`）+ USB test ESP + 回滚演练；用户书面授权。
11. **E16 取舍书面化**：B1a/B1b/B1c/B1d；未定不装。
12. **S3**：若永久 GEN0，需 `_WAK`/`_INI` 重清或证明固件不重写；否则保持 C。

**注意**：F10 是写；F9 是“装 wrapper 不带 GEN0”，仍是 ACPI 变更+重启。它们不是“只读 Stage 2”。Stage 2 只做 F1–F6。

### 6.4 什么会改变我的结论

- **会让我把 E4→0x6F 升到 L2**：F1 + F3 在同一 boot 显示 `MISCCFG` 不含 0xC、PCH `0x6F STS` 与 GPIO `STS&GEN bit4` 同步，且 `gpe6F` 只随该位变化。
- **会让我把板级网络从 L3 升到 L2**：F8 的触摸机/非触摸机 E4 差异，或 F11 的 E4↔`TPNLDT` 连通性。
- **会让我把 B1 从 NO-GO 改为“可请求授权”**：6.3 的 1–12 全部满足；缺一不可。
- **会让我把 C 判为“零代价”**：F7 用户确认无 wake 损失 + 受控 wake 无 0x6F 依赖；仅 config 改名不够。
- **会让我把 8.90 重新考虑**：出现 8.90 的 G83/HR DSDT/SSDT dump，显示 `GPCL[14]`/`GEN`/`_L6F` 改变；仅 release notes 不够。

---

## 7. 残余未知（不假装关闭）

| # | 未知 | 级别 | 影响 | 最低成本反证 |
|---:|---|---|---|---|
| U1 | 板级 net 名 | L3 | 根因/根修 | F8/F11 |
| U2 | E16 用途/是否活 wake | L3 | B1a 安全 | F2 |
| U3 | 运行时 consumer（Linux/macOS/SMM/EC） | L3 | B1 安全 | F5/F6 |
| U4 | 持续高 vs latch vs floating | L3 | CAGS vs GEN0 | F4 |
| U5 | E4 是否 0x6F 当前源 | L3 | B1 精准性 | F1/F3/F10 |
| U6 | GEN 写语义/锁/RW1C（本机） | L3 | B1 可行性 | F10（需授权） |
| U7 | macOS auto-enable/执行 `_L6F` | L3 | B1 可部署性 | F9（需授权） |
| U8 | S3 后 GEN 是否被重写 | L3 | B1 持久性 | F7/F10（需授权） |
| U9 | C 的实际代价 | L3 | 是否值得 B1 | F7 |
| U10 | 手动 `0xFFFFFFFF` 成因 | L3 | 写前信任 | F1 + 用户命令取证 |
| U11 | `PAD_OWN` 2 vs 4 bit/pad | L3 | E16 地址 | F2 读 0x44/0x48 |
| U12 | 0x6E 的 20.9/s 是什么 | L3 | confounder | F1 同 boot 采样 |

---

## 8. 引用

### 8.1 本地

| 文件/位置 | 用途 |
|---|---|
| `raw-data/e3b-20261128-102154/e3b-pad/e3b.txt:77-84` | 六寄存器值；`PADCFG1` raw 0x30 |
| `.../e3b-gnvs/e3b.txt:44-51,73,75` | GNVS 七字段、0 hit、PINR 30/0 |
| `.../raw-data/e2e3-20261128-082059/gpe-results/A-inserted/e3.txt:60-75,125` | 13 组扫描、g14 候选、A/B/C 同 JSON |
| `.../gpe-results/{A,B,C,smoke}/samples.csv`、`summary.txt` | 352/s、20.9/s、flags、过渡 |
| `.../tools/gpe_e3_probe.py:489-490` | 跳过 `sts_off==0xFFFF` |
| `Captures/.../ACPI/DSDT.dsl:10097-10106` | `GPCL[14]` |
| `DSDT.dsl:10401-10406,10431-10464,10791-10818,10820-10848,28729-28770,93322` | GADR/GGPE/CAGS/ISME/_L6F/EC |
| `DSDT.dsl:63686,63730,63750,63759,63777,63845` | `TPL1` 触摸面板 HID/_CRS/_STA |
| `DSDT.dsl:63537,63565,63662` | `TPD0` clickpad |
| `SSDT-5.dsl:2905-2946` | `AL6F` 四 pad |
| `FACP-1.dsl:27,39-45,147-150` | SCI 9、GPE0 0x1860/0x20 |
| `SMBIOS/DataV1.bin` strings | `PCR10N`、`A010D/0001`、`Version A0`、`A6G9HREAD521` |
| `Backups/stable-hardmask-20261127-1938/OC/config.plist:937-963` | #21 `_L6F→XL6F`；Add `Enabled=false` |
| `Sources/ACPI/SSDT-G83-GEN0.dsl:98-126` | 旧 `_L6F` + `GEN0(PSW2)` |
| `scripts/e3b2_readonly_probe.py`（SHA256 `e9271d38…`） | 覆盖缺口（grep 0） |
| `phase3/sources/macos-gpe-runtime.txt` | `Last wake source`/halt-armed 矛盾 |

### 8.2 公开（访问 2026-11-28）

| 来源 | 用途 |
|---|---|
| `https://dynabook.com/business-mobile-notebook-g-series/g83hr-nov-2020-13-3-inch/spec.html` | G83/HR 可选指纹/触摸/LTE |
| `https://dynabook.com/assistpc/download/modify/dynabook/g83/xxp/bios/index_j.htm` | 8.90/8.60 release notes；不可降级；G83/HR 支持列表 |
| `https://www.mail-archive.com/devel@edk2.groups.io/msg27601.html` | TGL-U RVP GPIO 表；无 GPP_E4 |
| `https://www.mail-archive.com/devel@edk2.groups.io/msg27240.html` | `B_GPIO_PCR_INTSEL 0x7F`、`GPP_E_PADCFG_OFFSET 0xA70`、`0x6F` |
| `https://cdn.jsdelivr.net/gh/torvalds/linux@v6.12/drivers/pinctrl/intel/pinctrl-intel.c` | `PADBAR 0x00c`、`PADOWN_BITS 4`、request/IRQ |
| `https://cdn.jsdelivr.net/gh/torvalds/linux@v6.12/drivers/pinctrl/intel/pinctrl-tigerlake.c` | pin230 `SATA_DEVSLP_0`、`INTEL_GPP(3,226,250,320)`、pin242 `ISH_GP_7` |
| `https://raw.githubusercontent.com/coreboot/coreboot/main/src/soc/intel/tigerlake/include/soc/gpio_defs.h` | `PAD_CFG_BASE 0x700`、`GPP_E4_IRQ 0x30` |
| `https://raw.githubusercontent.com/acpica/acpica/master/source/components/resources/rsinfo.c` | 0x0C GPIO/0x0D PinFunction/0x0E SerialBus |
| `https://github.com/soimy/dynabook-g83hs-acpi-fix`（G3 R1–R3） | G83/HS 8.90 sibling GEN0 实测（129.29→0→130.55/s） |
| `https://github.com/kdjsf049/dynabook-gpe6f-fix`（G3 R5） | G83/HU 8.60 ~300/s，sleep mask |
| `https://github.com/xiananliu/g83-11gen-hackintosh-tahoe-efi`（G3 R7） | G83/HS macOS `_PRW` 抑制，无 GEN0 |

### 8.3 关键报告

- `agents/H2-redteam.md` §2.1–2.7/§5；`13-E3B-COMPREHENSIVE-AUDIT.md` §2/§5/§6/§8；
- `phase3/A3-board-identity.md`；`B3-schematic-boardview.md`；`C3-sibling-configs.md`；
  `F3-intel-pinmap.md`；`G3-public-cases.md`；`H3-runtime-consumers.md`；`I3-experiment-value.md`；
  `D3-windows-drivers.md`；`E3-bios-init.md`；
- `agents/F-e3b2-script-audit-v2.md`（安全 YES，但 `PADBAR` 错误仍需修）。

---

*End of J3. Read-only; no hardware/EFI/ACPI/BIOS change; no B1 install; no majority vote.*
