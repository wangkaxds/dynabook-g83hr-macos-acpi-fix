# Phase 8 · Agent A — 恢复介质与 EFI 回滚审计

日期：2026-11-28 19:20。全程只读：未写任何磁盘/EFI/配置/NVRAM，未重启，未格式化。

## 0. 结论

**Layer 1：NO-GO。** 四条硬阻断：

1. **Gate 1 不成立**：`disk2` 是内置 SDXC 读卡器里的 31.3 GB FAT32 `OPENCORE` 卡，**不是**小米 9 的 `<PHONE_UEFI>`；USB 树中无任何小米设备。
2. **Gate 2 不成立**：手机不在，无法确认其 EFI 完整且 C-equivalent；SD 自身 EFI 仍是 **pre-C**（`92ce1a52…`）。
3. **Gate 5 不成立**：内部 ESP `disk0s1` 无法只读打开（缺 root），Layer 1 前的确切状态既拿不到也回滚不了；**Gate 4 需重启**，未获授权。

**有利新事实**：SD 上已有一份与 C 备份**逐字节相同**的完整 EFI 树
`<SD_VOLUME>/Backups/phase8-recovery-EFI/`（175/175 文件，config `469ccc87…`，OpenCore `9ef21f9d…`，`ocvalidate` 0 issues），可直接作手机 C-equivalent 源。**但它不是已装机、更未启动验证**，且见 §7 并发写入告警。

## 1. 设备身份（只读实测）

| 设备 | `diskutil` | 介质 / 协议 | 容量 | 卷 / 状态 |
|---|---|---|---|---|
| 内置 SSD | `disk0` → APFS `disk1` | `SAMSUNG MZVLQ256HAJD-00000`，NVMe / PCI-Express，内置 | 256.1 GB（256,060,514,304 B） | ESP `disk0s1` 209.7 MB，FAT32，**未挂载**，VolUUID `<UUID>` |
| SD 卡 | `disk2` / `disk2s1` | `Built In SDXC Reader`（`RealtekPCISDXCSlot`），Secure Digital，内置读卡器 | 31.3 GB（31,268,536,320 B） | `OPENCORE`，FAT32，挂载 `<SD_VOLUME>`，VolUUID `<UUID>`，已用 6.2 / 余 25.1 GB |
| 小米 9 UMS | **不存在** | USB MSC | ~34.4 GB | `<PHONE_UEFI>` **未连接** |

| 探测 | 结果 | 含义 |
|---|---|---|
| `diskutil info disk2` | `Built In SDXC Reader`；`Protocol: Secure Digital`；31,268,536,320 B | 是 SD；UMS 应为 `Protocol: USB`、~34.4 GB |
| `ioreg` | `RealtekPCISDXCSlot`，`"Physical Interconnect"="Secure Digital"`，`"Location"="Internal"` | 读卡器位于机内，**不是** `disk0` |
| `ioreg -p IOUSB -w0` | 仅 `Web Camera - HD`、`Bluetooth USB Host Controller`、`IOUSBHostDevice@14700000`（0x06CB:0x00D4，内置） | 无大容量存储设备 |
| `ioreg -w0 \| grep -icE 'xiaomi\|mi9\|ums'` | `0` | 无匹配 |
| `system_profiler SPUSBDataType` | 0 行 | 本机不可用，结论以 `ioreg` 为准 |
| `ls /Volumes` | 仅 `OPENCORE` | 无第二外接卷 |

> 串号、卷 UUID、分区 UUID 已替换为 `<SERIAL>` / `<UUID>`。

## 2. SD `EFI` vs C 备份（C-equivalence 差异表）

基线 `<HOME>/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC`：`SHA256SUMS` 176 条，仅 `./SHA256SUMS` 自条目失配，其余全 OK（备份自洽）。

| 项 | SD `EFI`（pre-C，`92ce1a52…`） | C 备份（`469ccc87…`） | 差异 |
|---|---|---|---|
| `OC/config.plist` | `92ce1a52…`，53,876 B | `469ccc87…`，56,057 B | **不同（43 叶子键）** |
| `ACPI.Patch[20]` GGPE `0x6F→0x69` | **缺失** | `Enabled=true`，`Find 60934745443262 00a40a6fa1` → `…69a1` | **C 有（生效）** |
| `ACPI.Patch[21]` `_L6F→XL6F` | **缺失** | `Enabled=true`，`Find 144f08 5f4c3646 00` → `…584c3646 00` | **C 有（生效）** |
| `ACPI.Add` GPEMASK / L6FHPME / L6FMASK | **文件与条目都不存在** | 文件在，条目 `Enabled=false` | C 有（未启用） |
| `ACPI.Patch[0..19]` | 与 C 同（含 4 条 `_PRW→XPRW`：RP03/04/05/08） | 同 | 无 |
| 其余 10 个 `.aml` | 逐字节同 | — | 无 |
| `Kernel.Add[1] PC711ProbeForce` | `Enabled=true` | `Enabled=false` | **不同（SD 多加载一个）** |
| `Kernel.Add[4] WhateverXe` 注释 | `0.8.5 Dynabook RELEASE` | `0.8.6 SHP1562 sandbox-fix` | 注释不同 |
| `WhateverXe` 二进制 | `e6d482a5…`，1,778,216 B | `7616eb66…`，1,890,560 B | **二进制不同** |
| 其余 32 个 kext | 逐字节同（Lilu/VirtualSMC/AppleALC/VoodooI2C… 抽验一致） | — | 无 |
| `OC/Drivers` 4 个 | 逐字节同 | — | 无 |
| `OC/OpenCore.efi` | `9ef21f9d…` | `9ef21f9d…` | 同；= 官方 1.0.8 release |
| `BOOT/BOOTx64.efi` | `d0163dfb…` | 备份**无 `BOOT/`** | 与 `Tools/OC108` 官方 1.0.8 相同 |
| `config.before-tahoe.plist` | **无** | 有 | 非启动相关 |
| `NVRAM boot-args` | `… -igfxdvmt -vi2c-force-polling alcid=11 …`（**无** `-s0ixecwake`） | `… -igfxdvmt alcid=11 … -wex-shp14b8-rate -s0ixecwake` | **不同** |
| 版本 | `REL-108-2026-09-27`（NVRAM 实测） | 同 | 同 |

