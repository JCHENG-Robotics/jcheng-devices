# jcheng-devices roadmap

> Status: **v0.2.0 release candidate** as of 2026-12-10. The
> offline registry, schemas, validator, hashing/snapshot and compatibility
> matching are in place, and PiPER X/AGX/AR5 carry official `partial` vendor
> data. `device-profile.v2` is protocol-aware (transport/addressing,
> controller, node map, safety envelope, attachment, mount) and the registry
> keeps v1 loadable. JCR identity standard v0.2.0 adds component roles,
> `kind: asset` and a required category↔profile match. No adapter, runtime or
> hardware integration exists, and no profile is hardware-verified.

## Identity registry update (2026-12-28)

`agilex.nero` (`JCR-ARM-006`), the AgileX NERO seven-axis arm, is registered as
a candidate with `partial` vendor data. Two units were observed on the bench
with external tools; see
[evidence/20261228_agilex_nero/](evidence/20261228_agilex_nero/README.md). The
profile stays `unverified`. The repository gate and the 169-test suite pass
locally.

## Identity registry update (2026-12-10)

No identity, profile or schema changed after the 2026-12-07 sync. The repository gate and the 168-test suite pass locally on the 2026-12-10 `origin/main` tree. The registry digest, profile schemas and all `data_status` markers are unchanged; no profile is hardware-verified and no adapter or runtime integration exists.

## Identity registry update (2026-12-07)

The [device identity mapping](docs/DEVICE_IDENTITY_MAPPING.md) records JCR-EDGE-002 as an asset without a device profile. The dual-arm platform uses the canonical JCR-MMR-002 identity. Any later device profile or verified capability requires its own schema, provenance and acceptance.

## Current state

| Item | State | Evidence |
|---|---|---|
| Registry, eleven device profiles, seven capability profiles | Complete (2026-11-27) | `registry/registry.yaml`; [evidence/20261127_scaffold/](evidence/20261127_scaffold/README.md) |
| `device-profile.v1`/`v2` and `capability-profile.v1` schemas | Complete | `src/jcheng_devices/schemas/`; `SCHEMA_OWNERSHIP.md`; `tests/test_device_profile_v2.py` |
| Protocol-aware `device-profile.v2` migration (R6) | Complete, offline (2026-12-02) | ArmPi Ultra, PiPER X, AR5/AR5L/AR5R and both grippers migrated; chassis/sensors remain v1; `tests/test_device_profile_v2.py` |
| Offline validator, CLI and deterministic digest | Complete | `src/jcheng_devices/`; `tests/` |
| Canonical hashing, snapshot and safety overlay | Complete, offline (2026-11-28) | `hashing.py`, `snapshot.py`; `tests/test_hashing.py`, `tests/test_snapshot.py` |
| Requirements/snapshot compatibility matching | Complete, offline (2026-11-28) | `compatibility.py`; `tests/test_compatibility.py`; `docs/SOURCE_OF_TRUTH.md` |
| Repository gate and CI | Complete | `scripts/check_repo_gate.sh`; `.github/workflows/ci.yml` |
| JCR identity index and naming standard v0.2.0 | Complete, offline (2026-12-03) | `registry/identity.yaml`; `src/jcheng_devices/identity.py`; `tests/test_identity.py` (34 tests); `docs/JCR_NAMING_STANDARD.md` |
| ArmPi Ultra reference profiles (arm, gripper, chassis, D435i) | In progress — partially verified facts only | `registry/devices/hiwonder.*`, `registry/devices/intel.realsense-d435i.yaml` |
| PiPER X candidate profile | Candidate — official vendor data `partial`, not hardware-verified | `registry/devices/agilex.piper-x.yaml`; [evidence/20261128_agilex_piper_x/](evidence/20261128_agilex_piper_x/README.md) |
| AGX gripper candidate profile | Candidate — official vendor data `partial`, not hardware-verified | `registry/devices/agilex.agx-gripper.yaml`; same evidence record |
| NERO candidate profile | Candidate — vendor data `partial`, bench-observed, not hardware-verified (2026-12-28) | `registry/devices/agilex.nero.yaml`; [evidence/20261228_agilex_nero/](evidence/20261228_agilex_nero/README.md) |
| AR5 family and AR5L/AR5R unit profiles | Planned — official vendor data `partial`, not hardware-verified | `registry/devices/rokae.ar5*.yaml`; [evidence/20261128_rokae_ar5/](evidence/20261128_rokae_ar5/README.md) |
| M10 LiDAR profile | Planned — device not connected | `registry/devices/lslidar.m10.yaml` |
| URDF/Xacro, calibration, hardware and simulation assets | Planned — layout defined, nothing copied | [docs/ASSET_LAYOUT.md](docs/ASSET_LAYOUT.md); `docs/DEVICE_ASSET_INVENTORY.md` |
| Device adapter contract and mock | Not started | — |
| Controlled integration with system/simulation | Not started | — |
| Hardware validation of any profile | Not started | — |

