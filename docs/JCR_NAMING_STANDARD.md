# JCR naming standard

> Status: **Experimental** as of 2026-12-02, standard `JCR-NAMING-001`, v0.1.0.
> Owner: `jcheng-devices` (ecosystem device identity). This standard introduces
> no device fact and no runtime surface.

## 1. Purpose

JCHENG Robotics assembles and operates devices that are manufactured by other
vendors. The ecosystem needs one stable identity per device and platform that is
independent of the vendor brand and of the runtime deployment, without erasing
the vendor, model, driver or protocol that the hardware actually uses.

This standard defines:

- a **JCR ecosystem identity** for every registered device and every integrated
  platform;
- the rules that keep that identity stable, unique and traceable;
- how the identity relates to the existing device profiles, the runtime
  `robot-profile`, ROS 2 names and historical data.

It does **not** rename hardware, repackage vendor software or claim that a
vendor device was manufactured by JCHENG Robotics.

## 2. Identity layers

| Layer | Example | Authority |
|---|---|---|
| Ecosystem identity | `JCR-ARM-001` | this repository, `registry/identity.yaml` |
| Physical instance | a specific unit, tracked by serial in deployment records | deployment/ops records, never guessed here |
| Hardware identity | `hiwonder.armpi-ultra`, vendor `Hiwonder`, product `ArmPi Ultra` | `registry/devices/*.yaml` |
| Hardware adapter | `jcheng_system` bus bridge, `jcheng_vendor` PiPER bridge | the owning repository |
| Capability profile | `arm.position_control` | `registry/capabilities/*.yaml` |
| Runtime identity | `armpi_ultra`, `piper_x`, DDS domain, node names, TF frames | `jcheng-system` `robot-profile`, launch files |
| Legacy alias | `ArmPi Ultra`, `piper_x` | `legacy_aliases` in `registry/identity.yaml` |
| Deployment binding | which unit runs which profile on which host | `jcheng-system/configs/sites/`, `jcheng-ops` |

The layers are deliberately separate. An ecosystem identity never replaces a
hardware identity, and a runtime name is never rewritten just to look uniform.

## 3. Identifier grammar

```
JCR-<CATEGORY>-<NNN>
```

| Category | Meaning | Example |
|---|---|---|
| `ARM` | serial manipulator arm | `JCR-ARM-001` |
| `MOB` | mobile base | `JCR-MOB-001` |
| `MMR` | integrated mobile manipulator platform | `JCR-MMR-001` |
| `TEL` | teleoperation input device | `JCR-TEL-001` |
| `VIS` | perception device (camera, LiDAR) | `JCR-VIS-001` |
| `EDGE` | edge compute unit | `JCR-EDGE-001` |
| `STA` | operator workstation | `JCR-STA-001` |
| `EE` | end effector | `JCR-EE-001` |
| `SIM` | simulation platform | `JCR-SIM-001` |
| `CTL` | controller | `JCR-CTL-001` |

Rules:

1. Upper-case display form: `JCR-ARM-001`.
2. Machine-readable form: lower-case `jcr-arm-001`.
3. Code identifiers use the language convention, e.g. `jcr_arm_001`.
4. `NNN` is a zero-padded decimal, allocated once and never reused.
5. An id is unique across the whole index, is stable across firmware, driver,
   configuration and profile revisions, and is never renumbered.
6. Two physical devices of the same model never share an id. The model is the
   hardware identity; the unit is a deployment binding.
7. A composite robot gets its own platform id and lists its component device
   ids explicitly.
8. A platform that comes from another JCHENG project may carry an optional
   `source` (project, repository or config path). The `source` records
   provenance; it does not create a device fact and does not make the platform
   a runtime authority.
9. Do not invent a category, a name or an id for a device whose identity is not
   confirmed. Leave it unregistered and record the gap. If the owner confirms
   the platform but not its form factor, ask before allocating a permanent id.

ROS 2 names are **not** required to follow this grammar. ROS 2 topics, services,
actions, nodes, namespaces and TF frames keep their existing legal names; the
mapping lives in this index and in configuration, not in a rename.

## 4. Where the identity is stored

`registry/identity.yaml` is the canonical index. It is a **view** over the
registry:

- a `device` entry's `device_ref` must be an id already listed in
  `registry/registry.yaml`; a `platform` entry lists `components` (registered
  device ids) and may carry a `source`;
- the profile remains the single source of truth for vendor, model, limits,
  capabilities and verification;
- the index adds no fact, no capability and no runtime surface;
- every registered device must have exactly one device identity (coverage is
  enforced by the validator and the repository gate).

The JSON `device-profile.v1` and `capability-profile.v1` schemas are unchanged.
The index lives beside them and does not alter a profile hash, so downstream
pins (for example the Studio device catalog `profile_sha256`) stay valid.

## 5. Aliases

- An alias is a historical or runtime name that resolves to an identity.
- Aliases are case-insensitive and unique across the index.
- An alias never replaces the vendor name in the profile.
- Resolution order is deterministic: ecosystem id, then device id, then alias.
- An ambiguous alias is a validation error, not a silent first match.
- Removing an alias is a breaking change; retire it in `notes` first.

## 6. What must not be renamed

The following keep their original names and are out of scope for JCR
renaming:

- vendor, manufacturer, product and model names in profiles and documents;
- vendor SDKs, drivers, container and image names;
- hardware protocols, firmware identifiers, USB VID/PID and serials;
- third-party package names and license text;
- ROS 2 topics, services, actions, TF frames and node names in use;
- the runtime `robot-profile` `robot:` name of a deployed unit;
- evidence, benchmark data, experiment records and Git history.

These are hardware or historical facts. The JCR identity is attached to them by
reference, not by rewriting them.

## 7. Allocation procedure

1. Confirm the device exists and is understood. If the vendor or the role is
   unknown, stop; do not allocate.
2. Confirm the device already has a profile in `registry/devices/`. If it does
   not, register the profile first; the identity index cannot create facts.
3. Choose the category and the next free number in that category.
4. Add the entry to `registry/identity.yaml` with `device_ref`, aliases and a
   `notes` provenance line.
5. Run `python3 -m jcheng_devices identity check` and
   `python3 -m jcheng_devices validate`; run the repository gate.
6. For a composite platform, add a `kind: platform` entry with `components`;
   do not collapse several devices into one device id.

## 8. Deprecation and retirement

- A retired physical device keeps its id forever; a new unit gets a new id.
- A retired identity is marked `status`-equivalent in `notes` before removal
  from active use; the Git history is the audit trail.
- Never reuse a number for a different device.
- Never delete a historical dataset or record because an id changed; link the
  old name through `legacy_aliases`.

## 9. Change control

- Adding an identity is a normal reviewed change in `jcheng-devices`.
- Renaming an ecosystem id is forbidden. Allocate a new id and retire the old
  one explicitly.
- Changing a shared contract (an id consumed across repositories) follows the
  `jcheng-interfaces` contract-change governance.
- Renaming a GitHub repository, a package or an external dependency is out of
  scope and requires owner review.

## 10. Related

- [Device registry rules](DEVICE_REGISTRY.md)
- [Identity mapping](DEVICE_IDENTITY_MAPPING.md)
- [Profile schema](PROFILE_SCHEMA.md)
- [Source of truth](SOURCE_OF_TRUTH.md)
- [`registry/identity.yaml`](../registry/identity.yaml)
