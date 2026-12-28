# Acceptance report

> Status: **pass** as of 2026-12-10 for the v0.1.0 evidence set. The v0.2.0
> release candidate reuses that evidence (hashing/snapshot, compatibility
> matching, official PiPER X/AGX/AR5 data records, protocol-aware
> `device-profile.v2`, JCR identity standard v0.2.0); independent release QA is
> pending. Local gates on the 2026-12-10 `origin/main` tree: repository gate OK,
> 168 tests pass.
> Operator: Kewei (Jericho) Cheng. Reviewer: pending.
> Scope: the offline registry, the profile schemas (device-profile v1/v2,
> capability-profile v1), the validator/CLI, the
> snapshot/compatibility layer and the repository gate. This report covers L0
> and L1 only.
> This repository sent no motion command and opened no device. The NERO bench
> session of 2026-12-28 was run with external tools and is recorded as an
> observation, not an L5 acceptance.

## Identity registry update (2026-12-28)

`agilex.nero` (`JCR-ARM-006`), the AgileX NERO seven-axis arm, is registered as
a candidate with `partial` vendor data. Two units were observed on the bench
with external tools; see
[evidence/20261228_agilex_nero/](evidence/20261228_agilex_nero/README.md). The
profile stays `unverified`. The repository gate and the 169-test suite pass
locally.

## Identity registry update (2026-12-10)

No identity, profile or schema changed after the 2026-12-07 sync. The identity
index, registry and all `data_status` markers are unchanged; the repository gate
and the 168-test suite pass locally. No hardware-verified profile or runtime
capability is added.

## Identity registry update (2026-12-07)

The [identity registry](registry/identity.yaml) changes cover a declared asset and canonical naming. They add no hardware-verified profile or runtime capability.

## 1. Gates

| Gate | Command | Level | Result | Evidence |
|---|---|---|---|---|
| Contract / static | `bash scripts/check_repo_gate.sh` | L0 | pass | [evidence/20261127_scaffold/gate.txt](evidence/20261127_scaffold/gate.txt) |
| Unit / integration (offline) | `python3 -m pytest -q tests` | L1 | pass — 169 tests (local run 2026-12-28) | `tests/` |
| Identity index validation | `jcheng-devices identity check` | L0 | pass | `registry/identity.yaml`; `tests/test_identity.py` |
| Registry validation | `jcheng-devices validate` | L0 | pass | [evidence/20261127_scaffold/gate.txt](evidence/20261127_scaffold/gate.txt) |
| Snapshot / compatibility | `python3 -m pytest -q tests/test_snapshot.py tests/test_compatibility.py` | L1 | pass | `tests/test_snapshot.py`, `tests/test_compatibility.py` |
| Mock integration | — | L2 | not applicable | No mock runtime or adapter exists in v0.1.0. |
| Mock end-to-end | — | L3 | not applicable | No runtime graph or plant integration exists. |
| Replay | — | L4 | not applicable | No recorded device data is consumed. |
| Hardware | — | L5 | not run | No device was opened; no operator session was requested. |

## 2. Verified claims

| Claim | Level | Evidence |
|---|---|---|
| Every registered profile loads, matches its schema and resolves its capability references | L1 | [evidence/20261127_scaffold/pytest.txt](evidence/20261127_scaffold/pytest.txt) |
| The registry contains eleven device profiles and seven capability profiles | L1 | `tests/test_registry.py`; `tests/test_profiles.py` |
| Duplicate identifiers, path escapes, unknown capabilities, category mismatches and inconsistent verification statements are rejected | L1 | `tests/test_registry.py` |
| All five device categories are reserved; four are populated | L0 | `tests/test_registry.py`; `docs/DEVICE_REGISTRY.md` |
| Code and data contain no device-opening, runtime-graph or motion tokens | L0 | `tests/test_no_hardware.py` |
| The CLI exits 0/1/2 as declared and emits deterministic output | L1 | `tests/test_cli.py` |
| The JCR identity index maps every registered device, resolves aliases, enforces category↔profile agreement and supports component roles and `kind: asset` | L1 | `registry/identity.yaml`; `tests/test_identity.py` (34 tests); `docs/JCR_NAMING_STANDARD.md` |
| The registry digest is deterministic and independent of file order | L1 | `tests/test_registry.py`; `tests/test_cli.py` |
| The ArmPi Ultra reference facts match the recorded system and learning sources | L1 | `tests/test_reference_devices.py` |
| Canonical hashing is insensitive to key order, comments and formatting | L1 | `tests/test_hashing.py` |
| Snapshot provenance is deterministic and the safety overlay only tightens | L1 | `tests/test_snapshot.py` |
| Compatibility matching reports unknown/missing capabilities, parameter conflicts and version/hash mismatches as errors | L1 | `tests/test_compatibility.py` |
| PiPER X, AGX gripper and AR5/AR5L/AR5R vendor data were extracted and cross-checked offline | L0 | `evidence/20261128_agilex_piper_x/README.md`; `evidence/20261128_rokae_ar5/README.md` |
| `device-profile.v2` validates protocol/addressing, controller, node map, safety envelope, attachment and mount; `servo_id` is required only for `servo_id` addressing | L1 | `src/jcheng_devices/schemas/device-profile.v2.schema.json`; `tests/test_device_profile_v2.py` (9 tests) |
| The registry dispatches by `schema_version` and keeps v1 profiles loadable | L1 | `src/jcheng_devices/registry.py`; `tests/test_device_profile_v2.py`; `tests/test_registry.py` |
| ArmPi Ultra, PiPER X, AR5/AR5L/AR5R and both grippers migrate to v2; chassis and sensors stay v1 | L1 | `registry/devices/`; `tests/test_profiles.py` |
| The contract pin is interfaces v0.3.0 (`sha256:8bc92d18…`) | L0 | `capability.yaml`; `tests/test_contract.py` |

