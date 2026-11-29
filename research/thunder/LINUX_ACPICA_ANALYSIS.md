# Linux / ACPICA 行为分析（现场实测部分）

## sysfs 字段语义（`/sys/firmware/acpi/interrupts/gpeXX`）

格式：`<count>  [EN]  <enabled|disabled>  <unmasked|masked>`

| 字段 | 含义 | 本机实测 |
|---|---|---|
| count | 该 GPE 被分发的次数（每触发一次 SCI 计数一次） | 1,363,351（持续增长） |
| `EN` | 该 GPE 当前被硬件使能（enable register 位）的可读标记 | 0x6E 有 `EN`；0x6F 无 |
| enabled/disabled | 软件层面该 GPE 是否处于使能态 | 0x6F 偶发 `disabled`，绝大多数 `enabled` |
| unmasked/masked | 软件 mask 状态 | 两者均 `unmasked` |

**关键点（此前误判处）**：
`unmasked` 只表示未被软件 mask，**不等于 enabled**；
`disabled` 也不能推出"风暴已停止"。判断风暴必须看 **计数增速 + SCI 增速**。

## 实测行为

1. 240 点 @0.5 s 采样：232 点 `enabled`，1 点 `disabled`，其余为表头/EC 行。
2. 长采样 177 点 @1 s（176 秒）：**0 次** `disabled`，计数 1,341,333 → 1,404,494（≈359/s）。
3. 早期出现过一次 `disabled` 且计数 **冻结 ≥10 s**，随后自行恢复 → **存在偶发的禁用-恢复循环**。

## 结论

- Linux **没有** 提供稳定的风暴抑制；风暴在 Linux 上同样成立（甚至更快：360/s vs macOS 300–345/s）。
- `disabled` 是瞬态状态，不是"系统把问题解决了"。
- ACPICA 中导致该瞬态的具体代码路径（GPE 处理失败/重试/使能引用计数）
  **本轮未做源码级核验**，按分工留给电脑端。

## 与 macOS 的差异

| 项 | Linux | macOS（历史报告） |
|---|---|---|
| SCI 速率 | ~360/s | 300–345/s |
| 处理者 | `_L6F`（ACPI 方法） | `_L6F` |
| 处理结果 | 空转（不清源） | 空转（不清源） |
| 系统表现 | 计数器飞涨、CPU 软中断开销 | kernel_task 108–130%、发热 14–15 W |

差异只在"谁来承受这个风暴"，**AML 行为完全一致** → 根因在固件，不在 OS。
