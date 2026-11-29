# 研究状态

## 已完成
- [x] Phase 0 控制通道接管（HID 键盘 + RNDIS + TCP 回传，自建任务队列 RPC）
- [x] Phase 1 现场取证：dmesg / journal / interrupts / 全 GPE / PCI / 唤醒表
- [x] 风暴速率量化（360/s，双窗口交叉验证）
- [x] ACPI 表全量导出 + SHA256 + ASL 反编译（DSDT/SSDT2/SSDT5）
- [x] `_L6F` 调用链还原与死路确认
- [x] `_PRW` 全表扫描（确认 0x6F 无传统唤醒源）
- [x] PCIe PME 武装状态采集
- [x] 首次诊断包完整性核对

## 未完成（需授权或需离开现场）
- [x] E1 只读寄存器采样：**已执行**，发现 legacy I/O GPE 块非活寄存器（见 E1_RESULTS.md）
- [ ] GPIO 社区 STS/GEN 采样 → 定位 pad（受"禁止盲扫 MMIO"约束，未取得）
- [ ] 拔卡对照实验（E2，需用户物理操作）
- [ ] ACPICA 源码级核对 `disabled` 路径（交电脑端）
- [ ] macOS 补丁实现与验证（交电脑端）

## 已知风险/限制
- 手机 → 电脑 的 TCP 不通（Android 多路由表策略），只能电脑反连手机；
  大文件回传走 `tar | nc`，注意单连接空闲 4 s 会被 `-w 4` 截断，长任务需落盘后再取。
- 本目录证据均为只读采集，未对目标机做任何写操作。

## 关键路径
- 原始证据：`raw/`
- ASL：`acpi/`
- 时间序列：`raw/linux/20_storm_timeline.txt`、`raw/linux/21_long_timeline.txt`
