# Evidence — ROKAE AR5L / AR5R official data pull, 2026-11-28

> Status: **extracted and cross-checked offline**. Nothing was measured on a
> physical unit. No device was opened, no SDK was built or run, no motion
> command was sent and no vendor file, mesh or manual was copied into this
> repository.
> Scope: official vendor facts used by `rokae.ar5l` and `rokae.ar5r` in the
> device registry.

## 1. Sources

| Source | Reference | Retrieved | What it supplied |
|---|---|---|---|
| ROKAE official ROS 2 repository | <https://github.com/RokaeRobot/rokae_ros2>, `main` at `d6a508c38513d4c39b2f10f14275d0e26df7fb43` (commit date 2026-07-15), Apache-2.0 | 2026-11-28 | `rokae_description/urdf/AR5-5_07L-W4C4A2.urdf.xacro` and `AR5-5_07R-W4C4A2.urdf.xacro`: joint names, limits, velocity, effort, TCP offset; MoveIt `joint_limits.yaml`; AR5L/AR5R controller configs; xCore SDK 0.7.1 headers |
| ROKAE ROS 2 manual, zh-Hans PDF | <https://docs.rokae.com/downloads/ROS2/current/zh-Hans/ROS2_Manual.pdf>, 25 pages, PDF generated 2026-11-16 | 2026-11-28 | Section 1.3 lists `AR5L` / `AR5R`; joint soft-limit table for `AR5L / AR5R`; `joint1`–`joint7` naming; `joint_state_broadcaster` state |
| ROKAE AR-series product page, English | <https://www.rokae.com/en/product/show/595/> | 2026-11-28 | AR5 family: 7 DOF, 5 kg payload, 10 kg mass, 683 mm radius, repeatability, accuracy, TCP speed, axis ranges, EtherCAT, power, IP54, force-control figures |
| ROKAE AR-series product page, zh-Hans | <https://www.rokae.com/cn/product/show/582/%E4%BA%BA%E5%BD%A2%E5%8A%9B%E6%8E%A7%E8%87%82-%E5%A4%AA%E7%99%BDAR.html> | 2026-11-28 | Same family table in Chinese; used to cross-check the English page |

The previously cited English manual URL
`https://docs.rokae.com/downloads/ROS2/current/en/ROS2_Manual_en.pdf` returns
HTTP 404. The working official manual is the zh-Hans PDF above; the profiles
were updated to cite it.

## 2. AR5 identity gate status

The ecosystem design record
`jcheng-design/docs/ecosystem/adr/0007-fixed-cell-piper-first.md` requires six
facts before AR5 work leaves `planned` and a backend is written. This pull
closes part of the evidence; it does not pass the gate.

| Gate fact | Established by this pull | Still open |
|---|---|---|
| Vendor and model | ROKAE AR5L / AR5R, official models `AR5-5_07L-W4C4A2` / `AR5-5_07R-W4C4A2`, ROS 2 `robot_type` `AR5L` / `AR5R` | unit serials, asset records and ownership |
| Controller topology | xCore controller over EtherCAT; official `rokae_ros2` 0.0.4 stack | exact controller model and firmware on the units; master/NIC topology |
| SDK and license | xCore SDK 0.7.1 pinned by `rokae_ros2`; the public download page also lists an `0.7.x-AR` SDK family (documentation in preparation); `rokae_ros2` is Apache-2.0 | the exact AR SDK build on the units, its binary licence terms, and an adoption decision; nothing is installed or run |
| EtherCAT master and real time | vendor-public EtherCAT at 1 ± 0.1 ms cycle | local master, NIC, distributed-clock sync and measured jitter |
| URDF, joint signs, limits | official AR5L/AR5R URDF; limits and velocity bounds cross-checked against the manual and MoveIt config | joint signs, zero offsets, direction, measured limits and asset adoption |
| Gripper interface | no official AR5 gripper data found | end-effector/gripper model, flange interface, protocol and registration |

The public product-manual and download pages currently list CR/SR/ZR series
only; no AR5 hardware-install manual, flange drawing or 3D model download was
available from those pages on 2026-11-28. The gripper interface therefore
remains open, and the unit profiles stay `planned` / `data_status: partial`
with no runtime adapter.

## 3. Official joint catalog

