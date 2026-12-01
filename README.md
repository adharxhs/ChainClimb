# ChainClimb

ChainClimb is a 2D cooperative climbing game and headless controller environment. Two climbers share a physical chain that catches falls, swings under tension, and wraps around terrain. The towers mix ordinary jumps, chain-assisted recovery, and a few pressure-plate gates. Low overhangs before some gaps stagger the takeoff windows. The lead climber can jump while the trailing climber is still under the roof. Once the leader lands, the trailing climber moves out from under the roof and makes their own jump.

Run the game commands in this README from `game/`. For the ML project and its separate environment, see [training/README.md](training/README.md).

## Install and play

From the repository root, with uv installed:

```sh
cd game
uv sync --python 3.13 --extra test --locked
uv run --locked python -m chainclimb play
uv run --locked python -m chainclimb play --level tower_01 --practice
uv run --locked python -m chainclimb play --level lab
uv run --locked python -m chainclimb play --level tower_02
uv run --locked python -m chainclimb play --level tower_03 --practice
uv run --locked python -m chainclimb play --level tower_04 --seed 42
uv run --locked python -m chainclimb play --level relay
uv run --locked --extra test pytest -q --cov=chainclimb
```

- **Player 1** uses A and D to move and W to jump. **Player 2** uses Left and Right to move and Up to jump. Tap for a short jump or hold for extra height. When your partner is hanging, move away from the taut chain while grounded to pull them toward you.
- **P** pauses. **N** advances one decision while paused. **F1** shows collision geometry, chain contacts, each controller's last action, and the exact observation used by a controller, with numeric values rounded for display.
- **R** restarts the level, and **Esc** closes the game. In explicit practice mode, **C** starts a fresh attempt at the most recent qualified checkpoint. A full restart clears checkpoints. Both players must enter a checkpoint or summit region to qualify.

For the projecting corner in `tower_01`, let the lead climber go past the lip while the other stops on top. Once the chain is holding the pair, the upper climber can hop as both move back toward the small ledge below the lip. Then reverse toward the broad recovery platform to clear the corner.

- **`tower_01`** keeps its opening corner swing and one gate. The upper route adds four raised landings after gaps of up to 57 units, including a lower shelf below the widest transfer.
- **`tower_02`** has two gates, more raised transfers, gaps up to 61 units, and lower recovery shelves under the widest gaps. The first gate is near spawn.
- **`tower_03`** follows a steep opening ascent with six new raised landings, open-air transfers up to 56 units wide, and a lower recovery shelf. Catch up to your partner before the next takeoff. Two pressure-plate gates remain in the route.
- **`tower_04`** is endless. Seeded sections add rising ledges, drops, and recovery shelves as the pair moves forward. The gaps widen to 67 units and the ledges rise up to 42 units. A cooperation gate appears at the first platform edge past each 2,000-unit milestone. The HUD tracks distance, sections, and cleared gates. There is no summit or default decision limit.

At a gate, one climber waits on the teal plate while the other jumps into the marked area. The gate detects the actual jump and can open after the jumper releases the key. Either climber can take either role. Practice checkpoints restore previously cleared gates.

For ordinary jumps, the observation supplies `partner_position = (partner_x - own_x, partner_y - own_y)` along with relative velocity, grounded state, and nearby solid terrain. F1 shows the same signed x/y offsets and plots the partner in the local grid when in range. The overhangs use the same collisions as the rest of the level. Use `level="relay"` for the flat pressure-plate tutorial. `info["gates_cleared"]` and `gate_open` events describe the remaining explicit gates for external reward design.

## Record and replay

