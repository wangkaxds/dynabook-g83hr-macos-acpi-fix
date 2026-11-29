> **SUPERSEDED (2026-11-28):** this early summary was corrected by later phases.
> The final result is a GPP_E_4 orphan GPIO GPE, not the early PCIe WAKE# /
> firmware-defect hypothesis. Read `CORRECTIONS.md` and `errata/ERRATA-20261129.md`.

# 假设与判定

## H1（主假设，保留）固件处理链不清 GPIO STS
- 支持：`_L6F`/`AL6F`/`P*L6` 全部只 Notify + `CAGS`/`SHPO`；`ISME` 只读 STS/GEN，从不写。
- 支持：电平触发 GPE + 计数 360/s 恒定，符合"源常真→立即重入"。
- 反对：无（未发现任何写 STS 的 AML）。
- 缺失：GPIO STS 实测值。
- 预测：若读 GPIO STS，对应 pad 位应为 1 且 GEN 为 1。
- 验证：只读 GPIO 社区寄存器（见 EXPERIMENT_PLAN）。
- 置信度：**高**

## H2（保留）源头是 SD 读卡器/RP#8
- 支持：`00:1c.0` 与 `57:00.0` 均 D3 + PME-Enable+；`AL6F` 里 PSW2→RP08 分支正好对应。
- 反对：PME 状态位当前为 `PME-`（未断言），说明此刻没有 PME pending。
- 缺失：RP#8 的 WAKE# / 卡检测对应的 GPIO pad 号与电平。
- 预测：拔掉 SD 卡后风暴速率应显著下降或停止。
- 验证：需用户物理拔卡（**需授权**）。
- 置信度：**中**

## H3（已削弱）平台特性：PCIe 设备主动唤醒
- 支持：多端口 PME 武装。
- 反对：PME MSI 计数≈0；`_PRW` 无 0x6F；风暴速率极端恒定，不像真实热插拔事件。
- 置信度：**低**

## H4（已排除）Linux 特有缺陷
- 反证：AML 完全一致，macOS 同样爆发；Linux 只是计数更快。
- 置信度：**已排除**

## H5（已排除）EC 与 0x6F 耦合
- 反证：dmesg 明确 `EC: GPE=0x6e`；0x6E 速率 ~21/s 且平稳，与 0x6F 的 360/s 无关。
- 置信度：**已排除**（除非后续发现 EC 写 GNVS 触发使能）

## H6（待查）`disabled` 瞬态来自 ACPICA 错误路径
- 支持：出现过一次持续 ≥10 s 的计数冻结。
- 缺失：内核源码级确认（交由电脑端）。
- 置信度：**待定**
