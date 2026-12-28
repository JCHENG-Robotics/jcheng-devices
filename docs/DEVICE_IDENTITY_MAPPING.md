# Device identity mapping

> Status: **Experimental** as of 2026-12-03, standard `JCR-NAMING-001`, v0.2.0.
> Canonical index: [`registry/identity.yaml`](../registry/identity.yaml).
> This document explains and reports the index; it is not a second source of
> device facts.

## 1. Mapping table

`device_ref` is the existing registry id. It stays the hardware identity. The
JCR id is the ecosystem identity. Original names are preserved; none of these
rows authorises a rename of a vendor field, ROS name or runtime profile.

| Ecosystem id | Machine id | Kind | device_ref (hardware) | Original display name | Vendor / model | Category | Registry status | Migration |
|---|---|---|---|---|---|---|---|---|
| `JCR-MMR-001` | `jcr-mmr-001` | platform | components below | ArmPi Ultra | Hiwonder / ArmPi Ultra | mobile manipulator | platform | alias only |
| `JCR-MMR-002` | `jcr-mmr-002` | platform | `rokae.ar5l`, `rokae.ar5r` | JCR-MMR-002 | JCHENG project / `jcr-mmr-002-control` | mobile manipulator | external project (owner) | alias only |
| `JCR-MMR-003` | `jcr-mmr-003` | platform | 2× `agilex.piper-x`, 2× `agilex.agx-gripper` | PiPER X dual-arm | AgileX / PiPER X + AGX | bimanual capture platform | candidate (no unit serial read) | alias only |
| `JCR-EDGE-001` | `jcr-edge-001` | asset | — (no profile) | NVIDIA Jetson AGX Thor | NVIDIA / Jetson Thor | edge compute | asset, unverified | alias only |
| `JCR-EDGE-002` | `jcr-edge-002` | asset | — (no profile) | `<EDGE_HOST>` (aarch64 Jetson, RT kernel) | NVIDIA / Jetson | edge compute | asset, unverified | alias only |
| `JCR-ARM-001` | `jcr-arm-001` | device | `hiwonder.armpi-ultra` | ArmPi Ultra arm | Hiwonder / ArmPi Ultra | arm | reference | alias only |
| `JCR-ARM-002` | `jcr-arm-002` | device | `agilex.piper-x` | AgileX PiPER X | AgileX / PiPER X | arm | candidate | alias only |
| `JCR-ARM-003` | `jcr-arm-003` | device | `rokae.ar5` | Rokae AR5 (family reference) | Rokae / AR5 | arm | planned | alias only |
| `JCR-ARM-004` | `jcr-arm-004` | device | `rokae.ar5l` | Rokae AR5L (left arm) | Rokae / AR5L | arm | planned | alias only |
| `JCR-ARM-005` | `jcr-arm-005` | device | `rokae.ar5r` | Rokae AR5R (right arm) | Rokae / AR5R | arm | planned | alias only |
| `JCR-ARM-006` | `jcr-arm-006` | device | `agilex.nero` | AgileX NERO | AgileX / NERO | arm | candidate | alias only |
| `JCR-EE-001` | `jcr-ee-001` | device | `hiwonder.armpi-ultra-gripper` | ArmPi Ultra gripper | Hiwonder / ArmPi Ultra | end effector | reference | alias only |
| `JCR-EE-002` | `jcr-ee-002` | device | `agilex.agx-gripper` | AgileX AGX Gripper | AgileX / AGX | end effector | candidate | alias only |
| `JCR-MOB-001` | `jcr-mob-001` | device | `hiwonder.armpi-ultra-chassis` | ArmPi Ultra mecanum chassis | Hiwonder / ArmPi Ultra | mobile base | reference | alias only |
| `JCR-VIS-001` | `jcr-vis-001` | device | `intel.realsense-d435i` | Intel RealSense D435i | Intel / D435i | sensor | reference | alias only |
| `JCR-VIS-002` | `jcr-vis-002` | device | `lslidar.m10` | LSLIDAR M10 | LSLIDAR / M10 | sensor | planned | alias only |

`rokae.ar5` is a family-level reference, not a physical unit; the concrete
units are `JCR-ARM-004` (`rokae.ar5l`) and `JCR-ARM-005` (`rokae.ar5r`). Because
an ecosystem id is permanent, `JCR-ARM-003` is documented as model/family level
and must not be bound to a unit without a new allocation.

