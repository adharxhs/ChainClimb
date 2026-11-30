# ChainClimb

ChainClimb is a 2D cooperative climbing game and headless controller environment. Two climbers share a physical chain that catches falls, swings under tension, and wraps around terrain. The original tower starts with a gap and staggered ledges, then leads through a projecting corner, a recovery ledge, and an extended upper ascent with 18 new terraces, four gaps, and four additional practice checkpoints.

## Install and play

From the repository root, with uv installed:

```sh
uv sync --python 3.13 --extra test --locked
uv run --locked python -m chainclimb play
uv run --locked python -m chainclimb play --level tower_01 --practice
uv run --locked python -m chainclimb play --level lab
uv run --locked python -m chainclimb play --level tower_02
uv run --locked python -m chainclimb play --level tower_03 --practice
uv run --locked python -m chainclimb play --level relay
uv run --locked --extra test pytest -q --cov=chainclimb
```

- **Player 1** uses A and D to move and W to jump. **Player 2** uses Left and Right to move and Up to jump. Tap for a short jump or hold for extra height. When your partner is hanging, move away from the taut chain while grounded to pull them toward you.
- **P** pauses. **N** advances one decision while paused. **F1** shows collision geometry, chain contacts, each controller's last action, and the exact observation used by a controller, with numeric values rounded for display.
- **R** restarts the level, and **Esc** closes the game. In explicit practice mode, **C** starts a fresh attempt at the most recent qualified checkpoint. A full restart clears checkpoints. Both players must enter a checkpoint or summit region to qualify.

For the projecting corner in `tower_01`, let the lead climber go past the lip while the other stops on top. Once the chain is holding the pair, the upper climber can hop as both move back toward the small ledge below the lip. Then reverse toward the broad recovery platform to clear the corner.

**Tower 03** climbs 767 world units in 13 jumps. Its ledges rise 47–66 units, and its gaps span up to 70 units. Close the distance between the climbers before takeoff, then hold both jump keys through the most demanding crossings. Before the summit, one climber must stop on the teal plate while the other holds right against the amber gate for 10 consecutive decisions (about a third of a second). Either climber can take either role. Once the gate opens, both must proceed to the summit. Practice mode provides four checkpoints, including one just before the gate.

Use `level="relay"` to train on the same gate interaction in a short flat room. `info["gate_progress"]` reports the current consecutive decision count, and `gate_open` events identify the climber who held the plate.

## Record and replay

```sh
uv run --locked python -m chainclimb play --record my-run.json
uv run --locked python -m chainclimb replay my-run.json
uv run --locked python -m chainclimb replay my-run.json --watch
uv run --locked python -m chainclimb replay examples/tower_01_summit.json
uv run --locked python -m chainclimb replay examples/tower_03_summit.json
uv run --locked python -m examples.summit_route --level tower_03 summit-local.json
```

A recording saves when the window closes. Restarting while recording starts a new take. Recording uses evaluation mode. Playback checks the level content hash, simulation and observation versions, dependency versions, timing, Python version, and platform. It reports the first divergent state check. Recordings from older layouts or physics versions require the original build. The updated bundled summit replay was captured on Linux x86-64 with Python 3.13.18. Generate `summit-local.json` from the action-only route when your build differs.

## Plug in a controller

Put an importable Python module such as `my_controller.py` in the checkout. Its callable receives one player observation and returns one action.

```python
from chainclimb import Action

def choose_action(observation) -> Action:
    return Action(move=1, jump=False)
```

```sh
uv run --locked python -m chainclimb play --p2 my_controller:choose_action
uv run --locked python -m chainclimb play --p1 my_controller:choose_action --p2 my_controller:choose_action
uv run --locked python -m chainclimb play --p1-replay summit-local.json
```

Either slot accepts a callable or that slot's recorded actions. An exhausted slot supplies neutral actions. A callable runs once per decision against its slot's current observation. Both actions are collected before stepping. Keep any controller-specific state in your own code.

## Use the headless API

```python
from chainclimb import Action, ChainClimb

with ChainClimb(level="tower_01", render_mode=None) as env:
    observations, info = env.reset(seed=42)
    observations, events, terminated, truncated, info = env.step((
        Action(move=1, jump=True),
        Action(move=0, jump=False),
    ))
```

Each decision advances four fixed physics ticks at 120 Hz. Headless calls run without UI or real-time pacing. Moves are `-1`, `0`, or `1`. Jump triggers on a rising edge while grounded. Keeping `jump=True` during ascent adds lift for up to 28 physics ticks after takeoff. Releasing ends the extra lift for that jump. A grounded player moving against a taut chain gets additional horizontal acceleration when their partner is airborne. The chain transmits that force to the partner. Each step returns an ordered event tuple, including a player slot for a jump event. Summit and fall end evaluation episodes with `terminated`. The decision limit ends them with `truncated`. The built-in layouts are static, so a seed is retained for reproducibility metadata and does not change the terrain or spawn positions.

The two slots share observation version 2. Its fields are ordered as follows.

1. Own velocity in world units per second.
2. Grounded state.
3. Previous jump action.
4. Partner position relative to the player's center in world units.
5. Partner velocity relative to the player in world units per second.
6. Partner grounded state.
7. Unit vector toward the first attached link.
8. Pull estimate from the attached joint's impulse divided by the physics timestep.
9. A 7×7 terrain grid sampled every 24 world units around the player's center. Rows run top to bottom and columns run left to right. Values are 0 for empty space or outside the layout, 1 for solid terrain, 2 for a checkpoint, 3 for the summit, 4 for the gate plate, 5 for the approach, and 6 for the closed barrier. Gate markers disappear once it opens.

Coordinates use positive x to the right and positive y upward. Positions, velocities, and pull are unnormalized. World-space transforms and contact points are available through `debug_state()`. Rewards and training can be implemented outside the environment using step events and observations.

## Benchmark

```sh
uv run --locked python -m chainclimb benchmark --level tower_01 --environments 8 --steps 1000
```

The benchmark steps eight independent environments sequentially in one process and includes observation encoding. The recorded run took 4.23 seconds for 8,000 controller decisions and 32,000 physics ticks, or approximately 1,891 decisions per second. The host used Linux x86-64, an AMD Ryzen 7 7435HS with 16 logical CPUs, and Python 3.13.18.

The test suite verifies the lab catch, ledge swing and corner release, the tower summit through the action API and Pygame key events, and first-divergence reporting for modified recordings.