两处需单独标记：① SD 的 `WhateverXe` 体长 1,778,216 B，`Info.plist` 写 `0.8.6`、config 注释写 `0.8.5`，哈希与两份 0.8.5 备份（`1bc13163…`、`09b34d88…`）都不符 → **来源 UNKNOWN**；② 全树差异只有 **4 处**（3 个 ACPI 文件 + 1 个 kext 二进制）+ 6 组 config，距离比预期小，但仍**不能当 C 用**：`_L6F` 与 GGPE `0x6F` 都在。

## 3. 让 `<PHONE_UEFI>` 达到 C-equivalent（不破坏原内容）

**前置**：手机早期原样备份已存在两份同源副本——`<HOME>/Documents/Hackintosh-Diagnostics/Backups/20261126-2345/PHONE_EFI`（62 MB，33 kexts，config `81770ca8…`）与 `<SD_VOLUME>/Backups/20261126-2345/PHONE_EFI`，`diff -rq` 为空。但**当前内容未知**，须以重新接入时的实测为准。手机只是引导器+配置，macOS 与数据都在内部 APFS；换 EFI 不动系统与数据，只影响可引导性。

**S0 识别（不许猜盘号）**
```sh
diskutil list
diskutil info diskN | egrep 'Device / Media Name|Protocol|Disk Size|Volume Name'
```

必须同时满足 `Protocol: USB`、≈34.4 GB、卷名含 `<PHONE_UEFI>`。**若显示 `Secure Digital` 或 31.3 GB → 是 SD，立即停止**（本机 `disk2` 即此情形）。

**S1 原样保全（先备份，后谈修改）**
```sh
SRC=diskN                      # S0 已确认
DEST="$HOME/Documents/Hackintosh-Diagnostics/Backups/phone-<PHONE_UEFI>-$(date -u +%Y%m%d-%H%M)"
mkdir -p "$DEST"
sudo dd if=/dev/r$SRC of="$DEST/<PHONE_UEFI>-full.img" bs=4m
sync
shasum -a 256 "$DEST/<PHONE_UEFI>-full.img" | tee "$DEST/<PHONE_UEFI>-full.img.sha256"
sudo dd if=/dev/r$SRC bs=4m 2>/dev/null | shasum -a 256   # 回读，必须与上一行相同
```

整盘镜像含 MBR/分区表/引导扇区，34.4 GB；内部 SSD 余 187 GiB，够。**第二介质**：SD 只剩 25.1 GiB，装不下原图，故压缩后放 SD（空 FAT 压缩率极高）：

```sh
gzip -9 -c "$DEST/<PHONE_UEFI>-full.img" > "$DEST/<PHONE_UEFI>-full.img.gz"
gunzip -c "$DEST/<PHONE_UEFI>-full.img.gz" | shasum -a 256    # 必须等于 S1 明文哈希
mkdir -p <SD_VOLUME>/Backups/phone-<PHONE_UEFI>-<ts>
cp "$DEST/<PHONE_UEFI>-full.img.gz" "$DEST"/*.sha256 <SD_VOLUME>/Backups/phone-<PHONE_UEFI>-<ts>/
```

**S2 文件级清单（第二证据）**
```sh
VOL=/Volumes/<PHONE_UEFI>
(cd "$VOL" && find . -type f -not -path './.Spotlight-V100/*' -not -path './.fseventsd/*' \
  -not -path './.Trashes/*' -not -path './System Volume Information/*' \
  -print0 | sort -z | xargs -0 shasum -a 256) > "$DEST/tree.sha256"
```

备完前不格式化、不 `diskutil eraseDisk`、不 `repairVolume`。

