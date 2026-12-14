"""Sampling, bounded queuing and durable JSONL writing.

The recorder is an independent low-rate process.  It reads a thread-safe cache
filled by the source's RX thread, assembles one strict-JSON row per tick and
hands it to a bounded writer queue.  Disk I/O never runs on the RECEIVE path.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import platform
import queue
import signal
import socket
import sys
import threading
import time
from typing import Any, Callable, Mapping

from .schema import (
    FrozenThresholds,
    PERIODIC_FIELDS,
    SCHEMA_VERSION,
    STATUS_FRESH,
    STATUS_HELD_EVENT,
    STATUS_INVALID,
    STATUS_STALE,
    STATUS_UNAVAILABLE,
    euler_deg_to_quat_xyzw,
    make_envelope,
    monotonic_ns,
    strict_dumps,
    unavailable,
    utc_now_ns,
    utc_ns_to_iso,
)
from .sources import (
    GripperRequestAuditSource,
    PiperCanSource,
    SourceSnapshot,
    derived_tcp_unavailable,
    gripper_status_bits,
    sdk_tcp_unavailable,
)

RECORDER_VERSION = "1.0.0"
DEFAULT_QUEUE_SIZE = 512


class DuplicateRunError(RuntimeError):
    """The requested output directory already exists."""


def _atomic_write_json(path: Path, payload: Mapping[str, Any]) -> int:
    text = strict_dumps(payload) + "\n"
    temp = path.with_name(path.name + ".tmp")
    data = text.encode("utf-8")
    with open(temp, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)
    return len(data)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_size(path: Path) -> int:
    return path.stat().st_size


def create_run_dir(output_root: str | Path, run_id: str | None = None) -> Path:
    root = Path(output_root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    if run_id is None:
        now = datetime.now(timezone.utc)
        run_id = now.strftime("%Y%m%dT%H%M%S.%fZ")
    candidate = root / run_id
    for suffix in range(0, 1000):
        name = candidate if suffix == 0 else candidate.with_name(f"{candidate.name}-{suffix:02d}")
        try:
            name.mkdir(parents=False, exist_ok=False)
            return name
        except FileExistsError:
            continue
    raise DuplicateRunError(f"could not allocate a unique run directory under {root}")


class RecorderLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._handle = open(path, "a", encoding="utf-8", newline="\n")

    def write(self, message: str) -> None:
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._handle.write(f"{stamp} {message}\n")
            self._handle.flush()

    def close(self) -> None:
        with self._lock:
            self._handle.flush()
            os.fsync(self._handle.fileno())
            self._handle.close()


class JsonlWriter:
    """Bounded queue + one writer thread; never silently drops a row."""

    def __init__(
        self,
        path: Path,
        *,
        log: RecorderLog,
        max_queue: int = DEFAULT_QUEUE_SIZE,
        flush_interval_s: float = 1.0,
        fsync_interval_s: float = 5.0,
    ) -> None:
        self.path = path
        self.partial_path = path.with_name(path.name + ".partial")
        self._log = log
        self._queue: queue.Queue[str | None] = queue.Queue(maxsize=max_queue)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._error: str | None = None
        self._overflow = 0
        self._written = 0
        self._flush_interval_s = float(flush_interval_s)
        self._fsync_interval_s = float(fsync_interval_s)
        self._handle: Any | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="readonly-writer", daemon=True
        )
        self._thread.start()

    def put(self, line: str) -> bool:
        if self._stop.is_set() or self._error is not None:
            return False
        try:
            self._queue.put_nowait(line)
            return True
        except queue.Full:
            with self._lock:
                self._overflow += 1
            self._log.write("writer queue full; recording stops instead of dropping rows")
            self._stop.set()
            return False

    def _run(self) -> None:
        last_flush = time.monotonic()
        last_fsync = time.monotonic()
        try:
            self._handle = open(
                self.partial_path, "a", encoding="utf-8", newline="\n"
            )
            while True:
                try:
                    line = self._queue.get(timeout=0.2)
                except queue.Empty:
                    line = ""
                if line is None:
                    break
                if line:
                    self._handle.write(line)
                    with self._lock:
                        self._written += 1
                now = time.monotonic()
                if now - last_flush >= self._flush_interval_s:
                    self._handle.flush()
                    last_flush = now
                if now - last_fsync >= self._fsync_interval_s:
                    os.fsync(self._handle.fileno())
                    last_fsync = now
                if line is None:
                    break
            self._handle.flush()
            os.fsync(self._handle.fileno())
        except OSError as exc:
            self._error = f"{type(exc).__name__}: {exc}"
            self._stop.set()
            self._log.write(f"writer error: {self._error}")
        finally:
            if self._handle is not None:
                try:
                    self._handle.close()
                except OSError:
                    pass

    def close(self, *, finalize: bool) -> dict[str, Any]:
        self._stop.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        thread = self._thread
        if thread is not None:
            thread.join(timeout=10.0)
        if self._handle is not None and not self._handle.closed:
            try:
                self._handle.flush()
                os.fsync(self._handle.fileno())
            except OSError:
                pass
            try:
                self._handle.close()
            except OSError:
                pass
        if finalize and self.partial_path.exists() and self._error is None:
            os.replace(self.partial_path, self.path)
        target = self.path if self.path.exists() else self.partial_path
        writable = target.is_file()
        return {
            "path": str(target),
            "records": self._written,
            "bytes": file_size(target) if writable else 0,
            "sha256": sha256_file(target) if writable else None,
            "queue_overflows": self._overflow,
            "writer_error": self._error,
            "finalized": bool(finalize and target == self.path),
        }

    @property
    def error(self) -> str | None:
        return self._error

    @property
    def overflow(self) -> int:
        return self._overflow


@dataclass
class RecorderConfig:
    output_root: Path
    duration_s: float
    rate_hz: float
    run_id: str | None
    thresholds: FrozenThresholds
    mode: str = "live-readonly"
    code_revision: str | None = None
    worktree_dirty: bool | None = None
    source_id: str = "piper_can"
    max_consecutive_read_errors: int = 50


def _age_ms(now_ns: int, received_ns: int | None) -> float | None:
    if received_ns is None:
        return None
    return max(0.0, (now_ns - received_ns) / 1e6)


def _periodic_status(
    *, age_ms: float | None, fresh_limit_ms: float, has_value: bool
) -> tuple[str, str | None]:
    if not has_value or age_ms is None:
        return STATUS_UNAVAILABLE, "NO_VALUE"
    if age_ms <= fresh_limit_ms:
        return STATUS_FRESH, None
    return STATUS_STALE, "SOURCE_STALE"


def build_sample(
    *,
    run_id: str,
    sample_index: int,
    now_ns: int,
    sample_start_ns: int,
    sample_end_ns: int,
    snapshot: SourceSnapshot,
    request_source: GripperRequestAuditSource,
    thresholds: FrozenThresholds,
    source_id: str,
) -> dict[str, Any]:
    """Assemble one row.  Missing values stay null with an explicit reason."""
    fresh_limit = thresholds.freshness_max_age_ms
    read_codes = list(snapshot.read_error_codes)

    # joint angles -----------------------------------------------------
    if snapshot.joints is None:
        joint_env = unavailable(
            source_id=f"{source_id}:0x2A5-0x2A7",
            source_kind="measured_feedback",
            reason=snapshot.joints_reason or "JOINT_FEEDBACK_INCOMPLETE",
            raw={
                "update_count": snapshot.field_counters.get("joints"),
                "last_interval_ms": snapshot.field_intervals_ms.get("joints"),
            },
            error_codes=read_codes,
        )
    else:
        joints = snapshot.joints
        age = _age_ms(sample_end_ns, joints.received_ns)
        status, reason = _periodic_status(
            age_ms=age, fresh_limit_ms=fresh_limit, has_value=True
        )
        joint_env = make_envelope(
            value={
                "names": list(joints.names),
                "positions": list(joints.positions_rad),
                "units": ["rad"] * len(joints.names),
                "joint_types": ["revolute"] * len(joints.names),
            },
            raw={
                "source": "0x2A5/0x2A6/0x2A7",
                "positions_mdeg": list(joints.positions_mdeg),
                "vendor_zero": "vendor controller zero (not URDF zero)",
                "frame": "vendor controller",
                "component_received_monotonic_ns": {
                    name: value for name, value in joints.stamps_ns.items()
                },
                "update_count": snapshot.field_counters.get("joints"),
                "last_interval_ms": snapshot.field_intervals_ms.get("joints"),
            },
            source_id=f"{source_id}:0x2A5-0x2A7",
            source_kind="measured_feedback",
            status=status,
            reason=reason,
            received_monotonic_ns=joints.received_ns,
            age_ms=age,
            error_codes=read_codes,
        )

    # flange pose ------------------------------------------------------
    if snapshot.pose is None:
        pose_env = unavailable(
            source_id=f"{source_id}:0x2A2-0x2A4",
            source_kind="sdk_reported",
            reason=snapshot.pose_reason or "POSE_FEEDBACK_INCOMPLETE",
            raw={
                "update_count": snapshot.field_counters.get("pose"),
                "last_interval_ms": snapshot.field_intervals_ms.get("pose"),
            },
            error_codes=read_codes,
        )
    else:
        pose = snapshot.pose
        age = _age_ms(sample_end_ns, pose.received_ns)
        status, reason = _periodic_status(
            age_ms=age, fresh_limit_ms=fresh_limit, has_value=True
        )
        try:
            quat = euler_deg_to_quat_xyzw(pose.rx_deg, pose.ry_deg, pose.rz_deg)
            pose_error: list[str] = []
        except ValueError:
            quat = None
            pose_error = ["QUATERNION_CONVERSION_FAILED"]
            status = STATUS_INVALID
            reason = "QUATERNION_CONVERSION_FAILED"
            read_codes.extend(pose_error)
        pose_env = make_envelope(
            value={
                "position_m": [pose.x_m, pose.y_m, pose.z_m],
                "orientation_xyzw": list(quat) if quat is not None else None,
                "euler_deg_xyz": [pose.rx_deg, pose.ry_deg, pose.rz_deg],
                "reference_frame": "base",
                "child_frame": "flange_J6",
                "orientation_source": "vendor_euler_xyz_0.001deg",
            },
            raw={
                "source": "0x2A2/0x2A3/0x2A4",
                "raw_xy": list(pose.raw_xy),
                "raw_zrx": list(pose.raw_zrx),
                "raw_ryrz": list(pose.raw_ryrz),
                "raw_units": {
                    "x_y_z": "0.001 mm",
                    "rx_ry_rz": "0.001 deg",
                },
                "component_received_monotonic_ns": {
                    f"0x{can_id:03X}": value
                    for can_id, value in pose.stamps_ns.items()
                },
                "update_count": snapshot.field_counters.get("pose"),
                "last_interval_ms": snapshot.field_intervals_ms.get("pose"),
            },
            source_id=f"{source_id}:0x2A2-0x2A4",
            source_kind="sdk_reported",
            status=status,
            reason=reason,
            received_monotonic_ns=pose.received_ns,
            age_ms=age,
            error_codes=read_codes + pose_error,
        )

    # SDK TCP and optional derived TCP ---------------------------------
    sdk_env = unavailable(
        source_id=f"{source_id}:sdk_tcp",
        source_kind="sdk_reported",
        reason="SDK_TCP_UNAVAILABLE",
        raw=sdk_tcp_unavailable(),
        error_codes=read_codes,
    )
    derived_env = unavailable(
        source_id=f"{source_id}:derived_tcp",
        source_kind="derived_fk",
        reason="TCP_OFFSET_NOT_VERIFIED",
        raw=derived_tcp_unavailable(),
        error_codes=read_codes,
    )

    # gripper feedback -------------------------------------------------
    if snapshot.gripper is None:
        gripper_env = unavailable(
            source_id=f"{source_id}:0x2A8",
            source_kind="measured_feedback",
            reason=snapshot.gripper_reason or "GRIPPER_FEEDBACK_MISSING",
            raw={
                "update_count": snapshot.field_counters.get("gripper"),
                "last_interval_ms": snapshot.field_intervals_ms.get("gripper"),
            },
            error_codes=read_codes,
        )
    else:
        gripper = snapshot.gripper
        age = _age_ms(sample_end_ns, gripper.stamp_ns)
        status, reason = _periodic_status(
            age_ms=age, fresh_limit_ms=fresh_limit, has_value=True
        )
        gripper_env = make_envelope(
            value={
                "mode": gripper.mode,
                "measured_position": gripper.position_m,
                "position_unit": "m" if gripper.mode == "width" else None,
                "measured_angle_deg": gripper.angle_deg,
                "measured_effort": gripper.effort_n,
                "effort_unit": "N",
                "device_status": {
                    "raw": gripper.status_code,
                    **gripper_status_bits(gripper.status_code),
                },
            },
            raw={
                "source": "0x2A8",
                "raw_value": gripper.raw_value,
                "raw_value_unit": "um" if gripper.mode == "width" else "mdeg",
                "raw_effort": gripper.raw_effort,
                "raw_effort_unit": "mN",
                "status_code": gripper.status_code,
                "mode_byte": gripper.mode_byte,
                "mode_byte_semantics": "0x00=width, 0x01=angle",
                "update_count": snapshot.field_counters.get("gripper"),
                "last_interval_ms": snapshot.field_intervals_ms.get("gripper"),
            },
            source_id=f"{source_id}:0x2A8",
            source_kind="measured_feedback",
            status=status,
            reason=reason,
            received_monotonic_ns=gripper.stamp_ns,
            age_ms=age,
            error_codes=read_codes,
        )

    # arm status (extra evidence, not one of the six targets) ----------
    if snapshot.status is None:
        status_env = unavailable(
            source_id=f"{source_id}:0x2A1",
            source_kind="measured_feedback",
            reason="ARM_STATUS_MISSING",
            raw={},
            error_codes=read_codes,
        )
    else:
        status_obj = snapshot.status
        age = _age_ms(sample_end_ns, snapshot.status_stamp_ns)
        status_value, status_reason = _periodic_status(
            age_ms=age, fresh_limit_ms=fresh_limit, has_value=True
        )
        status_env = make_envelope(
            value={
                "ctrl_mode": status_obj.ctrl_mode,
                "arm_status": status_obj.arm_status,
                "arm_status_name": status_obj.arm_status_name,
                "mode_feed": status_obj.mode_feed,
                "teach_status": status_obj.teach_status,
                "motion_status": status_obj.motion_status,
                "trajectory_num": status_obj.trajectory_num,
                "err_code": status_obj.err_code,
                "joint_limit_bits": status_obj.joint_limit_bits,
                "joint_comm_bits": status_obj.joint_comm_bits,
            },
            raw={"source": "0x2A1"},
            source_id=f"{source_id}:0x2A1",
            source_kind="measured_feedback",
            status=status_value,
            reason=status_reason,
            received_monotonic_ns=snapshot.status_stamp_ns,
            age_ms=age,
            error_codes=read_codes,
        )

    # gripper request --------------------------------------------------
    request_env = build_request_envelope(
        request_source, source_id=f"{source_id}:gripper_request", error_codes=read_codes
    )

    # quality ----------------------------------------------------------
    periodic_receipts = []
    periodic_fresh = []
    if snapshot.joints is not None:
        periodic_receipts.append(snapshot.joints.received_ns)
        periodic_fresh.append(
            _age_ms(sample_end_ns, snapshot.joints.received_ns) <= fresh_limit
        )
    if snapshot.pose is not None:
        periodic_receipts.append(snapshot.pose.received_ns)
        periodic_fresh.append(
            _age_ms(sample_end_ns, snapshot.pose.received_ns) <= fresh_limit
        )
    if snapshot.gripper is not None:
        periodic_receipts.append(snapshot.gripper.stamp_ns)
        periodic_fresh.append(
            _age_ms(sample_end_ns, snapshot.gripper.stamp_ns) <= fresh_limit
        )
    receive_skew_ms = (
        (max(periodic_receipts) - min(periodic_receipts)) / 1e6
        if len(periodic_receipts) >= 2
        else None
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "sample_index": sample_index,
        "host_wall_time_utc_ns": utc_now_ns(),
        "host_monotonic_ns": now_ns,
        "sample_start_monotonic_ns": sample_start_ns,
        "sample_end_monotonic_ns": sample_end_ns,
        "joint_angles": joint_env,
        "flange_pose": pose_env,
        "sdk_tcp": sdk_env,
        "derived_tcp": derived_env,
        "gripper_request": request_env,
        "gripper_feedback": gripper_env,
        "arm_status": status_env,
        "quality": {
            "receive_skew_ms": receive_skew_ms,
            "source_time_skew_ms": None,
            "all_periodic_fields_fresh": bool(periodic_fresh)
            and all(periodic_fresh),
            "periodic_fields_available": [
                name
                for name, present in (
                    ("joint_angles", snapshot.joints is not None),
                    ("flange_pose", snapshot.pose is not None),
                    ("gripper_feedback", snapshot.gripper is not None),
                )
                if present
            ],
            "sdk_tcp_available": False,
            "read_error_codes": sorted(set(read_codes)),
        },
    }


def build_request_envelope(
    source: GripperRequestAuditSource,
    *,
    source_id: str,
    error_codes: list[str] | None = None,
) -> dict[str, Any]:
    event = source.event
    if event is None:
        return unavailable(
            source_id=source_id,
            source_kind="command_event",
            reason=source.reason or "NO_REQUEST_OBSERVED",
            raw=source.describe(),
            error_codes=error_codes or [],
        )
    request = event.event.get("request", {})
    gripper = request.get("gripper", {})
    result = event.event.get("result", {})
    normalized = {
        "request_id": request.get("idempotency_key")
        or event.event.get("evidence_id"),
        "requested_position": gripper.get("position_rad"),
        "unit": "m",
        "unit_basis": (
            "gateway key position_rad is converted as int(round(position*1e6)) "
            "to 0.001 mm stroke (piper_executor.py); piper_x profile travel "
            "0..0.0995 m"
        ),
        "request_semantics": "accepted_request",
        "kind": request.get("kind"),
        "duration_s": gripper.get("duration_s"),
        "max_velocity_rad_s": gripper.get("max_velocity_rad_s"),
        "holder": request.get("holder"),
        "lease_id": request.get("lease_id"),
        "result_outcome": result.get("outcome"),
        "bus_verified": result.get("bus_verified"),
    }
    raw = {
        "source_file": str(event.path),
        "source_sha256": event.sha256,
        "line_no": event.line_no,
        "event_created_at": event.event.get("created_at"),
        "event_age_s": round(event.event_age_s, 3),
        "raw_request_key": "gripper.position_rad",
        "raw_request_value": gripper.get("position_rad"),
        "evidence_id": event.event.get("evidence_id"),
        "operator": event.event.get("operator"),
    }
    return make_envelope(
        value=normalized,
        raw=raw,
        source_id=source_id,
        source_kind="command_event",
        status=STATUS_HELD_EVENT,
        reason=None,
        source_timestamp={
            "value": event.event.get("created_at"),
            "unit": "iso8601",
            "clock_domain": "utc",
        },
        source_sequence=None,
        received_monotonic_ns=event.received_monotonic_ns,
        age_ms=None,
        error_codes=error_codes or [],
    )


class Recorder:
    def __init__(
        self,
        *,
        config: RecorderConfig,
        source: PiperCanSource,
        request_source: GripperRequestAuditSource,
        run_dir: Path,
        log: RecorderLog,
        writer: JsonlWriter,
    ) -> None:
        self.config = config
        self.source = source
        self.request_source = request_source
        self.run_dir = run_dir
        self.log = log
        self.writer = writer
        self.run_id = run_dir.name
        self._stop = threading.Event()
        self._written = 0
        self._missed_ticks = 0
        self._consecutive_errors = 0
        self._failed = False
        self._interrupted = False
        self._start_monotonic_ns: int | None = None
        self._start_wall_ns: int | None = None
        self._sample_error: str | None = None

    def stop(self, *, interrupted: bool = True) -> None:
        self._interrupted = interrupted
        self._stop.set()

    @property
    def stop_event(self) -> threading.Event:
        return self._stop

    def _write_metadata(self, status: str, final: Mapping[str, Any] | None = None) -> None:
        driver = self.source.driver
        payload: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "recorder_version": RECORDER_VERSION,
            "run_id": self.run_id,
            "mode": self.config.mode,
            "synthetic": False,
            "host": {
                "hostname": socket.gethostname(),
                "platform": platform.platform(),
                "python": sys.version.split()[0],
                "pid": os.getpid(),
            },
            "timebase": {
                "wall": "UTC epoch nanoseconds",
                "monotonic": "CLOCK_MONOTONIC nanoseconds",
                "utc_offset": "+00:00",
            },
            "run": {
                "start_utc": utc_ns_to_iso(self._start_wall_ns or utc_now_ns()),
                "start_monotonic_ns": self._start_monotonic_ns,
                "duration_s": self.config.duration_s,
                "rate_hz": self.config.rate_hz,
                "planned_ticks": self.config.thresholds.planned_ticks,
                "output_dir": str(self.run_dir),
                "status": status,
            },
            "code": {
                "revision": self.config.code_revision,
                "worktree_dirty": self.config.worktree_dirty,
                "files": {
                    "tools/readonly_state/schema.py": sha256_file(
                        Path(__file__).with_name("schema.py")
                    ),
                    "tools/readonly_state/sources.py": sha256_file(
                        Path(__file__).with_name("sources.py")
                    ),
                    "tools/readonly_state/recorder.py": sha256_file(__file__),
                    "tools/readonly_state/validation.py": sha256_file(
                        Path(__file__).with_name("validation.py")
                    )
                    if Path(__file__).with_name("validation.py").exists()
                    else None,
                },
            },
            "sources": {
                "can": {
                    "interface": self.source.interface,
                    "source_id": self.source.source_id,
                    "driver_path": str(driver.path),
                    "driver_sha256": driver.sha256,
                    "access": "receive-only SocketCAN (no send path)",
                    "vendor_period_ms": 5.0,
                    "vendor_period_evidence": (
                        "5 s passive census: 999 frames per 0x2A1-0x2A7 ID "
                        "(~200 Hz); see docs/readonly_state_source_inventory.md"
                    ),
                },
                "gripper_request": self.request_source.describe(),
                "sdk_tcp": sdk_tcp_unavailable(),
                "derived_tcp": derived_tcp_unavailable(),
            },
            "source_contract": {
                "joint_angles": {
                    "can_ids": ["0x2A5", "0x2A6", "0x2A7"],
                    "source_kind": "measured_feedback",
                    "raw_unit": "0.001 deg",
                    "normalized_unit": "rad",
                    "frame": "vendor controller",
                },
                "flange_pose": {
                    "can_ids": ["0x2A2", "0x2A3", "0x2A4"],
                    "source_kind": "sdk_reported",
                    "raw_position_unit": "0.001 mm",
                    "raw_rotation_unit": "0.001 deg",
                    "euler_order": "XYZ",
                    "reference_frame": "base",
                    "child_frame": "flange_J6",
                },
                "sdk_tcp": {
                    "source_kind": "sdk_reported",
                    "status": "SDK_TCP_UNAVAILABLE",
                },
                "gripper_request": {
                    "source_kind": "command_event",
                    "observation": "held_event from existing gateway audit; no live stream",
                },
                "gripper_feedback": {
                    "can_id": "0x2A8",
                    "source_kind": "measured_feedback",
                    "mode_semantics": "byte7 0x00=width(um), 0x01=angle(mdeg)",
                    "force_unit": "mN",
                },
            },
            "thresholds": self.config.thresholds.to_dict(),
            "threshold_basis": {
                "freshness": "max(3 * source period, 2 * sample period)",
                "source_update_max_interval_ms": (
                    "5 * source period; revised once before Gate D only if "
                    "Gate C shows non-real-time Python scheduling makes it "
                    "unrealistic, with the Gate C evidence recorded"
                ),
                "quaternion_norm_tolerance": "frozen before the live run",
            },
            "safety_audit": {
                "document": "docs/readonly_state_source_inventory.md",
                "control_commands_sent": 0,
                "device_configuration_changed": 0,
                "production_service_restarted": 0,
                "sdk_connect_called": False,
                "bus_access": "receive-only SocketCAN",
                "exit_behaviour": "close local socket and files only",
            },
            "request_observation_policy": (
                "A held event is an existing accepted request, not execution "
                "or arrival proof. No request was sent to make this field pass."
            ),
        }
        if final is not None:
            payload["final"] = dict(final)
        _atomic_write_json(self.run_dir / "metadata.json", payload)

    def run(self) -> dict[str, Any]:
        thresholds = self.config.thresholds
        interval_ns = int(round(1e9 / self.config.rate_hz))
        self._start_monotonic_ns = monotonic_ns()
        self._start_wall_ns = utc_now_ns()
        self._write_metadata("running")
        self.log.write(
            f"run {self.run_id} start mode={self.config.mode} "
            f"rate={self.config.rate_hz} duration={self.config.duration_s}"
        )

        tick = 0
        next_deadline = self._start_monotonic_ns
        while tick < thresholds.planned_ticks and not self._stop.is_set():
            now = monotonic_ns()
            if now < next_deadline:
                self._stop.wait((next_deadline - now) / 1e9)
                if self._stop.is_set():
                    break
            late = monotonic_ns() - next_deadline
            if late > interval_ns:
                skipped = int(late // interval_ns)
                skipped = min(skipped, thresholds.planned_ticks - tick)
                tick += skipped
                next_deadline += skipped * interval_ns
                self._missed_ticks += skipped
                self.log.write(f"missed {skipped} tick(s); skipped overrun periods")
                if tick >= thresholds.planned_ticks:
                    break
            sample_start = monotonic_ns()
            try:
                snapshot = self.source.snapshot()
                sample = build_sample(
                    run_id=self.run_id,
                    sample_index=tick,
                    now_ns=monotonic_ns(),
                    sample_start_ns=sample_start,
                    sample_end_ns=monotonic_ns(),
                    snapshot=snapshot,
                    request_source=self.request_source,
                    thresholds=thresholds,
                    source_id=self.config.source_id,
                )
                self._consecutive_errors = 0
            except Exception as exc:  # noqa: BLE001 - recorded, then fail closed
                self._consecutive_errors += 1
                self._sample_error = f"{type(exc).__name__}: {exc}"
                self.log.write(f"sample {tick} read error: {self._sample_error}")
                if self._consecutive_errors >= self.config.max_consecutive_read_errors:
                    self._failed = True
                    self.log.write("too many consecutive read errors; stopping")
                    break
                tick += 1
                next_deadline += interval_ns
                continue
            if not self.writer.put(strict_dumps(sample) + "\n"):
                self._failed = True
                self.log.write("writer refused a row; stopping")
                break
            self._written += 1
            tick += 1
            next_deadline += interval_ns

        status = "completed"
        if self._failed or self.writer.error is not None or self.writer.overflow:
            status = "failed"
        elif self._interrupted:
            status = "interrupted"
        elif tick < thresholds.planned_ticks and self._stop.is_set():
            status = "interrupted"
        writer_stats = self.writer.close(finalize=(status != "failed"))
        final = {
            "status": status,
            "written": self._written,
            "planned_ticks": thresholds.planned_ticks,
            "missed_ticks": self._missed_ticks,
            "consecutive_error_limit": self.config.max_consecutive_read_errors,
            "sample_error": self._sample_error,
            "writer": writer_stats,
            "source_health": self.source.health(),
            "finish_utc": utc_ns_to_iso(utc_now_ns()),
        }
        self._write_metadata(status, final)
        self.log.write(f"run {self.run_id} end status={status} written={self._written}")
        files = {
            "samples": writer_stats,
            "metadata": {
                "bytes": file_size(self.run_dir / "metadata.json"),
                "sha256": sha256_file(self.run_dir / "metadata.json"),
            },
            "recorder_log": {
                "bytes": file_size(self.log.path),
                "sha256": sha256_file(self.log.path),
            },
            "gripper_events": {
                "bytes": file_size(self.run_dir / "gripper_events.jsonl"),
                "sha256": sha256_file(self.run_dir / "gripper_events.jsonl"),
            },
        }
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "run_id": self.run_id,
            "status": status,
            "complete": status == "completed",
            "created_utc": utc_ns_to_iso(self._start_wall_ns or utc_now_ns()),
            "finished_utc": final["finish_utc"],
            "planned_ticks": thresholds.planned_ticks,
            "written": self._written,
            "missed_ticks": self._missed_ticks,
            "queue_overflows": writer_stats["queue_overflows"],
            "writer_error": writer_stats["writer_error"],
            "files": files,
            "safety": {
                "control_commands_sent": 0,
                "device_configuration_changed": 0,
                "production_service_restarted": 0,
            },
        }
        _atomic_write_json(self.run_dir / "manifest.json", manifest)
        return {"status": status, "final": final, "manifest": manifest}


def write_gripper_events(run_dir: Path, source: GripperRequestAuditSource) -> None:
    """Persist the existing request event(s) as evidence; never generate one."""
    path = run_dir / "gripper_events.jsonl"
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        event = source.event
        if event is not None:
            handle.write(
                strict_dumps(
                    {
                        "kind": "held_event_snapshot",
                        "source_file": str(event.path),
                        "source_sha256": event.sha256,
                        "line_no": event.line_no,
                        "event": event.event,
                    }
                )
                + "\n"
            )
        else:
            handle.write(
                strict_dumps(
                    {
                        "kind": "no_event",
                        "reason": source.reason,
                        "files_seen": source.files_seen,
                        "gripper_events_seen": source.events_seen,
                    }
                )
                + "\n"
            )
        handle.flush()
        os.fsync(handle.fileno())


def install_signal_handlers(recorder: Recorder) -> Callable[[], None]:
    def _handler(signum: int, _frame: Any) -> None:
        recorder.log.write(f"signal {signum} received; stopping local recording only")
        recorder.stop(interrupted=True)

    previous: list[tuple[int, Any]] = []
    for signum in (signal.SIGINT, signal.SIGTERM):
        previous.append((signum, signal.getsignal(signum)))
        signal.signal(signum, _handler)

    def restore() -> None:
        for signum, handler in previous:
            signal.signal(signum, handler)

    return restore
