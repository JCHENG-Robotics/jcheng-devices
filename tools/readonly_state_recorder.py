#!/usr/bin/env python3
"""Read-only robot state recorder CLI.

Default invocation is safe: without ``--mode live-readonly`` it only prints
help.  ``--inspect-only`` reads local files and prints the source contract; it
does not open a CAN socket.  Live mode opens one receive-only SocketCAN socket
and never sends a robot or gripper command.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from readonly_state.recorder import (  # noqa: E402
    JsonlWriter,
    Recorder,
    RecorderConfig,
    RecorderLog,
    create_run_dir,
    install_signal_handlers,
    write_gripper_events,
)
from readonly_state.schema import FrozenThresholds  # noqa: E402
from readonly_state.sources import (  # noqa: E402
    GripperRequestAuditSource,
    PiperCanSource,
    SourceError,
    derived_tcp_unavailable,
    load_piper_readonly,
    sdk_tcp_unavailable,
)

EXIT_COMPLETED = 0
EXIT_CONFIG = 2
EXIT_RECORDING_FAILED = 3
EXIT_INTERRUPTED = 130


def _default_piper_readonly() -> str:
    env = os.environ.get("JCHENG_PIPER_READONLY", "")
    if env:
        return env
    sibling = (
        HERE.parent.parent
        / "jcheng-system"
        / "ros2_ws"
        / "src"
        / "jcheng_vendor"
        / "jcheng_vendor"
        / "piper_readonly.py"
    )
    return str(sibling)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Strictly read-only robot state recorder. Live mode requires an "
            "explicit --mode live-readonly; no control command option exists."
        )
    )
    parser.add_argument(
        "--mode",
        choices=("live-readonly",),
        default=None,
        help="live-readonly: record from an existing receive-only CAN source",
    )
    parser.add_argument(
        "--inspect-only",
        action="store_true",
        help="print the audited source contract; do not open a CAN socket",
    )
    parser.add_argument(
        "--can-interface",
        default="can_follower1",
        help="existing SocketCAN interface with vendor feedback (default: can_follower1)",
    )
    parser.add_argument(
        "--piper-readonly",
        default=_default_piper_readonly(),
        help="path to the audited jcheng_vendor/piper_readonly.py",
    )
    parser.add_argument(
        "--request-audit",
        action="append",
        default=[],
        metavar="PATH",
        help="existing gateway audit JSONL to scan for a GRIPPER request (repeatable)",
    )
    parser.add_argument("--duration-sec", type=float, default=60.0)
    parser.add_argument("--rate-hz", type=float, default=10.0)
    parser.add_argument(
        "--output-root",
        default=str(HERE.parent.parent / "artifacts" / "readonly_state"),
    )
    parser.add_argument("--run-id", default=None)
    parser.add_argument(
        "--source-period-ms",
        type=float,
        default=5.0,
        help="verified vendor frame period per CAN ID (default: 5 ms)",
    )
    parser.add_argument(
        "--source-update-max-ms",
        type=float,
        default=None,
        help="frozen source-frame max interval; default 5 x source period",
    )
    parser.add_argument("--code-revision", default=None)
    parser.add_argument(
        "--worktree-dirty",
        action="store_true",
        help="record that the deployed source tree was dirty",
    )
    parser.add_argument("--max-consecutive-errors", type=int, default=50)
    return parser


def inspect(args: argparse.Namespace) -> int:
    print("read-only state recorder — inspection only (no device socket opened)")
    print(f"can_interface: {args.can_interface}")
    print(f"piper_readonly: {args.piper_readonly}")
    try:
        driver = load_piper_readonly(args.piper_readonly)
    except (SourceError, OSError) as exc:
        print(f"driver: BLOCKED — {exc}")
        return EXIT_CONFIG
    print(f"driver_sha256: {driver.sha256}")
    print(f"driver_symbols: {driver.module.JOINT_NAMES}")
    print("access: receive-only SocketCAN (PiperReadOnlyBus); no send path")
    print("vendor period: 5.0 ms per CAN ID (200 Hz), from the Gate A census")
    print(f"sdk_tcp: {sdk_tcp_unavailable()['reason']}")
    print(f"derived_tcp: {derived_tcp_unavailable()['reason']}")
    if args.request_audit:
        request = GripperRequestAuditSource(args.request_audit)
        print(f"gripper_request_source: {request.describe()}")
    else:
        print("gripper_request_source: none supplied (would be REQUEST_SOURCE_UNAVAILABLE)")
    print("no CAN frames were transmitted and no SDK was connected")
    return EXIT_COMPLETED


def live(args: argparse.Namespace) -> int:
    if args.duration_sec <= 0 or args.duration_sec > 3600:
        print("duration must be in (0, 3600] seconds", file=sys.stderr)
        return EXIT_CONFIG
    if args.rate_hz <= 0 or args.rate_hz > 50:
        print("rate must be in (0, 50] Hz", file=sys.stderr)
        return EXIT_CONFIG
    if args.max_consecutive_errors <= 0:
        print("max-consecutive-errors must be positive", file=sys.stderr)
        return EXIT_CONFIG
    thresholds = FrozenThresholds.frozen(
        sample_rate_hz=args.rate_hz,
        duration_s=args.duration_sec,
        source_period_ms=args.source_period_ms,
        source_update_max_interval_ms=args.source_update_max_ms,
    )
    try:
        run_dir = create_run_dir(args.output_root, args.run_id)
    except OSError as exc:
        print(f"cannot create run directory: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    log = RecorderLog(run_dir / "recorder.log")
    request_source = GripperRequestAuditSource(args.request_audit)
    write_gripper_events(run_dir, request_source)
    writer = JsonlWriter(run_dir / "samples.jsonl", log=log)
    source = PiperCanSource(
        args.can_interface,
        piper_readonly_path=args.piper_readonly,
        source_id=f"piper_can:{args.can_interface}",
    )
    config = RecorderConfig(
        output_root=Path(args.output_root),
        duration_s=args.duration_sec,
        rate_hz=args.rate_hz,
        run_id=args.run_id,
        thresholds=thresholds,
        code_revision=args.code_revision,
        worktree_dirty=True if args.worktree_dirty else None,
        source_id=f"piper_can:{args.can_interface}",
        max_consecutive_read_errors=args.max_consecutive_errors,
    )
    recorder = Recorder(
        config=config,
        source=source,
        request_source=request_source,
        run_dir=run_dir,
        log=log,
        writer=writer,
    )
    restore = install_signal_handlers(recorder)
    try:
        source.open()
        log.write(f"opened receive-only source {args.can_interface}")
        writer.start()
        result = recorder.run()
    except (OSError, SourceError, ValueError) as exc:
        log.write(f"fatal setup error: {type(exc).__name__}: {exc}")
        print(f"live recording failed: {exc}", file=sys.stderr)
        return EXIT_RECORDING_FAILED
    finally:
        source.close()
        restore()
        log.close()
    print(f"run_dir: {run_dir}")
    print(f"status: {result['status']}")
    print(f"written: {result['final']['written']} / {thresholds.planned_ticks}")
    print(f"writer: {result['final']['writer']}")
    if result["status"] == "completed":
        return EXIT_COMPLETED
    if result["status"] == "interrupted":
        return EXIT_INTERRUPTED
    return EXIT_RECORDING_FAILED


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.inspect_only:
        return inspect(args)
    if args.mode != "live-readonly":
        parser.print_help()
        return EXIT_CONFIG
    return live(args)


if __name__ == "__main__":
    sys.exit(main())
