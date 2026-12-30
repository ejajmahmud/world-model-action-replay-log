"""Deterministic world-simulation session recorder, SHA-256 chain, and 24fps cadence verifier."""
import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any, Dict, FrozenSet, List, Optional


GENESIS_HASH = "0" * 64
ALLOWED_KINDS: FrozenSet[str] = frozenset(
    {"world_setup", "frame_tick", "user_action", "prompt_steer", "session_end"}
)


class ReplayLogError(ValueError):
    """Raised when a replay log entry or session payload is malformed."""


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def compute_event_hash(seq: int, timestamp_ms: float, kind: str, payload: Dict[str, Any], prev_hash: str) -> str:
    """Compute SHA-256 digest binding sequence, timestamp, kind, payload, and previous hash."""
    body = _canonical_json(
        {
            "seq": seq,
            "timestamp_ms": timestamp_ms,
            "kind": kind,
            "payload": payload,
            "prev_hash": prev_hash,
        }
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ReplayEvent:
    """Single immutable, hash-chained world-simulation event."""

    seq: int
    timestamp_ms: float
    kind: str
    payload: Dict[str, Any]
    prev_hash: str
    event_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ReplayVerificationReport:
    """Integrity and 24fps frame cadence verification summary."""

    valid: bool
    event_count: int
    frame_count: int
    expected_fps: float
    measured_fps: float
    max_frame_jitter_ms: float
    dropped_frames: int
    chain_intact: bool
    broken_seq: Optional[int]
    steering_count: int
    user_action_count: int
    errors: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class WorldActionReplayLog:
    """Records and verifies continuous interactive world-model sessions."""

    def __init__(self, expected_fps: float = 24.0, max_jitter_ms: float = 12.0) -> None:
        if expected_fps <= 0:
            raise ReplayLogError("expected_fps must be positive.")
        if max_jitter_ms < 0:
            raise ReplayLogError("max_jitter_ms must be non-negative.")
        self.expected_fps = expected_fps
        self.max_jitter_ms = max_jitter_ms
        self._events: List[ReplayEvent] = []

    @property
    def events(self) -> List[ReplayEvent]:
        return list(self._events)

    def _validate_event_payload(self, kind: str, payload: Dict[str, Any]) -> None:
        if kind not in ALLOWED_KINDS:
            raise ReplayLogError(f"Unsupported event kind: {kind}")
        if not isinstance(payload, dict):
            raise ReplayLogError("Event payload must be a dict.")
        if kind == "world_setup" and not str(payload.get("prompt", "")).strip():
            raise ReplayLogError("world_setup requires a non-empty 'prompt'.")
        if kind == "prompt_steer" and not str(payload.get("prompt", "")).strip():
            raise ReplayLogError("prompt_steer requires a non-empty 'prompt'.")
        if kind == "user_action":
            if "keys_down" in payload and not isinstance(payload["keys_down"], list):
                raise ReplayLogError("user_action 'keys_down' must be a list.")
            for delta_key in ("pointer_dx", "pointer_dy"):
                if delta_key in payload and not isinstance(payload[delta_key], (int, float)):
                    raise ReplayLogError(f"user_action '{delta_key}' must be numeric.")

    def record(self, kind: str, timestamp_ms: float, payload: Dict[str, Any]) -> ReplayEvent:
        """Append a new hash-chained event to the replay log."""
        if timestamp_ms < 0:
            raise ReplayLogError("timestamp_ms must be non-negative.")
        if self._events and timestamp_ms < self._events[-1].timestamp_ms:
            raise ReplayLogError("timestamp_ms cannot move backward.")
        self._validate_event_payload(kind, payload)
        seq = len(self._events)
        prev_hash = self._events[-1].event_hash if self._events else GENESIS_HASH
        ev_hash = compute_event_hash(seq, float(timestamp_ms), kind, payload, prev_hash)
        evt = ReplayEvent(
            seq=seq,
            timestamp_ms=float(timestamp_ms),
            kind=kind,
            payload=dict(payload),
            prev_hash=prev_hash,
            event_hash=ev_hash,
        )
        self._events.append(evt)
        return evt

    @classmethod
    def from_events(
        cls,
        raw_events: List[Dict[str, Any]],
        expected_fps: float = 24.0,
        max_jitter_ms: float = 12.0,
    ) -> "WorldActionReplayLog":
        """Load pre-recorded event dicts (preserving hashes for verification)."""
        instance = cls(expected_fps=expected_fps, max_jitter_ms=max_jitter_ms)
        for item in raw_events:
            if not isinstance(item, dict):
                raise ReplayLogError("Each event must be a dict.")
            instance._events.append(
                ReplayEvent(
                    seq=int(item["seq"]),
                    timestamp_ms=float(item["timestamp_ms"]),
                    kind=str(item["kind"]),
                    payload=dict(item.get("payload", {})),
                    prev_hash=str(item.get("prev_hash", "")),
                    event_hash=str(item.get("event_hash", "")),
                )
            )
        return instance

    def verify(self) -> ReplayVerificationReport:
        """Verify SHA-256 chain integrity, event schemas, and 24fps frame timestamp regularity."""
        errors: List[str] = []
        chain_intact = True
        broken_seq: Optional[int] = None
        expected_prev = GENESIS_HASH
        frame_times: List[float] = []
        steering_count = 0
        user_action_count = 0
        prev_ts: Optional[float] = None

        for idx, evt in enumerate(self._events):
            if evt.seq != idx:
                errors.append(f"Sequence mismatch at index {idx}: got seq={evt.seq}.")
                if broken_seq is None:
                    broken_seq = idx
                chain_intact = False
            if prev_ts is not None and evt.timestamp_ms < prev_ts:
                errors.append(f"Non-monotonic timestamp at seq={evt.seq}.")
            prev_ts = evt.timestamp_ms

            if evt.prev_hash != expected_prev:
                chain_intact = False
                if broken_seq is None:
                    broken_seq = evt.seq
                errors.append(f"prev_hash mismatch at seq={evt.seq}.")
            expected_hash = compute_event_hash(evt.seq, evt.timestamp_ms, evt.kind, evt.payload, evt.prev_hash)
            if evt.event_hash != expected_hash:
                chain_intact = False
                if broken_seq is None:
                    broken_seq = evt.seq
                errors.append(f"event_hash tampering detected at seq={evt.seq}.")
            expected_prev = evt.event_hash

            if evt.kind == "frame_tick":
                frame_times.append(evt.timestamp_ms)
            elif evt.kind == "prompt_steer":
                steering_count += 1
            elif evt.kind == "user_action":
                user_action_count += 1

        target_dt = 1000.0 / self.expected_fps
        max_jitter = 0.0
        dropped = 0
        for i in range(1, len(frame_times)):
            dt = frame_times[i] - frame_times[i - 1]
            jitter = abs(dt - target_dt)
            if jitter > max_jitter:
                max_jitter = jitter
            if dt > target_dt * 1.5:
                dropped += max(1, int(round(dt / target_dt)) - 1)
                errors.append(f"Dropped frame(s) detected between {frame_times[i-1]}ms and {frame_times[i]}ms.")
            elif jitter > self.max_jitter_ms:
                errors.append(f"Frame jitter {jitter:.2f}ms exceeds max_jitter_ms={self.max_jitter_ms}ms.")

        measured_fps = 0.0
        if len(frame_times) >= 2:
            span = frame_times[-1] - frame_times[0]
            if span > 0:
                measured_fps = round(((len(frame_times) - 1) * 1000.0) / span, 3)

        valid = chain_intact and len(errors) == 0
        return ReplayVerificationReport(
            valid=valid,
            event_count=len(self._events),
            frame_count=len(frame_times),
            expected_fps=self.expected_fps,
            measured_fps=measured_fps,
            max_frame_jitter_ms=round(max_jitter, 3),
            dropped_frames=dropped,
            chain_intact=chain_intact,
            broken_seq=broken_seq,
            steering_count=steering_count,
            user_action_count=user_action_count,
            errors=errors,
        )


def verify_replay_session(payload: Dict[str, Any]) -> ReplayVerificationReport:
    """Verify either pre-chained events or build-and-verify raw records from a JSON payload."""
    if not isinstance(payload, dict):
        raise ReplayLogError("Payload must be a JSON object.")
    fps = float(payload.get("expected_fps", 24.0))
    max_jitter = float(payload.get("max_jitter_ms", 12.0))
    events = payload.get("events", [])
    if not isinstance(events, list):
        raise ReplayLogError("Payload 'events' must be a list.")

    if events and "event_hash" in events[0]:
        log = WorldActionReplayLog.from_events(events, expected_fps=fps, max_jitter_ms=max_jitter)
        return log.verify()

    log = WorldActionReplayLog(expected_fps=fps, max_jitter_ms=max_jitter)
    for item in events:
        log.record(
            kind=str(item["kind"]),
            timestamp_ms=float(item["timestamp_ms"]),
            payload=dict(item.get("payload", {})),
        )
    return log.verify()
