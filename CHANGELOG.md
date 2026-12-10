# Changelog

All notable changes to this project are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this project follows
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- `dexrobot.dexhand021s` **0.2.0**: the integrated camera is now recorded. A
  `sensor` block (rgb_camera, USB UVC) carries the measured frame rate
  (2592×1944 MJPEG at 30.7 fps), field of view (60.46° horizontal, 72.14°
  diagonal) and a pointer to the 21-view intrinsic calibration (RMS 0.53 px) in
  `evidence/20261210_hand_camera/`. The profile also records that the camera is
  a standard UVC device independent of the CAN FD link, that its first frames
  are near black while auto-exposure settles, and that the stream is delivered
  rotated 90°. `hardware.interfaces` drops the assumed `kcan3` name: the `kcan`
  channel index shifts when another adapter owns `can0`. A second bench session
  (2026-12-10) is added to `verification.notes`. `sensor.rgb_stream` is not
  declared as a device capability because the registry binds a capability to one
  device category and this profile is an `end_effector`. Status stays `candidate`
  and verification stays `unverified`.
- `agilex.piper-x` **0.3.1**: the safety-envelope concept is removed for this
  profile. Joint travel ranges (`limits.min_deg`/`max_deg`) and joint speed
  bounds (`max_velocity_deg_s`) are no longer recorded, and the
  `safety_envelope` block is deleted. The vendor-published 1.5 kg rated
  payload and 669.59 mm working radius move into `kinematics.workspace` and
  `notes`. Joint names/roles, sources and the firmware-dependent J4/J5 sign
  caveat stay. The profile was never a runtime authority: the delivered unit's
  firmware limits and speeds must still be read before control use.
- `device-profile.v2`: `joints[].limits` is now optional. Profiles that cannot
  cite a verified range omit it instead of inventing one; existing profiles
  are unchanged. A profile without limits is refused by `snapshot` with
  `JOINT_LIMITS_MISSING`, because a snapshot needs a bounded joint vector.

## [0.2.0] — 2026-12-03

### Fixed

- `capability.yaml` declared `system_api: ">=0.2,<0.4"`, which excludes the
  current system API version `0.1.0`. Corrected to `>=0.1,<0.2` (REVR-01 C-01).
  No device profile, schema, hash or runtime behaviour changed.

### Added

- Identity standard **v0.2.0** (`docs/JCR_NAMING_STANDARD.md`): the index can now
  express the cases it previously could not, without inventing ids.
  - **Component units**: a platform's `components` may be mappings with `role`
    and `count`. Two units of one model stay one hardware identity and are told
    apart by role, so a twin-arm platform no longer collides with rule 6. A
    repeated `(device_ref, role)` is rejected; `count` (1…16) collapses identical
    units. Roles are labels inside one platform, never ids or aliases.
  - **`kind: asset`** for `EDGE`/`STA`/`CTL`: an index-only unit with no device
    profile (the profile schema has no compute category). An asset needs a
    `source` and `notes`, and may not carry `device_ref` or `components`.
  - **Category↔profile mapping is enforced**: an `ARM` identity must point at an
    `arm` profile, `MOB`→`mobile_base`, `EE`→`end_effector`, `VIS`→`sensor`,
    `TEL`→`teleop_device`; `MMR`/`SIM` are platform-only. A mismatch is an error,
    not a warning.
  - `identity list` prints `asset:<CATEGORY>` for assets instead of `platform:`.
  - CLI JSON gains `category` and `units`; `components` still lists distinct
    device refs, so existing consumers keep working.
- `JCR-MMR-003`: the dual-PiPER X bimanual capture platform read from the 5090
  working tree (two `agilex.piper-x` units, roles `left`/`right`; two
  `agilex.agx-gripper` with `count: 2`). No unit serial, zero offset or sign was
  read, so no deployment binding is claimed.
- `JCR-EDGE-001`: the NVIDIA Jetson AGX Thor hosting that platform, registered as
  an asset with its source; it adds no capability or runtime surface.
- `tests/test_identity.py`: eight more tests (twin units, duplicate role, unknown
  component key, bad role/count, category mismatch, platform/asset ids used as
  devices, asset without source/notes, asset with a `device_ref`). 34 tests total.
