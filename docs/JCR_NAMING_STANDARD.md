# JCR naming standard

> Status: **Experimental** as of 2026-12-03, standard `JCR-NAMING-001`, v0.2.0.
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

| Category | Kind | Profile category | Example |
|---|---|---|---|
| `ARM` | device | `arm` | `JCR-ARM-001` |
| `MOB` | device | `mobile_base` | `JCR-MOB-001` |
| `MMR` | platform | — (composite) | `JCR-MMR-001` |
| `TEL` | device | `teleop_device` | `JCR-TEL-001` |
| `VIS` | device | `sensor` | `JCR-VIS-001` |
| `EDGE` | asset | — (no profile) | `JCR-EDGE-001` |
| `STA` | asset | — (no profile) | `JCR-STA-001` |
| `EE` | device | `end_effector` | `JCR-EE-001` |
| `SIM` | platform | — (composite) | `JCR-SIM-001` |
| `CTL` | asset | — (no profile) | `JCR-CTL-001` |

The category fixes the kind, and the kind fixes what the entry may point at:

| Kind | Points at | Required | Forbidden |
|---|---|---|---|
| `device` | one `registry/devices/*.yaml` profile whose `category` matches the table above | `device_ref` | `components`, `source` |
| `platform` | two or more component units | `components` | `device_ref` |
| `asset` | nothing — an index-only unit such as a compute host | `source`, `notes` (≥10 chars) | `device_ref`, `components` |

An `asset` exists because the profile schema has no compute category. It records
*that* the unit exists and where the claim comes from; it adds no capability, no
runtime surface and no safety envelope.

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

### 3.1 Component units and roles

A platform lists component **units**. A unit is a device reference, optionally
with a `role` and a `count`:

```yaml
components:
  - device_ref: agilex.piper-x
    role: left
  - device_ref: agilex.piper-x
    role: right
  - device_ref: agilex.agx-gripper
    role: gripper
    count: 2
```

- `role` is a label **inside one platform** (`^[a-z][a-z0-9_]{0,15}$`), not an id.
  Two units of the same model share one hardware identity and are told apart by
  role; the second unit does **not** get its own `JCR-*` id (rule 6 is about not
  sharing an id between models, not about forbidding a twin in a platform).
- `count` (integer, 1…16) collapses identical units that carry the same role.
- The same `device_ref` may appear twice only with distinct roles. A repeated
  `(device_ref, role)` pair is a validation error; use `count`.
- A bare string component stays legal for a single unit with no meaningful role.
- Roles are neither aliases nor ids: they never resolve through
  `identity resolve`, and they never appear in a dataset, a topic or a profile.

### 3.2 What an asset is not

An asset is not a device, a capability or a deployment. Registering
`JCR-EDGE-001` does not claim the host's CPU, memory, OS image or drivers, and
does not admit it to any runtime plane. When a compute unit later needs
hardware facts (for example a pinned kernel or a thermal envelope), that needs a
proper profile and its own schema discussion — not an asset entry.

ROS 2 names are **not** required to follow this grammar. ROS 2 topics, services,
actions, nodes, namespaces and TF frames keep their existing legal names; the
mapping lives in this index and in configuration, not in a rename.

## 4. Where the identity is stored

`registry/identity.yaml` is the canonical index. It is a **view** over the
registry:

- a `device` entry's `device_ref` must be an id already listed in
  `registry/registry.yaml`, and that profile's `category` must match the
  identity category;
- a `platform` entry lists `components` (registered device ids, optionally with
  `role` and `count`) and may carry a `source`;
- an `asset` entry carries a `category` (`EDGE`/`STA`/`CTL`), a `source` and
  `notes`, and points at nothing;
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
   do not collapse several devices into one device id. Give each unit a `role`
   when the platform holds two units of one model, and use `count` for
   identical units with a shared role.
7. For a unit with no device profile (a compute host, a workstation, a
   controller), add a `kind: asset` entry with a `source` and `notes`. Do not
   point it at an arm, base, sensor or end-effector profile to "fill" the
   `device_ref` field.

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
