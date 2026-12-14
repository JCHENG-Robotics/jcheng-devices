"""Offline tests for the read-only state recorder.

No test opens a CAN socket, connects an SDK or touches a robot.  The live
decoder tests load the audited ``piper_readonly.py`` as a pure module and feed
it captured frames in memory.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from readonly_state import schema, sources, validation  # noqa: E402
from readonly_state.recorder import (  # noqa: E402
    JsonlWriter,
    Recorder,
    RecorderConfig,
    RecorderLog,
    build_sample,
    create_run_dir,
    write_gripper_events,
)
from readonly_state.schema import (  # noqa: E402
    FrozenThresholds,
    STATUS_FRESH,
    STATUS_HELD_EVENT,
    STATUS_STALE,
    STATUS_UNAVAILABLE,
    euler_deg_to_quat_xyzw,
    make_envelope,
    strict_dumps,
)
from readonly_state.sources import (  # noqa: E402
    GripperRead,
    GripperRequestAuditSource,
    JointRead,
    PiperCanSource,
    PoseRead,
    SourceSnapshot,
)

VENDOR = (
    REPO.parent
    / "jcheng-system"
    / "ros2_ws"
    / "src"
    / "jcheng_vendor"
    / "jcheng_vendor"
    / "piper_readonly.py"
)

JOINT_NAMES = ("joint1", "joint2", "joint3", "joint4", "joint5", "joint6")


@dataclass
class FakeStatus:
    ctrl_mode: int = 2
    arm_status: int = 0
    mode_feed: int = 1
    teach_status: int = 2
    motion_status: int = 0
    trajectory_num: int = 0
    err_code: int = 0

    @property
    def arm_status_name(self) -> str:
        return "normal" if self.arm_status == 0 else "fault"

    @property
    def joint_limit_bits(self) -> int:
        return (self.err_code >> 8) & 0x3F

    @property
    def joint_comm_bits(self) -> int:
        return self.err_code & 0x3F


def make_joints(received_ns: int, positions=None, names=JOINT_NAMES) -> JointRead:
    positions = (
        positions
        if positions is not None
        else tuple(0.01 * index for index in range(len(names)))
    )
    mdeg = tuple(int(round(math.degrees(position) * 1000)) for position in positions)
    return JointRead(
        names=tuple(names),
        positions_rad=tuple(positions),
        positions_mdeg=mdeg,
        stamps_ns={name: received_ns for name in names},
    )


def make_pose(received_ns: int) -> PoseRead:
    return PoseRead(
        x_m=0.103272,
        y_m=0.010376,
        z_m=0.258061,
        rx_deg=-95.999,
        ry_deg=5.060,
        rz_deg=-87.238,
        raw_xy=(103272, 10376),
        raw_zrx=(258061, -95999),
        raw_ryrz=(5060, -87238),
        stamps_ns={
            sources.CAN_ID_POSE_XY: received_ns,
            sources.CAN_ID_POSE_ZRX: received_ns,
            sources.CAN_ID_POSE_RYRZ: received_ns,
        },
    )


def make_gripper(received_ns: int, position_m: float = 0.0947) -> GripperRead:
    return GripperRead(
        mode="width",
        mode_byte=0,
        position_m=position_m,
        angle_deg=None,
        raw_value=int(round(position_m * 1e6)),
        effort_n=0.004,
        raw_effort=4,
        status_code=0x40,
        stamp_ns=received_ns,
    )


def make_snapshot(
    now_ns: int,
    *,
    joints: JointRead | None = None,
    pose: PoseRead | None = None,
    gripper: GripperRead | None = None,
    joints_reason: str | None = None,
    pose_reason: str | None = None,
    gripper_reason: str | None = None,
    counters: dict[str, int] | None = None,
    intervals: dict[str, float | None] | None = None,
    read_error_codes: list[str] | None = None,
) -> SourceSnapshot:
    counters = counters or {"joints": 10, "status": 10, "pose": 30, "gripper": 10}
    intervals = intervals or {
        "joints": 5.0,
        "status": 5.0,
        "pose": 5.0,
        "gripper": 5.0,
    }
    return SourceSnapshot(
        joints=joints,
        joints_reason=joints_reason,
        status=FakeStatus(),
        status_stamp_ns=now_ns - 1_000_000,
        pose=pose,
        pose_reason=pose_reason,
        gripper=gripper,
        gripper_reason=gripper_reason,
        field_counters=dict(counters),
        field_intervals_ms=dict(intervals),
        health={"fake": True},
        read_error_codes=list(read_error_codes or []),
    )


def write_request_file(path: Path, *, position: float = 0.0995, created: str = "2026-12-06T09:52:15.500719+00:00") -> None:
    event = {
        "created_at": created,
        "evidence_id": "ev-test",
        "operator": "operator",
        "request": {
            "kind": "GRIPPER",
            "idempotency_key": "grasp-gripper-test",
            "holder": "jericho",
            "lease_id": "lease-test",
            "gripper": {
                "position_rad": position,
                "duration_s": 1.0,
                "max_velocity_rad_s": 0.05,
            },
        },
        "result": {"outcome": "COMPLETED", "bus_verified": True},
    }
    path.write_text(strict_dumps(event) + "\n", encoding="utf-8")


def thresholds_for(n: int = 10, rate: float = 10.0) -> FrozenThresholds:
    return FrozenThresholds.frozen(sample_rate_hz=rate, duration_s=n / rate)


# ---------------------------------------------------------------------------
# contract and conversion
# ---------------------------------------------------------------------------


def test_euler_quaternion_unit_and_known_value():
    x, y, z, w = euler_deg_to_quat_xyzw(0.0, 0.0, 90.0)
    assert abs(math.sqrt(x * x + y * y + z * z + w * w) - 1.0) < 1e-12
    assert abs(z - math.sin(math.pi / 4)) < 1e-12
    assert abs(w - math.cos(math.pi / 4)) < 1e-12

    scipy = pytest.importorskip("scipy.spatial.transform")
    expected = scipy.Rotation.from_euler("xyz", [-95.999, 5.060, -87.238], degrees=True).as_quat()
    actual = euler_deg_to_quat_xyzw(-95.999, 5.060, -87.238)
    # q and -q are the same rotation.
    direct = max(abs(a - b) for a, b in zip(actual, expected))
    negated = max(abs(a + b) for a, b in zip(actual, expected))
    assert min(direct, negated) < 1e-12


def test_nonfinite_is_null_with_code():
    env = make_envelope(
        value={"ok": 1.0, "bad": float("inf")},
        raw={"nan": float("nan")},
        source_id="test",
        source_kind="measured_feedback",
        status=STATUS_FRESH,
    )
    assert env["value"]["ok"] == 1.0
    assert env["value"]["bad"] is None
    assert env["raw"]["nan"] is None
    assert "NON_FINITE_VALUE" in env["error_codes"]
    with pytest.raises(ValueError):
        strict_dumps({"x": float("nan")})


def test_strict_json_rejects_nan_token():
    with pytest.raises(ValueError):
        schema.parse_strict_json('{"x": NaN}')


# ---------------------------------------------------------------------------
# sample assembly
# ---------------------------------------------------------------------------


def test_build_sample_normal(tmp_path):
    request_path = tmp_path / "audit.jsonl"
    write_request_file(request_path)
    request = GripperRequestAuditSource([request_path])
    now = 10_000_000_000
    sample = build_sample(
        run_id="run",
        sample_index=0,
        now_ns=now,
        sample_start_ns=now - 1000,
        sample_end_ns=now,
        snapshot=make_snapshot(
            now,
            joints=make_joints(now - 2_000_000),
            pose=make_pose(now - 3_000_000),
            gripper=make_gripper(now - 1_000_000),
        ),
        request_source=request,
        thresholds=thresholds_for(),
        source_id="piper_can:can_test",
    )
    assert sample["schema_version"] == "1.0.0"
    assert sample["joint_angles"]["status"] == STATUS_FRESH
    assert sample["joint_angles"]["value"]["names"] == list(JOINT_NAMES)
    assert sample["joint_angles"]["value"]["units"] == ["rad"] * 6
    assert sample["flange_pose"]["value"]["reference_frame"] == "base"
    assert sample["flange_pose"]["value"]["child_frame"] == "flange_J6"
    quat = sample["flange_pose"]["value"]["orientation_xyzw"]
    assert abs(math.sqrt(sum(component * component for component in quat)) - 1.0) < 1e-12
    assert sample["sdk_tcp"]["value"] is None
    assert sample["sdk_tcp"]["reason"] == "SDK_TCP_UNAVAILABLE"
    assert sample["gripper_feedback"]["value"]["measured_position"] == pytest.approx(0.0947)
    assert sample["gripper_feedback"]["value"]["measured_effort"] == pytest.approx(0.004)
    assert sample["gripper_request"]["status"] == STATUS_HELD_EVENT
    assert sample["gripper_request"]["value"]["requested_position"] == pytest.approx(0.0995)
    assert sample["gripper_request"]["value"]["unit"] == "m"
    assert sample["gripper_request"]["age_ms"] is None
    assert sample["quality"]["receive_skew_ms"] == pytest.approx(2.0)
    assert sample["quality"]["all_periodic_fields_fresh"] is True
    # strict JSON
    strictly = strict_dumps(sample)
    assert "NaN" not in strictly and "Infinity" not in strictly


def test_dynamic_joint_names_and_order(tmp_path):
    request = GripperRequestAuditSource([])
    names = ("a", "b", "c")
    positions = (0.1, 0.2, 0.3)
    joints = JointRead(
        names=names,
        positions_rad=positions,
        positions_mdeg=(1, 2, 3),
        stamps_ns={name: 9_999_000_000 for name in names},
    )
    sample = build_sample(
        run_id="run",
        sample_index=0,
        now_ns=10_000_000_000,
        sample_start_ns=9_999_000_000,
        sample_end_ns=10_000_000_000,
        snapshot=make_snapshot(10_000_000_000, joints=joints, pose=make_pose(9_999_000_000), gripper=make_gripper(9_999_000_000)),
        request_source=request,
        thresholds=thresholds_for(),
        source_id="fake",
    )
    assert sample["joint_angles"]["value"]["names"] == list(names)
    assert sample["joint_angles"]["value"]["positions"] == list(positions)


def test_missing_field_stays_null_with_reason(tmp_path):
    request = GripperRequestAuditSource([])
    sample = build_sample(
        run_id="run",
        sample_index=0,
        now_ns=10_000_000_000,
        sample_start_ns=9_999_000_000,
        sample_end_ns=10_000_000_000,
        snapshot=make_snapshot(
            10_000_000_000,
            joints=None,
            pose=make_pose(9_999_000_000),
            gripper=make_gripper(9_999_000_000),
            joints_reason="JOINT_FEEDBACK_INCOMPLETE",
        ),
        request_source=request,
        thresholds=thresholds_for(),
        source_id="fake",
    )
    assert sample["joint_angles"]["value"] is None
    assert sample["joint_angles"]["status"] == STATUS_UNAVAILABLE
    assert sample["joint_angles"]["reason"] == "JOINT_FEEDBACK_INCOMPLETE"


def test_cached_value_goes_stale_without_new_frames(tmp_path):
    request = GripperRequestAuditSource([])
    now = 10_000_000_000
    sample = build_sample(
        run_id="run",
        sample_index=0,
        now_ns=now,
        sample_start_ns=now - 1000,
        sample_end_ns=now,
        snapshot=make_snapshot(
            now,
            joints=make_joints(now - 900_000_000),
            pose=make_pose(now - 1_000_000),
            gripper=make_gripper(now - 1_000_000),
        ),
        request_source=request,
        thresholds=thresholds_for(),
        source_id="fake",
    )
    assert sample["joint_angles"]["status"] == STATUS_STALE
    assert sample["joint_angles"]["reason"] == "SOURCE_STALE"
    assert sample["joint_angles"]["value"] is not None
    assert sample["joint_angles"]["age_ms"] == pytest.approx(900.0)


def test_static_values_but_new_frames_are_fresh(tmp_path):
    request = GripperRequestAuditSource([])
    now = 10_000_000_000
    snapshot = make_snapshot(
        now,
        joints=make_joints(now - 1_000_000),
        pose=make_pose(now - 1_000_000),
        gripper=make_gripper(now - 1_000_000),
        counters={"joints": 100, "status": 100, "pose": 300, "gripper": 100},
    )
    sample = build_sample(
        run_id="run",
        sample_index=0,
        now_ns=now,
        sample_start_ns=now - 1000,
        sample_end_ns=now,
        snapshot=snapshot,
        request_source=request,
        thresholds=thresholds_for(),
        source_id="fake",
    )
    assert sample["joint_angles"]["status"] == STATUS_FRESH
    assert sample["joint_angles"]["raw"]["update_count"] == 100


def test_async_receive_skew_is_reported(tmp_path):
    request = GripperRequestAuditSource([])
    now = 10_000_000_000
    sample = build_sample(
        run_id="run",
        sample_index=0,
        now_ns=now,
        sample_start_ns=now - 1000,
        sample_end_ns=now,
        snapshot=make_snapshot(
            now,
            joints=make_joints(now - 10_000_000),
            pose=make_pose(now - 2_000_000),
            gripper=make_gripper(now - 30_000_000),
        ),
        request_source=request,
        thresholds=thresholds_for(),
        source_id="fake",
    )
    assert sample["quality"]["receive_skew_ms"] == pytest.approx(28.0)


# ---------------------------------------------------------------------------
# request evidence
# ---------------------------------------------------------------------------


def test_request_latest_event_and_duplicate_lines(tmp_path):
    path = tmp_path / "audit.jsonl"
    write_request_file(path, position=0.01, created="2026-12-01T00:00:00+00:00")
    event = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    event["created_at"] = "2026-12-06T00:00:00+00:00"
    event["request"]["gripper"]["position_rad"] = 0.0995
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(strict_dumps(event) + "\n")
        handle.write(strict_dumps(event) + "\n")
    source = GripperRequestAuditSource([path])
    assert source.event is not None
    assert source.event.event["request"]["gripper"]["position_rad"] == 0.0995
    assert source.events_seen == 3
    assert source.event.line_no == 2


def test_no_request_event_is_explicit(tmp_path):
    path = tmp_path / "audit.jsonl"
    path.write_text('{"created_at":"2026-12-06T00:00:00+00:00","request":{"kind":"JOINT_STEP"}}\n', encoding="utf-8")
    source = GripperRequestAuditSource([path])
    env = build_sample(
        run_id="run",
        sample_index=0,
        now_ns=10_000_000_000,
        sample_start_ns=9_999_000_000,
        sample_end_ns=10_000_000_000,
        snapshot=make_snapshot(
            10_000_000_000,
            joints=make_joints(9_999_000_000),
            pose=make_pose(9_999_000_000),
            gripper=make_gripper(9_999_000_000),
        ),
        request_source=source,
        thresholds=thresholds_for(),
        source_id="fake",
    )["gripper_request"]
    assert env["value"] is None
    assert env["status"] == STATUS_UNAVAILABLE
    assert env["reason"] == "NO_REQUEST_OBSERVED"


def test_missing_request_files_are_unavailable():
    source = GripperRequestAuditSource(["/does/not/exist.jsonl"])
    assert source.event is None
    assert source.reason == "REQUEST_SOURCE_UNAVAILABLE"


def test_request_and_feedback_are_not_mixed():
    request_env = make_envelope(
        value={"requested_position": 0.0995, "unit": "m"},
        raw={},
        source_id="audit",
        source_kind="command_event",
        status=STATUS_HELD_EVENT,
        age_ms=None,
    )
    feedback_env = make_envelope(
        value={"measured_position": 0.0947, "unit": "m"},
        raw={},
        source_id="can",
        source_kind="measured_feedback",
        status=STATUS_FRESH,
        age_ms=1.0,
    )
    assert request_env["value"]["requested_position"] != feedback_env["value"]["measured_position"]


# ---------------------------------------------------------------------------
# writer / run directory
# ---------------------------------------------------------------------------


def test_run_directory_never_overwrites(tmp_path):
    first = create_run_dir(tmp_path, "same")
    second = create_run_dir(tmp_path, "same")
    assert first != second
    assert first.name == "same"
    assert second.name.startswith("same-")


def test_writer_queue_full_is_counted(tmp_path):
    log = RecorderLog(tmp_path / "recorder.log")
    writer = JsonlWriter(tmp_path / "samples.jsonl", log=log, max_queue=1)
    assert writer.put("one\n") is True
    assert writer.put("two\n") is False
    assert writer.overflow == 1
    writer.close(finalize=False)
    log.close()


def test_writer_open_failure_is_explicit(tmp_path):
    log = RecorderLog(tmp_path / "recorder.log")
    target = tmp_path / "samples.jsonl"
    # The writer writes samples.jsonl.partial, so make that path unwritable.
    (tmp_path / "samples.jsonl.partial").mkdir()
    writer = JsonlWriter(target, log=log)
    writer.start()
    deadline = time.monotonic() + 2.0
    while writer.error is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert writer.error is not None
    assert writer.put("one\n") is False
    writer.close(finalize=False)
    log.close()


# ---------------------------------------------------------------------------
# decoder (no socket)
# ---------------------------------------------------------------------------


def _load_vendor():
    if not VENDOR.is_file():
        pytest.skip("audited piper_readonly.py is not present")
    return sources.load_piper_readonly(VENDOR)


def test_decoders_on_captured_frames():
    driver = _load_vendor()
    module = driver.module
    source = PiperCanSource("can_test", piper_readonly_path=VENDOR)
    source._state = module.PiperChannelState()
    now = 5_000_000_000
    frames = {
        0x2A1: bytes.fromhex("0200010200000000"),
        0x2A5: bytes.fromhex("00001C4C00002557"),
        0x2A6: bytes.fromhex("FFFFCD66000037B5"),
        0x2A7: bytes.fromhex("000011570000164C"),
        0x2A2: bytes.fromhex("0001936800002888"),
        0x2A3: bytes.fromhex("0003F00DFFFE8901"),
        0x2A4: bytes.fromhex("000013C4FFFEA93A"),
        0x2A8: bytes.fromhex("000171EC00044000"),
    }
    for can_id, data in frames.items():
        source._ingest(can_id, data, now)
    snapshot = source.snapshot()
    assert snapshot.joints is not None
    assert snapshot.joints.positions_mdeg == (7244, 9559, -12954, 14261, 4439, 5708)
    assert snapshot.status.ctrl_mode == 2
    assert snapshot.status.arm_status == 0
    assert snapshot.pose is not None
    assert snapshot.pose.x_m == pytest.approx(0.103272)
    assert snapshot.pose.z_m == pytest.approx(0.258061)
    assert snapshot.pose.rx_deg == pytest.approx(-95.999)
    assert snapshot.gripper is not None
    assert snapshot.gripper.mode == "width"
    assert snapshot.gripper.position_m == pytest.approx(0.0947)
    assert snapshot.gripper.effort_n == pytest.approx(0.004)
    assert snapshot.gripper.status_code == 0x40
    source.close()


def test_gripper_angle_mode_is_not_mislabeled_as_width():
    decoded = sources.decode_gripper_feedback(
        bytes.fromhex("000171EC00044001")
    )
    assert decoded.mode == "angle"
    assert decoded.position_m is None
    assert decoded.angle_deg == pytest.approx(94.7)


def test_kernel_timestamp_ancillary_parse():
    import struct as struct_module

    payload = struct_module.pack("ll", 10, 500_000)
    value = sources._kernel_timestamp_ns([(1, sources._SCM_TIMESTAMP, payload)])
    assert value == 10_500_000_000


# ---------------------------------------------------------------------------
# read-only safety regression
# ---------------------------------------------------------------------------


def test_source_module_has_no_send_calls():
    tree = ast.parse(Path(sources.__file__).read_text(encoding="utf-8"))
    forbidden = {"send", "sendto", "sendall", "sendmsg"}
    calls = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in forbidden
        ):
            calls.append((node.lineno, node.func.attr))
    assert calls == []


def test_source_classes_expose_no_control_methods():
    for name in ("send", "send_frame", "enable", "disable", "command", "connect_sdk"):
        assert not hasattr(PiperCanSource, name)
    driver = _load_vendor()
    for name in ("send", "send_frame", "sendto"):
        assert not hasattr(driver.module.PiperReadOnlyBus, name)


# ---------------------------------------------------------------------------
# end-to-end run and validator
# ---------------------------------------------------------------------------


class FakeSource:
    interface = "can_fake"
    source_id = "piper_can:can_fake"
    driver = SimpleNamespace(
        path=Path("/fake/piper_readonly.py"), sha256="0" * 64
    )

    def __init__(self, now_fn=time.monotonic_ns):
        self.now_fn = now_fn

    def snapshot(self) -> SourceSnapshot:
        now = self.now_fn()
        return make_snapshot(
            now,
            joints=make_joints(now - 1_000_000),
            pose=make_pose(now - 1_000_000),
            gripper=make_gripper(now - 1_000_000),
        )

    def health(self):
        return {"fake": True}


def test_short_recorder_run_writes_manifest_and_samples(tmp_path):
    request_path = tmp_path / "audit.jsonl"
    write_request_file(request_path)
    request = GripperRequestAuditSource([request_path])
    run_dir = create_run_dir(tmp_path / "runs", "short")
    log = RecorderLog(run_dir / "recorder.log")
    write_gripper_events(run_dir, request)
    writer = JsonlWriter(run_dir / "samples.jsonl", log=log)
    config = RecorderConfig(
        output_root=tmp_path / "runs",
        duration_s=0.5,
        rate_hz=10.0,
        run_id="short",
        thresholds=FrozenThresholds.frozen(sample_rate_hz=10.0, duration_s=0.5),
        source_id="piper_can:can_fake",
    )
    recorder = Recorder(
        config=config,
        source=FakeSource(),
        request_source=request,
        run_dir=run_dir,
        log=log,
        writer=writer,
    )
    writer.start()
    result = recorder.run()
    log.close()
    assert result["status"] == "completed"
    assert result["final"]["written"] == 5
    assert (run_dir / "samples.jsonl").is_file()
    assert (run_dir / "manifest.json").is_file()
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "completed"
    assert manifest["written"] == 5
    assert manifest["safety"]["control_commands_sent"] == 0


def test_interrupted_run_is_marked_and_keeps_rows(tmp_path):
    import threading

    request_path = tmp_path / "audit.jsonl"
    write_request_file(request_path)
    request = GripperRequestAuditSource([request_path])
    run_dir = create_run_dir(tmp_path / "runs", "interrupted")
    log = RecorderLog(run_dir / "recorder.log")
    write_gripper_events(run_dir, request)
    writer = JsonlWriter(run_dir / "samples.jsonl", log=log)
    config = RecorderConfig(
        output_root=tmp_path / "runs",
        duration_s=2.0,
        rate_hz=10.0,
        run_id="interrupted",
        thresholds=FrozenThresholds.frozen(sample_rate_hz=10.0, duration_s=2.0),
        source_id="piper_can:can_fake",
    )
    recorder = Recorder(
        config=config,
        source=FakeSource(),
        request_source=request,
        run_dir=run_dir,
        log=log,
        writer=writer,
    )
    writer.start()
    timer = threading.Timer(0.25, recorder.stop)
    timer.start()
    result = recorder.run()
    timer.cancel()
    log.close()
    assert result["status"] == "interrupted"
    assert result["final"]["written"] >= 1
    assert (run_dir / "samples.jsonl").is_file()
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "interrupted"
    assert manifest["complete"] is False


def test_validator_partial_pass_on_clean_run(tmp_path):
    run_dir = _write_synthetic_run(tmp_path, n=20)
    summary = validation.validate_run(run_dir, unit_tests="20 passed")
    assert summary["verdict"] == "PARTIAL_PASS"
    assert summary["run"]["records"] == 20
    assert summary["run"]["record_rate"] == 1.0
    assert summary["run"]["integrity_ok"] is True
    assert summary["fields"][0]["verdict"] == "PASS"
    assert summary["fields"][2]["verdict"] == "BLOCKED"
    assert summary["request"]["verified_snapshot"] is True
    assert (run_dir / "summary.md").is_file()


def test_validator_detects_tampered_samples(tmp_path):
    run_dir = _write_synthetic_run(tmp_path, n=20)
    with open(run_dir / "samples.jsonl", "a", encoding="utf-8") as handle:
        handle.write("{}\n")
    summary = validation.validate_run(run_dir)
    assert summary["verdict"] == "FAIL"
    assert summary["run"]["integrity_ok"] is False


def test_validator_detects_nan_token(tmp_path):
    run_dir = _write_synthetic_run(tmp_path, n=10)
    with open(run_dir / "samples.jsonl", "a", encoding="utf-8") as handle:
        handle.write('{"x": NaN}\n')
    summary = validation.validate_run(run_dir)
    assert summary["verdict"] == "FAIL"
    assert summary["run"]["json_errors"] == 1


def _write_synthetic_run(tmp_path: Path, *, n: int) -> Path:
    rate = 10.0
    thresholds = FrozenThresholds.frozen(sample_rate_hz=rate, duration_s=n / rate)
    run_dir = tmp_path / f"run-{n}"
    run_dir.mkdir()
    request_path = run_dir / "audit.jsonl"
    write_request_file(request_path)
    request = GripperRequestAuditSource([request_path])
    samples = []
    start = 1_000_000_000
    for index in range(n):
        now = start + index * 100_000_000
        sample = build_sample(
            run_id=run_dir.name,
            sample_index=index,
            now_ns=now,
            sample_start_ns=now - 100_000,
            sample_end_ns=now,
            snapshot=make_snapshot(
                now,
                joints=make_joints(now - 1_000_000),
                pose=make_pose(now - 1_000_000),
                gripper=make_gripper(now - 1_000_000),
            ),
            request_source=request,
            thresholds=thresholds,
            source_id="piper_can:can_fake",
        )
        samples.append(strict_dumps(sample) + "\n")
    samples_path = run_dir / "samples.jsonl"
    samples_path.write_text("".join(samples), encoding="utf-8")
    write_gripper_events(run_dir, request)
    (run_dir / "recorder.log").write_text("synthetic test\n", encoding="utf-8")
    metadata = {
        "schema_version": "1.0.0",
        "run_id": run_dir.name,
        "mode": "synthetic-test",
        "synthetic": True,
        "run": {"duration_s": n / rate, "rate_hz": rate, "planned_ticks": n},
        "thresholds": thresholds.to_dict(),
        "safety_audit": {
            "control_commands_sent": 0,
            "device_configuration_changed": 0,
            "production_service_restarted": 0,
        },
    }
    (run_dir / "metadata.json").write_text(strict_dumps(metadata) + "\n", encoding="utf-8")

    def digest(path: Path) -> dict[str, object]:
        payload = path.read_bytes()
        return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}

    manifest = {
        "schema_version": "1.0.0",
        "run_id": run_dir.name,
        "status": "completed",
        "complete": True,
        "planned_ticks": n,
        "written": n,
        "missed_ticks": 0,
        "queue_overflows": 0,
        "writer_error": None,
        "files": {
            "samples": digest(samples_path),
            "metadata": digest(run_dir / "metadata.json"),
            "recorder_log": digest(run_dir / "recorder.log"),
            "gripper_events": digest(run_dir / "gripper_events.jsonl"),
        },
        "safety": {
            "control_commands_sent": 0,
            "device_configuration_changed": 0,
            "production_service_restarted": 0,
        },
    }
    (run_dir / "manifest.json").write_text(strict_dumps(manifest) + "\n", encoding="utf-8")
    return run_dir
