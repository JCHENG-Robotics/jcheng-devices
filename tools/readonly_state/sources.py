"""Read-only source adapters for the state recorder.

Only passive reads live here.  The CAN adapter reuses the already audited
``PiperReadOnlyBus`` from ``jcheng_vendor.piper_readonly`` (receive-only
SocketCAN) and adds decoding for the vendor end-pose and AGX-gripper frames.
There is deliberately no send method, no SDK connect and no device
configuration in this module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import socket
import struct
import sys
import select
import threading
import time
from typing import Any, Iterable, Mapping

# Vendor feedback IDs not decoded by the reusable driver.
CAN_ID_POSE_XY = 0x2A2
CAN_ID_POSE_ZRX = 0x2A3
CAN_ID_POSE_RYRZ = 0x2A4
CAN_ID_GRIPPER = 0x2A8
POSE_IDS = (CAN_ID_POSE_XY, CAN_ID_POSE_ZRX, CAN_ID_POSE_RYRZ)

_POSE_POSITION_UNIT_M = 1e-6  # 0.001 mm
_POSE_ROTATION_UNIT_DEG = 1e-3  # 0.001 deg

_GRIPPER_WIDTH_UNIT_M = 1e-6  # um
_GRIPPER_ANGLE_UNIT_DEG = 1e-3  # mdeg
_GRIPPER_FORCE_UNIT_N = 1e-3  # mN

# Linux raises SO_TIMESTAMP (29) and returns SCM_TIMESTAMP (29).  Some Python
# builds omit the constants, so keep the documented Linux values as fallbacks.
_SO_TIMESTAMP = getattr(socket, "SO_TIMESTAMP", 29)
_SCM_TIMESTAMP = getattr(socket, "SCM_TIMESTAMP", 29)


def _kernel_timestamp_ns(ancdata: Iterable[tuple[int, int, bytes]]) -> int | None:
    """Return the SO_TIMESTAMP value as epoch nanoseconds (64-bit timeval)."""
    for level, kind, data in ancdata:
        if level == socket.SOL_SOCKET and kind == _SCM_TIMESTAMP and len(data) >= 16:
            seconds, micros = struct.unpack("ll", data[:16])
            return int(seconds) * 1_000_000_000 + int(micros) * 1_000
    return None


class SourceError(RuntimeError):
    """A source could not be opened or is no longer readable."""


# ---------------------------------------------------------------------------
# reusable audited driver
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PiperDriver:
    module: Any
    path: Path
    sha256: str


def load_piper_readonly(path: str | Path) -> PiperDriver:
    """Load ``piper_readonly.py`` as a standalone module.

    The package ``__init__`` imports control-plane modules that need ROS, so the
    audited file is loaded directly.  Loading it has no device side effects: it
    only defines dataclasses and a receive-only SocketCAN helper.
    """
    file_path = Path(path).expanduser().resolve()
    if not file_path.is_file():
        raise SourceError(f"piper_readonly.py not found: {file_path}")
    digest = hashlib.sha256(file_path.read_bytes()).hexdigest()
    spec = importlib.util.spec_from_file_location(
        "jcheng_audited_piper_readonly", file_path
    )
    if spec is None or spec.loader is None:
        raise SourceError(f"cannot load module from {file_path}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves the defining module through sys.modules.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for name in (
        "PiperReadOnlyBus",
        "PiperChannelState",
        "CAN_ID_STATUS",
        "CAN_ID_JOINT_12",
        "CAN_ID_JOINT_34",
        "CAN_ID_JOINT_56",
        "JOINT_NAMES",
    ):
        if not hasattr(module, name):
            raise SourceError(f"{file_path} does not expose {name}")
    return PiperDriver(module=module, path=file_path, sha256=digest)


# ---------------------------------------------------------------------------
# decoded values
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PoseRead:
    x_m: float
    y_m: float
    z_m: float
    rx_deg: float
    ry_deg: float
    rz_deg: float
    raw_xy: tuple[int, int]
    raw_zrx: tuple[int, int]
    raw_ryrz: tuple[int, int]
    stamps_ns: Mapping[int, int]

    @property
    def received_ns(self) -> int:
        return min(self.stamps_ns.values())


@dataclass(frozen=True)
class GripperRead:
    mode: str
    mode_byte: int
    position_m: float | None
    angle_deg: float | None
    raw_value: int
    effort_n: float
    raw_effort: int
    status_code: int
    stamp_ns: int


@dataclass(frozen=True)
class JointRead:
    names: tuple[str, ...]
    positions_rad: tuple[float, ...]
    positions_mdeg: tuple[int, ...]
    stamps_ns: Mapping[str, int]

    @property
    def received_ns(self) -> int:
        return min(self.stamps_ns.values())


@dataclass
class SourceSnapshot:
    """One consistent read of the local receive cache."""

    joints: JointRead | None
    joints_reason: str | None
    status: Any | None
    status_stamp_ns: int | None
    pose: PoseRead | None
    pose_reason: str | None
    gripper: GripperRead | None
    gripper_reason: str | None
    field_counters: dict[str, int]
    field_intervals_ms: dict[str, float | None]
    health: dict[str, Any]
    read_error_codes: list[str]


def _signed_int32(payload: bytes, start: int) -> int:
    return int.from_bytes(payload[start : start + 4], "big", signed=True)


def decode_pose_component(can_id: int, data: bytes) -> tuple[int, int]:
    if can_id not in POSE_IDS:
        raise ValueError(f"0x{can_id:03X} is not a pose frame")
    if len(data) != 8:
        raise ValueError(f"0x{can_id:03X}: expected 8 bytes, got {len(data)}")
    return _signed_int32(data, 0), _signed_int32(data, 4)


def decode_gripper_feedback(data: bytes) -> GripperRead:
    """Decode 0x2A8 using the vendor message definition.

    Byte 7 selects width (0x00, µm) or angle (0x01, mdeg); bytes 4-5 are force
    in mN; byte 6 is the driver status bitfield.
    """
    if len(data) != 8:
        raise ValueError(f"0x2A8: expected 8 bytes, got {len(data)}")
    raw_value = _signed_int32(data, 0)
    raw_effort = int.from_bytes(data[4:6], "big", signed=True)
    status_code = data[6]
    mode_byte = data[7]
    if mode_byte == 0x01:
        mode = "angle"
        position_m = None
        angle_deg = raw_value * _GRIPPER_ANGLE_UNIT_DEG
    else:
        mode = "width"
        position_m = raw_value * _GRIPPER_WIDTH_UNIT_M
        angle_deg = None
    return GripperRead(
        mode=mode,
        mode_byte=mode_byte,
        position_m=position_m,
        angle_deg=angle_deg,
        raw_value=raw_value,
        effort_n=raw_effort * _GRIPPER_FORCE_UNIT_N,
        raw_effort=raw_effort,
        status_code=status_code,
        stamp_ns=0,
    )


def gripper_status_bits(status_code: int) -> dict[str, bool]:
    return {
        "voltage_too_low": bool(status_code & (1 << 0)),
        "motor_overheating": bool(status_code & (1 << 1)),
        "driver_overcurrent": bool(status_code & (1 << 2)),
        "driver_overheating": bool(status_code & (1 << 3)),
        "sensor_status": bool(status_code & (1 << 4)),
        "driver_error_status": bool(status_code & (1 << 5)),
        "driver_enable_status": bool(status_code & (1 << 6)),
        "homing_status": bool(status_code & (1 << 7)),
    }


# ---------------------------------------------------------------------------
# CAN source
# ---------------------------------------------------------------------------


class PiperCanSource:
    """Passive PiPER feedback source on one SocketCAN interface.

    The class exposes ``snapshot()``, ``health()`` and ``close()`` only.  It
    never opens a control path and never calls a vendor SDK.
    """

    def __init__(
        self,
        interface: str,
        *,
        piper_readonly_path: str | Path,
        source_id: str | None = None,
        receive_timeout_s: float = 0.2,
    ) -> None:
        if not interface.startswith("can"):
            raise ValueError("interface must start with 'can'")
        self.interface = interface
        self.source_id = source_id or f"piper_can:{interface}"
        self.driver = load_piper_readonly(piper_readonly_path)
        self._receive_timeout_s = float(receive_timeout_s)
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._bus: Any | None = None
        self._state: Any | None = None
        self._socket: Any | None = None
        self._kernel_timestamps = False
        self._frame_struct = struct.Struct("=IB3x8s")
        self._eff_flag = 0x80000000
        self._rtr_flag = 0x40000000
        self._sff_mask = 0x000007FF

        self._frames_by_id: dict[int, int] = {}
        self._unknown_frames = 0
        self._bad_frames = 0
        self._rx_errors = 0
        self._last_error: str | None = None
        self._last_frame_ns: int | None = None

        self._pose_components: dict[int, tuple[int, int, int]] = {}
        self._gripper: GripperRead | None = None
        self._gripper_stamp_ns: int | None = None

        self._counters = {"joints": 0, "status": 0, "pose": 0, "gripper": 0}
        self._last_update_ns: dict[str, int] = {}
        self._last_rx_wall_ns: dict[str, int] = {}
        self._last_interval_by_key: dict[str, float] = {}
        self._field_keys = {
            "joints": ("0x2A5", "0x2A6", "0x2A7"),
            "status": ("0x2A1",),
            "pose": ("0x2A2", "0x2A3", "0x2A4"),
            "gripper": ("0x2A8",),
        }

    # -- lifecycle ---------------------------------------------------------

    def open(self) -> None:
        module = self.driver.module
        self._frame_struct = getattr(module, "_CAN_FRAME", self._frame_struct)
        self._eff_flag = getattr(module, "_CAN_EFF_FLAG", self._eff_flag)
        self._rtr_flag = getattr(module, "_CAN_RTR_FLAG", self._rtr_flag)
        self._sff_mask = getattr(module, "_CAN_SFF_MASK", self._sff_mask)
        self._bus = module.PiperReadOnlyBus(self.interface)
        self._state = module.PiperChannelState()
        self._socket = getattr(self._bus, "_socket", None)
        if self._socket is not None:
            try:
                # Same receive-only socket; only asks the kernel to attach its
                # RX timestamp.  No frame is transmitted by this option.
                self._socket.setsockopt(socket.SOL_SOCKET, _SO_TIMESTAMP, 1)
                self._kernel_timestamps = True
            except OSError as exc:
                self._last_error = f"SO_TIMESTAMP unavailable: {exc}"
        self._thread = threading.Thread(
            target=self._rx_loop, name=f"readonly-rx-{self.interface}", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        bus = self._bus
        self._bus = None
        if bus is not None:
            try:
                bus.close()
            except OSError:
                pass
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    def __enter__(self) -> "PiperCanSource":
        self.open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- receive path ------------------------------------------------------

    def _rx_loop(self) -> None:
        if self._bus is None:
            return
        while not self._stop.is_set():
            try:
                frames = self._receive_frames()
            except (OSError, ValueError) as exc:
                if self._stop.is_set():
                    return
                with self._lock:
                    self._rx_errors += 1
                    self._last_error = f"{type(exc).__name__}: {exc}"
                self._stop.wait(0.05)
                continue
            for can_id, data, rx_wall_ns in frames:
                self._ingest(can_id, data, time.monotonic_ns(), rx_wall_ns)

    def _receive_frames(self) -> list[tuple[int, bytes, int | None]]:
        """Drain pending frames, with kernel RX timestamps when available."""
        socket_obj = self._socket
        if socket_obj is None or not self._kernel_timestamps:
            bus = self._bus
            if bus is None:
                return []
            return [
                (can_id, data, None)
                for can_id, data in bus.receive(timeout=self._receive_timeout_s)
            ]
        ready, _, _ = select.select(
            [socket_obj], [], [], self._receive_timeout_s
        )
        frames: list[tuple[int, bytes, int | None]] = []
        if not ready:
            return frames
        while True:
            try:
                raw, ancdata, _flags, _addr = socket_obj.recvmsg(72, 1024)
            except BlockingIOError:
                break
            if len(raw) < self._frame_struct.size:
                break
            word, dlc, data = self._frame_struct.unpack(raw)
            if word & (self._eff_flag | self._rtr_flag):
                continue
            can_id = word & self._sff_mask
            frames.append((can_id, data[:dlc], _kernel_timestamp_ns(ancdata)))
        return frames

    def _ingest(
        self,
        can_id: int,
        data: bytes,
        now_ns: int,
        rx_wall_ns: int | None = None,
    ) -> None:
        state = self._state
        if state is None:
            return
        try:
            decoded = state.apply(can_id, data, now=now_ns / 1e9)
        except (ValueError, struct.error) as exc:
            with self._lock:
                self._bad_frames += 1
                self._last_error = f"0x{can_id:03X}: {exc}"
            return

        with self._lock:
            self._frames_by_id[can_id] = self._frames_by_id.get(can_id, 0) + 1
            self._last_frame_ns = now_ns
            if can_id in (
                self.driver.module.CAN_ID_JOINT_12,
                self.driver.module.CAN_ID_JOINT_34,
                self.driver.module.CAN_ID_JOINT_56,
            ):
                self._mark_update("joints", now_ns, can_id, rx_wall_ns)
            elif can_id == self.driver.module.CAN_ID_STATUS:
                self._mark_update("status", now_ns, can_id, rx_wall_ns)
            elif can_id == CAN_ID_GRIPPER:
                try:
                    self._gripper = decode_gripper_feedback(data)
                except ValueError as exc:
                    self._bad_frames += 1
                    self._last_error = f"0x2A8: {exc}"
                    return
                self._gripper_stamp_ns = now_ns
                self._mark_update("gripper", now_ns, can_id, rx_wall_ns)
            elif can_id in POSE_IDS:
                try:
                    first, second = decode_pose_component(can_id, data)
                except ValueError as exc:
                    self._bad_frames += 1
                    self._last_error = f"0x{can_id:03X}: {exc}"
                    return
                self._pose_components[can_id] = (first, second, now_ns)
                self._mark_update("pose", now_ns, can_id, rx_wall_ns)
            elif decoded is False:
                self._unknown_frames += 1

    def _mark_update(
        self, field: str, now_ns: int, can_id: int, rx_wall_ns: int | None
    ) -> None:
        key = f"0x{can_id:03X}"
        if rx_wall_ns is not None:
            previous_wall = self._last_rx_wall_ns.get(key)
            if previous_wall is not None and rx_wall_ns >= previous_wall:
                self._last_interval_by_key[key] = (
                    rx_wall_ns - previous_wall
                ) / 1e6
            self._last_rx_wall_ns[key] = rx_wall_ns
        else:
            previous = self._last_update_ns.get(key)
            if previous is not None and now_ns >= previous:
                self._last_interval_by_key[key] = (now_ns - previous) / 1e6
        self._last_update_ns[key] = now_ns
        self._counters[field] = self._counters.get(field, 0) + 1

    # -- read path ---------------------------------------------------------

    def snapshot(self) -> SourceSnapshot:
        with self._lock:
            state_snapshot = self._state.snapshot() if self._state is not None else None
            joints = None
            joints_reason = None
            joint_names = tuple(self.driver.module.JOINT_NAMES)
            if (
                state_snapshot is None
                or len(state_snapshot.joints_deg) != len(joint_names)
                or set(state_snapshot.joint_seen_at) != set(joint_names)
            ):
                joints_reason = "JOINT_FEEDBACK_INCOMPLETE"
            else:
                names = tuple(self.driver.module.JOINT_NAMES)
                positions_mdeg = tuple(
                    int(round(state_snapshot.joints_deg[name] * 1000.0))
                    for name in names
                )
                positions_rad = tuple(
                    state_snapshot.joints_rad[name] for name in names
                )
                joints = JointRead(
                    names=names,
                    positions_rad=positions_rad,
                    positions_mdeg=positions_mdeg,
                    stamps_ns={
                        name: int(state_snapshot.joint_seen_at[name] * 1e9)
                        for name in names
                    },
                )

            status = None if state_snapshot is None else state_snapshot.status
            status_stamp_ns = (
                None
                if state_snapshot is None or state_snapshot.status_at is None
                else int(state_snapshot.status_at * 1e9)
            )

            pose = None
            pose_reason = None
            if set(self._pose_components) != set(POSE_IDS):
                pose_reason = "POSE_FEEDBACK_INCOMPLETE"
            else:
                xy = self._pose_components[CAN_ID_POSE_XY]
                zrx = self._pose_components[CAN_ID_POSE_ZRX]
                ryrz = self._pose_components[CAN_ID_POSE_RYRZ]
                pose = PoseRead(
                    x_m=xy[0] * _POSE_POSITION_UNIT_M,
                    y_m=xy[1] * _POSE_POSITION_UNIT_M,
                    z_m=zrx[0] * _POSE_POSITION_UNIT_M,
                    rx_deg=zrx[1] * _POSE_ROTATION_UNIT_DEG,
                    ry_deg=ryrz[0] * _POSE_ROTATION_UNIT_DEG,
                    rz_deg=ryrz[1] * _POSE_ROTATION_UNIT_DEG,
                    raw_xy=(xy[0], xy[1]),
                    raw_zrx=(zrx[0], zrx[1]),
                    raw_ryrz=(ryrz[0], ryrz[1]),
                    stamps_ns={
                        CAN_ID_POSE_XY: xy[2],
                        CAN_ID_POSE_ZRX: zrx[2],
                        CAN_ID_POSE_RYRZ: ryrz[2],
                    },
                )

            gripper = self._gripper
            gripper_reason = None if gripper is not None else "GRIPPER_FEEDBACK_MISSING"
            if gripper is not None and self._gripper_stamp_ns is not None:
                gripper = GripperRead(
                    mode=gripper.mode,
                    mode_byte=gripper.mode_byte,
                    position_m=gripper.position_m,
                    angle_deg=gripper.angle_deg,
                    raw_value=gripper.raw_value,
                    effort_n=gripper.effort_n,
                    raw_effort=gripper.raw_effort,
                    status_code=gripper.status_code,
                    stamp_ns=self._gripper_stamp_ns,
                )

            health = {
                "interface": self.interface,
                "opened": self._bus is not None,
                "rx_thread_alive": bool(self._thread and self._thread.is_alive()),
                "kernel_rx_timestamps": self._kernel_timestamps,
                "frames_by_id": {
                    f"0x{can_id:03X}": count
                    for can_id, count in sorted(self._frames_by_id.items())
                },
                "unknown_frames": self._unknown_frames,
                "bad_frames": self._bad_frames,
                "rx_errors": self._rx_errors,
                "last_error": self._last_error,
                "last_frame_monotonic_ns": self._last_frame_ns,
                "driver_path": str(self.driver.path),
                "driver_sha256": self.driver.sha256,
            }
            codes: list[str] = []
            if self._rx_errors:
                codes.append("RX_THREAD_ERROR")
            if self._bad_frames:
                codes.append("BAD_FRAME")
            intervals = {
                field: (
                    max(
                        (
                            self._last_interval_by_key[key]
                            for key in keys
                            if key in self._last_interval_by_key
                        ),
                        default=None,
                    )
                )
                for field, keys in self._field_keys.items()
            }
            return SourceSnapshot(
                joints=joints,
                joints_reason=joints_reason,
                status=status,
                status_stamp_ns=status_stamp_ns,
                pose=pose,
                pose_reason=pose_reason,
                gripper=gripper,
                gripper_reason=gripper_reason,
                field_counters=dict(self._counters),
                field_intervals_ms=intervals,
                health=health,
                read_error_codes=codes,
            )

    def health(self) -> dict[str, Any]:
        return self.snapshot().health


# ---------------------------------------------------------------------------
# existing command-audit events (gripper request)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GripperRequestEvent:
    event: Mapping[str, Any]
    path: Path
    sha256: str
    line_no: int
    created_at_ns: int
    received_monotonic_ns: int
    event_age_s: float


def _parse_iso_utc(value: str) -> int:
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError("event time has no timezone")
    return int(parsed.astimezone(timezone.utc).timestamp() * 1e9)


class GripperRequestAuditSource:
    """Read the newest existing GRIPPER request from gateway audit JSONL.

    This is a file read, not a live subscription.  The event may be old; the
    recorder marks it ``held_event`` and reports its age.  No request is sent.
    """

    def __init__(self, paths: Iterable[str | Path]) -> None:
        self.paths = [Path(path).expanduser() for path in paths]
        self.available = False
        self.reason: str | None = None
        self.events_seen = 0
        self.files_seen = 0
        self._event: GripperRequestEvent | None = None
        self._load()

    def _load(self) -> None:
        latest: GripperRequestEvent | None = None
        existing = [path for path in self.paths if path.is_file()]
        self.files_seen = len(existing)
        if not existing:
            self.reason = "REQUEST_SOURCE_UNAVAILABLE"
            return
        self.available = True
        for path in existing:
            try:
                payload = path.read_bytes()
            except OSError:
                continue
            digest = hashlib.sha256(payload).hexdigest()
            text = payload.decode("utf-8", errors="replace")
            for line_no, line in enumerate(text.splitlines(), start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                request = event.get("request")
                if not isinstance(request, dict):
                    continue
                if request.get("kind") != "GRIPPER":
                    continue
                created = event.get("created_at")
                if not isinstance(created, str):
                    continue
                try:
                    created_ns = _parse_iso_utc(created)
                except ValueError:
                    continue
                self.events_seen += 1
                received_ns = time.monotonic_ns()
                candidate = GripperRequestEvent(
                    event=event,
                    path=path,
                    sha256=digest,
                    line_no=line_no,
                    created_at_ns=created_ns,
                    received_monotonic_ns=received_ns,
                    event_age_s=max(0.0, (time.time_ns() - created_ns) / 1e9),
                )
                if latest is None or candidate.created_at_ns > latest.created_at_ns:
                    latest = candidate
        if latest is None:
            self.reason = "NO_REQUEST_OBSERVED"
            return
        self._event = latest

    @property
    def event(self) -> GripperRequestEvent | None:
        return self._event

    def describe(self) -> dict[str, Any]:
        if self._event is None:
            return {
                "available": self.available,
                "reason": self.reason,
                "files_seen": self.files_seen,
                "gripper_events_seen": self.events_seen,
            }
        return {
            "available": True,
            "reason": None,
            "files_seen": self.files_seen,
            "gripper_events_seen": self.events_seen,
            "path": str(self._event.path),
            "sha256": self._event.sha256,
            "line_no": self._event.line_no,
            "created_at": self._event.event.get("created_at"),
            "event_age_s": round(self._event.event_age_s, 3),
        }


# ---------------------------------------------------------------------------
# unavailable sources
# ---------------------------------------------------------------------------


def sdk_tcp_unavailable(reason: str = "SDK_TCP_UNAVAILABLE") -> dict[str, Any]:
    return {
        "reason": reason,
        "evidence": (
            "The vendor CAN feedback reports the flange/J6 end pose only. "
            "pyAgxArm.get_tcp_pose() adds a process-local tcp_offset with no CAN "
            "readback, and no SDK process is running on the cell."
        ),
        "source_files": [
            "pyAgxArm/protocols/can_protocol/drivers/core/arm_driver_abstract.py:325-408",
            "agx_arm_ros/src/agx_arm_ctrl/agx_arm_ctrl/agx_arm_ctrl_single_node.py:635-657",
        ],
    }


def derived_tcp_unavailable(reason: str = "TCP_OFFSET_NOT_VERIFIED") -> dict[str, Any]:
    return {
        "reason": reason,
        "evidence": (
            "The per-cell flange-to-fingertip offset is supplied by the caller and "
            "is not stored in a running read-only source; no TCP value is derived."
        ),
    }
