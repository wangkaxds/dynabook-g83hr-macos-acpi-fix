# GPE 0x6F 根因修复设计（E3 后候选）

> **SUPERSEDED (2026-11-28):** E3b round-2 shows `PSW2` (GPP_F_4) has `STS=0/GEN=0`;
> the actual candidate is **GPP_E_4** (`0x000E0004`), and B1 is currently **NO-GO** pending
> E16/level/latch/GEN-lock/S3 checks. **Do not install this design.** See
> `E3B-INVESTIGATION/13-E3B-COMPREHENSIVE-AUDIT.md` and `07-REPAIR-OPTIONS.md`.
>
> 状态：**仅设计，未安装、未写任何寄存器**。
> 前置：E2/E3 结果确认 `PSW2` 的 `group/pin`、`STS=1`、`GEN=1`、`ISME=1`，且 Phase B（拔卡）后消失。
> 底层 `GEN=0` 写入必须**单独授权**；本文件不构成执行授权。

---

## 0. 先决条件

1. E3 明确：
   - `PSW2 != 0`，`group/pin` 已知；
   - 对应 GPIO `STS` bit = 1，`GEN` bit = 1；
   - `(group, pin>>5)` 不命中 `GEI0..2/GED0..2`（非 direct）；
   - Phase B 拔卡后该 pad 的 `STS/GEN` 归零或候选消失。
2. `PCHS/LPCB/GPCL` 已确认，`GEN` 地址由脚本计算并在 `/proc/iomem` 中为 ACPI NVS/MMIO，不在 System RAM。
3. 用户单独授权“对 `PSW2` 的 GPIO `GEN` 位做一次 read-modify-write”。
4. 已备份当前稳定 EFI/config：`Backups/stable-hardmask-20261127-1938/`（config SHA `469ccc87…`）。

如果 E3 显示 `PSW2==0`、`ISME=0` 或候选是别的 pad，**不要**套用本方案；按实际 pad 替换 `PSW2`/目标，或回到 E2/E3 继续定位。

---

## 1. 当前 macOS 基线（必须记住的第二个变量）

稳定 config `469ccc87…` 里，0x6F 相关的不止硬屏蔽：

| 补丁 | 状态 | 作用 |
|---|---|---|
| `GGPE` fallback `0x6F`→`0x69` | **启用** | 非直接 pad 的 `_PRW`/GPRW 返回 0x69，走 `_L69` |
| `_L6F`→`XL6F` | **启用** | OEM `_L6F` 不再被调用；当前无 `_L6F` handler |
| RP03/04/05/08 `_PRW`→`XPRW` | **启用** | 配合 `SSDT-G83-RPWAKE` 抑制 macOS GPIO wake |
| `SSDT-G83-GPEMASK/L6FHPME/L6FMASK` | 禁用 | 历史实验，不在基线 |

Linux E2/E3 是**未打补丁的固件**，`gpe6F` 是原始 0x6F；macOS 的 `GGPE` 已被改成 0x69。E3 识别的是**硬件 pad**（OS 无关），但 macOS 对照实验必须把 `GGPE` 补丁当常量。

> **不能假设**“恢复 `_L6F` 后 0x6F 风暴一定复现”：如果风暴源走 `GGPE` fallback，它可能已被 #20 导向 0x69。必须做 §4 的控制实验。

---

## 2. 方案 A（推荐）：新增 `_L6F` 包装器 + 定向清 `PSW2` 的 `GEN`

### 2.1 原理

- 0x6F 是 level-triggered；OEM `AL6F` 对 `PSW2` 调 `ISME → SHPO → Notify(RP08) → CAGS`。
- `CAGS` 只写 GPIO `STS`（RW1C），**不写 `GEN`**；源持续断言时，STS 清完立刻重置。
- 清 `PSW2` 的 GPIO `GEN` 位后：
  - GPIO 事件不再向 PCH GPE 0x6F 传播；
  - 读卡器数据功能不受影响；
  - SD 卡唤醒被禁用（用户已接受“禁读卡器 wake、保留数据”）。

### 2.2 与现有硬屏蔽的关系

- 保留现有 `_L6F`→`XL6F` 重命名（OEM `_L6F` 不再被调用）。
- 新增 SSDT 定义 `\_GPE._L6F`，它是命名空间里唯一的 `_L6F`；ACPICA 会因它存在而重新 auto-enable GPE 0x6F。
- 包装器复刻 OEM `_L6F` 的完整链：
  - `AL6F()`（OEM，处理 PSWP/WLWK/WWKP/PSW2）；
  - `CPRT==1` 时 `P0L6..P3L6`（OEM，处理 PEG0..PEG3）；
  - 最后 `GEN0(PSW2)`。
