"""Independent rollouts with a shared batched policy and explicit episode boundaries."""

from contextlib import ExitStack
from dataclasses import dataclass
from random import Random

from .simulation import Action, ChainClimb


@dataclass
class Slot:
    env: ChainClimb
    observations: tuple
    info: dict
    episodes: int = 0
    summits: int = 0
    best: float = 0.0

    @property
    def progress(self):
        return self.info.get("distance", self.info["progress"])


class RolloutBatch:
    def __init__(self, level, count, *, seed=42, max_steps=None):
        if count < 1:
            raise ValueError("rollout count must be positive")
        self._seeds = Random(seed)
        self.decisions = 0
        self.slots = []
        with ExitStack() as pending:
            for _ in range(count):
                env = pending.enter_context(ChainClimb(level, max_steps=max_steps))
                observations, info = env.reset(seed=self._next_seed())
                self.slots.append(Slot(env, observations, info))
            self._resources = pending.pop_all()

    def _next_seed(self):
        return self._seeds.randrange(2**32)

    @property
    def observations(self):
        return tuple(slot.observations for slot in self.slots)

    def step(self, actions):
        pairs = tuple(tuple(pair) for pair in actions)
        if len(pairs) != len(self.slots) or any(
            len(pair) != 2 or any(not isinstance(action, Action) for action in pair)
            for pair in pairs
        ):
            raise ValueError("expected one pair of Actions per environment")
        results = []
        for slot, pair in zip(self.slots, pairs, strict=True):
            result = slot.env.step(pair)
            observations, events, terminated, truncated, info = result
            slot.observations, slot.info = observations, info
            slot.best = max(slot.best, slot.progress)
            if terminated or truncated:
                slot.episodes += 1
                slot.summits += any(event.kind == "summit" for event in events)
                slot.observations, slot.info = slot.env.reset(seed=self._next_seed())
            results.append(result)
        self.decisions += len(results)
        return tuple(results)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._resources.close()
