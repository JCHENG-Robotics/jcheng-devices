# Evidence — DexRobot DexHand021 S bring-up on a KCAN-USB X4, 2026-12-07

> Status: **read on the bench, partially measured**. One physical unit was
> powered, connected and read over SocketCAN. No motion command was ever sent;
> the only frames transmitted were clear-error, feedback-configuration and
> register reads. No vendor file, manual, mesh or firmware image is committed
> here — the manual stays outside the repository.
> Scope: the facts used by `dexrobot.dexhand021s` in the device registry.

## 1. Sources

| Source | Reference | What it supplied |
|---|---|---|
| Vendor manual, zh-Hans PDF | `DexHand021 S_使用说明书.pdf`, V1.6 dated 2026-02-24 (revision log: "更新第五章 CANFD 通讯协议" / "更新第六章 Modbus RTU 通讯协议"), supplied by the owner on 2026-12-07 and kept at `~/00_Inbox/downloads/` — **not committed** (copyleft/confidentiality review open) | §4.2 表2 performance parameters; §5 CANFD protocol (COBID table, frame layouts, feedback bit maps); §6 Modbus RTU; §6.7 register tables |
| Vendor site | <https://www.dex-robot.com/productionDexhand> | product family landing page (DexHand021 series) |
| Official SDK, Python | <https://gitee.com/DexRobot/pyzlg_dexhand> and `DexRobot/dexhand_sdk_python` (GitHub mirror of the same account) | **negative** reference only: its frame layout targets a 12-motor hand driven through a ZLG ZCAN dongle and does **not** match this unit. See §3. |
| Adapter driver | KH-UCANFD Linux SDK 1.5.2, <https://gitee.com/ChengDu-KunHong/KH-UCANFD_Linux_SDK> | `kcan` kernel module that exposes the KCAN X4 as SocketCAN |

The manual is the authority for this device. The Python SDK was inspected and
then discarded: it is not used by this repository and no ZLG hardware exists in
this workspace.

## 2. Bench setup

| Item | Value |
|---|---|
| Hand | DexRobot (浙江灵巧智能科技) DexHand021 S, 3 fingers, 8 DOF, unit serial **not read** |
| Adapter | KCAN-USB X4, USB `395e:0020`, serial `KCANX4WCID001`, Chengdu Kunhong |
| Channel | **CH4** (4th port) → Linux `kcan3`; CH1–CH3 carried no node |
| Host | `jerichocheng-Lenovo-Legion-R9000P2021H`, kernel `7.0.0-44-generic`, Ubuntu 24.04 |
| Driver | `kcan.ko` built from SDK 1.5.2, loaded on demand; Secure Boot had to be disabled in BIOS (a DKMS MOK enrollment was prepared first and abandoned) |
| Bus configuration | `ip link set kcan3 type can bitrate 1000000 sample-point 0.8 dbitrate 5000000 dsample-point 0.75 fd on` |
| Hand address | `Sys_id = 0x01` |
| Supply | owner-reported "独立电源已开，有灯"; **no voltage was measured**, manual requires DC 12–27 V |

## 3. Why the first attempts read nothing

Three separate traps, all reproducible:

1. **The SDK frame layout does not apply.** `pyzlg_dexhand` reads with
   `[0x01, address]` and configures feedback with `[0x03, 0x74, …]`; the 021 S
   manual specifies `[0x01, mem_addr, count, 0]` and `[0x03, 0x23, 0x00, 0x00,
   mode, period]`. Every frame built from the SDK was silently ignored.
2. **Classic CAN frames are acknowledged in hardware and ignored by the
   application.** A classic 2.0 frame at 1 Mbit/s makes the bus look healthy
   (ACK, no error frames) but produces no reply. Only CAN FD frames are
   processed. Any "is the device there?" test that only watches ACK is
   therefore misleading.
3. **The `kcan` driver echoes our own TX frames back to every socket as RX**,
   including `candump`. Unfiltered captures show "replies" that are our own
   frames. Every reply in this record was filtered by comparing id+data against
   what had just been sent.

