# E2 + E3 实验结果（手机端 DSH 执行）

## 环境核验
- BIOS `Version 8.60`（dmidecode 实测）
- DSDT SHA256 `b97a49fa70c0a5f47a530e783b2debe7dc2945bd47180d7a983395c74078b44c` —— **与交接文档一致**
- 内核 `6.18.60-1-lts`，cmdline 含 `iomem=relaxed` ✅
- SD 卡 `/dev/mmcblk0p1`（LABEL=<SD_LABEL>, 29.1G）；系统盘 `/dev/sda`；内置 SSD `/dev/nvme0n1` 未触碰
- 注意：`/dev/sdb` 是手机导出的 32G 虚拟盘，非 SD 卡

## E2：三阶段 SD 卡对照（每阶段 120 秒）

| 阶段 | 卡状态 | 总速率 | 稳态速率 | gpe6E |
|---|---|---|---|---|
| A | 插入 | 352.06/s | 352.4/s | ~20.8/s |
| B | **拔出** | 339.63/s | **352.4/s** | ~21/s |
| C | 插回 | 327.02/s | 352.3/s | ~21/s |

> B/C 的"总速率"偏低只因首 10 秒含拔插过渡；稳态段三段完全一致。

**判定：拔掉 SD 卡后 0x6F 风暴毫无变化 → SD 卡 / RTS522A 读卡器不是 0x6F 的来源。**
H2（读卡器假设）**被排除**。

## E3：GPIO GPE 寄存器只读探针

### `_L6F` 处理链在本机的实际状态
- `CPRT = 0` → `_L6F` 里 `P0L6..P3L6` 整块**永不执行**
- `P0WK..P3WK = 0`（未填充）
- `AL6F` 的四个 pad 全部 `ISME = 0`：
  - PSWP (g=0x0c pin=5): STS=0 GEN=0
  - WLWK (g=0x0b pin=0x17): STS=0x3000 但目标 bit23=0
  - WWKP (g=0x0b pin=0x9): 目标 bit9=0
  - PSW2 (g=0x0c pin=4): STS=0 GEN=0
- **结论：`_L6F` 执行完什么也不做，不清任何状态位。**

### 真正在断言的 pad
```
0x6F-candidate:
  community = 0x6a0000   group = 14   dword = 0   bit = 4   gpio = 324
  STS @0xfd6a014c = 0x00000014   (bit2, bit4 置位)
  GEN @0xfd6a016c = 0x00010010   (bit4 使能 = 1)
```
- 该 pad 在 A（插卡）与 B（拔卡）两相**完全相同**，不随 SD 卡变化。
- 它**不在** `AL6F`/`P*L6` 覆盖的 8 个 pad 内（那些是 group 0x0b / 0x0c）。

### 寄存器层面实证（0x1860 块，字节访问）
```
STS[0x6F] = byte 0x186D bit7 = 1   ← 状态位钉死
EN [0x6F] = byte 0x187D bit7 = 0   ← 未使能
EN 阵列 0x62 → 已使能的是 0x69 / 0x6D / 0x6E
```

## 根因（置信度：高）

GPE 0x6F 的 STS 被一个**固件处理链不认识的 GPIO pad（community 0x6a0000, g14, bit4, gpio 324）**
持续拉高。`_L6F` 只处理 PSWP/WLWK/WWKP/PSW2（且因 `CPRT=0` 跳过 P*L6），
对 gpio324 完全无感，因此**永远不会清任何状态位**。
电平触发 GPE → STS 保持置位 → SCI 立即重入 → **稳定 352 次/秒风暴**。

这也解释了 macOS 侧 `_L6F → XL6F` 重命名为何有效：
删掉方法后该 GPE 不会被安装处理程序/使能，SCI 自然消失——**属抑制，不是修复**。

## 未完成
- gpio 324 对应哪个物理信号（pin 名）尚未取得：
  `pinctrl-tigerlake` 的 `pins` 只导出 277 个 pad，且 `pinmux-pins` 未列出 324；
  直接 `/dev/mem` 读该窗口返回 `0xffffffff`（strict devmem 限制），
  最终读数以 E3 探针（已验证的读取路径）为准。
- 建议下一步：在 macOS 或 Linux 侧对 `community 0x6a0000 / g14 / bit4` 单独做
  只读追踪（该 pad 若对应 WWAN/触控/传感器等常驻设备，可直接定位物理源）。

## 安全声明
全程只读：`/dev/port` 与 `/dev/mem` 均仅读；未写任何寄存器、未改 sysfs 硬件参数、
未碰 EFI/内置 SSD/BIOS、未格式化任何设备；SD 卡仅在 gpe-diag/ 下新增本目录。
