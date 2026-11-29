# E1 结果：GPE/GPIO 寄存器只读采样（2026-11-28）

## 目标
用只读方式读取 ACPI GPE0 状态/使能寄存器，确认 GPE 0x6F 的 STS 是否常置位，
并据此定位对应 GPIO pad。

## 执行（全部只读，未写任何寄存器）

1. `/proc/ioports` 显示 `ACPI GPE0_BLK 1860-187f`（32 字节）。
2. 经 `/dev/port` 读取 0x1860..0x187F，做 400 次连读。
3. 同时刻读取 sysfs 计数做交叉验证。

## 结果

### 端口块是静态的（非活寄存器）
400 次读取返回值**完全一致**：
```
0000000000000000000000000080000000000000000000000000000046620800
```
同期 `gpe6F` 计数：1,404,494 → **1,868,711**（仍在 360/s 增长）。

→ 结论：**该 I/O 窗口不是活着的 ACPI GPE 寄存器**。
Tiger Lake 的 ACPI PM 实际由 PMC 提供（MMIO），legacy I/O 解码只是摆设/影子。

### 因此无法从该路径确认 STS
- GPE 0x6F 按该块布局应位于 offset 0x18 bit15 → 读出 0。
- EC 的 GPE 0x6E（已知正常工作、21/s）读出同样为 0。
  **连"肯定在工作"的 GPE 都读不到** → 证明读取路径无效，而非"位未置位"。

## sysfs 侧一个值得注意的细节

```
gpe6F   1868711   STS enabled   unmasked     ← 没有 EN 标记
gpe6E    119155   EN  enabled   unmasked     ← 有 EN 标记
```
0x6F **没有 `EN` 标记**，说明 ACPICA 认为该 GPE 的硬件使能位未置；
但计数仍以 360/s 增长。二者矛盾，指向：
- 要么 `EN` 标记语义与我方理解不同；
- 要么该 GPE 的 dispatch 走的不是常规使能路径。

**此项需内核/ACPICA 源码级核验，按分工交由电脑端**（见 MACOS_HANDOFF.md）。

## 未达成
- ❌ 未能读出 GPIO 社区 STS/GEN，未定位到具体 pad。
- 原因：GPIO 社区 MMIO 基址由 P2SB 提供，`/proc/iomem` 未导出；
  在禁止盲扫 MMIO 的约束下无法安全取得。

## 若要继续，需要以下之一（按优先级）
1. 内核侧导出 ACPICA debug 层（`acpi.debug_layer=0x8` 之类），可打印 GPE 分发；
2. 从 `pinctrl-tigerlake` 的 `/sys/kernel/debug/pinctrl/INT34C5:00/pins`
   （已采集，277 pin，含 pad 配置值）反推，但该文件不含 STS；
3. 在 macOS 侧直接实验：对 `_L6F` 涉及的 pad 尝试 RW1C 清零并观察 SCI 速率。
   **这是最省事的验证路径**，且可在 OC 配置里整体回退。

## 安全声明
本轮仅执行了 `/dev/port` 读与 sysfs 读，**没有任何写操作**，
未修改寄存器、未重启、未触碰 BIOS/EFI/分区。