The official URDF and the ROS 2 manual soft-limit table agree on all seven
joints. Degrees are the published/catalog values; the URDF values are radians.

| Joint | URDF lower..upper (rad) | Catalog limits (deg) | Max velocity (rad/s) | Max velocity (deg/s) | URDF effort (N·m) |
|---|---|---|---|---|---|
| `joint1` | -3.1067 .. 3.1067 | -178.0 .. 178.0 | 3.054326 | 175.0 | 108 |
| `joint2` | -2.0944 .. 2.0944 | -120.0 .. 120.0 | 3.054326 | 175.0 | 108 |
| `joint3` | -3.1067 .. 3.1067 | -178.0 .. 178.0 | 4.712389 | 270.0 | 66 |
| `joint4` | -1.0472 .. 2.5307 | -60.0 .. 145.0 | 5.235988 | 300.0 | 66 |
| `joint5` | -3.1067 .. 3.1067 | -178.0 .. 178.0 | 4.188790 | 240.0 | 19 |
| `joint6` | -1.0472 .. 1.0472 | -60.0 .. 60.0 | 4.188790 | 240.0 | 19 |
| `joint7` | -1.0472 .. 1.0472 | -60.0 .. 60.0 | 4.188790 | 240.0 | 19 |

- `3.1067 rad` is `178.0°` after rounding; `2.5307 rad` is `144.998°`, recorded
  as the published `145.0°`.
- Effort bounds are URDF model data, not a safety limit or a runtime torque
  authority.
- The URDF places a fixed TCP link `0.097 m` beyond `link7`.
- Joint axes: `joint1`/`joint3`/`joint5` rotate about `z`, `joint2`/`joint4`/
  `joint6` about `y`, and `joint7` about `x` in the URDF frame convention.

## 4. Variant and model facts

| Item | AR5L | AR5R |
|---|---|---|
| Registry id | `rokae.ar5l` | `rokae.ar5r` |
| Official model | `AR5-5_07L-W4C4A2` | `AR5-5_07R-W4C4A2` |
| ROS 2 `robot_type` | `AR5L` | `AR5R` |
| MoveIt group | `AR5L_arm` | `AR5R_arm` |
| Controller config | `xMateAR5L_{,real_}controllers.yaml` | `xMateAR5R_{,real_}controllers.yaml` |

The two official URDFs declare identical joint names, origins, axes, limits and
velocity bounds. Their link inertial tensors differ in sign and their mesh sets
are model-specific. That is consistent with a left/right pair, but no local
unit was inspected and no mirror transform is assumed.

The xCore SDK 0.7.1 headers declare real-time control modes `jointPosition`,
`cartesianPosition`, `jointImpedance`, `cartesianImpedance` and `torque`, with
state fields including `q_m`, `dq_m` and `tau_m`. The profiles declare
`position` and `torque` as device control modes; the official ROS 2 adapter
exposes a position command with position/velocity state, so no ecosystem torque
capability is claimed.

The same manual also lists `AR5L08`, `AR5L08ZY2`, `AR5R08` and `AR5R08ZY2`.
Those variants have different axis 6/7 limits (for example `AR5R08` uses
`0.8727 rad` instead of `1.0472 rad`) and are **not** the profiles registered
here.

The manual also provides a complete dual-arm RViz description,
`Wheel_Robot_PD2613-0.8`, whose arms are `AR5-5_08L-W4C1C9-ZY2` and
`AR5-5_08R-W4C1C9-ZY2` (`robot_type` `AR5L08ZY2` / `AR5R08ZY2`). That is the
08/ZY2 variant pair, not the base AR5L/AR5R registered here. The manual states
that this dual-arm description is for RViz rendering only, without real
control, MoveIt or Gazebo.

## 5. Vendor-public family figures

