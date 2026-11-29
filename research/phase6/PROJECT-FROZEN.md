# PROJECT-FROZEN — Dynabook G83/HR GPE 0x6F 研究冻结报告

> **状态：PAUSED / FROZEN**
> **暂停决定时间：2026-11-29 00:45 UTC**（用户决定暂时停止调查）
> **归档生成时间：2026-11-29 00:45:58 UTC**
> 本文件是冻结记录；恢复入口见 `RESUME-HERE.md`；完整合成见 `E3B-INVESTIGATION/phase5/PHASE5-REPORT.md`。

---

## 1. 当前稳定方案

- **方案 C**（唯一可部署基线）：
  - ACPI Patch #16–#19：RP03/04/05/08 `_PRW` → `XPRW`（配对 `SSDT-G83-RPWAKE`）。
  - ACPI Patch #20：`GGPE` fallback `0x6F` → `0x69`（仍启用；不是 per-call）。
  - ACPI Patch #21：`_L6F` → `XL6F`，**不定义任何 `_L6F` handler**。
  - Boot-arg `-s0ixecwake`；S0ixStandby 相关配置。
  - config SHA256：**`469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893`**
  - 备份：`Backups/stable-hardmask-20261127-1938/`（`OC/`，**无 `EFI/BOOT`**）。
- 效果：0x6F 风暴消失（`GpeLastDispatched=110`=0x6E；`acpi-wake-gpe` 无 0x6F）。
- 代价：**未证明为零**；RP03/04/05/08 唤醒与 `_L6F`（TB4 热插拔）路径被移除；
  TB4/Wi-Fi/WWAN 唤醒、睡眠功耗、Wi-Fi 稳定性未测。

## 2. 已完成的研究成果

| 阶段 | 产出 |
|---|---|
| E2/E3/E3b/E3b-2/E3b-3 | 只读采集：SD 三阶段控制、GNVS/PADCFG、E16、PCH 直读、指纹、VOID |
| Phase 1–5 | 完整审计；`E3B-INVESTIGATION/00/01/06/11/13/17`；`phase3/`、`phase4/`、`phase5/` |
| 硬件解码 | E4/E16 PADCFG、STS/GEN、锁、ownership、MISCCFG、地址链（L1/L2） |
| 因果 | E4 → 2-tier → 0x6F → SCI → `_L6F` 循环（L2）；OS 派发速率（L2） |
| 暂停 | 5.499 s 通道门控（L1）；M1/M2 机制（L2/L3） |
| 指纹 | USB WBDI `06CB:00D4`，xHCI HS07/port 7（L1）；E4 不是其 IRQ/reset/power（L4） |
| 物理候选 | 触摸屏 detect ≈ 指纹 FFC sideband（弱）> 智能卡 detect > SATA/strap/NC（全 L3） |
| 修复设计 | B1/GEN0（NO-GO）、Layer 1/2/3（设计，NO-GO）、回滚计划（R1-） |
| 兄弟机型 | G83/HS `soimy/dynabook-g83hs-acpi-fix` @ `60c2af9909e46d0d44caf79f14fbec770bb59c2f`（L2 自报） |

## 3. 尚未解决的问题

1. **E4 板级网络未命名**（L3）；无 boardview/FFC/continuity/同 SKU 对比。
2. **5.499 s 暂停是 M1 还是 M2** 未判定（E3b-3 无 flags）。
3. **GEN 写语义**（本机 8.60）未测；SMM 是否重锁/trap 未知。
4. **S0ix/S3 resume 是否重写 GEN** 未测。
5. **macOS 是否执行 Layer 1 `_INI`**（Apple 调用点 L3）。
6. **E16 未来行为** 未定性；`STS=0` 不是安全。
7. **C 的成本**（TB4/Wi-Fi/WWAN/sleep power/Wi-Fi 稳定性）未测。
8. **恢复介质缺口**：无可启动 C 介质（见 §5）。

## 4. 归档

