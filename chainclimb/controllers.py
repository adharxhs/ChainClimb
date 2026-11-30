"""Controller adapters shared by local play and external Python callers."""

from importlib import import_module

from .simulation import Action


def choose_action(observation) -> Action:
    """Minimal callable example. Move right on every decision."""
    return Action(move=1)


def import_controller(spec):
    module, separator, name = spec.partition(":")
    if not separator or not module or not name:
        raise ValueError("controller must be specified as module:callable")
    controller = getattr(import_module(module), name)
    if not callable(controller):
        raise ValueError(f"{spec!r} is not callable")
    return controller


def resolve_actions(sources, observations, keyboard):
    """Resolve both slots against the same pre-step observations."""
    actions = tuple(
        key_action if source is None else source(observation)
        for source, observation, key_action in zip(sources, observations, keyboard, strict=True)
    )
    if len(actions) != 2 or any(not isinstance(action, Action) for action in actions):
        raise ValueError("each of the two controllers must supply an Action")
    return actions


class RecordedController:
    """Read one slot from a recording, one decision at a time."""

    def __init__(self, replay, slot):
        self._actions = replay.actions
        self._slot = slot
        self.reset()

    def reset(self):
        self._action_iter = iter(self._actions)

    def __call__(self, observation):
        pair = next(self._action_iter, None)
        return Action() if pair is None else pair[self._slot]
