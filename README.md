# jcheng-devices

**English** | [简体中文](README.zh-CN.md)

`jcheng-devices` is the L3 device library of the JCHENG Robotics ecosystem: one
explicit registry of declarative device and capability profiles, plus an
offline validator that checks identity, schema, cross-references and
verification markers. It describes devices; it never opens one, joins a
runtime graph, commands motion or bypasses `jcheng-system`.

> **Current Hardware Focus (2027-01-01):** **Active**: `agilex.nero` (`JCR-ARM-006`), `agilex.piper-x` / `agilex.agx-gripper`. **Frozen**: `hiwonder.armpi-ultra*`, `rokae.ar5*`, `lslidar.m10` (kept read-only; no new profile work).
>
> Status: **Experimental** as of 2026-12-10. Version 0.2.0 (release
> candidate; independent release QA pending). Offline validation only: no device has been opened by this
> repository and no profile is hardware-verified. `device-profile.v2` adds
> protocol-aware transport/addressing, controller, node-map, safety-envelope,
> attachment and mount blocks; the registry dispatches by `schema_version` and
> keeps v1 loadable. JCR identity standard **v0.2.0** (JCR-NAMING-001) adds
> component roles, the `kind: asset` class and a required category↔profile
> match, and registers the dual-PiPER X platform (`JCR-MMR-003`) and its AGX
> Thor host (`JCR-EDGE-001`); `JCR-EDGE-002` records the second aarch64 edge
> unit as an asset with no device profile. PiPER X, the AGX gripper and
> the AR5 family now carry official vendor data with `data_status: partial`;
> they remain candidate or planned profiles.
> English canonical; the Chinese README is a translation.

## Identity registry update (2026-12-28)

`agilex.nero` (`JCR-ARM-006`), the AgileX NERO seven-axis arm, is registered as
a candidate with `partial` vendor data. Two units were observed on the bench
with external tools; see
[evidence/20261228_agilex_nero/](evidence/20261228_agilex_nero/README.md). The
profile stays `unverified`. The repository gate and the 169-test suite pass
locally.

## Identity registry update (2026-12-10)

No identity, profile or schema changed after the 2026-12-07 sync. The dual-AR5
platform keeps the canonical `JCR-MMR-002` identity, the dual-PiPER X capture
platform `JCR-MMR-003`, the Thor host `JCR-EDGE-001` and the second edge unit
`JCR-EDGE-002` (asset, unverified). The repository gate and the 168-test suite
pass locally on the 2026-12-10 `origin/main` tree; no profile is
hardware-verified.

## Identity registry update (2026-12-07)

The [device identity mapping](docs/DEVICE_IDENTITY_MAPPING.md) records JCR-EDGE-002 as an asset without a device profile. The dual-arm platform uses the canonical JCR-MMR-002 identity.

## Scope and boundary

| Item | This repository |
|---|---|
| Layer | L3 |
| Inputs | `registry/registry.yaml`; `registry/identity.yaml`; device and capability profile YAML; three bundled JSON schemas |
| Outputs | validated profile data, deterministic listings, a registry digest |
| Hardware access | `none` (`capability.yaml`) |
| Owned devices | none — device I/O stays with `jcheng-system` |
| Forbidden | device access, runtime-graph participation, motion or lease authority, vendor code, an independent control channel |

What v0.1.0 provides:

- A device registry with eleven profiles: the ArmPi Ultra arm, gripper and
  chassis, the front D435i camera, the planned M10 LiDAR, the PiPER X
  candidate with its optional AGX gripper, the NERO candidate, and the AR5 family with the AR5L
  and AR5R units.
- Seven device capability profiles covering arm position control and feedback,
  gripper position control, chassis velocity intent, and RGB, depth and laser
  scan streams.
- `device-profile.v1`/`v2` and `capability-profile.v1` JSON Schemas, an offline
  validator, a seven-command CLI and a fail-closed repository gate.
