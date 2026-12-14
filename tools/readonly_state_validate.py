#!/usr/bin/env python3
"""Offline validator CLI for a read-only state recorder run.

Never connects to a robot.  Exit codes:

* 0 — FULL_PASS
* 1 — FAIL
* 2 — PARTIAL_PASS (valid data, but a required source is blocked or unobserved)
* 3 — BLOCKED or the run could not be loaded
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from readonly_state.validation import validate_run  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True)
    parser.add_argument(
        "--unit-tests",
        default=None,
        help="optional test result summary to include in summary.md/json",
    )
    args = parser.parse_args(argv)
    try:
        summary = validate_run(args.run_dir, unit_tests=args.unit_tests)
    except (OSError, ValueError) as exc:
        print(f"BLOCKED: cannot validate {args.run_dir}: {exc}", file=sys.stderr)
        return 3
    print(f"verdict: {summary['verdict']}")
    print(f"reason: {summary['verdict_reason']}")
    run = summary["run"]
    print(
        f"records={run['records']}/{run['planned_ticks']} "
        f"rate={run['record_rate']} "
        f"interval_p95={run['sample_interval_ms_p95']}ms "
        f"jitter_p95={run['jitter_ms_p95']}ms"
    )
    for row in summary["fields"]:
        print(
            f"  {row['field']}: {row['verdict']} "
            f"coverage={row['value_coverage']} "
            f"frames={row['source_frames_observed']} "
            f"{row['note']}"
        )
    print(f"summary: {Path(args.run_dir) / 'summary.md'}")
    if summary["verdict"] == "FULL_PASS":
        return 0
    if summary["verdict"] == "PARTIAL_PASS":
        return 2
    if summary["verdict"] == "BLOCKED":
        return 3
    return 1


if __name__ == "__main__":
    sys.exit(main())
