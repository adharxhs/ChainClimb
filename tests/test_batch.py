import pytest

from chainclimb import Action
from chainclimb.batch import RolloutBatch


def test_batch_reports_final_observations_and_resets_finished_slots():
    actions = ((Action(1), Action()), (Action(), Action(-1)))
    with RolloutBatch("tower_01", 2, seed=42, max_steps=2) as batch:
        initial_seeds = [slot.info["seed"] for slot in batch.slots]
        assert len(set(initial_seeds)) == 2
        with pytest.raises(ValueError, match="pair of Actions"):
            batch.step(actions[:1])
        assert all(slot.info["steps"] == 0 for slot in batch.slots)
        first = batch.step(actions)
        assert not any(result[2] or result[3] for result in first)
        results = batch.step(actions)
        assert all(result[3] and result[4]["steps"] == 2 for result in results)
        assert all(slot.info["steps"] == 0 and slot.episodes == 1 for slot in batch.slots)
        assert batch.decisions == 4

    with RolloutBatch("tower_01", 2, seed=42, max_steps=2) as repeat:
        assert [slot.info["seed"] for slot in repeat.slots] == initial_seeds
        assert repeat.step(actions) == first
        assert repeat.step(actions) == results
