"""Offline acceptance validator for one recorder run.

This module never opens a device.  It re-parses the JSONL, events, metadata and
manifest, recomputes the frozen metrics, checks integrity hashes and writes
``summary.json`` / ``summary.md`` into the run directory.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import math
from collections import Counter
from pathlib import Path
import statistics
from typing import Any, Iterable, Mapping

from .schema import (
    PERIODIC_FIELDS,
    REQUIRED_FIELDS,
    STATUS_FRESH,
    STATUS_HELD_EVENT,
    parse_strict_json,
    strict_dumps,
)

HARD_FIELDS = ("joint_angles", "flange_pose", "gripper_feedback")
ALL_FIELDS = (
    "joint_angles",
    "flange_pose",
    "sdk_tcp",
    "gripper_request",
    "gripper_feedback",
)
EXPECTED_JOINT_NAMES = (
    "joint1",
    "joint2",
    "joint3",
    "joint4",
    "joint5",
    "joint6",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _quantile(values: Iterable[float], fraction: float) -> float | None:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return None
    index = int(round(fraction * (len(ordered) - 1)))
    return ordered[max(0, min(index, len(ordered) - 1))]


def _round(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(float(value), digits)


@dataclass
class FieldStats:
    name: str
    source: str = ""
    records: int = 0
    values: int = 0
    fresh: int = 0
    stale: int = 0
    unavailable: int = 0
    statuses: dict[str, int] = field(default_factory=dict)
    ages_ms: list[float] = field(default_factory=list)
    update_counts: list[int] = field(default_factory=list)
    intervals_ms: list[float] = field(default_factory=list)
    error_codes: dict[str, int] = field(default_factory=dict)
    reasons: dict[str, int] = field(default_factory=dict)
    invalid_values: int = 0

    def add(self, env: Mapping[str, Any]) -> None:
        self.records += 1
        if not self.source:
            self.source = str(env.get("source_id") or "")
        status = str(env.get("status"))
        self.statuses[status] = self.statuses.get(status, 0) + 1
        value = env.get("value")
        if value is not None:
            self.values += 1
        if status == STATUS_FRESH:
            self.fresh += 1
        elif status == "stale":
            self.stale += 1
        elif status == "unavailable":
            self.unavailable += 1
        reason = env.get("reason")
        if reason:
            self.reasons[str(reason)] = self.reasons.get(str(reason), 0) + 1
        age = env.get("age_ms")
        if isinstance(age, (int, float)) and math.isfinite(float(age)):
            self.ages_ms.append(float(age))
        raw = env.get("raw")
        if isinstance(raw, Mapping):
            count = raw.get("update_count")
            if isinstance(count, int):
                self.update_counts.append(count)
            interval = raw.get("last_interval_ms")
            if isinstance(interval, (int, float)) and math.isfinite(float(interval)):
                self.intervals_ms.append(float(interval))
        codes = env.get("error_codes")
        if isinstance(codes, list):
            for code in codes:
                self.error_codes[str(code)] = self.error_codes.get(str(code), 0) + 1

    def metrics(self, records: int) -> dict[str, Any]:
        coverage = self.values / records if records else 0.0
        fresh_coverage = self.fresh / records if records else 0.0
        update_delta = (
            self.update_counts[-1] - self.update_counts[0]
            if len(self.update_counts) >= 2
            else 0
        )
        return {
            "source": self.source,
            "records": self.records,
            "value_coverage": _round(coverage, 4),
            "fresh_coverage": _round(fresh_coverage, 4),
            "fresh": self.fresh,
            "stale": self.stale,
            "unavailable": self.unavailable,
            "statuses": dict(sorted(self.statuses.items())),
            "reasons": dict(sorted(self.reasons.items())),
            "error_codes": dict(sorted(self.error_codes.items())),
            "age_ms_p50": _round(_quantile(self.ages_ms, 0.50)),
            "age_ms_p95": _round(_quantile(self.ages_ms, 0.95)),
            "age_ms_max": _round(max(self.ages_ms) if self.ages_ms else None),
            "source_frames_observed": update_delta,
            "source_frame_interval_ms_p50": _round(
                _quantile(self.intervals_ms, 0.50)
            ),
            "source_frame_interval_ms_p95": _round(
                _quantile(self.intervals_ms, 0.95)
            ),
            "source_frame_interval_ms_max": _round(
                max(self.intervals_ms) if self.intervals_ms else None
            ),
        }


@dataclass
class RunData:
    run_dir: Path
    metadata: dict[str, Any]
    manifest: dict[str, Any]
    samples: list[dict[str, Any]]
    events: list[dict[str, Any]]
    samples_path: Path
    samples_sha256: str
    json_errors: list[str]
    duplicate_indices: list[int]


def load_run(run_dir: str | Path) -> RunData:
    directory = Path(run_dir).expanduser().resolve()
    metadata_path = directory / "metadata.json"
    manifest_path = directory / "manifest.json"
    events_path = directory / "gripper_events.jsonl"
    if not metadata_path.is_file():
        raise FileNotFoundError(metadata_path)
    if not manifest_path.is_file():
        raise FileNotFoundError(manifest_path)
    metadata = parse_strict_json(metadata_path.read_text(encoding="utf-8"))
    manifest = parse_strict_json(manifest_path.read_text(encoding="utf-8"))
    samples_path = directory / "samples.jsonl"
    if not samples_path.is_file():
        samples_path = directory / "samples.jsonl.partial"
    if not samples_path.is_file():
        raise FileNotFoundError(directory / "samples.jsonl")
    samples: list[dict[str, Any]] = []
    json_errors: list[str] = []
    for line_no, line in enumerate(
        samples_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            payload = parse_strict_json(line)
        except (ValueError, TypeError) as exc:
            json_errors.append(f"line {line_no}: {exc}")
            continue
        if not isinstance(payload, dict):
            json_errors.append(f"line {line_no}: not an object")
            continue
        samples.append(payload)
    events: list[dict[str, Any]] = []
    if events_path.is_file():
        for line in events_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                events.append(parse_strict_json(line))
            except (ValueError, TypeError):
                continue
    indices = [int(sample.get("sample_index", -1)) for sample in samples]
    counts = Counter(indices)
    duplicates = sorted(index for index, count in counts.items() if count > 1)
    return RunData(
        run_dir=directory,
        metadata=metadata,
        manifest=manifest,
        samples=samples,
        events=events,
        samples_path=samples_path,
        samples_sha256=_sha256(samples_path),
        json_errors=json_errors,
        duplicate_indices=duplicates,
    )


def validate_run(
    run_dir: str | Path, *, unit_tests: str | None = None
) -> dict[str, Any]:
    data = load_run(run_dir)
    records = len(data.samples)
    thresholds = data.metadata.get("thresholds", {})
    rate_hz = float(thresholds.get("sample_rate_hz", 0.0) or 0.0)
    planned = int(thresholds.get("planned_ticks", 0) or 0)
    period_ms = 1000.0 / rate_hz if rate_hz else 0.0
    freshness_limit = float(thresholds.get("freshness_max_age_ms", 0.0) or 0.0)
    update_limit = float(
        thresholds.get("source_update_max_interval_ms", 0.0) or 0.0
    )
    skew_limit = float(thresholds.get("receive_skew_p95_ms", 0.0) or 0.0)
    quat_tol = float(thresholds.get("quaternion_norm_tolerance", 1e-3) or 1e-3)
    jitter_limit = period_ms * float(
        thresholds.get("jitter_p95_fraction_of_period", 0.5) or 0.5
    )
    gap_limit = period_ms * float(
        thresholds.get("max_sample_gap_periods", 5.0) or 5.0
    )
    min_record_rate = float(thresholds.get("min_record_rate", 0.98) or 0.98)
    min_coverage = float(thresholds.get("min_value_coverage", 0.99) or 0.99)
    min_fresh = float(thresholds.get("min_fresh_coverage", 0.99) or 0.99)

    stats = {name: FieldStats(name) for name in ALL_FIELDS}
    for sample in data.samples:
        for name in ALL_FIELDS:
            env = sample.get(name)
            if isinstance(env, Mapping):
                stats[name].add(env)
            else:
                stats[name].records += 1
                stats[name].unavailable += 1
                stats[name].reasons["MISSING_FIELD"] = (
                    stats[name].reasons.get("MISSING_FIELD", 0) + 1
                )

    timestamps: list[int] = []
    intervals: list[float] = []
    skews: list[float] = []
    quat_norm_errors: list[float] = []
    bad_quaternions: list[int] = []
    bad_joint_shapes: list[int] = []
    bad_frames: list[int] = []
    error_samples = 0
    for sample in data.samples:
        stamp = sample.get("host_monotonic_ns")
        if isinstance(stamp, int):
            timestamps.append(stamp)
        quality = sample.get("quality", {})
        if isinstance(quality, Mapping):
            skew = quality.get("receive_skew_ms")
            if isinstance(skew, (int, float)) and math.isfinite(float(skew)):
                skews.append(float(skew))
            codes = quality.get("read_error_codes")
            if isinstance(codes, list) and codes:
                error_samples += 1
        joints = sample.get("joint_angles", {})
        if isinstance(joints, Mapping):
            value = joints.get("value")
            if isinstance(value, Mapping):
                names = value.get("names")
                positions = value.get("positions")
                units = value.get("units")
                if (
                    not isinstance(names, list)
                    or tuple(names) != EXPECTED_JOINT_NAMES
                    or not isinstance(positions, list)
                    or len(positions) != len(EXPECTED_JOINT_NAMES)
                    or not isinstance(units, list)
                    or set(units) != {"rad"}
                    or any(
                        not isinstance(position, (int, float))
                        or not math.isfinite(float(position))
                        for position in positions
                    )
                ):
                    bad_joint_shapes.append(int(sample.get("sample_index", -1)))
        pose = sample.get("flange_pose", {})
        if isinstance(pose, Mapping):
            value = pose.get("value")
            if isinstance(value, Mapping):
                quat = value.get("orientation_xyzw")
                if (
                    not isinstance(quat, list)
                    or len(quat) != 4
                    or any(
                        not isinstance(component, (int, float))
                        or not math.isfinite(float(component))
                        for component in quat
                    )
                    or value.get("reference_frame") is None
                    or value.get("child_frame") is None
                ):
                    bad_quaternions.append(int(sample.get("sample_index", -1)))
                else:
                    norm = math.sqrt(sum(float(component) ** 2 for component in quat))
                    quat_norm_errors.append(abs(norm - 1.0))
                    if abs(norm - 1.0) > quat_tol:
                        bad_quaternions.append(
                            int(sample.get("sample_index", -1))
                        )
        # A fresh field whose value is None is a contract violation.
        for name in HARD_FIELDS:
            env = sample.get(name, {})
            if (
                isinstance(env, Mapping)
                and env.get("status") == STATUS_FRESH
                and env.get("value") is None
            ):
                bad_frames.append(int(sample.get("sample_index", -1)))
                break
    for first, second in zip(timestamps, timestamps[1:]):
        if second >= first:
            intervals.append((second - first) / 1e6)
    intervals_sorted = intervals
    jitter = [
        abs(value - period_ms) for value in intervals_sorted
    ] if periods_ok(period_ms) else []
    p95_jitter = _quantile(jitter, 0.95)
    max_gap = max(intervals_sorted) if intervals_sorted else None
    record_rate = records / planned if planned else 0.0
    end_to_end_coverage = records / planned if planned else 0.0

    # Request evidence and consistency.
    held_events = [
        event for event in data.events if event.get("kind") == "held_event_snapshot"
    ]
    request_status = stats["gripper_request"].statuses
    request_value_samples = stats["gripper_request"].values
    request_ok = False
    request_note = ""
    if request_value_samples and request_status.get(STATUS_HELD_EVENT):
        request_ok = True
        request_note = (
            "existing accepted request snapshot verified; live event capture is "
            "NOT_OBSERVED"
        )
        if not held_events:
            request_ok = False
            request_note = "sample references a held event but events file has none"
    elif request_value_samples == 0:
        codes = stats["gripper_request"].reasons
        if "NO_REQUEST_OBSERVED" in codes:
            request_note = "no request event observed; capability not exercised"
        else:
            request_note = "request source unavailable"

    # Integrity.
    integrity: dict[str, Any] = {"ok": True, "errors": []}
    manifest_files = data.manifest.get("files", {})
    for key, expected in manifest_files.items():
        if not isinstance(expected, Mapping):
            continue
        path = {
            "samples": data.samples_path,
            "metadata": data.run_dir / "metadata.json",
            "recorder_log": data.run_dir / "recorder.log",
            "gripper_events": data.run_dir / "gripper_events.jsonl",
        }.get(key)
        if path is None or not path.is_file():
            integrity["ok"] = False
            integrity["errors"].append(f"{key}: missing")
            continue
        actual_hash = _sha256(path)
        if expected.get("sha256") and actual_hash != expected.get("sha256"):
            integrity["ok"] = False
            integrity["errors"].append(f"{key}: sha256 mismatch")
        if expected.get("bytes") is not None and path.stat().st_size != expected.get(
            "bytes"
        ):
            integrity["ok"] = False
            integrity["errors"].append(f"{key}: byte size mismatch")
    if data.manifest.get("written") != records:
        integrity["ok"] = False
        integrity["errors"].append(
            f"manifest written {data.manifest.get('written')} != parsed {records}"
        )
    if integrity["ok"]:
        integrity["samples_sha256"] = data.samples_sha256

    # Hard failures.
    hard_failures: list[str] = []
    if data.json_errors:
        hard_failures.append(f"malformed JSON: {len(data.json_errors)}")
    if data.duplicate_indices:
        hard_failures.append(f"duplicate sample_index: {data.duplicate_indices}")
    if data.manifest.get("status") != "completed":
        hard_failures.append(f"manifest status={data.manifest.get('status')}")
    if record_rate < min_record_rate:
        hard_failures.append(
            f"record rate {record_rate:.3f} < {min_record_rate:.3f}"
        )
    if p95_jitter is not None and p95_jitter > jitter_limit:
        hard_failures.append(
            f"interval jitter p95 {p95_jitter:.3f} ms > {jitter_limit:.3f} ms"
        )
    if max_gap is not None and max_gap > gap_limit:
        hard_failures.append(f"max sample gap {max_gap:.3f} ms > {gap_limit:.3f} ms")
    for name in HARD_FIELDS:
        info = stats[name].metrics(records)
        if info["value_coverage"] < min_coverage:
            hard_failures.append(
                f"{name} value coverage {info['value_coverage']} < {min_coverage}"
            )
        if info["fresh_coverage"] < min_fresh:
            hard_failures.append(
                f"{name} fresh coverage {info['fresh_coverage']} < {min_fresh}"
            )
        if (
            update_limit
            and info["source_frame_interval_ms_max"] is not None
            and info["source_frame_interval_ms_max"] > update_limit
        ):
            hard_failures.append(
                f"{name} source frame max interval "
                f"{info['source_frame_interval_ms_max']} ms > {update_limit} ms"
            )
    if skews and _quantile(skews, 0.95) > skew_limit:
        hard_failures.append(
            f"receive skew p95 {_quantile(skews, 0.95)} ms > {skew_limit} ms"
        )
    if bad_quaternions:
        hard_failures.append(f"bad quaternions in {len(bad_quaternions)} samples")
    if bad_joint_shapes:
        hard_failures.append(f"bad joint shape in {len(bad_joint_shapes)} samples")
    if bad_frames:
        hard_failures.append(f"fresh field with null value in {len(bad_frames)} samples")
    if error_samples:
        hard_failures.append(f"read error codes in {error_samples} samples")
    if not integrity["ok"]:
        hard_failures.extend(integrity["errors"])
    if data.manifest.get("queue_overflows"):
        hard_failures.append("writer queue overflow")
    if data.manifest.get("writer_error"):
        hard_failures.append(f"writer error: {data.manifest.get('writer_error')}")
    safety = data.manifest.get("safety", {})
    if isinstance(safety, Mapping) and any(
        safety.get(key) for key in ("control_commands_sent", "device_configuration_changed")
    ):
        hard_failures.append("safety counters are non-zero")

    sdk_tcp_info = stats["sdk_tcp"].metrics(records)
    sdk_tcp_available = sdk_tcp_info["value_coverage"] > 0.0

    if records == 0:
        verdict = "BLOCKED"
        verdict_reason = "no sample rows"
    elif hard_failures:
        verdict = "FAIL"
        verdict_reason = "; ".join(hard_failures)
    elif not sdk_tcp_available or not request_ok:
        verdict = "PARTIAL_PASS"
        reasons = []
        if not sdk_tcp_available:
            reasons.append("SDK_TCP_UNAVAILABLE")
        if not request_ok:
            reasons.append("GRIPPER_REQUEST_NOT_VERIFIED")
        verdict_reason = "; ".join(reasons)
    else:
        verdict = "FULL_PASS"
        verdict_reason = "all six targets and stability thresholds pass"

    field_rows: list[dict[str, Any]] = []
    for name in ALL_FIELDS:
        info = stats[name].metrics(records)
        if name == "sdk_tcp":
            field_verdict = "BLOCKED" if not sdk_tcp_available else "PASS"
            note = "no native SDK TCP field; see source inventory"
            freshness_text = "N/A"
        elif name == "gripper_request":
            field_verdict = (
                "PASS_SNAPSHOT"
                if request_ok
                else ("NOT_OBSERVED" if request_value_samples == 0 else "FAIL")
            )
            note = request_note
            freshness_text = "N/A (event source)"
        else:
            ok = (
                info["value_coverage"] >= min_coverage
                and info["fresh_coverage"] >= min_fresh
            )
            field_verdict = "PASS" if ok else "FAIL"
            note = (
                "measured feedback"
                if name != "flange_pose"
                else "vendor end pose = J6/flange; no TCP claim"
            )
            freshness_text = (
                f"p95 {info['age_ms_p95']} ms / max {info['age_ms_max']} ms"
            )
        field_rows.append(
            {
                "field": name,
                "source": info["source"],
                "value_coverage": info["value_coverage"],
                "freshness": freshness_text,
                "source_frames_observed": info["source_frames_observed"],
                "source_frame_interval_ms_p50": info["source_frame_interval_ms_p50"],
                "source_frame_interval_ms_p95": info["source_frame_interval_ms_p95"],
                "source_frame_interval_ms_max": info["source_frame_interval_ms_max"],
                "verdict": field_verdict,
                "note": note,
                "reasons": info["reasons"],
            }
        )

    summary = {
        "schema_version": "1.0.0",
        "run_id": data.metadata.get("run_id"),
        "run_dir": str(data.run_dir),
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "hard_failures": hard_failures,
        "run": {
            "status": data.manifest.get("status"),
            "records": records,
            "planned_ticks": planned,
            "record_rate": _round(record_rate, 4),
            "end_to_end_coverage": _round(end_to_end_coverage, 4),
            "requested_rate_hz": rate_hz,
            "actual_rate_hz": _round(
                records / ((timestamps[-1] - timestamps[0]) / 1e9)
                if len(timestamps) >= 2
                else None,
                3,
            ),
            "duration_s": data.metadata.get("run", {}).get("duration_s"),
            "missed_ticks": data.manifest.get("missed_ticks"),
            "sample_interval_ms_p50": _round(_quantile(intervals, 0.50)),
            "sample_interval_ms_p95": _round(_quantile(intervals, 0.95)),
            "sample_interval_ms_max": _round(max_gap),
            "jitter_ms_p95": _round(p95_jitter),
            "jitter_limit_ms": _round(jitter_limit),
            "max_gap_limit_ms": _round(gap_limit),
            "receive_skew_ms_p95": _round(_quantile(skews, 0.95)),
            "receive_skew_limit_ms": _round(skew_limit),
            "quaternion_norm_max_error": _round(
                max(quat_norm_errors) if quat_norm_errors else None, 6
            ),
            "quaternion_norm_tolerance": quat_tol,
            "json_errors": len(data.json_errors),
            "duplicate_sample_index": data.duplicate_indices,
            "read_error_samples": error_samples,
            "writer_errors": data.manifest.get("writer_error"),
            "queue_overflows": data.manifest.get("queue_overflows"),
            "samples_sha256": data.samples_sha256,
            "integrity_ok": integrity["ok"],
            "integrity_errors": integrity["errors"],
        },
        "thresholds": thresholds,
        "fields": field_rows,
        "request": {
            "verified_snapshot": request_ok,
            "note": request_note,
            "events_in_file": len(held_events),
            "status_counts": dict(sorted(request_status.items())),
        },
        "safety": {
            "manifest": safety,
            "metadata": data.metadata.get("safety_audit", {}),
        },
        "tests": unit_tests,
    }
    write_summary(data.run_dir, summary)
    return summary


def periods_ok(period_ms: float) -> bool:
    return period_ms > 0.0


def write_summary(run_dir: Path, summary: Mapping[str, Any]) -> None:
    (run_dir / "summary.json").write_text(
        strict_dumps(summary) + "\n", encoding="utf-8"
    )
    (run_dir / "summary.md").write_text(render_markdown(summary), encoding="utf-8")


def render_markdown(summary: Mapping[str, Any]) -> str:
    run = summary["run"]
    lines = [
        f"# Read-only state recorder — {summary.get('run_id')}",
        "",
        f"**Verdict: {summary['verdict']}** — {summary['verdict_reason']}",
        "",
        "## Run summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Manifest status | {run.get('status')} |",
        f"| Records / planned ticks | {run.get('records')} / {run.get('planned_ticks')} |",
        f"| Record rate | {run.get('record_rate')} |",
        f"| End-to-end coverage | {run.get('end_to_end_coverage')} |",
        f"| Requested / actual rate | {run.get('requested_rate_hz')} Hz / {run.get('actual_rate_hz')} Hz |",
        f"| Sample interval p50 / p95 / max | {run.get('sample_interval_ms_p50')} / {run.get('sample_interval_ms_p95')} / {run.get('sample_interval_ms_max')} ms |",
        f"| Jitter p95 / limit | {run.get('jitter_ms_p95')} / {run.get('jitter_limit_ms')} ms |",
        f"| Max-gap limit | {run.get('max_gap_limit_ms')} ms |",
        f"| Missed ticks | {run.get('missed_ticks')} |",
        f"| Receive skew p95 / limit | {run.get('receive_skew_ms_p95')} / {run.get('receive_skew_limit_ms')} ms |",
        f"| Quaternion norm max error / tolerance | {run.get('quaternion_norm_max_error')} / {run.get('quaternion_norm_tolerance')} |",
        f"| Writer errors / queue overflows | {run.get('writer_errors')} / {run.get('queue_overflows')} |",
        f"| Samples SHA-256 | `{run.get('samples_sha256')}` |",
        "",
        "## Field acceptance",
        "",
        "| Field | Source | Value coverage | Source frames observed | Source interval p50 / p95 / max (ms) | Freshness | Verdict | Note |",
        "|---|---|---:|---:|---|---|---|---|",
    ]
    for row in summary["fields"]:
        lines.append(
            "| {field} | {source} | {value_coverage} | {source_frames_observed} | "
            "{source_frame_interval_ms_p50} / {source_frame_interval_ms_p95} / "
            "{source_frame_interval_ms_max} | {freshness} | {verdict} | {note} |".format(
                **row
            )
        )
    lines += [
        "",
        "## Request evidence",
        "",
        f"- Verified snapshot: **{summary['request']['verified_snapshot']}**",
        f"- Note: {summary['request']['note']}",
        f"- Events in file: {summary['request']['events_in_file']}",
        f"- Sample status counts: {summary['request']['status_counts']}",
        "",
        "## Integrity and safety",
        "",
        f"- Integrity OK: **{run.get('integrity_ok')}**",
        f"- Integrity errors: {run.get('integrity_errors')}",
        f"- Manifest safety: {summary['safety']['manifest']}",
        f"- Metadata safety audit: {summary['safety']['metadata']}",
        "",
    ]
    if summary.get("tests"):
        lines += ["## Unit tests", "", str(summary["tests"]), ""]
    if summary.get("hard_failures"):
        lines += ["## Hard failures", ""]
        lines += [f"- {item}" for item in summary["hard_failures"]]
        lines += [""]
    lines += [
        "## Scope",
        "",
        "This report validates the read-only observation and recording chain. "
        "It does not validate motion, trajectory tracking, calibration, "
        "geometric accuracy, physical time synchronisation or long-term "
        "reliability. Static values are expected; source freshness is judged "
        "by frame receipt, not by value change.",
        "",
    ]
    return "\n".join(lines)
