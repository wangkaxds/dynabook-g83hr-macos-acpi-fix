# Stage 0 — macOS runtime evidence (read-only)

> Commands run on the live macOS install, 2026-11-28. No NVRAM/EFI/ACPI change; this note only
> reads logs. The 14:20 manual sleep/SD test was performed by the user; it is analyzed here.
> Values are L1 observations; interpretation is L3 unless stated.
>
> **Bottom line:** the 14:20 sleep was **S0ix “Deep Idle” (safe sleep)**, not S4 hibernate.
> No DarkWake occurred; the SD card enumerated only after the manual wake. C removes RP08
> `_PRW`, so the non-wake is consistent with C, but macOS may not support SD-insert wake and
> a control with `_PRW` restored is missing. Do not attribute it to C yet.

## 1. `ioreg` / VoodooGPIO / ACPI statistics

Source: `ioreg -l -w 0`, filtered to the relevant properties (saved in `macos-gpe-runtime.txt`).

```
"ACPI Statistics" = {"GpeLastDispatched"=110,"MethodCount"=423122,
                     "SciCount"=345394,"GpeCount"=345289,"FixedEventCount"=0}
"EC GPE now" = "enabled"
"EC GPE at last halt" = "disabled by macOS, armed by -s0ixecwake"
"Last wake source" = "GPE 0x6e (EC), GPE 0x6f"
"EC wake" = "armed during Deep Idle (-s0ixecwake): EC GPE 0x6e (EC),
             enable at I/O 0x187d bit 6"
"Wake GPEs armed during halt" = "GPE 0x69, GPE 0x6d, GPE 0x6e (EC)"
"acpi-wake-gpe" = 110
```

Observations:

- `VoodooGPIOTigerLakeLP` is bound to `INT34C5`; `VoodooI2C` manages `TPD0`.
- The custom sleep stack (`S0ixStandby`/`-s0ixecwake`) arms EC GPE **0x6e** for power-button
  wake; the listed halt-armed set is 0x69, 0x6d, 0x6e.
- `Last wake source` includes **0x6f**, but this property may be from an earlier boot/config;
  do not treat it as proof that 0x6f is currently armed or that C is ineffective.
- ACPI counters are cumulative since boot: `SciCount=345394`, `GpeCount=345289`,
  `GpeLastDispatched=110`. They are not a current rate and must not be compared directly
  with the Linux 352/s measurement.

## 2. Power management

`pmset -g custom`/`pmset -g`/`pmset -g stats` are saved in `pmset-custom-20261128.txt`.

- AC: `sleep 0` (never auto), `displaysleep 10`, `hibernatemode 3`, `standby 1`,
  `standbydelayhigh 86400` (24 h), `standbydelaylow 10800` (3 h),
  `highstandbythreshold 50`, `powernap 0`, `womp 0`, `proximitywake 0`.
- Battery: `sleep 15`, `displaysleep 5`, same hibernate/standby values.
- `autopoweroff`/`autopoweroffdelay` are not listed in `pmset -g custom`.
- `pmset -g stats`: `Sleep Count 106`, `Dark Wake Count 103`, `User Wake Count 3`.
- `Total Sleep/Wakes since boot at 2026-11-28 02:27:50 -0800 :115`.
- `PreventSystemSleep=0`; `ExternalMedia=1` (SD mounted); USB `<PHONE>` device present.
- Wake-delay log shows repeated `RealtekRTS522AController` / `ApplePS2Controller` /
  `AppleIntelFramebuffer` delays; not by itself a GPE storm.
- `pmset -g assertions` shows `ExternalMedia`; this can keep the system awake but does not
  prove a 0x6F storm. `hibernatemode 3` is safe sleep, not hibernate-only.

## 2b. pmset wake-reason analysis (2026-11-28)

Full `pmset -g log` was captured read-only; filtered lines are in `macos-pmset-wakes.txt`
and the later, more complete capture in `pmset-sleep-sd-20261128.txt`.

- Whole captured log: **113 `DarkWake from Deep Idle [CDN] : due to RTC/Maintenance`**, plus
  **3 `Wake from Deep Idle [CDNVA] : due to PWRB/UserActivity Assertion`** (the third is the
  14:20 test below).