**S3 本地搭 C 树并验证（不碰手机）**
```sh
C_OC="$HOME/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC"
STOCK="$HOME/Documents/Hackintosh-Diagnostics/Tools/OC108/X64/EFI/BOOT/BOOTx64.efi"
STAGE="$DEST/EFI-C"; mkdir -p "$STAGE/BOOT"
rsync -a "$C_OC/" "$STAGE/OC/"; cp -p "$STOCK" "$STAGE/BOOT/BOOTx64.efi"
shasum -a 256 "$STAGE/OC/config.plist" "$STAGE/OC/OpenCore.efi" "$STAGE/BOOT/BOOTx64.efi"
# 期望 469ccc87… / 9ef21f9d… / d0163dfb…
diff -r "$C_OC" "$STAGE/OC" && echo STAGE-OK
<HOME>/Documents/Hackintosh-Diagnostics/Tools/OC108/Utilities/ocvalidate/ocvalidate "$STAGE/OC/config.plist"
```

**S4 先整树落盘，再原子换名（不要 `rsync --delete` 写一半）**
```sh
rsync -a "$STAGE/" "$VOL/EFI-C/"
diff -r "$STAGE" "$VOL/EFI-C" && echo MEDIUM-COPY-OK
TS=$(date -u +%Y%m%d-%H%M)
mv "$VOL/EFI"   "$VOL/EFI.orig-$TS"      # 原 EFI 留在介质上，可一条命令还原
mv "$VOL/EFI-C" "$VOL/EFI"
shasum -a 256 "$VOL/EFI/OC/config.plist" "$VOL/EFI/OC/OpenCore.efi" "$VOL/EFI/BOOT/BOOTx64.efi"
```

两次 `mv` 之间（毫秒级）介质不可引导；断电只需把名字换回。`EFI.orig-$TS` **不可被固件引导**（固件只找 `\EFI\BOOT\BOOTx64.efi`），它是"文档化还原点"，不是并存可引导路径——并存路径由 **SD** 承担。

```sh
# 还原
mv "$VOL/EFI" "$VOL/EFI.rejected-$TS"; mv "$VOL/EFI.orig-$TS" "$VOL/EFI"
```

## 4. 内部 ESP 备份方案（当前被 root 阻塞）

| 探测 | 输出 | 结论 |
|---|---|---|
| `diskutil info disk0s1` | `Mounted: No` | 未挂载 |
| `diskutil mount readOnly disk0s1` | `Volume on disk0s1 failed to mount`；exit 1 | 只读挂载也失败 |
| `ls -l /dev/rdisk0s1` | `crw-r----- root operator` | 仅 root/operator 可读 |
| `id -Gn` | 含 `admin`，**不含 `operator`** | 普通用户无读权限 |
| `dd if=/dev/rdisk0s1 bs=512 count=1` | `Permission denied` | 一个扇区都读不到 |
| `sudo -n true` | `sudo: a password is required` | agent 无密码 |

**被阻塞的确切内容**：读取内部 ESP 全部 209.7 MB。因此无法核对"内部 ESP 是否真的等于 C"，也无法在 Layer 1 前冻结其状态；这一点无法用只读技巧绕过。

**需要用户执行（复制粘贴）**
```sh
DEST="$HOME/Documents/Hackintosh-Diagnostics/Backups/internal-ESP-$(date -u +%Y%m%d-%H%M)"
mkdir -p "$DEST"

# 1) 字节级镜像（含 FAT 引导扇区，不必挂载设备）
sudo dd if=/dev/rdisk0s1 of="$DEST/disk0s1.img" bs=1m
sync
shasum -a 256 "$DEST/disk0s1.img" | tee "$DEST/disk0s1.img.sha256"

# 2) 回读校验（对设备第二次只读，哈希必须与 1) 相同）
sudo dd if=/dev/rdisk0s1 bs=1m 2>/dev/null | shasum -a 256

# 3) 只读挂载取文件树（readOnly 关键：rw 挂载会让 Spotlight 写入 .Spotlight-V100）
sudo diskutil mount readOnly disk0s1
rsync -a --exclude '.Spotlight-V100' --exclude '.fseventsd' --exclude '.Trashes' \
      <ESP>/ "$DEST/EFI-tree/"
(cd "$DEST/EFI-tree" && find . -type f -print0 | sort -z | xargs -0 shasum -a 256) > "$DEST/EFI-tree.sha256"
shasum -a 256 <ESP>/OC/config.plist        # 期望 469ccc87…
sudo diskutil unmount <ESP>               # 只卸载，不要 eject
```

```sh
# 第二介质（209.7 MB，SD 余 25 GiB 充足）
mkdir -p <SD_VOLUME>/Backups/internal-ESP-<ts>
cp -p "$DEST"/disk0s1.img "$DEST"/*.sha256 <SD_VOLUME>/Backups/internal-ESP-<ts>/
shasum -a 256 <SD_VOLUME>/Backups/internal-ESP-<ts>/disk0s1.img
```

**验证通过前不得写内部 ESP。** 三条同时满足：镜像哈希 = 回读哈希；`EFI-tree.sha256` 能 `shasum -c`；树内 `config.plist` = `469ccc87…`（若不等，**本身就是重大发现**，先解释再谈 Layer 1）。`hdiutil attach` 对裸 FAT 分区镜像通常报 `no mountable file systems`；镜像只用于字节级还原（`sudo dd of=/dev/rdisk0s1`，还原前先 unmount），可读副本用树。

## 5. 启动验证与回滚演练