The ACK test used here: send one 0-byte frame, then compare the `ip -s -d link
show kcan3` `RX: errors` counter before and after a 0.3 s window. Zero delta
means a node acknowledged; a delta of hundreds means nobody is on the wire.
`kcan0`–`kcan2` always showed the latter.

Node identity was proven by unplugging CH4: ACK disappeared at t = 40 s and
returned at t = 64 s, while a 10-minute monitor ran (1 Hz). Nothing else was
touched in between.

## 4. Working procedure on this unit

Frames below are CAN FD, `bitrate_switch` on, 8-byte payload sent on
`Sys_id = 0x01`. Replies arrive on `0x80 + Sys_id`.

| Step | Request | Reply observed | Meaning |
|---|---|---|---|
| Clear error | `03 A4 00 00 00 00 00 00` | `0x81`: `03 A4 00 00 01 …` | Byte4 = `01`, success |
| Auto feedback on (period `0x14`) | `03 23 00 00 01 14 00 00` | `0x81`: `03 23 00 00 01 …` | Byte4 = `01`, success |
| Result | — | `0x281` and `0x381` stream continuously | ~25 Hz each, 252 frames in 5 s |

COBID map from manual §5.1.2, confirmed by measurement for the two feedback
streams: `Sys_id+0x00` read/write/global (reply `+0x80`), `Sys_id+0x100`
motion (reply `+0x180`), `Sys_id+0x280` auto feedback (motors, temperature,
voltage, pressure), `Sys_id+0x380` touch, `Sys_id+0x600` errors.

Not answered on this unit: holding-register reads `[0x01, addr, count, 0]` for
`0x00`–`0x05` and input-register reads `[0x04, …]` returned nothing even while
the feedback streams were live, so the firmware version and board ID could not
be read. The `0x00`–`0x05` register table in the manual sits under §6.7
(Modbus), so its addresses are not necessarily the CANFD memory table.

## 5. Measured readings

Snapshot taken 2026-12-07 from `0x281` (5 s window, one frame decoded):

