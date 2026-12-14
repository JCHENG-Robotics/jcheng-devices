# Evidence — read-only robot state recorder, 2026-12-10

> Scope: Gate A (source/safety audit), Gate B (offline tests), Gate C (60 s
> live), Gate D (600 s live) and Gate E (offline validation) for
> `tools/readonly_state_recorder.py`.
>
> The recorder is strictly receive-only. It sent no robot or gripper command.
> The only robot-side process it opened was a `CAN_RAW` socket in receive mode.
> Raw captures live outside Git under `artifacts/readonly_state/`; the small
> metadata/summary/manifest files are copied here for review.

## 1. Environment

| Item | Value |
|---|---|
| Host | Orin, `ckw@192.168.5.31` |
| Kernel | 7.0.0-44-generic |
| Bus | `can_follower1`, classic CAN 2.0B, 1 Mbit/s, `ERROR-ACTIVE` |
| Second bus | `can_leader1`, UP but silent (0 frames; RX counter unchanged) |
| Audited driver | `~/jcheng-system/ros2_ws/src/jcheng_vendor/jcheng_vendor/piper_readonly.py`, SHA-256 `08cec1b12a4d20dd50867152af9548a80ff3e216407e17108094af96f515220a` |
| Recorder code | revision `1a96e4a` (dirty worktree; code hashes in `metadata.json`) |
| Request audit | `~/gateway_contact6.jsonl`, SHA-256 `16a28fb2a6dad9f03b1c73bb71c9c8c03aaf07a0c4b815c4b28dc19353be2c9b` |
| ROS | no graph running; only `/opt/ros/jazzy` installed |
| Existing process during audit | `teach_observer.py` (passive 0x2A1 monitor) |

## 2. Gate A — source and safety audit

See `docs/readonly_state_source_inventory.md`. Key measurements:

- 5 s passive `candump` on `can_follower1`: 999 frames per ID for
  `0x2A1`–`0x2A7` (~200 Hz), 998 for `0x2A8`; no `0x150`–`0x15F` commands.
- `can_leader1`: 0 frames in 3 s and 5 s; `rx_packets` unchanged.
- Interface `tx_packets`: 319 538 before / 319 538 after a 5 s passive sniff
  → delta 0.
- Existing state: `0x2A1 = 02 00 01 02 00 00 00 00` (teaching mode, normal,
  no error). The recorder does not change it.
- Read path: `PiperReadOnlyBus` (receive-only) + pure decoders. No SDK connect,
  no command endpoint, no service restart.

## 3. Gate B — offline tests

| Check | Result |
|---|---|
| New recorder tests | `26 passed` (`pytest_readonly.txt`) |
| Full repository suite | `195 passed` (`pytest_full.txt`) |
| Read-only AST regression | no `.send*` calls; source classes expose no control method |
| Strict JSON | NaN/Infinity rejected; non-finite values become null + code |
| Writer/queue/interrupt/no-overwrite | covered by tests |
| Manifest/hash tamper | validator marks `FAIL` |

Commands:

```bash
python3 -m pytest tests/test_readonly_state_recorder.py -q
python3 -m pytest -q
```

## 4. Gate C — 60 s live

Clean run, bus idle, interface TX delta 0:

- run dir: `20261210T015302.687481Z`
- 600 / 600 rows, record rate 1.0, missed ticks 0
- interval p50/p95/max 99.995 / 100.196 / 100.407 ms
- jitter p95 0.238 ms (limit 50 ms), max gap 100.4 ms (limit 500 ms)
- receive skew p95 0.739 ms (limit 200 ms)
- source frame interval p95 5.023 / 5.022 / 5.018 ms (joints/pose/gripper)
- value coverage 1.0; fresh coverage 1.0
- quaternion norm error 0.0
- writer errors none, queue overflows 0, integrity OK
- verdict **PARTIAL_PASS** — only SDK TCP is blocked

The clean 60 s run also shows the gripper moved from 94.7 mm (09:30 local
census) to 0.7 mm (sample 0) after the preceding rollout. The historical
request is 0.0995 m (open); feedback is 0.0007 m (closed). They are recorded in
separate fields, which demonstrates that request and feedback are not mixed.

## 5. Gate D — 600 s live

- run dir: `gate-d-20261210T015413Z`
- start: 2026-12-10T01:54:13Z (PID 1652751), `tx_before = 359362`
- end: 2026-12-10T02:04:13Z, exit 0, `tx_after = 359362`, **TX delta 0**
- 6000 / 6000 rows, record rate 1.0, missed ticks 0
- requested / actual rate: 10.0 / 10.002 Hz
- sample interval p50/p95/max: 99.995 / 100.187 / 103.904 ms
- jitter p95 0.235 ms (limit 50 ms), max gap 103.904 ms (limit 500 ms)
- receive skew p95 4.526 ms (limit 200 ms)
- source frame interval p95 5.022 / 5.022 / 5.017 ms (joints/pose/gripper);
  maxima 5.394 / 5.425 / 6.038 ms (limit 25 ms)