## Milestones

| Milestone | Scope | State | Exit criterion | Evidence |
|---|---|---|---|---|
| M0 | Admission: L3 device library, offline boundary, taxonomy entry | Complete (2026-11-27) | Boundary approved with `hardware_access: none` and an empty runtime surface | `capability.yaml`; `.github/docs/repo-taxonomy.md` |
| M1 | Device registry, description, capability model and offline validation (v0.1.x) | Complete (2026-11-27) | Registry validates; schemas, CLI, tests, CI and reference profiles exist | [evidence/20261127_scaffold/](evidence/20261127_scaffold/README.md) |
| M2 | Multi-device description specification, capability matching and compatibility validation (v0.2.x) | In progress — snapshot hashing, safety overlay and requirements/snapshot matching pass offline; a cross-vendor arm matrix and reconciliation with the system `robot-profile.v2` remain | A compatibility matrix rejects category, range and capability mismatches deterministically, reconciles joint overlap with the system `robot-profile.v2`, and passes for at least two arm vendors | `compatibility.py`; `tests/test_compatibility.py`; `docs/SOURCE_OF_TRUTH.md` |
| M3 | Device adapter contract design and mock implementation (v0.3.x) | Planned | Adapter protocol reviewed and merged in `jcheng-interfaces`; an in-memory mock passes contract tests; no device access | — |
| M4 | Controlled integration with `jcheng-system` and `jcheng-simulation` (v0.4.x) | Planned | Profiles drive a simulated plant on domain 43 and a plan-only system path under a reviewed contract; no independent control channel | — |
| M5 | Cross-device task transfer and real-robot adaptation validation (v0.5.x) | Planned | One task recipe transfers between two device profiles with recorded, supervised evidence; failures stay failed | — |
| M6 | v1.0.0: hardware-verified device management and stable adapter contracts | Planned | Every reference profile has per-parameter evidence; adapter contracts are tagged; acceptance is signed | — |

## Next

1. **M2 — cross-vendor compatibility matrix.** Run the requirements/snapshot
   matcher across the ArmPi Ultra, PiPER X and AR5 family profiles: joint range
   containment, capability requirements, category agreement and sensor
   envelope checks. Reconcile joint overlap with the system
   `robot-profile.v2` (v2 adds per-chain workspace and a typed gripper).
2. **Close the recorded vendor conflicts.** PiPER X J6 ±165°/±170°, the
   URDF 5 rad/s versus published joint-speed difference, the gripper 40 N/50 N
   versus `[0, 3] N` force-scale conflict, and the AR5 axis-7 ±90°/±60° and
   683/700 mm radius conflicts stay visible until a vendor answer or a measured
   unit resolves them.
3. **M3 — adapter contract and mock.** Define the adapter boundary as a
   contract-first proposal, never as a new control channel. Prerequisites: M2
   accepted; `jcheng-system` owner review; explicit statement that execution
   remains with the system layer.

## Out of scope

- Direct hardware access, device drivers, serial/CAN/GPIO/video ownership.
- Joining a runtime graph, starting a runtime node or publishing a topic.
- An independent control channel, a lease of its own, or any `ExecuteMotion`
  origin.
- Bypassing the system layer's execution authority, safety state machine,
  arbiter or stop latch.
- Duplicating perception, mobile, learning or teleoperation functionality.
- Copying, migrating, deleting or modifying assets that belong to another
  repository.
- Vendor code, vendor meshes and model weights inside this repository.
- Functional-safety certification. The platform has no e-stop, brake or
  independent encoder.

## Dependencies

- `jcheng-interfaces` `>=0.3,<0.4`; contract hash
  `sha256:8bc92d18a503ec54db443596eec232b5117f4c6d510f7493d4e107b93a5d3358`
  (v0.3.0).
- `jcheng-system` API `>=0.1,<0.2`. v0.2.0 uses none of it; the range is
  declarative. The system's `robot-profile.v2` remains the runtime authority.
- Any cross-repository interface change requires a contract review in
  `jcheng-interfaces` first. Device profile schemas stay repository-local until
  such a review promotes them.
- Real-robot work requires separate, explicit, per-session operator
  authorization. This repository does not authorize or schedule motion.