| 项 | 值 |
|---|---|
| 本地归档 | `<ARCHIVE>/` |
| SD 归档 | `<SD_VOLUME>/gpe-diag/archive/20261129T004558Z/` |
| 快照目录 | `snapshot/Hackintosh-Diagnostics/`（保留原结构） |
| SD 研究树 | `snapshot/SD-gpe-diag/`（SD `<SD_VOLUME>/gpe-diag/` 的研究内容；排除本轮 `archive/`） |
| 文件数量 | 项目 **7182** + SD 研究树 **413** = **7595**（源项目 7183，1 个 root-only 文件未纳入，见下） |
| 总大小 | **2.3G**（归档普通文件 apparent 合计 `2,417,558,248` 字节；最终值以 `ARCHIVE-INFO.txt` 为准） |
| SHA256 清单 | `SHA256SUMS.txt`（排除清单自身；覆盖快照全部 7595 个普通文件；2 个目录符号链接 + 2 个文件符号链接另见 `SYMLINKS.txt`） |
| 校验结果 | **7595/7595 通过，0 失败** |
| 未纳入 | `Backups/internal-pre-l6fmask-20261127-1827.plist`（`root:staff`，mode 700，当前用户不可读；未修改、未删除） |
| 压缩包 | `Hackintosh-Diagnostics-snapshot-20261129T004558Z.tar.gz`（gzip/tar 完整性校验见 `ARCHIVE-INFO.txt`） |
| 排除项 | `.DS_Store`、`._*` AppleDouble、缓存；**无凭据** |
| 版本历史 | 初版 2026-11-29T00:45:58Z（7181 文件；manifest `7d144ef0…`；tar `934f082c…`）→ 扩版 01:05–01:06:58Z（加入 SD 研究树，7594 文件；manifest `7e5b84e0…`；tar `045fd54b…`）→ 双副本复核 01:17:25Z。初版是最终版的严格子集，无数据丢失；同名文件已被最终版覆盖，特此记录 |
| 符号链接 | 4 个；其中 `Sources/LiluDev/Lilu.kext/Contents/Resources` 是**绝对路径**（指向 live 项目），归档对该链接不是完全自包含；其余 3 个相对链接正常 |
| 作废标记 | `E3B-INVESTIGATION/ERRATA-20261129.md`（明确标记 `PIN-IDENTITY.md` 的 4 处错误及历史错误结论；raw 原文保留以维持 66/66 清单） |

> **重要：研究资料归档成功，不等于已经建立可启动的 C 恢复介质。**
> 当前 SD 启动 EFI 是 pre-C（`92ce1a52…`）；C 备份只有 `OC/`、无 `EFI/BOOT`。
> 恢复研究后的第一优先级仍是建立并演练可启动 C USB（见 `RESUME-HERE.md` §15 / `phase5/NEXT-ACTION.md`）。

## 5. 仍然缺少的资料

- 完整、可启动、等价于 C 的 ESP（含 `EFI/BOOT/BOOTx64.efi`）双介质。
- USB test ESP + 回滚演练记录。
- NVRAM / boot-order 快照。
- 同 boot 的 `gpe6F` flags + dmesg（判定 M1/M2）。
- 同 boot 的 `GEI/GED` + PMC `GPIO_CFG.DW2`。
- 板级 boardview / FFC pinout / continuity。
- 同 SKU presence/absence 对比。
- EC firmware revision。
- macOS 侧 `_INI` 执行证据；S0ix resume 的 GEN 读回。
- Intel TGL-LP Vol1/Vol2 PDF **本体**（不在本机；档案保留精确引用位置与解码值，不含 PDF）。
- 1 个 root-only 文件：`Backups/internal-pre-l6fmask-20261127-1827.plist`（需 `sudo` 才能纳入）。

## 6. 下一阶段的恢复条件

1. 用户**书面**重新授权。
2. 先完成 **P0**：可启动 C USB + 一次回滚演练（通过标准见 `RESUME-HERE.md` §15）。
3. 任何写实验（T4a/GEN0/Layer）必须**单独**授权，且满足 `phase5/DECISION-MATRIX.md` 的 G3–G11。
4. 任何内部 ESP 变更前，必须有双介质 C 备份 + test ESP + 演练。

## 7. 当前系统未被修改的确认

本阶段（Phase 6）**只做**研究资料整理、普通文件复制、压缩、校验和报告编写。未执行：

- 任何寄存器/MMIO/PCI/EC 写；
- 修改 EFI、ACPI、SSDT、BIOS、EC、NVRAM；
- 安装任何修复程序/kext/SSDT；
- 创建或格式化启动介质；
- 新的硬件实验；
- 重启或关机；
- 大规模新资料检索。

现有的 C 配置、内盘 ESP、SD `EFI/`、`Backups/` 均未被本阶段修改。

## 8. 冻结声明

本项目自 **2026-11-29 00:45 UTC** 起进入 **PAUSED / FROZEN**。
不再进行新的技术调查、硬件实验或配置变更；等待用户未来重新授权。
所有历史失败、错误结论、作废数据均**保留**并标注状态（见 `RESUME-HERE.md` §13），未删除。