| 键 | 值 | 影响 |
|---|---|---|
| `NVRAM.WriteFlash` | **true** | 每次经 OpenCore 启动都会把 `NVRAM.Add/Delete` **写进 flash**；不存在"零 NVRAM 写"的启动 |
| `NVRAM.Add` | `boot-args`、`csr-active-config` 等 | 从 SD（pre-C）启动会把 boot-args 改成**不带 `-s0ixecwake`、带 `-vi2c-force-polling`**；再从内部 C 启动自动写回 |
| `Misc.Boot.LauncherOption` | `Disabled` | 不建/不改 boot entry |
| `Misc.Security.AllowSetDefault` | `true` | picker 里 Ctrl+Enter 会写默认启动项 → **禁止** |
| `UEFI.Quirks.RequestBootVarRouting` | `true` | boot var 写入受保护，保留 |
| `UEFI.Drivers` | 含 `ResetNvramEntry.efi` | 辅助项会出现 `Reset NVRAM` → **禁止选择** |

目标不是零写，而是：**boot order / boot entry 不变，且 boot-args 收敛回 C 的值。**

**流程**：① 记录基线 `nvram -xp > <HOME>/Desktop/nvram-before.plist`、`nvram boot-args`、`nvram 4D1FDA02-…:opencore-version`。② **完全关机**（不是重启），接手机，拔 SD（避免两个 C/pre-C 介质混淆）。③ 开机按固件 boot menu 键（本机键**未验证**，先试 `F12`；项目 `G-recovery-rollback-plan.md` G-18 亦标未验证），选 `UEFI: <PHONE_UEFI>` 或 `Boot from file → \EFI\BOOT\BOOTx64.efi`。不用 Startup Disk / `bless` / `systemsetup -setstartupdisk`。④ picker（`Timeout=5`）→ 选内部 macOS；不要 Ctrl+Enter / Set Default / Reset NVRAM。

| # | 检查 | PASS | FAIL |
|---|---|---|---|
| 1 | 固件菜单能列出并进入该 UEFI 项 | 进 OpenCore picker | 无此项 / 直进内部 |
| 2 | 启动前介质哈希 | config `469ccc87…`、OC `9ef21f9d…`、BOOT `d0163dfb…` | 任一不符 |
| 3 | 进桌面 | 正常进 macOS 26.7.3 | panic / 黑屏 / 卡住 |
| 4 | `nvram boot-args` | 与 C 字符串**逐字相同**（含 `-s0ixecwake`，无 `-vi2c-force-polling`） | 不同 |
| 5 | `nvram …:opencore-version` | `REL-108-2026-09-27` | 其它 |
| 6 | `pmset -g log \| grep -ci '0x6f'` | `0`（本次上电以来） | 持续增长 |
| 7 | `nvram -xp` 前后 diff | 无 boot entry / boot order 变化 | 出现 `Boot####`/`BootOrder` 变化 |
| 8 | 拔手机冷启动 | 正常回内部 C | 异常 |

判据 6 只是"无 0x6F 风暴"的弱证据；`_L6F` 是否真不存在，macOS 侧没有可靠用户态读法（见 Agent C）。判据 1 的"确实从手机启动"是操作者目视 + 菜单选择（本机 `efi-boot-device` 指向内部 Preboot，不反映本次选择）→ 标 operator-attested，[INFERENCE]。

**失败回滚**
```
无法启动
├─ 能进手机(C) → 进 macOS → 校验 469ccc87 / boot-args / 无 0x6F 风暴
│    └─ 成功 → 内部 ESP 有问题 → 用 §4 镜像还原内部 OC（需明确批准后写）
├─ 手机也不行 → 关机，插 SD（pre-C）→ 固件菜单进 SD → 得到可用 macOS
│    └─ 注意：SD 会把 boot-args 改成 pre-C 版本；之后从内部 C 启动一次即写回
└─ 都不行 → Recovery / Linux USB → 还原内部 ESP 镜像 → 再查
```

```sh
# 内部 ESP 还原（仅在备份已验证且获明确批准后）
sudo diskutil mount disk0s1
rsync -a --delete "$DEST/EFI-tree/OC/" <ESP>/OC/   # 或按差异只回滚 config + 新增 SSDT
shasum -a 256 <ESP>/OC/config.plist                # 必须回到 469ccc87…
sudo diskutil unmount <ESP>
```

## 6. GO/NO-GO 明细

| Gate | 内容 | 现状 | 阻塞原因 |
|---|---|---|---|
| 1 | 恢复介质在位且身份确认 | **NO** | 手机不在；`disk2` 是 SD |
| 2 | 其 EFI 完整且 C-equivalent | **NO** | 手机不在；SD 自身 pre-C；C 树未装机未验证 |
| 3 | 原始内容已备份、未格式化 | **PARTIAL** | 早期 `PHONE_EFI`（`81770ca8…`）两份同源；**当前**内容未备份 |
| 4 | 恢复介质独立启动验证 | **NO** | 需重启，未授权 |
| 5 | 内部 ESP 完整备份 | **NO** | 需 root（§4） |
| 6 | 候选静态/逻辑/命名空间 + `ocvalidate` | 非本 agent | `ocvalidate` 对 C 配置已过（0 issues） |
| 7 | `E4RS` 观测法 | 非本 agent | — |
| 8 | 用户批准内部 ESP diff 与重启 | **NO** | 无 diff 可批（因 Gate 5） |

