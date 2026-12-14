# Read-only state recorder — gate-d-20261210T015413Z

**Verdict: PARTIAL_PASS** — SDK_TCP_UNAVAILABLE

## Run summary

| Metric | Value |
|---|---:|
| Manifest status | completed |
| Records / planned ticks | 6000 / 6000 |
| Record rate | 1.0 |
| End-to-end coverage | 1.0 |
| Requested / actual rate | 10.0 Hz / 10.002 Hz |
| Sample interval p50 / p95 / max | 99.995 / 100.187 / 103.904 ms |
| Jitter p95 / limit | 0.235 / 50.0 ms |
| Max-gap limit | 500.0 ms |
| Missed ticks | 0 |
| Receive skew p95 / limit | 4.526 / 200.0 ms |
| Quaternion norm max error / tolerance | 0.0 / 0.001 |
| Writer errors / queue overflows | None / 0 |
| Samples SHA-256 | `2ed3bfed64828dae300587504d7a6b87b78c5960b6ffd963917cb2bb43cf7e4a` |

## Field acceptance

| Field | Source | Value coverage | Source frames observed | Source interval p50 / p95 / max (ms) | Freshness | Verdict | Note |
|---|---|---:|---:|---|---|---|---|
| joint_angles | piper_can:can_follower1:0x2A5-0x2A7 | 1.0 | 359925 | 5.008 / 5.022 / 5.394 | p95 5.235 ms / max 5.525 ms | PASS | measured feedback |
| flange_pose | piper_can:can_follower1:0x2A2-0x2A4 | 1.0 | 359925 | 5.008 / 5.022 / 5.425 | p95 5.235 ms / max 5.56 ms | PASS | vendor end pose = J6/flange; no TCP claim |
| sdk_tcp | piper_can:can_follower1:sdk_tcp | 0.0 | 0 | None / None / None | N/A | BLOCKED | no native SDK TCP field; see source inventory |
| gripper_request | piper_can:can_follower1:gripper_request | 1.0 | 0 | None / None / None | N/A (event source) | PASS_SNAPSHOT | existing accepted request snapshot verified; live event capture is NOT_OBSERVED |
| gripper_feedback | piper_can:can_follower1:0x2A8 | 1.0 | 119975 | 5.0 / 5.017 / 6.038 | p95 5.05 ms / max 5.628 ms | PASS | measured feedback |

## Request evidence

- Verified snapshot: **True**
- Note: existing accepted request snapshot verified; live event capture is NOT_OBSERVED
- Events in file: 1
- Sample status counts: {'held_event': 6000}

## Integrity and safety

- Integrity OK: **True**
- Integrity errors: []
- Manifest safety: {'control_commands_sent': 0, 'device_configuration_changed': 0, 'production_service_restarted': 0}
- Metadata safety audit: {'bus_access': 'receive-only SocketCAN', 'control_commands_sent': 0, 'device_configuration_changed': 0, 'document': 'docs/readonly_state_source_inventory.md', 'exit_behaviour': 'close local socket and files only', 'production_service_restarted': 0, 'sdk_connect_called': False}

## Unit tests

26 passed; full suite 195 passed

## Scope

This report validates the read-only observation and recording chain. It does not validate motion, trajectory tracking, calibration, geometric accuracy, physical time synchronisation or long-term reliability. Static values are expected; source freshness is judged by frame receipt, not by value change.