- **0 `Wake from Hibernate`; 0 actual `Standby`/`Hibernate` transitions.** The 118
  `HibernateStats` lines are configuration records, not hibernate events.
- **0 lines contain `GPE`** in the whole `pmset -g log` (case-insensitive).
- The DarkWakes repeat about every 5 minutes; the wake requests are
  `mDNSResponder Maintenance` + `powerd CSPNEvaluation` + a user-invisible
  `GaugingMitigationActions` alarm. This is scheduled maintenance behavior, not a 100% CPU
  interrupt storm.
- This is L1 for the log contents and L2 for “current sleeps are not reported as 0x6F wakes.”

## 2c. Manual sleep + SD-insert test (user-run, 2026-11-28 14:20)

User procedure: with C active, manually sleep macOS, then insert the SD card; the screen did
not light, so the user woke it manually. User also reports the clickpad has a fingerprint
sensor and the unit has no SIM slot (WWAN module/wiring unconfirmed).

Exact sequence from `pmset -g log`, `macos-disk-sd-20261128.txt`, and
`macos-pm-kernel-20261128.txt`:

| Time | Event |
|---|---|
| 14:19:49 | `diskarbitrationd` removes `/dev/disk2` (`OPENCORE` SD card) — 18 s before sleep |
| 14:19:52 | display off; `darkwakelinger` created |
| 14:20:07 | `Sleep: Entering Sleep state due to 'Software Sleep pid=209' ... 59 secs` |
| 14:20:07 | kernel: `lastSleepType='Deep Idle'`, `hibernateState=0`, `hibernateMode=3` |
| 14:20:08 | `kIOMessageSystemWillSleep`; RTC wake scheduled for 16:20:07 |
| 14:20:14 | `IOPlatformSleepAction -> S0ixStandby`; `ACPI S0 WAKE`; `PWRB (User)` is the last wake reason, **not a new wake** |
| 14:20:14–14:21:01 | no kernel/SD events (S0ix standby) |
| 14:21:01 | `PMRD: System Wake` |
| 14:21:04 | display on; HID/user-activity path starts |
| 14:21:05 | `diskarbitrationd created disk /dev/disk2` — SD enumerated **after** wake began |
| 14:21:06 | `Wake from Deep Idle [CDNVA] : due to PWRB/UserActivity Assertion`; `WakeTime: 4.181 sec` |

Interpretation:

- **L1:** all timestamps and values above.
- **L2:** this sleep was **S0ix “Deep Idle”**, not S4 hibernate. Sleep lasted 59 s; the
  configured standby delays are 24 h (`standbydelayhigh`) / 3 h (`standbydelaylow`), so no
  standby transition was due. `hibernateState=0`, no `Wake from Hibernate`, no actual
  `Standby`/`Hibernate` line, and `/var/vm/sleepimage` is still timestamped 02:28 (boot),
  not 14:20.
- **L2:** no `DarkWake` occurred between 14:20:07 and 14:21:04. The SD card was enumerated at
  14:21:05, after `System Wake` (14:21:01) and display-on (14:21:04). The logs therefore do
  **not** show an SD-triggered background wake.
- **L3:** the log cannot fully exclude card-detect as the initial wake trigger, because the
  card reader is powered down in S0ix and only enumerates after wake. The wake reason is
  `PWRB/UserActivity`, not SD/GPE; a control run is needed to attribute.
- **L1/L2:** `ioreg` confirms the SD reader is **Realtek RTS522A at
  `IOACPIPlane:/_SB/PC00@0/RP08@1c0000/PXSX@0`** (`sd-rp08-ioreg-20261128.txt`). C has
  `G83 RP08: _PRW to XPRW; suppress GPIO wake on macOS`, so the SD reader's PCIe PME wake
  path is intentionally not armed. The non-wake is **consistent** with C, but is not proof:
  macOS may not support SD-insert wake even with `_PRW` restored.

## 3. Interpretation limits

- L1: the properties and timestamps above are what macOS currently reports.
- L2: the custom EC wake path uses 0x6e, not 0x6f; the current C does not obviously break the
  power-button wake path (the 14:20 wake reason is `PWRB/UserActivity`).