**转 GO 的最小条件（按依赖顺序）**：① 用户执行 §4 → 镜像 + 树 + 双哈希，SD 留第二份；② `diff -r` 比对内部树 vs C，不一致先解释；③ 手机接入 → §3 S0–S4 → 三哈希正确 → `ocvalidate` 通过；④ 用户批准一次冷启动 → §5 全 PASS；⑤ Gate 6/7 由 B/C 收口，用户批准内部 ESP diff 与重启。

**在此之前不要动内部 ESP。** 理由具体：Layer 1 要往内部 ESP 写候选 SSDT；写坏后回滚目标只能是"我们以为的 C"，而"内部 ESP 是否等于 C"目前**没有任何直接证据**（唯一间接证据是 NVRAM `boot-args` 与 C 完全一致 + `REL-108`，属 [INFERENCE]，且可能来自更早的启动）。

## 7. UNKNOWN 与并发写入告警

| # | 项 | 状态 |
|---|---|---|
| U1 | 手机当前 EFI 是否仍等于 `81770ca8…` | UNKNOWN（未接入） |
| U2 | 内部 ESP 实际文件清单与哈希 | UNKNOWN（root 阻塞） |
| U3 | 内部 ESP 是否真等于 C | UNKNOWN（仅 NVRAM 间接证据，[INFERENCE]） |
| U4 | SD 的 `WhateverXe` 来源（1,778,216 B，注释 0.8.5 / plist 0.8.6） | UNKNOWN |
| U5 | 本机固件 boot menu 键 | UNKNOWN（先试 F12） |
| U6 | 经 USB 启动后固件是否自行改 boot order | UNKNOWN（§5 判据 7 现场取证） |
| U7 | `_L6F` 运行时观测替代 | UNKNOWN（Agent C） |

**并发写入告警**：`<SD_VOLUME>/Backups/phase8-recovery-EFI/` 的 `born = 2026-11-28 19:14:14`，内容与 C 备份逐字节相同（175 文件，`diff -rq` 为空，`ocvalidate` 通过）。该目录在**我本次只读会话进行中**被创建，**不是我写的**（我全程只写 `/tmp/p8a/*` 与本报告）。请确认是父会话/其他 agent 的暂存动作；若是，§3 S3 可直接以它为源；若不是，视为异常写入，先取证再用。SD 自身 `EFI/` 未被改动（仍 `92ce1a52…`）。

**建议保持 SD 自身 EFI 为 pre-C，不要升级成 C**：它是唯一能证明"pre-C 基线可启动"的介质，C 本身出问题时是最后退路；C 树只用于手机。

### 证据索引（全部只读）

`diskutil list|info`（disk0/disk0s1/disk2/disk2s1）/ `mount` / `ioreg -p IOUSB -w0` / `ioreg -c IONVMeController` / `ioreg -l -w0 | grep -i 'SDXC|Secure Digital'` / `ioreg -w0 | grep -icE 'xiaomi|mi9|ums'` / `system_profiler SPUSBDataType`（空）/ `ls -l /dev/rdisk0s1` / `dd if=/dev/rdisk0s1 bs=512 count=1`（denied）/ `diskutil mount readOnly disk0s1`（失败）/ `sudo -n true` / `shasum -a 256` 全树 / `diff -rq` / `plutil -convert xml1` + 结构化 diff / `shasum -c SHA256SUMS` / `ocvalidate` / `nvram -p` / `pmset -g log` / `sw_vers` / `stat -f '%SB'`。

---

## Update 2026-11-28 19:22 — 手机已接入、EFI 已 C 化（只读复核）

> 本节只追加，不改上面 19:20 的冻结快照。结论变化：**Gate 1/2/3 由 NO 变 PASS（静态）；Gate 4 可批准；Gate 5 仍 NO → Layer 1 仍 NO-GO，但"启动验证"本身 GO。**

### U1 设备身份（新实测）

| 设备 | `diskutil` | 协议 / 布局 | 容量 | 卷 / 状态 |
|---|---|---|---|---|
| 小米 9 UMS | `disk7`（整盘，**无分区表**） | USB MSC，`DSH Mobi` / `le UMS`，FAT32 superfloppy | 34.4 GB（34,359,738,368 B） | `<PHONE_UEFI>` 挂载于 `/Volumes/<PHONE_UEFI>`，已用 1.3 GB / **余 33.1 GB（30.8 GiB）**，VolUUID `<UUID>` |
| 4 GB U 盘 | `disk8` | USB，`FDisk_partition_scheme` + 1.5 MB `0xEF` | 4.0 GB | 无卷（疑似 SystemRescue 盘） |
| SD 卡 | `disk2` | Secure Digital | 31.3 GB | `OPENCORE`，**未变**（`92ce1a52…`） |
| 内置 SSD | `disk0` | NVMe | 256.1 GB | `disk0s1` **仍未挂载**，无 root |

