# thunder-research

> **Public selection (Phase 9).** This directory preserves the original THUNDER
> notes and the read-only Linux captures, after redaction. Full OEM ACPI tables,
> BIOS binaries and the phone-control scripts are **not** redistributed; see
> `raw/acpi/README.md` and `../evidence/acpi/`. The original text below is kept
> as a historical record; paths/device names have been sanitized where needed.
> **Read `CORRECTIONS.md` first** — several early claims were superseded.

Project THUNDER 现场取证目录（由手机端 DSH 在目标机 SystemRescue 上采集并回传）。

- 采集时间：2026-11-28 UTC
- 目标：dynabook G83/HR，BIOS 8.60，i7-1165G7 (Tiger Lake)
- 现场系统：SystemRescue，Linux 6.18.60-1-lts
- 采集方式：手机 USB HID 键盘下发命令 + RNDIS TCP 反向回传，全程只读

目录：
- `EXECUTIVE_SUMMARY.md`  结论速览（先读 CORRECTIONS.md）
- `ROOT_CAUSE_ANALYSIS.md` 根因与证据链
- `ACPI_METHOD_ANALYSIS.md` `_L6F`→`AL6F`/`P0L6..P3L6` 固件逻辑
- `HARDWARE_MAPPING.md`    GPE/GPIO/PCIe 映射
- `LINUX_ACPICA_ANALYSIS.md` sysfs 字段语义与内核行为
- `HYPOTHESES.md`          假设与排除
- `EXPERIMENT_PLAN.md`     待授权实验
- `MACOS_HANDOFF.md`       交接给电脑端 OpenCode
- `RESEARCH_STATE.md`      进度与待办
- `raw/`                   原始日志、ACPI 表、时间序列
- `acpi/`                  ASL 反编译结果
- `SHA256SUMS`             校验
