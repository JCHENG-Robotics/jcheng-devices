# Evidence — AgileX PiPER X official data pull, 2026-11-28

> Status: **extracted and cross-checked offline**. Nothing was measured on a
> physical unit. No device was opened, no SDK was built or run, no motion
> command was sent and no vendor file, mesh, manual or binary is copied into
> this repository.
> Scope: official vendor facts used by `agilex.piper-x` and
> `agilex.agx-gripper` in the device registry.

## 1. Sources

| Source | Reference | Retrieved | What it supplied |
|---|---|---|---|
| AgileX PiPER X user manual, zh-Hans | <https://kb.agilex.ai/s/agx-robot-arm-products-cn-en/p/pWVjLJsYc0>, version V1.1.0 (2026-01-25), 13 262 characters | 2026-11-28 | Complete performance table, joint ranges and speeds, optional gripper and teach-pendant tables, Modified DH table, electrical/end-effector interfaces, CAN setup, teaching/zero procedure, host-software functions, firmware upgrade, maintenance |
| AgileX product page, zh-Hans | <https://www.agilex.ai/products/piper-x-6-dof-robotic-arm-spherical-wrist> | 2026-11-28 | Public specification table and accessory list; same joint table as the manual |
| AgileX product page, English | <https://global.agilex.ai/products/piper-x-6-dof-robotic-arm-spherical-wrist> | 2026-11-28 | 6 DOF, 1.5 kg payload, 4.5 kg weight, 669 mm reach, ±0.1 mm repeatability; FAQ and accessory list; "Download Manually" link to the PDF manual |
| PiPER X user manual PDF | <https://cdn.shopify.com/s/files/1/0551/0630/6141/files/PIPER_X_USER_MANUAL.pdf?v=1791861496> (5 144 753 bytes, content-type `application/pdf`), linked from the English product page | 2026-11-28 | Header check only; the PDF was not copied. Its text is covered by the V1.1.0 manual page above; the download was stopped after the official page content was cross-checked |
| AgileX CAN protocol manual, "AGX Protocol——Outside" / 《机械臂对外通信协议2025010》 | <https://kb.agilex.ai/s/agx-old-archive/p/J1x3uzOt4N>, 17 367 characters; linked from the PiPER X manual §6 and from the PiPER-X CAN protocol page <https://kb.agilex.ai/s/agx-robot-arm-products-cn-en/p/UkT4fapQGm> | 2026-11-28 | CAN 2.0B, 1000 K, Motorola/MSB, frame IDs `0x150`–`0x15F`, `0x2A1`–`0x2A8`, `0x470`–`0x47C`, MIT encoding, units, e-stop behaviour |
| AgileX `agx_arm_urdf` | <https://github.com/agilexrobotics/agx_arm_urdf>, `main` at `680fa925cd00db7e2628563d2edc5540963045de` (2026-10-15), MIT, © 2026 aalicecc | 2026-11-28 | `piper_x/urdf/piper_x_description.urdf`, `piper_x_with_gripper_description.xacro` and `agx_gripper/urdf/agx_gripper_description.urdf`: joint names, types, axes, origins, limits, velocity/effort, masses, mimic gripper |
| AgileX `agx_arm_ros` | <https://github.com/agilexrobotics/agx_arm_ros>, branch `ros2` at `747d0722074d4cebc095d8d44f3ef68d2023ba6f` (2026-11-19), MIT | 2026-11-28 | `arm_type:=piper_x`, ROS 2 control/feedback topics and services, MoveIt `joint_limits.yaml`, CAN documentation (1 000 000 bps), TCP-offset documentation, gripper joint contract |
| AgileX `pyAgxArm` | <https://github.com/agilexrobotics/pyAgxArm>, `master` at `d90e234ba8e408cfa964b38aa9120b3131fc9f85` (2026-10-15), **LGPL-3.0** | 2026-11-28 | `ArmModel.PIPER_X`, joint-limit preset, Modified DH preset, torque coefficients, `move_j`/`move_p`/`move_l`/`move_c`/`move_js`/`move_mit`/`move_cpv`, firmware routing and J4/J5 sign overrides, AgxGripper API |
| AgileX `piper_sdk` | <https://github.com/agilexrobotics/piper_sdk>, `master` at `b847e5393a7ce6ff8508d713eca7bdd3a42421b4` (2026-10-14), MIT | 2026-11-28 | Legacy V2/V3 CAN SDK; its README points new work at `pyAgxArm` and it does not name PiPER X |

