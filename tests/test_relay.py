from chainclimb import Action, ChainClimb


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
