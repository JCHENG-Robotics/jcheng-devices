# Evidence — AgileX NERO vendor data and bench commissioning, 2026-12-28

> Status: vendor data **extracted**; bench session **observed, nothing
> verified**. This repository opened no device: the session was run by the
> operator's external commissioning tools, which are not part of this
> repository. The tables below are transcribed from that session's console
> output; no raw capture is committed.
> Scope: facts used by `agilex.nero` in the device registry.

## 1. Sources

| Source | Reference | What it supplied |
|---|---|---|
| AgileX NERO user manual, zh-Hans, V1.0.0 (2025-12-18) | Vendor PDF, 52 pages, SHA-256 `65ba1e1aba5afdbfe33b2959a4557f1de6102ccffd2a432ca51f4a7adae28eab`; not committed | Specification, joint table, wiring, DH table, zeroing procedure, CAN basics |
| AgileX NERO product sheet, zh-Hans | Vendor PDF, 4 pages, SHA-256 `5857f578d731bcc67046aca91d4622ebd1253f2df0fa1146fc621e9bb78425d9`; not committed | Same specification and joint tables; different operating temperature |
| AgileX `agx_arm_urdf` | <https://github.com/agilexrobotics/agx_arm_urdf> at `680fa925cd00db7e2628563d2edc5540963045de`, file `nero/urdf/nero_description.urdf`, SHA-256 `40a01570071775a1c76acc4aa047f3db8d0c2e9daa7b1cabd750c62a90975477` | Joint names, limits, link masses |
| AgileX `pyAgxArm` | <https://github.com/agilexrobotics/pyAgxArm> at `d4da3973ccbcb7dfb57b24cd136607e547a11b05` | Joint presets, modified DH preset, firmware routing, control modes, stop and disable behaviour |

## 2. Specification

| Fact | Value | Note |
|---|---|---|
| DOF | 7 | all sources agree |
| Rated payload | 3 kg | manual, product sheet |
| Arm mass | 4.8 kg | manual, product sheet |
| Repeatability | ±0.1 mm | manual, product sheet |
| Working radius | 580 mm | manual, product sheet |
| Supply | DC 24 V, not above 25 V; external supply ≥10 A | manual |
| Power | max ≤150 W, typical ≤60 W | manual, product sheet |
| Communication | CAN/HTTP/TCP; CAN 2.0B at 1 Mbps, Motorola/MSB | manual |
| Base mounting | 70 mm × 70 mm, 4 × M5 | manual, product sheet |
| Operating temperature | −20…50 °C (manual), 0…50 °C (product sheet) | **conflict, open** |

## 3. Joint limits (deg)

| Joint | Manual / product sheet | URDF | SDK presets | Controller, both units | Catalog |
|---|---|---|---|---|---|
| `joint1` | −157 … 157 | −155.0 … 155.0 | −155 … 155 | −155 … 155 | −155.0 … 155.0 |
| `joint2` | −15 … 190 | −99.69 … 99.69 | −100 … 100 | −100 … 100 | −99.6 … 99.6 |
| `joint3` | −160 … 160 | −157.56 … 157.56 | −158 … 158 | −158 … 158 | −157.5 … 157.5 |
| `joint4` | −60 … 125 | −57.87 … 122.61 | −58 … 123 | −58 … 123 | −57.8 … 122.6 |
| `joint5` | −160 … 160 | −157.56 … 157.56 | −158 … 158 | −158 … 158 | −157.5 … 157.5 |
| `joint6` | −43 … 58 | −42 … 50 | −42 … 50 and −42 … 55 | −42 … 55 | −42.0 … 50.0 |
| `joint7` | −90 … 90 | −90 … 90 | −90 … 90 | −90 … 90 | −90.0 … 90.0 |

- The catalog is the per-joint intersection, rounded inward to 0.1°.
- `joint2` in the manual uses a different zero from the URDF, SDK and
  controller. A 90° shift would roughly align them, but AgileX does not
  document it, so the manual range is not converted or intersected.
- The SDK carries two `joint6` upper limits (50° and 55°). The controllers
  report 55°.
- Controller speed limits: 179.9 °/s for `joint1`–`joint4` and 224.6 °/s for
  `joint5`–`joint7`. The manual publishes 225 °/s for `joint4`.
- The controller limits are editable; read them from the unit before use.

## 4. Bench session

Two units, each with a two-finger gripper, clamped to a table. The operator
authorised each motion step on site and confirmed that the area was clear.
Motion used `pyAgxArm` directly over CAN. It did **not** go through
`jcheng-system` or `ExecuteMotion`, so it is commissioning evidence for the
device only and says nothing about the ecosystem motion path.

| Observation | Unit A | Unit B |
|---|---|---|
| Firmware | 1.21 | 1.21 |
| Driver faults during the session | none | none |
| Joint feedback / flange pose rate | 200 Hz / 50 Hz | 200 Hz / 50 Hz |
| Folded rest, `joint2` / `joint4` / `joint7` | −100.9 / 125.9 / 97.2° | −100.7 / 125.9 / 96.9° |
| Folded → zero → folded at 5 % speed | completed | completed |
| Reported joint error at the zero pose | ≤0.01° | ≤0.01° |
| Gripper, 6 unloaded moves at a 1 N command | all reached | all reached |
| Gripper reading when closed | 0.2 mm | 0.8 mm |

- "Reported joint error" is the controller's own feedback. No external
  reference was used, so it is not an accuracy measurement.
- Front and side photographs at the zero pose showed no visible misalignment.
  Lens distortion hides errors of 1–2°, and rotation about the links' own axes
  (`joint1`, `joint3`, `joint5`) cannot be judged this way. The photographs
  are not committed.
- The gripper took position commands only while the arm was enabled. With the
  arm disabled it reported itself enabled but did not move.
- A separate limit and speed test that another tool ran on Unit A the same day
  is outside this record; none of its results are used here.
- No joint was zeroed and no controller parameter was changed in this session.

## 5. Open items

- Zero offsets, repeatability, payload, reach and stopping distance.
- The `joint2` zero convention, the `joint6` upper limit and the operating
  temperature range.
- Gripper force scale; see `agilex.agx-gripper`.
- Unit serials: not read, so no deployment binding is claimed.
- No `robot-profile` exists in `jcheng-system` for this arm.