The repositories above are also materialised outside the repository at
`~/.local/share/jcheng/assets/piper_x/` (618 files, 38 673 663 bytes, with
`PROVENANCE.json` and `SHA256SUMS`). The cache matches the four pinned commits
above. Nothing from it is committed here.

## 2. Official specification table

Manual V1.1.0 §1.2, cross-checked against the zh-Hans and English product
pages. Degrees and millimetres are the published values.

| Fact | Value | Note |
|---|---|---|
| DOF | 6 | all sources agree |
| Rated payload | 1.5 kg | all sources agree |
| Arm mass | 4.5 kg | all sources agree; the English page FAQ also states 4.5 kg |
| Working radius | 669.59 mm | manual; product page rounds to 669 mm |
| Repeatability | ±0.1 mm | all sources agree |
| Supply voltage | DC 24 V | do not exceed 26 V; an external supply must hold ≥10 A |
| Power | max ≤120 W, typical ≤40 W | manual |
| Communication | CAN | CAN 2.0B, 1 Mbps, Motorola/MSB |
| Controller | integrated in the base | manual |
| Control methods | drag teaching / offline trajectory / API / host software | manual |
| External ports | 1 power, 1 CAN | manual |
| End-effector port | XT30 2+2, 24 V, 2 A max, CAN | AgileX devices only; do not attach third-party CAN devices |
| Base mounting | 70 mm × 70 mm, 4 × M5 | manual |
| Mounting | tabletop | manual |
| Material | aluminium-alloy skeleton, plastic housing | manual |
| Protection | IP22 unless a custom IP rating is ordered | manual safety section |
| Operating temperature | −20…50 °C | manual |
| Humidity | 25…85 % RH, non-condensing | manual |
| Noise | <60 dB | manual |
| Collision levels | 1–8, configurable per joint | host software |
| Joint-limit / speed / acceleration settings | editable per joint through the host software or CAN `0x474`–`0x475` | the delivered unit's configuration must be read before use |
| Optional gripper | two-finger, 0–100 mm, 40 N rated / 50 N max, 500 g, DC 24 V | see §5 |
| Optional teach pendant | 550 g, ±0.5 mm, 0–100 mm, 40 N rated / 50 N max (force control and force feedback) | not registered as a profile |

## 3. Joint catalog and the recorded source conflict

Two official source families disagree on the joint ranges.

| Joint | `piper_x` URDF and `pyAgxArm` preset (deg) | Manual V1.1.0 and product page (deg) | Catalog used in `agilex.piper-x` (deg) | Manual max speed (deg/s) |
|---|---|---|---|---|
| `joint1` | −150.0 … 150.0 | −154 … 154 | −150.0 … 150.0 | 180 |
| `joint2` | 0.0 … 180.0 | 0 … 195 | 0.0 … 180.0 | 195 |
| `joint3` | −170.0 … 0.0 | −175 … 0 | −170.0 … 0.0 | 180 |
| `joint4` | −89.0 … 89.0 | −90 … 90 | −89.0 … 89.0 | 225 |
| `joint5` | −89.0 … 89.0 | −90 … 90 | −89.0 … 89.0 | 225 |
| `joint6` | −170.0 … 170.0 | −165 … 165 | −165.0 … 165.0 | 225 |

- At extraction time the proposed catalog took the **per-joint intersection** of
  the two official source families, so no entry was wider than any official
  claim. The profile no longer records a joint travel range (0.3.1,
  2026-12-04); this table remains as provenance only.
- The URDF values are radians (`2.6179938`, `3.1415926`, `2.9670597`,
  `1.553343`, `2.9670597`), converted to degrees here. The URDF also declares
  `velocity="5"` rad/s (≈286.5 °/s) and `effort="100"` for every arm joint.
  The profile now records neither speed set; both remain here as provenance.
  `effort="100"` is model
  data, not a torque authority or a safety limit.
- The manual's own product-page text says "J6 ±170°" while its specification
  table says J6 ±165°; the table value is recorded.
- Why the sets differ is not documented. One plausible reading is that the
  URDF and SDK preset carry conservative/configured soft limits while the
  manual publishes a wider mechanical range, but this is **not** confirmed by
  AgileX and is not treated as fact.
- The firmware stores per-joint limits that the host software can edit
  (`0x474` writes `0.1°` units, `0x475` writes acceleration); the delivered
  unit's values must be read before any limit use.

## 4. Kinematic model

The manual's Modified DH table matches the URDF joint origins and the
`pyAgxArm` `ROBOT_MDH_PRESET` for `piper_x`.