- JCR ecosystem identity index `registry/identity.yaml` (standard
  `JCR-NAMING-001`): twelve identities covering all ten registered devices plus
  the `JCR-MMR-001` ArmPi Ultra and `JCR-MMR-002` JCR-MMR-002 platforms, with
  case-insensitive legacy alias resolution. Platform entries may carry a
  `source` for another JCHENG project; it records provenance and adds no device
  fact. Additive only — no device profile, schema, hash, ROS name, topic,
  TF frame or runtime profile changed. New `jcheng_devices.identity` module,
  `jcheng-devices identity list|check|resolve` CLI, and `tests/test_identity.py`
  (24 tests, including duplicate-id, duplicate-claim, missing-coverage,
  ambiguous-alias, bad-format and unknown-component negatives). `validate` now
  also reports the identity count and fails on an identity-index issue. See
  `docs/JCR_NAMING_STANDARD.md` and `docs/DEVICE_IDENTITY_MAPPING.md`.
- `device-profile.v2` (2026-12-02, R6): a repo-local superset of v1 that can
  express `protocol` (`can`/`ethernet_rt`/`ethercat`/`serial` plus addressing
  mode), `controller`, `node_map`, `safety_envelope`, `attachment`
  (end effector → parent) and `mount`. `joints[].servo_id` becomes required
  per joint only when `protocol.addressing == "servo_id"`. The registry
  dispatches by `schema_version`, so v1 profiles remain loadable and a mixed
  registry is supported. ArmPi Ultra, PiPER X, AR5/AR5L/AR5R and both grippers
  are migrated; the chassis and sensor profiles stay v1. 9 v2 schema tests in
  addition to the existing suite.
- `agilex.piper-x`: the candidate profile now carries official PiPER X data
  from the vendor manual V1.1.0, both official product pages, the CAN protocol
  manual and the official `agx_arm_urdf` / `agx_arm_ros` / `pyAgxArm` /
  `piper_sdk` commits: `data_status: partial`, 1.5 kg payload, 4.5 kg mass,
  ±0.1 mm repeatability, 669.59 mm reach, DC 24 V, CAN 2.0B at 1 Mbps,
  `joint1`–`joint6` limits/velocities, position+MIT control modes, joint/TCP/
  arm/motor feedback and the IP22 environment. The catalog records the
  per-joint intersection of the official URDF/SDK preset and the manual
  table, and the recorded conflicts stay visible in the evidence record.
- `agilex.agx-gripper`: optional two-finger end effector for PiPER X, with the
  official 0–100 mm stroke, 40 N rated / 50 N maximum force, 500 g mass,
  DC 24 V, CAN interface and the `gripper` URDF/mimic contract; separately
  registered, `candidate`, unverified and not deployable.
- Official PiPER X data pull (2026-11-28): official manual V1.1.0
  (`kb.agilex.ai`), product pages, the shared AGX CAN protocol manual and the
  four pinned repositories; full extraction record in
  `evidence/20261128_agilex_piper_x/README.md`. Records the joint-range
  conflict (URDF/SDK vs manual/product page), the J6 ±165°/±170° mismatch,
  the URDF 5 rad/s vs published joint-speed difference, the gripper
  40 N/50 N vs `[0, 3] N` force-scale conflict and the firmware-dependent
  J4/J5 sign overrides. No vendor file, mesh, manual or PDF is copied.
- `rokae.ar5l` / `rokae.ar5r`: left/right AR5 unit profiles now carry the
  official model names (`AR5-5_07L-W4C4A2` / `AR5-5_07R-W4C4A2`), the
  `joint1`–`joint7` catalog with limits and velocity bounds from the official
  `rokae_ros2` URDF, EtherCAT/power interfaces, joint position/velocity
  feedback and torque-sensing facts, with `data_status: partial`; both remain
  `planned` and unverified on hardware.
- Official AR5 data pull (2026-11-28): `RokaeRobot/rokae_ros2` at
  `main@d6a508c`, the current zh-Hans ROS 2 manual and the AR-series product
  page; full extraction record in `evidence/20261128_rokae_ar5/README.md`.
  Records the product-page axis-7 ±90° vs URDF/manual ±60° conflict (catalog
  uses the tighter ±60°), the 683 mm (English) vs 700 mm (zh-Hans) radius
  conflict, and the `AR5L08`/`AR5R08` variant differences. The evidence record
  also maps the pull onto the six AR5 identity-gate facts; the gripper
  interface remains open. No vendor file, mesh or manual is copied.
- `rokae.ar5`: family-level registration with vendor-public facts (AR5, 7 DOF,
  5 kg payload, 683 mm radius, EtherCAT, published joint ranges; official page
  accessed 2026-11-28) and `data_status: partial`. No local SDK, URDF,
  calibration or measured unit exists; limits remain unverified and the profile
  is never deployable.
- `docs/DEVICE_ASSET_INVENTORY.md`: read-only inventory for ArmPi Ultra,
  PiPER X and AR5, including private-asset categories, licenses and
  confidentiality rules.
