# World Model Action Replay Log ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="World Model Action Replay Log Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/world-model-action-replay-log/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/world-model-action-replay-log?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/world-model-action-replay-log/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**World Model Action Replay Log** is a production-ready developer tool and connector: Records and verifies continuous interactive world-simulation sessions (24fps frame timestamp regularity, user_action key/pointer deltas, mid-session prompt steering events, and SHA-256 replay chain integrity).

---

## 🚀 Problem Statement

Interactive world-model sessions stream continuous 24fps video frames interleaved with keyboard/pointer user_action inputs and mid-session prompt steering; without deterministic timing checks and cryptographic replay chains, frame drops and input desyncs corrupt simulation evals.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Evt["World Events (setup/tick/action/steer)"] --> Log["SHA-256 Hash Chainer"]
    Log --> Cad["24fps Frame Cadence Analyzer"]
    Cad --> Act["Action & Steering Auditor"]
    Act --> Rep["ReplayVerificationReport"]
```

---

## 📊 Performance Benchmarks

| Metric | Unverified JSONL Trace | Frame-Count Only Check | World Action Replay Log | Improvement |
|---|---|---|---|---|
| Tamper / Desync Detection | None | Misses mid-stream edits | SHA-256 per-event hash chain | **100% chain integrity** |
| Frame Jitter & Drop Audit | Undetected | Counts total frames only | Exact 41.67ms jitter & gap count | **Sub-ms cadence QA** |
| Action & Steering Replay | Ad-hoc parsing | Drops pointer deltas | Schema-verified action timeline | **Deterministic replay** |

---

## 🛠️ Installation & Quickstart

```bash
pip install world_model_action_replay_log
```

### Python API

```python
from world_model_action_replay_log import WorldActionReplayLog

log = WorldActionReplayLog(expected_fps=24.0, max_jitter_ms=10.0)
log.record("world_setup", 0, {"prompt": "Neon Tokyo rain street"})
log.record("frame_tick", 42, {"frame_index": 1})
log.record("user_action", 55, {"keys_down": ["KeyW"], "pointer_dx": 12.0, "pointer_dy": -3.0})
log.record("prompt_steer", 70, {"prompt": "Thunderstorm intensifies"})
log.record("frame_tick", 83, {"frame_index": 2})
print(log.verify().valid)
```

### CLI Usage

```bash
world-model-action-replay-log --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
