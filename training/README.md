# ChainClimb training

Keep experiments here and use the public `chainclimb` API from the game in
`../game`. This project has its own Python environment and dependencies.

From the repository root:

```bash
cd training
uv sync --python 3.13 --locked
uv run --locked python -m chainclimb rollouts --level tower_01 --environments 32 --tiles 12
```

Add PyTorch or scikit-learn here when you start an experiment, for example
`uv add torch` or `uv add scikit-learn`.

Start in `neuroevolution/` when you write the first trainer. Add `genetic/` for
a rule-based genetic algorithm and `rl/` for reinforcement learning as those
experiments start. Keep them in this one training project. Share observation
encoding and evaluation code when a second experiment needs it.

Use separate policies for the two bots. For local play, pass them with
`--p1 module:callable --p2 module:callable`. For the rollout viewer, pass one
`--policy module:callable` that routes each bot's observations to its policy
and returns a pair of actions per environment.
