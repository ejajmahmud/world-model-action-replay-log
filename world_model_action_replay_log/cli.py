"""CLI entrypoint for world-model-action-replay-log."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import ReplayLogError, WorldActionReplayLog, verify_replay_session


def _demo_log() -> WorldActionReplayLog:
    log = WorldActionReplayLog(expected_fps=24.0, max_jitter_ms=10.0)
    log.record("world_setup", 0.0, {"prompt": "Alpine glider canyon at sunrise"})
    log.record("frame_tick", 41.7, {"frame_index": 1})
    log.record("user_action", 52.0, {"keys_down": ["KeyD"], "pointer_dx": 8.5, "pointer_dy": 0.0})
    log.record("frame_tick", 83.3, {"frame_index": 2})
    log.record("prompt_steer", 100.0, {"prompt": "Shift lighting to golden hour fog"})
    log.record("frame_tick", 125.0, {"frame_index": 3})
    return log


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="world-model-action-replay-log",
        description="Verify 24fps world-simulation cadence, user_action deltas, steering, and SHA-256 chains.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in 24fps world replay demo")
    parser.add_argument("--input", type=str, help="Path to JSON replay session file")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.demo:
        report = _demo_log().verify()
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(
                f"valid={report.valid} fps={report.measured_fps} jitter={report.max_frame_jitter_ms}ms "
                f"chain_intact={report.chain_intact} actions={report.user_action_count} steers={report.steering_count}"
            )
        return 0

    if not args.input:
        parser.error("Provide --input <path> or --demo")

    try:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        report = verify_replay_session(payload)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, ReplayLogError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(
            f"valid={report.valid} fps={report.measured_fps} jitter={report.max_frame_jitter_ms}ms "
            f"chain_intact={report.chain_intact} errors={len(report.errors)}"
        )
    return 0 if report.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