`JCR-MMR-001` components: `hiwonder.armpi-ultra` (role `arm`),
`hiwonder.armpi-ultra-gripper` (role `gripper`),
`hiwonder.armpi-ultra-chassis` (role `chassis`). The Raspberry Pi 5 host is
described inside the arm profile (`hardware.compute`); it is not a separate
registered device and therefore still has no `JCR-EDGE-*` id. That is a known
gap, not an omission: an asset entry adds no compute fact, so registering it
would only label a profile field that already exists.

`JCR-MMR-003` is the dual-PiPER X bimanual capture platform read from the 5090
working tree on 2026-12-03. It is the first platform that holds **two units of
one model**: both arms are `agilex.piper-x` and are told apart by role
(`left`/`right`), so no second permanent id is invented for the twin (standard
§3.1). The two AGX grippers share role `gripper` with `count: 2`. No unit serial,
zero offset or sign has been read, so no deployment binding is claimed; the
adapter contract behind the assembly is a proposal in `jcheng-interfaces` and is
unverified on hardware. The paired corpus labels `left_*` on the physically
right arm — consumers map by index, never by the literal left/right.

`JCR-EDGE-001` is the Jetson AGX Thor hosting that platform. It is an `asset`:
the profile schema has no compute category, so the entry records that the unit
exists and where the claim comes from (file reads on 5090), and adds no
capability, runtime surface or safety envelope.

`JCR-EDGE-002` is the second compute unit, hostname `<EDGE_HOST>`:
an aarch64 Jetson on PREEMPT_RT 6.8.12-tegra and Ubuntu 24.04.5, with no ROS 2
installation, hosting the single-arm PiPER X capture and 7-D pi0.5 / RL-token
stack. It is a separate physical unit from `JCR-EDGE-001`, therefore its own
asset entry rather than a role inside a platform. The claim comes from file,
device-node and process reads on 2026-12-05; it adds no capability, runtime
surface or safety envelope.

`JCR-MMR-002` is the JCR-MMR-002 project platform, confirmed by the owner on 2026-12-02
as another JCHENG project. Its components are the registered AR5L/AR5R arms;
`source` records `ERCS/jcr-mmr-002-control-r366-sdk` and the `ti5robot`
`RESS_0.8.6/src/jcr-mmr-002-control/config/hardware` files. The mobile base is not a
separately registered device and is not claimed. JCR-MMR-002 code, the `jcr-mmr-002-control`
stack and the `jcheng.jcr-mmr-002_event_stream_*` protocol keep their names.

Why "alias only": the identity index is additive. No device profile, ROS name,
runtime profile, topic, frame or dataset was renamed in this wave. The old name
keeps working and resolves to the JCR id.

## 2. Alias table (resolved names)

| Alias | Resolves to | Where the alias occurs |
|---|---|---|
| `ArmPi Ultra`, `armpi_ultra`, `armpi-ultra` | `JCR-MMR-001` | `jcheng-system` site/profile `robot: armpi_ultra`; docs; ops runbooks |
| `JCR-MMR-002`, `JCR-MMR-002 platform`, `jcr-mmr-002-control`, `jcr-mmr-002` | `JCR-MMR-002` | learning `feat/d15-jcr-mmr-002-stream-adapter`; `ti5robot` `RESS_0.8.6`; design audit |
| `ArmPi Ultra arm` | `JCR-ARM-001` | `jcheng-devices` docs and profile display name |
| `PiPER X`, `piper_x` | `JCR-ARM-002` | `jcheng-system` `configs/robots/piper_x/`; Studio catalog; learning adapters |
| `Rokae AR5` | `JCR-ARM-003` | `jcheng-devices` profile; Studio catalog |
| `Rokae AR5L` / `Rokae AR5R` | `JCR-ARM-004` / `-005` | `jcheng-devices` profiles |
| `NERO`, `AgileX NERO` | `JCR-ARM-006` | `jcheng-devices` profile |
| `ArmPi Ultra gripper` | `JCR-EE-001` | `jcheng-devices` profile |
| `AGX Gripper`, `AgileX AGX Gripper` | `JCR-EE-002` | `jcheng-devices` profile; Studio catalog accessories |
| `ArmPi Ultra chassis` | `JCR-MOB-001` | `jcheng-devices` profile |
| `RealSense D435i`, `D435i` | `JCR-VIS-001` | perception docs, configs, evidence |
| `LSLIDAR M10`, `M10` | `JCR-VIS-002` | `jcheng-devices` profile; mobile docs |

