# Read-only state source inventory (Gate A)

> Status: **audited 2026-12-10 on the live PiPER cell.** This document is the
> Gate A evidence for `tools/readonly_state_recorder.py`. It records what is
> actually observable, from which code path, with which units and clock
> domains, and what is explicitly **not** observable. It does not claim
> anything the bus or the running processes do not show.

## 0. Environment

| Item | Value | Evidence |
|---|---|---|
| Recorder host | Orin, `ckw@192.168.5.31` (Ubuntu, kernel 7.0.0-44) | `ssh` session, 2026-12-10 |
| Arm bus | `can_follower1`, classic CAN 2.0B, 1 Mbit/s, `ERROR-ACTIVE` | `ip -details -statistics link show can_follower1` |
| Second bus | `can_leader1`, UP but **silent** (0 frames in 3 s; `rx_packets` unchanged) | `candump -T 3000 can_leader1`, `/sys/class/net/can_leader1/statistics/rx_packets` |
| Running robot process | `teach_observer.py` only (passive 0x2A1 monitor, no writes) | `ps -eo pid,cmd` |
| ROS graph | not running (only `/opt/ros/jazzy` installed; no ROS processes) | `ps`, `systemctl --user` |
| Existing read-only driver | `jcheng_vendor.piper_readonly` (receive-only SocketCAN) | `~/jcheng-system/ros2_ws/src/jcheng_vendor/jcheng_vendor/piper_readonly.py` |
| Vendor SDK | `piper_sdk@b847e539`, `pyAgxArm@d90e234b` materialised locally, not running | `~/.local/share/jcheng/assets/piper_x/` |

## 1. Field-by-field contract

| Target | Actual source / API | Passive? | Update rate observed | Native time / sequence | Units and frame | Verdict |
|---|---|---|---|---|---|---|
| Timestamp | host clock at frame reception and at sample assembly | n/a | per sample 10 Hz | CAN frames carry **no** source timestamp or sequence; host monotonic is the only time base | UTC wall + `CLOCK_MONOTONIC` | available, no source time |
| Joint angles | CAN `0x2A5`/`0x2A6`/`0x2A7`, decoded by `PiperChannelState.apply` | yes | ~200 Hz per frame ID | none; local reception time only | `int32` × 0.001°, vendor controller zero; converted to rad | available, **measured feedback** |
| Flange pose | CAN `0x2A2`/`0x2A3`/`0x2A4` (end-effector pose) | yes | ~200 Hz per frame ID | none; local reception time only | position `int32` × 0.001 mm; rotation `int32` × 0.001 deg, XYZ Euler order; base frame, J6/flange child | available, **SDK-reported end pose** |
| SDK TCP | none on the wire | — | — | — | `pyAgxArm.get_tcp_pose()` is flange + a **host-side** `tcp_offset`; the offset has no CAN readback and no SDK process is running | **BLOCKED** (`SDK_TCP_UNAVAILABLE`) |
| Gripper request | existing gateway audit JSONL (`~/gateway_contact6.jsonl`) | yes (file read) | event, last at 2026-12-06T09:52:15.500719Z | event `created_at`, `idempotency_key` | gateway key `position_rad`; per `piper_executor.py` the value is converted as `int(round(position*1e6))` to 0.001 mm, and the piper_x profile defines travel 0…0.0995 m; recorded as m with the raw key retained | **held_event**, no live request stream |
| Gripper feedback | CAN `0x2A8` | yes | ~200 Hz | none; local reception time only | byte 0-3 `int32`: width µm if byte7=0x00, angle mdeg if 0x01; byte 4-5 `int16` force mN; byte 6 status bits; byte 7 mode | available, **measured feedback** |

### 1.1 Joint angles

- Code: `piper_readonly.py` `decode_joint_pair()` and `PiperChannelState.apply()`.
- Frame layout: two signed big-endian `int32` in each of `0x2A5` (joint 1-2),
  `0x2A6` (3-4), `0x2A7` (5-6), unit 0.001°.
- This is the controller's **measured** joint feedback, not the target. No
  target/command frame (`0x155`–`0x157`) exists on the bus during the run.
- `PiperChannelState` records a separate monotonic receipt time for every
  joint; a cached value is never refreshed by an unrelated frame.

### 1.2 Flange pose

- Frame layout from the vendor protocol: `0x2A2` = X,Y; `0x2A3` = Z,RX;
  `0x2A4` = RY,RZ. Each is a signed big-endian `int32`.
