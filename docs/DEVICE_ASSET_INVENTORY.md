# Device Asset Inventory — ArmPi Ultra / PiPER X / AR5 / DexHand021 S

> Status: **read-only inventory (2026-11-28)**. No file was moved, deleted or
> copied. Private vendor assets are listed by category and stay outside the
> repository; they are not committed or pushed.

## 1. Rules

- **Device Model vs Device Instance.** A device profile ID names the model
  (`hiwonder.armpi-ultra`, `agilex.piper-x`, `rokae.ar5`). A real unit is an
  instance (e.g. `hiwonder.armpi-ultra@armpi-lab-01`); the `@instance` part is
  not part of the registry ID and must be recorded in deployment metadata.
- **DOF is an attribute, not a name.** Five/six/seven axes never replace the
  vendor + model ID.
- Missing or unverified values are explicit (`unverified`, `not recorded`,
  `data_missing`), never guessed.
- Vendor SDKs, manuals, calibration and raw data are checked for license and
  confidentiality before any public commit. Paths below are categories, not
  publishable links.

## 2. ArmPi Ultra (5-DoF, reference)

| Field | Value |
|---|---|
| Model ID | `hiwonder.armpi-ultra` |
| Vendor / product | Hiwonder / ArmPi Ultra |
| DOF | 5 (arm) + gripper |
| Status | **reference**; ArmPi Ultra × ore_sorting is the only full reference integration |
| Device profile | `<workspace>/jcheng-devices/registry/devices/hiwonder.armpi-ultra*.yaml` (public) |
| Deployment profile | `<workspace>/jcheng-system/configs/robots/armpi_ultra/{profile,readonly_mapping,safety_overlay}.yaml` (public; runtime authority) |
| Simulation | `<workspace>/jcheng-simulation/ros2_ws/src/jcheng_simulation_robots/robots/armpi_ultra/` (public, simplified) |
| Vendor source | `<local-assets>/vendor-armpi-ultra/` (~16 GB, vendor proprietary, **private**) |
| Manuals | `<local-assets>/armpi-ultra-manuals/` (~11 MB PDF, copyrighted, **private**) |
| Calibration | `<workspace>/calibration/` and perception evidence (private; not committed) |
| Datasets | `<workspace>/perception_datasets/` (private; not committed) |
| License | Vendor runtime/assets proprietary; no vendor code or mesh in the repos |
| Verification | Partially verified on hardware (see system/perception acceptance); device limits unmeasured |

## 3. PiPER X (6-DoF, candidate)

