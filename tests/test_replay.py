from dataclasses import replace

import pytest

from chainclimb import Action, ChainClimb
from chainclimb.controllers import import_controller, resolve_actions
from chainclimb.replay import Recorder, Replay, ReplayError, verify_replay
from examples.summit_route import summit_actions


def make_recording(limit=60):
    with ChainClimb("tower_01", max_steps=limit) as env:
        env.reset(seed=42)
        recorder = Recorder(env, interval=13)
        for actions in summit_actions():
            result = env.step(actions)
            recorder.append(actions, result)
            if result[2] or result[3]:
                break
        return recorder.finish()


def test_replay_round_trip_and_first_divergent_check(tmp_path):
    replay = make_recording()
    path = tmp_path / "recording.json"
    replay.save(path)
    loaded = Replay.load(path)
    assert loaded == replay
    assert [check.step for check in replay.checks] == [13, 26, 39, 52, 60]
    assert verify_replay(loaded).outcome == "time_limit"

    actions = ((Action(-1), Action()), *replay.actions[1:])
    with pytest.raises(ReplayError, match="diverged at step 13"):
        verify_replay(replace(replay, actions=actions))


def test_replay_rejects_incompatible_level_and_corrupt_file(tmp_path):
    replay = make_recording()
    with pytest.raises(ReplayError, match="level_hash"):
        verify_replay(replace(replay, config={**replay.config, "level_hash": "other"}))
    path = tmp_path / "bad.json"
    path.write_text('{"format": 999}')
    with pytest.raises(ReplayError, match="format"):
        Replay.load(path)


def test_controller_sources_are_interchangeable():
    scripted = import_controller("chainclimb.controllers:choose_action")
    with ChainClimb() as env:
        observations, _ = env.reset()
        keyboard = (Action(-1, True), Action())
        assert resolve_actions((None, scripted), observations, keyboard) == (
            keyboard[0], Action(1),
        )
        assert resolve_actions((scripted, scripted), observations, keyboard) == (
            Action(1), Action(1),
        )


def test_full_summit_replay():
    assert verify_replay(make_recording(3600)).outcome == "summit"
