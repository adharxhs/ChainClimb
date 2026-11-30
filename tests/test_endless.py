from chainclimb import Action, ChainClimb
from chainclimb.replay import Recorder, Replay, verify_replay


RUN = Action(1)
BOTH_RUN = (RUN, RUN)
BOTH_JUMP = (Action(1, True),) * 2


def cross_sections(env, count, recorder=None):
    def advance(actions, decisions):
        for _ in range(decisions):
            result = env.step(actions)
            assert not (result[2] or result[3])
            if recorder is not None:
                recorder.append(actions, result)

    # Start side-by-side before crossing the generated gaps.
    advance((RUN, Action()), 12)
    advance(BOTH_RUN, 12)
    for _ in range(count):
        leading = max(player[0] for player in env.debug_state()["players"])
        edge = next(right for left, _, right, _ in env.terrain
                    if right - left > 100 and left - 12 <= leading <= right + 8)
        advance(BOTH_RUN, max(0, round((edge - 14 - leading) / 5)))
        advance(BOTH_JUMP, 9)
        advance(BOTH_RUN, 23)
        yield env.debug_state()


def test_endless_keeps_generating_after_the_fixed_tower_time_limit():
    with ChainClimb("tower_04") as env:
        env.reset(seed=42)
        launch = env.terrain[0]
        course = list(cross_sections(env, 85))
        assert env.max_steps is None
        assert course[-1]["steps"] > 3600
        assert course[-1]["sections_cleared"] == 85
        assert course[-1]["distance"] > 15_000
        assert launch not in env.terrain
        assert max(len(state["active_terrain"]) for state in course) <= 16


def test_endless_seed_reset_and_replay(tmp_path):
    with ChainClimb("tower_04") as env:
        initial = env.reset(seed=42)
        terrain = env.terrain
        recorder = Recorder(env, interval=25)
        first = list(cross_sections(env, 10, recorder))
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