`diskutil info disk7`：`Protocol: USB`、`Content (IOContent): None`、`Mounted: Yes`、`Allocation Block Size: 32768`。
`ioreg -p IOUSB`：出现 `<PHONE>@14400000` 与 `UDisk@14300000`。→ 手机身份确认（Gate 1 PASS）。
空闲 33.1 GB = 30.8 GiB，与简报的“~31 GB”一致；已用 1.3 GB。

### U2 活动 EFI 与 C 的等价性（Gate 2 静态 PASS）

| 文件 | 活动手机 EFI | C 备份 | 判定 |
|---|---|---|---|
| `EFI/OC/config.plist` | `469ccc87664532aadeca7c508afee02862d3468323cddd95d6141149cd7ac893` | 同 | ✅ |
| `EFI/BOOT/BOOTx64.efi` | `d0163dfbe5d2ea46aececd7d7349acfa5b75dfed2993e8489816f3dda71914c8` | 备份无 `BOOT/`；= `Tools/OC108` 官方 1.0.8 | ✅ |
| `EFI/OC/OpenCore.efi` | `9ef21f9d846a992c030fa5858736a6d9efa70a3b4ad88b8d747338bb457b14d4` | 同 | ✅ |

- `diff -rq <C>/OC /Volumes/<PHONE_UEFI>/EFI/OC` → **无输出，exit 0**。
- 文件数 `EFI` = **176**（175 OC + 1 BOOT），与 C 的 175 OC 文件对应。
- `EFI` 与 SD 的 `<SD_VOLUME>/Backups/phase8-recovery-EFI` 也 `diff -rq` **完全相同**。
- `ocvalidate` 对 `469ccc87…` 报 **0 issues**（19:16 实测）。

**结论**：手机活动 EFI = C，逐字节。这是"静态 C-equivalence"，不等于"已启动验证"。

### U3 三个原件（Gate 3 PASS）

| 副本 | 路径 | 布局 | `config.plist` | 文件数 |
|---|---|---|---|---|
| ① 手机上 | `/Volumes/<PHONE_UEFI>/EFI-ORIGINAL-20261128-1917/EFI` | `EFI/BOOT`+`EFI/OC` | `81770ca8…` | 173 |
| ② 手机上 | `/Volumes/<PHONE_UEFI>/EFI-PRE-PHASE8-20261128-1917` | 直接 `BOOT/`+`OC/`（无外层 `EFI/`） | `81770ca8…` | 173 |
| ③ 本地 | `<HOME>/Documents/Hackintosh-Diagnostics/Backups/phase8-phone-efi-original-20261128-1917/EFI` | `EFI/BOOT`+`EFI/OC` | `81770ca8…` | 173 |
| ④ 历史 | `Backups/20261126-2345/PHONE_EFI` | `BOOT`+`OC` | `81770ca8…` | 173 |

- ①=②=③=④：`diff -rq` 两两为空（①②③④ 完全同源）。`BOOTx64.efi`=`d0163dfb…`、`OpenCore.efi`=`9ef21f9d…`。
- 原件与 C 的差异**正好**是：3 个 ACPI 文件（`SSDT-G83-GPEMASK/L6FHPME/L6FMASK.aml`，C 有、原件无）+ `WhateverXe` 二进制 + `config.plist`。
- 原件的 `WhateverXe` 是 **0.8.5**，`ed014413…`，1,765,160 B —— 与已知两份 0.8.5（`1bc13163…`、`09b34d88…`）又不同，是第 4 个独立构建。回滚会按字节恢复它，无需解释其来源。
- 三份副本可读（`drwx------ <USER>`），未被 `.fseventsd` 干扰。

**结论**：pre-C 原件已三重保全（手机内两份 + 本地一份 + 11/26 历史一份），可回滚。

### U4 空间与 FAT32 限制

| 项 | 数值 | 判定 |
|---|---|---|
| 手机空闲 | 33.1 GB（30.8 GiB） | 足够放两份 71 MB 的 EFI 副本，余量充足 |
| 最大单文件 | `com.apple.recovery.boot/BaseSystem.dmg` 916 MB | 远小于 FAT32 的 4 GiB−1 上限 → **无 4 GB 问题** |
| 簇大小 / 簇数 | 32 KB / ≈1,048,320 | 在 FAT32 上限（2^28 簇）内 |
| 卷大小 | 34.36 GB（> Windows 32 GB 格式化上限） | 非 Windows 工具创建；固件 FAT 驱动只读 BPB，无影响 |
| 34.4 GB 整盘镜像 | 内部 SSD 余 187 GiB → 可放；SD 余 25.1 GB（23.4 GiB）→ 放不下原图（需 gzip） | 见下 |

**未做整盘镜像**：本轮只改了 `EFI/`，原件以 EFI 树形式三重保全。非 EFI 内容未被触碰（`Tahoe-Graphics` mtime 11-27 16:07、`com.apple.recovery.boot` 11-27 16:00、`System Volume Information` 11-27 15:58）。若要"整盘字节级原样"，现在仍可补一份（34.4 GB，内部 SSD 够）；对"回滚本次 EFI 变更"不是必需。

### U5 superfloppy 能否被固件引导