| Field | Value |
|---|---|
| Model ID | `agilex.piper-x` (arm); `agilex.agx-gripper` (optional end effector) |
| Vendor / product | AgileX / PiPER X |
| DOF | 6 + optional two-finger AGX gripper |
| Status | **candidate**; `data_status: partial`; official data recorded, not measured |
| Device profiles | `<workspace>/jcheng-devices/registry/devices/agilex.piper-x.yaml` and `agilex.agx-gripper.yaml` (public; unverified) |
| System profile | `<workspace>/jcheng-system/configs/robots/piper_x/profile.yaml` (simulation-only, no servo IDs) |
| Simulation | `<workspace>/jcheng-simulation/ros2_ws/src/jcheng_simulation_robots/robots/piper_x/` (URDF/world/controllers) |
| Research record | `<workspace>/jcheng-research/references/manipulation/piper-x-assets.md` and `reports/` (public) |
| Official sources | PiPER X user manual V1.1.0 <https://kb.agilex.ai/s/agx-robot-arm-products-cn-en/p/pWVjLJsYc0>; product pages <https://www.agilex.ai/products/piper-x-6-dof-robotic-arm-spherical-wrist> and <https://global.agilex.ai/products/piper-x-6-dof-robotic-arm-spherical-wrist>; CAN protocol manual <https://kb.agilex.ai/s/agx-old-archive/p/J1x3uzOt4N>; official repositories `agx_arm_urdf@680fa925` (2026-10-15), `agx_arm_ros@747d0722` (2026-11-19), `pyAgxArm@d90e234b` (2026-10-15), `piper_sdk@b847e539` (2026-10-14) |
| Vendor-public facts | 6 DOF; 1.5 kg rated payload; 4.5 kg arm mass; 669.59 mm working radius (product page 669 mm); ±0.1 mm repeatability; DC 24 V (≤26 V; external supply ≥10 A); max ≤120 W, typical ≤40 W; CAN 2.0B at 1 Mbps, Motorola/MSB; integrated controller; IP22; −20…50 °C; 25…85 % RH; <60 dB; base 70 × 70 mm, 4 × M5; drag teaching / offline trajectory / API / host software; optional 550 g teach pendant |
| Joint catalog | `joint1`–`joint6`; **no travel range or speed is recorded in the profile**. Both official range claims stay in the evidence record as provenance: URDF/pyAgxArm preset (±150 / 0…180 / −170…0 / ±89 / ±89 / ±170°) vs manual/product-page table (±154 / 0…195 / −175…0 / ±90 / ±90 / ±165°); manual speeds 180 / 195 / 180 / 225 / 225 / 225 °/s vs URDF 5 rad/s are also provenance only |
| End effector | AGX Gripper: 0–100 mm stroke, 40 N rated / 50 N max gripping force, ±0.5 mm, 500 g, DC 24 V (≤50 W), CAN, rubber faces, flange mount; URDF `gripper` prismatic 0…0.1 m plus two mimic fingers; SDK feedback force range `[0, 3] N` conflicts with the manual's 40/50 N |
| Control / feedback | MOVE P/J/L/C position modes; MIT per-joint position+velocity+torque; CPV on supporting firmware; ROS 2 `/feedback/joint_states`, `/feedback/tcp_pose`, `/feedback/arm_status`, `/feedback/motor_status`; 200 Hz default joint/TCP feedback, 30 Hz status; `/emergency_stop` is a software stop and the arm has no brakes |
| SDK / URDF / control adapter | pyAgxArm LGPL-3.0, agx_arm_ros MIT, agx_arm_urdf MIT, piper_sdk MIT; official stack located but **not installed or run**; no ecosystem adapter |
| Calibration / data | **none found**; no measured TCP, zero offsets, payload-at-reach curve or gripper force calibration |
| Evidence record | [evidence/20261128_agilex_piper_x/README.md](../evidence/20261128_agilex_piper_x/README.md) |
| Local asset cache | `<local-assets>/piper_x/` (618 files, ~38.7 MB, git-ignored outside repo; `PROVENANCE.json` + `SHA256SUMS`) |
| License | Mixed MIT/LGPL; do not bulk-copy LGPL code into the repo; no vendor file, manual or mesh is committed (asset/licence review pending) |
| Verification | **Unverified on hardware**; official sources conflict on the joint ranges and the gripper force scale; J4/J5 joint signs are firmware-dependent (pyAgxArm S-V1.8-8 vs S-V1.8-9) |

The official PiPER X manual V1.1.0 and product page publish wider joint
ranges than the official URDF and `pyAgxArm` limit preset. The profile records
neither set and does not silently reconcile them; both remain in the evidence
record, and the delivered unit's firmware limits are authoritative. The
manual's own text says J6 ±170° while
its table says ±165°. Neither joint ranges nor speeds are recorded in the
profile; the manual publishes 180/195/180/225/225/225 °/s while the URDF
declares 5 rad/s, and both remain provenance. No TCP value, zero offset,
payload-at-reach curve or gripper force calibration is published, so those
remain open. The AGX Gripper is registered as a separate optional end-effector
profile rather than folded into the arm. Do not plan, limit-check or deploy
either profile until a physical unit is measured and `jcheng-system` records
the runtime profile.

## 4. DexRobot DexHand021 S (8-DOF, candidate)