- freshness p95 5.235 / 5.235 / 5.050 ms; maxima 5.525 / 5.560 / 5.628 ms
  (limit 200 ms)
- value coverage 1.0; fresh coverage 1.0
- quaternion norm max error 0.0
- writer errors none, queue overflows 0, integrity OK
- aggregate source frames observed: 359925 (joints/pose), 119975 (gripper)
- static check: every joint range is 0.0 rad over the 600 s; gripper is a
  constant 0.0007 m. The recorder did not induce motion.
- samples SHA-256: `2ed3bfed64828dae300587504d7a6b87b78c5960b6ffd963917cb2bb43cf7e4a`
- verdict: **PARTIAL_PASS** — only SDK TCP is blocked

Raw data: `artifacts/readonly_state/gate-d-20261210T015413Z/` (35 400 265
bytes of JSONL). The local offline validator was re-run on the copied files and
produced the same numbers and `PARTIAL_PASS`.

## 6. Gate E — offline validation

Run:

```bash
python3 tools/readonly_state_validate.py \
  --run-dir <run_dir> --unit-tests "26 passed; full suite 195 passed"
```

The validator recomputes metrics from JSONL, checks sample order, rate,
intervals, source updates, coverage, freshness, quaternion norms, joint shape,
request evidence and SHA-256 integrity, and writes `summary.json`/`summary.md`.
`FULL_PASS` requires all six targets; this cell's maximum is `PARTIAL_PASS`
because SDK TCP is unavailable by source contract.

## 7. Run disposition (including discarded attempts)

| Run | Time (UTC) | Disposition |
|---|---|---|
| `20261210T014319.266392Z` | 01:43:19–01:44:19 | Discarded: validator found a recorder.log hash mismatch caused by appending the final log line after manifest hashing. Fixed and re-tested; not used as evidence. |
| `20261210T014428.632991Z` | 01:44:28–01:45:28 | Clean 60 s, `PARTIAL_PASS`, TX delta 0. Recorded before the kernel-timestamp source interval improvement; kept only as supporting evidence. |
| `20261210T014633.292087Z` | 01:46:33–01:47:33 | **Discarded as Gate C**: overlapped an existing lerobot rollout (PID 1620378, started 01:46:01Z) that was commanding `can_follower1`. Interface TX delta 7758; command frames `0x1C0`–`0x1C3` and config/query `0x476`/`0x488` are visible. The recorder itself sent nothing; the overlap makes it unsuitable as a quiet baseline. |
| `20261210T015302.687481Z` | 01:53:02–01:54:02 | **Gate C clean run**, final code, TX delta 0, `PARTIAL_PASS`. |
| `gate-d-20261210T015413Z` | 01:54:13–02:04:13 | **Gate D clean run**, final code, 6000/6000, TX delta 0, `PARTIAL_PASS`. |

The owner stopped the rollout before the clean Gate C run. The recorder did not
kill, restart or signal the rollout or any production service.

## 8. Files

| Path | What |
|---|---|
| `pytest_readonly.txt` | new test module output |
| `pytest_full.txt` | full repository test output |
| `git_status.txt` | working-tree status at evidence time |
| `git_diff_stat.txt` | tracked-file diff stat; the only tracked change made by this task is `.gitignore` (the other modified files pre-dated this task) |
| `SOURCE_HASHES.txt` | SHA-256 of every new source/doc file |
| `commands.txt` | exact inspect/Gate C/Gate D/validate commands |
| `static_motion_summary.json` | per-joint range and gripper range over both runs (all joint deltas 0.0 rad) |
| `gate_d_status.txt`, `gate_d_tx.txt` | Gate D detached-run status and TX before/after proof |
| `gate_c_20261210T015302.687481Z_summary.md/json` | Gate C acceptance report |
| `gate_c_20261210T015302.687481Z_manifest.json` | Gate C manifest |
| `gate_c_20261210T015302.687481Z_metadata.json` | Gate C metadata |
| `gate_c_20261210T015302.687481Z_sample0.json` | one real sample (desensitised, full envelope) |
| `gate_d_gate-d-20261210T015413Z_summary.md/json` | Gate D acceptance report |
| `gate_d_gate-d-20261210T015413Z_manifest.json` | Gate D manifest |
| `gate_d_gate-d-20261210T015413Z_metadata.json` | Gate D metadata |
| `gate_d_gate-d-20261210T015413Z_sample0.json` | one real Gate D sample |

Raw full JSONL is not committed; it is under
`artifacts/readonly_state/<run_id>/` on the development host and
`~/readonly_state_artifacts/<run_id>/` on the Orin.
