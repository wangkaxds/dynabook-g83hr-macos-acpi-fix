# G — 发布审计（隐私 / 版权 / 可发布性）

> **Current status (2026-11-28):** the candidate is 1071 B, 41/41 static,
> 25/25 logic; Layer 1 (`E4RS=0x00`) and Layer 2a were executed on the
> maintainer's unit. Any NO-GO/stale count below is historical, not the current
> single-unit status. See `evidence/phase8/` and `research/phase9/`.


> **Phase 8 update (2026-11-28):** 候选已在维护者机器上执行（Layer 1
> `E4RS=0x00`；Layer 2a 无 0x6F storm）。下文的“NOT DEPLOYED”是 Phase 7
> 快照，不是当前测试机状态。见 `evidence/phase8/`。

> **Snapshot note (post-audit):** this audit was taken at 18:30 while the tree
> was still changing. The M/L defects below were fixed (768 B, 41/41, 23/23,
> 183-row manifest, t3 log unignored, license scope clarified). See
> `PUBLICATION-MANIFEST.md` for the final state.

> **快照：** 2026-11-28 18:36（本地）。工作区在审计期间被其他 agent 持续修正；
> 本报告只对**该快照**负责，push 前按 §5 复跑。
> **范围：** 将进入公开仓库的全部文件（排除 `.git/`、`_internal/`、`.upstream/`）。
> **方法：** 全树模式扫描（不输出命中值）、`verify_manifest.py`、`build/SHA256SUMS`、
> 离线重编译/测试、manifest 与归档抽样对照。
> **结论：** **无 H 级阻断；3 项 M、3 项 L/PENDING。** 候选本身仍为
> **EXPERIMENTAL — NOT DEPLOYED**。

## 1. 结论表

| # | 检查项 | 结果 | 依据 |
|---|---|---|---|
| 1 | Secrets / PII | **PASS\*** | 无原始 serial/USB serial/MAC/个人邮箱/本机路径；**M1**：TSV 的 20 行 source 含完整 boot UUID |
| 2 | Git metadata | **PASS** | `_internal/`、`.upstream/`、归档已忽略；无 >5 MB；无 symlink；LF；`.gitattributes`、`publish.sh +x` 已补 |
| 3 | Copyright / licensing | **PASS** | 上游 MIT 归属 + 全文；`experiments/LICENSE` 已限定为脚本 MIT、文档 CC BY；无 PDF/BIOS/第三方二进制 |
| 4 | Claims | **PASS** | 候选 EXPERIMENTAL；board-net/GEN-writable/archive-as-recovery 均明确否定；681 B/39/16 可复现 |
| 5 | PUBLICATION-MANIFEST | **FAIL** | 本文件已生成；但 TSV 的 20 行 source 不可解析且泄露 boot UUID（M1），F 报告计数过期（M2），TSV 覆盖声明过宽（M3） |
| 6 | Publish readiness | **FAIL (PENDING)** | 内容齐全；无 initial commit/tag、无 CI（PENDING） |

\* PASS 指“没有机器身份/凭据泄露”；M1 是 boot UUID（临时标识）与可复现性问题，单独列出。

## 2. 逐项证据

### 2.1 Secrets / PII — PASS（M1 除外）

- 扫描全部公开文件：未发现系统/基板序列号、指纹 USB 序列号、MAC、个人邮箱、手机卷标、
  MSDM/Windows key 或已知 token 的原文；命中值不在本报告重复。
- `manifests/redact.py` 不再内置 token 表，`REDACT_TOKENS` 为可选私有映射；
  `python3 -m py_compile` 通过。
- `manifests/verify_manifest.py` 已扩到 `research/ experiments/ evidence/ audits/ errata/
  agents/ docs/ src/ build/` 与根文件；UUID 只打印前 8 位。当前
  `OK: 183 files verified`。
- `/Users/` 只出现在正则定义（`manifests/redact.py`、`manifests/verify_manifest.py`、
  `scripts/normalize_build.py`）；`agents/A-ARCHIVE-RECOVERY.md` 的 boot-id 前缀已改为
  `<BOOT_ID>`。
- **M1：** `manifests/PUBLIC-FILES.tsv` 有 20 行 `source_path` 使用**完整 boot UUID**
  （`e3b3-<BOOT_ID>-…`，值不在本报告重复），而归档目录名是 8-hex 短前缀
  `e3b3-<prefix>-…`。两个问题：① 按 brief 应写 `<BOOT_ID>`；② 路径不存在，
  `cp "$ARCHIVE/$src"` 对 20 行失败。