**布局**：`diskutil list` 把 `disk7` 显示为整盘一个 FAT32，无 `disk7s1`；`Content: None` → LBA0 是 FAT 引导扇区（superfloppy），不是 GPT/MBR。引导文件在 `\EFI\BOOT\BOOTx64.efi`（官方 1.0.8，`d0163dfb…`）。

**判断：可引导，且本机有实证。**
- 项目记录明确把 `F12 → <PHONE_UEFI>` 当作既有救援路径（`HANDOFF.md:36` "长按电源，F12 选 <PHONE_UEFI> 救援 EFI"），并把手机 EFI 记为"手机已验证 EFI"、"未改动（`81770ca8…`）"（`PROGRESS.md`）。同一台机器、同一种 superfloppy 布局、同一个 UMS gadget 曾经启动成功。
- UEFI 的可移动介质默认路径就是 FAT 卷上的 `\EFI\BOOT\BOOTX64.EFI`；EDK2 系固件对"整盘 FAT 无分区表"通常直接给 SimpleFileSystem 句柄。
- **仍属 [INFERENCE]**：上述记录证明"过去能启动"，不证明"当前这份 C 内容能启动"。

**仍可能失败的原因（按概率）**：① **Android UMS LUN 掉线**——锁屏/省电/重新枚举会把 LUN 摘掉，引导中途消失 → 卡死；缓解：开发者选项开"充电时不锁屏"、插电、不碰手机、直插机身口。② 固件把设备归为 "USB HDD"，菜单名可能不是 `<PHONE_UEFI>`；用 `Boot from file` 手选 `\EFI\BOOT\BOOTx64.efi` 绕过。③ 端口/线材枚举超时（测试时**拔掉** 4 GB UDisk）。④ 少数固件只枚举"有分区表"的设备——本机不属于此类（有实证），换口/换线后行为可能不同。

### U6 启动验证协议（Gate 4）

**(a) 是否可以让用户重启并选 <PHONE_UEFI>？→ 可以（GO），但有条件。**
该测试**不写任何磁盘**：手机 EFI 只被读取；内部 ESP 只会被 OpenCore 扫描读取（`ScanPolicy=0`），不会被写入；内部 macOS 与数据不动。唯一副作用是 `NVRAM.WriteFlash=true` → 每次经 OpenCore 启动都会把 `NVRAM.Add` 写回 flash；由于手机 config 的 `boot-args`/`csr-active-config` **与当前 NVRAM 逐字相同**（实测 183 字符完全相等），预期 diff 为空。

前置：① 用户明确同意重启；② 拔掉 4 GB UDisk；③ SD 可留在机器里（它也是 pre-C 救援，但会多一个菜单项）；④ 手机插电、常亮。

**(b) 启动后如何证明"确实是手机、确实是 C"**

| 判据 | 命令 | 说明 |
|---|---|---|
| 内容是 C | 启动前在 macOS 里 `shasum -a 256 /Volumes/<PHONE_UEFI>/EFI/OC/config.plist` | 必须 `469ccc87…`（已验） |
| C 的 NVRAM 值被应用 | `nvram boot-args` | 必须与 config 的 183 字符**逐字相同**（当前实测就是相同） |
| OpenCore 版本 | `nvram 4D1FDA02-38C7-4A6A-9CC6-4BCCA8B30102:opencore-version` | `REL-108-2026-09-27` |
| 无 0x6F 风暴 | `pmset -g log \| grep -ci '0x6f'` | `0`（弱证据，仅本次上电） |
| NVRAM 未被改乱 | 启动前后 `nvram -xp` 对比 | 期望零 diff；出现 `Boot####`/`BootOrder`/`efi-boot-device` 变化 = FAIL |
| 能回内部 | 拔手机冷启动 | 正常进内部 C |

**"确实是手机"这一条，本机没有机读证据**（已实测排除三种可能）：
- 固件不暴露 `BootCurrent`/`BootOrder`/`Boot####`（`nvram BootCurrent` 等全部 "data was not found"）；
- `ioreg -p IODeviceTree -n chosen` 的 `boot-device-path` 指向**内部 NVMe 的 Preboot 卷**（解码：ACPI→PCI→NVMe→HardDrive GPT `870b8be4…`→`\40484E33…\System\Library\CoreServices\boot.efi`），与 ESP 无关，换 ESP 不会变；
- `LauncherOption=Disabled` → OpenCore 不写 launcher 路径变量；`Misc.Debug.Target=0` → 无 OpenCore 日志。

因此只有两条路：
- **目视 + 菜单选择**（operator-attested，成本 0，证据等级低）；
- **一次性 marker 测试**（可机读，强烈建议，代价是两次重启）：

