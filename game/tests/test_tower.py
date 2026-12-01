from dataclasses import fields

import pytest

from chainclimb import Action, ChainClimb
from examples.summit_route import ROUTES, summit_actions


def test_tower_summit_and_checkpoints_through_normal_actions():
    with ChainClimb("tower_01") as env:
        env.reset(seed=42)
        checkpoint_steps = []
        saw_corner_contact = False
        for index, actions in enumerate(summit_actions(), 1):
            _, events, terminated, truncated, info = env.step(actions)
            assert not truncated
            if any(event.kind == "checkpoint" for event in events):
                checkpoint_steps.append(info["checkpoint"])
            if index == 200:
                saw_corner_contact = (115.0, 70.0) in env.debug_state()["chain_contacts"]
            if terminated:
                assert index == 1062
                assert [event.kind for event in events] == ["summit"]
                break
        else:
            raise AssertionError("summit was not reached")
        assert saw_corner_contact
        assert checkpoint_steps == list(range(7))


def test_checkpoint_requires_both_players_and_practice_respawns():
    with ChainClimb("tower_01", practice=True) as env:
        env.reset(seed=42)
        assert env.restart_checkpoint()[1]["checkpoint"] == -1
        route = iter(summit_actions())
        for _ in range(63):
            _, _, _, _, info = env.step(next(route))
        assert info["checkpoint"] == -1
        for _ in range(16):
            _, _, _, _, info = env.step(next(route))
        assert info["checkpoint"] == 0
        observations, info = env.restart_checkpoint()
        assert info["checkpoint"] == 0
        assert info["steps"] == 0
        assert [player[:2] for player in env.debug_state()["players"]] == [
            (-333, 39), (-273, 39),
        ]
        assert not any(observation.previous_jump for observation in observations)
        assert env.reset(seed=42)[1]["checkpoint"] == -1


def test_observation_schema_across_levels_and_players():
    expected = (
        "velocity", "grounded", "previous_jump", "partner_position", "partner_velocity",
        "partner_grounded", "chain_direction", "chain_pull", "terrain", "progress",
    )
    for layout in ("lab", "tower_01", "tower_02", "tower_03", "tower_04"):
        with ChainClimb(layout) as env:
            initial, _ = env.reset()
            later, *_ = env.step((Action(1), Action()))
            for observation in (*initial, *later, *env.reset()[0]):
                assert tuple(field.name for field in fields(observation)) == expected
                assert len(observation.terrain) == 7
                assert all(len(row) == 7 for row in observation.terrain)


def test_tower_03_requires_held_jumps_and_has_a_verified_summit():
    from examples.summit_route import tower_03_actions

    with ChainClimb("tower_03") as env:
        previously_held = (False, False)
        for actions in tower_03_actions():
            taps = tuple(Action(action.move, action.jump and not held)
                         for action, held in zip(actions, previously_held))
            previously_held = tuple(action.jump for action in actions)
            _, events, terminated, _, _ = env.step(taps)
            if terminated:
                break
        assert all(event.kind != "summit" for event in events)
        assert max(player[1] for player in env.debug_state()["players"]) < 57

        env.reset(seed=42)
        checkpoints = []
        for actions in tower_03_actions():
            _, events, terminated, truncated, info = env.step(actions)
            assert not truncated
            if any(event.kind == "checkpoint" for event in events):
                checkpoints.append(info["checkpoint"])
            if terminated:
                break
        assert terminated
        assert [event.kind for event in events] == ["summit"]
        assert checkpoints == list(range(7))



@pytest.mark.parametrize(("level", "lip", "rise"), [
    ("tower_01", 1215, 182), ("tower_01", 1430, 211),
    ("tower_02", 220, 78), ("tower_02", 890, 211),
    ("tower_02", 1140, 256), ("tower_02", 1585, 349),
    ("tower_03", 1085, 390), ("tower_03", 1515, 485), ("tower_03", 1985, 578),
])
def test_trailing_climber_misses_the_landing_if_they_jump_early(level, lip, rise):
    route = tuple(ROUTES[level]())
    with ChainClimb(level) as env:
        for index, actions in enumerate(route):
            players = env.debug_state()["players"]
            _, events, *_ = env.step(actions)
            takeoff = next((
                event.player for event in events
                if event.kind == "jump"
                and lip - 28 < players[event.player][0] < lip
                and lip - 66 < players[1 - event.player][0] < lip - 27
                and actions[1 - event.player] == Action()
            ), None)
            if takeoff is not None:
                break
        else:
            pytest.fail("route did not reach the staggered takeoff")

        for actions in route[index + 1:index + 60]:
            env.step(actions)
        assert all(player[0] > lip and player[1] > rise + 6
                   for player in env.debug_state()["players"])

        env.reset()
        for actions in route[:index]:
            env.step(actions)
        for offset, actions in enumerate(route[index:index + 60]):
            pair = (actions[takeoff],) * 2 if offset < 9 else actions
            _, _, terminated, truncated, _ = env.step(pair)
            if terminated or truncated:
                break
        assert env.debug_state()["players"][1 - takeoff][1] < rise


@pytest.mark.parametrize("level", ROUTES)
def test_shared_completion_progress(level):
    with ChainClimb(level) as env:
        observations, info = env.reset(seed=42)
        assert [observation.progress for observation in observations] == [0.0, 0.0]
        assert info["progress"] == 0.0
        previous = 0.0
        for actions in ROUTES[level]():
            observations, events, terminated, truncated, info = env.step(actions)
            progress = info["progress"]
            assert [observation.progress for observation in observations] == [progress, progress]
            assert previous <= progress
            assert not truncated
            if terminated:
                assert progress == 1.0
                assert any(event.kind == "summit" for event in events)
                break
            assert progress <= 0.99
            previous = progress
        else:
            pytest.fail("route did not finish")
        assert env.reset(seed=42)[1]["progress"] == 0.0