- A JCR ecosystem identity index (`registry/identity.yaml`) that maps every
  registered device to a stable `JCR-*` identity and resolves legacy aliases,
  without renaming a vendor field or a runtime name. Standard v0.2.0 adds
  component roles/counts for multi-unit platforms, an `kind: asset` class for
  compute units without a device profile, and a required category↔profile
  match. See
  [docs/JCR_NAMING_STANDARD.md](docs/JCR_NAMING_STANDARD.md) and
  [docs/DEVICE_IDENTITY_MAPPING.md](docs/DEVICE_IDENTITY_MAPPING.md).
- Canonical content hashing, deterministic `jcheng.device_snapshot.v1` files
  with an optional stricter-only safety overlay, and offline capability
  compatibility matching. See [docs/SOURCE_OF_TRUTH.md](docs/SOURCE_OF_TRUTH.md).
- Official vendor data pulled and cross-checked offline for PiPER X (manual
  V1.1.0, product pages, CAN protocol manual, URDF/SDK repositories), the
  optional AGX gripper and the AR5/AR5L/AR5R units; every value is a
  datasheet-derived `partial` record, not a measurement.
- An asset organisation standard for URDF/Xacro, calibration, hardware
  configuration and simulation assets. No asset is copied in v0.1.0.

What it deliberately does not do:

- It opens no serial, USB, CAN, GPIO or video device.
- It publishes and subscribes to nothing and starts no runtime node.
- It defines no command path and holds no lease. The system layer remains the
  only origin of motion.
- It does not copy vendor code, vendor meshes or measurement data.
- It does not guess an unverified parameter. Unverified values are marked, or
  absent.

Device profiles describe device models and capabilities. The per-robot
`robot-profile.v1` in `jcheng-system` remains the runtime authority for servo
mapping, joint limits, workspace and table plane; this repository never
replaces or exports runtime configuration.

## Repository layout

```text
jcheng-devices/
├── capability.yaml
├── VERSION
├── README.md / README.zh-CN.md
├── ROADMAP.md / CHANGELOG.md / ACCEPTANCE.md
├── SCHEMA_OWNERSHIP.md        # schema owner, status, consumers, promotion triggers
├── registry/
│   ├── registry.yaml          # explicit index
│   ├── identity.yaml          # JCR ecosystem identity index and aliases
│   ├── devices/               # eleven device profiles
│   └── capabilities/          # seven capability profiles
├── src/jcheng_devices/
│   ├── schemas/               # device-profile.v1/v2, capability-profile.v1
│   ├── registry.py            # loading and cross-reference checks
│   ├── identity.py            # JCR identity validation and alias resolution
│   ├── hashing.py             # canonical YAML and content hash
│   ├── snapshot.py            # deployment snapshot and safety overlay
│   ├── compatibility.py       # requirements versus snapshot matching
│   └── cli.py                 # list / show / validate / digest / snapshot / compatibility / identity
├── tests/
├── docs/                      # architecture, schemas, source of truth, safety
├── assets/                    # layout only; no asset committed
├── scripts/check_repo_gate.sh
└── evidence/
```

## Requirements

- Python 3.10 or newer (the host toolchain is tested on 3.12).
- `PyYAML==6.0.2` and `jsonschema==4.26.0`; `pytest==9.0.3` for the tests.
- No ROS distribution and no robot are required.
- No hardware access is used at any point.

## Quick start

```bash
python3 -m pip install -e '.[test]'

# Validate the registry and every profile.
jcheng-devices validate

# Inspect the registry.
jcheng-devices list
jcheng-devices show hiwonder.armpi-ultra --json
jcheng-devices digest

# Inspect or resolve JCR ecosystem identities (alias-aware).
jcheng-devices identity list
jcheng-devices identity check
jcheng-devices identity resolve "ArmPi Ultra"

# Generate a file-only deployment snapshot.
jcheng-devices snapshot hiwonder.armpi-ultra --json

# Run the tests and the repository gate without installing the package.
python3 -m pytest -q tests
bash scripts/check_repo_gate.sh
```

