# ChainClimb

ChainClimb is a 2D co-op climbing project with a headless Python controller API. The current build includes the greybox physics lab and a recorded action fixture for a partner catch.

## Run the tests

With Python 3.13 and uv installed, run:

```sh
uv sync --python 3.13 --extra test --locked
uv run --locked --extra test pytest -q --cov=chainclimb
```

## Step the lab

```python
from chainclimb import Action, ChainClimb

with ChainClimb(level="lab", render_mode=None) as env:
    observations, info = env.reset(seed=42)
    observations, events, terminated, truncated, info = env.step(
        (Action(move=1), Action(move=0))
    )
```

Player slots stay in the same order throughout an episode. Each call advances four 1/120-second physics ticks. Start a new episode with `reset()` after a fall or the time limit. Events are returned as an ordered tuple and carry an event kind and an optional player slot.

Observation version 1 has the following fields in order.

1. Own velocity in world units per second.
2. Grounded state.
3. Previous jump action.
4. Partner position relative to the player's center in world units.
5. Partner velocity relative to the player in world units per second.
6. Partner grounded state.
7. Unit vector toward the first attached link.
8. Pull estimate from the attached joint's impulse divided by the physics timestep.
9. A 7×7 terrain grid sampled every 24 world units around the player's center. Rows run top to bottom and columns run left to right. Values are 0 for empty space or outside the layout, 1 for solid terrain, 2 for a checkpoint, and 3 for the summit.

Coordinates use positive x to the right and positive y upward. Positions, velocities, and pull are unnormalized. World-space transforms are available through `debug_state()`.

The remaining lab milestones are a reproducible ledge swing and corner release. The tower and its playable controls follow those milestones.
