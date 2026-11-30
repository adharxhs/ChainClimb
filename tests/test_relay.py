import pytest

from chainclimb import Action, ChainClimb
from examples.summit_route import ROUTES


def test_mirrored_controls_cannot_open_the_relay_gate():
    with ChainClimb("relay") as env:
        for action, count in (
            (Action(1), 45), (Action(), 15), (Action(1, True), 15), (Action(1), 45),
        ):
            for _ in range(count):
                _, events, terminated, truncated, info = env.step((action, action))
                assert not (terminated or truncated)
                assert info["gate_progress"] == 0
                assert not info["gate_open"]
                assert not events or all(event.kind == "jump" for event in events)
        assert max(player[0] for player in env.debug_state()["players"]) < 0


def test_relay_requires_continuous_holding_and_both_players_to_finish():
    with ChainClimb("relay") as env:
        right = Action(1)
        for _ in range(15):
            env.step((right, right))
        brace = (Action(), right)
        for _ in range(10):
            observations, _, _, _, info = env.step(brace)
        assert 0 < info["gate_progress"] < 10
        assert any(value == 6 for row in observations[0].terrain for value in row)

        _, _, _, _, info = env.step((Action(), Action()))
        assert info["gate_progress"] == 0
        for _ in range(10):
            _, events, _, _, info = env.step(brace)
        assert info["gate_open"]
        assert [(event.kind, event.player) for event in events] == [("gate_open", 0)]

        # The forward climber can enter the finish area alone.
        for _ in range(20):
            _, _, terminated, _, _ = env.step(brace)
            assert not terminated
        assert env.debug_state()["players"][1][0] >= 44
        for _ in range(30):
            _, events, terminated, _, _ = env.step((right, right))
            if terminated:
                break
        assert [event.kind for event in events] == ["summit"]
        assert env.reset()[1]["gate_progress"] == 0
        assert not env.debug_state()["gate_open"]


@pytest.mark.parametrize(("level", "gate_count"), [("tower_01", 4), ("tower_02", 5), ("tower_03", 6)])
def test_every_tower_gate_needs_complementary_actions(level, gate_count):
    route = tuple(ROUTES[level]())
    openings = []
    with ChainClimb(level) as env:
        for index, actions in enumerate(route):
            _, events, terminated, truncated, info = env.step(actions)
            for event in events:
                if event.kind == "gate_open":
                    holder = event.player
                    assert actions[holder] == Action()
                    assert actions[1 - holder] == Action(1, True)
                    openings.append((index, holder))
            if terminated or truncated:
                break
        assert [holder for _, holder in openings] == [i % 2 for i in range(gate_count)]
        assert info["gates_cleared"] == gate_count
        assert events[-1].kind == "summit"

        # Replay up to the last qualifying decision of each gate, then replace
        # the holder's wait with the leader's jump. This must break the exchange.
        for completed, (index, holder) in enumerate(openings):
            env.reset()
            for actions in route[:index]:
                env.step(actions)
            assert env.debug_state()["gate_progress"] > 0
            jump = route[index][1 - holder]
            _, events, _, _, info = env.step((jump, jump))
            assert info["gates_cleared"] == completed
            assert info["gate_progress"] == 0
            assert all(event.kind != "gate_open" for event in events)


def test_tower_practice_checkpoint_restores_completed_gate_count():
    with ChainClimb("tower_02", practice=True) as env:
        for actions in ROUTES["tower_02"]():
            _, events, _, _, info = env.step(actions)
            if info["gates_cleared"] == 2:
                assert info["checkpoint"] == 1
                break
        else:
            pytest.fail("second gate did not open")

        _, info = env.restart_checkpoint()
        assert info["checkpoint"] == 1
        assert info["gates_cleared"] == 1
        assert info["gate_progress"] == 0
        assert env.reset()[1]["gates_cleared"] == 0
