# Phase 5 — 候选表（物理网络 / 修复路线）

> 只读。**所有物理候选保持 L3**；L4 只用于已命名的 ACPI/功能路径，不用于"未文档化 sideband"。
> 依据：`D-physical-net-review.md`、`C-gpio-routing-audit.md`、`phase3/CANDIDATE-TABLE.md`。
> 不因"无法排除"升级任何候选。

## 1. 已确定的芯片侧事实（L1/L2）

| 项 | 值 |
|---|---|
| pad | GPP_E_4 / group 14 / pin 4 / GPIO 324 / Linux pin 230 |
| native 名 | `SATA_DEVSLP_0`（Intel 复用功能名，**不是**板级网名） |
| 当前模式 | `PMODE=0` GPIO 输入（`TXDIS=1`、`RXDIS=0`） |
| 触发/路由 | `RXEVCFG=level`、`RXINV=0`、`ROUTE_SCI=1`、`IOAPIC=0` |
| 电平 | `RXSTATE=1`（20 Hz 采样 599/599；**不是 DC 证明**） |
| 归属/锁 | `HOSTSW_OWN.bit4=0`（ACPI）；`PAD_OWN=0`（host domain）；`PADCFGLOCK.bit4=0`；`PADCFGLOCKTX.bit4=1`（只锁 TX state） |
| GPE | `GPI_GPE_STS.bit4=1`、`GPI_GPE_EN.bit4=1` → tier-2 → PCH `GPE0.0x6F` |
| 路由窗口 | `MISCCFG.GPE0_DW0/1/2=2/3/4`，`contains_0xC=false` → group 14 不在 direct 窗口 |

## 2. 物理候选（全部 L3）

| # | 候选 | 支持 | 反对 | 缺什么 | 级别 |
|---|---|---|---|---|---|
| D1 | 触摸屏 detect（`TPNLDT-P3N`） | 命名信号；`TPLT=0`（无触摸屏）与"存在未装配的 detect 网络"形态一致；GPP_E 是显示/触摸组 | 无 continuity；无触摸屏实物对照 | FFC/板级连通性；同 SKU 有/无触摸屏对比 | **L3** |
| D2 | 指纹 FFC detect/wake sideband | 指纹是 USB WBDI，E4 不是其 IRQ/reset/power；FFC 可能有 detect | E4 持续高与"低有效 detect"方向矛盾；按压窗无 E4 变化（**inconclusive**） | FFC pinout；指纹模块拔插对比；wake-only 变体的睡眠测试 | **L3（弱）** |
| D3 | 智能卡 detect（`SCRMDL-P3N` / CN2170） | 命名 detect 信号；GPP_E 组 | 无读卡器实物/FFC；无同 SKU 对比 | 板级连通性；读卡器存在性 | **L3** |
| D4 | `SATA_DEVSLP_0` 残留 / SATA strap | native 名；本机无 SATA 盘（NVMe） | native DEVSLP0 是 PCH **输出**，E4 是输入；`PMODE=0` 排除 native 生效 | board strap 表；BIOS GPIO 表 | **L3** |
| D5 | board strap / 测试点 | 许多空 pad 被 strap 到高 | 无 boardview；无 BIOS 表 | boardview；BIOS GPIO 表 | **L3** |
| D6 | NC / 未用（内部/外部上拉） | 空 pad 常见 | 无法与 D1–D5 区分 | boardview | **L3** |
| D7 | 摄像头相关 | GPP_E 有相机组 | 无命名信号；无 FFC | 板级连通性 | **L3** |
| D8 | LTE/WWAN detect | 无 SIM 槽；WWAN 未确认 | 无线模块未确认 | 模块/FFC | **L3** |
| D9 | TB4/USB4 sideband | `_L6F` 是社区 TB hotplug 路径 | C 已压住 0x6F；无 TB 对照 | TB 热插拔对照（C 下不可观测） | **L3** |

**观测等价类**：D1/D2/D3/D5/D6 都预测"稳定高"。**继续采样只会重复"高"**；要打破等价类，只能靠
板级连通性（boardview/万用表/FFC pinout）或同 SKU presence/absence 对比。

## 3. 已排除（L4）

| 路径 | 理由 |
|---|---|
| 触摸板 IRQ | `GPDI=GPP_B_20`，不是 E4 |
| TPL1 触摸板 IRQ / reset | `GPLI=GPP_E_17`、`GPLR=GPP_E_6`；TPL1 是触摸**屏**控制器 |
| 蓝牙 / WWAN / SD 读卡器 / EC lid/AC / USB-C PD | 已有各自的 ACPI/IRQ 路径 |
| ACPI 描述的指纹 IRQ | `GFPI=GPP_E_3`；`FPNT` 是 SPI 路径（`_STA=0`） |
| native SATA DEVSLP0 正在使用 | `PMODE=0`、`TXDIS=1`、方向相反 |

## 4. 修复路线候选

| 路线 | 机制 | 当前判定 | 阻塞 |
|---|---|---|---|
| **C**（`_L6F→XL6F` + `_PRW→XPRW`） | 不定义 `_L6F` → ACPICA 不使能共享 0x6F | **唯一可部署基线** | 成本未证零（TB4/Wi-Fi/WWAN/sleep power 未测） |
| **B1**（`GEN0` 清 `GPI_GPE_EN.bit4`） | 只关 E4 的 GPE 门，保留 0x6F 给其它源 | **NO-GO** | GEN 写语义 L3；RMW 可能清 E16；暂停假阳性；无回滚介质；macOS/S0ix 未测 |
| **Layer 1**（C + Darwin-only `_INI` + 自包含 `E4G0`，无 `_L6F`） | 在 GPE 使能前 mask E4 | 设计合格，**未部署** | 未编译验证；无 test ESP/演练；**效力不可观测**（C 下 0x6F 本就不派发） |
| **Layer 2**（OEM `_L6F`/`_PRW` + `_INI`） | 保留其它 0x6F 事件，只 mask E4 | 条件候选 | 需 Layer 1 通过 + E16 定性 + `#20` 逐项追踪 + S0ix 测试 |
| **Layer 3**（wrapper） | resume 后重 mask | 条件候选 | 仅当 T4 证明 resume 重写 GEN；失败不是带内 fail-safe |
| kext / pad 重配置 / BIOS / EC | — | **NO-GO** | 共享 GPE 无干净 owner；板级网络未知；BIOS 8.90 不是修复 |

## 5. 会改变结论的检查

| 检查 | 能改变什么 | 需要什么 |
|---|---|---|
| boardview / FFC pinout / continuity | 命名 D1–D6 | 实物/资料 |
| 同 SKU 有/无某模块的 E4 对比 | 直接排除/确认该模块 | 第二台机器或可拔模块 |
| 同 boot `gpe6F` flags + dmesg | M1 vs M2 | 一次只读 Linux run（日志不写 SD） |
| 同 boot `GEI/GED` + `GPIO_CFG.DW2` | 第三个 direct 窗口 | 同上 |
| T4a no-op + GEN4=0/restore | GEN 可写/有效/可恢复 | 单独授权的写实验 |
| Layer 1 实测 `E4RS=0x40` | mask 是否执行 | 单独授权的 SSDT 测试 |
| Layer 2 实测风暴是否回来 | mask 是否**有效** | Layer 1 + 回滚介质 |
