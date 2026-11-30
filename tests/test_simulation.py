import pytest

from chainclimb import Action, ChainClimb

IDLE = (Action(), Action())


def run(env):
    observations, info = env.reset(seed=42)
    snapshots = [(observations, info, env.debug_state())]
    for index in range(90):
        actions = (Action(1, index == 20), Action(1)) if index < 18 or index == 20 else IDLE
        result = env.step(actions)
        if index % 15 == 0:
            snapshots.append((result, env.debug_state()))
    return snapshots


def test_reset_replays_trajectories_and_isolates_instances():
    with ChainClimb("lab") as first, ChainClimb("lab") as second:
        first_run = run(first)
        assert run(second) == first_run
        assert run(first) == first_run


def test_two_actions_and_jump_edge():
    with ChainClimb("lab") as env:
        for _ in range(15):
            observations, *_ = env.step(IDLE)
        assert all(observation.grounded for observation in observations)

        observations, events, *_ = env.step((Action(1, True), Action(-1, True)))
        assert [event.player for event in events if event.kind == "jump"] == [0, 1]
        assert observations[0].velocity[0] > 0 > observations[1].velocity[0]
        assert all(observation.velocity[1] > 0 for observation in observations)

        for _ in range(100):
            observations, events, *_ = env.step((Action(0, True), Action(0, True)))
            assert all(event.kind != "jump" for event in events)
        assert all(observation.grounded for observation in observations)


def test_time_limit_truncates():
    with ChainClimb("lab", max_steps=1) as env:
        _, events, terminated, truncated, info = env.step(IDLE)
        assert (terminated, truncated) == (False, True)
        assert info["physics_ticks"] == 4
        assert [event.kind for event in events] == ["time_limit"]
        with pytest.raises(RuntimeError):
            env.step(IDLE)
        assert env.reset(seed=42)[1]["physics_ticks"] == 0


def test_bad_actions_leave_state_untouched():
    with ChainClimb("lab") as env:
        before = env.debug_state()
        with pytest.raises(ValueError):
            Action(2)
        with pytest.raises(ValueError):
            env.step((Action(),))
        assert env.debug_state() == before
