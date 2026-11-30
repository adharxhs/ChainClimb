"""Versioned action recordings with deterministic checkpoints."""

from dataclasses import asdict, dataclass
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sys

from .simulation import Action, ChainClimb, OBSERVATION_VERSION, PHYSICS_DT, TICKS_PER_STEP


FORMAT_VERSION = 1
SIMULATION_VERSION = 6


class ReplayError(ValueError):
    """A recording is malformed, incompatible, or diverges on playback."""


@dataclass(frozen=True, slots=True)
class Check:
    step: int
    digest: str


@dataclass(frozen=True, slots=True)
class Replay:
    config: dict
    actions: tuple[tuple[Action, Action], ...]
    checks: tuple[Check, ...]
    outcome: str

    def save(self, path):
        data = {
            "format": FORMAT_VERSION,
            "config": self.config,
            "actions": [[(action.move, action.jump) for action in pair] for pair in self.actions],
            "checks": [asdict(check) for check in self.checks],
            "outcome": self.outcome,
        }
        Path(path).write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if type(data["format"]) is not int or data["format"] != FORMAT_VERSION:
                raise ReplayError(f"unsupported replay format {data['format']!r}")
            actions = tuple(tuple(Action(*action) for action in pair) for pair in data["actions"])
            replay = cls(data["config"], actions,
                         tuple(Check(**check) for check in data["checks"]), data["outcome"])
            replay.validate()
            return replay
        except ReplayError:
            raise
        except (OSError, TypeError, ValueError, KeyError) as error:
            raise ReplayError(f"invalid replay {path}: {error}") from error

    def validate(self):
        if not isinstance(self.config, dict):
            raise ReplayError("invalid replay configuration")
        if any(len(pair) != 2 for pair in self.actions):
            raise ReplayError("each recorded step requires two actions")
        previous = 0
        for check in self.checks:
            if (type(check.step) is not int or not previous < check.step <= len(self.actions)
                    or not isinstance(check.digest, str) or len(check.digest) != 64):
                raise ReplayError("invalid replay checks")
            previous = check.step
        if previous != len(self.actions):
            raise ReplayError("missing final replay check")
        if self.outcome not in ("summit", "fall", "time_limit", "open"):
            raise ReplayError("invalid replay outcome")


def configuration(env, seed):
    return {
        "level": env.level,
        "level_hash": env.level_hash,
        "seed": seed,
        "max_steps": env.max_steps,
        "simulation": SIMULATION_VERSION,
        "package": version("chainclimb"),
        "observations": OBSERVATION_VERSION,
        "physics_dt": PHYSICS_DT,
        "ticks_per_step": TICKS_PER_STEP,
        "python": platform.python_version(),
        "platform": [sys.platform, platform.machine()],
        "dependencies": {package: version(package) for package in ("pymunk", "pygame", "cffi")},
    }


def state_digest(env, result):
    observations, events, terminated, truncated, _ = result
    data = (env.debug_state(), [asdict(obs) for obs in observations],
            [asdict(event) for event in events], terminated, truncated)
    return sha256(json.dumps(data, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def outcome(result):
    _, events, terminated, truncated, _ = result
    if terminated:
        return next(event.kind for event in events if event.kind in ("fall", "summit"))
    return "time_limit" if truncated else "open"


class Recorder:
    def __init__(self, env, interval=30):
        info = env.debug_state()
        if info["steps"] or env.practice:
            raise ValueError("recording must start at the beginning of an evaluation episode")
        if type(interval) is not int or interval < 1:
            raise ValueError("interval must be positive")
        self.env = env
        self.config = configuration(env, info["seed"])
        self.interval = interval
        self.actions = []
        self.checks = []
        self.last_result = None

    def append(self, actions, result):
        step = len(self.actions) + 1
        if result[4]["steps"] != step:
            raise ValueError("record every evaluation step in order")
        self.actions.append(tuple(actions))
        self.last_result = result
        if step % self.interval == 0:
            self.checks.append(Check(step, state_digest(self.env, result)))

    def finish(self):
        checks = list(self.checks)
        if self.actions and (not checks or checks[-1].step != len(self.actions)):
            checks.append(Check(len(self.actions), state_digest(self.env, self.last_result)))
        final = outcome(self.last_result) if self.last_result is not None else "open"
        return Replay(self.config, tuple(self.actions), tuple(checks), final)


@dataclass(frozen=True, slots=True)
class ReplayReport:
    steps: int
    checks: int
    outcome: str


def verify_replay(replay):
    replay.validate()
    try:
        env = ChainClimb(replay.config["level"], max_steps=replay.config["max_steps"])
        seed = replay.config["seed"]
    except (KeyError, TypeError, ValueError) as error:
        raise ReplayError(f"invalid replay environment: {error}") from error
    with env:
        for key, expected in configuration(env, seed).items():
            if replay.config.get(key) != expected:
                raise ReplayError(f"incompatible replay {key}: recorded {replay.config.get(key)!r}, "
                                  f"expected {expected!r}")
        env.reset(seed)
        checks = {check.step: check.digest for check in replay.checks}
        final = "open"
        for step, actions in enumerate(replay.actions, 1):
            if final != "open":
                raise ReplayError(f"recording continues after episode ended at step {step - 1}")
            result = env.step(actions)
            expected = checks.get(step)
            if expected is not None:
                actual = state_digest(env, result)
                if actual != expected:
                    raise ReplayError(f"replay diverged at step {step}: expected {expected}, got {actual}")
            final = outcome(result)
        if final != replay.outcome:
            raise ReplayError(f"recorded outcome {replay.outcome!r}, got {final!r}")
        return ReplayReport(len(replay.actions), len(checks), final)