- 无 full ioreg / SysReport / EFI / `config.plist` / BIOS binary / MSDM；`build/*.aml`
  是 681 字节候选，不是固件。

### 2.2 Git metadata — PASS

- `git check-ignore`：`_internal/`、`.upstream/` 命中 `.gitignore`；归档/缓存已覆盖。
- `experiments/e3b2/t3-full-stdout.log` 已用 `!` 例外解除忽略（`.gitignore:22`），
  manifest 文件不会再在干净 clone 中缺失。
- 最大文件 `experiments/e3b3/run/e3b3.json` 212 KB；仓库 3.8 MB；无 >5 MB。
- 无符号链接；文本 LF；`.gitattributes` 设 `* text=auto eol=lf`、`*.aml binary`。
- `scripts/publish.sh` 已 `+x`；`scripts/build.sh` 的 `IASL` 改为 `command -v iasl`。

### 2.3 Copyright / licensing — PASS

- 上游 `soimy/dynabook-g83hs-acpi-fix`（MIT，© 2026 Shen Yiming，commit `60c2af99…`）
  在 `NOTICE.md`、`UPSTREAM.md`、README 中归属；`NOTICE.md` 现含完整 MIT 文本。
- 本项目代码 MIT（`LICENSE`），文档 CC BY 4.0（`LICENSE-DOCS.md`）。
  `experiments/LICENSE` 已明确：仅 probe/sampler 脚本 MIT，目录内文档 CC BY 4.0。
- ACPI 摘录仅 258 行（`evidence/acpi/DSDT-EXCERPTS.md`），有 DSDT/SSDT5 hash 与行号；
  未发布完整表；MSDM 行从 `evidence/acpi/TABLE-HASHES.txt` 删除。
- Intel TGL-LP PDF、服务手册 PDF、OpenCore/Lilu/WhateverXe/ACPICA、vendor BIOS/驱动
  均未再分发；`.upstream/` 被忽略。
- 未发现对第三方材料的再许可。

### 2.4 Claims — PASS

- **候选状态：** README、README.zh-CN、SECURITY、`docs/installation/CANDIDATE-NOT-FOR-INSTALL.md`、
  `src/acpi/SSDT-G83HR-E4INI.dsl`、CHANGELOG 均标 **EXPERIMENTAL — NOT DEPLOYED**。
- **Board net：** `README.md`、`docs/architecture/OVERVIEW.md`、`research/SUMMARY.en.md`
  明确 “not proven board nets / board net is unknown (L3)”。
- **GEN writable：** `README.md:166` 明确 `PADCFGLOCK=0` 不证明可写；
  `research/SUMMARY.en.md:73` 列为未证明。
- **Archive-as-recovery：** `docs/recovery/RECOVERY-MEDIA-GAP.md:3`、
  `research/phase6/ARCHIVE-INFO.md:62` 明确否定；无 bootable C medium。
- **离线结果可复现：** `iasl` 20260930 → 681 bytes、0 errors、0 warnings、6 remarks；
  `check_candidate.py` 41/41；`simulate_guard.py` 16/16；`build/SHA256SUMS` 全部 OK。
- 未发现 “stable/verified/safe to install” 用于候选；旧 514/36/13 计数已从
  `RESUME-HERE.md`、`README.zh-CN.md`、`CHANGELOG.md`、`tests/README.md` 清除。

### 2.5 PUBLICATION-MANIFEST — FAIL（M1/M2/M3）

- `PUBLICATION-MANIFEST.md` 已生成：发布树、redacted、not-published、archive→public 映射、
  原始/公开 hash caveat、剩余缺口、checklist。
- `manifests/PUBLIC-FILES.tsv`：183 行、183 唯一；129 `copy`、52 `rewrite`、2 `excerpt`；
  可解析的 109 个 `copy` 中 57 个逐字一致、52 个含替换。
- **M1**（见 2.1）：20 行 source 含完整 boot UUID 且不可解析。
- **M2：** `agents/F-PUBLIC-RESEARCH-ARCHIVE.md:8` 仍写 “184 manifest entries”、
  `:135` 写 “184/184 hashes OK”；当前 183 行、verifier 为 183/183。