| Field | Value |
|---|---|
| Model ID | `dexrobot.dexhand021s` |
| Ecosystem id | `JCR-EE-003` |
| Vendor / product | DexRobot (浙江灵巧智能科技) / DexHand021 S |
| DOF | 3 fingers, 8 DOF, 4 motors (3 finger + 1 rotation) |
| Status | **candidate**; `data_status: partial`; read on the bench, not measured under load |
| Device profile | `<workspace>/jcheng-devices/registry/devices/dexrobot.dexhand021s.yaml` (public; unverified) |
| Evidence record | [evidence/20261207_dexhand021s/README.md](../evidence/20261207_dexhand021s/README.md); camera session [evidence/20261210_hand_camera/README.md](../evidence/20261210_hand_camera/README.md) |
| Unit | one unit present in the lab; **serial not read**, so no `@instance` binding is claimed |
| Host / adapter | KCAN-USB X4 (`395e:0020`, serial `KCANX4WCID001`), **CH4**; `kcan` module from KH-UCANFD Linux SDK 1.5.2. The channel name is not stable: CH4 is `kcan3` when the adapter is alone but `kcan4` when another adapter already owns `can0` — take it from the `renamed from canN` line in dmesg |
| Link | CAN FD, 1 Mbit/s arbitration at 80 % / 5 Mbit/s data at 75 %, `Sys_id 0x01`; classic CAN frames are acknowledged but ignored, so the link must be FD |
| Read path | clear error `03 A4` then auto feedback `03 23 00 00 01 14 00`; `0x281` and `0x381` then stream at about 25 Hz |
| Benched state (2026-12-07) | board 45 °C; servos idle at 0 °/s and 0 mA; servo temps 32 / 33 / 32 / 37 °C; **touch fitted** (0..359 direction and 20.0 N peaks when a fingertip was pressed; `0xFFFF` = no contact) |
| Benched state (2026-12-10) | board 38 °C; four servos at 0 °/s and 0 mA; temps 26 / 26 / 26 / 30–31 °C; halls 20 / 91 / 145 / 962; angle sensors 463 / 2886 / 2606 / 6493 counts (4.63 / 28.86 / 26.06 / 64.93 °); all three touch points at 0 N with direction `0xFFFF` (no contact) |
| Camera (measured 2026-12-10) | present and enumerates as **UVC 1.00 `1e45:8022`** ("Generic USB camera", serial `200901010001`) on a USB 2.0 link, `/dev/video0`; MJPG up to 2592×1944 at **30.7 fps** measured, YUY2 only 3 fps at that size; intrinsics from 21 views, RMS 0.53 px, horizontal FOV **60.46°** / vertical 47.74° / diagonal 72.14° — so the manual's 76° is the lens' nominal diagonal, not the horizontal. Auto-exposure needs ~0.5 s (first frames near black) and the image is delivered rotated 90° |
| Vendor source | `DexHand021 S_使用说明书.pdf` V1.6 (2026-02-24), owner-supplied, **not committed** (licence review open); product page <https://www.dex-robot.com/productionDexhand> |
| Vendor-public facts | DC 12–27 V, 0.1 A idle / 2 A peak; 0.6 kg; 2.5 kg rated / 5 kg max grasp; position control; CAN FD or RS485 Modbus RTU 115200; angle + 5 MP vision standard, touch optional; 200 000 cycles |
| Not measured | rotation joint travel (the rotation drive does not energise after a power cycle — open fault), commanded joint limits, payload at reach, current limit, supply voltage, unit serial |
| Not exercised | any motion command on the hand (`Sys_id+0x100`), RS485/Modbus, optional touch (the fitted touch sensor was only read, never driven) |
| SDK note | the vendor Python SDK (`pyzlg_dexhand`, `dexhand_sdk_python`) targets a 12-motor hand behind a ZLG ZCAN dongle and is **not** used; this repository reads the hand over SocketCAN with frames taken from the manual |

The hand is deliberately not folded into any platform entry: it is not mounted on
a registered robot, and no unit serial has been read. Do not plan a motion
sequence or limit-check against this profile until the joint travel and the
motion path are measured and `jcheng-system` records the runtime profile.

## 5. Rokae AR5 family + AR5L / AR5R variants (7-DoF, planned)