| Link | d (mm) | a (mm) | alpha (rad) | offset (rad) |
|---|---|---|---|---|
| L1 | 123 | 0 | 0 | π |
| L2 | 0 | 0 | π/2 | π × 7.78 / 180 = 0.1357866 |
| L3 | 0 | 285.03 | 0 | 162.61 / 180 × π = 2.8380799 |
| L4 | 0 | 273.64 | 0 | π × 4.62 / 180 = 0.0806342 |
| L5 | 0 | 74.66 | −π/2 | π/2 |
| L6 | 35.26 | 0 | π/2 | 0 |

- Every arm joint is `revolute` about `z`; the URDF joint order is
  `base_link → link1 → … → link6`.
- URDF link masses: `base_link` 1.02, `link1` 0.71, `link2` 1.16, `link3` 0.67,
  `link4` 0.39, `link5` 0.35, `link6` 0.016554 kg; sum 4.316554 kg, below the
  published 4.5 kg arm mass (flange, fasteners, cable and housing differences
  are not modelled).
- The URDF has no TCP link. `agx_arm_ros` publishes a `tcp_link` from the
  `tcp_offset` parameter, default `[0, 0, 0, 0, 0, 0]`. No PiPER X-specific
  flange-to-TCP distance is published; the `0.1425 m` example in the TCP
  document is for the standard PiPER with a gripper and must not be applied to
  the X.
- Singular configurations documented by the manual: `J1` coaxial with `J5`;
  `J1` coaxial with `J6`.

## 5. End effector — AGX Gripper

The optional two-finger gripper is an AgileX device driven over the arm's
end-effector CAN port. It is registered separately as `agilex.agx-gripper`.

| Fact | Value | Source |
|---|---|---|
| Opening | 0–100 mm | manual §1.2; product page |
| Rated gripping force | 40 N | manual §1.2 |
| Maximum gripping force | 50 N | manual §1.2 |
| Repeatability/accuracy | ±0.5 mm | manual §1.2 |
| Mass | 500 g | manual §1.2 |
| Supply / power | DC 24 V; max ≤50 W, typical ≤30 W | manual §1.2 |
| Communication | CAN through the arm's XT30 2+2 port | manual §1.2, §2.1.2 |
| Contact surface | rubber | manual §1.2 |
| Mounting | flange | manual §1.2 |
| URDF joint | `gripper`, prismatic `0…0.1 m`, `effort="10"`, `velocity="3"` | `agx_gripper_description.urdf` |
| URDF mimic fingers | `gripper_joint1` 0…0.05 m ×0.5, `gripper_joint2` −0.05…0 ×−0.5 | `piper_x_with_gripper_description.xacro` |
| ROS contract | one `gripper` joint, position in metres in `[0, 0.1]`, `effort` used as force in N | `agx_arm_ros` README |
| SDK contract | `move_gripper_m(value, force)` and `move_gripper_deg(value, force)`; feedback `force` in N with a documented range `[0.0, 3.0]` | `pyAgxArm` AgxGripper API |
| CAN frames | command `0x159`: stroke `int32` × 0.001 mm and torque `int16` × 0.001; feedback `0x2A8` | protocol manual |

Recorded conflict: the manual publishes 40 N rated / 50 N maximum gripping
force, while the SDK's gripper feedback documents a `[0, 3]` N force range.
The three values do not reconcile; the force scale and its unit on the wire
must be confirmed on a unit. The URDF's `velocity="3"` and `effort="10"` are
model values, not measured limits.

## 6. CAN and ROS 2 interface

CAN layer (manual §6 and protocol manual):

- CAN 2.0B standard frames, 1 Mbps (1000 K), Motorola (MSB) byte order.
- Feedback from the arm: `0x2A1`–`0x2A8` (offsettable to `0x2B1`–`0x2B8` or
  `0x2C1`–`0x2C8`); control from the host: `0x150`–`0x15F` (offsettable to
  `0x160`–`0x16F` / `0x170`–`0x17F`); configuration: `0x470`–`0x47C`.
- `0x2A1` reports control mode, arm status, motion-mode feedback, teach
  status, motion status, trajectory index, error code and per-joint
  limit/communication flags. Joint angles are `int32` in 0.001° on `0x2A5`–
  `0x2A7`; the gripper is on `0x2A8`.
- `0x150 byte0=1` is a fast software stop; the joints enter damping mode.
  **The arm has no brakes, so it may fall slowly.** `0x150 byte0=2` exits
  damping mode; the motors must be re-enabled with `0x471` before motion.
