# Read-only robot state recorder

> Status: **implemented, offline-tested and run on the live PiPER cell
> (2026-12-10).** The recorder is an independent, strictly receive-only process.
> It is not a controller and it contains no robot or gripper command path.

This document is the user guide for:

```text
tools/readonly_state_recorder.py     # recording CLI (inspect / live-readonly)
tools/readonly_state_validate.py     # fully offline validator
tools/readonly_state/                # isolated implementation
tests/test_readonly_state_recorder.py
docs/readonly_state_source_inventory.md   # Gate A evidence
```

## 1. Scope and non-claims

The recorder observes and records six targets:

1. host timestamps (`CLOCK_REALTIME` UTC + `CLOCK_MONOTONIC`);
2. measured joint angles;
3. the vendor-reported flange/J6 pose;
4. the SDK-reported TCP pose (blocked on this cell, see §5);
5. the most recent existing gripper **request** from a command audit;
6. measured gripper **feedback**.

It does **not** move the robot, enable motors, change a mode, reset a fault,
open/close a gripper, configure CAN, start an SDK, restart a service or write
any production file. It does not claim motion tracking, calibration,
geometric accuracy, hardware time synchronisation or long-term reliability.
Static values are expected; freshness is judged by frame receipt, never by a
value change.

## 2. Safety boundary

| Allowed | Forbidden (and absent from the code) |
|---|---|
| Open one receive-only `CAN_RAW` socket on an interface the operator names | `send`, `sendto`, `sendall`, `write` on a CAN socket |
| Receive and decode vendor feedback frames | Any `0x150`–`0x15F` command frame |
| Read existing gateway audit JSONL files | Submit a new gripper/joint request |
| Write only into a new run directory | Modify the robot, CAN, ROS or production config |
| Close its own socket and files on exit | Call vendor stop/disable/reset/shutdown |

The SocketCAN driver used for frame reception is the already audited
`jcheng_vendor.piper_readonly.PiperReadOnlyBus`. It exposes `receive()` and
`close()` only. The recorder enables `SO_TIMESTAMP` on the **same** socket to
obtain kernel receive timestamps for per-ID interval statistics; this option
does not transmit.

`tests/test_readonly_state_recorder.py` includes a static AST check that no
`.send*` call exists in `tools/readonly_state/sources.py`, and checks that the
source classes expose no control method.

## 3. Architecture

```text
existing vendor feedback frames (CAN 0x2A1-0x2A8)
                 │  receive-only
                 ▼
        PiperCanSource (RX thread)
        short decode + thread-safe cache
                 │
                 ▼
        build_sample() at 10 Hz
        (per-field age, status, raw + normalized value)
                 │
                 ▼
        JsonlWriter (bounded queue, one writer thread)
        samples.jsonl.partial → samples.jsonl
                 │
                 ▼
        manifest.json + metadata.json + recorder.log
                 │
                 ▼
        readonly_state_validate.py (offline)
```

- The RX thread does no disk I/O. Decoding is pure Python.
- The sampler uses monotonic absolute deadlines. Late slots are counted as
  missed and skipped; there is no catch-up burst.
- The writer queue is bounded (512). A full queue or a writer error stops the
  run instead of silently dropping a row.
- Flush every 1 s, `fsync` every 5 s. On exit the queue is drained, the file is
  flushed/`fsync`ed and the manifest is written atomically.
- `SIGINT`/`SIGTERM` stop only the recorder and its files. The robot is not
  touched.

## 4. Data contract

Each `samples.jsonl` line is one strict JSON object (UTF-8, `allow_nan=False`).
Required top-level keys:

```text
schema_version, run_id, sample_index,
host_wall_time_utc_ns, host_monotonic_ns,
sample_start_monotonic_ns, sample_end_monotonic_ns,
joint_angles, flange_pose, sdk_tcp, gripper_request, gripper_feedback,
quality
```

Extra evidence fields: `derived_tcp`, `arm_status`.

Each field uses the same envelope:

```json
{
  "value": null,
  "raw": {},
  "source_id": "piper_can:can_follower1:0x2A5-0x2A7",
  "source_kind": "measured_feedback",
  "source_timestamp": null,
  "source_sequence": null,
  "received_monotonic_ns": 0,
  "age_ms": 0.0,
  "status": "fresh",
  "reason": null,
  "error_codes": []
}
```

`status` is one of `fresh`, `stale`, `held_event`, `unknown`, `unavailable`,
`error`, `invalid`. Missing data is `value=null` with a machine-readable
`reason`; it is never filled with zero, a target, or a forward-filled value.

### 4.1 Normalized values and units