- 不需要重命名 OEM `AL6F`；比“`AL6F` 包装器 + SSDT5 rename”少一个变量。

### 2.3 SSDT 源码

已写入：`Sources/ACPI/SSDT-G83-GEN0.dsl`

关键结构：

```asl
Method (GEN0, 1, Serialized)
{
    If (LOr (LEqual (Arg0, Zero), LEqual (Arg0, 0xFFFFFFFF))) { Return (Zero) }
    Store (\_SB.GGRP (Arg0), Local0)
    Store (\_SB.GNMB (Arg0), Local1)
    Store (ShiftRight (Local1, 0x05), Local4)
    Store (\_SB.GADR (Local0, 0x05), Local3)
    If (LNotEqual (And (Local3, 0xFFFF), 0xFFFF))
    {
        OperationRegion (GPPX, SystemMemory,
            Add (Local3, Multiply (Local4, 0x04)), 0x24)
        Field (GPPX, AnyAcc, NoLock, Preserve)
        {
            STSX, 32,
            Offset (0x20),
            GENX, 32
        }
        And (GENX, Not (ShiftLeft (One, Mod (Local1, 0x20))), GENX)
    }
    Return (Zero)
}

Scope (\_GPE)
{
    Method (_L6F, 0, NotSerialized)
    {
        If (CondRefOf (\_GPE.AL6F)) { \_GPE.AL6F () }
        If (LEqual (\CPRT, One))
        {
            If (LAnd (LEqual (\SGGP, One), CondRefOf (\_GPE.P0L6))) { \_GPE.P0L6 () }
            If (LAnd (LEqual (\P1GP, One), CondRefOf (\_GPE.P1L6))) { \_GPE.P1L6 () }
            If (LAnd (LEqual (\P2GP, One), CondRefOf (\_GPE.P2L6))) { \_GPE.P2L6 () }
            If (LAnd (LEqual (\P3GP, One), CondRefOf (\_GPE.P3L6))) { \_GPE.P3L6 () }
        }
        \_SB.GEN0 (\PSW2)
    }
}
```

语法编译已通过：

```bash
iasl -p /tmp/SSDT-G83-GEN0.aml Sources/ACPI/SSDT-G83-GEN0.dsl
# 0 Errors, 0 Warnings, 1 Remark (方法内命名对象，OEM CAGS/ISME 同风格)
# AML 542 bytes
```

### 2.4 命名空间依据

- `PSW2` 在 DSDT 根作用域 `\PSW2`（GNVS 在 `Scope (_SB)` 之前定义），不是 `\_SB.PSW2`。
- `CPRT/SGGP/P1GP/P2GP/P3GP` 在根 `SANV`，也是 `\CPRT` 等。
- `GADR/GGRP/GNMB` 在 `\_SB`（DSDT 10375 起）。
- OEM `AL6F`/`P0L6..P3L6` 在 `\_GPE`。
- 包装器放 `\_GPE`，名字 `_L6F`；DSDT 的 OEM `_L6F` 已被重命名为 `XL6F`，不冲突。

---

## 3. OpenCore config 变更（E3 授权后）

1. **保留** `_L6F`→`XL6F` 硬屏蔽 Patch #21（`Enabled=true`）。它是本方案的前提：让 OEM `_L6F` 退出，给新 `_L6F` 让位。
2. **新增** `ACPI > Add`：`SSDT-G83-GEN0.aml`，`Enabled=true`。
3. **保留** `GGPE` fallback `0x6F`→`0x69` Patch #20 不变（控制变量）。
4. **保留** `RP03/04/05/08 _PRW→XPRW` 和 `SSDT-G83-RPWAKE` 不变。
5. `ocvalidate` 通过后再写入 EFI；写入前完整备份。

> 本方案不新增 `AL6F` 重命名；只加一个 SSDT。

---

## 4. 测试计划（单变量、可回退）

### Step 0 — 基线

- 当前硬屏蔽 config：SCI ~24–29/s（0x6E），`gpe6F` 静止。
- 记录 `pmset -g log`、功耗/温度、`kernel_task`。

### Step 1 — 控制实验：只有 `_L6F` 包装器，没有 GEN0

- 使用 `SSDT-G83-GEN0.dsl`，但**注释掉** `\_SB.GEN0 (\PSW2)` 这一行（或单独编译一个 `SSDT-G83-L6F-CTRL.aml`）。
- 保留硬屏蔽 Patch #21、GGPE Patch #20。
- 启动，测 3×10s：
  - `gpe6F` 是否复现 ~300–360/s？
  - SCI 是否升高？