- L2: `hibernatemode 3` is **safe sleep**, not pure hibernate; the 14:20 sleep entered
  `S0ixStandby` and resumed from RAM. “Deep Idle” in the log is S0ix, not S4.
- L3: whether C loses WiFi/SD/RP wake, whether the 113 RTC DarkWakes are abnormal, and whether
  the `0x6f` wake source is current. A controlled sleep/wake and SD-insert comparison is
  still needed, not just `ioreg`.
- L3: the fingerprint is physically present (user), but the ACPI SPI `FPNT` is disabled
  (`FPTT=0`, `_STA=0`). This does not prove the fingerprint uses E4; it may be USB/I2C
  sideband. Candidate #1 is strengthened, not confirmed.

## 4. Stage-0 answers and remaining questions

Answered by the user (2026-11-28):

1. **Fingerprint:** yes, the clickpad has a fingerprint sensor. (ACPI `FPNT` is still
   disabled; the sensor may be USB/I2C-sideband.)
2. **SIM/WWAN:** no SIM slot; internal WWAN module and reserved wiring are **not confirmed**.
3. **C + manual sleep + SD insert:** screen did not light; manual wake required. The user
   suspects the sleep was hibernate/deep sleep — logs show **S0ix Deep Idle**, not hibernate.
4. **C regression:** the only observed behavior is the SD-insert non-wake; no other loss
   reported yet.

## 4b. Final Stage 0 functional status (user-confirmed, 2026-11-28)

| Item | Status |
|---|---|
| ClickPad fingerprint sensor | **Present** (physical); ACPI SPI `FPNT` disabled |
| SIM slot / WWAN module | No SIM slot; internal WWAN module/wiring **unconfirmed** |
| Windows install | **None**; whole internal SSD is macOS |
| Bluetooth under C | **Normal** (user) |
| USB ports under C | **Normal** (user) |
| SD card read/write under C | **Normal** (user) |
| Wake after sleep | Manual wake works (user); `PWRB/UserActivity` in log |
| Wake black screen | **Not observed** (user) |
| SD insert auto-wake | **Does not wake** (user + log); not attributed to C |
| Sleep power draw | **Not tested** |
| Wi-Fi stability | **Not specifically tested**; do not mark normal |
| Other functional loss | None obvious reported; not exhaustively tested |

Do **not** convert “not tested” into “normal.” The only plausible C-related cost candidate
so far is SD/RP wake; the SD non-wake is consistent with C's RP08 `_PRW` removal but not
proven. Sleep power draw and Wi-Fi stability are untested, so they cannot be called normal
or zero-cost.

### `/dev/mem` `0xFFFFFFFF` search result

Searched the workspace, `E3B-DSH-GO-PROMPT.md`, `E3B-LINUX-HANDOFF.md`,
`E3B2-LINUX-HANDOFF.md`, shell history, opencode shell/tool outputs, and the opencode DB
strings. **The exact manual command and time were not recovered.** The only record is
`raw-data/e2e3-20261128-082059/E2E3_SUMMARY.md:65`: “直接 `/dev/mem` 读该窗口返回
`0xffffffff`（strict devmem 限制）”. That “strict devmem” explanation is **not proven**;
H2 notes Linux strict `/dev/mem` normally returns `-EPERM`, not all-ones. H2’s audit also
lists a plausible wrong-unit example, `dd if=/dev/mem bs=4 skip=$((0xFD6A0AB0)) count=1`
(block units, not bytes), but there is no record that this was the historical command.
Treat command/address/width/boot as **unknown** and do not use it as evidence for or
against C.

Still missing (needed to attribute C's cost):

- A control run with the SD card inserted during sleep **and** RP08 `_PRW` restored (or C
  disabled), same conditions; and a no-insert control. This requires a config change and
  separate authorization.
- The exact physical time the SD card was inserted relative to 14:20:07–14:21:04.
- Whether SD-insert wake is supported by macOS/this card reader at all; a Linux `_PRW`
  comparison would help.
- The exact manual `/dev/mem` command/time (unknown; see above).
- Any Windows install or original Dynabook driver set (user reports none; offline copy not
  available).
- Whether the user needs SD/RP wake; if not, C's remaining cost may be acceptable.
- Sleep power draw and Wi-Fi stability are **untested**, not “normal.”
