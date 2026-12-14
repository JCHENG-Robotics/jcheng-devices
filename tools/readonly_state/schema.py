"""Data contract for the read-only robot state recorder.

The envelope and the normalised values follow
``docs/readonly_state_source_inventory.md`` and the task contract.  Nothing in
this module touches hardware: it only builds, sanitises and serialises plain
Python values.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import time
from typing import Any, Iterable, Mapping

SCHEMA_VERSION = "1.0.0"

STATUS_FRESH = "fresh"
STATUS_STALE = "stale"
STATUS_HELD_EVENT = "held_event"
STATUS_UNKNOWN = "unknown"
STATUS_UNAVAILABLE = "unavailable"
STATUS_ERROR = "error"
STATUS_INVALID = "invalid"

PERIODIC_FIELDS = ("joint_angles", "flange_pose", "sdk_tcp", "gripper_feedback")
REQUIRED_FIELDS = (
    "joint_angles",
    "flange_pose",
    "sdk_tcp",
    "gripper_request",
    "gripper_feedback",
)

# Field names that are useful evidence but outside the six required targets.
EXTRA_FIELDS = ("derived_tcp", "arm_status")


def utc_now_ns() -> int:
    return time.time_ns()


def monotonic_ns() -> int:
    return time.monotonic_ns()


def utc_ns_to_iso(value_ns: int) -> str:
    """Render an epoch-nanosecond value as an ISO-8601 UTC string."""
    seconds, nanos = divmod(int(value_ns), 1_000_000_000)
    base = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds))
    return f"{base}.{nanos:09d}+00:00"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def sanitize(value: Any, codes: list[str] | None = None) -> Any:
    """Return a strict-JSON-safe copy; non-finite floats become None.

    ``codes`` receives one machine-readable code per replaced value.  The
    caller must not silently turn a non-finite reading into zero.
    """
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        if codes is not None:
            codes.append("NON_FINITE_VALUE")
        return None
    if isinstance(value, Mapping):
        return {str(key): sanitize(item, codes) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(item, codes) for item in value]
    return value


def quat_multiply(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    lx, ly, lz, lw = left
    rx, ry, rz, rw = right
    return (
        lw * rx + lx * rw + ly * rz - lz * ry,
        lw * ry - lx * rz + ly * rw + lz * rx,
        lw * rz + lx * ry - ly * rx + lz * rw,
        lw * rw - lx * rx - ly * ry - lz * rz,
    )


def euler_xyz_rad_to_quat_xyzw(
    rx: float, ry: float, rz: float
) -> tuple[float, float, float, float]:
    """Convert vendor Euler XYZ angles to a normalised ``xyzw`` quaternion.

    ``xyz`` is the convention used by the official ROS node
    (``R.from_euler("xyz", ...)``): extrinsic rotations about X, then Y, then Z,
    i.e. ``R = Rz(rz) @ Ry(ry) @ Rx(rx)``.
    """
    half_x, half_y, half_z = rx / 2.0, ry / 2.0, rz / 2.0
    qx = (math.sin(half_x), 0.0, 0.0, math.cos(half_x))
    qy = (0.0, math.sin(half_y), 0.0, math.cos(half_y))
    qz = (0.0, 0.0, math.sin(half_z), math.cos(half_z))
    q = quat_multiply(qz, quat_multiply(qy, qx))
    norm = math.sqrt(sum(component * component for component in q))
    if norm == 0.0 or not math.isfinite(norm):
        raise ValueError("cannot normalise a zero or non-finite quaternion")
    return tuple(component / norm for component in q)  # type: ignore[return-value]


def euler_deg_to_quat_xyzw(
    rx_deg: float, ry_deg: float, rz_deg: float
) -> tuple[float, float, float, float]:
    return euler_xyz_rad_to_quat_xyzw(
        math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    )


def make_envelope(
    *,
    value: Any,
    raw: Any,
    source_id: str,
    source_kind: str,
    status: str,
    reason: str | None = None,
    source_timestamp: Mapping[str, Any] | None = None,
    source_sequence: int | None = None,
    received_monotonic_ns: int | None = None,
    age_ms: float | None = None,
    error_codes: Iterable[str] = (),
) -> dict[str, Any]:
    codes = list(error_codes)
    clean_value = sanitize(value, codes)
    clean_raw = sanitize(raw, codes)
    return {
        "value": clean_value,
        "raw": clean_raw,
        "source_id": source_id,
        "source_kind": source_kind,
        "source_timestamp": (
            None if source_timestamp is None else sanitize(dict(source_timestamp), codes)
        ),
        "source_sequence": source_sequence,
        "received_monotonic_ns": received_monotonic_ns,
        "age_ms": age_ms,
        "status": status,
        "reason": reason,
        "error_codes": sorted(set(codes)),
    }


def unavailable(
    *,
    source_id: str,
    source_kind: str,
    reason: str,
    raw: Any = None,
    source_timestamp: Mapping[str, Any] | None = None,
    received_monotonic_ns: int | None = None,
    error_codes: Iterable[str] = (),
) -> dict[str, Any]:
    return make_envelope(
        value=None,
        raw={} if raw is None else raw,
        source_id=source_id,
        source_kind=source_kind,
        status=STATUS_UNAVAILABLE,
        reason=reason,
        source_timestamp=source_timestamp,
        received_monotonic_ns=received_monotonic_ns,
        age_ms=None,
        error_codes=error_codes,
    )


def strict_dumps(payload: Any) -> str:
    """Serialise one JSON object; reject NaN/Infinity instead of writing them."""
    return json.dumps(
        payload,
        allow_nan=False,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def parse_strict_json(line: str) -> Any:
    """Parse JSON and reject the non-standard NaN/Infinity constants."""

    def _reject(token: str) -> Any:
        raise ValueError(f"non-standard JSON constant: {token}")

    return json.loads(line, parse_constant=_reject)


@dataclass(frozen=True)
class FrozenThresholds:
    sample_rate_hz: float
    planned_ticks: int
    source_period_ms: float
    freshness_max_age_ms: float
    source_update_max_interval_ms: float
    receive_skew_p95_ms: float
    quaternion_norm_tolerance: float
    jitter_p95_fraction_of_period: float
    max_sample_gap_periods: float
    min_record_rate: float
    min_value_coverage: float
    min_fresh_coverage: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_rate_hz": self.sample_rate_hz,
            "planned_ticks": self.planned_ticks,
            "source_period_ms": self.source_period_ms,
            "freshness_max_age_ms": self.freshness_max_age_ms,
            "source_update_max_interval_ms": self.source_update_max_interval_ms,
            "receive_skew_p95_ms": self.receive_skew_p95_ms,
            "quaternion_norm_tolerance": self.quaternion_norm_tolerance,
            "jitter_p95_fraction_of_period": self.jitter_p95_fraction_of_period,
            "max_sample_gap_periods": self.max_sample_gap_periods,
            "min_record_rate": self.min_record_rate,
            "min_value_coverage": self.min_value_coverage,
            "min_fresh_coverage": self.min_fresh_coverage,
        }

    @classmethod
    def frozen(
        cls,
        *,
        sample_rate_hz: float,
        duration_s: float,
        source_period_ms: float = 5.0,
        source_update_max_interval_ms: float | None = None,
    ) -> "FrozenThresholds":
        planned = int(round(float(duration_s) * float(sample_rate_hz)))
        if planned <= 0:
            raise ValueError("duration and rate must produce at least one tick")
        period_ms = 1000.0 / float(sample_rate_hz)
        freshness = max(3.0 * float(source_period_ms), 2.0 * period_ms)
        update_max = (
            5.0 * float(source_period_ms)
            if source_update_max_interval_ms is None
            else float(source_update_max_interval_ms)
        )
        return cls(
            sample_rate_hz=float(sample_rate_hz),
            planned_ticks=planned,
            source_period_ms=float(source_period_ms),
            freshness_max_age_ms=freshness,
            source_update_max_interval_ms=update_max,
            receive_skew_p95_ms=2.0 * period_ms,
            quaternion_norm_tolerance=1e-3,
            jitter_p95_fraction_of_period=0.5,
            max_sample_gap_periods=5.0,
            min_record_rate=0.98,
            min_value_coverage=0.99,
            min_fresh_coverage=0.99,
        )
