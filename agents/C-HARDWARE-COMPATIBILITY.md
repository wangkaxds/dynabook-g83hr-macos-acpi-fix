# C — G83/HR 硬件兼容性与 E4-only guard 设计（Phase 7）

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> 只读产出。未执行任何寄存器/MMIO/PCI/EC 写，未加载/执行 AML，未改 EFI/ACPI/BIOS/EC。
> 板级物理网络（net）一律 L3；本文不新增板级搜索。证据级别：L1 本机 raw/寄存器/行号；
> L2 公开源码/规格+多源；L3 本机推断；L4 已排除/不成立。

## 0. 结论（先给）

1. E4-only 精准掩码**只能**作为“先验证硬件身份、再单次清 bit4、再读回”的 fail-closed 写；
   任何一步不匹配就不写。上游 `GGPE(0x090E0004)==0x6F` 这个 guard **不能复制**：C 的 #20
   把 `GGPE` 的 fallback 字面量改成 `0x69`，本机会稳定返回 `0x69`；且 `0x6F` 是任何非 direct
   group 的 fallback，本来就不能标识 E4。
2. E4 与 E16 共用 `GPI_GPE_EN` 同一 dword（`0xFD6A016C`，bit4=E4，bit16=E16）。
   “E4-only”只是逻辑上的；寄存器层必须原样保留 bit16 及其它所有位。
3. C 下失败 = 没 mask，不会制造 storm（无 `_L6F`，PCH `GPE0_EN 0x6F=0`）；
   Layer 2 下失败 = `_L6F` 在、0x6F 在、E4 GEN 仍 1 → 持续 storm。层级顺序不可倒置。
