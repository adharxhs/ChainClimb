from chainclimb import Action, ChainClimb
from chainclimb.endless import EndlessTower, GATE_SPACING
from chainclimb.replay import Recorder, Replay, verify_replay


WAIT = Action()
RUN = Action(1)
JUMP = Action(1, True)
BOTH_RUN = (RUN, RUN)
BOTH_JUMP = (JUMP, JUMP)


def cross_sections(env, count, recorder=None):
    observations = env._observations()

    def advance(actions, decisions):
        nonlocal observations
        for _ in range(decisions):
            result = env.step(actions)
            observations = result[0]
            assert not (result[2] or result[3])
            if recorder is not None:
                recorder.append(actions, result)

    def ground():
        return all(observation.grounded for observation in observations)

    def advance_slot(slot, action, decisions):
        actions = (action, WAIT) if slot == 0 else (WAIT, action)
        advance(actions, decisions)

    advance((RUN, WAIT), 12)
    advance(BOTH_RUN, 12)
    for _ in range(count):
        players = env.debug_state()["players"]
        leader = max(range(2), key=lambda slot: players[slot][0])
        holder = 1 - leader
        leading = players[leader][0]
        edge = next(right for left, _, right, _ in env.terrain
                    if right - left > 100 and left - 12 <= leading <= right + 8)
        if env.closed_gates and env.closed_gates[0]["barrier"][0] == edge:
            advance(BOTH_RUN, max(0, round((edge - 49 - players[holder][0]) / 5)))
            for _ in range(28):
                players = env.debug_state()["players"]
                if players[leader][0] >= edge - 15 and abs(players[holder][2]) < 30:
                    break
                advance_slot(leader, RUN, 1)
            advance_slot(leader, JUMP, 9)
            advance_slot(leader, RUN, 12)
            advance_slot(holder, RUN, 5)
            for _ in range(10):
                if observations[holder].grounded:
                    break
                advance((WAIT, WAIT), 1)
            advance_slot(holder, JUMP, 9)
            advance_slot(holder, RUN, 21)
            for _ in range(34):
                positions = [player[0] for player in env.debug_state()["players"]]
                if abs(positions[0] - positions[1]) <= 8 and ground():
                    break
                advance_slot(int(positions[1] < positions[0]), RUN, 1)
            advance(BOTH_RUN, 6)
        else:
            advance(BOTH_RUN, max(0, round((edge - 8 - leading) / 5)))
            advance(BOTH_JUMP, 9)
            advance(BOTH_RUN, 23)
            for _ in range(12):
                if ground():
                    break
                advance(BOTH_RUN, 1)
        yield env.debug_state()


def test_endless_keeps_generating_after_the_fixed_tower_time_limit():
    with ChainClimb("tower_04") as env:
        env.reset(seed=7)
        launch = env.terrain[0]
        course = list(cross_sections(env, 85))
        assert env.max_steps is None
        assert course[-1]["steps"] > 3600
        assert course[-1]["sections_cleared"] == 85
        assert env._info()["gates_cleared"] >= 8
        assert course[-1]["distance"] > 15_000
        assert launch not in env.terrain
        assert max(len(state["active_terrain"]) for state in course) <= 16


def test_endless_seed_reset_and_replay(tmp_path):
    with ChainClimb("tower_04") as env:
        initial = env.reset(seed=42)
        terrain = env.terrain
        recorder = Recorder(env, interval=25)
        first = list(cross_sections(env, 10, recorder))
        assert env._info()["gates_cleared"] == 1
        recording = recorder.finish()
        path = tmp_path / "endless.json"
        recording.save(path)

        assert env.reset(seed=42) == initial
        assert env.terrain == terrain
        assert list(cross_sections(env, 10)) == first
        env.reset(seed=7)
        assert env.terrain != terrain

    report = verify_replay(Replay.load(path))
    assert report.outcome == "open"
    assert report.steps == first[-1]["steps"]


def test_endless_still_accepts_an_explicit_limit_and_ends_on_falls():
    with ChainClimb("tower_04", max_steps=1) as env:
        _, events, terminated, truncated, _ = env.step(BOTH_RUN)
        assert truncated and not terminated
        assert [event.kind for event in events] == ["time_limit"]

    with ChainClimb("tower_04") as env:
        env.reset(seed=42)
        for _ in range(100):
            _, events, terminated, truncated, _ = env.step(BOTH_RUN)
            if terminated:
                break
        assert terminated and not truncated
        assert events[-1].kind == "fall"


def test_endless_gates_follow_distance_milestones():
    start_x = -170
    course = EndlessTower(42, (-220, -38, 70, 0), start_x)
    gates = []
    for x in range(start_x, start_x + 12_001, 150):
        _, _, added, _ = course.advance(x, x + 30)
        gates.extend(added)
    assert len(gates) == 6
    for index, gate in enumerate(gates, 1):
        distance = gate["barrier"][0] - start_x
        assert index * GATE_SPACING <= distance < index * GATE_SPACING + 270
        assert gate["jump"]