| Fact | Value | Note |
|---|---|---|
| DOF | 7 | EN and zh-Hans pages agree |
| Rated payload | 5 kg | family figure |
| Arm mass | 10 kg | family figure |
| Operating radius | 683 mm (EN) / 700 mm (zh-Hans) | official pages disagree; 683 mm cited in the profile |
| Repeatability | ±0.05 mm | EN and zh-Hans pages agree |
| Absolute positioning accuracy | ±1 mm | family figure |
| Max TCP speed | ≥2 m/s | family figure |
| Joint hollow aperture | 9 mm | family figure |
| Protection rating | IP54 | family figure |
| Communication | EtherCAT, cycle 1 ± 0.1 ms | family figure |
| Power | 48 V DC (±15%) | family figure |
| Joint torque sensor | standard on all joints | family figure |
| Force-control accuracy | ≤0.15 N / ≤0.05 N·m (reference) | family figure |
| Force-control resolution | ≤0.05 N / ≤0.02 N·m (reference) | family figure |
| Force-sensor sampling | ≥5 kHz | family figure |
| Force-sensor overload | ≥300% F.S. | EN page |
| Overall force-control accuracy | ≤1% F.S. | EN page |
| Noise | ≤60 dB | family figure |
| Operating temperature | 0–50 °C; rise ≤30 °C; machine ≤60 °C | family figure |
| Humidity | 10–90% RH, non-condensing | EN page |
| Vibration / impact | GB/T 4798.5-2007 5M2 / GBT39266-2020 10 g | EN page |

These are AR-series family figures. The product pages do not name `AR5L` or
`AR5R`; only the ROS 2 manual and the official URDF bind those model names.

## 6. Cross-checks and recorded conflicts

1. **URDF vs ROS 2 manual vs MoveIt:** all seven soft limits match the manual
   table; all seven maximum velocities match the generated
   `joint_limits.yaml`; both controller configs list the same `joint1`–`joint7`
   names with a position command and position/velocity state interfaces.
2. **L vs R:** joint names, origins, axes, limits and velocities match; inertial
   tensors and meshes are model-specific.
3. **Axis 7:** the product pages state ±90°; the official AR5L/AR5R URDF and
   the ROS 2 manual state ±60°. The catalog records the tighter ±60° bound and
   does not reconcile the sources silently.
4. **Operating radius:** the English page states 683 mm; the zh-Hans page
   states 700 mm. The profile cites 683 mm and records both.
5. **Axis 4:** the product page states 145°; the URDF rad value is 144.998°.
   The catalog records the published 145.0°.
6. **Variant scope:** `AR5L08` / `AR5L08ZY2` / `AR5R08` / `AR5R08ZY2` have
   distinct axis 6/7 limits and are not covered by these profiles.
7. **Integration caution:** both AR5 URDFs name the `joint7` transmission
   `<joint name="xmate_joint_7">` while the revolute joint is `joint7`. This is
   a vendor-file inconsistency to check before adopting the description; no
   vendor file is copied here.

## 7. What remains open

- Measured joint signs, zero offsets and direction on the owner's units.
- Payload at reach, repeatability under load, acceleration bounds and the
  measured reachable envelope.
- Per-unit calibration, serial numbers and the physical instance records
  (`rokae.ar5l@cell-left`, `rokae.ar5r@cell-right` are examples only).
- The `jcheng-system` runtime `robot-profile.v1` for each unit (servo mapping,
  tightened limits, workspace and table plane).
- An ecosystem control adapter. The official ROS 2 stack is cited as
  vendor-public integration data; it is not installed, executed or trusted by
  this repository.
- Adoption of the official URDF/xacro/meshes as assets. The official
  repository is Apache-2.0, but this repository has no `LICENSE` and its asset
  and license review is still pending, so no vendor file is committed.

## 8. Reproduce

The official facts can be re-read without installing anything:

```bash
git clone --depth 1 --filter=blob:none --sparse \
  https://github.com/RokaeRobot/rokae_ros2.git
cd rokae_ros2
git sparse-checkout set rokae_description/urdf rokae_hardware/config \
  rokae_xMateAR5L_moveit_config rokae_xMateAR5R_moveit_config
git rev-parse HEAD   # expect d6a508c38513d4c39b2f10f14275d0e26df7fb43
```

Read the README, licence and the AR5L/AR5R URDF/MoveIt files from that
checkout; do not build or run the vendor stack from this repository.

## Related

- [AR5L profile](../../registry/devices/rokae.ar5l.yaml)
- [AR5R profile](../../registry/devices/rokae.ar5r.yaml)
- [Device asset inventory](../../docs/DEVICE_ASSET_INVENTORY.md)
- [Asset layout](../../docs/ASSET_LAYOUT.md)
- [Device registry rules](../../docs/DEVICE_REGISTRY.md)