`validate` exits `0` only when every profile loads, matches its schema, resolves
its capability references and carries a consistent verification statement. It
exits `1` on any issue and `2` when the registry cannot be read at all.

## Validation status

| Claim | Status | Evidence |
|---|---|---|
| Registry, schemas, CLI and cross-reference checks validate offline | Verified (L0/L1, 2026-12-03) | 168 tests; [evidence/20261127_scaffold/](evidence/20261127_scaffold/README.md) |
| JCR identity index, aliases and category↔profile match | Verified (L0/L1, 2026-12-03) | `registry/identity.yaml`; `tests/test_identity.py` (34 tests); [docs/JCR_NAMING_STANDARD.md](docs/JCR_NAMING_STANDARD.md) |
| Snapshot hashing and compatibility matching | Verified (L0/L1, 2026-11-28) | `tests/test_snapshot.py`, `tests/test_compatibility.py` |
| ArmPi Ultra reference device facts | Partially verified (2026-11-25) | `registry/devices/hiwonder.armpi-ultra.yaml`; system acceptance and safety documents |
| PiPER X and AGX gripper official vendor data | Extracted offline, `partial` (2026-11-28) | [evidence/20261128_agilex_piper_x/](evidence/20261128_agilex_piper_x/README.md) |
| AR5 / AR5L / AR5R official vendor data | Extracted offline, `partial` (2026-11-28) | [evidence/20261128_rokae_ar5/](evidence/20261128_rokae_ar5/README.md) |
| PiPER X candidate profile | Unverified on hardware | `registry/devices/agilex.piper-x.yaml`; no hardware present |
| M10 LiDAR planned profile | Unverified | `registry/devices/lslidar.m10.yaml`; device not connected |
| NERO candidate profile | Unverified; vendor data `partial`, two units observed on the bench (2026-12-28) | [evidence/20261228_agilex_nero/](evidence/20261228_agilex_nero/README.md) |
| Any profile parameter measured on hardware by this repository | Unverified | No hardware session; no measurement recorded here |

Full report: [ACCEPTANCE.md](ACCEPTANCE.md).

## Related repositories

- [`jcheng-interfaces`](https://github.com/JCHENG-Robotics/jcheng-interfaces) — contract source, schemas and contract hash.
- [`jcheng-system`](https://github.com/JCHENG-Robotics/jcheng-system) — privileged runtime; sole owner of hardware I/O and motion.
- [`jcheng-simulation`](https://github.com/JCHENG-Robotics/jcheng-simulation) — offline plant on domain 43; future consumer of device profiles.
- [`jcheng-learning`](https://github.com/JCHENG-Robotics/jcheng-learning) — robot adapter profiles; this repository does not replace them.
- [`jcheng-perception`](https://github.com/JCHENG-Robotics/jcheng-perception) — camera deployment and calibration evidence.
- [`jcheng-mobile`](https://github.com/JCHENG-Robotics/jcheng-mobile) — chassis intent and LiDAR interface expectations.
- [`jcheng-teleop`](https://github.com/JCHENG-Robotics/jcheng-teleop) — future teleoperation-device category consumer.
- [`jcheng-ops`](https://github.com/JCHENG-Robotics/jcheng-ops) — unattended health and watchdogs.
- [`.github`](https://github.com/JCHENG-Robotics/.github) — taxonomy, documentation standard, ecosystem roadmap and the [boundary specification](https://github.com/JCHENG-Robotics/.github/blob/main/docs/repo-boundaries.md).

## License

MIT; see [LICENSE](LICENSE). Third-party dependencies keep their own
licenses; the inventory is in [LICENSE-REVIEW.md](LICENSE-REVIEW.md).