- **M3：** `manifests/README.md:3` 声称 “every published file”，但 TSV 只覆盖 183/232：
  缺 `agents/A|B|C|E|G`、`research/SUMMARY.en.md`、`src/tools/README.md`、
  `.github/PULL_REQUEST_TEMPLATE.md`、根文档与 `PUBLICATION-MANIFEST.md`。
  应改为 “archive extraction subset”，或补列；repo 全量以本 manifest 为准。

### 2.6 Publish readiness — FAIL（PENDING）

| 项 | 状态 |
|---|---|
| README（EN/zh）、LICENSE、LICENSE-DOCS、NOTICE、SECURITY、CONTRIBUTING | PASS |
| Issue templates（bug/hardware/research）+ PR template | PASS；均含 redaction/safety 检查 |
| PUBLICATION-MANIFEST | PASS（本次生成） |
| Secrets/PII | PASS（M1 单独处理） |
| 大小限制（>5 MB） | PASS（3.8 MB；最大 212 KB） |
| `.gitignore` / `.gitattributes` / 执行位 | PASS |
| initial commit + `v0.1.0-alpha.1` tag | **PENDING**：无 commit、无 tag |
| CI（secret/link/hash check） | **PENDING**：无 `.github/workflows` |
| agents D/H 报告 | **PENDING**：当前 A/B/C/E/F/G；H 仍被 RESUME/CANDIDATE 链接 |

## 3. 缺陷清单

| 级别 | 路径 | 缺陷 | 修复 |
|---|---|---|---|
| M1 | `manifests/PUBLIC-FILES.tsv`（20 行，含 `evidence/usb/06CB-00D4-descriptors.txt`） | source 含完整 boot UUID 且路径不存在 | 改用稳定 bundle 别名（如 `e3b3-run-20261128T233316Z`）+ 私有映射；不要把 UUID 写进公开 TSV |
| M2 | `agents/F-PUBLIC-RESEARCH-ARCHIVE.md:8,135` | 184 entries / 184 hashes 过期 | 改为 183/183 |
| M3 | `manifests/README.md:3` | “every published file” 与 183/232 不符 | 明确 TSV = archive subset，全量见 `PUBLICATION-MANIFEST.md` |
| L1 | `scripts/build.sh:28`、`build/SHA256SUMS` | namespace-check 依赖私有 ACPI；干净 clone 只能跳过并 hash 旧 JSON | 文档说明，或把 namespace-check 标为可选/不纳入 SHA256SUMS |
| L2 | 仓库根 | 无 CI；无 tag | 加最小 workflow（verifier + build hashes）或在 README 声明不提供 CI；打 tag |
| L3 | `manifests/PUBLIC-FILES.tsv` + `verify_manifest.py` | 工具脚本自身被 hash；任何编辑都会使 TSV 失败 | 编辑后重生成 TSV hash；在 README 写明顺序 |
| P1 | `agents/D-*`、`agents/H-*` | 未生成 | push 前生成，或删 `RESUME-HERE.md:26` / `CANDIDATE-NOT-FOR-INSTALL.md:36` 的链接 |

## 4. Must fix before push

1. **M1**：移除 TSV 中 20 行的完整 boot UUID，并让 source 可解析（或明确私有映射）。
2. **M2**：把 F 报告的 184 改为 183（entries 与 hashes 两处）。
3. **M3**：收窄 `manifests/README.md` 的“every published file”声明，指向本 manifest。
4. **P1**：生成 D/H 报告或删除悬空链接。
5. 打 initial commit + `v0.1.0-alpha.1` tag；决定是否加 CI（L2）。
6. 任何 TSV 编辑后重跑：
   `python3 manifests/verify_manifest.py && shasum -a 256 -c build/SHA256SUMS`。

## 5. 复跑命令

```bash
cd "$HOME/Documents/dynabook-g83hr-macos-acpi-fix"
python3 manifests/verify_manifest.py          # 当前 183/183
shasum -a 256 -c build/SHA256SUMS              # 当前全 OK
git status --ignored --porcelain               # 只应剩 _internal/、.upstream/
git ls-files --others --exclude-standard | wc -l
```

## 6. PENDING

- D（实现）与 H（独立 red-team）报告；README 只链接 `agents/` 目录，RESUME/CANDIDATE
  已链接 H。
- GitHub 远端设置：private vulnerability reporting、branch protection、tag 签名/发布说明。
- 未对归档本体做全量 7595 文件复核；抽样为 57 个 copy 行逐字一致、52 行含替换
  （占位符已核对，未全量逐字证明）、20 行 source 不可解析（M1）。
