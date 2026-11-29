# 与 soimy 的技术交流包

这是为 `soimy/dynabook-g83hs-acpi-fix` 维护者准备的中文资料包，也可供其他
G83/HR ↔ G83/HS、Linux ↔ macOS 研究者参考。

## 内容

- [`../exchange/soimy-20261128/README.zh-CN.md`](../exchange/soimy-20261128/README.zh-CN.md)
  — 机型/固件差异、ACPI 调用链、E4/E16/GPE6F/EC6E 寄存器、Linux/macOS 实验、
  macOS 移植与单机结果、未解决问题、合作方向。
- `register-table.csv`、`experiment-matrix.csv` — 机器可读对照表。
- `data/` — GPE 快照、storm 时间线、Phase 8 采样、ACPI 设备表。
- `src/` — Layer 1 SSDT 源码/AML、零写探针 ASL。
- `INDEX.csv`、`SHA256SUMS.txt` — 文件索引与校验。

## ZIP

该目录会打包为 `soimy-exchange-20261128.zip`，作为研究资料 release 的附件公开。
公开下载：<https://github.com/wangkaxds/dynabook-g83hr-macos-acpi-fix/releases/download/research-20261128/soimy-exchange-20261128.zip>

## 边界

- 不包含私人邮件/通信内容；只保留技术摘要。
- 不包含序列号/UUID/MAC、完整 EFI/config、BIOS/OEM 固件、完整 OEM ACPI 表。
- 文档 CC BY 4.0，代码 MIT；soimy 仓库以其 MIT 许可证为准。
- 不自动发送邮件；由用户决定如何分享。
- 这是研究资料，不是通用修复或安装授权。

## 建议的交换问题

1. G83/HS 8.90 的 ACPI 表 hash 与 `_L6F/AL6F/GGPE` 短 excerpt（不传完整表）。
2. 同 boot 的 E4/E16 PADCFG0/1、STS/GEN、HOSTSW_OWN、PAD_OWN、MISCCFG、
   PMC `GPIO_CFG.DWx`。
3. PCH `0x186D/0x187D` 的同 boot 值、`gpe6F` flags、`dmesg`。
4. resume 后 GEN 是否被重写；sleep/wake 的计数。
5. 独立复现：同一只读矩阵在 8.90 Linux 与 8.60 macOS 上的差异。
6. 是否有 boardview/FFC/continuity 能命名 E4/E16 的板级 net。