- `0x471` enables/disables motors (`byte0=7` means all joints); `0x151`
  selects standby/CAN control and the motion mode with a speed percentage;
  `0x155`–`0x157` set joint targets; `0x152`–`0x154` set Cartesian targets;
  `0x158` marks arc points; `0x15A`–`0x15F` are the six MIT frames.
- MIT frames carry `p_des`, `v_des`, `kp`, `kd`, `T_ref` and a 4-bit CRC.
  `pyAgxArm` documents `p_des` in `[-12.5, 12.5] rad`, `v_des` in
  `[-45, 45] rad/s`, `kp` in `[0, 500]`, `kd` in `[-5, 5]`; `t_ff` ranges are
  firmware-dependent.
- CAN termination: the base has two resistor switches; the manual states a
  factory default of 60 Ω (switch 1 on, 2 off) and gives a multi-slave setting.
  This is a vendor statement about the switch setting, not a measurement.

ROS 2 layer (`agx_arm_ros`, `arm_type:=piper_x`):

- Feedback: `/feedback/joint_states` (position rad, velocity rad/s, effort
  N·m), `/feedback/tcp_pose`, `/feedback/arm_status`, `/feedback/motor_status`,
  `/feedback/leader_joint_states` (leader mode), `/feedback/gripper_status`
  (with `agx_gripper`), `/feedback/hand_status` (Revo2 only).
- Control: `/control/joint_states`, `/control/move_j`, `/control/move_p`,
  `/control/move_l`, `/control/move_c`, `/control/move_js`, `/control/move_mit`,
  `/control/move_cpv` (firmware-dependent), `/control/hand` and
  `/control/hand_position_time` (Revo2 only).
- Services: `/enable_agx_arm` (`SetBool`), `/move_home`, `/emergency_stop`,
  `/exit_teach_mode`.
- Rates: joint, TCP and leader feedback use `pub_rate` (default 200 Hz);
  status topics publish at 30 Hz; motor feedback older than 2 s is `STALE`.
- `/emergency_stop` is a **software** stop, not a certified hardware
  emergency stop. The manual's emergency procedure is host-software pause or
  unplugging power; unplugging de-energises the joints and drops the arm.

## 7. Firmware and joint-sign facts

`pyAgxArm` routes Piper models by firmware (`S-VX.X-X`):

| Firmware | SDK profile | PiPER X behaviour |
|---|---|---|
| ≤ S-V1.8-2 | `PiperFW.DEFAULT` | base behaviour |
| S-V1.8-3 … S-V1.8-7 | `PiperFW.V183` | versioned routing |
| S-V1.8-8 | `PiperFW.V188` | `move_mit` negates `p_des`/`v_des`/`t_ff` on joints 4 and 5; `move_cpv_pos` negates `pos` on joints 4 and 5 |
| ≥ S-V1.8-9 | `PiperFW.V189` | `move_mit` sign workaround removed (fixed in firmware); `move_cpv_pos` still negates `pos` on joints 4 and 5 |

`move_cpv_vel` negates `vel` on joints 2 and 3 for PiPER X (joints 1, 4, 5 and
6 keep the requested sign). These are SDK/firmware conventions, not measured
joint directions; they must be verified on the actual unit and firmware before
closing any control loop.

The manual documents zero-position alignment (J1 on the base mark, J2/J3
lowered against their limits, J4 raised against its limit, J5 turned clockwise
against its limit, J6 at the current position) and the host-software
"set all zeros" step. No zero offsets are recorded here.

## 8. Licensing and repository policy

| Asset | Licence | Copied here? |
|---|---|---|
| `agx_arm_urdf` (URDF, meshes) | MIT | No |
| `agx_arm_ros` (ROS 2 driver, MoveIt config) | MIT | No |
| `piper_sdk` | MIT | No |
| `pyAgxArm` | LGPL-3.0 | No |
| PiPER X manual / product pages / CAN protocol page | vendor documentation, cited only | No; the PDF download was stopped and no PDF is stored in the repository |
| `agx_arm_sim` (linked from the manual for MoveIt2/Gazebo/Isaac Sim) | no `LICENSE` file; README claims MIT | No; not redistributable until a licence is present |

The vendor files stay in the external cache; the repository keeps only cited
facts. `scripts/check_repo_gate.sh` enforces the no-mesh/no-blob/no-LICENSE
rules.

## 9. Cross-checks and recorded conflicts

