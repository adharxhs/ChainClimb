import json
from pathlib import Path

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


def lab_fixture(name):
    path = Path(__file__).parent / "fixtures" / f"lab_{name}.json"
    return json.loads(path.read_text())


def fixture_actions(fixture):
    for phase in fixture["phases"]:
        for index in range(phase["steps"]):
            yield tuple(
                Action(move, index == 0 and slot in phase.get("jump_slots", ()))
                for slot, move in enumerate(phase["move"])
            )


def test_grounded_climber_catches_partner():
    fixture = lab_fixture("catch")
    with ChainClimb(fixture["level"]) as env:
        env.reset(seed=fixture["seed"])
        for actions in fixture_actions(fixture):
            observations, _, terminated, truncated, _ = env.step(actions)
            assert not (terminated or truncated)
        anchor, hanging = observations
        assert anchor.grounded and not hanging.grounded
        assert hanging.partner_position[1] > 65
        assert abs(hanging.velocity[1]) < 10
        assert hanging.chain_pull > 500


def test_repeated_falls_reset_the_entire_rig():
    with ChainClimb("lab") as env:
        expected, _ = env.reset(seed=42)
        initial = env.debug_state()
        for _ in range(3):
            for step in range(100):
                actions = (Action(1 if step < 28 else 0), Action(1 if step < 41 else 0))
                _, events, terminated, truncated, _ = env.step(actions)
                if terminated:
                    assert [event.kind for event in events] == ["fall"]
                    assert not truncated
                    break
            else:
                pytest.fail("the action sequence should end in a fall")
            assert env.reset(seed=42)[0] == expected
            assert env.debug_state() == initial


def test_slack_allows_one_climber_to_move():
    with ChainClimb("lab") as env:
        for _ in range(15):
            env.step(IDLE)
        before = env.debug_state()["players"]
        for _ in range(5):
            observations, *_ = env.step((Action(1), Action()))
        after = env.debug_state()["players"]
        assert observations[1].grounded
        assert after[0][0] - before[0][0] > 8
        assert abs(after[1][0] - before[1][0]) < 4


def test_lab_swing_and_corner_release():
    fixture = lab_fixture("swing_release")
    with ChainClimb(fixture["level"]) as env:
        env.reset(seed=fixture["seed"])
        for index, actions in enumerate(fixture_actions(fixture)):
            observations, _, terminated, truncated, _ = env.step(actions)
            assert not (terminated or truncated)
            state = env.debug_state()
            if index == 49:
                assert observations[0].grounded and not observations[1].grounded
                assert any(abs(x - 115) < 1 and abs(y) < 1
                           for x, y in state["chain_contacts"])
            if index == 75:
                assert observations[1].grounded
                assert 40 < state["players"][1][0] < 103
                assert state["players"][1][1] == pytest.approx(-62, abs=1)
        assert all(observation.grounded for observation in observations)
        assert min(link[0] for link in state["links"]) > 165
        assert all(x > 165 for x, _ in state["chain_contacts"])


def test_jump_height_increases_with_hold_duration():
    def peak(held_steps):
        with ChainClimb("lab") as env:
            for _ in range(15):
                env.step(IDLE)
            heights = []
            for step in range(60):
                jump = Action(jump=step < held_steps)
                env.step((jump, jump))
                heights.append(env.debug_state()["players"][0][1])
            return max(heights)

    tap, short_hold, long_hold = (peak(duration) for duration in (1, 4, 10))
    assert tap + 4 < short_hold < long_hold
    assert long_hold == peak(60)


def test_grounded_player_can_pull_an_idle_partner_back_from_a_fall():
    fixture = lab_fixture("catch")
    with ChainClimb("lab") as env:
        env.reset(seed=fixture["seed"])
        for index, actions in enumerate(fixture_actions(fixture), 1):
            observations, *_ = env.step(actions)
            if index == 75:
                break
        assert observations[0].grounded and not observations[1].grounded
        before = env.debug_state()["players"][1][:2]
        assert before[1] < -60

        for _ in range(90):
            observations, _, terminated, truncated, _ = env.step((Action(-1), Action()))
            assert not (terminated or truncated)
        after = env.debug_state()["players"][1][:2]
        assert observations[1].grounded
        assert after[0] < before[0] - 80
        assert after[1] == pytest.approx(14, abs=1)