- PiPER X provenance now cites the public vendor repositories (URDF/ROS MIT,
  pyAgxArm LGPL-3.0, piper_sdk MIT), the local cache provenance/SHA256SUMS and
  the unverified CAN interface.
- `SCHEMA_OWNERSHIP.md`: both repository-local Schemas now declare their owner,
  version, status (`repo-local`), consumers and promotion trigger. The contract
  test fails when a Schema file is not declared.
- `hashing.py`: canonical YAML (sorted keys, UTF-8, no timestamp) and
  `content_hash(path)`. Key order, comments and incidental file formatting do
  not change the hash; a changed value does.
- `snapshot.py` and the `snapshot` CLI command: deterministic
  `jcheng.device_snapshot.v1` documents carrying source device, device version,
  content hash, generator version, source path, capability declarations, joints
  and the safety overlay record.
- `compatibility.py` and the `compatibility` CLI command: offline matching of a
  `jcheng.device_requirements.v1` document against a snapshot file. Unknown or
  missing required capabilities, incompatible parameters and version or hash
  mismatches are explicit errors; an absent optional capability is a warning.
- `docs/SOURCE_OF_TRUTH.md`: the declaration/runtime authority split plus the
  snapshot, overlay and compatibility rules for MIG-01.
- Tests for canonical hashing, snapshot provenance and determinism, overlay
  tightening and rejection, every compatibility outcome and both new CLI
  commands.

### Changed

- The registry now contains ten device profiles (counting the new
  `agilex.agx-gripper`); `README.md`, `README.zh-CN.md`, `ROADMAP.md`,
  `ACCEPTANCE.md`, `docs/DEVICE_REGISTRY.md` and the device-count tests are
  updated from nine to ten.
- `agilex.piper-x` no longer cites the simulation-only system profile as the
  source of its joint limits; the joint entries, workspace and hardware blocks
  now cite the official manual, protocol manual, product pages and pinned
  repositories, and `data_status` is `partial` instead of absent.
- Replace the dead `ROS2_Manual_en.pdf` link (HTTP 404) with the working
  official zh-Hans ROS 2 manual PDF in the AR5L/AR5R profiles, and cite the
  official `rokae_ros2` repository permalink as evidence.
- Bump `rokae.ar5` to 0.3.0 and cross-reference the unit profiles' joint7
  ±60° bound against the family page's ±90°, so the conflict is visible without
  leaving the family entry.
- Cite the `jcheng-system` per-robot `robot-profile.v1` instances as the
  source of joint ranges and state explicitly that they remain the runtime
  authority. Device profiles describe models and capabilities; they never
  replace or export runtime configuration.
- The CLI now exposes six read-only commands. `list`, `show`, `validate` and
  `digest` keep their output and exit codes.
- A safety overlay is accepted only when it tightens joint limits or the
  joint-space workspace. A looser, unknown or empty tightening is rejected.
- No registry, profile, Schema or `jcheng-interfaces` contract change and no
  new third-party dependency.

### Changed

- Cite the `jcheng-system` per-robot `robot-profile.v1` instances as the
  source of joint ranges and state explicitly that they remain the runtime
  authority. Device profiles describe models and capabilities; they never
  replace or export runtime configuration.

## [0.1.0] — 2026-11-27

### Added

- L3 admission as the ecosystem device library: declarative device and
  capability profiles with `hardware_access: none` and an empty runtime
  surface. Pins `jcheng-interfaces` v0.2.0, contract hash
  `sha256:afca22a4…c35b1c`.
- `registry/registry.yaml` with six device profiles: `hiwonder.armpi-ultra`,
  `hiwonder.armpi-ultra-gripper`, `hiwonder.armpi-ultra-chassis`,
  `intel.realsense-d435i`, `lslidar.m10` and `agilex.piper-x`.
- Seven capability profiles: `arm.position_control`, `arm.joint_feedback`,
  `end_effector.position_control`, `base.velocity_intent`,
  `sensor.rgb_stream`, `sensor.depth_stream` and `sensor.laserscan`.
- `device-profile.v1` and `capability-profile.v1` JSON Schemas with
  category-specific required blocks, per-parameter source and verification
  markers, and relative-path rules for future assets.
- ROS-free validator with identity, schema, cross-reference, kinematics and
  verification checks; `list`, `show`, `validate` and `digest` CLI commands
  with deterministic JSON and explicit exit codes.
- Repository gate, CI workflow, document set and the asset organisation
  standard for URDF/Xacro, calibration, hardware configuration and simulation
  assets.
- Unit and contract tests, including a static boundary scan that rejects
  device, runtime-graph and motion tokens in code and data.