| Field | Normalized `value` | Raw units retained |
|---|---|---|
| `joint_angles` | `names`, `positions` in rad, `units`, `joint_types` | `positions_mdeg` (0.001°), vendor controller zero |
| `flange_pose` | `position_m`, `orientation_xyzw`, `euler_deg_xyz`, `reference_frame="base"`, `child_frame="flange_J6"` | `raw_xy`, `raw_zrx`, `raw_ryrz`; 0.001 mm / 0.001° |
| `sdk_tcp` | null on this cell (`SDK_TCP_UNAVAILABLE`) | evidence paths only |
| `gripper_request` | `requested_position`, `unit="m"`, `request_semantics="accepted_request"`, request id/time/result | gateway key `position_rad`, event file + SHA-256 |
| `gripper_feedback` | `measured_position` (m, width mode) or `measured_angle_deg`, `measured_effort` (N), `device_status` | raw µm/mdeg, mN, status byte, mode byte |
| `arm_status` | `ctrl_mode`, `arm_status`, `arm_status_name`, `err_code`, ... | 0x2A1 |

The Euler-to-quaternion conversion uses the same convention as the official
ROS node (`R.from_euler("xyz", ...)`, extrinsic X→Y→Z), and is unit-tested
against SciPy when available. The quaternion norm tolerance is `1e-3`.

### 4.2 Time

- `host_wall_time_utc_ns` and `host_monotonic_ns` are host clock values.
- `source_timestamp` is null for CAN fields: the vendor feedback frames carry
  no device timestamp or sequence number. Kernel receive timestamps are used
  only for source-interval statistics, not presented as device time.
- `received_monotonic_ns` is the local dequeue time.
- `age_ms` is `sample_end - received`, in the monotonic domain.
- `receive_skew_ms` is the receive-side spread across available periodic
  fields. It is **not** a physical synchronisation claim.
- `gripper_request` uses the event's ISO-8601 UTC time as
  `source_timestamp`; its `age_ms` is null because event age is not a
  freshness fault.

## 5. Source paths and blockers

See `docs/readonly_state_source_inventory.md` for the full Gate A audit.

| Field | Source | Status |
|---|---|---|
| joints | `0x2A5`/`0x2A6`/`0x2A7`, measured feedback | available |
| flange pose | `0x2A2`/`0x2A3`/`0x2A4`, vendor end pose = J6/flange | available |
| SDK TCP | no native CAN field; `pyAgxArm.get_tcp_pose()` adds a host-side offset with no readback; no SDK process | **BLOCKED** |
| gripper request | newest existing `GRIPPER` event in gateway audit JSONL | **held_event only** (no live request stream) |
| gripper feedback | `0x2A8`, measured feedback | available |
| right arm / DexHand | `can_leader1` produced no frames | **BLOCKED** (not part of the live run) |

## 6. Frozen thresholds

The live runs use `FrozenThresholds.frozen()`:

| Metric | Value |
|---|---|
| Sample rate | 10 Hz |
| Source period | 5 ms per CAN ID (verified 200 Hz census) |
| Freshness max age | `max(3×5, 2×100) = 200 ms` |
| Source frame max interval | `5×5 = 25 ms` |
| Jitter p95 | ≤ 0.5 × 100 ms |
| Max sample gap | ≤ 5 × 100 ms |
| Receive skew p95 | ≤ 200 ms |
| Value coverage | ≥ 99% |
| Fresh coverage | ≥ 99% |
| Record rate | ≥ 98% |
| Quaternion norm tolerance | 1e-3 |

The values are written into `metadata.json` **before** recording starts.
They are not changed after seeing the data.

## 7. CLI

```bash
# 1. Inspection only: no CAN socket, no SDK.
python3 tools/readonly_state_recorder.py --inspect-only \
  --piper-readonly /path/to/jcheng_vendor/piper_readonly.py \
  --request-audit /path/to/gateway_audit.jsonl

# 2. Offline tests (no robot).
python3 -m pytest tests/test_readonly_state_recorder.py -q

# 3. Live 60 s short test (only after the bus is idle).
python3 tools/readonly_state_recorder.py --mode live-readonly \
  --duration-sec 60 --rate-hz 10 \
  --can-interface can_follower1 \
  --piper-readonly /path/to/jcheng_vendor/piper_readonly.py \
  --request-audit /path/to/gateway_audit.jsonl \
  --output-root artifacts/readonly_state

# 4. Live 600 s stability test (same frozen config).
python3 tools/readonly_state_recorder.py --mode live-readonly \
  --duration-sec 600 --rate-hz 10 \
  --can-interface can_follower1 \
  --piper-readonly /path/to/jcheng_vendor/piper_readonly.py \
  --request-audit /path/to/gateway_audit.jsonl \
  --output-root artifacts/readonly_state

# 5. Offline validation.
python3 tools/readonly_state_validate.py --run-dir <run_dir>
```

Exit codes:

| Code | Meaning |
|---|---|
| 0 | recording completed / validation `FULL_PASS` |
| 1 | validation `FAIL` |
| 2 | configuration error / validation `PARTIAL_PASS` |
| 3 | recording failed / validation `BLOCKED` |
| 130 | interrupted by `SIGINT`/`SIGTERM` |

There is no option to send a command, enable a device or skip a safety check.
Live mode never falls back to a mock source.

## 8. Output layout

```text
<output-root>/<UTC-run-id>/
  metadata.json          environment, code hashes, source contract, thresholds
  samples.jsonl          authoritative JSONL stream
  gripper_events.jsonl   the existing held event, or an explicit no_event row
  recorder.log           local log
  summary.json           offline validator result
  summary.md             human-readable acceptance report
  manifest.json          status, counts, bytes and SHA-256 per file
```

A run directory is created with `mkdir(exist_ok=False)`; an existing run is
never overwritten. During writing the samples file is `samples.jsonl.partial`;
it is renamed only when the run is not `failed`. The manifest records
`completed` / `interrupted` / `failed`.

Raw runs are intentionally not committed to Git. Copy them to a data store if
they are needed outside the cell.

## 9. Results (2026-12-10)

### Gate A — source audit

`docs/readonly_state_source_inventory.md`: follower bus census
(`0x2A1`–`0x2A8` at ~200 Hz each), leader bus silent, receive-only driver call
chain, zero TX delta under passive sniff, existing gripper request event
identified, SDK TCP blocked.

### Gate B — offline tests

`26 passed` in `tests/test_readonly_state_recorder.py`; the full repository
suite is `195 passed`. The tests cover normal values, dynamic joint names,
unit/quaternion conversion, missing fields, NaN/Inf, cached/stale values,
static values with advancing source frames, asynchronous skew, request event
selection/deduplication, no request event, request-vs-feedback separation,
writer failure, queue overflow, interruption, no-overwrite, manifest/hash
tampering, strict JSON, captured-frame decoding, and the read-only AST
regression.

### Gate C — live 60 s

Clean run (bus idle, interface TX delta 0):

- run: `20261210T015302.687481Z`
- 600 / 600 rows, record rate 1.0, missed ticks 0
- sample interval p50/p95/max: 99.995 / 100.196 / 100.407 ms
- jitter p95 0.238 ms (limit 50 ms), max gap 100.4 ms (limit 500 ms)
- receive skew p95 0.739 ms (limit 200 ms)
- joint/pose/gripper value coverage 1.0; fresh coverage 1.0
- source frame interval p95: 5.023 / 5.022 / 5.018 ms
- quaternion norm error 0.0
- integrity OK, writer errors none, queue overflows 0
- verdict: **PARTIAL_PASS** (SDK TCP blocked)

### Gate D — live 600 s

Clean run (`gate-d-20261210T015413Z`, 01:54:13–02:04:13Z, TX delta 0):

- 6000 / 6000 rows, record rate 1.0, missed ticks 0
- actual rate 10.002 Hz; interval p50/p95/max 99.995 / 100.187 / 103.904 ms
- jitter p95 0.235 ms (limit 50 ms), max gap 103.904 ms (limit 500 ms)
- receive skew p95 4.526 ms (limit 200 ms)
- source frame interval p95 5.022 / 5.022 / 5.017 ms; maxima 5.394 / 5.425 /
  6.038 ms (limit 25 ms)
- freshness p95 5.235 / 5.235 / 5.050 ms; maxima 5.525 / 5.560 / 5.628 ms
- coverage 1.0, quaternion norm error 0.0, writer errors none, queue overflows 0
- all joint ranges 0.0 rad over the run; gripper constant 0.0007 m
- samples SHA-256 `2ed3bfed64828dae300587504d7a6b87b78c5960b6ffd963917cb2bb43cf7e4a`
- verdict: **PARTIAL_PASS** (SDK TCP blocked)

An earlier 60 s attempt that overlapped an existing lerobot rollout was
discarded and is not used as evidence.

### Gate E — offline validation

The validator re-parses the JSONL, events, metadata and manifest, checks
sample order, rate, intervals, source updates, coverage, freshness,
quaternion norms, joint shape, request evidence and SHA-256 integrity, then
writes `summary.json` / `summary.md`. `FULL_PASS` requires all six targets
including SDK TCP and a verified request; on this cell the maximum is
`PARTIAL_PASS`.

## 10. Files added

```text
tools/readonly_state/__init__.py
tools/readonly_state/schema.py
tools/readonly_state/sources.py
tools/readonly_state/recorder.py
tools/readonly_state/validation.py
tools/readonly_state_recorder.py
tools/readonly_state_validate.py
tests/test_readonly_state_recorder.py
docs/readonly_state_recorder.md
docs/readonly_state_source_inventory.md
evidence/20261210_readonly_state/README.md
```

No production control module was modified.