- Units: position in 0.001 mm and rotation in 0.001°, XYZ rotation order
  (`piper_sdk/demo/V2/piper_read_tcp_pose.py`, lines 24-25).
- Identity: the same SDK exposes this as `get_flange_pose()` and names it
  "J6 Pos" before applying the tool offset to obtain TCP
  (`piper_read_tcp_pose.py`, lines 100-126; `pyAgxArm` `arm_driver_abstract.py`,
  `get_flange_pose` / `get_tcp_pose`).
- Reference frame: the vendor describes the pose as the arm base frame; the
  recorder labels it `reference_frame="base"` (not `base_link`, which is a URDF
  name) and `child_frame="flange_J6"`.
- The recorder converts the XYZ Euler angles to a quaternion with the same
  convention as the official ROS node (`R.from_euler("xyz", ...)`,
  `agx_arm_ctrl_single_node.py`, `_publish_pose`). Raw Euler values are kept.

### 1.3 SDK TCP — blocked

- `pyAgxArm.get_tcp_pose()` reads the flange pose and composes it with
  `self._T_f_t`, a **process-local** offset set by `set_tcp_offset()`
  (`arm_driver_abstract.py`, lines 325-408). There is no CAN frame that reports
  the active offset, and no SDK/gateway process is running now, so the offset
  that a hypothetical SDK would use is unknown.
- The vendor ROS stack publishes `/feedback/tcp_pose`, but that is the same
  composition. It is not a distinct measured field.
- Therefore `sdk_tcp.value = null`, `reason = SDK_TCP_UNAVAILABLE`. No
  `flange × guessed offset` value is presented as SDK TCP. A separate
  `derived_tcp` field is also null because no offset source is verified.

### 1.4 Gripper request

- Source: existing command-audit JSONL written by the production gateway, not a
  live request stream. The newest event found is in
  `~/gateway_contact6.jsonl`:
  `created_at=2026-12-06T09:52:15.500719+00:00`, `request.kind=GRIPPER`,
  `request.gripper.position_rad=0.0995`, `result.outcome=COMPLETED`,
  `result.bus_verified=true`, `idempotency_key=grasp-gripper-1796550734487...`.
- This is an **already received request**, not proof of execution or arrival.
  The recorder marks it `status=held_event`, `source_kind=command_event` and
  keeps the source file path and SHA-256. It never sends a request.
- Units: the gateway key says `position_rad`, but `piper_executor.py` converts
  the value with `angle = int(round(position * 1e6))` into the 0.001 mm gripper
  stroke, and `configs/robots/piper_x/profile.yaml` defines the travel as
  0…0.0995 m. The recorder stores the value as **m** and records the raw key and
  this derivation in `raw`, rather than mislabelling it rad.
- No live request event occurred during the audited window. The recorder
  distinguishes `NO_REQUEST_OBSERVED` (no event) from
  `REQUEST_SOURCE_UNAVAILABLE` (no audit source).

### 1.5 Gripper feedback

- `0x2A8` byte definitions (`pyAgxArm`
  `.../agx_gripper/default/feedback/arm_feedback_gripper.py` and
  `.../drivers/effector/agx_gripper/default/parser.py`, `decode_2A8_gripper`):
  - bytes 0-3 `int32`: width in µm when byte 7 = `0x00`, angle in mdeg when
    byte 7 = `0x01`;
  - bytes 4-5 `int16`: force in mN;
  - byte 6: status bits (bit 6 = driver enabled);
  - byte 7: mode.
- Observed sample `00 01 71 EC 00 04 40 00`: mode `0x00` (width),
  94 700 µm = 0.0947 m, force 4 mN, status `0x40` (driver enabled only).
- This is measured feedback. It is not copied into `gripper_request`, and the
  historical request is not used to fill feedback.

## 2. Read path and safety audit

### 2.1 Path selection

1. No running read-only state gateway or atomic snapshot service exists on the
   cell. The only running robot process is a passive 0x2A1 observer.
2. No ROS 2 state topics are published (no ROS graph).
3. The audited local driver `PiperReadOnlyBus` is reused. It creates a
   `CAN_RAW` socket, binds one interface, sets non-blocking, and exposes
   `receive()` and `close()` only. It has **no send method**.
4. Everything else is `BLOCKED` or `UNAVAILABLE` as stated above.

### 2.2 Call-chain audit

- `PiperReadOnlyBus.__init__` → `socket.socket(AF_CAN, SOCK_RAW, CAN_RAW)` →
  `bind((interface,))` → `setblocking(False)`. No `send`, no `setsockopt` that
  changes the bus, no interface configuration.
