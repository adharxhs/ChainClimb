import json

import pytest

from chainclimb.__main__ import main
from chainclimb.replay import Recorder
from chainclimb import Action, ChainClimb


def test_cli_benchmark_prints_json(capsys):
    main(["benchmark", "--level", "lab", "--environments", "2", "--steps", "3"])
    result = json.loads(capsys.readouterr().out)
    assert result["controller_steps"] == 6


def test_cli_replay_verifies_recording(tmp_path, capsys):
    path = tmp_path / "run.json"
    with ChainClimb("lab", max_steps=1) as env:
        actions = (Action(), Action())
        recorder = Recorder(env)
        recorder.append(actions, env.step(actions))
        recorder.finish().save(path)
    main(["replay", str(path)])
    assert "Verified 1 decisions and 1 checks. Outcome: time_limit." in capsys.readouterr().out


def test_cli_reports_invalid_replay(capsys):
    with pytest.raises(SystemExit) as error:
        main(["replay", "/missing/replay.json"])
    assert error.value.code == 2
    assert "invalid replay" in capsys.readouterr().err