## 3. Not verified

| Item | Reason | Risk |
|---|---|---|
| Any device parameter measured on hardware | No L5 session; the repository never opens a device | A profile value could be copied from a stale or wrong source |
| ArmPi Ultra payload, repeatability, absolute accuracy and workspace | Not measured by this repository | Planning may assume an envelope the arm does not have |
| PiPER X joint limits, velocity and bus configuration | Vendor data only; no hardware or local unit | The official sources conflict on J6 range and joint speed; the profile stays `partial` |
| NERO joint limits, zero offsets, accuracy and payload | Vendor data and controller readings only; no external measurement | The joint 2 zero convention and joint 6 upper limit conflict between sources |
| AGX gripper stroke/force and URDF mimic | Vendor data only; no hardware | The force figures conflict (40 N/50 N versus a `[0, 3] N` scale) |
| AR5 / AR5L / AR5R joint limits and payload at reach | Vendor URDF/product data only; no local SDK, URDF or calibration | Axis-7 ±90°/±60° and 683/700 mm radius conflicts remain open |
| M10 range, field of view and scan rate | Device not connected | The planned envelope may not match the delivered unit |
| URDF/Xacro and calibration assets | Not copied in v0.1.0 | Simulation and back-projection cannot use this repository yet |
| Cross-vendor compatibility matrix | M2 in progress; only requirements/snapshot matching is implemented | Cross-device reuse is not fully validated |
| Protocol, controller, node-map and safety-envelope values | Declarative v2 fields; none is read from a live bus or commissioned controller by this repository | A profile may describe a transport or envelope the deployed unit does not implement |
| Adapter contract and mock | M3 not started | No executable boundary exists yet |
| Integration with system or simulation | M4 not started | Profiles are documentation only |

## 4. Limitations

- This repository describes devices; it does not prove that a device behaves as
  described. Synthetic, mock and offline checks are never reported as hardware
  validation.
- The ArmPi Ultra profile inherits joint limits from the learning adapter
  profile and bus IDs from the system documentation. Those values are marked
  `verified: false` per joint and the profile overall is only
  `partially verified`.
- The D435i deployment is split into a UVC colour stream and a depth-only
  stream; colour and depth are not aligned. The profile states this and makes
  no aligned-depth claim.
- The chassis speed value is an intent limit from `jcheng-mobile`, not a
  measured chassis limit.
- No profile grants motion authority. The system layer remains the only origin
  of motion.
- The PiPER X, AGX gripper and AR5 records are transcribed from official vendor
  sources, not measured. Recorded source conflicts stay visible until a vendor
  answer or a measured unit resolves them.
- The device profile schemas are repository-local. They are not contracts until
  a reviewed proposal is accepted in `jcheng-interfaces`.

## 5. Sign-off

| Role | Name | Date |
|---|---|---|
| Operator | Kewei (Jericho) Cheng | 2026-11-27 |
| Operator (offline vendor-data records) | Kewei (Jericho) Cheng | 2026-11-28 |
| Reviewer | pending | — |

## 6. Machine-readable report

None. The evidence directory contains the raw gate and test output; no JSON
acceptance report was produced for v0.1.0.