```sh
uv run --locked python -m chainclimb play --record my-run.json
uv run --locked python -m chainclimb replay my-run.json
uv run --locked python -m chainclimb replay my-run.json --watch
uv run --locked python -m chainclimb replay examples/tower_01_summit.json
uv run --locked python -m chainclimb replay examples/tower_02_summit.json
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

Each decision advances four fixed physics ticks at 120 Hz. Headless calls run without UI or real-time pacing. Moves are `-1`, `0`, or `1`. Jump triggers on a rising edge while grounded. Keeping `jump=True` during ascent adds lift for up to 28 physics ticks after takeoff. Releasing ends the extra lift for that jump. A grounded player moving against a taut chain gets additional horizontal acceleration when their partner is airborne. The chain transmits that force to the partner. Each step returns an ordered event tuple, including a player slot for a jump event. Summit and fall end evaluation episodes with `terminated`. The decision limit ends them with `truncated`. The fixed layouts ignore the seed for terrain generation. On `tower_04`, equal seeds generate the same sequence and an omitted seed uses 0. The episode continues until a fall, a retreat beyond retired terrain, or an explicit `max_steps` limit. Use `info["distance"]` for the trailing climber’s furthest distance from spawn and `info["sections_cleared"]` for how many generated platforms both climbers have reached horizontally. A `section` event marks each new platform reached by the pair.

The two slots share observation version 3. Its fields are ordered as follows.

1. Own velocity in world units per second.
2. Grounded state.
3. Previous jump action.
4. Partner position relative to the player's center in world units.
5. Partner velocity relative to the player in world units per second.
6. Partner grounded state.
7. Unit vector toward the first attached link.
8. Pull estimate from the attached joint's impulse divided by the physics timestep.
9. A 7×7 terrain grid sampled every 24 world units around the player's center. Rows run top to bottom and columns run left to right. Values are 0 for empty space or outside the layout, 1 for solid terrain, 2 for a checkpoint, 3 for the summit, 4 for the gate plate, 5 for the approach, and 6 for the closed barrier. Gate markers disappear once it opens.

10. Shared completion progress, exposed as `observation.progress` and `info["progress"]`. The HUD shows it as a percentage on Towers 1–3. It tracks the farthest horizontal point reached by both climbers from spawn toward the summit, stays at or below 0.99 until both qualify, and reaches 1.0 on completion. Layouts without a summit report -1.0.

Coordinates use positive x to the right and positive y upward. Positions, velocities, and pull are unnormalized. World-space transforms and contact points are available through `debug_state()`. Rewards and training can be implemented outside the environment using step events and observations.

## Benchmark

```sh
uv run --locked python -m chainclimb benchmark --level tower_01 --environments 8 --steps 1000
```

The benchmark steps eight independent environments sequentially in one process and includes observation encoding. The recorded run took 4.59 seconds for 8,000 controller decisions and 32,000 physics ticks, or approximately 1,741 decisions per second. The host used Linux x86-64, an AMD Ryzen 7 7435HS with 16 logical CPUs, and Python 3.13.18.

The test suite verifies the lab catch, ledge swing and corner release, all three tower summits through the action API and Pygame key events, and first-divergence reporting for modified recordings.

## Watch training rollouts

```bash
python -m chainclimb rollouts --level tower_01 --environments 32 --tiles 12
```

The window shows live simulations, current and best progress, finished episodes,
summits, and aggregate decisions per second. Use Left and Right to page through
the environments, Space to pause, and Escape to close. All environments continue
stepping as you browse. Tower 4 reports distance in world units. The default demo
uses seeded exploratory actions. It does not learn.

Connect your own batched policy and optional training callback.

```bash
python -m chainclimb rollouts --environments 64 --tiles 8 --fps 20 \
    --policy my_trainer:act --on-step my_trainer:learn
```

- `act(observations)` receives a tuple of environment observations in stable
  order, with two player observations per environment. Return one pair of
  `Action` objects per environment. Your model can evaluate the whole batch
  in one call.
- `learn(observations, actions, results)` optionally receives each batch of
  transitions. Each result is the usual environment step tuple, including the
  terminal observation and both done flags. The next policy call receives
  reset observations for finished slots. Use the flags to reset your own
  recurrent state or per-episode bookkeeping.
- `chainclimb.batch.RolloutBatch` exposes the same rollout loop to Python without
  Pygame. Read `batch.observations`, then call `batch.step(actions)`.

Rollouts share one process and step physics sequentially. Increase
`--environments` to grow the policy batch. Reduce `--tiles` or `--fps` to spend
less time drawing. A slow policy call or a large batch can reduce the observed
frame rate. The rollout command caps episodes at 3,600 decisions by default,
including on Tower 4. Set a different cap with `--max-steps`.