Alias resolution is case-insensitive. `jcheng_devices identity resolve <name>`
is the only supported resolver.

## 3. Names deliberately NOT assigned a JCR identity

These were found in the audit. Assigning an id would fabricate an adoption
decision or a device fact, so they are left as-is and recorded here.

| Name | What it actually is | Why no JCR id | Action |
|---|---|---|---|
| `3pi` | **No occurrence describes a device.** Loose searches returned only false positives: `python3-pip`, a "3-pin bus cable" hardware note, and `three_pilots` (an unmerged worktree test) | There is no such device identity to migrate. Creating one would be fabrication. | None. |
| `gate2_arm` | A simulation-only 2-DoF arm selected by the `jcheng-system` runtime `robot` parameter; the directory is `configs/robots/gate2_arm/`, and its `profile.yaml` has no `robot:` key | Not a registered physical device; the profile itself says it is not a hardware claim. | Keep as a simulation fixture; allocate an id only if a physical unit is registered. |
| `so101_follower` | A learning-side robot adapter profile (`jcheng-learning/src/jcheng_learning/profiles/so101_follower.yaml`), imported only | No `jcheng-devices` profile, no local hardware, and no adoption decision. It is an external arm profile, not an ecosystem device. | Keep import-only; register a profile and an id only on adoption. |
| PiPER X gripper | The prismatic jaw described inside the PiPER X learning adapter | `DEVICE_REGISTRY.md` explicitly does not register it yet; it becomes a separate end effector only when the device is adopted. | Register as an end effector at adoption. |
| Wrist Aurora 930 camera | Wrist camera used in perception; vendor identity not confirmed | `DEVICE_REGISTRY.md` already refuses to guess the vendor. | Register when the vendor is confirmed. |
| `OpenaArmmini`, `NeckVis-Depth` | Other projects in an operator's `rjx/` directory, listed in a 2026-11-15 source-audit inventory | Outside the ecosystem; historical audit text. | Do not touch. |
| `Mibot`, `RUA`, `RoboDojo` | External dataset/benchmark names in `jcheng-research` references and reports | External references, not ecosystem devices. | Preserve citations. |
| `ArmPi Debug Studio` | The former name of the operator console, now `jcheng-studio` | A software product name, not a device identity. The frozen `jcheng-manipulation` baseline keeps it. | Preserve as a product/legacy name. |

## 4. Runtime names that the JCR identity does NOT change

| Runtime name | Lives in | Reason to keep |
|---|---|---|
| `robot: armpi_ultra` | `jcheng-system/configs/robots/armpi_ultra/profile.yaml` | Runtime authority for a deployed unit; changing it touches safety, MoveIt, replay and evidence. |
| `robot: piper_x` | `jcheng-system/configs/robots/piper_x/profile.yaml` | Same; also the PiPER gateway's profile identity. |
| `gate2_arm` | `jcheng-system/configs/robots/gate2_arm/`, selected by the runtime `robot` parameter (no `robot:` key in the file) | Simulation fixture. |
| DDS domains 0/41/42/43 | workspace `AGENTS.md` | Communication topology; renaming has no benefit and breaks peers. |
| TF frames `base_link`, `end_effector_link`, `camera_optical_measured` | system/perception configs | TF tree integrity. |
| `ARMPI_*` environment variables | `jcheng-studio/backend/app/config.py`, ops scripts | Deployment and watchdog contracts. |

## 5. Verification

- `python3 -m jcheng_devices identity check` — uniqueness, coverage, refs.
- `python3 -m jcheng_devices identity resolve <name>` — deterministic resolution.
- `python3 -m jcheng_devices validate` — registry plus identity, one exit code.
- `python3 -m pytest -q tests/test_identity.py` — negative cases: duplicate id,
  duplicate component role, unknown component key, bad role/count, category
  mismatch between a JCR id and its profile, asset without source or notes,
  duplicate device claim, missing coverage, ambiguous alias, alias shadowing an
  id, bad format, unknown/misspelled key, kind-inapplicable field, unknown
  platform component, and a non-mapping YAML document.
- Repository gate: `bash scripts/check_repo_gate.sh`.