- 结果解释：
  - 复现 → 0x6F 源不依赖 `GGPE` fallback；进入 Step 2。
  - 不复现 → #20 把源导向 0x69，或源已不在 0x6F；**不要**直接加 GEN0；先单独评估 #20（另一个单变量实验）。

### Step 2 — 加回 GEN0

- 使用完整 `SSDT-G83-GEN0.aml`（含 `GEN0`），其余不变。
- 启动，测 3×10s：
  - 预期 `gpe6F` ≈ 0/s，SCI ≈ 0x6E 的 21–29/s；
  - `kernel_task` 空闲，功耗/温度回到基线。
- 如果 `gpe6F` 仍高：
  - 确认新 `_L6F` 是否被调用（ACPI debug/`MethodCount`）；
  - 确认 `PSW2` 是否为目标 pad、`GEN` 写入是否生效（读回）；
  - 可能源不在 `AL6F` 的 4 个 pad 内，回到 E3。

### Step 3 — 功能回归

- SD 卡插入/拔出/读写（数据功能必须保留）。
- Wi-Fi、触摸板、电池、亮度、音频、USB、显示/Metal。
- 读卡器 wake 被禁用是预期；SD 卡数据不受影响。

### Step 4 — 睡眠/唤醒

- 先解决/确认 `kPMCPUAssertion`/`hostBridge.preventSleep`；GEN0 只针对 0x6F，不保证 S3。
- S3 ×3、冷启动/重启、合盖/开盖。

### 回退

- 任何时候失败：恢复 `Backups/stable-hardmask-20261127-1938/` 的 config/EFI；硬屏蔽基线立即恢复。
- 不刷 BIOS；不改内部 SSD。

---

## 5. 方案 B：设备 wake 禁用（备选）

如果 `GEN` 写入被 P2SB 锁定、或 GEN0 产生副作用：

- 在 `AL6F` 中移除 `PSW2` 分支，或把 `RPN2` 改成不匹配 8 的值；
- 或通过 `_PRW`/`_DSW`/`_S0W` 禁用 RP08/RTS522A wake；
- 保留读卡器数据。

风险：`AL6F` 不处理 `PSW2` 后，GPIO `STS` 可能仍由固件置位；如果 `GEN` 仍为 1，0x6F 可能继续。方案 B 通常需要与 `GEN=0` 或固件路由配合，单独用不一定够。

---

## 6. 方案 C：V8.90 BIOS

- 官方变更记录（2025-02-20）只列 USB-C 有线 LAN 启动稳定性、关机功耗、EC 5.30；**未提** GPE/GPIO/SD/0x6F。
- 第一轮静态分析（2026-11-27 23:40）：15MB `RCDATA "CAB"` 是加密/压缩容器；PE 启动路径的 PRNG-XOR 解密器只服务 224B `OPT`，15MB 直解负结果；**未取得 8.90 DSDT**。
- 第二轮探针（23:45）也全部为负：`DoUpdate` RTTI 无代码指针；`CreateProcessW` 只是通用 `cmd.exe` 步骤器；3 个启动缓冲区不是已确认 PE；PRNG 无第二处大缓冲区使用；`cek` 与 CAB 关系未证实。**停止，不再做无依据解密。**
- 因此 BIOS 更新不太可能是针对性修复，且当前无法做 ACPI 对比；不刷写，不把 BIOS 更新当默认方案。只有已装 8.90 的 `BIOS_Package` 残留或 SPI 只读 dump 才能继续。

---

## 7. 风险与未知

1. **`GEN` 写保护**：P2SB/GPIO 可能锁定；写入后必须读回确认。若写不进去，方案 A 失败，转 B/C。
2. **`PSW2` 不是源**：E3 未确认前不要套用；否则可能禁用错误的 wake。
3. **`GGPE` 补丁干扰**：Step 1 控制实验必须做；不能把“恢复 `_L6F` 后不复现”误判为“已根治”。
4. **SD wake 丢失**：用户已接受；数据功能必须验证。
5. **S3 独立**：0x6F 修复不等于 S3 修复；`hostBridge.preventSleep` 需单独调查。
6. **寄存器写入**：本设计不授权执行；必须单独确认地址/位/写安全性。
7. **`P*L6` 兼容**：包装器复刻了 OEM `_L6F` 的 P*L6 调用；如果 E3 显示 `CPRT`/`SGGP...` 与预期不同，先按实际值调整。

---

## 8. 一句话

**如果 E3 确认 `PSW2` 是持续断言源，最小根因修复是：保留 `_L6F→XL6F` 重命名，新增一个 `_L6F` 包装器复刻 OEM 链（`AL6F + P*L6`），最后清 `PSW2` 的 GPIO `GEN` 位；先用“去掉 GEN0 一行”的同一包装器做对照，证明风暴复现，再加回 GEN0 验证消失。**