| Field | Value |
|---|---|
| Family ID | `rokae.ar5` (family reference only; not a physical unit) |
| Unit model IDs | `rokae.ar5l` (left), `rokae.ar5r` (right); official models `AR5-5_07L-W4C4A2` / `AR5-5_07R-W4C4A2` |
| Vendor / product | Rokae / AR5 family; AR5L left, AR5R right |
| Official sources | AR-series product page <https://www.rokae.com/en/product/show/595/>; ROS 2 manual <https://docs.rokae.com/downloads/ROS2/current/zh-Hans/ROS2_Manual.pdf>; official `rokae_ros2` repository, `main` at `d6a508c` (2026-07-15), Apache-2.0 |
| DOF | 7 (vendor-public; official URDF and manual agree) |
| Vendor-public facts | 7 DOF; 5 kg rated payload; 10 kg arm mass; 683 mm operating radius on the English page (700 mm on the zh-Hans page); ±0.05 mm repeatability; ±1 mm absolute accuracy; ≥2 m/s TCP; 9 mm hollow aperture; IP54; 48 V DC (±15%); EtherCAT 1 ± 0.1 ms; joint torque sensors standard; published joint ranges (axis1 ±178°, axis2 ±120°, axis3 ±178°, axis4 -60…145°, axis5 ±178°, axis6 ±60°, axis7 ±90°) |
| Unit joint catalog | `joint1`–`joint7`; limits and velocity from the official URDF, cross-checked against the ROS 2 manual soft-limit table: ±178 / ±120 / ±178 / -60…145 / ±178 / ±60 / ±60 deg, 175 / 175 / 270 / 300 / 240 / 240 / 240 deg/s |
| Status | Family: planned / `data_status: partial`; units: planned / `data_status: partial` (official stack data, not measured) |
| Device profiles | `rokae.ar5.yaml` (family facts), `rokae.ar5l.yaml` and `rokae.ar5r.yaml` (official unit data) |
| Unit source | ROKAE `rokae_ros2` AR5L/AR5R URDF xacro, MoveIt limits and controller configs; ROS 2 manual model list and soft-limit table |
| SDK / URDF / control adapter | Official stack located (`rokae_ros2` 0.0.4, xCore SDK 0.7.1, controller ≥ v3.2.1); **not installed or run**; no ecosystem adapter |
| Calibration / data | **not found** |
| Evidence record | [evidence/20261128_rokae_ar5/README.md](../evidence/20261128_rokae_ar5/README.md) |
| Local mention | A WeChat training note references a `rokae_1119` dataset; it is not a device asset and was not copied |
| License | Product-page and manual facts are cited, not copied; the official repo is Apache-2.0; no vendor SDK/URDF/mesh/manual is committed (asset/license review pending) |
| Verification | **Unverified on hardware**; joint signs and zero offsets, acceleration, payload at reach, repeatability under load, calibration, instance and ecosystem interface remain open |
| Identity gate | Six facts tracked in the evidence record: vendor/model and URDF/limits are established; unit firmware/serial, the AR SDK build and licence, local EtherCAT real-time evidence, measured joint signs and the gripper interface remain open |

The owner's physical system is a dual-arm pair: left `AR5L`, right `AR5R`.
Joint names, limits and velocity bounds are now recorded from the official
URDF and manual; the two official URDFs declare identical joint catalogs and
differ in inertial tensors and mesh sets. Two official-source conflicts are
recorded rather than reconciled: the product pages state axis 7 ±90° while the
URDF/manual state ±60° (the catalog uses the tighter ±60°), and the English
product page states 683 mm radius while the zh-Hans page states 700 mm.
Mirroring, joint signs, zero offsets, calibration and per-unit records are
still absent. Do not plan, limit-check or deploy either unit from these
profiles until a physical unit is measured and `jcheng-system` records the
runtime profile. The family profile is not a substitute for a unit.

## 6. Cross-device facts

| Attribute | ArmPi Ultra | PiPER X | AR5 |
|---|---|---|---|
| DOF | 5 + gripper | 6 + optional AGX gripper | 7 (family vendor-public; AR5L/AR5R units) |
| Interface | vendor bus servos | CAN 2.0B, 1 Mbps, Motorola/MSB | EtherCAT (official ROS 2 stack cited, not installed) |
| Runtime adapter | system vendor bridge (existing) | none | none; two unit variants L/R |
| Full reference integration | **yes** | no | no |
| Public assets committed | declarative profiles only | declarative profiles with official manual/repo facts; no vendor file copied | declarative profiles with official stack facts; no vendor file copied |
| Private assets | vendor tree, manuals, calibration | external cache, vendor repos | none found |

## 7. Non-goals

- No new runtime adapter for PiPER X or AR5 in this sprint.
- No copying vendor SDK/URDF/mesh/manual into a public repo.
- No claim that the three arms are interchangeable; each has a distinct
  kinematic and control model.

## Related

- [Device registry](DEVICE_REGISTRY.md)
- [Integration boundary](INTEGRATION.md)
- [Phase 2 design](https://github.com/JCHENG-Robotics/.github/blob/main/docs/boundary-consolidation/24-phase2-source-of-truth-design.md)