| Field | Value | Note |
|---|---|---|
| Board temperature | 45 °C | manual field `D0-D3`, Int32 |
| Servo 1 hall position | −20 | idle |
| Servo 2 hall position | 45 | idle |
| Servo 3 hall position | 53 | idle |
| Servo 4 (rotation) hall position | 1361 | idle |
| Servo speeds | 0 °/s × 4 | no command sent |
| Servo currents | 0 mA × 4 | no load, no stall |
| Servo temperatures | 32 / 33 / 32 / 37 °C | — |
| Angle sensor 1–4 | 13 / 27 / 32 / 9186 | manual: "解算 data*100", scale not confirmed |
| Touch (`0x381`) | at rest: force 0, direction `0xFFFF`, proximity 0 | **touch IS fitted**: `0xFFFF` means *no contact*. Pressing a fingertip produced directions 0–359, normal force up to **20.000 N** (the sensor's full scale) and proximity up to 14,103,666 raw |

Raw frame kept for reference:
`2d000000ecffffff0000000020000d002d0000000000000021001b003500000000000000
2000200051050000000000002500e223000000000000000000000000` (`0x281`, 64 bytes).

Four servos at 0 °/s and 0 mA means the hand was powered, idle and unloaded —
not stalled, not in over-current protection.

## 6. Vendor-published specifications (manual §4.2, not measured here)

| Parameter | Manual value |
|---|---|
| Fingers / DOF | 3 / 8 DOF |
| Mass | 0.6 kg |
| Drive / transmission | motor drive; gear + tendon + linkage |
| Supply | DC 12–27 V; 0.1 A idle, 2 A peak |
| Payload | 2.5 kg rated, 5 kg maximum (three-finger grasp, palm down) |
| Communication | CAN FD or RS485 (Modbus RTU 115200) |
| Control mode | position control |
| Sensors | angle and vision standard; touch optional |
| Touch specification (optional) | ≥ 50 Hz, 20 N normal range, 0.1 N resolution, 2 % FS accuracy, 45° tangential direction resolution, proximity ≥ 1 cm |
| Camera | 5 MP, 30 fps |
| Service life | 200 000 cycles (vendor lab conditions) |
| CAN FD timing | arbitration 1 Mbit/s at 80 %, data 5 Mbit/s at 75 % |

## 7. Open items

- **Measured in 10.x:** fingers reach 750 (74.5 deg) with zero faults,
  repeatability 0.13-0.18 deg, board id 1, firmware 27143, upgrade/IAP flags 0.
- **Still not measured:** rotation travel (motor 4 does not drive, 10.5),
  per-finger kinematics, payload at reach, current limit, unit serial.
- **Not exercised:** the RS485/Modbus path (no USB-RS485 adapter was connected)
  and the camera (it is not reachable over CAN). Motion on `Sys_id+0x100` and
  the touch sensor were both exercised on 2026-12-07 — see §9.
- **Confirmed on the unit (§9):** the angle-sensor scale (`data*100`, i.e.
  0.01 deg/count) and the 0.1 deg position unit of mode `0x04`, including the
  750 / 1080 end stops. Per-joint zero and backslash remain uncorrected.
- The manual's `0x280` stream also documents motor voltage and pressure fields
  that this unit reports as zero; the exact offsets were not validated beyond
  the fields in §5.

## 8. Not committed

The vendor manual is a copyrighted PDF supplied by the owner. It stays in
`~/00_Inbox/downloads/` and is deliberately absent from this repository, which
has no `LICENSE` and an open asset-licence review. No vendor binary, mesh,
firmware image or capture recording is included.

## 9. Motion and function test, 2026-12-07

Second bench session, same unit, **12 V supply** (the manual allows 12–27 V; the
0x180 control feedback reported a motor-stage voltage of 7160, i.e. 7.16 V, at
that input). Frames follow §5.6. Every step cleared the error latch first, then
commanded, then read `0x281` back. Nothing here was commanded with a payload
attached.

| Mode | Result |
|---|---|
| `0x04` position control | works on all four motors; position unit is **0.1 deg** (fingers 0–750, rotation 0–1080). Command +100 produced +1000 angle counts (+10.00 deg); 750 produced 7466 counts (74.66 deg); 1080 was accepted without a limit fault |
| `0x05` hall-limit position + speed | works; position unit is **hall counts 0–1000**, not degrees. Command 50/100/300 produced hall 52/103/303. Speeds 100 and 350 were both accepted |
| `0x06` torque mode | works; holds a position with a torque setting (100 and 800 both accepted) |
| three-finger coordinated move | all three fingers to 300 (30 deg) and back to 0 in one sequence |
| rotation | reached its 1080 (108 deg) end without a fault |
| touch `0x381` | pressing a fingertip produced directions 0–359, normal force up to **20.000 N** (full scale) and proximity up to 14,103,666; at rest the pads report 0 with direction `0xFFFF` |

Findings that matter for any later control work:

1. **`0x04` and `0x05`/`0x06` do not share a position unit.** 0x04 takes 0.1 deg;
   0x05/0x06 take hall counts. Mixing them changes the motion amplitude by about
   a factor of ten.
2. **Four `0x601` stall/overload reports** (`code 0xEE`, motor 1, type `0x08`)
   appeared during rapid mode switching with large steps. They did **not**
   reproduce with the same moves after the manual's 3 s pause and an error
   clear, so they look like stiction on the first motion after a long idle, not
   a mechanical or drive fault. The manual's own remedy (pause, clear, re-send)
   worked.
3. **Return hysteresis of 0.2–0.9 deg** on a 10–30 deg out-and-back. No per-joint
   zero or backlash compensation is recorded; a repeatability figure would need
   a dial gauge, not the internal sensor.
4. One observation, not yet repeated: after a run in `0x05`, a single `0x04`
   position frame did not appear to take effect. Treat a mode change as needing
   a re-send until this is measured properly.
5. The same pressure fields also appear in the `0x180` control feedback
   (D24–D47), so touch data is available even when only motion frames are being
   answered.

## 10. Gap fill, 2026-12-07 (second session)

Same unit, 12 V supply, after a power cycle the owner performed on the hand
itself (the first attempt reset the USB-CAN adapter instead).

### 10.1 Identity registers

The holding-register table answers over CAN FD, but **only while auto feedback
is off** — at 25 Hz the read replies never get through. Switching the global
feedback mode to query (`0x23` write `0x02`), reading, then restoring auto mode
gives:

| Register | Value |
|---|---|
| `0x00` admin mode | 0 |
| `0x01` board id | **1** |
| `0x02` firmware version | **27143** (`0x6A07`) |
| `0x03` reserved | 0 |
| `0x04` upgrade flag | 0 (normal) |
| `0x05` IAP flag | 0 (not upgrading) |

The settings-table addresses (`0x23` feedback mode, `0x65` max current, `0x6D`
protection temperature) have **no CAN FD read path**: they are write-only
global settings, so the configured protection temperature and current limit
stay unknown.

### 10.2 Travel, all three fingers

With a stall-guard method (step +100, stop as soon as the angle stops changing)
every finger reached the commanded 750:

| Joint | cmd 0 | cmd 750 | span |
|---|---|---|---|
| finger1 | 2 | 7460 | **74.58 deg** |
| finger2 | 28 | 7474 | **74.46 deg** |
| finger3 | 7 | 7459 | **74.52 deg** |

Zero `0x601` frames. The earlier "finger2 stopped at 53 deg, finger3 at 34 deg"
was the locked-out state of 10.4, **not** a mechanical limit.

### 10.3 Repeatability (finger1)

Eight cycles 50 -> 350 -> 50 (5 deg <-> 35 deg), settling 0.9 s:

* at 350: min 3490, max 3503, **spread 0.13 deg**
* at 50: min 480, max 498, **spread 0.18 deg**
* mean offset: -0.04 deg at 35 deg, -0.08 deg at 5 deg

This is the hand's own sensor measuring itself, so it bounds sensor-plus-
mechanics repeatability, not the absolute joint angle.

### 10.4 Lockout hazard (safety relevant)

After three stall reports in one sequence the hand entered a state where it kept
streaming `0x281`/`0x381` and acknowledging every frame, reported **no** `0x600`
error, and ignored motion frames in **all three modes** (`0x04`, `0x05`, `0x06`).
Clearing errors and the manual's 3 s pause did not recover it; only a power
cycle did. Any host must therefore treat "commanded but the measured angle did
not change" as a fault — an absent error frame proves nothing.

### 10.5 Rotation motor does not drive (open)

After the power cycle the three fingers work normally, but the **rotation motor
(4) never energises**: every mode is ignored, `0x180` reports `pwm = 0` and
`current = 0 mA`, and no `0x600` error is raised. Its own temperature read
46 degC (board 45) and fell to 42 degC while idle, so a simple over-temperature
reset at 45 degC is ruled out — the joint still did not respond at 42 degC.

Two further observations, both unexplained:

* `0x180` reports motor 4 at angle 4351 while `0x281` reports 6527 at the same
  time, a 20.8 deg disagreement, unlike motors 1-3 where the two agree.
* the joint can be **back-driven**: moving the fingers alone changed the
  rotation reading from 6527 to 7080 with no rotation command, and `0x180`
  shows a persistent `speed = -9 deg/s`.

**Cold boot ruled out a thermal cause.** The hand was powered off at 17:34:41
and back on at 17:53:57 (19 minutes, reaching 27/28/28/32 degC on the four
motors). Immediately after that boot, with an automated watcher that armed
feedback and commanded within ~2 s:

| Check | Result |
|---|---|
| finger1 control, 100 then 0 | angle 16 -> 1026 -> 43, moved normally |
| rotation hold / +50 / hold (cold) | angle 6878 unchanged, `0 mA`, no `0x600` |
| rotation travel | **0 counts** |

So at room temperature, in the same frames and on the same `Sys_id`, finger 1
follows commands while the rotation motor does not, and nothing is reported.
Temperature, lockout and protocol are all excluded: this is a **hardware or
firmware fault of the rotation drive** and belongs with the vendor.

### 10.6 Not done

RS485/Modbus was not tested: no USB-RS485 adapter was available and the owner
opted to skip it. The camera is not reachable over CAN.