4. 本机路径修正（L1）：`LPCB/PCHS/PCHL/PNVA` 在 **root** `\`，不是 `\_SB.`；
   `GADR/GGRP/GNMB/GPC0/CAGS/ISME/GGPE` 才在 `\_SB`。F v2 的 `\_SB.LPCB/\_SB.PCHS/\_SB.PCHL`
   在本 DSDT 上不存在，照抄会让 `_INI` 永远 fail-closed（安全但无效）。

---

## 1. G83/HR vs G83/HS

| 项目 | G83/HR（本机） | G83/HS（上游 sibling） | 端口判定 |
|---|---|---|---|
| 产品 | `dynabook G83/HR`；`A6G9HREAD521`；SKU `PCR10N`（L1） | `dynabook G83/HS`（L2，README） | ✘ 型号不同 |
| BIOS / EC | 8.60，2023-07-19；EC 5.20（L1） | 8.90；EC 5.30（L2） | ✘ 版本不同 |
| DSDT OEM rev | `TOSHIB/A010D/0x20230620/INTL/0x20191018`，SHA256 `b97a49fa…b44c`（L1） | `TOSHIB/A010D/0x20240103/INTL/0x20191018`（L2） | ✘ 精确表不同 |
| GPIO base | `LPCB=0xFD000000`；community `0x6A0000`；`PADBAR=0x700`；INT34C5 `0xFD6A0000-0xFD6AFFFF`（L1） | `LPCB==0xFD000000` guard；偏移 `0x6A014C/0x6A0AB0`（L2）；PADBAR 未发布（L3） | ✔ 地址映射；PADBAR 需本机 |
| E4 identity | GPP_E_4，group14/pin4（`0x000E0004`），GPIO 324，Linux pin 230，mux 名 `SATA_DEVSLP_0`（L1） | 同 group14/pin4（`0x090E0004` guard，L2）；GPIO/引脚号未发布（L3） | ✔ 芯片 pad 同 |
| E16 identity | GPP_E_16，group14/pin16（`0x000E0010`），GPIO 336，Linux pin 242，mux 名 `ISH_GP_7`（L1） | 未发布/未表征（L3） | ✘ 不能假设同 |
| STS / GEN | `GPI_GPE_STS=0x14`（bit4=1，bit2=1）；`GPI_GPE_EN=0x10010`（bit4=1，bit16=1）（L1） | `group_status=0x14`；`native_group_enable=0x10010`（L2） | ✔ raw 值同；bit16 风险未表征 |
| PADCFG0 | E4 `0x00080102`；E16 `0x02080100`（L1） | E4 仅公开掩码值 `0x00080100`；E16 未发布（L3） | △ E4 字段同；E16 不可继承 |
| PADCFG1 | E4 `0x30`（IRQ48）；E16 `0x3C`（IRQ60）；TERM=0（L1） | 未发布（L3） | ✘ 本机为准 |
| HOSTSW_OWN | `0x00002080`；bit4=0、bit16=0（ACPI mode）（L1） | 未发布（L3） | ✘ 写入必要 guard |
| PAD_OWN | `0x40/0x44/0x48/0x4C=0`；E4 nibble4=0、E16 nibble0=0（L1） | 未发布（L3） | ✘ 本机为准 |
| locks | `PADCFGLOCK=0x00C2FF6F`（bit4=0、bit16=0）；`PADCFGLOCKTX=0x0003F3F4`（bit4=1、bit16=1）（L1） | 未发布（L3） | ✘ GEN 锁状态必须本机读 |
| `GGPE` 行为 | DSDT fallback `Return(0x6F)`（`DSDT.dsl:10440`）；C #20→`0x69`；当前 `acpi-wake-gpe` 50×0x69、0×0x6F（L1/L3） | `GGPE(0x090E0004)==0x6F` guard 通过（L2） | ✘ 不能复制 guard |
| `_L6F`/`AL6F` | `_L6F` 在 `DSDT.dsl:28729`，调 `AL6F`；`AL6F` 仅处理 PSWP/WLWK/WWKP/PSW2（`SSDT-5.dsl:2905-2946`）；C #21 改名为 `XL6F`，无 handler（L1） | OEM `_L6F` 存在，README 称分发到 PCIe/PEG GPIO wake；body 未公开（L2） | △ 机制同，字节级不同 |
| sleep | S0ix “Deep Idle”/S0ixStandby，`hibernatemode 3`，59 s（L1） | Linux s2idle；`s3_power_comparison_performed=false`（L2） | ✔ 仅 S0ix；S3 两端未测 |
| OS | macOS 26.7.3，OpenCore 1.0.8（L1） | Linux 7.2.15（L2）；另有 HS macOS EFI 仅做 `_PRW→XPRW`（L2） | ✘ OS/配置不同 |

**结论**：可继承的是芯片侧 pad/寄存器身份与 `PADCFG0` 掩码；不可继承的是 BIOS/DSDT 表、
E16 状态、锁/写语义、板级 net、睡眠与 OS 行为。

---

## 2. E4 / E16 寄存器、offset、bit

Community base = `LPCB + 0x6A0000`；E4 = group base `0xA70 + 4*0x10 = 0xAB0`；
E16 = `0xA70 + 16*0x10 = 0xB70`。`PADBAR=0x700` 是 pad 窗口基址；GPCL[14][2]=`0xA70`
是 group E 的 pad 配置偏移（`DSDT.dsl:10097-10106`；L1）。

| 寄存器 | offset | E4 地址 / 值 | E16 地址 / 值 | 关键位 / 掩码 | 定义来源 |
|---|---:|---|---|---|---|
| `PADCFG0` | group+pin*0x10 | `0xFD6A0AB0` / `0x00080102` | `0xFD6A0B70` / `0x02080100` | 见下表 | Vol2 p.1142-1143；地址/值 L1 |
| `PADCFG1` | +0x4 | `0xFD6A0AB4` / `0x30` | `0xFD6A0B74` / `0x3C` | `INTSEL[7:0]` RO；`TERM[13:10]` | Vol2 p.1103-1104；值 L1 |
| `PADCFG2` | +0x8 | `0xFD6A0AB8` / `0` | `0xFD6A0B78` / `0` | debounce | Vol2；值 L1 |
| `HOSTSW_OWN` | `0x0BC` | `0xFD6A00BC`，bit4=0 | 同 dword，bit16=0 | `0x10` / `0x10000` | Vol2 p.1113；值 L1 |
| `PAD_OWN` | `0x040`/`0x048` | `0xFD6A0040`，nibble4=0 | `0xFD6A0048`，nibble0=0 | E4 `0x30000`；E16 `0x3` | Vol2 p.1107-1108；值 L1 |
| `PADCFGLOCK` | `0x098` | `0xFD6A0098`，bit4=0 | 同 dword，bit16=0 | `0x10` / `0x10000` | Vol2 p.1110；值 L1 |
| `PADCFGLOCKTX` | `0x09C` | bit4=1（仅 TXSTATE） | bit16=1 | `0x10` / `0x10000` | Vol2 p.1111；值 L1 |
| `GPI_IS` / `GPI_IE` | `0x10C`/`0x12C` | bit4=0 / 0 | bit16=0 / 0 | `0x10` / `0x10000` | Vol2；值 L1 |
| `GPI_GPE_STS` | `0x14C` | `0xFD6A014C` / `0x14`（bit4=1，bit2=1） | bit16=0 | `0x10` / `0x10000` | Vol2 p.1118（RW/1C 粘滞）；值 L1 |
| `GPI_GPE_EN` | `0x16C` | `0xFD6A016C` / `0x10010`（bit4=1） | bit16=1 | `0x10` / `0x10000` | Vol2 p.1120（RW）；值 L1 |
| `PADBAR` | `0x00C` | `0xFD6A000C` / `0x700` | — | `0xFFFF` | Vol2；值 L1 |
| `MISCCFG` | `0x010` | `0xFD6A0010` / `0x0E0432FB` | — | `DW0[11:8]=2`，`DW1[15:12]=3`，`DW2[19:16]=4` | Vol2 p.1106；值 L1 |
| `REVID` | `0x000` | `0xFD6A0000` / `0x00960000` | — | `[31:16]=0x0096` | Vol2/Linux；值 L1 |

`PADCFG0` 位（E4 / E16，Vol2 p.1142-1143；值 L1）：

| bits | 字段 | E4 / E16 | 掩码 |
|---:|---|---:|---:|
| 0 | `GPIOTXSTATE` | 0 / 0 | `0x1` |
| 1 | `RXSTATE`（RO/V，不参与身份掩码） | 1 / 0 | `0x2` |
| 8 | `TXDIS` | 1 / 1 | `0x100` |
| 9 | `RXDIS` | 0 / 0 | `0x200` |
| 12:10 | `PMODE` | 0 / 0 | `0x1C00` |
| 17 / 18 | `NMI` / `SMI` | 0 / 0 | `0x20000` / `0x40000` |
| 19 | `SCI` | 1 / 1 | `0x80000` |
| 20 | `IOAPIC` | 0 / 0 | `0x100000` |
| 23 | `RXINV` | 0 / 0 | `0x800000` |
| 26:25 | `RXEVCFG` | 0=level / 1=edge | `0x6000000` |
| 28 | `RXRAW1` | 0 / 0 | `0x10000000` |
| 31:30 | `PADRSTCFG` | 0 / 0 | `0xC0000000` |

- `PADCFG0 & 0x06BE3F00` 覆盖 bit8-13、17-21、23、25-26；E4=`0x00080100`，E16=`0x02080100`。
  它**不覆盖** bit0/1、14-16、22、24、27-31；`RXRAW1=1` 这类强制高电平配置不会被该掩码拒绝。
- `PADCFG1` 的 `INTSEL` 是 RO，48/60 是复位默认（L2），不是 BIOS 写的 pull/ownership；
  `TERM=0` 表示无内部 pull。
- `GPI_GPE_STS` 的 bit2=1 是另一个 pad 的粘滞状态，`GEN` bit2=0；任何读回都不能假设 dword 等于 `0x10`。
- `GPI_GPE_EN` bit16 属于 E16，是**推断**（同 dword 的 pad16 位 + E16 PADCFG0 地址 + STS16/GEN16 观测），
  但 `PADCFGLOCK/GPI_GPE_STS/EN` 的 per-pad 语义是 Vol2 定义（L2）。

---

## 3. E4-only guard（有序、fail-closed）

前提：`Arg0` 固定 `0x000E0004`；不定义 `_L6F`；不写 PCH `GPE0_EN/STS`；不写 PADCFG/HOSTSW_OWN；
只允许一次 `GPI_GPE_EN.bit4 1→0` 的 32-bit RMW，随后读回。任何 guard 失败 → 不写、不重试、不恢复。

| # | Guard | 通过条件 | 失败码 | 防什么 |
|---:|---|---|---:|---|
| 0 | 命名空间 | `CondRefOf(\LPCB)`、`\PCHS`、`\PCHL`、`\_SB.GINF/GADR/GGRP/GNMB/GPC0/CAGS/ISME` 均存在 | 0x11-0x19 | 表缺失/路径写错 |
| 1 | Pad 身份 | `GGRP(Arg0)==0x0E` 且 `GNMB(Arg0)==0x04` | 0x02/0x03 | 误写其它 group/pin |
| 2 | PCH 选择 | `\PCHS == \PCHL`（本机 L1 交叉 boot 值 2；E3b-3 未重读） | 0x04 | 非 LP PCH |
| 3 | LPCB sanity | `\LPCB != 0` 且 `!= 0xFFFFFFFF` | 0x05 | PNVA 未初始化/全 1 |
| 4 | LPCB 精确 | `\LPCB == 0xFD000000` | 0x06 | community 基址漂移 |
| 5 | PADBAR | 读 `LPCB+0x6A000C`；`PADBAR & 0xFFFF == 0x700`，且非 0/全 1 | 0x0E | pad 窗口基址错/未映射 |
| 6 | GPCL 指纹 | `GADR(14,2)==LPCB+0x6A0A70`；`GADR(14,3)==+0x6A00BC`；`GADR(14,4)==+0x6A0040`；`GADR(14,5)==+0x6A014C`；`GADR(14,6)==+0x6A0140` | 0x08 | DSDT/GPCL 表被换 |
| 7 | 地址范围/精确 | E4 PADCFG0 `== LPCB+0x6A0AB0`，且在 `[LPCB+0x6A0000, LPCB+0x6AFFFF]` | 0x08 | 计算越界/写错 MMIO |
| 8 | PADCFG0 身份 | `(PADCFG0 & 0x06BE3F00) == 0x00080100` | 0x09 | 不是 E4 / 不是 GPIO/level/SCI |
| 9 | PADCFGLOCK | `(PADCFGLOCK & 0x10) == 0`，且寄存器非 0/全 1 | 0x0F | PADCFG/GEN 被 RO 锁 |
| 10 | HOSTSW_OWN（建议） | `(HOSTSW_OWN & 0x10) == 0` | 0x0A | pad 已被 host/GPIO driver 占有 |
| 11 | GEN sanity | `GEN != 0` 且 `!= 0xFFFFFFFF`；`(GEN & 0x10) != 0`；记录 bit16 | 0x10/0x0B | 未映射/已 mask；记录 E16 |
| 12 | 写 | 1-bit field + `DWordAcc`，只清 bit4 | — | 只允许这一位变化 |
| 13 | 读回 | bit4==0；`GEN_after == (GEN_before & 0xFFFFFFEF)` | 0x0C/0x0D | 写无效/其它位（含 bit16）变了 |

**为什么不能复制 `GGPE==0x6F`**（`SSDT-GPPE4.dsl:36-40`）：

1. `DSDT.dsl:10440` 原文是 `Return(0x6F)`；C 的 #20 在启动时把它改成 `0x69`，
   所以本机 `GGPE(0x000E0004)` 返回 `0x69`。照抄 guard 会在**每一次**启动失败。
2. 把 guard 改成 `==0x69` 也不行：它绑定的是 OpenCore 补丁，不是硬件；#20 一旦关闭（Layer 2b）
   又失败；而且 `0x69` 同样是 fallback 常量。
3. 即使不 patch，`GGPE` 对**任何**非 direct group 都返回 `0x6F`；`GGPE(0x000E0010)`（E16）
   也会返回 `0x6F`。它回答“fallback 是不是 0x6F”，不回答“这个 pad 是不是 E4”。
4. 它是 `NotSerialized` 软件方法，依赖 GNVS `GEI/GED`/`LPCB`；不是硬件身份。
   注：`0x090E0004` 与 `0x000E0004` 的 `GGRP/GNMB` 都是 14/4；高字节 `0x09` 不参与。

**替代**：用上表 3-11 的硬件身份。`PADCFG0` 掩码把 E4（`0x00080100`）与 E16（`0x02080100`）
区分开；`GADR` 指纹把 DSDT/GPCL 表钉住；`PADBAR/LPCB` 把 MMIO 窗口钉住；`PADCFGLOCK/HOSTSW`
把“能不能写/该不该写”钉住。`ISME(0x000E0004)` 可作为**断言**检查（读 `STS&GEN`，不是常量），
但不要拿它当身份 guard；`GPC0(0x000E0004)` 可作为 PADCFG0 的二次读。

**路径修正（L1）**：`PCHH/PCHN/PCHL/PNVB/PNVA/LPCB/PCHS` 在 root `\`（`DSDT.dsl:9459-9467`、
`:9520`）；`Scope(_SB)` 从 `:9774` 开始，`GADR/GGRP/GNMB/GPC0/CAGS/ISME/GGPE` 在 `\_SB`
（`:10401-10848`）。因此写 `\LPCB`、`\PCHS`、`\PCHL`；F v2 的 `\_SB.LPCB`/`\_SB.PCHS`/`\_SB.PCHL`
会 `CondRefOf` 失败。上游 `External (\LPCB, FieldUnitObj)` 是对的。

**可选前提 guard**：`MISCCFG` 的 `DW0/1/2` 均 `!= 0xC`（本机 `2/3/4`，L1）；若 GPP_E 变成 direct，
E4 不再走 tier-2/0x6F，整个前提改变。`REVID != 0/0xFFFFFFFF` 也可作为“设备存在”检查。

---

## 4. E16：保留 bit16，不 mask

**精确要求**：`GEN` dword `0xFD6A016C` 的 bit16 是 E16 的 enable；bit4 是 E4。允许的变化只有
`bit4: 1→0`。不变式：

```
GEN_after == (GEN_before & 0xFFFFFFEF)
```

即 bit16、bit0-3、bit5-15、bit17-31 必须逐位不变。不能写常量 `0x10000`（会清掉未来其它位），
不能写整个 dword 为 0，不能用未验证的 byte/word 访问。上游用 1-bit field + `DWordAcc` 是正确的
模式（`SSDT-GPPE4.dsl:9-21`）；它同样保留了 bit16。

**为什么 `STS16=0` 不是安全**：

1. `GPI_GPE_STS` 是 RW/1C 粘滞位（Vol2 p.1118）；信号变低不会自动清，只有写 1 才清。
2. `GEN16=1`、`SCI=1`、ACPI mode：STS16 一旦为 1，就参与 tier-2 OR，把共享 0x6F 拉高。
3. E16 是 **single edge**：一次上升沿就够，不需要持续高；`STS16=0` 只是“这次 boot 还没边沿”。
4. `_L6F/AL6F` 不处理 E16；`CAGS` 没有 E16 caller；没有代码会清它的 STS。
5. 这次 `STS16=0` 是单次 sweep；30 s/15 s 采样只记录 E4 的 bit4，没有 E16 时间序列。
6. C 下它被一起压住（无 `_L6F` 派发）；Layer 2 下它是第二个 storm 源。

**为什么不 mask E16**：

- 板级功能未知（可能是 ISH/strap/器件 IRQ/wake），mask 可能丢掉合法 wake/SCI。
- mask 不解决根因：若 STS16 已锁存，清 GEN16 只是暂时断开；以后恢复 GEN16 会立即重新拉高 0x6F。
- 它是实验的控制量：E16 是否出现边沿是区分“E4 源/E16 源”的判据；mask 会掩盖证据。
- 增加一次未知 pad 的 MMIO 写风险；收益不明。
- Layer 1 不需要：没有 `_L6F`，0x6F 本来就不派发；mask E16 是在解决 C 已经压住的问题。

**读回检测**：写前读完整 `GEN0`，写后读 `GEN1`：

- `(GEN1 & 0x10) == 0` → bit4 清成功；否则 0x0C（写无效/锁）。
- `GEN1 != (GEN0 & 0xFFFFFFEF)` → 0x0D；特别检查 bit16（`0x10000`）。
- 同时读 `STS` 前后：若 STS16 0→1，记录“窗口内 E16 被断言”，不一定是我们写坏的。
- 若 bit16 变了：**不要自动恢复**。记录 STS16；只有 STS16=0 时才可由人授权恢复 GEN16；
  STS16=1 时恢复会立即制造 storm。fail-closed = 停止并报告，不是“再写一次修回去”。

即使 `E4G0` 的 `PADCFG0` guard 会拒绝 `Arg0=0x000E0010`，E4 的写仍然落在 E16 同一个 GEN dword 上；
所以 bit16 保留是**强制**要求，不是可选优化。

---

## 5. 共享 GPE 0x6F 风险

硬件：`GPI_GPE_STS/EN` 的 dword0（E4 bit4、E16 bit16）→ GPP_E 非 direct（MISCCFG `2/3/4`，无 `0xC`）
→ tier-2 OR → PCH `GPE0_STS[127:96].bit15` = GPE `0x6F` = I/O `0x186D` bit7；EN = `0x187D` bit7
（`FACP-1.dsl:39-45`；Vol2 p.68/71/72；L2）。`0x6F` 是共享 master，不属于 E4。

| 0x6F 消费者 | 路径 | C 下 | Layer 2 下 |
|---|---|---|---|
| OEM `_L6F` | `DSDT.dsl:28729` → `AL6F`（`SSDT-5.dsl:2905-2946`） | #21 改名 `XL6F`，无 `_L6F`；ACPICA 不使能 0x6F | 恢复 `_L6F`；`AcpiUpdateAllGpes` 使能 0x6F |
| `AL6F` 内 PSWP/WLWK/WWKP/PSW2 | `ISME/SHPO/Notify/CAGS`（PEG0/RP05/RP03/RP04/RP08） | 不执行 | 正常服务；E4 已 mask 时不受影响 |
| `P0L6..P3L6` | `_L6F` 的 `CPRT==1` 分支 | `CPRT=0`，不执行（L1/L3） | 同左；若 `CPRT=1` 则多四个消费者 |
| `_PRW`/`PPRW`/`GGPE` | 7 个条件 `PPRW`（RP05/08/03/04/09/01/21） | #20→`0x69`；#16-19 另改名 RP03/04/05/08 `_PRW` | L2a #20 保留→0x69；L2b #20 关闭→0x6F |
| `PXSX._PRW` | 直接 `GPRW(0x69,4)` | 0x69；不受 #20 影响 | 同左 |
| 其它 tier-2 GPIO pad | 任何非 direct group 的 `STS&GEN`+SCI | 0x6F 未使能，全部被压住 | 都可能成为源；未枚举（L3） |

- **#20 是全局的**：它改的是 `GGPE` 的 `Return(0x6F)` 字面量，影响所有仍被调用的 `PPRW`，
  不是 per-call；不能“只让 RP08 走 0x6F”。`acpi-wake-gpe` 当前 50×0x69、7×0x6D、1×0x6E、0×0x6F（L1）。
- 5.499 s 停顿（`gpe6F` 冻结，PCH `EN7=0` 100/100，E4 不变）证明 **PCH EN 是派发门**，
  不是源停止；M1（`kacpid_wq`）vs M2（enable reference）仍未闭合（L3）。Layer 1 不碰 PCH EN。
- **C 下 Layer 1 失败**：无 `_L6F`、0x6F EN=0；E4 GEN 仍 1 也不会 storm；最坏是“没 mask”，
  或部分写导致 E4 wake 丢失（C 本来也不服务 0x6F）。boot 风险只来自坏 MMIO 地址，guard 已挡住。
- **Layer 2 下失败**：`_L6F` 在、0x6F 被 ACPICA 使能、E4 GEN 仍 1 → 每次 E4 SCI 都派发 `_L6F`，
  持续 storm；E16 一次边沿同样 storm；若 `_INI` 晚于 0x6F 使能，首发即 storm。失败比 C 更糟。
- **Layer 1 效力不可观测**：C 下 0x6F 本来就不派发，mask 前后 storm 速率都是 0（或不可比）。
  Layer 1 的成功判据只能是 `E4RS` + 寄存器读回 + 无回归，不能是“storm 消失”。

---

## 6. 必须保持未解决的兼容性未知项

| # | 未知 | 现状 | 为什么不能现在升级 |
|---:|---|---|---|
| 1 | E4 板级 net / 物理源 | L3；`SATA_DEVSLP_0` 只是 native mux 名，且 native DEVSLP0 是 OD 输出；本机无 SATA 盘 | 无 schematic/boardview/连通性；观测量等价类未打破 |
| 2 | E16 板级 net/function | L3；无候选分析 | 同上；`ISH_GP_7` 只是 mux 名 |
| 3 | GEN 可写性 / SMM / RW1C | L3；`PADCFGLOCK.bit4=0` 只说明没被这把锁锁住；无写测试 | SMM 可能 trap/重锁；部分写/RW1C 未排除 |
| 4 | S0ix/S3 固件重写 | L3；`_INI` 不重跑；无 T4 | resume 可能恢复 GEN/PADCFG；S3 未测 |
| 5 | macOS ACPICA 调用顺序 | L3；ACPICA 20160930 源显示 `_INI` 早于 `AcpiUpdateAllGpes`，Apple 侧未证 | Layer 1 不依赖；Layer 2 依赖 |
| 6 | BIOS 8.60 vs 8.90 | L2 差异（DSDT rev/AML body/guard）；行为差异 L3 | 8.90 不是修复；sibling 结果不可迁移 |
| 7 | `GPIO_CFG.DW2` / ACPI group 5 / 第三个 direct 窗口 | E3b-3 未读 PMC `0x1920`；`GEI2=5` 未定 | 不影响 E4/E16（group14 不在 direct），但影响 GPD/GPP_S 的 GPE 号 |
| 8 | E4/E16 电气极性 | 配置 level/edge + RXINV=0；板级极性未知（L3） | 寄存器不能判断 active-low/idle-high |
| 9 | 0x6F 其它 tier-2 源 | 只扫了 GPP_E dword0；其它 group 未枚举 | Layer 2 的 storm 归因不完整 |
| 10 | SMM/EC 是否消费 E4/E16 | 静态 AML 0 命中；SMM/EC 未排除 | 需要固件分析/更深的只读调查 |

---

## 7. 本机 machine guard：替代上游 `verify_machine()`

上游 `fix/gpp_e4_fix.py:35-52` 是 **Linux 用户态** guard：DMI `product_name/board_name/bios_version`、
DSDT header（`TOSHIB/A010D/0x20240103/INTL/0x20191018`）、`/proc/iomem` 的 INT34C5 窗口、
`/sys/firmware/acpi/interrupts/gpe6F/gpe6E`。macOS 没有这些路径，不能直接移植。

| 检查 | AML 可行？ | macOS 用户态 | Linux 只读 preflight |
|---|---|---|---|
| 产品/board/BIOS DMI | **否**：ACPI/AML 无标准 SMBIOS 访问；本设计不发明 | **不可靠**：OpenCore 注入 SMBIOS，看到的是 patched 值 | 可行：`/sys/class/dmi/id/*` |
| DSDT OEM ID/rev/hash | **否**：AML 不能读自己的表头 | 需 dump 表再离线哈希，非运行时 guard | 可行：`/sys/firmware/acpi/tables/DSDT` |
| INT34C5 窗口 | **部分**：只能按 `LPCB` 做 64 KiB 边界检查，不能枚举 PCI `_CRS` | 无 `/proc/iomem` | 可行：`/proc/iomem` |
| GPCL/offset 指纹 | **是**：`GADR/GGRP/GNMB` | 同一 AML | 可行（DSDT 离线） |
| PADBAR/PADCFG0/locks/GEN | **是** | 同一 AML | 可行（E3b-3 只读探针） |
| GPE 0x6F/0x6E flags | **否**（Layer 1 不碰 PCH；需额外 I/O region） | 非标准 | 可行：sysfs |
| GEN 可写性 | **否**：只能写测试 | 否 | 否（需授权写测试） |
| 板级 net | 否 | 否 | 否（需 boardview/万用表） |

**建议的分层**：

1. **AML（安全门，必须）**：`_OSI("Darwin")` + `CondRefOf(\LPCB/\PCHS/\PCHL/\_SB.GADR/...)` +
   `\PCHS==\PCHL` + `\LPCB==0xFD000000` + `PADBAR` + GPCL 指纹 + PADCFG0 掩码 + `PADCFGLOCK` +
   `GEN` sanity/readback。它在本机实际寄存器上跑，fail-closed；不依赖 BIOS 字符串。
2. **Linux 只读 preflight（部署授权，建议）**：DMI 精确匹配 `G83/HR`/`A010D/0001`/`8.60`；
   DSDT SHA256 `b97a49fa…b44c`；`/proc/iomem` 有 `fd6a0000-fd6affff : INT34C5:00`；
   `gpe6F` 存在且 `gpe6E` unmasked；记录 PADBAR/PADCFG0/PADCFGLOCK/GEN 的只读值。
3. **macOS 用户态（仅观测，不可作身份门）**：`ioreg`/`system_profiler` 的 DMI 是 OpenCore
   注入值，不能证明真实机型；`E4RS` 也不能假设 `ioreg` 能直接读。观测需要 ACPI debug 通道
   或额外的 method 调用路径，二者都未证。

**不要做**：不要在 AML 里读 DMI/SMBIOS（ACPI 没有标准 SMBIOS 访问接口，本设计不发明）；
不要用 macOS 的 `product_name` 当身份；不要用 BIOS 版本字符串当唯一 guard（8.60/8.90 都可能被
用户升级/降级，而寄存器身份才是写安全的依据）。

---

## 8. 交给 D 的硬约束

- 用 `\LPCB`、`\PCHS`、`\PCHL`（root），不要用 `\_SB.` 前缀；`\_SB.GADR/GGRP/GNMB/GPC0/CAGS/ISME/GGPE` 才带 `_SB`。
- `E4G0` 的 `PADCFG0` 掩码只接受 E4；E16 必须另写 `E16G0`，不能复用。
- 写前完成第 3 节 0-11；写只用 1-bit `E4EN` + `DWordAcc`；写后按 `GEN_after == (GEN_before & 0xFFFFFFEF)` 读回。
- 失败码与 F v2 的 0x01-0x0D 对齐；0x0E/0x0F/0x10 为本文新增（PADBAR/PADCFGLOCK/GEN sanity），0x07 并入 0x08。
- 不定义 `_L6F`，不写 PCH `GPE0_EN/STS`，不写 `HOSTSW_OWN/PADCFG0/PADCFG1`，不 mask E16。
- Layer 1 的“成功”只能由 `E4RS` + 读回 + 无回归证明；不要用 storm 速率证明（C 下不可观测）。

**本文不证明**：GEN 可写、S0ix 后不重写、macOS `_INI` 顺序、E4/E16 板级 net、其它 0x6F 源已枚举。