1. **Joint ranges:** URDF + `pyAgxArm` preset (`±150 / 0…180 / −170…0 /
   ±89 / ±89 / ±170`) disagree with the manual + product page (`±154 /
   0…195 / −175…0 / ±90 / ±90 / ±165`). The profile records neither set; both
   are kept here, and the delivered unit's firmware limits are authoritative.
2. **J6:** the product page body text says ±170°, its table says ±165°, the
   manual table says ±165°, and the URDF/SDK say ±170°. The catalog uses
   ±165°.
3. **Joint speed:** URDF/MoveIt declare 5 rad/s (≈286.5 °/s) for all joints;
   the manual publishes 180/195/180/225/225/225 °/s. The profile records
   neither; both remain here as provenance.
4. **Mass:** URDF link masses sum to 4.316554 kg; the published arm mass is
   4.5 kg. No reconciliation is claimed.
5. **Gripper force:** manual 40 N rated / 50 N max vs `pyAgxArm` feedback
   range `[0, 3] N`; unresolved.
6. **Rotation direction:** `pyAgxArm` documents J4/J5 sign negations that
   change between firmware S-V1.8-8 and S-V1.8-9; the URDF carries no
   behavioural sign statement. Unverified on hardware.
7. **Protocol scope:** the PiPER X manual's §6 link resolves to the shared
   Piper-series "AGX Protocol——Outside" manual, not a PiPER X-only protocol
   document. The PiPER-X CAN page is a one-line pointer to the same document.
8. **Payload:** only the 1.5 kg rated figure is published. No payload-at-reach
   curve data is available; the manual shows a load curve as an image only.

## 10. What remains open

- Measured joint signs, zero offsets and direction on the owner's unit,
  including the firmware-dependent J4/J5 conventions.
- The unit's actual firmware version and its configured joint limits, speed
  and acceleration (`0x473` read-back).
- Payload at reach, repeatability under load and the reachable envelope; the
  reach is vendor-published only.
- TCP/flange geometry with the gripper and the teach pendant; no PiPER X
  value is published and the standard-PiPER `0.1425 m` example does not apply.
- Gripper force scale and calibration; the 40 N/50 N and `[0, 3] N` figures
  conflict.
- Per-unit calibration, serial numbers and instance records
  (`agilex.piper-x@…` is an example only).
- The `jcheng-system` runtime `robot-profile.v1` for a unit (servo mapping,
  tightened limits, workspace, table plane). This repository stays
  declarative.
- An ecosystem control adapter. The official ROS 2 stack and `pyAgxArm` are
  cited as vendor-public integration data; neither is installed, executed or
  trusted by this repository.
- Asset adoption: no URDF/mesh is committed while the organisation licence
  and asset review is open. The manual §8 links an official PIPER-X STEP model
  page (`https://kb.agilex.ai/s/agx-robot-arm-products-cn-en/p/piper-x-J0RHTvPI9s`);
  the model was not downloaded or committed.

## 11. Reproduce

The official pages can be re-read without installing anything:

```bash
# Product pages
curl -L https://www.agilex.ai/products/piper-x-6-dof-robotic-arm-spherical-wrist
curl -L https://global.agilex.ai/products/piper-x-6-dof-robotic-arm-spherical-wrist

# Manual V1.1.0 is served by the official documentation service (read-only)
# doc_id 01a06659-2d4e-7029-bc64-63f9352b34a6
# CAN protocol manual doc_id 01a181f3-0359-7a3d-95ab-d23ef348b466
# Endpoint: https://service.agilex.ai/agilex-docs/mcp

# Official repositories at the pinned commits
git clone --depth 1 --filter=blob:none --sparse \
  https://github.com/agilexrobotics/agx_arm_urdf.git
cd agx_arm_urdf
git sparse-checkout set piper_x agx_gripper
git rev-parse HEAD   # expect 680fa925cd00db7e2628563d2edc5540963045de
```

The cached bundle is at `~/.local/share/jcheng/assets/piper_x/`; verify it
with its `SHA256SUMS` and `PROVENANCE.json`. Do not build or run the vendor
stack from this repository.

## 12. Related

- [PiPER X profile](../../registry/devices/agilex.piper-x.yaml)
- [AGX Gripper profile](../../registry/devices/agilex.agx-gripper.yaml)
- [Device asset inventory](../../docs/DEVICE_ASSET_INVENTORY.md)
- [Asset layout](../../docs/ASSET_LAYOUT.md)
- [Device registry rules](../../docs/DEVICE_REGISTRY.md)
- PiPER X research record: `jcheng-research/references/manipulation/piper-x-assets.md`
  in the workspace (asset/licence audit; not a device profile)
