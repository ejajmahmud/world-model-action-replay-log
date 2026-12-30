import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from world_model_action_replay_log import (
    ReplayLogError,
    WorldActionReplayLog,
    verify_replay_session,
)
from world_model_action_replay_log.cli import main


class TestWorldModelActionReplayLog(unittest.TestCase):
    def test_valid_24fps_session_and_hash_chain(self):
        log = WorldActionReplayLog(expected_fps=24.0, max_jitter_ms=5.0)
        log.record("world_setup", 0.0, {"prompt": "Desert canyon"})
        for idx in range(1, 6):
            log.record("frame_tick", round(idx * (1000.0 / 24.0), 2), {"frame": idx})
        log.record("user_action", 210.0, {"keys_down": ["KeyW"], "pointer_dx": 4.0, "pointer_dy": -1.0})
        log.record("prompt_steer", 215.0, {"prompt": "Add rain"})
        rep = log.verify()
        self.assertTrue(rep.valid)
        self.assertTrue(rep.chain_intact)
        self.assertEqual(rep.dropped_frames, 0)
        self.assertAlmostEqual(rep.measured_fps, 24.0, delta=0.2)

    def test_tampered_event_detected(self):
        log = WorldActionReplayLog()
        log.record("world_setup", 0.0, {"prompt": "Initial world"})
        log.record("user_action", 20.0, {"keys_down": ["Space"]})
        raw = [e.to_dict() for e in log.events]
        raw[1]["payload"]["keys_down"] = ["Escape"]
        tampered = WorldActionReplayLog.from_events(raw)
        rep = tampered.verify()
        self.assertFalse(rep.valid)
        self.assertFalse(rep.chain_intact)
        self.assertEqual(rep.broken_seq, 1)

    def test_dropped_frame_and_jitter_detection(self):
        log = WorldActionReplayLog(expected_fps=24.0, max_jitter_ms=5.0)
        log.record("frame_tick", 0.0, {"frame": 0})
        log.record("frame_tick", 41.7, {"frame": 1})
        log.record("frame_tick", 125.0, {"frame": 3})
        rep = log.verify()
        self.assertFalse(rep.valid)
        self.assertGreaterEqual(rep.dropped_frames, 1)

    def test_validation_errors(self):
        log = WorldActionReplayLog()
        log.record("world_setup", 10.0, {"prompt": "Ok"})
        with self.assertRaises(ReplayLogError):
            log.record("frame_tick", 5.0, {"frame": 1})
        with self.assertRaises(ReplayLogError):
            log.record("prompt_steer", 20.0, {"prompt": "   "})
        with self.assertRaises(ReplayLogError):
            WorldActionReplayLog(expected_fps=0)

    def test_verify_replay_session_raw_and_chained(self):
        rep = verify_replay_session(
            {
                "expected_fps": 24.0,
                "events": [
                    {"kind": "world_setup", "timestamp_ms": 0, "payload": {"prompt": "Forest"}},
                    {"kind": "frame_tick", "timestamp_ms": 41.67, "payload": {"f": 1}},
                    {"kind": "frame_tick", "timestamp_ms": 83.33, "payload": {"f": 2}},
                ],
            }
        )
        self.assertTrue(rep.valid)
        self.assertEqual(rep.frame_count, 2)

    def test_cli_demo_and_input(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--demo", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "replay.json"
            p.write_text(
                json.dumps(
                    {
                        "expected_fps": 24.0,
                        "events": [
                            {"kind": "frame_tick", "timestamp_ms": 0, "payload": {}},
                            {"kind": "frame_tick", "timestamp_ms": 41.7, "payload": {}},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = main(["--input", str(p), "--json"])
            self.assertEqual(rc2, 0)
            self.assertTrue(json.loads(buf2.getvalue())["valid"])