- `receive()` → `select` + `recv`; frames are decoded in user space.
- `PiperChannelState.apply()` is pure decoding plus a monotonic timestamp.
- The recorder's RX thread only calls `receive()`/`apply()` and updates a
  thread-safe cache. Disk I/O happens on a separate writer thread.
- Exit closes the socket and stops the threads. It never calls a vendor
  stop/disable/shutdown API, because no SDK or control process is opened.

### 2.3 Bus census (passive)

`candump -T 5000 can_follower1` (5 s, no writes):

| CAN ID | Frames / 5 s | Interpretation |
|---|---:|---|
| `0x2A1` | 999 | arm status |
| `0x2A2`–`0x2A4` | 999 each | end-effector pose |
| `0x2A5`–`0x2A7` | 999 each | joint feedback |
| `0x2A8` | 998 | gripper feedback |
| `0x251`–`0x256` | 499 each | motor/driver status (not consumed) |
| `0x261`–`0x266` | 100 each | slow driver info (not consumed) |
| `0x212` | 5 | 1 Hz frame (not consumed) |

No `0x150`–`0x15F` command frames were present in the census.

### 2.4 Zero-transmit evidence

- `tx_packets` on `can_follower1`: 319 538 before a 5 s passive sniff,
  319 538 after → **delta 0**.
- The recorder's source module is scanned by a unit test for forbidden
  send/control tokens; the only socket calls in the audited driver are
  `socket`, `bind`, `setblocking`, `select`, `recv`, `close`.

### 2.5 Existing robot state

`0x2A1` observed as `02 00 01 02 00 00 00 00`:

- `ctrl_mode=0x02` (teaching), `arm_status=0x00` (normal), `err_code=0`.
- This is the existing state. The recorder does **not** exit teaching, enable
  motors, reset faults or change modes. It records the state as observed.

### 2.6 Leader bus

`can_leader1` is UP but produced zero frames and its `rx_packets` counter did
not change during the audit. It is reported as `no_frames_observed` in run
metadata. No state is invented for it. The right arm / DexHand is therefore
not part of this live validation.

## 3. Explicit unknowns and blockers

| Item | Status | Reason |
|---|---|---|
| SDK native TCP pose | BLOCKED | no CAN field; offset is host-side and not readable; no SDK process |
| Tool offset / derived TCP | BLOCKED | no verified per-cell offset source in the running system |
| Dedicated flange pose separate from end pose | NOT AVAILABLE | the vendor broadcasts one end-effector pose; the SDK identifies it as the J6/flange pose |
| Live gripper request stream | NOT OBSERVED | no command transport running; only a historical audit event exists |
| Right arm / DexHand | BLOCKED | `can_leader1` is silent; the hand is not readable on the arm bus (see DexHand evidence) |
| Source device timestamps / sequence numbers | UNAVAILABLE | CAN feedback frames carry neither |
| Hardware CAN timestamps | NOT USED | the audited driver uses user-space `time.monotonic()`; no `SO_TIMESTAMPNS` claim |

## 4. Threshold freeze (before the formal run)

| Parameter | Frozen value | Basis |
|---|---|---|
| Sample rate | 10 Hz | task default |
| Measured source period | 5 ms per frame ID (200 Hz) | 5 s census, 999 frames per ID |
| Freshness threshold | 200 ms | `max(3 × 5 ms, 2 × 100 ms)` |
| Expected source update p95 | 5 ms (field frame), max 25 ms | 5 × source period; calibrated once with Gate C, then frozen |
| Receive-skew p95 | 200 ms | 2 × sample period |
| Quaternion norm tolerance | 1e-3 | frozen here |
| Request freshness | N/A | event source; age is not a staleness fault |

The clean 60 s Gate C run (`20261210T015302.687481Z`) measured source-frame
intervals of p95 5.023 / 5.022 / 5.018 ms (joints / pose / gripper) and maxima
of 5.304 / 5.430 / 5.404 ms, below the 25 ms bound. The threshold was therefore
**not** revised. Per-ID intervals use the kernel `SO_TIMESTAMP` value on the
same receive-only socket; the sample `received_monotonic_ns` and `age_ms` use
the local dequeue monotonic clock. Kernel timestamps are receive-side, not
device time, and are never presented as a source timestamp.

An earlier 60 s attempt that overlapped an existing lerobot rollout is
discarded (it is not a quiet baseline). See
`evidence/20261210_readonly_state/README.md`.