```sh
# Test A（证明"是手机"）：给手机 config 的 boot-args 追加 -p8probe
python3 - <<'PY'
import plistlib
p="/Volumes/<PHONE_UEFI>/EFI/OC/config.plist"; d=plistlib.load(open(p,'rb'))
g="<UUID>"
d["NVRAM"]["Add"][g]["boot-args"] += " -p8probe"
plistlib.dump(d, open(p,'wb'))
PY
shasum -a 256 /Volumes/<PHONE_UEFI>/EFI/OC/config.plist      # 此时必然 != 469ccc87
# 重启 → 固件菜单选手机 → 进 macOS 后：
nvram boot-args | grep -o p8probe                        # 有输出 = 手机 OpenCore 确实运行过
# 还原为 C（原件不动）：
cp <HOME>/Documents/Hackintosh-Diagnostics/Backups/stable-hardmask-20261127-1938/OC/config.plist \
   /Volumes/<PHONE_UEFI>/EFI/OC/config.plist
shasum -a 256 /Volumes/<PHONE_UEFI>/EFI/OC/config.plist      # 必须回到 469ccc87…
```

Test A 通过后再做一次 Test B（真 C，不再改 config）确认 C 内容能启动；这样"是手机"与"是 C"各有独立证据。

**(c) 失败时如何回滚**

| 失败形态 | 处置 |
|---|---|
| 固件菜单没有手机 | 不改任何东西；直接进内部 C（未受影响）。改用 `Boot from file` 或换 USB 口重试 |
| 菜单有、选后黑屏/卡住 | 长按电源 → 进内部 C。手机 EFI 原样保留，无需修复 |
| 进了 macOS 但 `nvram boot-args` 不符 | 说明启动的不是手机（或 config 被改）；记录后从内部 C 启动一次写回 |
| NVRAM 出现 boot entry 变化 | 记录 `nvram -xp`；用固件 setup 恢复顺序，**不要** `bless` |

把手机整体退回 pre-C（仅在需要时）：

```sh
TS=$(date -u +%Y%m%d-%H%M)
mv /Volumes/<PHONE_UEFI>/EFI /Volumes/<PHONE_UEFI>/EFI.c-failed-$TS
mv /Volumes/<PHONE_UEFI>/EFI-ORIGINAL-20261128-1917/EFI /Volumes/<PHONE_UEFI>/EFI
shasum -a 256 /Volumes/<PHONE_UEFI>/EFI/OC/config.plist      # 必须 81770ca8…
# 或：mv /Volumes/<PHONE_UEFI>/EFI-PRE-PHASE8-20261128-1917 /Volumes/<PHONE_UEFI>/EFI
```

注意：退回 pre-C 后，从它启动会把 NVRAM `boot-args` 改成 pre-C 版本（无 `-s0ixecwake`、有 `-vi2c-force-polling`）；之后从内部 C 启动一次即自动写回。

### U7 仍然被阻塞（不变）

| 项 | 状态 | 说明 |
|---|---|---|
| 内部 ESP 只读镜像/文件树 | **阻塞** | `/dev/rdisk0s1` 为 `root:operator`，用户不在 `operator`；`diskutil mount readOnly` 失败；`sudo -n` 需密码。命令仍是 §4.2 那一段，一字未变 |
| 内部 ESP 与 C 的逐文件 diff | **阻塞** | 依赖上一条；因此"内部是否等于 C"仍是 [INFERENCE]（仅 NVRAM `boot-args` 与 C 逐字相同 + `REL-108`） |
| Layer 1 写入与回滚目标 | **NO-GO** | 没有内部 ESP 备份，回滚只能回到"我们以为的 C" |
| `E4RS` 运行时观测 | 阻塞（Agent C） | 无已知 macOS 用户态读取法 |
| 手机整盘镜像 | 未做（可选） | 只改过 `EFI/`，EFI 已三重保全；非 EFI 内容 mtime 未变 |

### U8 更新后的 Gate 表

| Gate | 内容 | 19:20 | 19:22 | 依据 |
|---|---|---|---|---|
| 1 | 恢复介质在位、身份确认 | NO | **PASS** | `disk7` USB / 34.4 GB / `<PHONE_UEFI>` / `le UMS` |
| 2 | EFI 完整且 C-equivalent | NO | **PASS（静态）** | 三哈希 = C；`diff -rq` 空；176 文件；`ocvalidate` 0 |
| 3 | 原件已备份、未格式化 | PARTIAL | **PASS** | ①②③④ 四份 `81770ca8…`，两两相同 |
| 4 | 独立启动验证 | NO | **PENDING** | 需用户批准重启；协议见 U6 |
| 5 | 内部 ESP 完整备份 | NO | **NO** | 仍需 root；命令不变 |
| 6 | 候选静态/逻辑/namespace + `ocvalidate` | 非本 agent | 同 | `ocvalidate` 对 C 已过；B 待收口 |
| 7 | `E4RS` 观测法 | 非本 agent | 同 | C 待收口 |
| 8 | 用户批准内部 ESP diff 与重启 | NO | **NO** | diff 仍无法产出（Gate 5） |

**最终判定**

- **Gate 4 启动测试：GO**（只读介质、不写任何磁盘、NVRAM 预期零 diff）。建议顺序：Test A（`-p8probe`）→ 还原 C → Test B（真 C）。
- **Layer 1（写内部 ESP）：仍 NO-GO**。唯一未变的硬阻断是 Gate 5：内部 ESP 无法读取/备份，回滚没有可信目标。
- Gate 4 通过后，Phase 8 只剩"内部 ESP 备份（需用户输密码）"与"B/C 收口"两件事，即可重新评估 Layer 1。
