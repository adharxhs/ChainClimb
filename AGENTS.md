# ChainClimb

This repository is the dedicated workspace for `chainclimb`. Build an original 2D local co-op climbing game and headless simulation for two climbers connected by a physical chain. Use Python, Pymunk for physics, Pygame for display and keyboard input, and pytest for verification. Use original levels and assets. The user supplies neural network code, training, and reward functions separately. Keep ML frameworks outside the project.

## Graphify

When the user types `/graphify`, read and follow the installed graphify skill before doing other task work. The installed skill is at `~/.agents/skills/graphify/SKILL.md`.

## 1. Establish the simulation API

Use this public import and call sequence as an acceptance test.

```python
from chainclimb import Action, ChainClimb

with ChainClimb(level="tower_01", render_mode=None) as env:
    observations, info = env.reset(seed=42)
    observations, events, terminated, truncated, info = env.step((
        Action(move=1, jump=True),
        Action(move=0, jump=False),
    ))
```

- Return observations in stable player order. Reset all episode state, including input history, timers, chain bodies, contacts, and checkpoints.
- Apply both actions simultaneously at each controller decision. Accept move values of `-1`, `0`, and `1`. Jump only on a new press while grounded. Holding jump through landing must never trigger another jump.
- Centralize timing. Start with a fixed physics timestep of 1/120 second and four physics ticks per decision. Keep results independent of rendering and wall-clock speed. Headless environments must run without a display server, window, keyboard, or sleeps. Keep environment instances independent.
- Set `terminated` on summit or configured terminal failure and `truncated` on time limit. Return factual events and measurements for external reward calculation.
- Repeat a scripted sequence with the same level, seed, settings, and dependency versions. Compare player trajectories, chain state, and events at fixed checkpoints.

## 2. Prove chain physics before building the tower

Create a greybox room with a floor, gap, ledge, and projecting corner. Use linked physical segments that collide with terrain. Demonstrate movement within slack while one partner stays grounded, a grounded partner catching a fall, a hanging climber swinging onto a ledge, and the chain wrapping and releasing when the players retrace their movement. Verify valid player and chain state after repeated falls and resets.

Save reproducible action sequences for the catch, swing, and corner release as regression fixtures. Verify all three before authoring the tower.

## 3. Build and verify the tower

- Load levels from data. Build a continuous, original side-view tower with a coordinated gap jump, staggered ledges for turn-taking, a projecting corner for redirecting a swing, and a recovery ledge where a partner can help after a missed jump. Load an alternate layout through the same API.
- Add local two-player keyboard controls, a camera that keeps both climbers visible, checkpoint practice, full restart, and a summit finish. Require both players to qualify for checkpoints and the summit. Make practice respawns explicit and separate from evaluation episodes.
- Complete and save a summit run through ordinary keyboard controls. If interactive verification is unavailable, complete it through the normal action API and report human playability as unverified. Completion must be reproducible without teleports or debug state edits.

## 4. Expose observations and controller slots

- Give both slots the same fixed-shape, versioned observation schema. Include own velocity, grounded and previous jump-button states, partner-relative position and velocity, partner grounded state, local chain direction and pull, and a fixed-size local terrain grid for solids, checkpoints, and summit. Document field order, units, normalization, grid orientation, and out-of-bounds values.
- Expose privileged state through a separate debugging interface. Make the debug overlay display the observation returned by the production encoder.
- Let each slot independently use keyboard input, recorded actions, or an importable Python callable. Ship a minimal `choose_action(observation) -> Action` example returning `Action(move=1, jump=False)`. External callables must plug in without edits to physics, the game loop, or rendering.
- Verify keyboard plus callable, callable plus callable, and replay playback. Check observation shape and field order across levels, resets, and player slots.

## 5. Deliver tools and verify from a fresh checkout

- Record the level ID and content hash, seed, simulation and dependency versions, final timing settings, both actions per decision, and periodic state checks. Detect incompatible recordings and report the first divergent check during playback.
- Add pause, single-step, room restart, collision visualization, and per-player action display.
- Provide a headless benchmark reporting environment count, controller steps, physics ticks, elapsed time, and steps per second. Record measured results and machine configuration.
- Test simultaneous actions, jump edges, checkpoint qualification, terminal and time-limit outcomes, clean reset, environment isolation, observation stability, and replay equivalence on the same pinned build.
- Document exact commands for installing dependencies, running tests, launching local co-op, recording and replaying a run, benchmarking headless execution, and plugging in an external controller.

From a fresh checkout, verify that a user can launch local co-op, reproduce the summit run headlessly, and use their own controller in either slot. In the implementation handoff, report commands actually run, test results, measured throughput, replay verification, and remaining limitations.
